from abc import ABC, abstractmethod
from typing import Dict, Any

class BaseCommand(ABC):
    """Base class for all bot commands"""
    
    @abstractmethod
    def execute(self, args: str, user_id: str) -> Dict[str, Any]:
        """Execute the command and return response data"""
        pass
    
    def format_response(self, data: Dict[str, Any]) -> str:
        """Format the response data into a Slack message"""
        return str(data)
    
    def handle_error(self, error: str) -> Dict[str, Any]:
        """Standard error response format"""
        return {"error": error}
    
    def handle_success(self, message: str, data: Dict[str, Any] = None) -> Dict[str, Any]:
        """Standard success response format"""
        result = {"success": True, "message": message}
        if data:
            result.update(data)
        return result

