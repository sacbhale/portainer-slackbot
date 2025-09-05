"""
Real Portainer System Commands (Phase D)
Commands for system information and stack management through Portainer API
"""
import logging
from .base_command import BaseCommand
from app.portainer.client import get_portainer_client

logger = logging.getLogger(__name__)


class SystemStatusCommand(BaseCommand):
    """Get overall system status from all environments"""

    def execute(self, args: str, user_id: str):
        try:
            client = get_portainer_client()
            system_info = client.get_system_info_all_environments()
            environments = client.get_environments()
            
            return self.handle_success("System status retrieved successfully", {
                "system_info": system_info,
                "environments": environments
            })
            
        except Exception as e:
            logger.error(f"Error getting system status: {e}")
            return self.handle_error(f"Failed to retrieve system status: {str(e)}")

    def format_response(self, data):
        if "error" in data:
            return f"❌ {data['error']}"

        system_info = data["system_info"]
        environments = data["environments"]
        
        online_envs = [e for e in environments if e["status"] == "Online"]
        total_containers = sum(info.get("containers", 0) for info in system_info.values() if isinstance(info, dict) and "containers" in info)
        running_containers = sum(info.get("containers_running", 0) for info in system_info.values() if isinstance(info, dict) and "containers_running" in info)

        response = f"**Homelab System Status**\n\n"
        response += f"**Environments**: {len(online_envs)}/{len(environments)} online\n"
        response += f"**Containers**: {running_containers}/{total_containers} running\n"
        response += f"**Last Updated**: Just now\n\n"

        response += "**Environment Overview:**\n\n"
        
        for env_name, info in system_info.items():
            if isinstance(info, dict) and "error" not in info:
                response += f"🟢 **{env_name}**\n"
                response += f"   Docker: {info.get('docker_version', 'Unknown')}\n"
                response += f"   OS: {info.get('os', 'Unknown')}\n"
                response += f"   Architecture: {info.get('architecture', 'Unknown')}\n"
                response += f"   CPUs: {info.get('cpus', 0)}\n"
                response += f"   Memory: {info.get('memory_gb', 0)} GB\n"
                response += f"   Containers: {info.get('containers_running', 0)}/{info.get('containers', 0)}\n\n"
            else:
                response += f"🔴 **{env_name}**: {info.get('error', 'Offline')}\n\n"

        return response


class SystemResourcesCommand(BaseCommand):
    """Get detailed system resources from all environments"""

    def execute(self, args: str, user_id: str):
        try:
            client = get_portainer_client()
            system_info = client.get_system_info_all_environments()
            
            return self.handle_success("System resources retrieved successfully", {
                "system_info": system_info
            })
            
        except Exception as e:
            logger.error(f"Error getting system resources: {e}")
            return self.handle_error(f"Failed to retrieve system resources: {str(e)}")

    def format_response(self, data):
        if "error" in data:
            return f"❌ {data['error']}"

        system_info = data["system_info"]

        response = f"📊 **System Resources Overview**\n\n"
        
        total_cpus = 0
        total_memory = 0
        total_containers = 0
        total_running = 0
        total_images = 0
        
        for env_name, info in system_info.items():
            if isinstance(info, dict) and "error" not in info:
                total_cpus += info.get("cpus", 0)
                total_memory += info.get("memory_gb", 0)
                total_containers += info.get("containers", 0)
                total_running += info.get("containers_running", 0)
                total_images += info.get("images", 0)

        response += f"🧠 **Total CPUs**: {total_cpus} cores\n"
        response += f"💾 **Total Memory**: {total_memory:.1f} GB\n"
        response += f"📦 **Total Containers**: {total_running}/{total_containers} running\n"
        response += f"🖼️ **Total Images**: {total_images}\n\n"

        response += "**Per Environment:**\n\n"
        
        for env_name, info in system_info.items():
            if isinstance(info, dict) and "error" not in info:
                response += f"🌐 **{env_name}**\n"
                response += f"   🧠 CPUs: {info.get('cpus', 0)} cores\n"
                response += f"   💾 Memory: {info.get('memory_gb', 0)} GB\n"
                response += f"   📦 Containers: {info.get('containers_running', 0)}/{info.get('containers', 0)}\n"
                response += f"   🖼️ Images: {info.get('images', 0)}\n"
                response += f"   🐧 Kernel: {info.get('kernel_version', 'Unknown')}\n\n"
            else:
                response += f"🔴 **{env_name}**: {info.get('error', 'Offline')}\n\n"

        return response


