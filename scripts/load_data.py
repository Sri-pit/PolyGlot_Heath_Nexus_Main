# scripts/load_data.py
import os
import json
from pymongo import MongoClient
from neo4j import GraphDatabase
from influxdb_client import InfluxDBClient, Point, WriteOptions
from influxdb_client.client.write_api import SYNCHRONOUS
from datetime import datetime
import logging

# Set up logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# --- Configuration ---
# Updated to match your docker-compose.yml ports
FHIR_DATA_PATH = os.path.join('synthea', 'output', 'fhir')
MONGO_URI = "mongodb://localhost:27018/"  # Changed port to 27018
MONGO_DB_NAME = "health_tracker"
NEO4J_URI = "bolt://localhost:7688"       # Changed port to 7688
NEO4J_USER = "neo4j"
NEO4J_PASSWORD = "healthpassword123"      # Updated password
INFLUXDB_URL = "http://localhost:8087"    # Changed port to 8087
INFLUXDB_TOKEN = "health-super-secret-token-12345"  # Updated token
INFLUXDB_ORG = "healthorg"
INFLUXDB_BUCKET = "vitals"

# --- Database Clients ---
mongo_client = MongoClient(MONGO_URI)
db = mongo_client[MONGO_DB_NAME]
neo4j_driver = GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASSWORD))
influx_client = InfluxDBClient(url=INFLUXDB_URL, token=INFLUXDB_TOKEN, org=INFLUXDB_ORG)
influx_write_api = influx_client.write_api(write_options=SYNCHRONOUS)

def create_influx_point(patient_id, measurement, value, time_str):
    """Create and write a data point to InfluxDB"""
    try:
        if value is not None and time_str:
            # Handle different time formats that might be in FHIR data
            try:
                time = datetime.fromisoformat(time_str.replace('Z', '+00:00'))
            except ValueError:
                logger.warning(f"Could not parse time format: {time_str}")
                return
            
            point = Point("health_measurement") \
                .tag("patient_id", patient_id) \
                .tag("measurement_type", measurement) \
                .field("value", float(value)) \
                .time(time)
            
            influx_write_api.write(bucket=INFLUXDB_BUCKET, record=point)
            logger.info(f"Loaded measurement '{measurement}' into InfluxDB for patient '{patient_id}'.")
    except Exception as e:
        logger.error(f"Error creating InfluxDB point: {e}")

def clear_databases():
    """Clear all data from the databases"""
    logger.info("Clearing existing data from databases...")
    
    # Clear MongoDB collections
    for collection_name in db.list_collection_names():
        db[collection_name].delete_many({})
    
    # Clear Neo4j database
    try:
        with neo4j_driver.session() as session:
            session.run("MATCH (n) DETACH DELETE n")
        logger.info("Neo4j database cleared.")
    except Exception as e:
        logger.error(f"Error clearing Neo4j database: {e}")
    
    # Note: InfluxDB data is not cleared here as it's more complex with buckets

def process_patient_relationships(resource):
    """Process patient relationships for Neo4j graph database"""
    try:
        if resource.get('resourceType') == 'Patient':
            patient_id = resource.get('id')
            patient_name = None
            if 'name' in resource and len(resource['name']) > 0:
                patient_name = resource['name'][0].get('given', []) + resource['name'][0].get('family', [])
                patient_name = ' '.join(patient_name) if patient_name else 'Unknown'
            
            # Create patient node in Neo4j
            with neo4j_driver.session() as session:
                session.run("""
                    MERGE (p:Patient {id: $patient_id})
                    SET p.name = $patient_name
                """, patient_id=patient_id, patient_name=patient_name)
                
        elif resource.get('resourceType') == 'Encounter':
            patient_ref = resource.get('subject', {}).get('reference', '')
            patient_id = patient_ref.split('/')[-1] if patient_ref else None
            hospital_info = resource.get('serviceProvider', {})
            hospital_name = hospital_info.get('display', 'Unknown Hospital')
            
            if patient_id and hospital_name:
                with neo4j_driver.session() as session:
                    session.run("""
                        MERGE (p:Patient {id: $patient_id})
                        MERGE (h:Hospital {name: $hospital_name})
                        MERGE (p)-[:HAD_ENCOUNTER_AT]->(h)
                    """, patient_id=patient_id, hospital_name=hospital_name)
    except Exception as e:
        logger.error(f"Error processing relationships: {e}")

def load_data():
    """Main function to load data into all databases"""
    logger.info("Starting data load with scalable architecture...")
    
    # Check if FHIR data directory exists
    if not os.path.exists(FHIR_DATA_PATH):
        logger.error(f"FHIR data path does not exist: {FHIR_DATA_PATH}")
        logger.info("Please generate Synthea data first or update the FHIR_DATA_PATH")
        return
    
    # Clear existing data
    clear_databases()
    
    # Process all JSON files in the FHIR data directory
    processed_files = 0
    for filename in os.listdir(FHIR_DATA_PATH):
        if filename.endswith('.json'):
            filepath = os.path.join(FHIR_DATA_PATH, filename)
            logger.info(f"Processing {filename}...")
            
            try:
                with open(filepath, 'r', encoding='utf-8') as f:
                    bundle_data = json.load(f)
                
                for entry in bundle_data.get('entry', []):
                    resource = entry.get('resource', {})
                    if not resource:
                        continue
                    
                    resource_type = resource.get('resourceType')
                    if not resource_type:
                        continue
                    
                    # Insert into MongoDB
                    try:
                        collection_name = resource_type.lower() + "s"
                        db[collection_name].insert_one(resource)
                    except Exception as e:
                        logger.error(f"Error inserting into MongoDB: {e}")
                    
                    # Process Observations for InfluxDB
                    if resource_type == 'Observation':
                        try:
                            observation_code = resource.get('code', {}).get('coding', [{}])[0].get('code')
                            patient_ref = resource.get('subject', {}).get('reference', '')
                            patient_id = patient_ref.split('/')[-1] if patient_ref else None
                            time_str = resource.get('effectiveDateTime')
                            
                            if observation_code == '85354-9':  # Blood Pressure
                                if 'component' in resource:
                                    for component in resource.get('component', []):
                                        measurement = component.get('code', {}).get('coding', [{}])[0].get('display', 'unknown')
                                        value = component.get('valueQuantity', {}).get('value')
                                        create_influx_point(patient_id, measurement, value, time_str)
                            else:
                                # Handle other observation types
                                value = resource.get('valueQuantity', {}).get('value')
                                if value is not None:
                                    measurement = resource.get('code', {}).get('coding', [{}])[0].get('display', 'unknown')
                                    create_influx_point(patient_id, measurement, value, time_str)
                        except Exception as e:
                            logger.error(f"Error processing observation: {e}")
                    
                    # Process relationships for Neo4j
                    process_patient_relationships(resource)
                
                processed_files += 1
                
            except Exception as e:
                logger.error(f"Error processing file {filename}: {e}")
    
    logger.info(f"Data loading complete! Processed {processed_files} files.")

if __name__ == "__main__":
    try:
        load_data()
    except Exception as e:
        logger.error(f"Fatal error during data loading: {e}")
    finally:
        # Close all database connections
        mongo_client.close()
        neo4j_driver.close()
        influx_client.close()
        logger.info("Database connections closed.")