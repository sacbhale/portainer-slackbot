import logging
import re
import time
from typing import List, Dict, Any, Optional
from .base_command import BaseCommand
from app.portainer.client import get_portainer_client

logger = logging.getLogger(__name__)


class WebtopCommand(BaseCommand):
    """Special command for managing cloudflared-demo container and extracting tunnel URLs"""
    
    CONTAINER_NAME = "cloudflared-demo"
    URL_PATTERN = r'https://[a-zA-Z0-9\-]+\.trycloudflare\.com'
    MAX_WAIT_TIME = 30  # seconds to wait for URL in logs
    
    def execute(self, args: str, user_id: str):
        """Execute webtop command with optional restart flag"""
        parts = args.strip().split()
        restart_mode = "restart" in [p.lower() for p in parts] if parts else False
        
        client = get_portainer_client()
        
        # Find the cloudflared-demo container
        found_containers = client.find_container_by_name(self.CONTAINER_NAME)
        
        if not found_containers:
            return self.handle_error(f"Container '{self.CONTAINER_NAME}' not found in any active environment.")
        
        # Use the first found container (assuming there's only one cloudflared-demo)
        container = found_containers[0]
        container_id = container['id']
        env_id = container['EnvironmentId']
        env_name = container['EnvironmentName']
        container_state = container.get('state', 'unknown').lower()
        
        logger.info(f"Found {self.CONTAINER_NAME} in environment {env_name} (state: {container_state})")
        
        if restart_mode:
            return self._handle_restart_mode(client, container_id, env_id, env_name, user_id)
        else:
            return self._handle_normal_mode(client, container_id, env_id, env_name, container_state, user_id)
    
    def _handle_normal_mode(self, client, container_id: str, env_id: int, env_name: str, container_state: str, user_id: str):
        """Handle normal webtop mode - start if stopped, get URL if running"""
        
        if container_state == 'running':
            # Container is running, extract URL from logs
            logger.info(f"Container {self.CONTAINER_NAME} is running, extracting URL from logs")
            url = self._extract_url_from_logs(client, container_id, env_id)
            
            if url:
                return self.handle_success(f"Webtop tunnel is active", {
                    "type": "url_found",
                    "url": url,
                    "container_name": self.CONTAINER_NAME,
                    "environment_name": env_name,
                    "action": "retrieved"
                })
            else:
                return self.handle_error(f"Container {self.CONTAINER_NAME} is running but no trycloudflare.com URL found in recent logs. The tunnel might still be starting up.")
        
        else:
            # Container is stopped, start it and wait for URL
            logger.info(f"Container {self.CONTAINER_NAME} is {container_state}, starting it")
            
            start_result = client.start_container(container_id, env_id)
            if not start_result.get("success"):
                return self.handle_error(f"Failed to start {self.CONTAINER_NAME}: {start_result.get('message', 'Unknown error')}")
            
            # Wait for URL to appear in logs
            url = self._wait_for_url_in_logs(client, container_id, env_id)
            
            if url:
                return self.handle_success(f"Webtop tunnel started successfully", {
                    "type": "url_found",
                    "url": url,
                    "container_name": self.CONTAINER_NAME,
                    "environment_name": env_name,
                    "action": "started"
                })
            else:
                return self.handle_error(f"Container {self.CONTAINER_NAME} started but timed out waiting for trycloudflare.com URL. Check the container logs manually.")
    
    def _handle_restart_mode(self, client, container_id: str, env_id: int, env_name: str, user_id: str):
        """Handle restart mode - restart container and wait for new URL"""
        logger.info(f"Restarting {self.CONTAINER_NAME} and waiting for new URL")
        
        # Restart the container
        restart_result = client.restart_container(container_id, env_id)
        if not restart_result.get("success"):
            return self.handle_error(f"Failed to restart {self.CONTAINER_NAME}: {restart_result.get('message', 'Unknown error')}")
        
        # Wait for URL to appear in logs after restart
        url = self._wait_for_url_in_logs(client, container_id, env_id)
        
        if url:
            return self.handle_success(f"Webtop tunnel restarted with new URL", {
                "type": "url_found",
                "url": url,
                "container_name": self.CONTAINER_NAME,
                "environment_name": env_name,
                "action": "restarted"
            })
        else:
            return self.handle_error(f"Container {self.CONTAINER_NAME} restarted but timed out waiting for new trycloudflare.com URL. Check the container logs manually.")
    
    def _extract_url_from_logs(self, client, container_id: str, env_id: int, lines: int = 100) -> Optional[str]:
        """Extract trycloudflare.com URL from container logs"""
        try:
            logs = client.get_container_logs(env_id, container_id, lines=lines)
            if not logs:
                return None
            
            # Search for the URL pattern in logs
            matches = re.findall(self.URL_PATTERN, logs)
            if matches:
                # Return the most recent (last) URL found
                url = matches[-1]
                logger.info(f"Found URL in logs: {url}")
                return url
            
            return None
            
        except Exception as e:
            logger.error(f"Error extracting URL from logs: {e}")
            return None
    
    def _wait_for_url_in_logs(self, client, container_id: str, env_id: int) -> Optional[str]:
        """Wait for trycloudflare.com URL to appear in logs after container start/restart"""
        logger.info(f"Waiting up to {self.MAX_WAIT_TIME} seconds for URL to appear in logs")
        
        start_time = time.time()
        check_interval = 2  # seconds between checks
        
        while time.time() - start_time < self.MAX_WAIT_TIME:
            url = self._extract_url_from_logs(client, container_id, env_id, lines=50)
            if url:
                return url
            
            logger.info(f"URL not found yet, waiting {check_interval} seconds...")
            time.sleep(check_interval)
        
        logger.warning(f"Timed out waiting for URL after {self.MAX_WAIT_TIME} seconds")
        return None
    
    def format_response(self, data: Dict[str, Any]) -> str:
        """Format the webtop command response"""
        if "error" in data:
            return f"❌ {data['error']}"
        
        if data.get("type") == "url_found":
            url = data["url"]
            action = data["action"]
            env_name = data["environment_name"]
            
            if action == "started":
                message = f"🚀 **Webtop tunnel started!**\n\n"
            elif action == "restarted":
                message = f"🔄 **Webtop tunnel restarted with new URL!**\n\n"
            else:  # retrieved
                message = f"🌐 **Webtop tunnel is active!**\n\n"
            
            message += f"**Access URL:** {url}\n"
            message += f"**Environment:** {env_name}\n"
            message += f"**Container:** {self.CONTAINER_NAME}\n\n"
            message += "💡 *Click the URL to access your webtop environment*"
            
            return message
        
        return f"✅ {data.get('message', 'Webtop command completed')}"

