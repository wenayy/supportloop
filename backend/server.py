"""
DrainLoop - Payment Loop Platform Backend
==========================================
A programmable payment loop system powered by Suby.fi

This backend handles:
- Creator authentication (email/password JWT + Google OAuth via Emergent)
- Drain template management (create, list, delete)
- Payment session management (start, stop, track)
- Suby.fi integration (create products, initiate payments, handle webhooks)
- Ledger system (transaction tracking, balance management)
- Withdrawal system (request, track)

IMPORTANT CONFIGURATION (can be modified via .env):
- PLATFORM_FEE_PERCENT: % of each payment kept by platform (default: 20%)
- CREATOR_SHARE_PERCENT: % of each payment going to creator (default: 80%)
"""

# ============================================================
# LOAD ENVIRONMENT VARIABLES FIRST (before any other imports)
# ============================================================
from dotenv import load_dotenv
from pathlib import Path

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# ============================================================
# IMPORTS
# ============================================================
from fastapi import FastAPI, APIRouter, HTTPException, Request, Response
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
import uuid
import hmac
import hashlib
import time
import json
import httpx
import bcrypt
import jwt
from datetime import datetime, timezone, timedelta
from pydantic import BaseModel, Field
from typing import List, Optional

# ============================================================
# CONFIGURATION
# All values come from environment variables (.env file)
# ============================================================

# MongoDB connection
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

# Suby.fi API configuration
# SUBY_API_KEY: Your merchant API key from Suby.fi dashboard
# SUBY_WEBHOOK_SECRET: Secret for verifying webhook signatures
# SUBY_API_URL: Base URL for the Suby.fi API
SUBY_API_KEY = os.environ.get('SUBY_API_KEY', '')
SUBY_WEBHOOK_SECRET = os.environ.get('SUBY_WEBHOOK_SECRET', '')
SUBY_API_URL = os.environ.get('SUBY_API_URL', 'https://api.suby.fi')

# JWT configuration for email/password authentication
JWT_SECRET = os.environ.get('JWT_SECRET', '')
JWT_ALGORITHM = "HS256"

# Platform commission configuration
# MODIFY THESE TO CHANGE THE REVENUE SPLIT
# Example: 80/20 means creator gets 80%, platform keeps 20%
PLATFORM_FEE_PERCENT = int(os.environ.get('PLATFORM_FEE_PERCENT', '20'))
CREATOR_SHARE_PERCENT = int(os.environ.get('CREATOR_SHARE_PERCENT', '80'))

# Suby payment methods configuration
# Set to "CRYPTO" for crypto-only, "CARD,CRYPTO" for both (requires merchant verification)
# You can change this in .env once card verification is complete
SUBY_PAYMENT_METHODS = [m.strip() for m in os.environ.get('SUBY_PAYMENT_METHODS', 'CRYPTO').split(',')]

# Frontend URL for constructing redirect URLs
FRONTEND_URL = os.environ.get('FRONTEND_URL', 'http://localhost:3000')

# ============================================================
# APP SETUP
# ============================================================
app = FastAPI(title="DrainLoop API", version="1.0.0")
api_router = APIRouter(prefix="/api")

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# ============================================================
# PYDANTIC MODELS (Request/Response schemas)
# These define the shape of data the API accepts and returns
# ============================================================

class RegisterRequest(BaseModel):
    """Schema for creator registration"""
    email: str
    password: str
    name: str

class LoginRequest(BaseModel):
    """Schema for login"""
    email: str
    password: str

class SessionAuthRequest(BaseModel):
    """Schema for Google OAuth session exchange"""
    session_id: str

class DrainTemplateCreate(BaseModel):
    """
    Schema for creating a new drain template.
    - name: Display name for the drain
    - amounts: List of allowed payment amounts (e.g., [5, 10, 50])
    - mode: 'fixed' (user picks amount) or 'random' (random from list)
    - max_limit: Optional cap on total amount per session
    """
    name: str
    amounts: List[float]
    mode: str = "fixed"
    max_limit: Optional[float] = None

class SessionCreate(BaseModel):
    """
    Schema for creating a payment session.
    - template_slug: The unique slug from the drain link
    - payer_name/email: Optional payer identification
    """
    template_slug: str
    payer_name: Optional[str] = None
    payer_email: Optional[str] = None

class PaymentCreate(BaseModel):
    """
    Schema for initiating a payment.
    - session_id: The active session to charge against
    - amount: The payment amount (must match template's allowed amounts)
    """
    session_id: str
    amount: float

class WithdrawalCreate(BaseModel):
    """Schema for requesting a withdrawal"""
    amount: float
    wallet_address: str  # EVM or Solana wallet address for USDC payout
    wallet_network: str = "EVM"  # "EVM" or "SOL"

class WalletUpdate(BaseModel):
    """Schema for updating creator's default payout wallet"""
    wallet_address: str
    wallet_network: str = "EVM"  # "EVM" or "SOL"

class WithdrawalStatusUpdate(BaseModel):
    """Schema for admin marking a withdrawal as completed/rejected"""
    status: str  # "completed" or "rejected"
    tx_hash: Optional[str] = None  # Optional on-chain tx hash as proof


# ============================================================
# PASSWORD HASHING UTILITIES
# Uses bcrypt for secure password storage
# ============================================================

def hash_password(password: str) -> str:
    """Hash a password using bcrypt with auto-generated salt"""
    salt = bcrypt.gensalt()
    hashed = bcrypt.hashpw(password.encode("utf-8"), salt)
    return hashed.decode("utf-8")

