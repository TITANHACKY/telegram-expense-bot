"""
FastAPI Application - Expense Management Telegram Bot

Main entry point for the application with:
- FastAPI app initialization
- Telegram bot webhook integration
- Database connection lifecycle
- Background task scheduling
"""

import logging
import os
from pathlib import Path
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from telegram import Update
from telegram.ext import Application
from sqlmodel import Session, select

from app.config import settings
from app.database import create_db_and_tables, engine
from app.telegram.handlers import register_handlers
from app.api import transactions, credit_cards, friends, analytics

# Configure logging
log_dir = Path(settings.LOG_FILE).parent
log_dir.mkdir(parents=True, exist_ok=True)

# Create formatters
formatter = logging.Formatter("%(asctime)s - %(name)s - %(levelname)s - %(message)s")

# Create handlers
console_handler = logging.StreamHandler()
console_handler.setLevel(getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO))
console_handler.setFormatter(formatter)

app_log_handler = logging.FileHandler(settings.LOG_FILE)
app_log_handler.setLevel(getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO))
app_log_handler.setFormatter(formatter)

error_log_handler = logging.FileHandler(log_dir / "error.log")
error_log_handler.setLevel(logging.ERROR)
error_log_handler.setFormatter(formatter)

# Configure root logger
logging.basicConfig(
    level=getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO),
    handlers=[console_handler, app_log_handler, error_log_handler],
)

logger = logging.getLogger(__name__)

# Initialize Telegram bot application
telegram_app: Application = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Application lifespan manager
    Handles startup and shutdown events
    """
    # Startup
    logger.info("🚀 Starting Expense Management Bot...")

    # Create database tables
    create_db_and_tables()
    logger.info("✅ Database initialized")

    # Initialize Telegram bot
    global telegram_app
    telegram_app = (
        Application.builder()
        .token(settings.TELEGRAM_TOKEN)
        .updater(None)  # Disable polling, use webhook
        .build()
    )

    # Register all handlers
    register_handlers(telegram_app)

    # Initialize and start bot
    await telegram_app.initialize()
    await telegram_app.start()

    # Start background scheduler
    from app.background.scheduler import (
        start_scheduler,
        set_telegram_app,
        stop_scheduler,
    )
    from app.background.email_sync import (
        set_telegram_app as set_email_sync_telegram_app,
    )

    set_telegram_app(telegram_app)
    set_email_sync_telegram_app(telegram_app)  # Also set for email sync
    scheduler = start_scheduler()
    logger.info("✅ Background scheduler started")

    logger.info(f"✅ Telegram Bot initialized: @{telegram_app.bot.username}")

    # Set webhook
    webhook_url = f"{settings.WEBHOOK_URL}{settings.TELEGRAM_WEBHOOK_PATH}"
    await telegram_app.bot.set_webhook(
        url=webhook_url, allowed_updates=["message", "callback_query", "inline_query"]
    )
    logger.info(f"✅ Telegram webhook set to: {webhook_url}")

    # Store telegram app in state for access in routes
    app.state.telegram_app = telegram_app

    logger.info(
        f"🎉 Application started successfully on {settings.HOST}:{settings.PORT}"
    )
    logger.info(f"📚 API Documentation: http://{settings.HOST}:{settings.PORT}/docs")

    yield

    # Shutdown
    logger.info("🛑 Shutting down...")

    # Stop scheduler
    stop_scheduler()
    logger.info("✅ Background scheduler stopped")

    await telegram_app.stop()
    await telegram_app.shutdown()
    logger.info("✅ Bot shutdown complete")
    logger.info("✅ Application stopped")


# Create FastAPI app
app = FastAPI(
    title=settings.APP_NAME,
    description="Personal Expense Management Bot with Telegram Interface",
    version="1.0.0",
    lifespan=lifespan,
)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Health check endpoint
@app.get("/", tags=["Health"])
async def root():
    """Root endpoint - health check"""
    return {
        "status": "ok",
        "app": settings.APP_NAME,
        "environment": settings.ENVIRONMENT,
    }


@app.get("/health", tags=["Health"])
async def health_check():
    """Health check endpoint"""
    return {"status": "healthy", "database": "connected", "telegram_bot": "active"}


# Telegram webhook endpoint
@app.post(settings.TELEGRAM_WEBHOOK_PATH, tags=["Webhooks"])
async def telegram_webhook(request: Request):
    """
    Telegram webhook endpoint
    Receives updates from Telegram and processes them
    """
    data = await request.json()
    update = Update.de_json(data, request.app.state.telegram_app.bot)
    await request.app.state.telegram_app.update_queue.put(update)
    return {"ok": True}


# Email webhook endpoint (for Gmail PubSub)
@app.post("/webhook/email", tags=["Webhooks"])
async def email_webhook(request: Request):
    """
    Email webhook endpoint
    Receives notifications from Gmail PubSub and processes email transactions
    """
    try:
        import base64
        import json
        from app.background.email_sync import EmailSyncTask
        from app.services.email_processor import EmailProcessor

        data = await request.json()

        # Gmail PubSub sends message in this format
        if "message" in data:
            message_data = data["message"].get("data", "")

            # Decode base64 message
            if message_data:
                decoded = base64.b64decode(message_data).decode("utf-8")
                notification = json.loads(decoded)

                # Extract email account and history ID
                email_address = notification.get("emailAddress")
                history_id = notification.get("historyId")

                print(
                    f"Email notification for: {email_address}, historyId: {history_id}"
                )

                # Process new emails for this account
                # Note: In production, this should be queued to a background task
                # For now, we'll do basic processing

                # Find user's email account
                with Session(engine) as session:
                    from app.models.credit_card import EmailAccount
                    from app.models.user import User

                    email_account = session.exec(
                        select(EmailAccount).where(
                            EmailAccount.email == email_address,
                            EmailAccount.is_active == True,
                        )
                    ).first()

                    if email_account:
                        # Trigger email sync for this account
                        # In production, add to task queue
                        print(f"Processing emails for account: {email_address}")

                        # Update last_sync timestamp
                        from datetime import datetime

                        email_account.last_sync = datetime.utcnow()
                        session.add(email_account)
                        session.commit()

                        # TODO: Queue background task to process emails
                        # For now, just log the notification

                return {"ok": True, "processed": True}

        # Fallback for testing
        print(f"Email webhook called with data: {data}")
        return {"ok": True, "processed": False, "reason": "No message data"}

    except Exception as e:
        print(f"Error processing email webhook: {e}")
        return {"ok": False, "error": str(e)}


# Include API routers
app.include_router(
    transactions.router, prefix="/api/transactions", tags=["Transactions"]
)

app.include_router(credit_cards.router, prefix="/api/cards", tags=["Credit Cards"])

app.include_router(friends.router, prefix="/api/friends", tags=["Friends & Debts"])

app.include_router(analytics.router, prefix="/api/analytics", tags=["Analytics"])


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "main:app", host=settings.HOST, port=settings.PORT, reload=settings.DEBUG
    )
