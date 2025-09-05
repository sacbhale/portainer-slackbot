from functools import wraps
from app.auth.auth_handler import auth_handler
import logging

logger = logging.getLogger(__name__)

def require_auth(func):
    """Decorator to require authentication for commands"""
    @wraps(func)
    def wrapper(ack, command, respond, *args, **kwargs):
        ack()
        
        user_id = command['user_id']
        
        # Check if user is authenticated
        if not auth_handler.is_user_authenticated(user_id):
            logger.info(f"Unauthenticated access attempt by user {user_id}")
            
            # Send authentication required message
            blocks = [
                {
                    "type": "section",
                    "text": {
                        "type": "mrkdwn",
                        "text": "🔒 *Authentication Required*\n\nYou need to authenticate before using homelab commands."
                    }
                },
                {
                    "type": "actions",
                    "elements": [
                        {
                            "type": "button",
                            "text": {"type": "plain_text", "text": "Start Authentication"},
                            "action_id": "start_auth",
                            "style": "primary"
                    }
                    ]
                },
                {
                    "type": "context",
                    "elements": [
                        {
                            "type": "mrkdwn",
                            "text": "Or use: `/homelab auth` to begin authentication"
                        }
                    ]
                }
            ]
            
            respond(blocks=blocks)
            return
        
        # User is authenticated, proceed with command
        return func(ack, command, respond, *args, **kwargs)
    
    return wrapper

def auth_required_message(respond, channel_id=None, user_id=None):
    """Send authentication required message"""
    blocks = [
        {
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": "🔒 *Authentication Required*\n\nYou must authenticate before using homelab commands."
            }
        },
        {
            "type": "divider"
        },
        {
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": "*How to authenticate:*\n1. Use `/homelab auth` to start\n2. Follow the instructions in your DM\n3. Enter the admin password when prompted"
            }
        },
        {
            "type": "actions",
            "elements": [
                {
                    "type": "button",
                    "text": {"type": "plain_text", "text": "🔐 Start Authentication"},
                    "action_id": "start_auth",
                    "style": "primary"
                },
                {
                    "type": "button",
                    "text": {"type": "plain_text", "text": "ℹ️ Help"},
                    "action_id": "auth_help"
                }
            ]
        }
    ]
    
    respond(blocks=blocks)

def check_auth_and_respond(user_id: str, respond_func):
    """Check authentication and send appropriate response"""
    try:
        is_authenticated = auth_handler.is_user_authenticated(user_id)
        logger.info(f"Authentication check for user {user_id}: {is_authenticated}")
        
        if not is_authenticated:
            auth_required_message(respond_func)
            return False
        return True
    except Exception as e:
        logger.error(f"Error checking authentication for user {user_id}: {e}")
        auth_required_message(respond_func)
        return False
