#!/usr/bin/env python3
"""EnergyPlus → vectors.json FPR harness (phase B2B-2).

Runs a building epJSON under its own schedule-based baseline control,
logs the node variables our canonical points map to, converts each air
loop's week into an `oce/vectors/v1` scenario expecting
`yFault == false` inside host-gated windows, and replays it through
pinned `oce verify`. Every FAILed baseline scenario is a false positive to explain —
either a rule robustness finding or a genuine fault baked into the
prototype's operation.

Usage (from repo root):
  python3 tools/simharness/harness.py run --building <dir> [--out <dir>]
      <dir> must hold building.epjson + a *.epw. Patches run period +
      Output:Variable requests, runs EnergyPlus (ENERGYPLUS_PATH), emits
      per-rule replay dirs, invokes oce verify, prints the FPR table.

Point mapping (packaged VAV, e.g. B2B OfficeMedium; per air loop):
  Supply_Air_Temperature_Sensor        System Node Temperature @ "<loop> Supply Equipment Outlet Node"
  Supply_Air_Temperature_Setpoint     System Node Setpoint Temperature @ same node
  Return_Air_Temperature_Sensor        System Node Temperature @ "<loop> Supply Equipment Inlet Node"
  Mixed_Air_Temperature_Sensor        System Node Temperature @ the OA controller's mixed_air_node_name
  Outside_Air_Temperature_Sensor        Site Outdoor Air Drybulb Temperature (Environment)
  Fan_On_Off_Status__Supply_Fan  Fan Electricity Rate @ "<loop> Fan" > 50 W  (bool proxy)
  Valve_Position_Command__Cooling_Valve  Cooling Coil Runtime Fraction × 100  (DX proxy — DOCUMENTED:
               packaged units have no CHW valve; runtime fraction is the
               cooling-command analog)
  Damper_Position_Command__Outside_Damper  Air System Outdoor Air Flow Fraction × 100 (proxy — the
               realized OA fraction, not the damper command signal)

Rules are auto-selected: any faults/ahu card whose frontmatter `points`
are a subset of the mapped set is replayed (per loop). Proxy caveats
apply to any conclusion drawn from proxied points.
"""

from __future__ import annotations
import argparse, csv, json, math, os, re, shutil, subprocess, sys
from array import array
from dataclasses import dataclass
from datetime import datetime, time, timedelta
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from tools.lint.fault_bundle import read_card
from tools.lint.parameter_limits import parameter_paths, write_copy
from tools.lint.vector_receipt import VectorReceipt, decode_receipt, read_vector_receipt

MAPPED_POINTS = {"Supply_Air_Temperature_Sensor", "Supply_Air_Temperature_Setpoint", "Return_Air_Temperature_Sensor", "Mixed_Air_Temperature_Sensor", "Outside_Air_Temperature_Sensor", "Fan_On_Off_Status__Supply_Fan",
                 "Valve_Position_Command__Cooling_Valve", "Damper_Position_Command__Outside_Damper"}
STEP_S = 300           # configured by --step-s and written into the epJSON
FAN_ON_W = 50.0
ROUND = 3
OCE = REPO / "target/gate/oce-tools/bin/oce"


def shown(value) -> str:
    """A value from a file as a refusal quotes it: never more than a short start of it."""
    text = str(value)
    return repr(text if len(text) <= 80 else text[:80] + "...")


# ---------------------------------------------------------------- epJSON

def configure_period_and_timestep(b: dict, begin, end) -> None:
    """Select one run period and make the declared replay cadence real."""
    periods = objects(b, "RunPeriod")
    if periods:
        name, rp = next(iter(periods.items()))
    else:
        name, rp = "simharness run period", {}
    rp["begin_month"], rp["begin_day_of_month"] = begin
    rp["end_month"], rp["end_day_of_month"] = end
    b["RunPeriod"] = {name: rp}
    tph = 3600 // STEP_S
    timesteps = objects(b, "Timestep")
    if timesteps:
        name, ts = next(iter(timesteps.items()))
        ts["number_of_timesteps_per_hour"] = tph
        b["Timestep"] = {name: ts}
    else:
        b["Timestep"] = {"simharness timestep": {"number_of_timesteps_per_hour": tph}}


# Above these sizes a file is no output of a run, or model, that the harness is made for. A year of
# the quoted office at 60 s is an output of 230 MB, and its lines are shorter than 5 kB.
MAX_OUTPUT_BYTES = 1 << 30
MAX_LINE_CHARS = 1 << 24
MAX_MODEL_BYTES = 1 << 26


def check_size(path: Path, limit: int) -> None:
    size = path.stat().st_size
    if size > limit:
        raise ValueError(f"{path}: {size} bytes, above the limit of {limit}")


def read_lines(path: Path):
    """The lines of an EnergyPlus output, one at a time and none without a bound."""
    check_size(path, MAX_OUTPUT_BYTES)
    with open(path, errors="replace", newline="") as f:
        while line := f.readline(MAX_LINE_CHARS + 1):
            if len(line) > MAX_LINE_CHARS:
                raise ValueError(f"{path}: a line is longer than {MAX_LINE_CHARS} characters")
            yield line


def read_rows(csv_path: Path):
    """The header and the data rows of an EnergyPlus output, one at a time.

    EnergyPlus ends each row with a line break. A last row without one can be cut inside its last
    field, and what is left of a number is a number too, so such a file is refused.
    """
    def whole_lines():
        for line in read_lines(csv_path):
            if not line.endswith("\n"):
                raise ValueError(
                    f"{csv_path}: the file ends inside its last row, so a value can be cut off; "
                    "run EnergyPlus again")
            yield line

    try:
        yield from csv.reader(whole_lines())
    except csv.Error as error:
        raise ValueError(f"{csv_path}: not readable as CSV: {error}") from error


def read_model(path: Path) -> dict:
    """The epJSON model of a building."""
    check_size(path, MAX_MODEL_BYTES)
    try:
        model = json.loads(path.read_bytes())
    except RecursionError:
        raise ValueError(f"{path}: nested too deeply for a model") from None
    except ValueError as error:
        raise ValueError(f"{path}: not readable as JSON: {error}") from error
    if not isinstance(model, dict):
        raise ValueError(f"{path}: not an epJSON model")
    return model


def objects(b: dict, kind: str) -> dict[str, dict]:
    """The objects of one type in the model, by name."""
    found = b.get(kind, {})
    if not isinstance(found, dict) or not all(isinstance(fields, dict) for fields in found.values()):
        raise ValueError(f"the {kind} of the model is not a set of named objects")
    return found


def name_in(fields: dict, field: str, owner: str) -> str:
    """The name, such as that of a node, that an object of the model gives in one field."""
    name = fields.get(field)
    if not isinstance(name, str) or not name.strip():
        raise ValueError(f"{owner} has no {field} in the model")
    return name


def list_in(fields: dict, field: str, owner: str) -> list[dict]:
    """The entries of a list in an object of the model."""
    entries = fields.get(field, [])
    if not isinstance(entries, list) or not all(isinstance(entry, dict) for entry in entries):
        raise ValueError(f"the {field} of {owner} is not a list of entries in the model")
    return entries


DAY = timedelta(days=1)
MAX_PERIODS_NAMED = 6


@dataclass
class Period:
    """A part of an output that EnergyPlus ran on its own: a design day, or a run period."""

    first: str
    last: str
    samples: int = 1

    def __str__(self) -> str:
        first, last = (" ".join(text.split()) for text in (self.first, self.last))
        return f"{first} to {last} ({self.samples} samples)"


def time_stamp(date_time: str, begin, crosses_year: bool) -> datetime | None:
    """The time of a row; None where the text is none of EnergyPlus."""
    m = re.fullmatch(r"\s*(\d{1,2})/(\d{1,2})\s+(\d{1,2}):(\d{2}):(\d{2})\s*", date_time, re.ASCII)
    if not m:
        return None
    month, day, hour, minute, second = map(int, m.groups())
    year = 2002 if crosses_year and (month, day) < tuple(begin) else 2001
    try:
        if (hour, minute, second) == (24, 0, 0):
            return datetime(year, month, day) + DAY
        return datetime(year, month, day, hour, minute, second)
    except ValueError:
        return None


def starts_a_period(before: datetime, stamp: datetime) -> bool:
    """Whether a period ends at `before` and another begins with `stamp`, by its first time step.

    Each period of EnergyPlus holds whole days, so one ends at midnight, and the first row of the
    next is at most an hour into its day. Two periods with no day between them read as one.
    """
    midnight = datetime(stamp.year, stamp.month, stamp.day)
    return (before.time() == time.min and midnight != before
            and timedelta(0) < stamp - midnight <= timedelta(hours=1))


def validate_csv_timeline(csv_path: Path, begin, end) -> dict:
    """Validate cadence and prove that CSV dates match the requested period."""
    period_start = datetime(2001, *begin)
    period_end = datetime(2001, *end) + DAY
    if period_end <= period_start:
        period_end = period_end.replace(year=2002)
    crosses_year = period_end.year > period_start.year
    rows = read_rows(csv_path)
    next(rows, None)
    named: list[Period] = []
    period, periods = None, 0
    broken = None  # the first place where the step is not the one that was asked for
    first = before = None
    samples = 0
    for samples, row in enumerate(rows, 1):
        date_time = row[0] if row else ""
        stamp = time_stamp(date_time, begin, crosses_year)
        if stamp is None:
            raise ValueError(f"{csv_path}: cannot parse EnergyPlus Date/Time {shown(date_time)}")
        text = date_time.strip()
        if before is None or starts_a_period(before, stamp):
            first = first or stamp
            period, periods = Period(text, text), periods + 1
            if periods <= MAX_PERIODS_NAMED:
                named.append(period)
        else:
            delta = int((stamp - before).total_seconds())
            if delta != STEP_S and broken is None:
                broken = samples, delta
            period.last = text
            period.samples += 1
        before = stamp
    if samples < 2:
        raise ValueError(f"{csv_path}: not enough rows to establish cadence")
    if periods > 1:
        more = f"; and {periods - len(named)} more" if periods > len(named) else ""
        raise ValueError(
            f"{csv_path}: the output holds {periods} periods, and the harness reads one only: "
            f"{'; '.join(map(str, named))}{more}. EnergyPlus runs each design day of the "
            "model as a period of its own where SimulationControl asks for the sizing periods")
    if broken:
        number, delta = broken
        reason = "environment/date reset" if delta <= 0 else "cadence mismatch"
        raise ValueError(
            f"{csv_path}: {reason} at data row {number}: delta={delta}s, expected {STEP_S}s; "
            "do not reuse this CSV for timer-based replay"
        )
    expected_first = period_start + timedelta(seconds=STEP_S)
    expected_samples = int((period_end - period_start).total_seconds()) // STEP_S
    if first != expected_first or before != period_end or samples != expected_samples:
        raise ValueError(
            f"{csv_path}: observed period does not match requested "
            f"{begin[0]}-{begin[1]}..{end[0]}-{end[1]} at {STEP_S}s: {period}; "
            f"expected first={expected_first.isoformat()}, "
            f"last={period_end.isoformat()}, samples={expected_samples}; "
            "do not relabel or reuse this CSV"
        )
    return {
        "begin": f"{begin[0]}-{begin[1]}",
        "end": f"{end[0]}-{end[1]}",
        "observed_first": period.first,
        "observed_last": period.last,
        "samples": samples,
    }


