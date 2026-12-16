"""Detached synthetic declarations and commissioned host facts, never a CXF writer."""

from copy import deepcopy

from tools.lint.tests.binding_literals import (
    BRICK,
    DATA,
    FIELDS,
    MODE,
    OCO,
    SITE,
    TERMS,
    TYPE,
    UNIT,
    iri,
    root,
    rows,
    unique,
)
from tools.lint.tests.binding_requests import ARRAYS

SUBJECTS = unique((k, parts) for k, *parts in rows("subjects.txt"))
DECLARATIONS = unique((k, parts) for k, *parts in rows("declarations.txt"))
MODELS = unique((k, parts) for k, *parts in rows("models.txt"))
REQUIREMENTS = unique((k, parts) for k, *parts in rows("requirements.txt"))
DELIVERIES = unique((k, parts) for k, *parts in rows("deliveries.txt"))
CASES = unique((k, parts) for k, *parts in rows("synthetic.txt"))
POLICY = unique(
    line.split(" ", 1)
    for line in (DATA / "commissioning.txt").read_text(encoding="utf8").splitlines()
)
CLASSES = {
    "temp": "Supply_Air_Temperature_Sensor",
    "bare": "Supply_Air_Temperature_Sensor",
    "difference": "Water_Differential_Temperature_Sensor",
    "ratio": "Position_Command",
    "mode": "Operating_Mode_Status",
    "native": "Operating_Mode_Status",
    "first": "Supply_Air_Temperature_Sensor",
    "second": "Return_Air_Temperature_Sensor",
    "schedule": "Occupied_Mode_Status",
    **{
        k: TERMS[v].word
        for k, v in [
            ("fan", "9"),
            ("cmd", "16"),
            ("pos", "17"),
            ("value", "177"),
            ("target", "178"),
            ("exhaust", "147"),
            ("supply", "148"),
            ("damper", "14"),
            ("mixed", "38"),
            ("commands", "143"),
            ("evaporator", "81"),
            ("date", "19"),
            ("sample", "20"),
            ("status", "31"),
        ]
    },
}
SCOPE = {
    "A": ["unit", "n"],
    "B": ["unit", "other"],
    "X": ["device", "xDevice"],
    "L": ["loop", "l"],
    "Z": ["space", "room"],
    "E": ["device", "ex"],
}
LOCATION = {
    "fan": ("AA-", "f"),
    "unit": ("AA-", "n"),
    "device": ("AX-", "xDevice"),
    "loop": ("AL-", "l"),
    "plant": ("-L-", "l"),
    "chiller": ("AL-", "l"),
    "hp": ("AA-", "n"),
    "exhaust": ("-EZ", "ex"),
    "supply": ("-AZ", "f"),
    "space": ("-Z-", "room"),
}
BOUNDS = {
    "-1": {"bits": "bff0000000000000", "value": -1.0},
    "0": {"bits": "0000000000000000", "value": 0.0},
    "400": {"bits": "4079000000000000", "value": 400.0},
}


def engineering(quantity, scale, qudt, enum):
    """Expand four literal slots; none implies any other."""
    return [
        None if quantity == "-" else quantity,
        None if scale == "-" else scale,
        None if qudt == "-" else UNIT + qudt,
        {"-": None, "mode": deepcopy(MODE)}[enum],
    ]


def delivery(point, channel):
    kind, *values = DELIVERIES[channel]
    native = {
        "boolean": {"kind": "Boolean"},
        "bounded": {"kind": "Real", "min": BOUNDS["0"], "max": BOUNDS["400"]},
        "real": {"kind": "Real", "min": None, "max": None},
        "integer": {"kind": "Integer", "min": "0", "max": "2147483647"},
        "codes": {"kind": "Integer", "min": "1", "max": "6"},
        "native": {"kind": "Enum", "class": "Mode", "min": 1, "max": 6},
    }[kind]
    return ["d" + point, SITE + point, native, engineering(*values)]


def source_point(triples, point, cls, owner):
    triples.extend(
        [
            ["t" + point, SITE + point, TYPE, iri(cls)],
            [owner + point, SITE + owner, BRICK + "hasPoint", SITE + point],
        ]
    )


