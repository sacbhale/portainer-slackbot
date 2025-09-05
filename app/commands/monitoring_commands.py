"""
Enhanced Monitoring Commands for Homelab Bot
Provides real-time monitoring, log streaming, and system health alerts
"""
import logging
import time
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional
from .base_command import BaseCommand
from app.portainer.client import get_portainer_client

logger = logging.getLogger(__name__)


class EnhancedLogsCommand(BaseCommand):
    """Enhanced container logs with filtering, search, and live streaming options"""
    
    def execute(self, args: str, user_id: str):
        """
        Usage: /homelab logs <container> [lines] [filter] [since]
        Examples:
        - /homelab logs nginx 100
        - /homelab logs app 50 error
        - /homelab logs db 200 since:1h
        - /homelab logs api 100 level:warn
        """
        parts = args.strip().split()
        if not parts:
            return self.handle_error("Usage: `/homelab logs <container> [lines] [filter] [since]`\n\nExamples:\n• `logs nginx 100` - Last 100 lines\n• `logs app 50 error` - Last 50 lines containing 'error'\n• `logs db since:1h` - Logs from last hour\n• `logs api level:warn` - Warning level logs only")
        
        container_name = parts[0]
        lines = 100  # Default
        filter_term = None
        since = None
        log_level = None
        
        # Parse additional arguments
        for arg in parts[1:]:
            if arg.isdigit():
                lines = min(max(int(arg), 1), 2000)  # Limit between 1 and 2000
            elif arg.startswith('since:'):
                since = arg[6:]  # Remove 'since:' prefix
            elif arg.startswith('level:'):
                log_level = arg[6:].upper()  # Remove 'level:' prefix
            else:
                filter_term = arg.lower()
        
        try:
            client = get_portainer_client()
            results = client.find_container_by_name(container_name)
            
            if not results:
                return self.handle_error(f"Container '{container_name}' not found in any environment")
            
            if len(results) > 1:
                env_names = [r.get("EnvironmentName", "Unknown") for r in results]
                return self.handle_error(f"Multiple containers found with name '{container_name}' in environments: {', '.join(env_names)}. Please specify environment.")
            
            container = results[0]
            env_id = container.get("EnvironmentId")
            container_id = container.get("id")
            
            # Get enhanced logs with filtering
            logs_data = client.get_enhanced_container_logs(
                env_id, 
                container_id, 
                lines=lines,
                since=since,
                filter_term=filter_term,
                log_level=log_level
            )
            
            return self.handle_success("Enhanced logs retrieved successfully", {
                "container": container,
                "logs_data": logs_data,
                "lines_requested": lines,
                "filter_term": filter_term,
                "since": since,
                "log_level": log_level
            })
            
        except Exception as e:
            logger.error(f"Error getting enhanced logs: {e}")
            return self.handle_error(f"Failed to retrieve logs: {str(e)}")
    
    def format_response(self, data: Dict[str, Any]) -> str:
        if "error" in data:
            return f"❌ {data['error']}"
        
        container = data["container"]
        logs_data = data["logs_data"]
        lines = data["lines_requested"]
        filter_term = data.get("filter_term")
        since = data.get("since")
        log_level = data.get("log_level")
        
        container_name = container.get("name", "Unknown")
        env_name = container.get("EnvironmentName", "Unknown")
        
        # Build header with filtering info
        header = f"**📋 Enhanced Logs: {container_name}**\n"
        header += f"Environment: **{env_name}** • Lines: **{lines}**"
        
        filters = []
        if filter_term:
            filters.append(f"Filter: `{filter_term}`")
        if log_level:
            filters.append(f"Level: `{log_level}`")
        if since:
            filters.append(f"Since: `{since}`")
        
        if filters:
            header += f" • {' • '.join(filters)}"
        
        header += f"\n**Total Lines:** {logs_data.get('total_lines', 0)} • **Filtered:** {logs_data.get('filtered_lines', 0)}\n\n"
        
        # Format logs with syntax highlighting
        logs_content = logs_data.get('logs', '')
        
        if not logs_content.strip():
            return header + "ℹ️ No logs found matching the specified criteria."
        
        # Truncate if too long for Slack (4000 char limit for code blocks)
        max_length = 3500
        if len(logs_content) > max_length:
            logs_content = logs_content[-max_length:]
            logs_content = "... (truncated for display)\n" + logs_content
        
        response = header + "```\n" + logs_content + "\n```"
        
        # Add helpful tips
        response += f"\n💡 **Tips:**\n"
        response += f"• Use `logs {container_name} 200 error` to filter for errors\n"
        response += f"• Use `logs {container_name} since:1h` for recent logs\n"
        response += f"• Use `logs {container_name} level:warn` for warning level logs"
        
        return response