def receipt_outcome(receipt: VectorReceipt, code: int) -> str:
    (scenario,) = receipt.scenarios
    status = scenario.status
    if status == "pass" and code == 0:
        return "pass"
    if status == "no_data" and code == 1:
        return "no_data"
    if (
        status == "fail"
        and code == 1
        and scenario.refused_frames() == 0
        and scenario.failed_instants() > 0
    ):
        return "fail"
    return "error"


def verify_cases(dirs: list[Path], log_path: Path,
                 not_counted=frozenset()) -> tuple[dict[str, str], int]:
    """One receipt per generated scenario. A refused input is not a false positive.

    An alarm in a case of `not_counted` is no false positive either, because the card does not
    ask for the place that was read. It is printed, and leaves the exit code as it is.
    """
    outcomes = {}
    if not dirs:
        log_path.write_text("No evaluable windows; no scenarios ran.\n")
        print("No evaluable windows; no scenarios ran.", file=sys.stderr)
        return {}, 2
    exit_code = 0
    with log_path.open("w") as log:
        for directory in dirs:
            run = subprocess.run(
                [OCE, "verify", "vectors.json", "--subject", "graph.cxf.jsonld"],
                cwd=directory,
                capture_output=True,
                check=False,
            )
            printed = (text.decode(errors="replace") for text in (run.stdout, run.stderr))
            print(directory.name, *printed, sep="\n", file=log)
            status = "error"
            try:
                if run.returncode in (0, 1):
                    receipt = read_vector_receipt(decode_receipt(run.stdout))
                    status = receipt_outcome(receipt, run.returncode)
            except ValueError as error:
                print(f"Invalid verification receipt: {error}", file=log)
            outcomes[directory.name] = status
            uncounted = directory.name in not_counted
            print(f"{directory.name}: {status.upper()}{' (not counted)' if uncounted else ''}")
            if status != "pass" and not (uncounted and status == "fail"):
                exit_code = max(exit_code, 1 if status == "fail" else 2)
    return outcomes, exit_code


def loop_nodes(b: dict) -> dict:
    """Per-air-loop node map derived from the epJSON topology."""
    loops = {}
    for name, loop in objects(b, "AirLoopHVAC").items():
        loops[name] = {
            "sat_node": name_in(loop, "supply_side_outlet_node_names", f"the air loop {shown(name)}"),
            "rat_node": loop["supply_side_inlet_node_name"]
            if "supply_side_inlet_node_name" in loop
            else loop.get("supply_side_inlet_node_names"),
        }
    for name, oa in objects(b, "Controller:OutdoorAir").items():
        loop = next((l for l in loops if name.startswith(l)), None)
        if loop:
            owner = f"the outdoor air controller {shown(name)}"
            loops[loop]["mat_node"] = name_in(oa, "mixed_air_node_name", owner)
            if not loops[loop].get("rat_node"):
                loops[loop]["rat_node"] = name_in(oa, "return_air_node_name", owner)
    for name in objects(b, "Fan:VariableVolume"):
        loop = next((l for l in loops if name.startswith(l)), None)
        if loop:
            loops[loop]["fan"] = name
    for name in [*objects(b, "Coil:Cooling:DX:TwoSpeed"), *objects(b, "Coil:Cooling:DX:SingleSpeed")]:
        loop = next((l for l in loops if name.startswith(l)), None)
        if loop:
            loops[loop]["clg_coil"] = name
    for name in objects(b, "Coil:Heating:Fuel"):
        loop = next((l for l in loops if name.startswith(l)), None)
        if loop:
            loops[loop]["htg_coil"] = name
    for name, loop in loops.items():
        for part, what in AIR_LOOP_PARTS.items():
            name_in(loop | {what: loop.get(part)}, what, f"the air loop {shown(name)}")
    return loops


# What the harness reads of every air loop, and how a refusal names it.
AIR_LOOP_PARTS = {"rat_node": "return air node", "mat_node": "mixed air node of an outdoor air controller",
                  "fan": "Fan:VariableVolume"}


def patch(b: dict, loops: dict, begin=(7, 6), end=(7, 12)) -> dict:
    """Set the run period and add the Output:Variable requests."""
    b = json.loads(json.dumps(b))  # deep copy
    configure_period_and_timestep(b, begin, end)
    b["Output:Variable"] = objects(b, "Output:Variable")
    def req(key, var):
        n = f"simharness {len(b['Output:Variable'])}"
        b["Output:Variable"][n] = {"key_value": key, "variable_name": var,
                                   "reporting_frequency": "Timestep"}
    req("Environment", "Site Outdoor Air Drybulb Temperature")
    for lp, n in loops.items():
        req(n["sat_node"], "System Node Temperature")
        req(n["sat_node"], "System Node Setpoint Temperature")
        req(n["rat_node"], "System Node Temperature")
        req(n["mat_node"], "System Node Temperature")
        req(n["fan"], "Fan Electricity Rate")
        if "clg_coil" in n:
            req(n["clg_coil"], "Cooling Coil Runtime Fraction")
        if "htg_coil" in n:
            req(n["htg_coil"], "Heating Coil Heating Rate")
        req(lp, "Air System Outdoor Air Flow Fraction")
        req(lp, "Air System Outdoor Air Economizer Status")
    return b

# ------------------------------------------------------------------ E+

def run_energyplus(epjson: Path, epw: Path, outdir: Path) -> Path:
    ep = os.environ.get("ENERGYPLUS_PATH")
    if not ep:
        sys.exit("set ENERGYPLUS_PATH to the EnergyPlus install dir")
    exe = Path(ep) / "energyplus"
    r = subprocess.run([str(exe), "-w", str(epw), "-d", str(outdir), "-r",
                        str(epjson)], capture_output=True, text=True)
    csv_out = outdir / "eplusout.csv"
    if not csv_out.is_file():
        sys.exit(f"EnergyPlus produced no CSV; tail of stderr:\n{r.stderr[-2000:]}"
                 f"\nsee {outdir}/eplusout.err")
    return csv_out

# ------------------------------------------------------------- extract

# The variables that the harness reads: the unit that EnergyPlus writes, and the lowest and the
# highest value that a plant or a building can have. A ratio or a rate can be a rounding below 0.
# A node without a setpoint has -999, which no temperature is.
TEMPERATURE = ("C", -60.0, 150.0)
OUTDOOR_TEMPERATURE = ("C", -90.0, 60.0)
POWER = ("W", -1.0, 1e8)
HEAT_RATE = ("W", -1.0, 1e9)
MASS_FLOW = ("kg/s", -0.001, 1e5)
FRACTION = ("", -0.001, 1.001)
LOAD_RATIO = ("", -0.001, 2.0)  # a boiler or a chiller can make more than its rated output
VARIABLES = {
    "Site Outdoor Air Drybulb Temperature": OUTDOOR_TEMPERATURE,
    "Site Outdoor Air Wetbulb Temperature": OUTDOOR_TEMPERATURE,
    "System Node Temperature": TEMPERATURE,
    "System Node Setpoint Temperature": TEMPERATURE,
    "Fan Electricity Rate": POWER,
    "Cooling Coil Runtime Fraction": FRACTION,
    "Heating Coil Heating Rate": HEAT_RATE,
    "Air System Outdoor Air Flow Fraction": FRACTION,
    "Air System Outdoor Air Economizer Status": FRACTION,
    "Chiller Part Load Ratio": LOAD_RATIO,
    "Chiller Electricity Rate": POWER,
    "Chiller Evaporator Outlet Temperature": TEMPERATURE,
    "Chiller Evaporator Cooling Rate": HEAT_RATE,
    "Cooling Tower Fan Electricity Rate": POWER,
    "Cooling Tower Outlet Temperature": TEMPERATURE,
    "Cooling Tower Air Flow Rate Ratio": LOAD_RATIO,
    "Cooling Tower Fan Part Load Ratio": LOAD_RATIO,
    "Cooling Tower Operating Cells Count": ("", 0.0, 1000.0),
    "Cooling Tower Mass Flow Rate": MASS_FLOW,
    "Cooling Tower Heat Transfer Rate": HEAT_RATE,
    "Boiler Part Load Ratio": LOAD_RATIO,
    "Pump Electricity Rate": POWER,
    "Pump Mass Flow Rate": MASS_FLOW,
    "Zone Mean Air Temperature": TEMPERATURE,
    "Zone Thermostat Heating Setpoint Temperature": TEMPERATURE,
    "Zone Thermostat Cooling Setpoint Temperature": TEMPERATURE,
}


def column_name(key: str, variable: str) -> str:
    """The whole header of the column with one value per time step, in upper case."""
    return f"{key}:{variable} [{VARIABLES[variable][0]}](TimeStep)".upper()


def finite(text: str) -> float:
    """The number that a field of an EnergyPlus file holds; NaN if it holds none, or no finite one."""
    try:
        value = float(text)
    except ValueError:
        return math.nan
    return value if math.isfinite(value) else math.nan


def value_range(low: float, high: float, unit: str) -> str:
    return f"not a number from {low:.10g} to {high:.10g}{' ' if unit else ''}{unit}"


class Output:
    """The EnergyPlus output of one run, with one value per time step for each of `VARIABLES`.

    A column is found by its whole header. The same variable at another frequency, such as the
    hourly one that a model asks for itself, is another column. A column that is not sound is
    refused where it is read, so one that nobody reads does no harm.
    """

    def __init__(self, csv_path: Path):
        rows = read_rows(csv_path)
        header = next(rows, [])
        endings = {column_name("", variable): VARIABLES[variable] for variable in VARIABLES}
        self.names = [h.strip() for h in header]  # EnergyPlus ends the header with a blank
        self.columns: dict[str, list[array]] = {}
        self.problems: dict[str, str] = {}
        columns = []
        for i, name in enumerate(map(str.upper, self.names)):
            ending = next((e for e in endings if name.endswith(e)), None)
            if ending:
                values = array("d")
                self.columns.setdefault(name, []).append(values)
                columns.append((i, name, values, *endings[ending]))
        for number, row in enumerate(rows, 1):
            if len(row) > len(header):
                raise ValueError(
                    f"{csv_path}: data row {number} has {len(row)} values for {len(header)} columns")
            for i, name, values, unit, low, high in columns:
                if name in self.problems:
                    continue
                # A row can end early and be sound: EnergyPlus leaves the columns at its end off
                # where they have no value, such as those of an hourly variable between the hours.
                if i >= len(row):
                    self.problems[name] = (
                        f"has no value: data row {number} has {len(row)} values and ends before "
                        f"column {i + 1}; the output is not complete")
                    continue
                value = finite(row[i])
                if not low <= value <= high:
                    self.problems[name] = (
                        f"is {shown(row[i])} in data row {number}, {value_range(low, high, unit)}")
                    continue
                values.append(value)

    def values(self, key: str, variable: str) -> list[float]:
        """The values as EnergyPlus wrote them."""
        name = column_name(key, variable)
        found = self.columns.get(name, [])
        if len(found) != 1:
            raise ValueError(
                f"the EnergyPlus output has {len(found)} columns, not one, for the {variable} "
                f"[{VARIABLES[variable][0]}] of {shown(key)} at each time step"
                + ("" if found else "; an output of an older harness can lack it: run it again without --reuse"))
        if name in self.problems:
            raise ValueError(f"the {variable} of {shown(key)} {self.problems[name]}")
        return found[0].tolist()

    def series(self, key: str, variable: str, scale: float = 1.0) -> list[float]:
        """The values as a replay takes them."""
        return [round(value * scale, ROUND) for value in self.values(key, variable)]