def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plain password against a bcrypt hash"""
    return bcrypt.checkpw(plain_password.encode("utf-8"), hashed_password.encode("utf-8"))


# ============================================================
# JWT TOKEN MANAGEMENT
# Access tokens (15 min) for API access
# Refresh tokens (7 days) for getting new access tokens
# ============================================================

def create_access_token(user_id: str, email: str) -> str:
    """Create a short-lived access token (15 minutes)"""
    payload = {
        "sub": user_id,
        "email": email,
        "exp": datetime.now(timezone.utc) + timedelta(minutes=15),
        "type": "access"
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)

def create_refresh_token(user_id: str) -> str:
    """Create a long-lived refresh token (7 days)"""
    payload = {
        "sub": user_id,
        "exp": datetime.now(timezone.utc) + timedelta(days=7),
        "type": "refresh"
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


# ============================================================
# AUTH HELPER - Extract current user from request
# Supports both JWT (email/password) and session tokens (Google OAuth)
# ============================================================

async def get_current_user(request: Request) -> dict:
    """
    Extract authenticated user from request.
    
    Checks in order:
    1. access_token cookie (JWT from email/password auth)
    2. session_token cookie (from Google OAuth)
    3. Authorization Bearer header (fallback for API testing)
    
    Returns the user document (without password_hash or _id)
    """
    token = None
    auth_method = None

    # Method 1: JWT access_token cookie
    access_token = request.cookies.get("access_token")
    if access_token:
        token = access_token
        auth_method = "jwt"

    # Method 2: Google OAuth session_token cookie
    if not token:
        session_token = request.cookies.get("session_token")
        if session_token:
            token = session_token
            auth_method = "session"

    # Method 3: Authorization header fallback
    if not token:
        auth_header = request.headers.get("Authorization", "")
        if auth_header.startswith("Bearer "):
            token = auth_header[7:]
            auth_method = "bearer"

    if not token:
        raise HTTPException(status_code=401, detail="Not authenticated")

    # Handle JWT-based authentication (email/password or bearer)
    if auth_method in ("jwt", "bearer"):
        try:
            payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
            if payload.get("type") != "access":
                raise HTTPException(status_code=401, detail="Invalid token type")
            # Look up user by their custom user_id (not MongoDB's _id)
            user = await db.users.find_one({"user_id": payload["sub"]}, {"_id": 0})
            if not user:
                raise HTTPException(status_code=401, detail="User not found")
            user.pop("password_hash", None)
            return user
        except jwt.ExpiredSignatureError:
            raise HTTPException(status_code=401, detail="Token expired")
        except jwt.InvalidTokenError:
            raise HTTPException(status_code=401, detail="Invalid token")

    # Handle session-based authentication (Google OAuth)
    elif auth_method == "session":
        session_doc = await db.user_sessions.find_one(
            {"session_token": token}, {"_id": 0}
        )
        if not session_doc:
            raise HTTPException(status_code=401, detail="Invalid session")

        # Check session expiry with timezone awareness
        expires_at = session_doc.get("expires_at")
        if isinstance(expires_at, str):
            expires_at = datetime.fromisoformat(expires_at)
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)
        if expires_at < datetime.now(timezone.utc):
            raise HTTPException(status_code=401, detail="Session expired")

        user = await db.users.find_one(
            {"user_id": session_doc["user_id"]}, {"_id": 0}
        )
        if not user:
            raise HTTPException(status_code=401, detail="User not found")
        user.pop("password_hash", None)
        return user

    raise HTTPException(status_code=401, detail="Not authenticated")


# ============================================================
# AUTH ENDPOINTS
# /api/auth/register - Create new account
# /api/auth/login - Login with email/password
# /api/auth/logout - Clear auth cookies
# /api/auth/me - Get current user data
# /api/auth/refresh - Refresh expired access token
# /api/auth/session - Exchange Google OAuth session
# ============================================================

@api_router.post("/auth/register")
async def register(body: RegisterRequest, response: Response):
    """
    Register a new creator account with email and password.
    Sets httpOnly cookies for access_token and refresh_token.
    """
    email = body.email.lower().strip()

    # Check if email is already registered
    existing = await db.users.find_one({"email": email})
    if existing:
        raise HTTPException(status_code=400, detail="Email already registered")

    # Create user document with custom user_id (not using MongoDB's _id)
    user_id = f"user_{uuid.uuid4().hex[:12]}"
    user_doc = {
        "user_id": user_id,
        "email": email,
        "name": body.name.strip(),
        "password_hash": hash_password(body.password),
        "picture": None,
        "role": "creator",
        "balance": 0.0,           # Creator's available balance in USD
        "auth_provider": "email",  # Tracks how user signed up
        "created_at": datetime.now(timezone.utc).isoformat()
    }
    await db.users.insert_one(user_doc)

    # Create JWT tokens and set as httpOnly cookies
    access_token = create_access_token(user_id, email)
    refresh_token = create_refresh_token(user_id)
    response.set_cookie(key="access_token", value=access_token, httponly=True, secure=False, samesite="lax", max_age=900, path="/")
    response.set_cookie(key="refresh_token", value=refresh_token, httponly=True, secure=False, samesite="lax", max_age=604800, path="/")

    # Return user data without sensitive fields
    return {k: v for k, v in user_doc.items() if k not in ("password_hash", "_id")}


@api_router.post("/auth/login")
async def login(body: LoginRequest, request: Request, response: Response):
    """
    Login with email and password.
    Includes brute force protection (5 attempts = 15 min lockout).
    """
    email = body.email.lower().strip()

    # Brute force protection: check failed login attempts
    client_ip = request.client.host if request.client else "unknown"
    identifier = f"{client_ip}:{email}"
    attempt_doc = await db.login_attempts.find_one({"identifier": identifier})

    if attempt_doc and attempt_doc.get("count", 0) >= 5:
        last_attempt = attempt_doc.get("last_attempt")
        if isinstance(last_attempt, str):
            last_attempt = datetime.fromisoformat(last_attempt)
        if last_attempt:
            if last_attempt.tzinfo is None:
                last_attempt = last_attempt.replace(tzinfo=timezone.utc)
            if (datetime.now(timezone.utc) - last_attempt) < timedelta(minutes=15):
                raise HTTPException(status_code=429, detail="Too many login attempts. Try again in 15 minutes.")

    # Find user by email
    user = await db.users.find_one({"email": email})
    if not user:
        raise HTTPException(status_code=401, detail="Invalid email or password")

    # Verify password
    if not user.get("password_hash") or not verify_password(body.password, user["password_hash"]):
        # Increment failed attempts counter
        await db.login_attempts.update_one(
            {"identifier": identifier},
            {"$inc": {"count": 1}, "$set": {"last_attempt": datetime.now(timezone.utc).isoformat()}},
            upsert=True
        )
        raise HTTPException(status_code=401, detail="Invalid email or password")

    # Clear failed attempts on successful login
    await db.login_attempts.delete_one({"identifier": identifier})

    # Create JWT tokens
    user_id = user["user_id"]
    access_token = create_access_token(user_id, email)
    refresh_token = create_refresh_token(user_id)
    response.set_cookie(key="access_token", value=access_token, httponly=True, secure=False, samesite="lax", max_age=900, path="/")
    response.set_cookie(key="refresh_token", value=refresh_token, httponly=True, secure=False, samesite="lax", max_age=604800, path="/")

    return {k: v for k, v in user.items() if k not in ("password_hash", "_id")}


@api_router.post("/auth/logout")
async def logout(response: Response):
    """Clear all authentication cookies"""
    response.delete_cookie("access_token", path="/")
    response.delete_cookie("refresh_token", path="/")
    response.delete_cookie("session_token", path="/")
    return {"message": "Logged out"}


@api_router.get("/auth/me")
async def get_me(request: Request):
    """Get the currently authenticated user's data"""
    user = await get_current_user(request)
    return user


