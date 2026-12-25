"""The reader of case and label files: what it refuses, what it accepts, and what a view shows.

Each row of the refusal tables edits a worked case at one JSON Pointer and names the error and the
pointer that the reader must give. `SHAPE` has the files that the JSON Schema refuses too, and
`RULES` those that only the reader refuses, so the schemas and the reader cannot drift apart.
"""

import copy
import json
import re
import tempfile
import unittest
import zoneinfo
from pathlib import Path
from unittest import mock

from jsonschema import Draft202012Validator

from tools.fault_lab import reader
from tools.fault_lab.reader import CaseError, read_case, read_labels, seen_at

LAB = Path(reader.__file__).parent
EXAMPLES = LAB / "examples"
NOTE = reader.ROOT / "docs/design/fault-lab-cases-labels-and-scores.md"
HEALTHY = "office-summer-healthy"
DAMPER = "office-summer-damper-stuck"
MEASURED = "single-zone-low-fan"
SILENT = "device-silent"
LEFT = "late-team-left"
STAYS = "late-team-stays"
CASES = (HEALTHY, DAMPER, MEASURED, SILENT, LEFT, STAYS)
DROP = object()

F = "/faults/0"
C = "/context/0"
FACT = "/equipment/0/facts/minimum"
SENSOR = {
    "id": "f1", "equipment": "ahu1", "part": "Mixed_Air_Temperature_Sensor", "acts_on": "sensor",
    "kind": "bias", "size": {"value": 2, "unit": "K"}, "seen_by": ["recorder"], "from_s": 0,
    "to_s": None,
}
FROZEN = {key: value for key, value in SENSOR.items() if key != "size"} | {"kind": "frozen"}
CONTROL = {
    "id": "f1", "equipment": "ahu1", "part": "Supply_Air_Temperature_Setpoint",
    "acts_on": "control", "kind": "wrong_setpoint", "size": {"value": 2, "unit": "K"},
    "from_s": 0, "to_s": None,
}
STUCK = {
    "id": "f2", "equipment": "ahu1", "part": "Outside_Damper", "acts_on": "actuator",
    "kind": "stuck", "size": {"value": 0, "unit": "%"}, "from_s": 0, "to_s": None,
}
RECORDED_FAULT = {
    "id": "f1", "equipment": "ahu1", "part": "Cooling_Valve", "acts_on": "actuator",
    "kind": "leaking", "stated_as": "leaking, low", "from_s": 0, "to_s": None,
}
TABLE = {
    "by": "Speed_Sensor__Supply_Fan", "by_unit": "%", "table": [[10, 15], [50, 10]], "unit": "%",
}
HOLD = {
    "id": "c1", "kind": "hold", "area": "floor-2", "from_s": 0, "to_s": None, "by": "operator",
    "known_from_s": 0,
}
OTHER_UNIT = {"id": "ahu2", "class": "brick:Air_Handling_Unit"}
# Every form and most fields in one case.
FULL = {
    "/equipment/0/facts": {
        "minimum": TABLE, "maximum": {"point": "Speed_Sensor__Supply_Fan"},
        "share": {"value": 0.3, "unit": "1"}, "has_economizer": {"value": True, "unit": "bool"},
    },
    "/faults/1": SENSOR | {"id": "f2", "to_s": 60},
    "/faults/2": SENSOR | {"id": "f3", "kind": "noise", "seed": 3, "from_s": 60},
    "/faults/3": CONTROL | {"id": "f4"},
    "/readings": {"seed": 7, "changes": [{"point": "Mixed_Air_Temperature_Sensor", "offset": 0.3,
                                          "noise_sd": 0.1, "unit": "K"}]},
    "/context/2": HOLD | {"id": "c3", "replaces": "c2", "known_from_s": 13_200, "says": "Held."},
    "/offered_fix/ends_s": 90_000,
}
J = "/judgements/0"
RAISE = {
    "at_s": 9000, "equipment": "ahu1", "question": "raise_finding", "answer": "raise",
    "because": "The fan runs after hours.", "labelled_by": ["reviewer-1"],
}


def fault_times(count):
    return [FROZEN | {"id": f"f{n}", "from_s": n, "to_s": n + 1} for n in range(count)]


def notes(count):
    return [{"id": f"c{n}", "kind": "note", "says": "A note.", "known_from_s": n}
            for n in range(count)]


def label_times(count):
    return [{"equipment": "ahu1", "from_s": n, "to_s": n + 1, "state": "unknown",
             "basis": "reviewed"} for n in range(count)]


