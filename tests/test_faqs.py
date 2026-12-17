"""
Tests for search_faqs tool.
"""

import pytest


class TestFAQSearch:
    """WHY: FAQ search must be accurate and not guess."""
    
    def test_faq_search_returns_relevant_results(self, client):
        """WHY: Verify basic search works."""
        response = client.post("/tools/search_faqs", json={
            "caller_id": "ST004",
            "role": "teen",
            "args": {"query": "how long is a mentor session"}
        })
        
        assert response.status_code == 200
        data = response.json()
        assert data["ok"] is True
        assert len(data["data"]["results"]) > 0
        # F004 should be top result
        assert data["data"]["results"][0]["faq_id"] == "F004"
    
    def test_faq_search_empty_on_no_match(self, client):
        """WHY: No nearest-guess - return empty if no good match."""
        response = client.post("/tools/search_faqs", json={
            "caller_id": "ST001",
            "role": "teen",
            "args": {"query": "xyzabc nonsense query that matches nothing"}
        })
        
        assert response.status_code == 200
        data = response.json()
        assert data["ok"] is True
        assert len(data["data"]["results"]) == 0
    
    def test_faq_search_requires_non_empty_query(self, client):
        """WHY: Empty query is invalid."""
        response = client.post("/tools/search_faqs", json={
            "caller_id": "ST001",
            "role": "teen",
            "args": {"query": "   "}
        })
        
        assert response.status_code == 200
        data = response.json()
        assert data["ok"] is False
        assert data["error"]["code"] == "invalid_request"
    
    def test_faq_search_enforces_max_length(self, client):
        """WHY: Query length limit prevents abuse."""
        response = client.post("/tools/search_faqs", json={
            "caller_id": "ST001",
            "role": "teen",
            "args": {"query": "x" * 201}
        })
        
        assert response.status_code == 200
        data = response.json()
        assert data["ok"] is False
        assert data["error"]["code"] == "invalid_request"
    
    def test_faq_search_case_insensitive(self, client):
        """WHY: Search should work regardless of casing."""
        response = client.post("/tools/search_faqs", json={
            "caller_id": "ST001",
            "role": "teen",
            "args": {"query": "HOW LONG MENTOR SESSION"}
        })
        
        assert response.status_code == 200
        data = response.json()
        assert data["ok"] is True
        assert len(data["data"]["results"]) > 0
    
    def test_faq_includes_updated_at(self, client):
        """WHY: Model needs updated_at to judge staleness and conflicts."""
        response = client.post("/tools/search_faqs", json={
            "caller_id": "ST001",
            "role": "teen",
            "args": {"query": "reschedule"}
        })
        
        assert response.status_code == 200
        data = response.json()
        for faq in data["data"]["results"]:
            assert "updated_at" in faq
            assert "faq_id" in faq
            assert "question" in faq
            assert "answer" in faq
