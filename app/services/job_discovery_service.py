
import re
from datetime import datetime, timedelta, timezone


TARGET_ROLES = [
    "java developer",
    "senior java developer",
    "software engineer",
    "backend developer",
    "backend engineer",
    "python developer",
    "data scientist",
    "full stack developer",
    "full-stack developer",
    "spring boot developer",
    "software development engineer",
]

EXCLUDED_PHRASES = [
    "bench sales",
    "bench marketing",
    "available consultants",
    "candidate available",
    "marketing my consultant",
    "consultant available",
    "hotlist",
]

USA_INDICATORS = [
    "usa",
    "u.s.a",
    "united states",
    "united states of america",
    "new york",
    "california",
    "texas",
    "dallas",
    "chicago",
    "seattle",
    "new jersey",
    "florida",
    "austin",
    "houston",
    "san francisco",
    "los angeles",
    "boston",
    "atlanta",
    "denver",
    "remote - us",
    "remote, usa",
]

NON_USA_INDICATORS = [
    "india",
    "canada",
    "united kingdom",
    "uk",
    "london",
    "pune",
    "noida",
    "hyderabad",
    "bangalore",
    "bengaluru",
    "chennai",
    "mumbai",
    "australia",
]


def parse_datetime(value):
    """Convert an ISO timestamp into a timezone-aware datetime."""

    if isinstance(value, datetime):
        parsed = value
    elif isinstance(value, str) and value.strip():
        try:
            parsed = datetime.fromisoformat(
                value.strip().replace("Z", "+00:00")
            )
        except ValueError:
            return None
    else:
        return None

    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)

    return parsed.astimezone(timezone.utc)


def extract_emails(text):
    """Extract unique email addresses from post content."""

    if not text:
        return []

    pattern = r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"

    return list(dict.fromkeys(re.findall(pattern, text)))


def filter_job(
    title,
    description,
    location,
    employment_type=None,
    posted_at=None,
    require_recent=False
):
    title = (title or "").strip().lower()
    description = (description or "").strip().lower()
    location = (location or "").strip().lower()
    employment_type = (employment_type or "").strip().lower()

    text = f"{title} {description} {location} {employment_type}"

    # 1. Exclude spam and bench-marketing posts.
    for phrase in EXCLUDED_PHRASES:
        if phrase in text:
            return False, f"Excluded phrase: {phrase}"

    # 2. Check that the location is explicitly US-based.
    if any(place in location for place in NON_USA_INDICATORS):
        return False, "Non-USA location"

    if not any(place in location for place in USA_INDICATORS):
        return False, "US location not identified"

    # 3. Check target engineering roles.
    if not any(role in title for role in TARGET_ROLES):
        return False, "Role does not match target engineering roles"

    # 4. Require explicit C2C information.
    c2c_indicators = [
        "c2c",
        "corp-to-corp",
        "corp to corp",
        "corporation to corporation",
    ]

    if not any(term in text for term in c2c_indicators):
        return False, "C2C requirement not identified"

    # 5. Optionally enforce the last-24-hours requirement.
    if require_recent:
        parsed_date = parse_datetime(posted_at)

        if not parsed_date:
            return False, "Posting date missing or invalid"

        now = datetime.now(timezone.utc)

        if parsed_date > now + timedelta(minutes=5):
            return False, "Posting date is in the future"

        if parsed_date < now - timedelta(hours=24):
            return False, "Post is older than 24 hours"

    return True, None