# (what is refused, the worked case, its edits, the error, the pointer)
CASE_SHAPE = (
    ("another schema", HEALTHY, {"/schema": "ocl/fault-case/v2"}, "wrong-schema", "/schema"),
    ("no schema", HEALTHY, {"/schema": DROP}, "wrong-schema", "/schema"),
    ("65 faults", HEALTHY, {"/faults": fault_times(65)}, "too-many", "/faults"),
    ("65 equipment items", HEALTHY,
     {"/equipment": [OTHER_UNIT | {"id": f"ahu{n}"} for n in range(65)]}, "too-many", "/equipment"),
    ("65 areas", HEALTHY, {"/equipment/0/serves": ["a"] * 65}, "too-many", "/equipment/0/serves"),
    ("65 facts", HEALTHY,
     {"/equipment/0/facts": {f"f{n}": {"value": 1, "unit": "1"} for n in range(65)}},
     "too-many", "/equipment/0/facts"),
    ("65 rows of a table", HEALTHY, {FACT: TABLE | {"table": [[n, 1] for n in range(65)]}},
     "too-many", f"{FACT}/table"),
    ("257 changes to readings", DAMPER,
     {"/readings/changes": [{"point": f"P{n}", "offset": 1, "unit": "K"} for n in range(257)]},
     "too-many", "/readings/changes"),
    ("1,001 lines of context", LEFT, {"/context": notes(1001)}, "too-many", "/context"),
    ("expected alarms", HEALTHY, {"/expected_alarms": []}, "unknown-field", "/expected_alarms"),
    ("an unknown field of a fault", DAMPER, {f"{F}/cause": "wear"}, "unknown-field", f"{F}/cause"),
    ("an unknown field with a slash", HEALTHY, {"/clock/a~1b~0c": 1}, "unknown-field",
     "/clock/a~1b~0c"),
    ("a line of context without known_from_s", LEFT, {"/context/1/known_from_s": DROP},
     "missing-field", "/context/1/known_from_s"),
    ("a recorded fault with neither size nor stated_as", MEASURED,
     {"/faults": [{k: v for k, v in RECORDED_FAULT.items() if k != "stated_as"}]},
     "missing-field", f"{F}/size"),
    ("a case without a clock", HEALTHY, {"/clock": DROP}, "missing-field", "/clock"),
    ("a fault without to_s", DAMPER, {f"{F}/to_s": DROP}, "missing-field", f"{F}/to_s"),
    ("a size without its value", DAMPER, {f"{F}/size/value": DROP}, "missing-field",
     f"{F}/size/value"),
    ("a calendar exception without occupied", LEFT, {C: HOLD | {"kind": "calendar_exception"}},
     "missing-field", f"{C}/occupied"),
    ("a booking without a role", LEFT, {f"{C}/by": DROP}, "missing-field", f"{C}/by"),
    ("a change of readings that changes nothing", DAMPER,
     {"/readings/changes/0": {"point": "Mixed_Air_Temperature_Sensor", "unit": "K"}},
     "missing-field", "/readings/changes/0/offset"),
    ("source.seed in a recorded case", MEASURED, {"/source/seed": 1}, "not-allowed",
     "/source/seed"),
    ("warmup_s in a recorded case", MEASURED, {"/source/warmup_s": 0}, "not-allowed",
     "/source/warmup_s"),
    ("a dataset in a simulated case", HEALTHY, {"/source/dataset": "10.25984/1824861"},
     "not-allowed", "/source/dataset"),
    ("a size on frozen", DAMPER, {F: FROZEN | {"size": SENSOR["size"]}}, "not-allowed",
     f"{F}/size"),
    ("form on stuck", DAMPER, {f"{F}/form": "no_answer"}, "not-allowed", f"{F}/form"),
    ("seed on bias", DAMPER, {F: SENSOR | {"seed": 1}}, "not-allowed", f"{F}/seed"),
    ("seen_by on an actuator", DAMPER, {f"{F}/seen_by": ["recorder"]}, "not-allowed",
     f"{F}/seen_by"),
    ("area on a note", LEFT, {"/context/1/area": "floor-2"}, "not-allowed", "/context/1/area"),
    ("occupied on a booking", STAYS, {"/context/2/occupied": True}, "not-allowed",
     "/context/2/occupied"),
    ("a unit on a fact that is a point", HEALTHY,
     {FACT: {"point": "Speed_Sensor__Supply_Fan", "unit": "%"}}, "not-allowed", f"{FACT}/unit"),
    ("a value beside the table of a fact", HEALTHY, {FACT: TABLE | {"value": 15}}, "not-allowed",
     f"{FACT}/value"),
    ("both plant_digest and plant_version", HEALTHY, {"/source/plant_version": "0.7"},
     "plant-identity", "/source"),
    ("neither plant_digest nor plant_version", HEALTHY, {"/source/plant_digest": DROP},
     "plant-identity", "/source"),
    ("fault as a key", HEALTHY, {"/fault": []}, "label-in-case", "/fault"),
    ("judgements as a key", HEALTHY, {"/judgements": []}, "label-in-case", "/judgements"),
    ("state as a key of a fault", DAMPER, {f"{F}/state": "present"}, "label-in-case", f"{F}/state"),
    ("symptom as a key of a size", DAMPER, {f"{F}/size/symptom": 1}, "label-in-case",
     f"{F}/size/symptom"),
    ("a person's name as a role", LEFT, {"/context/1/by": "jane_doe"}, "names-a-person",
     "/context/1/by"),
    ("a person without a number", LEFT, {"/context/1/by": "person"}, "names-a-person",
     "/context/1/by"),
    ("a model as a role in a case", LEFT, {"/context/1/by": "model-1"}, "names-a-person",
     "/context/1/by"),
    ("a fault without part", DAMPER, {f"{F}/part": DROP}, "no-place-to-act", f"{F}/part"),
    ("a fault without acts_on", DAMPER, {f"{F}/acts_on": DROP}, "no-place-to-act", f"{F}/acts_on"),
    ("bias on an actuator", DAMPER, {f"{F}/kind": "bias"}, "no-place-to-act", f"{F}/kind"),
    ("all points stuck", DAMPER, {F: SENSOR | {"part": "all_points"}}, "no-place-to-act",
     f"{F}/part"),
    ("a size without unit", DAMPER, {f"{F}/size/unit": DROP}, "missing-unit", f"{F}/size/unit"),
    ("a fact without unit", HEALTHY, {FACT: {"value": 15}}, "missing-unit", f"{FACT}/unit"),
    ("a table without unit", HEALTHY, {FACT: {k: v for k, v in TABLE.items() if k != "unit"}},
     "missing-unit", f"{FACT}/unit"),
    ("a table without the unit of its point", HEALTHY,
     {FACT: {k: v for k, v in TABLE.items() if k != "by_unit"}}, "missing-unit", f"{FACT}/by_unit"),
    ("a change of readings without unit", DAMPER, {"/readings/changes/0/unit": DROP},
     "missing-unit", "/readings/changes/0/unit"),
    ("a fix without unit", LEFT, {"/offered_fix/to/unit": DROP}, "missing-unit",
     "/offered_fix/to/unit"),
    ("parsec", DAMPER, {f"{F}/size/unit": "parsec"}, "unknown-unit", f"{F}/size/unit"),
    ("degC", HEALTHY, {FACT: {"value": 15, "unit": "degC"}}, "unknown-unit", f"{FACT}/unit"),
    ("varies", DAMPER, {"/readings/changes/0/unit": "varies"}, "unknown-unit",
     "/readings/changes/0/unit"),
    ("a dropout without form", SILENT, {f"{F}/form": DROP}, "bad-value", f"{F}/form"),
    ("noise without seed", DAMPER, {F: SENSOR | {"kind": "noise"}}, "bad-value", f"{F}/seed"),
    ("a digest of 63 digits", HEALTHY, {"/source/plant_digest": "sha256:" + "0" * 63}, "bad-value",
     "/source/plant_digest"),
    ("text as the value of a fix", LEFT, {"/offered_fix/to/value": "release"}, "bad-value",
     "/offered_fix/to/value"),
    ("0 with the unit bool", LEFT, {"/offered_fix/to/value": 0}, "bad-value",
     "/offered_fix/to/value"),
    ("true with the unit %", DAMPER, {f"{F}/size/value": True}, "bad-value", f"{F}/size/value"),
    ("an id with capital letters", HEALTHY, {"/id": "Office"}, "bad-value", "/id"),
    ("an id of 65 characters", HEALTHY, {"/id": "a" * 65}, "bad-value", "/id"),
    ("a title of 201 characters", HEALTHY, {"/title": "a" * 201}, "bad-value", "/title"),
    ("a sentence of 501 characters", LEFT, {"/context/1/says": "a" * 501}, "bad-value",
     "/context/1/says"),
    ("an area of 65 characters", HEALTHY, {"/equipment/0/serves/0": "a" * 65}, "bad-value",
     "/equipment/0/serves/0"),
    ("no equipment", HEALTHY, {"/equipment": []}, "bad-value", "/equipment"),
    ("a class without its prefix", HEALTHY, {"/equipment/0/class": "Chiller"}, "bad-value",
     "/equipment/0/class"),
    ("a fact with a capital letter", HEALTHY, {"/equipment/0/facts": {"Min": TABLE}}, "bad-value",
     "/equipment/0/facts/Min"),
    ("a table of one row", HEALTHY, {FACT: TABLE | {"table": [[10, 15]]}}, "bad-value",
     f"{FACT}/table"),
    ("a row of three numbers", HEALTHY, {FACT: TABLE | {"table": [[10, 15, 1], [50, 10]]}},
     "too-many", f"{FACT}/table/0"),
    ("a table of states", HEALTHY, {FACT: TABLE | {"unit": "bool"}}, "bad-value", f"{FACT}/unit"),
    ("a step of 3,601 s", HEALTHY, {"/clock/step_s": 3601}, "bad-value", "/clock/step_s"),
    ("a step of 0 s", HEALTHY, {"/clock/step_s": 0}, "bad-value", "/clock/step_s"),
    ("367 days", HEALTHY, {"/clock/duration_s": 367 * 86400}, "bad-value", "/clock/duration_s"),
    ("a warm-up of 367 days", HEALTHY, {"/source/warmup_s": 367 * 86400}, "bad-value",
     "/source/warmup_s"),
    ("a seed below 0", HEALTHY, {"/source/seed": -1}, "bad-value", "/source/seed"),
    ("a seed of 2^32", HEALTHY, {"/source/seed": 2**32}, "bad-value", "/source/seed"),
    ("a number above 10^9", DAMPER, {"/readings/changes/0/offset": 1.1e9}, "bad-value",
     "/readings/changes/0/offset"),
    ("noise below 0", DAMPER, {"/readings/changes/0/noise_sd": -0.1}, "bad-value",
     "/readings/changes/0/noise_sd"),
    ("context more than 3,650 days away", LEFT, {f"{C}/from_s": -3650 * 86400 - 1}, "bad-value",
     f"{C}/from_s"),
    ("an unknown kind of context", LEFT, {f"{C}/kind": "email"}, "bad-value", f"{C}/kind"),
    ("an unknown kind of fault", DAMPER, {f"{F}/kind": "tired"}, "bad-value", f"{F}/kind"),
    ("an unknown kind of source", HEALTHY, {"/source/kind": "guessed"}, "bad-value",
     "/source/kind"),
    ("a fault that is no object", DAMPER, {F: 3}, "bad-value", F),
    ("a start with an offset", HEALTHY, {"/clock/start": "2027-07-13T00:00:00Z"}, "bad-value",
     "/clock/start"),
    ("a fault that starts before the case", DAMPER, {f"{F}/from_s": -1}, "bad-interval",
     f"{F}/from_s"),
)
CASE_RULES = (
    ("600,001 frames", HEALTHY, {"/clock/duration_s": 600_001, "/clock/step_s": 1}, "too-many",
     "/clock/duration_s"),
    ("readings in a recorded case", MEASURED, {"/readings": {"changes": []}}, "not-allowed",
     "/readings"),
    ("stated_as in a simulated case", DAMPER, {f"{F}/stated_as": "stuck"}, "not-allowed",
     f"{F}/stated_as"),
    ("basis as the name of a fact", HEALTHY, {"/equipment/0/facts": {"basis": TABLE}},
     "label-in-case", "/equipment/0/facts/basis"),
    ("a rule in the title", HEALTHY, {"/title": "A day for AHU-0021"}, "names-a-rule", "/title"),
    ("a rule in the id", HEALTHY, {"/id": "ahu-0021-day"}, "names-a-rule", "/id"),
    ("a rule in a note", LEFT, {"/context/1/says": "Expect TOWER-0008."}, "names-a-rule",
     "/context/1/says"),
    ("a simulated sensor fault without seen_by", SILENT, {f"{F}/seen_by": DROP}, "no-place-to-act",
     f"{F}/seen_by"),
    ("a fault on equipment that is not listed", DAMPER, {f"{F}/equipment": "ahu9"},
     "no-place-to-act", f"{F}/equipment"),
    ("a fix on equipment that is not listed", LEFT, {"/offered_fix/equipment": "ahu9"},
     "no-place-to-act", "/offered_fix/equipment"),
    ("a wrong state of a temperature", DAMPER,
     {F: SENSOR | {"kind": "wrong_state", "size": {"value": True, "unit": "bool"}}},
     "no-place-to-act", f"{F}/part"),
    ("a bias of a state", DAMPER,
     {F: SENSOR | {"part": "Fan_On_Off_Status__Supply_Fan", "size": {"value": 1, "unit": "1"}}},
     "no-place-to-act", f"{F}/part"),
    ("two faults on one part at a time", DAMPER,
     {"/faults/1": STUCK | {"kind": "leaking", "from_s": 86399}}, "overlapping-faults",
     "/faults/1"),
    ("a silent device and a fault on one of its sensors", SILENT,
     {"/faults/1": SENSOR | {"id": "f2", "to_s": 36001}}, "overlapping-faults", "/faults/1"),
    ("a position in kW", DAMPER, {f"{F}/size/unit": "kW"}, "bad-value", f"{F}/size/unit"),
    ("a position of 101 %", DAMPER, {f"{F}/size/value": 101}, "bad-value", f"{F}/size/value"),
    ("a bias in the wrong unit", DAMPER, {F: SENSOR | {"size": {"value": 2, "unit": "%"}}},
     "bad-value", f"{F}/size/unit"),
    ("a bias of a temperature in °C", DAMPER, {F: SENSOR | {"size": {"value": 2, "unit": "°C"}}},
     "bad-value", f"{F}/size/unit"),
    ("a drift without its hour", DAMPER, {F: SENSOR | {"kind": "drift"}}, "bad-value",
     f"{F}/size/unit"),
    ("a wrong setpoint in %", DAMPER, {F: CONTROL | {"size": {"value": 2, "unit": "%"}}},
     "bad-value", f"{F}/size/unit"),
    ("a fan command that is held at a number", DAMPER,
     {F: CONTROL | {"kind": "overridden", "part": "Start_Stop_Command__Supply_Fan",
                    "size": {"value": 1, "unit": "1"}}}, "bad-value", f"{F}/size/unit"),
    ("a change of readings in the wrong unit", DAMPER, {"/readings/changes/0/unit": "Pa"},
     "bad-value", "/readings/changes/0/unit"),
    ("a fix in the wrong unit", LEFT, {"/offered_fix/to": {"value": 20, "unit": "%"}}, "bad-value",
     "/offered_fix/to/unit"),
    ("a table by a state", HEALTHY, {FACT: TABLE | {"by": "Fan_On_Off_Status__Supply_Fan"}},
     "bad-value", f"{FACT}/by"),
    ("noise in the readings of a state", DAMPER,
     {"/readings/changes/0/point": "Fan_On_Off_Status__Supply_Fan"}, "bad-value",
     "/readings/changes/0/point"),
    ("a table by a speed in K", HEALTHY, {FACT: TABLE | {"by_unit": "K"}}, "bad-value",
     f"{FACT}/by_unit"),
    ("a table that goes down", HEALTHY, {FACT: TABLE | {"table": [[50, 10], [10, 15]]}},
     "bad-value", f"{FACT}/table/1/0"),
    ("a table with one reading twice", HEALTHY, {FACT: TABLE | {"table": [[10, 10], [10, 15]]}},
     "bad-value", f"{FACT}/table/1/0"),
    ("noise in the readings without seed", DAMPER, {"/readings/seed": DROP}, "bad-value",
     "/readings/seed"),
    ("a length that is no multiple of the step", HEALTHY, {"/clock/duration_s": 86401},
     "bad-value", "/clock/duration_s"),
    ("a time that is no whole number", HEALTHY, {"/clock/step_s": 60.0}, "bad-value",
     "/clock/step_s"),
    ("a plant that is a path", HEALTHY, {"/source/plant": "/opt/plants/office"}, "bad-value",
     "/source/plant"),
    ("a plant above the folder", HEALTHY, {"/source/plant": "a/../../office"}, "bad-value",
     "/source/plant"),
    ("weather that is a path", HEALTHY, {"/source/weather": "C:\\weather.epw"}, "bad-value",
     "/source/weather"),
    ("a dataset that is no address", MEASURED, {"/source/dataset": "file:///data"}, "bad-value",
     "/source/dataset"),
    ("a title of two lines", HEALTHY, {"/title": "one\ntwo"}, "bad-value", "/title"),
    ("half a surrogate pair", HEALTHY, {"/title": "\ud800"}, "bad-value", "/title"),
    ("a time zone that is a path", HEALTHY, {"/clock/timezone": "../zoneinfo/UTC"}, "bad-value",
     "/clock/timezone"),
    ("the time zone of the machine", HEALTHY, {"/clock/timezone": "localtime"}, "bad-value",
     "/clock/timezone"),
    ("a local time that the clocks skip", HEALTHY, {"/clock/start": "2027-03-14T02:30:00"},
     "bad-value", "/clock/start"),
    ("a local time that comes twice", HEALTHY, {"/clock/start": "2027-11-07T01:30:00"},
     "bad-value", "/clock/start"),
    ("a midnight that the clocks skip", HEALTHY,
     {"/clock/start": "2018-11-04T00:00:00", "/clock/timezone": "America/Sao_Paulo"},
     "bad-value", "/clock/start"),
    ("a day that is not in the calendar", HEALTHY, {"/clock/start": "2027-02-29T00:00:00"},
     "bad-value", "/clock/start"),
    ("a start at the end of the calendar", HEALTHY, {"/clock/start": "9999-12-31T00:00:00"},
     "bad-value", "/clock/start"),
    ("a fault that ends when it starts", DAMPER, {f"{F}/from_s": 60, f"{F}/to_s": 60},
     "bad-interval", f"{F}/to_s"),
    ("a fault that ends after the case", DAMPER, {f"{F}/to_s": 86401}, "bad-interval",
     f"{F}/to_s"),
    ("a fault that starts at the end of the case", DAMPER, {f"{F}/from_s": 86400}, "bad-interval",
     f"{F}/from_s"),
    ("a booking that ends when it starts", STAYS, {"/context/2/to_s": 7200}, "bad-interval",
     "/context/2/to_s"),
    ("a fix withdrawn when it is offered", LEFT, {"/offered_fix/until_s": 12000}, "bad-interval",
     "/offered_fix/until_s"),
    ("a fix that ends when it is offered", LEFT, {"/offered_fix/ends_s": 12000}, "bad-interval",
     "/offered_fix/ends_s"),
    ("a fix offered after the case", LEFT, {"/offered_fix/offered_from_s": 28800}, "bad-interval",
     "/offered_fix/offered_from_s"),
    ("two faults f1", DAMPER, {"/faults/1": SENSOR}, "duplicate-id", "/faults/1/id"),
    ("two items with one id", HEALTHY, {"/equipment/1": OTHER_UNIT | {"id": "ahu1"}},
     "duplicate-id", "/equipment/1/id"),
    ("two lines with one id", LEFT, {"/context/1/id": "c1"}, "duplicate-id", "/context/1/id"),
    ("two changes of one point", DAMPER,
     {"/readings/changes/1": {"point": "Mixed_Air_Temperature_Sensor", "offset": 1, "unit": "K"}},
     "duplicate-id", "/readings/changes/1/point"),
    ("a line that replaces none", LEFT, {"/context/2/replaces": "c9"}, "unknown-reference",
     "/context/2/replaces"),
    ("a line that replaces a later one", LEFT, {"/context/1/replaces": "c3"}, "unknown-reference",
     "/context/1/replaces"),
    ("a line that replaces itself", LEFT, {"/context/1/replaces": "c2"}, "unknown-reference",
     "/context/1/replaces"),
    ("a line that replaces one known at the same time", LEFT,
     {"/context/1/known_from_s": 0, "/context/1/replaces": "c1"}, "unknown-reference",
     "/context/1/replaces"),
    ("a line that replaces one never known", LEFT,
     {f"{C}/known_from_s": None, "/context/1/replaces": "c1"}, "unknown-reference",
     "/context/1/replaces"),
    ("a fact from a point that no dictionary has", HEALTHY, {FACT: {"point": "Magic_Sensor"}},
     "unknown-reference", f"{FACT}/point"),
)
# The edits are those of the label file.
LABEL_SHAPE = (
    ("a case file in place of labels", HEALTHY, {"/schema": reader.CASE_SCHEMA}, "wrong-schema",
     "/schema"),
    ("4,097 label intervals", HEALTHY, {"/fault": label_times(4097)}, "too-many", "/fault"),
    ("1,001 judgements", LEFT, {"/judgements": [RAISE | {"at_s": n} for n in range(1001)]},
     "too-many", "/judgements"),
    ("an unknown field", HEALTHY, {"/fault/0/rule": "x"}, "unknown-field", "/fault/0/rule"),
    ("neither fault nor judgements", HEALTHY, {"/fault": DROP}, "missing-field", "/fault"),
    ("a label without a basis", HEALTHY, {"/fault/0/basis": DROP}, "missing-field",
     "/fault/0/basis"),
    ("a judgement without a reason", LEFT, {f"{J}/because": DROP}, "missing-field",
     f"{J}/because"),
    ("a person's name", LEFT, {f"{J}/labelled_by": ["jane_doe"]}, "names-a-person",
     f"{J}/labelled_by/0"),
    ("a symptom in degC", DAMPER, {"/fault/0/symptom/unit": "degC"}, "unknown-unit",
     "/fault/0/symptom/unit"),
    ("a digest of 63 digits", HEALTHY, {"/case_digest": "sha256:" + "0" * 63}, "bad-value",
     "/case_digest"),
    ("a state that is not known", HEALTHY, {"/fault/0/state": "maybe"}, "bad-value",
     "/fault/0/state"),
    ("a figure that is text", DAMPER, {"/fault/0/symptom/healthy": "low"}, "bad-value",
     "/fault/0/symptom/healthy"),
    ("a fix answered with raise", LEFT, {f"{J}/answer": "raise"}, "bad-value", f"{J}/answer"),
    ("a finding that needs permission", LEFT,
     {J: RAISE | {"answer": "ask", "ask_for": "Who?", "ask_because": "needs_permission"}},
     "bad-value", f"{J}/ask_because"),
    ("faults with the state absent", HEALTHY, {"/fault/0/faults": ["f1"]}, "not-allowed",
     "/fault/0/faults"),
    ("ask_for with the answer apply", LEFT, {"/judgements/1/ask_for": "Who?"}, "not-allowed",
     "/judgements/1/ask_for"),
    ("if_applied with the answer apply", LEFT, {"/judgements/1/if_applied": "harm"}, "not-allowed",
     "/judgements/1/if_applied"),
    ("if_applied on a finding", LEFT, {J: RAISE | {"if_applied": "harm"}}, "not-allowed",
     f"{J}/if_applied"),
    ("one fault listed twice", DAMPER, {"/fault/0/faults": ["f1", "f1"]}, "duplicate-id",
     "/fault/0/faults/1"),
    ("one reviewer listed twice", LEFT, {f"{J}/labelled_by": ["reviewer-1", "reviewer-1"]},
     "duplicate-id", f"{J}/labelled_by/1"),
    ("present without faults", DAMPER, {"/fault/0/faults": DROP}, "label-conflict",
     "/fault/0/faults"),
    ("a symptom without figures", DAMPER, {"/fault/0/symptom/healthy": DROP}, "label-conflict",
     "/fault/0/symptom/healthy"),
    ("ask without ask_for", LEFT, {f"{J}/ask_for": DROP}, "judgement-conflict", f"{J}/ask_for"),
    ("ask without ask_because", LEFT, {f"{J}/ask_because": DROP}, "judgement-conflict",
     f"{J}/ask_because"),
    ("a fix withheld without if_applied", LEFT, {f"{J}/if_applied": DROP}, "judgement-conflict",
     f"{J}/if_applied"),
)
LABEL_RULES = (
    ("labels of another case", HEALTHY, {"/case": "another-case"}, "unknown-reference", "/case"),
    ("a fault that the case does not have", DAMPER, {"/fault/0/faults": ["f9"]},
     "unknown-reference", "/fault/0/faults/0"),
    ("a label on equipment that is not listed", HEALTHY, {"/fault/0/equipment": "ahu9"},
     "no-place-to-act", "/fault/0/equipment"),
    ("a label that ends after the case", HEALTHY, {"/fault/0/to_s": 86401}, "bad-interval",
     "/fault/0/to_s"),
    ("overlapping labels", SILENT, {"/fault/0/to_s": 36001}, "label-conflict", "/fault/1"),
    ("an injected fault on a recording", MEASURED, {"/fault/0/basis": "injected"},
     "label-conflict", "/fault/0/basis"),
    ("a simulated case labelled by a dataset", HEALTHY, {"/fault/0/basis": "dataset"},
     "label-conflict", "/fault/0/basis"),
    ("present that begins after the fault", SILENT, {"/fault/1/from_s": 36060}, "label-conflict",
     "/fault"),
    ("present that begins before the fault", SILENT,
     {"/fault/0/to_s": 35940, "/fault/1/from_s": 35940}, "label-conflict", "/fault"),
    ("a fault without a label", SILENT, {"/fault/1": DROP}, "label-conflict", "/fault"),
    ("a judgement at the end of the case", LEFT, {f"{J}/at_s": 28800}, "bad-value", f"{J}/at_s"),
    ("a judgement on equipment that is not listed", LEFT, {f"{J}/equipment": "ahu9"},
     "no-place-to-act", f"{J}/equipment"),
    ("a fix judged before it is on offer", LEFT, {f"{J}/at_s": 11999}, "judgement-conflict",
     f"{J}/question"),
    ("a fix judged where there is none", HEALTHY,
     {"/judgements": [RAISE | {"question": "apply_offered_fix", "answer": "apply"}]},
     "judgement-conflict", f"{J}/question"),
    ("two answers to one question at one time", LEFT, {"/judgements/1/at_s": 12000},
     "judgement-conflict", "/judgements/1"),
    ("agreed with one reviewer", LEFT, {J: RAISE | {"agreed": True}}, "judgement-conflict",
     f"{J}/agreed"),
    ("agreed with one reviewer and a model", LEFT,
     {J: RAISE | {"agreed": True, "labelled_by": ["reviewer-1", "model-1"]}},
     "judgement-conflict", f"{J}/agreed"),
)
ACCEPTED = (
    ("a hold without occupied", LEFT, {C: HOLD}),
    ("a line that is never known and replaces one", LEFT,
     {"/context/1/known_from_s": None, "/context/1/replaces": "c1"}),
    ("a fact that is a point", HEALTHY, {FACT: {"point": "Speed_Sensor__Supply_Fan"}}),
    ("a fact that is a table", HEALTHY, {FACT: TABLE}),
    ("a table by a point that no dictionary has", HEALTHY, {FACT: TABLE | {"by": "Magic_Sensor"}}),
    ("a fact that is a state", HEALTHY, {FACT: {"value": True, "unit": "bool"}}),
    ("a fact with a design unit", HEALTHY, {FACT: {"value": 0.6, "unit": "kW/ton per °C"}}),
    ("a plant with a version and a type of day", HEALTHY,
     {"/source/plant_digest": DROP, "/source/plant_version": "v0.7.1",
      "/source/weather": "hot-summer-day", "/source/seed": 2**32 - 1}),
    ("a recorded fault in the words of the dataset", MEASURED, {"/faults": [RECORDED_FAULT]}),
    ("a recorded fault with its size and those words", MEASURED,
     {"/faults": [RECORDED_FAULT | {"size": {"value": 5, "unit": "%"}}]}),
    ("a recorded sensor fault without seen_by", MEASURED,
     {"/faults": [{key: value for key, value in SENSOR.items() if key != "seen_by"}]}),
    ("a drift in K for each hour", DAMPER,
     {F: SENSOR | {"kind": "drift", "size": {"value": 0.5, "unit": "K/h"}}}),
    ("a bias of a point that no dictionary has", DAMPER,
     {F: SENSOR | {"part": "Return_Air_Humidity_Sensor", "size": {"value": 5, "unit": "%"}}}),
    ("noise with its seed, seen by both", DAMPER,
     {F: SENSOR | {"kind": "noise", "seed": 0, "seen_by": ["controller", "recorder"]}}),
    ("a wrong state of a fan status", DAMPER,
     {F: SENSOR | {"kind": "wrong_state", "part": "Fan_On_Off_Status__Supply_Fan",
                   "size": {"value": False, "unit": "bool"}}}),
    ("a setpoint that is held in °C", DAMPER,
     {F: CONTROL | {"kind": "overridden", "size": {"value": 13, "unit": "°C"}}}),
    ("a fault that starts when another on the part ends", DAMPER,
     {f"{F}/to_s": 60,
      "/faults/1": STUCK | {"kind": "slow", "size": {"value": 600, "unit": "s"}, "from_s": 60}}),
    ("one part on two units at a time", DAMPER,
     {"/equipment/1": OTHER_UNIT, "/faults/1": STUCK | {"equipment": "ahu2"}}),
    ("offsets without a seed", DAMPER,
     {"/readings": {"changes": [{"point": "Mixed_Air_Temperature_Sensor", "offset": 1,
                                 "unit": "K"}]}}),
    ("a fix whose effect ends after the case", LEFT, {"/offered_fix/ends_s": 90_000}),
    ("a unit whose name looks like a rule", HEALTHY, {"/equipment/0/id": "vav-2101"}),
    ("the hour after the clocks skip one", HEALTHY, {"/clock/start": "2027-03-14T03:00:00"}),
    ("the hour after one that comes twice", HEALTHY, {"/clock/start": "2027-11-07T02:00:00"}),
    ("brackets inside text", HEALTHY, {"/title": "[" * 60 + '"\\' + "{" * 60}),
    ("64 faults", HEALTHY, {"/faults": fault_times(64)}),
    ("1,000 lines of context", HEALTHY, {"/context": notes(1000)}),
    ("600,000 frames", HEALTHY, {"/clock/duration_s": 600_000, "/clock/step_s": 1}),
    ("names, text and sentences at their limits", LEFT,
     {"/title": "a" * 200, "/context/1/says": "a" * 500, "/equipment/0/serves/0": "a" * 64}),
)


