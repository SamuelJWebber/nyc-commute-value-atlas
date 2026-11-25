"""Public-repo leak guard: no local user paths, personal emails, or secrets anywhere.

All regex patterns are authored so they never match their own source text, and no
private path or personal email appears in this file.
"""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]

SEP = r"(?:/|\\{1,2})"
PATTERNS = {
    "Windows user-profile path": re.compile(r"[A-Za-z]:" + SEP + r"Users" + SEP + r"[^\s/\\\"'<>]"),
    "AppData folder": re.compile(r"\bAppData" + SEP),
    "project-folder slug of a user path": re.compile(r"(?<![A-Za-z0-9])[A-Za-z]--Users-[A-Za-z0-9]"),
    "OneDrive folder": re.compile(r"\bOneDrive(?:" + SEP + r"|-[A-Z])"),
    "Unix home path": re.compile(r"(?<![\w.~-])/(?:home|Users)/[a-z][\w.-]*/"),
    "GitHub token": re.compile(r"\b(?:gh" + r"[pousr]_|github_pat_)[A-Za-z0-9_]{16,}\b"),
    "AWS access key": re.compile(r"\bAK" + r"IA[0-9A-Z]{16}\b"),
    "Private key block": re.compile(r"-----BEGIN [A-Z ]*PRI" + r"VATE KEY-----"),
}

EMAIL = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}\b")
ALLOWED_EMAIL = re.compile(
    r"@(?:users\.noreply\.github\.com|noreply\.github\.com|example\.(?:com|org|net))$",
    re.I,
)
# Public institutional contacts cited in docs (not personal addresses):
# Lyft's official bike-data contact and NYC DOT's FOIL appeals office.
ALLOWED_EMAIL_EXACT = re.compile(
    r"^(?:bike-data@lyft\.com|foilappeal@dot\.nyc\.gov)$",
    re.I,
)

SKIP_DIRS = {
    ".git",
    ".venv",
    "venv",
    "__pycache__",
    ".pytest_cache",
    ".ruff_cache",
    ".mypy_cache",
    "dist",
    "build",
    "snapshots",
}


def iter_repo_files() -> list[str]:
    """Return sorted relative POSIX paths for all non-ignored repository files."""
    files: set[str] = set()
    for path in REPO.rglob("*"):
        if not path.is_file():
            continue
        rel_parts = path.relative_to(REPO).parts
        if any(part in SKIP_DIRS or part.endswith(".egg-info") for part in rel_parts):
            continue
        files.add(path.relative_to(REPO).as_posix())

    # Also union git-tracked files when running inside a git checkout.
    try:
        out = subprocess.run(
            ["git", "ls-files", "-z"],
            cwd=REPO,
            capture_output=True,
            check=True,
        ).stdout
        for item in out.decode("utf-8").split("\0"):
            if item and (REPO / item).is_file():
                files.add(item)
    except (OSError, subprocess.CalledProcessError):
        pass

    return sorted(files)


def scan_text(text: str) -> list[tuple[str, str]]:
    """Return list of (rule, offending_line) hits in `text`."""
    hits: list[tuple[str, str]] = []
    for line in text.splitlines():
        for name, pat in PATTERNS.items():
            if pat.search(line):
                hits.append((name, line.strip()))
        for match in EMAIL.finditer(line):
            if not ALLOWED_EMAIL.search(match.group(0)) and not ALLOWED_EMAIL_EXACT.match(
                match.group(0)
            ):
                hits.append(("email address", line.strip()))
    return hits


MAX_SCAN_BYTES = 8 * 1024 * 1024  # bulk data exports are not hand-authored code/config


def scan_file(rel_path: str) -> list[tuple[str, str]]:
    path = REPO / rel_path
    if path.stat().st_size > MAX_SCAN_BYTES:
        return []
    data = path.read_bytes()
    if b"\0" in data[:8192]:
        return []
    return scan_text(data.decode("utf-8", errors="replace"))


def test_no_leaks_in_repository_files() -> None:
    files = iter_repo_files()
    assert len(files) >= 10
    leaks: list[str] = []
    for rel_path in files:
        for rule, line in scan_file(rel_path):
            leaks.append(f"{rel_path}: [{rule}] {line[:120]}")
    assert not leaks, "Leaks detected in repository files:\n" + "\n".join(leaks)


def test_no_personal_email_in_git_history() -> None:
    try:
        res = subprocess.run(
            ["git", "log", "--format=%h %ae"],
            cwd=REPO,
            capture_output=True,
            text=True,
            check=True,
        )
    except (OSError, subprocess.CalledProcessError):
        return  # Not yet a git checkout with commits.

    bad_commits = []
    for line in res.stdout.splitlines():
        parts = line.strip().split(" ", 1)
        if len(parts) == 2 and not ALLOWED_EMAIL.search(parts[1]):
            bad_commits.append(line.strip())
    assert not bad_commits, "Commits with non-noreply emails:\n" + "\n".join(bad_commits)


def test_scan_text_catches_synthetic_leaks() -> None:
    win_sample = "path = C:" + "\\Users\\" + "alice\\secret.txt"
    unix_sample = "root = /ho" + "me/alice/project"
    email_sample = "contact: person" + "@gmail.com"
    tok_sample = "token = gh" + "p_" + "A1B2C3D4E5F6G7H8I9J0"
    ok_email = "author: 12345+dev@users.noreply.github.com"

    assert any(rule == "Windows user-profile path" for rule, _ in scan_text(win_sample))
    assert any(rule == "Unix home path" for rule, _ in scan_text(unix_sample))
    assert any(rule == "email address" for rule, _ in scan_text(email_sample))
    assert any(rule == "GitHub token" for rule, _ in scan_text(tok_sample))
    assert scan_text(ok_email) == []
