import os
import logging
import re
from slack_bolt import App
from slack_bolt.adapter.socket_mode import SocketModeHandler
from config.settings import SLACK_BOT_TOKEN, SLACK_APP_TOKEN, LOG_LEVEL
from app.utils.logger import setup_logging

# Import command handlers
from app.commands.container_commands import (
    ContainerListCommand, ContainerStartCommand, ContainerStopCommand,
    ContainerRestartCommand, ContainerLogsCommand, ContainerInfoCommand
)
from app.commands.system_commands import (
    SystemStatusCommand, SystemResourcesCommand, StackListCommand,
    StackInfoCommand, ImageListCommand
)
from app.commands.multi_env_commands import (
    EnvironmentsCommand, FindContainerCommand, FindStackCommand,
    StatusAllCommand, ContainersByEnvironmentCommand, RefreshCommand, TreeCommand
)
from app.commands.monitoring_commands import (
    EnhancedLogsCommand, ResourceMonitorCommand, HealthCheckCommand
)
from app.commands.webtop_commands import WebtopCommand
from app.commands.auth_commands import (
    AuthStartCommand, AuthConfirmCommand, AuthStatusCommand,
    AuthLogoutCommand, AuthWhoAmICommand
)
from app.auth.auth_handler import auth_handler
from app.utils.decorators import check_auth_and_respond
from app.utils.confirmations import (
    get_pending_confirmation, is_blocked_action, 
    create_confirmation_blocks, store_pending_confirmation
)
from app.database.connection import create_tables

# Initialize logging
logger = setup_logging()
logger.info("Starting Homelab Bot - Phase D")

# Initialize Slack app
app = App(token=SLACK_BOT_TOKEN)

# Initialize command handlers
container_list = ContainerListCommand()
container_start = ContainerStartCommand()
container_stop = ContainerStopCommand()
container_restart = ContainerRestartCommand()
container_logs = ContainerLogsCommand()
container_info = ContainerInfoCommand()

system_status = SystemStatusCommand()
system_resources = SystemResourcesCommand()
stack_list = StackListCommand()
stack_info = StackInfoCommand()
image_list = ImageListCommand()

# Multi-environment command handlers (Phase D)
environments = EnvironmentsCommand()
find_container = FindContainerCommand()
find_stack = FindStackCommand()
status_all = StatusAllCommand()
containers_by_env = ContainersByEnvironmentCommand()
refresh_cache = RefreshCommand()
tree_view = TreeCommand()

# Enhanced monitoring command handlers (Phase D - Monitoring)
enhanced_logs = EnhancedLogsCommand()
resource_monitor = ResourceMonitorCommand()
health_check = HealthCheckCommand()

# Special purpose commands
webtop = WebtopCommand()

# Authentication command handlers
auth_start = AuthStartCommand()
auth_confirm = AuthConfirmCommand()
auth_status = AuthStatusCommand()
auth_logout = AuthLogoutCommand()
auth_whoami = AuthWhoAmICommand()

def send_auth_dm(command, auth_code):
    """Send authentication DM to user"""
    try:
        user_id = command['user_id']
        username = command.get('user_name', 'Unknown')
        
        # Open DM channel
        dm_response = app.client.conversations_open(users=[user_id])
        dm_channel = dm_response["channel"]["id"]
        
        blocks = [
            {
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": f"🔐 *Homelab Bot Authentication*\n\nHello {username}! To complete authentication:"
                }
            },
            {
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": f"**Your authentication code:** `{auth_code}`\n\n**Steps to authenticate:**\n1. Use the command: `/homelab auth confirm {auth_code} <admin_password>`\n2. Replace `<admin_password>` with the homelab admin password\n3. Execute the command in any channel\n\n*This code expires in 10 minutes.*"
                }
            },
            {
                "type": "context",
                "elements": [
                    {
                        "type": "mrkdwn",
                        "text": "🔒 Never share your authentication code or admin password with others."
                    }
                ]
            }
        ]
        
        app.client.chat_postMessage(
            channel=dm_channel,
            blocks=blocks
        )
        
        logger.info(f"Sent authentication DM to user {user_id}")
        
    except Exception as e:
        logger.error(f"Error sending auth DM: {e}")

