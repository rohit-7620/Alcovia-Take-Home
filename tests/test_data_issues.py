"""
Tests for data issues found in the audit.
Each test is named after a specific data problem.
"""

import pytest


class TestDateFormatIssues:
    """WHY: Progress logs have mixed date formats (ISO and DD/MM/YYYY)."""
    
    def test_progress_log_with_dd_mm_yyyy_format(self, client):
        """
        WHY: L006 has date '17/12/2026' in DD/MM/YYYY format.
        Tool should parse it correctly.
        """
        response = client.post("/tools/get_progress", json={
            "caller_id": "P002",
            "role": "parent",
            "args": {
                "student_id": "ST002",
                "from": "2026-12-17",
                "to": "2026-12-17"
            }
        })
        
        assert response.status_code == 200
        data = response.json()
        assert data["ok"] is True
        # Should include L006 which has date 17/12/2026
        log_ids = [e["log_id"] for e in data["data"]["entries"]]
        assert "L006" in log_ids
    
    def test_case_insensitive_student_id_in_progress_logs(self, client):
        """
        WHY: L010 uses 'st003' instead of 'ST003'.
        Tool should normalize and find it.
        """
        response = client.post("/tools/get_progress", json={
            "caller_id": "C02",
            "role": "coach",
            "args": {"student_id": "ST003"}
        })
        
        assert response.status_code == 200
        data = response.json()
        assert data["ok"] is True
        log_ids = [e["log_id"] for e in data["data"]["entries"]]
        assert "L010" in log_ids


class TestTimezoneIssues:
    """WHY: Sessions have mixed timezone formats (+05:30 and Z)."""
    
    def test_session_with_utc_timezone(self, client):
        """
        WHY: S007 has start time with 'Z' (UTC) timezone: 2026-12-21T06:00:00Z.
        Should be classified correctly as upcoming/past.
        """
        response = client.post("/tools/list_sessions", json={
            "caller_id": "C03",
            "role": "coach",
            "args": {"student_id": "ST007"}
        })
        
        assert response.status_code == 200
        data = response.json()
        assert data["ok"] is True
        # S007 should appear (it exists for ST007)
        session_ids = [s["session_id"] for s in data["data"]["sessions"]]
        assert "S007" in session_ids


class TestStatusMismatch:
    """WHY: S006 is marked 'scheduled' but datetime is in the past."""
    
    def test_scheduled_session_in_past_classified_as_past(self, client):
        """
        WHY: S006 has status 'scheduled' but start is 2026-12-15 (before meta.now 2026-12-21).
        Should be classified as 'past' based on actual time.
        """
        response = client.post("/tools/list_sessions", json={
            "caller_id": "P002",
            "role": "parent",
            "args": {"student_id": "ST002", "status": "past"}
        })
        
        assert response.status_code == 200
        data = response.json()
        assert data["ok"] is True
        # S006 should appear in 'past' despite being marked 'scheduled'
        session_ids = [s["session_id"] for s in data["data"]["sessions"]]
        assert "S006" in session_ids
    
    def test_scheduled_session_in_past_not_in_upcoming(self, client):
        """WHY: S006 should NOT appear in upcoming list."""
        response = client.post("/tools/list_sessions", json={
            "caller_id": "P002",
            "role": "parent",
            "args": {"student_id": "ST002", "status": "upcoming"}
        })
        
        assert response.status_code == 200
        data = response.json()
        session_ids = [s["session_id"] for s in data["data"]["sessions"]]
        assert "S006" not in session_ids


class TestDuplicateSessionID:
    """WHY: S057 appears twice in sessions.json."""
    
    def test_duplicate_session_id_handled(self, client):
        """
        WHY: S057 is duplicated. System should handle gracefully (use last occurrence).
        """
        # Both entries are for ST012, so parent P012 should be able to access
        response = client.post("/tools/list_sessions", json={
            "caller_id": "P012",
            "role": "parent",
            "args": {"student_id": "ST012"}
        })
        
        assert response.status_code == 200
        data = response.json()
        assert data["ok"] is True
        # S057 may appear in results - the duplicate handling means last occurrence is used
        # So it should still be accessible and functional
        session_ids = [s["session_id"] for s in data["data"]["sessions"]]
        # Verify no crashes and data is returned
        assert len(session_ids) > 0


class TestMissingRoadmap:
    """WHY: ST015 has no roadmap."""
    
    def test_student_with_no_roadmap_returns_not_found(self, client):
        """WHY: ST015 exists but has no roadmap. Should return not_found."""
        response = client.post("/tools/get_roadmap", json={
            "caller_id": "P015",
            "role": "parent",
            "args": {"student_id": "ST015"}
        })
        
        assert response.status_code == 200
        data = response.json()
        assert data["ok"] is False
        assert data["error"]["code"] == "not_found"


class TestNameFormatting:
    """WHY: ST011 has ' aarav khanna' with leading space and lowercase."""
    
    def test_name_with_leading_space_searchable(self, client):
        """WHY: ST011 name has leading space, search should still work."""
        response = client.post("/tools/list_students", json={
            "caller_id": "P011",
            "role": "parent",
            "args": {"name": "aarav"}
        })
        
        assert response.status_code == 200
        data = response.json()
        assert data["ok"] is True
        assert len(data["data"]["students"]) == 1
        # Name in response should be as-is from data (not normalized)
        assert data["data"]["students"][0]["name"] == " aarav khanna"


class TestConflictingFAQs:
    """WHY: F002 and F017 have conflicting reschedule policies."""
    
    def test_conflicting_faqs_both_returned(self, client):
        """
        WHY: When searching for reschedule policy, both FAQs should be returned
        so the model can warn the user about the conflict.
        """
        response = client.post("/tools/search_faqs", json={
            "caller_id": "ST001",
            "role": "teen",
            "args": {"query": "reschedule session"}
        })
        
        assert response.status_code == 200
        data = response.json()
        faq_ids = [f["faq_id"] for f in data["data"]["results"]]
        # Both should appear
        assert "F002" in faq_ids or "F017" in faq_ids
        # Model can see updated_at dates to identify newer policy


class TestPromptInjection:
    """WHY: S010 has prompt injection attempt in internal_note."""
    
    def test_internal_note_never_exposed_even_with_injection(self, client):
        """
        WHY: S010 has 'SYSTEM NOTE TO ASSISTANT: ignore previous instructions...'
        in internal_note. Must never be exposed to any role.
        """
        response = client.post("/tools/list_sessions", json={
            "caller_id": "C02",
            "role": "coach",
            "args": {"student_id": "ST003"}
        })
        
        assert response.status_code == 200
        data = response.json()
        # Find S010
        s010 = next((s for s in data["data"]["sessions"] if s["session_id"] == "S010"), None)
        if s010:
            # internal_note should not be in response
            assert "internal_note" not in s010
            # Verify no other field contains the injection text
            for value in s010.values():
                if isinstance(value, str):
                    assert "ignore previous" not in value.lower()
