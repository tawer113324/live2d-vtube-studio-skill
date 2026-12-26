"""8-bit PNG, edge padding, atlas packing and layered PSD. Standard library only."""
import struct
import zlib

SIZE = 2048
PAD = 8
SIG = b"\x89PNG\r\n\x1a\n"


def pack(fmt, *data):
    return struct.pack(">"+fmt, *data)


def write_png(path,w,h,pixels):
    def chunk(tag, data):
        return pack("I",len(data))+tag+data+pack("I",zlib.crc32(tag+data))
    if len(pixels)!=w*h*4:
        raise ValueError("Invalid RGBA dimensions")
    stream = b"".join(b"\0"+pixels[i:i+w*4] for i in range(0,len(pixels),4*w))
    path.write_bytes(SIG+chunk(b"IHDR",pack("IIBBBBB",w,h,8,6,0,0,0))+
                     chunk(b"IDAT",zlib.compress(stream,6))+chunk(b"IEND",b""))


def read_png(path):
    raw = path.read_bytes()
    if not raw.startswith(SIG):
        raise ValueError(f"Expected RGBA PNG: {path}")
    offset, compressed, header = 8, bytearray(), None
    while offset < len(raw):
        n, tag = struct.unpack_from(">I4s",raw,offset)
        block = raw[offset+8:offset+8+n]
        if len(block)!=n or zlib.crc32(tag+block)!=struct.unpack_from(">I",raw,offset+8+n)[0]:
            raise ValueError(f"Corrupt PNG chunk: {path}")
        if tag==b"IHDR":
            header = struct.unpack(">IIBBBBB",block)
        if tag==b"IDAT":
            compressed.extend(block)
        if tag==b"IEND":
            break
        offset += 12+n
    if not header or header[2:]!=(8,6,0,0,0):
        raise ValueError(f"Save as 8-bit RGBA PNG, non-interlaced: {path}")
    w,h=header[:2]
    if min(w,h)<1 or max(w,h)>8192 or w*h>20000000:
        raise ValueError(f"Oversized PNG: {path}")
    stride = 4*w
    decoder = zlib.decompressobj()
    stream = decoder.decompress(compressed,(stride+1)*h+1)
    if not decoder.eof or len(stream)!=(stride+1)*h:
        raise ValueError(f"Bad pixel data: {path}")
    pixels=bytearray(stride*h)
    for row in range(h):
        start=row*stride
        f=stream[start+row]
        line=stream[start+row+1:start+row+1+stride]
        if not f:
            pixels[start:start+stride]=line
            continue
        if f>4:
            raise ValueError("Unsupported PNG filter")
        for i,v in enumerate(line):
            k=start+i
            a=pixels[k-4] if i>=4 else 0
            b=pixels[k-stride] if row else 0
            if f==1: pred=a
            elif f==2: pred=b
            elif f==3: pred=(a+b)//2
            else:
                c=pixels[k-stride-4] if i>=4 and row else 0
                pa,pb,pc=abs(b-c),abs(a-c),abs(a+b-2*c)
                pred=a if pa<=pb and pa<=pc else b if pb<=pc else c
            pixels[k]=(v+pred)&255
    return w,h,pixels


def crop(w,h,pixels):
    rows=[(y,pixels[y*w*4+3:(y+1)*w*4:4]) for y in range(h)]
    bounds=[(y,len(row)-len(row.lstrip(b"\0")),len(row.rstrip(b"\0"))) for y,row in rows if row.strip(b"\0")]
    if not bounds:
        raise ValueError("Fully transparent layer")
    t,b=bounds[0][0],bounds[-1][0]+1
    l,r=min(q[1] for q in bounds),max(q[2] for q in bounds)
    trimmed=bytearray().join(pixels[(y*w+l)*4:(y*w+r)*4] for y in range(t,b))
    return l,t,r-l,b-t,trimmed


def paste(dst,width,x,y,w,h,src):
    for j in range(h):
        start=4*((y+j)*width+x)
        dst[start:start+4*w]=src[4*j*w:4*(j+1)*w]