def to_steps(vals: list) -> list | float | bool:
    """Compress a series into vectors/v1 piecewise-constant form."""
    if all(v == vals[0] for v in vals):
        return vals[0]
    steps, last = [], object()
    for i, v in enumerate(vals):
        if v != last:
            steps.append({"t": i * STEP_S, "value": v})
            last = v
    return steps


def extract(csv_path: Path, loops: dict) -> dict:
    output = Output(csv_path)
    out = {}
    for lp, n in loops.items():
        pts = {
            "Outside_Air_Temperature_Sensor": output.series("Environment", "Site Outdoor Air Drybulb Temperature"),
            "Supply_Air_Temperature_Sensor": output.series(n["sat_node"], "System Node Temperature"),
            "Supply_Air_Temperature_Setpoint": output.series(n["sat_node"], "System Node Setpoint Temperature"),
            "Return_Air_Temperature_Sensor": output.series(n["rat_node"], "System Node Temperature"),
            "Mixed_Air_Temperature_Sensor": output.series(n["mat_node"], "System Node Temperature"),
            "Damper_Position_Command__Outside_Damper": output.series(lp, "Air System Outdoor Air Flow Fraction", 100.0),
        }
        pts["Fan_On_Off_Status__Supply_Fan"] = [
            w > FAN_ON_W for w in output.series(n["fan"], "Fan Electricity Rate")]
        if "clg_coil" in n:
            pts["Valve_Position_Command__Cooling_Valve"] = output.series(
                n["clg_coil"], "Cooling Coil Runtime Fraction", 100.0)
        pts["_htg_w"] = output.series(n["htg_coil"], "Heating Coil Heating Rate") \
            if "htg_coil" in n else [0.0] * len(pts["Outside_Air_Temperature_Sensor"])
        pts["_econ"] = output.series(lp, "Air System Outdoor Air Economizer Status")
        out[lp] = pts
    return out


# ------------------------------------------------- operating states

ALL_OS = {1, 2, 3, 4, 5}
OS_OVERRIDE: dict = {}   # rule-id -> set, only for cards whose prose defeats the parser


def parse_operating_states(s: str):
    """G36-style OS set from a card's operating_states frontmatter.

    Handles ranges (OS#2-#4), comma lists (OS 2, 3, 4), singletons, and
    a leading "all". Returns None when nothing parses — callers must treat
    that as an ERROR, never default to ALL_OS: the fleet sweep's two
    spurious FP clusters came from exactly that silent default.
    """
    s = s.strip().strip('"')
    out = set()
    for m in re.finditer(r'OS\s?#?\s?(\d)((?:\s*,\s*\d)*)(?:\s*[-–]\s*(?:OS\s?)?#?(\d))?', s):
        a, lst, b = m.groups()
        if b:
            out |= set(range(int(a), int(b) + 1))
        else:
            out.add(int(a))
            out |= {int(x) for x in re.findall(r'\d', lst or '')}
    if not out and re.match(r'(?i)^\s*"?all\b', s):
        return set(ALL_OS)
    return out or None


def rule_os_set(rid: str, card: Path):
    if rid in OS_OVERRIDE:
        return OS_OVERRIDE[rid]
    fm = card.read_text().split("---", 2)[1]
    m = re.search(r'^operating_states:\s*(.+)$', fm, re.M)
    got = parse_operating_states(m.group(1)) if m else None
    if got is None:
        sys.exit(f"{rid}: operating_states unparseable ({m.group(1)[:60] if m else 'missing'}) — "
                 "add an OS_OVERRIDE entry rather than defaulting")
    return got


SMOOTH_S = 1800   # 30 min smoothing over DX/burner cycling


