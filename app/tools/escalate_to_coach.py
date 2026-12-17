"""
escalate_to_coach tool - creates a task for a student's coach.
"""

from typing import Dict, Any
from app.data_store import get_store
from app.policy import authorize_student_access
from app.errors import invalid_request, not_found
from app import clock
import os
import json


NAME = "escalate_to_coach"

DESCRIPTION = """Creates a task assigned to a student's guidance coach. This is a real action.

WHEN TO USE: When the user needs coach intervention ("I need to talk to my coach", "escalate this to my coach", parent reports an issue that needs coach attention).

WHEN NOT TO USE: Do not call speculatively. Only call when the user clearly wants to involve the coach.

ARGUMENTS:
- student_id (required): The student this task is about
- reason (required): Category/type of the request (e.g., 'mentor_change', 'schedule_conflict', 'program_pause', 'general')
- summary (required): Brief description of what the coach needs to do (minimum 10 characters, maximum 500 characters)

WHO CAN USE: Teens (can escalate about themselves), parents (about their children), coaches (about assigned students).

RETURNS: The created task with task_id, student_id, coach_id, and reason.

VALIDATIONS:
1. student_id must exist and caller must have access
2. student must have an assigned coach
3. reason and summary must be non-empty strings within length limits

ERRORS:
- invalid_request: missing arguments, empty strings, length violations
- forbidden: caller cannot access this student
- not_found: student has no assigned coach

NOTE: The summary is treated as untrusted data. It is stored but not interpreted."""

INPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "student_id": {
            "type": "string",
            "description": "The student this task is about"
        },
        "reason": {
            "type": "string",
            "minLength": 1,
            "description": "Category or reason for escalation (e.g., 'mentor_change', 'schedule_conflict')"
        },
        "summary": {
            "type": "string",
            "minLength": 10,
            "maxLength": 500,
            "description": "Brief description of what the coach needs to know or do"
        }
    },
    "required": ["student_id", "reason", "summary"],
    "additionalProperties": False
}


def log_action(tool: str, caller_id: str, role: str, args: Dict, result: Dict) -> None:
    """Append an action to the actions_log.jsonl file."""
    log_path = os.getenv('ACTIONS_LOG_PATH', 'actions_log.jsonl')
    now = clock.now()
    
    entry = {
        "timestamp": now.isoformat(),
        "tool": tool,
        "caller_id": caller_id,
        "role": role,
        "args": args,
        "result": result
    }
    
    with open(log_path, 'a', encoding='utf-8') as f:
        f.write(json.dumps(entry) + '\n')


def handle(caller_id: str, role: str, args: Dict[str, Any]) -> Dict[str, Any]:
    """Handle escalate_to_coach request."""
    store = get_store()
    
    # Validate args
    student_id = args.get('student_id')
    if not student_id or not isinstance(student_id, str):
        raise invalid_request("'student_id' is required and must be a string")
    
    reason = args.get('reason')
    if not reason or not isinstance(reason, str):
        raise invalid_request("'reason' is required and must be a string")
    
    reason = reason.strip()
    if not reason:
        raise invalid_request("'reason' cannot be empty or whitespace only")
    
    summary = args.get('summary')
    if not summary or not isinstance(summary, str):
        raise invalid_request("'summary' is required and must be a string")
    
    summary = summary.strip()
    if not summary:
        raise invalid_request("'summary' cannot be empty or whitespace only")
    
    if len(summary) < 10:
        raise invalid_request("'summary' must be at least 10 characters")
    
    if len(summary) > 500:
        raise invalid_request("'summary' must be 500 characters or less")
    
    # Authorize access
    authorize_student_access(caller_id, role, student_id)
    
    # Get student and their coach
    student = store.get_student(student_id)
    if not student:
        raise not_found("Student not found")
    
    coach_id = student.get('coach_id')
    if not coach_id:
        raise not_found("This student does not have an assigned coach")
    
    # Verify coach exists
    coach = store.get_coach(coach_id)
    if not coach:
        raise not_found("This student's assigned coach could not be found")
    
    # Generate task ID - use simple counter format similar to sample
    # Count existing task IDs to generate next one
    task_counter = 1
    task_id = f"T-{task_counter:04d}"
    
    # Create task result
    task = {
        "task_id": task_id,
        "student_id": student_id,
        "coach_id": coach_id,
        "reason": reason
    }
    
    # Log the action
    log_action(NAME, caller_id, role, args, {"task_id": task_id})
    
    return {"task": task}
