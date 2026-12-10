"""Build the MORPHIS visual assets from the approved geometry and renders."""
import argparse
import gzip
import json
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT.parent
FINAL = WORK / "MORPHIS_FINAL"
OUT = ROOT / "public/blueprint"
BG = "#101f2c"
INK = "#bad9ea"
ACCENT = "#ffa77a"

def mark(size, opaque=False):
    image = Image.new("RGBA", (size * 4, size * 4))
    draw = ImageDraw.Draw(image)
    scale = size / 16
    point = lambda xy: tuple(round(v * scale) for v in xy)
    if opaque:
        draw.rounded_rectangle((*point((0, 0)), *point((64, 64))), radius=round(10 * scale), fill=BG)
    draw.ellipse((*point((28, 28)), *point((36, 36))), outline=INK, width=round(2.6 * scale))
    for i in range(3):
        angle = i * math.tau / 3
        c, s = math.cos(angle), math.sin(angle)
        shape = [(24, 7), (38, 7), (44, 15), (41, 23), (35, 24)]
        coords = [point((32 + (x-32)*c-(y-32)*s, 32+(x-32)*s+(y-32)*c)) for x,y in shape]
        draw.line(coords, fill=ACCENT, width=max(1, round(4 * scale)), joint="curve")
    return image.resize((size, size), Image.Resampling.LANCZOS)

def convert(source, name, width=1100):
    with Image.open(source) as original:
        image = original.convert("RGB")
        image.thumbnail((width, 850))
        image.save(OUT / (name + ".webp"), quality=85, method=6)

def projection(parts, name, axes, labels):
    image = Image.new("RGB", (800, 700), BG)
    draw = ImageDraw.Draw(image)
    for x in range(0, 800, 25):
        draw.line((x, 0, x, 700), fill="#203746")
    for y in range(0, 700, 25):
        draw.line((0, y, 800, y), fill="#203746")
    geometry = [(np.array(p["vertices"]), np.array(p["faces"]), p["group"]) for p in parts.values()]
    vertices = np.concatenate([v for v, _, _ in geometry])
    lo, hi = vertices.min(axis=0), vertices.max(axis=0)
    x, y, z = axes
    scale = min(540 / (hi[x] - lo[x]), 500 / (hi[y] - lo[y]))
    center = (lo + hi) * 0.5
    faces = []
    for points, indices, group in geometry:
        triangles = points[indices]
        screen = np.column_stack((400 + (points[:, x] - center[x]) * scale, 339 - (points[:, y] - center[y]) * scale))
        normal = np.cross(triangles[:,1] - triangles[:,0], triangles[:,2] - triangles[:,0])
        length = np.maximum(np.linalg.norm(normal, axis=1), 1e-8)
        light = np.abs(normal @ np.array([.42,.48,.72])) / length
        base = np.array((56,90,109) if group == "Guard" else (82,119,137))
        colors = np.minimum(base + light[:, None] * 56, 255).astype(int)
        faces.extend(zip(triangles[:,:,z].mean(axis=1), screen[indices].astype(int).tolist(), colors.tolist()))
    for _, points, color in sorted(faces, key=lambda face: face[0]):
        draw.polygon([tuple(p) for p in points], fill=tuple(color))
    font = ImageFont.truetype("arial.ttf", 23)
    small = ImageFont.truetype("arial.ttf", 20)
    draw.text((37, 30), labels[0], font=font, fill=INK)
    left, right = 400-(hi[x]-lo[x])*scale/2, 400+(hi[x]-lo[x])*scale/2
    top, bottom = 339-(hi[y]-lo[y])*scale/2, 339+(hi[y]-lo[y])*scale/2
    draw.line((left, 620, right, 620), fill=INK)
    for px in [left,right]:
        draw.line((px,bottom+7,px,633), fill=INK)
        draw.line((px-5,625,px+5,615), fill=ACCENT, width=2)
    draw.text((400, 638), labels[1], anchor="mt", font=small, fill=INK)
    if labels[2]:
        draw.line((705,top,705,bottom),fill=INK)
        for py in [top,bottom]:
            draw.line((right+7,py,725,py),fill=INK)
            draw.line((700,py+5,710,py-5),fill=ACCENT,width=2)
        draw.text((721,339),labels[2],anchor="lm",font=small,fill=INK)
    if name == "top":
        for i in range(3):
            angle = i * math.tau / 3
            dx, dy = math.cos(angle), -math.sin(angle)
            draw.line((400,339,400+dx*210,339+dy*210),fill=ACCENT,width=2)
        draw.arc((351,290,449,388),240,360,fill=ACCENT,width=3)
        draw.text((456,260),"120°",font=small,fill=ACCENT)
    image.save(OUT/(name+".webp"),quality=88,method=6)

def cover(name, size):
    image = Image.new("RGB", size, BG)
    draw = ImageDraw.Draw(image)
    for x in range(0,size[0],32):
        draw.line((x,0,x,size[1]), fill="#203746")
    for y in range(0,size[1],32):
        draw.line((0,y,size[0],y), fill="#203746")
    figure = Image.open(FINAL/"RENDERS/15_Transparent.png").convert("RGBA")
    figure = figure.crop(figure.getchannel("A").getbbox())
    figure.thumbnail((size[0]*45//100,size[1]*94//100),Image.Resampling.LANCZOS)
    image.paste(figure,(size[0]*74//100-figure.width//2,(size[1]-figure.height)//2),figure)
    stamp=mark(60)
    image.paste(stamp,(60,62),stamp)
    draw.text((65,154),"MORPHIS",font=ImageFont.truetype("arialbd.ttf",72),fill="#f0f7fa")
    draw.text((65,249),"Адаптивный захват",font=ImageFont.truetype("arial.ttf",34),fill=INK)
    draw.text((65,305),"Три пальца  /  Один привод",font=ImageFont.truetype("arial.ttf",23),fill=ACCENT)
    image.save(OUT/name,quality=90,optimize=True)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    OUT.mkdir(parents=True,exist_ok=True)
    for name, size in [("icon-192.png",192),("icon-512.png",512),("apple-touch-icon.png",180)]:
        mark(size,True).save(OUT/name,optimize=True)
    mark(192,True).save(OUT/"favicon.ico",sizes=[(16,16),(32,32),(48,48)])
    for source, name in [("06_Service_Exploded","exploded"),("07_Internal","internal"),("09_Finger","finger"),("17_Rear_Cable","cable"),("16_Internal_Transparent","transparent")]:
        convert(FINAL/"RENDERS"/(source+".png"),name)
    for source,name in [
        (WORK.parent/"Gripper_V01/output/views/01_open_iso.png","v01"),
        (WORK.parent/"Gripper_V1.0/figures/Open.png","r1"),
        (WORK/"FINAL_RELEASE/RENDERS/02_Isometric.png","release"),
        (WORK/"Gripper_V1.1_COMPACT/RENDERS/01_Isometric.png","compact"),
    ]:
        convert(source,name,720)
    with gzip.open(FINAL/"REPORTS/morphis_meshes.json.gz") as stream:
        parts=json.load(stream)["parts"]
    projection(parts,"front",(0,2,1),("Вид спереди","204,81 мм","341,03"))
    projection(parts,"side",(1,2,0),("Вид сбоку","192,58 мм","341,03"))
    projection(parts,"top",(0,1,2),("Вид сверху","204,81 мм","192,58"))
    cover("open-graph.jpg",(1200,630))
    cover("readme-banner.webp",(1200,460))

if __name__ == "__main__":
    main()
