# main.py (at project root level)
from fastapi import FastAPI, HTTPException, Depends, status, Cookie
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pymongo import MongoClient
from neo4j import GraphDatabase
from influxdb_client import InfluxDBClient
from bson import json_util, ObjectId
from pydantic import BaseModel
from datetime import timedelta
import json
import logging
import os
from typing import Optional, Dict, Any
from .medical_llm import MedicalAnalysisLLM
from fastapi import BackgroundTasks
import asyncio
from concurrent.futures import ThreadPoolExecutor
from functools import partial

# Import our authentication module
from app.auth import auth_manager, ACCESS_TOKEN_EXPIRE_MINUTES

# Set up logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

medical_llm = MedicalAnalysisLLM()
executor = ThreadPoolExecutor(max_workers=2)
app = FastAPI(title="Polyglot Health Nexus API", version="1.0.0")

# Security scheme
security = HTTPBearer()

# Allow all origins for development - adjust for production
origins = [
    "http://localhost:5173",
    "http://localhost:3000",
    "http://127.0.0.1:5173",
    "http://127.0.0.1:3000"
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- Database Configuration ---
MONGO_URI = "mongodb://localhost:27018/health_tracker"
NEO4J_URI = "bolt://localhost:7688"
NEO4J_USER = "neo4j"
NEO4J_PASSWORD = "healthpassword123"
INFLUXDB_URL = "http://localhost:8087"
INFLUXDB_TOKEN = "health-super-secret-token-12345"
INFLUXDB_ORG = "healthorg"

# Initialize database connections
mongo_client = None
neo4j_driver = None
influx_client = None
influx_query_api = None

# --- Pydantic Models ---
class LoginRequest(BaseModel):
    username: str
    password: str

class UserResponse(BaseModel):
    username: str
    full_name: str
    email: str
    role: str

class LoginResponse(BaseModel):
    access_token: str
    token_type: str
    expires_in: int
    user: UserResponse

# --- Authentication Dependencies ---
async def get_current_user_from_token(credentials: HTTPAuthorizationCredentials = Depends(security)) -> Dict[str, Any]:
    """Get current user from JWT token"""
    token = credentials.credentials
    payload = auth_manager.verify_token(token)
    if payload is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    username = payload.get("sub")
    if username is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    # Get user data (in production, fetch from database)
    from app.auth import USERS_DB
    user = USERS_DB.get(username)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found"
        )
    
    return user

async def get_current_user_from_session(session_id: Optional[str] = Cookie(None)) -> Dict[str, Any]:
    """Get current user from session cookie"""
    if not session_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="No session found"
        )
    
    session_data = auth_manager.get_session(session_id)
    if not session_data:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired session"
        )
    
    return session_data

# Use session-based auth by default, fallback to token
async def get_current_user(
    session_id: Optional[str] = Cookie(None),
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security)
) -> Dict[str, Any]:
    """Get current user from session or token"""
    # Try session first
    if session_id:
        try:
            return await get_current_user_from_session(session_id)
        except HTTPException:
            pass
    
    # Fallback to token
    if credentials:
        return await get_current_user_from_token(credentials)
    
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Authentication required"
    )

@app.on_event("startup")
async def startup_event():
    """Initialize database connections on application startup"""
    global mongo_client, neo4j_driver, influx_client, influx_query_api
    
    try:
        # MongoDB connection
        mongo_client = MongoClient(MONGO_URI)
        db = mongo_client["health_tracker"]
        # Test MongoDB connection
        db.command('ping')
        logger.info("Successfully connected to MongoDB")
        
    except Exception as e:
        logger.error(f"MongoDB connection error: {e}")
        mongo_client = None

    try:
        # Neo4j connection
        neo4j_driver = GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASSWORD))
        # Test Neo4j connection
        with neo4j_driver.session() as session:
            session.run("RETURN 1 AS test")
        logger.info("Successfully connected to Neo4j")
        
    except Exception as e:
        logger.error(f"Neo4j connection error: {e}")
        neo4j_driver = None

    try:
        # InfluxDB connection
        influx_client = InfluxDBClient(url=INFLUXDB_URL, token=INFLUXDB_TOKEN, org=INFLUXDB_ORG)
        influx_query_api = influx_client.query_api()
        # Test InfluxDB connection
        influx_query_api.query('from(bucket: "vitals") |> range(start: -1m) |> limit(n: 1)')
        logger.info("Successfully connected to InfluxDB")
        
    except Exception as e:
        logger.error(f"InfluxDB connection error: {e}")
        influx_client = None
        influx_query_api = None

