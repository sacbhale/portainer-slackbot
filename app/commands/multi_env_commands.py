"""
Multi-Environment Portainer Commands
New commands for managing multiple environments
"""
import logging
from .base_command import BaseCommand
from app.portainer.client import get_portainer_client

logger = logging.getLogger(__name__)


class EnvironmentsCommand(BaseCommand):
    """List all Portainer environments with their status"""

    def execute(self, args: str, user_id: str):
        try:
            client = get_portainer_client()
            
            # Check if user wants to refresh the cache
            force_refresh = "refresh" in args.lower() or "reload" in args.lower()
            
            environments = client.get_environments(force_refresh=force_refresh)
            
            if not environments:
                return self.handle_error("No environments found or API connection failed")
            
            refresh_note = " (refreshed from API)" if force_refresh else " (cached)"
            
            return self.handle_success("Environments retrieved successfully" + refresh_note, {
                "environments": environments,
                "total": len(environments),
                "online": len([e for e in environments if e["status"] == "Online"]),
                "offline": len([e for e in environments if e["status"] == "Offline"]),
                "refreshed": force_refresh
            })
            
        except Exception as e:
            logger.error(f"Error listing environments: {e}")
            return self.handle_error(f"Failed to retrieve environments: {str(e)}")

    def format_response(self, data):
        if "error" in data:
            return f"❌ {data['error']}"

        environments = data["environments"]
        total = data["total"]
        online = data["online"]
        offline = data["offline"]
        refreshed = data.get("refreshed", False)

        refresh_text = "Fresh data" if refreshed else "Cached data"
        
        response = f"**Homelab Environments** ({online} online, {offline} offline)\n"
        response += f"_{refresh_text} • Use `refresh` to update_\n\n"
        
        for env in environments:
            status_icon = "🟢" if env["status"] == "Online" else "🔴"
            swarm_note = " (Swarm)" if env.get("swarm") else ""
            
            response += f"{status_icon} **{env['name']}** - {env['type']}{swarm_note}\n"
            response += f"   Status: {env['status']}\n"
            response += f"   URL: `{env['url']}`\n\n"
        
        return response


class RefreshCommand(BaseCommand):
    """Refresh the Portainer environments cache"""

    def execute(self, args: str, user_id: str):
        try:
            client = get_portainer_client()
            client.refresh_cache()
            
            # Get fresh environments data
            environments = client.get_environments()
            
            return self.handle_success("Cache refreshed successfully", {
                "total": len(environments),
                "online": len([e for e in environments if e["status"] == "Online"]),
                "offline": len([e for e in environments if e["status"] == "Offline"])
            })
            
        except Exception as e:
            logger.error(f"Error refreshing cache: {e}")
            return self.handle_error(f"Failed to refresh cache: {str(e)}")

    def format_response(self, data):
        if "error" in data:
            return f"❌ {data['error']}"

        total = data["total"]
        online = data["online"]
        offline = data["offline"]

        return f"**Cache Refreshed**\n\nUpdated data for {total} environments ({online} online, {offline} offline)\n\n_All subsequent commands will use fresh data until next refresh_"


