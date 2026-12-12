"""Validate glTF structure and generate the on-site download index."""
from collections import Counter
import json
from pathlib import Path
import struct
import sys

root=Path(__file__).resolve().parents[1]
labels={
 "docs/MORPHIS_FINAL.FCStd":"Модель FreeCAD",
 "docs/MORPHIS_FINAL.step":"Нейтральная CAD-сборка STEP",
 "docs/MORPHIS_FINAL.blend":"Исходные сцены Blender",
 "docs/Index.md":"Оглавление документации",
 "public/dossier/cad-bom.csv":"Ведомость CAD · 189 объектов",
 "public/dossier/cost-inputs.csv":"Исходная таблица сметы",
 "public/dossier/bottle-forces.svg":"Наглядная схема сил на бутылке",
 "public/dossier/assembly-numbered.webp":"Сборка с позиционными номерами",
 "docs/Physics.md":"Механика захвата",
 "docs/Force_Analysis.md":"Методика силового расчёта",
 "docs/Reproduction.md":"Воспроизведение расчётов",
 "docs/MORPHIS_QR.png":"QR-код сайта",
 "public/blueprint/logo.svg":"Фирменный знак SVG",
 "public/blueprint/favicon.ico":"Favicon ICO",
 "docs/Engineering.md":"Инженерная записка",
 "docs/Transmission_R1.webp":"Схема распределения хода",
 "docs/Differential.webp":"Схема дифференциала",
 "docs/Offset.webp":"Схема смещённого захвата",
 "engineering/trajectory.csv":"Кинематические траектории",
 "engineering/holding_sensitivity.csv":"Параметры удержания бутылки",
 "engineering/release_calculation.json":"Исходные результаты расчёта",
 "engineering/motion_audit.json":"Кинематические проверки",
 "engineering/scene_audit.json":"Проверки финальных сцен",
 "engineering/audit_static.json":"Геометрическая проверка",
 "scripts/export_models.py":"Скрипт экспорта GLB",
 "docs/morphis_cad.py":"Скрипт доработки корпуса",
 "docs/morphis_blender.py":"Скрипт подготовки Blender-сцен",
 "docs/audit_blender.py":"Скрипт проверки анимаций",
 "public/media/demo.mp4":"Общий ролик FINAL_POLISHED",
}
scenes=["01_Assembly","02_Differential","03_Nut_M8","04_Egg","05_Tennis_ball","06_Bottle_500ml","07_Offset_ball"]
reports={}
for scene in scenes:
    file=root/"models"/(scene+".glb")
    raw=file.read_bytes()
    magic,version,total,n,kind=struct.unpack_from("<4sIIII",raw)
    assert (magic,version,total,kind)==(b"glTF",2,len(raw),0x4E4F534A)
    doc=json.loads(raw[20:20+n])
    assert len(doc["scenes"])==1,(scene,len(doc["scenes"]))
    nodes=doc["nodes"]
    parts={p["extras"]["cad_name"] for p in nodes if "cad_name" in p.get("extras",{})}
    assert {"GuardFront","GuardRear","MountAdapter","F1_DistPad","F2_DistPad","F3_DistPad","PrimaryLeverL","SecondaryLeverL","L16Rod"}<=parts
    channels=Counter(x["target"]["path"] for a in doc["animations"] for x in a["channels"])
    assert channels["translation"]>0
    if scene!="01_Assembly":
        assert channels["rotation"]>0 and channels["weights"]==3,(scene,channels)
    expected={"03_Nut_M8":"Nut","04_Egg":"Egg","05_Tennis_ball":"Ball","06_Bottle_500ml":"Bottle","07_Offset_ball":"Offset"}.get(scene)
    if expected:
        assert any(x.get("name","").startswith("WORKPIECE | "+expected) for x in nodes),scene
    labels[f"models/{scene}.glb"]="GLB · "+scene[3:].replace("_"," ")
    labels[f"public/media/{scene}.mp4"]="Видео · "+scene[3:].replace("_"," ")
    reports[scene]=dict(bytes=len(raw),nodes=len(nodes),channels=dict(channels))
(root/"engineering/web_models.json").write_text(json.dumps(reports,indent=2),encoding="utf8")
manifest={"repository":sys.argv[1] if len(sys.argv)>1 else None,
          "files":[[v,k,(root/k).stat().st_size] for k,v in labels.items()]}
(root/"public/files.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding="utf8")
print(json.dumps(reports))