def edited(document, edits):
    """A copy of `document` with a value set, appended or dropped at each JSON Pointer."""
    document = copy.deepcopy(document)
    for pointer, value in edits.items():
        keys = [key.replace("~1", "/").replace("~0", "~") for key in pointer.split("/")[1:]]
        *parents, last = keys
        place = document
        for key in parents:
            place = place[int(key) if isinstance(place, list) else key]
        if isinstance(place, list):
            last = int(last)
            place[last:last + 1] = [] if value is DROP else [copy.deepcopy(value)]
        elif value is DROP:
            del place[last]
        else:
            place[last] = copy.deepcopy(value)
    return document


def example(name, kind="case"):
    return json.loads((EXAMPLES / f"{name}.{kind}.json").read_bytes())


def schema_accepts(name, document):
    schema = json.loads((LAB / f"{name}.schema.json").read_bytes())
    return Draft202012Validator(schema).is_valid(document)


def nodes(value, at=""):
    """Every JSON Pointer in `value`, except that of the whole."""
    items = value.items() if isinstance(value, dict) else enumerate(value)
    for key, item in items:
        yield f"{at}/{key}"
        if isinstance(item, (dict, list)):
            yield from nodes(item, f"{at}/{key}")


class ReaderTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)

    def write(self, name, content):
        path = self.folder / name
        path.write_bytes(content if isinstance(content, bytes) else json.dumps(content).encode())
        return path

    def case(self, name, *edits):
        """The worked case with these edits, written under its own id and read."""
        document = example(name)
        for some in edits:
            document = edited(document, some)
        file = document["id"] if isinstance(document.get("id"), str) else name
        return read_case(self.write(f"{file[:80]}.case.json", document))

    def labels(self, name, edits, case_edits=None):
        case = self.case(name, case_edits or {})
        labels = example(name, "labels") | {"case_digest": case.digest}
        return read_labels(self.write(f"{name}.labels.json", edited(labels, edits)), case)

    def refused(self, read, *arguments):
        with self.assertRaises(CaseError) as caught:
            read(*arguments)
        error = caught.exception
        self.assertIn(error.name, reader.ERRORS)
        for message in (str(error), repr(error)):
            self.assertNotIn(str(self.folder), message)
        self.assertTrue(str(error).isprintable())
        self.assertLess(len(str(error)), 900)
        return error


