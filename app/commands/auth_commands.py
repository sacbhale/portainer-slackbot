from .base_command import BaseCommand
from app.auth.auth_handler import auth_handler
from datetime import datetime

class AuthStartCommand(BaseCommand):
    """Start the authentication process"""
    
    def execute(self, args: str, user_id: str):
        try:
            # Check if already authenticated
            if auth_handler.is_user_authenticated(user_id):
                return {"already_authenticated": True}
            
            # Generate auth code
            auth_code = auth_handler.create_auth_code(user_id)
            
            return {
                "success": True,
                "auth_code": auth_code,
                "user_id": user_id
            }
            
        except Exception as e:
            return self.handle_error(f"Failed to start authentication: {str(e)}")
    
    def format_response(self, data):
        if "error" in data:
            return f"❌ {data['error']}"
        
        if data.get("already_authenticated"):
            return "✅ You are already authenticated! Use `/homelab auth status` to check your session."
        
        # This will be sent as a DM with interactive buttons
        return {
            "type": "auth_dm",
            "auth_code": data["auth_code"],
            "user_id": data["user_id"]
        }

class AuthConfirmCommand(BaseCommand):
    """Confirm authentication with code and admin password"""
    
    def execute(self, args: str, user_id: str, username: str = None):
        parts = args.strip().split()
        if len(parts) != 2:
            return self.handle_error("Usage: auth confirm <auth_code> <admin_password>")
        
        auth_code, admin_password = parts
        
        try:
            # Authenticate user
            access_token = auth_handler.authenticate_user(
                user_id, username or "Unknown", auth_code, admin_password
            )
            
            if access_token:
                return {
                    "success": True,
                    "message": "Authentication successful!",
                    "token": access_token
                }
            else:
                return self.handle_error("Authentication failed. Please check your code and password.")
                
        except Exception as e:
            return self.handle_error(f"Authentication error: {str(e)}")
    
    def format_response(self, data):
        if "error" in data:
            return f"❌ {data['error']}"
        
        return f"✅ **Authentication Successful!**\n\nYou can now use all homelab commands. Your session will remain active for 30 days."

class AuthStatusCommand(BaseCommand):
    """Check authentication status"""
    
    def execute(self, args: str, user_id: str):
        try:
            is_authenticated = auth_handler.is_user_authenticated(user_id)
            user_info = auth_handler.get_user_info(user_id)
            
            return {
                "is_authenticated": is_authenticated,
                "user_info": user_info
            }
            
        except Exception as e:
            return self.handle_error(f"Error checking status: {str(e)}")
    
    def format_response(self, data):
        if "error" in data:
            return f"❌ {data['error']}"
        
        if not data["is_authenticated"]:
            return "🔒 **Not Authenticated**\n\nUse `/homelab auth` to start the authentication process."
        
        user_info = data["user_info"]
        if not user_info:
            return "❓ **Authentication Status Unknown**\n\nPlease try authenticating again."
        
        response = "✅ **Authenticated**\n\n"
        response += f"👤 **Username**: {user_info['username']}\n"
        if user_info.get('email'):
            response += f"📧 **Email**: {user_info['email']}\n"
        
        if user_info.get('last_login'):
            response += f"🕐 **Last Login**: {user_info['last_login'].strftime('%Y-%m-%d %H:%M:%S')}\n"
        
        if user_info.get('session_expires'):
            response += f"⏰ **Session Expires**: {user_info['session_expires'].strftime('%Y-%m-%d %H:%M:%S')}\n"
        
        response += f"📅 **Member Since**: {user_info['created_at'].strftime('%Y-%m-%d')}\n"
        
        return response

class AuthLogoutCommand(BaseCommand):
    """Logout and invalidate authentication"""
    
    def execute(self, args: str, user_id: str):
        try:
            if not auth_handler.is_user_authenticated(user_id):
                return {"not_authenticated": True}
            
            success = auth_handler.logout_user(user_id)
            
            if success:
                return {"success": True, "message": "Logged out successfully"}
            else:
                return self.handle_error("Failed to logout")
                
        except Exception as e:
            return self.handle_error(f"Logout error: {str(e)}")
    
    def format_response(self, data):
        if "error" in data:
            return f"❌ {data['error']}"
        
        if data.get("not_authenticated"):
            return "ℹ️ You are not currently authenticated."
        
        return "👋 **Logged Out Successfully**\n\nYour session has been terminated. Use `/homelab auth` to authenticate again."

class AuthWhoAmICommand(BaseCommand):
    """Show current user information"""
    
    def execute(self, args: str, user_id: str):
        try:
            if not auth_handler.is_user_authenticated(user_id):
                return {"not_authenticated": True}
            
            user_info = auth_handler.get_user_info(user_id)
            return {"user_info": user_info}
            
        except Exception as e:
            return self.handle_error(f"Error getting user info: {str(e)}")
    
    def format_response(self, data):
        if "error" in data:
            return f"❌ {data['error']}"
        
        if data.get("not_authenticated"):
            return "🔒 **Not Authenticated**\n\nUse `/homelab auth` to authenticate first."
        
        user_info = data["user_info"]
        if not user_info:
            return "❓ **User Information Not Available**"
        
        response = "👤 **User Information**\n\n"
        response += f"🏷️ **Slack User ID**: `{user_info.get('slack_user_id', 'Unknown')}`\n"
        response += f"👤 **Username**: {user_info['username']}\n"
        
        if user_info.get('email'):
            response += f"📧 **Email**: {user_info['email']}\n"
        
        response += f"🔐 **Authenticated**: {'Yes' if user_info['is_authenticated'] else 'No'}\n"
        
        if user_info.get('last_login'):
            response += f"🕐 **Last Login**: {user_info['last_login'].strftime('%Y-%m-%d %H:%M:%S')}\n"
        
        if user_info.get('session_expires'):
            expires = user_info['session_expires']
            time_left = expires - datetime.utcnow()
            days_left = time_left.days
            response += f"⏰ **Session Expires**: {expires.strftime('%Y-%m-%d %H:%M:%S')} ({days_left} days left)\n"
        
        response += f"📅 **Member Since**: {user_info['created_at'].strftime('%Y-%m-%d')}\n"
        
        return response

