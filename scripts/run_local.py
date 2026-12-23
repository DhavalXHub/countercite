"""Run the API against the local development database with the mock model.

python scripts/run_local.py      then, in web/:  npm run dev
The secrets here are for your own machine only; production reads its own.
"""

import os
import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).parent), str(Path(__file__).resolve().parents[1] / "api")]

import uvicorn  # noqa: E402
from countercite import db  # noqa: E402
from countercite.app import from_env  # noqa: E402
from devdb import url  # noqa: E402

os.environ.setdefault("DATABASE_URL", url())
os.environ.setdefault("BETTER_AUTH_SECRET", "local-development-only-secret-0123456789")
os.environ.setdefault("IP_HASH_SALT", "local-development-salt")
os.environ.setdefault("LIMIT_GUEST_PER_DAY", "500")
os.environ.setdefault("LIMIT_GLOBAL_PER_DAY", "5000")
db.migrate(os.environ["DATABASE_URL"])
uvicorn.run(from_env(), host="127.0.0.1", port=8000, log_level="warning")
