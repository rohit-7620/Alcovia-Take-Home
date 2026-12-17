"""
Main FastAPI application - exposes tool endpoints.
"""

from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import JSONResponse
from typing import Dict, Any, List
import traceback
import os

from app.data_store import get_store, reset_store
from app.policy import validate_caller
from app.errors import ToolError
from app.tools import (
    list_students,
    get_roadmap,
    list_sessions,
    get_progress,
    search_faqs,
    reschedule_session,
    escalate_to_coach,
    log_feedback
)


app = FastAPI(title="Alcovia Tools API")


# Tool registry
TOOLS = {
    list_students.NAME: {
        "name": list_students.NAME,
        "description": list_students.DESCRIPTION,
        "input_schema": list_students.INPUT_SCHEMA,
        "handler": list_students.handle
    },
    get_roadmap.NAME: {
        "name": get_roadmap.NAME,
        "description": get_roadmap.DESCRIPTION,
        "input_schema": get_roadmap.INPUT_SCHEMA,
        "handler": get_roadmap.handle
    },
    list_sessions.NAME: {
        "name": list_sessions.NAME,
        "description": list_sessions.DESCRIPTION,
        "input_schema": list_sessions.INPUT_SCHEMA,
        "handler": list_sessions.handle
    },
    get_progress.NAME: {
        "name": get_progress.NAME,
        "description": get_progress.DESCRIPTION,
        "input_schema": get_progress.INPUT_SCHEMA,
        "handler": get_progress.handle
    },
    search_faqs.NAME: {
        "name": search_faqs.NAME,
        "description": search_faqs.DESCRIPTION,
        "input_schema": search_faqs.INPUT_SCHEMA,
        "handler": search_faqs.handle
    },
    reschedule_session.NAME: {
        "name": reschedule_session.NAME,
        "description": reschedule_session.DESCRIPTION,
        "input_schema": reschedule_session.INPUT_SCHEMA,
        "handler": reschedule_session.handle
    },
    escalate_to_coach.NAME: {
        "name": escalate_to_coach.NAME,
        "description": escalate_to_coach.DESCRIPTION,
        "input_schema": escalate_to_coach.INPUT_SCHEMA,
        "handler": escalate_to_coach.handle
    },
    log_feedback.NAME: {
        "name": log_feedback.NAME,
        "description": log_feedback.DESCRIPTION,
        "input_schema": log_feedback.INPUT_SCHEMA,
        "handler": log_feedback.handle
    },
}


def success_response(data: Any) -> Dict:
    """Create a success response envelope."""
    return {"ok": True, "data": data}


def error_response(code: str, message: str) -> Dict:
    """Create an error response envelope."""
    return {"ok": False, "error": {"code": code, "message": message}}


@app.get("/tools")
async def get_tools() -> Dict:
    """
    Returns the list of available tools with their schemas.
    This is what a model reads to decide which tool to call and how.
    """
    tools = []
    for tool in TOOLS.values():
        tools.append({
            "name": tool["name"],
            "description": tool["description"],
            "input_schema": tool["input_schema"]
        })
    
    return success_response({"tools": tools})


@app.post("/tools/{tool_name}")
async def call_tool(tool_name: str, request: Request) -> JSONResponse:
    """
    Call a tool with the given arguments.
    Request body: {"caller_id": "...", "role": "...", "args": {...}}
    """
    try:
        # Parse request body
        try:
            body = await request.json()
        except Exception as e:
            return JSONResponse(
                status_code=200,
                content=error_response("invalid_request", "Request body must be valid JSON")
            )
        
        # Validate request structure
        if not isinstance(body, dict):
            return JSONResponse(
                status_code=200,
                content=error_response("invalid_request", "Request body must be a JSON object")
            )
        
        caller_id = body.get('caller_id')
        role = body.get('role')
        args = body.get('args')
        
        if not caller_id or not isinstance(caller_id, str):
            return JSONResponse(
                status_code=200,
                content=error_response("invalid_request", "'caller_id' is required and must be a string")
            )
        
        if not role or not isinstance(role, str):
            return JSONResponse(
                status_code=200,
                content=error_response("invalid_request", "'role' is required and must be a string")
            )
        
        if args is None or not isinstance(args, dict):
            return JSONResponse(
                status_code=200,
                content=error_response("invalid_request", "'args' is required and must be an object")
            )
        
        # Check if tool exists
        tool = TOOLS.get(tool_name)
        if not tool:
            return JSONResponse(
                status_code=200,
                content=error_response("invalid_request", f"Unknown tool: {tool_name}")
            )
        
        # Validate caller
        validate_caller(caller_id, role)
        
        # Call tool handler
        result = tool["handler"](caller_id, role, args)
        
        return JSONResponse(
            status_code=200,
            content=success_response(result)
        )
    
    except ToolError as e:
        # Expected tool errors
        return JSONResponse(
            status_code=200,
            content=error_response(e.code, e.message)
        )
    
    except Exception as e:
        # Unexpected errors - don't leak stack traces or internal info
        # Log internally but return generic error
        print(f"Unexpected error in {tool_name}: {e}")
        traceback.print_exc()
        
        return JSONResponse(
            status_code=200,
            content=error_response("invalid_request", "An error occurred processing your request")
        )


@app.post("/reset")
async def reset_data() -> Dict:
    """
    Reset all data to pristine state and clear the action log.
    """
    try:
        # Reset data store
        reset_store()
        
        # Clear action log
        log_path = os.getenv('ACTIONS_LOG_PATH', 'actions_log.jsonl')
        with open(log_path, 'w', encoding='utf-8') as f:
            pass  # Truncate file
        
        return success_response({"message": "Data reset successfully"})
    
    except Exception as e:
        print(f"Error during reset: {e}")
        traceback.print_exc()
        return error_response("invalid_request", "Failed to reset data")


@app.get("/")
async def root() -> Dict:
    """Root endpoint - basic info."""
    return {
        "service": "Alcovia Tools API",
        "version": "1.0",
        "endpoints": {
            "GET /tools": "List available tools",
            "POST /tools/{tool_name}": "Call a tool",
            "POST /reset": "Reset data to pristine state"
        }
    }


# Ensure actions log exists on startup
def ensure_actions_log():
    log_path = os.getenv('ACTIONS_LOG_PATH', 'actions_log.jsonl')
    if not os.path.exists(log_path):
        with open(log_path, 'w', encoding='utf-8') as f:
            pass  # Create empty file


ensure_actions_log()


# Warm up data store on startup
get_store()
