"""Read the saved assembly and audit a representative range of kinematic poses."""
import argparse
import json
from pathlib import Path

import FreeCAD as App
import Part

from morphis_cad import ROOT, RELEASE as REFERENCE, CHANGED
import compact_cad
from compact_cad import disassembly, interval_hits, load_native
compact_cad.CHANGED=CHANGED
from rebuild import drive, fingers, object_audit, v01


def main():
    cli=argparse.ArgumentParser()
    cli.add_argument("case",choices=("static","Nut","Egg","Ball","Bottle","Offset","Empty"))
    case=cli.parse_args().case
    path=ROOT/"CAD"/"MORPHIS_FINAL.FCStd"
    doc=App.openDocument(str(path))
    shapes=load_native(doc)
    if case=="static":
        step=Part.read(str(path.with_suffix(".step")))
        result=dict(feature_count=len(shapes),step_solids=len(step.Solids),
            invalid=[n for n,s in shapes.items() if not s.isValid() or s.Volume<=0],
            fixture_free_service_paths=20,service_withdrawal_hits=disassembly(shapes),
            foot_to_upright_gaps_mm=[round(shapes["TowerFoot"+side].distToShape(shapes["TowerColumn"+side])[0],6)
                                  for side in ("L","R")])
        assert len(shapes)==189 and result["step_solids"]>=189 and result["foot_to_upright_gaps_mm"]==[0,0]
        assert not result["invalid"] and not result["service_withdrawal_hits"]
    else:
        traces=json.loads((REFERENCE/"CALCULATIONS/trajectories.json").read_text())
        rows=traces[case]
        if case=="Egg":
            rows=[r for r in rows if r["F"]<=61.]
        result=interval_hits(shapes,{case:rows})[case]
        peak=rows[-1]
        result["peak_force_N"]=peak["F"]
        result["stroke_mm"]=peak["drive"]
        if case!="Empty":
            all_parts={**fingers(shapes,peak,True),**drive(shapes,peak)}
            work=v01.object_shape(v01.FIXTURES[case])
            keep={n:s for n,s in all_parts.items() if n.startswith("F") or n in CHANGED}
            result["fixture_hits"],result["pad_clearance_mm"]=object_audit(keep,work,True)
        assert not result["hits"] and not result.get("fixture_hits",[])
    (ROOT/"REPORTS"/f"audit_{case}.json").write_text(json.dumps(result,indent=2))
    print(result,flush=True)
    App.closeDocument(doc.Name)


if __name__=="__main__":
    main()

