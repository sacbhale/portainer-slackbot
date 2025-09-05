# Homelab Slack Bot

A Python-based Slack bot for managing homelab infrastructure via Portainer API using WebSocket connections.

## Current Status: Phase A - Basic Implementation ✅

### Features Implemented
- ✅ Slack Socket Mode connectivity
- ✅ Basic command structure (`/homelab help`, `/homelab ping`, `/homelab status`)
- ✅ Structured logging
- ✅ Environment-based configuration

## Setup Instructions

### Option 1: Docker (Recommended)

1. **Configure Environment**:
   ```bash
   cp env.example .env
   # Edit .env with your Slack tokens
   ```

2. **Build and Run with Docker Compose**:
   ```bash
   docker-compose up --build
   ```

3. **Run in Background**:
   ```bash
   docker-compose up -d --build
   ```

4. **View Logs**:
   ```bash
   docker-compose logs -f homelab-bot
   ```

5. **Stop the Bot**:
   ```bash
   docker-compose down
   ```

### Option 2: Local Development

1. **Install Dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

2. **Configure Environment**:
   ```bash
   cp env.example .env
   # Edit .env with your Slack tokens
   ```

3. **Run the Bot**:
   ```bash
   python app/main.py
   ```

## Testing Phase A

Once the bot is running, test these commands in Slack:

1. **Help Command**: `/homelab help` - Should show available commands
2. **Ping Test**: `/homelab ping` - Should respond with "Pong!"
3. **Status Check**: `/homelab status` - Should show bot status
4. **Mention Test**: `@HomelabBot` - Should respond with greeting

## Project Structure
```
slackbot/
├── app/
│   ├── __init__.py
│   ├── main.py              # Main bot implementation
│   └── utils/
│       ├── __init__.py
│       └── logger.py        # Logging configuration
├── config/
│   └── settings.py          # Environment configuration
├── requirements.txt         # Python dependencies
├── env.example             # Environment template
└── README.md               # This file
```

## Next Steps

After confirming Phase A works:
- ✅ Phase A: Basic Slack connectivity ← **YOU ARE HERE**
- 🔄 Phase B: Mock command implementation
- ⏳ Phase C: Authentication system
- ⏳ Phase D: Portainer integration
- ⏳ Phase E: Production deployment

## Troubleshooting

### Common Issues

1. **Bot doesn't respond**: 
   - Check that Socket Mode is enabled in your Slack app
   - Verify your tokens are correct in `.env`
   - Check container logs: `docker-compose logs homelab-bot`

2. **Docker build fails**:
   - Ensure Docker is running
   - Check that all files are present
   - Try rebuilding: `docker-compose build --no-cache`

3. **Container won't start**:
   - Check environment variables in `.env`
   - Verify the `.env` file exists and has correct tokens
   - Check logs: `docker-compose logs homelab-bot`

4. **Connection issues**:
   - Check your internet connection
   - Verify the bot is installed in your Slack workspace
   - Ensure firewall allows outbound connections

### Docker Commands

- **Rebuild container**: `docker-compose build --no-cache`
- **View logs**: `docker-compose logs -f homelab-bot`
- **Shell into container**: `docker-compose exec homelab-bot bash`
- **Stop all**: `docker-compose down`
- **Clean up**: `docker-compose down -v --rmi all`

### Logs
The bot uses structured logging. Check logs via:
- **Docker**: `docker-compose logs -f homelab-bot`
- **Local**: Console output
- **File**: `./logs/` directory (mounted in container)
