"""Keep browser User-Agent strings out of code that talks to public data sources."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BROWSER_MARKERS = ("Mozilla/", "AppleWebKit", "Chrome/", "Safari/")


def test_no_browser_user_agent_in_src_or_tools():
    offenders = []
    for folder in ("src", "tools"):
        for path in (ROOT / folder).rglob("*.py"):
            text = path.read_text(encoding="utf-8")
            for marker in BROWSER_MARKERS:
                if marker in text:
                    offenders.append(f"{path.relative_to(ROOT)}: {marker}")
    assert not offenders, offenders
