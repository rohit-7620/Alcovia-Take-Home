"""
Contract tests: verify that every sample call returns exactly the expected response.
"""

import pytest
import json
from pathlib import Path


def load_sample_calls():
    """Load sample_calls.json"""
    with open('data/sample_calls.json', 'r', encoding='utf-8') as f:
        return json.load(f)


SAMPLE_CALLS = load_sample_calls()


@pytest.mark.parametrize("sample", SAMPLE_CALLS, ids=[s['tool'] for s in SAMPLE_CALLS])
def test_sample_call_contract(client, sample):
    """
    WHY: The grader expects responses to exactly match sample_calls.json.
    This verifies we match the contract for all 8 tools.
    """
    tool = sample['tool']
    request_data = sample['request']
    expected_response = sample['response']
    
    # Make the request
    response = client.post(f"/tools/{tool}", json=request_data)
    
    assert response.status_code == 200
    actual_response = response.json()
    
    # Compare responses
    assert actual_response == expected_response, f"Response mismatch for {tool}"
