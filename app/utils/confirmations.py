"""
Confirmation utilities for destructive operations
"""
import logging
import time
from typing import Dict, Any, Optional

logger = logging.getLogger(__name__)

# Store pending confirmations in memory (in production, use Redis or database)
pending_confirmations = {}

def create_confirmation_blocks(action: str, container_name: str, current_status: str) -> Dict[str, Any]:
    """Create Slack blocks for confirmation prompt"""
    
    action_emojis = {
        "stop": "🛑",
        "restart": "🔄", 
        "delete": "🗑️"
    }
    
    action_colors = {
        "stop": "danger",
        "restart": "primary",
        "delete": "danger"
    }
    
    emoji = action_emojis.get(action, "⚠️")
    color = action_colors.get(action, "danger")
    
    return {
        "type": "confirmation",
        "action": action,
        "container_name": container_name,
        "blocks": [
            {
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": f"⚠️ *Confirm Container {action.title()}*\n\nAre you sure you want to {action} container `{container_name}`?\n\n📊 Current Status: {current_status}"
                }
            },
            {
                "type": "actions",
                "elements": [
                    {
                        "type": "button",
                        "text": {"type": "plain_text", "text": f"{emoji} Yes, {action.title()} Container"},
                        "action_id": f"confirm_{action}_{container_name}",
                        "style": color
                    },
                    {
                        "type": "button",
                        "text": {"type": "plain_text", "text": "❌ Cancel"},
                        "action_id": "cancel_action"
                    }
                ]
            },
            {
                "type": "context",
                "elements": [
                    {
                        "type": "mrkdwn",
                        "text": f"🔒 This action requires confirmation for safety. Container operations are irreversible."
                    }
                ]
            }
        ]
    }

def store_pending_confirmation(user_id: str, action: str, container_name: str, additional_data: Dict[str, Any] = None):
    """Store a pending confirmation"""
    confirmation_key = f"{user_id}_{action}_{container_name}"
    
    pending_confirmations[confirmation_key] = {
        "user_id": user_id,
        "action": action,
        "container_name": container_name,
        "timestamp": time.time(),
        "additional_data": additional_data or {}
    }
    
    logger.info(f"Stored pending confirmation: {confirmation_key}")

def get_pending_confirmation(user_id: str, action: str, container_name: str) -> Optional[Dict[str, Any]]:
    """Retrieve and remove a pending confirmation"""
    confirmation_key = f"{user_id}_{action}_{container_name}"
    
    if confirmation_key in pending_confirmations:
        confirmation = pending_confirmations.pop(confirmation_key)
        logger.info(f"Retrieved pending confirmation: {confirmation_key}")
        return confirmation
    
    return None

def clear_user_confirmations(user_id: str):
    """Clear all pending confirmations for a user"""
    keys_to_remove = [key for key in pending_confirmations.keys() if key.startswith(f"{user_id}_")]
    
    for key in keys_to_remove:
        del pending_confirmations[key]
    
    logger.info(f"Cleared {len(keys_to_remove)} pending confirmations for user {user_id}")

def is_destructive_action(action: str) -> bool:
    """Check if an action is considered destructive"""
    destructive_actions = ["stop", "restart", "delete", "remove", "kill", "destroy"]
    return action.lower() in destructive_actions

def is_blocked_action(action: str) -> bool:
    """Check if an action is completely blocked"""
    blocked_actions = ["delete", "remove", "rm", "destroy", "kill", "prune"]
    return action.lower() in blocked_actions
