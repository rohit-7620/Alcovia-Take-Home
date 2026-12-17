"""
Normalization functions for dates, statuses, names.
All parsing happens here - no ad-hoc parsing elsewhere.
"""

from datetime import datetime, date
from typing import Optional
import re


def parse_date(date_str: str) -> Optional[date]:
    """
    Parse a date string to a date object.
    Handles ISO format (YYYY-MM-DD) and DD/MM/YYYY format.
    Returns None if invalid.
    """
    if not date_str:
        return None
    
    # Try ISO format first
    try:
        return datetime.fromisoformat(date_str).date()
    except (ValueError, AttributeError):
        pass
    
    # Try DD/MM/YYYY format
    if '/' in date_str:
        try:
            parts = date_str.split('/')
            if len(parts) == 3:
                day, month, year = parts
                return date(int(year), int(month), int(day))
        except (ValueError, IndexError):
            pass
    
    return None


def parse_datetime(datetime_str: str) -> Optional[datetime]:
    """
    Parse a datetime string to a datetime object.
    Returns None if invalid.
    """
    if not datetime_str:
        return None
    
    try:
        return datetime.fromisoformat(datetime_str)
    except (ValueError, AttributeError):
        return None


def normalize_session_status(status: str) -> str:
    """
    Normalize session status values.
    Expected: 'scheduled', 'completed', 'cancelled'
    """
    if not status:
        return ''
    
    status_lower = status.lower().strip()
    
    # Map common variations
    if status_lower in ('scheduled', 'upcoming'):
        return 'scheduled'
    elif status_lower in ('completed', 'done', 'past'):
        return 'completed'
    elif status_lower in ('cancelled', 'canceled'):
        return 'cancelled'
    
    return status_lower


def normalize_milestone_status(status: str) -> str:
    """
    Normalize milestone status values.
    Expected: 'done', 'in_progress', 'not_started'
    """
    if not status:
        return ''
    
    status_lower = status.lower().strip()
    
    # Already normalized in data
    return status_lower


def normalize_name(name: str) -> str:
    """
    Normalize a name for search/comparison.
    - Strip whitespace
    - Lowercase
    - Remove extra spaces
    """
    if not name:
        return ''
    
    # Strip leading/trailing whitespace
    normalized = name.strip()
    
    # Collapse multiple spaces
    normalized = re.sub(r'\s+', ' ', normalized)
    
    # Lowercase for comparison
    normalized = normalized.lower()
    
    return normalized


def normalize_student_id(student_id: str) -> str:
    """
    Normalize student ID (handle case variations like 'st003' vs 'ST003').
    """
    if not student_id:
        return ''
    
    return student_id.upper().strip()


def is_valid_iso_date(date_str: str) -> bool:
    """Check if a string is a valid ISO date (YYYY-MM-DD)."""
    try:
        datetime.strptime(date_str, '%Y-%m-%d')
        return True
    except (ValueError, TypeError):
        return False


def is_valid_iso_datetime(datetime_str: str) -> bool:
    """Check if a string is a valid ISO datetime with timezone."""
    try:
        dt = datetime.fromisoformat(datetime_str)
        # Must have timezone info
        return dt.tzinfo is not None
    except (ValueError, TypeError, AttributeError):
        return False
