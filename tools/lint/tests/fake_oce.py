"""A stand-in for the `oce` commands of tools/update_digests.py, run in the test's own process.

Its content id covers the text without comments and records, as the engine's does. A graph whose
text holds `# breaks` fails a scenario, and one with `# refused` is not emitted. Each scenario has
a run in both execution modes, and every run executes every frame.
"""

import hashlib
import json
from pathlib import Path
from subprocess import CompletedProcess


def sha(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def content_id(document: Path) -> str:
    text = json.loads(document.read_text())["text"]
    logic = [
        line.split(" @record(")[0] for line in text.splitlines() if line[:1] != "#"
    ]
    return "oce:canon1:" + sha("\n".join(logic))


def emit(cwd: Path, source, _option, namespace, _output, target) -> tuple[int, dict]:
    text = (cwd / source).read_text()
    if "# refused" in text:
        error = {"code": "syntax", "detail": "refused by the test"}
        return 2, {"errors": [error], "findings": []}
    document = {"namespace": namespace, "text": text}
    (cwd / target).write_text(json.dumps(document) + "\n")
    return 0, {}


def verify(cwd: Path, vectors, _subject, graph, *rest) -> tuple[int, dict]:
    document = json.loads((cwd / vectors).read_text())
    passed = "# breaks" not in json.loads((cwd / graph).read_text())["text"]
    entries = [
        {
            "content_id": content_id(cwd / mutant["path"]),
            "digest": "fnv1a128:" + sha((cwd / mutant["path"]).read_text())[:32],
            "failure": {"code": "value-mismatch"},
            "path": mutant["path"],
            "status": "caught",
        }
        for mutant in document["mutants"]
    ]
    status = "pass" if passed else "fail"
    clock = document["clock"]
    ticks = round(clock["horizon_s"] / clock["step_s"]) + 1
    frames = {"executed": ticks, "refused": 0, "substituted": 0}
    runs = {
        "checked": {"frames": frames},
        "failures": [],
        "frames": frames,
        "reference_status": status,
        "status": status,
    }
    score = {"status": "scored", "survived": 0, "entries": entries}
    receipt = {
        "body": {
            "clock": clock,
            "load_warnings_total": 0,
            "mutants": {**score, "caught": len(entries), "total": len(entries)},
            "scenarios": [{"name": row["name"], **runs} for row in document["scenarios"]],
            "status": status,
            "totals": {"scenarios": {"pass": len(document["scenarios"]) if passed else 0}},
        },
        "comparison": {"mode": "exact"},
        "content_id": content_id(cwd / graph),
        "engine_version": "0.14.0",
        "execution_modes": ["reference", "checked"],
        "kind": "vectors",
        "passed": passed,
        "schema": "oce/receipt/v1",
        "spec_id": "spec:fnv1a128:" + sha(json.dumps(document, sort_keys=True))[:32],
    }
    receipt["receipt_id"] = "receipt:fnv1a128:" + sha(json.dumps(receipt))[:32]
    (Path(rest[-1]) / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    return (0 if passed else 1), {"errors": [], "findings": []}


def invoke(command: list, cwd: Path) -> CompletedProcess:
    """Take the place of `update_digests.invoke`."""
    _, name, *arguments = command
    if name == "id":
        return CompletedProcess(command, 0, content_id(cwd / arguments[0]) + "\n", "")
    code, report = {"emit": emit, "verify": verify}[name](cwd, *arguments)
    return CompletedProcess(command, code, json.dumps(report), "")