def recipe(model, host, triples, paths):
    if model in ("mixed", "damper", "commands"):
        scope, sensor, other = {
            "mixed": ("L", "Valve_Position_Sensor", "Valve_Position_Command"),
            "damper": ("A", "Damper_Position_Sensor", "Damper_Position_Sensor"),
            "commands": ("L", "Valve_Position_Command", "Valve_Position_Command"),
        }[model]
        member_type = iri("Damper" if model == "damper" else "Valve")
        # Membership survives removal or reassignment of a source owner.
        triples.extend(
            [
                ["ta", SITE + "a", TYPE, member_type],
                ["tb", SITE + "b", TYPE, member_type],
            ]
        )
        source_point(triples, "p", sensor, "a")
        source_point(triples, "q", other, "b")
        fallback = "feedback-absent" if model == "mixed" else "none"
        alternatives = [["a", "none", [iri(sensor)]], ["b", fallback, [iri(other)]]]
        host["methods"].append(
            [
                "method",
                paths["x"],
                ["function", OCO + "MaximumValue"],
                True,
                alternatives,
                ["fixture"],
            ]
        )
        host["populations"].append(["pop", scope, [SITE + "a", SITE + "b"]])
        if model == "mixed":
            host["feedback"].append(["fb", "pop", SITE + "b", False])
        host["derivations"].append(
            [
                "recipe",
                SITE + "x",
                scope,
                "method",
                "pop",
                [
                    [SITE + "a", "a", "none", [SITE + "p"]],
                    [SITE + "b", "b", fallback, [SITE + "q"]],
                ],
                ["fixture"],
            ]
        )
    elif model == "evaporator":
        source_point(triples, "p", "Pressure_Sensor", "n")
        source_point(triples, "q", "Temperature_Sensor", "n")
        host["methods"].append(
            [
                "method",
                paths["x"],
                ["function", OCO + "EvaporatingSaturationTemperature"],
                False,
                [
                    ["lookup", "none", [iri("Pressure_Sensor")]],
                    ["proxy", "none", [iri("Temperature_Sensor")]],
                ],
                ["fixture"],
            ]
        )
        host["derivations"].append(
            [
                "recipe",
                SITE + "x",
                "A",
                "method",
                None,
                [[None, "lookup", "none", [SITE + "p"]]],
                ["fixture"],
            ]
        )
    elif model == "daily":
        source_point(triples, "p", "Supply_Air_Temperature_Setpoint", "n")
        source_point(triples, "q", "Fan_On_Off_Status", "n")
        for name, key, classes, points in (
            ("calendar", "x", [], []),
            (
                "gate",
                "y",
                [iri("Supply_Air_Temperature_Setpoint"), iri("Fan_On_Off_Status")],
                [SITE + "p", SITE + "q"],
            ),
        ):
            host["methods"].append(
                [
                    "m" + name,
                    paths[key],
                    ["computation", POLICY[name]],
                    False,
                    [[name, "none", classes]],
                    ["fixture"],
                ]
            )
            host["derivations"].append(
                [
                    name,
                    SITE + key,
                    "A",
                    "m" + name,
                    None,
                    [[None, name, "none", points]],
                    ["fixture"],
                ]
            )


def joint(host, triples, paths):
    for x in paths:
        source_point(triples, x + "2", "Run_Status", "n")
        host["domains"].append(delivery(x + "2", "run"))
    for r, left, right, answers in (
        ("xy", "x", "y", [True, False, False, True]),
        ("yz", "y", "z", [True, False, False, True]),
        ("zx", "z", "x", [False, True, True, False]),
    ):
        host["constraints"].append(
            [r, "pair", "A", [paths[left], paths[right]], ["fixture"]]
        )
        pairs = [("", ""), ("", "2"), ("2", ""), ("2", "2")]
        for i, ((a, b), yes) in enumerate(zip(pairs, answers, strict=True)):
            host["pairings"].append(
                [r + str(i), r, [SITE + left + a, SITE + right + b], yes]
            )


def synthetic(case):
    model, *edits = CASES[case]
    bundle = "SYN-" + model.upper()
    host = {k: [] for k in ARRAYS.split()}
    triples, declarations, paths, proposals = [], {}, {}, []
    scopes = set()
    equipment = {
        "process": "Variable_Frequency_Drive",
        "mixed": "Chiller",
        "evaporator": "HVAC_Equipment",
        "joint": "Chiller",
        "distinct": "Chiller",
    }.get(model, "Air_Handling_Unit")
    for token in MODELS[model]:
        if token.startswith(("role:", "pair:", "distinct:")):
            relation, scope = token.split(":")
            host["constraints"].append(
                ["r", relation, scope, list(paths.values()), ["fixture"]]
            )
            if relation == "distinct":
                proposals = [[paths["x"], [SITE + "x"]], [paths["y"], [SITE + "y"]]]
            else:
                host["pairings"].append(["yes1", "r", [SITE + k for k in paths], True])
        elif token == "joint":
            joint(host, triples, paths)
            proposals = [[paths[k], [SITE + k, SITE + k + "2"]] for k in paths]
        elif token in ("daily", "lookup") or token.startswith("maximum:"):
            recipe(model, host, triples, paths)
        else:
            x, subject, location, channel, fields = token.split(":")
            declarations[x] = subject
            paths[x] = root(bundle) + "." + x
            scopes_str, owner = LOCATION[location]
            scopes.update(scopes_str.replace("-", ""))
            ids = [None if s == "-" else s for s in scopes_str]
            *values, quantity_ref, scale_ref = REQUIREMENTS[subject]
            host["uses"].append(
                [
                    "u" + x,
                    paths[x],
                    *ids,
                    [FIELDS["cesuqd".index(f)] for f in fields],
                    engineering(*values),
                    ["fixture", "g"],
                    [] if quantity_ref == "-" else [quantity_ref],
                    [] if scale_ref == "-" else [scale_ref],
                ]
            )
            host["domains"].append(delivery(x, channel))
            triples.append(["t" + x, SITE + x, TYPE, iri(CLASSES[subject])])
            if "d" not in fields:
                triples.append([owner + x, SITE + owner, BRICK + "hasPoint", SITE + x])
    if "A" in scopes:
        triples.append(["tn", SITE + "n", TYPE, iri(equipment)])
    if model in ("fan", "space"):
        triples.extend(
            [
                ["tf", SITE + "f", TYPE, iri("Supply_Fan")],
                ["nf", SITE + "n", BRICK + "hasPart", SITE + "f"],
            ]
        )
    if model == "space":
        triples.append(["te", SITE + "ex", TYPE, iri("Exhaust_Fan")])
        host["service"].extend(
            [["serva", SITE + "n", "Z", True], ["serve", SITE + "ex", "Z", True]]
        )
    # Both SoftwareSignal roles, and both fan proofs, share an exact class.
    # Keep selection of the input pair explicit in these assignment controls.
    if model in ("daily", "space"):
        proposals = [[paths["x"], [SITE + "x"]], [paths["y"], [SITE + "y"]]]
    for scope in sorted(scopes):
        kind, node = SCOPE[scope]
        host["scope"].append([scope, kind, SITE + node])
    for edit in edits:
        change(edit, host, triples, paths, proposals, declarations)
    return {
        "scenario": case,
        "bundle": bundle,
        "root": root(bundle),
        "host": host,
        "triples": triples,
        "proposals": proposals,
        "declarations": declarations,
    }


