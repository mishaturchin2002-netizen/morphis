"""Prepare web display assets from the approved project files."""
from pathlib import Path
import shutil
import subprocess
from PIL import Image

root=Path(__file__).resolve().parents[1]
base=root.parent
media=root/"public/media"
renders=base/"MORPHIS_FINAL/RENDERS"
for source,label,width in [
    ("15_Transparent","hero",1180),("01_Hero","poster",1280),("05_Cutaway","cutaway",1120),
    ("06_Service_Exploded","assembly",1000),("08_Differential","differential",1000),
    ("10_Nut","nut",900),("11_Egg","egg",900),("12_Tennis","tennis",900),
    ("13_Bottle","bottle",900),("14_Offset","offset",900),
]:
    with Image.open(renders/(source+".png")) as original:
        image=original.convert("RGBA" if source=="15_Transparent" else "RGB")
        if source=="15_Transparent":
            image=image.crop(image.getchannel("A").getbbox())
        image.thumbnail((width,width if label=="hero" else width*9//16))
        image.save(media/(label+".webp"),quality=86,method=5)
for file in ("Transmission_R1.webp","Differential.webp","Open.webp","Offset.webp"):
    shutil.copy2(base/"FINAL_RELEASE/SCHEMES"/file,root/"docs"/file)
for file in (base/"MORPHIS_FINAL/DESIGN_DELIVERY").glob("MORPHIS_FINAL.*"):
    shutil.copy2(file,root/"docs"/file.name)
for file in ("trajectory.csv","holding_sensitivity.csv","release_calculation.json","working_profiles.json","motion_audit.json"):
    shutil.copy2(base/"FINAL_RELEASE/CALCULATIONS"/file,root/"engineering"/file)
for file in ("audit_static.json","scene_audit.json","design.json"):
    shutil.copy2(base/"MORPHIS_FINAL/REPORTS"/file,root/"engineering"/file)
for file in ("morphis_cad.py","morphis_blender.py","audit_blender.py","audit_morphis.py"):
    shutil.copy2(base/"MORPHIS_FINAL/SOURCE"/file,root/"docs"/file)
ffmpeg=base.parent/".library_work_gripper/video-check/ffmpeg.exe"
original=Path.home()/"Downloads"/"Gripper_FINAL_Demo_POLISHED.mp4"
sources=[(f,f.stem) for f in sorted((base/"FINAL_RELEASE/ANIMATIONS").glob("*.mp4"))]
sources.append((original,"demo"))
for src,slug in sources:
    dst=media/(slug+".mp4")
    if dst.is_file():
        continue
    pending=media/(slug+".pending.mp4")
    subprocess.run([str(ffmpeg),"-nostdin","-v","error","-y","-i",str(src),"-an",
        "-vf","scale=1280:-2,format=yuv420p","-c:v","libx264","-threads","4",
        "-preset","veryfast","-crf","23","-movflags","+faststart",str(pending)],check=True)
    pending.replace(dst)
    print(dst.name,dst.stat().st_size,flush=True)