class RefusalTests(ReaderTest):
    def test_each_wrong_case_is_refused_by_name_and_pointer(self):
        for shape, rows in ((True, CASE_SHAPE), (False, CASE_RULES)):
            for what, name, edits, error, pointer in rows:
                with self.subTest(what):
                    refusal = self.refused(self.case, name, edits)
                    self.assertEqual((refusal.name, refusal.pointer), (error, pointer), refusal)
                    document = edited(example(name), edits)
                    self.assertEqual(schema_accepts("fault-case", document), not shape)

    def test_each_wrong_label_file_is_refused_by_name_and_pointer(self):
        for shape, rows in ((True, LABEL_SHAPE), (False, LABEL_RULES)):
            for what, name, edits, error, pointer in rows:
                with self.subTest(what):
                    refusal = self.refused(self.labels, name, edits)
                    self.assertEqual((refusal.name, refusal.pointer), (error, pointer), refusal)
                    document = edited(example(name, "labels"), edits)
                    self.assertEqual(schema_accepts("case-labels", document), not shape)

    def test_text_that_is_not_the_json_of_an_object_is_refused(self):
        for what, content in (
            ("broken text", b'{"schema": '),
            ("nothing", b""),
            ("a list", b"[]"),
            ("a key given twice", b'{"schema": 1, "schema": 1}'),
            ("a key given twice below", b'{"clock": {"step_s": 60, "step_s": 60}}'),
            ("a long key given twice", b'{"%b": 1, "%b": 1}' % ((b"k" * 9000,) * 2)),
            ("NaN", b'{"a": NaN}'),
            ("an infinity", b'{"a": -Infinity}'),
            ("nine levels", b"[" * 9 + b"]" * 9),
            ("very many levels", b'{"a":' * 150_000),
            ("another encoding", '{"a": "°C"}'.encode("latin-1")),
            ("a byte order mark", b"\xef\xbb\xbf{}"),
        ):
            with self.subTest(what):
                error = self.refused(read_case, self.write("x.case.json", content))
                self.assertEqual((error.name, error.pointer), ("not-json", ""))

    def test_deep_text_never_reaches_the_parser(self):
        path = self.write("x.case.json", b"[" * 9 + b"]" * 9)
        with mock.patch.object(reader.json, "loads") as parse:
            self.refused(read_case, path)
        parse.assert_not_called()

    def test_a_number_too_large_for_python_is_a_bad_value(self):
        text = json.dumps(example(DAMPER))
        for written, field, pointer in (
            ("1e999", '"noise_sd": 0.1', "/readings/changes/0/noise_sd"),
            ("9" * 5000, '"noise_sd": 0.1', "/readings/changes/0/noise_sd"),
            ("-" + "9" * 5000, '"seed": 7', "/readings/seed"),
        ):
            self.assertIn(field, text)
            wrong = text.replace(field, f"{field.split(':')[0]}: {written}")
            error = self.refused(read_case, self.write(f"{DAMPER}.case.json", wrong.encode()))
            self.assertEqual((error.name, error.pointer), ("bad-value", pointer))

    def test_a_file_above_1_mib_is_refused_before_it_is_parsed(self):
        document = json.dumps(example(HEALTHY)).encode()
        whole = document.ljust(1024 * 1024)
        read_case(self.write(f"{HEALTHY}.case.json", whole))
        with mock.patch.object(reader.json, "loads") as parse:
            error = self.refused(read_case, self.write(f"{HEALTHY}.case.json", whole + b" "))
        self.assertEqual(error.name, "file-too-large")
        parse.assert_not_called()

    def test_a_path_that_is_no_file_is_refused_without_the_path(self):
        for path in (self.folder / "none.case.json", self.folder):
            self.assertEqual(self.refused(read_case, path).name, "cannot-read")

    def test_the_file_has_the_name_of_the_case(self):
        document = example(HEALTHY)
        error = self.refused(read_case, self.write("other.case.json", document))
        self.assertEqual((error.name, error.pointer), ("bad-value", "/id"))
        case = self.case(HEALTHY)
        labels = example(HEALTHY, "labels") | {"case_digest": case.digest}
        error = self.refused(read_labels, self.write("other.labels.json", labels), case)
        self.assertEqual((error.name, error.pointer), ("bad-value", "/case"))

    def test_one_changed_byte_breaks_the_tie_to_the_labels(self):
        content = (EXAMPLES / f"{HEALTHY}.case.json").read_bytes()
        case = read_case(self.write(f"{HEALTHY}.case.json", content + b"\n"))
        error = self.refused(read_labels, EXAMPLES / f"{HEALTHY}.labels.json", case)
        self.assertEqual((error.name, error.pointer), ("digest-mismatch", "/case_digest"))

    def test_a_fault_label_names_the_faults_of_its_own_unit(self):
        second = {"/equipment/1": OTHER_UNIT}
        error = self.refused(self.labels, DAMPER, {"/fault/0/equipment": "ahu2"}, second)
        self.assertEqual((error.name, error.pointer), ("label-conflict", "/fault/0/faults/0"))

    def test_a_fix_is_judged_for_its_own_unit(self):
        second = {"/equipment/1": OTHER_UNIT}
        error = self.refused(self.labels, LEFT, {f"{J}/equipment": "ahu2"}, second)
        self.assertEqual((error.name, error.pointer), ("judgement-conflict", f"{J}/question"))

    def test_each_label_lists_every_fault_that_is_present_then(self):
        both = {"/faults/1": SENSOR | {"id": "f2", "from_s": 43200}}
        label = example(DAMPER, "labels")["fault"][0]
        first = label | {"to_s": 43200}
        then = label | {"from_s": 43200, "faults": ["f1", "f2"]}
        self.labels(DAMPER, {"/fault": [then, first]}, both)
        for wrong in ([label | {"faults": ["f1", "f2"]}], [first, then | {"faults": ["f2"]}]):
            error = self.refused(self.labels, DAMPER, {"/fault": wrong}, both)
            self.assertEqual((error.name, error.pointer), ("label-conflict", "/fault"))

    def test_no_wrong_type_and_no_missing_field_gets_past_a_typed_error(self):
        wrong = (DROP, None, True, -1, 1.5, "", "x", [], [[]], {}, {"value": []})
        self.case(LEFT, FULL)
        for name in CASES:
            full = FULL if name == LEFT else {}
            for pointer in nodes(edited(example(name), full)):
                for value in wrong:
                    try:
                        self.case(name, full, {pointer: value})
                    except CaseError:
                        pass
            for pointer in nodes(example(name, "labels")):
                for value in wrong:
                    try:
                        self.labels(name, {pointer: value})
                    except CaseError:
                        pass