class TreeCommand(BaseCommand):
    """Display a tree view of all environments, stacks, and containers"""

    def execute(self, args: str, user_id: str):
        try:
            client = get_portainer_client()
            
            # Get all data
            environments = client.get_environments()
            all_stacks = client.list_stacks_all_environments()  # Returns Dict[env_name, List[Dict]]
            all_containers = client.list_containers_all_environments()  # Returns Dict[env_name, List[Dict]]
            
            # Organize data by environment
            tree_data = {}
            total_stacks = 0
            total_containers = 0
            
            for env in environments:
                env_name = env['name']
                env_id = env['id']
                env_status = env['status']
                
                logger.info(f"Processing environment: {env_name} (ID: {env_id})")
                
                # Get stacks for this specific environment
                env_stacks = all_stacks.get(env_name, [])
                total_stacks += len(env_stacks)
                logger.info(f"Found {len(env_stacks)} Portainer stacks in {env_name}")
                
                # Get containers for this specific environment
                env_containers = all_containers.get(env_name, [])
                total_containers += len(env_containers)
                logger.info(f"Found {len(env_containers)} containers in {env_name}")
                
                # Group containers by stack (from compose labels or actual stacks)
                stack_containers = {}
                standalone_containers = []
                detected_stacks = []
                
                # First, create empty groups from actual Portainer stacks
                for stack in env_stacks:
                    stack_containers[stack['name']] = []
                
                # Then group containers by compose project labels
                for container in env_containers:
                    labels = container.get('labels', {})
                    compose_project = labels.get('com.docker.compose.project')
                    
                    if compose_project:
                        # Use compose project name as stack name
                        if compose_project not in stack_containers:
                            stack_containers[compose_project] = []
                            # Create a virtual stack entry for detected compose projects
                            detected_stacks.append({
                                'name': compose_project,
                                'type': 'Compose (detected)',
                                'status': 'Active'
                            })
                            logger.info(f"Detected compose project '{compose_project}' in {env_name}")
                        stack_containers[compose_project].append(container)
                    else:
                        standalone_containers.append(container)
                
                # Combine Portainer stacks and detected stacks
                all_env_stacks = env_stacks + detected_stacks
                
                logger.info(f"Environment {env_name}: {len(all_env_stacks)} total stacks, {len(standalone_containers)} standalone containers")
                
                tree_data[env_name] = {
                    'status': env_status,
                    'stacks': all_env_stacks,
                    'stack_containers': stack_containers,
                    'standalone_containers': standalone_containers
                }
            
            return self.handle_success("Tree view generated successfully", {
                "tree_data": tree_data,
                "total_environments": len(environments),
                "total_stacks": total_stacks,
                "total_containers": total_containers
            })
            
        except Exception as e:
            logger.error(f"Error generating tree view: {e}")
            return self.handle_error(f"Failed to generate tree view: {str(e)}")

    def format_response(self, data):
        if "error" in data:
            return f"❌ {data['error']}"

        tree_data = data["tree_data"]
        total_envs = data["total_environments"]
        total_stacks = data["total_stacks"]
        total_containers = data["total_containers"]

        response = f"**Homelab Tree View**\n"
        response += f"Summary: {total_envs} environments, {total_stacks} stacks, {total_containers} containers\n\n"
        response += "```\n"
        
        for env_name, env_data in tree_data.items():
            # Colored status indicators
            if env_data['status'] == "Online":
                status_icon = "🟢"  # Green circle
            else:
                status_icon = "🔴"  # Red circle
            
            response += f"{status_icon} {env_name}\n"
            
            if env_data['status'] != "Online":
                response += f"    └── (offline)\n"
                continue
            
            # Count items for proper tree formatting
            stacks = env_data['stacks']
            stack_containers = env_data['stack_containers']
            standalone_containers = env_data['standalone_containers']
            
            # If we have stacks, show them first, then standalone containers
            # If no stacks, just show containers directly
            total_items = len(stacks) if stacks else len(standalone_containers)
            current_item = 0
            
            # Display stacks and their containers
            if stacks:
                for stack in stacks:
                    current_item += 1
                    is_last_stack = (current_item == len(stacks))
                    stack_prefix = "└──" if is_last_stack and not standalone_containers else "├──"
                    
                    response += f"    {stack_prefix} 📦 {stack['name']}\n"
                    
                    # Get containers for this stack
                    stack_name = stack['name']
                    containers = stack_containers.get(stack_name, [])
                    
                    if containers:
                        for i, container in enumerate(containers):
                            is_last_container = (i == len(containers) - 1)
                            container_prefix = "└──" if is_last_container else "├──"
                            
                            if is_last_stack and not standalone_containers:
                                indent = "        "  # Last stack, no standalone containers
                            else:
                                indent = "    │   "  # More items coming
                            
                            # Colored container status
                            if container.get('state', '').lower() == 'running':
                                status_symbol = "🟢"  # Green for running
                            else:
                                status_symbol = "🔴"  # Red for stopped/exited
                            
                            container_name = container.get('name', 'unknown')
                            response += f"{indent}{container_prefix} {status_symbol} {container_name}\n"
                    else:
                        # Stack with no containers
                        if is_last_stack and not standalone_containers:
                            indent = "        "
                        else:
                            indent = "    │   "
                        response += f"{indent}└── (no containers)\n"
            
            # Display standalone containers (not part of any stack)
            if standalone_containers:
                for i, container in enumerate(standalone_containers):
                    is_last_container = (i == len(standalone_containers) - 1)
                    container_prefix = "└──" if is_last_container else "├──"
                    
                    # Colored container status
                    if container.get('state', '').lower() == 'running':
                        status_symbol = "🟢"  # Green for running
                    else:
                        status_symbol = "🔴"  # Red for stopped/exited
                    
                    container_name = container.get('name', 'unknown')
                    response += f"    {container_prefix} {status_symbol} {container_name}\n"
            
            # If no stacks and no standalone containers
            if not stacks and not standalone_containers:
                response += f"    └── (no containers)\n"
        
        response += "```\n\n"
        response += "_Legend: 🟢 Online/Running, 🔴 Offline/Stopped/Exited, 📦 Stack_"
        
        return response


