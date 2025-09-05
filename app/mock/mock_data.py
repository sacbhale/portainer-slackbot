from datetime import datetime, timedelta
import random

# Mock container data
MOCK_CONTAINERS = [
    {
        "id": "abc123def456",
        "name": "nginx-proxy",
        "image": "nginx:latest",
        "status": "running",
        "state": "Up 3 days",
        "ports": ["80:80", "443:443"],
        "created": datetime.now() - timedelta(days=3),
        "cpu_usage": "2.5%",
        "memory_usage": "45.2MB / 512MB"
    },
    {
        "id": "def456ghi789",
        "name": "portainer",
        "image": "portainer/portainer-ce:latest",
        "status": "running", 
        "state": "Up 7 days",
        "ports": ["9000:9000"],
        "created": datetime.now() - timedelta(days=7),
        "cpu_usage": "1.1%",
        "memory_usage": "32.1MB / 256MB"
    },
    {
        "id": "ghi789jkl012",
        "name": "homeassistant",
        "image": "homeassistant/home-assistant:latest",
        "status": "stopped",
        "state": "Exited (0) 2 hours ago",
        "ports": ["8123:8123"],
        "created": datetime.now() - timedelta(days=14),
        "cpu_usage": "0%",
        "memory_usage": "0MB / 1GB"
    },
    {
        "id": "jkl012mno345",
        "name": "plex",
        "image": "plexinc/pms-docker:latest",
        "status": "running",
        "state": "Up 1 day",
        "ports": ["32400:32400"],
        "created": datetime.now() - timedelta(days=30),
        "cpu_usage": "15.3%",
        "memory_usage": "892MB / 2GB"
    },
    {
        "id": "mno345pqr678",
        "name": "pihole",
        "image": "pihole/pihole:latest",
        "status": "running",
        "state": "Up 5 days",
        "ports": ["53:53", "80:8080"],
        "created": datetime.now() - timedelta(days=5),
        "cpu_usage": "0.8%",
        "memory_usage": "128MB / 512MB"
    }
]

# Mock stack data
MOCK_STACKS = [
    {
        "id": 1,
        "name": "monitoring",
        "status": "active",
        "services": ["prometheus", "grafana", "alertmanager"],
        "created": datetime.now() - timedelta(days=10),
        "updated": datetime.now() - timedelta(hours=6)
    },
    {
        "id": 2,
        "name": "media-server",
        "status": "active", 
        "services": ["plex", "sonarr", "radarr", "jackett"],
        "created": datetime.now() - timedelta(days=45),
        "updated": datetime.now() - timedelta(days=2)
    },
    {
        "id": 3,
        "name": "backup-system",
        "status": "inactive",
        "services": ["duplicati", "rclone"],
        "created": datetime.now() - timedelta(days=20),
        "updated": datetime.now() - timedelta(days=5)
    }
]

# Mock system resources
def get_mock_system_resources():
    """Generate dynamic system resource data"""
    return {
        "cpu_usage": f"{random.randint(15, 45)}.{random.randint(0, 9)}%",
        "memory_usage": f"{random.randint(2, 8)}.{random.randint(0, 9)}GB / 16GB",
        "disk_usage": f"{random.randint(45, 85)}% of 1TB",
        "uptime": "7 days, 14 hours, 32 minutes",
        "load_average": f"{random.randint(1, 3)}.{random.randint(10, 99)}",
        "containers_running": len([c for c in MOCK_CONTAINERS if c["status"] == "running"]),
        "containers_total": len(MOCK_CONTAINERS),
        "temperature": f"{random.randint(45, 65)}°C"
    }

# Mock Docker images
MOCK_IMAGES = [
    {"repository": "nginx", "tag": "latest", "size": "142MB", "created": "3 days ago"},
    {"repository": "portainer/portainer-ce", "tag": "latest", "size": "294MB", "created": "1 week ago"},
    {"repository": "homeassistant/home-assistant", "tag": "latest", "size": "1.2GB", "created": "2 weeks ago"},
    {"repository": "plexinc/pms-docker", "tag": "latest", "size": "2.1GB", "created": "1 month ago"},
    {"repository": "pihole/pihole", "tag": "latest", "size": "380MB", "created": "5 days ago"},
    {"repository": "prometheus/prometheus", "tag": "latest", "size": "204MB", "created": "1 week ago"}
]

def get_container_by_name(name):
    """Find container by name (case insensitive)"""
    for container in MOCK_CONTAINERS:
        if container["name"].lower() == name.lower():
            return container
    return None

def get_stack_by_name(name):
    """Find stack by name (case insensitive)"""
    for stack in MOCK_STACKS:
        if stack["name"].lower() == name.lower():
            return stack
    return None

def generate_mock_logs(container_name, lines=10):
    """Generate mock container logs"""
    log_entries = [
        f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] INFO: {container_name} service started",
        f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] INFO: Configuration loaded successfully",
        f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] INFO: Listening on configured ports",
        f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] INFO: Health check passed",
        f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] DEBUG: Processing request from 192.168.1.100",
        f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] INFO: Request completed successfully",
        f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] INFO: Memory usage within normal limits",
        f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] INFO: CPU usage: normal",
        f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] INFO: All systems operational",
        f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] INFO: Periodic maintenance completed"
    ]
    return log_entries[-lines:] if lines < len(log_entries) else log_entries

def update_container_status(container_name, new_status):
    """Update container status in mock data"""
    container = get_container_by_name(container_name)
    if container:
        container["status"] = new_status
        if new_status == "running":
            container["state"] = "Up 1 second"
            container["cpu_usage"] = f"{random.randint(1, 5)}.{random.randint(0, 9)}%"
        else:
            container["state"] = "Exited (0) 1 second ago"
            container["cpu_usage"] = "0%"
        return True
    return False