def get_db():
    """Get MongoDB database instance"""
    if mongo_client:
        return mongo_client["health_tracker"]
    return None

def parse_json(data):
    """Convert MongoDB documents to JSON serializable format"""
    if isinstance(data, list):
        return [parse_json(item) for item in data]
    elif isinstance(data, dict):
        return {key: parse_json(value) for key, value in data.items()}
    elif isinstance(data, ObjectId):
        return str(data)
    else:
        return data

# --- Authentication Endpoints ---
@app.post("/auth/login", response_model=LoginResponse)
async def login(login_request: LoginRequest):
    """Login endpoint"""
    user = auth_manager.authenticate_user(login_request.username, login_request.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password"
        )
    
    # Create JWT token
    access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = auth_manager.create_access_token(
        data={"sub": user["username"], "role": user["role"]},
        expires_delta=access_token_expires
    )
    
    # Create session
    session_id = auth_manager.create_session(user)
    
    return LoginResponse(
        access_token=access_token,
        token_type="bearer",
        expires_in=ACCESS_TOKEN_EXPIRE_MINUTES * 60,  # in seconds
        user=UserResponse(
            username=user["username"],
            full_name=user["full_name"],
            email=user["email"],
            role=user["role"]
        )
    )

@app.post("/auth/logout")
async def logout(
    session_id: Optional[str] = Cookie(None),
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """Logout endpoint"""
    if session_id:
        auth_manager.delete_session(session_id)
    
    return {"message": "Successfully logged out"}

@app.get("/auth/me", response_model=UserResponse)
async def get_current_user_info(current_user: Dict[str, Any] = Depends(get_current_user)):
    """Get current user information"""
    return UserResponse(
        username=current_user["username"],
        full_name=current_user["full_name"],
        email=current_user["email"],
        role=current_user["role"]
    )

@app.get("/auth/sessions")
async def get_user_sessions(current_user: Dict[str, Any] = Depends(get_current_user)):
    """Get all active sessions for current user"""
    sessions = auth_manager.get_user_sessions(current_user["username"])
    return {"sessions": sessions}

# --- Protected API Endpoints ---
@app.get("/")
def read_root():
    return {"message": "Welcome to the Polyglot Health Tracker API", "status": "operational"}

@app.get("/health")
def health_check():
    """Check the health status of all database connections"""
    status = {
        "mongodb": "connected" if mongo_client else "disconnected",
        "neo4j": "connected" if neo4j_driver else "disconnected", 
        "influxdb": "connected" if influx_client else "disconnected",
        "redis": "connected" if auth_manager.redis_client else "disconnected"
    }
    return status

@app.get("/patients")
def get_all_patients(limit: int = 100, current_user: Dict[str, Any] = Depends(get_current_user)):
    """Get a list of all patients with pagination"""
    db = get_db()
    if db is None:
        raise HTTPException(status_code=503, detail="MongoDB not available")
    
    try:
        patient_collection = db["patients"]
        patients = list(patient_collection.find().limit(limit))
        return parse_json(patients)
    except Exception as e:
        logger.error(f"Error fetching patients: {e}")
        raise HTTPException(status_code=500, detail="Error fetching patients")

@app.get("/patients/{patient_id}")
def get_patient_details(patient_id: str, current_user: Dict[str, Any] = Depends(get_current_user)):
    """Get detailed information about a specific patient"""
    db = get_db()
    if db is None:
        raise HTTPException(status_code=503, detail="MongoDB not available")
    
    try:
        patient_collection = db["patients"]
        # Try to find by FHIR ID first
        patient_data = patient_collection.find_one({"id": patient_id})
        if not patient_data:
            # If not found, try by MongoDB _id (if passed as string)
            try:
                patient_data = patient_collection.find_one({"_id": ObjectId(patient_id)})
            except:
                pass
        
        if not patient_data:
            raise HTTPException(status_code=404, detail="Patient not found")
        
        return parse_json(patient_data)
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching patient {patient_id}: {e}")
        raise HTTPException(status_code=500, detail="Error fetching patient data")

@app.get("/patients/{patient_id}/bloodpressure")
def get_patient_blood_pressure(patient_id: str, current_user: Dict[str, Any] = Depends(get_current_user)):
    """Get blood pressure readings for a patient from InfluxDB"""
    if not influx_query_api:
        raise HTTPException(status_code=503, detail="InfluxDB not available")
    
    try:
        flux_query = f'''
        from(bucket: "vitals") 
          |> range(start: -30d) 
          |> filter(fn: (r) => r._measurement == "health_measurement")
          |> filter(fn: (r) => r.patient_id == "{patient_id}")
          |> filter(fn: (r) => r.measurement_type =~ /blood pressure|systolic|diastolic|Systolic Blood Pressure|Diastolic Blood Pressure/)
        '''
        result = influx_query_api.query(query=flux_query)
        data = []
        for table in result:
            for record in table.records:
                data.append({
                    "time": record.get_time().isoformat(), 
                    "measurement": record.values.get("measurement_type", "unknown"),
                    "value": record.get_value()
                })
        return data
    except Exception as e:
        logger.error(f"Error fetching blood pressure for patient {patient_id}: {e}")
        raise HTTPException(status_code=500, detail="Error fetching blood pressure data")

@app.get("/patients/{patient_id}/hospitalvisits")
def get_patient_hospital_visits(patient_id: str, current_user: Dict[str, Any] = Depends(get_current_user)):
    """Get hospital visits for a patient from Neo4j"""
    if not neo4j_driver:
        raise HTTPException(status_code=503, detail="Neo4j not available")
    
    try:
        query = """
        MATCH (p:Patient {id: $p_id})-[:HAD_ENCOUNTER_AT]->(h:Hospital) 
        RETURN h.name AS hospital_name, COUNT(*) AS visit_count
        ORDER BY visit_count DESC
        """
        with neo4j_driver.session() as session:
            result = session.run(query, p_id=patient_id)
            hospitals = [{"name": record["hospital_name"], "visits": record["visit_count"]} for record in result]
        return {"hospitals": hospitals}
    except Exception as e:
        logger.error(f"Error fetching hospital visits for patient {patient_id}: {e}")
        raise HTTPException(status_code=500, detail="Error fetching hospital visits")

@app.get("/patients/{patient_id}/conditions")
def get_patient_conditions(patient_id: str, current_user: Dict[str, Any] = Depends(get_current_user)):
    """Get medical conditions for a patient from MongoDB"""
    db = get_db()
    if db is None:
        raise HTTPException(status_code=503, detail="MongoDB not available")
    
    try:
        condition_collection = db["conditions"]
        # Find conditions that reference the patient - handle both reference formats
        conditions_cursor = condition_collection.find({
            "$or": [
                {"subject.reference": f"Patient/{patient_id}"},
                {"subject.reference": patient_id},
                {"subject.reference": {"$regex": f".*{patient_id}$"}}
            ]
        })
        
        conditions = []
        for condition in conditions_cursor:
            condition_data = parse_json(condition)
            # Extract relevant information
            conditions.append({
                "id": condition_data.get("id"),
                "code": condition_data.get("code", {}).get("text", "Unknown condition"),
                "clinicalStatus": condition_data.get("clinicalStatus", {}).get("text", "Unknown"),
                "onsetDate": condition_data.get("onsetDateTime")
            })
        
        return {"conditions": conditions}
    except Exception as e:
        logger.error(f"Error fetching conditions for patient {patient_id}: {e}")
        raise HTTPException(status_code=500, detail="Error fetching conditions")

@app.get("/patients/{patient_id}/immunizations")
def get_patient_immunizations(patient_id: str, current_user: Dict[str, Any] = Depends(get_current_user)):
    """Get immunizations for a patient from MongoDB"""
    db = get_db()
    if db is None:
        raise HTTPException(status_code=503, detail="MongoDB not available")
    
    try:
        immunization_collection = db["immunizations"]
        # Find immunizations that reference the patient - handle both reference formats
        immunizations_cursor = immunization_collection.find({
            "$or": [
                {"patient.reference": f"Patient/{patient_id}"},
                {"patient.reference": patient_id},
                {"patient.reference": {"$regex": f".*{patient_id}$"}}
            ]
        })
        
        immunizations = []
        for immunization in immunizations_cursor:
            immunization_data = parse_json(immunization)
            # Extract relevant information
            immunizations.append({
                "id": immunization_data.get("id"),
                "vaccine": immunization_data.get("vaccineCode", {}).get("text", "Unknown vaccine"),
                "date": immunization_data.get("occurrenceDateTime"),
                "status": immunization_data.get("status", "Unknown")
            })
        
        return {"immunizations": immunizations}
    except Exception as e:
        logger.error(f"Error fetching immunizations for patient {patient_id}: {e}")
        raise HTTPException(status_code=500, detail="Error fetching immunizations")

@app.get("/patients/{patient_id}/vitals")
def get_patient_vitals(patient_id: str, measurement_type: str = None, current_user: Dict[str, Any] = Depends(get_current_user)):
    """Get various vital signs for a patient from InfluxDB"""
    if not influx_query_api:
        raise HTTPException(status_code=503, detail="InfluxDB not available")
    
    try:
        measurement_filter = f'|> filter(fn: (r) => r.measurement_type == "{measurement_type}")' if measurement_type else ''
        
        flux_query = f'''
        from(bucket: "vitals") 
          |> range(start: -30d) 
          |> filter(fn: (r) => r._measurement == "health_measurement")
          |> filter(fn: (r) => r.patient_id == "{patient_id}")
          {measurement_filter}
          |> aggregateWindow(every: 1h, fn: mean, createEmpty: false)
          |> yield(name: "mean")
        '''
        result = influx_query_api.query(query=flux_query)
        data = []
        for table in result:
            for record in table.records:
                data.append({
                    "time": record.get_time().isoformat(), 
                    "measurement": record.values.get("measurement_type", "unknown"),
                    "value": record.get_value()
                })
        return data
    except Exception as e:
        logger.error(f"Error fetching vitals for patient {patient_id}: {e}")
        raise HTTPException(status_code=500, detail="Error fetching vitals data")
    
@app.get("/patients/{patient_id}/comprehensive")
async def get_comprehensive_patient_data(
    patient_id: str, 
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """Get comprehensive patient data including all medical information"""
    db = get_db()
    if db is None:
        raise HTTPException(status_code=503, detail="MongoDB not available")
    
    try:
        # Get patient basic details
        patient_collection = db["patients"]
        patient_data = patient_collection.find_one({"id": patient_id})
        
        if not patient_data:
            raise HTTPException(status_code=404, detail="Patient not found")
        
        # Extract patient demographics
        patient_details = {
            "id": patient_data.get("id"),
            "name": "Unknown",
            "gender": patient_data.get("gender", "Unknown"),
            "birthDate": patient_data.get("birthDate", "Unknown"),
            "age": None
        }
        
        # Extract name
        if "name" in patient_data and patient_data["name"]:
            name_info = patient_data["name"][0]
            given = name_info.get("given", [])
            family = name_info.get("family", "")
            patient_details["name"] = f"{' '.join(given)} {family}".strip()
        
        # Calculate age if birthDate is available
        if patient_data.get("birthDate"):
            try:
                from datetime import datetime
                birth_date = datetime.strptime(patient_data["birthDate"], "%Y-%m-%d")
                today = datetime.now()
                patient_details["age"] = today.year - birth_date.year - ((today.month, today.day) < (birth_date.month, birth_date.day))
            except:
                pass
        
        # Get conditions
        conditions_response = get_patient_conditions(patient_id, current_user)
        conditions = conditions_response.get("conditions", [])
        
        # Get immunizations  
        immunizations_response = get_patient_immunizations(patient_id, current_user)
        immunizations = immunizations_response.get("immunizations", [])
        
        # Get hospital visits
        try:
            hospital_visits_response = get_patient_hospital_visits(patient_id, current_user)
            hospital_visits = hospital_visits_response.get("hospitals", [])
        except:
            hospital_visits = []
        
        # Get vital signs (mock data since we don't have real vitals in the current structure)
        # In a real system, you'd get this from observations or vital signs records
        vitals = {
            "height": "175.00 cm",
            "weight": "70.00 kg", 
            "bmi": "22.86 kg/m²",
            "heart_rate": "72.00 bpm",
            "systolic_bp": "120",
            "diastolic_bp": "80"
        }
        
        # Compile comprehensive data
        comprehensive_data = {
            "patient_details": patient_details,
            "conditions": conditions,
            "immunizations": immunizations,
            "hospital_visits": hospital_visits,
            "vitals": vitals
        }
        
        return parse_json(comprehensive_data)
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching comprehensive data for patient {patient_id}: {e}")
        raise HTTPException(status_code=500, detail="Error fetching comprehensive patient data")

@app.get("/patients/{patient_id}/medical-analysis")
async def get_medical_analysis(
    patient_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """
    Get AI-powered medical analysis for a patient
    
    ⚠️ CRITICAL WARNING: This is for educational purposes ONLY.
    Never use for actual medical diagnosis or treatment decisions.
    """
    try:
        # Get comprehensive patient data
        comprehensive_data = await get_comprehensive_patient_data(patient_id, current_user)
        
        # Run medical analysis in thread pool to avoid blocking
        loop = asyncio.get_event_loop()
        analysis_result = await loop.run_in_executor(
            executor, 
            medical_llm.analyze_patient_data, 
            comprehensive_data
        )
        
        # Add safety warnings to the response
        analysis_result["safety_warning"] = {
            "critical_notice": "🚨 EDUCATIONAL ONLY - NOT FOR MEDICAL USE",
            "warnings": [
                "This analysis is for educational/demonstration purposes ONLY",
                "NEVER use this for actual medical diagnosis or treatment",
                "ALL medical decisions must be made by qualified healthcare professionals", 
                "Consult your doctor for any health concerns or decisions"
            ],
            "emergency_notice": "In case of medical emergency, contact emergency services immediately"
        }
        
        return analysis_result
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error generating medical analysis for patient {patient_id}: {e}")
        return {
            "success": False,
            "error": "Unable to generate medical analysis",
            "safety_warning": {
                "critical_notice": "🚨 EDUCATIONAL ONLY - NOT FOR MEDICAL USE",
                "emergency_notice": "For medical guidance, consult qualified healthcare professionals"
            }
        }

@app.get("/patients/{patient_id}/treatment-suggestions")  
async def get_treatment_suggestions(
    patient_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """
    Get general wellness suggestions (NOT medical treatment)
    
    ⚠️ WARNING: Educational purposes only - not medical advice
    """
    try:
        # Get patient data
        comprehensive_data = await get_comprehensive_patient_data(patient_id, current_user)
        
        # Extract conditions and age
        conditions = [condition.get("code", "") for condition in comprehensive_data.get("conditions", [])]
        patient_age = comprehensive_data.get("patient_details", {}).get("age")
        
        # Get wellness suggestions
        loop = asyncio.get_event_loop()
        suggestions = await loop.run_in_executor(
            executor,
            medical_llm.get_treatment_suggestions,
            conditions,
            patient_age
        )
        
        # Add safety disclaimer
        suggestions["safety_warning"] = {
            "notice": "These are general wellness suggestions only - NOT medical treatment advice",
            "requirement": "Always consult your healthcare provider for medical decisions"
        }
        
        return suggestions
        
    except Exception as e:
        logger.error(f"Error generating treatment suggestions for patient {patient_id}: {e}")
        return {
            "error": "Unable to generate suggestions",
            "safety_warning": {
                "notice": "Please consult your healthcare provider for personalized medical guidance"
            }
        }
    
# Graceful shutdown
@app.on_event("shutdown")
def shutdown_event():
    """Close database connections on application shutdown"""
    logger.info("Shutting down application and closing database connections")
    if mongo_client:
        mongo_client.close()
    if neo4j_driver:
        neo4j_driver.close()
    if influx_client:
        influx_client.close()

# Serve frontend in production
if os.path.exists("frontend/dist"):
    app.mount("/", StaticFiles(directory="frontend/dist", html=True), name="frontend")
    
    @app.get("/{full_path:path}")
    async def serve_frontend(full_path: str):
        """Serve the frontend for any unmatched routes"""
        return FileResponse("frontend/dist/index.html")