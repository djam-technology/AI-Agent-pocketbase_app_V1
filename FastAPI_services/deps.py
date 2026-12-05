"""FastAPI dependency helpers: extract and validate the PocketBase auth token."""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Header, HTTPException, status

from src.exceptions import AuthenticationError
from src.pocketbase_client import PocketBaseClient


@dataclass
class AuthContext:
    """Authenticated PocketBase client bound to the requesting user."""

    pb: PocketBaseClient
    user_id: str
    user: dict


def _extract_bearer_token(authorization: str | None) -> str:
    if not authorization:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing Authorization header. Send the PocketBase JWT as Bearer token.",
        )
    parts = authorization.split(" ", 1)
    if len(parts) != 2 or parts[0].lower() != "bearer" or not parts[1].strip():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authorization header must be: Bearer <pocketbase_token>.",
        )
    return parts[1].strip()


def get_auth_context(
    authorization: Annotated[str | None, Header()] = None,
) -> AuthContext:
    """Validate the browser's PocketBase token and return a ready client."""
    token = _extract_bearer_token(authorization)
    base_url = os.getenv("POCKETBASE_URL", "http://127.0.0.1:8090").rstrip("/")
    pb = PocketBaseClient(base_url)
    try:
        user = pb.authenticate_with_token(token)
    except AuthenticationError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
        ) from exc

    user_id = user.get("id")
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authenticated user record has no id.",
        )
    return AuthContext(pb=pb, user_id=user_id, user=user)
