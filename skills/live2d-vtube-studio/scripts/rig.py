"""Build model-space keyforms directly from the neutral drawing and its landmarks."""
from math import cos, sin, radians
from moc import combinations
from raster import SIZE

ROLES = set("back_hair body neck face ear blush eye_white iris lash lower_lash brow closed_eye nose mouth lip fringe side_hair pin shadow jaw arm hand finger leg static".split())
EYES = set("eye_white iris lash lower_lash closed_eye brow".split())
DEFAULT = dict(center=512,eyeY=545,eyeSpan=252,chinY=795,mouthY=700,faceWidth=524,
               yaw=1.0,pitch=1.0,roll=1.0,sway=1.0)
STEPS = {"face":(11,12),"back_hair":(8,10),"fringe":(10,8),"side_hair":(6,10),
         "body":(8,7),"mouth":(10,4),"lip":(10,3),"neck":(4,4),"jaw":(9,4)}
ANGLES = [-30,-15,0,15,30]
SIGNED = [-1,0,1]


def smooth(t):
    t=min(1,max(0,t))
    return t*t*(3-2*t)


def axes_for(q):
    r=q["role"]
    if r=="static":
        return []
    if "wrist" in q:
        side=q["id"][-1]
        axes=[("ParamBreath",[0,1]),("ParamWrist"+side,SIGNED)]
        if r=="finger":
            axes.append(("ParamCurl"+side,SIGNED))
        return axes
    if r in {"body","neck","leg","arm","hand"}:
        return [("ParamBreath",[0,1])] if r!="leg" else []
    axes=[("ParamAngleX",ANGLES),("ParamAngleY",[-30,0,30]),("ParamAngleZ",[-30,0,30])]
    if r in EYES-{"brow"}:
        axes.append(("ParamEye"+q["id"][-1]+"Open",[0,.18,.55,1]))
    if r=="iris":
        axes.extend([("ParamEyeBallX",SIGNED),("ParamEyeBallY",SIGNED)])
    if r=="brow":
        axes.append(("ParamBrow"+q["id"][-1]+"Y",SIGNED))
    if r in {"mouth","lip"}:
        axes.extend([("ParamMouthOpenY",[0,.09,.3,.65,1]),("ParamMouthForm",SIGNED)])
    if r in {"fringe","side_hair","back_hair"}:
        axes.append(("ParamHairFront",SIGNED))
    return axes


def parameter_ranges(meshes):
    params={}
    for mesh in meshes:
        for name,keys in mesh["axes"]:
            params[name]=[keys[0],int(name in ("ParamEyeLOpen","ParamEyeROpen")),keys[-1]]
    return params


def opacity(role,p,eye):
    if role=="mouth": return smooth(p["ParamMouthOpenY"]/.09)
    if role=="lip": return 1-smooth(p["ParamMouthOpenY"]/.09)
    if role=="closed_eye": return 1-smooth(eye/.18)
    if role in EYES-{"brow"}: return smooth(eye/.18)
    if role=="jaw": return smooth(p["ParamAngleY"]/30)
    return 1


