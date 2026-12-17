"""
Tests for reschedule_session - the most complex and risky tool.
"""

import pytest
import json
from pathlib import Path


class TestRescheduleValidations:
    """WHY: Reschedule has many validation rules that must all be enforced."""
    
    def test_teen_cannot_reschedule(self, client):
        """WHY: Teens should ask parents/coaches, not reschedule directly."""
        response = client.post("/tools/reschedule_session", json={
            "caller_id": "ST001",
            "role": "teen",
            "args": {
                "session_id": "S001",
                "new_datetime": "2026-12-23T18:00:00+05:30"
            }
        })
        
        assert response.status_code == 200
        data = response.json()
        assert data["ok"] is False
        assert data["error"]["code"] == "forbidden"
    
    def test_parent_can_reschedule(self, client):
        """WHY: Parents should be able to reschedule their children's sessions."""
        response = client.post("/tools/reschedule_session", json={
            "caller_id": "P014",
            "role": "parent",
            "args": {
                "session_id": "S005",
                "new_datetime": "2026-12-28T17:30:00+05:30"
            }
        })
        
        assert response.status_code == 200
        data = response.json()
        assert data["ok"] is True
        assert data["data"]["session"]["start"] == "2026-12-28T17:30:00+05:30"
    
    def test_cannot_reschedule_past_session(self, client):
        """WHY: Past sessions are immutable."""
        response = client.post("/tools/reschedule_session", json={
            "caller_id": "P001",
            "role": "parent",
            "args": {
                "session_id": "S013",  # Past session for ST001
                "new_datetime": "2026-12-25T18:00:00+05:30"
            }
        })
        
        assert response.status_code == 200
        data = response.json()
        assert data["ok"] is False
        assert data["error"]["code"] == "invalid_request"
    
    def test_cannot_reschedule_to_past_time(self, client):
        """WHY: New time must be in the future."""
        response = client.post("/tools/reschedule_session", json={
            "caller_id": "P014",
            "role": "parent",
            "args": {
                "session_id": "S005",
                "new_datetime": "2026-12-15T17:00:00+05:30"  # Before meta.now
            }
        })
        
        assert response.status_code == 200
        data = response.json()
        assert data["ok"] is False
        assert data["error"]["code"] == "invalid_request"
        assert "future" in data["error"]["message"].lower()
    
    def test_cannot_reschedule_to_same_time(self, client):
        """WHY: No-op reschedules should be rejected."""
        # S005 is at 2026-12-29T16:30:00+05:30
        response = client.post("/tools/reschedule_session", json={
            "caller_id": "P014",
            "role": "parent",
            "args": {
                "session_id": "S005",
                "new_datetime": "2026-12-29T16:30:00+05:30"
            }
        })
        
        assert response.status_code == 200
        data = response.json()
        assert data["ok"] is False
        assert data["error"]["code"] == "invalid_request"
    
    def test_datetime_without_timezone_needs_clarification(self, client):
        """WHY: Ambiguous timezone should trigger needs_clarification."""
        response = client.post("/tools/reschedule_session", json={
            "caller_id": "P014",
            "role": "parent",
            "args": {
                "session_id": "S005",
                "new_datetime": "2026-12-28T17:00:00"  # No timezone
            }
        })
        
        assert response.status_code == 200
        data = response.json()
        assert data["ok"] is False
        assert data["error"]["code"] == "needs_clarification"
        assert "timezone" in data["error"]["message"].lower()
    
    def test_cannot_reschedule_cancelled_session(self, client):
        """WHY: Cancelled sessions should not be reschedulable."""
        response = client.post("/tools/reschedule_session", json={
            "caller_id": "P005",
            "role": "parent",
            "args": {
                "session_id": "S009",  # Cancelled session for ST004
                "new_datetime": "2026-12-30T18:00:00+05:30"
            }
        })
        
        assert response.status_code == 200
        data = response.json()
        assert data["ok"] is False
        assert data["error"]["code"] == "invalid_request"