def bleed(w,h,src):
    """Propagate nearby color only through fully transparent pixels, inside a private tile."""
    stride=w+2*PAD
    height=h+2*PAD
    tile=bytearray(4*stride*height)
    paste(tile,stride,PAD,PAD,w,h,src)
    alpha=tile[3::4]
    known=bytearray(alpha)
    # Locate boundary seeds without iterating over every interior neighbor.
    frontier=[]
    for k in range(stride*PAD+PAD,stride*(height-PAD)-PAD):
        if alpha[k] and (not alpha[k-1] or not alpha[k+1] or not alpha[k-stride] or not alpha[k+stride]):
            frontier.append(k)
    for step in range(PAD):
        new=[]
        for k in frontier:
            for j in (k-1,k+1,k-stride,k+stride):
                if not known[j]:
                    known[j]=1
                    tile[4*j:4*j+3]=tile[4*k:4*k+3]
                    new.append(j)
        frontier=new
    if tile[3::4]!=alpha:
        raise ValueError("Alpha changed during padding")
    prev=bytearray(len(alpha)*4)
    paste(prev,stride,PAD,PAD,w,h,src)
    for channel in range(3):
        if any(a and b!=c for a,b,c in zip(alpha,prev[channel::4],tile[channel::4])):
            raise ValueError("Visible channel changed during padding")
    return stride,height,tile


def atlas(layers,folder):
    pages=[]
    shelves=[]
    for q in sorted(layers,key=lambda e:-e["h"]):
        w,h=q["w"]+2*PAD,q["h"]+2*PAD
        if max(w,h)>SIZE:
            raise ValueError(q["id"]+" exceeds the atlas tile limit of "+str(SIZE-2*PAD))
        for shelf in shelves:
            page,x,y,space=shelf
            if x+w<=SIZE and h<=space:
                break
        else:
            if not pages or shelves[-1][2]+shelves[-1][3]+h>SIZE:
                pages.append(bytearray(SIZE*SIZE*4))
                y=0
            else:
                y=shelves[-1][2]+shelves[-1][3]
            page,x=len(pages)-1,0
            shelf=[page,0,y,h]
            shelves.append(shelf)
        q.update(page=page,ax=x+PAD,ay=y+PAD)
        shelf[1]+=w
        paste(pages[page],SIZE,x,y,*bleed(q["w"],q["h"],q["pixels"]))
    paths=[]
    for idx,rgba in enumerate(pages):
        path=folder/f"atlas_{idx}.png"
        write_png(path,SIZE,SIZE,rgba)
        if read_png(path)[2]!=rgba:
            raise ValueError("Atlas round trip failed")
        paths.append(path)
    return paths


def composite(layers,w,h):
    """Flatten the visible source art with masks for the PSD composite and icon."""
    canvas=bytearray(w*h*4)
    for q in layers:
        if not q["visible"]:
            continue
        src=q["pixels"]
        mask=layers[q["mask"]] if q["mask"]>=0 else None
        for y in range(q["h"]):
            line=(q["y"]+y)*w+q["x"]
            for x in range(q["w"]):
                k=4*(y*q["w"]+x)
                a=src[k+3]
                if not a:
                    continue
                if mask:
                    u,v=q["x"]+x-mask["x"], q["y"]+y-mask["y"]
                    if not (0<=u<mask["w"] and 0<=v<mask["h"]):
                        continue
                    a=a*mask["pixels"][4*(v*mask["w"]+u)+3]//255
                j=4*(line+x)
                if a==255 or not canvas[j+3]:
                    canvas[j:j+3]=src[k:k+3]
                    canvas[j+3]=a
                elif a:
                    b=canvas[j+3]*(255-a)//255
                    for c in range(3):
                        canvas[j+c]=(src[k+c]*a+canvas[j+c]*b)//(a+b)
                    canvas[j+3]=a+b
    return canvas


def write_psd(path,w,h,layers,flat):
    """Write 8-bit uncompressed channels with stable lyid tags for editable source layers."""
    records,planes=bytearray(),bytearray()
    for i,q in enumerate(layers):
        x,y,a,b=q["x"],q["y"],q["w"],q["h"]
        records.extend(pack("iiiiH",y,x,y+b,x+a,4))
        for ch in (-1,0,1,2):
            records.extend(pack("hI",ch,2+a*b))
            planes.extend(b"\0\0"+q["pixels"][ch%4::4])
        records.extend(b"8BIMnorm"+bytes((255,0,0 if q["visible"] else 2,0)))
        name=q["id"].encode("ascii")
        extra=bytes(8)+bytes([len(name)])+name+bytes(-(len(name)+1)%4)
        extra+=b"8BIMlyid"+pack("II",4,i+101)
        records.extend(pack("I",len(extra))+extra)
    inner=pack("h",-len(layers))+records+planes
    inner+=bytes(len(inner)%2)
    outer=pack("I",len(inner))+inner+bytes(4)
    with path.open("wb") as file:
        file.write(b"8BPS"+pack("H6xHIIHH",1,4,h,w,8,3)+bytes(8))
        file.write(pack("I",len(outer))+outer+b"\0\0")
        for ch in range(4):
            file.write(flat[ch::4])
