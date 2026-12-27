from __future__ import annotations

from datetime import datetime, timezone
from typing import Callable

from fastapi import Depends, HTTPException, Request, status
from firebase_admin import auth as fb_auth
from google.cloud import firestore

from .firebase_client import get_db, verify_token

DEFAULT_SCHOOL_ID = "sch-default"
PLATFORM_ADMIN_EMAIL = "admin@example.com"


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def write_audit_log(
    db,
    entity_type: str,
    entity_id: str,
    action: str,
    summary: str,
    actor: dict,
    school_id: str = DEFAULT_SCHOOL_ID,
    transaction=None,
) -> None:
    ref = db.collection("audit_logs").document()
    payload = {
        "schoolId": school_id or DEFAULT_SCHOOL_ID,
        "entityType": entity_type,
        "entityId": entity_id,
        "action": action,
        "summary": summary[:300],
        "actorUid": actor.get("uid", "system"),
        "actorEmail": actor.get("email", "system"),
        "createdAt": now_iso(),
    }
    if transaction is not None:
        transaction.set(ref, payload)
    else:
        ref.set(payload)


def ensure_default_school(db, actor: dict | None = None) -> dict:
    ref = db.collection("schools").document(DEFAULT_SCHOOL_ID)
    snap = ref.get()
    if snap.exists:
        data = snap.to_dict() or {}
        data["id"] = snap.id
        return data
    ts = now_iso()
    doc = {
        "schoolCode": "SCH-VPS-001",
        "name": "Vidya Public School",
        "board": "CBSE",
        "affiliationNo": "CBSE/1130492",
        "principalName": "Dr. Rajeshwar Rao",
        "email": "office@vidyapublic.edu.in",
        "phone": "+91 20 2645 8900",
        "address": "14, Deccan Gymkhana, FC Road",
        "city": "Pune",
        "state": "Maharashtra",
        "academicYear": "2026-27",
        "isActive": True,
        "ownerUid": (actor or {}).get("uid", ""),
        "ownerEmail": PLATFORM_ADMIN_EMAIL,
        "createdAt": ts,
        "updatedAt": ts,
        "createdBy": (actor or {}).get("email", PLATFORM_ADMIN_EMAIL),
    }
    ref.set(doc)
    return {**doc, "id": DEFAULT_SCHOOL_ID}


def is_platform_admin(user: dict) -> bool:
    return user.get("role") == "admin"


def user_can_access_school(user: dict, school_id: str) -> bool:
    if is_platform_admin(user):
        return True
    assigned = user.get("schoolIds") or []
    if "*" in assigned or school_id in assigned:
        return True
    # Also allow if user directly owns this school doc
    db = get_db()
    snap = db.collection("schools").document(school_id).get()
    if snap.exists:
        return (snap.to_dict() or {}).get("ownerUid") == user.get("uid")
    return False


def user_owns_school(user: dict, school_doc: dict) -> bool:
    if is_platform_admin(user):
        return True
    return user.get("role") == "owner" and school_doc.get("ownerUid") == user.get("uid")


def resolve_school_id(
    request: Request,
    user: dict,
    explicit: str | None = None,
    require_active: bool = False,
) -> str:
    requested = (explicit or request.headers.get("X-School-Id") or "").strip()
    if not requested:
        assigned = user.get("schoolIds") or []
        if is_platform_admin(user):
            requested = DEFAULT_SCHOOL_ID
        elif assigned and "*" not in assigned:
            requested = assigned[0]
        else:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="No school selected. Register or join a school first.",
            )
    if not user_can_access_school(user, requested):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have access to this school.",
        )
    if require_active:
        db = get_db()
        snap = db.collection("schools").document(requested).get()
        if snap.exists and not bool((snap.to_dict() or {}).get("isActive", True)):
            code = (snap.to_dict() or {}).get("schoolCode", requested)
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"School {code} is currently inactive (read-only). Reactivate it from Schools & School IDs to make changes.",
            )
    return requested


