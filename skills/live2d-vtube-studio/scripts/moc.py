"""Serialize independent ArtMesh grids. No input model, SDK or editor project required."""
from array import array
import math
import struct
import sys
import itertools


def combinations(axes):
    # First binding is the fast-moving dimension in the keyform array.
    for values in itertools.product(*(keys for _, keys in reversed(axes))):
        yield dict(zip((name for name, _ in axes), reversed(values)))


def encode(width, height, params, meshes):
    """Emit little-endian v3 tables with one top-level part and canvas-space meshes."""
    columns = [[] for _ in range(102)]
    def set_columns(start, *values):
        columns[start:start+len(values)] = values

    m = len(meshes)
    n = len(params)
    ppu = max(width, height)
    columns[1] = [ppu, width/2, height/2, width, height, 0]
    set_columns(2, [0,0], ["PartAvatar"], [0], [0], [1], [1], [1], [-1])
    columns[58] = [500]
    set_columns(29, *([0]*(2*m) for _ in range(4)), [layer["id"] for layer in meshes])
    set_columns(37, [1]*m, [1]*m, [0]*m, [-1]*m, [layer["page"] for layer in meshes], [4]*m)
    set_columns(49, [0]*(2*n), list(params), *([v[i] for v in params.values()] for i in [2,0,1]),
                [0]*n, [3]*n)
    # A parameter may have one dense and one sparse grid on different drawables.
    bindings = {}
    for name in params:
        columns[56].append(len(bindings))
        for mesh in meshes:
            for axis, keys in mesh["axes"]:
                key = (axis,tuple(keys))
                if axis == name and key not in bindings:
                    bindings[key] = len(bindings)
                    columns[75].append(len(columns[77]))
                    columns[76].append(len(keys))
                    columns[77].extend(keys)
        columns[57].append(len(bindings)-columns[56][-1])
    columns[73], columns[74] = [0], [0]
    groups = {():0}
    coords = columns[71] = array("f")
    for idx, layer in enumerate(meshes):
        axes = layer["axes"]
        band = tuple(bindings[(name,tuple(keys))] for name,keys in axes)
        if band not in groups:
            groups[band] = len(groups)
            columns[73].append(len(columns[72]))
            columns[74].append(len(band))
            columns[72].extend(band)
        uv, tri, frames, mask = (layer[k] for k in ("uv","tri","frames","mask"))
        count = len(uv)//2
        if not (3 <= count < 32768 and min(tri) >= 0 and max(tri) < count and len(tri)%3 == 0):
            raise ValueError(f"Bad mesh topology for {layer['id']}")
        if len(frames) != math.prod(len(keys) for _, keys in axes):
            raise ValueError(f"Missing keys in {layer['id']}")
        columns[34].append(groups[band])
        columns[35].append(len(columns[68]))
        columns[36].append(len(frames))
        for j, v in enumerate([count,len(columns[78]),len(columns[79]),len(tri),
                               len(columns[80]) if mask>=0 else 0,int(mask>=0)]):
            columns[43+j].append(v)
        if mask >= 0:
            columns[80].append(mask)
        columns[78].extend(uv)
        columns[79].extend(tri)
        for frame in frames:
            if len(frame) != 1+len(uv) or not 0 <= frame[0] <= 1:
                raise ValueError("Invalid keyform")
            columns[68].append(frame[0])
            columns[69].append(100+idx*4)
            columns[70].append(len(coords))
            coords.extend((v-(width if i%2==0 else height)/2)/ppu for i,v in enumerate(frame[1:]))
    set_columns(81, [0], [m], [m], [100+4*(m-1)], [100], [0]*m, list(range(m)), [-1]*m)
    columns[0] = [1,0,0,0,m,n,1,0,0,len(columns[68]),
                  *(len(columns[i]) for i in [71,72,73,75,77,78,79,80]),1,m]+[0]*12
    data = bytearray(1984)
    data[:5] = b"MOC3\x03"
    for i, values in enumerate(columns):
        data.extend(bytes(-len(data)%64))
        struct.pack_into("<I",data,64+i*4,len(data))
        if i in (3,11,33,50,90):
            for name in values:
                data.extend(name.encode("ascii").ljust(64,b"\0"))
        elif i == 42:
            data.extend(bytes(values))
        else:
            code = "H" if i==79 else "f" if i in (1,51,52,53,58,59,61,62,63,64,65,68,69,71,77,78) else "i"
            block = values if isinstance(values,array) else array(code,values)
            if sys.byteorder != "little":
                block.byteswap()
            data.extend(block.tobytes())
    data.extend(bytes(64-len(data)%64))
    return data
