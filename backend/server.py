"""
DrainLoop - Payment Loop Platform Backend
==========================================
Slim entry point: app setup, middleware, router registration, startup/shutdown.
"""

# Load environment FIRST
from config import FRONTEND_URL, ADMIN_EMAIL, ADMIN_PASSWORD

from fastapi import FastAPI
from starlette.middleware.cors import CORSMiddleware
import os
import logging

from database import db, client
from utils.auth_helpers import hash_password, verify_password

# Import route modules
from routes import auth, drains, sessions, payments, webhooks, balance, profile, withdrawals, admin

# App setup
app = FastAPI(title="DrainLoop API", version="1.0.0")

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Register all routers
app.include_router(auth.router)
app.include_router(drains.router)
app.include_router(sessions.router)
app.include_router(payments.router)
app.include_router(webhooks.router)
app.include_router(balance.router)
app.include_router(profile.router)
app.include_router(withdrawals.router)
app.include_router(admin.router)


# Health check
@app.get("/api/health")
async def health_check():
    return {"status": "healthy", "service": "DrainLoop API"}


# Startup: indexes + admin seed
@app.on_event("startup")
async def startup():
    await db.users.create_index("email", unique=True)
    await db.users.create_index("user_id", unique=True)
    await db.drain_templates.create_index("slug", unique=True)
    await db.drain_templates.create_index("creator_id")
    await db.sessions.create_index("session_id", unique=True)
    await db.sessions.create_index("template_id")
    await db.ledger.create_index("payment_id")
    await db.ledger.create_index("session_id")
    await db.ledger.create_index("creator_id")
    await db.user_sessions.create_index("session_token")
    await db.login_attempts.create_index("identifier")
    await db.withdrawals.create_index("creator_id")

    existing = await db.users.find_one({"email": ADMIN_EMAIL})
    if not existing:
        import uuid
        user_id = f"user_{uuid.uuid4().hex[:12]}"
        from datetime import datetime, timezone
        await db.users.insert_one({
            "user_id": user_id,
            "email": ADMIN_EMAIL,
            "name": "Admin",
            "password_hash": hash_password(ADMIN_PASSWORD),
            "picture": None,
            "role": "admin",
            "balance": 0.0,
            "auth_provider": "email",
            "created_at": datetime.now(timezone.utc).isoformat()
        })
        logger.info(f"Admin user created: {ADMIN_EMAIL}")
    elif existing.get("password_hash") and not verify_password(ADMIN_PASSWORD, existing.get("password_hash", "")):
        await db.users.update_one(
            {"email": ADMIN_EMAIL},
            {"$set": {"password_hash": hash_password(ADMIN_PASSWORD)}}
        )
        logger.info("Admin password updated")

    os.makedirs("/app/memory", exist_ok=True)
    with open("/app/memory/test_credentials.md", "w") as f:
        f.write("# Test Credentials\n\n")
        f.write("## Admin Account\n")
        f.write(f"- Email: {ADMIN_EMAIL}\n")
        f.write(f"- Password: {ADMIN_PASSWORD}\n")
        f.write("- Role: admin/creator\n\n")
        f.write("## Auth Endpoints\n")
        f.write("- POST /api/auth/register\n")
        f.write("- POST /api/auth/login\n")
        f.write("- POST /api/auth/logout\n")
        f.write("- GET /api/auth/me\n")
        f.write("- POST /api/auth/refresh\n")
        f.write("- POST /api/auth/session (Google OAuth)\n")

    logger.info("Database indexes created, admin seeded")


# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        FRONTEND_URL,
        "http://localhost:3000"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("shutdown")
async def shutdown():
    client.close()