class StackListCommand(BaseCommand):
    """List all stacks across all environments"""

    def execute(self, args: str, user_id: str):
        try:
            client = get_portainer_client()
            all_stacks = client.list_stacks_all_environments()
            
            # Flatten stacks from all environments
            stacks = []
            for env_name, env_stacks in all_stacks.items():
                for stack in env_stacks:
                    stack["environment"] = env_name
                    stacks.append(stack)
            
            return self.handle_success("Stacks retrieved successfully", {
                "stacks": stacks,
                "environments": all_stacks,
                "total": len(stacks),
                "active": len([s for s in stacks if s["status"] == "Active"])
            })
            
        except Exception as e:
            logger.error(f"Error listing stacks: {e}")
            return self.handle_error(f"Failed to retrieve stacks: {str(e)}")

    def format_response(self, data):
        if "error" in data:
            return f"❌ {data['error']}"

        stacks = data["stacks"]
        environments = data["environments"]
        total = data["total"]
        active = data["active"]

        if total == 0:
            return "📚 No stacks found in any online environment"

        response = f"📚 **All Stacks** ({active}/{total} active)\n\n"
        
        # Group by environment
        for env_name, env_stacks in environments.items():
            if not env_stacks:
                response += f"🌐 **{env_name}**: No stacks or offline\n\n"
                continue
                
            env_active = len([s for s in env_stacks if s["status"] == "Active"])
            response += f"🌐 **{env_name}** ({env_active}/{len(env_stacks)} active)\n"
            
            for stack in env_stacks:
                status_icon = "🟢" if stack["status"] == "Active" else "🔴"
                type_icon = "🐳" if stack["type"] == "Compose" else "🐝"
                
                response += f"   {status_icon} {type_icon} **{stack['name']}** (ID: {stack['id']})\n"
                response += f"      📊 {stack['status']} • {stack['type']}\n"
            
            response += "\n"
        
        return response


class StackInfoCommand(BaseCommand):
    """Get detailed information about a specific stack"""

    def execute(self, args: str, user_id: str):
        stack_name = args.strip()
        if not stack_name:
            return self.handle_error("Please specify a stack name")

        try:
            client = get_portainer_client()
            
            # Find the stack across all environments
            results = client.find_stack_by_name(stack_name)
            
            if not results:
                return self.handle_error(f"Stack '{stack_name}' not found in any environment")
            
            if len(results) > 1:
                env_list = ", ".join([r["environment"] for r in results])
                return self.handle_error(f"Multiple stacks found with name '{stack_name}' in environments: {env_list}. Please specify environment.")
            
            stack = results[0]
            
            # Get detailed stack information
            details = client.get_stack_details(stack["environment_id"], stack["id"])
            
            if not details:
                return self.handle_error("Failed to retrieve detailed stack information")
            
            return self.handle_success("Stack details retrieved successfully", {
                "stack": stack,
                "details": details
            })
            
        except Exception as e:
            logger.error(f"Error getting stack info: {e}")
            return self.handle_error(f"Failed to retrieve stack information: {str(e)}")

    def format_response(self, data):
        if "error" in data:
            return f"❌ {data['error']}"

        stack = data["stack"]
        details = data["details"]

        status_icon = "🟢" if details["status"] == "Active" else "🔴"
        type_icon = "🐳" if details["type"] == "Compose" else "🐝"
        
        response = f"{status_icon} {type_icon} **Stack: {details['name']}**\n\n"
        response += f"🌐 **Environment**: {stack['environment']}\n"
        response += f"🆔 **ID**: {details['id']}\n"
        response += f"📊 **Status**: {details['status']}\n"
        response += f"🏗️ **Type**: {details['type']}\n"
        response += f"📅 **Created**: {details.get('created', 'Unknown')}\n"
        response += f"🔄 **Updated**: {details.get('updated', 'Unknown')}\n"
        
        if details.get("compose_file"):
            response += f"📄 **Entry Point**: {details['compose_file']}\n"
        
        if details.get("env_file"):
            response += f"\n🔧 **Environment Variables**: {len(details['env_file'])} defined\n"
        
        return response


class ImageListCommand(BaseCommand):
    """List Docker images from all environments"""

    def execute(self, args: str, user_id: str):
        try:
            client = get_portainer_client()
            environments = client.get_environments()
            
            # For now, just show summary from system info
            # Full image listing would require additional API calls
            system_info = client.get_system_info_all_environments()
            
            return self.handle_success("Image information retrieved successfully", {
                "system_info": system_info,
                "environments": environments
            })
            
        except Exception as e:
            logger.error(f"Error getting image info: {e}")
            return self.handle_error(f"Failed to retrieve image information: {str(e)}")

    def format_response(self, data):
        if "error" in data:
            return f"❌ {data['error']}"

        system_info = data["system_info"]
        environments = data["environments"]

        total_images = sum(info.get("images", 0) for info in system_info.values() if isinstance(info, dict) and "images" in info)
        online_envs = len([e for e in environments if e["status"] == "Online"])

        response = f"🖼️ **Docker Images Overview**\n\n"
        response += f"📊 **Total Images**: {total_images} across {online_envs} environments\n\n"

        response += "**Per Environment:**\n\n"
        
        for env_name, info in system_info.items():
            if isinstance(info, dict) and "error" not in info:
                response += f"🌐 **{env_name}**: {info.get('images', 0)} images\n"
            else:
                response += f"🔴 **{env_name}**: {info.get('error', 'Offline')}\n"

        response += f"\n💡 *Use Portainer web interface for detailed image management*"
        
        return response