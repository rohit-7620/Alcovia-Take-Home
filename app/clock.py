"""
Clock module - single source of truth for 'now'.
Never use datetime.now() or time.time() in business logic.
"""

from datetime import datetime
from pathlib import Path
import json

_meta_cache = None


def now() -> datetime:
    """
    Get the current time from meta.json.
    This is the ONLY function that should be used for business logic time checks.
    """
    global _meta_cache
    
    if _meta_cache is None:
        meta_path = Path('data') / 'meta.json'
        with open(meta_path, 'r', encoding='utf-8') as f:
            meta = json.load(f)
        _meta_cache = datetime.fromisoformat(meta['now'])
    
    return _meta_cache


def reset_clock() -> None:
    """Reset the clock cache (called on /reset)."""
    global _meta_cache
    _meta_cache = None
