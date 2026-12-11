"""Fill a DejaFix database with realistic demo history.

    python scripts/seed_demo.py                 # uses $DEJAFIX_DB (default ~/.dejafix/dejafix.db)
    python scripts/seed_demo.py --db demo.db    # separate demo database (recommended)
    python scripts/seed_demo.py --reset         # wipe and re-seed

Dates are relative to "now", so the demo never looks stale.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from dejafix.demo import seed  # noqa: E402
from dejafix.store import Store  # noqa: E402


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--db", help="Database path (overrides DEJAFIX_DB)")
    p.add_argument("--reset", action="store_true", help="Delete existing data first")
    args = p.parse_args()
    store = Store(args.db) if args.db else Store()
    if store.count() and not args.reset:
        sys.exit(f"{store.path} already has data; pass --reset to replace it.")
    n = seed(store, reset=args.reset)
    s = store.stats()
    print(f"Seeded {n} entries into {store.path}: {s.total_fixes} unique fixes, "
          f"{s.total_projects} projects, {s.repeats_caught} repeats caught.")


if __name__ == "__main__":
    main()
