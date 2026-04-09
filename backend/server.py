import os
import logging
from contextlib import asynccontextmanager
from datetime import datetime, timezone

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from dotenv import load_dotenv

# Load env before other imports
load_dotenv()

from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware

from database import db, client
from config import FRONTEND_URL
from routes import auth, drains, sessions, payments, webhooks, balance, profile, withdrawals, admin
from utils.limiter import limiter

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: Initialize DB and ensure directories
    logger.info("Starting up SupportLoop backend...")
    
    # Ensure memory directory exists locally (not in /app/ read-only)
    os.makedirs("./memory", exist_ok=True)
    
    # Simple check for Atlas connection
    try:
        await client.admin.command('ping')
        logger.info("Connected to MongoDB Atlas")
    except Exception as e:
        logger.error(f"Failed to connect to MongoDB Atlas: {e}")

    # Seed initial indexes
    await db.users.create_index("email", unique=True)
    await db.users.create_index("user_id", unique=True)
    await db.drain_templates.create_index("template_id", unique=True)
    await db.payments.create_index("session_id", unique=True)
    
    # Seed admin if needed
    admin_email = os.getenv("ADMIN_EMAIL", "vinayjjoshi.310@gmail.com")
    admin_pass = os.getenv("ADMIN_PASSWORD", "DrainLoop2024!")
    
    existing_admin = await db.users.find_one({"email": admin_email})
    if not existing_admin:
        from utils.auth_helpers import hash_password
        await db.users.insert_one({
            "user_id": "admin_root",
            "email": admin_email,
            "name": "Admin",
            "password_hash": hash_password(admin_pass),
            "role": "admin",
            "balance": 0.0,
            "auth_provider": "email",
            "created_at": datetime.now(timezone.utc).isoformat()
        })
    
    logger.info("Database indexes created, admin seeded")
    yield
    # Shutdown
    logger.info("Shutting down SupportLoop backend...")
    client.close()

app = FastAPI(
    title="SupportLoop API",
    description="Backend for Creator Support platform",
    version="1.0.0",
    lifespan=lifespan
)

# CORS - Explicit origins required when allow_credentials=True
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["*"]
)

# Global Exception Handler
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.error(f"Global error: {exc}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error. Check backend logs."}
    )

# Rate Limit Error Handler
@app.exception_handler(RateLimitExceeded)
async def _rate_limit_exceeded_handler(request: Request, exc: RateLimitExceeded):
    return JSONResponse(
        status_code=429,
        content={"detail": "Too many requests. Please slow down and try again later."}
    )

app.state.limiter = limiter
app.add_middleware(SlowAPIMiddleware)

# Include Routers
app.include_router(auth.router)
app.include_router(drains.router)
app.include_router(sessions.router)
app.include_router(payments.router)
app.include_router(webhooks.router)
app.include_router(balance.router)
app.include_router(profile.router)
app.include_router(withdrawals.router)
app.include_router(admin.router)

@app.get("/")
async def root():
    return {
        "name": "SupportLoop API",
        "status": "healthy",
        "timestamp": datetime.now(timezone.utc).isoformat()
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("server:app", host="0.0.0.0", port=8000, reload=True)
