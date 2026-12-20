#!/usr/bin/env python3
"""reconvert Don Solaris bank E001-E100 with fixed FILTER12_TYPE mapping.

After the HP12/BP12 mapping fix (bf9afc8), all sounds need reconversion.
Writes to transfer/don_solaris_v9/.
"""
from __future__ import annotations

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

from bloridium import blofeld_dump as bd, workflow  # noqa: E402

BANK = "E"
START = 1
END = 100
OUT_DIR = REPO / "transfer" / "don_solaris_v9"
DUMPS_DIR = REPO / "dumps" / "banks" / BANK


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    ok, fail, skip = 0, 0, 0
    hp12_sounds = []

    for n in range(START, END + 1):
        loc = f"{BANK}{n:03d}"
        path = DUMPS_DIR / f"{loc}.bin"
        if not path.exists():
            print(f"  {loc}: SKIP (no dump)")
            skip += 1
            continue

        try:
            parsed = bd.parse_sndd(workflow.load_sndd_file(path))
            f1t = parsed["params"].get("Filter 1 Type", "")
            f2t = parsed["params"].get("Filter 2 Type", "")

            out_path, mapped, unmapped = workflow.convert_parsed(parsed, loc, OUT_DIR)

            tag = ""
            if "HP 12" in f1t or "HP 12" in f2t:
                tag = " [HP12!]"
                hp12_sounds.append(loc)
            elif "BP 12" in f1t or "BP 12" in f2t:
                tag = " [BP12!]"
            elif "Notch12" in f1t or "Notch12" in f2t:
                tag = " [Notch12!]"

            print(f"  {loc}: OK ({mapped} mapped){tag}")
            ok += 1
        except Exception as e:
            print(f"  {loc}: FAIL {e}")
            fail += 1

    print(f"\nDone: {ok} OK, {fail} failed, {skip} skipped")
    if hp12_sounds:
        print(f"HP12 affected: {', '.join(hp12_sounds)}")
    print(f"Output: {OUT_DIR}")
    return 0 if fail == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
