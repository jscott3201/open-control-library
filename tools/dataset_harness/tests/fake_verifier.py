"""Check the replay invocation and return an all-clear trace without an engine."""

import csv
import json
import sys
from pathlib import Path


def main() -> int:
    if len(sys.argv) != 8 or sys.argv[1:] != [
        "replay",
        sys.argv[2],
        "-",
        "--format",
        "json",
        "--render",
        "never",
    ]:
        return 2
    graph = Path(sys.argv[2])
    if graph.name != "graph.cxf.jsonld" or not graph.is_file():
        return 2
    reader = csv.reader(sys.stdin)
    header = next(reader)
    times = []
    for row in reader:
        if header[0] != "time" or len(row) != len(header) or not all(row):
            return 2
        times.append(float(row[0]))
    print(
        json.dumps(
            {
                "schema": "oce-report/1",
                "command": "replay",
                "ok": True,
                "content_id": "oce:canon1:" + "a" * 64,
                "trace": {
                    "times": times,
                    "status": [0] * len(times),
                    "outputs": [
                        {
                            "path": "test.yFault",
                            "kind": "Boolean",
                            "values": [False] * len(times),
                        }
                    ],
                },
            }
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