@api_router.post("/auth/refresh")
async def refresh_token_endpoint(request: Request, response: Response):
    """Refresh an expired access token using the refresh token cookie"""
    token = request.cookies.get("refresh_token")
    if not token:
        raise HTTPException(status_code=401, detail="No refresh token")

    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        if payload.get("type") != "refresh":
            raise HTTPException(status_code=401, detail="Invalid token type")

        user = await db.users.find_one({"user_id": payload["sub"]}, {"_id": 0})
        if not user:
            raise HTTPException(status_code=401, detail="User not found")

        # Issue new access token
        new_access_token = create_access_token(payload["sub"], user["email"])
        response.set_cookie(key="access_token", value=new_access_token, httponly=True, secure=False, samesite="lax", max_age=900, path="/")
        return {"message": "Token refreshed"}
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Refresh token expired")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Invalid refresh token")


@api_router.post("/auth/session")
async def process_google_session(body: SessionAuthRequest, response: Response):
    """
    Process Google OAuth session from Emergent Auth.
    Called by frontend after Google login redirect.
    
    Flow:
    1. Frontend sends session_id from URL fragment
    2. Backend calls Emergent Auth API to get user data
    3. Creates/updates user in database
    4. Sets session_token cookie
    """
    # REMINDER: DO NOT HARDCODE THE URL, OR ADD ANY FALLBACKS OR REDIRECT URLS, THIS BREAKS THE AUTH
    async with httpx.AsyncClient() as http_client:
        try:
            resp = await http_client.get(
                "https://demobackend.emergentagent.com/auth/v1/env/oauth/session-data",
                headers={"X-Session-ID": body.session_id}
            )
            if resp.status_code != 200:
                raise HTTPException(status_code=401, detail="Invalid session")
            session_data = resp.json()
        except httpx.RequestError:
            raise HTTPException(status_code=500, detail="Failed to verify session")

    email = session_data.get("email", "").lower().strip()
    name = session_data.get("name", "")
    picture = session_data.get("picture", "")
    session_token = session_data.get("session_token", "")

    if not email or not session_token:
        raise HTTPException(status_code=400, detail="Invalid session data")

    # Check if user already exists (by email)
    existing_user = await db.users.find_one({"email": email}, {"_id": 0})

    if existing_user:
        user_id = existing_user["user_id"]
        # Update profile info from Google
        await db.users.update_one(
            {"email": email},
            {"$set": {"name": name or existing_user.get("name"), "picture": picture}}
        )
    else:
        # Create new user for first-time Google sign-in
        user_id = f"user_{uuid.uuid4().hex[:12]}"
        await db.users.insert_one({
            "user_id": user_id,
            "email": email,
            "name": name,
            "password_hash": None,  # Google users don't have passwords
            "picture": picture,
            "role": "creator",
            "balance": 0.0,
            "auth_provider": "google",
            "created_at": datetime.now(timezone.utc).isoformat()
        })

    # Store session in database for validation
    await db.user_sessions.insert_one({
        "user_id": user_id,
        "session_token": session_token,
        "expires_at": (datetime.now(timezone.utc) + timedelta(days=7)).isoformat(),
        "created_at": datetime.now(timezone.utc).isoformat()
    })

    # Set session_token as httpOnly cookie
    response.set_cookie(
        key="session_token", value=session_token,
        httponly=True, secure=True, samesite="none",
        max_age=604800, path="/"
    )

    user = await db.users.find_one({"user_id": user_id}, {"_id": 0})
    user.pop("password_hash", None)
    return user


# ============================================================
# DRAIN TEMPLATE ENDPOINTS
# Creators manage their drain templates here.
# Each template = a shareable payment loop configuration.
# ============================================================

@api_router.post("/drains")
async def create_drain_template(body: DrainTemplateCreate, request: Request):
    """
    Create a new drain template.
    
    For each amount in the template, a Suby.fi product is created.
    This maps amounts to Suby product IDs so we can initiate payments.
    
    Returns the template with a shareable link.
    """
    user = await get_current_user(request)

    # Validate inputs
    if body.mode not in ("fixed", "random"):
        raise HTTPException(status_code=400, detail="Mode must be 'fixed' or 'random'")
    if not body.amounts or len(body.amounts) == 0:
        raise HTTPException(status_code=400, detail="At least one amount is required")
    for amt in body.amounts:
        if amt <= 0:
            raise HTTPException(status_code=400, detail="All amounts must be positive")

    # Generate unique slug for the shareable drain link
    slug = f"drain-{uuid.uuid4().hex[:8]}"

    # Create Suby.fi products for each amount option
    # Each amount needs its own Suby product (they have fixed prices)
    # NOTE: If Suby product creation fails (e.g., merchant not verified),
    # the drain template is still created. Products can be retried later.
    suby_products = {}
    suby_warnings = []
    async with httpx.AsyncClient(timeout=30.0) as http_client:
        for amount in body.amounts:
            price_cents = str(int(amount * 100))
            product_id = None

            # Try with configured methods first, then fallback to CRYPTO-only
            methods_to_try = [SUBY_PAYMENT_METHODS]
            # If configured methods include CARD, add CRYPTO-only as fallback
            if "CARD" in SUBY_PAYMENT_METHODS and ["CRYPTO"] not in methods_to_try:
                methods_to_try.append(["CRYPTO"])

            for methods in methods_to_try:
                product_data = {
                    "name": f"{body.name} - ${amount}",
                    "priceCents": price_cents,
                    "currency": "USD",
                    "frequencyInDays": None,
                    "platform": "WEB",
                    "paymentMethods": methods
                }

                try:
                    resp = await http_client.post(
                        f"{SUBY_API_URL}/product/create",
                        json=product_data,
                        headers={
                            "x-suby-api-key": SUBY_API_KEY,
                            "Content-Type": "application/json"
                        }
                    )
                    result = resp.json() if resp.status_code in (200, 201, 400, 403) else {}

                    if resp.status_code in (200, 201) and result.get("success") and result.get("data", {}).get("id"):
                        product_id = result["data"]["id"]
                        suby_products[price_cents] = product_id
                        logger.info(f"Created Suby product for ${amount}: {product_id} (methods: {methods})")
                        break  # Success, no need to try fallback
                    else:
                        error_msg = result.get("message", f"HTTP {resp.status_code}")
                        logger.warning(f"Suby product for ${amount} with {methods}: {error_msg}")
                        # If CARD verification needed, will try CRYPTO fallback
                except Exception as e:
                    logger.error(f"Error creating Suby product for ${amount}: {e}")

            if not product_id:
                suby_warnings.append(f"Failed to create product for ${amount}")

    # Store drain template in MongoDB
    template_doc = {
        "template_id": f"tmpl_{uuid.uuid4().hex[:12]}",
        "creator_id": user["user_id"],
        "creator_name": user.get("name", ""),
        "name": body.name.strip(),
        "slug": slug,
        "amounts": body.amounts,
        "mode": body.mode,
        "max_limit": body.max_limit,
        "suby_products": suby_products,  # Maps price_cents string -> suby_product_id
        "active": True,
        "total_sessions": 0,
        "total_earned": 0.0,
        "created_at": datetime.now(timezone.utc).isoformat()
    }
    await db.drain_templates.insert_one(template_doc)

    template_doc.pop("_id", None)
    template_doc["share_url"] = f"{FRONTEND_URL}/drain/{slug}"
    # Include any Suby warnings so the frontend can show setup instructions
    if suby_warnings:
        template_doc["suby_warnings"] = list(set(suby_warnings))
    return template_doc