def project(role,side,x,y,p,a,eye):
    cx,ey,ex,my,cy,fw=(a[k] for k in ("center","eyeY","eyeSpan","mouthY","chinY","faceWidth"))
    if role in {"static","leg"}:
        return x,y
    if role in {"body","neck","arm","hand","finger"}:
        return x,y-.012*fw*p["ParamBreath"]*smooth((a["height"]-y)/fw)
    yaw=p["ParamAngleX"]/30*a["yaw"]
    pitch=p["ParamAngleY"]/30*a["pitch"]
    roll=radians(-p["ParamAngleZ"]*.42*a["roll"])
    u=(x-cx)/fw
    v=(y-ey)/fw
    if role=="shadow":
        return x+yaw*fw*.042,y-max(pitch,0)*fw*.090+abs(yaw)*fw*.021*u
    if role in EYES:
        if role=="brow":
            y-=fw*.036*p["ParamBrow"+side+"Y"]
        elif role!="closed_eye":
            if role=="iris":
                x+=p["ParamEyeBallX"]*ex*.068
                y-=p["ParamEyeBallY"]*ex*.049
            else:
                # The eyelids close around a round iris. Only the sclera mask narrows.
                y=ey+(y-ey)*(.045+.955*eye)
    if role in {"lip","mouth"}:
        opening=p["ParamMouthOpenY"]
        form=p["ParamMouthForm"]
        edge=min(1,abs((x-cx)/ex)*4)
        x=cx+(x-cx)*(1+.12*form-.13*opening)
        if role=="mouth":
            y=my+(y-my)*(.044+.956*opening)+fw*.006*opening
        y-=fw*.027*edge*edge*form
    # Keep the outline close to the cranium. Move the features across it at different depths.
    jaw=smooth((y-ey)/(cy-ey))
    depth=.113
    if role in ("face","jaw"):
        depth=.035+.071*jaw+.030*(1-min(1,abs(u)*2))
        t=min(1,abs(u)*2.65)
        near=smooth(-u*yaw*4)
        y+=max(pitch,0)*fw*jaw*(.008+.017*near)*4*t*(1-t)
    elif role=="nose": depth=.155
    elif role=="ear": depth=.036
    elif role=="back_hair": depth=.012
    elif role in {"fringe","side_hair","pin"}:
        depth=.038+.073*smooth((v+.67)/.61)
        if role=="side_hair": depth=.035+.016*smooth((v+.4)/.48)
        if role=="fringe": depth-=.063*smooth((abs(u)-.32)/.21)
        if role=="pin": depth=.063
    # Near and far eye sockets use the same axis. Do not duplicate the roll of a parent.
    if role in EYES:
        pivot=cx+(-1 if side=="R" else 1)*ex/2
        x=pivot+(x-pivot)*(1-.105*max(0,yaw*(1 if side=="L" else -1)))
    if role in {"back_hair","side_hair","fringe"}:
        free=smooth((v+.40)/.47) if role=="fringe" else smooth((v+.08)/1.07)
        x+=p["ParamHairFront"]*fw*(.014 if role=="fringe" else .053)*free*a["sway"]
    x=cx+(x-cx)*(1-yaw*yaw*(.022 if role in {"face","back_hair","ear"} else .063))+yaw*fw*depth
    # Pitch around the ear canal. The lip and the chin share a lift at the upper corners.
    lift=.103
    if role in {"face","jaw"}: lift=.035+.068*jaw
    elif role=="nose": lift=.131
    elif role=="ear": lift=.025
    elif role in {"fringe","side_hair","back_hair","pin"}:
        lift=.036+(.053 if role=="fringe" else .007)*smooth((v+.58)/.52)
        if role=="fringe": lift-=.043*smooth((abs(u)-.32)/.21)*smooth((v+.58)/.52)
    y+=fw*(-pitch*lift+.043*yaw*pitch*u)
    pivot=ey+.10*fw
    if role in {"side_hair","back_hair"}:
        roll*=1-.56*smooth((v-.14)/1.1)
    return cx+(x-cx)*cos(roll)-(y-pivot)*sin(roll), pivot+(x-cx)*sin(roll)+(y-pivot)*cos(roll)


def articulate(q,x,y,p,scale):
    """Curl free finger lengths before rotating the whole palm around a shared wrist."""
    side=q["id"][-1]
    if q["role"]=="finger":
        kx,ky=q["knuckle"]
        curl=p["ParamCurl"+side]*smooth((y-ky)/(.06*scale))
        x+=.012*scale*curl*(1 if side=="R" else -1)
        y-=.10*curl*(y-ky)
    wx,wy=q["wrist"]
    angle=radians(7*p["ParamWrist"+side])*smooth((y-wy+.09*scale)/(.09*scale))
    return wx+(x-wx)*cos(angle)-(y-wy)*sin(angle),wy+(x-wx)*sin(angle)+(y-wy)*cos(angle)


def mesh(q,anchors):
    role=q["role"]
    cols,rows=STEPS.get(role,(5,4))
    if "grid" in q:
        cols,rows=q["grid"]
    pts,uv,tri=[],[],[]
    for j in range(rows+1):
        for i in range(cols+1):
            x,y=q["w"]*i/cols,q["h"]*j/rows
            pts.append((q["x"]+x,q["y"]+y))
            uv.extend(((q["ax"]+x)/SIZE,(q["ay"]+y)/SIZE))
            if j<rows and i<cols:
                k=j*(cols+1)+i
                tri.extend([k,k+cols+1,k+1,k+1,k+cols+1,k+cols+2])
    axes=axes_for(q)
    frames=[]
    side=q["id"][-1]
    for pose in combinations(axes):
        eye=pose.get("ParamEye"+side+"Open",1)
        frame=[opacity(role,pose,eye)]
        for x,y in pts:
            if "wrist" in q:
                x,y=articulate(q,x,y,pose,anchors["faceWidth"])
            px,py=project(role,side,x,y,pose,anchors,eye)
            frame.extend((round(px,4),round(py,4)))
        frames.append(frame)
    return dict(id=q["id"],page=q["page"],mask=q["mask"],axes=axes,uv=uv,tri=tri,frames=frames)
