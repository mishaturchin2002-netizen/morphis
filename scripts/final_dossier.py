"""Generate the dossier from MORPHIS_FINAL tessellation and checked reference data."""
import argparse
import csv
import gzip
from html import escape
import json
from pathlib import Path
import re

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "public/dossier"
DOCS = ROOT / "docs"
TEAM = ROOT / "PRESENTATION_ASSETS"

def load(name):
    return json.loads((OUT / name).read_text(encoding="utf-8"))

def save_file(path, text):
    path.write_text(text.rstrip()+"\n", encoding="utf-8")

def csv_file(path, header, rows):
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)

def md_table(header, rows):
    def cell(value):
        return str(value).replace("|", "&#124;")
    return "\n".join("| "+" | ".join(map(cell, row))+" |"
        for row in [header, ["---"]*len(header), *rows])

def svg(name, height, body, label):
    save_file(OUT / (name + ".svg"), f'<svg xmlns="http://www.w3.org/2000/svg" width="1120" height="{height}" viewBox="0 0 1120 {height}" role="img"><title>{escape(label)}</title><rect width="1120" height="{height}" fill="#fff"/>{body}</svg>')

def diagram(name, title, rows, footer):
    nodes = []
    nodes.append('<defs><marker id="end" markerWidth="7" markerHeight="7" refX="6" refY="3" orient="auto"><path fill="#a85125" d="M0 0l7 3-7 3z"/></marker></defs>')
    nodes.append(f'<text x="30" y="45" font-size="28" font-weight="700">{escape(title)}</text>')
    for i, row in enumerate(rows):
        y = 78 + 87 * i
        width = (1060 - 40*(len(row)-1))/len(row)
        for j, (label, hint) in enumerate(row):
            x = 30 + j*(width+40)
            nodes.append(f'<rect x="{x:g}" y="{y}" width="{width:g}" height="68" rx="5" fill="#edf5f9" stroke="#7091a4"/>')
            nodes.append(f'<text x="{x+12:g}" y="{y+27}" font-size="17" font-weight="700">{escape(label)}</text>')
            nodes.append(f'<text x="{x+12:g}" y="{y+49}" font-size="14">{escape(hint)}</text>')
            if j+1 < len(row):
                nodes.append(f'<path d="M{x+width+4:g} {y+34}h31" stroke="#a85125" stroke-width="2" marker-end="url(#end)"/>')
    height = 130 + 87*len(rows)
    nodes.append(f'<text x="30" y="{height-30}" font-size="16">{escape(footer)}</text>')
    svg(name, height, '<g font-family="Segoe UI,Arial,sans-serif" fill="#132d40">'+"".join(nodes)+"</g>", title)

DIAGRAMS = [
    ("electronics", "Управление приводом и обратная связь", [
        [("Тензодатчик", "Сигнал моста"), ("Усилитель и АЦП", "Цифровые отсчёты"), ("Arduino / ESP32", "Фильтр и уставка"), ("Н-мост", "Стоп и полярность")],
        [("Источник 12 В", "Питание силовой ветви"), ("Н-мост и защита", "Команда движения"), ("Actuonix L16-S", "Встроенные концевики")]],
        "Проектная архитектура. Проверить калибровку, ток и фактическую задержку отключения."),
    ("drive-path", "Как привод замыкает и раскрывает пальцы", [
        [("Шток L16", "Поступательный ход"), ("Датчик и пружина", "Общая тяга и податливость"), ("Два коромысла", "Деление хода на три ветви")],
        [("Три троса", "Тяга в оболочках"), ("Два шкива", "Момент на шарнирах"), ("Два звена пальца", "Изменение формы обхвата")],
        [("Снять натяжение", "Шток возвращается"), ("Возвратные пружины", "Упругое раскрытие"), ("Пальцы открыты", "Трос тянет только на закрытие")]],
        "Тяга на тросе, его перемещение и контактная реакция — разные величины."),
    ("force-limit", "Остановка привода по общей силе", [
        [("Тарировка", "Ноль и эталонная сила"), ("Чтение датчика", "Отсчёты → ньютоны"), ("Сравнение", "Достигнута уставка?"), ("Стоп привода", "Учитываем задержку")],
        [("Яйцо", "Уставка 61 Н"), ("Расчётный выбег", "30 Н/мм × 0,50 мм/с × 0,060 с"), ("Пик на приводе", "61 + 0,90 + 1 = 62,90 Н")]],
        "62,90 Н относится к приводному тракту. Давление на скорлупе надо измерить."),
    ("manufacturing", "Технологическая последовательность", [
        [("Посадки и BOM", "Чертежи, базирование"), ("Изготовление", "Печать и металлообработка"), ("Комплектование", "Пружины, трос, крепёж")],
        [("Сборка", "Регулировка ползунов и тросов"), ("Электроника", "Монтаж и тарировка"), ("Стенд", "Ход, сила, выбег и нагрев")]],
        "Последовательность для будущего образца. Операции и контрольные испытания запланированы."),
    ("history", "От исходного манипулятора к MORPHIS_FINAL", [
        [("Серая клешня", "Проба с яйцом по материалам команды"), ("Требования", "Обхват и измерение тяги"), ("MORPHIS_FINAL", "Цифровая сборка и расчёт")]],
        "Схема развития проекта. Исходный манипулятор — отдельная физическая установка."),
    ("applications", "Сценарии будущего применения", [
        [("Сортировка", "Разные силуэты"), ("Упаковка", "Бережный контакт"), ("Подача деталей", "Обхват и позиционирование")],
        [("Учебный стенд", "Трение, рычаги, датчик"), ("Лаборатория", "Измерения потерь и разброса")]],
        "Иллюстрация вариантов применения. Проверок промышленного внедрения нет."),
]