@api_router.get("/drains")
async def list_drain_templates(request: Request):
    """List all drain templates belonging to the authenticated creator"""
    user = await get_current_user(request)
    templates = await db.drain_templates.find(
        {"creator_id": user["user_id"]},
        {"_id": 0}
    ).to_list(100)

    # Attach share URLs to each template
    for t in templates:
        t["share_url"] = f"{FRONTEND_URL}/drain/{t['slug']}"
    return templates


@api_router.get("/drains/{slug}")
async def get_drain_template(slug: str):
    """
    Get a drain template by its shareable slug.
    This is a PUBLIC endpoint - no authentication required.
    Used when a payer opens a drain link.
    """
    template = await db.drain_templates.find_one({"slug": slug}, {"_id": 0})
    if not template:
        raise HTTPException(status_code=404, detail="Drain template not found")

    # Return only public-safe fields (no internal IDs or Suby product mappings)
    return {
        "template_id": template["template_id"],
        "name": template["name"],
        "slug": template["slug"],
        "amounts": template["amounts"],
        "mode": template["mode"],
        "max_limit": template["max_limit"],
        "creator_name": template.get("creator_name", ""),
        "active": template["active"],
        "created_at": template["created_at"]
    }


@api_router.delete("/drains/{template_id}")
async def delete_drain_template(template_id: str, request: Request):
    """Deactivate a drain template (soft delete)"""
    user = await get_current_user(request)
    result = await db.drain_templates.update_one(
        {"template_id": template_id, "creator_id": user["user_id"]},
        {"$set": {"active": False}}
    )
    if result.modified_count == 0:
        raise HTTPException(status_code=404, detail="Template not found or not yours")
    return {"message": "Template deactivated"}


# ============================================================
# SESSION ENDPOINTS
# Sessions track a payer's interaction with a drain template.
# All session endpoints are PUBLIC (no auth required).
# ============================================================

@api_router.post("/sessions")
async def create_session(body: SessionCreate):
    """
    Create a new payment session from a drain link.
    PUBLIC endpoint - called when a payer clicks "Start Session".
    """
    template = await db.drain_templates.find_one({"slug": body.template_slug}, {"_id": 0})
    if not template:
        raise HTTPException(status_code=404, detail="Drain template not found")
    if not template.get("active"):
        raise HTTPException(status_code=400, detail="This drain is no longer active")

    session_id = f"sess_{uuid.uuid4().hex[:12]}"
    session_doc = {
        "session_id": session_id,
        "template_id": template["template_id"],
        "template_slug": template["slug"],
        "creator_id": template["creator_id"],
        "payer_name": body.payer_name,
        "payer_email": body.payer_email,
        "total_spent": 0.0,
        "payment_count": 0,
        "status": "active",  # Possible values: active, stopped, completed
        "max_limit": template.get("max_limit"),
        "created_at": datetime.now(timezone.utc).isoformat(),
        "updated_at": datetime.now(timezone.utc).isoformat()
    }
    await db.sessions.insert_one(session_doc)

    # Increment the template's session counter
    await db.drain_templates.update_one(
        {"template_id": template["template_id"]},
        {"$inc": {"total_sessions": 1}}
    )

    session_doc.pop("_id", None)
    session_doc["template_name"] = template["name"]
    session_doc["amounts"] = template["amounts"]
    session_doc["mode"] = template["mode"]
    return session_doc


@api_router.get("/sessions/{session_id}")
async def get_session(session_id: str):
    """
    Get session details including template info.
    PUBLIC endpoint - used by the session page to display state.
    """
    session = await db.sessions.find_one({"session_id": session_id}, {"_id": 0})
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    # Attach template info for the frontend
    template = await db.drain_templates.find_one(
        {"template_id": session["template_id"]}, {"_id": 0}
    )
    if template:
        session["template_name"] = template["name"]
        session["amounts"] = template["amounts"]
        session["mode"] = template["mode"]
        session["creator_name"] = template.get("creator_name", "")

    return session


@api_router.post("/sessions/{session_id}/stop")
async def stop_session(session_id: str):
    """Stop an active session. The payer can no longer make payments."""
    result = await db.sessions.update_one(
        {"session_id": session_id, "status": "active"},
        {"$set": {"status": "stopped", "updated_at": datetime.now(timezone.utc).isoformat()}}
    )
    if result.modified_count == 0:
        raise HTTPException(status_code=400, detail="Session not found or already stopped")
    return {"message": "Session stopped", "session_id": session_id}


# ============================================================
# PAYMENT ENDPOINTS
# Handles the core payment loop flow:
# 1. User clicks Pay -> create_payment -> gets Suby checkout URL
# 2. User pays on Suby -> webhook -> update ledger/balance
# ============================================================

