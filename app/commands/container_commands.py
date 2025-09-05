"""
Real Portainer Container Commands (Phase D)
Commands for managing containers through Portainer API
"""
import time
import logging
from .base_command import BaseCommand
from app.portainer.client import get_portainer_client
from app.utils.confirmations import (
    create_confirmation_blocks, store_pending_confirmation,
    is_destructive_action, is_blocked_action
)

logger = logging.getLogger(__name__)


class ContainerListCommand(BaseCommand):
    """List all containers with their status across all environments"""

    def execute(self, args: str, user_id: str):
        try:
            client = get_portainer_client()
            all_containers = client.list_containers_all_environments()
            
            # Flatten containers from all environments
            containers = []
            for env_name, env_containers in all_containers.items():
                for container in env_containers:
                    container["environment"] = env_name
                    containers.append(container)
            
            return self.handle_success("Containers retrieved successfully", {
                "containers": containers,
                "environments": all_containers,
                "total": len(containers),
                "running": len([c for c in containers if c["state"] == "running"])
            })
            
        except Exception as e:
            logger.error(f"Error listing containers: {e}")
            return self.handle_error(f"Failed to retrieve containers: {str(e)}")

    def format_response(self, data):
        if "error" in data:
            return f"❌ {data['error']}"

        containers = data["containers"]
        environments = data["environments"]
        total = data["total"]
        running = data["running"]

        if total == 0:
            return "No containers found in any online environment"

        response = f"**All Containers** ({running}/{total} running)\n\n"
        
        # Group by environment
        for env_name, env_containers in environments.items():
            if not env_containers:
                response += f"**{env_name}**: No containers or offline\n\n"
                continue
                
            env_running = len([c for c in env_containers if c["state"] == "running"])
            response += f"**{env_name}** ({env_running}/{len(env_containers)} running)\n"
            
            for container in env_containers[:5]:  # Limit to first 5 per environment
                status_icon = "🟢" if container["state"] == "running" else "🔴"
                
                response += f"   {status_icon} **{container['name']}** ({container['id']})\n"
                response += f"      Image: `{container['image']}`\n"
                response += f"      Status: {container['status']}\n"
            
            if len(env_containers) > 5:
                response += f"   ... and {len(env_containers) - 5} more\n"
            
            response += "\n"
        
        return response