def change(edit, host, triples, paths, proposals, declarations):
    op, *args = edit.split(":")
    if op == "-":
        return
    ids = unique((row[0], row) for array in [triples, *host.values()] for row in array)
    x = args[0] if args else ""
    if op == "subject":
        declarations[x] = args[1]
    elif op == "refs":
        ids["u" + x][8:] = [[args[1]], [args[1]]]
    elif op == "unref":
        ids["u" + x][int(args[1])] = []
    elif op in ("require", "deliver"):
        slot, value = args[1:]
        eng = ids["u" + x][6] if op == "require" else ids["d" + x][3]
        eng[int(slot)] = (
            None if value == "-" else UNIT + value if slot == "2" else value
        )
    elif op == "bounds":
        d = ids["d" + x][2]
        for k, v in zip(("min", "max"), args[1:], strict=True):
            d[k] = (
                BOUNDS[v]
                if d["kind"] == "Real"
                else int(v)
                if d["kind"] == "Enum"
                else v
            )
    elif op == "swap":
        members = ids["d" + x][3][3][1]
        members[:2] = members[:2][::-1]
    elif op == "enum":
        ids["d" + x][2]["class"] = args[1]
    elif op == "empty":
        proposals.append([paths[x], []])
    elif op == "reuse":
        proposals[1][1] = [SITE + "x"]
    elif op == "cross":
        ids["yes1"][3] = False
    elif op == "remove":
        for array in [triples, *host.values()]:
            if ids[x] in array:
                array.remove(ids[x])
    elif op == "deny":
        ids[x][3] = False
    elif op == "function":
        ids["method"][2][1] = OCO + x
    elif op == "scalar":
        ids["method"][3] = False
    elif op == "detach":
        ids["recipe"][4] = None
    elif op == "members":
        ids["pop"][2] = []
        host["feedback"].clear()
    elif op == "scope":
        host["scope"].append(["B", "unit", SITE + "other"])
        ids["pop"][1] = "B"
    elif op == "omit-group":
        ids["recipe"][5].pop()
    elif op == "repeat":
        ids["recipe"][5].append(deepcopy(ids["recipe"][5][0]))
    elif op == "extra":
        ids["recipe"][5].append([SITE + "n", "a", "none", [SITE + "p"]])
    elif op == "points":
        ids["recipe"][5][0][3] = (
            [] if args[1] == "-" else [SITE + s for s in args[1].split(",")]
        )
    elif op == "branch":
        ids["recipe"][5][0][1] = args[1]
    elif op == "alternative":
        ids["method"][4][0][2] = [iri(args[1])]
    elif op == "fallback":
        ids["recipe"][5][1][2] = args[1]
    elif op == "policy":
        ids["method"][4][-1][1] = args[1]
    elif op == "only-command":
        ids["method"][4].pop(0)
        ids["recipe"][5][0][1] = "b"
        ids["tp"][3] = iri("Valve_Position_Command")
    elif op == "type":
        ids["t" + x][3] = iri(args[1])
    elif op == "owner":
        ids[x][1] = SITE + args[1]
    elif op == "part":
        triples.append(["nc", SITE + "n", BRICK + "hasPart", SITE + x])
    elif op == "installed":
        ids["fb"][3] = True
    elif op == "opposing":
        host["feedback"].append(["fb2", "pop", SITE + "b", True])
    elif op == "proxy":
        ids["recipe"][5] = [[None, "proxy", "none", [SITE + "q"]]]
    elif op == "text":
        ids["m" + x][2][1] = "Elapsed UTC day"
    elif op == "link":
        ids[x][3] = "m" + args[1]
    else:
        raise ValueError(edit)