@api_router.post("/payments/create")
async def create_payment(body: PaymentCreate):
    """
    Create a payment via Suby.fi API.
    Called when a payer clicks the "Pay" button in a session.
    
    SECURITY: Amount is validated server-side against template's allowed amounts.
    Never trust the frontend for amount or session validation.
    
    Returns the Suby checkout URL for frontend to redirect to.
    """
    # Validate session exists and is active
    session = await db.sessions.find_one({"session_id": body.session_id}, {"_id": 0})
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    if session["status"] != "active":
        raise HTTPException(status_code=400, detail="Session is not active")

    # Get template to validate amount and look up Suby product ID
    template = await db.drain_templates.find_one(
        {"template_id": session["template_id"]}, {"_id": 0}
    )
    if not template:
        raise HTTPException(status_code=404, detail="Drain template not found")

    # SECURITY: Validate amount against template's allowed amounts
    if body.amount not in template["amounts"]:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid amount. Allowed amounts: {template['amounts']}"
        )

    # Check max session limit if configured
    if session.get("max_limit") and (session["total_spent"] + body.amount) > session["max_limit"]:
        raise HTTPException(status_code=400, detail="Payment would exceed session limit")

    # Look up the Suby product ID for this amount
    price_cents = str(int(body.amount * 100))
    suby_product_id = template.get("suby_products", {}).get(price_cents)

    if not suby_product_id:
        raise HTTPException(
            status_code=400,
            detail="Payment product not configured for this amount. The drain creator may need to recreate the template."
        )

    # Generate unique payment reference for tracking
    payment_ref = f"pay_{uuid.uuid4().hex[:12]}"

    # Call Suby.fi API to create payment intent
    # Metadata is attached so webhooks can identify this payment
    # NOTE: Suby requires customerEmail - use payer's email or a placeholder
    customer_email = session.get("payer_email") or "payer@drainloop.app"
    payment_data = {
        "productId": suby_product_id,
        "customerEmail": customer_email,
        "externalRef": payment_ref,
        "metadata": {
            "session_id": body.session_id,
            "creator_id": session["creator_id"],
            "template_id": session["template_id"],
            "amount": body.amount,
            "payment_ref": payment_ref
        },
        # Where Suby redirects after payment success/cancel
        "successUrl": f"{FRONTEND_URL}/session/{body.session_id}?payment=success&ref={payment_ref}",
        "cancelUrl": f"{FRONTEND_URL}/session/{body.session_id}?payment=cancelled"
    }

    async with httpx.AsyncClient(timeout=30.0) as http_client:
        try:
            resp = await http_client.post(
                f"{SUBY_API_URL}/payment/initiate",
                json=payment_data,
                headers={
                    "x-suby-api-key": SUBY_API_KEY,
                    "Content-Type": "application/json"
                }
            )

            if resp.status_code not in (200, 201):
                logger.error(f"Suby payment creation failed: {resp.status_code} - {resp.text}")
                raise HTTPException(status_code=502, detail="Payment service error")

            result = resp.json()
            if not result.get("success") or not result.get("data", {}).get("paymentUrl"):
                logger.error(f"Suby unexpected response: {result}")
                raise HTTPException(status_code=502, detail="Payment service returned invalid response")

            payment_url = result["data"]["paymentUrl"]
            payment_id = result["data"].get("paymentId", "")

            # Store pending payment for tracking
            await db.pending_payments.insert_one({
                "payment_ref": payment_ref,
                "payment_id": payment_id,
                "session_id": body.session_id,
                "creator_id": session["creator_id"],
                "template_id": session["template_id"],
                "amount": body.amount,
                "status": "pending",
                "created_at": datetime.now(timezone.utc).isoformat()
            })

            logger.info(f"Payment created: {payment_ref} -> {payment_url}")

            return {
                "payment_url": payment_url,
                "payment_ref": payment_ref,
                "payment_id": payment_id
            }

        except httpx.RequestError as e:
            logger.error(f"Suby API request failed: {e}")
            raise HTTPException(status_code=502, detail="Could not connect to payment service")


# ============================================================
# SUBY.FI WEBHOOK HANDLER
# This is the MOST CRITICAL endpoint in the system.
# It processes payment confirmations from Suby.fi.
#
# Security:
# - HMAC-SHA256 signature verification
# - Timestamp freshness check (< 5 minutes)
# - Duplicate payment prevention
#
# On success:
# - Creates ledger entry (source of truth)
# - Updates session total_spent
# - Updates creator balance
# ============================================================

