from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Optional


class UserRole(str, Enum):
    CUSTOMER = "customer"
    SUPPORT_AGENT = "support_agent"
    OPS_MANAGER = "ops_manager"


@dataclass
class UserContext:
    user_id: str
    role: UserRole
    account_id: Optional[str] = None  # required for customers
    display_name: str = ""

    @property
    def is_internal(self) -> bool:
        return self.role in (UserRole.SUPPORT_AGENT, UserRole.OPS_MANAGER)

    def can_access_account(self, account_id: str) -> bool:
        if self.is_internal:
            return True
        return self.account_id == account_id


# Mock users for demo login
MOCK_USERS = {
    "northstar": UserContext(
        user_id="usr-northstar",
        role=UserRole.CUSTOMER,
        account_id="ACC-NSL",
        display_name="Northstar Logistics",
    ),
    "lumenworks": UserContext(
        user_id="usr-lumenworks",
        role=UserRole.CUSTOMER,
        account_id="ACC-LWM",
        display_name="LumenWorks",
    ),
    "agent": UserContext(
        user_id="usr-agent",
        role=UserRole.SUPPORT_AGENT,
        account_id=None,
        display_name="Support Agent",
    ),
    "ops": UserContext(
        user_id="usr-ops",
        role=UserRole.OPS_MANAGER,
        account_id=None,
        display_name="Ops Manager",
    ),
}

_current: UserContext = MOCK_USERS["northstar"]


def get_current_user() -> UserContext:
    return _current


def set_current_user(user_key: str) -> UserContext:
    global _current
    if user_key not in MOCK_USERS:
        raise ValueError(f"Unknown user: {user_key}")
    _current = MOCK_USERS[user_key]
    return _current
