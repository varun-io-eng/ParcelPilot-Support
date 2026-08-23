from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.agent.orchestrator import run_agent
from app.auth.context import MOCK_USERS, UserContext, get_current_user, set_current_user
from app.proactive.detector import detect_proactive_issues
from app.tools.registry import confirm_action
from app.validate_prompt import INVALID_PROMPT_MESSAGE, is_meaningful_prompt

router = APIRouter(prefix="/api", tags=["chat"])


class LoginRequest(BaseModel):
    user_key: str


class ChatMessage(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    messages: list[ChatMessage]
    user_key: str | None = None


class ConfirmRequest(BaseModel):
    action_id: str
    confirmed: bool = True
    user_key: str | None = None


@router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/users")
def list_users() -> list[dict[str, str]]:
    return [
        {"key": k, "display_name": u.display_name, "role": u.role.value, "account_id": u.account_id or ""}
        for k, u in MOCK_USERS.items()
    ]


@router.post("/auth/login")
def login(body: LoginRequest) -> dict[str, Any]:
    try:
        user = set_current_user(body.user_key)
    except ValueError as e:
        raise HTTPException(400, str(e)) from e
    return {
        "user_key": body.user_key,
        "display_name": user.display_name,
        "role": user.role.value,
        "account_id": user.account_id,
        "is_internal": user.is_internal,
    }


@router.post("/chat")
def chat(body: ChatRequest) -> dict[str, Any]:
    if body.user_key:
        try:
            user = set_current_user(body.user_key)
        except ValueError as e:
            raise HTTPException(400, str(e)) from e
    else:
        user = get_current_user()

    messages = [m.model_dump() for m in body.messages]
    if not messages:
        raise HTTPException(400, "messages required")

    last = messages[-1]
    if last.get("role") == "user" and not is_meaningful_prompt(last.get("content") or ""):
        return {
            "reply": INVALID_PROMPT_MESSAGE,
            "tool_calls": [],
            "pending_action": None,
            "user": {
                "display_name": user.display_name,
                "role": user.role.value,
                "account_id": user.account_id,
            },
        }

    try:
        result = run_agent(messages=messages, user=user)
    except PermissionError as e:
        raise HTTPException(403, str(e)) from e
    except Exception:
        from app.agent.orchestrator import _mock_agent_response

        result = _mock_agent_response(messages, user, [])
    return {
        "reply": result["reply"],
        "tool_calls": result.get("tool_calls", []),
        "pending_action": result.get("pending_action"),
        "user": {
            "display_name": user.display_name,
            "role": user.role.value,
            "account_id": user.account_id,
        },
    }


@router.post("/actions/confirm")
def confirm(body: ConfirmRequest) -> dict[str, Any]:
    if body.user_key:
        set_current_user(body.user_key)
    try:
        return confirm_action(body.action_id, body.confirmed)
    except PermissionError as e:
        raise HTTPException(403, str(e)) from e


@router.get("/ops/issues")
def ops_issues(user_key: str = "ops") -> dict[str, Any]:
    from app.db.store import data_store

    user = set_current_user(user_key)
    if not user.is_internal:
        raise HTTPException(403, "Internal access only")
    return {
        "reference_time_utc": data_store.reference_time.isoformat(),
        "issues": detect_proactive_issues(),
    }
