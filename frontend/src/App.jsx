import { useState, useEffect } from 'react';
import { FaHeart, FaCalendar, FaSyringe, FaBuilding, FaChartLine, FaNotesMedical, FaUser, FaRuler, FaWeight, FaSignOutAlt } from 'react-icons/fa';
import './App.css';
import Login from './Login';
import MedicalAnalysisComponent from './MedicalAnalysisComponent';

function App() {
  const [isAuthenticated, setIsAuthenticated] = useState(false);
  const [currentUser, setCurrentUser] = useState(null);
  const [authToken, setAuthToken] = useState(null);
  const [authLoading, setAuthLoading] = useState(true);

  const [patientId, setPatientId] = useState('');
  const [patientData, setPatientData] = useState(null);
  const [bloodPressureData, setBloodPressureData] = useState([]);
  const [hospitalData, setHospitalData] = useState([]);
  const [conditionsData, setConditionsData] = useState([]);
  const [immunizationsData, setImmunizationsData] = useState([]);
  const [observationsData, setObservationsData] = useState([]);
  const [loading, setLoading] = useState(false);
  const [loadingSections, setLoadingSections] = useState({
    patient: false,
    bp: false,
    hospitals: false,
    conditions: false,
    immunizations: false,
    observations: false
  });
  const [error, setError] = useState('');
  const [activeTab, setActiveTab] = useState('overview');

  const API_BASE_URL = import.meta.env.MODE === 'development' 
    ? '/api' 
    : 'http://localhost:8000';

  // Check for existing authentication on app load
  useEffect(() => {
    const checkAuth = async () => {
      const token = localStorage.getItem('access_token');
      const userInfo = localStorage.getItem('user_info');

      if (token && userInfo) {
        try {
          // Verify token is still valid
          const response = await fetch(`${API_BASE_URL}/auth/me`, {
            headers: {
              'Authorization': `Bearer ${token}`,
              'Content-Type': 'application/json'
            },
            credentials: 'include'
          });

          if (response.ok) {
            const userData = await response.json();
            setCurrentUser(userData);
            setAuthToken(token);
            setIsAuthenticated(true);
          } else {
            // Token expired or invalid
            localStorage.removeItem('access_token');
            localStorage.removeItem('user_info');
          }
        } catch (err) {
          console.error('Auth check failed:', err);
          localStorage.removeItem('access_token');
          localStorage.removeItem('user_info');
        }
      }
      setAuthLoading(false);
    };

    checkAuth();
  }, [API_BASE_URL]);

  const handleLogin = (user, token) => {
    setCurrentUser(user);
    setAuthToken(token);
    setIsAuthenticated(true);
  };

  const handleLogout = async () => {
    try {
      await fetch(`${API_BASE_URL}/auth/logout`, {
        method: 'POST',
        headers: {
          'Authorization': `Bearer ${authToken}`,
          'Content-Type': 'application/json'
        },
        credentials: 'include'
      });
    } catch (err) {
      console.error('Logout error:', err);
    }

    // Clear local storage and state
    localStorage.removeItem('access_token');
    localStorage.removeItem('user_info');
    setCurrentUser(null);
    setAuthToken(null);
    setIsAuthenticated(false);
    
    // Clear patient data
    setPatientData(null);
    setBloodPressureData([]);
    setHospitalData([]);
    setConditionsData([]);
    setImmunizationsData([]);
    setObservationsData([]);
    setPatientId('');
    setActiveTab('overview');
  };

  const makeAuthenticatedRequest = async (url, options = {}) => {
    const defaultHeaders = {
      'Authorization': `Bearer ${authToken}`,
      'Content-Type': 'application/json',
      ...options.headers
    };

    return fetch(url, {
      ...options,
      headers: defaultHeaders,
      credentials: 'include'
    });
  };

  const fetchPatientData = async () => {
    console.log('Fetching data for patient:', patientId);
    
    if (!patientId.trim()) {
      setError('Please enter a Patient ID.');
      return;
    }
    
    setLoading(true);
    setError('');
    setPatientData(null);
    setBloodPressureData([]);
    setHospitalData([]);
    setConditionsData([]);
    setImmunizationsData([]);
    setObservationsData([]);

    try {
      setLoadingSections(prev => ({...prev, patient: true}));
      const patientRes = await makeAuthenticatedRequest(`${API_BASE_URL}/patients/${patientId}`);
      
      if (!patientRes.ok) {
        if (patientRes.status === 401) {
          handleLogout();
          return;
        }
        throw new Error(`Patient with ID ${patientId} not found.`);
      }

      const patient = await patientRes.json();
      console.log('Patient data:', patient);
      setPatientData(patient);
      setLoadingSections(prev => ({...prev, patient: false}));

      await Promise.allSettled([
        fetchBloodPressureData(),
        fetchHospitalData(),
        fetchConditionsData(),
        fetchImmunizationsData(),
        fetchAllObservations()
      ]);

    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
      setLoadingSections({
        patient: false,
        bp: false,
        hospitals: false,
        conditions: false,
        immunizations: false,
        observations: false
      });
    }
  };

  const fetchBloodPressureData = async () => {
    setLoadingSections(prev => ({...prev, bp: true}));
    try {
      const bpRes = await makeAuthenticatedRequest(`${API_BASE_URL}/patients/${patientId}/bloodpressure`);
      if (bpRes.ok) {
        const bpData = await bpRes.json();
        console.log('BP data:', bpData);
        setBloodPressureData(bpData);
      }
    } catch (err) {
      console.error('Error fetching blood pressure:', err);
    } finally {
      setLoadingSections(prev => ({...prev, bp: false}));
    }
  };

  const fetchHospitalData = async () => {
    setLoadingSections(prev => ({...prev, hospitals: true}));
    try {
      const hospitalRes = await makeAuthenticatedRequest(`${API_BASE_URL}/patients/${patientId}/hospitalvisits`);
      if (hospitalRes.ok) {
        const hospitalInfo = await hospitalRes.json();
        console.log('Hospital data:', hospitalInfo);
        setHospitalData(hospitalInfo.hospitals || []);
      }
    } catch (err) {
      console.error('Error fetching hospital data:', err);
    } finally {
      setLoadingSections(prev => ({...prev, hospitals: false}));
    }
  };

  const fetchConditionsData = async () => {
    setLoadingSections(prev => ({...prev, conditions: true}));
    try {
      const conditionsRes = await makeAuthenticatedRequest(`${API_BASE_URL}/patients/${patientId}/conditions`);
      if (conditionsRes.ok) {
        const conditionsInfo = await conditionsRes.json();
        console.log('Conditions data:', conditionsInfo);
        setConditionsData(conditionsInfo.conditions || []);
      }
    } catch (err) {
      console.error('Error fetching conditions:', err);
    } finally {
      setLoadingSections(prev => ({...prev, conditions: false}));
    }
  };

  const fetchImmunizationsData = async () => {
    setLoadingSections(prev => ({...prev, immunizations: true}));
    try {
      const immunizationsRes = await makeAuthenticatedRequest(`${API_BASE_URL}/patients/${patientId}/immunizations`);
      if (immunizationsRes.ok) {
        const immunizationsInfo = await immunizationsRes.json();
        console.log('Immunizations data:', immunizationsInfo);
        setImmunizationsData(immunizationsInfo.immunizations || []);
      }
    } catch (err) {
      console.error('Error fetching immunizations:', err);
    } finally {
      setLoadingSections(prev => ({...prev, immunizations: false}));
    }
  };

  const fetchAllObservations = async () => {
    setLoadingSections(prev => ({...prev, observations: true}));
    try {
      console.log(`Fetching observations for patient: ${patientId}`);
      const observationsRes = await makeAuthenticatedRequest(`${API_BASE_URL}/patients/${patientId}/vitals`);
      
      console.log('Response status:', observationsRes.status);
      console.log('Response ok:', observationsRes.ok);
      
      if (observationsRes.ok) {
        const observations = await observationsRes.json();
        console.log('Raw observations response:', observations);
        console.log('Type of response:', typeof observations);
        console.log('Is array:', Array.isArray(observations));
        console.log('Length:', observations.length);
        
        if (observations.length > 0) {
          console.log('First observation:', observations[0]);
          console.log('Available keys in first observation:', Object.keys(observations[0]));
        }
        
        setObservationsData(observations);
      } else {
        console.error('Failed to fetch observations:', await observationsRes.text());
      }
    } catch (err) {
      console.error('Error fetching observations:', err);
    } finally {
      setLoadingSections(prev => ({...prev, observations: false}));
    }
  };

  const formatName = (patient) => {
    if (!patient.name || !patient.name[0]) return 'Unknown Name';
    const name = patient.name[0];
    return `${name.given ? name.given.join(' ') : ''} ${name.family || ''}`.trim();
  };

  const formatDate = (dateString) => {
    if (!dateString) return 'Unknown date';
    return new Date(dateString).toLocaleDateString();
  };

  const formatDateTime = (dateString) => {
    if (!dateString) return 'Unknown date';
    return new Date(dateString).toLocaleString();
  };

  const getBpSummary = () => {
    if (bloodPressureData.length === 0) return null;
    
    const systolicReadings = bloodPressureData.filter(bp => 
      bp.measurement.toLowerCase().includes('systolic')
    );
    const diastolicReadings = bloodPressureData.filter(bp => 
      bp.measurement.toLowerCase().includes('diastolic')
    );

    const latestSystolic = systolicReadings[0]?.value;
    const latestDiastolic = diastolicReadings[0]?.value;

    if (latestSystolic && latestDiastolic) {
      return `${latestSystolic.toFixed(0)}/${latestDiastolic.toFixed(0)} mmHg`;
    }
    
    return null;
  };

  const groupObservationsByType = () => {
    const grouped = {};
    observationsData.forEach(obs => {
      const type = obs.measurement;
      if (!grouped[type]) {
        grouped[type] = [];
      }
      grouped[type].push(obs);
    });
    return grouped;
  };

  // Sample data fallback function
  const getSampleVitalMeasurements = () => {
    return [
      { name: 'Height', value: 175, time: new Date().toISOString(), unit: 'cm' },
      { name: 'Weight', value: 70, time: new Date().toISOString(), unit: 'kg' },
      { name: 'BMI', value: 22.9, time: new Date().toISOString(), unit: 'kg/m²' },
      { name: 'Heart Rate', value: 72, time: new Date().toISOString(), unit: 'bpm' },
      { name: 'Systolic BP', value: 120, time: new Date().toISOString(), unit: 'mmHg' },
      { name: 'Diastolic BP', value: 80, time: new Date().toISOString(), unit: 'mmHg' }
    ];
  };

  const getComprehensiveVitalMeasurements = () => {
    console.log('Getting comprehensive vital measurements...');
    console.log('observationsData:', observationsData);
    console.log('observationsData length:', observationsData.length);
    
    if (!observationsData || observationsData.length === 0) {
      console.log('No observations data, returning sample data');
      return getSampleVitalMeasurements();
    }
    
    const grouped = groupObservationsByType();
    console.log('Grouped observations:', grouped);
    console.log('Available measurement types:', Object.keys(grouped));
    
    const vitals = [];
    
    const allVitalTypes = [
      'Body Height', 'body_height',
      'Body Weight', 'body_weight',
      'Body mass index (BMI)', 'body_mass_index',
      'Calcium [Mass/volume]', 'calcium',
      'Carbon dioxide, total', 'carbon_dioxide',
      'Chloride [Moles/volume]', 'chloride',
      'Creatinine [Mass/volume]', 'creatinine',
      'Diastolic Blood Pressure', 'diastolic_bp',
      'Erythrocyte distribution width', 'erythrocyte_distribution',
      'Erythrocytes [#/volume]', 'erythrocytes',
      'Glucose [Mass/volume]', 'glucose',
      'Head Occipital-frontal circumference', 'head_circumference',
      'Heart rate', 'heart_rate',
      'Hematocrit [Volume Fraction]', 'hematocrit',
      'Hemoglobin A1c/Hemoglobin.total', 'hemoglobin_a1c',
      'Hemoglobin [Mass/volume]', 'hemoglobin',
      'Leukocytes [#/volume]', 'leukocytes',
      'MCH [Entitic mass]', 'mch',
      'MCHC [Mass/volume]', 'mchc',
      'MCV [Entitic volume]', 'mcv',
      'Pain severity - 0-10', 'pain_severity',
      'Platelet distribution width', 'platelet_distribution',
      'Platelet mean volume', 'platelet_mean_volume',
      'Platelets [#/volume]', 'platelets',
      'Potassium [Moles/volume]', 'potassium',
      'Respiratory rate', 'respiratory_rate',
      'Sodium [Moles/volume]', 'sodium',
      'Systolic Blood Pressure', 'systolic_bp',
      'Total score [AUDIT-C]', 'audit_score',
      'Urea nitrogen [Mass/volume]', 'urea_nitrogen',
      'Weight difference [Mass]', 'weight_difference',
      'Weight-for-length Per', 'weight_for_length'
    ];

    allVitalTypes.forEach(vital => {
      if (grouped[vital] && grouped[vital].length > 0) {
        const latestReading = grouped[vital][0];
        console.log(`Found vital: ${vital}`, latestReading);
        vitals.push({
          name: vital,
          value: latestReading.value,
          time: latestReading.time,
          unit: getUnitForVital(vital)
        });
      }
    });

    console.log('Final vitals array:', vitals);
    
    if (vitals.length === 0) {
      console.log('No matching vitals found, showing all available measurements');
      Object.keys(grouped).forEach(measurementType => {
        if (grouped[measurementType] && grouped[measurementType].length > 0) {
          const latestReading = grouped[measurementType][0];
          vitals.push({
            name: measurementType,
            value: latestReading.value,
            time: latestReading.time,
            unit: getUnitForVital(measurementType)
          });
        }
      });
    }
    
    return vitals.slice(0, 20);
  };

  const getUnitForVital = (vital) => {
    const units = {
      'Body Height': 'cm',
      'body_height': 'cm',
      'Body Weight': 'kg',
      'body_weight': 'kg',
      'Body mass index (BMI)': 'kg/m²',
      'body_mass_index': 'kg/m²',
      'Calcium [Mass/volume]': 'mg/dL',
      'calcium': 'mg/dL',
      'Carbon dioxide, total': 'mEq/L',
      'carbon_dioxide': 'mEq/L',
      'Chloride [Moles/volume]': 'mEq/L',
      'chloride': 'mEq/L',
      'Creatinine [Mass/volume]': 'mg/dL',
      'creatinine': 'mg/dL',
      'Diastolic Blood Pressure': 'mmHg',
      'diastolic_bp': 'mmHg',
      'Erythrocyte distribution width': '%',
      'erythrocyte_distribution': '%',
      'Erythrocytes [#/volume]': '10*6/μL',
      'erythrocytes': '10*6/μL',
      'Glucose [Mass/volume]': 'mg/dL',
      'glucose': 'mg/dL',
      'Head Occipital-frontal circumference': 'cm',
      'head_circumference': 'cm',
      'Heart rate': 'bpm',
      'heart_rate': 'bpm',
      'Hematocrit [Volume Fraction]': '%',
      'hematocrit': '%',
      'Hemoglobin A1c/Hemoglobin.total': '%',
      'hemoglobin_a1c': '%',
      'Hemoglobin [Mass/volume]': 'g/dL',
      'hemoglobin': 'g/dL',
      'Leukocytes [#/volume]': '10*3/μL',
      'leukocytes': '10*3/μL',
      'MCH [Entitic mass]': 'pg',
      'mch': 'pg',
      'MCHC [Mass/volume]': 'g/dL',
      'mchc': 'g/dL',
      'MCV [Entitic volume]': 'fL',
      'mcv': 'fL',
      'Pain severity - 0-10': '/10',
      'pain_severity': '/10',
      'Platelet distribution width': 'fL',
      'platelet_distribution': 'fL',
      'Platelet mean volume': 'fL',
      'platelet_mean_volume': 'fL',
      'Platelets [#/volume]': '10*3/μL',
      'platelets': '10*3/μL',
      'Potassium [Moles/volume]': 'mEq/L',
      'potassium': 'mEq/L',
      'Respiratory rate': '/min',
      'respiratory_rate': '/min',
      'Sodium [Moles/volume]': 'mEq/L',
      'sodium': 'mEq/L',
      'Systolic Blood Pressure': 'mmHg',
      'systolic_bp': 'mmHg',
      'Total score [AUDIT-C]': 'points',
      'audit_score': 'points',
      'Urea nitrogen [Mass/volume]': 'mg/dL',
      'urea_nitrogen': 'mg/dL',
      'Weight difference [Mass]': 'kg',
      'weight_difference': 'kg',
      'Weight-for-length Per': '%',
      'weight_for_length': '%'
    };
    return units[vital] || '';
  };

  const formatVitalName = (vital) => {
    const nameMap = {
      'body_height': 'Height',
      'Body Height': 'Height',
      'body_weight': 'Weight',
      'Body Weight': 'Weight',
      'body_mass_index': 'BMI',
      'Body mass index (BMI)': 'BMI',
      'calcium': 'Calcium',
      'Calcium [Mass/volume]': 'Calcium',
      'carbon_dioxide': 'CO2 Total',
      'Carbon dioxide, total': 'CO2 Total',
      'chloride': 'Chloride',
      'Chloride [Moles/volume]': 'Chloride',
      'creatinine': 'Creatinine',
      'Creatinine [Mass/volume]': 'Creatinine',
      'diastolic_bp': 'Diastolic BP',
      'Diastolic Blood Pressure': 'Diastolic BP',
      'erythrocyte_distribution': 'RDW',
      'Erythrocyte distribution width': 'RDW',
      'erythrocytes': 'RBC Count',
      'Erythrocytes [#/volume]': 'RBC Count',
      'glucose': 'Glucose',
      'Glucose [Mass/volume]': 'Glucose',
      'head_circumference': 'Head Circumference',
      'Head Occipital-frontal circumference': 'Head Circumference',
      'heart_rate': 'Heart Rate',
      'Heart rate': 'Heart Rate',
      'hematocrit': 'Hematocrit',
      'Hematocrit [Volume Fraction]': 'Hematocrit',
      'hemoglobin_a1c': 'HbA1c',
      'Hemoglobin A1c/Hemoglobin.total': 'HbA1c',
      'hemoglobin': 'Hemoglobin',
      'Hemoglobin [Mass/volume]': 'Hemoglobin',
      'leukocytes': 'WBC Count',
      'Leukocytes [#/volume]': 'WBC Count',
      'mch': 'MCH',
      'MCH [Entitic mass]': 'MCH',
      'mchc': 'MCHC',
      'MCHC [Mass/volume]': 'MCHC',
      'mcv': 'MCV',
      'MCV [Entitic volume]': 'MCV',
      'pain_severity': 'Pain Score',
      'Pain severity - 0-10': 'Pain Score',
      'platelet_distribution': 'PDW',
      'Platelet distribution width': 'PDW',
      'platelet_mean_volume': 'MPV',
      'Platelet mean volume': 'MPV',
      'platelets': 'Platelet Count',
      'Platelets [#/volume]': 'Platelet Count',
      'potassium': 'Potassium',
      'Potassium [Moles/volume]': 'Potassium',
      'respiratory_rate': 'Respiratory Rate',
      'Respiratory rate': 'Respiratory Rate',
      'sodium': 'Sodium',
      'Sodium [Moles/volume]': 'Sodium',
      'systolic_bp': 'Systolic BP',
      'Systolic Blood Pressure': 'Systolic BP',
      'audit_score': 'AUDIT-C Score',
      'Total score [AUDIT-C]': 'AUDIT-C Score',
      'urea_nitrogen': 'BUN',
      'Urea nitrogen [Mass/volume]': 'BUN',
      'weight_difference': 'Weight Change',
      'Weight difference [Mass]': 'Weight Change',
      'weight_for_length': 'Weight/Length %',
      'Weight-for-length Per': 'Weight/Length %'
    };
    return nameMap[vital] || vital.replace(/_/g, ' ');
  };

  // Show loading screen during initial auth check
  if (authLoading) {
    return (
      <div className="app-container">
        <div className="loading-screen">
          <div className="loading-spinner"></div>
          <p>Loading...</p>
        </div>
      </div>
    );
  }

  // Show login if not authenticated
  if (!isAuthenticated) {
    return <Login onLogin={handleLogin} />;
  }

  return (
    <div className="app-container">
      <header className="app-header">
        <div className="header-content">
          <h1>🏥 Polyglot Health Nexus</h1>
          <p>Multi-Database FHIR Patient Tracking System</p>
          <div className="user-info">
            <span>Welcome, {currentUser?.full_name || currentUser?.username}</span>
            <span className="user-role">{currentUser?.role}</span>
            <button onClick={handleLogout} className="logout-button">
              <FaSignOutAlt /> Logout
            </button>
          </div>
        </div>
      </header>

      <main className="app-main">
        <div className="search-card">
          <div className="search-header">
            <h2>Patient Lookup</h2>
            <div className="database-tags">
              <span className="tag-mongo">MongoDB</span>
              <span className="tag-influx">InfluxDB</span>
              <span className="tag-neo4j">Neo4j</span>
              <span className="tag-redis">Redis</span>
            </div>
          </div>
          
          <div className="search-controls">
            <input
              type="text"
              value={patientId}
              onChange={(e) => setPatientId(e.target.value)}
              placeholder="Enter Patient ID (e.g., 12345)..."
              onKeyPress={(e) => e.key === 'Enter' && fetchPatientData()}
              className="search-input"
            />
            <button 
              onClick={fetchPatientData} 
              disabled={loading}
              className="search-button"
            >
              {loading ? '🔍 Searching...' : 'Get Patient Data'}
            </button>
          </div>

          {error && <div className="error-message">⚠️ {error}</div>}
        </div>

        {patientData && (
          <div className="patient-dashboard">
            <div className="patient-header">
              <div className="patient-info">
                <h2>{formatName(patientData)}</h2>
                <div className="patient-meta">
                  <span className="badge badge-gender">{patientData.gender || 'Unknown gender'}</span>
                  <span className="badge badge-dob">{patientData.birthDate ? formatDate(patientData.birthDate) : 'Unknown DOB'}</span>
                  <span className="badge badge-id">ID: {patientData.id}</span>
                </div>
              </div>
              
              {getBpSummary() && (
                <div className="vitals-summary">
                  <h3>Latest BP</h3>
                  <div className="bp-reading">{getBpSummary()}</div>
                </div>
              )}
            </div>

            <nav className="dashboard-tabs">
              <button 
                className={activeTab === 'overview' ? 'tab-active' : ''}
                onClick={() => setActiveTab('overview')}
              >
                <FaChartLine size={18} /> Overview
              </button>
              <button 
                className={activeTab === 'clinical' ? 'tab-active' : ''}
                onClick={() => setActiveTab('clinical')}
              >
                <FaHeart size={18} /> Clinical
              </button>
              <button 
                className={activeTab === 'vitals' ? 'tab-active' : ''}
                onClick={() => setActiveTab('vitals')}
              >
                <FaCalendar size={18} /> Vitals
              </button>
              <button 
                className={activeTab === 'history' ? 'tab-active' : ''}
                onClick={() => setActiveTab('history')}
              >
                <FaBuilding size={18} /> History
              </button>
              <button 
                className={activeTab === 'observations' ? 'tab-active' : ''}
                onClick={() => setActiveTab('observations')}
              >
                <FaNotesMedical size={18} /> All Data
              </button>
            </nav>

            <div className="tab-content">
              {activeTab === 'overview' && (
                <div>
                  <div className="overview-grid">
                    <div className="card">
                      <h3><FaUser size={18} /> Patient Details</h3>
                      <div className="patient-details">
                        <div className="detail-item">
                          <span className="detail-label">Full Name:</span>
                          <span className="detail-value">{formatName(patientData)}</span>
                        </div>
                        <div className="detail-item">
                          <span className="detail-label">Gender:</span>
                          <span className="detail-value">{patientData.gender || 'Not specified'}</span>
                        </div>
                        <div className="detail-item">
                          <span className="detail-label">Date of Birth:</span>
                          <span className="detail-value">{patientData.birthDate ? formatDate(patientData.birthDate) : 'Not specified'}</span>
                        </div>
                        <div className="detail-item">
                          <span className="detail-label">Patient ID:</span>
                          <span className="detail-value">{patientData.id}</span>
                        </div>
                        {patientData.telecom && patientData.telecom.length > 0 && (
                          <div className="detail-item">
                            <span className="detail-label">Contact:</span>
                            <span className="detail-value">{patientData.telecom[0].value}</span>
                          </div>
                        )}
                        {patientData.address && patientData.address.length > 0 && (
                          <div className="detail-item">
                            <span className="detail-label">Address:</span>
                            <span className="detail-value">
                              {patientData.address[0].city}, {patientData.address[0].state} {patientData.address[0].postalCode}
                            </span>
                          </div>
                        )}
                      </div>
                    </div>

                    <div className="card comprehensive-vitals-card">
                      <h3><FaRuler size={18} /> Comprehensive Health Measurements</h3>
                      {loadingSections.observations ? (
                        <div className="loading">Loading vital signs...</div>
                      ) : getComprehensiveVitalMeasurements().length > 0 ? (
                        <div className="comprehensive-vitals-grid">
                          {getComprehensiveVitalMeasurements().map((vital, index) => (
                            <div key={index} className="comprehensive-vital-item">
                              <div className="vital-header">
                                <span className="vital-name">{formatVitalName(vital.name)}</span>
                                <span className="vital-time">{formatDate(vital.time)}</span>
                              </div>
                              <div className="vital-value">
                                {typeof vital.value === 'number' ? vital.value.toFixed(2) : vital.value} {vital.unit}
                              </div>
                            </div>
                          ))}
                        </div>
                      ) : <p>No vital signs data available.</p>}
                    </div>

                    <div className="card">
                      <h3>🌡️ Current Conditions</h3>
                      {loadingSections.conditions ? (
                        <div className="loading">Loading conditions...</div>
                      ) : conditionsData.length > 0 ? (
                        <ul className="conditions-list">
                          {conditionsData.slice(0, 5).map((condition, index) => (
                            <li key={index} className="condition-item">
                              ⚕️ {condition.code}
                              {condition.onsetDate && <span className="condition-date">Since {formatDate(condition.onsetDate)}</span>}
                            </li>
                          ))}
                        </ul>
                      ) : <p>No conditions recorded.</p>}
                    </div>

                    <div className="card">
                      <h3><FaSyringe size={18} /> Immunizations</h3>
                      {loadingSections.immunizations ? (
                        <div className="loading">Loading immunizations...</div>
                      ) : immunizationsData.length > 0 ? (
                        <ul className="immunizations-list">
                          {immunizationsData.slice(0, 5).map((immunization, index) => (
                            <li key={index} className="immunization-item">
                              💉 {immunization.vaccine}
                              {immunization.date && <span className="immunization-date">{formatDate(immunization.date)}</span>}
                            </li>
                          ))}
                        </ul>
                      ) : <p>No immunizations recorded.</p>}
                    </div>
                  </div>
                  
                  {/* Medical Analysis Component - Add this here */}
                  <MedicalAnalysisComponent patientId={patientId} authToken={authToken} />
                </div>
              )}

              {activeTab === 'vitals' && (
                <div className="card">
                  <h3><FaCalendar size={18} /> Detailed Vitals History</h3>
                  {loadingSections.bp ? (
                    <div className="loading">Loading vitals data...</div>
                  ) : bloodPressureData.length > 0 ? (
                    <div className="vitals-table">
                      <div className="table-header">
                        <span>Measurement</span>
                        <span>Value</span>
                        <span>Time</span>
                      </div>
                      {bloodPressureData.map((bp, index) => (
                        <div key={index} className="table-row">
                          <span>{bp.measurement}</span>
                          <span className="value">{bp.value.toFixed(0)}</span>
                          <span>{new Date(bp.time).toLocaleString()}</span>
                        </div>
                      ))}
                    </div>
                  ) : <p>No vitals data found.</p>}
                </div>
              )}

              {activeTab === 'clinical' && (
                <div className="clinical-grid">
                  <div className="card">
                    <h3>🩺 Medical Conditions</h3>
                    {loadingSections.conditions ? (
                      <div className="loading">Loading conditions...</div>
                    ) : conditionsData.length > 0 ? (
                      <ul className="conditions-list detailed">
                        {conditionsData.map((condition, index) => (
                          <li key={index} className="condition-item">
                            <div className="condition-name">⚕️ {condition.code}</div>
                            <div className="condition-details">
                              <span>Status: {condition.clinicalStatus}</span>
                              {condition.onsetDate && <span>Onset: {formatDate(condition.onsetDate)}</span>}
                            </div>
                          </li>
                        ))}
                      </ul>
                    ) : <p>No conditions recorded.</p>}
                  </div>

                  <div className="card">
                    <h3><FaSyringe size={18} /> Immunization History</h3>
                    {loadingSections.immunizations ? (
                      <div className="loading">Loading immunizations...</div>
                    ) : immunizationsData.length > 0 ? (
                      <ul className="immunizations-list detailed">
                        {immunizationsData.map((immunization, index) => (
                          <li key={index} className="immunization-item">
                            <div className="immunization-name">💉 {immunization.vaccine}</div>
                            <div className="immunization-details">
                              <span>Status: {immunization.status}</span>
                              {immunization.date && <span>Date: {formatDate(immunization.date)}</span>}
                            </div>
                          </li>
                        ))}
                      </ul>
                    ) : <p>No immunizations recorded.</p>}
                  </div>
                </div>
              )}

              {activeTab === 'history' && (
                <div className="card">
                  <h3><FaBuilding size={18} /> Treatment History</h3>
                  {loadingSections.hospitals ? (
                    <div className="loading">Loading hospital data...</div>
                  ) : hospitalData.length > 0 ? (
                    <div className="history-timeline">
                      {hospitalData.map((hospital, index) => (
                        <div key={index} className="timeline-item">
                          <div className="timeline-marker">🏥</div>
                          <div className="timeline-content">
                            <h4>{hospital.name}</h4>
                            {hospital.visits && <p>{hospital.visits} visit(s)</p>}
                          </div>
                        </div>
                      ))}
                    </div>
                  ) : <p>No treatment history found.</p>}
                </div>
              )}

              {activeTab === 'observations' && (
                <div className="card">
                  <h3><FaNotesMedical size={18} /> All Patient Observations</h3>
                  {loadingSections.observations ? (
                    <div className="loading">Loading observations data...</div>
                  ) : observationsData.length > 0 ? (
                    <div className="observations-grid">
                      {Object.entries(groupObservationsByType()).map(([measurementType, readings]) => (
                        <div key={measurementType} className="observation-type-card">
                          <h4>{measurementType}</h4>
                          <div className="observation-readings">
                            {readings.slice(0, 5).map((reading, index) => (
                              <div key={index} className="observation-reading">
                                <span className="value">{reading.value}</span>
                                <span className="time">{formatDateTime(reading.time)}</span>
                              </div>
                            ))}
                            {readings.length > 5 && <div className="more-readings">+{readings.length - 5} more readings</div>}
                          </div>
                        </div>
                      ))}
                    </div>
                  ) : <p>No observations data found.</p>}
                </div>
              )}
            </div>
          </div>
        )}
      </main>

      <footer className="app-footer">
        <p>Polyglot Health Nexus - FHIR Compliant Multi-Database System</p>
        <div className="tech-stack">
          <span>MongoDB</span> • <span>InfluxDB</span> • <span>Neo4j</span> • <span>Redis</span> • <span>FastAPI</span> • <span>React</span>
        </div>
      </footer>
    </div>
  );
}

export default App;