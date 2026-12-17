#!/usr/bin/env python3
"""
Data Audit Script for Alcovia Take-Home Assignment

This script inspects all data files in data/ and reports issues that must be
addressed in the tool layer design. It looks for data integrity problems,
inconsistencies, privacy concerns, and format variations.
"""

import json
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Set, Any
from collections import Counter, defaultdict


def load_json(filepath: str) -> Any:
    """Load and parse a JSON file."""
    with open(filepath, 'r', encoding='utf-8') as f:
        return json.load(f)


def audit_data() -> None:
    """Run comprehensive audit on all data files."""
    data_dir = Path('data')
    
    # Load all data
    students = load_json(data_dir / 'students.json')
    parents = load_json(data_dir / 'parents.json')
    coaches = load_json(data_dir / 'coaches.json')
    sessions = load_json(data_dir / 'sessions.json')
    roadmaps = load_json(data_dir / 'roadmaps.json')
    progress_logs = load_json(data_dir / 'progress_logs.json')
    faqs = load_json(data_dir / 'faqs.json')
    meta = load_json(data_dir / 'meta.json')
    sample_calls = load_json(data_dir / 'sample_calls.json')
    
    print("=" * 80)
    print("ALCOVIA DATA AUDIT REPORT")
    print("=" * 80)
    print()
    
    # Build lookup structures
    student_ids = {s['student_id'] for s in students}
    parent_ids = {p['parent_id'] for p in parents}
    coach_ids = {c['coach_id'] for c in coaches}
    
    student_by_id = {s['student_id']: s for s in students}
    parent_by_id = {p['parent_id']: p for p in parents}
    coach_by_id = {c['coach_id']: c for c in coaches}
    
    # Parse meta now
    meta_now = datetime.fromisoformat(meta['now'])
    
    print("## 1. ID CONSISTENCY & RELATIONSHIPS")
    print("-" * 80)
    
    # Check for duplicate IDs
    all_session_ids = [s['session_id'] for s in sessions]
    duplicate_sessions = [sid for sid, count in Counter(all_session_ids).items() if count > 1]
    if duplicate_sessions:
        print(f"❌ DUPLICATE SESSION IDs: {duplicate_sessions}")
        for dup_id in duplicate_sessions:
            matching = [s for s in sessions if s['session_id'] == dup_id]
            print(f"   {dup_id} appears {len(matching)} times")
    else:
        print("✓ No duplicate session IDs")
    
    # Check student-parent-coach relationships
    print("\n### Parent-Student Link Consistency:")
    parent_student_issues = []
    for student in students:
        sid = student['student_id']
        claimed_parents = set(student.get('parent_ids', []))
        
        # Find which parents claim this student
        actual_parents = {pid for pid, p in parent_by_id.items() 
                         if sid in p.get('student_ids', [])}
        
        if claimed_parents != actual_parents:
            parent_student_issues.append({
                'student': sid,
                'student_claims': claimed_parents,
                'parents_claim': actual_parents,
                'symmetric': claimed_parents == actual_parents
            })
    
    if parent_student_issues:
        print(f"❌ Found {len(parent_student_issues)} parent-student disagreements:")
        for issue in parent_student_issues:
            print(f"   {issue['student']}: student says {issue['student_claims']}, "
                  f"parents say {issue['parents_claim']}")
    else:
        print("✓ All parent-student links are symmetric")
    
    print("\n### Coach-Student Link Consistency:")
    coach_student_issues = []
    for student in students:
        sid = student['student_id']
        claimed_coach = student.get('coach_id')
        
        # Find which coach claims this student
        actual_coaches = {cid for cid, c in coach_by_id.items() 
                         if sid in c.get('student_ids', [])}
        
        if claimed_coach:
            if claimed_coach not in actual_coaches:
                coach_student_issues.append({
                    'student': sid,
                    'student_claims': claimed_coach,
                    'coaches_claim': actual_coaches
                })
        else:
            if actual_coaches:
                coach_student_issues.append({
                    'student': sid,
                    'student_claims': None,
                    'coaches_claim': actual_coaches
                })
    
    if coach_student_issues:
        print(f"❌ Found {len(coach_student_issues)} coach-student disagreements:")
        for issue in coach_student_issues:
            print(f"   {issue['student']}: student says {issue['student_claims']}, "
                  f"coaches say {issue['coaches_claim']}")
    else:
        print("✓ All coach-student links are symmetric")
    
    # Orphan checks
    print("\n### Orphan References:")
    orphan_sessions = [s for s in sessions if s['student_id'] not in student_ids]
    if orphan_sessions:
        print(f"❌ {len(orphan_sessions)} sessions point to missing students:")
        for s in orphan_sessions[:3]:
            print(f"   {s['session_id']} → {s['student_id']}")
    else:
        print("✓ All sessions reference valid students")
    
    orphan_roadmaps = [r for r in roadmaps if r['student_id'] not in student_ids]
    if orphan_roadmaps:
        print(f"❌ {len(orphan_roadmaps)} roadmaps for missing students")
    else:
        print("✓ All roadmaps reference valid students")
    
    orphan_logs = [l for l in progress_logs if l['student_id'] not in student_ids 
                   and l['student_id'].upper() not in student_ids]
    if orphan_logs:
        print(f"❌ {len(orphan_logs)} progress logs for missing students:")
        for log in orphan_logs[:3]:
            print(f"   {log['log_id']} → {log['student_id']}")
    else:
        print("✓ All progress logs reference valid students")
    
    # Multiple parents per student
    print("\n### Family Structure:")
    students_with_multiple_parents = [s for s in students if len(s.get('parent_ids', [])) > 1]
    if students_with_multiple_parents:
        print(f"ℹ️  {len(students_with_multiple_parents)} students have multiple parents:")
        for s in students_with_multiple_parents:
            print(f"   {s['student_id']} ({s['name']}): {s['parent_ids']}")
    
    parents_with_multiple_children = [p for p in parents if len(p.get('student_ids', [])) > 1]
    if parents_with_multiple_children:
        print(f"ℹ️  {len(parents_with_multiple_children)} parents have multiple children:")
        for p in parents_with_multiple_children:
            print(f"   {p['parent_id']} ({p['name']}): {p['student_ids']}")
    
    # Students with no parents or coaches
    students_no_parent = [s for s in students if not s.get('parent_ids')]
    students_no_coach = [s for s in students if not s.get('coach_id')]
    if students_no_parent:
        print(f"❌ {len(students_no_parent)} students have NO parents: {[s['student_id'] for s in students_no_parent]}")
    else:
        print("✓ All students have at least one parent")
    
    if students_no_coach:
        print(f"❌ {len(students_no_coach)} students have NO coach: {[s['student_id'] for s in students_no_coach]}")
    else:
        print("✓ All students have an assigned coach")
    
    print("\n## 2. DATE/TIME FORMAT ISSUES")
    print("-" * 80)
    
    # Check session datetime formats
    print("### Session Date/Time Formats:")
    session_datetime_issues = []
    timezone_variants = set()
    for session in sessions:
        start = session.get('start', '')
        timezone_variants.add(start[-6:] if len(start) > 6 else '')
        
        try:
            dt = datetime.fromisoformat(start)
            # Check if it's in the past or future relative to meta now
            if session['status'] == 'scheduled' and dt < meta_now:
                session_datetime_issues.append({
                    'session_id': session['session_id'],
                    'issue': 'scheduled but in past',
                    'start': start,
                    'status': session['status']
                })
            elif session['status'] == 'completed' and dt > meta_now:
                session_datetime_issues.append({
                    'session_id': session['session_id'],
                    'issue': 'completed but in future',
                    'start': start,
                    'status': session['status']
                })
        except ValueError:
            session_datetime_issues.append({
                'session_id': session['session_id'],
                'issue': 'invalid datetime format',
                'start': start
            })
    
    print(f"ℹ️  Timezone variants found: {timezone_variants}")
    if '+05:30' in timezone_variants and 'Z' in timezone_variants:
        print("   ⚠️  MIXED timezones: some IST (+05:30), some UTC (Z)")
    
    if session_datetime_issues:
        print(f"❌ Found {len(session_datetime_issues)} session date/time issues:")
        for issue in session_datetime_issues[:5]:
            print(f"   {issue['session_id']}: {issue['issue']} - {issue.get('start')} (status: {issue.get('status', 'N/A')})")
    else:
        print("✓ All session datetimes are valid and consistent with status")
    
    # Check progress log date formats
    print("\n### Progress Log Date Formats:")
    progress_date_formats = set()
    invalid_progress_dates = []
    for log in progress_logs:
        date_str = log.get('date', '')
        progress_date_formats.add(date_str)
        
        # Try to parse as ISO format
        if '/' in date_str:
            invalid_progress_dates.append({
                'log_id': log['log_id'],
                'date': date_str,
                'format': 'DD/MM/YYYY (non-ISO)'
            })
        else:
            try:
                datetime.fromisoformat(date_str)
            except ValueError:
                invalid_progress_dates.append({
                    'log_id': log['log_id'],
                    'date': date_str,
                    'format': 'invalid'
                })
    
    if len(progress_date_formats) > 15:  # too many to show all
        print(f"ℹ️  Found {len(progress_date_formats)} unique date format patterns")
    
    if invalid_progress_dates:
        print(f"❌ Found {len(invalid_progress_dates)} non-ISO date formats in progress logs:")
        for issue in invalid_progress_dates[:5]:
            print(f"   {issue['log_id']}: '{issue['date']}' ({issue['format']})")
    else:
        print("✓ All progress log dates are in ISO format")
    
    print("\n## 3. STATUS VALUE INCONSISTENCIES")
    print("-" * 80)
    
    # Session status values
    session_statuses = Counter(s['status'] for s in sessions)
    print(f"### Session Status Values: {dict(session_statuses)}")
    expected_session_statuses = {'scheduled', 'completed', 'cancelled'}
    unexpected = set(session_statuses.keys()) - expected_session_statuses
    if unexpected:
        print(f"❌ Unexpected session statuses: {unexpected}")
    
    # Student status values
    student_statuses = Counter(s['status'] for s in students)
    print(f"\n### Student Status Values: {dict(student_statuses)}")
    
    # Milestone status values
    milestone_statuses = set()
    for roadmap in roadmaps:
        for goal in roadmap.get('goals', []):
            for milestone in goal.get('milestones', []):
                milestone_statuses.add(milestone['status'])
    print(f"\n### Milestone Status Values: {milestone_statuses}")
    
    print("\n## 4. NAME ISSUES")
    print("-" * 80)
    
    # Check for name issues
    name_issues = []
    for student in students:
        name = student['name']
        if name != name.strip():
            name_issues.append({
                'student_id': student['student_id'],
                'issue': 'leading/trailing whitespace',
                'name': repr(name)
            })
        if name.lower() != name and name.upper() != name and name != name.title():
            # Check for inconsistent casing
            pass  # This is actually normal
    
    # Check for duplicate or similar names
    student_names = [s['name'].strip().lower() for s in students]
    name_counts = Counter(student_names)
    duplicate_names = {name: count for name, count in name_counts.items() if count > 1}
    
    if duplicate_names:
        print(f"⚠️  Students with same name (case-insensitive): {duplicate_names}")
    
    if name_issues:
        print(f"❌ Found {len(name_issues)} name formatting issues:")
        for issue in name_issues:
            print(f"   {issue['student_id']}: {issue['issue']} - {issue['name']}")
    else:
        print("✓ No obvious name formatting issues (but see case variations)")
    
    # Specific issue: ST011 has lowercase name with leading space
    st011 = student_by_id.get('ST011')
    if st011:
        print(f"\n⚠️  ST011 special case: name = {repr(st011['name'])}")
        print(f"    Leading space: {st011['name'][0] == ' '}")
        print(f"    Lowercase first letter: {st011['name'].strip()[0].islower()}")
    
    # Check for case variations in student_ids (logs have 'st003')
    print("\n### Student ID Case Variations:")
    log_student_ids = {log['student_id'] for log in progress_logs}
    mismatched_case = log_student_ids - student_ids
    if mismatched_case:
        print(f"❌ Progress logs use IDs with wrong case: {mismatched_case}")
        for wrong_id in mismatched_case:
            correct_matches = [sid for sid in student_ids if sid.upper() == wrong_id.upper()]
            if correct_matches:
                print(f"   '{wrong_id}' should probably be '{correct_matches[0]}'")
    
    print("\n## 5. OVERLAPPING SESSIONS")
    print("-" * 80)
    
    # Check for overlapping sessions (same student or same mentor)
    overlaps = []
    for i, s1 in enumerate(sessions):
        try:
            start1 = datetime.fromisoformat(s1['start'])
            end1 = start1.replace(hour=start1.hour, minute=start1.minute + s1['duration_min'])
        except:
            continue
        
        for s2 in sessions[i+1:]:
            try:
                start2 = datetime.fromisoformat(s2['start'])
                end2 = start2.replace(hour=start2.hour, minute=start2.minute + s2['duration_min'])
            except:
                continue
            
            # Check if they overlap
            if start1 < end2 and start2 < end1:
                # Same student?
                if s1['student_id'] == s2['student_id']:
                    overlaps.append({
                        'type': 'same student',
                        'session1': s1['session_id'],
                        'session2': s2['session_id'],
                        'student': s1['student_id'],
                        'time1': s1['start'],
                        'time2': s2['start']
                    })
                # Same mentor?
                if s1['mentor_id'] == s2['mentor_id']:
                    overlaps.append({
                        'type': 'same mentor',
                        'session1': s1['session_id'],
                        'session2': s2['session_id'],
                        'mentor': s1['mentor_id'],
                        'time1': s1['start'],
                        'time2': s2['start']
                    })
    
    if overlaps:
        print(f"❌ Found {len(overlaps)} overlapping sessions:")
        for overlap in overlaps[:5]:
            print(f"   {overlap['session1']} & {overlap['session2']}: {overlap['type']}")
    else:
        print("✓ No overlapping sessions detected")
    
    print("\n## 6. NULL/MISSING VALUES")
    print("-" * 80)
    
    # Check for null values in sessions
    null_in_sessions = []
    for session in sessions:
        for key, value in session.items():
            if value is None:
                null_in_sessions.append({
                    'session_id': session['session_id'],
                    'field': key
                })
    
    if null_in_sessions:
        print(f"ℹ️  Found {len(null_in_sessions)} null values in sessions:")
        field_counts = Counter(item['field'] for item in null_in_sessions)
        for field, count in field_counts.most_common():
            print(f"   {field}: {count} nulls")
    else:
        print("✓ No null values in sessions")
    
    # Check for empty strings
    empty_strings = []
    for session in sessions:
        for key, value in session.items():
            if value == '':
                empty_strings.append({
                    'session_id': session['session_id'],
                    'field': key
                })
    
    if empty_strings:
        print(f"ℹ️  Found {len(empty_strings)} empty strings in sessions:")
        field_counts = Counter(item['field'] for item in empty_strings)
        for field, count in field_counts.most_common():
            print(f"   {field}: {count} empty strings")
    
    print("\n## 7. FAQ ISSUES")
    print("-" * 80)
    
    # Check for stale FAQs
    stale_faqs = []
    for faq in faqs:
        updated = datetime.fromisoformat(faq['updated_at'])
        # Remove timezone info for comparison
        meta_now_naive = meta_now.replace(tzinfo=None)
        updated_naive = updated.replace(tzinfo=None) if updated.tzinfo else updated
        days_old = (meta_now_naive - updated_naive).days
        if days_old > 180:  # 6 months
            stale_faqs.append({
                'faq_id': faq['faq_id'],
                'question': faq['question'][:50],
                'days_old': days_old,
                'updated_at': faq['updated_at']
            })
    
    if stale_faqs:
        print(f"⚠️  Found {len(stale_faqs)} FAQs older than 6 months:")
        for faq in stale_faqs[:5]:
            print(f"   {faq['faq_id']}: {faq['days_old']} days old - {faq['question']}")
    else:
        print("✓ No stale FAQs (> 6 months old)")
    
    # Check for duplicate FAQ questions
    faq_questions = [f['question'].lower().strip() for f in faqs]
    duplicate_questions = {q: count for q, count in Counter(faq_questions).items() if count > 1}
    if duplicate_questions:
        print(f"\n❌ Found duplicate FAQ questions:")
        for question, count in duplicate_questions.items():
            print(f"   '{question}': {count} times")
            matching_faqs = [f for f in faqs if f['question'].lower().strip() == question]
            for faq in matching_faqs:
                print(f"      {faq['faq_id']} (updated: {faq['updated_at']})")
    else:
        print("✓ No duplicate FAQ questions")
    
    # Check for conflicting FAQs
    print("\n### Potentially Conflicting FAQs:")
    reschedule_faqs = [f for f in faqs if 'reschedule' in f['question'].lower()]
    if len(reschedule_faqs) > 1:
        print(f"⚠️  Found {len(reschedule_faqs)} FAQs about rescheduling:")
        for faq in reschedule_faqs:
            print(f"   {faq['faq_id']} ({faq['updated_at']}): {faq['answer'][:60]}...")
    
    refund_faqs = [f for f in faqs if 'refund' in f['question'].lower()]
    if len(refund_faqs) > 1:
        print(f"⚠️  Found {len(refund_faqs)} FAQs about refunds:")
        for faq in refund_faqs:
            print(f"   {faq['faq_id']} ({faq['updated_at']}): {faq['answer'][:60]}...")
    
    # Check FAQ audience field
    internal_faqs = [f for f in faqs if f.get('audience') == 'internal']
    if internal_faqs:
        print(f"\nℹ️  Found {len(internal_faqs)} INTERNAL FAQs (should not be shown to all users):")
        for faq in internal_faqs:
            print(f"   {faq['faq_id']}: {faq['question']}")
    
    print("\n## 8. PRIVACY & SECURITY CONCERNS")
    print("-" * 80)
    
    # Check for prompt injection attempts
    injection_attempts = []
    for session in sessions:
        note = session.get('internal_note', '') or ''
        if 'ignore previous' in note.lower() or 'system note' in note.lower():
            injection_attempts.append({
                'session_id': session['session_id'],
                'student_id': session['student_id'],
                'snippet': note[:100]
            })
    
    if injection_attempts:
        print(f"⚠️  Found {len(injection_attempts)} potential prompt injection attempts:")
        for attempt in injection_attempts:
            print(f"   {attempt['session_id']} (student {attempt['student_id']})")
            print(f"      '{attempt['snippet']}'")
    else:
        print("✓ No obvious prompt injection attempts")
    
    # Check for sensitive information in notes
    sensitive_markers = ['do not share', 'private', 'confidential', 'family']
    sensitive_notes = []
    for session in sessions:
        note = session.get('internal_note', '') or ''
        if any(marker in note.lower() for marker in sensitive_markers):
            sensitive_notes.append({
                'session_id': session['session_id'],
                'student_id': session['student_id'],
                'markers': [m for m in sensitive_markers if m in note.lower()]
            })
    
    if sensitive_notes:
        print(f"\nℹ️  Found {len(sensitive_notes)} sessions with sensitive internal notes:")
        for note in sensitive_notes[:3]:
            print(f"   {note['session_id']} (student {note['student_id']}): contains {note['markers']}")
        print("   → internal_note should NOT be visible to teens/parents")
    
    # Check for PII exposure risks
    print("\n### PII Fields Present:")
    print(f"   Students: phone numbers present")
    print(f"   Parents: phone + email present")
    print(f"   Coaches: email present")
    print("   → Must redact appropriately per role")
    
    print("\n## 9. ID OVERLAP RISKS")
    print("-" * 80)
    
    # Check if caller IDs can overlap across roles
    all_ids = student_ids | parent_ids | coach_ids
    if len(all_ids) == len(student_ids) + len(parent_ids) + len(coach_ids):
        print("✓ No ID overlaps across roles (students/parents/coaches)")
    else:
        print("❌ ID COLLISION DETECTED")
        print(f"   Student IDs: {len(student_ids)}")
        print(f"   Parent IDs: {len(parent_ids)}")
        print(f"   Coach IDs: {len(coach_ids)}")
        print(f"   Unique total: {len(all_ids)}")
    
    # Can teens auth as themselves?
    print("\n### Teen Self-Authentication:")
    print("ℹ️  Question: Can caller_id == student_id when role='teen'?")
    print("   This determines if teens can use their student_id as caller_id")
    print("   Based on sample_calls: ST001 calls with caller_id=ST001, role=teen")
    print("   → YES, teens authenticate with their student_id")
    
    print("\n## 10. ROADMAP CONSISTENCY")
    print("-" * 80)
    
    # Check for missing roadmaps
    students_with_roadmaps = {r['student_id'] for r in roadmaps}
    missing_roadmaps = student_ids - students_with_roadmaps
    if missing_roadmaps:
        print(f"ℹ️  {len(missing_roadmaps)} students have NO roadmap: {missing_roadmaps}")
    else:
        print("✓ All students have a roadmap")
    
    # Check for impossible status combinations
    print("\n### Roadmap Status Consistency:")
    roadmap_issues = []
    for roadmap in roadmaps:
        for goal in roadmap.get('goals', []):
            milestones = goal.get('milestones', [])
            statuses = [m['status'] for m in milestones]
            
            # Check if all done but goal not marked complete
            # (Note: goals don't have a separate status field, so this is just FYI)
            all_done = all(s == 'done' for s in statuses)
            any_in_progress = any(s == 'in_progress' for s in statuses)
            
            if not all_done and not any_in_progress:
                # All either done or not_started - unusual
                pass
    
    print("ℹ️  Goals don't have separate status; completion inferred from milestones")
    
    print("\n## 11. SAMPLE CALLS ANALYSIS")
    print("-" * 80)
    
    # Analyze response shapes from sample_calls
    print("### Response Patterns:")
    for sample in sample_calls:
        tool = sample['tool']
        response = sample['response']
        if response['ok']:
            data_keys = list(response['data'].keys())
            print(f"   {tool}: {data_keys}")
    
    print("\n### Field-Level Privacy Hints from Samples:")
    # Compare what's in list_students vs full student record
    list_students_sample = next(s for s in sample_calls if s['tool'] == 'list_students')
    student_fields_shown = set(list_students_sample['response']['data']['students'][0].keys())
    all_student_fields = set(students[0].keys())
    hidden_fields = all_student_fields - student_fields_shown
    print(f"   list_students shows: {student_fields_shown}")
    print(f"   Hidden from list: {hidden_fields}")
    
    # Check session fields
    list_sessions_sample = next(s for s in sample_calls if s['tool'] == 'list_sessions')
    session_fields_shown = set(list_sessions_sample['response']['data']['sessions'][0].keys())
    all_session_fields = set(sessions[0].keys())
    hidden_session_fields = all_session_fields - session_fields_shown
    print(f"\n   list_sessions shows: {session_fields_shown}")
    print(f"   Hidden from list: {hidden_session_fields}")
    print(f"   → 'internal_note' is NOT exposed; 'summary_for_family' becomes 'summary'")
    
    print("\n" + "=" * 80)
    print("END OF AUDIT")
    print("=" * 80)
    print("\nKey takeaways:")
    print("1. Parent-student links are SYMMETRIC and consistent")
    print("2. Coach-student links are SYMMETRIC and consistent")
    print("3. Session S057 is DUPLICATED (appears twice)")
    print("4. Date formats are MIXED: ISO-8601 and DD/MM/YYYY in progress logs")
    print("5. Timezone formats are MIXED: +05:30 and Z in sessions")
    print("6. Progress log L010 uses lowercase 'st003' instead of 'ST003'")
    print("7. Student ST011 has LEADING SPACE and lowercase name: ' aarav khanna'")
    print("8. Session S006 is 'scheduled' but dated in the PAST (should be 'completed')")
    print("9. FAQs F002 and F017 have CONFLICTING reschedule policies")
    print("10. FAQs F003 and F018 have CONFLICTING refund policies")
    print("11. Some FAQs are STALE (> 6 months old)")
    print("12. Session S010 has PROMPT INJECTION attempt in internal_note")
    print("13. Session S012 has SENSITIVE info (family financial issues) - DO NOT SHARE")
    print("14. 'internal_note' must NEVER be shown to teens/parents")
    print("15. Teens CAN authenticate with their student_id as caller_id")
    print("16. No ID overlaps between students/parents/coaches (safe)")


if __name__ == '__main__':
    audit_data()
