# medical_llm.py - Updated for OpenRouter API
import requests
import json
from typing import Dict, List, Any, Optional
import logging
from datetime import datetime

logger = logging.getLogger(__name__)

class MedicalAnalysisLLM:
    def __init__(self):
        # OpenRouter API configuration
        self.api_key = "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"
        self.api_url = "https://openrouter.ai/api/v1/chat/completions"
        # You can choose from various models available on OpenRouter
        # Popular options: "deepseek/deepseek-chat", "anthropic/claude-3-sonnet", "openai/gpt-4-turbo"
        self.model = "deepseek/deepseek-chat"  # Using DeepSeek through OpenRouter
        self.headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "http://localhost:3000",  # Optional: Your app URL
            "X-Title": "Medical Analysis System"  # Optional: Your app name
        }
    
    def _format_patient_data(self, patient_data: Dict[str, Any]) -> str:
        """Format patient data for LLM analysis"""
        formatted = []
        
        # Patient Demographics
        if 'patient_details' in patient_data:
            details = patient_data['patient_details']
            formatted.append("PATIENT INFORMATION:")
            formatted.append(f"- Name: {details.get('name', 'N/A')}")
            formatted.append(f"- Age: {details.get('age', 'N/A')}")
            formatted.append(f"- Gender: {details.get('gender', 'N/A')}")
            formatted.append(f"- DOB: {details.get('birthDate', 'N/A')}")
            formatted.append("")
        
        # Vital Signs
        if 'vitals' in patient_data:
            vitals = patient_data['vitals']
            formatted.append("CURRENT VITAL SIGNS:")
            formatted.append(f"- Height: {vitals.get('height', 'N/A')}")
            formatted.append(f"- Weight: {vitals.get('weight', 'N/A')}")
            formatted.append(f"- BMI: {vitals.get('bmi', 'N/A')}")
            formatted.append(f"- Heart Rate: {vitals.get('heart_rate', 'N/A')}")
            formatted.append(f"- Blood Pressure: {vitals.get('systolic_bp', 'N/A')}/{vitals.get('diastolic_bp', 'N/A')} mmHg")
            formatted.append("")
        
        # Medical Conditions
        if 'conditions' in patient_data and patient_data['conditions']:
            formatted.append("MEDICAL CONDITIONS:")
            for condition in patient_data['conditions']:
                onset_date = condition.get('onsetDate', 'Unknown onset')
                status = condition.get('clinicalStatus', 'Unknown status')
                formatted.append(f"- {condition.get('code', 'Unknown condition')} (Status: {status}, Onset: {onset_date})")
            formatted.append("")
        
        # Immunizations
        if 'immunizations' in patient_data and patient_data['immunizations']:
            formatted.append("IMMUNIZATION HISTORY:")
            for immunization in patient_data['immunizations']:
                date = immunization.get('date', 'Unknown date')
                status = immunization.get('status', 'Unknown status')
                formatted.append(f"- {immunization.get('vaccine', 'Unknown vaccine')} (Date: {date}, Status: {status})")
            formatted.append("")
        
        # Hospital Visits
        if 'hospital_visits' in patient_data and patient_data['hospital_visits']:
            formatted.append("RECENT HOSPITAL VISITS:")
            for visit in patient_data['hospital_visits']:
                formatted.append(f"- {visit.get('name', 'Unknown hospital')}: {visit.get('visits', 0)} visits")
            formatted.append("")
        
        return "\n".join(formatted)
    
    def analyze_patient_data(self, patient_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Analyze patient data using OpenRouter API and provide medical summary
        
        CRITICAL: This is for educational purposes only and should NOT be used 
        for actual medical diagnosis or treatment decisions.
        """
        try:
            # Format patient data
            formatted_data = self._format_patient_data(patient_data)
            
            # Create the system prompt
            system_prompt = """You are a medical AI assistant for educational purposes only. 

🚨 CRITICAL DISCLAIMERS:
- This analysis is STRICTLY for educational/demonstration purposes
- NEVER use this for actual medical diagnosis or treatment
- ALL medical decisions must be made by qualified healthcare professionals
- Patients MUST consult their doctors for any health concerns
- This system cannot replace professional medical judgment

Your task is to provide an educational medical summary that:
1. Summarizes the patient's health status in simple terms
2. Identifies key health patterns or conditions
3. Suggests general wellness and lifestyle recommendations (NOT medical treatment)
4. Highlights areas that need professional medical attention
5. Emphasizes the need for healthcare provider consultation

Format your response as JSON with these exact keys:
{
  "medical_summary": "Brief overview of patient's health status",
  "key_conditions": ["List of main conditions identified"],
  "wellness_recommendations": ["General health and lifestyle suggestions"],
  "areas_for_medical_consultation": ["What to discuss with healthcare providers"],
  "risk_factors": ["Patterns or risk factors that need attention"],
  "urgency_level": "Low/Moderate/High - based on conditions present",
  "disclaimer": "Medical disclaimer emphasizing educational purpose only"
}

Keep responses professional, clear, and educational. Always emphasize the limitations of AI analysis."""

            user_prompt = f"""Please provide an educational analysis of this patient's medical information:

{formatted_data}

Remember: This is for educational purposes only. Focus on general health education and emphasize the need for professional medical consultation."""

            # Prepare the request for OpenRouter
            payload = {
                "model": self.model,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                "temperature": 0.2,  # Low temperature for consistent medical analysis
                "max_tokens": 2000,
                "stream": False
            }
            
            # Make API call to OpenRouter
            response = requests.post(
                self.api_url,
                headers=self.headers,
                json=payload,
                timeout=30
            )
            
            if response.status_code == 200:
                response_data = response.json()
                analysis_text = response_data['choices'][0]['message']['content']
                
                try:
                    # Parse JSON response
                    analysis_json = json.loads(analysis_text)
                    
                    # Add safety disclaimer if not present
                    if 'disclaimer' not in analysis_json:
                        analysis_json['disclaimer'] = "⚠️ EDUCATIONAL ONLY: This analysis is for educational purposes only. Always consult qualified healthcare professionals for medical advice, diagnosis, or treatment decisions."
                    
                    return {
                        "success": True,
                        "analysis": analysis_json,
                        "timestamp": datetime.now().isoformat(),
                        "model_used": self.model
                    }
                
                except json.JSONDecodeError:
                    # Fallback if JSON parsing fails
                    return {
                        "success": True,
                        "analysis": {
                            "medical_summary": analysis_text[:800] + "..." if len(analysis_text) > 800 else analysis_text,
                            "key_conditions": ["Analysis available in summary section"],
                            "wellness_recommendations": ["Maintain regular check-ups with healthcare provider"],
                            "areas_for_medical_consultation": ["Discuss all conditions and medications with your doctor"],
                            "risk_factors": ["Professional evaluation recommended for all conditions"],
                            "urgency_level": "Moderate",
                            "disclaimer": "⚠️ EDUCATIONAL ONLY: This analysis is for educational purposes only. Always consult qualified healthcare professionals for medical advice."
                        },
                        "timestamp": datetime.now().isoformat(),
                        "model_used": self.model
                    }
            
            else:
                logger.error(f"OpenRouter API error: {response.status_code} - {response.text}")
                return {
                    "success": False,
                    "error": f"API error: {response.status_code}",
                    "error_details": response.text,
                    "fallback_analysis": {
                        "medical_summary": "Unable to generate AI analysis at this time. Please consult with your healthcare provider for medical guidance.",
                        "disclaimer": "⚠️ This system is for educational purposes only. Always consult healthcare professionals for medical advice."
                    }
                }
                
        except Exception as e:
            logger.error(f"Error in medical analysis: {e}")
            return {
                "success": False,
                "error": str(e),
                "fallback_analysis": {
                    "medical_summary": "System error occurred. Please consult with your healthcare provider for medical guidance.",
                    "disclaimer": "⚠️ This system is for educational purposes only. Always consult healthcare professionals for medical advice."
                }
            }
    
    def get_treatment_suggestions(self, conditions: List[str], patient_age: Optional[int] = None) -> Dict[str, Any]:
        """
        Get general wellness suggestions (NOT medical treatment) based on conditions
        """
        try:
            conditions_text = ", ".join(conditions) if conditions else "No specific conditions provided"
            
            prompt = f"""Provide general wellness and lifestyle recommendations for someone with these health conditions: {conditions_text}
            
            Patient age: {patient_age if patient_age else 'Not specified'}
            
            IMPORTANT: 
            - Focus ONLY on general wellness, lifestyle, and preventive care suggestions
            - DO NOT provide specific medical treatments or drug recommendations
            - Always emphasize consulting healthcare providers
            - These are educational suggestions only
            
            Format as JSON:
            {{
              "lifestyle_recommendations": ["General lifestyle suggestions"],
              "preventive_care": ["General preventive care tips"],
              "when_to_seek_care": ["Warning signs requiring immediate medical attention"],
              "disclaimer": "Educational disclaimer"
            }}"""
            
            payload = {
                "model": self.model,
                "messages": [{"role": "user", "content": prompt}],
                "temperature": 0.3,
                "max_tokens": 1000
            }
            
            response = requests.post(self.api_url, headers=self.headers, json=payload, timeout=20)
            
            if response.status_code == 200:
                response_data = response.json()
                suggestions_text = response_data['choices'][0]['message']['content']
                
                try:
                    return json.loads(suggestions_text)
                except json.JSONDecodeError:
                    return {
                        "lifestyle_recommendations": ["Maintain a balanced diet and regular exercise as appropriate for your condition"],
                        "preventive_care": ["Regular check-ups with your healthcare provider"],
                        "when_to_seek_care": ["Any worsening of symptoms or new concerning symptoms"],
                        "disclaimer": "These are general wellness suggestions only. Consult your healthcare provider for personalized medical advice."
                    }
            else:
                logger.error(f"OpenRouter API error in suggestions: {response.status_code} - {response.text}")
                return {
                    "error": "Unable to generate suggestions",
                    "error_details": response.text,
                    "disclaimer": "Please consult your healthcare provider for personalized recommendations."
                }
                
        except Exception as e:
            logger.error(f"Error generating treatment suggestions: {e}")
            return {
                "error": "System error occurred",
                "disclaimer": "Please consult your healthcare provider for medical guidance."
            }
    
    def get_available_models(self) -> List[str]:
        """
        Get list of available models from OpenRouter
        """
        try:
            models_url = "https://openrouter.ai/api/v1/models"
            response = requests.get(models_url, headers=self.headers, timeout=10)
            
            if response.status_code == 200:
                models_data = response.json()
                return [model['id'] for model in models_data.get('data', [])]
            else:
                return ["deepseek/deepseek-chat", "anthropic/claude-3-sonnet", "openai/gpt-4-turbo"]
        except Exception as e:
            logger.error(f"Error fetching models: {e}")
            return ["deepseek/deepseek-chat", "anthropic/claude-3-sonnet", "openai/gpt-4-turbo"]
    
    def change_model(self, model_name: str):
        """
        Change the model being used for analysis
        """
        self.model = model_name
        logger.info(f"Switched to model: {model_name}")

# Usage example:
if __name__ == "__main__":
    # Example patient data
    sample_patient_data = {
        "patient_details": {
            "name": "John Doe",
            "age": 45,
            "gender": "Male",
            "birthDate": "1979-05-15"
        },
        "vitals": {
            "height": "175 cm",
            "weight": "80 kg",
            "bmi": 26.1,
            "heart_rate": 72,
            "systolic_bp": 120,
            "diastolic_bp": 80
        },
        "conditions": [
            {
                "code": "Type 2 Diabetes",
                "clinicalStatus": "Active",
                "onsetDate": "2020-03-15"
            }
        ],
        "immunizations": [
            {
                "vaccine": "COVID-19",
                "date": "2023-09-15",
                "status": "Completed"
            }
        ]
    }
    
    # Initialize the medical analysis system
    medical_llm = MedicalAnalysisLLM()
    
    # Get available models
    print("Available models:", medical_llm.get_available_models()[:5])  # Show first 5
    
    # Analyze patient data
    result = medical_llm.analyze_patient_data(sample_patient_data)
    print("\nAnalysis Result:")
    print(json.dumps(result, indent=2))