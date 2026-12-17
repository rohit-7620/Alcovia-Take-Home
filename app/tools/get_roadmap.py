"""
get_roadmap tool - returns a student's goals and milestones.
"""

from typing import Dict, Any
from app.data_store import get_store
from app.policy import authorize_student_access
from app.errors import invalid_request, not_found
from app.normalize import normalize_milestone_status


NAME = "get_roadmap"

DESCRIPTION = """Returns a student's personal roadmap: their goals and milestones with status and due dates.

WHEN TO USE: When the user asks "what are my goals", "show my roadmap", "what milestones are left", or wants to see progress toward goals.

ARGUMENTS:
- student_id (required): The student whose roadmap to retrieve

WHO CAN USE: Teens (own roadmap only), parents (their children), coaches (assigned students).

RETURNS: Roadmap with student_id, updated_at, and goals (each goal has milestones with status: done/in_progress/not_started).

ERRORS:
- invalid_request: student_id missing or wrong type
- forbidden: caller cannot access this student
- not_found: student exists in caller's scope but has no roadmap

NOTE: If a student has no roadmap, this returns not_found. Do not fabricate or return empty goals."""

INPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "student_id": {
            "type": "string",
            "description": "The student ID whose roadmap to retrieve"
        }
    },
    "required": ["student_id"],
    "additionalProperties": False
}


def handle(caller_id: str, role: str, args: Dict[str, Any]) -> Dict[str, Any]:
    """Handle get_roadmap request."""
    store = get_store()
    
    # Validate args
    student_id = args.get('student_id')
    if not student_id or not isinstance(student_id, str):
        raise invalid_request("'student_id' is required and must be a string")
    
    # Authorize access
    authorize_student_access(caller_id, role, student_id)
    
    # Get roadmap
    roadmap = store.get_roadmap(student_id)
    if not roadmap:
        raise not_found(f"No roadmap found for this student")
    
    # Normalize statuses
    roadmap_copy = {
        'student_id': roadmap['student_id'],
        'updated_at': roadmap['updated_at'],
        'goals': []
    }
    
    for goal in roadmap.get('goals', []):
        goal_copy = {
            'goal_id': goal['goal_id'],
            'title': goal['title'],
            'milestones': []
        }
        
        for milestone in goal.get('milestones', []):
            milestone_copy = {
                'milestone_id': milestone['milestone_id'],
                'title': milestone['title'],
                'status': normalize_milestone_status(milestone['status']),
                'due_date': milestone['due_date']
            }
            goal_copy['milestones'].append(milestone_copy)
        
        roadmap_copy['goals'].append(goal_copy)
    
    return roadmap_copy
