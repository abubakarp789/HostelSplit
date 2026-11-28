from datetime import datetime, timezone
from functools import lru_cache
import os
from typing import Any

from google.cloud import firestore

from app.security.tokens import (
    generate_capability_token,
    generate_short_id,
    hash_token,
)


@lru_cache(maxsize=1)
def get_firestore_client() -> firestore.Client:
    """Return a client for the (default) Firestore database using ADC / service identity."""
    project_id = os.getenv("GCP_PROJECT_ID") or None
    return firestore.Client(project=project_id, database="(default)")


def create_household_doc(name: str, member_names: list[str]) -> tuple[dict[str, Any], str]:
    """Persist one household document with short IDs and return (document, raw_token)."""
    db = get_firestore_client()
    now = datetime.now(timezone.utc)
    household_id = generate_short_id(12)
    raw_token = generate_capability_token()

    members = [
        {
            "id": generate_short_id(8),
            "display_name": display_name,
            "normalized_name": display_name.casefold(),
            "join_order": index,
            "archived_at": None,
            "created_at": now,
        }
        for index, display_name in enumerate(member_names, start=1)
    ]

    doc: dict[str, Any] = {
        "id": household_id,
        "name": name,
        "token_hash": hash_token(raw_token),
        "is_sample": False,
        "created_at": now,
        "updated_at": now,
        "members": members,
        "expenses": [],
        "repayments": [],
    }

    db.collection("households").document(household_id).create(doc)
    return doc, raw_token
