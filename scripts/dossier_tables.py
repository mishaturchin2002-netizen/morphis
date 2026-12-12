"""Write the dossier tables and PowerPoint-ready assets."""
import json
from math import ceil
import shutil
import textwrap

from PIL import Image, ImageDraw

from final_dossier import ROOT, OUT, DOCS, TEAM, font, load, save_file, csv_file, md_table

def money(value):
    return f'{value:,}'.replace(',', ' ') + ' ₽'

def calculate_budget(data):
    lot=data["lot"]
    reserve=data["reservePercent"]
    categories={}
    for category, _, _, qty, price, serial, setup, _, _ in data["items"]:
        total=categories.setdefault(category,[0,0])
        total[0]+=qty*price
        total[1]+=serial*lot+setup
    prototypes=sum(x[0] for x in categories.values())
    series=sum(x[1] for x in categories.values())
    return {"categories":categories,"prototypeBase":prototypes,"lotBase":series,
            "prototype":prototypes+ceil(prototypes*reserve/100),
            "lotTotal":series+ceil(series*reserve/100)}

def write_documents(groups):
    budget=load("budget.json")
    summary=calculate_budget(budget)
    save_file(OUT/"budget-summary.json",json.dumps(summary,ensure_ascii=False,indent=2))
    items=budget["items"]
    headers=["Раздел","Позиция","Ед.","Кол-во","₽/ед.","Один, ₽","Серия, ₽/шт.","Общие, ₽","Основание"]
    values=[[category,name,unit,qty,price,qty*price,serial,setup,
             note+(f" [Источник]({url})" if url else "")] for category,name,unit,qty,price,serial,setup,note,url in items]
    csv_file(OUT/"cost-inputs.csv",headers+["URL"],[
        [category,name,unit,qty,price,qty*price,serial,setup,note,url]
        for category,name,unit,qty,price,serial,setup,note,url in items])
    reserve=budget["reservePercent"]
    lot=budget["lot"]
    save_file(DOCS/"Economics.md",f"""# Предварительная смета MORPHIS_FINAL

Один опытный образец: **{money(summary["prototype"])}** с резервом {reserve}%. Условная партия {lot} штук: **{money(summary["lotTotal"])}** или **{money(round(summary["lotTotal"]/lot))} за штуку**. Ценовые ориентиры проверены 12 декабря 2026 года; остаток привода у указанного поставщика 0, итог не является коммерческим предложением.

{md_table(headers,values)}

До резерва один образец составляет {money(summary["prototypeBase"])}; партия составляет {money(summary["lotBase"])}. Для партии переменное значение умножено на {lot}, разовая оснастка, программирование и подготовка стенда учтены один раз. Резерв {reserve}% начислен на весь базовый бюджет и округлён вверх до рубля. Резерв покрывает допустимые изменения закупок и переделку деталей; определённой статистики затрат пока нет.

Сравнение рассчитано на одинаковую конструкцию. Потенциальная экономия связана с повторной обработкой по одной программе, раскроем заготовок и общей наладкой. Цена поставки привода, состав конкретной комплектации, допуски, брак, отходы, доступность оборудования и доставка сильнее всего влияют на итог. В бюджет не входят разработка, промышленная сертификация, ресурсные испытания и интеграция с роботом. Историческая оценка около 52 500 ₽ методически независима.

[Исходные данные CSV](../public/dossier/cost-inputs.csv) · [Ведомость CAD](../public/dossier/cad-bom.csv).
""")
    materials=load("materials.json")
    save_file(DOCS/"Materials.md","# Предварительный выбор материалов\n\n"+md_table(
        ["Материал","Деталь","Свойства","Альтернатива","Ограничение","Операция и проверка"],
        [row[:-1] for row in materials])+"""

Для одинакового объёма 100 см³ алюминий при 2,70 г/см³ весит около 270 г, обычная сталь при 7,85 г/см³ — 785 г. Это сравнение плотностей, а не масс взаимозаменяемых деталей. Нужную жёсткость определяют также геометрия и модуль упругости.

Печатный пластик рационален для кожуха: он не задаёт основные базы нагруженных шарниров. В силовой раме, направляющих и осях обычный печатный пластик может ползти, терять посадку и изнашиваться. Полностью стальная конструкция увеличивает массу подвижных деталей и нагрузку на привод. Нагрузки и износ нужно проверить, прежде чем фиксировать марки и процессы.
""")
    save_file(DOCS/"Components.md","# Каталог компонентов MORPHIS_FINAL\n\n"+md_table(
        ["Поз.","Узел","Количество","Расположение","Назначение","Параметры","Материал","Изготовление","Связи"],
        [[g[k] for k in ["position","name","count","location","role","spec","material","process","links"]] for g in groups])+"""

[Подробная CAD-ведомость из 189 объектов](../public/dossier/cad-bom.csv) · [Разнесённая сборка](../public/dossier/assembly-numbered.webp).

Количество CAD-объектов не является закупочным количеством. Так, корпус и шток отдельно представлены в геометрии одного привода, гибкая ветвь может иметь более одного геометрического сегмента, а фиксаторы соответствуют конкретной сборке. Часть элементов не включена в основную группу атласа, но остаётся в полной ведомости. Дифференциал образуют оба коромысла, ползуны, ролики и направляющие.
""")
    comparison=load("comparison.json")
    save_file(DOCS/"Comparison.md","# Сравнение архитектур\n\n"+md_table(
        ["Решение","Пальцы","Привод","Адаптация и данные","Практические ограничения","Отличие от MORPHIS"],
        [[f"[{r[0]}]({r[-1]})" if r[-1] else r[0],*r[1:-1]] for r in comparison])+"""

Числа производителей измерены в разных режимах. Контактная сила серийных захватов и уставка F на приводе MORPHIS не являются взаимозаменяемыми величинами. Цены и грузоподъёмности без сопоставимых испытаний не сравниваются. Фотографии производителей не включены в комплект, поскольку разрешения на повторное использование не проверены.
""")
    palette=["#264e67","#416e83","#6b8794","#b97952","#93573c","#4c6877","#65767c"]
    cat=summary["categories"]
    subtotal=summary["prototypeBase"]
    shapes=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1120 435" width="1120" height="435"><rect width="1120" height="435" fill="white"/><g fill="#132d40" font-family="Arial,sans-serif"><text x="34" y="45" font-size="29" font-weight="bold">Структура затрат первого образца</text>']
    image=Image.new("RGB",(1400,600),"white")
    draw=ImageDraw.Draw(image)
    draw.text((40,30),"Структура затрат первого образца",fill="#132d40",font=font(40,True))
    for i,(label,(value,_)) in enumerate(cat.items()):
        y=72+i*40
        ratio=value/subtotal
        shapes.append(f'<text x="35" y="{y+20}" font-size="18">{label}</text><rect x="214" y="{y+4}" width="{ratio*1700:.1f}" height="25" fill="{palette[i]}"/><text x="874" y="{y+20}" font-size="17">{money(value)} · {ratio:.0%}</text>')
        yy=93+i*58
        draw.text((40,yy+4),label,fill="#132d40",font=font(22))
        draw.rectangle((266,yy,266+ratio*2200,yy+33),fill=palette[i])
        draw.text((1080,yy+4),f"{money(value)} · {ratio:.0%}",fill="#132d40",font=font(22))
    note=f"Итого с резервом {reserve}%: {money(summary['prototype'])}"
    shapes.append(f'<text x="35" y="407" font-size="20">{note}</text></g></svg>')
    save_file(OUT/"cost-structure.svg","".join(shapes))
    draw.text((40,534),note,fill="#132d40",font=font(30,True))
    image.save(TEAM/"cost-structure.png",optimize=True)
    return summary

