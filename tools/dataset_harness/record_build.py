"""Bind the gate's freshly installed oce binary to the checked engine source."""

import hashlib
import json
import subprocess
from pathlib import Path


def main() -> None:
    engine = Path("../open-control")
    revision = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=engine, text=True
    ).strip()
    if revision != Path("ENGINE_PIN").read_text().strip():
        raise SystemExit("engine checkout differs from ENGINE_PIN")
    subprocess.run(["git", "diff", "--quiet", "HEAD", "--"], cwd=engine, check=True)
    binary = Path("target/gate/oce-tools/bin/oce")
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
