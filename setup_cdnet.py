"""Copy the bundled CDnet subset to the sibling path expected by the app."""

from __future__ import annotations

import shutil
import sys
from pathlib import Path


PROJECT_DIR = Path(__file__).resolve().parent
SOURCE = PROJECT_DIR / "CDnet2014" / "Sudenaz"
DESTINATION = PROJECT_DIR.parent / "CDnet2014" / "Sudenaz"
SEQUENCES = (
    "backdoor",
    "fountain02",
    "highway",
    "office",
    "streetCornerAtNight",
    "turnpike_0_5fps",
    "winterStreet",
)


def main() -> int:
    missing = [name for name in SEQUENCES if not (SOURCE / name).is_dir()]
    if missing:
        print(
            "CDnet source is missing or Git LFS pointers were not downloaded: "
            + ", ".join(missing)
            + ". Run `git lfs pull` from the repository root.",
            file=sys.stderr,
        )
        return 1

    if DESTINATION.exists():
        print(f"Not overwriting existing path: {DESTINATION}")
        print("If it is incomplete, back it up or move it, then run this script again.")
        return 0

    DESTINATION.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(SOURCE, DESTINATION)
    print(f"Copied the CDnet subset to {DESTINATION}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
