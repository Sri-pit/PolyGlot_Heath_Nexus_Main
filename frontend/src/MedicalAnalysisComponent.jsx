// frontend/src/MedicalAnalysisComponent.jsx
import { useState } from 'react';
import './MedicalAnalysisComponent.css';

const MedicalAnalysisComponent = ({ patientId, authToken }) => {
  const [isAnalyzing, setIsAnalyzing] = useState(false);
  const [analysisData, setAnalysisData] = useState(null);
  const [showAnalysis, setShowAnalysis] = useState(false);
  const [error, setError] = useState(null);

  const API_BASE_URL = import.meta.env.MODE === 'development' 
    ? '/api' 
    : 'http://localhost:8000';

  const generateMedicalAnalysis = async () => {
    if (!patientId) {
      alert('No patient ID available. Please refresh the page and try again.');
      return;
    }

    setIsAnalyzing(true);
    setShowAnalysis(true);
    setError(null);
    setAnalysisData(null);

    try {
      const response = await fetch(`${API_BASE_URL}/patients/${patientId}/medical-analysis`, {
        method: 'GET',
        headers: {
          'Authorization': `Bearer ${authToken}`,
          'Content-Type': 'application/json'
        },
        credentials: 'include'
      });

      if (!response.ok) {
        throw new Error(`HTTP error! status: ${response.status}`);
      }

      const data = await response.json();

      if (data.success && data.analysis) {
        setAnalysisData(data.analysis);
      } else {
        setError(data.error || 'Unable to generate analysis');
      }

    } catch (err) {
      console.error('Error generating medical analysis:', err);
      setError('Failed to connect to analysis service. Please try again.');
    } finally {
      setIsAnalyzing(false);
    }
  };

  const getUrgencyClass = (level) => {
    switch((level || 'moderate').toLowerCase()) {
      case 'low': return 'urgency-low';
      case 'high': return 'urgency-high';
      default: return 'urgency-moderate';
    }
  };

  return (
    <div className="medical-analysis-container">
      {/* Safety Warning Banner */}
      <div className="safety-banner">
        🚨 EDUCATIONAL ONLY - NOT FOR MEDICAL USE 🚨
      </div>
      
      {/* Analysis Header */}
      <div className="analysis-header">
        <div className="analysis-icon">🧠</div>
        <h3 className="analysis-title">AI Medical Analysis Summary</h3>
      </div>
      
      {/* Generate Analysis Button */}
      <button 
        className="generate-btn" 
        onClick={generateMedicalAnalysis}
        disabled={isAnalyzing}
      >
        {isAnalyzing ? 'Analyzing...' : showAnalysis ? 'Regenerate Analysis' : 'Generate Medical Analysis'}
      </button>
      
      {/* Analysis Content */}
      {showAnalysis && (
        <div className="analysis-content-wrapper">
          {/* Loading State */}
          {isAnalyzing && (
            <div className="analysis-loading">
              <div className="spinner"></div>
              <span>Analyzing patient data with DeepSeek AI...</span>
            </div>
          )}

          {/* Error State */}
          {error && !isAnalyzing && (
            <div className="error-message">
              <h4>Unable to Generate Analysis</h4>
              <p>{error}</p>
              <p><strong>Please consult your healthcare provider for medical guidance.</strong></p>
            </div>
          )}

          {/* Analysis Results */}
          {analysisData && !isAnalyzing && (
            <div className="analysis-results">
              <div className="analysis-content">
                {/* Medical Summary */}
                <div className="analysis-section">
                  <div className="section-title">
                    <span className="section-icon">📋</span>
                    Medical Summary
                    <span className={`urgency-indicator ${getUrgencyClass(analysisData.urgency_level)}`}>
                      {analysisData.urgency_level || 'Moderate'} Priority
                    </span>
                  </div>
                  <div className="summary-text">
                    {analysisData.medical_summary || 'No summary available'}
                  </div>
                </div>
                
                {/* Key Conditions */}
                {analysisData.key_conditions && analysisData.key_conditions.length > 0 && (
                  <div className="analysis-section">
                    <div className="section-title">
                      <span className="section-icon">🏥</span>
                      Key Medical Conditions
                    </div>
                    <ul className="conditions-list">
                      {analysisData.key_conditions.map((condition, index) => (
                        <li key={index}>{condition}</li>
                      ))}
                    </ul>
                  </div>
                )}
                
                {/* Wellness Recommendations */}
                {analysisData.wellness_recommendations && analysisData.wellness_recommendations.length > 0 && (
                  <div className="analysis-section">
                    <div className="section-title">
                      <span className="section-icon">💪</span>
                      General Wellness Recommendations
                    </div>
                    <ul className="recommendations-list">
                      {analysisData.wellness_recommendations.map((rec, index) => (
                        <li key={index}>{rec}</li>
                      ))}
                    </ul>
                  </div>
                )}
                
                {/* Areas for Medical Consultation */}
                {analysisData.areas_for_medical_consultation && analysisData.areas_for_medical_consultation.length > 0 && (
                  <div className="analysis-section">
                    <div className="section-title">
                      <span className="section-icon">👨‍⚕️</span>
                      Discuss with Your Healthcare Provider
                    </div>
                    <ul className="recommendations-list">
                      {analysisData.areas_for_medical_consultation.map((area, index) => (
                        <li key={index}>{area}</li>
                      ))}
                    </ul>
                  </div>
                )}
                
                {/* Risk Factors */}
                {analysisData.risk_factors && analysisData.risk_factors.length > 0 && (
                  <div className="analysis-section">
                    <div className="section-title">
                      <span className="section-icon">⚠️</span>
                      Areas Requiring Attention
                    </div>
                    <ul className="recommendations-list">
                      {analysisData.risk_factors.map((risk, index) => (
                        <li key={index}>{risk}</li>
                      ))}
                    </ul>
                  </div>
                )}
              </div>
              
              {/* AI Disclaimer */}
              <div className="disclaimer-box">
                <strong>🤖 AI Analysis Disclaimer:</strong> {analysisData.disclaimer || 'This analysis is generated by AI for educational purposes only and should not be used for medical decisions.'}
              </div>
            </div>
          )}
        </div>
      )}
      
      {/* Main Disclaimer */}
      <div className="disclaimer-box">
        <strong>⚠️ Important Disclaimer:</strong> This AI analysis is for educational and demonstration purposes only. 
        It should never be used for actual medical diagnosis, treatment decisions, or patient care. 
        All medical decisions must be made by qualified healthcare professionals. 
        Always consult with your doctor for medical advice.
      </div>
    </div>
  );
};

export default MedicalAnalysisComponent;