def table_image(name,title,header,rows,widths):
    result=Image.new("RGB",(sum(widths)+80,120+96*(len(rows)+1)),"white")
    d=ImageDraw.Draw(result)
    d.text((40,28),title,fill="#132d40",font=font(38,True))
    for idx,row in enumerate([header,*rows]):
        x=40
        y=100+96*idx
        for value,width in zip(row,widths):
            fs=24 if idx==0 else 22
            d.rectangle((x,y,x+width,y+96),fill="#e2eff5" if idx==0 else "white",outline="#96b4c3",width=1)
            lines=textwrap.wrap(str(value),width=max(7,int((width-25)/(fs*.53))))
            if len(lines)>4:
                raise ValueError(f"Row overflow: {value}")
            for i,line in enumerate(lines):
                d.text((x+12,y+7+i*21),line,fill="#132d40",font=font(fs,idx==0))
            x+=width
    result.save(TEAM/(name+".png"),optimize=True)

def presentation_assets(source):
    shutil.copyfile(source/"RENDERS/03_Studio_Light.png",TEAM/"hero.png")
    for name in ["09_Finger","08_Differential"]:
        shutil.copyfile(source/"RENDERS"/(name+".png"),TEAM/(name+".png"))
    shutil.copyfile(OUT/"bottle-forces.svg",TEAM/"bottle-forces.svg")
    shutil.copyfile(DOCS/"MORPHIS_QR.png",TEAM/"site-qr.png")
    shutil.copyfile(DOCS/"MORPHIS_QR.svg",TEAM/"site-qr.svg")
    shutil.copyfile(DOCS/"Transmission_R1.webp",TEAM/"transmission-R1.webp")
    shutil.copyfile(ROOT/"public/blueprint/finger-kinematics.svg",TEAM/"finger-kinematics.svg")
    cases=[("nut","Гайка M8 · 6 г"),("egg","Яйцо · 65 г"),("tennis","Теннисный мяч · 58 г"),("bottle","Бутылка 0,5 л · 540 г"),("offset","Смещённый мяч · 58 г")]
    for count in [4,5]:
        result=Image.new("RGB",(390*count,420),"white")
        d=ImageDraw.Draw(result)
        d.text((24,17),"Предметные сценарии MORPHIS_FINAL",fill="#132d40",font=font(32,True))
        for i,(slug,label) in enumerate(cases[:count]):
            with Image.open(source/"RENDERS"/{
                "nut":"10_Nut.png","egg":"11_Egg.png","tennis":"12_Tennis.png","bottle":"13_Bottle.png","offset":"14_Offset.png"}[slug]) as shot:
                shot.thumbnail((375,290),Image.Resampling.LANCZOS)
                result.paste(shot,(i*390+7,93+(230-shot.height)//2))
            d.text((i*390+13,338),label,fill="#132d40",font=font(22,True))
        d.text((24,383),"Рендеры цифровой модели. Физические испытания этих сцен не проводились.",fill="#364f60",font=font(20))
        result.save(TEAM/(f"scenarios-{count}.png"),optimize=True)
        result.resize((1100,round(420*1100/result.width)),Image.Resampling.LANCZOS).save(OUT/(f"scenarios-{count}.webp"),quality=86)
    table_image("materials-table","Материалы опытного образца",["Деталь","Материал","Почему"],[
        [x[1],x[0],x[2]] for x in load("materials.json")],[265,350,750])
    table_image("analogues-table","Аналоги MORPHIS",["Модель","Пальцы","Принцип адаптации"],[
        [x[0],x[1],x[3]] for x in load("comparison.json")],[415,230,920])
    data=load("budget.json")
    summary=calculate_budget(data)
    table_image("budget-table","Смета опытного образца",["Статья","Единично","Партия, 5 шт."],[
        [k,money(v[0]),money(v[1])] for k,v in summary["categories"].items()
    ]+[["Итого с резервом 12%",money(summary["prototype"]),money(summary["lotTotal"])]],[620,330,365])
    table_image("revision-timeline","История ревизий",["Этап","Что менялось"],[
        ["Предварительное исследование","Проба серого манипулятора и формирование требований"],
        ["V0.1","Первый цифровой вариант"],
        ["V1.0 R1","Шарнирные пальцы и проверка кинематики"],
        ["FINAL_RELEASE","Расчётные сцены и рабочий комплект"],
        ["V1.1 COMPACT","Корпус и компоновка"],
        ["MORPHIS_FINAL","Утверждённое исполнение"]],[650,750])