@app.event("app_mention")
def handle_app_mention(event, say):
    """Handle when the bot is mentioned in a channel"""
    user_id = event['user']
    logger.info(f"Bot mentioned by user {user_id} in channel {event.get('channel')}")
    
    say(f"Hello <@{user_id}>! 👋 I'm your Homelab Bot. Type `/homelab help` to see available commands.")

@app.action("start_auth")
def handle_start_auth_button(ack, body, respond):
    """Handle start authentication button click"""
    ack()
    
    user_id = body["user"]["id"]
    logger.info(f"Start auth button clicked by user {user_id}")
    
    # Start authentication process
    data = auth_start.execute("", user_id)
    response = auth_start.format_response(data)
    
    if isinstance(response, dict) and response.get("type") == "auth_dm":
        # Send DM with auth code
        send_auth_dm_from_body(body, response["auth_code"])
        respond("🔐 Check your DMs for authentication instructions!")
    else:
        respond(response)

@app.action("auth_help")
def handle_auth_help_button(ack, respond):
    """Handle authentication help button click"""
    ack()
    respond("""
🔐 *Authentication Help*

**How to authenticate:**
1. Click "Start Authentication" or use `/homelab auth`
2. Check your DMs for a 6-digit code
3. Use: `/homelab auth confirm <code> <admin_password>`
4. Replace `<code>` with your 6-digit code
5. Replace `<admin_password>` with the homelab admin password

**Need help?** Contact your homelab administrator.
    """)

@app.action("cancel_action")
def handle_cancel_action(ack, respond):
    """Handle cancel button clicks"""
    ack()
    respond("❌ Action cancelled.", response_type="ephemeral")

