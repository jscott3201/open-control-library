"""The reader of case and label files: what it refuses, what it accepts, and what a view shows.

Each row of the refusal tables edits a worked case at one JSON Pointer and names the error and the
pointer that the reader must give. `SHAPE` has the files that the JSON Schema refuses too, and
`RULES` those that only the reader refuses, so the schemas and the reader cannot drift apart.
"""

import contextlib
import copy
import json
import os
import re
import signal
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
PRESENT = {
    "equipment": "ahu1", "from_s": 0, "to_s": None, "state": "present", "basis": "injected",
    "faults": ["f1"],
}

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
THERMAL = {
    "by": "Thermal_Power_Sensor", "by_unit": "tons", "table": [[0, 1], [500, 2]], "unit": "1",
}
ALL_SILENT = {
    "id": "f2", "equipment": "ahu1", "part": "all_points", "acts_on": "sensor",
    "kind": "dropout", "form": "no_answer", "seen_by": ["recorder"], "from_s": 0, "to_s": None,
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


def units(count):
    return [OTHER_UNIT | {"id": f"ahu{n}"} for n in range(1, count + 1)]


def facts(count):
    return {f"f{n}": {"value": 1, "unit": "1"} for n in range(count)}


def rows(count):
    return [[n, 1] for n in range(count)]


def changes(count):
    return [{"point": f"P{n}", "offset": 1, "unit": "K"} for n in range(count)]


def findings(count):
    return [RAISE | {"at_s": n} for n in range(count)]


def reviewers(count):
    return [f"reviewer-{n}" for n in range(1, count + 1)]


def label_times(count):
    return [{"equipment": "ahu1", "from_s": n, "to_s": n + 1, "state": "unknown",
             "basis": "reviewed"} for n in range(count)]


# (what is refused, the worked case, its edits, the error, the pointer)
CASE_SHAPE = (
    ("another schema", HEALTHY, {"/schema": "ocl/fault-case/v2"}, "wrong-schema", "/schema"),
    ("no schema", HEALTHY, {"/schema": DROP}, "wrong-schema", "/schema"),
    ("65 faults", HEALTHY, {"/faults": fault_times(65)}, "too-many", "/faults"),
    ("65 equipment items", HEALTHY,
     {"/equipment": units(65)}, "too-many", "/equipment"),
    ("expected alarms", HEALTHY, {"/expected_alarms": []}, "unknown-field", "/expected_alarms"),
    ("an unknown field of a fault", DAMPER, {f"{F}/cause": "wear"}, "unknown-field", f"{F}/cause"),
    ("a field name of 65 characters", HEALTHY, {f"/clock/{'k' * 65}": 1}, "unknown-field",
     "/clock"),
    ("a fact name of 65 characters", HEALTHY, {"/equipment/0/facts": {"f" * 65: TABLE}},
     "unknown-field", "/equipment/0/facts"),
    ("an unknown field with a slash", HEALTHY, {"/clock/a~1b~0c": 1}, "unknown-field",
     "/clock/a~1b~0c"),
    ("a line of context without known_from_s", LEFT, {"/context/1/known_from_s": DROP},
     "missing-field", "/context/1/known_from_s"),
    ("a recorded fault with neither size nor stated_as", MEASURED,
     {"/faults": [{k: v for k, v in RECORDED_FAULT.items() if k != "stated_as"}]},
     "missing-field", f"{F}/size"),
    ("a table without its point", HEALTHY, {FACT: {"table": [[10, 15], [50, 10]]}},
     "missing-field", f"{FACT}/by"),
    ("the unit of a point without the point", HEALTHY, {FACT: {"by_unit": "%"}}, "missing-field",
     f"{FACT}/by"),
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
    ("a table beside the point of a fact", HEALTHY,
     {FACT: TABLE | {"point": "Speed_Sensor__Supply_Fan"}}, "not-allowed", f"{FACT}/by"),
    ("a value beside the point of a fact", HEALTHY,
     {FACT: {"value": 15, "point": "Speed_Sensor__Supply_Fan"}}, "not-allowed", f"{FACT}/value"),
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
    ("a point to read by and nothing else", HEALTHY, {FACT: {"by": "Speed_Sensor__Supply_Fan"}},
     "missing-unit", f"{FACT}/by_unit"),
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
    ("one who reads the wrong value listed twice", SILENT,
     {f"{F}/seen_by": ["recorder", "recorder"]}, "duplicate-id", f"{F}/seen_by/1"),
    ("nobody who reads the wrong value", SILENT, {f"{F}/seen_by": []}, "bad-value",
     f"{F}/seen_by"),
    ("a version that is a number", MEASURED, {"/source/version": 2}, "bad-value",
     "/source/version"),
    ("measured as text", MEASURED, {"/source/measured": "yes"}, "bad-value", "/source/measured"),
    ("a file digest without its kind", MEASURED, {"/source/file_digest": "0" * 64}, "bad-value",
     "/source/file_digest"),
    ("a weather digest in capital letters", HEALTHY,
     {"/source/weather_digest": "SHA256:" + "0" * 64}, "bad-value", "/source/weather_digest"),
    ("occupied as a number", LEFT, {C: HOLD | {"occupied": 1}}, "bad-value", f"{C}/occupied"),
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
    ("an unknown kind of context", LEFT, {f"{C}/kind": "email"}, "bad-value", f"{C}/kind"),
    ("an unknown kind of fault", DAMPER, {f"{F}/kind": "tired"}, "bad-value", f"{F}/kind"),
    ("an unknown kind of source", HEALTHY, {"/source/kind": "guessed"}, "bad-value",
     "/source/kind"),
    ("a fault that is no object", DAMPER, {F: 3}, "bad-value", F),
    ("a start with an offset", HEALTHY, {"/clock/start": "2027-07-13T00:00:00Z"}, "bad-value",
     "/clock/start"),
    ("a start without its zeros", HEALTHY, {"/clock/start": "2027-7-13T00:00:00"}, "bad-value",
     "/clock/start"),
    ("a fix offered before the case", LEFT, {"/offered_fix/offered_from_s": -1}, "bad-interval",
     "/offered_fix/offered_from_s"),
    ("a role of 65 characters", LEFT, {"/context/1/by": "person-" + "1" * 58}, "names-a-person",
     "/context/1/by"),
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
    ("a rule as the name of a fact", HEALTHY, {"/equipment/0/facts": {"vfd_0004": TABLE}},
     "names-a-rule", "/equipment/0/facts/vfd_0004"),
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
    ("a fault on a sensor and then a silent device", DAMPER, {F: SENSOR, "/faults/1": ALL_SILENT},
     "overlapping-faults", "/faults/1"),
    ("a position in kW", DAMPER, {f"{F}/size/unit": "kW"}, "bad-value", f"{F}/size/unit"),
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
    ("a change of a temperature in °C", DAMPER, {"/readings/changes/0/unit": "°C"}, "bad-value",
     "/readings/changes/0/unit"),
    ("the thermal power of a chiller in the unit of a boiler", HEALTHY,
     {"/equipment/0/class": "brick:Chiller", FACT: THERMAL | {"by_unit": "kW"}}, "bad-value",
     f"{FACT}/by_unit"),
    ("the thermal power of another item in °C", HEALTHY, {FACT: THERMAL | {"by_unit": "°C"}},
     "bad-value", f"{FACT}/by_unit"),
    ("a unit for each hour on a point of varying unit", DAMPER,
     {F: SENSOR | {"part": "Sensor__primary", "size": {"value": 1, "unit": "kPa/h"}}},
     "bad-value", f"{F}/size/unit"),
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
    ("a start at the beginning of the calendar", HEALTHY, {"/clock/start": "0001-01-01T00:00:00"},
     "bad-value", "/clock/start"),
    ("a start at the end of the calendar", HEALTHY, {"/clock/start": "9999-12-31T00:00:00"},
     "bad-value", "/clock/start"),
    ("a fault that ends when it starts", DAMPER, {f"{F}/from_s": 60, f"{F}/to_s": 60},
     "bad-interval", f"{F}/to_s"),
    ("a fault that ends after the case", DAMPER, {f"{F}/to_s": 86401}, "bad-interval",
     f"{F}/to_s"),
    ("a fault that starts at the end of the case", DAMPER, {f"{F}/from_s": 86400}, "bad-interval",
     f"{F}/from_s"),
    ("a schedule that starts 3,650 days after the start", LEFT,
     {f"{C}/from_s": 3650 * 86400, f"{C}/to_s": None}, "bad-interval", f"{C}/from_s"),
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
    ("a field name of 65 characters", HEALTHY, {f"/fault/0/{'k' * 65}": 1}, "unknown-field",
     "/fault/0"),
    ("a topic that is a list", HEALTHY, {"/topic": ["fan"]}, "bad-value", "/topic"),
    ("visible as text", DAMPER, {"/fault/0/symptom/visible": "yes"}, "bad-value",
     "/fault/0/symptom/visible"),
    ("a measure that is empty", DAMPER, {"/fault/0/symptom/measure": ""}, "bad-value",
     "/fault/0/symptom/measure"),
    ("agreed as text", LEFT, {J: RAISE | {"agreed": "yes"}}, "bad-value", f"{J}/agreed"),
    ("no reviewer", LEFT, {f"{J}/labelled_by": []}, "bad-value", f"{J}/labelled_by"),
    ("if_applied with another word", LEFT, {f"{J}/if_applied": "good"}, "bad-value",
     f"{J}/if_applied"),
    ("a symptom that is a state", DAMPER, {"/fault/0/symptom/unit": "bool"}, "bad-value",
     "/fault/0/symptom/unit"),
    ("65 faults in one label", DAMPER, {"/fault/0/faults": [f"f{n}" for n in range(65)]},
     "too-many", "/fault/0/faults"),
    ("a label that starts before the case", HEALTHY, {"/fault/0/from_s": -1}, "bad-interval",
     "/fault/0/from_s"),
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
    ("a healthy figure that is text", DAMPER, {"/fault/0/symptom/healthy": "low"}, "bad-value",
     "/fault/0/symptom/healthy"),
    ("a faulted figure that is text", DAMPER, {"/fault/0/symptom/faulted": "low"}, "bad-value",
     "/fault/0/symptom/faulted"),
    ("a fix answered with raise", LEFT, {f"{J}/answer": "raise"}, "bad-value", f"{J}/answer"),
    ("a finding that needs permission", LEFT,
     {J: RAISE | {"answer": "ask", "ask_for": "Who?", "ask_because": "needs_permission"}},
     "bad-value", f"{J}/ask_because"),
    ("faults with the state absent", HEALTHY, {"/fault/0/faults": ["f1"]}, "not-allowed",
     "/fault/0/faults"),
    ("a symptom with the state unknown", DAMPER, {"/fault/0/state": "unknown",
     "/fault/0/faults": DROP}, "not-allowed", "/fault/0/symptom"),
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
    ("present with a gap in the time of the fault", DAMPER,
     {"/fault/0/to_s": 600, "/fault/1": PRESENT | {"from_s": 660}}, "label-conflict", "/fault"),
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
    ("the thermal power of a chiller in its unit", HEALTHY,
     {"/equipment/0/class": "brick:Chiller", FACT: THERMAL}),
    ("the thermal power of another item in either unit", HEALTHY,
     {FACT: THERMAL, "/equipment/0/facts/maximum": THERMAL | {"by_unit": "kW"}}),
    ("a bias of a point of varying unit", DAMPER,
     {F: SENSOR | {"part": "Sensor__primary", "size": {"value": 2, "unit": "kPa"}}}),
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
    ("a bias of a point whose dictionary says degC", DAMPER,
     {F: SENSOR | {"part": "Leaving_Chilled_Water_Temperature_Sensor"}}),
    ("a dropout that the controller marks as a fault", SILENT, {f"{F}/form": "fault_flag"}),
    *((f"words in a line of context, {kind}", LEFT,
       {C: HOLD | {"kind": kind, "says": "Words."} | ({"occupied": False} if occupied else {})})
      for kind, occupied in (("schedule", False), ("booking", False), ("hold", False),
                             ("calendar_exception", True), ("override", True))),
    ("a silent device and a stuck damper", SILENT, {"/faults/1": STUCK}),
    ("a stuck damper and a silent device", DAMPER,
     {"/faults/1": ALL_SILENT}),
    ("two sensors that are wrong at a time", DAMPER,
     {F: SENSOR, "/faults/1": SENSOR | {"id": "f2", "part": "Return_Air_Temperature_Sensor"}}),
    ("a fault on the part before that of an earlier entry", DAMPER,
     {f"{F}/from_s": 60, "/faults/1": STUCK | {"to_s": 60}}),
    ("a change of readings that is only noise", DAMPER, {"/readings/changes/0/offset": DROP}),
    ("a fix offered from the start", LEFT, {"/offered_fix/offered_from_s": 0}),
    ("a fix offered in the last second", LEFT, {"/offered_fix/offered_from_s": 28_799}),
    ("a role of 64 characters", LEFT, {"/context/1/by": "person-" + "1" * 57}),
    ("600,000 frames", HEALTHY, {"/clock/duration_s": 600_000, "/clock/step_s": 1}),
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
    ("a fact name of 64 characters", HEALTHY, {"/equipment/0/facts": {"f" * 64: TABLE}}),
    ("64 faults", HEALTHY, {"/faults": fault_times(64)}),
)
DAYS = 86_400
FAR = 3_650 * DAYS
NAMES = ("a" * 64,), ("a" * 65, "", 1)
TEXTS = ("a" * 200,), ("a" * 201, "", 1)
SENTENCES = ("a" * 500,), ("a" * 501, "", 1)
SEEDS = (0, 2**32 - 1), (-1, 2**32, 1.0)
AWAY = (-FAR, FAR), (-FAR - 1, FAR + 1)
LATER = (FAR,), (FAR + 1,)
NUMBERS = (-1e9, 1e9), (-1e9 - 1, 1e9 + 1)
SHARES = (0, 100), (-0.1, 100.1)
FROM_ZERO = (0, 1e9), (-0.1, 1e9 + 1)
# The bounds of the note: a worked case, its edits, a pointer, then the values at the limits, which
# are accepted, and those beyond them, which are refused at that pointer. All with `bad-value`,
# and a list that is too long with `too-many`.
CASE_BOUNDS = (
    (HEALTHY, {}, "/equipment", (units(64),), (units(65),)),
    (HEALTHY, {}, "/equipment/0/serves", (["a"] * 64,), (["a"] * 65,)),
    (HEALTHY, {}, "/equipment/0/facts", (facts(64),), (facts(65),)),
    (HEALTHY, {FACT: TABLE}, f"{FACT}/table", (rows(2), rows(64)), (rows(65),)),
    (DAMPER, {}, "/readings/changes", (changes(256),), (changes(257),)),
    (HEALTHY, {}, "/context", (notes(1000),), (notes(1001),)),
    (HEALTHY, {}, "/id", *NAMES),
    (HEALTHY, {}, "/equipment/0/id", *NAMES),
    (HEALTHY, {}, "/equipment/0/class", ("oco:" + "A" * 60,), ("oco:" + "A" * 61,)),
    (HEALTHY, {}, "/equipment/0/serves/0", *NAMES),
    (HEALTHY, {}, "/source/plant", *NAMES),
    (HEALTHY, {}, "/source/weather", *NAMES),
    (DAMPER, {}, f"{F}/id", *NAMES),
    (DAMPER, {}, f"{F}/part", ("A" * 64,), ("A" * 65,)),
    (DAMPER, {F: SENSOR}, f"{F}/part", ("A" * 64,), ("A" * 65,)),
    (LEFT, {}, f"{C}/area", *NAMES),
    (LEFT, {}, "/context/1/id", *NAMES),
    (LEFT, {}, "/context/1/says", *SENTENCES),
    (HEALTHY, {}, "/title", *TEXTS),
    (HEALTHY, {"/source/plant_digest": DROP}, "/source/plant_version", *TEXTS),
    (MEASURED, {}, "/source/version", *TEXTS),
    (MEASURED, {}, "/source/licence", *TEXTS),
    (MEASURED, {}, "/source/dataset", ("https://" + "a" * 192,), ("https://" + "a" * 193,)),
    (MEASURED, {"/faults": [RECORDED_FAULT]}, f"{F}/stated_as", *TEXTS),
    (HEALTHY, {"/clock/step_s": 3600}, "/clock/duration_s", (3600, 366 * DAYS),
     (0, 366 * DAYS + 3600)),
    (HEALTHY, {"/clock/step_s": 1}, "/clock/duration_s", (1,), (0,)),
    (HEALTHY, {}, "/clock/step_s", (1, 3600), (0, 3601)),
    (HEALTHY, {}, "/source/warmup_s", (0, 366 * DAYS), (-1, 366 * DAYS + 1)),
    (HEALTHY, {}, "/source/seed", *SEEDS),
    (DAMPER, {}, "/readings/seed", *SEEDS),
    (DAMPER, {F: SENSOR | {"kind": "noise"}}, f"{F}/seed", *SEEDS),
    (LEFT, {}, f"{C}/from_s", (-FAR,), (-FAR - 1,)),
    (LEFT, {}, f"{C}/to_s", *LATER),
    (LEFT, {}, "/context/1/known_from_s", *AWAY),
    (LEFT, {}, "/offered_fix/until_s", *LATER),
    (LEFT, {}, "/offered_fix/ends_s", *LATER),
    (HEALTHY, {FACT: {"value": 1, "unit": "1"}}, f"{FACT}/value", *NUMBERS),
    (HEALTHY, {FACT: TABLE}, f"{FACT}/table/0/0", (-1e9,), (-1.1e9,)),
    (HEALTHY, {FACT: TABLE}, f"{FACT}/table/0/1", *NUMBERS),
    (DAMPER, {}, "/readings/changes/0/offset", *NUMBERS),
    (DAMPER, {}, "/readings/changes/0/noise_sd", *FROM_ZERO),
    *((DAMPER, {f"{F}/kind": kind}, f"{F}/size/value", *SHARES)
      for kind in ("stuck", "limited", "leaking")),
    *((DAMPER, {F: STUCK | {"part": "Coil", "acts_on": "component", "kind": kind}},
       f"{F}/size/value", *SHARES) for kind in ("fouled", "lost_capacity")),
    (DAMPER, {F: STUCK | {"kind": "slow", "size": {"value": 1, "unit": "s"}}}, f"{F}/size/value",
     *FROM_ZERO),
    (DAMPER, {F: SENSOR | {"kind": "noise", "seed": 1}}, f"{F}/size/value", *FROM_ZERO),
    (DAMPER, {F: CONTROL | {"kind": "hunting", "size": {"value": 1, "unit": "1"}}},
     f"{F}/size/value", *FROM_ZERO),
    (DAMPER, {F: SENSOR}, f"{F}/size/value", *NUMBERS),
)
LABEL_BOUNDS = (
    (LEFT, {}, "/judgements", (findings(1000),), (findings(1001),)),
    (LEFT, {}, f"{J}/labelled_by", (reviewers(64),), (reviewers(65),)),
    (HEALTHY, {}, "/topic", *NAMES),
    (LEFT, {}, f"{J}/because", *SENTENCES),
    (LEFT, {}, f"{J}/ask_for", *SENTENCES),
    (DAMPER, {}, "/fault/0/symptom/measure", *TEXTS),
    (DAMPER, {}, "/fault/0/symptom/healthy", *NUMBERS),
    (DAMPER, {}, "/fault/0/symptom/faulted", *NUMBERS),
    (LEFT, {J: RAISE}, f"{J}/at_s", (0, 28_799), (-1, 28_800)),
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
        self.assertLessEqual(len(error.pointer), 8 * 129)  # eight keys of 64 characters like `~`
        self.assertLess(len(error.expected), 500)
        return error

    @contextlib.contextmanager
    def alarm(self, seconds=5):
        """Fail when the body waits, and do not hang the suite."""
        def ring(*_):
            raise AssertionError(f"still waiting after {seconds} s")
        before = signal.signal(signal.SIGALRM, ring)
        signal.alarm(seconds)
        try:
            yield
        finally:
            signal.alarm(0)
            signal.signal(signal.SIGALRM, before)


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

    def test_each_bound_holds_at_its_limit_and_not_beyond_it(self):
        for schema, kind, read, bounds in (
            ("fault-case", "case", self.case, CASE_BOUNDS),
            ("case-labels", "labels", self.labels, LABEL_BOUNDS),
        ):
            for name, edits, pointer, limits, beyond in bounds:
                for value in limits:
                    now = {**edits, pointer: value}
                    with self.subTest(pointer, edits=edits, limit=str(value)[:80]):
                        read(name, now)
                        self.assertTrue(schema_accepts(schema, edited(example(name, kind), now)))
                for value in beyond:
                    with self.subTest(pointer, edits=edits, beyond=str(value)[:80]):
                        error = self.refused(read, name, {**edits, pointer: value})
                        expected = "too-many" if isinstance(value, (list, dict)) else "bad-value"
                        self.assertEqual((error.name, error.pointer), (expected, pointer), error)

    def test_a_long_key_is_refused_before_anything_below_it_is_read(self):
        inside = {"a": "AHU-0021", "b": {"fault": 1}, "k" * 65: 0}
        for what, document, pointer in (
            ("at the top", inside, ""),
            ("over a list", {"k" * 65: ["AHU-0021"]}, ""),
            ("below", {"clock": [inside]}, "/clock/0"),
            ("of the greatest file", {"😀" + "k" * 520_000: [0] * 170_000}, ""),
        ):
            with self.subTest(what):
                document = {"schema": reader.CASE_SCHEMA} | document
                error = self.refused(read_case, self.write("x.case.json", document))
                self.assertEqual((error.name, error.pointer), ("unknown-field", pointer))

    def test_a_pointer_is_built_only_for_an_error(self):
        """The time for a file must not grow with its items times the length of their pointers."""
        document = {"schema": reader.CASE_SCHEMA, "a": {"b": [0] * 50_000 + ["AHU-0021"]}}
        with mock.patch.object(reader, "_at", wraps=reader._at) as at:
            error = self.refused(read_case, self.write("x.case.json", document))
        self.assertEqual((error.name, error.pointer), ("names-a-rule", "/a/b/50000"))
        self.assertEqual(at.call_count, 3)

    def test_the_longest_pointer_is_that_of_eight_escaped_keys(self):
        document = "AHU-0021"
        for _ in range(8):
            document = {"~" * 64: document}
        document["schema"] = reader.CASE_SCHEMA
        error = self.refused(read_case, self.write("x.case.json", document))
        self.assertEqual((error.name, error.pointer), ("names-a-rule", ("/" + "~0" * 64) * 8))

    def test_a_rule_id_is_found_with_any_mark_before_its_number(self):
        marks = (0x20, 0x2D, 0x5F, *range(0x2010, 0x2016), 0x2043, 0x2212, 0xFE58, 0xFE63, 0xFF0D)
        for mark in map(chr, marks):
            for text in (f"AHU{mark}0021", f"ahu{mark}0021", f"See VAV{mark}2101."):
                with self.subTest(ascii(text)):
                    error = self.refused(self.case, HEALTHY, {"/title": text})
                    self.assertEqual((error.name, error.pointer), ("names-a-rule", "/title"))
            self.case(HEALTHY, {"/title": f"The unit vav{mark}2101"})

    def test_text_that_is_not_the_json_of_an_object_is_refused(self):
        nine = b"[" * 9 + b"]" * 9
        for what, content in (
            ("broken text", b'{"schema": '),
            ("nothing", b""),
            ("a list", b"[]"),
            ("a key given twice", b'{"schema": 1, "schema": 1}'),
            ("a key given twice below", b'{"clock": {"step_s": 60, "step_s": 60}}'),
            ("a long key given twice", b'{"%b": 1, "%b": 1}' % ((b"k" * 9000,) * 2)),
            ("NaN", b'{"a": NaN}'),
            ("an infinity", b'{"a": -Infinity}'),
            ("nine levels", nine),
            ("very many levels", b'{"a":' * 150_000),
            ("nine levels after closed ones", b'{"a": [' + b"[], " * 9 + nine + b"]}"),
            ("nine levels after an escaped quote", b'{"a\\"": ' + nine + b"}"),
            ("nine levels after a text of no characters", b'{"": ' + nine + b"}"),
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
        zeros = self.folder / "zeros.case.json"
        zeros.symlink_to("/dev/zero")
        for path in (self.folder / "none.case.json", self.folder, zeros,
                     f"{self.folder}/a\0b.case.json", f"{self.folder}/a\ud800.case.json"):
            with self.subTest(ascii(path)):
                self.assertEqual(self.refused(read_case, path).name, "cannot-read")

    def test_a_pipe_is_refused_and_never_waited_for(self):
        opened = len(os.listdir("/dev/fd"))
        pipe = self.folder / f"{HEALTHY}.case.json"
        os.mkfifo(pipe)
        with self.alarm():
            self.assertEqual(self.refused(read_case, pipe).name, "cannot-read")
            labels = self.folder / f"{HEALTHY}.labels.json"
            os.mkfifo(labels)
            case = read_case(EXAMPLES / f"{HEALTHY}.case.json")
            self.assertEqual(self.refused(read_labels, labels, case).name, "cannot-read")
        self.assertEqual(len(os.listdir("/dev/fd")), opened)

    def test_a_message_has_the_file_the_error_the_field_and_what_was_expected(self):
        sensor = SENSOR | {"kind": "wrong_state", "size": {"value": True, "unit": "bool"}}
        no_size = {key: value for key, value in STUCK.items() if key != "size"}
        for name, edits, message in (
            (HEALTHY, {"/title": DROP}, "missing-field at /title: expected the field title"),
            (HEALTHY, {f"/{'k' * 65}": 1}, "unknown-field in the file as a whole: expected"
             " field names of at most 64 characters"),
            (HEALTHY, {"/clock/a\nb": 1}, "unknown-field at '/clock/a\\nb': expected one of start,"
             " timezone, duration_s, step_s"),
            (DAMPER, {F: sensor},
             f"no-place-to-act at {F}/part: expected a point that is a state, for wrong_state"),
            (DAMPER, {F: no_size}, f"missing-field at {F}/size: expected a size"),
            (MEASURED, {"/faults": [no_size]}, f"missing-field at {F}/size: expected a size,"
             " or stated_as with the words of the dataset"),
        ):
            with self.subTest(message):
                error = self.refused(self.case, name, edits)
                self.assertEqual(str(error), f"{name}.case.json: {message}")
        in_case = self.refused(self.case, LEFT, {"/context/1/by": "jane"})
        in_labels = self.refused(self.labels, LEFT, {f"{J}/labelled_by/0": "jane"})
        roles = ", ".join(reader.ROLES)
        self.assertEqual(in_case.expected, f"a role: {roles}, person-<n>, reviewer-<n>")
        self.assertEqual(in_labels.expected, f"{in_case.expected}, model-<n>")

    @contextlib.contextmanager
    def time_zones(self, *zones):
        """A machine that has data for these."""
        reader._time_zones.cache_clear()
        self.addCleanup(reader._time_zones.cache_clear)
        with mock.patch.object(reader.zoneinfo, "available_timezones", return_value=set(zones)):
            yield

    def test_the_zone_of_the_machine_and_the_empty_zone_are_refused(self):
        with self.time_zones("UTC", "localtime", "Factory"):
            self.case(HEALTHY, {"/clock/timezone": "UTC"})
            for zone in ("localtime", "Factory"):
                error = self.refused(self.case, HEALTHY, {"/clock/timezone": zone})
                self.assertEqual((error.name, error.pointer), ("bad-value", "/clock/timezone"))

    def test_a_machine_without_time_zone_data_does_not_refuse_the_case_for_it(self):
        with self.time_zones(), self.assertRaisesRegex(RuntimeError, "no time zone data"):
            self.case(HEALTHY)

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
            ("a finding to leave alone", HEALTHY,
             {"/judgements": [RAISE | {"answer": "leave_alone"}]}),
            ("a finding that needs a fact", HEALTHY,
             {"/judgements": [RAISE | {"answer": "ask", "ask_for": "Who?",
                                       "ask_because": "missing_fact"}]}),
            ("a fix to leave alone", LEFT,
             {J: RAISE | {"at_s": 12_000, "question": "apply_offered_fix", "answer": "leave_alone",
                          "if_applied": "needless"}}),
            ("a fix that needs permission", LEFT, {f"{J}/ask_because": "needs_permission"}),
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

    def test_a_replaced_line_stays_out_of_force_when_others_become_known(self):
        case = self.case(LEFT, {
            "/context/1/replaces": "c1",
            "/context/3": HOLD | {"id": "c4", "known_from_s": 14_000, "replaces": "c3"},
            "/context/4": HOLD | {"id": "c5", "known_from_s": 15_000},
        })
        in_force = [[line["in_force"] for line in seen_at(case, t_s)["context"]]
                    for t_s in (8_999, 9_000, 13_200, 14_000, 15_000)]
        self.assertEqual(in_force, [
            [True], [False, True], [False, True, True], [False, True, False, True],
            [False, True, False, True, True],
        ])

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