class ContainerStartCommand(BaseCommand):
    """Start a specific container with confirmation"""

    def execute(self, args: str, user_id: str):
        parts = args.strip().split()
        if not parts:
            return self.handle_error("Please specify a container name to start. Usage: `/homelab start <container>` or `/homelab start <container> <environment>`")
        
        container_name = parts[0]
        env_name = parts[1] if len(parts) > 1 else None

        client = get_portainer_client()
        # Find the container across all environments
        found_containers = client.find_container_by_name(container_name)
        
        if not found_containers:
            return self.handle_error(f"Container '{container_name}' not found in any active environment.")
        
        # If environment is specified, filter by environment
        if env_name:
            matching_containers = [c for c in found_containers if c.get('EnvironmentName', '').lower() == env_name.lower()]
            if not matching_containers:
                available_envs = [c.get('EnvironmentName', 'Unknown') for c in found_containers]
                return self.handle_error(f"Container '{container_name}' not found in environment '{env_name}'. Available in: {', '.join(available_envs)}")
            candidates = matching_containers
        else:
            # No environment specified - use all found containers
            candidates = found_containers
        
        # Smart container selection logic
        if len(candidates) == 1:
            container = candidates[0]
        else:
            # Multiple containers found - apply smart filtering
            running_containers = [c for c in candidates if c.get('state', '').lower() == 'running']
            stopped_containers = [c for c in candidates if c.get('state', '').lower() != 'running']
            
            if len(stopped_containers) == 0:
                # All containers are already running
                env_names = [c.get('EnvironmentName', 'Unknown') for c in candidates]
                return self.handle_error(f"All containers named '{container_name}' are already running in environments: {', '.join(env_names)}")
            elif len(stopped_containers) == 1:
                # Smart selection: only one stopped container, use it
                container = stopped_containers[0]
                # If there were also running containers, add a note about smart selection
                if running_containers:
                    smart_selection = True
                    smart_selection_info = running_containers
                else:
                    smart_selection = False
                    smart_selection_info = []
            else:
                # Multiple stopped containers - show selection interface
                return {
                    "type": "selection",
                    "container_name": container_name,
                    "stopped_containers": stopped_containers,
                    "running_containers": running_containers
                }
        container_id = container['id']
        env_id = container['EnvironmentId']
        env_name = container['EnvironmentName']
        
        # Check if already running
        if container.get('state', '').lower() == 'running':
            return self.handle_error(f"Container '{container_name}' is already running in environment '{env_name}'.")
        
        # Store pending confirmation
        confirmation_id = f"start_{container_id}_{env_id}"
        store_pending_confirmation(user_id, confirmation_id, container['name'], {
            'action': 'start',
            'container_id': container_id,
            'container_name': container['name'],
            'environment_id': env_id,
            'environment_name': env_name
        })
        
        return {
            "type": "confirmation",
            "confirmation_id": confirmation_id,
            "container": container,
            "environment_name": env_name,
            "smart_selection": locals().get('smart_selection', False),
            "smart_selection_info": locals().get('smart_selection_info', [])
        }

    def execute_confirmed(self, container_id: str, env_id: int, container_name: str, env_name: str, user_id: str):
        """Execute start after confirmation"""
        try:
            client = get_portainer_client()
            result = client.start_container(container_id, env_id)
            
            if result["success"]:
                if result["status"] == "started":
                    return self.handle_success(f"Container '{container_name}' started successfully", {
                        "container_name": container_name,
                        "environment_name": env_name,
                        "action": "started",
                        "status": "started"
                    })
                elif result["status"] == "already_running":
                    return self.handle_success(f"Container '{container_name}' was already running", {
                        "container_name": container_name,
                        "environment_name": env_name,
                        "action": "already_running",
                        "status": "already_running"
                    })
                else:
                    return self.handle_success(result["message"], {
                        "container_name": container_name,
                        "environment_name": env_name,
                        "action": result["status"],
                        "status": result["status"]
                    })
            else:
                return self.handle_error(f"Failed to start container '{container_name}': {result['message']}")
        
        except Exception as e:
            logger.error(f"Error starting container {container_name}: {e}")
            return self.handle_error(f"Failed to start container '{container_name}': {str(e)}")

    def format_response(self, data):
        if "error" in data:
            return f"❌ {data['error']}"
        
        if data.get("type") == "selection":
            # Multiple stopped containers - show selection interface
            container_name = data["container_name"]
            stopped_containers = data["stopped_containers"]
            running_containers = data["running_containers"]
            
            blocks = []
            
            # Header section
            header_text = f"**Multiple '{container_name}' containers found**\n\n"
            if running_containers:
                header_text += f"🟢 {len(running_containers)} already running\n"
            header_text += f"🔴 {len(stopped_containers)} stopped - choose which to start:"
            
            blocks.append({
                "type": "section",
                "text": {"type": "mrkdwn", "text": header_text}
            })
            
            # Selection buttons for each stopped container
            for i, container in enumerate(stopped_containers):
                env_name = container.get('EnvironmentName', 'Unknown')
                container_id = container.get('id', 'unknown')[:12]
                status = container.get('status', container.get('Status', 'Unknown'))
                
                # Create action_id for this specific container
                action_id = f"select_start_{container_id}_{container.get('EnvironmentId', 0)}"
                
                # Store the selection data for later use (using a temporary user_id)
                store_pending_confirmation("temp_selection", action_id, {
                    'action': 'select_start',
                    'container_id': container_id,
                    'container_name': container['name'],
                    'environment_id': container.get('EnvironmentId', 0),
                    'environment_name': env_name,
                    'original_container_name': container_name
                })
                
                blocks.append({
                    "type": "section",
                    "text": {
                        "type": "mrkdwn", 
                        "text": f"🔴 **{env_name}**\n`{container_id}` • {status}"
                    },
                    "accessory": {
                        "type": "button",
                        "text": {"type": "plain_text", "text": f"Start in {env_name}"},
                        "action_id": action_id,
                        "style": "primary"
                    }
                })
            
            # Cancel button
            blocks.append({
                "type": "actions",
                "elements": [{
                    "type": "button",
                    "text": {"type": "plain_text", "text": "❌ Cancel"},
                    "action_id": "cancel_action",
                    "style": "danger"
                }]
            })
            
            return {"type": "blocks", "blocks": blocks}
        
        if data.get("type") == "confirmation":
            container = data["container"]
            env_name = data["environment_name"]
            confirmation_id = data["confirmation_id"]
            smart_selection = data.get("smart_selection", False)
            smart_selection_info = data.get("smart_selection_info", [])
            
            container_name = container.get('Names', [''])[0].lstrip('/') if container.get('Names') else container.get('name', 'Unknown')
            
            message = f"Are you sure you want to start container **{container_name}** in environment **{env_name}**?"
            
            # Add smart selection context with running container info
            if smart_selection and smart_selection_info:
                running_envs = [c.get('EnvironmentName', 'Unknown') for c in smart_selection_info]
                message = f"Smart selection: Starting the stopped instance of **{container_name}** in environment **{env_name}**.\n\n🟢 Also running in: {', '.join(running_envs)}\n\n" + message
            elif smart_selection:
                message = f"Smart selection: Starting the stopped instance of **{container_name}** in environment **{env_name}**.\n\n" + message
            
            # Create custom confirmation blocks for start action
            container_status = container.get('Status', container.get('status', 'Unknown'))
            
            # Build details text
            details_text = f"• Container: `{container_name}`\n• Environment: `{env_name}`\n• Image: `{container.get('image', 'Unknown')}`\n• Current Status: `{container_status}`"
            
            # Add running instances info if available
            if smart_selection_info:
                running_list = []
                for running_container in smart_selection_info:
                    running_env = running_container.get('EnvironmentName', 'Unknown')
                    running_status = running_container.get('status', running_container.get('Status', 'Unknown'))
                    running_list.append(f"  🟢 {running_env}: `{running_status}`")
                
                if running_list:
                    details_text += f"\n• Other instances:\n" + "\n".join(running_list)
            
            blocks = [
                {
                    "type": "section",
                    "text": {
                        "type": "mrkdwn",
                        "text": f"🚀 **Start Container**\n\n{message}\n\n{details_text}"
                    }
                },
                {
                    "type": "actions",
                    "elements": [
                        {
                            "type": "button",
                            "text": {"type": "plain_text", "text": "🚀 Yes, Start Container"},
                            "action_id": f"confirm_{confirmation_id}",
                            "style": "primary"
                        },
                        {
                            "type": "button",
                            "text": {"type": "plain_text", "text": "❌ Cancel"},
                            "action_id": "cancel_action",
                            "style": "danger"
                        }
                    ]
                }
            ]
            
            return {"type": "blocks", "blocks": blocks}
        
        # Success response
        container_name = data.get("container_name", "Unknown")
        env_name = data.get("environment_name", "Unknown")
        status = data.get("status", "started")
        
        if status == "started":
            return f"✅ Container **{container_name}** started successfully in environment **{env_name}**"
        elif status == "already_running":
            return f"ℹ️ Container **{container_name}** was already running in environment **{env_name}**"
        else:
            return f"✅ Container **{container_name}** operation completed in environment **{env_name}**"


