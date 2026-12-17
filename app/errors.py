"""
Error definitions for the tool layer.
All errors use exactly these codes.
"""

from typing import Optional


class ToolError(Exception):
    """
    Base exception for all tool errors.
    
    Codes:
    - forbidden: Caller not allowed to access this resource
    - not_found: Resource doesn't exist within caller's scope
    - invalid_request: Bad arguments (wrong type, missing required, out of range)
    - needs_clarification: Request is ambiguous; model should ask user
    """
    
    def __init__(self, code: str, message: str):
        self.code = code
        self.message = message
        super().__init__(f"{code}: {message}")
    
    def to_dict(self) -> dict:
        return {"code": self.code, "message": self.message}


def forbidden(message: str) -> ToolError:
    return ToolError("forbidden", message)


def not_found(message: str) -> ToolError:
    return ToolError("not_found", message)


def invalid_request(message: str) -> ToolError:
    return ToolError("invalid_request", message)


def needs_clarification(message: str) -> ToolError:
    return ToolError("needs_clarification", message)
