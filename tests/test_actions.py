"""
Tests for action tools: escalate_to_coach, log_feedback, and action logging.
"""

import pytest
import json


class TestEscalateToCoach:
    """WHY: Escalate must create valid tasks and handle edge cases."""
    
    def test_escalate_creates_task_for_assigned_coach(self, client):
        """WHY: Task should be assigned to student's actual coach."""
        response = client.post("/tools/escalate_to_coach", json={
            "caller_id": "P009",
            "role": "parent",
            "args": {
                "student_id": "ST009",
                "reason": "mentor_change",
                "summary": "Parent asked to change Vivaan's mentor because the current session timings clash with his football practice."
            }
        })
        
        assert response.status_code == 200
        data = response.json()
        assert data["ok"] is True
        assert data["data"]["task"]["student_id"] == "ST009"
        assert data["data"]["task"]["coach_id"] == "C02"  # ST009's coach
        assert data["data"]["task"]["reason"] == "mentor_change"
        assert "task_id" in data["data"]["task"]
    
    def test_escalate_requires_minimum_summary_length(self, client):
        """WHY: Summary must be meaningful (at least 10 chars)."""
        response = client.post("/tools/escalate_to_coach", json={
            "caller_id": "P009",
            "role": "parent",
            "args": {
                "student_id": "ST009",
                "reason": "general",
                "summary": "Help"  # Too short
            }
        })
        
        assert response.status_code == 200
        data = response.json()
        assert data["ok"] is False
        assert data["error"]["code"] == "invalid_request"
    
    def test_escalate_enforces_maximum_summary_length(self, client):
        """WHY: Prevent abuse with extremely long summaries."""
        response = client.post("/tools/escalate_to_coach", json={
            "caller_id": "P009",
            "role": "parent",
            "args": {
                "student_id": "ST009",
                "reason": "general",
                "summary": "x" * 501  # Too long
            }
        })
        
        assert response.status_code == 200
        data = response.json()
        assert data["ok"] is False
        assert data["error"]["code"] == "invalid_request"
    
    def test_escalate_requires_non_empty_reason(self, client):
        """WHY: Reason is required for categorization."""
        response = client.post("/tools/escalate_to_coach", json={
            "caller_id": "P009",
            "role": "parent",
            "args": {
                "student_id": "ST009",
                "reason": "   ",  # Whitespace only
                "summary": "Need help with something important"
            }
        })
        
        assert response.status_code == 200
        data = response.json()
        assert data["ok"] is False
        assert data["error"]["code"] == "invalid_request"
    
    def test_escalate_logged_to_actions_log(self, client):
        """WHY: All actions must be logged."""
        client.post("/reset")
        
        client.post("/tools/escalate_to_coach", json={
            "caller_id": "P009",
            "role": "parent",
            "args": {
                "student_id": "ST009",
                "reason": "general",
                "summary": "Need assistance with scheduling"
            }
        })
        
        with open('actions_log.jsonl', 'r') as f:
            lines = f.readlines()
        
        assert len(lines) == 1
        entry = json.loads(lines[0])
        assert entry["tool"] == "escalate_to_coach"
        assert entry["caller_id"] == "P009"


class TestLogFeedback:
    """WHY: Feedback tool must validate and log correctly."""
    
    def test_log_feedback_creates_feedback_id(self, client):
        """WHY: Each feedback needs unique ID."""
        response = client.post("/tools/log_feedback", json={
            "caller_id": "ST010",
            "role": "teen",
            "args": {
                "student_id": "ST010",
                "text": "The last workshop was too fast. I could not finish the exercise."
            }
        })
        
        assert response.status_code == 200
        data = response.json()
        assert data["ok"] is True
        assert "feedback_id" in data["data"]["feedback"]
        assert data["data"]["feedback"]["student_id"] == "ST010"
    
    def test_log_feedback_requires_minimum_text_length(self, client):
        """WHY: Feedback must be meaningful."""
        response = client.post("/tools/log_feedback", json={
            "caller_id": "ST010",
            "role": "teen",
            "args": {
                "student_id": "ST010",
                "text": "Bad"  # Too short
            }
        })
        
        assert response.status_code == 200
        data = response.json()
        assert data["ok"] is False
        assert data["error"]["code"] == "invalid_request"
    
    def test_log_feedback_enforces_maximum_text_length(self, client):
        """WHY: Prevent abuse."""
        response = client.post("/tools/log_feedback", json={
            "caller_id": "ST010",
            "role": "teen",
            "args": {
                "student_id": "ST010",
                "text": "x" * 1001  # Too long
            }
        })
        
        assert response.status_code == 200
        data = response.json()
        assert data["ok"] is False
        assert data["error"]["code"] == "invalid_request"
    
    def test_log_feedback_logged_to_actions_log(self, client):
        """WHY: All actions must be logged."""
        client.post("/reset")
        
        client.post("/tools/log_feedback", json={
            "caller_id": "ST010",
            "role": "teen",
            "args": {
                "student_id": "ST010",
                "text": "Great program, learning a lot!"
            }
        })
        
        with open('actions_log.jsonl', 'r') as f:
            lines = f.readlines()
        
        assert len(lines) == 1
        entry = json.loads(lines[0])
        assert entry["tool"] == "log_feedback"


class TestActionsLog:
    """WHY: Action log must correctly track all successful actions."""
    
    def test_actions_log_format(self, client):
        """WHY: Log entries must have correct structure."""
        client.post("/reset")
        
        client.post("/tools/log_feedback", json={
            "caller_id": "ST001",
            "role": "teen",
            "args": {
                "student_id": "ST001",
                "text": "Test feedback"
            }
        })
        
        with open('actions_log.jsonl', 'r') as f:
            line = f.readline()
        
        entry = json.loads(line)
        assert "timestamp" in entry
        assert "tool" in entry
        assert "caller_id" in entry
        assert "role" in entry
        assert "args" in entry
        assert "result" in entry
    
    def test_multiple_actions_logged_sequentially(self, client):
        """WHY: Log must track sequences of actions."""
        client.post("/reset")
        
        # Action 1
        client.post("/tools/log_feedback", json={
            "caller_id": "ST001",
            "role": "teen",
            "args": {"student_id": "ST001", "text": "Feedback 1"}
        })
        
        # Action 2
        client.post("/tools/escalate_to_coach", json={
            "caller_id": "P001",
            "role": "parent",
            "args": {
                "student_id": "ST001",
                "reason": "general",
                "summary": "Need help with something"
            }
        })
        
        # Action 3
        client.post("/tools/reschedule_session", json={
            "caller_id": "P001",
            "role": "parent",
            "args": {
                "session_id": "S001",
                "new_datetime": "2026-12-23T18:00:00+05:30"
            }
        })
        
        with open('actions_log.jsonl', 'r') as f:
            lines = f.readlines()
        
        assert len(lines) == 3
        tools = [json.loads(line)["tool"] for line in lines]
        assert tools == ["log_feedback", "escalate_to_coach", "reschedule_session"]
    
    def test_reset_clears_actions_log(self, client):
        """WHY: Reset must restore pristine state including empty log."""
        # Create some actions
        client.post("/tools/log_feedback", json={
            "caller_id": "ST001",
            "role": "teen",
            "args": {"student_id": "ST001", "text": "Test feedback"}
        })
        
        # Reset
        response = client.post("/reset")
        assert response.status_code == 200
        
        # Verify log is empty
        with open('actions_log.jsonl', 'r') as f:
            content = f.read()
        
        assert content == ""
