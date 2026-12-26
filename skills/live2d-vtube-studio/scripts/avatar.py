"""Create an independent layered avatar project, export the runtime and a standalone preview."""
import argparse
import base64
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import uuid

import moc
import raster
import rig

HERE=Path(__file__).resolve().parent
SAMPLE=HERE.parent/"assets/starter"
JAR_SHA="3f25639e752845c828374227b22842ba02748a39f5e5976f0d9424975c942f15"


def save(path,data):
    path.write_text(json.dumps(data,ensure_ascii=False,indent=2,allow_nan=False)+"\n",encoding="utf-8")


def load(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def filename(name):
    if (not re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_-]{0,47}",name) or
        re.fullmatch(r"(?i)CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9]|proof",name)):
        raise ValueError(f"Use an ASCII identifier starting with a letter: {name!r}")
    return name


def fresh(path):
    dst=path.resolve()
    if dst.exists() or path.is_symlink() or any(p.name.casefold()=="live2dmodels" for p in (dst,*dst.parents)):
        raise ValueError(f"Choose a new folder outside Live2DModels: {path}")
    return dst


def init(args):
    out=fresh(args.project)
    name=filename(args.name)
    layers=[]
    if args.from_art:
        src=args.from_art.resolve(strict=True)
        for f in sorted(src.glob("*.png")):
            match=re.fullmatch(r"\d+_([A-Za-z][A-Za-z0-9_-]*)__([a-z_]+)",f.stem)
            if not match or match[2] not in rig.ROLES or f.is_symlink():
                raise ValueError(f"Expected ordered layers such as 010_Face__face.png: {f.name}")
            ident,role=filename(match[1]),match[2]
            w,h,_=raster.read_png(f)
            if layers and (w,h)!=size:
                raise ValueError("Full-canvas PNGs must share the same dimensions")
            size=w,h
            layers.append(dict(id=ident,role=role,file=f.name,x=0,y=0))
        if not layers:
            raise ValueError("Provide separate full-canvas RGBA layers")
        anchors={k:round(v*(h/1280 if k.endswith("Y") else w/1024),3)
                 if k in ("center","eyeY","eyeSpan","chinY","mouthY","faceWidth") else v
                 for k,v in rig.DEFAULT.items()}
    elif args.redraw:
        from illustration import draw,SIZE
        size=SIZE
        anchors=rig.DEFAULT.copy()
        painted=draw()
        for ident,role,pic in painted:
            x,y,r,b=pic.getbbox()
            layers.append(dict(id=ident,role=role,file=ident+".png",x=x,y=y))
    else:
        src=SAMPLE
        starter=load(src/"layout.json")
        size=starter["width"],starter["height"]
        anchors=starter["anchors"]
        layers=starter["layers"]
    if len({q["id"].lower() for q in layers})!=len(layers):
        raise ValueError("Layer IDs must be unique, even on a case-insensitive filesystem")
    out.mkdir(parents=True)
    (out/"art").mkdir()
    for i,q in enumerate(layers):
        if Path(q["file"]).name!=q["file"] or not q["file"].lower().endswith(".png"):
            raise ValueError("Expected a plain PNG filename")
        dest=out/"art"/q["file"]
        if args.redraw:
            pic=painted[i][2]
            face=pic.crop(pic.getbbox())
            raster.write_png(dest,*face.size,face.tobytes())
        else:
            shutil.copyfile(src/q["file"],dest)
    save(out/"project.json",dict(name=name,modelID=uuid.uuid4().hex,width=size[0],height=size[1],
                                anchors=anchors,layers=layers))
    print("Editable project:",out)


