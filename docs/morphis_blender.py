"""Reuse the released animation generator and replace only the revised CAD solids."""
import gzip
import json
from pathlib import Path
import sys

import bpy
from mathutils import Vector
import math

ROOT=Path(__file__).resolve().parents[1]
REFERENCE=ROOT.parent/"FINAL_RELEASE"
sys.path.insert(0,str(REFERENCE/"SOURCE"))
import build_release_scene as release
import build_scene as r1

bpy.ops.wm.read_factory_settings(use_empty=True)
original=bpy.context.scene
with gzip.open(ROOT/"REPORTS/morphis_meshes.json.gz","rt",encoding="utf8") as f:
    model=json.load(f)
traces=json.loads((REFERENCE/"CALCULATIONS/trajectories.json").read_text(encoding="utf8"))
profiles=json.loads((REFERENCE/"CALCULATIONS/working_profiles.json").read_text(encoding="utf8"))
traces["Egg"]=[row for row in traces["Egg"] if row["F"] <= profiles["animation_force_limits_N"]["Egg"]]
materials=release.palette()
for n, color, roughness in (
    ("Graphite powder coat",(.083,.115,.151),.33),
    ("Black elastomer",(.056,.080,.085),.71),
    ("Anodised aluminium",(.57,.635,.70),.30),
    ("Differential orange",(.79,.28,.084),.35),
    ("Liner blue grey",(.072,.085,.100),.46),
):
    mat=materials[n]
    mat.diffuse_color=(*color,1)
    shader=mat.node_tree.nodes["Principled BSDF"]
    shader.inputs["Base Color"].default_value=(*color,1)
    shader.inputs["Roughness"].default_value=roughness
mark=bpy.data.materials.new("MORPHIS | satin light grey")
mark.diffuse_color=(.61,.68,.73,1)
mark.use_nodes=True
mark.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value=mark.diffuse_color
font=bpy.data.fonts.load("C:/Windows/Fonts/segoeuib.ttf")
font.pack()

def labels(scene):
    if scene.name.startswith(("02_","07_")):
        return
    guard=next(o for o in scene.objects if o.get("cad_name")=="GuardFront")
    parent_xyz=Vector(guard["pivot_cad_mm"])*.001
    for text,z,scale in (("МОРФИС",.1135,.0085),("MORPHIS",.1045,.0049)):
        curve=bpy.data.curves.new(text,"FONT")
        curve.body=text
        curve.font=font
        curve.size=scale
        curve.align_x="CENTER"
        curve.materials.append(mark)
        obj=bpy.data.objects.new(text,curve)
        guard.users_collection[0].objects.link(obj)
        obj.parent=guard
        obj.location=Vector((0,-.04426,z))-parent_xyz
        obj.rotation_euler.x=math.pi/2
        if scene.name.startswith("04_"):
            r1.key(obj,"hide_render",1,False)
            r1.key(obj,"hide_render",136,True)
            r1.key(obj,"hide_render",176,False)

meshes=r1.bound_meshes(model,materials)
for n,(_,mesh,_) in meshes.items():
    if n.startswith(("GuardFront","GuardRear","Tower","MountAdapter")):
        mesh.materials[0]=materials["Graphite powder coat"]
        if n in ("GuardFront","GuardRear","MountAdapter"):
            for polygon in mesh.polygons:
                polygon.use_smooth=True
            mesh.set_sharp_from_angle(angle=math.radians(32))
    elif n.startswith(("GuardBolt","AdapterBolt")):
        mesh.materials[0]=materials["Stainless hardware"]
scenes=[]
for tag in r1.NAMES:
    scene=r1.make_scene(tag,meshes,model,traces,materials)
    scene["source"]="MORPHIS FINAL - FreeCAD 1.1 / mm CAD"
    scene["actuator"]="Actuonix L16-30-150-12-S design envelope"
    scene["procedural_resources"]="no external textures"
    studio=next(c for c in scene.collection.children if c.name.startswith("Studio"))
    release.dress_fixture(scene,studio,materials)
    if tag=="01_Assembly":
        release.animate_assembly(scene,studio)
    else:
        release.animate_demo(scene,studio,traces)
    labels(scene)
    release.lit_scene(scene)
    scene.render.engine="BLENDER_WORKBENCH"
    shade=scene.display.shading
    shade.light="STUDIO"
    shade.studio_light="paint.sl"
    shade.color_type="MATERIAL"
    shade.background_type="WORLD"
    shade.show_shadows=True
    shade.show_cavity=True
    shade.cavity_type="BOTH"
    shade.curvature_ridge_factor=1.0
    shade.curvature_valley_factor=.5
    scene.display.render_aa="16"
    scene.world.color=(.30,.37,.45)
    scene.view_settings.view_transform="Standard"
    scene.view_settings.exposure=-.15
    scenes.append(scene)
bpy.data.scenes.remove(original)
for scene in scenes:
    bpy.context.window.scene=scene
    scene.frame_set(scene.frame_end if scene.name=="01_Assembly" else 1)
bpy.context.window.scene=scenes[0]
for area in bpy.context.screen.areas:
    if area.type=="VIEW_3D":
        area.spaces.active.shading.color_type="MATERIAL"
        area.spaces.active.region_3d.view_perspective="CAMERA"
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/"BLENDER/MORPHIS_FINAL.blend"),compress=True)


