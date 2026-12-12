"""Bind the gate's freshly installed oce binary to the checked engine source."""

import hashlib
import json
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]


def main() -> None:
    engine = REPO.parent / "open-control"
    pin = (REPO / "ENGINE_PIN").read_text().strip()
    if not engine.is_dir():
        raise SystemExit(f"missing engine checkout: {engine}")
    try:
        revision = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=engine, text=True
        ).strip()
        if revision != pin:
            raise SystemExit(
                f"engine checkout {revision} differs from ENGINE_PIN {pin}"
            )
        diff = subprocess.run(
            ["git", "diff", "--quiet", "HEAD", "--"], cwd=engine, check=False
        )
        if diff.returncode == 1:
            raise SystemExit("dirty engine checkout: tracked files differ from HEAD")
        diff.check_returncode()
    except FileNotFoundError as exc:
        raise SystemExit("git not found; cannot verify engine checkout") from exc
    except subprocess.CalledProcessError as exc:
        raise SystemExit(f"cannot verify engine checkout: {exc}") from exc
    binary = REPO / "target/gate/oce-tools/bin/oce"
    binary.with_suffix(".build.json").write_text(
        json.dumps(
            {
                "revision": revision,
                "sha256": hashlib.sha256(binary.read_bytes()).hexdigest(),
            }
        )
    )


if __name__ == "__main__":
    main()