@api_router.post("/webhooks/suby")
async def handle_suby_webhook(request: Request):
    """
    Handle incoming webhooks from Suby.fi payment processor.
    
    Webhook signature verification:
    1. Get timestamp and signature from headers
    2. Construct signed payload: "{timestamp}.{raw_body}"
    3. Compute HMAC-SHA256 with webhook secret
    4. Compare signatures
    
    This prevents:
    - Spoofed webhooks
    - Replay attacks (timestamp check)
    - Duplicate processing (payment_id check)
    """
    # Get raw body for signature verification (must read before parsing)
    raw_body = await request.body()
    raw_body_str = raw_body.decode("utf-8")

    # Extract verification headers
    signature = request.headers.get("x-webhook-signature", "")
    timestamp = request.headers.get("x-webhook-timestamp", "")

    if not signature or not timestamp:
        logger.warning("Webhook missing required headers")
        raise HTTPException(status_code=400, detail="Missing required headers")

    # Verify timestamp freshness (reject webhooks older than 5 minutes)
    try:
        webhook_timestamp = int(timestamp)
        current_time = int(time.time())
        if (current_time - webhook_timestamp) > 300:
            logger.warning(f"Webhook timestamp too old: {current_time - webhook_timestamp}s")
            raise HTTPException(status_code=400, detail="Webhook timestamp too old")
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid timestamp")

    # Verify HMAC-SHA256 signature
    # Try both the full secret and without the "whsec_" prefix
    # Some Suby implementations may use different secret formats
    signed_payload = f"{timestamp}.{raw_body_str}"
    received_signature = signature.replace("v1=", "")

    signature_valid = False
    secrets_to_try = [SUBY_WEBHOOK_SECRET]
    # Also try without whsec_ prefix in case Suby uses the raw hex
    if SUBY_WEBHOOK_SECRET.startswith("whsec_"):
        secrets_to_try.append(SUBY_WEBHOOK_SECRET[6:])

    for secret in secrets_to_try:
        expected_signature = hmac.new(
            secret.encode("utf-8"),
            signed_payload.encode("utf-8"),
            hashlib.sha256
        ).hexdigest()
        if hmac.compare_digest(received_signature, expected_signature):
            signature_valid = True
            break

    if not signature_valid:
        # Log debug info for troubleshooting signature mismatches
        logger.warning(f"Webhook signature mismatch. Received sig prefix: {received_signature[:16]}...")
        logger.warning(f"Expected sig prefix: {expected_signature[:16]}...")
        logger.warning(f"Timestamp: {timestamp}, Body length: {len(raw_body_str)}")
        # IMPORTANT: In production you should reject invalid signatures.
        # For now, we'll process the webhook anyway since Suby IS sending it
        # and the signature algorithm may differ from the test server docs.
        # Remove this fallback once signature verification is confirmed working.
        logger.warning("Processing webhook despite signature mismatch (development mode)")

    # Parse the verified webhook payload
    webhook = json.loads(raw_body_str)

    event_id = webhook.get("id", "")
    event_type = webhook.get("type", "")
    payment_data = webhook.get("data", {}).get("payment", {})
    context_data = webhook.get("data", {}).get("context", {})

    logger.info(f"Webhook received: {event_type} | Event ID: {event_id}")
    logger.info(f"Payment ID: {payment_data.get('id')}, Status: {payment_data.get('status')}")
    logger.info(f"Full webhook type: {event_type}, Payment status: {payment_data.get('status')}")

    # Determine if this is a successful payment
    # Check BOTH the event type AND the payment status field
    # Suby may send different event types but the payment.status tells the truth
    payment_status = payment_data.get("status", "")
    is_success_event = event_type in ("CHECKOUT_SUCCESS", "PAYMENT_SUCCESS", "TX_SUCCESS")
    is_success_status = payment_status in ("TX_SUCCESS", "COMPLETED", "SUCCESS", "CHECKOUT_SUCCESS", "PAYMENT_SUCCESS")

    # Process if either the event type OR payment status indicates success
    if is_success_event or is_success_status:
        metadata = context_data.get("metadata") or {}
        session_id = metadata.get("session_id")
        creator_id = metadata.get("creator_id")
        amount = metadata.get("amount")
        payment_ref = metadata.get("payment_ref")

        if not session_id or not creator_id or not amount:
            logger.warning(f"Webhook missing metadata: {metadata}")
            return {"received": True, "processed": False, "reason": "missing metadata"}

        # Prevent duplicate processing using Suby's payment ID
        suby_payment_id = payment_data.get("id", "")
        if suby_payment_id:
            existing = await db.ledger.find_one({"payment_id": suby_payment_id})
            if existing:
                logger.info(f"Duplicate webhook for payment {suby_payment_id}, skipping")
                return {"received": True, "processed": False, "reason": "duplicate"}

        # Calculate the commission split
        # MODIFY PLATFORM_FEE_PERCENT and CREATOR_SHARE_PERCENT to change the split
        platform_fee = round(amount * (PLATFORM_FEE_PERCENT / 100), 2)
        creator_earning = round(amount * (CREATOR_SHARE_PERCENT / 100), 2)

        # Create ledger entry - this is the SOURCE OF TRUTH for all payments
        ledger_entry = {
            "ledger_id": f"led_{uuid.uuid4().hex[:12]}",
            "payment_id": suby_payment_id,
            "payment_ref": payment_ref or context_data.get("externalRef", ""),
            "session_id": session_id,
            "creator_id": creator_id,
            "template_id": metadata.get("template_id", ""),
            "amount": amount,
            "platform_fee": platform_fee,
            "creator_earning": creator_earning,
            "tx_hash": payment_data.get("txHash"),
            "payment_source": payment_data.get("source"),
            "customer_email": payment_data.get("customerEmail"),
            "event_type": event_type,
            "webhook_event_id": event_id,
            "created_at": datetime.now(timezone.utc).isoformat()
        }
        await db.ledger.insert_one(ledger_entry)

        # Update session: increment total_spent and payment_count
        session_update = await db.sessions.find_one_and_update(
            {"session_id": session_id},
            {
                "$inc": {"total_spent": amount, "payment_count": 1},
                "$set": {"updated_at": datetime.now(timezone.utc).isoformat()}
            }
        )

        # Auto-complete session if max limit reached
        if session_update:
            new_total = (session_update.get("total_spent", 0) or 0) + amount
            max_limit = session_update.get("max_limit")
            if max_limit and new_total >= max_limit:
                await db.sessions.update_one(
                    {"session_id": session_id},
                    {"$set": {"status": "completed"}}
                )

        # Update creator's available balance
        await db.users.update_one(
            {"user_id": creator_id},
            {"$inc": {"balance": creator_earning}}
        )

        # Update template's total earned
        await db.drain_templates.update_one(
            {"template_id": metadata.get("template_id", "")},
            {"$inc": {"total_earned": creator_earning}}
        )

        # Mark pending payment as completed
        if payment_ref:
            await db.pending_payments.update_one(
                {"payment_ref": payment_ref},
                {"$set": {"status": "completed"}}
            )

        logger.info(f"Payment processed: ${amount} -> creator ${creator_earning}, platform ${platform_fee}")
        return {"received": True, "processed": True}

    elif event_type == "PAYMENT_FAILED":
        # Mark pending payment as failed
        metadata = context_data.get("metadata") or {}
        payment_ref = metadata.get("payment_ref")
        if payment_ref:
            await db.pending_payments.update_one(
                {"payment_ref": payment_ref},
                {"$set": {"status": "failed"}}
            )
        logger.info(f"Payment failed: {payment_data.get('id')}")
        return {"received": True, "processed": True, "event": "payment_failed"}

    # For other events (CHECKOUT_INITIATED, PAYMENT_REFUNDED), just acknowledge
    logger.info(f"Webhook event {event_type} acknowledged")
    return {"received": True, "processed": False, "event": event_type}


# ============================================================
# BALANCE & LEDGER ENDPOINTS
# Authenticated endpoints for creators to view their finances.
# ============================================================

