"""Demo-level roles. A real system would use proper logins."""
import os

from fastapi import Header, HTTPException

DEFAULTS = {"trusted": "trusted-demo-token", "analyst": "analyst-demo-token"}


def require(role):
    def check(x_token: str = Header(default="")):
        if x_token != os.getenv(f"{role.upper()}_TOKEN", DEFAULTS[role]):
            raise HTTPException(401, f"{role} token needed")
        return role

    return check