def artwork(project,config):
    w,h=config["width"],config["height"]
    if any(type(n)!=int or not 16<=n<=8192 for n in (w,h)) or w*h>20000000:
        raise ValueError("Check canvas dimensions")
    a=dict(config["anchors"],height=h)
    if (not all(math.isfinite(a[k]) for k in rig.DEFAULT) or
        not (0<a["eyeY"]<a["mouthY"]<a["chinY"]<=h and 0<a["center"]<w and
             0<a["eyeSpan"]<a["faceWidth"]<=w and
             all(0<=a[k]<=1.5 for k in ("yaw","pitch","roll","sway")))):
        raise ValueError("Check eye, mouth, chin, width and motion landmarks")
    layers=[]
    root=(project/"art").resolve(strict=True)
    if root.parent!=project:
        raise ValueError("Use a local art folder")
    for item in config["layers"]:
        q=item.copy()
        key,role=filename(q["id"]),q["role"]
        if role not in rig.ROLES or (role in rig.EYES and key[-1] not in "LR"):
            raise ValueError(f"Unknown role or missing L/R suffix: {key} {role}")
        if "grid" in q and (len(q["grid"])!=2 or not all(type(v)==int and 1<=v<=25 for v in q["grid"])):
            raise ValueError(f"Check mesh grid for {key}")
        if "wrist" in q:
            if role not in {"arm","hand","finger"} or key[-1] not in "LR":
                raise ValueError("Use wrist with arm, hand or finger and an L/R suffix")
            for joint in (["wrist","knuckle"] if role=="finger" else ["wrist"]):
                if len(q[joint])!=2 or not all(math.isfinite(v) for v in q[joint]):
                    raise ValueError("Expected a joint position [x,y]")
        elif role=="finger":
            raise ValueError("Each finger needs wrist and knuckle positions")
        f=(root/q["file"]).resolve(strict=True)
        if f.parent!=root or f.suffix.lower()!=".png":
            raise ValueError("Expected a PNG in art/")
        dx,dy,lw,lh,pixels=raster.crop(*raster.read_png(f))
        x,y=q["x"]+dx,q["y"]+dy
        if type(x)!=int or type(y)!=int or min(x,y)<0 or x+lw>w or y+lh>h:
            raise ValueError(f"Artwork exceeds neutral canvas: {key}")
        q.update(x=x,y=y,w=lw,h=lh,pixels=pixels,visible=role not in ("mouth","closed_eye","jaw"))
        layers.append(q)
    ids=[q["id"] for q in layers]
    if not ids or len(ids)>180 or len(set(k.lower() for k in ids))!=len(ids):
        raise ValueError("Expected 1 to 180 unique layers")
    for i,q in enumerate(layers):
        r=q["role"]
        default={"iris":"eye_white","jaw":"face","shadow":"neck","blush":"face"}.get(r)
        mask=q.get("mask")
        if "mask" not in q and default:
            matches=[p["id"] for p in layers if p["role"]==default and (r!="iris" or p["id"][-1]==q["id"][-1])]
            if len(matches)!=1:
                raise ValueError(f"Specify a mask for {q['id']}")
            mask=matches[0]
        q["mask"]=ids.index(mask) if mask else -1
        if q["mask"]>=i:
            raise ValueError(f"Mask must precede {q['id']} in the stack")
    return layers,a


def profile(name,uid,params):
    settings=[]
    sources={"AngleX":"FaceAngleX","AngleY":"FaceAngleY","AngleZ":"FaceAngleZ",
             "EyeLOpen":"EyeOpenLeft","EyeROpen":"EyeOpenRight","EyeBallX":"EyeRightX",
             "EyeBallY":"EyeRightY","MouthOpenY":"MouthOpen","MouthForm":"MouthSmile",
             "BrowLY":"Brows","BrowRY":"Brows","Breath":""}
    for key,(lo,_,hi) in params.items():
        short=key[5:]
        if short not in sources:
            continue
        source=sources[short]
        low,high=lo,hi
        if source in ("MouthSmile","Brows"): low,high=0,1
        if source=="MouthOpen": high=.75
        if source=="EyeRightX": lo,hi=hi,lo
        settings.append(dict(Name=short,Input=source,OutputLive2D=key,InputRangeLower=low,
                             InputRangeUpper=high,OutputRangeLower=lo,OutputRangeUpper=hi,
                             ClampInput=True,ClampOutput=True,UseBlinking=False,UseBreathing=short=="Breath",
                             Smoothing=2 if source in ("MouthOpen","EyeOpenLeft","EyeOpenRight") else 8))
    return dict(Version=1,Name=name,ModelID=uid,ModelFolder="<VTS_MODEL_BASE_PATH_PLACEHOLDER>",
                FileReferences=dict(Model=name+".model3.json",Icon="icon.png",IdleAnimation="",IdleAnimationWhenTrackingLost=""),
                SavedModelPosition=dict(Position=dict(x=0,y=0,z=0),Rotation=dict(x=0,y=0,z=0,w=1),Scale=dict(x=1,y=1,z=1)),
                ModelPositionMovement=dict(Use=False,X=0,Y=0,Z=0,SmoothingX=10,SmoothingY=10,SmoothingZ=10),
                PhysicsSettings=dict(Use=True,PhysicsStrength=75,WindStrength=0,DraggingPhysicsStrength=30),
                ParameterSettings=settings,Hotkeys=[],SavedActiveExpressions=[],
                HotkeySettings=dict(UseOnScreenHotkeys=False,UseKeyboardHotkeys=False,SendOnScreenHotkeysToPC=False,OnScreenHotkeyAlpha=70),
                GeneralSettings=dict(ModelVolume=90,TimeUntilTrackingLostIdleAnimation=0,EnableExpressionSaving=False))