def diagram_png(name, title, rows, footer):
    result = Image.new("RGB", (1400, 185+120*len(rows)), "white")
    draw = ImageDraw.Draw(result)
    draw.text((38,25),title,fill="#132d40",font=font(35,True))
    for i,row in enumerate(rows):
        spacing = 36
        width = (1320-spacing*(len(row)-1))//len(row)
        y = 95 + 120*i
        for j,(label,hint) in enumerate(row):
            x=40+j*(width+spacing)
            draw.rounded_rectangle((x,y,x+width,y+86),5,fill="#edf5f9",outline="#7091a4",width=2)
            draw.text((x+13,y+13),label,fill="#132d40",font=font(23,True))
            draw.text((x+13,y+49),hint,fill="#314b5c",font=font(17))
            if j+1<len(row):
                draw.line((x+width+5,y+43,x+width+30,y+43),fill="#a85125",width=3)
                draw.polygon([(x+width+31,y+43),(x+width+24,y+38),(x+width+24,y+48)],fill="#a85125")
    draw.text((40,result.height-48),footer,fill="#314b5c",font=font(21))
    result.save(TEAM / (name+".png"),optimize=True)

def font(size,bold=False):
    for candidate in (["arialbd.ttf","DejaVuSans-Bold.ttf"] if bold else ["arial.ttf","DejaVuSans.ttf"]):
        try:
            return ImageFont.truetype(candidate,size)
        except OSError:
            pass
    return ImageFont.load_default()

def project(parts, rows=((.82,-.57,0),(.16,.23,.96),(.55,.79,-.28))):
    rotation = np.asarray(rows)
    projected = {}
    for name, entry in parts.items():
        vertices = np.array(entry["vertices"]) @ rotation.T
        faces = np.array(entry["faces"],dtype=int)
        tri = vertices[faces]
        normals=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])
        norm=np.maximum(np.linalg.norm(normals,axis=1),1e-9)
        shading=np.abs(normals @ np.array([.34,.5,.71]))/norm
        depth=tri[:,:,2].mean(axis=1)
        projected[name]=(vertices,faces,shading,depth)
    return projected

def render(projected, names, selected, size, *, light=False, offset=None):
    bg="#fff" if light else "#112532"
    image=Image.new("RGB",size,bg)
    draw=ImageDraw.Draw(image)
    if not light:
        for x in range(0,size[0],22):
            draw.line((x,0,x,size[1]),fill="#1c3a4c")
        for y in range(0,size[1],22):
            draw.line((0,y,size[0],y),fill="#1c3a4c")
    geometry=[(name,*projected[name]) for name in names]
    vertices=np.concatenate([v+(offset or {}).get(n,0) for n,v,*_ in geometry])
    minimum, maximum=vertices.min(axis=0),vertices.max(axis=0)
    span=np.maximum(maximum-minimum,1.e-6)
    scale=min((size[0]-22)/span[0],(size[1]-22)/span[1])
    center=(minimum+maximum)*.5
    surface=[]
    centerpoints={}
    for name, v, faces, shading, depth in geometry:
        move=(offset or {}).get(name,0)
        points=v+move
        coords=((points[:,:2]-center[:2])*[scale,-scale]+np.array(size)/2).astype(int)
        centerpoints[name]=tuple(np.mean(coords,axis=0).astype(int))
        palette=np.array([196,89,39] if name in selected else ([112,149,170] if light else [61,99,118]))
        colors=np.clip(palette+shading[:,None]*48,0,255).astype(int)
        depthshift=float(move[2]) if not isinstance(move,int) else 0
        surface.extend(zip(depth+depthshift,coords[faces].tolist(),colors.tolist()))
    for _,points,c in sorted(surface,key=lambda f:f[0]):
        draw.polygon([tuple(p) for p in points],fill=tuple(c))
    return image,centerpoints