def _bootstrap_or_get_user(uid: str, email: str, display_name: str, photo_url: str, email_verified: bool = False) -> dict:
    db = get_db()
    email_lower = (email or "").strip().lower()
    user_ref = db.collection("users").document(uid)
    invite_ref = db.collection("staff_invites").document(email_lower) if email_lower and email_verified else None

    @firestore.transactional
    def _txn(transaction):
        user_snap = user_ref.get(transaction=transaction)
        invite_snap = invite_ref.get(transaction=transaction) if invite_ref is not None else None
        ts = now_iso()

        if user_snap.exists:
            data = user_snap.to_dict() or {}
            updates = {}
            if email_lower and email_verified and data.get("email") != email_lower:
                updates["email"] = email_lower
            if display_name and not data.get("displayName"):
                updates["displayName"] = display_name
            if photo_url and data.get("photoURL") != photo_url:
                updates["photoURL"] = photo_url

            # Promote platform admin email strictly when verified
            if email_verified and email_lower == PLATFORM_ADMIN_EMAIL and data.get("role") != "admin":
                updates["role"] = "admin"
                updates["schoolIds"] = ["*"]

            # Apply pending staff invite for users with no assigned schools yet
            if (
                invite_snap is not None
                and invite_snap.exists
                and (invite_snap.to_dict() or {}).get("status") == "PENDING"
                and data.get("role") != "admin"
            ):
                inv = invite_snap.to_dict() or {}
                merged = sorted(set((data.get("schoolIds") or []) + (inv.get("schoolIds") or [])))
                if merged:
                    updates["schoolIds"] = merged
                if data.get("role") != "owner" or not (data.get("schoolIds") or []):
                    updates["role"] = inv.get("role", "viewer")
                    updates["ownerUid"] = inv.get("ownerUid", "")
                transaction.update(invite_ref, {"status": "ACCEPTED", "acceptedAt": ts, "acceptedUid": uid})

            if "schoolIds" not in data and "schoolIds" not in updates:
                updates["schoolIds"] = ["*"] if data.get("role") == "admin" else []
            if updates:
                updates["updatedAt"] = ts
                transaction.update(user_ref, updates)
                data.update(updates)
            return data, None

        # New user signup!
        is_super = bool(email_verified and email_lower == PLATFORM_ADMIN_EMAIL)
        applied_invite = None
        if is_super:
            assigned_role = "admin"
            assigned_schools = ["*"]
            owner_uid = uid
        elif invite_snap is not None and invite_snap.exists and (invite_snap.to_dict() or {}).get("status") == "PENDING":
            inv = invite_snap.to_dict() or {}
            assigned_role = inv.get("role", "viewer")
            assigned_schools = list(inv.get("schoolIds") or [])
            owner_uid = inv.get("ownerUid", "")
            applied_invite = inv
            transaction.update(invite_ref, {"status": "ACCEPTED", "acceptedAt": ts, "acceptedUid": uid})
        else:
            # Brand-new SaaS customer: becomes owner with empty schools until they register their own!
            assigned_role = "owner"
            assigned_schools = []
            owner_uid = uid

        user_doc = {
            "uid": uid,
            "email": email_lower or f"{uid}@unknown.local",
            "displayName": display_name or (email_lower.split("@")[0] if email_lower else "User"),
            "photoURL": photo_url or "",
            "role": assigned_role,
            "schoolIds": assigned_schools,
            "ownerUid": owner_uid,
            "createdAt": ts,
            "updatedAt": ts,
        }
        transaction.set(user_ref, user_doc)
        return user_doc, ("SUPER_ADMIN" if is_super else ("INVITE_ACCEPTED" if applied_invite else "OWNER_SIGNUP"))

    user_data, evt = _txn(db.transaction())
    if evt:
        target_school = (user_data.get("schoolIds") or [DEFAULT_SCHOOL_ID])[0]
        if target_school == "*":
            target_school = DEFAULT_SCHOOL_ID
        write_audit_log(
            db,
            entity_type="user",
            entity_id=uid,
            action=evt,
            summary=f"Signed up {user_data['email']} as {user_data['role']}",
            actor=user_data,
            school_id=target_school,
        )
    return user_data


async def get_current_user(request: Request) -> dict:
    auth_header = request.headers.get("Authorization", "")
    if not auth_header.startswith("Bearer "):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing or invalid Authorization header.")
    token = auth_header.removeprefix("Bearer ").strip()
    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Empty authentication token.")
    try:
        decoded = verify_token(token)
    except fb_auth.ExpiredIdTokenError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session expired. Please sign in again.")
    except Exception:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid authentication token.")
    uid = decoded.get("uid") or decoded.get("sub")
    if not uid:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token missing user identifier.")
    return _bootstrap_or_get_user(
        uid,
        decoded.get("email", ""),
        decoded.get("name") or "",
        decoded.get("picture") or "",
        email_verified=bool(decoded.get("email_verified", False)),
    )


def require_role(*allowed_roles: str) -> Callable:
    async def _checker(user: dict = Depends(get_current_user)) -> dict:
        role = user.get("role", "viewer")
        if role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Requires role: {', '.join(allowed_roles)}. Your current role is '{role}'.",
            )
        return user

    return _checker
