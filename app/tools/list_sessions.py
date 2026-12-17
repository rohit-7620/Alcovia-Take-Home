"""
list_sessions tool - returns a student's sessions, optionally filtered by status.
"""

from typing import Dict, Any, List
from datetime import datetime
from app.data_store import get_store
from app.policy import authorize_student_access, redact_session_fields
from app.errors import invalid_request
from app.normalize import parse_datetime
from app import clock


NAME = "list_sessions"

DESCRIPTION = """Returns a list of sessions for a student, optionally filtered by status.

WHEN TO USE: When the user asks "when is my next session", "show upcoming sessions", "what sessions did I have", or wants to see their schedule.

ARGUMENTS:
- student_id (required): The student whose sessions to retrieve
- status (optional): Filter by 'upcoming' (future sessions) or 'past' (completed/past sessions). Omit to see all non-cancelled sessions.

WHO CAN USE: Teens (own sessions only), parents (their children's sessions), coaches (assigned students' sessions).

RETURNS: List of sessions with session_id, student_id, type, mentor_name, start (ISO datetime), duration_min, status, and summary (if available).

STATUS CLASSIFICATION:
- 'upcoming': Sessions with start time after the current time, regardless of stored status
- 'past': Sessions with start time before the current time, regardless of stored status
- Cancelled sessions are excluded from both upcoming and past unless status is omitted

SORTING:
- upcoming: Earliest first (ascending by start time)
- past: Most recent first (descending by start time)

ERRORS:
- invalid_request: student_id missing, status invalid value
- forbidden: caller cannot access this student

NOTE: Status is determined by comparing session start time to meta.json 'now', not by the stored status field. This handles data inconsistencies."""

INPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "student_id": {
            "type": "string",
            "description": "The student ID whose sessions to retrieve"
        },
        "status": {
            "type": "string",
            "enum": ["upcoming", "past"],
            "description": "Optional filter: 'upcoming' for future sessions, 'past' for completed sessions. Omit to see all."
        }
    },
    "required": ["student_id"],
    "additionalProperties": False
}


def handle(caller_id: str, role: str, args: Dict[str, Any]) -> Dict[str, Any]:
    """Handle list_sessions request."""
    store = get_store()
    now = clock.now()
    
    # Validate args
    student_id = args.get('student_id')
    if not student_id or not isinstance(student_id, str):
        raise invalid_request("'student_id' is required and must be a string")
    
    status_filter = args.get('status')
    if status_filter and status_filter not in ('upcoming', 'past'):
        raise invalid_request("'status' must be 'upcoming' or 'past' if provided")
    
    # Authorize access
    authorize_student_access(caller_id, role, student_id)
    
    # Get all sessions for this student
    student_sessions = [s for s in store.sessions if s['student_id'] == student_id]
    
    # Classify and filter sessions
    upcoming_sessions = []
    past_sessions = []
    
    for session in student_sessions:
        # Parse start time
        start_dt = parse_datetime(session['start'])
        if not start_dt:
            continue  # Skip invalid datetimes
        
        # Classify based on actual time, not stored status
        is_cancelled = session.get('status') == 'cancelled'
        
        # Determine actual status
        if start_dt > now:
            actual_status = 'scheduled'
            if not is_cancelled:
                upcoming_sessions.append((start_dt, session))
        else:
            actual_status = 'completed' if session.get('status') == 'completed' else 'completed'
            if not is_cancelled:
                past_sessions.append((start_dt, session))
    
    # Apply status filter
    if status_filter == 'upcoming':
        # Sort upcoming: earliest first
        upcoming_sessions.sort(key=lambda x: x[0])
        result_sessions = [s for _, s in upcoming_sessions]
    elif status_filter == 'past':
        # Sort past: most recent first
        past_sessions.sort(key=lambda x: x[0], reverse=True)
        result_sessions = [s for _, s in past_sessions]
    else:
        # No filter: return all non-cancelled, sorted by time
        all_sessions = upcoming_sessions + past_sessions
        all_sessions.sort(key=lambda x: x[0])
        result_sessions = [s for _, s in all_sessions]
    
    # Redact fields and return
    sessions = [redact_session_fields(s, role) for s in result_sessions]
    
    return {"sessions": sessions}
