"""Say which settings in .env.local are present and well formed. Never prints a value."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# name: (what a correct value starts with, shortest sensible length)
NEEDED = {
    "DATABASE_MIGRATION_URL": ("postgresql://", 40),
    "GEMINI_API_KEY": ("", 20),
    "GROQ_API_KEY": ("gsk_", 20),
    "OPENALEX_API_KEY": ("", 10),
    "GITHUB_CLIENT_ID": ("", 10),
    "GITHUB_CLIENT_SECRET": ("", 30),
    "LIVE_GITHUB_CLIENT_ID": ("", 10),
    "LIVE_GITHUB_CLIENT_SECRET": ("", 30),
    "BETTER_AUTH_SECRET": ("", 32),
    "IP_HASH_SALT": ("", 16),
    "ADMIN_GITHUB_ID": ("", 1),
}


def read(path: Path) -> dict[str, str]:
    values = {}
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        name, found, value = line.partition("=")
        if found and not name.lstrip().startswith("#"):
            values[name.strip()] = value.strip().strip("\"'")
    return values


values = read(ROOT / ".env.local")
problems = 0
for name, (prefix, length) in NEEDED.items():
    value = values.get(name, "")
    if not value:
        state = "MISSING"
    elif not value.startswith(prefix) or len(value) < length:
        state = "looks wrong (check you copied the whole value)"
    else:
        state = "set"
    problems += state != "set"
    print(f"{name:28} {state}")
sys.exit(1 if problems else 0)
