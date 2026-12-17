"""
reschedule_session tool - moves a session to a new time.
"""

from typing import Dict, Any
from datetime import datetime, timedelta
from app.data_store import get_store
from app.policy import authorize_session_access, can_reschedule, redact_session_fields
from app.errors import invalid_request, forbidden, needs_clarification
from app.normalize import is_valid_iso_datetime, parse_datetime
from app import clock
import os
import json


NAME = "reschedule_session"

DESCRIPTION = """Reschedules a session to a new date and time. This is a real action that changes data.

WHEN TO USE: When the user explicitly asks to move or reschedule a specific session ("move Thursday's session to Friday", "reschedule my next session to 5 PM").

WHEN NOT TO USE: Do not call this speculatively. Only call when the user has clearly requested a reschedule and you have all required information.

ARGUMENTS:
- session_id (required): The ID of the session to reschedule
- new_datetime (required): The new date and time (ISO 8601 format with timezone, e.g. "2026-12-25T17:00:00+05:30")

WHO CAN USE: Parents and coaches only. Teens CANNOT reschedule (they should ask their parent or coach).

RETURNS: The updated session object with the new start time.

VALIDATIONS (all must pass or request is rejected):
1. Session must exist and caller must have access to it
2. Session must not be in the past or already completed/cancelled
3. new_datetime must be valid ISO 8601 with timezone
4. new_datetime must be in the future (after meta.json 'now')
5. new_datetime must not equal the current session time (no-op)
6. new_datetime must not conflict with another session for the same student
7. new_datetime must not conflict with another session for the same mentor

ATOMICITY: Either all checks pass and the change is made, or nothing changes and an error is returned.

ERRORS:
- forbidden: caller is a teen, or caller cannot access this session
- not_found: session doesn't exist within caller's scope
- invalid_request: new_datetime invalid format, in past, conflicts, session already past/cancelled, etc.
- needs_clarification: request is ambiguous (e.g., missing timezone)

NOTE: A successful reschedule is logged to actions_log.jsonl and immediately visible in list_sessions."""

INPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "session_id": {
            "type": "string",
            "description": "The session ID to reschedule"
        },
        "new_datetime": {
            "type": "string",
            "format": "date-time",
            "description": "New session date and time (ISO 8601 with timezone, e.g. '2026-12-25T17:00:00+05:30')"
        }
    },
    "required": ["session_id", "new_datetime"],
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
    """Handle reschedule_session request."""
    store = get_store()
    now = clock.now()
    
    # Validate args
    session_id = args.get('session_id')
    if not session_id or not isinstance(session_id, str):
        raise invalid_request("'session_id' is required and must be a string")
    
    new_datetime_str = args.get('new_datetime')
    if not new_datetime_str or not isinstance(new_datetime_str, str):
        raise invalid_request("'new_datetime' is required and must be a string")
    
    # Authorize access to session
    authorize_session_access(caller_id, role, session_id)
    
    # Get the session
    session = store.get_session(session_id)
    if not session:
        raise forbidden("Access denied")
    
    # Check if caller can reschedule
    if not can_reschedule(caller_id, role, session):
        raise forbidden("Only parents and coaches can reschedule sessions")
    
    # Validate new_datetime format
    if not is_valid_iso_datetime(new_datetime_str):
        # Check if it's missing timezone
        try:
            dt_naive = datetime.fromisoformat(new_datetime_str)
            if dt_naive.tzinfo is None:
                raise needs_clarification(
                    "The datetime is missing a timezone. Please specify the timezone, "
                    "e.g., '2026-12-25T17:00:00+05:30' for IST."
                )
        except ValueError:
            pass
        raise invalid_request("'new_datetime' must be a valid ISO 8601 datetime with timezone")
    
    new_datetime = parse_datetime(new_datetime_str)
    if not new_datetime:
        raise invalid_request("'new_datetime' could not be parsed")
    
    # Check if session is already past or completed/cancelled
    current_start = parse_datetime(session['start'])
    if not current_start:
        raise invalid_request("Current session has invalid start time")
    
    if current_start < now:
        raise invalid_request("Cannot reschedule a session that has already started or is in the past")
    
    if session['status'] in ('completed', 'cancelled'):
        raise invalid_request(f"Cannot reschedule a {session['status']} session")
    
    # Check if new time is in the future
    if new_datetime <= now:
        raise invalid_request("New session time must be in the future")
    
    # Check if new time is same as current time (no-op)
    if new_datetime == current_start:
        raise invalid_request("New session time is the same as the current time")
    
    # Check for conflicts with same student's other sessions
    student_id = session['student_id']
    mentor_id = session['mentor_id']
    duration = session['duration_min']
    
    new_end = new_datetime + timedelta(minutes=duration)
    
    for other_session in store.sessions:
        if other_session['session_id'] == session_id:
            continue  # Skip the session being rescheduled
        
        other_start = parse_datetime(other_session['start'])
        if not other_start:
            continue
        
        other_end = other_start + timedelta(minutes=other_session['duration_min'])
        
        # Check for time overlap
        if new_datetime < other_end and other_start < new_end:
            # Check if it's the same student
            if other_session['student_id'] == student_id:
                raise invalid_request(
                    f"This time conflicts with another session for the same student "
                    f"(session {other_session['session_id']} at {other_session['start']})"
                )
            
            # Check if it's the same mentor
            if other_session['mentor_id'] == mentor_id:
                raise invalid_request(
                    f"This time conflicts with another session for the same mentor "
                    f"(session {other_session['session_id']} at {other_session['start']})"
                )
    
    # All validations passed - update the session
    store.update_session(session_id, {
        'start': new_datetime_str
    })
    
    # Log the action
    log_action(NAME, caller_id, role, args, {'session_id': session_id})
    
    # Return the updated session
    updated_session = store.get_session(session_id)
    return {"session": redact_session_fields(updated_session, role)}