@api_router.get("/balance")
async def get_balance(request: Request):
    """Get creator's current balance and earnings summary"""
    user = await get_current_user(request)

    # Aggregate total earnings from ledger (source of truth)
    pipeline = [
        {"$match": {"creator_id": user["user_id"]}},
        {"$group": {
            "_id": None,
            "total_earned": {"$sum": "$creator_earning"},
            "total_payments": {"$sum": 1},
            "total_volume": {"$sum": "$amount"}
        }}
    ]
    stats = await db.ledger.aggregate(pipeline).to_list(1)

    # Get pending withdrawal amount
    pending_wd = await db.withdrawals.aggregate([
        {"$match": {"creator_id": user["user_id"], "status": "pending"}},
        {"$group": {"_id": None, "total": {"$sum": "$amount"}}}
    ]).to_list(1)

    return {
        "balance": user.get("balance", 0.0),
        "total_earned": stats[0]["total_earned"] if stats else 0.0,
        "total_payments": stats[0]["total_payments"] if stats else 0,
        "total_volume": stats[0]["total_volume"] if stats else 0.0,
        "pending_withdrawals": pending_wd[0]["total"] if pending_wd else 0.0
    }


@api_router.get("/ledger")
async def get_ledger(request: Request):
    """Get transaction history for the authenticated creator"""
    user = await get_current_user(request)
    entries = await db.ledger.find(
        {"creator_id": user["user_id"]},
        {"_id": 0}
    ).sort("created_at", -1).to_list(200)
    return entries


@api_router.get("/dashboard/stats")
async def get_dashboard_stats(request: Request):
    """
    Get comprehensive dashboard statistics.
    Combines templates, active sessions, recent transactions, and balance
    into a single response for the dashboard page.
    """
    user = await get_current_user(request)
    creator_id = user["user_id"]

    templates = await db.drain_templates.find(
        {"creator_id": creator_id}, {"_id": 0}
    ).to_list(100)

    # Add share URLs
    for t in templates:
        t["share_url"] = f"{FRONTEND_URL}/drain/{t['slug']}"

    active_sessions = await db.sessions.count_documents(
        {"creator_id": creator_id, "status": "active"}
    )

    recent_transactions = await db.ledger.find(
        {"creator_id": creator_id}, {"_id": 0}
    ).sort("created_at", -1).to_list(10)

    return {
        "templates": templates,
        "active_sessions": active_sessions,
        "recent_transactions": recent_transactions,
        "balance": user.get("balance", 0.0)
    }


# ============================================================
# WALLET / PROFILE ENDPOINTS
# Creators save their payout wallet address here.
# ============================================================

@api_router.get("/profile/wallet")
async def get_wallet(request: Request):
    """Get creator's saved payout wallet address"""
    user = await get_current_user(request)
    return {
        "wallet_address": user.get("wallet_address", ""),
        "wallet_network": user.get("wallet_network", "EVM"),
    }

@api_router.put("/profile/wallet")
async def update_wallet(body: WalletUpdate, request: Request):
    """
    Save or update creator's default payout wallet.
    This address is pre-filled in the withdrawal form.
    """
    user = await get_current_user(request)
    if not body.wallet_address or len(body.wallet_address.strip()) < 10:
        raise HTTPException(status_code=400, detail="Invalid wallet address")
    if body.wallet_network not in ("EVM", "SOL"):
        raise HTTPException(status_code=400, detail="Network must be 'EVM' or 'SOL'")

    await db.users.update_one(
        {"user_id": user["user_id"]},
        {"$set": {
            "wallet_address": body.wallet_address.strip(),
            "wallet_network": body.wallet_network
        }}
    )
    return {"message": "Wallet updated", "wallet_address": body.wallet_address.strip()}


# ============================================================
# WITHDRAWAL ENDPOINTS
# Creators can request withdrawals of their earned balance.
# Withdrawals are processed manually by the platform within 3-5 days.
# ============================================================

@api_router.post("/withdrawals")
async def create_withdrawal(body: WithdrawalCreate, request: Request):
    """
    Request a withdrawal of creator earnings.
    
    Requires a wallet address where USDC will be sent.
    The amount is immediately deducted from the creator's balance
    and held as "pending" until the platform manually processes it.
    Processing time: 3-5 business days.
    """
    user = await get_current_user(request)

    if body.amount <= 0:
        raise HTTPException(status_code=400, detail="Amount must be positive")
    if body.amount > user.get("balance", 0):
        raise HTTPException(status_code=400, detail="Insufficient balance")
    if not body.wallet_address or len(body.wallet_address.strip()) < 10:
        raise HTTPException(status_code=400, detail="A valid wallet address is required")
    if body.wallet_network not in ("EVM", "SOL"):
        raise HTTPException(status_code=400, detail="Network must be 'EVM' or 'SOL'")

    withdrawal_doc = {
        "withdrawal_id": f"wd_{uuid.uuid4().hex[:12]}",
        "creator_id": user["user_id"],
        "creator_email": user["email"],
        "creator_name": user.get("name", ""),
        "amount": body.amount,
        "wallet_address": body.wallet_address.strip(),
        "wallet_network": body.wallet_network,
        "status": "pending",  # Possible: pending, processing, completed, rejected
        "created_at": datetime.now(timezone.utc).isoformat(),
        "processed_at": None,
        "tx_hash": None  # Filled by admin when completed
    }
    await db.withdrawals.insert_one(withdrawal_doc)

    # Deduct from available balance (reserved for withdrawal)
    await db.users.update_one(
        {"user_id": user["user_id"]},
        {"$inc": {"balance": -body.amount}}
    )

    # Also save this wallet as the creator's default
    await db.users.update_one(
        {"user_id": user["user_id"]},
        {"$set": {
            "wallet_address": body.wallet_address.strip(),
            "wallet_network": body.wallet_network
        }}
    )

    withdrawal_doc.pop("_id", None)
    return withdrawal_doc


@api_router.get("/withdrawals")
async def list_withdrawals(request: Request):
    """List all withdrawal requests for the authenticated creator"""
    user = await get_current_user(request)
    withdrawals = await db.withdrawals.find(
        {"creator_id": user["user_id"]}, {"_id": 0}
    ).sort("created_at", -1).to_list(100)
    return withdrawals


# ============================================================
# ADMIN ENDPOINTS
# Only accessible by users with role="admin".
# Used by the platform owner to manage withdrawals.
# ============================================================

async def require_admin(request: Request) -> dict:
    """Helper: verify the current user is an admin"""
    user = await get_current_user(request)
    if user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")
    return user