def generate_atlas(parts, groups):
    projection=project(parts)
    cell=(300,179)
    sprite=Image.new("RGB",(cell[0]*5,cell[1]*4),"#112532")
    neutral=[name for name in parts if not re.match(r"^Guard(Front|Rear)$",name)]
    for i,row in enumerate(groups):
        selected=set(row["cad"])
        representative=[n for n in row["cad"] if not re.match(r"^F[23]_",n)]
        representative=representative or row["cad"]
        tile=Image.new("RGB",cell,"#112532")
        draw=ImageDraw.Draw(tile)
        iso,_=render(projection,representative,selected,(162,149))
        assembled,_=render(projection,list(dict.fromkeys([*neutral,*row["cad"]])),selected,(137,149))
        tile.paste(iso,(0,30));tile.paste(assembled,(163,30))
        draw.text((8,7),"Деталь",fill="#cde1ec",font=font(13))
        draw.text((172,7),"Положение в сборке",fill="#cde1ec",font=font(13))
        draw.line((162,30,162,178),fill="#688ca0")
        sprite.paste(tile,((i%5)*cell[0],(i//5)*cell[1]))
    sprite.save(OUT/"atlas.webp",quality=85,method=6)

    offsets={}
    for name,part in parts.items():
        if re.match(r"^GuardFront|^GuardBoltF",name):
            offsets[name]=np.array([-85,10,-12])
        if re.match(r"^GuardRear|^GuardBoltR",name):
            offsets[name]=np.array([87,8,6])
        if re.match(r"^(MountAdapter|AdapterBolt)",name):
            offsets[name]=np.array([1,40,2])
    for light in [False,True]:
        canvas=Image.new("RGB",(1600,1000),"white" if light else "#112532")
        ink="#132d40" if light else "#d5e9f3"
        accent="#a85125" if light else "#ffae7d"
        d=ImageDraw.Draw(canvas)
        d.text((34,22),"MORPHIS_FINAL · сервисная разнесённая сборка",fill=ink,font=font(34,True))
        d.text((35,73),"Кожух и адаптер разнесены схематически. Детали построены по финальной CAD-геометрии.",fill=ink,font=font(19))
        model, locations=render(projection,list(parts),set(),(1020,840),light=light,offset=offsets)
        canvas.paste(model,(20,120))
        right=[];left=[]
        for group in groups:
            point=locations[group["cad"][0]]
            (left if point[0]<510 else right).append((point,group))
        for items,x,end in [(left,35,65),(right,1017,982)]:
            for k,(point,group) in enumerate(sorted(items,key=lambda x:x[0][1])):
                y=154+k*min(42,720/max(1,len(items)-1))
                d.line([(end,y),(20+point[0],120+point[1])],fill=accent,width=1)
                d.ellipse((x-15,y-15,x+15,y+15),fill="white" if light else "#112532",outline=accent,width=2)
                d.text((x,y),str(group["position"]),fill=ink,font=font(16,True),anchor="mm")
        for i,g in enumerate(groups):
            d.text((1060,132+i*41),f'{g["position"]:02d}  {g["name"]}',fill=ink,font=font(20))
        if light:
            canvas.save(TEAM/"assembly-numbered.png",optimize=True)
        else:
            canvas.resize((1120,700),Image.Resampling.LANCZOS).save(OUT/"assembly-numbered.webp",quality=84,method=6)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source",type=Path,default=ROOT.parent/"MORPHIS_FINAL")
    args=parser.parse_args()
    TEAM.mkdir(exist_ok=True)
    groups=load("components.json")
    with gzip.open(args.source/"REPORTS/morphis_meshes.json.gz","rt",encoding="utf-8") as f:
        parts=json.load(f)["parts"]
    assert len(parts)==189
    for group in groups:
        group["cad"]=[name for name in parts if re.search(group["pattern"],name)]
        assert group["cad"],group["id"]
    save_file(OUT/"components.json",json.dumps(groups,ensure_ascii=False,indent=2))
    csv_file(OUT/"cad-bom.csv",["CAD object","CAD group","Atlas position","Label"],[
        [name,part["group"],"/".join(str(g["position"]) for g in groups if name in g["cad"]),part.get("label",name)]
        for name,part in parts.items()])
    generate_atlas(parts,groups)
    dimensions = {
        "front": ("Вид спереди", ((1,0,0),(0,0,1),(0,1,0)), "204,81 × 341,03 мм"),
        "side": ("Вид сбоку", ((0,1,0),(0,0,1),(1,0,0)), "192,58 × 341,03 мм"),
        "top": ("Вид сверху", ((1,0,0),(0,1,0),(0,0,1)), "204,81 × 192,58 мм · пальцы через 120°"),
    }
    for name,(title,axes,dimension) in dimensions.items():
        drawing,_ = render(project(parts,axes),list(parts),set(),(1170,790),light=True)
        canvas=Image.new("RGB",(1280,940),"white")
        canvas.paste(drawing,(55,85))
        ink="#132d40"
        draw=ImageDraw.Draw(canvas)
        draw.text((35,25),title+" · MORPHIS_FINAL",fill=ink,font=font(36,True))
        draw.text((640,897),dimension,fill=ink,font=font(26),anchor="mm")
        canvas.save(TEAM/(name+"-final.png"),optimize=True)
    for name, title, rows, footer in DIAGRAMS:
        diagram(name,title,rows,footer)
        diagram_png(name,title,rows,footer)
    write_documents(groups)
    presentation_assets(args.source)

if __name__ == "__main__":
    from dossier_tables import write_documents, presentation_assets
    main()
