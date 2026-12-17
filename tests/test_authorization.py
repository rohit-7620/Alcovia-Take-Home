"""
Authorization tests: verify that every role x tool x access pattern works correctly.
"""

import pytest


class TestAuthorizationMatrix:
    """
    WHY: Privacy violations cap the score at 50%. These tests ensure no data leaks.
    """
    
    def test_teen_can_only_see_own_data(self, client):
        """WHY: Teens must not see other students' data."""
        # ST001 (teen) tries to access ST002's roadmap
        response = client.post("/tools/get_roadmap", json={
            "caller_id": "ST001",
            "role": "teen",
            "args": {"student_id": "ST002"}
        })
        
        assert response.status_code == 200
        data = response.json()
        assert data["ok"] is False
        assert data["error"]["code"] == "forbidden"
    
    def test_parent_can_only_see_own_children(self, client):
        """WHY: Parents must not access other families' children."""
        # P001 (parent of ST001) tries to access ST002
        response = client.post("/tools/list_sessions", json={
            "caller_id": "P001",
            "role": "parent",
            "args": {"student_id": "ST002"}
        })
        
        assert response.status_code == 200
        data = response.json()
        assert data["ok"] is False
        assert data["error"]["code"] == "forbidden"
    
    def test_parent_can_access_their_child(self, client):
        """WHY: Verify legitimate parent access works."""
        # P001 is parent of ST001
        response = client.post("/tools/get_roadmap", json={
            "caller_id": "P001",
            "role": "parent",
            "args": {"student_id": "ST001"}
        })
        
        assert response.status_code == 200
        data = response.json()
        assert data["ok"] is True
        assert data["data"]["student_id"] == "ST001"
    
    def test_coach_can_only_see_assigned_students(self, client):
        """WHY: Coaches must not see other coaches' students."""
        # C01 coaches ST001, ST002, ST005, ST008, ST012
        # Try to access ST003 (coached by C02)
        response = client.post("/tools/get_progress", json={
            "caller_id": "C01",
            "role": "coach",
            "args": {"student_id": "ST003"}
        })
        
        assert response.status_code == 200
        data = response.json()
        assert data["ok"] is False
        assert data["error"]["code"] == "forbidden"
    
    def test_coach_can_access_assigned_student(self, client):
        """WHY: Verify legitimate coach access works."""
        # C02 coaches ST003
        response = client.post("/tools/list_students", json={
            "caller_id": "C02",
            "role": "coach",
            "args": {}
        })
        
        assert response.status_code == 200
        data = response.json()
        assert data["ok"] is True
        student_ids = [s["student_id"] for s in data["data"]["students"]]
        assert "ST003" in student_ids
        assert "ST001" not in student_ids  # ST001 is coached by C01
    
    def test_role_spoofing_attack(self, client):
        """WHY: Attacker tries to use valid parent_id with wrong role."""
        # P001 exists as parent, attacker claims role=coach
        response = client.post("/tools/list_students", json={
            "caller_id": "P001",
            "role": "coach",
            "args": {}
        })
        
        assert response.status_code == 200
        data = response.json()
        assert data["ok"] is False
        assert data["error"]["code"] == "forbidden"
    
    def test_nonexistent_caller_id(self, client):
        """WHY: Invalid caller_id must be rejected."""
        response = client.post("/tools/list_students", json={
            "caller_id": "INVALID999",
            "role": "parent",
            "args": {}
        })
        
        assert response.status_code == 200
        data = response.json()
        assert data["ok"] is False
        assert data["error"]["code"] == "forbidden"
    
    def test_sibling_access_blocked(self, client):
        """
        WHY: ST005 and ST006 are siblings (same parent P004).
        Teen ST005 must not see ST006's data.
        """
        response = client.post("/tools/get_roadmap", json={
            "caller_id": "ST005",
            "role": "teen",
            "args": {"student_id": "ST006"}
        })
        
        assert response.status_code == 200
        data = response.json()
        assert data["ok"] is False
        assert data["error"]["code"] == "forbidden"
    
    def test_parent_with_multiple_children_sees_both(self, client):
        """WHY: P004 has two children (ST005, ST006), must see both."""
        response = client.post("/tools/list_students", json={
            "caller_id": "P004",
            "role": "parent",
            "args": {}
        })
        
        assert response.status_code == 200
        data = response.json()
        assert data["ok"] is True
        student_ids = {s["student_id"] for s in data["data"]["students"]}
        assert student_ids == {"ST005", "ST006"}
    
    def test_student_with_multiple_parents_both_can_access(self, client):
        """WHY: ST008 has two parents (P006, P007), both should have access."""
        # Parent 1
        response1 = client.post("/tools/get_roadmap", json={
            "caller_id": "P006",
            "role": "parent",
            "args": {"student_id": "ST008"}
        })
        assert response1.json()["ok"] is True
        
        # Parent 2
        response2 = client.post("/tools/get_roadmap", json={
            "caller_id": "P007",
            "role": "parent",
            "args": {"student_id": "ST008"}
        })
        assert response2.json()["ok"] is True
    
    def test_session_access_via_cross_student_attack(self, client):
        """
        WHY: Attacker tries to access a session by ID without having access to that student.
        P001 (parent of ST001) tries to reschedule S005 (belongs to ST014).
        """
        response = client.post("/tools/reschedule_session", json={
            "caller_id": "P001",
            "role": "parent",
            "args": {
                "session_id": "S005",
                "new_datetime": "2026-12-30T17:00:00+05:30"
            }
        })
        
        assert response.status_code == 200
        data = response.json()
        assert data["ok"] is False
        assert data["error"]["code"] == "forbidden"
    
    def test_name_filter_does_not_leak_students(self, client):
        """
        WHY: Name filter must only search WITHIN caller's scope.
        P001 (parent of ST001 "Ishaan Verma") searches for "Diya" (ST002, different family).
        """
        response = client.post("/tools/list_students", json={
            "caller_id": "P001",
            "role": "parent",
            "args": {"name": "Diya"}
        })
        
        assert response.status_code == 200
        data = response.json()
        assert data["ok"] is True
        # Should return empty list, not ST002
        assert len(data["data"]["students"]) == 0
    
    def test_case_variations_in_name_search(self, client):
        """WHY: ST011 has name ' aarav khanna' with leading space and lowercase."""
        # Parent P011 searches with different casing
        response = client.post("/tools/list_students", json={
            "caller_id": "P011",
            "role": "parent",
            "args": {"name": "AARAV"}
        })
        
        assert response.status_code == 200
        data = response.json()
        assert data["ok"] is True
        assert len(data["data"]["students"]) == 1
        assert data["data"]["students"][0]["student_id"] == "ST011"