class ContainerStopCommand(BaseCommand):
    """Stop a specific container - DISABLED FOR SAFETY"""

    def execute(self, args: str, user_id: str):
        return self.handle_error("Container stop operations are disabled in Phase D for safety. Use Portainer web interface for container management.")

    def execute_confirmed(self, container_name: str, user_id: str):
        """Execute stop after confirmation - DISABLED"""
        return self.handle_error("Container stop operations are disabled in Phase D for safety.")

    def format_response(self, data):
        if "error" in data:
            return f"❌ {data['error']}"
        
        # This should not be reached in Phase D
        return "❌ Container operations are disabled for safety"


class ContainerRestartCommand(BaseCommand):
    """Restart a specific container with confirmation"""

    def execute(self, args: str, user_id: str):
        parts = args.strip().split()
        if not parts:
            return self.handle_error("Please specify a container name to restart. Usage: `/homelab restart <container>` or `/homelab restart <container> <environment>`")
        
        container_name = parts[0]
        env_name = parts[1] if len(parts) > 1 else None

        client = get_portainer_client()
        found_containers = client.find_container_by_name(container_name)
        
        if not found_containers:
            return self.handle_error(f"Container '{container_name}' not found in any active environment.")
        
        if env_name:
            matching_containers = [c for c in found_containers if c.get('EnvironmentName', '').lower() == env_name.lower()]
            if not matching_containers:
                available_envs = [c.get('EnvironmentName', 'Unknown') for c in found_containers]
                return self.handle_error(f"Container '{container_name}' not found in environment '{env_name}'. Available in: {', '.join(available_envs)}")
            candidates = matching_containers
        else:
            candidates = found_containers
        
        if len(candidates) == 1:
            container = candidates[0]
        else:
            # Multiple containers found - need user to choose
            return {
                "type": "selection",
                "container_name": container_name,
                "containers": candidates,
                "action": "restart"
            }
        
        container_id = container['id']
        env_id = container['EnvironmentId']
        env_name = container['EnvironmentName']
        
        # Store confirmation for restart action
        confirmation_id = f"restart_{container_id}_{env_id}"
        store_pending_confirmation(user_id, confirmation_id, container['name'], {
            'action': 'restart',
            'container_id': container_id,
            'container_name': container['name'],
            'environment_id': env_id,
            'environment_name': env_name
        })
        
        return {
            "type": "confirmation",
            "confirmation_id": confirmation_id,
            "container": container,
            "environment_name": env_name,
            "action": "restart"
        }

    def execute_confirmed(self, container_id: str, env_id: int, container_name: str, env_name: str, user_id: str):
        """Execute restart after confirmation"""
        try:
            client = get_portainer_client()
            result = client.restart_container(container_id, env_id)
            
            if result["success"]:
                return self.handle_success(f"Container '{container_name}' restarted successfully", {
                    "container_name": container_name,
                    "environment_name": env_name,
                    "action": "restarted",
                    "status": result["status"]
                })
            else:
                return self.handle_error(f"Failed to restart container '{container_name}': {result['message']}")
        
        except Exception as e:
            logger.error(f"Error restarting container {container_name}: {e}")
            return self.handle_error(f"Failed to restart container '{container_name}': {str(e)}")

    def format_response(self, data):
        if "error" in data:
            return f"❌ {data['error']}"
        
        if data.get("type") == "selection":
            container_name = data["container_name"]
            containers = data["containers"]
            
            blocks = []
            
            header_text = f"**Multiple '{container_name}' containers found**\n\nChoose which container to restart:"
            
            blocks.append({
                "type": "section",
                "text": {"type": "mrkdwn", "text": header_text}
            })
            
            for container in containers:
                env_name = container.get('EnvironmentName', 'Unknown')
                container_id = container.get('id', 'unknown')[:12]
                status = container.get('status', container.get('Status', 'Unknown'))
                state = container.get('state', 'unknown')
                
                action_id = f"select_restart_{container_id}_{container.get('EnvironmentId', 0)}"
                
                store_pending_confirmation("temp_selection", action_id, container['name'], {
                    'action': 'select_restart',
                    'container_id': container_id,
                    'container_name': container['name'],
                    'environment_id': container.get('EnvironmentId', 0),
                    'environment_name': env_name,
                    'original_container_name': container_name
                })
                
                status_icon = "🟢" if state.lower() == 'running' else "🔴"
                
                blocks.append({
                    "type": "section",
                    "text": {
                        "type": "mrkdwn", 
                        "text": f"{status_icon} **{env_name}**\n`{container_id}` • {status}"
                    },
                    "accessory": {
                        "type": "button",
                        "text": {"type": "plain_text", "text": f"Restart in {env_name}"},
                        "action_id": action_id,
                        "style": "danger"  # Red for restart action
                    }
                })
            
            blocks.append({
                "type": "actions",
                "elements": [{
                    "type": "button",
                    "text": {"type": "plain_text", "text": "❌ Cancel"},
                    "action_id": "cancel_action",
                    "style": "danger"
                }]
            })
            
            return {"type": "blocks", "blocks": blocks}
        
        if data.get("type") == "confirmation":
            container = data["container"]
            env_name = data["environment_name"]
            confirmation_id = data["confirmation_id"]
            
            container_name = container.get('Names', [''])[0].lstrip('/') if container.get('Names') else container.get('name', 'Unknown')
            container_status = container.get('Status', container.get('status', 'Unknown'))
            container_state = container.get('state', container.get('State', 'unknown'))
            
            message = f"⚠️ **RESTART CONTAINER**\n\nAre you sure you want to restart container **{container_name}** in environment **{env_name}**?\n\n**This will temporarily stop and start the container.**"
            
            details_text = f"• Container: `{container_name}`\n• Environment: `{env_name}`\n• Image: `{container.get('image', 'Unknown')}`\n• Current Status: `{container_status}`\n• Current State: `{container_state}`"
            
            blocks = [
                {
                    "type": "section",
                    "text": {
                        "type": "mrkdwn",
                        "text": f"{message}\n\n{details_text}"
                    }
                },
                {
                    "type": "actions",
                    "elements": [
                        {
                            "type": "button",
                            "text": {"type": "plain_text", "text": "🔄 Yes, Restart Container"},
                            "action_id": f"confirm_{confirmation_id}",
                            "style": "danger"  # Red for destructive action
                        },
                        {
                            "type": "button",
                            "text": {"type": "plain_text", "text": "❌ Cancel"},
                            "action_id": "cancel_action",
                            "style": "secondary"
                        }
                    ]
                }
            ]
            
            return {"type": "blocks", "blocks": blocks}
        
        # Success response
        container_name = data.get("container_name", "Unknown")
        env_name = data.get("environment_name", "Unknown")
        
        return f"✅ Container **{container_name}** restarted successfully in environment **{env_name}**"


