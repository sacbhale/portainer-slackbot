# Slack Bot with WebSockets and Portainer Integration - Implementation Plan

## Overview
This plan outlines the creation of a Python-based Slack bot that:
- Uses Slack's Socket Mode (WebSockets) to avoid firewall port requirements
- Runs in a Docker container for easy deployment
- Interacts with homelab infrastructure via Portainer API
- Provides information and performs tasks on your homelab

## Development Strategy
**Incremental Development Approach:**
1. **Phase A**: Build base Slack bot with Socket Mode connectivity
2. **Phase B**: Implement all commands with dummy/mock responses
3. **Phase C**: Add user authentication system
4. **Phase D**: Integrate with Portainer API and test against live instance
5. **Phase E**: Production deployment and monitoring

This approach ensures each layer works before adding complexity, reducing debugging time and preventing accidental damage to your homelab during development.

## Prerequisites
- Slack workspace with admin permissions
- Docker installed on the target system
- Python 3.9+ knowledge
- Basic understanding of REST APIs
- Portainer instance (for final integration phase only)

## PHASE A: Base Slack Bot Development

### Phase A1: Slack App Setup and Configuration

### Step A1.1: Create Slack App
1. Go to [Slack API Apps](https://api.slack.com/apps)
2. Click "Create New App" → "From scratch"
3. Name your app (e.g., "Homelab Manager Bot")
4. Select your workspace

### Step A1.2: Configure Bot Permissions
1. Navigate to "OAuth & Permissions"
2. Add the following Bot Token Scopes:
   - `app_mentions:read` - Listen to mentions
   - `channels:history` - Read channel messages
   - `channels:read` - View basic channel info
   - `chat:write` - Send messages
   - `commands` - Use slash commands
   - `files:write` - Upload files (for logs/reports)
   - `im:history` - Read DM history
   - `im:read` - View DM info
   - `im:write` - Send DMs

### Step A1.3: Enable Socket Mode
1. Navigate to "Socket Mode" in your app settings
2. Enable Socket Mode
3. Create an App-Level Token with `connections:write` scope
4. Save the App-Level Token (starts with `xapp-`)

### Step A1.4: Install App to Workspace
1. Go to "Install App" section
2. Install the app to your workspace
3. Save the Bot User OAuth Token (starts with `xoxb-`)

### Step A1.5: Configure Event Subscriptions
1. Navigate to "Event Subscriptions"
2. Enable Events
3. Subscribe to Bot Events:
   - `app_mention` - When bot is mentioned
   - `message.channels` - Messages in channels
   - `message.im` - Direct messages

### Phase A2: Basic Python Application Setup

### Step A2.1: Project Structure Setup
Create the minimal structure for Phase A:
```
slackbot/
├── app/
│   ├── __init__.py
│   ├── main.py
│   ├── slack_handler.py
│   └── utils/
│       ├── __init__.py
│       └── logger.py
├── config/
│   └── settings.py
├── requirements.txt
├── .env.example
└── README.md
```

### Step A2.2: Core Dependencies (Phase A)
Create `requirements.txt` for basic bot:
```
slack-bolt>=1.18.0
python-dotenv>=1.0.0
structlog>=23.0.0
```

### Step A2.3: Environment Configuration
Create `.env.example`:
```
SLACK_BOT_TOKEN=xoxb-your-bot-token
SLACK_APP_TOKEN=xapp-your-app-token
LOG_LEVEL=INFO
```

### Step A2.4: Basic Configuration Management
Implement `config/settings.py` for Phase A:
```python
import os
from dotenv import load_dotenv

load_dotenv()

SLACK_BOT_TOKEN = os.getenv("SLACK_BOT_TOKEN")
SLACK_APP_TOKEN = os.getenv("SLACK_APP_TOKEN")
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
```

### Phase A3: Basic Slack Bot Implementation

### Step A3.1: Implement Basic Bot (`app/main.py`)
```python
import os
import logging
from slack_bolt import App
from slack_bolt.adapter.socket_mode import SocketModeHandler
from config.settings import SLACK_BOT_TOKEN, SLACK_APP_TOKEN, LOG_LEVEL

# Initialize logging
logging.basicConfig(level=getattr(logging, LOG_LEVEL))
logger = logging.getLogger(__name__)

# Initialize Slack app
app = App(token=SLACK_BOT_TOKEN)

@app.event("app_mention")
def handle_app_mention(event, say, logger):
    logger.info(f"Received mention from user {event['user']}")
    say(f"Hello <@{event['user']}>! 👋 I'm your Homelab Bot. Type `/homelab help` to see available commands.")

@app.command("/homelab")
def handle_homelab_command(ack, command, respond, logger):
    ack()
    logger.info(f"Received command: {command['text']} from user {command['user_id']}")
    
    text = command['text'].strip().lower()
    
    if text == "help" or text == "":
        respond("""
🏠 *Homelab Bot Commands*

*Basic Commands:*
• `/homelab help` - Show this help message
• `/homelab status` - Show system status
• `/homelab ping` - Test bot connectivity

*Container Management:*
• `/homelab containers` - List all containers
• `/homelab start <container>` - Start a container
• `/homelab stop <container>` - Stop a container
• `/homelab restart <container>` - Restart a container
• `/homelab logs <container>` - Show container logs

*Stack Management:*
• `/homelab stacks` - List all stacks
• `/homelab stack <name> status` - Show stack status

*System Info:*
• `/homelab resources` - Show resource usage
• `/homelab images` - List Docker images

_Note: This is Phase A - all commands return mock data for testing._
        """)
    elif text == "ping":
        respond("🏓 Pong! Bot is running and connected to Slack.")
    else:
        respond(f"Command '{text}' received but not yet implemented. Use `/homelab help` for available commands.")

if __name__ == "__main__":
    handler = SocketModeHandler(app, SLACK_APP_TOKEN)
    logger.info("🚀 Homelab Bot starting up...")
    handler.start()
```

### Step A3.2: Test Basic Connectivity
1. Set up your `.env` file with actual Slack tokens
2. Run the bot: `python app/main.py`
3. Test in Slack:
   - Mention the bot: `@HomelabBot`
   - Try the help command: `/homelab help`
   - Test ping: `/homelab ping`

## PHASE B: Mock Command Implementation

### Phase B1: Expand Project Structure for Mock Commands
Expand the structure to support organized command handling:
```
slackbot/
├── app/
│   ├── __init__.py
│   ├── main.py
│   ├── commands/
│   │   ├── __init__.py
│   │   ├── base_command.py
│   │   ├── container_commands.py
│   │   ├── stack_commands.py
│   │   └── system_commands.py
│   ├── mock/
│   │   ├── __init__.py
│   │   └── mock_data.py
│   └── utils/
│       ├── __init__.py
│       ├── logger.py
│       └── formatters.py
├── config/
│   └── settings.py
├── requirements.txt
├── .env.example
└── README.md
```

### Step B1.1: Create Mock Data (`app/mock/mock_data.py`)
```python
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
MOCK_SYSTEM_RESOURCES = {
    "cpu_usage": f"{random.randint(15, 45)}.{random.randint(0, 9)}%",
    "memory_usage": f"{random.randint(2, 8)}.{random.randint(0, 9)}GB / 16GB",
    "disk_usage": f"{random.randint(45, 85)}% of 1TB",
    "uptime": "7 days, 14 hours, 32 minutes",
    "load_average": f"{random.randint(1, 3)}.{random.randint(10, 99)}",
    "containers_running": len([c for c in MOCK_CONTAINERS if c["status"] == "running"]),
    "containers_total": len(MOCK_CONTAINERS)
}

# Mock Docker images
MOCK_IMAGES = [
    {"repository": "nginx", "tag": "latest", "size": "142MB", "created": "3 days ago"},
    {"repository": "portainer/portainer-ce", "tag": "latest", "size": "294MB", "created": "1 week ago"},
    {"repository": "homeassistant/home-assistant", "tag": "latest", "size": "1.2GB", "created": "2 weeks ago"},
    {"repository": "plexinc/pms-docker", "tag": "latest", "size": "2.1GB", "created": "1 month ago"},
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
        f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] INFO: Listening on port 80",
        f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] INFO: Health check passed",
        f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] DEBUG: Processing request from 192.168.1.100",
        f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] INFO: Request completed successfully",
        f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] INFO: Memory usage: 45MB",
        f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] INFO: CPU usage: 2.1%",
        f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] INFO: All systems operational",
        f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] INFO: Periodic maintenance completed"
    ]
    return log_entries[-lines:] if lines < len(log_entries) else log_entries
```

### Phase B2: Implement Command Handlers

### Step B2.1: Create Command Structure (`app/commands/base_command.py`)
```python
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
```

### Step B2.2: Container Commands (`app/commands/container_commands.py`)
```python
from .base_command import BaseCommand
from app.mock.mock_data import MOCK_CONTAINERS, get_container_by_name, generate_mock_logs
import time

class ContainerListCommand(BaseCommand):
    def execute(self, args: str, user_id: str) -> Dict[str, Any]:
        return {"containers": MOCK_CONTAINERS}
    
    def format_response(self, data: Dict[str, Any]) -> str:
        containers = data["containers"]
        if not containers:
            return "📦 No containers found."
        
        response = "📦 *Container Status:*\n\n"
        for container in containers:
            status_emoji = "🟢" if container["status"] == "running" else "🔴"
            response += f"{status_emoji} *{container['name']}*\n"
            response += f"   • Image: `{container['image']}`\n"
            response += f"   • Status: {container['state']}\n"
            response += f"   • Ports: {', '.join(container['ports']) if container['ports'] else 'None'}\n"
            response += f"   • Resources: CPU {container['cpu_usage']}, Memory {container['memory_usage']}\n\n"
        
        return response

class ContainerStartCommand(BaseCommand):
    def execute(self, args: str, user_id: str) -> Dict[str, Any]:
        container_name = args.strip()
        if not container_name:
            return {"error": "Please specify a container name"}
        
        container = get_container_by_name(container_name)
        if not container:
            return {"error": f"Container '{container_name}' not found"}
        
        if container["status"] == "running":
            return {"error": f"Container '{container_name}' is already running"}
        
        # Simulate start delay
        time.sleep(1)
        container["status"] = "running"
        container["state"] = "Up 1 second"
        
        return {"success": True, "container": container}
    
    def format_response(self, data: Dict[str, Any]) -> str:
        if "error" in data:
            return f"❌ {data['error']}"
        
        container = data["container"]
        return f"✅ Container *{container['name']}* started successfully!\n📊 Status: {container['state']}"

class ContainerStopCommand(BaseCommand):
    def execute(self, args: str, user_id: str) -> Dict[str, Any]:
        container_name = args.strip()
        if not container_name:
            return {"error": "Please specify a container name"}
        
        container = get_container_by_name(container_name)
        if not container:
            return {"error": f"Container '{container_name}' not found"}
        
        if container["status"] == "stopped":
            return {"error": f"Container '{container_name}' is already stopped"}
        
        # Simulate stop delay
        time.sleep(1)
        container["status"] = "stopped"
        container["state"] = "Exited (0) 1 second ago"
        
        return {"success": True, "container": container}
    
    def format_response(self, data: Dict[str, Any]) -> str:
        if "error" in data:
            return f"❌ {data['error']}"
        
        container = data["container"]
        return f"🛑 Container *{container['name']}* stopped successfully!\n📊 Status: {container['state']}"

class ContainerLogsCommand(BaseCommand):
    def execute(self, args: str, user_id: str) -> Dict[str, Any]:
        parts = args.strip().split()
        if not parts:
            return {"error": "Please specify a container name"}
        
        container_name = parts[0]
        lines = 10
        
        if len(parts) > 1:
            try:
                lines = int(parts[1])
                lines = min(max(lines, 1), 50)  # Limit between 1-50 lines
            except ValueError:
                return {"error": "Invalid number of lines specified"}
        
        container = get_container_by_name(container_name)
        if not container:
            return {"error": f"Container '{container_name}' not found"}
        
        logs = generate_mock_logs(container_name, lines)
        return {"container": container, "logs": logs}
    
    def format_response(self, data: Dict[str, Any]) -> str:
        if "error" in data:
            return f"❌ {data['error']}"
        
        container = data["container"]
        logs = data["logs"]
        
        response = f"📋 *Logs for {container['name']}* (last {len(logs)} lines):\n\n"
        response += "```\n"
        response += "\n".join(logs)
        response += "\n```"
        
        return response
```

### Step B2.3: Updated Main Bot with Command Routing (`app/main.py`)
```python
import os
import logging
from slack_bolt import App
from slack_bolt.adapter.socket_mode import SocketModeHandler
from config.settings import SLACK_BOT_TOKEN, SLACK_APP_TOKEN, LOG_LEVEL

# Import command handlers
from app.commands.container_commands import (
    ContainerListCommand, ContainerStartCommand, 
    ContainerStopCommand, ContainerLogsCommand
)

# Initialize logging
logging.basicConfig(level=getattr(logging, LOG_LEVEL))
logger = logging.getLogger(__name__)

# Initialize Slack app
app = App(token=SLACK_BOT_TOKEN)

# Initialize command handlers
container_list = ContainerListCommand()
container_start = ContainerStartCommand()
container_stop = ContainerStopCommand()
container_logs = ContainerLogsCommand()

@app.event("app_mention")
def handle_app_mention(event, say, logger):
    logger.info(f"Received mention from user {event['user']}")
    say(f"Hello <@{event['user']}>! 👋 I'm your Homelab Bot. Type `/homelab help` to see available commands.")

@app.command("/homelab")
def handle_homelab_command(ack, command, respond, logger):
    ack()
    logger.info(f"Received command: {command['text']} from user {command['user_id']}")
    
    text = command['text'].strip()
    parts = text.split()
    
    if not parts or parts[0] == "help":
        respond("""
🏠 *Homelab Bot Commands* (Phase B - Mock Implementation)

*Basic Commands:*
• `/homelab help` - Show this help message
• `/homelab ping` - Test bot connectivity

*Container Management:*
• `/homelab containers` - List all containers
• `/homelab start <container>` - Start a container
• `/homelab stop <container>` - Stop a container
• `/homelab restart <container>` - Restart a container
• `/homelab logs <container> [lines]` - Show container logs

*Stack Management:*
• `/homelab stacks` - List all stacks
• `/homelab stack <name> status` - Show stack status

*System Info:*
• `/homelab status` - Show system status
• `/homelab resources` - Show resource usage
• `/homelab images` - List Docker images

_🧪 Phase B: All commands return mock data for safe testing._
        """)
        return
    
    cmd = parts[0].lower()
    args = " ".join(parts[1:]) if len(parts) > 1 else ""
    user_id = command['user_id']
    
    try:
        if cmd == "ping":
            respond("🏓 Pong! Bot is running with mock data (Phase B).")
        
        elif cmd == "containers":
            data = container_list.execute(args, user_id)
            response = container_list.format_response(data)
            respond(response)
        
        elif cmd == "start":
            data = container_start.execute(args, user_id)
            response = container_start.format_response(data)
            respond(response)
        
        elif cmd == "stop":
            data = container_stop.execute(args, user_id)
            response = container_stop.format_response(data)
            respond(response)
        
        elif cmd == "restart":
            # Simulate restart by stopping then starting
            stop_data = container_stop.execute(args, user_id)
            if "error" not in stop_data:
                start_data = container_start.execute(args, user_id)
                response = container_start.format_response(start_data)
            else:
                response = container_stop.format_response(stop_data)
            respond(response)
        
        elif cmd == "logs":
            data = container_logs.execute(args, user_id)
            response = container_logs.format_response(data)
            respond(response)
        
        elif cmd in ["status", "resources", "stacks", "images", "stack"]:
            respond(f"🚧 Command '{cmd}' is planned but not yet implemented in Phase B.\nUse `/homelab help` for available commands.")
        
        else:
            respond(f"❓ Unknown command '{cmd}'. Use `/homelab help` for available commands.")
    
    except Exception as e:
        logger.error(f"Error processing command '{text}': {str(e)}")
        respond(f"❌ An error occurred processing your command. Please try again.")

if __name__ == "__main__":
    handler = SocketModeHandler(app, SLACK_APP_TOKEN)
    logger.info("🚀 Homelab Bot starting up (Phase B - Mock Implementation)...")
    handler.start()
```

### Step B2.4: Test Mock Implementation
1. Update your bot with the new command structure
2. Test all container commands:
   - `/homelab containers` - Should show mock containers
   - `/homelab start homeassistant` - Should start the stopped container
   - `/homelab stop nginx-proxy` - Should stop the running container
   - `/homelab logs portainer 5` - Should show 5 lines of mock logs
   - `/homelab restart plex` - Should restart the container

## PHASE C: Authentication System Integration

### Phase C1: Add Authentication Dependencies
Update `requirements.txt`:
```
slack-bolt>=1.18.0
python-dotenv>=1.0.0
structlog>=23.0.0
sqlalchemy>=2.0.0
alembic>=1.12.0
passlib>=1.7.4
python-jose>=3.3.0
cryptography>=41.0.0
bcrypt>=4.0.0
```

### Phase C2: Implement Authentication System
(Detailed implementation from original plan - add database, auth handlers, etc.)

## PHASE D: Multi-Environment Portainer Integration

### Phase D1: Multi-Environment Portainer API Setup

### Step D1.1: Portainer API Access & Environment Discovery
1. Log into your Portainer instance
2. Go to User settings → Access tokens
3. Create a new access token
4. Document the Portainer API endpoint (e.g., `https://portainer.yourhomelab.local:9443/api`)
5. Test API access and discover environments:
   ```bash
   curl -H "X-API-Key: your-token" https://portainer.yourhomelab.local:9443/api/endpoints
   ```

### Step D1.2: Multi-Environment API Endpoints
Research and document Portainer API endpoints for multi-environment setup:

**Environment Management:**
- `/api/endpoints` - List all Docker environments/endpoints
- `/api/endpoints/{id}` - Get specific environment details
- `/api/endpoints/{id}/status` - Check environment connectivity

**Cross-Environment Container Operations:**
- `/api/endpoints/{env_id}/docker/containers/json` - List containers in specific environment
- `/api/endpoints/{env_id}/docker/containers/{container_id}/start` - Start container in environment
- `/api/endpoints/{env_id}/docker/containers/{container_id}/stop` - Stop container in environment
- `/api/endpoints/{env_id}/docker/containers/{container_id}/restart` - Restart container in environment
- `/api/endpoints/{env_id}/docker/containers/{container_id}/logs` - Get container logs from environment

**Cross-Environment Stack Operations:**
- `/api/stacks` - List all stacks across environments (includes EndpointId)
- `/api/stacks/{id}` - Get specific stack details
- `/api/endpoints/{env_id}/docker/images/json` - List images in environment

**System Information:**
- `/api/endpoints/{env_id}/docker/system/df` - Disk usage per environment
- `/api/endpoints/{env_id}/docker/info` - Docker system info per environment

### Phase D2: Replace Mock with Real Portainer Client

### Step D2.1: Multi-Environment Portainer API Client (`app/portainer_client.py`)
```python
import requests
import logging
from typing import Dict, List, Optional, Any, Tuple
from config.settings import PORTAINER_API_URL, PORTAINER_API_KEY

logger = logging.getLogger(__name__)

class PortainerClient:
    def __init__(self):
        self.base_url = PORTAINER_API_URL.rstrip('/')
        self.headers = {
            'X-API-Key': PORTAINER_API_KEY,
            'Content-Type': 'application/json'
        }
        self.environments = {}
        self._discover_environments()
    
    def _discover_environments(self):
        """Discover all available Portainer environments"""
        try:
            response = requests.get(f"{self.base_url}/api/endpoints", headers=self.headers)
            response.raise_for_status()
            endpoints = response.json()
            
            for endpoint in endpoints:
                env_id = endpoint['Id']
                env_name = endpoint['Name']
                env_type = endpoint['Type']  # 1=Docker, 2=Agent, etc.
                env_status = endpoint.get('Status', 1)  # 1=up, 2=down
                
                self.environments[env_id] = {
                    'id': env_id,
                    'name': env_name,
                    'type': env_type,
                    'status': env_status,
                    'url': endpoint.get('URL', ''),
                    'public_url': endpoint.get('PublicURL', ''),
                    'group_id': endpoint.get('GroupId', 1)
                }
            
            logger.info(f"Discovered {len(self.environments)} Portainer environments")
            for env_id, env in self.environments.items():
                status = "🟢 Online" if env['status'] == 1 else "🔴 Offline"
                logger.info(f"  - {env['name']} (ID: {env_id}): {status}")
                
        except Exception as e:
            logger.error(f"Failed to discover Portainer environments: {e}")
            raise
    
    def get_environments(self) -> Dict[int, Dict[str, Any]]:
        """Get all available environments"""
        return self.environments.copy()
    
    def get_environment_status(self, env_id: Optional[int] = None) -> Dict[str, Any]:
        """Get status of specific environment or all environments"""
        if env_id:
            if env_id not in self.environments:
                raise ValueError(f"Environment {env_id} not found")
            return self.environments[env_id]
        else:
            return {env_id: env for env_id, env in self.environments.items()}
    
    def list_containers_all_environments(self) -> Dict[int, List[Dict[str, Any]]]:
        """List containers from all environments"""
        all_containers = {}
        
        for env_id, env in self.environments.items():
            if env['status'] != 1:  # Skip offline environments
                all_containers[env_id] = []
                continue
                
            try:
                containers = self.list_containers_by_environment(env_id)
                all_containers[env_id] = containers
                logger.info(f"Found {len(containers)} containers in {env['name']}")
            except Exception as e:
                logger.error(f"Failed to get containers from {env['name']}: {e}")
                all_containers[env_id] = []
        
        return all_containers
    
    def list_containers_by_environment(self, env_id: int) -> List[Dict[str, Any]]:
        """List containers from specific environment"""
        try:
            url = f"{self.base_url}/api/endpoints/{env_id}/docker/containers/json?all=true"
            response = requests.get(url, headers=self.headers)
            response.raise_for_status()
            
            containers = response.json()
            # Add environment context to each container
            for container in containers:
                container['environment_id'] = env_id
                container['environment_name'] = self.environments[env_id]['name']
            
            return containers
        except Exception as e:
            logger.error(f"Failed to list containers from environment {env_id}: {e}")
            raise
    
    def find_container_by_name(self, container_name: str) -> Optional[Tuple[Dict[str, Any], int]]:
        """Find container by name across all environments"""
        for env_id, env in self.environments.items():
            if env['status'] != 1:
                continue
                
            try:
                containers = self.list_containers_by_environment(env_id)
                for container in containers:
                    # Check both container name and service name
                    names = container.get('Names', [])
                    for name in names:
                        clean_name = name.lstrip('/')
                        if clean_name == container_name or clean_name.endswith(f'_{container_name}'):
                            return container, env_id
                    
                    # Also check labels for service names
                    labels = container.get('Labels', {})
                    service_name = labels.get('com.docker.compose.service', '')
                    if service_name == container_name:
                        return container, env_id
                        
            except Exception as e:
                logger.error(f"Error searching in environment {env['name']}: {e}")
                continue
        
        return None
    
    def start_container(self, container_id: str, env_id: int) -> bool:
        """Start a container in specific environment"""
        try:
            url = f"{self.base_url}/api/endpoints/{env_id}/docker/containers/{container_id}/start"
            response = requests.post(url, headers=self.headers)
            response.raise_for_status()
            return True
        except Exception as e:
            logger.error(f"Failed to start container {container_id} in env {env_id}: {e}")
            return False
    
    def stop_container(self, container_id: str, env_id: int) -> bool:
        """Stop a container in specific environment"""
        try:
            url = f"{self.base_url}/api/endpoints/{env_id}/docker/containers/{container_id}/stop"
            response = requests.post(url, headers=self.headers)
            response.raise_for_status()
            return True
        except Exception as e:
            logger.error(f"Failed to stop container {container_id} in env {env_id}: {e}")
            return False
    
    def restart_container(self, container_id: str, env_id: int) -> bool:
        """Restart a container in specific environment"""
        try:
            url = f"{self.base_url}/api/endpoints/{env_id}/docker/containers/{container_id}/restart"
            response = requests.post(url, headers=self.headers)
            response.raise_for_status()
            return True
        except Exception as e:
            logger.error(f"Failed to restart container {container_id} in env {env_id}: {e}")
            return False
    
    def get_container_logs(self, container_id: str, env_id: int, lines: int = 10) -> List[str]:
        """Get container logs from specific environment"""
        try:
            url = f"{self.base_url}/api/endpoints/{env_id}/docker/containers/{container_id}/logs"
            params = {
                'stdout': 'true',
                'stderr': 'true',
                'tail': str(lines)
            }
            response = requests.get(url, headers=self.headers, params=params)
            response.raise_for_status()
            
            # Parse Docker logs format (remove binary headers)
            logs = response.text.strip().split('\n')
            return [log.strip() for log in logs if log.strip()]
            
        except Exception as e:
            logger.error(f"Failed to get logs for container {container_id} in env {env_id}: {e}")
            return []
    
    def list_stacks_all_environments(self) -> List[Dict[str, Any]]:
        """List all stacks across all environments"""
        try:
            response = requests.get(f"{self.base_url}/api/stacks", headers=self.headers)
            response.raise_for_status()
            stacks = response.json()
            
            # Add environment name to each stack
            for stack in stacks:
                env_id = stack.get('EndpointId')
                if env_id and env_id in self.environments:
                    stack['environment_name'] = self.environments[env_id]['name']
                else:
                    stack['environment_name'] = 'Unknown'
            
            return stacks
        except Exception as e:
            logger.error(f"Failed to list stacks: {e}")
            return []
    
    def find_stack_by_name(self, stack_name: str) -> Optional[Dict[str, Any]]:
        """Find stack by name across all environments"""
        stacks = self.list_stacks_all_environments()
        for stack in stacks:
            if stack['Name'].lower() == stack_name.lower():
                return stack
        return None
    
    def get_stack_details(self, stack_id: int) -> Optional[Dict[str, Any]]:
        """Get detailed stack information"""
        try:
            response = requests.get(f"{self.base_url}/api/stacks/{stack_id}", headers=self.headers)
            response.raise_for_status()
            stack = response.json()
            
            # Add environment context
            env_id = stack.get('EndpointId')
            if env_id and env_id in self.environments:
                stack['environment_name'] = self.environments[env_id]['name']
            
            return stack
        except Exception as e:
            logger.error(f"Failed to get stack details for {stack_id}: {e}")
            return None
    
    def get_system_info_all_environments(self) -> Dict[int, Dict[str, Any]]:
        """Get system information from all environments"""
        system_info = {}
        
        for env_id, env in self.environments.items():
            if env['status'] != 1:
                system_info[env_id] = {'status': 'offline', 'environment': env}
                continue
            
            try:
                # Get Docker system info
                info_url = f"{self.base_url}/api/endpoints/{env_id}/docker/info"
                info_response = requests.get(info_url, headers=self.headers)
                info_response.raise_for_status()
                docker_info = info_response.json()
                
                # Get system disk usage
                df_url = f"{self.base_url}/api/endpoints/{env_id}/docker/system/df"
                df_response = requests.get(df_url, headers=self.headers)
                df_response.raise_for_status()
                disk_usage = df_response.json()
                
                system_info[env_id] = {
                    'status': 'online',
                    'environment': env,
                    'docker_info': docker_info,
                    'disk_usage': disk_usage
                }
                
            except Exception as e:
                logger.error(f"Failed to get system info from {env['name']}: {e}")
                system_info[env_id] = {'status': 'error', 'environment': env, 'error': str(e)}
        
        return system_info

# Global client instance
portainer_client = None

def get_portainer_client() -> PortainerClient:
    """Get singleton Portainer client"""
    global portainer_client
    if portainer_client is None:
        portainer_client = PortainerClient()
    return portainer_client
```

### Step D2.2: Enhanced Commands for Multi-Environment Support

**New Commands Added:**
- `/homelab environments` - List all Portainer environments and their status
- `/homelab find container <name>` - Find container across all environments
- `/homelab find stack <name>` - Find stack across all environments
- `/homelab containers <environment>` - List containers from specific environment
- `/homelab stacks <environment>` - List stacks from specific environment

**Enhanced Existing Commands:**
- All container operations now show which environment they're operating on
- Stack operations work across environments
- System status shows information from all environments

### Step D2.3: Updated Container Commands (`app/commands/container_commands.py`)

```python
from app.portainer.client import get_portainer_client
from app.commands.base_command import BaseCommand
from typing import Dict, Any
import logging

logger = logging.getLogger(__name__)

class ContainerListCommand(BaseCommand):
    def execute(self, args: str, user_id: str) -> Dict[str, Any]:
        client = get_portainer_client()
        
        # Check if specific environment requested
        env_name = args.strip().lower() if args.strip() else None
        
        if env_name:
            # List containers from specific environment
            environments = client.get_environments()
            target_env = None
            
            for env_id, env in environments.items():
                if env['name'].lower() == env_name:
                    target_env = env_id
                    break
            
            if not target_env:
                return {"error": f"Environment '{env_name}' not found"}
            
            try:
                containers = client.list_containers_by_environment(target_env)
                return {"containers": containers, "environment": environments[target_env]}
            except Exception as e:
                return {"error": f"Failed to get containers: {str(e)}"}
        else:
            # List containers from all environments
            try:
                all_containers = client.list_containers_all_environments()
                environments = client.get_environments()
                return {"all_containers": all_containers, "environments": environments}
            except Exception as e:
                return {"error": f"Failed to get containers: {str(e)}"}
    
    def format_response(self, data: Dict[str, Any]) -> str:
        if "error" in data:
            return f"❌ {data['error']}"
        
        if "containers" in data:
            # Single environment
            containers = data["containers"]
            env = data["environment"]
            
            if not containers:
                return f"📦 No containers found in *{env['name']}*"
            
            response = f"📦 *Containers in {env['name']}* ({len(containers)} total):\n\n"
            
            for container in containers:
                name = container['Names'][0].lstrip('/')
                status = "🟢" if container['State'] == 'running' else "🔴"
                image = container['Image']
                response += f"{status} *{name}*\n"
                response += f"   └─ Image: `{image}`\n"
                response += f"   └─ Status: {container['Status']}\n\n"
            
            return response
        else:
            # All environments
            all_containers = data["all_containers"]
            environments = data["environments"]
            
            response = "📦 *All Containers Across Environments*:\n\n"
            
            for env_id, containers in all_containers.items():
                env = environments[env_id]
                status_icon = "🟢" if env['status'] == 1 else "🔴"
                
                response += f"{status_icon} *{env['name']}* ({len(containers)} containers)\n"
                
                if containers:
                    for container in containers[:5]:  # Limit to 5 per environment
                        name = container['Names'][0].lstrip('/')
                        state = "🟢" if container['State'] == 'running' else "🔴"
                        response += f"   {state} {name}\n"
                    
                    if len(containers) > 5:
                        response += f"   ... and {len(containers) - 5} more\n"
                else:
                    response += "   └─ No containers\n"
                
                response += "\n"
            
            return response

class ContainerFindCommand(BaseCommand):
    def execute(self, args: str, user_id: str) -> Dict[str, Any]:
        container_name = args.strip()
        if not container_name:
            return {"error": "Please specify a container name to search for"}
        
        client = get_portainer_client()
        
        try:
            result = client.find_container_by_name(container_name)
            if result:
                container, env_id = result
                environments = client.get_environments()
                return {
                    "container": container,
                    "environment": environments[env_id],
                    "found": True
                }
            else:
                return {"found": False, "search_term": container_name}
                
        except Exception as e:
            return {"error": f"Search failed: {str(e)}"}
    
    def format_response(self, data: Dict[str, Any]) -> str:
        if "error" in data:
            return f"❌ {data['error']}"
        
        if not data["found"]:
            return f"🔍 Container '*{data['search_term']}*' not found in any environment"
        
        container = data["container"]
        env = data["environment"]
        
        name = container['Names'][0].lstrip('/')
        status = "🟢" if container['State'] == 'running' else "🔴"
        
        response = f"🔍 *Found Container: {name}*\n\n"
        response += f"📍 **Environment:** {env['name']}\n"
        response += f"{status} **Status:** {container['Status']}\n"
        response += f"🐳 **Image:** `{container['Image']}`\n"
        response += f"🆔 **ID:** `{container['Id'][:12]}`\n"
        
        if container.get('Labels'):
            labels = container['Labels']
            if 'com.docker.compose.service' in labels:
                response += f"📋 **Service:** {labels['com.docker.compose.service']}\n"
        
        return response

class EnvironmentListCommand(BaseCommand):
    def execute(self, args: str, user_id: str) -> Dict[str, Any]:
        client = get_portainer_client()
        
        try:
            environments = client.get_environments()
            return {"environments": environments}
        except Exception as e:
            return {"error": f"Failed to get environments: {str(e)}"}
    
    def format_response(self, data: Dict[str, Any]) -> str:
        if "error" in data:
            return f"❌ {data['error']}"
        
        environments = data["environments"]
        
        if not environments:
            return "🏗️ No Portainer environments found"
        
        response = f"🏗️ *Portainer Environments* ({len(environments)} total):\n\n"
        
        for env_id, env in environments.items():
            status_icon = "🟢" if env['status'] == 1 else "🔴"
            status_text = "Online" if env['status'] == 1 else "Offline"
            
            response += f"{status_icon} *{env['name']}* (ID: {env_id})\n"
            response += f"   └─ Status: {status_text}\n"
            
            if env['url']:
                response += f"   └─ URL: {env['url']}\n"
            
            response += "\n"
        
        return response
```

### Step D2.4: Updated Bot Commands for Multi-Environment

**New Commands:**
- `/homelab environments` - List all environments and status
- `/homelab find container <name>` - Search for container across all environments
- `/homelab find stack <name>` - Search for stack across all environments
- `/homelab containers <env_name>` - List containers from specific environment
- `/homelab status all` - Get system status from all environments

**Enhanced Commands:**
- `/homelab containers` - Shows containers from all environments (with environment context)
- `/homelab start <container>` - Automatically finds container and starts it
- `/homelab stop <container>` - Automatically finds container and stops it
- `/homelab logs <container>` - Automatically finds container and shows logs
- `/homelab stacks` - Shows stacks from all environments

### Phase D3: Configuration & Testing

### Step D3.1: Add Environment Variables
```bash
# Add to .env
PORTAINER_API_URL=https://portainer.yourhomelab.local:9443
PORTAINER_API_KEY=ptr_your-api-key-here
```

### Step D3.2: Test Multi-Environment Setup
1. **Test environment discovery**: `/homelab environments`
2. **Test cross-environment search**: `/homelab find container nginx`
3. **Test environment-specific listing**: `/homelab containers production`
4. **Test container operations**: `/homelab start some-container`
5. **Test system status**: `/homelab status all`

### Success Criteria for Phase D
- ✅ Bot can discover and list all Portainer environments
- ✅ Container search works across all environments
- ✅ Stack search works across all environments  
- ✅ Container operations (start/stop/restart) work with environment auto-detection
- ✅ System status shows information from all environments
- ✅ Environment-specific commands work (containers in specific env)
- ✅ Error handling for offline environments
- ✅ Clear indication of which environment each resource belongs to
            return [f"Error retrieving logs: {str(e)}"]
```

### Step D2.2: Update Commands to Use Real API
Replace mock data calls with Portainer API calls in command handlers.

### Step D2.3: Environment Configuration
Update `.env` with Portainer settings:
```
PORTAINER_API_URL=https://portainer.yourhomelab.local:9443
PORTAINER_API_KEY=your-api-key-here
```

## PHASE E: Production Deployment

### Phase E1: Docker Containerization
### Phase E2: Monitoring and Logging  
### Phase E3: Security Hardening

## Development Milestones

### ✅ Phase A Success Criteria
- [ ] Bot connects to Slack via Socket Mode
- [ ] Basic commands respond with help text
- [ ] Ping command works
- [ ] No crashes or connection issues

### ✅ Phase B Success Criteria  
- [ ] All container commands work with mock data
- [ ] Mock containers can be started/stopped
- [ ] Mock logs display properly
- [ ] Command routing works correctly
- [ ] Error handling for invalid commands

### ✅ Phase C Success Criteria
- [ ] User authentication required for all commands
- [ ] Long-lived authentication tokens work
- [ ] Authentication flow via Slack DMs
- [ ] User can logout and re-authenticate

### ✅ Phase D Success Criteria
- [ ] Successfully connects to real Portainer API
- [ ] Can list real containers from homelab
- [ ] Can start/stop real containers safely
- [ ] Real container logs display correctly
- [ ] Error handling for API failures

### ✅ Phase E Success Criteria
- [ ] Bot runs reliably in Docker container
- [ ] Monitoring and alerting configured
- [ ] Security audit completed
- [ ] Documentation complete

This phased approach ensures you build a solid foundation before adding complexity, making debugging much easier and preventing accidental homelab damage during development.
