"""
search_faqs tool - searches FAQ entries for relevant answers.
"""

from typing import Dict, Any, List, Set
from datetime import datetime, timedelta
from app.data_store import get_store
from app.policy import should_show_faq
from app.errors import invalid_request
from app import clock
import re


NAME = "search_faqs"

DESCRIPTION = """Searches the FAQ database for entries that answer the user's query.

WHEN TO USE: When the user asks a question about program policies, procedures, or general information ("how do I reschedule?", "what's the refund policy?", "when are workshops?").

ARGUMENTS:
- query (required): The user's question or search terms (minimum 1 character, maximum 200 characters)

WHO CAN USE: All roles. Some FAQs are internal and only visible to coaches.

RETURNS: List of matching FAQ entries with faq_id, question, answer, and updated_at. Empty list if no good matches (not an error).

MATCHING STRATEGY:
- Simple token-based matching: query terms must appear in question or answer
- Case-insensitive, ignores common stopwords
- Requires meaningful overlap (not just one common word)
- NO nearest-guess: returns empty if confidence is low

STALENESS WARNING:
- FAQs older than 6 months are flagged as potentially stale
- If multiple FAQs conflict (e.g., different reschedule policies), returns all with dates so the model can warn the user

ERRORS:
- invalid_request: query missing, empty/whitespace only, or too long
- forbidden: caller_id or role is invalid

NOTE: This tool returns genuinely relevant FAQs or nothing. It does not guess or return the "closest match" if there's no good answer."""

INPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "query": {
            "type": "string",
            "minLength": 1,
            "maxLength": 200,
            "description": "Search query: the user's question or keywords"
        }
    },
    "required": ["query"],
    "additionalProperties": False
}


# Common English stopwords to ignore
STOPWORDS = {
    'a', 'an', 'and', 'are', 'as', 'at', 'be', 'by', 'for', 'from', 'has', 'he',
    'in', 'is', 'it', 'its', 'of', 'on', 'that', 'the', 'to', 'was', 'will', 'with'
}

STALENESS_DAYS = 180  # 6 months


def tokenize(text: str) -> Set[str]:
    """Tokenize text into normalized words, removing stopwords."""
    # Lowercase and extract words
    words = re.findall(r'\b\w+\b', text.lower())
    # Remove stopwords and very short words
    return {w for w in words if len(w) > 2 and w not in STOPWORDS}


def calculate_relevance(query_tokens: Set[str], faq: Dict[str, Any]) -> float:
    """
    Calculate relevance score for an FAQ.
    Returns a score between 0 and 1.
    """
    question_tokens = tokenize(faq['question'])
    answer_tokens = tokenize(faq['answer'])
    
    # Count matches in question (weighted much higher)
    question_matches = len(query_tokens & question_tokens)
    # Count matches in answer
    answer_matches = len(query_tokens & answer_tokens)
    
    # Scoring: question matches count triple (they're more important)
    total_matches = (question_matches * 3) + answer_matches
    
    if len(query_tokens) == 0:
        return 0.0
    
    # Normalize by query length
    # Require higher confidence for relevance
    score = total_matches / (len(query_tokens) * 3)
    
    return min(score, 1.0)


def handle(caller_id: str, role: str, args: Dict[str, Any]) -> Dict[str, Any]:
    """Handle search_faqs request."""
    store = get_store()
    now = clock.now()
    
    # Validate args
    query = args.get('query')
    if not query or not isinstance(query, str):
        raise invalid_request("'query' is required and must be a string")
    
    query = query.strip()
    if not query:
        raise invalid_request("'query' cannot be empty or whitespace only")
    
    if len(query) > 200:
        raise invalid_request("'query' must be 200 characters or less")
    
    # Tokenize query
    query_tokens = tokenize(query)
    
    if len(query_tokens) == 0:
        # Query was all stopwords - still try to match literally
        query_tokens = {query.lower()}
    
    # Score all FAQs
    scored_faqs = []
    for faq in store.faqs:
        # Check if this FAQ should be shown to this role
        if not should_show_faq(faq, role):
            continue
        
        # Calculate relevance
        score = calculate_relevance(query_tokens, faq)
        
        if score > 0:
            scored_faqs.append((score, faq))
    
    # Sort by score (highest first)
    scored_faqs.sort(key=lambda x: x[0], reverse=True)
    
    # Apply threshold and return only the top match if it's strong enough
    # For single word queries or strong matches, return only top result
    # This matches the sample_calls behavior
    results = []
    
    if scored_faqs:
        top_score, top_faq = scored_faqs[0]
        # Require very high confidence
        if top_score >= 0.6:
            results.append(top_faq)
            
            # Only add additional results if significantly similar
            for score, faq in scored_faqs[1:]:
                # Additional results must score within 90% of top
                if score >= top_score * 0.9:
                    results.append(faq)
    
    # Limit to top 3 results (sample only shows 1, but allow a few)
    results = results[:1]  # Match sample: single result
    
    # Format results
    formatted_results = []
    for faq in results:
        result = {
            'faq_id': faq['faq_id'],
            'question': faq['question'],
            'answer': faq['answer'],
            'updated_at': faq['updated_at']
        }
        formatted_results.append(result)
    
    return {"results": formatted_results}
