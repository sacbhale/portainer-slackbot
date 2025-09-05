import secrets
import string
from datetime import datetime, timedelta
from typing import Optional, Dict, Any
from jose import JWTError, jwt
from passlib.context import CryptContext
from sqlalchemy.orm import Session
from app.database.models import User, AuthSession, AuthCode
from app.database.connection import get_db_session
from config.settings import AUTH_SECRET_KEY, AUTH_TOKEN_EXPIRY, ADMIN_PASSWORD
import logging

logger = logging.getLogger(__name__)

# Password hashing context
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# JWT settings
ALGORITHM = "HS256"

class AuthenticationError(Exception):
    """Custom authentication exception"""
    pass

class AuthHandler:
    """Handle all authentication operations"""
    
    def __init__(self):
        self.secret_key = AUTH_SECRET_KEY
        self.token_expiry_hours = AUTH_TOKEN_EXPIRY
    
    def generate_auth_code(self) -> str:
        """Generate a 6-digit authentication code"""
        return ''.join(secrets.choice(string.digits) for _ in range(6))
    
    def create_auth_code(self, slack_user_id: str) -> str:
        """Create and store an authentication code"""
        db = get_db_session()
        try:
            # Clean up old codes for this user
            db.query(AuthCode).filter(
                AuthCode.slack_user_id == slack_user_id,
                AuthCode.expires_at < datetime.utcnow()
            ).delete()
            
            # Generate new code
            auth_code = self.generate_auth_code()
            expires_at = datetime.utcnow() + timedelta(minutes=10)
            
            # Store code
            code_obj = AuthCode(
                slack_user_id=slack_user_id,
                auth_code=auth_code,
                expires_at=expires_at
            )
            db.add(code_obj)
            db.commit()
            
            logger.info(f"Created auth code for user {slack_user_id}")
            return auth_code
            
        except Exception as e:
            db.rollback()
            logger.error(f"Error creating auth code: {e}")
            raise
        finally:
            db.close()
    
    def validate_auth_code(self, slack_user_id: str, auth_code: str, admin_password: str) -> bool:
        """Validate authentication code and admin password"""
        db = get_db_session()
        try:
            # Validate admin password
            if admin_password != ADMIN_PASSWORD:
                logger.warning(f"Invalid admin password attempt for user {slack_user_id}")
                return False
            
            # Find and validate auth code
            code_obj = db.query(AuthCode).filter(
                AuthCode.slack_user_id == slack_user_id,
                AuthCode.auth_code == auth_code,
                AuthCode.used == False,
                AuthCode.expires_at > datetime.utcnow()
            ).first()
            
            if not code_obj:
                logger.warning(f"Invalid or expired auth code for user {slack_user_id}")
                return False
            
            # Mark code as used
            code_obj.used = True
            db.commit()
            
            logger.info(f"Successfully validated auth code for user {slack_user_id}")
            return True
            
        except Exception as e:
            db.rollback()
            logger.error(f"Error validating auth code: {e}")
            return False
        finally:
            db.close()
    
    def create_access_token(self, user_id: int, slack_user_id: str) -> str:
        """Create JWT access token"""
        expires_at = datetime.utcnow() + timedelta(hours=self.token_expiry_hours)
        
        payload = {
            "user_id": user_id,
            "slack_user_id": slack_user_id,
            "exp": expires_at,
            "iat": datetime.utcnow(),
            "type": "access"
        }
        
        return jwt.encode(payload, self.secret_key, algorithm=ALGORITHM)
    
    def verify_token(self, token: str) -> Optional[Dict[str, Any]]:
        """Verify and decode JWT token"""
        try:
            payload = jwt.decode(token, self.secret_key, algorithms=[ALGORITHM])
            return payload
        except JWTError as e:
            logger.warning(f"JWT verification failed: {e}")
            return None
    
    def get_or_create_user(self, slack_user_id: str, username: str, email: str = None) -> User:
        """Get existing user or create new one"""
        db = get_db_session()
        try:
            # Try to find existing user
            user = db.query(User).filter(User.slack_user_id == slack_user_id).first()
            
            if not user:
                # Create new user
                user = User(
                    slack_user_id=slack_user_id,
                    username=username,
                    email=email,
                    is_authenticated=False
                )
                db.add(user)
                db.commit()
                db.refresh(user)
                logger.info(f"Created new user: {slack_user_id}")
            else:
                # Update username if changed
                if user.username != username:
                    user.username = username
                    db.commit()
            
            return user
            
        except Exception as e:
            db.rollback()
            logger.error(f"Error getting/creating user: {e}")
            raise
        finally:
            db.close()
    
    def authenticate_user(self, slack_user_id: str, username: str, auth_code: str, admin_password: str) -> Optional[str]:
        """Complete authentication process"""
        try:
            # Validate auth code and admin password
            if not self.validate_auth_code(slack_user_id, auth_code, admin_password):
                return None
            
            # Use single database session for entire process
            db = get_db_session()
            try:
                # Get or create user in this session
                user = db.query(User).filter(User.slack_user_id == slack_user_id).first()
                
                if not user:
                    # Create new user
                    user = User(
                        slack_user_id=slack_user_id,
                        username=username,
                        is_authenticated=False
                    )
                    db.add(user)
                    db.flush()  # Get the user ID without committing
                    logger.info(f"Created new user: {slack_user_id}")
                else:
                    # Update username if changed
                    if user.username != username:
                        user.username = username
                
                # Clean up old sessions
                db.query(AuthSession).filter(
                    AuthSession.user_id == user.id,
                    AuthSession.expires_at < datetime.utcnow()
                ).delete()
                
                # Create access token
                access_token = self.create_access_token(user.id, slack_user_id)
                
                # Store session
                session = AuthSession(
                    user_id=user.id,
                    session_token=access_token,
                    expires_at=datetime.utcnow() + timedelta(hours=self.token_expiry_hours)
                )
                db.add(session)
                
                # Update user authentication status
                user.is_authenticated = True
                user.last_login = datetime.utcnow()
                user.failed_attempts = 0
                
                # Commit all changes
                db.commit()
                
                # Verify the user was saved correctly
                db.refresh(user)
                logger.info(f"After commit - User saved: True, Authenticated: {user.is_authenticated}")
                
                logger.info(f"User {slack_user_id} authenticated successfully")
                return access_token
                
            except Exception as e:
                db.rollback()
                logger.error(f"Database error during authentication: {e}")
                raise
            finally:
                db.close()
                
        except Exception as e:
            logger.error(f"Error authenticating user: {e}")
            return None
    
    def is_user_authenticated(self, slack_user_id: str) -> bool:
        """Check if user has valid authentication"""
        db = get_db_session()
        try:
            # First, check if user exists at all
            all_users = db.query(User).filter(User.slack_user_id == slack_user_id).all()
            logger.info(f"Auth check - Total users with ID {slack_user_id}: {len(all_users)}")
            
            if all_users:
                for u in all_users:
                    logger.info(f"User {slack_user_id} - ID: {u.id}, Authenticated: {u.is_authenticated}, Last login: {u.last_login}")
            
            user = db.query(User).filter(
                User.slack_user_id == slack_user_id,
                User.is_authenticated == True
            ).first()
            
            logger.info(f"Auth check - Authenticated user found: {user is not None}, User ID: {slack_user_id}")
            
            if not user:
                logger.info(f"No authenticated user found for {slack_user_id}")
                return False
            
            # Check for valid session
            sessions = db.query(AuthSession).filter(AuthSession.user_id == user.id).all()
            logger.info(f"Auth check - Total sessions for user: {len(sessions)}")
            
            for s in sessions:
                logger.info(f"Session - Active: {s.is_active}, Expires: {s.expires_at}, Now: {datetime.utcnow()}")
            
            session = db.query(AuthSession).filter(
                AuthSession.user_id == user.id,
                AuthSession.is_active == True,
                AuthSession.expires_at > datetime.utcnow()
            ).first()
            
            logger.info(f"Auth check - Valid session found: {session is not None}")
            
            if session:
                # Update last used
                session.last_used = datetime.utcnow()
                db.commit()
                logger.info(f"User {slack_user_id} authentication confirmed")
                return True
            else:
                logger.info(f"No valid session found for user {slack_user_id}")
            
            return False
            
        except Exception as e:
            logger.error(f"Error checking authentication: {e}")
            return False
        finally:
            db.close()
    
    def logout_user(self, slack_user_id: str) -> bool:
        """Logout user and invalidate sessions"""
        db = get_db_session()
        try:
            user = db.query(User).filter(User.slack_user_id == slack_user_id).first()
            if not user:
                return False
            
            # Deactivate all sessions
            db.query(AuthSession).filter(AuthSession.user_id == user.id).update({
                "is_active": False
            })
            
            # Update user
            user.is_authenticated = False
            
            db.commit()
            logger.info(f"User {slack_user_id} logged out")
            return True
            
        except Exception as e:
            db.rollback()
            logger.error(f"Error logging out user: {e}")
            return False
        finally:
            db.close()
    
    def get_user_info(self, slack_user_id: str) -> Optional[Dict[str, Any]]:
        """Get user information"""
        db = get_db_session()
        try:
            user = db.query(User).filter(User.slack_user_id == slack_user_id).first()
            if not user:
                return None
            
            # Get active session info
            session = db.query(AuthSession).filter(
                AuthSession.user_id == user.id,
                AuthSession.is_active == True,
                AuthSession.expires_at > datetime.utcnow()
            ).first()
            
            return {
                "username": user.username,
                "email": user.email,
                "is_authenticated": user.is_authenticated,
                "last_login": user.last_login,
                "session_expires": session.expires_at if session else None,
                "created_at": user.created_at
            }
            
        except Exception as e:
            logger.error(f"Error getting user info: {e}")
            return None
        finally:
            db.close()

# Global auth handler instance
auth_handler = AuthHandler()