@app.action(re.compile(r"select_start_(.+)"))
def handle_container_selection(ack, body, respond):
    """Handle container selection for start command"""
    ack()
    
    user_id = body["user"]["id"]
    action_id = body["actions"][0]["action_id"]
    
    logger.info(f"Container selection button clicked: {action_id} by user {user_id}")
    
    # Check if user is authenticated
    if not check_auth_and_respond(user_id, respond):
        return
    
    # Get the selection data (stored with temp user_id)
    confirmation = get_pending_confirmation("temp_selection", action_id)
    if not confirmation:
        respond("❌ Selection expired. Please try the start command again.", response_type="ephemeral")
        return
    
    try:
        # Now proceed with the normal start confirmation flow
        container_id = confirmation['container_id']
        env_id = confirmation['environment_id']
        container_name = confirmation['container_name']
        env_name = confirmation['environment_name']
        
        # Create a new confirmation for the actual start action
        start_confirmation_id = f"start_{container_id}_{env_id}"
        store_pending_confirmation(user_id, start_confirmation_id, {
            'action': 'start',
            'container_id': container_id,
            'container_name': container_name,
            'environment_id': env_id,
            'environment_name': env_name
        })
        
        # Create confirmation blocks for container selection
        blocks = [
            {
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": f"🚀 **Start Container**\n\nAre you sure you want to start container **{container_name}** in environment **{env_name}**?\n\n• Container: `{container_name}`\n• Environment: `{env_name}`\n• Selected from multiple options"
                }
            },
            {
                "type": "actions",
                "elements": [
                    {
                        "type": "button",
                        "text": {"type": "plain_text", "text": "🚀 Yes, Start Container"},
                        "action_id": f"confirm_{start_confirmation_id}",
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
        
        respond(blocks=blocks, response_type="ephemeral")
        
    except Exception as e:
        logger.error(f"Error processing container selection: {e}")
        respond("❌ Error processing selection. Please try again.", response_type="ephemeral")

@app.action(re.compile(r"select_restart_(.+)"))
def handle_restart_selection(ack, body, respond):
    """Handle container selection for restart command"""
    ack()
    
    user_id = body["user"]["id"]
    action_id = body["actions"][0]["action_id"]
    
    logger.info(f"Restart selection button clicked: {action_id} by user {user_id}")
    
    # Check if user is authenticated
    if not check_auth_and_respond(user_id, respond):
        return
    
    # Get the selection data (stored with temp user_id)
    # The confirmation is stored as a simple key-value in pending_confirmations
    confirmation_prefix = f"temp_selection_{action_id}_"
    confirmation = None
    confirmation_key_found = None
    
    for key, conf in pending_confirmations.items():
        if key.startswith(confirmation_prefix):
            confirmation = conf.get('additional_data', {}) # Get the actual data
            confirmation_key_found = key
            break

    if not confirmation:
        respond("❌ Selection expired. Please try the restart command again.", response_type="ephemeral")
        return
    
    try:
        # Now proceed with the normal restart confirmation flow
        container_id = confirmation['container_id']
        env_id = confirmation['environment_id']
        container_name = confirmation['container_name']
        env_name = confirmation['environment_name']
        
        # Create a new confirmation for the actual restart action
        restart_confirmation_id = f"restart_{container_id}_{env_id}"
        store_pending_confirmation(user_id, restart_confirmation_id, container_name, {
            'action': 'restart',
            'container_id': container_id,
            'container_name': container_name,
            'environment_id': env_id,
            'environment_name': env_name
        })
        
        # Create confirmation blocks for restart action
        blocks = [
            {
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": f"⚠️ **RESTART CONTAINER**\n\nAre you sure you want to restart container **{container_name}** in environment **{env_name}**?\n\n**This will temporarily stop and start the container.**\n\n• Container: `{container_name}`\n• Environment: `{env_name}`\n• Selected from multiple options"
                }
            },
            {
                "type": "actions",
                "elements": [
                    {
                        "type": "button",
                        "text": {"type": "plain_text", "text": "🔄 Yes, Restart Container"},
                        "action_id": f"confirm_{restart_confirmation_id}",
                        "style": "danger"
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
        
        respond(blocks=blocks, response_type="ephemeral")
        
    except Exception as e:
        logger.error(f"Error processing restart selection: {e}")
        respond("❌ Error processing selection. Please try again.", response_type="ephemeral")

@app.action(re.compile(r"confirm_(start|stop|restart)_(.+)"))
def handle_confirmation_actions(ack, body, respond):
    """Handle confirmation button clicks for container actions"""
    ack()
    
    user_id = body["user"]["id"]
    action_id = body["actions"][0]["action_id"]
    
    # Parse action and confirmation details from action_id
    match = re.match(r"confirm_(start|stop|restart)_(.+)", action_id)
    if not match:
        respond("❌ Invalid action format", response_type="ephemeral")
        return
    
    action = match.group(1)
    original_confirmation_id = match.group(2)  # Extract the original confirmation_id without "confirm_" prefix
    
    logger.info(f"Confirmation button clicked: {action_id} by user {user_id}")
    
    # Check if user is authenticated
    if not check_auth_and_respond(user_id, respond):
        return
    
    # Verify pending confirmation exists (using the proper function)
    # The confirmation_id format is "start_ee73310dac17_12", we need to extract container name
    # But we don't have the container name in the button action, so let's look for it in pending_confirmations
    from app.utils.confirmations import pending_confirmations
    
    # Look for any confirmation that starts with our pattern
    confirmation_prefix = f"{user_id}_{action}_{original_confirmation_id}_"
    confirmation = None
    confirmation_key = None
    
    for key, conf in pending_confirmations.items():
        if key.startswith(confirmation_prefix):
            confirmation = conf
            confirmation_key = key
            break
    if not confirmation:
        respond(f"❌ Confirmation expired or invalid. Please try the `/{action}` command again.", response_type="ephemeral")
        return
    
    try:
        # Execute the confirmed action
        if action == "start":
            additional_data = confirmation.get('additional_data', {})
            result = container_start.execute_confirmed(
                additional_data['container_id'],
                additional_data['environment_id'], 
                additional_data['container_name'],
                additional_data['environment_name'],
                user_id
            )
        elif action == "stop":
            result = container_stop.execute_confirmed(confirmation['container_name'], user_id)
        elif action == "restart":
            additional_data = confirmation.get('additional_data', {})
            result = container_restart.execute_confirmed(
                additional_data['container_id'],
                additional_data['environment_id'], 
                additional_data['container_name'],
                additional_data['environment_name'],
                user_id
            )
        else:
            respond(f"❌ Unknown action: {action}", response_type="ephemeral")
            return
        
        # Clean up the confirmation after use
        if confirmation_key:
            del pending_confirmations[confirmation_key]
        
        # Format and send response
        if action == "start":
            response = container_start.format_response(result)
        elif action == "stop":
            response = container_stop.format_response(result)
        elif action == "restart":
            response = container_restart.format_response(result)
        
        respond(response)
        
    except Exception as e:
        logger.error(f"Error executing confirmed {action}: {e}")
        respond(f"❌ Error executing {action}: {str(e)}", response_type="ephemeral")

def send_auth_dm_from_body(body, auth_code):
    """Send authentication DM from button interaction"""
    try:
        user_id = body["user"]["id"]
        username = body["user"].get("name", "Unknown")
        
        # Open DM channel
        dm_response = app.client.conversations_open(users=[user_id])
        dm_channel = dm_response["channel"]["id"]
        
        blocks = [
            {
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": f"🔐 *Homelab Bot Authentication*\n\nHello {username}! To complete authentication:"
                }
            },
            {
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": f"**Your authentication code:** `{auth_code}`\n\n**Steps to authenticate:**\n1. Use the command: `/homelab auth confirm {auth_code} <admin_password>`\n2. Replace `<admin_password>` with the homelab admin password\n3. Execute the command in any channel\n\n*This code expires in 10 minutes.*"
                }
            },
            {
                "type": "context",
                "elements": [
                    {
                        "type": "mrkdwn",
                        "text": "🔒 Never share your authentication code or admin password with others."
                    }
                ]
            }
        ]
        
        app.client.chat_postMessage(
            channel=dm_channel,
            blocks=blocks
        )
        
        logger.info(f"Sent authentication DM to user {user_id} from button click")
        
    except Exception as e:
        logger.error(f"Error sending auth DM from button: {e}")

@app.command("/homelab")
def handle_homelab_command(ack, command, respond):
    """Handle the main /homelab slash command"""
    ack()
    
    user_id = command['user_id']
    text = command['text'].strip().lower()
    channel_id = command['channel_id']
    
    # Parse command and arguments
    parts = text.split()
    
    logger.info(f"Command received: '{text}' from user {user_id} in channel {channel_id}")
    
    if not parts or parts[0] == "help":
        respond("""
**Homelab Bot Commands** (Phase D - Multi-Environment Portainer Integration)

**Authentication Commands:**
• `/homelab auth` - Start authentication process
• `/homelab auth status` - Check authentication status
• `/homelab logout` - Logout and invalidate session
• `/homelab whoami` - Show current user info

**Multi-Environment Commands:** (Requires Authentication)
• `/homelab environments` - List all Portainer environments
• `/homelab environments refresh` - List environments with fresh data
• `/homelab refresh` - Refresh Portainer data cache
• `/homelab tree` - Tree view of all environments, stacks, and containers
• `/homelab status all` - Status overview of all environments
• `/homelab find container <name>` - Find container across environments
• `/homelab find stack <name>` - Find stack across environments
• `/homelab containers <environment>` - List containers in specific environment

**Basic Commands:** (Requires Authentication)
• `/homelab help` - Show this help message
• `/homelab ping` - Test bot connectivity
• `/homelab status` - Show system status
• `/homelab resources` - Show detailed system resources

**Container Management:** (Requires Authentication)
• `/homelab containers` - List all containers across environments
• `/homelab start <container> [environment]` - Start a stopped container (with confirmation)
• `/homelab info <container>` - Show container details (READ-ONLY)

**Enhanced Monitoring:** (Requires Authentication)
• `/homelab logs <container> [lines] [filter] [since]` - Enhanced logs with filtering
• `/homelab resources [target] [detailed]` - Real-time resource monitoring
• `/homelab health [check|alerts|status]` - System health checks and alerts

**Safety Features:**
• Start operations require confirmation for safety
• Stop/restart operations are DISABLED for safety
• Use Portainer web interface for stop/restart operations
• Delete/remove commands are blocked

**Stack Management:** (Requires Authentication)
• `/homelab stacks` - List all stacks across environments
• `/homelab stack <name>` - Show stack details (READ-ONLY)

**System Info:** (Requires Authentication)
• `/homelab images` - List Docker images overview

**Special Commands:** (Requires Authentication)
• `/homelab webtop` - Start cloudflared-demo and get trycloudflare.com URL
• `/homelab webtop restart` - Restart cloudflared-demo and get new URL

_Phase D: Multi-environment Portainer integration with enhanced monitoring and safety features._
        """)
        return
    
    cmd = parts[0].lower()
    args = " ".join(parts[1:]) if len(parts) > 1 else ""
    
    try:
        # Authentication commands (no auth required)
        if cmd == "auth":
            if args.startswith("status"):
                data = auth_status.execute("", user_id)
                response = auth_status.format_response(data)
                respond(response)
            elif args.startswith("confirm"):
                # Handle auth confirmation
                username = command.get('user_name', 'Unknown')
                confirm_args = args.replace("confirm", "").strip()
                data = auth_confirm.execute(confirm_args, user_id, username)
                response = auth_confirm.format_response(data)
                respond(response)
            else:
                # Start authentication
                data = auth_start.execute(args, user_id)
                response = auth_start.format_response(data)
                
                if isinstance(response, dict) and response.get("type") == "auth_dm":
                    # Send DM with auth code
                    send_auth_dm(command, response["auth_code"])
                    respond("🔐 Check your DMs for authentication instructions!")
                else:
                    respond(response)
        
        elif cmd == "logout":
            data = auth_logout.execute(args, user_id)
            response = auth_logout.format_response(data)
            respond(response)
        
        elif cmd == "whoami":
            data = auth_whoami.execute(args, user_id)
            response = auth_whoami.format_response(data)
            respond(response)
        
        # Multi-environment commands (Phase D) - require authentication
        elif cmd == "environments":
            if not check_auth_and_respond(user_id, respond):
                return
            data = environments.execute(args, user_id)
            response = environments.format_response(data)
            respond(response)
        
        elif cmd == "refresh":
            if not check_auth_and_respond(user_id, respond):
                return
            data = refresh_cache.execute(args, user_id)
            response = refresh_cache.format_response(data)
            respond(response)
        
        elif cmd == "tree":
            if not check_auth_and_respond(user_id, respond):
                return
            data = tree_view.execute(args, user_id)
            response = tree_view.format_response(data)
            respond(response)
        
        elif cmd == "find":
            if not check_auth_and_respond(user_id, respond):
                return
            if args.startswith("container "):
                container_name = args.replace("container ", "").strip()
                data = find_container.execute(container_name, user_id)
                response = find_container.format_response(data)
                respond(response)
            elif args.startswith("stack "):
                stack_name = args.replace("stack ", "").strip()
                data = find_stack.execute(stack_name, user_id)
                response = find_stack.format_response(data)
                respond(response)
            else:
                respond("❓ Use `/homelab find container <name>` or `/homelab find stack <name>`")
        
        # Commands requiring authentication
        elif cmd == "ping":
            if not check_auth_and_respond(user_id, respond):
                return
            respond("Pong! Bot is running with Phase D multi-environment Portainer integration.")
        
        elif cmd == "status":
            if not check_auth_and_respond(user_id, respond):
                return
            if args.strip().lower() == "all":
                data = status_all.execute("", user_id)
                response = status_all.format_response(data)
            else:
                data = system_status.execute(args, user_id)
                response = system_status.format_response(data)
            respond(response)
        
        elif cmd == "resources":
            if not check_auth_and_respond(user_id, respond):
                return
            data = system_resources.execute(args, user_id)
            response = system_resources.format_response(data)
            respond(response)
        
        # Container commands (all require authentication)
        elif cmd == "containers":
            if not check_auth_and_respond(user_id, respond):
                return
            if args.strip():
                # List containers for specific environment
                data = containers_by_env.execute(args, user_id)
                response = containers_by_env.format_response(data)
            else:
                # List all containers across environments
                data = container_list.execute(args, user_id)
                response = container_list.format_response(data)
            respond(response)
        
        elif cmd == "start": # Enabled with confirmation
            if not check_auth_and_respond(user_id, respond):
                return
            data = container_start.execute(args, user_id)
            response = container_start.format_response(data)
            
            if isinstance(response, dict) and response.get("type") == "blocks":
                respond(blocks=response["blocks"])
            else:
                respond(response)

        elif cmd == "stop":
            if not check_auth_and_respond(user_id, respond):
                return
            data = container_stop.execute(args, user_id)
            response = container_stop.format_response(data)
            
            # Handle confirmation blocks
            if isinstance(response, dict) and response.get("type") == "confirmation":
                respond(blocks=response["blocks"], response_type="ephemeral")
            else:
                respond(response)

        elif cmd == "restart":
            if not check_auth_and_respond(user_id, respond):
                return
            data = container_restart.execute(args, user_id)
            response = container_restart.format_response(data)
            
            # Handle confirmation blocks
            if isinstance(response, dict) and response.get("type") == "confirmation":
                respond(blocks=response["blocks"], response_type="ephemeral")
            else:
                respond(response)

        # Block all delete/remove operations
        elif cmd in ["delete", "remove", "rm", "destroy", "kill", "prune"]:
            respond(f"🚫 *Operation Blocked*\n\nThe `{cmd}` command is not allowed through the Slack bot for safety reasons.\n\n💡 Use the Portainer web interface or direct Docker CLI for delete operations.")
            logger.warning(f"User {user_id} attempted blocked operation: {cmd}")
        
        elif cmd == "logs":
            if not check_auth_and_respond(user_id, respond):
                return
            data = enhanced_logs.execute(args, user_id)
            response = enhanced_logs.format_response(data)
            respond(response)
        
        elif cmd == "info":
            if not check_auth_and_respond(user_id, respond):
                return
            data = container_info.execute(args, user_id)
            response = container_info.format_response(data)
            respond(response)
        
        # Enhanced monitoring commands (Phase D - Monitoring)
        elif cmd == "resources":
            if not check_auth_and_respond(user_id, respond):
                return
            data = resource_monitor.execute(args, user_id)
            response = resource_monitor.format_response(data)
            respond(response)
        
        elif cmd == "health":
            if not check_auth_and_respond(user_id, respond):
                return
            data = health_check.execute(args, user_id)
            response = health_check.format_response(data)
            respond(response)
        
        # Stack commands (all require authentication)
        elif cmd == "stacks":
            if not check_auth_and_respond(user_id, respond):
                return
            data = stack_list.execute(args, user_id)
            response = stack_list.format_response(data)
            respond(response)
        
        elif cmd == "stack":
            if not check_auth_and_respond(user_id, respond):
                return
            data = stack_info.execute(args, user_id)
            response = stack_info.format_response(data)
            respond(response)
        
        # System commands (all require authentication)
        elif cmd == "images":
            if not check_auth_and_respond(user_id, respond):
                return
            data = image_list.execute(args, user_id)
            response = image_list.format_response(data)
            respond(response)
        
        # Special purpose commands (require authentication)
        elif cmd == "webtop":
            if not check_auth_and_respond(user_id, respond):
                return
            data = webtop.execute(args, user_id)
            response = webtop.format_response(data)
            respond(response)
        
        else:
            respond(f"❓ Unknown command '{cmd}'. Use `/homelab help` for available commands.")
    
    except Exception as e:
        logger.error(f"Error processing command '{text}': {str(e)}")
        respond(f"❌ An error occurred processing your command. Please try again.")

@app.event("message")
def handle_message_events(body):
    """Handle direct messages to the bot"""
    event = body.get("event", {})
    
    # Only respond to direct messages that mention the bot
    if event.get("channel_type") == "im":
        logger.info(f"Direct message received from user {event.get('user')}")

def main():
    """Main application entry point"""
    try:
        create_tables()  # Initialize database for Phase D
        logger.info(f"Initializing Homelab Bot - Phase D (Log Level: {LOG_LEVEL})")
        
        # Create Socket Mode handler
        handler = SocketModeHandler(app, SLACK_APP_TOKEN)
        
        logger.info("🚀 Homelab Bot starting up (Phase D - Multi-Environment Portainer Integration)")
        logger.info("Bot is now running and listening for events...")
        
        # Start the bot
        handler.start()
        
    except KeyboardInterrupt:
        logger.info("Bot shutdown requested by user")
    except Exception as e:
        logger.error(f"Fatal error starting bot: {str(e)}")
        raise
    finally:
        logger.info("Homelab Bot shutting down")

if __name__ == "__main__":
    main()
