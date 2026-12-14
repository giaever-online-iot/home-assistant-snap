#!/usr/bin/env python3
"""Check snap patches against a pristine Home Assistant installation."""

import argparse
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


def check(source: Path, patches: Path, output: Path | None = None) -> int:
    if not (source / "homeassistant" / "__init__.py").is_file():
        raise ValueError(f"{source} is not a Home Assistant installation")
    patch_files = sorted(patches.glob("*.patch"))
    if not patch_files:
        raise ValueError(f"No patches found in {patches}")

    with tempfile.TemporaryDirectory(prefix="snap-patch-check-") as directory:
        target = Path(directory) / "site-packages"
        shutil.copytree(source, target)
        for patch_file in patch_files:
            print(f"Applying {patch_file.name}", flush=True)
            result = subprocess.run(
                ["patch", "--batch", "--forward", "-p1", "-i", str(patch_file.resolve())],
                cwd=target,
                check=False,
            )
            if result.returncode == 1:
                print(f"Patch conflict: {patch_file.name}", file=sys.stderr)
                return 1
            if result.returncode != 0:
                raise RuntimeError(f"patch failed with exit code {result.returncode}")
        if output is not None:
            shutil.copytree(target, output)
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--patches", type=Path, default=Path("src/patches"))
    parser.add_argument("--output", type=Path, help="Copy the patched source here")
    args = parser.parse_args()
    try:
        return check(args.source, args.patches, args.output)
    except (OSError, ValueError, RuntimeError) as error:
        print(f"Patch check failed: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
