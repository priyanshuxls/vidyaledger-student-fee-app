from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Tuple

import firebase_admin
from firebase_admin import auth as fb_auth
from firebase_admin import firestore as fb_firestore
from google.cloud.firestore import Client

ROOT_DIR = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT_DIR / "firebase-applet-config.json"


def _load_firebase_config() -> dict:
    if CONFIG_PATH.exists():
        with CONFIG_PATH.open("r", encoding="utf-8") as fh:
            return json.load(fh)
    return {
        "projectId": os.environ.get("GOOGLE_CLOUD_PROJECT", ""),
        "firestoreDatabaseId": os.environ.get("FIRESTORE_DATABASE_ID", "vidyaledger-db"),
    }


FIREBASE_CONFIG = _load_firebase_config()
PROJECT_ID = os.environ.get("GOOGLE_CLOUD_PROJECT") or FIREBASE_CONFIG.get("projectId") or ""
DATABASE_ID = (
    os.environ.get("FIRESTORE_DATABASE_ID")
    or FIREBASE_CONFIG.get("firestoreDatabaseId")
    or "vidyaledger-db"
)

_admin_app = None
_db_client: Client | None = None


def get_firebase_app():
    global _admin_app
    if _admin_app is not None:
        return _admin_app
    if firebase_admin._apps:
        _admin_app = firebase_admin.get_app()
    else:
        options = {"projectId": PROJECT_ID} if PROJECT_ID else {}
        _admin_app = firebase_admin.initialize_app(options=options)
    return _admin_app


def get_db() -> Client:
    global _db_client
    if _db_client is None:
        app = get_firebase_app()
        _db_client = fb_firestore.client(app=app, database_id=DATABASE_ID)
    return _db_client


def verify_token(id_token: str) -> dict:
    app = get_firebase_app()
    return fb_auth.verify_id_token(id_token, app=app, check_revoked=False)
