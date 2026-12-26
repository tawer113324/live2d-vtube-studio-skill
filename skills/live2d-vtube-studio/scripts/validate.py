"""Check every source triangle and optionally compare the generated runtime with a trusted local Core."""
import ctypes as c
import math
from pathlib import Path


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sample(mesh, pose, defaults):
    stride=1
    corners=[(0,1.0)]
    for name,keys in mesh["axes"]:
        x=pose.get(name,defaults[name][1])
        i=max(k for k,v in enumerate(keys) if v<=x)
        t=(x-keys[i])/(keys[i+1]-keys[i]) if i+1<len(keys) else 0
        corners=[(idx+(i+j)*stride,weight*f) for idx,weight in corners
                 for j,f in ((0,1-t),(1,t)) if f>0]
        stride*=len(keys)
    out=[0.]*(len(mesh["uv"])+1)
    for idx,weight in corners:
        for i,v in enumerate(mesh["frames"][idx]):
            out[i]+=v*weight
    return out


def poses():
    yield {}
    for x in (-30,-23,-10,0,10,23,30):
        for y in (-30,-15,0,15,30):
            for blink in (0,1):
                yield dict(ParamAngleX=x,ParamAngleY=y,ParamAngleZ=x*.42,ParamHairFront=y/30,
                           ParamEyeBallX=x/30,ParamEyeBallY=-y/30,ParamEyeLOpen=blink,
                           ParamEyeROpen=1-blink,ParamBreath=.7,ParamMouthOpenY=.77*blink,
                           ParamMouthForm=x/30,ParamBrowLY=x/30,ParamBrowRY=-x/30)
    for level in (0,.025,.08,.15,.25,.5,.75,1):
        for angle in (-30,0,30):
            yield dict(ParamMouthOpenY=level,ParamAngleX=angle,ParamAngleY=30,
                       ParamEyeLOpen=level,ParamEyeROpen=level)
    for wrist in (-1,-.5,0,.5,1):
        for curl in (-1,0,1):
            yield dict(ParamWristL=wrist,ParamWristR=-wrist,ParamCurlR=curl,ParamCurlL=-curl)


def geometry(mesh, frame):
    xy=frame[1:]
    require(all(map(math.isfinite,frame)) and 0<=frame[0]<=1.00001,"Nonfinite or invalid opacity")
    idx=mesh["tri"]
    for i in range(0,len(idx),3):
        a,b,d=idx[i]*2,idx[i+1]*2,idx[i+2]*2
        area=(xy[b]-xy[a])*(xy[d+1]-xy[a+1])-(xy[b+1]-xy[a+1])*(xy[d]-xy[a])
        if area>=-1e-8:
            raise ValueError(f"{mesh['id']}: folded or collapsed triangle {i//3}")


def probe(data,path,lib):
    api=c.CDLL(str(Path(lib).resolve(strict=True)))
    P,I,U,F=c.c_void_p,c.c_int,c.c_uint,c.c_float
    ptr=c.POINTER
    def fn(name,res,*types):
        op=getattr(api,"csm"+name)
        op.argtypes=types
        op.restype=res
        return op
    def aligned(size):
        buf=c.create_string_buffer(size+64)
        return buf,(c.addressof(buf)+63)&~63
    payload=path.read_bytes()
    source,address=aligned(len(payload))
    c.memmove(address,payload,len(payload))
    require(fn("HasMocConsistency",I,P,U)(address,len(payload)), "Core rejects MOC structure")
    moc=fn("ReviveMocInPlace",P,P,U)(address,len(payload))
    require(moc,"Cannot load moc")
    length=fn("GetSizeofModel",U,P)(moc)
    mem,addr=aligned(length)
    model=fn("InitializeModelInPlace",P,P,P,U)(moc,addr,length)
    require(model,"Core initialization failed")
    def get(key,typ=I):
        return fn("Get"+key,typ,P)(model)
    n,m=get("ParameterCount"),get("DrawableCount")
    params=[p.decode() for p in get("ParameterIds",ptr(c.c_char_p))[:n]]
    layers=[p.decode() for p in get("DrawableIds",ptr(c.c_char_p))[:m]]
    require(set(params)==set(data["params"]) and m==len(data["layers"]), "Parameter or drawable mismatch")
    pv=get("ParameterValues",ptr(F))
    count=get("DrawableVertexCounts",ptr(I))
    masks=get("DrawableMasks",ptr(ptr(I)))
    nmask=get("DrawableMaskCounts",ptr(I))
    pages=get("DrawableTextureIndices",ptr(I))
    uv=get("DrawableVertexUvs",ptr(ptr(F)))
    update=fn("UpdateModel",None,P)
    w,h=data["width"],data["height"]
    ppu=max(w,h)
    peak=0
    for i,q in enumerate(data["layers"]):
        j=layers.index(q["id"])
        require(count[j]*2==len(q["uv"]) and pages[j]==q["page"],q["id"]+" page or mesh mismatch")
        require(all(abs((uv[j][k] if k%2==0 else 1-uv[j][k])-t)<1e-5 for k,t in enumerate(q["uv"])),
                q["id"]+" UV mismatch")
        wanted=[] if q["mask"]<0 else [data["layers"][q["mask"]]["id"]]
        require([layers[masks[j][v]] for v in range(nmask[j])]==wanted,q["id"]+" mask mismatch")
    for step,pose in enumerate(poses(),1):
        for i,name in enumerate(params):
            pv[i]=pose.get(name,data["params"][name][1])
        update(model)
        pts=get("DrawableVertexPositions",ptr(ptr(F)))
        alpha=get("DrawableOpacities",ptr(F))
        order=get("DrawableRenderOrders",ptr(I))
        for i,q in enumerate(data["layers"]):
            j=layers.index(q["id"])
            frame=sample(q,pose,data["params"])
            require(abs(alpha[j]-frame[0])<.0001 and order[j]==i,q["id"]+" opacity/order mismatch")
            error=max(abs((w/2+ppu*val if k%2==0 else h/2-ppu*val)-frame[k+1])
                      for k,val in enumerate(pts[j][:count[j]*2]))
            require(error<.08,f"{q['id']} at pose {step}: {error:.4f} px drift")
            peak=max(peak,error)
    return dict(poses=step,peakPixels=peak,coreVersion=hex(fn("GetVersion",U)()))


def validate(data,path,lib=None):
    raw=path.read_bytes()
    require(raw[:4]==b"MOC3" and len(raw)>1984,"Missing MOC file")
    layers=data["layers"]
    total=0
    for i,q in enumerate(layers):
        require(-1<=q["mask"]<i and 0<=q["page"]<len(data["textures"]),q["id"]+" invalid references")
        require(all(0<=v<=1 for v in q["uv"]),q["id"]+" invalid UV")
        for frame in q["frames"]:
            geometry(q,frame)
            total+=1
    for step,pose in enumerate(poses(),1):
        for q in layers:
            geometry(q,sample(q,pose,data["params"]))
    report=dict(meshes=len(layers),parameters=len(data["params"]),keyforms=total,
                sampledPoses=step,foldedTriangles=0,core=None)
    if lib:
        report["core"]=probe(data,path,lib)
    return report