class ContainerLogsCommand(BaseCommand):
    """Get logs for a specific container (READ-ONLY)"""

    def execute(self, args: str, user_id: str):
        parts = args.strip().split()
        if not parts:
            return self.handle_error("Please specify a container name")
        
        container_name = parts[0]
        lines = 50  # Default number of lines
        
        if len(parts) > 1:
            try:
                lines = int(parts[1])
                lines = min(max(lines, 1), 1000)  # Limit between 1 and 1000
            except ValueError:
                return self.handle_error("Invalid number of lines specified")

        try:
            client = get_portainer_client()
            
            # Find the container across all environments
            results = client.find_container_by_name(container_name)
            
            if not results:
                return self.handle_error(f"Container '{container_name}' not found in any environment")
            
            if len(results) > 1:
                env_list = ", ".join([r["environment"] for r in results])
                return self.handle_error(f"Multiple containers found with name '{container_name}' in environments: {env_list}. Please use environment-specific commands.")
            
            container = results[0]
            
            # Get logs (READ-ONLY operation)
            logs = client.get_container_logs(container["environment_id"], container["id"], lines)
            
            return self.handle_success("Container logs retrieved successfully", {
                "container": container,
                "logs": logs,
                "lines_requested": lines
            })
            
        except Exception as e:
            logger.error(f"Error getting container logs: {e}")
            return self.handle_error(f"Failed to retrieve container logs: {str(e)}")

    def format_response(self, data):
        if "error" in data:
            return f"❌ {data['error']}"

        container = data["container"]
        logs = data["logs"]
        lines = data["lines_requested"]

        response = f"**Logs for {container['name']}** (last {lines} lines)\n"
        response += f"Environment: **{container['environment']}**\n\n"
        response += "```\n"
        
        # Truncate logs if too long for Slack
        if len(logs) > 2000:
            logs = logs[-2000:] + "\n... (logs truncated for Slack display)"
        
        response += logs
        response += "\n```"
        
        return response


