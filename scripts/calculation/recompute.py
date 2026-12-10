"""Extend bottle loading only and evaluate force-transfer sensitivity."""
import argparse
import csv
import gzip
import shutil
import json
from pathlib import Path
from math import degrees

from trajectory import solve, v01, FORCE_LIMITS
from check_motion import contact_budget, lift

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--output", required=True, type=Path, help="Directory for newly computed files")
args = parser.parse_args()
DATA = args.output.resolve()
DATA.mkdir(parents=True, exist_ok=True)
SOURCE = Path(__file__).resolve().parent
with gzip.open(SOURCE / "trajectories.json.gz", "rt", encoding="utf-8") as stream:
    traces = json.load(stream)
shutil.copyfile(SOURCE.parents[1] / "engineering/working_profiles.json", DATA / "working_profiles.json")
FORCE_LIMITS["Bottle"] = 152.
bottle = solve("Bottle")
assert bottle[-1]["F"] == 152.
original = next(r for r in bottle if r["F"] == 142)
published_at_142 = next(r for r in traces["Bottle"] if r["F"] == 142)
assert abs(original["u"]-published_at_142["u"]) < .0001
traces["Bottle"] = bottle
(DATA / "trajectories.json").write_text(json.dumps(traces, separators=(",", ":")))
p = DATA / "working_profiles.json"
profiles = json.loads(p.read_text())
profiles["bottle"]["actuator_setpoint_N"] = 152
p.write_text(json.dumps(profiles, indent=2))

with (DATA / "trajectory.csv").open("w", newline="") as out:
    writer = csv.writer(out)
    writer.writerow(["case","drive_N","drive_mm","input_mm","root_1_deg","elbow_1_deg",
        "root_2_deg","elbow_2_deg","root_3_deg","elbow_3_deg","s1_mm","s2_mm","s3_mm","alpha_deg","beta_deg"])
    for case, rows in traces.items():
        for row in rows:
            writer.writerow([case,row["F"],row["drive"],row["u"],*[degrees(x) for q in row["q"] for x in q],
                            *row["s"],*[degrees(x) for x in row["rocker"]]])

records = []
for case, forces in (("Bottle", (142,152)), ("Egg", (61,63))):
    fixture = v01.FIXTURES[case]
    for command in forces:
        for eta in (.65,.70,.75,.80,.85,.90,1.0):
            row = min(traces[case], key=lambda x: abs(command*eta-x["F"]))
            contacts, _ = contact_budget(row, fixture)
            for mu in (.35,.50,.65,.70,.75,.80,.90):
                records.append(dict(case=case,command_N=command,eta=eta,mu=mu,effective_N=row["F"],
                    hold_N=round(lift(contacts,fixture,mu),4),normal_max_N=round(max((c[2] for c in contacts),default=0),4)))
with (DATA / "holding_sensitivity.csv").open("w", newline="") as out:
    writer = csv.DictWriter(out, fieldnames=list(records[0]))
    writer.writeheader()
    writer.writerows(records)
offset = traces["Offset"]
contacts = [next(i for i,row in enumerate(offset) if min(row["gaps"][j]) <= .14) for j in range(3)]
summary = dict(bottle_peak=bottle[-1], bottle_target_N=.54*(9.81+.5)*1.5,
    old_peak=original, offset_first_contact_rows=contacts, offset_contact_force_N=[offset[i]["F"] for i in contacts],
    egg_overshoot_N=30*.50*.060+1, maximum_stroke_mm=max(r["drive"] for rows in traces.values() for r in rows))
(DATA / "release_calculation.json").write_text(json.dumps(summary, indent=2))
print([r for r in records if r["case"]=="Bottle" and r["mu"]==.8 and r["eta"] in (.70,.80)])
print(f"Output: {DATA}", flush=True)