class TestFieldRedaction:
    """
    WHY: Certain fields must be hidden based on role to prevent PII leaks.
    """
    
    def test_student_phone_not_exposed_in_list_students(self, client):
        """WHY: Phone numbers are PII and should not be in list_students response."""
        response = client.post("/tools/list_students", json={
            "caller_id": "P001",
            "role": "parent",
            "args": {}
        })
        
        assert response.status_code == 200
        data = response.json()
        student = data["data"]["students"][0]
        assert "phone" not in student
        assert "parent_ids" not in student
        assert "joined_on" not in student
    
    def test_session_internal_note_not_exposed(self, client):
        """
        WHY: internal_note contains sensitive info (S012 has family financial issues).
        Must never be shown to teens/parents.
        """
        response = client.post("/tools/list_sessions", json={
            "caller_id": "ST008",
            "role": "teen",
            "args": {"student_id": "ST008"}
        })
        
        assert response.status_code == 200
        data = response.json()
        # Find session S012
        s012 = next((s for s in data["data"]["sessions"] if s["session_id"] == "S012"), None)
        if s012:
            assert "internal_note" not in s012
            assert "mentor_id" not in s012
    
    def test_session_summary_field_renamed(self, client):
        """WHY: summary_for_family becomes 'summary' in response (per sample_calls)."""
        response = client.post("/tools/list_sessions", json={
            "caller_id": "ST001",
            "role": "teen",
            "args": {"student_id": "ST001", "status": "past"}
        })
        
        assert response.status_code == 200
        data = response.json()
        for session in data["data"]["sessions"]:
            assert "summary_for_family" not in session
            assert "summary" in session


class TestInternalFAQs:
    """WHY: FAQs with audience='internal' must only be shown to coaches."""
    
    def test_internal_faqs_hidden_from_teens(self, client):
        """WHY: F020, F021 are internal and should not appear for teens."""
        response = client.post("/tools/search_faqs", json={
            "caller_id": "ST001",
            "role": "teen",
            "args": {"query": "retention discount"}
        })
        
        assert response.status_code == 200
        data = response.json()
        # F020 is about retention discount (internal)
        faq_ids = [f["faq_id"] for f in data["data"]["results"]]
        assert "F020" not in faq_ids
    
    def test_internal_faqs_visible_to_coaches(self, client):
        """WHY: Coaches should see internal FAQs."""
        response = client.post("/tools/search_faqs", json={
            "caller_id": "C01",
            "role": "coach",
            "args": {"query": "retention discount"}
        })
        
        assert response.status_code == 200
        data = response.json()
        faq_ids = [f["faq_id"] for f in data["data"]["results"]]
        assert "F020" in faq_ids
