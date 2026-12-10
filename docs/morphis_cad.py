"""Finish the replaceable exterior around the Compact mechanism."""
import gzip
import json
from pathlib import Path
import sys

import FreeCAD as App
import Part

ROOT=Path(__file__).resolve().parents[1]
COMPACT=ROOT.parent/"Gripper_V1.1_COMPACT"
RELEASE=ROOT.parent/"FINAL_RELEASE"
sys.path.insert(0,str(COMPACT/"SOURCE"))
from compact_cad import box, hole, profile, mesh, load_native, preserve_gui, V

CHANGED=("GuardFront","GuardRear","GuardBoltFL","GuardBoltFR","GuardBoltRL","GuardBoltRR","MountAdapter")


def shoulder_dimensions(z):
    t=(z-126)/55
    s=t*t*(3-2*t)
    return 130-44*s,88-32*s,13-4*s


def molded_shell():
    segment=(126,135,146,154,163,172,181)
    def pair(z,inside):
        a,b,r=shoulder_dimensions(z)
        w=2.4 if inside else 0
        return profile(a-2*w,b-2*w,r-w,z)
    def make(inside):
        bottom,top=(76,250.3) if inside else (77,253)
        base=Part.Face(pair(126,inside)).extrude(V(0,0,bottom-126))
        lid=Part.Face(pair(181,inside)).extrude(V(0,0,top-181))
        blend=Part.makeLoft([pair(z,inside) for z in segment],True,False)
        return base.fuse(blend).fuse(lid).removeSplitter()
    return make(False).cut(make(True))


def design(base):
    shell=molded_shell()
    updated={}
    for s,label in ((-1,"Front"),(1,"Rear")):
        sh= shell.common(box(134,44.3,180,(-67,-47 if s<0 else 2.7,76)))
        # Preserve bracket split and bolt axes. Recessed M2 heads stay below the lid plane.
        for x,side in ((-37.5,"L"),(37.5,"R")):
            y=s*4
            sh=sh.fuse(box(4.6,3.7,.55,(x-2.3,-6.4 if s<0 else 2.7,250)))
            sh=sh.cut(hole(x,y,249,1.30,6)).cut(hole(x,y,251.60,2.12,2))
            updated[f"GuardBolt{label[0]}{side}"]=hole(x,y,245.5,1.,6.10).fuse(hole(x,y,251.60,2.,1.35))
        if s>0:
            cut=box(7,12,5,(-3.5,21,224))
            for x in (-3.5,3.5):
                cut=cut.fuse(Part.makeCylinder(2.5,12,V(x,21,226.5),V(0,1,0)))
            sh=sh.cut(cut)
        # Only the mouth edges are broken. Interfaces and the panel split stay at original coordinates.
        finished=sh.removeSplitter()
        mouth=[e for e in finished.Edges if abs(e.BoundBox.ZMin-77)<1.e-6 and e.BoundBox.ZLength<1.e-6]
        try:
            beveled=finished.makeChamfer(.35,mouth)
            if beveled.isValid() and len(beveled.Solids)==1:
                finished=beveled
        except Part.OCCError:
            pass
        updated["Guard"+label]=finished
    adapter=base["MountAdapter"]
    top=adapter.BoundBox.ZMax
    peripheral=[e for e in adapter.Edges if abs(e.BoundBox.ZMin-top)<1.e-6 and e.BoundBox.ZLength<1.e-6
       and (max(abs(e.BoundBox.XMax),abs(e.BoundBox.XMin))>34.5 or max(abs(e.BoundBox.YMax),abs(e.BoundBox.YMin))>21.5)]
    updated["MountAdapter"]=adapter.makeChamfer(.75,peripheral)
    assert set(updated)==set(CHANGED)
    return updated


def main():
    source=COMPACT/"CAD/Gripper_V1.1_COMPACT.FCStd"
    d=App.openDocument(str(source))
    original=load_native(d)
    updated=design(original)
    assert all(s.isValid() and s.Volume>0 and len(s.Solids)==1 for s in updated.values())
    for n,new in updated.items():
        d.getObject(n).Shape=new
    d.Label="MORPHIS FINAL"
    d.recompute()
    target=ROOT/"CAD/MORPHIS_FINAL.FCStd"
    d.saveAs(str(target))
    preserve_gui(target,source)
    solids=load_native(d)
    assert len(solids)==189
    fixed=[n for n in solids if n not in updated]
    assert all(solids[n].exportBrepToString()==original[n].exportBrepToString() for n in fixed)
    Part.export([o for o in d.Objects if o.Name in solids],str(target.with_suffix(".step")))
    with gzip.open(COMPACT/"REPORTS/compact_meshes.json.gz","rt",encoding="utf8") as f:
        data=json.load(f)
    for name,shape in updated.items():
        data["parts"][name].update(mesh(shape,.10))
    with gzip.open(ROOT/"REPORTS/morphis_meshes.json.gz","wt",encoding="utf8") as f:
        json.dump(data,f,separators=(",",":"))
    cutaway=updated["GuardFront"].common(box(70,60,180,(0,-50,76)))
    (ROOT/"REPORTS/cut_mesh.json").write_text(json.dumps(mesh(cutaway,.12)),encoding="utf8")
    bounds=Part.makeCompound(list(solids.values())).BoundBox
    result=dict(parts=189,unchanged_brep=len(fixed),changed=list(updated),
      bounds_open_mm=[bounds.XLength,bounds.YLength,bounds.ZLength],
      shell_volume_mm3=sum(solids[n].Volume for n in ("GuardFront","GuardRear")),
      edge_breaks_mm={"adapter":.75,"cover_mouth":[round(original[n].Volume,3)>0 and round(solids[n].Volume,3) for n in ("GuardFront","GuardRear")]})
    (ROOT/"REPORTS/design.json").write_text(json.dumps(result,indent=2))
    print(result,flush=True)
    App.closeDocument(d.Name)


if __name__=="__main__":
    main()
