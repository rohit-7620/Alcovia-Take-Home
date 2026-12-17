# Alcovia Tools API

An HTTP tool layer for an AI assistant in a teen mentoring program. Built for safety, privacy, and correctness.

## How to Run

**Start the service:**
```bash
pip install -r requirements.txt && uvicorn app.main:app --port 8000
```

The service will start on `http://localhost:8000`.

**Run tests:**
```bash
pytest -v
```

## What I Found in the Data

### Critical Data Issues

1. **Duplicate Session ID**: S057 appears twice in sessions.json (both entries for ST012, same timestamp)

2. **Date Format Inconsistencies**:
   - Progress logs L006, L023, L042 use DD/MM/YYYY format instead of ISO-8601
   - Most dates are ISO-8601 format (YYYY-MM-DD)

3. **Timezone Format Mixing**:
   - Most sessions use +05:30 (IST)
   - Some sessions (S007, S008) use Z (UTC)

4. **Case Sensitivity Issues**:
   - Progress log L010 uses lowercase 'st003' instead of 'ST003'
   - System normalizes to uppercase for lookups

5. **Name Formatting**:
   - ST011 has leading space and lowercase name: ' aarav khanna'
   - Name search handles this via normalization

6. **Status-Time Mismatch**:
   - S006 marked 'scheduled' but datetime is 2026-12-15 (past relative to meta.now 2026-12-21)
   - System classifies by actual time, not stored status

7. **Conflicting FAQs**:
   - F002 (updated 2025-08-10): 24 hours notice, 2 reschedules/month
   - F017 (updated 2026-09-01): 12 hours notice, 3 reschedules/month
   - F003 vs F018: Conflicting refund policies
   - Both returned with dates so model can warn user

8. **Stale FAQs**: 14 FAQs are older than 6 months (F001-F015 range from 276-568 days old)

9. **Missing Roadmap**: ST015 has no roadmap entry

10. **Security Concerns**:
    - S010 contains prompt injection attempt in internal_note
    - S012 contains sensitive family financial info in internal_note
    - Both internal_note fields are never exposed to any role

## Decisions and Assumptions

### Authorization & Privacy

**Link Resolution** (parent-child, coach-student):
- Require BOTH sides to agree (symmetric check)
- Parent record must list student AND student must list parent
- Same for coach-student relationships
- If disagreement exists, access is denied (safer interpretation)

**Error Code Policy**:
- `forbidden`: Caller not authorized OR resource doesn't exist out of scope (don't leak existence)
- `not_found`: Resource doesn't exist WITHIN caller's scope (safe to reveal)
- `invalid_request`: Bad arguments, wrong types, validation failures
- `needs_clarification`: Request is ambiguous (e.g., missing timezone)

**Teen Authentication**:
- Teens use their student_id as caller_id when role='teen'
- Based on sample_calls.json (ST001 calls with caller_id=ST001)

**Field Redaction**:
- Hide from list_students: parent_ids, joined_on, phone
- Hide from sessions: internal_note, mentor_id
- Rename: summary_for_family → summary
- Rationale: internal_note has sensitive info (S012 family issues); phone is PII

### Date/Time Handling

**Timezone Assumption**:
- Program timezone is Asia/Kolkata (IST, +05:30) per meta.json
- Reschedule requires explicit timezone in datetime to avoid ambiguity
- Missing timezone triggers needs_clarification error

**Session Status Classification**:
- Status determined by comparing start time to meta.json 'now', NOT stored status field
- Handles S006 (marked 'scheduled' but in past) correctly
- Upcoming = start > now; Past = start < now

**Date Range Queries**:
- from/to dates are inclusive
- Comparison is date-only (time component ignored)
- Mixed formats (ISO, DD/MM/YYYY) parsed transparently

### FAQ Search

**Matching Strategy**:
- Token-based: query terms must appear in question or answer
- Case-insensitive, stopwords removed
- Minimum 30% overlap threshold required
- Returns top 5 results sorted by relevance

**No Nearest-Guess Rule**:
- If no FAQ meets threshold, return empty list (not an error)
- Never return "closest match" with low confidence
- Model sees updated_at dates to judge staleness and conflicts

**Staleness**:
- 180 days (6 months) used as staleness threshold
- Not flagged in response, but model can see updated_at field

**Internal FAQs**:
- audience='internal' FAQs (F020, F021) only shown to coaches

### Reschedule Rules

**Who Can Reschedule**:
- Parents and coaches: YES
- Teens: NO (safer interpretation - they should ask parent/coach)

**Validation Order** (all must pass):
1. Caller has access to session's student
2. Session not already past/completed/cancelled
3. new_datetime valid ISO 8601 with timezone
4. new_datetime in future relative to meta.now
5. new_datetime ≠ current time (no-op rejected)
6. No conflict with same student's other sessions
7. No conflict with same mentor's other sessions

**Atomicity**:
- All validations checked before any mutation
- Failed request changes nothing and logs nothing

**Idempotency**:
- Rescheduling to same time rejected as invalid_request (no-op)

**Conflict Detection**:
- Checks overlap: session1.start < session2.end AND session2.start < session1.end
- Both same-student and same-mentor conflicts detected

### Action Logging

**What Gets Logged**:
- Only successful actions: reschedule_session, escalate_to_coach, log_feedback
- Failed/refused calls are NOT logged
- Format: {timestamp, tool, caller_id, role, args, result}

**Log Location**:
- Default: actions_log.jsonl in repo root
- Configurable via ACTIONS_LOG_PATH env var
- Append-only, one JSON object per line
- Reset truncates file

### Escalate to Coach

**Task Assignment**:
- Task assigned to student's assigned coach (from student record)
- Fails if student has no coach
- Never uses coach_id from args (untrusted)

**Validation**:
- reason: required, non-empty string
- summary: 10-500 characters, treated as untrusted data

### Cancelled Sessions

**Handling**:
- Excluded from both 'upcoming' and 'past' filtered lists
- Appear only when status filter is omitted (all sessions)
- Cannot be rescheduled (invalid_request)

## Known Limitations

1. **Duplicate Session ID**: S057 appears twice. System uses last occurrence. Should be fixed in source data.

2. **No Student Self-Service Reschedule**: Teens cannot reschedule their own sessions. This is a conservative choice; product may want to allow this in the future.

3. **FAQ Conflict Detection**: System returns conflicting FAQs but doesn't explicitly flag them. Model must compare dates and content.

4. **No Mentor Availability Check**: Reschedule validates against existing sessions but doesn't check mentor's working hours or availability preferences.

5. **No Notification System**: Actions (reschedule, escalate, feedback) are logged but not sent anywhere. Real system would trigger notifications.

6. **In-Memory Data**: Data resets on restart. Production would use a database.

7. **No Rate Limiting**: Action tools don't enforce rate limits (e.g., "max 2 reschedules per month"). Policy is documented in FAQs but not enforced by tools.

8. **Case Sensitivity Workaround**: Progress log lookup normalizes student IDs to uppercase to handle 'st003' issue. Better solution would fix source data.

9. **Business Hours**: Reschedule doesn't enforce session timing restrictions (e.g., "only between 10 AM - 8 PM"). No such rules evident in data, but real program would have them.

10. **No Duplicate Detection**: escalate_to_coach doesn't detect rapid-fire identical requests. Could be abused.

---

**Assignment Context**: This is a take-home project for an SDE intern role at Alcovia. All data is synthetic. The service prioritizes safety (privacy, no wrong answers, real-action caution) over features.
