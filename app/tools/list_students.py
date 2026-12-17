"""
list_students tool - returns students the caller can access, optionally filtered by name.
"""

from typing import Dict, Any, Optional
from app.data_store import get_store
from app.policy import get_accessible_students, redact_student_fields
from app.normalize import normalize_name
from app.errors import invalid_request


NAME = "list_students"

DESCRIPTION = """Returns the list of students this caller is authorized to act for.

WHEN TO USE: When the user asks "who are my students", "show my children", or needs to pick a student before another action.

ARGUMENTS:
- name (optional): Filter students by name. Matching is case-insensitive, whitespace-insensitive, and supports partial matches.

WHO CAN USE: All roles (teen, parent, coach). Teens see only themselves, parents see their children, coaches see assigned students.

RETURNS: List of students with student_id, name, grade, coach_id, status. Empty list if no matches (not an error).

ERRORS:
- invalid_request: name argument is invalid type
- forbidden: caller_id or role is invalid

NOTE: Never use this tool to search for students outside the caller's scope. The name filter only searches WITHIN accessible students."""

INPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "name": {
            "type": "string",
            "description": "Optional filter: search for students by name (case-insensitive, partial matches allowed)"
        }
    },
    "additionalProperties": False
}


def handle(caller_id: str, role: str, args: Dict[str, Any]) -> Dict[str, Any]:
    """Handle list_students request."""
    store = get_store()
    
    # Validate args
    name_filter = args.get('name')
    if name_filter is not None and not isinstance(name_filter, str):
        raise invalid_request("'name' must be a string")
    
    # Get accessible students
    accessible_ids = get_accessible_students(caller_id, role)
    
    # Fetch and filter students
    students = []
    for student_id in accessible_ids:
        student = store.get_student(student_id)
        if student:
            # Apply name filter if provided
            if name_filter:
                normalized_filter = normalize_name(name_filter)
                normalized_student_name = normalize_name(student['name'])
                
                # Partial match: filter appears in name
                if normalized_filter not in normalized_student_name:
                    continue
            
            # Redact fields based on role
            students.append(redact_student_fields(student, role))
    
    # Sort by student_id for deterministic output
    students.sort(key=lambda s: s['student_id'])
    
    return {"students": students}
