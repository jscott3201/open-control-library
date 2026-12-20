"""Literal notation shared by the two sides of the offline binding fixture."""

import json
from hashlib import sha256
from pathlib import Path
from typing import NamedTuple

ROOT = Path(__file__).resolve().parents[3]
DATA = Path(__file__).parent / "fixtures/binding"
BASE = "5ce3e70ef562035edfbd274a1d06609708a92802"
# The ahu mappings of #304: the branch commit that holds their dictionary and records.
AHU_MAPPINGS = "7675f7ae5d6072d3b0a203af307d9515f032d57a"
# The ahu duct pressure rows of #305: the branch commit that holds their dictionary and records.
AHU_DUCT_PRESSURE = "7b904a02ebaa810b565c85d7f98e0f8940fd9360"
# The divide guards of #322: the branch commit that holds their cards and CXF.
DIVIDE_GUARDS = "0fd1fa5980b7ebb9ec9e6de2a71bb0950ffa1346"
# #322's fix round: the branch commit that holds AHU-0006's card with its new spec id.
DIVIDE_GUARD_SPEC = "80369d363f008a08bb7473fe690d655b535463f3"
# Sources re-pinned after the freeze (fixture README, "Re-pins"): bundle -> source id -> the
# branch commit that holds its bytes. Every other source cites BASE.
REPINS = {
    "AHU-0001": {"d": AHU_DUCT_PRESSURE, "g": AHU_DUCT_PRESSURE},
    "AHU-0002": {"d": AHU_DUCT_PRESSURE, "g": AHU_MAPPINGS},
    "AHU-0003": {"d": AHU_DUCT_PRESSURE, "g": AHU_MAPPINGS},
    "AHU-0004": {
        "c": "76388feb95e213005d476829350813192dd75409",
        "d": AHU_DUCT_PRESSURE,
        "g": AHU_MAPPINGS,
    },
    "AHU-0005": {"d": AHU_DUCT_PRESSURE, "g": AHU_MAPPINGS},
    "AHU-0006": {"c": DIVIDE_GUARD_SPEC, "d": AHU_DUCT_PRESSURE, "g": DIVIDE_GUARDS},
    "AHU-0007": {"d": AHU_DUCT_PRESSURE, "g": AHU_MAPPINGS},
    "AHU-0008": {"d": AHU_DUCT_PRESSURE, "g": AHU_MAPPINGS},
    "AHU-0009": {"d": AHU_DUCT_PRESSURE},
    "AHU-0010": {"d": AHU_DUCT_PRESSURE, "g": AHU_MAPPINGS},
    "AHU-0011": {"d": AHU_DUCT_PRESSURE},
    "AHU-0012": {"d": AHU_DUCT_PRESSURE, "g": AHU_MAPPINGS},
    "AHU-0013": {"d": AHU_DUCT_PRESSURE, "g": AHU_MAPPINGS},
    "AHU-0014": {"d": AHU_DUCT_PRESSURE, "g": AHU_MAPPINGS},
    "AHU-0015": {"d": AHU_DUCT_PRESSURE, "g": AHU_MAPPINGS},
    "AHU-0016": {"d": AHU_DUCT_PRESSURE, "g": AHU_MAPPINGS},
    "AHU-0017": {"d": AHU_DUCT_PRESSURE, "g": AHU_MAPPINGS},
    "AHU-0018": {"d": AHU_DUCT_PRESSURE},
    "AHU-0019": {"d": AHU_DUCT_PRESSURE},
    "AHU-0020": {"d": AHU_DUCT_PRESSURE},
    "AHU-0021": {"c": DIVIDE_GUARDS, "d": AHU_DUCT_PRESSURE, "g": DIVIDE_GUARDS},
    "AHU-0022": {"d": AHU_DUCT_PRESSURE},
    "AHU-0023": {"d": AHU_DUCT_PRESSURE},
    "AHU-0024": {"d": AHU_DUCT_PRESSURE, "g": AHU_DUCT_PRESSURE},
    "AHU-0025": {"d": AHU_DUCT_PRESSURE, "g": AHU_MAPPINGS},
    "AHU-0026": {"d": AHU_DUCT_PRESSURE},
    "AHU-0027": {"d": AHU_DUCT_PRESSURE},
    "AHU-0028": {"d": AHU_DUCT_PRESSURE, "g": AHU_MAPPINGS},
    "AHU-0029": {"d": AHU_DUCT_PRESSURE, "g": AHU_MAPPINGS},
    "AHU-0030": {"c": DIVIDE_GUARDS, "d": AHU_DUCT_PRESSURE, "g": DIVIDE_GUARDS},
    "AHU-0031": {"d": AHU_DUCT_PRESSURE, "g": AHU_DUCT_PRESSURE},
    "AHU-0032": {"d": AHU_DUCT_PRESSURE},
    "AHU-0033": {"d": AHU_DUCT_PRESSURE},
    "AHU-0034": {"d": AHU_DUCT_PRESSURE, "g": AHU_MAPPINGS},
    "AHU-0035": {"d": AHU_DUCT_PRESSURE, "g": AHU_MAPPINGS},
    "AHU-0036": {"d": AHU_DUCT_PRESSURE, "g": AHU_MAPPINGS},
    "AHU-0037": {"d": AHU_DUCT_PRESSURE},
    "AHU-0038": {"d": AHU_DUCT_PRESSURE, "g": AHU_MAPPINGS},
    "AHU-0039": {"d": AHU_DUCT_PRESSURE},
    "FCU-0001": {
        "c": "76388feb95e213005d476829350813192dd75409",
        "g": "76388feb95e213005d476829350813192dd75409",
    },
    "CHW-0009": {
        "c": "99ab4bdcfe430db12e1f2b9d182c682185538d3b",
        "g": "99ab4bdcfe430db12e1f2b9d182c682185538d3b",
    },
    "PMP-0004": {
        "c": "99ab4bdcfe430db12e1f2b9d182c682185538d3b",
        "g": "99ab4bdcfe430db12e1f2b9d182c682185538d3b",
    },
    "RTU-0001": {
        "c": "99ab4bdcfe430db12e1f2b9d182c682185538d3b",
        "g": "99ab4bdcfe430db12e1f2b9d182c682185538d3b",
    },
    "TOWER-0003": {
        "c": "99ab4bdcfe430db12e1f2b9d182c682185538d3b",
        "g": "99ab4bdcfe430db12e1f2b9d182c682185538d3b",
    },
    "HP-0002": {
        "c": "6ea84444183e02b1b1ed48d5a6ecf948d5e4715f",
        "g": "6ea84444183e02b1b1ed48d5a6ecf948d5e4715f",
    },
    "HW-0001": {
        "c": "6ea84444183e02b1b1ed48d5a6ecf948d5e4715f",
        "g": "6ea84444183e02b1b1ed48d5a6ecf948d5e4715f",
    },
    "HW-0012": {
        "c": "6ea84444183e02b1b1ed48d5a6ecf948d5e4715f",
    },
    "VAV-0004": {"c": DIVIDE_GUARDS, "g": DIVIDE_GUARDS},
    "RTU-0005": {"c": DIVIDE_GUARDS, "g": DIVIDE_GUARDS},
    "RTU-0006": {"c": DIVIDE_GUARDS, "g": DIVIDE_GUARDS},
    "ERV-0001": {"c": DIVIDE_GUARDS, "g": DIVIDE_GUARDS},
    "HP-0001": {"c": DIVIDE_GUARDS, "g": DIVIDE_GUARDS},
    "HW-0002": {"c": DIVIDE_GUARDS, "g": DIVIDE_GUARDS},
    "CHW-0001": {"c": DIVIDE_GUARDS, "g": DIVIDE_GUARDS},
}
BRICK = "https://brickschema.org/schema/Brick#"
OCO = "https://w3id.org/open-control/brick#"
UNIT = "http://qudt.org/vocab/unit/"
SITE = "urn:example:"
TYPE = "http://www.w3.org/1999/02/22-rdf-syntax-ns#type"
FIELDS = ["class", "equipment", "selector", "sourceUnit", "unit", "derivation"]
MODE = [
    "G36-05-05-COOLING-AIRFLOW-SETPOINT.group_mode",
    [
        [1, "occupied", "OCCUPIED"],
        [2, "cooldown", "COOLDOWN"],
        [3, "setup", "SETUP"],
        [4, "warmup", "WARMUP"],
        [5, "setback", "SETBACK"],
        [6, "unoccupied", "UNOCCUPIED"],
    ],
]


