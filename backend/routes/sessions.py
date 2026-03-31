"""
Session Routes - Payment session management (public endpoints)
"""

from fastapi import APIRouter, HTTPException
import uuid
from datetime import datetime, timezone

from database import db
from models.schemas import SessionCreate

router = APIRouter(prefix="/api/sessions", tags=["sessions"])


@router.post("")
async def create_session(body: SessionCreate):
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
        "status": "active",
        "max_limit": template.get("max_limit"),
        "created_at": datetime.now(timezone.utc).isoformat(),
        "updated_at": datetime.now(timezone.utc).isoformat()
    }
    await db.sessions.insert_one(session_doc)

    await db.drain_templates.update_one(
        {"template_id": template["template_id"]},
        {"$inc": {"total_sessions": 1}}
    )

    session_doc.pop("_id", None)
    session_doc["template_name"] = template["name"]
    session_doc["amounts"] = template["amounts"]
    session_doc["mode"] = template["mode"]
    return session_doc


@router.get("/{session_id}")
async def get_session(session_id: str):
    session = await db.sessions.find_one({"session_id": session_id}, {"_id": 0})
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    template = await db.drain_templates.find_one(
        {"template_id": session["template_id"]}, {"_id": 0}
    )
    if template:
        session["template_name"] = template["name"]
        session["amounts"] = template["amounts"]
        session["mode"] = template["mode"]
        session["creator_name"] = template.get("creator_name", "")

    return session


@router.post("/{session_id}/stop")
async def stop_session(session_id: str):
    result = await db.sessions.update_one(
        {"session_id": session_id, "status": "active"},
        {"$set": {"status": "stopped", "updated_at": datetime.now(timezone.utc).isoformat()}}
    )
    if result.modified_count == 0:
        raise HTTPException(status_code=400, detail="Session not found or already stopped")
    return {"message": "Session stopped", "session_id": session_id}
