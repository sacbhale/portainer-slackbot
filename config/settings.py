import os
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Slack Configuration
SLACK_BOT_TOKEN = os.getenv("SLACK_BOT_TOKEN")
SLACK_APP_TOKEN = os.getenv("SLACK_APP_TOKEN")

# Logging Configuration
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")

# Authentication Configuration
AUTH_SECRET_KEY = os.getenv("AUTH_SECRET_KEY")
AUTH_TOKEN_EXPIRY = int(os.getenv("AUTH_TOKEN_EXPIRY", "720"))  # hours (default: 30 days)
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./auth.db")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD")

# Portainer API Configuration
PORTAINER_API_URL = os.getenv("PORTAINER_API_URL")
PORTAINER_API_KEY = os.getenv("PORTAINER_API_KEY")

# Validate required environment variables
if not SLACK_BOT_TOKEN:
    raise ValueError("SLACK_BOT_TOKEN environment variable is required")

if not SLACK_APP_TOKEN:
    raise ValueError("SLACK_APP_TOKEN environment variable is required")

if not AUTH_SECRET_KEY:
    raise ValueError("AUTH_SECRET_KEY environment variable is required")

if not ADMIN_PASSWORD:
    raise ValueError("ADMIN_PASSWORD environment variable is required")

# Portainer settings validation for Phase D
if not PORTAINER_API_URL:
    raise ValueError("PORTAINER_API_URL environment variable is required")
if not PORTAINER_API_KEY:
    raise ValueError("PORTAINER_API_KEY environment variable is required")
