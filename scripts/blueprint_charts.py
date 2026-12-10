"""Export SVG graphs for the website and light-background documents."""
import csv
from html import escape
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "engineering"
OUT = ROOT / "public/blueprint/charts"
STROKES = ["#f79462", "#8acfee", "#eee78d"]
CASES = {"Nut":"Гайка", "Egg":"Яйцо", "Ball":"Мяч", "Bottle":"Бутылка", "Offset":"Смещение"}
def rows(file):
    with (DATA / file).open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))

def fmt(value):
    return f"{value:g}".replace(".", ",")

def text(x, y, label, color, size=15, anchor="start"):
    return f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" text-anchor="{anchor}">{escape(label)}</text>'

def chart(slug, title, xlabel, ylabel, series, xs, ys, *, categories=None, reference=None, points=False):
    for light in (False, True):
        bg, ink, line = ("#ffffff", "#223644", "#bdcad1") if light else ("#101f2c", "#c4dce7", "#385466")
        colors = ("#b64b20", "#136b96", "#686400") if light else STROKES
        x0,x1 = xs[0],xs[-1]
        y0,y1 = ys[0],ys[-1]
        X=lambda x: round(99 + (x-x0)*536/(x1-x0),2)
        Y=lambda y: round(275 - (y-y0)*163/(y1-y0),2)
        svg = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 700 366" role="img"><title>{escape(title)}</title>',
               f'<rect width="700" height="366" fill="{bg}"/>', '<g font-family="Segoe UI,Arial,sans-serif">',
               text(32,43,title,ink,24),text(31,84,ylabel,ink,16)]
        for i, (name, _) in enumerate(series):
            left = 170+i*138
            if name:
                svg.append(text(left,83,name,colors[i],14))
        for y in ys:
            svg.append(f'<path d="M 99 {Y(y)} H 635" stroke="{line}"/>')
            svg.append(text(83,Y(y)+5,fmt(y),ink,14,"end"))
        for index,x in enumerate(xs):
            label = categories[index] if categories else fmt(x)
            svg.append(text(X(x),299,label,ink,14,"middle"))
        if reference:
            value, label = reference
            svg.extend([f'<path d="M 99 {Y(value)} H 635" stroke="{ink}" stroke-dasharray="7 5"/>',
                        text(634,Y(value)-7,label,ink,13,"end")])
        for index,(_, data) in enumerate(series):
            color = colors[index]
            if not points:
                coords = " ".join(f"{X(x)},{Y(y)}" for x,y in data)
                svg.append(f'<polyline points="{coords}" fill="none" stroke="{color}" stroke-width="3"/>')
            for x,y in (data if points or len(data)<12 else []):
                if points:
                    svg.append(f'<path d="M {X(x)} {Y(y0)} V {Y(y)}" stroke="{color}" stroke-opacity=".32" stroke-width="2"/>')
                svg.append(f'<circle cx="{X(x)}" cy="{Y(y)}" r="4.5" fill="{color}"/>')
        svg.extend([text(366,337,xlabel,ink,14,"middle"),"</g></svg>"])
        suffix = "-print" if light else ""
        (OUT / f"{slug}{suffix}.svg").write_text("\n".join(svg),encoding="utf-8")

def main():
    OUT.mkdir(parents=True,exist_ok=True)
    trace=rows("trajectory.csv")
    hold=rows("holding_sensitivity.csv")
    release=json.loads((DATA/"release_calculation.json").read_text(encoding="utf-8"))
    revisions=rows("revision_dimensions.csv")
    chart("height","Высота открытой сборки","Ревизия","мм",
          [("",[(i,float(row["height_mm"])) for i,row in enumerate(revisions,1)])],
          [0,1,2,3,4],[320,340,360,380],categories=["",*(row["revision"] for row in revisions),""],points=True)
    curves = [(f"η = {eta:.0%}",[(float(row["mu"]),float(row["hold_N"])) for row in hold
               if row["case"]=="Bottle" and float(row["command_N"])==152 and float(row["eta"])==eta]) for eta in [.7,.8,.9]]
    chart("bottle","Удержание бутылки","Коэффициент трения μ","Н",curves,
          [.35,.5,.65,.8,.9],[0,4,8,12,16],reference=(release["bottle_target_N"],"Требуется 8,35 Н"),points=True)
    delays=[0,20,40,60,80,100,120]
    chart("egg","Оценка пика на приводе","Задержка, мс","Н",
          [("",[(t,61+30*.5*t/1000+1) for t in delays])],delays,[62,63,64,65])
    maxima=[max(float(row["drive_mm"]) for row in trace if row["case"]==name) for name in CASES]
    chart("stroke","Максимальный ход привода","Расчётный образец","мм",
          [("",list(enumerate(maxima,1)))],list(range(7)),[0,4,8,12,16],categories=["",*CASES.values(),""],points=True)
    offset=[row for row in trace if row["case"]=="Offset"]
    chart("offset","Перемещения тросовых ветвей","Сила на общем приводе, Н","мм",
          [(f"Ветвь № {i}",[(float(row["drive_N"]),float(row[f"s{i}_mm"])) for row in offset]) for i in range(1,4)],
          [0,15,30,45,60,75,90],[0,3,6,9,12])
    contact=release["offset_contact_force_N"]
    chart("contacts","Порядок контакта со смещённым мячом","Номер пальца в порядке контакта","Н на приводе",
          [("",[(1,contact[0]),(2,contact[2]),(3,contact[1])])],
          [0,1,2,3,4],[0,15,30,45,60],categories=["","№ 1","№ 3","№ 2",""],points=True)

if __name__ == "__main__":
    main()