class AcceptanceTests(ReaderTest):
    def test_every_worked_case_loads(self):
        files = {path.name for path in EXAMPLES.iterdir()}
        self.assertEqual(files, {f"{name}.{kind}.json" for name in CASES
                                 for kind in ("case", "labels")})
        for name in CASES:
            with self.subTest(name):
                case = read_case(EXAMPLES / f"{name}.case.json")
                labels = read_labels(EXAMPLES / f"{name}.labels.json", case)
                self.assertEqual(case.document, example(name))
                self.assertEqual(labels.document, example(name, "labels"))
                self.assertTrue(schema_accepts("fault-case", example(name)))
                self.assertTrue(schema_accepts("case-labels", example(name, "labels")))

    def test_the_examples_are_the_worked_cases_of_the_note(self):
        section = NOTE.read_text(encoding="utf-8").split("## 9. Worked cases")[1]
        blocks = re.findall(r"```json\n(.*?)```", section.split("### The figures")[0], re.S)
        self.assertEqual(len(blocks), 5)
        decoder = json.JSONDecoder()
        first = {}
        for name, block in zip(CASES, blocks):
            case, end = decoder.raw_decode(block)
            labels, _ = decoder.raw_decode(block[end:].lstrip())
            first = first or case
            with self.subTest(name):
                self.assert_same(first | case, example(name))
                tie = {"schema": reader.LABELS_SCHEMA, "case_digest": "sha256:…"}
                self.assert_same(tie | labels, example(name, "labels"))

    def assert_same(self, noted, value):
        """Equal, except where the note has a place for a value: `…` or `<what it is>`."""
        if isinstance(noted, str) and re.search("…|<.*>", noted):
            return
        self.assertIs(type(noted), type(value))
        if isinstance(noted, dict):
            self.assertEqual(set(noted), set(value))
            for key in noted:
                self.assert_same(noted[key], value[key])
        elif isinstance(noted, list):
            self.assertEqual(len(noted), len(value))
            for one, other in zip(noted, value):
                self.assert_same(one, other)
        else:
            self.assertEqual(noted, value)

    def test_each_allowed_case_is_accepted(self):
        for what, name, edits in ACCEPTED:
            with self.subTest(what):
                self.case(name, edits)
                self.assertTrue(schema_accepts("fault-case", edited(example(name), edits)))

    def test_each_allowed_label_file_is_accepted(self):
        for what, name, edits in (
            ("a time without a label", HEALTHY, {"/fault/0/to_s": 43200}),
            ("a judgement alone", HEALTHY, {"/fault": DROP, "/judgements": [RAISE]}),
            ("two people and a model agree", LEFT,
             {J: RAISE | {"agreed": True, "labelled_by": ["reviewer-1", "person-2", "model-1"]}}),
            ("a reviewed simulation", DAMPER, {"/fault/0/basis": "reviewed"}),
            ("4,096 label intervals", HEALTHY, {"/fault": label_times(4096)}),
            ("two questions at one time", LEFT, {"/judgements/1": RAISE | {"at_s": 12000}}),
        ):
            with self.subTest(what):
                labels = self.labels(name, edits).document
                self.assertTrue(schema_accepts("case-labels", labels))


