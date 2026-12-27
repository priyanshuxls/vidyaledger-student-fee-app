from __future__ import annotations

from datetime import datetime, timezone
from typing import Callable

from fastapi import Depends, HTTPException, Request, status
from firebase_admin import auth as fb_auth
from google.cloud import firestore

from .firebase_client import get_db, verify_token


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def write_audit_log(
    db,
    entity_type: str,
    entity_id: str,
    action: str,
    summary: str,
    actor: dict,
    transaction=None,
) -> None:
    ref = db.collection("audit_logs").document()
    payload = {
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


def _bootstrap_or_get_user(uid: str, email: str, display_name: str, photo_url: str, email_verified: bool = False) -> dict:
    db = get_db()
    user_ref = db.collection("users").document(uid)
    meta_ref = db.collection("system_meta").document("bootstrap")

    @firestore.transactional
    def _txn(transaction):
        user_snap = user_ref.get(transaction=transaction)
        meta_snap = meta_ref.get(transaction=transaction)
        ts = now_iso()

        if user_snap.exists:
            data = user_snap.to_dict() or {}
            updates = {}
            if email and data.get("email") != email:
                updates["email"] = email
            if display_name and not data.get("displayName"):
                updates["displayName"] = display_name
            if photo_url and data.get("photoURL") != photo_url:
                updates["photoURL"] = photo_url
            if updates:
                updates["updatedAt"] = ts
                transaction.update(user_ref, updates)
                data.update(updates)
            return data, False

        meta_data = meta_snap.to_dict() if meta_snap.exists else {}
        is_first_admin = (not bool(meta_data.get("firstAdminUid"))) and bool(email_verified)
        assigned_role = "admin" if is_first_admin else "viewer"

        user_doc = {
            "uid": uid,
            "email": email or f"{uid}@unknown.local",
            "displayName": display_name or (email.split("@")[0] if email else "User"),
            "photoURL": photo_url or "",
            "role": assigned_role,
            "createdAt": ts,
            "updatedAt": ts,
        }
        transaction.set(user_ref, user_doc)
        if is_first_admin:
            transaction.set(
                meta_ref,
                {
                    "firstAdminUid": uid,
                    "seeded": bool(meta_data.get("seeded", False)),
                    "seededAt": meta_data.get("seededAt", ""),
                },
                merge=True,
            )
        return user_doc, is_first_admin

    txn = db.transaction()
    user_data, is_first_admin = _txn(txn)
    if is_first_admin:
        write_audit_log(
            db,
            entity_type="user",
            entity_id=uid,
            action="BOOTSTRAP_ADMIN",
            summary=f"Initial administrator role assigned to {user_data['email']}",
            actor=user_data,
        )
    return user_data


async def get_current_user(request: Request) -> dict:
    auth_header = request.headers.get("Authorization", "")
    if not auth_header.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or invalid Authorization header.",
        )
    token = auth_header.removeprefix("Bearer ").strip()
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Empty authentication token.",
        )
    try:
        decoded = verify_token(token)
    except fb_auth.ExpiredIdTokenError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session expired. Please sign in again.",
        )
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token.",
        )

    uid = decoded.get("uid") or decoded.get("sub")
    if not uid:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token missing user identifier.",
        )
    email = decoded.get("email", "")
    email_verified = bool(decoded.get("email_verified", False))
    display_name = decoded.get("name") or ""
    photo_url = decoded.get("picture") or ""
    return _bootstrap_or_get_user(uid, email, display_name, photo_url, email_verified=email_verified)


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
