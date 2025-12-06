from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from slack_bolt import App
from slack_bolt.adapter.fastapi import SlackRequestHandler
from slack_bolt.adapter.socket_mode import SocketModeHandler
from app.core.config import settings
from app.handlers.commands import handle_dayoff_command
from app.handlers.actions import register_actions
from app.handlers.views import register_views
from app.handlers.interactivity import register_interactivity
from .core import get_logger
import logging

logger = get_logger(__name__)

# Create a logger for Slack Bolt - set to WARNING to reduce verbosity
slack_logger = get_logger("slack_bolt", loglevel=logging.WARNING)

# Initialize Bolt App with custom logger
slack_app = App(
    token=settings.SLACK_BOT_TOKEN,
    signing_secret=settings.SLACK_SIGNING_SECRET,
    logger=slack_logger
)

# Register Handlers
slack_app.command("/dayoff")(handle_dayoff_command)
slack_app.command("/offy")(handle_dayoff_command)
register_actions(slack_app)

register_interactivity(slack_app)
register_views(slack_app)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    if settings.SLACK_APP_TOKEN:
        # Start Socket Mode in background
        handler_socket = SocketModeHandler(slack_app, settings.SLACK_APP_TOKEN)
        from threading import Thread

        def run_socket_mode():
            handler_socket.connect()

        thread = Thread(target=run_socket_mode, daemon=True)
        thread.start()
        logger.info("⚡ Socket Mode started!")
    
    yield
    
    # Shutdown (if needed in the future)
    logger.info("Shutting down...")


# Initialize FastAPI
api = FastAPI(lifespan=lifespan)
handler = SlackRequestHandler(slack_app)


@api.post("/slack/events")
async def endpoint(req: Request):
    return await handler.handle(req)


@api.get("/health")
async def health():
    return {"status": "ok"}
