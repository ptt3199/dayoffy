import logging
import sys
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from slack_bolt import App
from slack_bolt.adapter.fastapi import SlackRequestHandler
from slack_bolt.adapter.socket_mode import SocketModeHandler

# from .api import admin, auth, migration
from .core import get_logger, settings
from .handlers.actions import register_actions
from .handlers.commands import handle_dayoff_command
from .handlers.interactivity import register_interactivity
from .handlers.views import register_views

# from .html import admin_routes
from .services.dynamodb_service import DynamoDBService

logger = get_logger(__name__)

# Test database connection before initializing the app (skip in test environment)
if not settings.SKIP_DB_CONNECTION_CHECK and settings.ENVIRONMENT != "test":
    logger.info("Testing DynamoDB connection...")
    _db = DynamoDBService()
    if not _db.test_connection(timeout=settings.DATABASE_CONNECTION_TIMEOUT):
        logger.error("❌ Failed to connect to DynamoDB. Application cannot start.")
        sys.exit(1)
    logger.info("✅ DynamoDB connection successful")
else:
    logger.info("⏭️  Skipping database connection check (test environment)")

# Create a logger for Slack Bolt - set to WARNING to reduce verbosity
slack_logger = get_logger("slack_bolt", loglevel=logging.WARNING)

# Initialize Bolt App with custom logger
slack_app = App(
    token=settings.SLACK_BOT_TOKEN,
    signing_secret=settings.SLACK_SIGNING_SECRET,
    logger=slack_logger,
)

# Register Handlers
# Register Handlers
slack_app.command(settings.SLACK_COMMAND)(handle_dayoff_command)
register_actions(slack_app)

register_interactivity(slack_app)
register_views(slack_app)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    # Start Socket Mode
    if settings.SLACK_APP_TOKEN:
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
api.mount("/static", StaticFiles(directory="app/html/static"), name="static")


# api.include_router(migration.router, prefix="/api", tags=["migration"])
# api.include_router(auth.router, prefix="/api", tags=["auth"])
# api.include_router(admin.router, prefix="/api", tags=["admin"])
# api.include_router(admin_routes.router, tags=["admin-views"])

handler = SlackRequestHandler(slack_app)


@api.get("/", response_class=FileResponse)
@api.get("/user-guide", response_class=FileResponse)
async def user_guide():
    return FileResponse("app/html/user_guide.html")


@api.post("/slack/events")
async def endpoint(req: Request):
    return await handler.handle(req)


@api.get("/health")
async def health():
    return {"status": "ok"}