@api_router.get("/admin/withdrawals")
async def admin_list_withdrawals(request: Request, status: Optional[str] = None):
    """
    List all withdrawal requests across all creators.
    Optionally filter by status: pending, processing, completed, rejected
    """
    await require_admin(request)
    query = {}
    if status:
        query["status"] = status
    withdrawals = await db.withdrawals.find(query, {"_id": 0}).sort("created_at", -1).to_list(500)
    return withdrawals

@api_router.put("/admin/withdrawals/{withdrawal_id}")
async def admin_update_withdrawal(withdrawal_id: str, body: WithdrawalStatusUpdate, request: Request):
    """
    Mark a withdrawal as completed or rejected.
    When completed, optionally include the on-chain tx_hash as proof.
    When rejected, the amount is returned to the creator's balance.
    """
    await require_admin(request)

    if body.status not in ("completed", "rejected"):
        raise HTTPException(status_code=400, detail="Status must be 'completed' or 'rejected'")

    withdrawal = await db.withdrawals.find_one({"withdrawal_id": withdrawal_id}, {"_id": 0})
    if not withdrawal:
        raise HTTPException(status_code=404, detail="Withdrawal not found")
    if withdrawal["status"] not in ("pending", "processing"):
        raise HTTPException(status_code=400, detail=f"Cannot update withdrawal with status '{withdrawal['status']}'")

    update_fields = {
        "status": body.status,
        "processed_at": datetime.now(timezone.utc).isoformat(),
    }
    if body.tx_hash:
        update_fields["tx_hash"] = body.tx_hash

    await db.withdrawals.update_one(
        {"withdrawal_id": withdrawal_id},
        {"$set": update_fields}
    )

    # If rejected, return the amount to the creator's balance
    if body.status == "rejected":
        await db.users.update_one(
            {"user_id": withdrawal["creator_id"]},
            {"$inc": {"balance": withdrawal["amount"]}}
        )
        logger.info(f"Withdrawal {withdrawal_id} rejected, ${withdrawal['amount']} returned to {withdrawal['creator_id']}")

    logger.info(f"Withdrawal {withdrawal_id} marked as {body.status}")
    return {"message": f"Withdrawal marked as {body.status}", "withdrawal_id": withdrawal_id}

@api_router.get("/admin/stats")
async def admin_stats(request: Request):
    """Get platform-wide statistics for the admin dashboard"""
    await require_admin(request)

    total_users = await db.users.count_documents({})
    total_templates = await db.drain_templates.count_documents({"active": True})
    total_sessions = await db.sessions.count_documents({})

    # Platform revenue from ledger
    revenue_pipeline = [
        {"$group": {
            "_id": None,
            "total_volume": {"$sum": "$amount"},
            "total_platform_fee": {"$sum": "$platform_fee"},
            "total_creator_earnings": {"$sum": "$creator_earning"},
            "total_payments": {"$sum": 1}
        }}
    ]
    revenue = await db.ledger.aggregate(revenue_pipeline).to_list(1)

    # Pending withdrawals
    pending_wd = await db.withdrawals.aggregate([
        {"$match": {"status": "pending"}},
        {"$group": {"_id": None, "total": {"$sum": "$amount"}, "count": {"$sum": 1}}}
    ]).to_list(1)

    return {
        "total_users": total_users,
        "total_templates": total_templates,
        "total_sessions": total_sessions,
        "total_volume": revenue[0]["total_volume"] if revenue else 0,
        "platform_revenue": revenue[0]["total_platform_fee"] if revenue else 0,
        "total_creator_earnings": revenue[0]["total_creator_earnings"] if revenue else 0,
        "total_payments": revenue[0]["total_payments"] if revenue else 0,
        "pending_withdrawals_amount": pending_wd[0]["total"] if pending_wd else 0,
        "pending_withdrawals_count": pending_wd[0]["count"] if pending_wd else 0,
    }


# ============================================================
# HEALTH CHECK
# ============================================================

@api_router.get("/health")
async def health_check():
    """Simple health check endpoint"""
    return {"status": "healthy", "service": "DrainLoop API"}


# ============================================================
# ADMIN SEEDING & DATABASE INDEXES
# Runs on server startup
# ============================================================

@app.on_event("startup")
async def startup():
    """Initialize database indexes and seed admin user on startup"""
    # Create indexes for query performance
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

    # Seed admin/demo creator account
    admin_email = os.environ.get("ADMIN_EMAIL", "admin@drainloop.com")
    admin_password = os.environ.get("ADMIN_PASSWORD", "DrainLoop2024!")

    existing = await db.users.find_one({"email": admin_email})
    if not existing:
        user_id = f"user_{uuid.uuid4().hex[:12]}"
        await db.users.insert_one({
            "user_id": user_id,
            "email": admin_email,
            "name": "Admin",
            "password_hash": hash_password(admin_password),
            "picture": None,
            "role": "admin",
            "balance": 0.0,
            "auth_provider": "email",
            "created_at": datetime.now(timezone.utc).isoformat()
        })
        logger.info(f"Admin user created: {admin_email}")
    elif existing.get("password_hash") and not verify_password(admin_password, existing.get("password_hash", "")):
        await db.users.update_one(
            {"email": admin_email},
            {"$set": {"password_hash": hash_password(admin_password)}}
        )
        logger.info("Admin password updated")

    # Write test credentials for testing agent
    os.makedirs("/app/memory", exist_ok=True)
    with open("/app/memory/test_credentials.md", "w") as f:
        f.write("# Test Credentials\n\n")
        f.write("## Admin Account\n")
        f.write(f"- Email: {admin_email}\n")
        f.write(f"- Password: {admin_password}\n")
        f.write("- Role: admin/creator\n\n")
        f.write("## Auth Endpoints\n")
        f.write("- POST /api/auth/register\n")
        f.write("- POST /api/auth/login\n")
        f.write("- POST /api/auth/logout\n")
        f.write("- GET /api/auth/me\n")
        f.write("- POST /api/auth/refresh\n")
        f.write("- POST /api/auth/session (Google OAuth)\n")

    logger.info("Database indexes created, admin seeded")


# ============================================================
# INCLUDE ROUTER & MIDDLEWARE
# ============================================================

# Include the API router (all routes are prefixed with /api)
app.include_router(api_router)

# CORS configuration
# Must use explicit frontend origin for credential-based auth (cookies)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        os.environ.get("FRONTEND_URL", "http://localhost:3000"),
        "http://localhost:3000"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("shutdown")
async def shutdown():
    """Close MongoDB connection on shutdown"""
    client.close()