class ContainerInfoCommand(BaseCommand):
    """Get detailed information about a specific container (READ-ONLY)"""

    def execute(self, args: str, user_id: str):
        container_name = args.strip()
        if not container_name:
            return self.handle_error("Please specify a container name")

        try:
            client = get_portainer_client()
            
            # Find the container across all environments
            results = client.find_container_by_name(container_name)
            
            if not results:
                return self.handle_error(f"Container '{container_name}' not found in any environment")
            
            if len(results) > 1:
                env_list = ", ".join([r["environment"] for r in results])
                return self.handle_error(f"Multiple containers found with name '{container_name}' in environments: {env_list}. Please specify environment.")
            
            container = results[0]
            
            # Get detailed container information
            details = client.get_container_details(container["environment_id"], container["id"])
            
            if not details:
                return self.handle_error("Failed to retrieve detailed container information")
            
            return self.handle_success("Container details retrieved successfully", {
                "container": container,
                "details": details
            })
            
        except Exception as e:
            logger.error(f"Error getting container info: {e}")
            return self.handle_error(f"Failed to retrieve container information: {str(e)}")

    def format_response(self, data):
        if "error" in data:
            return f"❌ {data['error']}"

        container = data["container"]
        details = data["details"]

        status_icon = "🟢" if details["running"] else "🔴"
        
        response = f"{status_icon} **Container: {details['name']}**\n\n"
        response += f"**Environment**: {container['environment']}\n"
        response += f"**ID**: `{details['id']}`\n"
        response += f"**Image**: `{details['image']}`\n"
        response += f"**Status**: {details['status']}\n"
        response += f"**Created**: {details['created']}\n"
        
        if details.get("started"):
            response += f"**Started**: {details['started']}\n"
        
        response += f"**Ports**: {details['ports']}\n"
        
        if details.get("mounts"):
            response += f"\n**Mounts**:\n"
            for mount in details["mounts"][:3]:  # Limit to first 3
                ro_indicator = " (RO)" if mount["read_only"] else ""
                response += f"   • `{mount['source']}` → `{mount['destination']}`{ro_indicator}\n"
            
            if len(details["mounts"]) > 3:
                response += f"   ... and {len(details['mounts']) - 3} more\n"
        
        return response