class FindContainerCommand(BaseCommand):
    """Find containers by name across all environments"""

    def execute(self, args: str, user_id: str):
        container_name = args.strip()
        if not container_name:
            return self.handle_error("Please specify a container name to search for")

        try:
            client = get_portainer_client()
            results = client.find_container_by_name(container_name)
            
            return self.handle_success("Container search completed", {
                "query": container_name,
                "results": results,
                "total_found": len(results)
            })
            
        except Exception as e:
            logger.error(f"Error finding container: {e}")
            return self.handle_error(f"Failed to search for container: {str(e)}")

    def format_response(self, data):
        if "error" in data:
            return f"❌ {data['error']}"

        query = data["query"]
        results = data["results"]
        total = data["total_found"]

        if total == 0:
            return f"No containers found matching '*{query}*'"

        response = f"**Found {total} container(s) matching '*{query}*'**\n\n"
        
        for container in results:
            status_icon = "🟢" if container["state"] == "running" else "🔴"
            
            response += f"{status_icon} **{container['name']}** ({container['id']})\n"
            response += f"   Environment: **{container['environment']}**\n"
            response += f"   Image: `{container['image']}`\n"
            response += f"   Status: {container['status']}\n"
            response += f"   Ports: {container['ports']}\n\n"
        
        return response


class FindStackCommand(BaseCommand):
    """Find stacks by name across all environments"""

    def execute(self, args: str, user_id: str):
        stack_name = args.strip()
        if not stack_name:
            return self.handle_error("Please specify a stack name to search for")

        try:
            client = get_portainer_client()
            results = client.find_stack_by_name(stack_name)
            
            return self.handle_success("Stack search completed", {
                "query": stack_name,
                "results": results,
                "total_found": len(results)
            })
            
        except Exception as e:
            logger.error(f"Error finding stack: {e}")
            return self.handle_error(f"Failed to search for stack: {str(e)}")

    def format_response(self, data):
        if "error" in data:
            return f"❌ {data['error']}"

        query = data["query"]
        results = data["results"]
        total = data["total_found"]

        if total == 0:
            return f"No stacks found matching '*{query}*'"

        response = f"**Found {total} stack(s) matching '*{query}*'**\n\n"
        
        for stack in results:
            status_icon = "🟢" if stack["status"] == "Active" else "🔴"
            
            response += f"{status_icon} **{stack['name']}** ({stack['type']})\n"
            response += f"   Environment: **{stack['environment']}**\n"
            response += f"   Status: {stack['status']} • ID: {stack['id']}\n"
            response += f"   Created: {stack.get('created', 'Unknown')}\n\n"
        
        return response


