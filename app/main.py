from fastapi import FastAPI, Request
from slack_bolt import App
from slack_bolt.adapter.fastapi import SlackRequestHandler
from slack_bolt.adapter.socket_mode import SocketModeHandler
from app.core.config import settings
from app.handlers.commands import handle_dayoff_command
from app.handlers.actions import register_actions
from app.handlers.views import register_views
from app.handlers.interactivity import register_interactivity

# Initialize Bolt App
slack_app = App(
    token=settings.SLACK_BOT_TOKEN, signing_secret=settings.SLACK_SIGNING_SECRET
)

# Register Handlers
slack_app.command("/dayoff")(handle_dayoff_command)
slack_app.command("/offy")(handle_dayoff_command)
register_actions(slack_app)

register_interactivity(slack_app)
register_views(slack_app)

# Initialize FastAPI
api = FastAPI()
handler = SlackRequestHandler(slack_app)


@api.on_event("startup")
async def startup_event():
    if settings.SLACK_APP_TOKEN:
        # Start Socket Mode in background
        handler_socket = SocketModeHandler(slack_app, settings.SLACK_APP_TOKEN)
        # We need to run connect() in a way that doesn't block FastAPI
        # SocketModeHandler.connect() is blocking. Use connect_async() if available or run in thread.
        # Bolt 1.x SocketModeHandler usually isn't async native.
        # But we can use loop.run_in_executor
        from threading import Thread

        def run_socket_mode():
            handler_socket.connect()

        thread = Thread(target=run_socket_mode, daemon=True)
        thread.start()
        print("⚡ Socket Mode started!")


@api.post("/slack/events")
async def endpoint(req: Request):
    return await handler.handle(req)


@api.get("/health")
async def health():
    return {"status": "ok"}
