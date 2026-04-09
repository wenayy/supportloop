"""
Auth Routes - Registration, Login, Logout, Token Refresh, Google OAuth
"""

from fastapi import APIRouter, HTTPException, Request, Response
import uuid
import jwt
import httpx
from datetime import datetime, timezone, timedelta

from config import JWT_SECRET, JWT_ALGORITHM
from database import db
from models.schemas import RegisterRequest, LoginRequest, SessionAuthRequest
from utils.auth_helpers import (
    hash_password, verify_password,
    create_access_token, create_refresh_token, get_current_user
)
from utils.limiter import limiter

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/register")
@limiter.limit("5/minute")
async def register(body: RegisterRequest, request: Request, response: Response):
    email = body.email.lower().strip()

    existing = await db.users.find_one({"email": email})
    if existing:
        raise HTTPException(status_code=400, detail="Email already registered")

    user_id = f"user_{uuid.uuid4().hex[:12]}"
    user_doc = {
        "user_id": user_id,
        "email": email,
        "name": body.name.strip(),
        "password_hash": hash_password(body.password),
        "picture": None,
        "role": "creator",
        "balance": 0.0,
        "auth_provider": "email",
        "created_at": datetime.now(timezone.utc).isoformat()
    }
    await db.users.insert_one(user_doc)

    access_token = create_access_token(user_id, email)
    refresh_token = create_refresh_token(user_id)
    
    # Layer 1: Cookies (Always set for security/browser use)
    response.set_cookie(key="access_token", value=access_token, httponly=True, secure=False, samesite="lax", max_age=3600, path="/")
    response.set_cookie(key="refresh_token", value=refresh_token, httponly=True, secure=False, samesite="lax", max_age=604800, path="/")

    # Layer 2: Foolproof Fallback (Return token in body for manual storage)
    user_data = {k: v for k, v in user_doc.items() if k not in ("password_hash", "_id")}
    user_data["access_token"] = access_token
    return user_data


@router.post("/login")
@limiter.limit("5/minute")
async def login(body: LoginRequest, request: Request, response: Response):
    email = body.email.lower().strip()
    
    # Simple retry logic for Atlas connection
    for attempt_num in range(3):
        try:
            client_ip = request.client.host if request.client else "unknown"
            identifier = f"{client_ip}:{email}"
            attempt_doc = await db.login_attempts.find_one({"identifier": identifier})
            break
        except Exception:
            if attempt_num == 2:
                raise HTTPException(status_code=503, detail="Database connection error.")
            import asyncio
            await asyncio.sleep(1)

    if attempt_doc and attempt_doc.get("count", 0) >= 5:
        last_attempt = attempt_doc.get("last_attempt")
        if isinstance(last_attempt, str):
            last_attempt = datetime.fromisoformat(last_attempt)
        if last_attempt:
            if last_attempt.tzinfo is None:
                last_attempt = last_attempt.replace(tzinfo=timezone.utc)
            if (datetime.now(timezone.utc) - last_attempt) < timedelta(minutes=15):
                raise HTTPException(status_code=429, detail="Too many attempts. Wait 15 mins.")

    user = await db.users.find_one({"email": email})
    if not user:
        raise HTTPException(status_code=401, detail="Invalid email or password")

    if not user.get("password_hash") or not verify_password(body.password, user["password_hash"]):
        await db.login_attempts.update_one(
            {"identifier": identifier},
            {"$inc": {"count": 1}, "$set": {"last_attempt": datetime.now(timezone.utc).isoformat()}},
            upsert=True
        )
        raise HTTPException(status_code=401, detail="Invalid email or password")

    await db.login_attempts.delete_one({"identifier": identifier})

    user_id = user["user_id"]
    access_token = create_access_token(user_id, email)
    refresh_token = create_refresh_token(user_id)
    
    # Layer 1: Cookies
    response.set_cookie(key="access_token", value=access_token, httponly=True, secure=False, samesite="lax", max_age=3600, path="/")
    response.set_cookie(key="refresh_token", value=refresh_token, httponly=True, secure=False, samesite="lax", max_age=604800, path="/")

    # Layer 2: Foolproof Fallback
    user_data = {k: v for k, v in user.items() if k not in ("password_hash", "_id")}
    user_data["access_token"] = access_token
    return user_data


@router.post("/logout")
async def logout(response: Response):
    response.delete_cookie("access_token", path="/")
    response.delete_cookie("refresh_token", path="/")
    response.delete_cookie("session_token", path="/")
    return {"message": "Logged out"}


@router.get("/me")
async def get_me(request: Request):
    user = await get_current_user(request)
    return user


@router.post("/refresh")
async def refresh_token_endpoint(request: Request, response: Response):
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

        new_access_token = create_access_token(payload["sub"], user["email"])
        response.set_cookie(key="access_token", value=new_access_token, httponly=True, secure=False, samesite="lax", max_age=3600, path="/")
        return {"message": "Token refreshed"}
    except Exception:
        raise HTTPException(status_code=401, detail="Refresh failed")


@router.post("/session")
async def process_google_session(body: SessionAuthRequest, response: Response):
    async with httpx.AsyncClient() as http_client:
        try:
            resp = await http_client.get(
                "https://demobackend.emergentagent.com/auth/v1/env/oauth/session-data",
                headers={"X-Session-ID": body.session_id}
            )
            if resp.status_code != 200:
                raise HTTPException(status_code=401, detail="Invalid session")
            session_data = resp.json()
        except Exception:
            raise HTTPException(status_code=500, detail="Failed to verify session")

    email = session_data.get("email", "").lower().strip()
    name = session_data.get("name", "")
    picture = session_data.get("picture", "")
    session_token = session_data.get("session_token", "")

    if not email or not session_token:
        raise HTTPException(status_code=400, detail="Invalid session data")

    existing_user = await db.users.find_one({"email": email}, {"_id": 0})

    if existing_user:
        user_id = existing_user["user_id"]
        await db.users.update_one(
            {"email": email},
            {"$set": {"name": name or existing_user.get("name"), "picture": picture}}
        )
    else:
        user_id = f"user_{uuid.uuid4().hex[:12]}"
        await db.users.insert_one({
            "user_id": user_id,
            "email": email,
            "name": name,
            "password_hash": None,
            "picture": picture,
            "role": "creator",
            "balance": 0.0,
            "auth_provider": "google",
            "created_at": datetime.now(timezone.utc).isoformat()
        })

    await db.user_sessions.insert_one({
        "user_id": user_id,
        "session_token": session_token,
        "expires_at": (datetime.now(timezone.utc) + timedelta(days=7)).isoformat(),
        "created_at": datetime.now(timezone.utc).isoformat()
    })

    # Cookies
    response.set_cookie(key="session_token", value=session_token, httponly=True, secure=False, samesite="lax", max_age=604800, path="/")

    user = await db.users.find_one({"user_id": user_id}, {"_id": 0})
    user.pop("password_hash", None)
    return user
