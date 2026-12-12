"""Render new high-resolution plates from the approved CAD tessellation."""
import argparse
import gzip
import json
from pathlib import Path
import shutil

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from final_dossier import ROOT, OUT, TEAM, font

WIDTH, HEIGHT = 1680, 1160
SOURCE = ROOT.parent / "MORPHIS_FINAL"
ASSETS = OUT / "atlas-hd"
VIEW = np.array([[.84,-.54,0],[.18,.28,.94],[.51,.79,-.34]])
LAMP = np.array([.20,-.42,.88])
BASIC = np.array([79,110,126])
ACCENT = np.array([223,120,64])

def prepare(parts):
    out = {}
    for number,(name,part) in enumerate(parts.items(),1):
        v = np.asarray(part["vertices"]) @ VIEW.T
        faces = np.asarray(part["faces"],dtype=int)
        tri=v[faces]
        normal=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])
        magnitude=np.maximum(1.e-10,np.linalg.norm(normal,axis=1))
        n=normal/magnitude[:,None]
        lambert=np.abs(n@LAMP)
        sheen=np.maximum(lambert-.82,0)*160
        value=(lambert*.55+.52)[:,None]
        base=np.array([91,107,115]) if name.startswith(("Guard","Tower")) else BASIC
        neutral=np.clip(value*base+20+sheen[:,None],0,255).astype(int)
        orange=np.clip(value*ACCENT+14+sheen[:,None],0,255).astype(int)
        out[name]=(number,v,faces,tri[:,:,2].mean(axis=1),neutral,orange)
    return out

def transform(source, offsets, size, pad):
    vertices=np.concatenate([m[1]+offsets.get(n,0) for n,m in source.items()])
    lo,hi=vertices.min(axis=0),vertices.max(axis=0)
    spans=np.maximum(hi-lo,0.00001)
    center=(lo+hi)*.5
    scale=min((size[0]-pad[0])/spans[0],(size[1]-pad[1])/spans[1])
    return center,scale

def raster(source, offsets, size, pad, selected=(), bounds=None):
    center,scale=bounds or transform(source,offsets,size,pad)
    color=Image.new("RGB",size)
    mask=Image.new("I",size)
    polys=[]
    anchors={}
    for name,(number,v,faces,depth,neutral,orange) in source.items():
        move=offsets.get(name,0)
        pts=(v+move-center)[:,:2]*[scale,-scale]+np.array(size)/2
        anchors[name]=tuple(np.median(pts,axis=0).astype(int))
        palette=orange if name in selected else neutral
        shift=0 if isinstance(move,int) else move[2]
        polys.extend(zip(depth+shift,pts.astype(int)[faces].tolist(),palette.tolist(),orange.tolist(),[number]*len(faces)))
    draw=ImageDraw.Draw(color)
    highlight=Image.new("RGB",size)
    orange_draw=ImageDraw.Draw(highlight)
    ids=ImageDraw.Draw(mask)
    for _,points,c,o,num in sorted(polys,key=lambda p:p[0]):
        polygon=[tuple(x) for x in points]
        draw.polygon(polygon,fill=tuple(c))
        orange_draw.polygon(polygon,fill=tuple(o))
        ids.polygon(polygon,fill=num)
    return color,highlight,mask,anchors

def artwork(color, mask, *, paper=False):
    size=color.size
    image=Image.new("RGB",size,"#f8fafb" if paper else "#102330")
    d=ImageDraw.Draw(image)
    line="#dfe7ed" if paper else "#1c394a"
    for x in range(0,size[0],80):
        d.line((x,0,x,size[1]),fill=line,width=2)
    for y in range(0,size[1],80):
        d.line((0,y,size[0],y),fill=line,width=2)
    alpha=Image.fromarray((np.asarray(mask)>0).astype(np.uint8)*255)
    shadow=Image.new("L",size)
    shadow.paste(alpha,(15,24))
    shadow=shadow.filter(ImageFilter.GaussianBlur(16)).point(lambda x:x*0.34)
    image.paste("#13283a" if paper else "#050a10",(0,0,*size),shadow)
    image.paste(color,(0,0),alpha)
    return image

def caption(img, title, note, *, paper=False):
    size=img.size
    ink="#15364a" if paper else "#e0edf3"
    muted="#395c72" if paper else "#9bbdcc"
    bg="#f8fafb" if paper else "#112635"
    d=ImageDraw.Draw(img)
    d.rectangle((0,0,size[0],120),fill=bg)
    d.rectangle((0,size[1]-90,size[0],size[1]),fill=bg)
    d.text((54,33),title,fill=ink,font=font(58,True))
    d.text((54,size[1]-62),note,fill=muted,font=font(37))
    return img.resize((WIDTH,HEIGHT),Image.Resampling.LANCZOS)