def encoded(obj):
    return (
        json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        + "\n"
    ).encode()


def digest(data):
    return sha256(data).hexdigest()


def rows(path):
    for line in (DATA / path).read_text(encoding="utf8").splitlines():
        if line and not line.startswith("#"):
            yield line.split()


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate {key}")
        result[key] = value
    return result


def read_json(path):
    return json.loads((ROOT / path).read_bytes(), object_pairs_hook=unique)


def iri(word):
    return OCO + word[2:] if word.startswith("o:") else BRICK + word


def root(bundle):
    return "urn:open-control-library:bundle:" + bundle.lower().replace("-", "_")


class Term(NamedTuple):
    family: str
    equipment: str
    word: str
    selector: str
    scale: str
    method: str

    @property
    def name(self):
        suffix = (
            self.selector[1:].removeprefix("o:") if self.selector[0] in "+:=>" else ""
        )
        return self.word.removeprefix("o:") + ("__" + suffix if suffix else "")

    def subject(self, bundle):
        return root(bundle) + "." + self.name

    @property
    def source(self):
        return {"zone": "z", "interface": "i"}.get(self.family, "d")


def terms():
    family = equipment = ""
    for key, *parts in rows("terms.txt"):
        if key == "@":
            family, equipment = parts
        else:
            word, selector, scale, method = parts
            yield key, Term(family, equipment, word, selector, scale, method)


TERMS = unique(terms())
# Literal scale and separate QUDT slot, not a conversion table.
SCALES = {
    "bool": ("bool", None),
    "°C": ("°C", UNIT + "DEG_C"),
    "degC": ("degC", UNIT + "DEG_C"),
    "K": ("K", UNIT + "K"),
    "Pa": ("Pa", UNIT + "PA"),
    "kPa": ("kPa", UNIT + "KiloPA"),
    "%": ("%", UNIT + "PERCENT"),
    "1": ("1", UNIT + "UNITLESS"),
    "int": ("1", UNIT + "UNITLESS"),
    "count": ("1", UNIT + "NUM"),
    "ratio": ("1", None),
    "varies": ("varies", None),
    "kW": ("kW", UNIT + "KiloW"),
    "tons": ("tons", UNIT + "TON_FG"),
    "L/s": ("L/s", UNIT + "L-PER-SEC"),
    "fraction": ("1", None),
    "temperature": ("K", None),
    "flow": ("m3/s", None),
    "flag": (None, None),
    "mode": (None, None),
}
