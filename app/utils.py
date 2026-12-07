import re
from datetime import datetime, timedelta

IST_OFFSET = timedelta(hours=5, minutes=30)


def ist_today_start():
    """Start of today in India (IST), as the naive UTC datetime the database stores.

    All timestamps are saved in UTC. Counting "today" from UTC midnight (05:30 IST) put a
    parcel delivered early in the Indian morning into yesterday.
    """
    now_ist = datetime.utcnow() + IST_OFFSET
    return now_ist.replace(hour=0, minute=0, second=0, microsecond=0) - IST_OFFSET


# State written in brackets at the end of a branch name, e.g. "AMRELI (GUJARAT)".
_STATE_IN_NAME = {
    'mp': 'Madhya Pradesh', 'madhya pradesh': 'Madhya Pradesh',
    'raj': 'Rajasthan', 'rajasthan': 'Rajasthan',
    'gujarat': 'Gujarat', 'guj': 'Gujarat',
    'up': 'Uttar Pradesh', 'uttar pradesh': 'Uttar Pradesh',
    'cg': 'Chhatisgarh', 'chhattisgarh': 'Chhatisgarh', 'chhatisgarh': 'Chhatisgarh',
    'mh': 'Maharastra', 'maharashtra': 'Maharastra', 'maharastra': 'Maharastra',
    'jharkhand': 'Jharkhand', 'jh': 'Jharkhand',
    'delhi': 'Delhi', 'haryana': 'Haryana', 'hr': 'Haryana',
    'punjab': 'Punjab', 'bihar': 'Bihar', 'karnataka': 'Karnataka',
    'tamil nadu': 'Tamil Nadu', 'telangana': 'Telangana', 'andhra pradesh': 'Andhra Pradesh',
    'uttarakhand': 'Uttarakhand', 'odisha': 'Odisha', 'west bengal': 'West Bengal',
}


def branch_state(branch):
    """Full state name for a branch, or '' if unknown.

    The state written in the branch name wins (e.g. "AMRELI (GUJARAT)" -> Gujarat,
    "SATNA (MP)" -> Madhya Pradesh). Otherwise the branch's state field is used.
    """
    if not branch:
        return ''
    from app.branch_states import BRANCH_STATE_BY_KEY
    base = re.sub(r'\([^)]*\)', '', (branch.name or '').lower())
    base = re.sub(r'[^a-z0-9]', '', base)
    if base in BRANCH_STATE_BY_KEY:
        return BRANCH_STATE_BY_KEY[base]
    m = re.search(r'\(\s*([^()]+?)\s*\)\s*$', branch.name or '')
    if m:
        hit = _STATE_IN_NAME.get(m.group(1).strip().lower())
        if hit:
            return hit
    if not branch.state:
        return ''
    return normalize_state_name(branch.state)


def normalize_state_name(state_str):
    """Normalize state abbreviations and spelling variations to clean, full names."""
    if not state_str:
        return 'Default'
        
    val = state_str.strip().lower()
    if val in ['default', '']:
        return 'Default'
        
    mapping = {
        'rj': 'Rajasthan',
        'rajasthan': 'Rajasthan',
        'gj': 'Gujarat',
        'gujarat': 'Gujarat',
        'mp': 'Madhya Pradesh',
        'madhya pradesh': 'Madhya Pradesh',
        'up': 'Uttar Pradesh',
        'uttar pradesh': 'Uttar Pradesh',
        'mh': 'Maharastra',
        'maharashtra': 'Maharastra',
        'maharastra': 'Maharastra',
        'cg': 'Chhatisgarh',
        'chhatisgarh': 'Chhatisgarh',
        'chhattisgarh': 'Chhatisgarh'
    }
    return mapping.get(val, state_str.strip())