def save(img,path):
    img.save(path,format="WEBP",quality=82,method=5)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source",type=Path,default=SOURCE)
    args=parser.parse_args()
    ASSETS.mkdir(parents=True,exist_ok=True)
    white=TEAM/"ATLAS_HD"
    white.mkdir(parents=True,exist_ok=True)
    groups=json.loads((OUT/"components.json").read_text(encoding="utf-8"))
    with gzip.open(args.source/"REPORTS/morphis_meshes.json.gz","rt",encoding="utf-8") as f:
        raw=json.load(f)["parts"]
    assert len(raw)==189
    cad=prepare(raw)
    high=(WIDTH*2,HEIGHT*2)
    offsets={}
    for name in cad:
        if name.startswith(("GuardFront","GuardBoltF")):
            offsets[name]=np.array([-106,13,18])
        elif name.startswith(("GuardRear","GuardBoltR")):
            offsets[name]=np.array([110,2,-23])
        elif name.startswith(("MountAdapter","AdapterBolt")):
            offsets[name]=np.array([0,32,0])
    assembly,orange,labels,points=raster(cad,offsets,high,(400,355))
    ids=np.asarray(labels)
    markers={}
    # These image-space positions are shared by both visual callouts and the website.
    for side in (-1,1):
        chunk=sorted([g for g in groups if (points[g["cad"][0]][0]<high[0]/2)==(side==-1)],
                     key=lambda g:points[g["cad"][0]][1])
        for j,g in enumerate(chunk):
            markers[g["id"]]=[70 if side==-1 else high[0]-70,205+j*177]
    for g in groups:
        names=set(g["cad"])
        representative={n:d for n,d in cad.items() if n in names and not n.startswith(("F2_","F3_"))}
        representative=representative or {n:d for n,d in cad.items() if n in names}
        focus=f'{g["position"]:02d} · {g["name"]}'
        short="Габарит покупного датчика" if g["id"]=="sensor" else "CAD-геометрия MORPHIS_FINAL"
        if g["id"]=="tendons":
            representative={n:cad[n] for n in ("Branch1StraightTendon","F1_RunningTendon")}
            short="Ветвь № 1 · два участка по CAD"
        elif len(representative)<len(names):
            short="Представительный узел · один палец"
        isolated,_,shape,_=raster(representative,{},high,(500,440),representative)
        save(caption(artwork(isolated,shape),focus,short),ASSETS/(g["id"]+"-detail.webp"))
        caption(artwork(isolated,shape,paper=True),focus,short,paper=True).save(white/(f'{g["position"]:02d}-{g["id"]}.png'),optimize=True)
        overlay=Image.fromarray(np.isin(ids,[cad[n][0] for n in names]).astype(np.uint8)*255)
        tinted=Image.composite(orange,assembly,overlay)
        plate=artwork(tinted,labels)
        note="Сервисный вид · кожух и адаптер разнесены"
        if np.count_nonzero(np.asarray(overlay))<1400:
            # Show the real tessellated CAD part independently when it is occluded.
            # Use the identical projection, camera bounds and service offsets.
            focus_geometry={n:cad[n] for n in names}
            focus_color,_,focus_mask,_=raster(focus_geometry,offsets,high,(400,355),names,
                                             bounds=transform(cad,offsets,high,(400,355)))
            overlay=Image.fromarray((np.asarray(focus_mask)>0).astype(np.uint8)*255)
            plate.paste(focus_color,(0,0,*high),overlay.point(lambda n: n*0.83))
            note="Положение показано через перекрывающие детали"
        y,x=np.nonzero(np.asarray(overlay)[::5,::5])
        anchor=(int(np.median(x))*5,int(np.median(y))*5) if len(x) else points[g["cad"][0]]
        d=ImageDraw.Draw(plate)
        d.ellipse((anchor[0]-22,anchor[1]-22,anchor[0]+22,anchor[1]+22),outline="#fac19d",width=5)
        save(caption(plate,focus,note),ASSETS/(g["id"]+"-assembly.webp"))
        del overlay,tinted,plate,isolated,shape
        print(g["id"],flush=True)
    for paper in (False,True):
        plate=artwork(assembly,labels,paper=paper)
        d=ImageDraw.Draw(plate)
        for g in groups:
            xx,yy=markers[g["id"]]
            x,y=points[g["cad"][0]]
            ink="#a64e23" if paper else "#edaa7a"
            d.line((xx,yy,x,y),fill=ink,width=3)
            d.ellipse((x-9,y-9,x+9,y+9),fill=ink)
            if paper:
                d.ellipse((xx-37,yy-37,xx+37,yy+37),fill="#fff",outline=ink,width=4)
                d.text((xx,yy),str(g["position"]),fill=ink,font=font(38,True),anchor="mm")
        result=caption(plate,"Разнесённая сборка MORPHIS_FINAL","Кожух и адаптер разнесены условно. Номера соответствуют атласу.",paper=paper)
        if paper:
            result.save(TEAM/"assembly-numbered.png",optimize=True)
        else:
            save(result,ASSETS/"service-assembly.webp")
    (ASSETS/"positions.json").write_text(json.dumps({k:[round(x/high[0]*100,3),round(y/high[1]*100,3)]
         for k,(x,y) in markers.items()},indent=2)+"\n",encoding="utf-8")
if __name__=="__main__":
    main()