class ResourceMonitorCommand(BaseCommand):
    """Real-time resource monitoring for containers and environments"""
    
    def execute(self, args: str, user_id: str):
        """
        Usage: /homelab resources [environment|container_name] [detailed]
        Examples:
        - /homelab resources
        - /homelab resources production
        - /homelab resources nginx detailed
        """
        parts = args.strip().split() if args.strip() else []
        target = parts[0] if parts else None
        detailed = "detailed" in parts
        
        try:
            client = get_portainer_client()
            
            if target:
                # Check if target is a container name
                container_results = client.find_container_by_name(target)
                if container_results:
                    # Monitor specific container
                    return self._monitor_container(client, container_results[0], detailed)
                else:
                    # Try as environment name
                    environments = client.get_environments()
                    env = next((e for e in environments if e["name"].lower() == target.lower()), None)
                    if env:
                        return self._monitor_environment(client, env, detailed)
                    else:
                        return self.handle_error(f"'{target}' not found as container or environment name")
            else:
                # Monitor all environments
                return self._monitor_all_environments(client, detailed)
                
        except Exception as e:
            logger.error(f"Error monitoring resources: {e}")
            return self.handle_error(f"Failed to retrieve resource information: {str(e)}")
    
    def _monitor_container(self, client, container: Dict, detailed: bool) -> Dict:
        """Monitor a specific container's resources"""
        env_id = container.get("EnvironmentId")
        container_id = container.get("id")
        
        # Get container stats
        stats = client.get_container_stats(env_id, container_id)
        
        return self.handle_success("Container resources retrieved", {
            "type": "container",
            "container": container,
            "stats": stats,
            "detailed": detailed
        })
    
    def _monitor_environment(self, client, environment: Dict, detailed: bool) -> Dict:
        """Monitor an entire environment's resources"""
        env_id = environment["id"]
        
        # Get environment system info and container stats
        system_info = client.get_system_info(env_id)
        containers = client.list_containers_by_environment(env_id)
        
        # Get stats for running containers
        container_stats = []
        for container in containers:
            if container.get("state", "").lower() == "running":
                stats = client.get_container_stats(env_id, container["id"])
                if stats:
                    container_stats.append({
                        "container": container,
                        "stats": stats
                    })
        
        return self.handle_success("Environment resources retrieved", {
            "type": "environment", 
            "environment": environment,
            "system_info": system_info,
            "container_stats": container_stats,
            "detailed": detailed
        })
    
    def _monitor_all_environments(self, client, detailed: bool) -> Dict:
        """Monitor all environments"""
        environments = client.get_environments()
        env_data = []
        
        for env in environments:
            if env["status"] == "Online":
                try:
                    system_info = client.get_system_info(env["id"])
                    system_usage = client.get_system_usage(env["id"])
                    containers = client.list_containers_by_environment(env["id"])
                    running_containers = [c for c in containers if c.get("state", "").lower() == "running"]
                    
                    env_data.append({
                        "environment": env,
                        "system_info": system_info,
                        "system_usage": system_usage,
                        "container_count": len(containers),
                        "running_count": len(running_containers)
                    })
                except Exception as e:
                    logger.warning(f"Failed to get stats for environment {env['name']}: {e}")
                    env_data.append({
                        "environment": env,
                        "error": str(e)
                    })
        
        return self.handle_success("All environments resources retrieved", {
            "type": "all_environments",
            "environments_data": env_data,
            "detailed": detailed
        })
    
    def format_response(self, data: Dict[str, Any]) -> str:
        if "error" in data:
            return f"❌ {data['error']}"
        
        response_type = data["type"]
        detailed = data.get("detailed", False)
        
        if response_type == "container":
            return self._format_container_resources(data)
        elif response_type == "environment":
            return self._format_environment_resources(data)
        elif response_type == "all_environments":
            return self._format_all_environments_resources(data)
    
    def _format_container_resources(self, data: Dict) -> str:
        container = data["container"]
        stats = data.get("stats", {})
        detailed = data.get("detailed", False)
        
        container_name = container.get("name", "Unknown")
        env_name = container.get("EnvironmentName", "Unknown")
        
        response = f"**📊 Container Resources: {container_name}**\n"
        response += f"Environment: **{env_name}**\n\n"
        
        if not stats:
            return response + "ℹ️ Resource statistics not available for this container."
        
        # CPU Usage
        cpu_percent = stats.get("cpu_percent", 0)
        cpu_status = "🔴" if cpu_percent > 80 else "🟡" if cpu_percent > 60 else "🟢"
        response += f"{cpu_status} **CPU Usage:** {cpu_percent:.1f}%\n"
        
        # Memory Usage
        memory_usage = stats.get("memory_usage", 0)
        memory_limit = stats.get("memory_limit", 0)
        if memory_limit > 0:
            memory_percent = (memory_usage / memory_limit) * 100
            memory_status = "🔴" if memory_percent > 80 else "🟡" if memory_percent > 60 else "🟢"
            response += f"{memory_status} **Memory:** {self._format_bytes(memory_usage)} / {self._format_bytes(memory_limit)} ({memory_percent:.1f}%)\n"
        else:
            response += f"💾 **Memory:** {self._format_bytes(memory_usage)}\n"
        
        # Network I/O
        net_rx = stats.get("network_rx", 0)
        net_tx = stats.get("network_tx", 0)
        response += f"🌐 **Network:** ↓ {self._format_bytes(net_rx)} ↑ {self._format_bytes(net_tx)}\n"
        
        # Block I/O
        block_read = stats.get("block_read", 0)
        block_write = stats.get("block_write", 0)
        response += f"💽 **Disk I/O:** ↓ {self._format_bytes(block_read)} ↑ {self._format_bytes(block_write)}\n"
        
        if detailed:
            response += f"\n**📈 Detailed Stats:**\n"
            response += f"• PIDs: {stats.get('pids', 'N/A')}\n"
            response += f"• Uptime: {self._format_uptime(stats.get('uptime', 0))}\n"
            response += f"• Restart Count: {stats.get('restart_count', 'N/A')}\n"
        
        response += f"\n_Last updated: {datetime.now().strftime('%H:%M:%S')}_"
        return response
    
    def _format_environment_resources(self, data: Dict) -> str:
        environment = data["environment"]
        system_info = data.get("system_info", {})
        container_stats = data.get("container_stats", [])
        detailed = data.get("detailed", False)
        
        env_name = environment["name"]
        
        response = f"**🖥️ Environment Resources: {env_name}**\n\n"
        
        if not system_info:
            return response + "ℹ️ System information not available for this environment."
        
        # System Overview
        response += f"**System Overview:**\n"
        response += f"• **OS:** {system_info.get('os', 'Unknown')}\n"
        response += f"• **Architecture:** {system_info.get('architecture', 'Unknown')}\n"
        response += f"• **CPUs:** {system_info.get('cpus', 'Unknown')}\n"
        response += f"• **Memory:** {system_info.get('memory_gb', 0):.1f} GB\n"
        response += f"• **Docker Version:** {system_info.get('docker_version', 'Unknown')}\n\n"
        
        # Container Summary
        running_containers = len(container_stats)
        total_containers = system_info.get('containers', 0)
        response += f"**Container Summary:**\n"
        response += f"• **Running:** {running_containers}/{total_containers} containers\n"
        
        if container_stats:
            # Aggregate resource usage
            total_cpu = sum(cs["stats"].get("cpu_percent", 0) for cs in container_stats)
            total_memory = sum(cs["stats"].get("memory_usage", 0) for cs in container_stats)
            
            response += f"• **Total CPU Usage:** {total_cpu:.1f}%\n"
            response += f"• **Total Memory Usage:** {self._format_bytes(total_memory)}\n\n"
            
            if detailed:
                response += f"**🔍 Container Breakdown:**\n"
                for cs in container_stats[:10]:  # Limit to top 10
                    container = cs["container"]
                    stats = cs["stats"]
                    cpu = stats.get("cpu_percent", 0)
                    memory = stats.get("memory_usage", 0)
                    
                    cpu_icon = "🔴" if cpu > 50 else "🟡" if cpu > 25 else "🟢"
                    response += f"{cpu_icon} **{container['name']}:** {cpu:.1f}% CPU, {self._format_bytes(memory)} RAM\n"
                
                if len(container_stats) > 10:
                    response += f"... and {len(container_stats) - 10} more containers\n"
        
        response += f"\n_Last updated: {datetime.now().strftime('%H:%M:%S')}_"
        return response
    
    def _format_all_environments_resources(self, data: Dict) -> str:
        environments_data = data["environments_data"]
        detailed = data.get("detailed", False)
        
        response = f"**🌍 All Environments Resources**\n"
        response += f"Monitoring {len(environments_data)} environments\n\n"
        
        for env_data in environments_data:
            env = env_data["environment"]
            env_name = env["name"]
            
            if "error" in env_data:
                response += f"🔴 **{env_name}:** {env_data['error']}\n\n"
                continue
            
            system_info = env_data.get("system_info", {})
            system_usage = env_data.get("system_usage", {})
            container_count = env_data.get("container_count", 0)
            running_count = env_data.get("running_count", 0)
            
            status_icon = "🟢" if running_count > 0 else "🟡"
            response += f"{status_icon} **{env_name}**\n"
            response += f"   • Containers: {running_count}/{container_count} running\n"
            
            # Memory usage information
            total_memory_gb = system_info.get('memory_gb', 0)
            if system_usage.get('memory_utilization_percent') is not None:
                used_memory_gb = (system_usage.get('container_memory_total', 0)) / (1024**3)
                free_memory_gb = (system_usage.get('estimated_free_memory_bytes', 0)) / (1024**3)
                utilization = system_usage.get('memory_utilization_percent', 0)
                
                memory_status = "🔴" if utilization > 80 else "🟡" if utilization > 60 else "🟢"
                response += f"   {memory_status} Memory: {used_memory_gb:.1f}GB used / {total_memory_gb:.1f}GB total ({utilization:.1f}%)\n"
                response += f"   • Available: ~{free_memory_gb:.1f}GB\n"
            else:
                response += f"   • Memory: {total_memory_gb:.1f} GB total\n"
            
            response += f"   • CPUs: {system_info.get('cpus', 'N/A')}\n\n"
        
        response += f"💡 **Tips:**\n"
        response += f"• Use `resources <environment>` for detailed environment stats\n"
        response += f"• Use `resources <container> detailed` for container deep-dive\n"
        response += f"• Use `alerts` to set up monitoring notifications"
        
        response += f"\n_Last updated: {datetime.now().strftime('%H:%M:%S')}_"
        return response
    
    def _format_bytes(self, bytes_value: int) -> str:
        """Format bytes into human readable format"""
        if bytes_value == 0:
            return "0 B"
        
        for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
            if bytes_value < 1024.0:
                return f"{bytes_value:.1f} {unit}"
            bytes_value /= 1024.0
        return f"{bytes_value:.1f} PB"
    
    def _format_uptime(self, seconds: int) -> str:
        """Format uptime seconds into human readable format"""
        if seconds < 60:
            return f"{seconds}s"
        elif seconds < 3600:
            return f"{seconds // 60}m {seconds % 60}s"
        elif seconds < 86400:
            hours = seconds // 3600
            minutes = (seconds % 3600) // 60
            return f"{hours}h {minutes}m"
        else:
            days = seconds // 86400
            hours = (seconds % 86400) // 3600
            return f"{days}d {hours}h"


