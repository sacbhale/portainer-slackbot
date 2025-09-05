"""
Multi-Environment Portainer API Client
Handles connections to multiple Docker environments through Portainer
"""
import logging
import requests
from typing import Dict, List, Optional, Any
from config.settings import PORTAINER_API_URL, PORTAINER_API_KEY

logger = logging.getLogger(__name__)


class PortainerClient:
    """Client for interacting with Portainer API across multiple environments"""
    
    def __init__(self, api_url: str = None, api_key: str = None):
        self.api_url = api_url or PORTAINER_API_URL
        self.api_key = api_key or PORTAINER_API_KEY
        self.base_url = f"{self.api_url}/api"
        self.headers = {
            "X-API-Key": self.api_key,
            "Content-Type": "application/json"
        }
        self._environments_cache = None
        
    def _make_request(self, endpoint: str, method: str = "GET", params: Dict = None) -> Optional[Dict]:
        """Make a request to the Portainer API"""
        try:
            url = f"{self.base_url}/{endpoint.lstrip('/')}"
            logger.info(f"Making {method} request to: {url}")
            
            response = requests.request(
                method=method,
                url=url,
                headers=self.headers,
                params=params,
                timeout=30
            )
            
            if response.status_code == 200:
                return response.json()
            else:
                logger.error(f"API request failed: {response.status_code} - {response.text}")
                return None
                
        except requests.exceptions.RequestException as e:
            logger.error(f"Request exception: {e}")
            return None
    
    def _make_docker_request(self, endpoint: str, method: str = "GET", params: Dict = None):
        """Make a request to Docker API through Portainer (can return JSON or text)"""
        try:
            url = f"{self.base_url}/{endpoint.lstrip('/')}"
            logger.info(f"Making Docker {method} request to: {url}")
            
            response = requests.request(
                method=method,
                url=url,
                headers=self.headers,
                params=params,
                timeout=30
            )
            
            if response.status_code == 200:
                # Try to parse as JSON first, fallback to text
                try:
                    return response.json()
                except:
                    return response.text
            else:
                logger.error(f"Docker API request failed: {response.status_code} - {response.text}")
                return None
                
        except requests.exceptions.RequestException as e:
            logger.error(f"Docker API request exception: {e}")
            return None
    
    def _discover_environments(self, force_refresh: bool = False) -> List[Dict]:
        """Discover all available environments"""
        if self._environments_cache is None or force_refresh:
            if force_refresh:
                logger.info("Force refreshing Portainer environments cache...")
            else:
                logger.info("Discovering Portainer environments...")
            
            environments = self._make_request("endpoints")
            if environments:
                self._environments_cache = environments
                logger.info(f"Found {len(environments)} environments")
            else:
                self._environments_cache = []
                logger.warning("No environments found or API call failed")
        
        return self._environments_cache
    
    def refresh_cache(self) -> None:
        """Force refresh the environments cache"""
        logger.info("Manually refreshing Portainer environments cache...")
        self._environments_cache = None
        self._discover_environments(force_refresh=True)
    
    def get_environments(self, force_refresh: bool = False) -> List[Dict]:
        """Get all environments with their status"""
        environments = self._discover_environments(force_refresh=force_refresh)
        return [
            {
                "id": env["Id"],
                "name": env["Name"],
                "type": "Docker" if env["Type"] == 1 else "Agent",
                "url": env["URL"],
                "status": "Online" if env["Status"] == 1 else "Offline",
                "swarm": env.get("Snapshots", [{}])[0].get("Swarm", False) if env.get("Snapshots") else False
            }
            for env in environments
        ]
    
    def get_environment_status(self, env_id: int) -> Dict:
        """Get detailed status of a specific environment"""
        environments = self._discover_environments()
        env = next((e for e in environments if e["Id"] == env_id), None)
        
        if not env:
            return {"error": f"Environment {env_id} not found"}
        
        status = {
            "id": env["Id"],
            "name": env["Name"],
            "status": "Online" if env["Status"] == 1 else "Offline",
            "type": "Docker" if env["Type"] == 1 else "Agent",
            "url": env["URL"]
        }
        
        # Add snapshot data if available
        if env.get("Snapshots") and len(env["Snapshots"]) > 0:
            snapshot = env["Snapshots"][0]
            status.update({
                "containers_total": snapshot.get("ContainerCount", 0),
                "containers_running": snapshot.get("RunningContainerCount", 0),
                "containers_stopped": snapshot.get("StoppedContainerCount", 0),
                "images": snapshot.get("ImageCount", 0),
                "volumes": snapshot.get("VolumeCount", 0),
                "stacks": snapshot.get("StackCount", 0),
                "swarm": snapshot.get("Swarm", False),
                "docker_version": snapshot.get("DockerVersion", "Unknown")
            })
        
        return status
    
    def list_containers_all_environments(self) -> Dict[str, List[Dict]]:
        """List containers from all online environments"""
        environments = self.get_environments()
        all_containers = {}
        
        for env in environments:
            if env["status"] == "Online":
                containers = self.list_containers_by_environment(env["id"])
                all_containers[env["name"]] = containers
            else:
                all_containers[env["name"]] = []
        
        return all_containers
    
    def list_containers_by_environment(self, env_id: int) -> List[Dict]:
        """List containers for a specific environment"""
        try:
            containers_data = self._make_request(f"endpoints/{env_id}/docker/containers/json?all=true")
            
            if not containers_data:
                return []
            
            containers = []
            for container in containers_data:
                containers.append({
                    "id": container["Id"][:12],
                    "name": container["Names"][0].lstrip("/"),
                    "image": container["Image"],
                    "status": container["Status"],
                    "state": container["State"],
                    "ports": self._format_ports(container.get("Ports", [])),
                    "created": container["Created"],
                    "labels": container.get("Labels", {})
                })
            
            return containers
            
        except Exception as e:
            logger.error(f"Error listing containers for environment {env_id}: {e}")
            return []
    
    def find_container_by_name(self, container_name: str) -> List[Dict]:
        """Find containers by name across all environments"""
        results = []
        environments = self.get_environments()
        
        for env in environments:
            if env["status"] == "Online":
                containers = self.list_containers_by_environment(env["id"])
                matches = [c for c in containers if container_name.lower() in c["name"].lower()]
                
                for match in matches:
                    match["EnvironmentName"] = env["name"]
                    match["EnvironmentId"] = env["id"]
                    results.append(match)
        
        return results
    
    def get_container_details(self, env_id: int, container_id: str) -> Optional[Dict]:
        """Get detailed information about a specific container"""
        try:
            container_data = self._make_request(f"endpoints/{env_id}/docker/containers/{container_id}/json")
            
            if not container_data:
                return None
            
            return {
                "id": container_data["Id"][:12],
                "name": container_data["Name"].lstrip("/"),
                "image": container_data["Config"]["Image"],
                "status": container_data["State"]["Status"],
                "running": container_data["State"]["Running"],
                "created": container_data["Created"],
                "started": container_data["State"].get("StartedAt", ""),
                "ports": self._format_ports(container_data["NetworkSettings"].get("Ports", {})),
                "environment_vars": container_data["Config"].get("Env", []),
                "mounts": [
                    {
                        "source": mount.get("Source", ""),
                        "destination": mount.get("Destination", ""),
                        "type": mount.get("Type", ""),
                        "read_only": not mount.get("RW", True)
                    }
                    for mount in container_data.get("Mounts", [])
                ]
            }
            
        except Exception as e:
            logger.error(f"Error getting container details: {e}")
            return None
    
    def get_container_logs(self, env_id: int, container_id: str, lines: int = 100) -> str:
        """Get logs for a specific container (READ-ONLY)"""
        try:
            # Note: This is a read-only operation
            logs_data = self._make_request(
                f"endpoints/{env_id}/docker/containers/{container_id}/logs",
                params={"stdout": "true", "stderr": "true", "tail": str(lines)}
            )
            
            if logs_data:
                return logs_data
            else:
                return "No logs available or container not found"
                
        except Exception as e:
            logger.error(f"Error getting container logs: {e}")
            return f"Error retrieving logs: {str(e)}"
    
    def start_container(self, container_id: str, env_id: int) -> Dict[str, Any]:
        """Start a container"""
        try:
            logger.info(f"Starting container {container_id} in environment {env_id}")
            
            url = f"{self.base_url}/endpoints/{env_id}/docker/containers/{container_id}/start"
            
            raw_response = requests.post(
                url,
                headers=self.headers,
                timeout=30
            )
            
            logger.info(f"Container start API response: {raw_response.status_code}")
            if raw_response.status_code == 204:
                logger.info(f"Successfully started container {container_id}")
                return {"success": True, "status": "started", "message": "Container started successfully"}
            elif raw_response.status_code == 304:
                logger.info(f"Container {container_id} was already running")
                return {"success": True, "status": "already_running", "message": "Container was already running"}
            else:
                logger.error(f"Failed to start container {container_id}: {raw_response.status_code} - {raw_response.text}")
                return {"success": False, "status": "error", "message": f"Failed to start container: {raw_response.status_code} - {raw_response.text}"}
                
        except Exception as e:
            logger.error(f"Error starting container {container_id}: {e}")
            return {"success": False, "status": "error", "message": f"Error starting container: {str(e)}"}

    def restart_container(self, container_id: str, env_id: int) -> Dict[str, Any]:
        """Restart a container"""
        try:
            logger.info(f"Restarting container {container_id} in environment {env_id}")
            
            url = f"{self.base_url}/endpoints/{env_id}/docker/containers/{container_id}/restart"
            
            raw_response = requests.post(
                url,
                headers=self.headers,
                timeout=30
            )
            
            logger.info(f"Container restart API response: {raw_response.status_code}")
            if raw_response.status_code == 204:
                logger.info(f"Successfully restarted container {container_id}")
                return {"success": True, "status": "restarted", "message": "Container restarted successfully"}
            else:
                logger.error(f"Failed to restart container {container_id}: {raw_response.status_code} - {raw_response.text}")
                return {"success": False, "status": "error", "message": f"Failed to restart container: {raw_response.status_code} - {raw_response.text}"}
                
        except Exception as e:
            logger.error(f"Error restarting container {container_id}: {e}")
            return {"success": False, "status": "error", "message": f"Error restarting container: {str(e)}"}

    def list_stacks_all_environments(self) -> Dict[str, List[Dict]]:
        """List stacks from all environments"""
        environments = self.get_environments()
        all_stacks = {}
        
        for env in environments:
            if env["status"] == "Online":
                stacks = self.list_stacks_by_environment(env["id"])
                all_stacks[env["name"]] = stacks
            else:
                all_stacks[env["name"]] = []
        
        return all_stacks
    
    def list_stacks_by_environment(self, env_id: int) -> List[Dict]:
        """List stacks for a specific environment"""
        try:
            # Try different stack endpoints as the API might vary
            endpoints_to_try = [
                f"stacks?endpointId={env_id}",  # Global stacks endpoint with filter
                f"endpoints/{env_id}/stacks",   # Environment-specific endpoint
                "stacks",  # Global endpoint (we'll filter manually)
            ]
            
            stacks_data = None
            used_endpoint = None
            for endpoint in endpoints_to_try:
                stacks_data = self._make_request(endpoint)
                if stacks_data is not None:
                    used_endpoint = endpoint
                    break
            
            if not stacks_data:
                logger.info(f"No stacks API response for environment {env_id}")
                return []
            
            # If we used the global stacks endpoint, filter by EndpointId
            if used_endpoint == "stacks":
                logger.info(f"Filtering {len(stacks_data)} global stacks for environment {env_id}")
                stacks_data = [s for s in stacks_data if s.get("EndpointId") == env_id]
                logger.info(f"Found {len(stacks_data)} stacks for environment {env_id}")
            
            stacks = []
            for stack in stacks_data:
                # Double-check the environment ID to ensure we're not getting cross-environment data
                if stack.get("EndpointId") == env_id:
                    stacks.append({
                        "id": stack["Id"],
                        "name": stack["Name"],
                        "status": "Active" if stack.get("Status") == 1 else "Inactive",
                        "type": "Compose" if stack["Type"] == 2 else "Swarm",
                        "created": stack.get("CreationDate", ""),
                        "updated": stack.get("UpdateDate", ""),
                        "endpoint_id": stack.get("EndpointId")
                    })
            
            logger.info(f"Returning {len(stacks)} stacks for environment {env_id}")
            return stacks
            
        except Exception as e:
            logger.error(f"Error listing stacks for environment {env_id}: {e}")
            return []
    
    def find_stack_by_name(self, stack_name: str) -> List[Dict]:
        """Find stacks by name across all environments"""
        results = []
        environments = self.get_environments()
        
        for env in environments:
            if env["status"] == "Online":
                stacks = self.list_stacks_by_environment(env["id"])
                matches = [s for s in stacks if stack_name.lower() in s["name"].lower()]
                
                for match in matches:
                    match["environment"] = env["name"]
                    match["environment_id"] = env["id"]
                    results.append(match)
        
        return results
    
    def get_stack_details(self, env_id: int, stack_id: int) -> Optional[Dict]:
        """Get detailed information about a specific stack"""
        try:
            stack_data = self._make_request(f"endpoints/{env_id}/stacks/{stack_id}")
            
            if not stack_data:
                return None
            
            return {
                "id": stack_data["Id"],
                "name": stack_data["Name"],
                "status": "Active" if stack_data.get("Status") == 1 else "Inactive",
                "type": "Compose" if stack_data["Type"] == 2 else "Swarm",
                "created": stack_data.get("CreationDate", ""),
                "updated": stack_data.get("UpdateDate", ""),
                "env_file": stack_data.get("Env", []),
                "compose_file": stack_data.get("EntryPoint", "")
            }
            
        except Exception as e:
            logger.error(f"Error getting stack details: {e}")
            return None
    
    def get_system_info_all_environments(self) -> Dict[str, Dict]:
        """Get system information from all environments"""
        environments = self.get_environments()
        all_info = {}
        
        for env in environments:
            if env["status"] == "Online":
                system_info = self.get_system_info(env["id"])
                all_info[env["name"]] = system_info
            else:
                all_info[env["name"]] = {"status": "Offline", "error": "Environment not accessible"}
        
        return all_info
    
    def get_system_info(self, env_id: int) -> Dict:
        """Get system information for a specific environment"""
        try:
            system_data = self._make_request(f"endpoints/{env_id}/docker/system/info")
            
            if not system_data:
                return {"error": "Unable to fetch system information"}
            
            return {
                "name": system_data.get("Name", "Unknown"),
                "docker_version": system_data.get("ServerVersion", "Unknown"),
                "os": system_data.get("OperatingSystem", "Unknown"),
                "architecture": system_data.get("Architecture", "Unknown"),
                "cpus": system_data.get("NCPU", 0),
                "memory_gb": round(system_data.get("MemTotal", 0) / (1024**3), 2),
                "containers": system_data.get("Containers", 0),
                "containers_running": system_data.get("ContainersRunning", 0),
                "containers_stopped": system_data.get("ContainersStopped", 0),
                "images": system_data.get("Images", 0),
                "kernel_version": system_data.get("KernelVersion", "Unknown")
            }
            
        except Exception as e:
            logger.error(f"Error getting system info for environment {env_id}: {e}")
            return {"error": f"Failed to get system info: {str(e)}"}
    
    def _format_ports(self, ports) -> str:
        """Format container ports for display"""
        if not ports:
            return "No ports"
        
        if isinstance(ports, list):
            # Format from container list API
            port_strings = []
            for port in ports:
                if port.get("PublicPort"):
                    port_strings.append(f"{port['PublicPort']}:{port['PrivatePort']}")
                else:
                    port_strings.append(f"{port['PrivatePort']}")
            return ", ".join(port_strings) if port_strings else "No exposed ports"
        
        elif isinstance(ports, dict):
            # Format from container inspect API
            port_strings = []
            for container_port, host_bindings in ports.items():
                if host_bindings:
                    for binding in host_bindings:
                        port_strings.append(f"{binding['HostPort']}:{container_port}")
                else:
                    port_strings.append(container_port)
            return ", ".join(port_strings) if port_strings else "No exposed ports"
        
        return "Unknown port format"
    
    def get_container_logs(self, env_id: int, container_id: str, lines: int = 50) -> str:
        """Get raw logs for a specific container"""
        try:
            # Docker API returns logs as raw text
            logs = self._make_docker_request(
                f"endpoints/{env_id}/docker/containers/{container_id}/logs",
                params={"tail": str(lines), "stdout": "1", "stderr": "1"}
            )
            return logs if logs else ""
        except Exception as e:
            logger.error(f"Error getting container logs: {e}")
            return f"Error retrieving logs: {str(e)}"
    
    def get_enhanced_container_logs(self, env_id: int, container_id: str, lines: int = 100, 
                                   since: str = None, filter_term: str = None, 
                                   log_level: str = None) -> Dict[str, Any]:
        """Get enhanced container logs with filtering options"""
        try:
            # Build query parameters
            params = {
                "tail": str(lines),
                "stdout": "1",
                "stderr": "1",
                "timestamps": "1"
            }
            
            if since:
                # Convert since parameter to seconds
                if since.endswith('h'):
                    seconds = int(since[:-1]) * 3600
                elif since.endswith('m'):
                    seconds = int(since[:-1]) * 60
                elif since.endswith('s'):
                    seconds = int(since[:-1])
                else:
                    seconds = int(since)  # Assume seconds if no unit
                
                params["since"] = str(seconds)
            
            # Get raw logs
            logs_response = self._make_docker_request(
                f"endpoints/{env_id}/docker/containers/{container_id}/logs",
                params=params
            )
            
            if not logs_response:
                return {"logs": "", "total_lines": 0, "filtered_lines": 0}
            
            # The logs come back as raw text, need to process
            raw_logs = logs_response if isinstance(logs_response, str) else str(logs_response)
            
            # Split into lines and process
            lines_list = raw_logs.split('\n')
            total_lines = len(lines_list)
            
            # Apply filtering
            filtered_lines = lines_list
            
            if filter_term:
                filtered_lines = [line for line in filtered_lines if filter_term in line.lower()]
            
            if log_level:
                level_patterns = {
                    'ERROR': ['error', 'err', 'fatal', 'exception'],
                    'WARN': ['warn', 'warning'],
                    'INFO': ['info'],
                    'DEBUG': ['debug', 'trace']
                }
                
                patterns = level_patterns.get(log_level.upper(), [log_level.lower()])
                filtered_lines = [line for line in filtered_lines 
                                if any(pattern in line.lower() for pattern in patterns)]
            
            # Limit final output
            if len(filtered_lines) > lines:
                filtered_lines = filtered_lines[-lines:]
            
            return {
                "logs": '\n'.join(filtered_lines),
                "total_lines": total_lines,
                "filtered_lines": len(filtered_lines)
            }
            
        except Exception as e:
            logger.error(f"Error getting enhanced logs: {e}")
            return {"logs": f"Error retrieving logs: {str(e)}", "total_lines": 0, "filtered_lines": 0}
    
    def get_container_stats(self, env_id: int, container_id: str) -> Dict[str, Any]:
        """Get real-time container statistics"""
        try:
            # Get container stats from Docker API
            stats_response = self._make_docker_request(
                f"endpoints/{env_id}/docker/containers/{container_id}/stats",
                params={"stream": "false"}  # Get one-time stats, not streaming
            )
            
            if not stats_response:
                return {}
            
            # Process Docker stats into our format
            stats = {}
            
            # CPU usage calculation
            if "cpu_stats" in stats_response and "precpu_stats" in stats_response:
                cpu_stats = stats_response["cpu_stats"]
                precpu_stats = stats_response["precpu_stats"]
                
                cpu_delta = cpu_stats["cpu_usage"]["total_usage"] - precpu_stats["cpu_usage"]["total_usage"]
                system_delta = cpu_stats["system_cpu_usage"] - precpu_stats["system_cpu_usage"]
                
                if system_delta > 0:
                    cpu_percent = (cpu_delta / system_delta) * len(cpu_stats["cpu_usage"]["percpu_usage"]) * 100.0
                    stats["cpu_percent"] = round(cpu_percent, 2)
                else:
                    stats["cpu_percent"] = 0.0
            
            # Memory usage
            if "memory_stats" in stats_response:
                memory_stats = stats_response["memory_stats"]
                stats["memory_usage"] = memory_stats.get("usage", 0)
                stats["memory_limit"] = memory_stats.get("limit", 0)
            
            # Network I/O
            if "networks" in stats_response:
                total_rx = 0
                total_tx = 0
                for interface, net_stats in stats_response["networks"].items():
                    total_rx += net_stats.get("rx_bytes", 0)
                    total_tx += net_stats.get("tx_bytes", 0)
                stats["network_rx"] = total_rx
                stats["network_tx"] = total_tx
            
            # Block I/O
            if "blkio_stats" in stats_response:
                blkio_stats = stats_response["blkio_stats"]
                if "io_service_bytes_recursive" in blkio_stats:
                    read_bytes = 0
                    write_bytes = 0
                    for entry in blkio_stats["io_service_bytes_recursive"]:
                        if entry["op"] == "Read":
                            read_bytes += entry["value"]
                        elif entry["op"] == "Write":
                            write_bytes += entry["value"]
                    stats["block_read"] = read_bytes
                    stats["block_write"] = write_bytes
            
            # PIDs
            if "pids_stats" in stats_response:
                stats["pids"] = stats_response["pids_stats"].get("current", 0)
            
            return stats
            
        except Exception as e:
            logger.error(f"Error getting container stats: {e}")
            return {}
    
    def get_system_info(self, env_id: int) -> Dict[str, Any]:
        """Get system information for an environment"""
        try:
            # Get Docker system info - use the correct Docker API endpoint
            system_response = self._make_docker_request(f"endpoints/{env_id}/docker/info")
            
            if not system_response:
                logger.warning(f"No system response for environment {env_id}")
                return {}
            
            # Debug logging removed - field mappings now fixed
            
            info = {}
            
            # Basic system info - use correct field names from Docker API
            info["os"] = system_response.get("OperatingSystem", "Unknown")  # Fixed: was "Os"
            info["architecture"] = system_response.get("Architecture", "Unknown") 
            info["cpus"] = system_response.get("NCPU", 0)
            info["memory_gb"] = round(system_response.get("MemTotal", 0) / (1024**3), 2)
            info["docker_version"] = system_response.get("ServerVersion", "Unknown")
            info["docker_root_dir"] = system_response.get("DockerRootDir", "Unknown")
            info["kernel_version"] = system_response.get("KernelVersion", "Unknown")
            info["cgroup_driver"] = system_response.get("CgroupDriver", "Unknown")
            
            # Container counts
            info["containers"] = system_response.get("Containers", 0)
            info["containers_running"] = system_response.get("ContainersRunning", 0)
            info["containers_paused"] = system_response.get("ContainersPaused", 0)
            info["containers_stopped"] = system_response.get("ContainersStopped", 0)
            info["images"] = system_response.get("Images", 0)
            
            return info
           
        except Exception as e:
            logger.error(f"Error getting system info: {e}")
            return {}

    def get_system_usage(self, env_id: int) -> Dict[str, Any]:
        """Get actual system resource usage (memory, disk, etc.)"""
        try:
            usage_info = {}
            
            # Try to get system disk usage
            disk_response = self._make_docker_request(f"endpoints/{env_id}/docker/system/df")
            if disk_response:
                usage_info["disk"] = disk_response
            
            # Get memory usage by summing all container usage
            containers = self.list_containers_by_environment(env_id)
            total_container_memory = 0
            container_count = 0
            
            for container in containers:
                if container.get("state") == "running":
                    stats = self.get_container_stats(env_id, container["id"])
                    if stats.get("memory_usage"):
                        total_container_memory += stats["memory_usage"]
                        container_count += 1
            
            usage_info["container_memory_total"] = total_container_memory
            usage_info["running_containers"] = container_count
            
            # Get system info to calculate free memory estimate
            system_info = self.get_system_info(env_id)
            if system_info.get("memory_gb"):
                total_memory_bytes = system_info["memory_gb"] * (1024**3)
                estimated_free_memory = total_memory_bytes - total_container_memory
                usage_info["total_memory_bytes"] = total_memory_bytes
                usage_info["estimated_free_memory_bytes"] = max(0, estimated_free_memory)
                usage_info["memory_utilization_percent"] = round((total_container_memory / total_memory_bytes) * 100, 2) if total_memory_bytes > 0 else 0
            
            return usage_info
            
        except Exception as e:
            logger.error(f"Error getting system usage for environment {env_id}: {e}")
            return {}


# Global client instance
portainer_client = None


def get_portainer_client() -> PortainerClient:
    """Get or create the global Portainer client instance"""
    global portainer_client
    if portainer_client is None:
        portainer_client = PortainerClient()
    return portainer_client
