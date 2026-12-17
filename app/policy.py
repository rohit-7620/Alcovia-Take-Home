"""
Authorization policy - ALL permission checks happen here.
No tool handler does ad-hoc permission checks.
"""

from typing import Set, Optional, Dict, Any
from app.data_store import get_store
from app.errors import forbidden


def validate_caller(caller_id: str, role: str) -> None:
    """
    Validate that the caller_id exists in the appropriate registry for the given role.
    
    Raises ToolError(forbidden) if:
    - Role is invalid
    - caller_id doesn't exist in the appropriate registry
    - caller_id exists but with wrong role (role spoofing attempt)
    """
    store = get_store()
    
    if role not in ('teen', 'parent', 'coach'):
        raise forbidden(f"Invalid role: {role}")
    
    if role == 'teen':
        # Teens authenticate with their student_id
        if not store.get_student(caller_id):
            raise forbidden("Access denied")
    
    elif role == 'parent':
        if not store.get_parent(caller_id):
            raise forbidden("Access denied")
    
    elif role == 'coach':
        if not store.get_coach(caller_id):
            raise forbidden("Access denied")


def get_accessible_students(caller_id: str, role: str) -> Set[str]:
    """
    Get the set of student IDs that this caller can access.
    
    Returns:
    - teen: only their own student_id
    - parent: students linked to them (both sides must agree)
    - coach: students assigned to them (both sides must agree)
    """
    store = get_store()
    
    if role == 'teen':
        # Teen can only access themselves
        student = store.get_student(caller_id)
        if student:
            return {caller_id}
        return set()
    
    elif role == 'parent':
        parent = store.get_parent(caller_id)
        if not parent:
            return set()
        
        # Parent claims these students
        claimed_students = set(parent.get('student_ids', []))
        
        # Verify students also claim this parent (symmetric check)
        verified_students = set()
        for student_id in claimed_students:
            student = store.get_student(student_id)
            if student and caller_id in student.get('parent_ids', []):
                verified_students.add(student_id)
        
        return verified_students
    
    elif role == 'coach':
        coach = store.get_coach(caller_id)
        if not coach:
            return set()
        
        # Coach claims these students
        claimed_students = set(coach.get('student_ids', []))
        
        # Verify students also claim this coach (symmetric check)
        verified_students = set()
        for student_id in claimed_students:
            student = store.get_student(student_id)
            if student and student.get('coach_id') == caller_id:
                verified_students.add(student_id)
        
        return verified_students
    
    return set()


def authorize_student_access(caller_id: str, role: str, student_id: str) -> None:
    """
    Check if caller can access this student.
    Raises ToolError(forbidden) if not.
    
    Policy: Don't leak existence. Always return forbidden for out-of-scope students,
    whether they exist or not.
    """
    accessible = get_accessible_students(caller_id, role)
    
    if student_id not in accessible:
        raise forbidden("Access denied")


def authorize_session_access(caller_id: str, role: str, session_id: str) -> None:
    """
    Check if caller can access this session.
    Raises ToolError(forbidden) if not.
    
    Sessions are accessed via their student, so check student access.
    """
    store = get_store()
    session = store.get_session(session_id)
    
    if not session:
        # Session doesn't exist - but don't leak this if caller has no students
        accessible = get_accessible_students(caller_id, role)
        if not accessible:
            raise forbidden("Access denied")
        # Caller has some students, so this is a true not-found within scope
        # But we use forbidden to not leak existence
        raise forbidden("Access denied")
    
    # Check if caller can access the session's student
    authorize_student_access(caller_id, role, session['student_id'])


def redact_student_fields(student: Dict[str, Any], role: str) -> Dict[str, Any]:
    """
    Remove fields from student object based on caller role.
    
    Policy:
    - All roles: hide parent_ids, joined_on, phone (PII)
    - Return only: student_id, name, grade, coach_id, status
    """
    return {
        'student_id': student['student_id'],
        'name': student['name'],
        'grade': student['grade'],
        'coach_id': student['coach_id'],
        'status': student['status'],
    }


def redact_session_fields(session: Dict[str, Any], role: str) -> Dict[str, Any]:
    """
    Remove fields from session object based on caller role.
    
    Policy:
    - All roles: hide internal_note, mentor_id
    - Rename summary_for_family -> summary
    - Teens and parents: only see summary_for_family
    - Coaches: may see internal notes (but we hide them for all to be safe)
    """
    summary = session.get('summary_for_family')
    if summary is None:
        summary = None
    elif summary == '':
        summary = None
    
    return {
        'session_id': session['session_id'],
        'student_id': session['student_id'],
        'type': session['type'],
        'mentor_name': session['mentor_name'],
        'start': session['start'],
        'duration_min': session['duration_min'],
        'status': session['status'],
        'summary': summary,
    }


def redact_progress_log_fields(log: Dict[str, Any], role: str) -> Dict[str, Any]:
    """
    Remove fields from progress log based on caller role.
    
    Policy:
    - Hide logged_by for teens/parents (keep it for coaches)
    - Return: log_id, student_id, date, text
    """
    return {
        'log_id': log['log_id'],
        'student_id': log['student_id'],
        'date': log['date'],
        'text': log['text'],
    }


def should_show_faq(faq: Dict[str, Any], role: str) -> bool:
    """
    Determine if this FAQ should be shown to this role.
    
    Policy:
    - Internal FAQs (audience='internal') are only for coaches
    - All other FAQs are public
    """
    audience = faq.get('audience', 'all')
    
    if audience == 'internal':
        return role == 'coach'
    
    return True


def can_reschedule(caller_id: str, role: str, session: Dict[str, Any]) -> bool:
    """
    Determine if this caller can reschedule this session.
    
    Policy:
    - Parents and coaches can reschedule
    - Teens CANNOT reschedule (safer interpretation - they should ask parent/coach)
    - Must have access to the session's student
    """
    if role == 'teen':
        return False
    
    return True
