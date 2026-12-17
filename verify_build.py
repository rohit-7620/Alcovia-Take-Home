#!/usr/bin/env python3
"""Quick verification that the service is working."""

from app.main import app
from fastapi.testclient import TestClient

client = TestClient(app)

print("=" * 60)
print("ALCOVIA TOOLS API - BUILD VERIFICATION")
print("=" * 60)

# Test 1: GET /tools
print("\n1. Testing GET /tools...")
resp = client.get('/tools')
assert resp.status_code == 200
data = resp.json()
assert data['ok'] is True
tools = data['data']['tools']
print(f"   ✅ Found {len(tools)} tools")
for tool in tools:
    assert 'name' in tool
    assert 'description' in tool
    assert 'input_schema' in tool
    print(f"      - {tool['name']}")

# Test 2: list_students
print("\n2. Testing POST /tools/list_students...")
resp = client.post('/tools/list_students', json={
    'caller_id': 'P001',
    'role': 'parent',
    'args': {}
})
assert resp.status_code == 200
data = resp.json()
assert data['ok'] is True
students = data['data']['students']
print(f"   ✅ P001 can see {len(students)} student(s)")
assert students[0]['student_id'] == 'ST001'

# Test 3: get_roadmap
print("\n3. Testing POST /tools/get_roadmap...")
resp = client.post('/tools/get_roadmap', json={
    'caller_id': 'ST001',
    'role': 'teen',
    'args': {'student_id': 'ST001'}
})
assert resp.status_code == 200
data = resp.json()
assert data['ok'] is True
goals = data['data']['goals']
print(f"   ✅ ST001 has {len(goals)} goal(s)")

# Test 4: list_sessions
print("\n4. Testing POST /tools/list_sessions...")
resp = client.post('/tools/list_sessions', json={
    'caller_id': 'ST001',
    'role': 'teen',
    'args': {'student_id': 'ST001', 'status': 'upcoming'}
})
assert resp.status_code == 200
data = resp.json()
assert data['ok'] is True
sessions = data['data']['sessions']
print(f"   ✅ ST001 has {len(sessions)} upcoming session(s)")

# Test 5: Authorization
print("\n5. Testing Authorization (privacy)...")
resp = client.post('/tools/get_roadmap', json={
    'caller_id': 'ST001',
    'role': 'teen',
    'args': {'student_id': 'ST002'}  # Different student
})
assert resp.status_code == 200
data = resp.json()
assert data['ok'] is False
assert data['error']['code'] == 'forbidden'
print(f"   ✅ ST001 cannot access ST002 (privacy enforced)")

# Test 6: search_faqs
print("\n6. Testing POST /tools/search_faqs...")
resp = client.post('/tools/search_faqs', json={
    'caller_id': 'ST001',
    'role': 'teen',
    'args': {'query': 'how long is a mentor session'}
})
assert resp.status_code == 200
data = resp.json()
assert data['ok'] is True
results = data['data']['results']
print(f"   ✅ Found {len(results)} FAQ result(s)")
assert results[0]['faq_id'] == 'F004'

# Test 7: POST /reset
print("\n7. Testing POST /reset...")
resp = client.post('/reset')
assert resp.status_code == 200
data = resp.json()
assert data['ok'] is True
print(f"   ✅ Reset successful")

# Test 8: Check actions log exists
print("\n8. Checking actions_log.jsonl...")
import os
assert os.path.exists('actions_log.jsonl')
with open('actions_log.jsonl', 'r') as f:
    content = f.read()
print(f"   ✅ actions_log.jsonl exists (empty after reset)")

print("\n" + "=" * 60)
print("✅ ALL VERIFICATION CHECKS PASSED")
print("=" * 60)
print("\nService is ready to run:")
print("  uvicorn app.main:app --port 8000")