def derive_os(pts: dict) -> list:
    "Per-tick OS from actuator signatures (APAR-style, host-side)."
    n = len(pts["Outside_Air_Temperature_Sensor"])
    raw_clg = [v > 2.0 for v in pts.get("Valve_Position_Command__Cooling_Valve", [0.0] * n)]
    raw_htg = [w > 1000.0 for w in pts["_htg_w"]]
    econ = [v >= 0.5 for v in pts["_econ"]]
    def smooth(sig):
        # majority-of-window, not any-of-window: a single compressor blip
        # must not reclassify half an hour of economizing as OS#3
        # (fleet-sweep artifact: AHU-0011 false cluster, 2026-08-18)
        smooth_ticks = max(1, SMOOTH_S // STEP_S)
        return [sum(sig[max(0, i - smooth_ticks):i + 1]) * 2
                > len(sig[max(0, i - smooth_ticks):i + 1])
                for i in range(n)]
    clg, htg = smooth(raw_clg), smooth(raw_htg)
    os_ = []
    for i in range(n):
        # heating takes precedence outright: under smoothing, htg and clg
        # can overlap at warmup transitions, and evaluating OS#2-4-scoped
        # rules during actual heating produced the AHU-0015 false
        # cluster (fleet sweep, 2026-08-18)
        if htg[i]:
            os_.append(1)
        elif econ[i] and clg[i]:
            os_.append(3)
        elif econ[i]:
            os_.append(2)
        elif clg[i]:
            os_.append(4)
        else:
            os_.append(0)   # vent-only: no rule's scoped state
    return os_

# --------------------------------------------------------------- rules

def card_points(card: Path) -> list[str]:
    fm = card.read_text().split("---", 2)[1]
    m = re.search(r"^points:\n((?:\s+-\s+\S+\n)+)", fm, re.M)
    return re.findall(r"-\s+(\S+)", m.group(1)) if m else []


def eligible_rules(families=("ahu",), mapped=None) -> dict:
    mapped = mapped or MAPPED_POINTS
    rules = {}
    for fam in families:
        for d in sorted((REPO / "faults" / fam).iterdir()):
            card = d / "card.md"
            if card.is_file():
                pts = card_points(card)
                if pts and set(pts) <= mapped:
                    rules[d.name] = {"dir": d, "points": pts}
    return rules

# -------------------------------------------------------------- replay

GATE_LEAD_S = 3600   # ignore assertions in the first hour after fan start:
                     # a real host suspends evaluation (NO_EVAL) while the
                     # precondition is unmet, so delay state accumulated
                     # overnight must be given time to clear.


OS_LEAD_S = 1800     # margin after entering a rule's scoped OS


def gated_windows(sf: list[bool], os_: list, allowed: set) -> list[tuple[int, int]]:
    """Fan-on ∩ scoped-OS intervals, shrunk by the lead margins."""
    ok = [on and (s in allowed) for on, s in zip(sf, os_)]
    wins, start = [], None
    for i, v in enumerate(ok + [False]):
        if v and start is None:
            start = i
        elif not v and start is not None:
            lead = GATE_LEAD_S if start == 0 else OS_LEAD_S
            a, b = start * STEP_S + lead, (i - 1) * STEP_S
            if b - a >= 1800:
                wins.append((a, b))
            start = None
    return wins


def write_case(directory: Path, rule_dir: Path, horizon: int, scenario: dict,
               site_values: dict | None = None) -> None:
    """Write one replay: the graph of the rule and one scenario.

    `site_values` maps a parameter of the card to the value of this plant. The copy of the graph
    gets it, and stays the shipped graph in everything else (AGENTS.md, standing rule 5).
    """
    if site_values:
        card, _ = read_card(rule_dir)
        write_copy(rule_dir / "graph.cxf.jsonld", rule_dir.name.lower().replace("-", "_"),
                   parameter_paths(card["params"], site_values), directory / "graph.cxf.jsonld")
    else:
        shutil.copyfile(rule_dir / "graph.cxf.jsonld", directory / "graph.cxf.jsonld")
    vectors = {
        "schema": "oce/vectors/v1",
        "clock": {"step_s": STEP_S, "horizon_s": horizon},
        "scenarios": [scenario],
    }
    (directory / "vectors.json").write_text(json.dumps(vectors))


def sampled_start_note(rid: str) -> str:
    """Say what the replay step means for a rule that counts starts at 60 s sample instants."""
    if STEP_S > 60:
        return (
            f"{rid} counts starts at 60 s sample instants and needs a frame at each, so at the "
            f"{STEP_S}s replay step it reads NO_EVAL throughout and its yFault expectation is vacuous."
        )
    return (
        f"{rid} counts starts at 60 s sample instants; cycles completed between two "
        f"{STEP_S}s replay frames remain unobservable."
    )


def emit_and_replay(building: str, loops_pts: dict, rules: dict, out: Path):
    replay = out / "replay"
    if replay.exists():
        shutil.rmtree(replay)
    horizon = None
    dirs = []
    for rid, r in rules.items():
        for lp, pts in loops_pts.items():
            n = len(next(iter(pts.values())))
            horizon = (n - 1) * STEP_S
            wins = gated_windows(pts["Fan_On_Off_Status__Supply_Fan"], derive_os(pts),
                                 rule_os_set(rid, r["dir"] / "card.md"))
            if not wins:
                continue
            d = replay / f"{rid}__{lp.replace(' ', '_')}"
            d.mkdir(parents=True)
            scen = {
                "name": f"{building}__{lp}".replace("-", "_").replace(" ", "_").lower(),
                "description": f"Healthy-baseline EnergyPlus week, {building} {lp}. "
                               "Host precondition (fan running) applied as expect "
                               f"windows with a {GATE_LEAD_S}s lead margin; any "
                               "FAIL is a false positive to explain.",
                "inputs": {p: to_steps(pts[p]) for p in r["points"]},  # noqa
                "expect": [{"output": "yFault", "from_s": a, "to_s": b,
                            "equals": False} for a, b in wins],
            }
            write_case(d, r["dir"], horizon, scen)
            dirs.append(d)
    return verify_cases(dirs, out / "verify.log")


# ================================================================ plants

PLANT_EXCLUDE = {
    "CHW-0001": "host-fitted kW/ton baseline placeholders — needs a per-plant fit first",
    "CHW-0002": "reset-class: prototype uses a constant scheduled CHW setpoint, fires by construction",
    "CHW-0008": "no independent final per-chiller BAS stage command; deriving command from status would make proof tautological",
    "HW-0001": "host-fitted baseline placeholders — needs a per-plant fit first",
    "HW-0002": "host-fitted baseline placeholders — needs a per-plant fit first",
    "HW-0008": "reset-class: constant scheduled HW setpoint, fires by construction",
    "HW-0007": "by-construction: constant HWST at low evening load IS the retuning condition it detects (no HWST reset in the prototype); verified firing correctly, Jan week",
    "PMP-0006": "requires a frozen expected-power model fitted on disjoint known-good per-pump data",
}
PLANT_MAPPED = {"Leaving_Chilled_Water_Temperature_Sensor", "Entering_Chilled_Water_Temperature_Sensor", "Leaving_Chilled_Water_Temperature_Setpoint", "Chiller_Load_Sensor", "Run_Status",
                "Pump_On_Off_Status__Hot_Water_Pump", "Leaving_Hot_Water_Temperature_Sensor", "Entering_Hot_Water_Temperature_Sensor", "Leaving_Hot_Water_Temperature_Setpoint",
                "Motor_Speed_Sensor__Hot_Water_Pump", "Outside_Air_Temperature_Sensor"}
PMP_MAPPED = {"Pump_On_Off_Status", "Water_Flow_Sensor", "Active_Power_Sensor"}
CHW_MACHINE_MAPPED = {"Leaving_Chilled_Water_Temperature_Sensor", "Leaving_Chilled_Water_Temperature_Setpoint", "Run_Status", "Chiller_Load_Sensor"}
TOWER_MAPPED = {"Entering_Condenser_Water_Temperature_Sensor", "Entering_Condenser_Water_Temperature_Setpoint",
                "Fan_On_Off_Status__Cooling_Tower_Fan", "Motor_Speed_Sensor__Cooling_Tower_Fan"}
# rule -> gate key; rules absent here replay ungated (lead margin only):
# unnecessary-operation rules must NOT be gated on the equipment they accuse.
PLANT_GATE = {"CHW-0004": "chw_load40", "HW-0004": "hw_on", "HW-0007": "hw_on",
              "HW-0010": "hw_tracking"}
PMP_ON_W = 0.0
# A boiler counts as firing from this part-load ratio on. Below it the simulation gives a fire that
# no burner holds.
MIN_FIRING_RATIO = 0.0005
WATER_DENSITY_KG_M3 = 997.0


def loop_components(b: dict, pl: dict, side: str) -> list[tuple[str, str]]:
    """The (type, name) of everything on the supply ("plant") or "demand" branches of a PlantLoop."""
    list_name = str(pl.get(f"{side}_side_branch_list_name"))
    branch_list = objects(b, "BranchList").get(list_name, {})
    branches = objects(b, "Branch")
    components = []
    for branch in dict.fromkeys(
            str(entry.get("branch_name")) for entry in list_in(branch_list, "branches", shown(list_name))):
        for component in list_in(branches.get(branch, {}), "components", f"the branch {shown(branch)}"):
            components.append(tuple(
                name_in(component, field, f"a component of the branch {shown(branch)}")
                for field in ("component_object_type", "component_name")))
    return list(dict.fromkeys(components))


def plant_side_component_names(b: dict, pl: dict, object_types: set[str]) -> list[str]:
    """Return exact supply-side equipment membership from PlantLoop topology."""
    return list(dict.fromkeys(
        name for kind, name in loop_components(b, pl, "plant") if kind in object_types))


# The chillers whose output the harness reads, and the object types that make no cooling.
CHILLER_TYPES = ("Chiller:Electric:ReformulatedEIR", "Chiller:Electric:EIR")
PASSIVE_TYPES = ("PIPE:", "PUMP:", "HEADEREDPUMPS:")
# The object that joins the primary and the secondary loop of a decoupled plant.
BRIDGE_TYPE = "HEATEXCHANGER:FLUIDTOFLUID"


def loop_equipment(b: dict, pl: dict, side: str) -> set[tuple[str, str]]:
    """The (type, name) of the equipment on one side of a loop, without pumps and pipes.

    EnergyPlus does not tell upper from lower case in names, so both are in upper case.
    """
    return {(str(kind).upper(), str(name).upper()) for kind, name in loop_components(b, pl, side)
            if not str(kind).upper().startswith(PASSIVE_TYPES)}


def equipment_names(items) -> str:
    return shown(", ".join(f"{kind} {item}" for kind, item in sorted(items)) or "none")


def check_loop_chillers(b: dict, name: str, pl: dict) -> None:
    """Refuse a model where the outputs of the chillers do not add up to the load of the loop.

    The harness reads every chiller of `CHILLER_TYPES` in the model. The sum of their outputs is
    the load of this loop only when they are exactly the cooling equipment on its supply
    branches, by type and name: a second chilled water loop, or a cooling source that the
    harness does not read, makes the sum too high or too low without any other sign.
    """
    read = {(kind.upper(), chiller.upper()) for kind in CHILLER_TYPES for chiller in objects(b, kind)}
    equipment = loop_equipment(b, pl, "plant")
    if not read or read != equipment:
        raise ValueError(
            f"the chillers that the harness reads in this model ({equipment_names(read)}) are not exactly the "
            f"equipment on the supply branches of the loop {shown(name)} ({equipment_names(equipment)}), so "
            "the sum of their outputs is not the cooling output of the loop that CHW-0004 is gated "
            "on; a model with two chilled water loops is not supported")


def decoupling(b: dict, pl: dict) -> tuple[bool, set[tuple[str, str]]]:
    """What sets the loop `pl` apart from its coils: a common pipe, and heat exchangers it serves."""
    return (str(pl.get("common_pipe_simulation") or "None").upper() != "NONE",
            {item for item in loop_equipment(b, pl, "demand") if item[0] == BRIDGE_TYPE})


def check_loop_boilers(b: dict, name: str, pl: dict) -> None:
    """Refuse a heating plant that can have coils on another loop than its boilers.

    The card of HW-0004 asks for the secondary headers of such a plant. The harness reads the rule
    at the loop of the boilers only, and there a healthy delta-T can hide a low one at the coils.
    """
    common_pipe, bridges = decoupling(b, pl)
    if common_pipe or bridges:
        reason = "has a common pipe" if common_pipe else f"serves a heat exchanger ({equipment_names(bridges)})"
        raise ValueError(
            f"the loop of the boilers {shown(name)} {reason}, so coils can be on a secondary loop. "
            "HW-0004 is read at the secondary headers of such a plant, and the harness does not read "
            "those of a heating plant")


def secondary_headers(b: dict, name: str, pl: dict) -> dict | None:
    """The headers that serve the coils of a decoupled plant; None where the loop of the chillers does.

    The card of CHW-0004 asks for the temperatures where the coils are. The loop `pl` holds the
    chillers. EnergyPlus has two shapes of a decoupled plant:

    - a common pipe inside the loop: its demand side is the secondary loop;
    - a second loop behind heat exchangers: they are all that the primary loop serves, and the
      whole supply side of the second loop.

    Every other shape is refused: the harness cannot tell where its coils are, and must not read
    the primary loop in place of the secondary headers.
    """
    def refuse(reason: str):
        raise ValueError(
            f"the secondary headers of the chilled water loop {shown(name)}, where CHW-0004 is "
            f"read, are not known: {reason}")

    served = loop_equipment(b, pl, "demand")
    common_pipe, bridges = decoupling(b, pl)
    if not bridges:
        owner = f"the loop {shown(name)}"
        return {"name": name, "out_node": name_in(pl, "demand_side_inlet_node_name", owner),
                "in_node": name_in(pl, "demand_side_outlet_node_name", owner)} if common_pipe else None
    if common_pipe:
        refuse("the loop has a common pipe and also serves a heat exchanger "
               f"({equipment_names(bridges)})")
    if served != bridges:
        refuse(f"the loop serves other equipment beside a heat exchanger ({equipment_names(served)})")
    behind = {other: loop for other, loop in objects(b, "PlantLoop").items()
              if other != name and bridges & loop_equipment(b, loop, "plant")}
    if len(behind) != 1:
        refuse(f"{len(behind)} loops, not one, have its heat exchangers ({equipment_names(bridges)}) "
               "on their supply branches")
    (other, loop), = behind.items()
    supply = loop_equipment(b, loop, "plant")
    if supply != bridges:
        refuse(f"the supply branches of {shown(other)} hold {equipment_names(supply)}, and not "
               f"exactly its heat exchangers ({equipment_names(bridges)})")
    owner = f"the loop {shown(other)}"
    return {"name": other, "out_node": name_in(loop, "plant_side_outlet_node_name", owner),
            "in_node": name_in(loop, "plant_side_inlet_node_name", owner)}


def plant_nodes(b: dict) -> dict:
    """CHW + HW loop node/equipment map (DOE prototype shapes)."""
    out = {}
    for name, pl in objects(b, "PlantLoop").items():
        def entry_of(owner=f"the loop {shown(name)}", pl=pl, name=name):
            return {"name": name,
                    "out_node": name_in(pl, "plant_side_outlet_node_name", owner),
                    "in_node": name_in(pl, "plant_side_inlet_node_name", owner),
                    "sp_node": name_in(pl, "loop_temperature_setpoint_node_name", owner)}

        if any(name.startswith(p) for p in ("CoolSys", "CHW")) and "Demand" not in name:
            entry = entry_of()
            entry["chillers"] = [c for kind in CHILLER_TYPES for c in objects(b, kind)]
            check_loop_chillers(b, name, pl)
            entry["secondary"] = secondary_headers(b, name, pl)
            out["chw"] = entry
        elif any(name.startswith(p) for p in ("HeatSys", "HW")) and "SWH" not in name:
            entry = entry_of()
            entry["boilers"] = plant_side_component_names(
                b, pl, {"Boiler:HotWater"})
            entry["pumps"] = plant_side_component_names(
                b, pl, {"Pump:VariableSpeed", "Pump:ConstantSpeed",
                        "HeaderedPumps:VariableSpeed", "HeaderedPumps:ConstantSpeed"})
            if not entry["boilers"] or not entry["pumps"]:
                raise ValueError(
                    f"{name}: HW loop topology must identify at least one boiler and pump")
            check_loop_boilers(b, name, pl)
            out["hw"] = entry
    for name, cl in objects(b, "CondenserLoop").items():
        owner = f"the condenser loop {shown(name)}"
        out["tower"] = {"out_node": name_in(cl, "condenser_side_outlet_node_name", owner),
                        "in_node": name_in(cl, "condenser_side_inlet_node_name", owner),
                        "sp_node": name_in(cl, "condenser_loop_temperature_setpoint_node_name", owner),
                        "t5_towers": list(objects(b, "CoolingTower:VariableSpeed")),
                        "towers": [tower for kind in ("VariableSpeed", "SingleSpeed", "TwoSpeed")
                                   for tower in objects(b, f"CoolingTower:{kind}")]}
    return out


def patch_plant(b: dict, pn: dict, begin, end) -> dict:
    b = json.loads(json.dumps(b))
    configure_period_and_timestep(b, begin, end)
    b["Output:Variable"] = objects(b, "Output:Variable")
    def req(key, var):
        n = f"simharness {len(b['Output:Variable'])}"
        b["Output:Variable"][n] = {"key_value": key, "variable_name": var,
                                   "reporting_frequency": "Timestep"}
    req("Environment", "Site Outdoor Air Drybulb Temperature")
    if "chw" in pn:
        c = pn["chw"]
        req(c["out_node"], "System Node Temperature")
        req(c["in_node"], "System Node Temperature")
        req(c["sp_node"], "System Node Setpoint Temperature")
        if c["secondary"]:
            req(c["secondary"]["out_node"], "System Node Temperature")
            req(c["secondary"]["in_node"], "System Node Temperature")
        for ch in c["chillers"]:
            req(ch, "Chiller Part Load Ratio")
            req(ch, "Chiller Evaporator Cooling Rate")
            req(ch, "Chiller Electricity Rate")
            req(ch, "Chiller Evaporator Outlet Temperature")
    if "tower" in pn:
        tw = pn["tower"]
        req("Environment", "Site Outdoor Air Wetbulb Temperature")
        req(tw["out_node"], "System Node Temperature")
        req(tw["in_node"], "System Node Temperature")
        req(tw["sp_node"], "System Node Setpoint Temperature")
        for c in tw["towers"]:
            req(c, "Cooling Tower Fan Electricity Rate")
        for c in tw["t5_towers"]:
            req(c, "Cooling Tower Outlet Temperature")
            req(c, "Cooling Tower Air Flow Rate Ratio")
            req(c, "Cooling Tower Fan Part Load Ratio")
            req(c, "Cooling Tower Operating Cells Count")
            req(c, "Cooling Tower Mass Flow Rate")
            req(c, "Cooling Tower Heat Transfer Rate")
    if "hw" in pn:
        h = pn["hw"]
        req(h["out_node"], "System Node Temperature")
        req(h["in_node"], "System Node Temperature")
        req(h["sp_node"], "System Node Setpoint Temperature")
        for bo in h["boilers"]:
            req(bo, "Boiler Part Load Ratio")
        for p in h["pumps"]:
            req(p, "Pump Electricity Rate")
            req(p, "Pump Mass Flow Rate")
    return b


def sizing_result(eio_path: Path, loop: str, field: str, what: str) -> str:
    """The text of one field of a plant loop in the sizing results of the run, `eplusout.eio`.

    `field` is the name with its unit, such as "Design Capacity [W]". A value in another unit is
    another field, so it is not found. `what` says in a refusal what is missing.
    """
    if not eio_path.is_file():
        raise ValueError(f"no sizing results at {eio_path}: the {what} of {shown(loop)} is not known")
    wanted = ["COMPONENT SIZING INFORMATION", "PLANTLOOP", loop.upper(), field.upper()]
    text = None
    for line in read_lines(eio_path):
        *names, value = line.split(",", len(wanted))
        if [name.strip().upper() for name in names] != wanted:
            continue
        if not line.endswith("\n"):
            raise ValueError(
                f"{eio_path}: the file ends inside the line with the {what} of "
                f"{shown(loop)}, so its value can be cut off; run EnergyPlus again")
        value = value.strip()
        if text is not None and value != text:
            raise ValueError(
                f"{eio_path}: two {what}s for {shown(loop)}, {shown(text)} and {shown(value)}")
        text = value
    if text is None:
        raise ValueError(
            f"{eio_path}: no {field!r} for the plant loop {shown(loop)}; "
            "the loop must be sized by the run that is replayed")
    return text


# What a plant can be designed for. The limits of the supply temperature refuse a value in °F that is
# labelled [C]: chilled water that does not freeze has 32 °F or more, and a heating loop above
# 37.8 °C has more than 100 °F. The examples of EnergyPlus have chilled water of 0.5 to 15 °C, heating
# loops of 30 to 82 °C, and differences of 2 to 18 K.
DESIGN_LOAD_W = (100.0, 1e9)
DESIGN_SUPPLY_C = {"chw": (-10.0, 25.0), "hw": (20.0, 100.0)}
DESIGN_DELTA_T_K = (1.0, 50.0)


def loop_design_load_w(eio_path: Path, loop: str) -> float:
    """The design cooling load of a plant loop, from the sizing results of the same run.

    EnergyPlus writes it to `eplusout.eio` as the "Design Capacity [W]" of the PlantLoop. It is
    not the installed capacity: chillers with a capacity of their own can be larger or smaller.
    """
    text = sizing_result(eio_path, loop, "Design Capacity [W]", "design load")
    design = finite(text)
    low, high = DESIGN_LOAD_W
    if not low <= design <= high:
        raise ValueError(
            f"{eio_path}: the design load of {shown(loop)} is {shown(text)}, {value_range(low, high, 'W')}")
    return design


def loop_design_delta_t_k(eio_path: Path, loop: str, kind: str) -> float:
    """The design delta-T of a chilled water ("chw") or heating ("hw") loop in K, from the sizing
    results of the same run.

    EnergyPlus 25.1 writes the "Design Return Temperature [C]" of every loop as the supply
    temperature minus the design difference, also for a cooling loop, where the water in fact
    returns warmer (6.67 and -1.66 for a loop of 8.33 K). So supply minus return is the design
    delta-T of a heating and of a cooling loop, and one of 0 or below is refused.
    """
    supply, back = (
        sizing_result(eio_path, loop, f"Design {side} Temperature [C]", f"design {side.lower()} temperature")
        for side in ("Supply", "Return"))
    low, high = DESIGN_SUPPLY_C[kind]
    if not low <= finite(supply) <= high:
        raise ValueError(
            f"{eio_path}: the design supply temperature of {shown(loop)} is {shown(supply)}, "
            f"{value_range(low, high, '°C')}")
    design = round(finite(supply) - finite(back), 5)  # the digits that EnergyPlus writes
    low, high = DESIGN_DELTA_T_K
    if not low <= design <= high:
        raise ValueError(
            f"{eio_path}: the design delta-T of {shown(loop)} is {value_range(low, high, 'K')}: "
            f"its design supply temperature is {shown(supply)} and its design return temperature "
            f"{shown(back)}, which EnergyPlus writes as supply minus delta-T")
    return design


# A full set of spare chillers and cold condenser water (120% of the design capacity each) make
# 240% of the design load. A loop above 300% has a wrong cooling rate or a wrong design load.
MAX_LOAD_PERCENT = 300.0


def loop_load_percent(outputs: list[list[float]], design_w: float) -> list[float]:
    """The load signal of CHW-0004: the output of the whole loop in percent of its design load.

    `outputs` holds the cooling rates in W of every chiller of the loop, one list per chiller. A
    rate below 0 is the rounding of a chiller of megawatts that is off.
    """
    load = []
    for number, rates in enumerate(zip(*outputs, strict=True), 1):
        percent = sum(max(rate, 0.0) for rate in rates) / design_w * 100.0
        if not percent <= MAX_LOAD_PERCENT:
            raise ValueError(
                f"data row {number}: the chillers make {percent}% of the design load of "
                f"{design_w:.4g} W, above the limit of {MAX_LOAD_PERCENT:.0f}% for a plausible "
                "loop; a cooling rate or the design load is wrong")
        load.append(round(percent, ROUND))
    return load


@dataclass(frozen=True)
class DeltaTPlace:
    """One place where a low delta-T rule is read.

    `counted` is False for a place that the card does not ask for: an alarm there shows what a
    wrong binding does, and is no false alarm of the rule. `suffix` names its replay.
    """

    where: str
    points: dict
    design_delta_t: float
    counted: bool = True
    suffix: str = ""


def extract_plant(csv_path: Path, pn: dict) -> dict:
    output = Output(csv_path)
    oat = output.series("Environment", "Site Outdoor Air Drybulb Temperature")
    eio_path = csv_path.with_name("eplusout.eio")
    fams = {}
    places = fams["_delta_t_places"] = {}
    if "chw" in pn:
        c = pn["chw"]
        plrs = [output.series(ch, "Chiller Part Load Ratio") for ch in c["chillers"]]
        powers = [output.series(ch, "Chiller Electricity Rate") for ch in c["chillers"]]
        leaving = [output.series(ch, "Chiller Evaporator Outlet Temperature")
                   for ch in c["chillers"]]
        design_w = loop_design_load_w(eio_path, c["name"])
        load = loop_load_percent(
            [output.values(ch, "Chiller Evaporator Cooling Rate") for ch in c["chillers"]], design_w)
        print(f"{c['name']}: design cooling load {design_w:.0f} W from the sizing results")
        loop_chwst = output.series(c["out_node"], "System Node Temperature")
        loop_sp = output.series(c["sp_node"], "System Node Setpoint Temperature")
        fams["chw"] = {
            "Outside_Air_Temperature_Sensor": oat,
            "Leaving_Chilled_Water_Temperature_Sensor": loop_chwst,
            "Entering_Chilled_Water_Temperature_Sensor": output.series(c["in_node"], "System Node Temperature"),
            "Leaving_Chilled_Water_Temperature_Setpoint": loop_sp,
            # Not the part-load ratio: that is the output of one chiller against
            # its capacity at the present temperatures (#505).
            "Chiller_Load_Sensor": load,
        }
        primary_k = loop_design_delta_t_k(eio_path, c["name"], "chw")
        if c["secondary"]:
            headers = c["secondary"]
            places["CHW-0004"] = [
                DeltaTPlace(
                    f"secondary headers ({headers['name']})",
                    fams["chw"] | {
                        "Leaving_Chilled_Water_Temperature_Sensor":
                            output.series(headers["out_node"], "System Node Temperature"),
                        "Entering_Chilled_Water_Temperature_Sensor":
                            output.series(headers["in_node"], "System Node Temperature"),
                    },
                    loop_design_delta_t_k(eio_path, headers["name"], "chw")),
                DeltaTPlace(f"primary loop ({c['name']}), not counted", fams["chw"], primary_k,
                            counted=False, suffix="__primary_loop"),
            ]
        else:
            places["CHW-0004"] = [
                DeltaTPlace(f"loop of the chillers and the coils ({c['name']})", fams["chw"], primary_k)]
        fams["_chillers"] = {
            ch: {
                # EnergyPlus exposes no independent BAS final stage command.
                # Strictly positive machine electricity is disclosed as run
                # proof; it is never copied back into a fabricated command.
                "Run_Status": [v > 0.0 for v in power],
                "Chiller_Load_Sensor": [round(v * 100.0, ROUND) for v in plr],
                # Direct per-machine evaporator leaving temperature. The
                # common supply setpoint is accepted only for this prototype,
                # whose parallel chillers share that plant control target.
                "Leaving_Chilled_Water_Temperature_Sensor": lwt,
                "Leaving_Chilled_Water_Temperature_Setpoint": loop_sp,
            }
            for ch, plr, power, lwt in zip(c["chillers"], plrs, powers, leaving)
        }
    if "tower" in pn:
        tw = pn["tower"]
        fan_w = [output.series(c, "Cooling Tower Fan Electricity Rate") for c in tw["towers"]]
        fan_by_tower = dict(zip(tw["towers"], fan_w))
        loop_sp = output.series(tw["sp_node"], "System Node Setpoint Temperature")
        fams["tower"] = {
            "Outside_Air_Temperature_Sensor": oat,
            "Outside_Air_Wet_Bulb_Temperature_Sensor": output.series("Environment", "Site Outdoor Air Wetbulb Temperature"),
            "Entering_Condenser_Water_Temperature_Sensor": output.series(tw["out_node"], "System Node Temperature"),
            "Leaving_Condenser_Water_Temperature_Sensor": output.series(tw["in_node"], "System Node Temperature"),
            "tower_fan_on": [max(v) > 100.0 for v in zip(*fan_w)],
        }
        fams["_towers"] = {
            tower: {
                # Native per-object outlet temperature. The common
                # condenser-loop outlet setpoint is accepted only when the
                # parallel tower objects actually share this target.
                "Entering_Condenser_Water_Temperature_Sensor": output.series(tower, "Cooling Tower Outlet Temperature"),
                "Entering_Condenser_Water_Temperature_Setpoint": loop_sp,
                # Strictly positive native fan electricity is the
                # per-object run proof; free-convection airflow alone does
                # not satisfy this Boolean gate.
                "Fan_On_Off_Status__Cooling_Tower_Fan": [v > 0.0 for v in watts],
                # Native effective airflow ratio, not mechanical VFD
                # feedback. It is preferable to inverting the cubic fan
                # power curve near the 30% rule threshold.
                "Motor_Speed_Sensor__Cooling_Tower_Fan": output.series(tower, "Cooling Tower Air Flow Rate Ratio", 100.0),
                "_fan_plr": output.series(tower, "Cooling Tower Fan Part Load Ratio"),
                "_cells": output.series(tower, "Cooling Tower Operating Cells Count"),
                "_mass_flow": output.series(tower, "Cooling Tower Mass Flow Rate"),
                "_heat_rejection": output.series(tower, "Cooling Tower Heat Transfer Rate"),
            }
            for tower in tw["t5_towers"]
            for watts in [fan_by_tower[tower]]
        }
    if "hw" in pn:
        h = pn["hw"]
        ratios = [output.values(bo, "Boiler Part Load Ratio") for bo in h["boilers"]]
        pump_w = [output.series(p, "Pump Electricity Rate") for p in h["pumps"]]
        flows = [output.series(p, "Pump Mass Flow Rate") for p in h["pumps"]]
        fmax = max(v for row in flows for v in row) or 1.0
        fams["hw"] = {
            "Outside_Air_Temperature_Sensor": oat,
            "Leaving_Hot_Water_Temperature_Sensor": output.series(h["out_node"], "System Node Temperature"),
            "Entering_Hot_Water_Temperature_Sensor": output.series(h["in_node"], "System Node Temperature"),
            "Leaving_Hot_Water_Temperature_Setpoint": output.series(h["sp_node"], "System Node Setpoint Temperature"),
            # The part-load ratio of the boilers of the loop is the simulation's
            # disclosed firing-status proxy.
            "Run_Status": [max(v) >= MIN_FIRING_RATIO for v in zip(*ratios)],
            # Same-loop native mass flow is a stronger circulation proxy than
            # pump power here: the variable-speed prototype legitimately draws
            # only single-digit watts at low flow.
            "Pump_On_Off_Status__Hot_Water_Pump": [max(v) > 0.0 for v in zip(*flows)],
            # VFD speed proxy: pump mass-flow fraction of observed max x100
            # (affinity-law approximation; documented proxy)
            "Motor_Speed_Sensor__Hot_Water_Pump": [round(max(v) / fmax * 100.0, ROUND) for v in zip(*flows)],
        }
        places["HW-0004"] = [DeltaTPlace(f"loop of the boilers ({h['name']})", fams["hw"],
                                         loop_design_delta_t_k(eio_path, h["name"], "hw"))]
        fams["_pumps"] = {
            p: {
                # EnergyPlus has no independent proof point in this prototype;
                # disclose any strictly positive pump active power as the
                # per-pump run-status proxy. A 100 W cutoff is invalid here:
                # this variable-speed pump legitimately draws single-digit W.
                "Pump_On_Off_Status": [v > PMP_ON_W for v in watts],
                # Native pump mass flow is a nonnegative branch magnitude. The
                # density conversion supports PMP-0005 yFault FPR only, not its
                # signed direction outputs or a reverse-flow TPR claim.
                "Water_Flow_Sensor": [round(v * 1000.0 / WATER_DENSITY_KG_M3, ROUND)
                              for v in mass_flow],
                "Active_Power_Sensor": [round(v / 1000.0, ROUND) for v in watts],
            }
            for p, watts, mass_flow in zip(h["pumps"], pump_w, flows)
        }
    return fams


def plant_gate_windows(key: str | None, pts: dict, n: int) -> list:
    """Expect windows for one plant rule over a run of `n` samples.

    A rule with no gate (`key` is None) is asserted from the end of the lead
    margin to the last sample. A run that ends before the margin does has no
    tick to assert on, so it is refused here: the window would end before it
    starts, which the verifier refuses as comparing nothing.
    """
    if key is None:
        last = (n - 1) * STEP_S
        if last < GATE_LEAD_S:
            raise ValueError(
                f"run too short for an ungated rule: {n} sample(s) at {STEP_S}s end at "
                f"{last}s, before the {GATE_LEAD_S}s lead margin is over, so the window "
                f"{GATE_LEAD_S}..{last}s would hold no tick and compare nothing; "
                f"simulate a period that runs at least {GATE_LEAD_S}s")
        return [(GATE_LEAD_S, last)]
    if key == "chw_load40":
        ok = [v > 40.0 for v in pts["Chiller_Load_Sensor"]]
    elif key == "chiller_loaded20":
        ok = [s and load > 20.0 for s, load in
              zip(pts["Run_Status"], pts["Chiller_Load_Sensor"])]
    elif key == "hw_on":
        ok = [boiler and pump for boiler, pump in
              zip(pts["Run_Status"], pts["Pump_On_Off_Status__Hot_Water_Pump"])]
    elif key == "hw_tracking":
        ok = [boiler and pump for boiler, pump in
              zip(pts["Run_Status"], pts["Pump_On_Off_Status__Hot_Water_Pump"])]
    else:
        raise KeyError(key)
    wins, start, state = [], None, None
    for i, v in enumerate(list(ok) + [False]):
        current = round(pts["Leaving_Hot_Water_Temperature_Setpoint"][i], 3) \
            if key == "hw_tracking" and i < n else None
        if v and (start is None or current != state):
            if start is not None:
                a, b_ = start * STEP_S + OS_LEAD_S, (i - 1) * STEP_S
                if b_ - a >= 1800:
                    wins.append((a, b_))
            start, state = i, current
        elif not v and start is not None:
            a, b_ = start * STEP_S + OS_LEAD_S, (i - 1) * STEP_S
            if b_ - a >= 1800:
                wins.append((a, b_))
            start, state = None, None
    return wins


# rule -> (supply, return, load signal, the card's parameter for the floor of that signal, 1 if a
# healthy loop returns warmer than it supplies and -1 if colder)
DELTA_T_RULES = {
    "CHW-0004": ("Leaving_Chilled_Water_Temperature_Sensor", "Entering_Chilled_Water_Temperature_Sensor",
                 "Chiller_Load_Sensor", "min_load_for_eval", 1),
    "HW-0004": ("Leaving_Hot_Water_Temperature_Sensor", "Entering_Hot_Water_Temperature_Sensor",
                "Motor_Speed_Sensor__Hot_Water_Pump", "min_pump_speed_for_eval", -1),
}


def delta_t_summary(rid: str, params: dict, place: DeltaTPlace, wins: list) -> str:
    """What a run says about a low delta-T rule at one place, for the card to quote.

    A pass alone does not say it: a run in which the gate of the rule (its yLoadOk) never stays
    open for `alarm_delay` cannot alarm, whatever the delta-T is. So this counts the evaluated
    ticks at which the gate has been open that long, and gives the longest time without a break
    in which the delta-T was below the alarm line with the gate open, over the whole run. One
    sample stands for one replay step.
    """
    supply, back, load, floor, sign = DELTA_T_RULES[rid]
    delta_t = [sign * (r - s) for s, r in zip(place.points[supply], place.points[back], strict=True)]
    line = place.design_delta_t * params["low_dt_fraction"]["default"]
    gate = [value > params[floor]["default"] for value in place.points[load]]
    longest = low = open_for = 0
    could_alarm = []
    for value, ok in zip(delta_t, gate, strict=True):
        low = low + 1 if ok and value < line else 0
        longest = max(longest, low)
        open_for = open_for + 1 if ok else 0
        could_alarm.append((open_for - 1) * STEP_S >= params["alarm_delay"]["default"])
    ticks = [i for a, b in wins for i in range(a // STEP_S, b // STEP_S + 1)]
    return (
        f"design delta-T {place.design_delta_t:g} K, alarm below {line:g} K; {len(wins)} window(s), "
        f"{len(ticks)} evaluated tick(s), {sum(gate[i] for i in ticks)} with the gate of the rule "
        f"open, {sum(could_alarm[i] for i in ticks)} where it could alarm; "
        f"lowest delta-T {min(delta_t[i] for i in ticks):.2f} K; longest time below the line with "
        f"the gate open {longest * STEP_S / 60:g} min")


def emit_delta_t_cases(rid: str, rule_dir: Path, places: list, replay: Path,
                       building: str) -> tuple[list[Path], set[str]]:
    """Write one replay per place with the design delta-T of its loop.

    Returns the replays, and the names of those whose alarm is no false alarm of the rule.
    """
    params = read_card(rule_dir)[0]["params"]
    dirs, not_counted = [], set()
    for place in places:
        pts = place.points
        n = len(pts["Outside_Air_Temperature_Sensor"])
        wins = plant_gate_windows(PLANT_GATE[rid], pts, n)
        if not wins:
            print(f"  {rid} at the {place.where}: no gated windows this period")
            continue
        print(f"  {rid} at the {place.where}: {delta_t_summary(rid, params, place, wins)}")
        description = (
            f"Healthy-baseline EnergyPlus week ({building}), read at the {place.where}. "
            f"design_delta_t is {place.design_delta_t:g} K, from the sizing results of the run. ")
        expect = [("yFault", False)]
        if rid == "CHW-0004":
            description += (
                "The load is the summed evaporator cooling rate of the chillers in percent of the "
                f"design load of their loop. Windows begin {OS_LEAD_S} s after it passes 40%, and the "
                "rule must judge in all of them. ")
            # A rule that does not judge never alarms. This catches a gate of the rule that is closed
            # inside a window: a higher floor in its graph, or an input below the load that made the
            # windows. A load that is wrong in `Chiller_Load_Sensor` itself moves the windows with
            # it and passes; the tests of the load and the counts that a card quotes catch that.
            expect.append(("yLoadOk", True))
        description += (
            "An alarm is a false positive." if place.counted else
            "The card does not ask for this place, so an alarm here is no false positive of the rule.")
        d = replay / f"{rid}{place.suffix}"
        d.mkdir(parents=True)
        write_case(d, rule_dir, (n - 1) * STEP_S, {
            "name": f"{building}_{rid.split('-')[0]}{place.suffix}".replace("-", "_").replace(".", "_").lower(),
            "description": description,
            "inputs": {p: to_steps(pts[p]) for p in card_points(rule_dir / "card.md")},
            "expect": [{"output": output, "from_s": a, "to_s": b, "equals": value}
                       for output, value in expect for a, b in wins],
        }, {"design_delta_t": place.design_delta_t})
        dirs.append(d)
        if not place.counted:
            not_counted.add(d.name)
    return dirs, not_counted


def tower_0005_gate_windows(pts: dict, n: int) -> list:
    """Settled, loaded, heat-rejecting windows for the tower-object replay."""
    valid = [
        status and speed > 30.0 and fan_plr >= 0.999 and cells > 0.0
        and flow > 0.0 and heat > 0.0
        for status, speed, fan_plr, cells, flow, heat in zip(
            pts["Fan_On_Off_Status__Cooling_Tower_Fan"], pts["Motor_Speed_Sensor__Cooling_Tower_Fan"], pts["_fan_plr"],
            pts["_cells"], pts["_mass_flow"], pts["_heat_rejection"]
        )
    ]
    wins, start, state = [], None, None
    for i in range(n + 1):
        if i < n:
            current = (round(pts["Entering_Condenser_Water_Temperature_Setpoint"][i], 3), pts["_cells"][i])
            ok = valid[i]
        else:
            current, ok = None, False
        if ok and (start is None or current != state):
            if start is not None:
                a, b_ = start * STEP_S + OS_LEAD_S, (i - 1) * STEP_S
                if b_ - a >= 600:
                    wins.append((a, b_))
            start, state = i, current
        elif not ok and start is not None:
            a, b_ = start * STEP_S + OS_LEAD_S, (i - 1) * STEP_S
            if b_ - a >= 600:
                wins.append((a, b_))
            start, state = None, None
    return wins



# ================================================================ vavcal

def vavcal(b, bdir, out, epw, begin, end, args):
    """Healthy VAV error-signal statistics for CUSUM calibration.

    Computes, per zone over occupied/fan-on ticks: Temperror (piecewise
    zone-temp error vs the dual setpoints, VPACC eq. form) and dTerror
    (terminal discharge temp minus the AHU SAT broadcast, reheat off).
    Emits vavcal.json with per-channel mean/std medians across zones —
    the normal-operation statistics NIST/PIER §5.1.5 says k and h must
    come from.
    """
    zones = {
        name: {"out_node": name_in(t, "air_outlet_node_name", f"the air terminal {shown(name)}"),
               "rht_coil": t.get("reheat_coil_name")}
        for name, t in objects(b, "AirTerminal:SingleDuct:VAV:Reheat").items()}
    sat_nodes = {
        name: name_in(loop, "supply_side_outlet_node_names", f"the air loop {shown(name)}")
        for name, loop in objects(b, "AirLoopHVAC").items()}
    stats_b = json.loads(json.dumps(b))
    configure_period_and_timestep(stats_b, begin, end)
    stats_b["Output:Variable"] = objects(stats_b, "Output:Variable")
    def req(key, var):
        n = f"simharness {len(stats_b['Output:Variable'])}"
        stats_b["Output:Variable"][n] = {"key_value": key, "variable_name": var,
                                         "reporting_frequency": "Timestep"}
    req("*", "Zone Mean Air Temperature")
    req("*", "Zone Thermostat Heating Setpoint Temperature")
    req("*", "Zone Thermostat Cooling Setpoint Temperature")
    for z in zones.values():
        req(z["out_node"], "System Node Temperature")
        if z["rht_coil"]:
            req(z["rht_coil"], "Heating Coil Heating Rate")
    for node in sat_nodes.values():
        req(node, "System Node Temperature")
    pj = out / "patched.epjson"
    pj.write_text(json.dumps(stats_b))
    csv_path = out / "ep" / "eplusout.csv"
    if not (args.reuse and csv_path.is_file()):
        print(f"vavcal: {len(zones)} terminals; running EnergyPlus…")
        csv_path = run_energyplus(pj, epw, out / "ep")
    validate_csv_timeline(csv_path, begin, end)
    output = Output(csv_path)
    import statistics as st
    temperr_stats, dterr_stats = [], []
    sats = {lp: output.series(node, "System Node Temperature") for lp, node in sat_nodes.items()}
    for tname, z in zones.items():
        zone_key = None
        for h in output.names:
            if h.upper().endswith(column_name("", "Zone Mean Air Temperature")):
                zk = h.split(":")[0]
                if zk.upper() in tname.upper() or tname.upper().startswith(zk.upper()):
                    zone_key = zk
                    break
        if not zone_key:
            continue
        zt = output.series(zone_key, "Zone Mean Air Temperature")
        hs = output.series(zone_key, "Zone Thermostat Heating Setpoint Temperature")
        cs = output.series(zone_key, "Zone Thermostat Cooling Setpoint Temperature")
        dat = output.series(z["out_node"], "System Node Temperature")
        rht = output.series(z["rht_coil"], "Heating Coil Heating Rate") \
            if z["rht_coil"] else [0.0] * len(zt)
        lp = None
        for l in sats:                       # PACU_VAV_bot ↔ "…_bot…"/"…_bottom…"
            tag = l.upper().split("_")[-1]        # BOT / MID / TOP
            if tag and (f"_{tag}" in tname.upper() or f"_{tag.lower()}" in tname.lower()
                        or tag in tname.upper().replace("BOTTOM", "BOT")):
                lp = l
                break
        sat = sats[lp] if lp else None
        te = [ (t - c) if t > c else (t - h) if t < h else 0.0
               for t, h, c in zip(zt, hs, cs) ]
        occ = [h > 15.0 for h in hs]     # setback heating setpoint marks unoccupied
        te_occ = [e for e, o in zip(te, occ) if o]
        if len(te_occ) > 100:
            temperr_stats.append((st.mean(te_occ), st.pstdev(te_occ)))
        if sat:
            dte = [d_ - s for d_, s, r, o in zip(dat, sat, rht, occ)
                   if r < 100.0 and o]
            if len(dte) > 100:
                dterr_stats.append((st.mean(dte), st.pstdev(dte)))
    def med(v, i):
        v = sorted(x[i] for x in v)
        return round(v[len(v) // 2], 4) if v else None
    result = {
        "building": bdir.name, "period": f"{begin}-{end}",
        "zones_measured": len(temperr_stats),
        "temperror": {"mean_median": med(temperr_stats, 0), "std_median": med(temperr_stats, 1)},
        "dterror_reheat_off": {"mean_median": med(dterr_stats, 0), "std_median": med(dterr_stats, 1)},
    }
    (out / "vavcal.json").write_text(json.dumps(result, indent=1))
    print(json.dumps(result, indent=1))

# ---------------------------------------------------------------- main

def main():
    global STEP_S
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    runp = sub.add_parser("run")
    runp.add_argument("--building", required=True)
    runp.add_argument("--out", default=None)
    runp.add_argument("--begin", default="7-6", help="run period start M-D")
    runp.add_argument("--end", default="7-12", help="run period end M-D")
    runp.add_argument("--mode", default="airloop", choices=["airloop", "plant", "vavcal"])
    runp.add_argument("--step-s", type=int, default=300,
                      help="EnergyPlus and replay cadence in seconds; must divide 3600 (60 recommended for TOWER-0005)")
    runp.add_argument("--reuse", action="store_true",
                      help="reuse an existing eplusout.csv instead of re-running EnergyPlus")
    runp.add_argument("--faultmodel", default=None, metavar="KIND=DELTA",
                      help="physics-level fault: patch FaultModel objects into the "
                           "epJSON before simulation (e.g. oa_temp_offset=4.0 — the "
                           "CONTROLLER acts on the biased sensor; FDD replays truth). "
                           "FAILs are DETECTIONS")
    runp.add_argument("--bias", default=None, metavar="POINT=DELTA",
                      help="TPR mode: add DELTA to POINT in the replayed inputs "
                           "(faulted-sensor-as-seen-by-FDD); FAILs are DETECTIONS")
    args = ap.parse_args()
    if args.mode != "vavcal" and not OCE.is_file():
        ap.error("missing pinned oce; fetch the pinned sources and run the gate first")
    if args.step_s < 60 or 3600 % args.step_s:
        ap.error("--step-s must be at least 60 and divide 3600 exactly")
    STEP_S = args.step_s

    bdir = Path(args.building)
    out = Path(args.out) if args.out else bdir / "simharness_out"
    out.mkdir(parents=True, exist_ok=True)
    src = bdir / "building.epjson"
    if not src.is_file():
        src = next(bdir.glob("*.epJSON"))
    b = read_model(src)
    epw = next(bdir.glob("*.epw"))
    begin = tuple(int(x) for x in args.begin.split("-"))
    end = tuple(int(x) for x in args.end.split("-"))

    if args.mode == "plant":
        pn = plant_nodes(b)
        patched = patch_plant(b, pn, begin, end)
        pj = out / "patched.epjson"
        pj.write_text(json.dumps(patched))
        csv_path = out / "ep" / "eplusout.csv"
        if not (args.reuse and csv_path.is_file()):
            print(f"plant loops: {list(pn)}; running EnergyPlus…")
            csv_path = run_energyplus(pj, epw, out / "ep")
        timeline = validate_csv_timeline(csv_path, begin, end)
        fams = extract_plant(csv_path, pn)
        chillers = fams.pop("_chillers", {})
        pumps = fams.pop("_pumps", {})
        towers = fams.pop("_towers", {})
        places = fams.pop("_delta_t_places")
        if "tower" in fams:
            tp = fams.pop("tower")
            on = tp["tower_fan_on"]
            appr = [round(l - w, 3) for l, w, o in
                    zip(tp["Entering_Condenser_Water_Temperature_Sensor"], tp["Outside_Air_Wet_Bulb_Temperature_Sensor"], on) if o]
            rng = [round(e - l, 3) for e, l, o in
                   zip(tp["Leaving_Condenser_Water_Temperature_Sensor"], tp["Entering_Condenser_Water_Temperature_Sensor"], on) if o]
            if appr:
                import statistics as st
                def pct(v, q):
                    v = sorted(v); return round(v[min(len(v) - 1, int(q * len(v)))], 2)
                stats = {"ticks_tower_on": len(appr),
                         "approach_degC": {"p50": pct(appr, .5), "p90": pct(appr, .9),
                                            "p95": pct(appr, .95), "max": max(appr)},
                         "range_degC": {"p50": pct(rng, .5), "p90": pct(rng, .9),
                                         "max": max(rng)},
                         "wetbulb_degC": {"min": min(tp["Outside_Air_Wet_Bulb_Temperature_Sensor"]),
                                           "max": max(tp["Outside_Air_Wet_Bulb_Temperature_Sensor"])}}
                (out / "tower_stats.json").write_text(json.dumps(stats, indent=1))
                print(f"tower stats ({len(appr)} on-ticks): approach p50/p90/p95 = "
                      f"{stats['approach_degC']['p50']}/{stats['approach_degC']['p90']}/"
                      f"{stats['approach_degC']['p95']} degC; range p50 = {stats['range_degC']['p50']}")
            else:
                print("tower stats: tower never ran this period")
        rules = {}
        for fam in fams:
            for rid, r in eligible_rules(families=(fam, "sys"), mapped=PLANT_MAPPED).items():
                if rid not in rules:
                    if rid in PLANT_EXCLUDE:
                        print(f"  excluded {rid}: {PLANT_EXCLUDE[rid]}")
                    else:
                        rules[rid] = r
        pump_rules = eligible_rules(families=("pmp",), mapped=PMP_MAPPED)
        for rid in list(pump_rules):
            if rid in PLANT_EXCLUDE:
                print(f"  excluded {rid}: {PLANT_EXCLUDE[rid]}")
                pump_rules.pop(rid)
        chiller_rules = {
            rid: rule for rid, rule in
            eligible_rules(families=("chw",), mapped=CHW_MACHINE_MAPPED).items()
            if rid in {"CHW-0007", "CHW-0009"}
        }
        tower_rules = {
            rid: rule for rid, rule in
            eligible_rules(families=("tower",), mapped=TOWER_MAPPED).items()
            if rid == "TOWER-0005"
        }
        print(f"eligible plant rules: {sorted(rules)}")
        print(f"eligible per-chiller rules: {sorted(chiller_rules)} across {len(chillers)} chiller(s)")
        print(f"eligible per-pump rules: {sorted(pump_rules)} across {len(pumps)} pump(s)")
        print(f"eligible per-tower rules: {sorted(tower_rules)} across {len(towers)} tower object(s)")
        replay = out / "replay"
        if replay.exists():
            shutil.rmtree(replay)
        dirs, not_counted = [], set()
        for rid, r in rules.items():
            if rid in DELTA_T_RULES:
                cases, uncounted = emit_delta_t_cases(
                    rid, r["dir"], places.get(rid, []), replay, bdir.name)
                dirs += cases
                not_counted |= uncounted
                continue
            fam = rid.split("-")[0].lower()
            pts = fams.get(fam) or fams.get("chw") or fams.get("hw")
            if pts is None or not all(p in pts for p in r["points"]):
                continue
            n = len(pts["Outside_Air_Temperature_Sensor"])
            wins = plant_gate_windows(PLANT_GATE.get(rid), pts, n)
            if not wins:
                print(f"  {rid}: no gated windows this period"); continue
            if rid == "HW-0010":
                evaluated_ticks = sum((b_ - a) // STEP_S + 1 for a, b_ in wins)
                print(f"  {rid}: {len(wins)} settled tracking window(s), "
                      f"{evaluated_ticks} evaluated tick(s)")
            d = replay / rid
            d.mkdir(parents=True)
            if rid == "HW-0010":
                # "any positive boiler PLR" is loose: the floor is MIN_FIRING_RATIO. The text is part
                # of the replay files of the quoted campaign, so it stays until those move.
                description = (
                    f"Healthy-baseline EnergyPlus week ({bdir.name}); target-loop boiler "
                    "membership is traversed from the PlantLoop supply branches, any positive "
                    "boiler PLR is a disclosed firing proxy, and positive same-loop pump mass "
                    "flow is the circulation proxy. Common loop outlet temperature is compared "
                    "with its own final node setpoint only in windows beginning 1800 s after "
                    "both proxies are active and restarting on setpoint change. Any FAIL is a "
                    "false positive."
                )
            else:
                description = (f"Healthy-baseline EnergyPlus week ({bdir.name}); "
                               "plant-mode replay, gated; any FAIL is a false positive.")
            scen = {
                "name": f"{bdir.name}_{fam}".replace("-", "_").replace(".", "_").lower(),
                "description": description,
                "inputs": {p: to_steps(pts[p]) for p in r["points"]},
                "expect": [{"output": "yFault", "from_s": a, "to_s": b_,
                            "equals": False} for a, b_ in wins],
            }
            write_case(d, r["dir"], (n - 1) * STEP_S, scen)
            dirs.append(d)
        for rid, r in chiller_rules.items():
            for chiller_name, pts in chillers.items():
                n = len(pts["Run_Status"])
                gate = "chiller_loaded20" if rid == "CHW-0007" else None
                wins = plant_gate_windows(gate, pts, n)
                if not wins:
                    print(f"  {rid}/{chiller_name}: no gated windows this period")
                    continue
                safe_name = re.sub(r"[^a-z0-9]+", "_", chiller_name.lower()).strip("_")
                d = replay / f"{rid}__{safe_name}"
                d.mkdir(parents=True)
                if rid == "CHW-0009":
                    rule_note = sampled_start_note(rid)
                else:
                    rule_note = (
                        "Tracking expectations are limited to intervals beginning 1800 s after this "
                        "same machine is both running and above the 20% load floor."
                    )
                scen = {
                    "name": f"{bdir.name}_{safe_name}".replace("-", "_").replace(".", "_").lower(),
                    "description": (
                        f"Healthy-baseline EnergyPlus week ({bdir.name}), individual chiller {chiller_name}; "
                        "strictly positive chiller electricity is a disclosed run-status proxy, PLR is the "
                        "per-machine load proxy, and direct evaporator outlet temperature is compared with "
                        f"the prototype's shared plant outlet setpoint. {rule_note} "
                        "No final chiller command is fabricated."
                    ),
                    "inputs": {p: to_steps(pts[p]) for p in r["points"]},
                    "expect": [{"output": "yFault", "from_s": a, "to_s": b_,
                                "equals": False} for a, b_ in wins],
                }
                write_case(d, r["dir"], (n - 1) * STEP_S, scen)
                dirs.append(d)
        for rid, r in pump_rules.items():
            for pump_name, pts in pumps.items():
                n = len(pts["Pump_On_Off_Status"])
                wins = plant_gate_windows(None, pts, n)
                if not wins:
                    continue
                safe_name = re.sub(r"[^a-z0-9]+", "_", pump_name.lower()).strip("_")
                d = replay / f"{rid}__{safe_name}"
                d.mkdir(parents=True)
                scen = {
                    "name": f"{bdir.name}_{safe_name}".replace("-", "_").replace(".", "_").lower(),
                    "description": (
                        f"Healthy-baseline EnergyPlus week ({bdir.name}), per pump {pump_name}; "
                        "strictly positive pump power is a disclosed run-status proxy and kg/s is converted to "
                        f"nonnegative L/s at {WATER_DENSITY_KG_M3} kg/m3. "
                        + (sampled_start_note(rid) + " " if rid == "PMP-0004" else "")
                        + "Reverse flow is not observable."
                    ),
                    "inputs": {p: to_steps(pts[p]) for p in r["points"]},
                    "expect": [{"output": "yFault", "from_s": a, "to_s": b_,
                                "equals": False} for a, b_ in wins],
                }
                write_case(d, r["dir"], (n - 1) * STEP_S, scen)
                dirs.append(d)
        tower_validation = {
            "schema": "cxf-library/simharness/tower-0005/v1",
            "building": bdir.name,
            "period": timeline,
            "step_s": STEP_S,
            "mapping": {
                "Entering_Condenser_Water_Temperature_Sensor": "per-object Cooling Tower Outlet Temperature",
                "Entering_Condenser_Water_Temperature_Setpoint": "condenser loop System Node Setpoint Temperature",
                "Fan_On_Off_Status__Cooling_Tower_Fan": "per-object Cooling Tower Fan Electricity Rate > 0 W",
                "Motor_Speed_Sensor__Cooling_Tower_Fan": "per-object Cooling Tower Air Flow Rate Ratio x 100 (effective-airflow proxy)",
            },
            "limits": [
                "Per EnergyPlus tower object; internal physical cells are aggregate.",
                "Healthy FPR only; no induced overcooling fault or causal TPR.",
                "Native airflow ratio is not mechanical VFD feedback.",
                "Windows require positive flow/heat rejection, continuous fan PLR, stable cell count/setpoint, and an 1800 s lead.",
            ],
            "tower_objects": {},
        }
        for rid, r in tower_rules.items():
            for tower_name, pts in towers.items():
                n = len(pts["Fan_On_Off_Status__Cooling_Tower_Fan"])
                wins = tower_0005_gate_windows(pts, n)
                safe_name = re.sub(r"[^a-z0-9]+", "_", tower_name.lower()).strip("_")
                tower_validation["tower_objects"][tower_name] = {
                    "host_valid_windows": len(wins),
                    "evaluated_ticks": sum((b_ - a) // STEP_S + 1 for a, b_ in wins),
                    "minimum_speed_percent": 30.0,
                }
                if not wins:
                    print(f"  {rid}/{tower_name}: no settled loaded windows this period")
                    continue
                d = replay / f"{rid}__{safe_name}"
                d.mkdir(parents=True)
                scen = {
                    "name": f"{bdir.name}_{safe_name}".replace("-", "_").replace(".", "_").lower(),
                    "description": (
                        f"Healthy-baseline EnergyPlus period ({bdir.name}), tower object {tower_name}; "
                        "native per-object outlet temperature is compared with the prototype's shared "
                        "condenser-loop outlet setpoint. Strictly positive fan electricity is run proof; "
                        "native Air Flow Rate Ratio x100 is disclosed as effective-airflow, not mechanical "
                        "VFD feedback. Expectations begin 1800 s after stable fan/cell/setpoint/plant state."
                    ),
                    "inputs": {p: to_steps(pts[p]) for p in r["points"]},
                    "expect": [{"output": "yFault", "from_s": a, "to_s": b_, "equals": False}
                               for a, b_ in wins],
                }
                write_case(d, r["dir"], (n - 1) * STEP_S, scen)
                dirs.append(d)
        outcomes, exit_code = verify_cases(dirs, out / "verify.log", not_counted)
        for tower_name, result in tower_validation["tower_objects"].items():
            safe_name = re.sub(r"[^a-z0-9]+", "_", tower_name.lower()).strip("_")
            result["replay_result"] = outcomes.get(
                f"TOWER-0005__{safe_name}", "not_evaluated")
        (out / "tower_0005_validation.json").write_text(json.dumps(tower_validation, indent=1))
        if exit_code:
            print(
                f"verification failed with exit status {exit_code}; see {out / 'verify.log'}",
                file=sys.stderr,
            )
            raise SystemExit(exit_code)
        return

    if args.mode == "vavcal":
        vavcal(b, bdir, out, epw, begin, end, args)
        return

    loops = loop_nodes(b)
    patched = patch(b, loops, begin, end)
    if args.faultmodel:
        kind, delta = args.faultmodel.split("=")
        assert kind == "oa_temp_offset", kind
        patched.setdefault("FaultModel:TemperatureSensorOffset:OutdoorAir", {})
        for i, oa in enumerate(objects(patched, "Controller:OutdoorAir")):
            patched["FaultModel:TemperatureSensorOffset:OutdoorAir"][f"simharness OAT fault {i}"] = {
                "controller_object_type": "Controller:OutdoorAir",
                "controller_object_name": oa,
                "temperature_sensor_offset": float(delta),
            }
        print(f"FaultModel injected: OAT sensor offset {delta} degC on "
              f"{len(patched.get('Controller:OutdoorAir', {}))} OA controllers — FAILs are DETECTIONS")
    pj = out / "patched.epjson"
    pj.write_text(json.dumps(patched))
    csv_path = out / "ep" / "eplusout.csv"
    if not (args.reuse and csv_path.is_file()):
        print(f"loops: {list(loops)}; running EnergyPlus…")
        csv_path = run_energyplus(pj, epw, out / "ep")
    validate_csv_timeline(csv_path, begin, end)
    loops_pts = extract(csv_path, loops)
    if args.bias:
        pt, delta = args.bias.split("=")
        delta = float(delta)
        for pts in loops_pts.values():
            if pt in pts:
                pts[pt] = [round(v + delta, ROUND) for v in pts[pt]]
        print(f"TPR bias applied: {pt} += {delta} — FAILs below are DETECTIONS")
    rules = eligible_rules()
    print(f"eligible rules (points ⊆ mapped): {sorted(rules)}")
    outcomes, exit_code = emit_and_replay(bdir.name, loops_pts, rules, out)
    per_rule: dict = {}
    label = "detection" if args.bias or args.faultmodel else "FP"
    for name, status in outcomes.items():
        rid, loop = name.split("__", 1)
        per_rule.setdefault(rid, []).append(status)
        if status == "fail":
            print(f"  {label} {rid} @ {loop}")
    print(f"\n{'rule':<12} {'loops':>5} {'clean':>5} {label:>3} {'unevaluated':>11}")
    for rid, rows in sorted(per_rule.items()):
        clean, failed = rows.count("pass"), rows.count("fail")
        print(
            f"{rid:<12} {len(rows):>5} {clean:>5} {failed:>3} {len(rows) - clean - failed:>11}"
        )
    print(f"full log: {out}/verify.log")
    if exit_code:
        raise SystemExit(exit_code)


def cli() -> None:
    """Run `main`, and end an input that cannot be judged with its reason and no traceback."""
    try:
        main()
    except ValueError as error:
        text = str(error)  # Python quotes a whole field that is no number
        sys.exit(f"simharness: {text if len(text) <= 1000 else text[:1000] + '...'}")


if __name__ == "__main__":
    cli()