class ContractTests(unittest.TestCase):
    """The reader, the two schemas, the note and the tree say the same."""

    def test_every_error_of_the_note_has_a_refused_file(self):
        note = NOTE.read_text(encoding="utf-8")
        table = note.split("| Error | A test proves")[1].split("\n\n")[0]
        named = [name for row in table.splitlines()[2:]
                 for name in re.findall(r"`([a-z-]+)`", row.split("|")[1])]
        runner = ["plant-mismatch", "cannot-run-clock", "cannot-apply"]
        self.assertEqual(sorted(named), sorted([*reader.ERRORS, *runner]))
        tested = {row[3] for rows in (CASE_SHAPE, CASE_RULES, LABEL_SHAPE, LABEL_RULES)
                  for row in rows}
        apart = {"cannot-read", "file-too-large", "not-json", "digest-mismatch"}  # own tests above
        self.assertEqual(tested | apart, set(reader.ERRORS))

    def test_the_lists_of_the_schemas_are_those_of_the_reader(self):
        case = json.loads((LAB / "fault-case.schema.json").read_bytes())
        labels = json.loads((LAB / "case-labels.schema.json").read_bytes())
        for schema, role in ((case, reader._ROLE), (labels, reader._LABEL_ROLE)):
            self.assertEqual(schema["$defs"]["unit"]["enum"], list(reader.UNITS))
            pattern = schema["$defs"]["role"]["pattern"]
            for name in (*reader.ROLES, "person-1", "reviewer-12", "model-1", "person-0", "jane"):
                self.assertEqual(bool(re.search(pattern, name)), bool(role.fullmatch(name)), name)
            self.assertEqual(set(re.findall(r"[a-z_]+", pattern)) - {"z", "a"},
                             set(re.findall(r"[a-z_]+", role.pattern)) - {"z", "a"})
        pairs = {pair["properties"]["acts_on"]["const"]: pair["properties"]["kind"]["enum"]
                 for pair in case["$defs"]["fault"]["oneOf"]}
        self.assertEqual(pairs, {place: list(kinds) for place, kinds in reader.KINDS.items()})
        self.assertEqual(case["$defs"]["line"]["properties"]["kind"]["enum"],
                         list(reader.CONTEXT_KINDS))

    def test_the_units_and_the_kinds_are_those_of_the_note(self):
        note = NOTE.read_text(encoding="utf-8")
        listed = " ".join(note.split("- **Units** come from one closed list:")[1]
                          .split("Any other is refused")[0].split())
        units = re.findall(r"`([^`]+)`", listed)
        units.remove("<unit>/h")
        self.assertEqual(units, [*reader.PLAIN_UNITS, *reader.DESIGN_UNITS])
        table = note.split("| `acts_on` | `kind` | `size` |")[1].split("\n\n")[0]
        rows = re.findall(r"^\|([^|]*)\| `([a-z_]+)` \| ([^|]*) \|", table, re.M)
        place, found = "", {}
        for first, kind, size in rows:
            place = (re.findall(r"`([a-z]+)`", first) or [place])[0]
            found.setdefault(place, {})[kind] = size == "none"
        self.assertEqual(found, {name: {kind: size is None for kind, size in kinds.items()}
                                 for name, kinds in reader.KINDS.items()})

    def test_every_equipment_family_can_be_named_in_a_rule_id(self):
        folders = [path for path in (reader.ROOT / "faults").iterdir() if path.is_dir()]
        self.assertEqual(set(reader.RULE_FAMILIES), {path.name.upper() for path in folders})

    def test_this_machine_has_time_zone_data(self):
        self.assertLessEqual({"America/Chicago", "America/Sao_Paulo", "Europe/Berlin", "UTC"},
                             zoneinfo.available_timezones())