class StatusAllCommand(BaseCommand):
    """Get status overview of all environments"""

    def execute(self, args: str, user_id: str):
        try:
            client = get_portainer_client()
            environments = client.get_environments()
            
            # Get detailed status for each environment
            detailed_status = []
            for env in environments:
                status = client.get_environment_status(env["id"])
                detailed_status.append(status)
            
            return self.handle_success("Status retrieved for all environments", {
                "environments": detailed_status,
                "summary": {
                    "total_environments": len(environments),
                    "online_environments": len([e for e in environments if e["status"] == "Online"]),
                    "total_containers": sum(s.get("containers_total", 0) for s in detailed_status),
                    "running_containers": sum(s.get("containers_running", 0) for s in detailed_status),
                    "total_images": sum(s.get("images", 0) for s in detailed_status),
                    "total_stacks": sum(s.get("stacks", 0) for s in detailed_status)
                }
            })
            
        except Exception as e:
            logger.error(f"Error getting status for all environments: {e}")
            return self.handle_error(f"Failed to get status: {str(e)}")

    def format_response(self, data):
        if "error" in data:
            return f"❌ {data['error']}"

        environments = data["environments"]
        summary = data["summary"]

        response = f"**Homelab Status Overview**\n\n"
        response += f"**Summary**: {summary['online_environments']}/{summary['total_environments']} environments online\n"
        response += f"**Containers**: {summary['running_containers']}/{summary['total_containers']} running\n"
        response += f"**Images**: {summary['total_images']} total\n"
        response += f"**Stacks**: {summary['total_stacks']} deployed\n\n"

        response += "**Environment Details:**\n\n"
        
        for env in environments:
            if env.get("error"):
                response += f"🔴 **{env.get('name', 'Unknown')}** - {env['error']}\n\n"
                continue
                
            status_icon = "🟢" if env["status"] == "Online" else "🔴"
            
            response += f"{status_icon} **{env['name']}** ({env['type']})\n"
            
            if env["status"] == "Online":
                containers_running = env.get("containers_running", 0)
                containers_total = env.get("containers_total", 0)
                
                response += f"   Containers: {containers_running}/{containers_total} running\n"
                response += f"   Images: {env.get('images', 0)}\n"
                response += f"   Stacks: {env.get('stacks', 0)}\n"
                response += f"   Docker: {env.get('docker_version', 'Unknown')}\n"
                
                if env.get("swarm"):
                    response += f"   Swarm Mode: Enabled\n"
            else:
                response += f"   Status: {env['status']}\n"
            
            response += "\n"
        
        return response


class ContainersByEnvironmentCommand(BaseCommand):
    """List containers for a specific environment"""

    def execute(self, args: str, user_id: str):
        env_name = args.strip()
        if not env_name:
            return self.handle_error("Please specify an environment name")

        try:
            client = get_portainer_client()
            environments = client.get_environments()
            
            # Find environment by name
            target_env = None
            for env in environments:
                if env["name"].lower() == env_name.lower():
                    target_env = env
                    break
            
            if not target_env:
                available = ", ".join([env["name"] for env in environments])
                return self.handle_error(f"Environment '{env_name}' not found. Available: {available}")
            
            if target_env["status"] != "Online":
                return self.handle_error(f"Environment '{env_name}' is offline")
            
            containers = client.list_containers_by_environment(target_env["id"])
            
            return self.handle_success("Containers retrieved successfully", {
                "environment": target_env,
                "containers": containers,
                "total": len(containers),
                "running": len([c for c in containers if c["state"] == "running"])
            })
            
        except Exception as e:
            logger.error(f"Error listing containers for environment: {e}")
            return self.handle_error(f"Failed to retrieve containers: {str(e)}")

    def format_response(self, data):
        if "error" in data:
            return f"❌ {data['error']}"

        environment = data["environment"]
        containers = data["containers"]
        total = data["total"]
        running = data["running"]

        if total == 0:
            return f"No containers found in environment **{environment['name']}**"

        response = f"**Containers in {environment['name']}** ({running}/{total} running)\n\n"
        
        for container in containers:
            status_icon = "🟢" if container["state"] == "running" else "🔴"
            
            response += f"{status_icon} **{container['name']}** ({container['id']})\n"
            response += f"   Image: `{container['image']}`\n"
            response += f"   Status: {container['status']}\n"
            response += f"   Ports: {container['ports']}\n\n"
        
        return response
