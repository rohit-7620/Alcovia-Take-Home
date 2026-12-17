"""
Tests for request validation and error handling.
"""

import pytest


class TestRequestValidation:
    """WHY: All invalid requests must be caught with proper error codes."""
    
    def test_malformed_json_returns_error(self, client):
        """WHY: Malformed JSON should return invalid_request."""
        response = client.post(
            "/tools/list_students",
            data="not json at all",
            headers={"Content-Type": "application/json"}
        )
        
        assert response.status_code == 200
        data = response.json()
        assert data["ok"] is False
        assert data["error"]["code"] == "invalid_request"
    
    def test_missing_caller_id(self, client):
        """WHY: caller_id is required."""
        response = client.post("/tools/list_students", json={
            "role": "parent",
            "args": {}
        })
        
        assert response.status_code == 200
        data = response.json()
        assert data["ok"] is False
        assert data["error"]["code"] == "invalid_request"
    
    def test_missing_role(self, client):
        """WHY: role is required."""
        response = client.post("/tools/list_students", json={
            "caller_id": "P001",
            "args": {}
        })
        
        assert response.status_code == 200
        data = response.json()
        assert data["ok"] is False
        assert data["error"]["code"] == "invalid_request"
    
    def test_missing_args(self, client):
        """WHY: args is required."""
        response = client.post("/tools/list_students", json={
            "caller_id": "P001",
            "role": "parent"
        })
        
        assert response.status_code == 200
        data = response.json()
        assert data["ok"] is False
        assert data["error"]["code"] == "invalid_request"
    
    def test_unknown_tool(self, client):
        """WHY: Unknown tool names should return error."""
        response = client.post("/tools/nonexistent_tool", json={
            "caller_id": "P001",
            "role": "parent",
            "args": {}
        })
        
        assert response.status_code == 200
        data = response.json()
        assert data["ok"] is False
        assert data["error"]["code"] == "invalid_request"
    
    def test_extra_args_in_request_body(self, client):
        """WHY: Verify strict validation - extra fields should not break."""
        response = client.post("/tools/list_students", json={
            "caller_id": "P001",
            "role": "parent",
            "args": {},
            "extra_field": "should be ignored"
        })
        
        # Extra fields in body are ok (we only check required fields)
        assert response.status_code == 200
        data = response.json()
        assert data["ok"] is True
    
    def test_missing_required_arg(self, client):
        """WHY: Missing required args should fail."""
        response = client.post("/tools/get_roadmap", json={
            "caller_id": "P001",
            "role": "parent",
            "args": {}  # Missing student_id
        })
        
        assert response.status_code == 200
        data = response.json()
        assert data["ok"] is False
        assert data["error"]["code"] == "invalid_request"
    
    def test_wrong_type_for_arg(self, client):
        """WHY: Type validation should catch wrong types."""
        response = client.post("/tools/get_roadmap", json={
            "caller_id": "P001",
            "role": "parent",
            "args": {"student_id": 123}  # Should be string
        })
        
        assert response.status_code == 200
        data = response.json()
        assert data["ok"] is False
        assert data["error"]["code"] == "invalid_request"


class TestEnvelopeFormat:
    """WHY: All responses must use the standard envelope format."""
    
    def test_success_response_has_ok_true(self, client):
        """WHY: Success envelope format."""
        response = client.post("/tools/list_students", json={
            "caller_id": "P001",
            "role": "parent",
            "args": {}
        })
        
        data = response.json()
        assert "ok" in data
        assert data["ok"] is True
        assert "data" in data
        assert "error" not in data
    
    def test_error_response_has_ok_false(self, client):
        """WHY: Error envelope format."""
        response = client.post("/tools/get_roadmap", json={
            "caller_id": "P001",
            "role": "parent",
            "args": {"student_id": "ST999"}  # Doesn't exist
        })
        
        data = response.json()
        assert "ok" in data
        assert data["ok"] is False
        assert "error" in data
        assert "code" in data["error"]
        assert "message" in data["error"]
        assert "data" not in data


class TestNoSystemClock:
    """WHY: Business logic must never use system clock."""
    
    def test_code_does_not_import_datetime_now(self):
        """
        WHY: Verify that no module uses datetime.now() or time.time().
        This test greps the source code.
        """
        import os
        from pathlib import Path
        
        # Check all Python files in app/
        violations = []
        app_dir = Path('app')
        
        for py_file in app_dir.rglob('*.py'):
            # Skip clock.py - it's allowed to use now()
            if 'clock.py' in str(py_file):
                continue
            
            with open(py_file, 'r', encoding='utf-8') as f:
                content = f.read()
                
                # Remove docstrings
                in_docstring = False
                lines_cleaned = []
                for line in content.split('\n'):
                    if '"""' in line or "'''" in line:
                        in_docstring = not in_docstring
                        continue
                    if not in_docstring:
                        lines_cleaned.append(line)
                
                for i, line in enumerate(lines_cleaned, 1):
                    # Skip comments
                    if line.strip().startswith('#'):
                        continue
                    
                    # Check for datetime.now() or time.time()
                    if 'datetime.now()' in line:
                        violations.append(f"{py_file}:{i}")
                    if 'time.time()' in line:
                        violations.append(f"{py_file}:{i}")
        
        assert len(violations) == 0, f"Found system clock usage at: {violations}"


class TestGetToolsEndpoint:
    """WHY: GET /tools must return valid schemas."""
    
    def test_get_tools_returns_all_tools(self, client):
        """WHY: Model needs to discover all available tools."""
        response = client.get("/tools")
        
        assert response.status_code == 200
        data = response.json()
        assert data["ok"] is True
        tools = data["data"]["tools"]
        
        tool_names = {t["name"] for t in tools}
        expected = {
            "list_students", "get_roadmap", "list_sessions", "get_progress",
            "search_faqs", "reschedule_session", "escalate_to_coach", "log_feedback"
        }
        assert tool_names == expected
    
    def test_get_tools_includes_schemas(self, client):
        """WHY: Each tool must have name, description, and input_schema."""
        response = client.get("/tools")
        tools = response.json()["data"]["tools"]
        
        for tool in tools:
            assert "name" in tool
            assert "description" in tool
            assert "input_schema" in tool
            assert isinstance(tool["description"], str)
            assert len(tool["description"]) > 50  # Meaningful description
            assert "type" in tool["input_schema"]
            assert tool["input_schema"]["type"] == "object"
            assert "properties" in tool["input_schema"]


class TestResetEndpoint:
    """WHY: Reset must fully restore data and clear log."""
    
    def test_reset_restores_data(self, client):
        """WHY: Mutations should be undone."""
        # Modify data
        client.post("/tools/reschedule_session", json={
            "caller_id": "P014",
            "role": "parent",
            "args": {
                "session_id": "S005",
                "new_datetime": "2026-12-30T10:00:00+05:30"
            }
        })
        
        # Reset
        response = client.post("/reset")
        assert response.status_code == 200
        assert response.json()["ok"] is True
        
        # Verify data restored
        response2 = client.post("/tools/list_sessions", json={
            "caller_id": "P014",
            "role": "parent",
            "args": {"student_id": "ST014"}
        })
        
        s005 = next((s for s in response2.json()["data"]["sessions"]
                    if s["session_id"] == "S005"), None)
        # Should be back to original time
        assert s005["start"] == "2026-12-29T16:30:00+05:30"