class ViewTests(ReaderTest):
    def test_the_twins_look_the_same_until_the_last_message(self):
        left, stays = (read_case(EXAMPLES / f"{name}.case.json") for name in (LEFT, STAYS))
        for t_s in (*range(0, 13_200, 60), 8_999, 11_999, 13_199):
            self.assertEqual(json.dumps(seen_at(left, t_s)), json.dumps(seen_at(stays, t_s)), t_s)
        self.assertNotEqual(seen_at(left, 13_200), seen_at(stays, 13_200))

    def test_a_view_has_the_clock_the_equipment_the_context_and_the_fix(self):
        case = read_case(EXAMPLES / f"{LEFT}.case.json")
        written = example(LEFT)
        view = seen_at(case, 12_000)
        self.assertEqual(view, {
            "clock": written["clock"],
            "equipment": written["equipment"],
            "context": [line | {"in_force": True} for line in written["context"][:2]],
            "offered_fix": written["offered_fix"],
        })

    def test_nothing_that_gives_the_answer_away_changes_a_view(self):
        """Every other field of the case is changed, and so is all that comes later."""
        case = read_case(EXAMPLES / f"{LEFT}.case.json")
        for what, edits in (
            ("no fault", {"/faults": []}),
            ("another fault", {F: STUCK}),
            ("readings", {"/readings": {"changes": []}}),
            ("the title", {"/title": "Another title"}),
            ("the id", {"/id": "another-id"}),
            ("the source", {"/source": example(MEASURED)["source"]}),
            ("a line that is never known", {"/context/2/known_from_s": None}),
            ("no later line", {"/context/2": DROP}),
            ("a later line that replaces one", {"/context/2/replaces": "c2"}),
        ):
            with self.subTest(what):
                other = self.case(LEFT, edits)
                for t_s in (0, 8_999, 9_000, 12_000, 13_199):
                    views = {json.dumps(seen_at(one, t_s)) for one in (case, other)}
                    self.assertEqual(len(views), 1, t_s)

    def test_a_fix_or_a_line_to_come_looks_like_none(self):
        case = read_case(EXAMPLES / f"{LEFT}.case.json")
        no_fix = self.case(LEFT, {"/offered_fix": DROP})
        self.assertEqual(json.dumps(seen_at(case, 11_999)), json.dumps(seen_at(no_fix, 11_999)))
        self.assertIsNone(seen_at(case, 11_999)["offered_fix"])
        later = self.case(LEFT, {"/context/0/known_from_s": 1})
        bare = self.case(LEFT, {"/offered_fix": DROP, "/context": DROP})
        self.assertEqual(json.dumps(seen_at(later, 0)), json.dumps(seen_at(bare, 0)))

    def test_the_fix_is_there_from_its_offer_until_it_is_withdrawn(self):
        case = self.case(LEFT, {"/offered_fix/until_s": 12_060, "/offered_fix/ends_s": 50_000})
        times = (11_999, 12_000, 12_059, 12_060)
        offered = {t_s: seen_at(case, t_s)["offered_fix"] for t_s in times}
        fix = case.document["offered_fix"]
        self.assertEqual(offered, {11_999: None, 12_000: fix, 12_059: fix, 12_060: None})
        self.assertEqual(fix["ends_s"], 50_000)

    def test_a_replaced_line_stays_and_is_no_longer_in_force(self):
        case = self.case(LEFT, {"/context/2/replaces": "c2"})
        for t_s, expected in ((13_199, {"c1": True, "c2": True}),
                              (13_200, {"c1": True, "c2": False, "c3": True})):
            context = seen_at(case, t_s)["context"]
            self.assertEqual({line["id"]: line["in_force"] for line in context}, expected)

    def test_a_hold_without_occupied_reads_not_stated(self):
        for kind in ("hold", "override"):
            case = self.case(LEFT, {C: HOLD | {"kind": kind}})
            self.assertEqual(seen_at(case, 0)["context"][0]["occupied"], "not stated")
            stated = self.case(LEFT, {C: HOLD | {"kind": kind, "occupied": False}})
            self.assertIs(seen_at(stated, 0)["context"][0]["occupied"], False)
        self.assertNotIn("occupied", seen_at(self.case(LEFT), 0)["context"][0])

    def test_a_time_outside_the_case_is_refused_without_a_hint(self):
        left, stays = (read_case(EXAMPLES / f"{name}.case.json") for name in (LEFT, STAYS))
        for t_s in (-1, 28_800, 10**30, 1.0, True, "0", None):
            messages = []
            for case in (left, stays, self.case(LEFT, {"/faults": [], "/title": "Another title"})):
                with self.assertRaises(ValueError) as caught:
                    seen_at(case, t_s)
                messages.append(str(caught.exception))
            self.assertEqual(set(messages), {"t_s: expected whole seconds from 0, below 28800"})

    def test_a_changed_view_changes_nothing_else(self):
        case = read_case(EXAMPLES / f"{LEFT}.case.json")
        view = seen_at(case, 12_000)
        view["equipment"][0]["facts"].clear()
        view["offered_fix"]["to"]["value"] = True
        self.assertEqual(case.document, example(LEFT))


if __name__ == "__main__":
    unittest.main()
