"""
Data store - loads and holds all state, provides reset() and atomic mutations.
"""

import json
import copy
from pathlib import Path
from typing import Dict, List, Any, Optional
from datetime import datetime
from app import clock


class DataStore:
    """
    In-memory data store that loads from JSON files and supports mutations.
    Maintains pristine copies for reset().
    """
    
    def __init__(self, data_dir: str = 'data'):
        self.data_dir = Path(data_dir)
        self._pristine = {}
        self._load_data()
    
    def _load_data(self) -> None:
        """Load all data files into memory."""
        # Load pristine copies
        self._pristine = {
            'students': self._load_json('students.json'),
            'parents': self._load_json('parents.json'),
            'coaches': self._load_json('coaches.json'),
            'sessions': self._load_json('sessions.json'),
            'roadmaps': self._load_json('roadmaps.json'),
            'progress_logs': self._load_json('progress_logs.json'),
            'faqs': self._load_json('faqs.json'),
            'meta': self._load_json('meta.json'),
        }
        
        # Create working copies (deep copy)
        self.students: List[Dict] = copy.deepcopy(self._pristine['students'])
        self.parents: List[Dict] = copy.deepcopy(self._pristine['parents'])
        self.coaches: List[Dict] = copy.deepcopy(self._pristine['coaches'])
        self.sessions: List[Dict] = copy.deepcopy(self._pristine['sessions'])
        self.roadmaps: List[Dict] = copy.deepcopy(self._pristine['roadmaps'])
        self.progress_logs: List[Dict] = copy.deepcopy(self._pristine['progress_logs'])
        self.faqs: List[Dict] = copy.deepcopy(self._pristine['faqs'])
        self.meta: Dict = copy.deepcopy(self._pristine['meta'])
        
        # Build lookup indexes
        self._build_indexes()
    
    def _load_json(self, filename: str) -> Any:
        """Load a JSON file from the data directory."""
        with open(self.data_dir / filename, 'r', encoding='utf-8') as f:
            return json.load(f)
    
    def _build_indexes(self) -> None:
        """Build lookup indexes for fast access."""
        self.students_by_id = {s['student_id']: s for s in self.students}
        self.parents_by_id = {p['parent_id']: p for p in self.parents}
        self.coaches_by_id = {c['coach_id']: c for c in self.coaches}
        self.sessions_by_id = {s['session_id']: s for s in self.sessions}
        self.roadmaps_by_student = {r['student_id']: r for r in self.roadmaps}
        
        # Handle duplicate session IDs (S057 appears twice - use last occurrence)
        for session in self.sessions:
            self.sessions_by_id[session['session_id']] = session
    
    def reset(self) -> None:
        """Reset all data to pristine state."""
        self.students = copy.deepcopy(self._pristine['students'])
        self.parents = copy.deepcopy(self._pristine['parents'])
        self.coaches = copy.deepcopy(self._pristine['coaches'])
        self.sessions = copy.deepcopy(self._pristine['sessions'])
        self.roadmaps = copy.deepcopy(self._pristine['roadmaps'])
        self.progress_logs = copy.deepcopy(self._pristine['progress_logs'])
        self.faqs = copy.deepcopy(self._pristine['faqs'])
        self.meta = copy.deepcopy(self._pristine['meta'])
        
        self._build_indexes()
        clock.reset_clock()
    
    def get_student(self, student_id: str) -> Optional[Dict]:
        """Get a student by ID."""
        return self.students_by_id.get(student_id)
    
    def get_parent(self, parent_id: str) -> Optional[Dict]:
        """Get a parent by ID."""
        return self.parents_by_id.get(parent_id)
    
    def get_coach(self, coach_id: str) -> Optional[Dict]:
        """Get a coach by ID."""
        return self.coaches_by_id.get(coach_id)
    
    def get_session(self, session_id: str) -> Optional[Dict]:
        """Get a session by ID."""
        return self.sessions_by_id.get(session_id)
    
    def get_roadmap(self, student_id: str) -> Optional[Dict]:
        """Get a roadmap by student ID."""
        return self.roadmaps_by_student.get(student_id)
    
    def get_progress_logs(self, student_id: str) -> List[Dict]:
        """Get all progress logs for a student."""
        # Handle case variations (e.g., 'st003' vs 'ST003')
        return [
            log for log in self.progress_logs
            if log['student_id'].upper() == student_id.upper()
        ]
    
    def update_session(self, session_id: str, updates: Dict) -> None:
        """
        Atomically update a session.
        Updates both the list and the index.
        """
        session = self.sessions_by_id.get(session_id)
        if session:
            session.update(updates)
    
    def _generate_id(self, prefix: str, existing_ids: set) -> str:
        """Generate a unique ID with a prefix."""
        counter = 1
        while True:
            new_id = f"{prefix}-{counter:04d}"
            if new_id not in existing_ids:
                return new_id
            counter += 1


# Global data store instance
_store: Optional[DataStore] = None


def get_store() -> DataStore:
    """Get the global data store instance."""
    global _store
    if _store is None:
        _store = DataStore()
    return _store


def reset_store() -> None:
    """Reset the global data store."""
    store = get_store()
    store.reset()
