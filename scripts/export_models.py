"""Run with Blender 4.5.3 on MORPHIS_FINAL.blend, with optional scene names after --."""
from pathlib import Path
import sys

import bpy

root = Path(__file__).resolve().parents[1]
args = sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else []
for scene in [s for s in bpy.data.scenes if not args or s.name in args]:
    bpy.context.window.scene = scene
    scene.frame_set(1)
    for o in scene.objects:
        o.select_set(False)
        if "cad_name" in o or "RunningTendon" in o.name or o.name.startswith(("CTRL | Gripper","WORKPIECE","Pickup fixture","Place fixture","Liquid |","Tennis seam")):
            o.hide_set(False)
            o.hide_viewport=False
            o.select_set(True)
    root_control=next(o for o in scene.objects if o.name.startswith("CTRL | Gripper"))
    bpy.context.view_layer.objects.active=root_control
    dest=root/"models"/(scene.name+".glb")
    bpy.ops.export_scene.gltf(filepath=str(dest),export_format="GLB",use_selection=True,use_active_scene=True,
        export_extras=True,export_cameras=False,export_lights=False,export_materials="EXPORT",
        export_animation_mode="SCENE",export_force_sampling=True,export_frame_range=True,
        export_frame_step=2,export_morph=True,export_morph_animation=True)
    print("MODEL",scene.name,dest.stat().st_size,flush=True)

