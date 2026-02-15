from datetime import datetime, timedelta
from typing import Optional, Dict, Any
import redis
import json
from passlib.context import CryptContext
from jose import JWTError, jwt
from fastapi import HTTPException, status
import secrets
import logging

logger = logging.getLogger(__name__)

# Configuration
SECRET_KEY = "health-tracker-super-secret-key-change-in-production"
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 480  # 8 hours
REDIS_HOST = "localhost"
REDIS_PORT = 6379  # Changed from 6380 to default 6379
REDIS_PASSWORD = None  # Set to None for local Redis without password

# Password hashing
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# Redis connection
redis_client = None

def get_redis_client():
    """Get Redis client with connection handling"""
    global redis_client
    if redis_client is None:
        try:
            if REDIS_PASSWORD:
                redis_client = redis.Redis(
                    host=REDIS_HOST,
                    port=REDIS_PORT,
                    password=REDIS_PASSWORD,
                    decode_responses=True
                )
            else:
                # For local Redis without password
                redis_client = redis.Redis(
                    host=REDIS_HOST,
                    port=REDIS_PORT,
                    db=0,
                    decode_responses=True
                )
            # Test connection
            redis_client.ping()
            logger.info("Successfully connected to Redis")
        except Exception as e:
            logger.error(f"Redis connection error: {e}")
            redis_client = None
    return redis_client

# Predefined users (in production, use a proper database)
USERS_DB = {
    "admin": {
        "username": "admin",
        "full_name": "Health Admin",
        "email": "admin@healthtracker.com",
        "hashed_password": pwd_context.hash("admin123"),
        "role": "admin"
    },
    "doctor": {
        "username": "doctor",
        "full_name": "Dr. Smith",
        "email": "doctor@healthtracker.com", 
        "hashed_password": pwd_context.hash("doctor123"),
        "role": "doctor"
    },
    "nurse": {
        "username": "nurse",
        "full_name": "Nurse Johnson",
        "email": "nurse@healthtracker.com",
        "hashed_password": pwd_context.hash("nurse123"),
        "role": "nurse"
    }
}

class AuthManager:
    def __init__(self):
        self.redis_client = get_redis_client()
    
    def verify_password(self, plain_password: str, hashed_password: str) -> bool:
        """Verify a password against its hash"""
        return pwd_context.verify(plain_password, hashed_password)
    
    def get_password_hash(self, password: str) -> str:
        """Hash a password"""
        return pwd_context.hash(password)
    
    def authenticate_user(self, username: str, password: str) -> Optional[Dict[str, Any]]:
        """Authenticate user credentials"""
        user = USERS_DB.get(username)
        if not user:
            return None
        if not self.verify_password(password, user["hashed_password"]):
            return None
        return user
    
    def create_access_token(self, data: Dict[str, Any], expires_delta: Optional[timedelta] = None) -> str:
        """Create JWT access token"""
        to_encode = data.copy()
        if expires_delta:
            expire = datetime.utcnow() + expires_delta
        else:
            expire = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
        
        to_encode.update({"exp": expire})
        encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
        return encoded_jwt
    
    def verify_token(self, token: str) -> Optional[Dict[str, Any]]:
        """Verify JWT token and return payload"""
        try:
            payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
            username: str = payload.get("sub")
            if username is None:
                return None
            return payload
        except JWTError:
            return None
    
    def create_session(self, user_data: Dict[str, Any]) -> str:
        """Create user session in Redis"""
        if not self.redis_client:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Session service unavailable"
            )
        
        session_id = secrets.token_urlsafe(32)
        session_data = {
            "username": user_data["username"],
            "full_name": user_data["full_name"],
            "email": user_data["email"],
            "role": user_data["role"],
            "created_at": datetime.utcnow().isoformat(),
            "last_activity": datetime.utcnow().isoformat()
        }
        
        try:
            # Store session with expiration
            self.redis_client.setex(
                f"session:{session_id}",
                timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES),
                json.dumps(session_data)
            )
            return session_id
        except Exception as e:
            logger.error(f"Error creating session: {e}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Could not create session"
            )
    
    def get_session(self, session_id: str) -> Optional[Dict[str, Any]]:
        """Get session data from Redis"""
        if not self.redis_client:
            return None
        
        try:
            session_data = self.redis_client.get(f"session:{session_id}")
            if session_data:
                data = json.loads(session_data)
                # Update last activity
                data["last_activity"] = datetime.utcnow().isoformat()
                self.redis_client.setex(
                    f"session:{session_id}",
                    timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES),
                    json.dumps(data)
                )
                return data
            return None
        except Exception as e:
            logger.error(f"Error getting session: {e}")
            return None
    
    def delete_session(self, session_id: str) -> bool:
        """Delete session from Redis"""
        if not self.redis_client:
            return False
        
        try:
            result = self.redis_client.delete(f"session:{session_id}")
            return result > 0
        except Exception as e:
            logger.error(f"Error deleting session: {e}")
            return False
    
    def get_user_sessions(self, username: str) -> list:
        """Get all active sessions for a user"""
        if not self.redis_client:
            return []
        
        try:
            sessions = []
            for key in self.redis_client.scan_iter(match="session:*"):
                session_data = self.redis_client.get(key)
                if session_data:
                    data = json.loads(session_data)
                    if data.get("username") == username:
                        sessions.append({
                            "session_id": key.replace("session:", ""),
                            "created_at": data.get("created_at"),
                            "last_activity": data.get("last_activity")
                        })
            return sessions
        except Exception as e:
            logger.error(f"Error getting user sessions: {e}")
            return []

# Global auth manager instance
auth_manager = AuthManager()