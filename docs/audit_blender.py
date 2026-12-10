"""Audit Blender pivots, imported geometry, actual pose keys and scene props."""
import gzip

import json

from pathlib import Path
import sys

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

ROOT=Path(__file__).resolve().parents[1]
REFERENCE=ROOT.parent/"FINAL_RELEASE"
sys.path.insert(0,str(REFERENCE/"SOURCE"))
from build_scene import CASES, NAMES, LAST, force_state, metric, origin, pose
from build_release_scene import DURATION


def bounds(obj):
    enclosure=[obj.matrix_world @ Vector(v) for v in obj.bound_box]
    return tuple((min(v[k] for v in enclosure),max(v[k] for v in enclosure)) for k in range(3))


def overlaps(a,b):
    return all(min(x[1],y[1])>=max(x[0],y[0])-1.e-6 for x,y in zip(a,b))


def geometry_tree(obj):
    m=obj.matrix_world
    verts=[m @ p.co for p in obj.data.vertices]
    return BVHTree.FromPolygons(verts,[p.vertices[:] for p in obj.data.polygons],all_triangles=False,epsilon=0)


def main():
    with gzip.open(ROOT/"REPORTS"/"morphis_meshes.json.gz","rt",encoding="utf8") as stream:
        meshes=json.load(stream)
    traces=json.loads((REFERENCE/"CALCULATIONS"/"trajectories.json").read_text(encoding="utf8"))
    profiles=json.loads((REFERENCE/"CALCULATIONS"/"working_profiles.json").read_text(encoding="utf8"))
    for name,limit in profiles["animation_force_limits_N"].items():
        traces[name]=[r for r in traces[name] if r["F"]<=limit]
    assert bpy.app.version[:3]==(4,5,3)
    assert set(NAMES)==set(s.name for s in bpy.data.scenes)
    report={}
    for scene_name in NAMES:
        scene=bpy.data.scenes[scene_name]
        bpy.context.window.scene=scene
        rigid={obj["cad_name"]:obj for obj in scene.objects if "cad_name" in obj}
        cords=[obj for obj in scene.objects if obj.type=="MESH" and not "cad_name" in obj and "RunningTendon" in obj.name]
        root=next(obj for obj in scene.objects if obj.name.startswith("CTRL | Gripper"))
        assert len(rigid)+len(cords)==len(meshes["parts"])
        assert all(len(obj.data.polygons)==len(meshes["parts"][n]["faces"]) for n,obj in rigid.items())
        assert scene.camera and scene.camera.animation_data
        assert len([m for m in scene.timeline_markers if m.camera]) >= 4
        assert not [img for img in bpy.data.images if img.source == "FILE" and not img.packed_file]
        scope=dict(CAD_parts=len(rigid)+len(cords),rigid_part_meshes=len(rigid),cords_with_shape_keys=len(cords),
                   exact_pose_frames=[],visual_intersections=[])
        report[scene_name]=scope
        if scene_name=="01_Assembly":
            scene.frame_set(scene.frame_end)
            depsgraph=bpy.context.evaluated_depsgraph_get()
            for name,obj in rigid.items():
                assert (obj.evaluated_get(depsgraph).location-metric(origin(name,meshes["parts"][name]))).length<1.e-6,name
        else:
            case=CASES.get(scene_name,"Offset")
            stations=[(1,0),(32,0),(103,1),(140,1),(201,0)] if scene_name=="02_Differential" else [(1,0),(41,0),(88,1),(108,1),(131,1),(155,1),(175,1),(211,0)]
            for frame,state in stations:
                scene.frame_set(1+(frame-1)*DURATION)
                depsgraph=bpy.context.evaluated_depsgraph_get()
                row=force_state(traces,case,state)
                for name,obj in rigid.items():
                    raw=meshes["parts"][name]
                    obj=obj.evaluated_get(depsgraph)
                    expectation,rotation,scale=pose(name,origin(name,raw),raw,row)
                    distance=(obj.location-expectation).length
                    assert distance<1.e-5,(scene_name,frame,name,distance)
                    assert abs(obj.rotation_quaternion.dot(rotation))>.99999,(scene_name,frame,name,"rotation")
                    assert (obj.scale-scale).length<1.e-5,(scene_name,frame,name,"scale")
                assert len(cords)==3 and all(len(c.data.shape_keys.key_blocks)==37 for c in cords)
                for cord in cords:
                    keys=cord.data.shape_keys.evaluated_get(depsgraph)
                    expected=keys.key_blocks[-1 if state else 0].frame
                    assert abs(keys.eval_time-expected)<.01
                scope["exact_pose_frames"].append(frame)
            if scene_name in CASES:
                piece=next(obj for obj in scene.objects if obj.name.startswith("WORKPIECE"))
                rests=[obj for obj in scene.objects if "fixture stand" in obj.name]
                scene.frame_set(1+107*DURATION)
                depsgraph=bpy.context.evaluated_depsgraph_get()
                reference=piece.evaluated_get(depsgraph).location-root.evaluated_get(depsgraph).location
                for frame in range(1+107*DURATION,1+175*DURATION):
                    scene.frame_set(frame)
                    assert (piece.evaluated_get(depsgraph).location-root.evaluated_get(depsgraph).location-reference).length<1.e-6,(scene_name,frame,"transfer")
                stage=[x for x in rigid.values() if x.name.startswith(("F1_","F2_","F3_"))]
                checked=sorted(set(range(1,LAST+1,3))|{37,41,88,108,131,155,175,211,216})
                for frame in checked:
                    scene.frame_set(1+(frame-1)*DURATION)
                    colliders=[(p,bounds(p)) for p in (obj.evaluated_get(depsgraph) for obj in [piece,*rests])]
                    cache={}
                    for part in stage:
                        obj=part.evaluated_get(depsgraph)
                        left=bounds(obj)
                        for item,box in colliders:
                            if not overlaps(left,box):continue
                            if item.name not in cache:
                                cache[item.name]=geometry_tree(item)
                            if obj.name not in cache:
                                cache[obj.name]=geometry_tree(obj)
                            pair=cache[obj.name].overlap(cache[item.name])
                            if pair:
                                scope["visual_intersections"].append(dict(frame=frame,part=obj["cad_name"],
                                    fixture=item.name.split(".")[0],triangle_pairs=len(pair)))
                scope["visual_mesh_frames"]=len(checked)
        if scene_name!="01_Assembly":
            covers=[obj for n,obj in rigid.items() if n in ("GuardFront","GuardRear")]
            assert len(covers)==2
            moving=[obj for n,obj in rigid.items() if obj.animation_data and not n.startswith("Guard")]
            moving.extend(cords)
            sample=range(1,scene.frame_end+1,7)
            scope["guard_frames"]=len(sample)
            margin=None
            for frame in sample:
                scene.frame_set(frame)
                depsgraph=bpy.context.evaluated_depsgraph_get()
                root_z=root.evaluated_get(depsgraph).matrix_world.translation.z
                root_x=root.evaluated_get(depsgraph).matrix_world.translation.x
                for part in moving:
                    obj=part.evaluated_get(depsgraph)
                    x,y,z=bounds(obj)
                    if z[1]-root_z < .076:
                        continue
                    assert z[1]-root_z <= .19,(part.name,z) # Moving force chain is below the roof.
                    limits=(.061,.040) if z[1]-root_z <= .135 else (.039,.024)
                    minimum=min(limits[0]-max(abs(x[0]-root_x),abs(x[1]-root_x)),
                                limits[1]-max(abs(y[0]),abs(y[1])))
                    margin=minimum if margin is None else min(margin,minimum)
                    assert minimum>0,(scene_name,part.name,frame,minimum)
            scope["guard_conservative_clearance_mm"]=round(1000*margin,4)
        print(scene_name,len(scope["visual_intersections"]),scope["visual_intersections"][:4],flush=True)
    (ROOT/"REPORTS"/"scene_audit.json").write_text(json.dumps(report,indent=2),encoding="utf8")


if __name__=="__main__":
    main()