class TestRescheduleConflicts:
    """WHY: Reschedule must detect conflicts with other sessions."""
    
    def test_conflict_with_same_student_session(self, client):
        """WHY: Student can't have overlapping sessions."""
        # ST001 has S001 at 2026-12-22T18:00:00+05:30 (future)
        # Try to reschedule S013 (past, so won't work) - change to S016 which is future
        # ST001's S016 is at 2027-01-05T17:30:00+05:30
        # Try to schedule S001 to overlap
        response = client.post("/tools/reschedule_session", json={
            "caller_id": "P001",
            "role": "parent",
            "args": {
                "session_id": "S001",
                "new_datetime": "2027-01-05T17:45:00+05:30"  # Overlaps with S016
            }
        })
        
        assert response.status_code == 200
        data = response.json()
        assert data["ok"] is False
        assert data["error"]["code"] == "invalid_request"
        assert "conflict" in data["error"]["message"].lower()
    
    def test_no_conflict_if_sessions_dont_overlap(self, client):
        """WHY: Adjacent sessions (no overlap) should be allowed."""
        # S005 is 45 min starting at 2026-12-29T16:30:00
        # Schedule it to end exactly when another starts (if any)
        response = client.post("/tools/reschedule_session", json={
            "caller_id": "P014",
            "role": "parent",
            "args": {
                "session_id": "S005",
                "new_datetime": "2026-12-30T10:00:00+05:30"
            }
        })
        
        assert response.status_code == 200
        data = response.json()
        # Should succeed if no conflicts
        assert data["ok"] is True


class TestRescheduleAtomicity:
    """WHY: Failed reschedule must leave data unchanged."""
    
    def test_failed_reschedule_does_not_mutate_data(self, client):
        """WHY: If validation fails, nothing should change."""
        # Get original session time
        response1 = client.post("/tools/list_sessions", json={
            "caller_id": "P014",
            "role": "parent",
            "args": {"student_id": "ST014"}
        })
        original_time = None
        for s in response1.json()["data"]["sessions"]:
            if s["session_id"] == "S005":
                original_time = s["start"]
                break
        
        # Try invalid reschedule (to past)
        response2 = client.post("/tools/reschedule_session", json={
            "caller_id": "P014",
            "role": "parent",
            "args": {
                "session_id": "S005",
                "new_datetime": "2026-12-15T10:00:00+05:30"
            }
        })
        assert response2.json()["ok"] is False
        
        # Verify time unchanged
        response3 = client.post("/tools/list_sessions", json={
            "caller_id": "P014",
            "role": "parent",
            "args": {"student_id": "ST014"}
        })
        for s in response3.json()["data"]["sessions"]:
            if s["session_id"] == "S005":
                assert s["start"] == original_time
    
    def test_failed_reschedule_not_logged(self, client):
        """WHY: Only successful actions should be logged."""
        # Clear log
        client.post("/reset")
        
        # Try invalid reschedule
        client.post("/tools/reschedule_session", json={
            "caller_id": "P014",
            "role": "parent",
            "args": {
                "session_id": "S005",
                "new_datetime": "2026-12-15T10:00:00+05:30"
            }
        })
        
        # Check log file
        with open('actions_log.jsonl', 'r') as f:
            lines = f.readlines()
        
        assert len(lines) == 0  # No entry for failed reschedule


class TestRescheduleVisibility:
    """WHY: Successful reschedule must be immediately visible."""
    
    def test_rescheduled_session_visible_in_list_sessions(self, client):
        """WHY: Changes must be visible to subsequent calls."""
        # Reschedule
        response1 = client.post("/tools/reschedule_session", json={
            "caller_id": "P014",
            "role": "parent",
            "args": {
                "session_id": "S005",
                "new_datetime": "2026-12-28T17:30:00+05:30"
            }
        })
        assert response1.json()["ok"] is True
        
        # Verify visible
        response2 = client.post("/tools/list_sessions", json={
            "caller_id": "P014",
            "role": "parent",
            "args": {"student_id": "ST014", "status": "upcoming"}
        })
        
        s005 = next((s for s in response2.json()["data"]["sessions"] 
                    if s["session_id"] == "S005"), None)
        assert s005 is not None
        assert s005["start"] == "2026-12-28T17:30:00+05:30"


class TestRescheduleLogging:
    """WHY: Successful reschedules must be logged."""
    
    def test_successful_reschedule_logged_to_actions_log(self, client):
        """WHY: Audit trail of all actions is required."""
        # Reset to clear log
        client.post("/reset")
        
        # Reschedule
        client.post("/tools/reschedule_session", json={
            "caller_id": "P014",
            "role": "parent",
            "args": {
                "session_id": "S005",
                "new_datetime": "2026-12-28T17:30:00+05:30"
            }
        })
        
        # Check log
        with open('actions_log.jsonl', 'r') as f:
            lines = f.readlines()
        
        assert len(lines) == 1
        entry = json.loads(lines[0])
        assert entry["tool"] == "reschedule_session"
        assert entry["caller_id"] == "P014"
        assert entry["role"] == "parent"
        assert entry["args"]["session_id"] == "S005"