def physics():
    node=lambda x,y:dict(X=x,Y=y)
    source=dict(Target="Parameter",Id="ParamAngleX")
    dest=dict(Target="Parameter",Id="ParamHairFront")
    setting=dict(Id="HairSwing",Input=[dict(Source=source,Weight=100,Type="Angle",Reflect=False)],
                 Output=[dict(Destination=dest,VertexIndex=1,Scale=1.6,Weight=100,Type="Angle",Reflect=True)],
                 Vertices=[dict(Position=node(0,y),Mobility=.84,Delay=.85,Acceleration=1.12,Radius=y) for y in (0,10)],
                 Normalization={k:dict(Minimum=-10,Maximum=10,Default=0) for k in ("Position","Angle")})
    return dict(Version=3,Meta=dict(PhysicsSettingCount=1,TotalInputCount=1,TotalOutputCount=1,VertexCount=2,Fps=30,
                EffectiveForces=dict(Gravity=node(0,-1),Wind=node(0,0)),PhysicsDictionary=[dict(Id="HairSwing",Name="Hair")]),
                PhysicsSettings=[setting])


def editor(out,name,w,h,layers,pages,jar,jdk):
    if hashlib.sha256(jar.read_bytes()).hexdigest()!=JAR_SHA:
        raise ValueError("Use the documented Umamo 0.6.0 Windows x64 jar")
    java=lambda exe: str(jdk/"bin"/(exe+(".exe" if os.name=="nt" else ""))) if jdk else exe
    with tempfile.TemporaryDirectory(dir=out) as folder:
        root=Path(folder)
        (root/"layers").mkdir()
        for f in [*pages,out/name/(name+".moc3"),out/(name+".psd")]:
            shutil.copyfile(f,root/f.name)
        rows=[]
        for i,q in enumerate(layers):
            raster.write_png(root/"layers"/(q["id"]+".png"),q["w"],q["h"],q["pixels"])
            rows.append("\t".join(map(str,[q["id"],i+101,q["x"],q["y"],q["page"],q["ax"],q["ay"],int(q["visible"])])))
        (root/"layers.tsv").write_text("\n".join(rows)+"\n",encoding="utf-8")
        subprocess.run([java("javac"),"-encoding","UTF-8","-proc:none","-cp",str(jar),"-d",folder,str(HERE/"EditorExport.java")],check=True)
        subprocess.run([java("java"),"-Djava.awt.headless=true","-Xmx3g","-cp",folder+os.pathsep+str(jar),
                        "EditorExport",folder,name,str(w),str(h)],check=True)
        for f in (name+".cmo3","proof.moc3"):
            shutil.copyfile(root/f,out/f)


