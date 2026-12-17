"""
get_progress tool - returns progress log entries for a student within a date range.
"""

from typing import Dict, Any, List
from datetime import date
from app.data_store import get_store
from app.policy import authorize_student_access, redact_progress_log_fields
from app.errors import invalid_request
from app.normalize import parse_date, is_valid_iso_date


NAME = "get_progress"

DESCRIPTION = """Returns progress log entries for a student, optionally filtered by date range.

WHEN TO USE: When the user asks "how is my progress", "what did I do last month", "show my recent updates", or wants to see logged progress.

ARGUMENTS:
- student_id (required): The student whose progress to retrieve
- from (optional): Start date (YYYY-MM-DD format, inclusive). Defaults to beginning of time.
- to (optional): End date (YYYY-MM-DD format, inclusive). Defaults to end of time.

WHO CAN USE: Teens (own progress only), parents (their children), coaches (assigned students).

RETURNS: List of progress entries with log_id, student_id, date, and text. Sorted by date (earliest first). Empty list if no entries in range (not an error).

ERRORS:
- invalid_request: student_id missing, from/to not valid ISO dates, from > to
- forbidden: caller cannot access this student

NOTE: Dates are compared as date-only (ignoring time). Both from and to are inclusive. The tool handles mixed date formats in the data (ISO and DD/MM/YYYY) transparently."""

INPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "student_id": {
            "type": "string",
            "description": "The student ID whose progress to retrieve"
        },
        "from": {
            "type": "string",
            "format": "date",
            "description": "Optional start date (YYYY-MM-DD, inclusive)"
        },
        "to": {
            "type": "string",
            "format": "date",
            "description": "Optional end date (YYYY-MM-DD, inclusive)"
        }
    },
    "required": ["student_id"],
    "additionalProperties": False
}


def handle(caller_id: str, role: str, args: Dict[str, Any]) -> Dict[str, Any]:
    """Handle get_progress request."""
    store = get_store()
    
    # Validate args
    student_id = args.get('student_id')
    if not student_id or not isinstance(student_id, str):
        raise invalid_request("'student_id' is required and must be a string")
    
    from_str = args.get('from')
    to_str = args.get('to')
    
    from_date = None
    to_date = None
    
    if from_str is not None:
        if not isinstance(from_str, str) or not is_valid_iso_date(from_str):
            raise invalid_request("'from' must be a valid ISO date (YYYY-MM-DD)")
        from_date = parse_date(from_str)
    
    if to_str is not None:
        if not isinstance(to_str, str) or not is_valid_iso_date(to_str):
            raise invalid_request("'to' must be a valid ISO date (YYYY-MM-DD)")
        to_date = parse_date(to_str)
    
    # Validate date range
    if from_date and to_date and from_date > to_date:
        raise invalid_request("'from' date must be before or equal to 'to' date")
    
    # Authorize access
    authorize_student_access(caller_id, role, student_id)
    
    # Get progress logs
    logs = store.get_progress_logs(student_id)
    
    # Filter by date range
    filtered_logs = []
    for log in logs:
        log_date = parse_date(log['date'])
        if not log_date:
            continue  # Skip invalid dates
        
        # Apply filters
        if from_date and log_date < from_date:
            continue
        if to_date and log_date > to_date:
            continue
        
        filtered_logs.append((log_date, log))
    
    # Sort by date (earliest first)
    filtered_logs.sort(key=lambda x: x[0])
    
    # Redact fields and return
    entries = [redact_progress_log_fields(log, role) for _, log in filtered_logs]
    
    return {"entries": entries}