class HealthCheckCommand(BaseCommand):
    """System health check and alerts configuration"""
    
    def execute(self, args: str, user_id: str):
        """
        Usage: /homelab health [check|alerts|status]
        Examples:
        - /homelab health
        - /homelab health check
        - /homelab health alerts
        """
        parts = args.strip().split() if args.strip() else []
        action = parts[0] if parts else "check"
        
        try:
            client = get_portainer_client()
            
            if action == "check":
                return self._perform_health_check(client)
            elif action == "alerts":
                return self._show_alerts_config(client)
            elif action == "status":
                return self._show_system_status(client)
            else:
                return self.handle_error(f"Unknown health action: {action}. Use 'check', 'alerts', or 'status'")
                
        except Exception as e:
            logger.error(f"Error performing health check: {e}")
            return self.handle_error(f"Health check failed: {str(e)}")
    
    def _perform_health_check(self, client) -> Dict:
        """Perform comprehensive health check"""
        environments = client.get_environments()
        health_data = {
            "environments": [],
            "total_issues": 0,
            "critical_issues": 0,
            "warnings": 0
        }
        
        for env in environments:
            env_health = {
                "name": env["name"],
                "status": env["status"],
                "issues": [],
                "warnings": [],
                "containers": {"total": 0, "running": 0, "stopped": 0, "unhealthy": 0}
            }
            
            if env["status"] != "Online":
                env_health["issues"].append("Environment is offline")
                health_data["critical_issues"] += 1
                health_data["environments"].append(env_health)
                continue
            
            try:
                # Check system resources
                system_info = client.get_system_info(env["id"])
                if system_info:
                    # Check disk space (if available)
                    if "disk_usage" in system_info and system_info["disk_usage"] > 90:
                        env_health["issues"].append(f"High disk usage: {system_info['disk_usage']}%")
                        health_data["critical_issues"] += 1
                    elif "disk_usage" in system_info and system_info["disk_usage"] > 80:
                        env_health["warnings"].append(f"Disk usage warning: {system_info['disk_usage']}%")
                        health_data["warnings"] += 1
                
                # Check containers
                containers = client.list_containers_by_environment(env["id"])
                env_health["containers"]["total"] = len(containers)
                
                for container in containers:
                    state = container.get("state", "").lower()
                    if state == "running":
                        env_health["containers"]["running"] += 1
                    elif state in ["stopped", "exited"]:
                        env_health["containers"]["stopped"] += 1
                    elif state in ["unhealthy", "dead"]:
                        env_health["containers"]["unhealthy"] += 1
                        env_health["issues"].append(f"Container '{container['name']}' is {state}")
                        health_data["critical_issues"] += 1
                
                # Check for containers that should be running but aren't
                critical_containers = ["nginx", "traefik", "database", "db", "postgres", "mysql"]
                for container in containers:
                    if any(crit in container["name"].lower() for crit in critical_containers):
                        if container.get("state", "").lower() != "running":
                            env_health["warnings"].append(f"Critical container '{container['name']}' is not running")
                            health_data["warnings"] += 1
                
            except Exception as e:
                env_health["issues"].append(f"Failed to check environment: {str(e)}")
                health_data["critical_issues"] += 1
            
            health_data["environments"].append(env_health)
        
        health_data["total_issues"] = health_data["critical_issues"] + health_data["warnings"]
        
        return self.handle_success("Health check completed", health_data)
    
    def _show_alerts_config(self, client) -> Dict:
        """Show current alerts configuration"""
        # This would integrate with a future alerts system
        return self.handle_success("Alerts configuration", {
            "alerts_enabled": False,
            "message": "Alerts system not yet configured. This feature will be available in a future update."
        })
    
    def _show_system_status(self, client) -> Dict:
        """Show overall system status summary"""
        environments = client.get_environments()
        
        status_data = {
            "environments": {"total": len(environments), "online": 0, "offline": 0},
            "containers": {"total": 0, "running": 0, "stopped": 0},
            "uptime": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "last_check": datetime.now().strftime("%H:%M:%S")
        }
        
        for env in environments:
            if env["status"] == "Online":
                status_data["environments"]["online"] += 1
                try:
                    containers = client.list_containers_by_environment(env["id"])
                    status_data["containers"]["total"] += len(containers)
                    for container in containers:
                        if container.get("state", "").lower() == "running":
                            status_data["containers"]["running"] += 1
                        else:
                            status_data["containers"]["stopped"] += 1
                except:
                    pass
            else:
                status_data["environments"]["offline"] += 1
        
        return self.handle_success("System status retrieved", status_data)
    
    def format_response(self, data: Dict[str, Any]) -> str:
        if "error" in data:
            return f"❌ {data['error']}"
        
        if "environments" in data and isinstance(data["environments"], list):
            return self._format_health_check(data)
        elif "alerts_enabled" in data:
            return self._format_alerts_config(data)
        else:
            return self._format_system_status(data)
    
    def _format_health_check(self, data: Dict) -> str:
        environments = data["environments"]
        total_issues = data["total_issues"]
        critical_issues = data["critical_issues"]
        warnings = data["warnings"]
        
        # Overall health status
        if critical_issues > 0:
            health_icon = "🔴"
            health_status = "CRITICAL"
        elif warnings > 0:
            health_icon = "🟡"
            health_status = "WARNING"
        else:
            health_icon = "🟢"
            health_status = "HEALTHY"
        
        response = f"**{health_icon} System Health Check - {health_status}**\n\n"
        response += f"**Summary:** {critical_issues} critical issues, {warnings} warnings\n\n"
        
        for env_health in environments:
            env_name = env_health["name"]
            env_status = env_health["status"]
            issues = env_health["issues"]
            warnings_list = env_health["warnings"]
            containers = env_health["containers"]
            
            if env_status != "Online":
                response += f"🔴 **{env_name}** - OFFLINE\n"
                for issue in issues:
                    response += f"   ❌ {issue}\n"
                response += "\n"
                continue
            
            # Environment status icon
            if issues:
                env_icon = "🔴"
            elif warnings_list:
                env_icon = "🟡"
            else:
                env_icon = "🟢"
            
            response += f"{env_icon} **{env_name}** - {containers['running']}/{containers['total']} containers running\n"
            
            # Show critical issues
            for issue in issues:
                response += f"   ❌ {issue}\n"
            
            # Show warnings
            for warning in warnings_list:
                response += f"   ⚠️ {warning}\n"
            
            # Show unhealthy containers
            if containers['unhealthy'] > 0:
                response += f"   🚨 {containers['unhealthy']} unhealthy containers\n"
            
            response += "\n"
        
        response += f"💡 **Recommendations:**\n"
        if critical_issues > 0:
            response += f"• Address critical issues immediately\n"
        if warnings > 0:
            response += f"• Review and resolve warnings\n"
        response += f"• Run `health status` for quick overview\n"
        response += f"• Use `resources` for detailed monitoring\n"
        
        response += f"\n_Health check completed at {datetime.now().strftime('%H:%M:%S')}_"
        return response
    
    def _format_alerts_config(self, data: Dict) -> str:
        return f"**🔔 Alerts Configuration**\n\n{data['message']}\n\n💡 Coming soon: Automated alerts for container failures, high resource usage, and system issues!"
    
    def _format_system_status(self, data: Dict) -> str:
        env_data = data["environments"]
        container_data = data["containers"]
        
        response = f"**📊 System Status Overview**\n\n"
        
        # Environment status
        env_health = "🟢" if env_data["offline"] == 0 else "🟡" if env_data["offline"] < env_data["online"] else "🔴"
        response += f"{env_health} **Environments:** {env_data['online']}/{env_data['total']} online\n"
        
        # Container status
        if container_data["total"] > 0:
            running_percent = (container_data["running"] / container_data["total"]) * 100
            container_health = "🟢" if running_percent > 90 else "🟡" if running_percent > 70 else "🔴"
            response += f"{container_health} **Containers:** {container_data['running']}/{container_data['total']} running ({running_percent:.1f}%)\n"
        
        response += f"🕒 **Last Check:** {data['last_check']}\n\n"
        
        response += f"💡 **Quick Actions:**\n"
        response += f"• `health check` - Full health scan\n"
        response += f"• `resources` - Resource monitoring\n"
        response += f"• `tree` - Infrastructure overview"
        
        return response