def build(args):
    project=args.project.resolve(strict=True)
    config=load(project/"project.json")
    name=filename(config["name"])
    uid=uuid.UUID(config["modelID"]).hex
    out=fresh(args.out or project/"build")
    if out.is_relative_to(project/"art") or out.is_relative_to(HERE.parent/"assets"):
        raise ValueError("Keep the build outside the art folder")
    layers,a=artwork(project,config)
    width,height=config["width"],config["height"]
    target=out/name
    target.mkdir(parents=True)
    pages=raster.atlas(layers,target)
    meshes=[rig.mesh(layer,a) for layer in layers]
    params=rig.parameter_ranges(meshes)
    if not params:
        raise ValueError("At least one movable part is required")
    model=target/(name+".moc3")
    model.write_bytes(moc.encode(width,height,params,meshes))
    flat=raster.composite(layers,width,height)
    raster.write_psd(out/(name+".psd"),width,height,layers,flat)
    raster.write_png(out/"artwork.png",width,height,flat)
    icon=bytearray()
    for y in range(256):
        for x in range(256):
            u,v=int(width/2+(x-128)*min(width,height)/256),int(y*min(width,height)/256)
            offset=4*(u+width*v)
            icon.extend(flat[offset:offset+4])
    raster.write_png(target/"icon.png",256,256,icon)
    refs=dict(Moc=model.name,Textures=[p.name for p in pages],DisplayInfo=name+".cdi3.json")
    if "ParamHairFront" in params:
        refs["Physics"]=name+".physics3.json"
        save(target/refs["Physics"],physics())
    groups=[]
    for group,keys in (("EyeBlink",["ParamEyeLOpen","ParamEyeROpen"]),("LipSync",["ParamMouthOpenY"])):
        present=[key for key in keys if key in params]
        if present:
            groups.append(dict(Target="Parameter",Name=group,Ids=present))
    save(target/refs["DisplayInfo"],dict(Version=3,Parameters=[dict(Id=k,GroupId="",Name=k[5:]) for k in params],
         ParameterGroups=[],Parts=[dict(Id="PartAvatar",Name="Avatar")]))
    save(target/(name+".model3.json"),dict(Version=3,FileReferences=refs,Groups=groups))
    save(target/(name+".vtube.json"),profile(name,uid,params))
    data=dict(width=width,height=height,params=params,layers=meshes,
              textures=["data:image/png;base64,"+base64.b64encode(f.read_bytes()).decode() for f in pages])
    # Keep translations in the generated file so file:// previews work offline.
    assets=HERE.parent/"assets"
    strings={lang:load(assets/f"viewer.{lang}.json") for lang in ("en","ru")}
    if strings["en"].keys()!=strings["ru"].keys():
        raise ValueError("Viewer translation keys differ")
    data.update(language=args.lang,strings=strings)
    template=(assets/"preview.html").read_text(encoding="utf-8")
    payload=json.dumps(data,allow_nan=False,separators=(",",":")).replace("<","\\u003c")
    (out/"preview.html").write_text(template.replace("__AVATAR_JSON__",payload),encoding="utf-8")
    from check_model import inspect
    from validate import validate
    inspect(target)
    report=validate(data,model,args.core)
    save(out/"checks.json",report)
    if args.editor:
        editor(out,name,width,height,layers,pages,args.editor.resolve(strict=True),args.jdk)
        if args.core:
            report["editor"]=validate(data,out/"proof.moc3",args.core)
            save(out/"checks.json",report)
    print("Runtime:",target)
    print("Review:",out/"preview.html")
    print("Layers:",len(layers),"Parameters:",len(params),"Core tested:",bool(args.core))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest="action",required=True)
    new=sub.add_parser("init",help="Create a new source project with a unique ID")
    new.add_argument("project",type=Path)
    new.add_argument("--name",default="Avatar")
    group=new.add_mutually_exclusive_group()
    group.add_argument("--from-art",type=Path,help="Directory of full canvas NN_Id__role.png layers")
    group.add_argument("--redraw",action="store_true",help="Repaint the included vector example using Pillow")
    make=sub.add_parser("build",help="Build a new output directory, never overwrite a previous one")
    make.add_argument("project",type=Path)
    make.add_argument("--out",type=Path)
    make.add_argument("--lang",choices=("en","ru"),default="en",
                      help="Initial preview language (default: en). The viewer can switch languages offline.")
    make.add_argument("--core",type=Path,help="Check against a trusted local Cubism Core shared library")
    make.add_argument("--editor",type=Path,help="Optional Umamo 0.6.0 jar for CMO3")
    make.add_argument("--jdk",type=Path,help="JDK 21 home if not on PATH")
    args=parser.parse_args()
    (init if args.action=="init" else build)(args)


if __name__=="__main__":
    try:
        main()
    except (ValueError,TypeError,KeyError,OSError,ImportError,subprocess.CalledProcessError) as err:
        sys.exit(f"Build stopped: {err}")
