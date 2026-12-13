# World Engine v4 models: high-detail buildings (every level), national wonders, military units and resource icons.
# Output: Documents/WorldEngine3D/v4/<type>_<level>.png, unit_<name>.png (3/4), unit_<name>_top.png (top-down), res_<name>.png
import bpy, bmesh, os, math, random
from mathutils import Vector

OUT = os.path.join(os.path.expanduser("~"), "Documents", "WorldEngine3D", "v4")
os.makedirs(OUT, exist_ok=True)
PI = math.pi
ONLY = None   # set to a list of names to render a subset

# ======================================================================= scene
def clear():
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for block in (bpy.data.meshes, bpy.data.lights, bpy.data.cameras, bpy.data.curves):
        for b in list(block):
            if b.users == 0:
                block.remove(b)

def link(o):
    bpy.context.scene.collection.objects.link(o)
    return o

# ======================================================================= materials
MATS = {}
def _bsdf(m):
    m.use_nodes = True
    return m.node_tree.nodes.get("Principled BSDF"), m.node_tree

def _set(b, key, val):
    if key in b.inputs:
        b.inputs[key].default_value = val

def mat(name, rgb, metal=0.0, rough=0.6, emit=None, estr=4.0, alpha=1.0, coat=0.0):
    if name in MATS: return MATS[name]
    m = bpy.data.materials.new(name); b, nt = _bsdf(m)
    _set(b, "Base Color", (*rgb, 1)); _set(b, "Metallic", metal); _set(b, "Roughness", rough)
    if coat: _set(b, "Coat Weight", coat)
    if emit:
        _set(b, "Emission Color", (*emit, 1)); _set(b, "Emission", (*emit, 1)); _set(b, "Emission Strength", estr)
    if alpha < 1:
        _set(b, "Alpha", alpha)
        try: m.blend_method = "BLEND"
        except Exception: pass
    m.diffuse_color = (*rgb, 1); MATS[name] = m
    return m

def noisy(name, rgb, var=0.12, scale=8.0, metal=0.0, rough=0.7, bump=0.15):
    """surface with colour variation and a little bump: concrete, grass, dirt, stone"""
    if name in MATS: return MATS[name]
    m = bpy.data.materials.new(name); b, nt = _bsdf(m); N = nt.nodes; L = nt.links
    tc = N.new("ShaderNodeTexCoord"); nz = N.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = scale
    try: nz.inputs["Detail"].default_value = 6
    except Exception: pass
    L.new(tc.outputs["Object"], nz.inputs["Vector"])
    ramp = N.new("ShaderNodeValToRGB"); ramp.color_ramp.elements[0].position = 0.3; ramp.color_ramp.elements[1].position = 0.7
    ramp.color_ramp.elements[0].color = (*[max(0, c * (1 - var)) for c in rgb], 1); ramp.color_ramp.elements[1].color = (*[min(1, c * (1 + var)) for c in rgb], 1)
    L.new(nz.outputs["Fac"], ramp.inputs["Fac"]); L.new(ramp.outputs["Color"], b.inputs["Base Color"])
    _set(b, "Metallic", metal); _set(b, "Roughness", rough)
    if bump:
        bp = N.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = bump; L.new(nz.outputs["Fac"], bp.inputs["Height"]); L.new(bp.outputs["Normal"], b.inputs["Normal"])
    m.diffuse_color = (*rgb, 1); MATS[name] = m
    return m

def mixc(N):
    """colour mix node that works on old and new Blender: returns (node, fac, a, b, out)"""
    try:
        n = N.new("ShaderNodeMix"); n.data_type = "RGBA"
        return n, n.inputs[0], n.inputs[6], n.inputs[7], n.outputs[2]
    except Exception:
        n = N.new("ShaderNodeMixRGB"); return n, n.inputs["Fac"], n.inputs["Color1"], n.inputs["Color2"], n.outputs[0]

def facade(name, wall, glass=(0.1, 0.18, 0.28), lit=(1.0, 0.82, 0.5), floor=0.11, win=0.09, frame=0.3, roofc=None, litbias=-0.55, metal=0.35):
    """walls with a grid of windows on the sides (some lit), plain roof on top"""
    if name in MATS: return MATS[name]
    m = bpy.data.materials.new(name); b, nt = _bsdf(m); N = nt.nodes; L = nt.links
    tc = N.new("ShaderNodeTexCoord"); sep = N.new("ShaderNodeSeparateXYZ"); L.new(tc.outputs["Object"], sep.inputs[0])
    add = N.new("ShaderNodeMath"); add.operation = "ADD"; L.new(sep.outputs[0], add.inputs[0]); L.new(sep.outputs[1], add.inputs[1])
    comb = N.new("ShaderNodeCombineXYZ"); L.new(add.outputs[0], comb.inputs[0]); L.new(sep.outputs[2], comb.inputs[1])
    br = N.new("ShaderNodeTexBrick"); L.new(comb.outputs[0], br.inputs["Vector"])
    br.inputs["Scale"].default_value = 1.0; br.inputs["Mortar Size"].default_value = frame * min(win, floor)
    br.inputs["Brick Width"].default_value = win; br.inputs["Row Height"].default_value = floor
    try: br.inputs["Bias"].default_value = litbias
    except Exception: pass
    br.offset = 0.0; br.squash = 1.0
    br.inputs["Color1"].default_value = (*glass, 1); br.inputs["Color2"].default_value = (*lit, 1); br.inputs["Mortar"].default_value = (*wall, 1)
    # roofs and floors stay plain
    geo = N.new("ShaderNodeNewGeometry"); sn = N.new("ShaderNodeSeparateXYZ"); L.new(geo.outputs["Normal"], sn.inputs[0])
    ab = N.new("ShaderNodeMath"); ab.operation = "ABSOLUTE"; L.new(sn.outputs[2], ab.inputs[0])
    gt = N.new("ShaderNodeMath"); gt.operation = "GREATER_THAN"; gt.inputs[1].default_value = 0.5; L.new(ab.outputs[0], gt.inputs[0])
    mix, mf, ma, mb, mo = mixc(N); L.new(gt.outputs[0], mf); L.new(br.outputs["Color"], ma)
    mb.default_value = (*(roofc or [c * 0.8 for c in wall]), 1)
    L.new(mo, b.inputs["Base Color"])
    # windows: glossy and slightly glowing when lit; walls matte
    inv = N.new("ShaderNodeMath"); inv.operation = "SUBTRACT"; inv.inputs[0].default_value = 1.0; L.new(br.outputs["Fac"], inv.inputs[1])
    w1 = N.new("ShaderNodeMath"); w1.operation = "MULTIPLY"; L.new(inv.outputs[0], w1.inputs[0])
    inv2 = N.new("ShaderNodeMath"); inv2.operation = "SUBTRACT"; inv2.inputs[0].default_value = 1.0; L.new(gt.outputs[0], inv2.inputs[1]); L.new(inv2.outputs[0], w1.inputs[1])
    rmap = N.new("ShaderNodeMapRange"); rmap.inputs["To Min"].default_value = 0.75; rmap.inputs["To Max"].default_value = 0.12; L.new(w1.outputs[0], rmap.inputs["Value"]); L.new(rmap.outputs[0], b.inputs["Roughness"])
    mmap = N.new("ShaderNodeMapRange"); mmap.inputs["To Min"].default_value = 0.0; mmap.inputs["To Max"].default_value = metal; L.new(w1.outputs[0], mmap.inputs["Value"]); L.new(mmap.outputs[0], b.inputs["Metallic"])
    em, ef, ea, eb, eo = mixc(N); ea.default_value = (0, 0, 0, 1); L.new(br.outputs["Color"], eb); L.new(w1.outputs[0], ef)
    for key in ("Emission Color", "Emission"):
        if key in b.inputs: L.new(eo, b.inputs[key]); break
    _set(b, "Emission Strength", 0.35)
    m.diffuse_color = (*wall, 1); MATS[name] = m
    return m

def stripes(name, c1, c2, scale=12.0, rough=0.8):
    """crop rows for fields"""
    if name in MATS: return MATS[name]
    m = bpy.data.materials.new(name); b, nt = _bsdf(m); N = nt.nodes; L = nt.links
    tc = N.new("ShaderNodeTexCoord"); wv = N.new("ShaderNodeTexWave"); wv.inputs["Scale"].default_value = scale
    try: wv.inputs["Distortion"].default_value = 0.5
    except Exception: pass
    L.new(tc.outputs["Object"], wv.inputs["Vector"])
    ramp = N.new("ShaderNodeValToRGB"); ramp.color_ramp.elements[0].color = (*c1, 1); ramp.color_ramp.elements[1].color = (*c2, 1)
    L.new(wv.outputs["Fac"], ramp.inputs["Fac"]); L.new(ramp.outputs["Color"], b.inputs["Base Color"]); _set(b, "Roughness", rough)
    bp = N.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = 0.4; L.new(wv.outputs["Fac"], bp.inputs["Height"]); L.new(bp.outputs["Normal"], b.inputs["Normal"])
    m.diffuse_color = (*c1, 1); MATS[name] = m
    return m

def tiles(name, c1, c2, scale=18.0):
    """roof tiles / paving"""
    if name in MATS: return MATS[name]
    m = bpy.data.materials.new(name); b, nt = _bsdf(m); N = nt.nodes; L = nt.links
    tc = N.new("ShaderNodeTexCoord"); br = N.new("ShaderNodeTexBrick"); br.inputs["Scale"].default_value = scale
    br.inputs["Color1"].default_value = (*c1, 1); br.inputs["Color2"].default_value = (*c2, 1); br.inputs["Mortar"].default_value = (*[c * 0.6 for c in c1], 1); br.inputs["Mortar Size"].default_value = 0.01
    L.new(tc.outputs["Object"], br.inputs["Vector"]); L.new(br.outputs["Color"], b.inputs["Base Color"]); _set(b, "Roughness", 0.7)
    bp = N.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = 0.25; L.new(br.outputs["Fac"], bp.inputs["Height"]); L.new(bp.outputs["Normal"], b.inputs["Normal"])
    m.diffuse_color = (*c1, 1); MATS[name] = m
    return m

C = {}
def build_mats():
    C.update({
      "concrete": noisy("concrete", (0.66, 0.66, 0.63), 0.08, 14), "pave": tiles("pave", (0.62, 0.6, 0.56), (0.55, 0.53, 0.5), 22), "asphalt": noisy("asphalt", (0.16, 0.16, 0.18), 0.15, 30),
      "grass": noisy("grass", (0.3, 0.52, 0.22), 0.22, 6, bump=0.3), "grass2": noisy("grass2", (0.42, 0.55, 0.24), 0.2, 6, bump=0.3), "soil": noisy("soil", (0.36, 0.25, 0.16), 0.2, 9),
      "dirt": noisy("dirt", (0.58, 0.47, 0.32), 0.15, 10), "sand": noisy("sand", (0.82, 0.72, 0.5), 0.1, 10), "rock": noisy("rock", (0.48, 0.45, 0.42), 0.25, 5, bump=0.8), "snow": noisy("snow", (0.93, 0.95, 0.98), 0.04, 5),
      "stone": noisy("stone", (0.74, 0.69, 0.6), 0.1, 18), "limestone": noisy("limestone", (0.88, 0.85, 0.77), 0.06, 16), "brickw": tiles("brickw", (0.62, 0.28, 0.2), (0.55, 0.24, 0.17), 40),
      "white": mat("white", (0.92, 0.92, 0.9), rough=0.5), "cream": mat("cream", (0.93, 0.88, 0.76), rough=0.6), "dark": mat("dark", (0.1, 0.11, 0.12), rough=0.5), "black": mat("black", (0.04, 0.04, 0.05), rough=0.4),
      "red": mat("red", (0.75, 0.08, 0.08), rough=0.45), "redroof": tiles("redroof", (0.66, 0.22, 0.14), (0.58, 0.18, 0.12), 26), "slateroof": tiles("slateroof", (0.25, 0.28, 0.33), (0.22, 0.24, 0.29), 26),
      "greenroof": mat("greenroof", (0.25, 0.55, 0.45), metal=0.6, rough=0.4), "wood": noisy("wood", (0.48, 0.32, 0.18), 0.2, 4), "darkwood": noisy("darkwood", (0.3, 0.19, 0.1), 0.2, 4),
      "steel": mat("steel", (0.62, 0.65, 0.7), metal=0.9, rough=0.3), "darksteel": mat("darksteel", (0.3, 0.32, 0.35), metal=0.85, rough=0.35), "rust": noisy("rust", (0.55, 0.3, 0.15), 0.25, 8, metal=0.4),
      "gold": mat("gold", (1.0, 0.75, 0.25), metal=1.0, rough=0.22), "copper": mat("copper", (0.35, 0.62, 0.52), metal=0.7, rough=0.35),
      "glass": mat("glass", (0.3, 0.55, 0.75), metal=0.9, rough=0.06), "glassDark": mat("glassDark", (0.08, 0.16, 0.26), metal=0.95, rough=0.05),
      "water": mat("water", (0.06, 0.32, 0.48), metal=0.3, rough=0.05, coat=1.0), "foliage": noisy("foliage", (0.17, 0.4, 0.14), 0.3, 12, bump=0.6), "foliage2": noisy("foliage2", (0.28, 0.48, 0.15), 0.3, 12, bump=0.6),
      "trunk": mat("trunk", (0.3, 0.2, 0.12), rough=0.9), "smoke": mat("smoke", (0.62, 0.62, 0.64), rough=1.0), "steam": mat("steam", (0.9, 0.92, 0.95), rough=1.0),
      "olive": noisy("olive", (0.3, 0.34, 0.2), 0.1, 6, rough=0.6), "camo": noisy("camo", (0.36, 0.4, 0.25), 0.35, 4, rough=0.6), "navy": mat("navy", (0.42, 0.46, 0.52), metal=0.4, rough=0.45),
      "deck": noisy("deckm", (0.28, 0.3, 0.32), 0.08, 20), "jet": mat("jet", (0.5, 0.54, 0.58), metal=0.5, rough=0.35), "stealth": mat("stealth", (0.12, 0.13, 0.15), metal=0.3, rough=0.45),
      "canopy": mat("canopy", (0.08, 0.1, 0.14), metal=0.8, rough=0.05, coat=1.0), "rubber": mat("rubber", (0.06, 0.06, 0.06), rough=0.8),
      "glow": mat("glow", (0.4, 0.8, 1.0), emit=(0.4, 0.8, 1.0), estr=6), "warm": mat("warm", (1, 0.75, 0.4), emit=(1, 0.75, 0.4), estr=5), "fire": mat("fire", (1, 0.45, 0.1), emit=(1, 0.45, 0.08), estr=12),
      "molten": mat("molten", (1, 0.5, 0.1), emit=(1, 0.4, 0.05), estr=8), "redlight": mat("redlight", (1, 0.1, 0.1), emit=(1, 0.1, 0.1), estr=8), "screen": mat("screen", (0.2, 0.5, 1), emit=(0.25, 0.55, 1.0), estr=5),
      "solar": tiles("solar", (0.08, 0.12, 0.3), (0.1, 0.15, 0.35), 30), "wheat": stripes("wheat", (0.85, 0.7, 0.3), (0.72, 0.55, 0.22), 14), "crops": stripes("crops", (0.32, 0.55, 0.18), (0.24, 0.42, 0.14), 16),
      "corn": stripes("corn", (0.45, 0.6, 0.2), (0.36, 0.48, 0.14), 20), "paddy": noisy("paddy", (0.3, 0.6, 0.35), 0.2, 6), "agave": stripes("agave", (0.32, 0.48, 0.34), (0.42, 0.36, 0.24), 22),
      "orange": mat("orange", (0.95, 0.45, 0.1), rough=0.5), "yellow": mat("yellow", (0.95, 0.78, 0.15), rough=0.45), "blue": mat("blue", (0.12, 0.32, 0.75), rough=0.45), "green": mat("green", (0.15, 0.55, 0.25), rough=0.5),
      "purple": mat("purple", (0.5, 0.2, 0.7), rough=0.4), "teal": mat("teal", (0.1, 0.55, 0.55), rough=0.4), "tarp": noisy("tarp", (0.4, 0.42, 0.3), 0.1, 10), "canvas": noisy("canvas", (0.85, 0.82, 0.72), 0.06, 10),
      "bark": mat("bark", (0.5, 0.42, 0.3), rough=0.9), "elephant": noisy("elephant", (0.45, 0.43, 0.42), 0.08, 10), "giraffe": noisy("giraffe", (0.85, 0.62, 0.3), 0.35, 14),
      "coal": mat("coal", (0.05, 0.05, 0.06), metal=0.3, rough=0.25), "ore": noisy("ore", (0.55, 0.35, 0.25), 0.25, 10, metal=0.3), "crystal": mat("crystal", (0.62, 0.25, 0.9), metal=0.2, rough=0.05, emit=(0.4, 0.15, 0.7), estr=0.8),
      "uranium": mat("uranium", (0.5, 1.0, 0.2), emit=(0.4, 1.0, 0.15), estr=3), "hazard": mat("hazard", (0.95, 0.78, 0.1), rough=0.5),
    })
    for k, c in (("fac_office", ((0.78, 0.78, 0.76), (0.12, 0.2, 0.3))), ("fac_brick", ((0.6, 0.28, 0.2), (0.14, 0.16, 0.2))), ("fac_stone", ((0.82, 0.78, 0.68), (0.12, 0.16, 0.22))),
                 ("fac_white", ((0.93, 0.93, 0.92), (0.15, 0.28, 0.42))), ("fac_cream", ((0.9, 0.84, 0.7), (0.15, 0.2, 0.28)))):
        C[k] = facade(k, c[0], c[1])
    C["fac_glass"] = facade("fac_glass", (0.55, 0.6, 0.65), (0.15, 0.32, 0.5), floor=0.07, win=0.12, frame=0.15, litbias=-0.7, metal=0.9)
    C["fac_glass2"] = facade("fac_glass2", (0.35, 0.38, 0.42), (0.07, 0.14, 0.24), floor=0.06, win=0.06, frame=0.15, litbias=-0.6, metal=0.95)
    C["fac_teal"] = facade("fac_teal", (0.5, 0.62, 0.62), (0.1, 0.35, 0.42), floor=0.07, win=0.1, frame=0.15, litbias=-0.7, metal=0.9)
    C["fac_gold"] = facade("fac_gold", (0.7, 0.55, 0.3), (0.45, 0.35, 0.15), floor=0.07, win=0.07, frame=0.15, litbias=-0.8, metal=1.0)

# ======================================================================= geometry
def put(o, m):
    if m is not None:
        o.data.materials.clear(); o.data.materials.append(m)
    return o

def smooth(o):
    for p in o.data.polygons: p.use_smooth = True
    return o

def bevel(o, w=0.012, seg=2):
    md = o.modifiers.new("bv", "BEVEL"); md.width = w; md.segments = seg; md.limit_method = "ANGLE"
    try: md.harden_normals = True
    except Exception: pass
    return o

def mesh_obj(verts, faces, m, name="m"):
    me = bpy.data.meshes.new(name); me.from_pydata(verts, [], faces); me.update()
    return put(link(bpy.data.objects.new(name, me)), m)

def box(x, y, z, sx, sy, sz, m, rot=0.0, bv=0.012):
    """box with real dimensions (so textures and bevels stay in scale), bottom at z"""
    hx, hy = sx / 2, sy / 2
    v = [(-hx, -hy, 0), (hx, -hy, 0), (hx, hy, 0), (-hx, hy, 0), (-hx, -hy, sz), (hx, -hy, sz), (hx, hy, sz), (-hx, hy, sz)]
    f = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    o = mesh_obj(v, f, m, "box"); o.location = (x, y, z); o.rotation_euler[2] = rot
    if bv and min(sx, sy, sz) > bv * 3: bevel(o, bv)
    return o

def cyl(x, y, z, r, h, m, v=32, bv=0.0, r2=None):
    if r2 is None:
        bpy.ops.mesh.primitive_cylinder_add(vertices=v, radius=r, depth=h, location=(x, y, z + h / 2))
    else:
        bpy.ops.mesh.primitive_cone_add(vertices=v, radius1=r, radius2=r2, depth=h, location=(x, y, z + h / 2))
    o = put(bpy.context.object, m)
    if v >= 16: smooth(o)
    if bv: bevel(o, bv)
    return o

def cone(x, y, z, r, h, m, v=32, r2=0.0):
    return cyl(x, y, z, r, h, m, v=v, r2=r2)

def hcyl(x, y, z, r, length, m, ang=0.0, v=24, tilt=0.0):
    bpy.ops.mesh.primitive_cylinder_add(vertices=v, radius=r, depth=length, location=(x, y, z), rotation=(0, PI / 2 - tilt, ang))
    o = put(bpy.context.object, m)
    if v >= 12: smooth(o)
    return o

def ball(x, y, z, r, m, sx=1.0, sy=1.0, sz=1.0, seg=24, rot=0.0):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r, location=(x, y, z), segments=seg, ring_count=max(8, seg // 2))
    o = put(smooth(bpy.context.object), m); o.scale = (sx, sy, sz); o.rotation_euler[2] = rot
    return o

def blob(x, y, z, r, m, sub=2, seed=0, sx=1.0, sy=1.0, sz=1.0):
    """lumpy ico sphere: trees, rocks, smoke"""
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=sub, radius=r, location=(x, y, z))
    o = bpy.context.object; rnd = random.Random(seed)
    for vtx in o.data.vertices: vtx.co *= 1 + (rnd.random() - 0.5) * 0.35
    o.scale = (sx, sy, sz)
    return put(smooth(o), m)

def lathe(x, y, z, prof, m, v=40, sm=True):
    """surface of revolution from [(radius, height), ...] bottom to top"""
    verts, faces = [], []
    n = len(prof)
    for i in range(v):
        a = 2 * PI * i / v; ca, sa = math.cos(a), math.sin(a)
        for (r, h) in prof: verts.append((r * ca, r * sa, h))
    for i in range(v):
        j = (i + 1) % v
        for k in range(n - 1):
            faces.append((i * n + k, j * n + k, j * n + k + 1, i * n + k + 1))
    if prof[0][0] > 0:
        c = len(verts); verts.append((0, 0, prof[0][1])); [faces.append((c, ((i + 1) % v) * n, i * n)) for i in range(v)]
    if prof[-1][0] > 0:
        c = len(verts); verts.append((0, 0, prof[-1][1])); [faces.append((c, i * n + n - 1, ((i + 1) % v) * n + n - 1)) for i in range(v)]
    o = mesh_obj(verts, faces, m, "lathe"); o.location = (x, y, z)
    return smooth(o) if sm else o

def poly(pts, x, y, z, h, m, ang=0.0, s=1.0, bv=0.0):
    """extruded 2D outline"""
    ca, sa = math.cos(ang), math.sin(ang); n = len(pts)
    P2 = [((px * ca - py * sa) * s, (px * sa + py * ca) * s) for (px, py) in pts]
    verts = [(a, b, 0) for (a, b) in P2] + [(a, b, h) for (a, b) in P2]
    faces = [tuple(range(n))[::-1], tuple(range(n, 2 * n))] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    o = mesh_obj(verts, faces, m, "poly"); o.location = (x, y, z)
    if bv: bevel(o, bv)
    return o

def gable(x, y, z, length, width, h, m, rot=0.0, over=0.04):
    """pitched roof along local X"""
    L, W = length / 2 + over, width / 2 + over
    v = [(-L, -W, 0), (L, -W, 0), (L, W, 0), (-L, W, 0), (-L, 0, h), (L, 0, h)]
    f = [(0, 1, 5, 4), (2, 3, 4, 5), (0, 4, 3), (1, 2, 5), (0, 3, 2, 1)]
    o = mesh_obj(v, f, m, "roof"); o.location = (x, y, z); o.rotation_euler[2] = rot
    return o

def hip(x, y, z, length, width, h, m, rot=0.0, over=0.04):
    L, W = length / 2 + over, width / 2 + over; r = min(L, W) * 0.9
    v = [(-L, -W, 0), (L, -W, 0), (L, W, 0), (-L, W, 0), (-L + r, 0, h), (L - r, 0, h)] if L >= W else [(-L, -W, 0), (L, -W, 0), (L, W, 0), (-L, W, 0), (0, -W + r, h), (0, W - r, h)]
    f = [(0, 1, 5, 4), (2, 3, 4, 5), (0, 4, 3), (1, 2, 5), (0, 3, 2, 1)] if L >= W else [(0, 1, 4), (1, 2, 5, 4), (2, 3, 5), (3, 0, 4, 5), (0, 3, 2, 1)]
    o = mesh_obj(v, f, m, "hip"); o.location = (x, y, z); o.rotation_euler[2] = rot
    return o

def pyramid(x, y, z, sx, sy, h, m, rot=0.0):
    v = [(-sx / 2, -sy / 2, 0), (sx / 2, -sy / 2, 0), (sx / 2, sy / 2, 0), (-sx / 2, sy / 2, 0), (0, 0, h)]
    f = [(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4), (0, 3, 2, 1)]
    o = mesh_obj(v, f, m, "pyr"); o.location = (x, y, z); o.rotation_euler[2] = rot
    return o

def torus(x, y, z, R, r, m, sz=1.0):
    bpy.ops.mesh.primitive_torus_add(major_radius=R, minor_radius=r, location=(x, y, z), major_segments=64, minor_segments=12)
    o = put(smooth(bpy.context.object), m); o.scale.z = sz
    return o

def beam(a, b, r, m, v=6):
    """thin rod from point a to point b (lattice towers, cranes, fences)"""
    a, b = Vector(a), Vector(b); d = b - a
    bpy.ops.mesh.primitive_cylinder_add(vertices=v, radius=r, depth=d.length, location=(a + b) / 2)
    o = bpy.context.object; o.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
    return put(o, m)

def rot2(px, py, ang):
    ca, sa = math.cos(ang), math.sin(ang)
    return px * ca - py * sa, px * sa + py * ca

# ======================================================================= props
def plot(top="grass", water=None, size=2.3):
    """the tile every building stands on: soil block with a surface, rounded corners"""
    s = size / 2
    o = box(0, 0, -0.22, size, size, 0.16, C["soil"], bv=0.0); bevel(o, 0.08, 4)
    o = box(0, 0, -0.07, size, size, 0.07, C[top], bv=0.0); bevel(o, 0.06, 4)
    if water:   # a slice of sea along one edge
        x0, x1, y0, y1 = water
        box((x0 + x1) / 2, (y0 + y1) / 2, -0.12, x1 - x0, y1 - y0, 0.1, C["water"], bv=0.0)

def tree(x, y, s=1.0, kind=0, seed=0):
    rnd = random.Random(seed * 7 + int(x * 100) + int(y * 37))
    if kind == 1:   # conifer
        cyl(x, y, 0, 0.025 * s, 0.12 * s, C["trunk"], v=8)
        for k in range(3): cone(x, y, (0.08 + k * 0.1) * s, (0.13 - k * 0.03) * s, 0.18 * s, C["foliage"], v=10)
        return
    if kind == 2:   # palm
        cyl(x, y, 0, 0.018 * s, 0.4 * s, C["trunk"], v=8)
        for k in range(6):
            a = k * PI / 3 + rnd.random() * 0.3
            ball(x + math.cos(a) * 0.09 * s, y + math.sin(a) * 0.09 * s, 0.39 * s, 0.1 * s, C["foliage2"], 1.3, 0.35, 0.18, seg=10, rot=a)
        return
    if kind == 3:   # acacia
        cyl(x, y, 0, 0.02 * s, 0.25 * s, C["trunk"], v=8)
        blob(x, y, 0.28 * s, 0.16 * s, C["foliage2"], 1, seed, 1.6, 1.6, 0.35)
        return
    cyl(x, y, 0, 0.025 * s, 0.12 * s, C["trunk"], v=8)
    blob(x, y, 0.2 * s, 0.12 * s, C["foliage" if rnd.random() < 0.6 else "foliage2"], 2, seed + int(x * 50))
    blob(x + 0.04 * s, y + 0.03 * s, 0.27 * s, 0.08 * s, C["foliage2"], 1, seed + 3)

def trees(pts, s=1.0, kind=0):
    for i, (x, y) in enumerate(pts): tree(x, y, s, kind, i)

def car(x, y, ang=0.0, col=None, s=1.0):
    col = col or random.choice([C["red"], C["blue"], C["white"], C["yellow"], C["dark"], C["steel"]])
    box(x, y, 0.012 * s, 0.16 * s, 0.075 * s, 0.035 * s, col, rot=ang, bv=0.008)
    cx, cy = rot2(-0.01 * s, 0, ang); box(x + cx, y + cy, 0.045 * s, 0.085 * s, 0.065 * s, 0.03 * s, C["glassDark"], rot=ang, bv=0.008)

def road(x, y, length, width, ang=0.0, dashes=True):
    box(x, y, -0.005, length, width, 0.01, C["asphalt"], rot=ang, bv=0)
    if dashes:
        n = int(length / 0.12)
        for i in range(n):
            dx, dy = rot2(-length / 2 + 0.06 + i * 0.12, 0, ang); box(x + dx, y + dy, 0.004, 0.05, 0.008, 0.003, C["white"], rot=ang, bv=0)

def lamp(x, y, h=0.22):
    cyl(x, y, 0, 0.006, h, C["darksteel"], v=6); ball(x, y, h, 0.014, C["warm"], seg=8)

def fence(pts, m=None, h=0.07):
    m = m or C["wood"]
    for i in range(len(pts) - 1):
        a, b = pts[i], pts[i + 1]
        beam((a[0], a[1], h), (b[0], b[1], h), 0.004, m, 4); beam((a[0], a[1], h * 0.5), (b[0], b[1], h * 0.5), 0.004, m, 4)
        n = max(1, int(math.hypot(b[0] - a[0], b[1] - a[1]) / 0.12))
        for k in range(n + 1):
            t = k / n; cyl(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, 0, 0.006, h + 0.01, m, v=6)

def flag(x, y, z, m, h=0.55, m2=None):
    cyl(x, y, z, 0.008, h, C["steel"], v=8); ball(x, y, z + h, 0.012, C["gold"], seg=8)
    box(x + 0.09, y, z + h - 0.13, 0.18, 0.006, 0.11, m, bv=0)
    if m2: box(x + 0.09, y, z + h - 0.13 + 0.037, 0.18, 0.007, 0.037, m2, bv=0)

def smoke(x, y, z, s=1.0, n=4, m=None, seed=0):
    m = m or C["smoke"]
    for k in range(n):
        blob(x + k * 0.04 * s, y - k * 0.025 * s, z + k * 0.07 * s, (0.035 + k * 0.014) * s, m, 3, seed + k)

def stack(x, y, h, r=0.06, m=None, smk=True):
    m = m or C["brickw"]
    cyl(x, y, 0, r, h, m, v=20, r2=r * 0.8); cyl(x, y, h - 0.04, r * 0.88, 0.04, C["dark"], v=20)
    for k in range(2): cyl(x, y, h * (0.35 + k * 0.3), r * 0.97, 0.02, C["white"], v=20)
    if smk: smoke(x, y, h + 0.05, 1.0, 4, seed=int(x * 100))

def crate_stack(x, y, n=3, m=None):
    m = m or C["wood"]
    for k in range(n): box(x + (k % 2) * 0.07, y + (k // 2) * 0.07, (k // 4) * 0.06, 0.06, 0.06, 0.06, m, bv=0.004)

def containers(x, y, rows, cols, layers, ang=0.0):
    cs = [C["red"], C["blue"], C["orange"], C["green"], C["teal"], C["yellow"], C["white"]]
    rnd = random.Random(int(x * 13 + y * 7))
    for i in range(rows):
        for j in range(cols):
            for k in range(rnd.randint(1, layers)):
                dx, dy = rot2(i * 0.2, j * 0.07, ang); box(x + dx, y + dy, k * 0.06, 0.19, 0.065, 0.06, rnd.choice(cs), rot=ang, bv=0.005)

def column_row(x0, y0, x1, y1, n, h, r, m=None, z=0.0):
    m = m or C["limestone"]
    for k in range(n):
        t = k / max(1, n - 1); x, y = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t
        cyl(x, y, z, r * 1.25, 0.02, m, v=12); cyl(x, y, z + 0.02, r, h - 0.04, m, v=16); cyl(x, y, z + h - 0.02, r * 1.3, 0.02, m, v=12)

def steps(x, y, z, w, d, n, h, m=None, rot=0.0):
    m = m or C["limestone"]
    for k in range(n):
        dx, dy = rot2(0, -d / 2 + (k + 0.5) * d / n / 2, rot)
        box(x + dx, y + dy, z + k * h / n, w, d - k * d / n, h / n, m, rot=rot, bv=0)

def dome(x, y, z, r, m, hfac=1.0, drum=0.0, dm=None, lantern=True):
    if drum:
        cyl(x, y, z, r * 1.02, drum, dm or C["limestone"], v=40)
        for k in range(16):
            a = k * PI / 8; cyl(x + math.cos(a) * r * 1.03, y + math.sin(a) * r * 1.03, z, r * 0.05, drum, dm or C["limestone"], v=8)
    prof = [(r * math.cos(t * PI / 2 / 12), r * hfac * math.sin(t * PI / 2 / 12)) for t in range(13)]
    lathe(x, y, z + drum, prof, m, 48)
    if lantern:
        cyl(x, y, z + drum + r * hfac - 0.01, r * 0.15, r * 0.2, dm or C["limestone"], v=16); cone(x, y, z + drum + r * hfac + r * 0.19, r * 0.17, r * 0.25, m, v=16)

def window_band(x, y, z, sx, sy, n, m=None):
    m = m or C["glassDark"]
    for k in range(n): box(x, y, z + k * 0.09, sx, sy, 0.035, m, bv=0)

def tower(x, y, w, d, h, m, roofm=None, crown=None, rot=0.0):
    box(x, y, 0, w, d, h, m, rot=rot)
    box(x, y, h, w * 1.02, d * 1.02, 0.02, roofm or C["concrete"], rot=rot, bv=0.004)
    box(x, y, h + 0.02, w * 0.5, d * 0.45, 0.05, C["darksteel"], rot=rot, bv=0.004)   # rooftop plant
    if crown == "antenna": cyl(x, y, h + 0.07, 0.008, 0.3, C["steel"], v=6); ball(x, y, h + 0.37, 0.012, C["redlight"], seg=8)
    elif crown == "spire": cone(x, y, h + 0.07, w * 0.18, h * 0.3, C["steel"], v=12)
    elif crown == "pyramid": pyramid(x, y, h + 0.02, w, d, w * 0.6, m, rot=rot)

def setback(x, y, w, d, hs, m, rot=0.0, crown=None):
    """tower of stacked, shrinking blocks"""
    z = 0.0
    for i, h in enumerate(hs):
        f = 1 - i * 0.16
        box(x, y, z, w * f, d * f, h, m, rot=rot); z += h
        box(x, y, z, w * f * 1.02, d * f * 1.02, 0.015, C["concrete"], rot=rot, bv=0)
    if crown == "spire": cone(x, y, z, w * 0.12, 0.45, C["steel"], v=12)
    elif crown == "antenna": cyl(x, y, z, 0.008, 0.35, C["steel"], v=6); ball(x, y, z + 0.35, 0.012, C["redlight"], seg=8)
    return z

def house(x, y, w=0.18, d=0.15, h=0.1, rot=0.0, wall=None, roofm=None):
    box(x, y, 0, w, d, h, wall or C["cream"], rot=rot, bv=0.004)
    gable(x, y, h, w, d, d * 0.45, roofm or C["redroof"], rot=rot, over=0.015)
    cx, cy = rot2(w * 0.25, d * 0.15, rot); box(x + cx, y + cy, h, 0.025, 0.025, d * 0.45, C["brickw"], bv=0)
    dx, dy = rot2(0, -d / 2 - 0.001, rot); box(x + dx, y + dy, 0, 0.03, 0.004, 0.055, C["darkwood"], rot=rot, bv=0)
    for k in (-1, 1):
        wx, wy = rot2(k * w * 0.3, -d / 2 - 0.001, rot); box(x + wx, y + wy, 0.045, 0.03, 0.004, 0.03, C["glassDark"], rot=rot, bv=0)

def lattice_tower(x, y, z, h, w, m=None, levels=6):
    m = m or C["steel"]; c = [(x - w, y - w), (x + w, y - w), (x + w, y + w), (x - w, y + w)]
    top = [(x - w * 0.35, y - w * 0.35), (x + w * 0.35, y - w * 0.35), (x + w * 0.35, y + w * 0.35), (x - w * 0.35, y + w * 0.35)]
    for i in range(4): beam((c[i][0], c[i][1], z), (top[i][0], top[i][1], z + h), 0.008, m)
    for l in range(levels + 1):
        t = l / levels; pts = [(c[i][0] + (top[i][0] - c[i][0]) * t, c[i][1] + (top[i][1] - c[i][1]) * t, z + h * t) for i in range(4)]
        for i in range(4): beam(pts[i], pts[(i + 1) % 4], 0.005, m, 4)
        if l < levels:
            t2 = (l + 1) / levels; p2 = [(c[i][0] + (top[i][0] - c[i][0]) * t2, c[i][1] + (top[i][1] - c[i][1]) * t2, z + h * t2) for i in range(4)]
            for i in range(4): beam(pts[i], p2[(i + 1) % 4], 0.004, m, 4)

def crane(x, y, h, ang=0.0, m=None, jib=0.8):
    m = m or C["yellow"]
    lattice_tower(x, y, 0, h, 0.04, m, 8)
    ex, ey = rot2(jib, 0, ang); bx, by = rot2(-jib * 0.3, 0, ang)
    beam((x + bx, y + by, h + 0.03), (x + ex, y + ey, h + 0.03), 0.012, m, 4); beam((x, y, h + 0.12), (x + ex * 0.7, y + ey * 0.7, h + 0.03), 0.004, C["steel"], 4)
    box(x + bx, y + by, h - 0.02, 0.08, 0.06, 0.06, C["concrete"], rot=ang); box(x, y, h - 0.04, 0.06, 0.06, 0.06, C["glass"], rot=ang)
    beam((x + ex * 0.8, y + ey * 0.8, h + 0.02), (x + ex * 0.8, y + ey * 0.8, h * 0.45), 0.003, C["dark"], 4)

def gantry(x, y, h, w, ang=0.0, m=None):
    m = m or C["red"]
    for s in (-1, 1):
        dx, dy = rot2(0, s * w / 2, ang)
        beam((x + dx - 0.08, y + dy, 0), (x + dx - 0.08, y + dy, h), 0.012, m); beam((x + dx + 0.08, y + dy, 0), (x + dx + 0.08, y + dy, h), 0.012, m)
    ex, ey = rot2(0.5, 0, ang); bx, by = rot2(-0.25, 0, ang)
    for s in (-1, 1):
        dx, dy = rot2(0, s * w / 2, ang); beam((x + dx + bx, y + dy + by, h), (x + dx + ex, y + dy + ey, h), 0.012, m)
    box(x, y, h - 0.05, 0.12, w * 0.6, 0.06, C["white"], rot=ang)

def smoke_column(x, y, z, h, m=None):
    for k in range(5): blob(x + k * 0.025, y, z + k * h / 6, 0.04 + k * 0.018, m or C["steam"], 3, k)

# ============================================================== shared units (also used as props)
def tank(x, y, z, s=1.0, ang=0.0, m=None):
    m = m or C["camo"]; R = lambda px, py: rot2(px * s, py * s, ang)
    for side in (-1, 1):
        dx, dy = R(0, side * 0.15); box(x + dx, y + dy, z, 0.66 * s, 0.09 * s, 0.09 * s, C["rubber"], rot=ang, bv=0.01 * s)
        for k in range(6):
            wx, wy = R(-0.25 + k * 0.1, side * 0.15); hcyl(x + wx, y + wy, z + 0.045 * s, 0.035 * s, 0.1 * s, C["darksteel"], ang=ang + PI / 2, v=12)
        dx, dy = R(0, side * 0.15); box(x + dx, y + dy, z + 0.085 * s, 0.68 * s, 0.11 * s, 0.015 * s, m, rot=ang, bv=0.003)
    box(x, y, z + 0.05 * s, 0.62 * s, 0.22 * s, 0.09 * s, m, rot=ang, bv=0.01 * s)
    poly([(0.36, -0.1), (0.36, 0.1), (0.3, 0.12), (-0.3, 0.12), (-0.32, -0.12), (0.3, -0.12)], x, y, z + 0.13 * s, 0.025 * s, m, ang, s)
    tx, ty = R(-0.04, 0)
    poly([(0.16, -0.06), (0.16, 0.06), (0.08, 0.12), (-0.14, 0.12), (-0.18, 0.08), (-0.18, -0.08), (-0.14, -0.12), (0.08, -0.12)], x + tx, y + ty, z + 0.155 * s, 0.07 * s, m, ang, s, bv=0.004)
    bx, by = R(0.42, 0); hcyl(x + bx, y + by, z + 0.19 * s, 0.014 * s, 0.5 * s, C["darksteel"], ang=ang, v=10)
    mx, my = R(0.66, 0); hcyl(x + mx, y + my, z + 0.19 * s, 0.02 * s, 0.05 * s, C["dark"], ang=ang, v=10)
    cx, cy = R(-0.08, 0.05); cyl(x + cx, y + cy, z + 0.225 * s, 0.03 * s, 0.025 * s, m, v=12)

def truck(x, y, z, s=1.0, ang=0.0, cargo="canvas"):
    R = lambda px, py: rot2(px * s, py * s, ang)
    for px in (-0.2, -0.08, 0.2):
        for side in (-1, 1):
            wx, wy = R(px, side * 0.11); hcyl(x + wx, y + wy, z + 0.045 * s, 0.045 * s, 0.04 * s, C["rubber"], ang=ang + PI / 2, v=14)
    box(x, y, z + 0.05 * s, 0.6 * s, 0.2 * s, 0.03 * s, C["dark"], rot=ang)
    cx, cy = R(0.2, 0); box(x + cx, y + cy, z + 0.08 * s, 0.16 * s, 0.22 * s, 0.13 * s, C["olive"], rot=ang, bv=0.01 * s)
    gx, gy = R(0.28, 0); box(x + gx, y + gy, z + 0.14 * s, 0.005 * s, 0.18 * s, 0.05 * s, C["glassDark"], rot=ang, bv=0)
    bx, by = R(-0.1, 0)
    if cargo == "canvas":
        box(x + bx, y + by, z + 0.08 * s, 0.38 * s, 0.23 * s, 0.05 * s, C["olive"], rot=ang)
        o = hcyl(x + bx, y + by, z + 0.13 * s, 0.115 * s, 0.38 * s, C["tarp"], ang=ang, v=20); o.scale.x = 0.9
    return (bx, by)

def ship(x, y, z, s=1.0, ang=0.0, kind="destroyer", hull=None):
    hull = hull or C["navy"]; R = lambda px, py: rot2(px * s, py * s, ang)
    if kind == "cargo":
        poly([(0.9, 0), (0.7, 0.14), (-0.8, 0.14), (-0.85, 0.1), (-0.85, -0.1), (-0.8, -0.14), (0.7, -0.14)], x, y, z, 0.12 * s, C["red"], ang, s)
        poly([(0.9, 0), (0.7, 0.14), (-0.8, 0.14), (-0.85, 0.1), (-0.85, -0.1), (-0.8, -0.14), (0.7, -0.14)], x, y, z + 0.12 * s, 0.05 * s, C["dark"], ang, s)
        containers(x + R(-0.45, -0.09)[0], y + R(-0.45, -0.09)[1], 6, 3, 3, ang)
        hx, hy = R(-0.7, 0); box(x + hx, y + hy, z + 0.17 * s, 0.14 * s, 0.24 * s, 0.2 * s, C["fac_white"], rot=ang)
        return
    L = 0.85 if kind == "destroyer" else 1.0
    W = 0.12 if kind == "destroyer" else 0.17
    outline = [(L, 0), (L * 0.65, W), (-L * 0.9, W), (-L, W * 0.7), (-L, -W * 0.7), (-L * 0.9, -W), (L * 0.65, -W)]
    poly(outline, x, y, z, 0.1 * s, hull, ang, s)
    poly([(p[0] * 0.98, p[1] * 0.92) for p in outline], x, y, z + 0.1 * s, 0.012 * s, C["deck"], ang, s)
    if kind == "destroyer":
        sx_, sy_ = R(0.05, 0); poly([(0.18, 0), (0.12, 0.08), (-0.2, 0.08), (-0.2, -0.08), (0.12, -0.08)], x + sx_, y + sy_, z + 0.11 * s, 0.1 * s, C["navy"], ang, s, bv=0.004)
        poly([(0.1, 0), (0.06, 0.06), (-0.14, 0.06), (-0.14, -0.06), (0.06, -0.06)], x + sx_, y + sy_, z + 0.21 * s, 0.07 * s, C["navy"], ang, s, bv=0.004)
        wx, wy = R(0.12, 0); box(x + wx, y + wy, z + 0.25 * s, 0.01 * s, 0.1 * s, 0.02 * s, C["glassDark"], rot=ang, bv=0)
        mx, my = R(-0.02, 0); lattice_tower(x + mx, y + my, z + 0.28 * s, 0.22 * s, 0.025 * s, C["steel"], 3)
        ball(x + mx, y + my, z + 0.52 * s, 0.025 * s, C["white"], seg=12)
        fx, fy = R(-0.25, 0); cyl(x + fx, y + fy, z + 0.11 * s, 0.035 * s, 0.13 * s, C["navy"], v=16); cyl(x + fx, y + fy, z + 0.24 * s, 0.03 * s, 0.01 * s, C["black"], v=16)
        for px, bl in ((0.5, 0.18), (-0.55, 0.14)):
            gx, gy = R(px, 0); cyl(x + gx, y + gy, z + 0.11 * s, 0.045 * s, 0.035 * s, C["navy"], v=16)
            bx, by = R(px + (bl / 2 if px > 0 else -bl / 2), 0); hcyl(x + bx, y + by, z + 0.135 * s, 0.007 * s, bl * s, C["darksteel"], ang=ang, v=8)
        vx, vy = R(0.33, 0); box(x + vx, y + vy, z + 0.111 * s, 0.1 * s, 0.1 * s, 0.006 * s, C["darksteel"], rot=ang, bv=0)
        hx, hy = R(-0.72, 0); box(x + hx, y + hy, z + 0.112 * s, 0.18 * s, 0.18 * s, 0.002 * s, C["white"], rot=ang, bv=0)
    else:   # carrier
        poly([(L * 1.05, 0.02), (L * 0.7, 0.24), (-L, 0.24), (-L, -0.2), (L * 0.3, -0.2), (L * 0.6, -0.12)], x, y, z + 0.112 * s, 0.015 * s, C["deck"], ang, s)
        for k in range(10):
            dx, dy = R(-0.85 + k * 0.17, 0.02); box(x + dx, y + dy, z + 0.128 * s, 0.08 * s, 0.006 * s, 0.002 * s, C["white"], rot=ang, bv=0)
        ix, iy = R(-0.15, -0.16); box(x + ix, y + iy, z + 0.127 * s, 0.22 * s, 0.06 * s, 0.16 * s, C["navy"], rot=ang)
        box(x + ix, y + iy, z + 0.25 * s, 0.12 * s, 0.065 * s, 0.03 * s, C["glassDark"], rot=ang, bv=0)
        lattice_tower(x + ix, y + iy, z + 0.29 * s, 0.14 * s, 0.02 * s, C["steel"], 2)
        for k, (px, py) in enumerate(((0.55, 0.1), (0.35, 0.12), (-0.5, 0.1), (-0.7, 0.05), (0.1, 0.14))):
            jx, jy = R(px, py); jet(x + jx, y + jy, z + 0.13 * s, 0.16 * s, ang + (0.6 if k > 2 else 0))

def jet(x, y, z, s=1.0, ang=0.0, m=None, stealth=False):
    m = m or (C["stealth"] if stealth else C["jet"]); R = lambda px, py: rot2(px * s, py * s, ang)
    if stealth:   # flying wing
        poly([(0.55, 0), (-0.25, 1.0), (-0.38, 0.86), (-0.22, 0.58), (-0.38, 0.3), (-0.22, 0), (-0.38, -0.3), (-0.22, -0.58), (-0.38, -0.86), (-0.25, -1.0)], x, y, z, 0.035 * s, m, ang, s, bv=0.01 * s)
        cx, cy = R(0.12, 0); ball(x + cx, y + cy, z + 0.035 * s, 0.22 * s, m, 1.4, 0.9, 0.22, rot=ang)
        wx, wy = R(0.3, 0); ball(x + wx, y + wy, z + 0.06 * s, 0.06 * s, C["canopy"], 1.4, 1.2, 0.35, seg=12, rot=ang)
        for side in (-1, 1):
            ex, ey = R(-0.05, side * 0.2); ball(x + ex, y + ey, z + 0.05 * s, 0.07 * s, m, 2.0, 0.8, 0.4, seg=12, rot=ang)
        return
    fx, fy = R(0, 0); o = hcyl(x + fx, y + fy, z + 0.05 * s, 0.055 * s, 0.95 * s, m, ang=ang, v=16); o.scale = (1.0, 1.25, 1.0) if False else (1, 1, 1)
    nx, ny = R(0.6, 0)
    bpy.ops.mesh.primitive_cone_add(vertices=16, radius1=0.055 * s, radius2=0.004 * s, depth=0.28 * s, location=(x + nx, y + ny, z + 0.05 * s), rotation=(0, PI / 2, ang)); put(smooth(bpy.context.object), m)
    poly([(0.3, 0.05), (-0.18, 0.48), (-0.3, 0.48), (-0.25, 0.05), (-0.25, -0.05), (-0.3, -0.48), (-0.18, -0.48), (0.3, -0.05)], x, y, z + 0.035 * s, 0.018 * s, m, ang, s, bv=0.004 * s)
    poly([(-0.32, 0.04), (-0.5, 0.22), (-0.57, 0.22), (-0.52, 0.04), (-0.52, -0.04), (-0.57, -0.22), (-0.5, -0.22), (-0.32, -0.04)], x, y, z + 0.045 * s, 0.012 * s, m, ang, s)
    for side in (-1, 1):
        tx, ty = R(-0.42, side * 0.06); o = box(x + tx, y + ty, z + 0.07 * s, 0.16 * s, 0.012 * s, 0.14 * s, m, rot=ang, bv=0.003 * s); o.rotation_euler[0] = side * 0.35
        ix, iy = R(0.15, side * 0.07); hcyl(x + ix, y + iy, z + 0.045 * s, 0.03 * s, 0.25 * s, m, ang=ang, v=12)
    ex, ey = R(-0.48, 0); hcyl(x + ex, y + ey, z + 0.05 * s, 0.04 * s, 0.05 * s, C["darksteel"], ang=ang, v=14)
    cx, cy = R(0.3, 0); ball(x + cx, y + cy, z + 0.095 * s, 0.05 * s, C["canopy"], 2.2, 0.9, 0.7, seg=16, rot=ang)

def heli(x, y, z, s=1.0, ang=0.0, m=None, kind="attack"):
    m = m or C["camo"]; R = lambda px, py: rot2(px * s, py * s, ang)
    if kind == "attack":
        ball(x, y, z, 0.16 * s, m, 2.0, 0.6, 0.85, rot=ang)
        cx, cy = R(0.18, 0); ball(x + cx, y + cy, z + 0.04 * s, 0.07 * s, C["canopy"], 1.8, 0.8, 0.8, seg=16, rot=ang)
        for side in (-1, 1):
            wx, wy = R(-0.02, side * 0.14); box(x + wx, y + wy, z - 0.02 * s, 0.08 * s, 0.18 * s, 0.015 * s, m, rot=ang, bv=0)
            px, py = R(0.0, side * 0.22); hcyl(x + px, y + py, z - 0.05 * s, 0.025 * s, 0.14 * s, C["darksteel"], ang=ang, v=10)
    else:   # utility (black hawk)
        ball(x, y, z, 0.18 * s, m, 1.9, 0.85, 0.85, rot=ang)
        cx, cy = R(0.22, 0); ball(x + cx, y + cy, z + 0.03 * s, 0.08 * s, C["canopy"], 1.4, 1.0, 0.8, seg=16, rot=ang)
        for side in (-1, 1):
            gx, gy = R(-0.05, side * 0.16); box(x + gx, y + gy, z - 0.12 * s, 0.35 * s, 0.015 * s, 0.015 * s, C["dark"], rot=ang, bv=0)
    tx, ty = R(-0.48, 0); hcyl(x + tx, y + ty, z + 0.03 * s, 0.035 * s, 0.55 * s, m, ang=ang, v=12, tilt=-0.08)
    fx, fy = R(-0.76, 0); box(x + fx, y + fy, z + 0.06 * s, 0.1 * s, 0.015 * s, 0.18 * s, m, rot=ang, bv=0.003)
    hx, hy = R(-0.72, 0); box(x + hx, y + hy, z + 0.03 * s, 0.05 * s, 0.2 * s, 0.01 * s, m, rot=ang, bv=0)
    cyl(x, y, z + 0.12 * s, 0.03 * s, 0.07 * s, C["darksteel"], v=12)
    for k in range(4 if kind == "attack" else 4):
        box(x, y, z + 0.19 * s, 1.25 * s, 0.045 * s, 0.008 * s, C["dark"], rot=ang + k * PI / 4 * 2 / 2 + 0.3 + k * PI / 4, bv=0)
    rx, ry = R(-0.78, 0.03); hcyl(x + rx, y + ry, z + 0.1 * s, 0.12 * s, 0.006 * s, C["dark"], ang=ang + PI / 2, v=12)

# ======================================================================= BUILDINGS
def city(L):
    if L == 1:   # market town: houses, a church, lanes and trees
        plot("grass")
        road(0, -0.1, 2.2, 0.14, 0.0, False); road(0.1, 0, 2.2, 0.12, PI / 2, False)
        for (x, y, r) in [(-0.7, -0.45, 0), (-0.38, -0.45, 0), (-0.7, 0.3, PI / 2), (-0.4, 0.35, 0), (0.45, -0.5, 0), (0.75, -0.42, 0.1), (0.45, 0.35, PI / 2), (0.78, 0.6, 0), (-0.75, 0.7, 0.2), (0.45, 0.78, 0)]:
            house(x, y, 0.2, 0.16, 0.11, r, C["cream"] if (x + y) % 0.2 > 0.1 else C["white"], C["redroof"] if x < 0.4 else C["slateroof"])
        box(-0.1, 0.55, 0, 0.36, 0.2, 0.2, C["stone"]); gable(-0.1, 0.55, 0.2, 0.36, 0.2, 0.12, C["slateroof"])
        box(0.12, 0.55, 0, 0.12, 0.12, 0.42, C["stone"]); pyramid(0.12, 0.55, 0.42, 0.13, 0.13, 0.25, C["slateroof"]); ball(0.12, 0.55, 0.68, 0.012, C["gold"], seg=8)
        box(0.12, 0.488, 0.3, 0.05, 0.004, 0.05, C["white"], bv=0)
        cyl(0.1, -0.1, 0, 0.09, 0.02, C["stone"]); cyl(0.1, -0.1, 0.02, 0.06, 0.02, C["water"])
        trees([(-0.95, -0.85), (-0.55, -0.85), (0.95, -0.85), (0.95, 0.1), (-0.95, 0.05), (0.2, 0.95), (-0.35, 0.95), (0.7, 0.95), (-0.95, 0.95)], 0.9)
        fence([(-0.95, -0.7), (-0.2, -0.7)]); fence([(0.3, -0.75), (0.95, -0.75)])
        return
    if L == 2:   # city: stone and brick blocks, clock tower, avenues
        plot("pave")
        road(0, -0.25, 2.25, 0.18, 0.0); road(-0.25, 0, 2.25, 0.18, PI / 2)
        for i, (x, y, w, d, h, m) in enumerate([(-0.7, -0.7, 0.5, 0.5, 0.45, "fac_brick"), (0.15, -0.7, 0.5, 0.45, 0.6, "fac_stone"), (0.75, -0.7, 0.4, 0.45, 0.4, "fac_cream"),
                                                 (-0.75, 0.2, 0.45, 0.5, 0.75, "fac_stone"), (-0.75, 0.8, 0.45, 0.4, 0.5, "fac_brick"), (0.75, 0.7, 0.45, 0.55, 0.55, "fac_office")]):
            box(x, y, 0, w, d, h, C[m]); box(x, y, h, w + 0.02, d + 0.02, 0.03, C["stone"], bv=0)
            if i % 2: hip(x, y, h + 0.03, w, d, 0.1, C["slateroof"], over=0)
            else: box(x + 0.08, y, h + 0.03, 0.12, 0.12, 0.06, C["darksteel"])
        # town hall with clock tower
        box(0.35, 0.25, 0, 0.6, 0.45, 0.4, C["fac_cream"]); hip(0.35, 0.25, 0.4, 0.6, 0.45, 0.15, C["copper"])
        box(0.35, 0.25, 0.45, 0.16, 0.16, 0.55, C["limestone"]); pyramid(0.35, 0.25, 1.0, 0.18, 0.18, 0.22, C["copper"])
        for (dx, dy, rr) in ((0, -0.082, 0), (0.082, 0, PI / 2)):
            o = cyl(0.35 + dx, 0.25 + dy, 0.82, 0.045, 0.006, C["white"], v=20); o.rotation_euler = (PI / 2, 0, rr)
        column_row(0.12, 0.02, 0.58, 0.02, 5, 0.28, 0.018)
        for (x, y, a) in [(-0.25, -0.5, PI / 2), (-0.3, 0.5, PI / 2), (0.4, -0.22, 0), (-0.6, -0.28, 0), (0.85, -0.2, PI)]: car(x, y, a)
        trees([(-0.05, -0.05), (0.95, 0.1), (-0.05, 0.85), (0.3, 0.9)], 0.8)
        for (x, y) in [(-0.1, -0.45), (0.5, -0.4), (-0.45, 0.6)]: lamp(x, y)
        return
    # metropolis: glass skyscrapers with setbacks, spire, lit plaza
    plot("pave")
    road(0, -0.3, 2.25, 0.2, 0.0); road(-0.3, 0, 2.25, 0.2, PI / 2)
    setback(0.35, 0.35, 0.45, 0.45, [0.9, 0.5, 0.35, 0.2], C["fac_glass2"], crown="spire")
    setback(-0.7, 0.45, 0.4, 0.5, [0.7, 0.45, 0.25], C["fac_glass"], crown="antenna")
    tower(0.75, -0.65, 0.35, 0.35, 1.15, C["fac_teal"], crown="antenna")
    o = None
    for k in range(14):   # twisting tower
        box(-0.68, -0.62, k * 0.085, 0.32, 0.32, 0.08, C["fac_glass2"], rot=k * 0.06, bv=0.006)
    box(0.15, -0.72, 0, 0.35, 0.3, 0.5, C["fac_office"]); box(0.15, -0.72, 0.5, 0.37, 0.32, 0.02, C["concrete"], bv=0)
    box(0.78, 0.1, 0, 0.3, 0.35, 0.65, C["fac_stone"]); pyramid(0.78, 0.1, 0.65, 0.3, 0.35, 0.18, C["copper"])
    box(-0.7, -0.05, 0, 0.35, 0.3, 0.35, C["fac_white"]); cyl(-0.7, -0.05, 0.35, 0.1, 0.01, C["yellow"], v=24); cyl(-0.7, -0.05, 0.36, 0.08, 0.002, C["white"], v=24)
    for (x, y, a) in [(-0.3, -0.6, PI / 2), (-0.3, 0.6, -PI / 2), (0.5, -0.33, 0), (-0.8, -0.27, 0), (0.1, -0.27, PI), (-0.27, 0.2, PI / 2)]: car(x, y, a)
    for (x, y) in [(0.0, 0.0), (0.05, 0.75), (0.95, 0.65)]: tree(x, y, 0.8)
    for (x, y) in [(-0.05, -0.45), (0.45, -0.45), (-0.45, 0.15), (-0.45, 0.85)]: lamp(x, y)

def factory(L):
    plot("concrete" if L > 1 else "dirt")
    if L == 1:   # brick workshop, sawtooth roof, one stack
        box(-0.15, 0.1, 0, 1.0, 0.7, 0.32, C["fac_brick"])
        for i in range(4):
            x = -0.55 + i * 0.27; v = [(-0.13, -0.35, 0), (0.13, -0.35, 0), (0.13, 0.35, 0), (-0.13, 0.35, 0), (-0.13, -0.35, 0.16), (-0.13, 0.35, 0.16)]
            o = mesh_obj(v, [(0, 1, 4), (3, 5, 2), (1, 2, 5, 4), (0, 4, 5, 3), (0, 3, 2, 1)], C["slateroof"]); o.location = (x, 0.1, 0.32)
            box(x - 0.125, 0.1, 0.33, 0.006, 0.66, 0.13, C["glass"], bv=0)
        stack(0.6, 0.45, 0.95, 0.07)
        box(0.55, -0.45, 0, 0.3, 0.25, 0.18, C["wood"]); gable(0.55, -0.45, 0.18, 0.3, 0.25, 0.08, C["redroof"])
        crate_stack(-0.6, -0.6, 5); crate_stack(-0.3, -0.62, 3); truck(0.15, -0.6, 0, 0.5, 0.3, "canvas")
        box(-0.15, -0.252, 0, 0.18, 0.006, 0.2, C["darkwood"], bv=0)
        trees([(-0.95, 0.9), (0.95, -0.95), (-0.95, -0.95)], 0.9)
        return
    if L == 2:   # assembly plant
        for k, y in enumerate((0.45, -0.15)):
            box(-0.2, y, 0, 1.2, 0.5, 0.42, C["fac_office"] if k else C["fac_brick"])
            o = hcyl(-0.2, y, 0.42, 0.25, 1.2, C["steel"], ang=0, v=24); o.scale.z = 0.35
        for i, x in enumerate((0.65, 0.85)):
            cyl(x, 0.55, 0, 0.09, 0.6, C["steel"], v=24); dome(x, 0.55, 0.6, 0.09, C["steel"], 0.5, lantern=False)
        stack(0.6, 0.0, 1.2, 0.06); stack(0.82, -0.05, 1.05, 0.055)
        beam((0.65, 0.55, 0.5), (0.4, 0.45, 0.4), 0.02, C["darksteel"], 8)
        for i in range(4): box(-0.75 + i * 0.32, -0.42, 0, 0.12, 0.004, 0.18, C["darksteel"], bv=0)
        road(0, -0.75, 2.2, 0.2, 0.0)
        for i in range(3): truck(-0.6 + i * 0.4, -0.6, 0, 0.45, PI / 2 + 0.1)
        for i in range(5): car(0.3 + (i % 3) * 0.2, -0.95 + (i // 3) * 0.12, PI / 2)
        return
    # arsenal: modern heavy plant with rail line and armour coming off the line
    box(-0.25, 0.35, 0, 1.3, 0.75, 0.55, C["fac_glass"]); box(-0.25, 0.35, 0.55, 1.3, 0.75, 0.04, C["darksteel"], bv=0)
    for i in range(5): box(-0.8 + i * 0.27, 0.35, 0.59, 0.2, 0.6, 0.05, C["solar"], bv=0)
    box(-0.3, -0.25, 0, 0.9, 0.4, 0.32, C["fac_office"])
    for (x, y, h) in [(0.65, 0.55, 1.35), (0.85, 0.4, 1.2), (0.7, 0.2, 1.05)]: stack(x, y, h, 0.06, C["concrete"])
    lathe(0.75, -0.3, 0, [(0.2, 0), (0.17, 0.25), (0.13, 0.5), (0.15, 0.6)], C["concrete"], 32); smoke_column(0.75, -0.3, 0.62, 0.5)
    for x in (-0.9, 0.9): pass
    road(0, -0.72, 2.2, 0.12, 0, False)
    for k in (-1, 1): beam((-1.1, -0.72 + k * 0.03, 0.008), (1.1, -0.72 + k * 0.03, 0.008), 0.006, C["steel"], 4)
    for i in range(3): box(-0.7 + i * 0.4, -0.72, 0.02, 0.34, 0.1, 0.09, C["rust"] if i else C["olive"])
    for i in range(3): tank(-0.55 + i * 0.35, -0.98, 0, 0.42, 0.0)
    crane(-0.9, 0.85, 0.9, -0.6, C["yellow"], 0.6)

def bank(L):
    plot("pave")
    if L == 1:   # neoclassical bank
        steps(0, -0.25, 0, 0.9, 0.3, 4, 0.08)
        box(0, 0.15, 0.08, 0.9, 0.6, 0.45, C["fac_stone"])
        column_row(-0.36, -0.18, 0.36, -0.18, 6, 0.4, 0.03, z=0.08)
        poly([(-0.47, 0), (0.47, 0), (0, 0.16)], 0, -0.13, 0.48, 0.1, C["limestone"]).rotation_euler[0] = PI / 2
        box(0, 0.15, 0.48, 0.94, 0.64, 0.05, C["limestone"], bv=0); hip(0, 0.25, 0.53, 0.9, 0.5, 0.12, C["slateroof"])
        box(0, -0.13, 0.36, 0.5, 0.01, 0.07, C["gold"], bv=0)
        for (x, y) in [(-0.8, -0.7), (0.8, -0.7), (-0.8, 0.8), (0.8, 0.8)]: tree(x, y, 0.8)
        for (x, y) in [(-0.55, -0.5), (0.55, -0.5)]: lamp(x, y)
        car(0.6, -0.85, 0.0, C["dark"]); car(0.2, -0.85, 0.0, C["dark"])
        return
    if L == 2:   # national bank: wide portico and a gold dome
        steps(0, -0.4, 0, 1.4, 0.35, 5, 0.1)
        box(0, 0.1, 0.1, 1.5, 0.8, 0.55, C["fac_stone"])
        column_row(-0.6, -0.32, 0.6, -0.32, 10, 0.5, 0.03, z=0.1)
        poly([(-0.68, 0), (0.68, 0), (0, 0.2)], 0, -0.27, 0.6, 0.12, C["limestone"]).rotation_euler[0] = PI / 2
        box(0, 0.1, 0.6, 1.54, 0.84, 0.06, C["limestone"], bv=0)
        dome(0, 0.2, 0.66, 0.32, C["gold"], 0.9, drum=0.18)
        for x in (-0.95, 0.95): flag(x, -0.75, 0, C["blue"], 0.6, C["white"])
        for (x, y) in [(-0.95, 0.85), (0.95, 0.85)]: tree(x, y, 0.8)
        return
    # stock exchange: classical hall in front of a glass trading tower with a ticker band
    steps(0.0, -0.6, 0, 1.2, 0.25, 4, 0.08)
    box(0, -0.25, 0.08, 1.2, 0.5, 0.5, C["fac_stone"]); column_row(-0.5, -0.52, 0.5, -0.52, 8, 0.45, 0.03, z=0.08)
    poly([(-0.6, 0), (0.6, 0), (0, 0.18)], 0, -0.48, 0.53, 0.1, C["limestone"]).rotation_euler[0] = PI / 2
    box(0, -0.25, 0.53, 1.24, 0.54, 0.05, C["limestone"], bv=0)
    setback(0.2, 0.45, 0.6, 0.5, [0.9, 0.45, 0.3], C["fac_glass2"], crown="spire")
    for k in range(3): box(0.2, 0.45, 0.25 + k * 0.4, 0.62, 0.52, 0.04, C["screen"], bv=0)
    setback(-0.65, 0.55, 0.4, 0.4, [0.7, 0.3], C["fac_glass"], crown="antenna")
    for (x, y) in [(-0.95, -0.85), (0.95, -0.85)]: tree(x, y, 0.8)
    for x in (-0.5, 0.0, 0.5): flag(x, -0.95, 0, C["red"] if x else C["blue"], 0.45, C["white"])

def hospital(L):
    plot("grass")
    road(0, -0.85, 2.2, 0.2, 0, False)
    def cross(x, y, z, s=0.12, rot=0.0):
        box(x, y, z, s, 0.012, s * 0.33, C["red"], rot=rot, bv=0); box(x, y, z - s * 0.33, s * 0.33, 0.012, s, C["red"], rot=rot, bv=0)
    def ambulance(x, y, ang):
        box(x, y, 0.015, 0.2, 0.09, 0.085, C["white"], rot=ang, bv=0.01); cx, cy = rot2(0.07, 0, ang); box(x + cx, y + cy, 0.05, 0.05, 0.085, 0.04, C["glassDark"], rot=ang, bv=0)
        box(x, y, 0.1, 0.06, 0.04, 0.015, C["redlight"], rot=ang, bv=0)
    if L == 1:
        box(0, 0.15, 0, 1.0, 0.55, 0.34, C["fac_white"]); hip(0, 0.15, 0.34, 1.0, 0.55, 0.15, C["redroof"])
        box(0, -0.15, 0, 0.3, 0.1, 0.25, C["white"]); gable(0, -0.15, 0.25, 0.1, 0.3, 0.07, C["redroof"], rot=PI / 2)
        cross(0, -0.205, 0.22, 0.12)
        ambulance(0.5, -0.5, 0.2); trees([(-0.85, -0.5), (-0.85, 0.75), (0.85, 0.75), (-0.5, -0.5)], 0.85)
        for (x, y) in [(-0.3, -0.55), (0.3, -0.55)]: lamp(x, y)
        return
    if L == 2:   # medical center, L-shaped with helipad
        box(-0.15, 0.35, 0, 1.3, 0.5, 0.7, C["fac_white"]); box(0.55, -0.15, 0, 0.5, 0.6, 0.5, C["fac_white"])
        box(-0.15, 0.35, 0.7, 1.32, 0.52, 0.03, C["concrete"], bv=0)
        cyl(-0.3, 0.35, 0.73, 0.2, 0.01, C["dark"], v=32); torus(-0.3, 0.35, 0.745, 0.16, 0.008, C["yellow"]); box(-0.3, 0.35, 0.745, 0.13, 0.025, 0.002, C["white"], bv=0)
        cross(0.55, -0.452, 0.42, 0.14); ambulance(0.1, -0.55, 0.0); ambulance(-0.25, -0.55, 0.0)
        box(-0.4, -0.05, 0, 0.5, 0.3, 0.12, C["glass"]); trees([(-0.9, -0.5), (-0.9, 0.85), (0.9, 0.7)], 0.85)
        for i in range(4): car(0.3 + i * 0.15, -0.95, PI / 2)
        return
    # research hospital: two towers, glass atrium, helicopter
    box(-0.45, 0.35, 0, 0.45, 0.45, 1.05, C["fac_white"]); box(0.35, 0.4, 0, 0.45, 0.45, 0.85, C["fac_white"])
    box(-0.05, 0.35, 0, 0.4, 0.35, 0.45, C["fac_glass"])
    o = lathe(-0.05, -0.1, 0, [(0.35, 0), (0.33, 0.15), (0.25, 0.3), (0.0, 0.36)], C["glass"], 40)
    for (x, h) in ((-0.45, 1.05), (0.35, 0.85)): box(x, 0.35 if x < 0 else 0.4, h, 0.47, 0.47, 0.03, C["concrete"], bv=0)
    cyl(-0.45, 0.35, 1.08, 0.18, 0.01, C["dark"], v=32); torus(-0.45, 0.35, 1.095, 0.14, 0.008, C["yellow"])
    heli(-0.45, 0.35, 1.16, 0.35, 0.6, C["white"], "utility")
    cross(0.35, 0.172, 0.75, 0.14); ambulance(0.5, -0.55, 0.2); ambulance(0.75, -0.45, 0.4)
    trees([(-0.9, -0.6), (0.9, 0.9), (-0.9, 0.9)], 0.85)

def univ(L):
    plot("grass")
    def hall(x, y, w, d, h, rot=0.0, wall=None):
        box(x, y, 0, w, d, h, wall or C["fac_brick"], rot=rot); gable(x, y, h, w, d, d * 0.35, C["slateroof"], rot=rot, over=0.02)
    if L == 1:
        hall(0, 0.35, 1.1, 0.4, 0.38)
        box(0, 0.12, 0, 0.18, 0.18, 0.75, C["brickw"]); pyramid(0, 0.12, 0.75, 0.2, 0.2, 0.22, C["slateroof"]); box(0, 0.025, 0.55, 0.08, 0.004, 0.08, C["white"], bv=0)
        box(0, -0.25, -0.005, 0.12, 0.6, 0.01, C["stone"], bv=0)
        trees([(-0.6, -0.3), (0.6, -0.3), (-0.6, -0.75), (0.6, -0.75), (-0.95, 0.85), (0.95, 0.85)], 0.85)
        return
    if L == 2:   # research institute: quad + library dome
        hall(-0.55, 0.3, 0.4, 0.8, 0.45, PI / 2 * 0, C["fac_brick"]); hall(0.55, 0.3, 0.4, 0.8, 0.45, 0, C["fac_brick"])
        hall(0, 0.75, 0.75, 0.35, 0.45)
        box(0, -0.2, 0, 0.6, 0.4, 0.35, C["fac_stone"]); column_row(-0.24, -0.41, 0.24, -0.41, 5, 0.32, 0.022)
        dome(0, -0.2, 0.35, 0.22, C["copper"], 0.9, drum=0.08)
        box(0, 0.3, -0.005, 0.6, 0.5, 0.008, C["grass2"], bv=0)
        trees([(-0.85, -0.65), (0.85, -0.65), (-0.2, 0.3), (0.2, 0.3)], 0.8)
        return
    # science campus: halls, glass labs, observatory and a radio dish
    hall(-0.55, 0.55, 0.5, 0.4, 0.45); hall(0.1, 0.8, 0.6, 0.3, 0.4)
    box(0.55, 0.2, 0, 0.45, 0.7, 0.6, C["fac_glass"]); box(0.55, 0.2, 0.6, 0.47, 0.72, 0.03, C["darksteel"], bv=0)
    box(-0.25, -0.1, 0, 0.6, 0.35, 0.4, C["fac_teal"])
    cyl(-0.65, -0.45, 0, 0.16, 0.25, C["white"], v=32); dome(-0.65, -0.45, 0.25, 0.16, C["white"], 1.0, lantern=False)
    box(-0.65 + 0.07, -0.45 - 0.07, 0.3, 0.04, 0.18, 0.12, C["dark"], rot=-0.8, bv=0)
    lathe(0.55, -0.6, 0.3, [(0.0, 0.0), (0.12, 0.02), (0.22, 0.08), (0.28, 0.14)], C["white"], 32).rotation_euler = (0.6, 0, 0.7)
    cyl(0.55, -0.6, 0, 0.03, 0.3, C["steel"], v=12); beam((0.55, -0.6, 0.3), (0.5, -0.55, 0.5), 0.006, C["steel"])
    trees([(-0.95, -0.9), (0.0, -0.75), (-0.95, 0.05)], 0.8)

def techhub(L):
    plot("grass")
    if L == 1:   # glass office pavilions and solar roof
        o = lathe(0, 0.2, 0, [(0.5, 0), (0.5, 0.35), (0.48, 0.36)], C["fac_glass"], 48)
        lathe(0, 0.2, 0, [(0.3, 0.0), (0.3, 0.36)], C["grass2"], 48)
        cyl(0, 0.2, 0.36, 0.5, 0.02, C["solar"], v=48); cyl(0, 0.2, 0.36, 0.3, 0.025, C["grass2"], v=48)
        box(-0.5, -0.55, 0, 0.5, 0.3, 0.22, C["fac_glass"]); box(-0.5, -0.55, 0.22, 0.5, 0.3, 0.02, C["solar"], bv=0)
        trees([(0, 0.2), (0.08, 0.28), (-0.06, 0.12), (0.7, -0.6), (0.9, 0.85), (-0.9, 0.85)], 0.8)
        for i in range(5): car(0.2 + i * 0.13, -0.85, PI / 2, C["white"] if i % 2 else C["blue"])
        return
    # innovation district: ring campus + glass towers + data center
    torus(-0.2, 0.15, 0.17, 0.55, 0.12, C["fac_glass"], sz=1.4)
    lathe(-0.2, 0.15, 0.17 * 1.0 + 0.0, [(0.45, 0.15), (0.67, 0.15)], C["solar"], 64)
    trees([(-0.2, 0.15), (-0.1, 0.3), (-0.35, 0.05), (-0.25, 0.35)], 0.8)
    tower(0.75, -0.55, 0.3, 0.3, 1.0, C["fac_glass2"], crown="antenna"); tower(0.35, -0.75, 0.25, 0.25, 0.7, C["fac_teal"])
    box(0.8, 0.6, 0, 0.35, 0.5, 0.25, C["darksteel"])
    for i in range(4): cyl(0.7 + (i % 2) * 0.18, 0.45 + (i // 2) * 0.3, 0.25, 0.05, 0.06, C["steel"], v=16)

def port(L):
    plot("concrete" if L > 1 else "dirt", water=(-1.15, 1.15, -1.15, -0.3))
    if L == 1:   # wooden jetty, warehouse, sailing ship
        for i in range(8): cyl(-0.4 + i * 0.12, -0.55, -0.12, 0.015, 0.14, C["darkwood"], v=8)
        box(0, -0.55, 0.0, 0.95, 0.12, 0.02, C["wood"], bv=0)
        box(-0.35, 0.25, 0, 0.6, 0.35, 0.25, C["wood"]); gable(-0.35, 0.25, 0.25, 0.6, 0.35, 0.12, C["redroof"])
        crate_stack(0.3, -0.15, 4); crate_stack(0.5, -0.1, 2)
        poly([(0.35, 0), (0.25, 0.08), (-0.3, 0.08), (-0.33, 0), (-0.3, -0.08), (0.25, -0.08)], 0.25, -0.8, -0.08, 0.1, C["darkwood"])
        cyl(0.25, -0.8, 0.02, 0.008, 0.55, C["darkwood"], v=6); cyl(0.05, -0.8, 0.02, 0.007, 0.45, C["darkwood"], v=6)
        box(0.25, -0.8, 0.2, 0.004, 0.18, 0.3, C["canvas"], bv=0); box(0.05, -0.8, 0.15, 0.004, 0.15, 0.25, C["canvas"], bv=0)
        trees([(0.85, 0.8), (-0.9, 0.85), (0.9, 0.2)], 0.85)
        return
    # quay wall
    box(0, -0.32, -0.12, 2.3, 0.08, 0.13, C["concrete"], bv=0)
    if L == 2:   # container harbor
        containers(-0.95, 0.05, 6, 4, 3); gantry(0.55, -0.35, 0.7, 0.35, PI / 2)
        ship(0.05, -0.72, -0.08, 0.75, 0.0, "cargo")
        box(0.7, 0.55, 0, 0.6, 0.45, 0.3, C["fac_office"]); trees([(0.95, 0.95)], 0.8)
        for i in range(3): truck(-0.3 + i * 0.3, 0.75, 0, 0.35, 0)
        return
    # naval base: destroyer, submarine, drydock, radar
    ship(0.0, -0.7, -0.1, 0.85, 0.0, "destroyer")
    sub(-0.55, -0.45, -0.1, 0.45, 0.0)
    box(0.55, 0.3, 0, 0.5, 0.5, 0.35, C["fac_office"]); box(-0.5, 0.45, 0, 0.6, 0.35, 0.3, C["navy"]); hcyl(-0.5, 0.45, 0.3, 0.17, 0.6, C["navy"], v=20).scale.z = 0.4
    lattice_tower(0.9, 0.85, 0, 0.75, 0.05, C["steel"], 6); box(0.9, 0.85, 0.75, 0.22, 0.04, 0.08, C["white"], rot=0.5)
    gantry(0.6, -0.3, 0.55, 0.3, PI / 2, C["darksteel"]); flag(-0.95, 0.0, 0, C["blue"], 0.5, C["white"])

def embassy(L):
    plot("grass")
    if L == 1:   # villa with flags
        box(0, 0.25, 0, 0.8, 0.5, 0.35, C["fac_cream"]); hip(0, 0.25, 0.35, 0.8, 0.5, 0.15, C["redroof"])
        column_row(-0.15, -0.01, 0.15, -0.01, 4, 0.3, 0.018); box(0, -0.01, 0.3, 0.4, 0.08, 0.04, C["limestone"])
        box(0, -0.45, -0.005, 0.12, 0.6, 0.01, C["stone"], bv=0)
        cyl(0, -0.45, 0, 0.12, 0.04, C["stone"], v=24); cyl(0, -0.45, 0.04, 0.09, 0.01, C["water"], v=24)
        for x in (-0.35, 0.35): flag(x, -0.25, 0, C["blue"] if x < 0 else C["red"], 0.55, C["white"])
        fence([(-0.95, -0.9), (0.95, -0.9)], C["darksteel"], 0.08); trees([(-0.85, 0.85), (0.85, 0.85), (-0.85, -0.4), (0.85, -0.4)], 0.8)
        return
    if L == 2:   # consulate: grand facade with a row of flags
        steps(0, -0.15, 0, 1.0, 0.2, 3, 0.06)
        box(0, 0.25, 0.06, 1.3, 0.55, 0.55, C["fac_stone"]); column_row(-0.45, -0.04, 0.45, -0.04, 8, 0.48, 0.025, z=0.06)
        box(0, 0.25, 0.61, 1.34, 0.6, 0.05, C["limestone"], bv=0); hip(0, 0.3, 0.66, 1.2, 0.45, 0.12, C["copper"])
        cs = [C["red"], C["blue"], C["green"], C["yellow"], C["white"], C["orange"], C["purple"]]
        for i in range(7): flag(-0.9 + i * 0.3, -0.7, 0, cs[i], 0.5)
        trees([(-0.95, 0.9), (0.95, 0.9)], 0.8)
        return
    # palace of nations: curved assembly hall, dome, flag avenue, reflecting pool
    lathe(0, 0.35, 0, [(0.7, 0), (0.7, 0.45), (0.68, 0.47), (0.0, 0.47)], C["fac_white"], 64)
    dome(0, 0.35, 0.47, 0.4, C["glass"], 0.55, lantern=False)
    box(0, -0.4, -0.01, 0.35, 0.8, 0.02, C["water"], bv=0); box(0, -0.4, -0.012, 0.42, 0.86, 0.015, C["limestone"], bv=0)
    cs = [C["red"], C["blue"], C["green"], C["yellow"], C["white"], C["orange"], C["purple"], C["teal"]]
    for i in range(8):
        flag(-0.32, -0.75 + i * 0.12, 0, cs[i], 0.4); flag(0.32, -0.75 + i * 0.12, 0, cs[7 - i], 0.4)
    trees([(-0.95, -0.9), (0.95, -0.9), (-0.95, 0.95), (0.95, 0.95)], 0.8)

def culture(L):
    plot("pave")
    if L == 1:   # theatre
        box(0, 0.2, 0, 0.8, 0.7, 0.4, C["fac_cream"]); gable(0, 0.2, 0.4, 0.7, 0.8, 0.18, C["redroof"], rot=PI / 2)
        for i in range(3):
            o = hcyl(-0.2 + i * 0.2, -0.152, 0.22, 0.07, 0.01, C["dark"], ang=PI / 2, v=20)
        box(0, -0.155, 0.32, 0.6, 0.01, 0.07, C["red"], bv=0)
        for x in (-0.6, 0.6): lamp(x, -0.4)
        trees([(-0.85, 0.85), (0.85, 0.85), (-0.85, -0.7), (0.85, -0.7)], 0.8)
        return
    if L == 2:   # media center with broadcast mast and giant screens
        box(-0.2, 0.15, 0, 0.9, 0.6, 0.55, C["fac_glass"]); box(-0.2, -0.152, 0.2, 0.7, 0.01, 0.28, C["screen"], bv=0)
        box(0.25, 0.15, 0.2, 0.01, 0.4, 0.25, C["screen"], bv=0)
        lattice_tower(0.65, 0.6, 0, 1.4, 0.07, C["red"], 10); ball(0.65, 0.6, 1.42, 0.02, C["redlight"], seg=8)
        for k in range(3): lathe(0.65, 0.5 + k * 0.01, 0.6 + k * 0.25, [(0.0, 0), (0.06, 0.01), (0.09, 0.04)], C["white"], 16).rotation_euler = (PI / 2, 0, 0)
        trees([(-0.9, -0.7), (0.9, -0.7)], 0.8)
        return
    # cultural capital: opera house shells + museum
    box(-0.1, 0.0, 0, 1.1, 0.7, 0.12, C["limestone"])
    for k, (x, y, s, r) in enumerate([(-0.45, 0.0, 0.42, 0.0), (-0.1, 0.0, 0.5, 0.0), (0.25, 0.0, 0.38, 0.0)]):
        o = ball(x, y, 0.12, s, C["white"], 0.75, 0.55, 1.05, seg=32); o.rotation_euler = (0, -0.6, 0)
        o2 = box(x - s * 0.6, y, 0.0, s * 1.2, 0.8, s * 1.4, None, bv=0)
        md = o.modifiers.new("cut", "BOOLEAN"); md.object = o2; md.operation = "DIFFERENCE"; o2.hide_render = True
        box(x - s * 0.08, y, 0.12, 0.01, s * 0.8, s * 0.6, C["glass"], bv=0)
    box(0.55, 0.7, 0, 0.75, 0.4, 0.35, C["fac_stone"]); column_row(0.25, 0.49, 0.85, 0.49, 7, 0.3, 0.02)
    box(0.55, 0.7, 0.35, 0.78, 0.43, 0.04, C["limestone"], bv=0)
    trees([(-0.9, 0.85), (-0.5, 0.85), (0.95, -0.85)], 0.8)
    box(0, -0.85, -0.01, 2.0, 0.25, 0.02, C["water"], bv=0)

def post(L):
    if L == 1:   # wooden stockade fort with towers
        plot("dirt")
        sq = [(-0.65, -0.65), (0.65, -0.65), (0.65, 0.65), (-0.65, 0.65)]
        for i in range(4):
            a, b = sq[i], sq[(i + 1) % 4]; n = 14
            for k in range(n):
                t = k / n; cyl(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, 0, 0.03, 0.28, C["darkwood"], v=8)
                cone(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, 0.28, 0.03, 0.05, C["darkwood"], v=8)
        for (x, y) in sq:
            box(x, y, 0, 0.2, 0.2, 0.45, C["wood"]); pyramid(x, y, 0.45, 0.26, 0.26, 0.15, C["darkwood"])
        box(0, 0.2, 0, 0.5, 0.3, 0.2, C["wood"]); gable(0, 0.2, 0.2, 0.5, 0.3, 0.1, C["darkwood"])
        flag(-0.2, -0.2, 0, C["red"], 0.6); box(0, -0.66, 0, 0.18, 0.03, 0.22, C["darkwood"], bv=0)
        trees([(0.95, 0.95), (-0.95, -0.95), (0.95, -0.95)], 0.9, 1)
        return
    if L == 2:   # star fortress of stone, with cannons
        plot("grass")
        pts = []
        for k in range(10):
            a = k * PI / 5 + PI / 10; r = 0.95 if k % 2 == 0 else 0.6; pts.append((math.cos(a) * r, math.sin(a) * r))
        poly(pts, 0, 0, 0, 0.22, C["stone"], bv=0.02)
        poly([(p[0] * 0.8, p[1] * 0.8) for p in pts], 0, 0, 0.18, 0.06, C["grass2"])
        box(0, 0, 0.22, 0.45, 0.35, 0.22, C["stone"]); hip(0, 0, 0.44, 0.45, 0.35, 0.1, C["slateroof"])
        for k in range(5):
            a = k * 2 * PI / 5 + PI / 10; x, y = math.cos(a) * 0.78, math.sin(a) * 0.78
            hcyl(x, y, 0.27, 0.018, 0.18, C["black"], ang=a, v=10)
        flag(0.0, 0.0, 0.44, C["blue"], 0.5, C["white"])
        return
    # citadel: concrete bunkers, gun turrets, radar, walls
    plot("concrete")
    poly([(-1.0, -0.6), (-0.6, -1.0), (0.6, -1.0), (1.0, -0.6), (1.0, 0.6), (0.6, 1.0), (-0.6, 1.0), (-1.0, 0.6)], 0, 0, 0, 0.18, C["concrete"], bv=0.02)
    poly([(-0.85, -0.5), (-0.5, -0.85), (0.5, -0.85), (0.85, -0.5), (0.85, 0.5), (0.5, 0.85), (-0.5, 0.85), (-0.85, 0.5)], 0, 0, 0.16, 0.03, C["asphalt"])
    box(0, 0.2, 0.18, 0.6, 0.45, 0.28, C["concrete"])
    for (x, y) in [(-0.55, -0.55), (0.55, -0.55), (0.55, 0.55), (-0.55, 0.55)]:
        cyl(x, y, 0.18, 0.13, 0.08, C["concrete"], v=24); dome(x, y, 0.26, 0.1, C["olive"], 0.6, lantern=False)
        a = math.atan2(y, x); hcyl(x + math.cos(a) * 0.15, y + math.sin(a) * 0.15, 0.3, 0.015, 0.25, C["darksteel"], ang=a, v=10)
    lattice_tower(-0.25, 0.45, 0.46, 0.45, 0.04, C["steel"], 4); box(-0.25, 0.45, 0.91, 0.22, 0.04, 0.08, C["white"], rot=0.4)
    tank(0.2, -0.3, 0.19, 0.38, 0.4); tank(-0.25, -0.35, 0.19, 0.38, 0.4)
    flag(0.3, 0.2, 0.46, C["red"], 0.45)

def barracks(L):
    plot("dirt" if L == 1 else "grass")
    if L == 1:   # tents and a drill yard
        for i in range(3):
            for j in range(2):
                x, y = -0.6 + i * 0.4, 0.25 + j * 0.4
                gable(x, y, 0, 0.3, 0.22, 0.18, C["canvas"], over=0)
        box(0.25, -0.35, -0.005, 0.9, 0.5, 0.01, C["sand"], bv=0)
        for i in range(4):
            for j in range(3): cyl(-0.05 + i * 0.12, -0.45 + j * 0.1, 0, 0.015, 0.06, C["olive"], v=8); ball(-0.05 + i * 0.12, -0.45 + j * 0.1, 0.07, 0.013, C["olive"], seg=8)
        flag(0.75, -0.65, 0, C["red"], 0.6); trees([(-0.95, -0.9), (0.95, 0.9)], 0.9)
        return
    if L == 2:   # barrack blocks, watchtower, obstacle course
        for i in range(3): box(-0.6 + i * 0.4, 0.45, 0, 0.3, 0.6, 0.25, C["fac_office"]); gable(-0.6 + i * 0.4, 0.45, 0.25, 0.6, 0.3, 0.1, C["olive"], rot=PI / 2)
        box(0.2, -0.4, -0.005, 1.1, 0.6, 0.01, C["sand"], bv=0)
        for i in range(5): box(-0.15 + i * 0.16, -0.4, 0, 0.03, 0.3, 0.08 + (i % 2) * 0.06, C["wood"], bv=0)
        lattice_tower(-0.75, -0.6, 0, 0.55, 0.06, C["darkwood"], 3); box(-0.75, -0.6, 0.55, 0.16, 0.16, 0.08, C["wood"]); pyramid(-0.75, -0.6, 0.63, 0.2, 0.2, 0.08, C["darkwood"])
        fence([(-1.0, -1.0), (1.0, -1.0), (1.0, 1.0)], C["darksteel"], 0.09); flag(0.85, 0.0, 0, C["red"], 0.6)
        truck(0.5, 0.0, 0, 0.4, PI / 2)
        return
    # military academy: HQ, parade ground, armour, helipad
    box(0, 0.55, 0, 1.2, 0.45, 0.45, C["fac_stone"]); column_row(-0.3, 0.315, 0.3, 0.315, 6, 0.4, 0.022)
    box(0, 0.55, 0.45, 1.24, 0.49, 0.04, C["limestone"], bv=0); box(0, 0.55, 0.49, 0.3, 0.3, 0.25, C["limestone"]); dome(0, 0.55, 0.74, 0.12, C["copper"], 1, lantern=False)
    box(-0.15, -0.2, -0.005, 1.1, 0.7, 0.01, C["asphalt"], bv=0)
    for i in range(5):
        for j in range(4): cyl(-0.55 + i * 0.12, -0.4 + j * 0.1, 0, 0.015, 0.06, C["olive"], v=8)
    for i in range(3): tank(0.15 + i * 0.25, -0.35, 0, 0.3, PI / 2)
    cyl(0.75, 0.0, 0, 0.18, 0.01, C["dark"], v=32); torus(0.75, 0.0, 0.012, 0.14, 0.008, C["yellow"]); heli(0.75, 0.0, 0.12, 0.3, 0.3, C["camo"], "utility")
    flag(-0.85, -0.8, 0, C["red"], 0.6); flag(0.85, -0.8, 0, C["blue"], 0.6)

def airbase(L):
    plot("grass")
    if L == 1:   # grass strip, hangar, propeller plane
        box(0, -0.25, -0.004, 2.6, 0.35, 0.01, C["dirt"], rot=PI / 4, bv=0)
        o = hcyl(0.45, 0.5, 0.0, 0.3, 0.6, C["steel"], ang=PI / 2 + PI / 4, v=24); o.scale.z = 0.9
        box(-0.7, 0.55, 0, 0.18, 0.18, 0.18, C["wood"]); box(-0.7, 0.55, 0.18, 0.2, 0.2, 0.06, C["glass"])
        # biplane
        jet(-0.15, -0.15, 0.02, 0.32, -PI / 4 * 3, C["steel"])
        trees([(-0.95, -0.95), (0.95, 0.95), (-0.95, 0.95)], 0.85)
        return
    box(0, -0.3, -0.004, 2.8, 0.42, 0.01, C["asphalt"], rot=PI / 4, bv=0)
    for i in range(7):
        x, y = rot2(-1.0 + i * 0.32, 0, PI / 4); box(x, y - 0.3, 0.004, 0.14, 0.02, 0.002, C["white"], rot=PI / 4, bv=0)
    box(0.55, 0.35, -0.003, 0.9, 0.7, 0.008, C["asphalt"], rot=PI / 4, bv=0)
    hangars = 1 if L == 2 else 2
    for k in range(hangars):
        o = hcyl(0.4 + k * 0.35, 0.75 - k * 0.35, 0.0, 0.25, 0.55, C["darksteel"], ang=PI / 2 + PI / 4, v=24); o.scale.z = 0.85
    tower(-0.8, 0.2, 0.15, 0.15, 0.75, C["fac_white"]); box(-0.8, 0.2, 0.75, 0.26, 0.26, 0.12, C["glass"]); box(-0.8, 0.2, 0.87, 0.28, 0.28, 0.02, C["dark"])
    jets = [(-0.35, 0.05), (0.15, 0.3)] if L == 2 else [(-0.35, 0.05), (0.15, 0.3), (0.65, -0.05), (-0.5, 0.55)]
    for (x, y) in jets: jet(x, y, 0.02, 0.35, -PI / 4 * 3)
    if L == 3:
        jet(0.0, -0.7, 0.02, 0.5, PI / 4 * 3 - PI, stealth=True)
        cyl(-0.75, -0.6, 0, 0.12, 0.1, C["concrete"], v=24); ball(-0.75, -0.6, 0.18, 0.13, C["white"], seg=24)
        lattice_tower(0.9, -0.85, 0, 0.5, 0.04, C["steel"], 4); box(0.9, -0.85, 0.5, 0.2, 0.04, 0.07, C["white"], rot=0.5)

def silo(L):
    plot("concrete")
    poly([(-0.9, -0.5), (-0.5, -0.9), (0.9, -0.9), (0.9, 0.9), (-0.9, 0.9)], 0, 0, -0.005, 0.01, C["asphalt"])
    cyl(0, 0, 0, 0.42, 0.06, C["concrete"], v=40); cyl(0, 0, 0.06, 0.3, 0.005, C["black"], v=40)
    o = box(-0.38, 0, 0.06, 0.04, 0.62, 0.62, C["darksteel"], bv=0); o.rotation_euler[1] = -0.5
    # missile on its erector
    cyl(0, 0, 0.06, 0.1, 1.15, C["white"], v=32); cyl(0, 0, 0.25, 0.102, 0.05, C["dark"], v=32); cyl(0, 0, 0.8, 0.102, 0.03, C["dark"], v=32)
    lathe(0, 0, 1.21, [(0.1, 0), (0.09, 0.08), (0.06, 0.17), (0.0, 0.27)], C["red"], 32)
    for k in range(4):
        a = k * PI / 2 + PI / 4; poly([(0, 0), (0.12, 0), (0.12, 0.02)], math.cos(a) * 0.08, math.sin(a) * 0.08, 0.06, 0.2, C["dark"], a)
    lattice_tower(0.3, 0.15, 0.0, 1.2, 0.05, C["red"], 8)
    box(0.6, -0.5, 0, 0.35, 0.25, 0.12, C["concrete"]); box(0.6, -0.5, 0.12, 0.2, 0.15, 0.02, C["darksteel"])
    fence([(-1.0, -1.0), (1.0, -1.0), (1.0, 1.0), (-1.0, 1.0), (-1.0, -1.0)], C["darksteel"], 0.08)
    for (x, y) in [(-0.9, -0.9), (0.9, 0.9)]: lamp(x, y, 0.3)

def shield(L):
    plot("concrete")
    def launcher(x, y, ang):
        truck(x, y, 0, 0.45, ang, cargo=None)
        bx, by = rot2(-0.05, 0, ang); o = box(x + bx, y + by, 0.08, 0.22, 0.14, 0.12, C["olive"], rot=ang); o.rotation_euler[1] = -0.6
    if L == 1:
        box(-0.4, 0.35, 0, 0.35, 0.3, 0.18, C["concrete"]); o = box(-0.4, 0.35, 0.18, 0.4, 0.05, 0.35, C["darksteel"]); o.rotation_euler[0] = 0.4
        for i, (x, y) in enumerate([(0.3, 0.3), (0.55, -0.15), (0.0, -0.4), (-0.45, -0.35)]): launcher(x, y, -PI / 4 + i * 0.2)
        ball(0.6, 0.65, 0.08, 0.18, C["white"]); cyl(0.6, 0.65, 0, 0.18, 0.08, C["concrete"], v=24)
        fence([(-1.0, -1.0), (1.0, -1.0), (1.0, 1.0)], C["darksteel"], 0.08)
        return
    # phased-array radar pyramid with launchers and domes
    v = [(-0.45, -0.45, 0), (0.45, -0.45, 0), (0.45, 0.45, 0), (-0.45, 0.45, 0), (-0.2, -0.2, 0.75), (0.2, -0.2, 0.75), (0.2, 0.2, 0.75), (-0.2, 0.2, 0.75)]
    o = mesh_obj(v, [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (4, 5, 6, 7), (0, 3, 2, 1)], C["concrete"]); o.location = (-0.3, 0.3, 0)
    o = box(-0.3, 0.3 - 0.33, 0.12, 0.42, 0.02, 0.5, C["solar"], bv=0); o.rotation_euler[0] = -0.33
    o = box(-0.3 + 0.33, 0.3, 0.12, 0.02, 0.42, 0.5, C["solar"], bv=0); o.rotation_euler[1] = -0.33
    for (x, y) in [(0.6, 0.65), (-0.75, -0.55)]: cyl(x, y, 0, 0.17, 0.1, C["concrete"], v=24); ball(x, y, 0.1, 0.18, C["white"])
    for i, (x, y) in enumerate([(0.45, 0.05), (0.7, -0.35), (0.25, -0.5), (-0.2, -0.7), (0.05, -0.2)]): launcher(x, y, -PI / 4 + i * 0.15)

def farm(L):
    if L == 1:   # family farm: red barn, silo, crop rows, fences
        plot("grass")
        box(-0.55, 0.1, -0.005, 0.9, 1.6, 0.012, C["crops"], bv=0); box(0.45, -0.55, -0.005, 1.1, 0.7, 0.012, C["wheat"], bv=0)
        box(0.45, 0.45, 0, 0.45, 0.32, 0.25, C["red"]); gable(0.45, 0.45, 0.25, 0.45, 0.32, 0.16, C["dark"])
        box(0.45, 0.288, 0.0, 0.15, 0.006, 0.18, C["white"], bv=0)
        cyl(0.82, 0.6, 0, 0.09, 0.5, C["steel"], v=24); dome(0.82, 0.6, 0.5, 0.09, C["steel"], 0.7, lantern=False)
        house(0.05, 0.75, 0.22, 0.16, 0.12, 0, C["white"], C["slateroof"])
        fence([(-1.0, -0.65), (-1.0, 0.9), (-0.1, 0.9)]); fence([(-0.1, -0.95), (1.0, -0.95)])
        trees([(0.95, 0.95), (-0.1, 0.4)], 0.85)
        return
    if L == 2:   # plantation estate: manor, big fields, tractor
        plot("grass")
        box(-0.4, -0.35, -0.005, 1.4, 0.75, 0.012, C["wheat"], bv=0); box(0.55, -0.35, -0.005, 0.5, 0.75, 0.012, C["corn"], bv=0)
        box(-0.4, 0.55, 0, 0.6, 0.35, 0.3, C["fac_white"]); hip(-0.4, 0.55, 0.3, 0.6, 0.35, 0.14, C["slateroof"]); column_row(-0.62, 0.365, -0.18, 0.365, 5, 0.28, 0.015)
        box(0.45, 0.55, 0, 0.45, 0.35, 0.28, C["red"]); gable(0.45, 0.55, 0.28, 0.45, 0.35, 0.16, C["dark"])
        for x in (0.8, 0.95): cyl(x, 0.2, 0, 0.07, 0.45, C["steel"], v=20); dome(x, 0.2, 0.45, 0.07, C["steel"], 0.7, lantern=False)
        box(-0.1, -0.3, 0.01, 0.12, 0.07, 0.06, C["green"], bv=0.008); hcyl(-0.14, -0.3, 0.04, 0.04, 0.03, C["rubber"], ang=PI / 2, v=12)
        trees([(-0.95, 0.95), (0.0, 0.95), (-0.95, 0.2)], 0.85)
        return
    # agro-industrial complex: pivot irrigation, greenhouses, silo battery, combine
    plot("grass")
    for (x, y, r, m) in [(-0.5, -0.45, 0.55, "crops"), (0.45, -0.55, 0.45, "wheat")]:
        cyl(x, y, -0.005, r, 0.012, C[m], v=48); beam((x, y, 0.06), (x + r, y, 0.06), 0.008, C["steel"], 6)
        for k in range(5): cyl(x + r * k / 5, y, 0, 0.008, 0.06, C["steel"], v=6)
    for i in range(3): o = hcyl(-0.6 + i * 0.25, 0.55, 0.0, 0.11, 0.6, C["glass"], ang=PI / 2, v=24); o.scale.z = 1.2
    for i in range(4):
        x = 0.35 + (i % 2) * 0.2; y = 0.35 + (i // 2) * 0.2; cyl(x, y, 0, 0.09, 0.6, C["steel"], v=24); cone(x, y, 0.6, 0.09, 0.07, C["steel"], v=24)
    box(0.85, 0.55, 0, 0.25, 0.4, 0.75, C["darksteel"]); beam((0.45, 0.45, 0.65), (0.85, 0.55, 0.75), 0.015, C["steel"], 6)
    box(0.45, -0.1, 0.01, 0.18, 0.1, 0.09, C["green"], bv=0.01); box(0.55, -0.1, 0.02, 0.05, 0.2, 0.03, C["yellow"], bv=0)

def lumber(L):
    plot("grass")
    forest = [(-0.9, 0.9), (-0.6, 0.95), (-0.95, 0.55), (-0.7, 0.6), (0.9, 0.9), (0.6, 0.95), (0.95, 0.5), (-0.95, -0.9), (-0.6, -0.95), (0.95, -0.9)]
    trees(forest, 1.0, 1)
    def logs(x, y, n, rot=0.0):
        for k in range(n):
            for j in range(n - k):
                dx, dy = rot2(0, (j - (n - k - 1) / 2) * 0.05, rot); hcyl(x + dx, y + dy, 0.025 + k * 0.045, 0.024, 0.4, C["bark"], ang=rot, v=10)
    if L == 1:   # log cabin camp
        box(0.1, 0.3, 0, 0.4, 0.3, 0.18, C["darkwood"]); gable(0.1, 0.3, 0.18, 0.4, 0.3, 0.12, C["wood"])
        for k in range(5): hcyl(0.1, 0.15 - 0.002, 0.02 + k * 0.035, 0.016, 0.42, C["wood"], v=8)
        logs(-0.3, -0.3, 4, 0.2); logs(0.45, -0.45, 3, -0.3)
        for (x, y) in [(-0.4, 0.2), (0.6, 0.1)]: cyl(x, y, 0, 0.04, 0.03, C["bark"], v=12)
        return
    if L == 2:   # sawmill with waterwheel
        box(-0.1, 0.35, 0, 0.7, 0.45, 0.3, C["wood"]); gable(-0.1, 0.35, 0.3, 0.7, 0.45, 0.16, C["redroof"])
        box(-0.1, -0.05, -0.01, 2.0, 0.22, 0.02, C["water"], rot=0.15, bv=0)
        o = cyl(0.3, 0.1, 0.2, 0.18, 0.05, C["darkwood"], v=16); o.rotation_euler = (PI / 2, 0, 0)
        logs(-0.5, -0.5, 4, 0.0); logs(0.35, -0.55, 4, 0.0)
        for k in range(4): box(0.6, 0.0 + k * 0.08, 0, 0.3, 0.06, 0.02 * (4 - k), C["wood"], bv=0)
        crane(-0.75, -0.1, 0.45, 0.5, C["darkwood"], 0.35)
        return
    # timber works: big mill, conveyor, plank stacks, log trucks
    box(-0.15, 0.3, 0, 1.0, 0.55, 0.45, C["fac_office"]); box(-0.15, 0.3, 0.45, 1.02, 0.57, 0.03, C["darksteel"], bv=0)
    stack(0.45, 0.6, 0.85, 0.05, C["steel"])
    beam((0.25, -0.2, 0.05), (0.0, 0.05, 0.35), 0.04, C["darksteel"], 4)
    for (x, y) in [(-0.6, -0.4), (-0.3, -0.45)]: logs(x, y, 4, PI / 2)
    for i in range(3):
        for k in range(4): box(0.35 + i * 0.2, -0.45, k * 0.04, 0.15, 0.3, 0.035, C["wood"], bv=0)
    for i in range(2): truck(0.5 + i * 0.3, -0.85, 0, 0.4, 0)

def mine(L):
    if L == 1:   # adit in a hillside, rails, ore carts
        plot("dirt")
        blob(-0.3, 0.45, 0, 0.75, C["rock"], 3, 5, 1.0, 0.9, 0.7); blob(0.4, 0.6, 0, 0.45, C["rock"], 2, 7, 1.0, 1.0, 0.8)
        box(-0.2, -0.12, 0, 0.22, 0.12, 0.22, C["darkwood"]); box(-0.2, -0.18, 0.0, 0.16, 0.02, 0.17, C["black"], bv=0)
        for k in (-1, 1): beam((-0.2 + k * 0.04, -0.2, 0.006), (0.2 + k * 0.04, -0.9, 0.006), 0.006, C["steel"], 4)
        for t in (0.35, 0.65):
            x, y = -0.2 + 0.4 * t, -0.2 - 0.7 * t; box(x, y, 0.02, 0.1, 0.08, 0.06, C["rust"], rot=-1.05, bv=0.006); blob(x, y, 0.08, 0.04, C["ore"], 1, 3)
        lattice_tower(0.5, -0.3, 0, 0.45, 0.06, C["darkwood"], 3)
        for k in range(3): blob(0.6 + k * 0.1, -0.7, 0, 0.12, C["ore"], 2, k, 1, 1, 0.6)
        return
    if L == 2:   # deep mine with steel headframe
        plot("dirt")
        lattice_tower(0, 0.1, 0, 1.15, 0.12, C["red"], 9)
        o = cyl(0.0, 0.1, 1.1, 0.1, 0.03, C["darksteel"], v=20); o.rotation_euler = (PI / 2, 0, 0)
        box(0.55, 0.45, 0, 0.5, 0.35, 0.35, C["fac_brick"]); gable(0.55, 0.45, 0.35, 0.5, 0.35, 0.12, C["slateroof"])
        stack(0.85, 0.75, 0.8, 0.05)
        box(-0.55, 0.45, 0, 0.4, 0.4, 0.25, C["rust"]); beam((-0.55, 0.45, 0.25), (0.0, 0.1, 0.6), 0.02, C["darksteel"], 4)
        for k in range(4): blob(-0.6 + k * 0.25, -0.55, 0, 0.18, C["ore"] if k % 2 else C["coal"], 2, k, 1, 1, 0.55)
        truck(0.5, -0.5, 0, 0.45, 0.3)
        return
    # open-pit mining complex: stepped terraces, haul trucks, processing plant
    plot("dirt")
    prof = [(0.2, 0.0)]
    for k in range(6):
        r0 = 0.2 + k * 0.13; prof += [(r0 + 0.04, k * 0.045), (r0 + 0.13, k * 0.045)]
    prof += [(0.98, 0.27), (1.0, 0.0)]
    lathe(-0.15, -0.1, 0, prof, C["ore"], 56, sm=False)
    cyl(-0.15, -0.1, 0, 0.22, 0.01, C["water"], v=32)
    for (x, y, a) in [(-0.4, -0.25, 0.5)]: pass
    for (x, y, a) in [(-0.62, 0.32, 0.5), (0.32, 0.25, 2.0)]:
        box(x, y, 0.18, 0.2, 0.12, 0.1, C["yellow"], rot=a, bv=0.01); bx, by = rot2(-0.04, 0, a); box(x + bx, y + by, 0.28, 0.13, 0.12, 0.05, C["yellow"], rot=a, bv=0.01); blob(x + bx, y + by, 0.34, 0.05, C["ore"], 1, 2)
    box(0.75, 0.7, 0, 0.35, 0.4, 0.55, C["darksteel"]); stack(0.95, 0.95, 0.9, 0.05, C["concrete"])
    beam((0.3, 0.3, 0.02), (0.7, 0.65, 0.5), 0.03, C["dark"], 4)

def oilwell(L):
    plot("sand")
    def jack(x, y, s, rot=0.0):
        R = lambda px, py: rot2(px * s, py * s, rot)
        box(x, y, 0, 0.6 * s, 0.14 * s, 0.04 * s, C["concrete"], rot=rot)
        for side in (-1, 1):
            a, b = R(-0.05, side * 0.05), R(0.0, 0); beam((x + a[0], y + a[1], 0.04 * s), (x + b[0], y + b[1], 0.42 * s), 0.012 * s, C["darksteel"], 6)
        p0, p1 = R(-0.32, 0), R(0.3, 0); beam((x + p0[0], y + p0[1], 0.38 * s), (x + p1[0], y + p1[1], 0.46 * s), 0.03 * s, C["orange"], 6)
        h = R(0.32, 0); box(x + h[0], y + h[1], 0.32 * s, 0.06 * s, 0.1 * s, 0.2 * s, C["orange"], rot=rot, bv=0.005)
        beam((x + h[0], y + h[1], 0.32 * s), (x + h[0], y + h[1], 0.04 * s), 0.004 * s, C["dark"], 4)
        c = R(-0.27, 0); o = cyl(x + c[0], y + c[1], 0.08 * s, 0.09 * s, 0.05 * s, C["darksteel"], v=16); o.rotation_euler = (PI / 2, 0, rot)
        m = R(-0.35, 0); box(x + m[0], y + m[1], 0.04 * s, 0.1 * s, 0.12 * s, 0.08 * s, C["darksteel"], rot=rot)
    def tank_(x, y, r, h): cyl(x, y, 0, r, h, C["white"], v=32); cyl(x, y, h, r * 1.01, 0.01, C["steel"], v=32); box(x + r, y, 0, 0.01, 0.02, h, C["darksteel"], bv=0)
    if L == 1:
        jack(-0.2, 0.0, 1.3, 0.3); tank_(0.6, 0.5, 0.18, 0.3); trees([(-0.9, 0.9), (0.9, -0.9)], 0.9, 2)
        beam((-0.6, -0.4, 0.03), (0.5, 0.4, 0.03), 0.015, C["darksteel"], 8)
        return
    if L == 2:
        for (x, y, r) in [(-0.5, 0.35, 0.3), (0.3, -0.45, 0.6), (-0.45, -0.55, -0.2)]: jack(x, y, 0.95, r)
        for (x, y) in [(0.55, 0.45), (0.85, 0.15)]: tank_(x, y, 0.15, 0.3)
        lattice_tower(0.1, 0.4, 0, 0.9, 0.08, C["orange"], 7)
        beam((-0.9, 0.0, 0.03), (0.9, 0.0, 0.03), 0.015, C["darksteel"], 8)
        return
    # refinery: distillation columns, flare stack, spherical tanks
    for (x, y, h, r) in [(-0.3, 0.4, 1.2, 0.07), (-0.1, 0.45, 0.95, 0.09), (0.1, 0.35, 1.05, 0.06)]:
        cyl(x, y, 0, r, h, C["steel"], v=24); dome(x, y, h, r, C["steel"], 0.6, lantern=False)
        for k in range(int(h / 0.18)): torus(x, y, 0.15 + k * 0.18, r + 0.008, 0.006, C["darksteel"])
    lattice_tower(-0.15, 0.2, 0, 0.55, 0.14, C["darksteel"], 4)
    for (x, y) in [(0.55, 0.55), (0.85, 0.2)]: ball(x, y, 0.22, 0.17, C["white"]); [cyl(x + dx, y + dy, 0, 0.012, 0.15, C["steel"], v=6) for (dx, dy) in ((0.12, 0), (-0.12, 0), (0, 0.12), (0, -0.12))]
    cyl(-0.8, -0.6, 0, 0.025, 1.3, C["steel"], v=12); cone(-0.8, -0.6, 1.3, 0.06, 0.18, C["fire"], v=12); blob(-0.78, -0.6, 1.52, 0.08, C["smoke"], 2, 4)
    for (x, y) in [(0.2, -0.45), (0.55, -0.65)]: tank_(x, y, 0.2, 0.25)
    for k in range(3): beam((-0.9, -0.25 + k * 0.04, 0.05), (0.9, -0.25 + k * 0.04, 0.05), 0.012, C["darksteel"], 8)

def nuclear(L):
    plot("grass")
    def cooling(x, y, h=1.0, r=0.32):
        prof = [(r, 0), (r * 0.86, h * 0.3), (r * 0.68, h * 0.7), (r * 0.7, h * 0.9), (r * 0.74, h)]
        lathe(x, y, 0, prof, C["concrete"], 48); lathe(x, y, 0, [(p[0] * 0.92, p[1]) for p in prof][::-1][0:1] + [(0.0, h)], C["dark"], 48)
        for k in range(4): blob(x + k * 0.03, y, h + 0.03 + k * 0.07, r * (0.42 + k * 0.08), C["steam"], 3, k + int(x * 10), 1, 1, 0.7)
    def reactor(x, y, r=0.22):
        cyl(x, y, 0, r, 0.35, C["white"], v=40); dome(x, y, 0.35, r, C["white"], 0.9, lantern=False)
        torus(x, y, 0.3, r + 0.005, 0.01, C["red"])
    if L == 1:
        cooling(-0.35, 0.35); reactor(0.45, 0.15)
        box(0.4, -0.4, 0, 0.6, 0.3, 0.25, C["fac_office"]); box(0.4, -0.4, 0.25, 0.62, 0.32, 0.02, C["darksteel"], bv=0)
        stack(0.8, 0.6, 0.8, 0.04, C["concrete"], False)
        fence([(-1.0, -1.0), (1.0, -1.0), (1.0, 1.0)], C["darksteel"], 0.08); box(-0.4, -0.6, -0.004, 0.5, 0.4, 0.01, C["water"], bv=0)
        return
    cooling(-0.55, 0.45, 1.0, 0.3); cooling(0.15, 0.75, 1.0, 0.3)
    reactor(0.55, 0.1, 0.2); reactor(0.1, -0.15, 0.2)
    box(-0.4, -0.45, 0, 0.6, 0.3, 0.28, C["fac_office"]); box(0.6, -0.6, 0, 0.4, 0.3, 0.2, C["fac_office"])
    for k in range(3): lattice_tower(-0.95 + k * 0.0, -0.95 + k * 0.6, 0, 0.6, 0.04, C["steel"], 4)
    box(0.9, -0.1, -0.004, 0.3, 1.6, 0.01, C["water"], bv=0)

# ---------------------------------------------------------------- national wonders
def fin(L):
    plot("pave")
    road(0, -0.55, 2.25, 0.18, 0); road(-0.55, 0, 2.25, 0.18, PI / 2)
    if L == 1:
        setback(0.3, 0.35, 0.4, 0.4, [1.0, 0.35, 0.2], C["fac_glass2"], crown="spire")
        tower(-0.15, 0.6, 0.3, 0.3, 0.85, C["fac_glass"], crown="antenna"); tower(0.75, -0.1, 0.3, 0.35, 0.7, C["fac_teal"])
        tower(0.1, -0.15, 0.3, 0.25, 0.5, C["fac_stone"], crown="pyramid"); tower(-0.85, 0.55, 0.35, 0.35, 0.55, C["fac_office"])
        box(0.35, -0.85, 0, 0.12, 0.05, 0.05, C["gold"]); box(0.35, -0.85, 0, 0.16, 0.08, 0.02, C["limestone"])   # bronze bull plinth
        for (x, y, a) in [(-0.55, -0.3, PI / 2), (0.0, -0.55, 0), (0.6, -0.5, PI)]: car(x, y, a, C["dark"])
        trees([(-0.85, -0.85), (0.85, -0.85), (-0.3, -0.85)], 0.75)
        return
    # global finance center: a supertall tower with a crown, plus a cluster
    z = setback(0.25, 0.3, 0.5, 0.5, [0.8, 0.5, 0.35, 0.2, 0.12], C["fac_glass2"])
    lathe(0.25, 0.3, z, [(0.12, 0), (0.09, 0.15), (0.03, 0.4), (0.0, 0.5)], C["steel"], 24)
    for k in range(5): box(0.25, 0.3, 0.3 + k * 0.38, 0.52 - k * 0.04, 0.52 - k * 0.04, 0.02, C["gold"], bv=0)
    tower(-0.2, 0.7, 0.3, 0.3, 1.05, C["fac_gold"], crown="antenna"); tower(0.8, -0.05, 0.3, 0.35, 0.95, C["fac_glass"], crown="spire")
    tower(-0.85, 0.6, 0.3, 0.35, 0.75, C["fac_teal"]); tower(0.15, -0.2, 0.3, 0.25, 0.6, C["fac_glass"], crown="pyramid")
    trees([(-0.85, -0.85), (0.85, -0.85)], 0.75)

def silicon(L):
    plot("grass")
    if L == 1:   # low glass campus, solar fields, parking
        for (x, y, w, d) in [(-0.4, 0.4, 0.6, 0.35), (0.35, 0.5, 0.5, 0.3), (-0.3, -0.15, 0.5, 0.3)]:
            box(x, y, 0, w, d, 0.2, C["fac_glass"]); box(x, y, 0.2, w, d, 0.015, C["solar"], bv=0)
        for i in range(4): o = box(0.55 + (i % 2) * 0.25, -0.3 - (i // 2) * 0.25, 0.05, 0.2, 0.15, 0.01, C["solar"], bv=0); o.rotation_euler[0] = -0.4
        for i in range(8): car(-0.7 + i * 0.12, -0.8, PI / 2, C["white"] if i % 3 else C["red"])
        trees([(-0.9, 0.9), (0.9, 0.9), (0.0, 0.1), (-0.9, 0.0)], 0.8, 2 if False else 0)
        return
    # megacampus: ring, glass towers, data center with cooling, rooftop logo glow
    torus(-0.2, 0.15, 0.16, 0.58, 0.13, C["fac_glass"], sz=1.3)
    trees([(-0.2, 0.15), (-0.05, 0.3), (-0.35, 0.05)], 0.85)
    tower(0.75, 0.6, 0.3, 0.3, 1.0, C["fac_glass2"], crown="antenna"); tower(0.45, 0.85, 0.25, 0.25, 0.75, C["fac_teal"])
    box(0.6, -0.6, 0, 0.6, 0.45, 0.28, C["darksteel"])
    for i in range(6): cyl(0.4 + (i % 3) * 0.2, -0.5 - (i // 3) * 0.2, 0.28, 0.06, 0.05, C["steel"], v=16)
    cyl(-0.2, 0.15, 0.35, 0.12, 0.01, C["glow"], v=32)

def steel(L):
    plot("concrete")
    def furnace(x, y, h=1.0):
        lathe(x, y, 0, [(0.17, 0), (0.17, 0.2), (0.12, h * 0.75), (0.08, h)], C["rust"], 24)
        for k in range(3): torus(x, y, 0.25 + k * 0.2, 0.17 - k * 0.025, 0.012, C["darksteel"])
        beam((x, y, h), (x + 0.3, y + 0.1, h * 0.6), 0.03, C["darksteel"], 8); cyl(x + 0.3, y + 0.1, 0, 0.09, h * 0.6, C["rust"], v=16)
        smoke(x, y, h + 0.05, 1.0, 3, seed=int(x * 20))
    furnace(-0.45, 0.35, 1.05)
    box(0.3, 0.4, 0, 0.7, 0.45, 0.4, C["fac_brick"]); o = hcyl(0.3, 0.4, 0.4, 0.22, 0.7, C["darksteel"], v=24); o.scale.z = 0.35
    for x in (0.55, 0.75): stack(x, 0.75, 1.15, 0.05)
    # molten steel pouring and ladle cars
    for k in (-1, 1): beam((-1.1, -0.55 + k * 0.03, 0.008), (1.1, -0.55 + k * 0.03, 0.008), 0.006, C["steel"], 4)
    for i in range(3):
        x = -0.6 + i * 0.4; box(x, -0.55, 0.02, 0.2, 0.1, 0.05, C["dark"]); lathe(x, -0.55, 0.07, [(0.06, 0), (0.08, 0.08), (0.075, 0.1)], C["darksteel"], 16); cyl(x, -0.55, 0.16, 0.07, 0.005, C["molten"], v=16)
    if L == 2:
        furnace(-0.75, -0.1, 0.9); furnace(0.05, -0.05, 0.85)
        lathe(0.75, -0.2, 0, [(0.2, 0), (0.16, 0.3), (0.13, 0.6), (0.15, 0.7)], C["concrete"], 32); smoke_column(0.75, -0.2, 0.72, 0.5)
        crane(0.9, 0.95, 0.75, PI, C["yellow"], 0.5)
        for i in range(4): box(-0.8 + i * 0.25, -0.85, 0, 0.2, 0.15, 0.03 + i * 0.015, C["darksteel"], bv=0)
    else:
        for i in range(3): box(-0.2 + i * 0.25, -0.85, 0, 0.2, 0.15, 0.04, C["darksteel"], bv=0)

def petro(L):
    plot("sand")
    def sail(x, y, h, m):
        prof = []
        v = [(-0.2, 0, 0), (0.2, 0, 0), (0.2, 0, h), (-0.2, 0, h * 0.05)]
        n = 12
        verts, faces = [], []
        for k in range(n + 1):
            t = k / n; z = h * t; w = 0.25 * math.sin(PI * (0.15 + 0.85 * t)) * (1 - t * 0.6)
            verts += [(-0.18, -w, z), (0.18, -w * 0.2, z), (-0.18, w * 0.1, z)]
        for k in range(n):
            for a in range(3):
                b = (a + 1) % 3; faces.append((k * 3 + a, k * 3 + b, (k + 1) * 3 + b, (k + 1) * 3 + a))
        faces.append((2, 1, 0)); faces.append((n * 3, n * 3 + 1, n * 3 + 2))
        o = mesh_obj(verts, faces, m, "sail"); o.location = (x, y, 0); smooth(o); return o
    if L == 1:   # sail-shaped exchange tower beside storage tanks
        sail(0.2, 0.2, 1.4, C["fac_white"]); cyl(0.32, 0.25, 1.0, 0.1, 0.01, C["yellow"], v=24); lattice_tower(0.35, 0.3, 1.35, 0.25, 0.02, C["steel"], 2)
        for (x, y) in [(-0.55, 0.45), (-0.6, -0.1), (-0.2, -0.55)]: cyl(x, y, 0, 0.2, 0.25, C["white"], v=32); cyl(x, y, 0.25, 0.2, 0.01, C["steel"], v=32)
        trees([(0.8, -0.8), (0.9, -0.5), (0.6, -0.9)], 0.9, 2); box(0.6, -0.3, -0.004, 0.6, 0.3, 0.012, C["water"], bv=0)
        return
    # sovereign oil fund: twin gold towers joined by a sky bridge, gold dome palace
    for x in (-0.2, 0.35):
        setback(x, 0.45, 0.3, 0.3, [0.9, 0.35, 0.2], C["fac_gold"], crown="spire")
    box(0.075, 0.45, 0.7, 0.35, 0.1, 0.06, C["gold"])
    box(0.0, -0.45, 0, 0.8, 0.5, 0.25, C["limestone"]); dome(0.0, -0.45, 0.25, 0.2, C["gold"], 1.0, drum=0.06)
    for x in (-0.4, 0.4): cyl(x, -0.45, 0, 0.04, 0.6, C["limestone"], v=16); cone(x, -0.45, 0.6, 0.05, 0.12, C["gold"], v=16)
    trees([(0.85, -0.85), (-0.85, -0.85), (0.85, 0.85), (-0.85, 0.85)], 0.9, 2)

def temple(L):
    plot("sand" if L == 1 else "pave")
    if L == 1:   # terraced temple with a golden stupa and gate
        for k in range(4): box(0, 0.15, k * 0.1, 1.2 - k * 0.22, 1.2 - k * 0.22, 0.1, C["limestone"], bv=0.01)
        lathe(0, 0.15, 0.4, [(0.25, 0), (0.25, 0.05), (0.24, 0.15), (0.18, 0.28), (0.05, 0.35), (0.04, 0.5), (0.0, 0.75)], C["gold"], 40)
        for k in range(4):
            a = k * PI / 2; x, y = math.cos(a) * 0.45, 0.15 + math.sin(a) * 0.45; lathe(x, y, 0.1, [(0.06, 0), (0.05, 0.1), (0.0, 0.25)], C["gold"], 16)
        steps(0, -0.48, 0, 0.25, 0.25, 4, 0.2)
        for x in (-0.2, 0.2): box(x, -0.85, 0, 0.05, 0.05, 0.35, C["red"])
        box(0, -0.85, 0.33, 0.55, 0.07, 0.04, C["red"]); box(0, -0.85, 0.37, 0.6, 0.09, 0.02, C["dark"])
        trees([(-0.9, -0.9), (0.9, -0.9), (0.9, 0.9), (-0.9, 0.9)], 0.9, 2)
        return
    # holy city: great dome, towers, arcaded courtyard, walls
    poly([(-1.0, -1.0), (1.0, -1.0), (1.0, 1.0), (-1.0, 1.0)], 0, 0, 0, 0.14, C["stone"])
    poly([(-0.9, -0.9), (0.9, -0.9), (0.9, 0.9), (-0.9, 0.9)], 0, 0, 0.0, 0.15, C["pave"])
    box(0, 0.25, 0, 0.8, 0.7, 0.45, C["cream"]); dome(0, 0.25, 0.45, 0.33, C["gold"], 1.1, drum=0.12, dm=C["cream"])
    for (x, y) in [(-0.4, -0.1), (0.4, -0.1), (-0.4, 0.6), (0.4, 0.6)]: dome(x, y, 0.45, 0.1, C["copper"], 1.0, lantern=False)
    for (x, y) in [(-0.85, -0.85), (0.85, -0.85), (-0.85, 0.85), (0.85, 0.85)]:
        cyl(x, y, 0, 0.05, 1.05, C["cream"], v=16); torus(x, y, 0.75, 0.065, 0.015, C["cream"]); cone(x, y, 1.05, 0.06, 0.2, C["gold"], v=16)
    for k in range(7): box(-0.6 + k * 0.2, -0.75, 0, 0.12, 0.08, 0.18, C["cream"])
    box(0, -0.45, -0.005, 0.3, 0.3, 0.02, C["water"], bv=0)

def terraces(L):
    plot("grass")
    for k in range(6):   # stepped paddies climbing to the back corner
        r = 1.05 - k * 0.15; z = k * 0.07
        o = box(-0.0 + k * 0.06, 0.0 + k * 0.06, z, r * 2, r * 2, 0.07, C["soil"], bv=0.03); bevel(o, 0.08, 3)
        box(-0.0 + k * 0.06, 0.0 + k * 0.06, z + 0.07, r * 2 - 0.06, r * 2 - 0.06, 0.004, C["paddy"] if k % 2 else C["water"], bv=0)
    for (x, y) in [(-0.6, -0.6), (-0.35, -0.75), (0.65, -0.7)]:
        box(x, y, 0.07, 0.15, 0.12, 0.1, C["wood"]); hip(x, y, 0.17, 0.15, 0.12, 0.08, C["canvas"])
    if L == 2:   # granary pagoda and storehouses on top
        z0 = 6 * 0.07
        for k in range(4):
            box(0.35, 0.35, z0 + k * 0.16, 0.36 - k * 0.06, 0.36 - k * 0.06, 0.1, C["red"])
            hip(0.35, 0.35, z0 + k * 0.16 + 0.1, 0.42 - k * 0.06, 0.42 - k * 0.06, 0.06, C["slateroof"], over=0.04)
        for (x, y) in [(-0.3, 0.6), (0.65, -0.1)]: box(x, y, z0 * 0.6, 0.3, 0.2, 0.15, C["wood"]); gable(x, y, z0 * 0.6 + 0.15, 0.3, 0.2, 0.1, C["slateroof"])
    trees([(-0.95, 0.95), (0.95, -0.95)], 0.9, 2)

def reserve(L):
    plot("grass2")
    def elephant(x, y, s=1.0, a=0.0):
        ball(x, y, 0.16 * s, 0.12 * s, C["elephant"], 1.5, 1.0, 0.95, rot=a)
        hx, hy = rot2(0.17 * s, 0, a); ball(x + hx, y + hy, 0.2 * s, 0.07 * s, C["elephant"], rot=a)
        tx, ty = rot2(0.23 * s, 0, a); beam((x + tx, y + ty, 0.18 * s), (x + tx * 1.1, y + ty * 1.1, 0.04 * s), 0.016 * s, C["elephant"], 8)
        for (lx, ly) in ((0.1, 0.06), (0.1, -0.06), (-0.1, 0.06), (-0.1, -0.06)):
            px, py = rot2(lx * s, ly * s, a); cyl(x + px, y + py, 0, 0.03 * s, 0.12 * s, C["elephant"], v=10)
        for side in (-1, 1):
            ex, ey = rot2(0.15 * s, side * 0.07 * s, a); ball(x + ex, y + ey, 0.21 * s, 0.05 * s, C["elephant"], 0.3, 1.0, 1.1, seg=12, rot=a)
    def giraffe(x, y, s=1.0, a=0.0):
        ball(x, y, 0.2 * s, 0.07 * s, C["giraffe"], 1.6, 0.8, 0.8, rot=a)
        nx, ny = rot2(0.09 * s, 0, a); beam((x + nx, y + ny, 0.22 * s), (x + nx * 1.6, y + ny * 1.6, 0.52 * s), 0.018 * s, C["giraffe"], 8)
        hx, hy = rot2(0.17 * s, 0, a); ball(x + hx, y + hy, 0.53 * s, 0.03 * s, C["giraffe"], 1.6, 0.8, 0.8, seg=12, rot=a)
        for (lx, ly) in ((0.07, 0.03), (0.07, -0.03), (-0.07, 0.03), (-0.07, -0.03)):
            px, py = rot2(lx * s, ly * s, a); cyl(x + px, y + py, 0, 0.01 * s, 0.17 * s, C["giraffe"], v=6)
    trees([(-0.7, 0.6), (0.6, 0.7), (-0.2, -0.6), (0.85, -0.3), (-0.9, -0.2)], 1.1, 3)
    cyl(-0.2, 0.2, -0.005, 0.3, 0.012, C["water"], v=32)
    elephant(0.15, 0.15, 1.2, 2.5); elephant(0.35, -0.15, 0.9, 2.2)
    giraffe(-0.55, -0.3, 1.0, 0.6)
    box(0.6, -0.75, 0, 0.4, 0.25, 0.14, C["darkwood"]); hip(0.6, -0.75, 0.14, 0.4, 0.25, 0.12, C["canvas"])
    if L == 2:
        box(-0.6, 0.85, 0, 0.6, 0.25, 0.2, C["fac_glass"]); o = gable(-0.6, 0.85, 0.2, 0.6, 0.25, 0.12, C["canvas"])
        giraffe(-0.85, 0.3, 1.1, -0.5); elephant(-0.1, 0.55, 1.0, 3.2)
        truck(0.15, -0.8, 0, 0.4, 0.4, None)

def hacienda(L):
    plot("dirt")
    box(0.45, -0.3, -0.005, 0.9, 1.0, 0.012, C["agave"], bv=0)
    # courtyard house: four white wings with red tile roofs
    cx, cy, w = -0.3, 0.3, 0.75 if L == 1 else 0.95
    for (dx, dy, sx, sy) in [(0, w / 2, w, 0.16), (0, -w / 2, w, 0.16), (w / 2, 0, 0.16, w), (-w / 2, 0, 0.16, w)]:
        box(cx + dx, cy + dy, 0, sx, sy, 0.18, C["white"]); gable(cx + dx, cy + dy, 0.18, max(sx, sy), min(sx, sy), 0.07, C["redroof"], rot=0 if sx > sy else PI / 2, over=0.02)
    cyl(cx, cy, 0, 0.08, 0.04, C["stone"], v=20); cyl(cx, cy, 0.04, 0.06, 0.01, C["water"], v=20); tree(cx + 0.15, cy + 0.15, 0.7, 2)
    box(cx + 0.15, cy - w / 2 - 0.08, 0, 0.12, 0.004, 0.13, C["darkwood"], bv=0)
    box(cx - w / 2, cy - w / 2, 0, 0.15, 0.15, 0.48, C["white"]); box(cx - w / 2, cy - w / 2, 0.48, 0.17, 0.17, 0.03, C["white"]); dome(cx - w / 2, cy - w / 2, 0.51, 0.06, C["redroof"], 1.0, lantern=False)
    if L == 2:
        box(0.55, 0.65, 0, 0.35, 0.2, 0.22, C["cream"]); gable(0.55, 0.65, 0.22, 0.35, 0.2, 0.09, C["redroof"])
        box(0.55, 0.55, 0, 0.1, 0.1, 0.42, C["cream"]); pyramid(0.55, 0.55, 0.42, 0.12, 0.12, 0.12, C["redroof"])
        for i in range(6): tree(-0.9 + (i % 3) * 0.2, -0.65 - (i // 3) * 0.2, 0.7)
    trees([(0.95, 0.95), (-0.95, -0.95)], 0.9, 2)

def shipyard(L):
    plot("concrete", water=(-1.15, 1.15, -1.15, -0.5))
    def slip(x, y):
        o = box(x, y, -0.06, 0.3, 1.1, 0.06, C["concrete"], bv=0); o.rotation_euler[0] = 0.05
        poly([(0.0, 0.45), (0.1, 0.3), (0.1, -0.4), (-0.1, -0.4), (-0.1, 0.3)], x, y, 0.0, 0.18, C["rust"])
        for k in range(6): beam((x - 0.13, y - 0.4 + k * 0.15, 0), (x - 0.13, y - 0.4 + k * 0.15, 0.25), 0.006, C["darkwood"], 4); beam((x + 0.13, y - 0.4 + k * 0.15, 0), (x + 0.13, y - 0.4 + k * 0.15, 0.25), 0.006, C["darkwood"], 4)
    slip(-0.6, 0.15); slip(-0.1, 0.15)
    crane(0.4, 0.5, 0.75, PI * 0.8, C["yellow"], 0.6)
    box(0.75, 0.0, 0, 0.35, 0.6, 0.35, C["fac_brick"]); gable(0.75, 0.0, 0.35, 0.6, 0.35, 0.12, C["slateroof"], rot=PI / 2)
    if L == 2:   # dry dock with a warship and a giant gantry crane
        box(0.3, -0.75, -0.11, 1.2, 0.35, 0.02, C["concrete"], bv=0)
        ship(0.3, -0.75, -0.08, 0.6, 0.0, "destroyer")
        gantry(-0.55, -0.6, 0.9, 0.7, 0.0, C["red"]); crane(0.95, 0.85, 0.65, PI, C["yellow"], 0.45)
    else:
        ship(0.35, -0.8, -0.1, 0.55, 0.0, "cargo")

def fortress(L):
    plot("rock")
    blob(0, 0.1, -0.1, 0.95, C["rock"], 3, 11, 1.1, 1.0, 0.65 if L == 1 else 0.85)
    if L == 2: blob(0, 0.15, 0.5, 0.25, C["snow"], 2, 3, 2.0, 1.8, 0.35)
    top = 0.5 if L == 1 else 0.72
    s = 0.8 if L == 1 else 1.0
    box(0, 0.1, top, 0.55 * s, 0.45 * s, 0.25, C["stone"]); hip(0, 0.1, top + 0.25, 0.55 * s, 0.45 * s, 0.12, C["slateroof"])
    for (x, y) in [(-0.3, -0.15), (0.3, -0.15), (0.3, 0.35), (-0.3, 0.35)]:
        cyl(x * s, y * s + 0.1 - 0.1, top - 0.08, 0.08, 0.4, C["stone"], v=20); cone(x * s, y * s, top + 0.32, 0.1, 0.18, C["slateroof"], v=20)
    if L == 2:
        cyl(0.1, 0.25, top + 0.25, 0.09, 0.45, C["stone"], v=20); cone(0.1, 0.25, top + 0.7, 0.11, 0.22, C["slateroof"], v=20)
        flag(0.1, 0.25, top + 0.92, C["red"], 0.25)
    else:
        flag(0, 0.1, top + 0.37, C["red"], 0.3)
    # winding road up the mountain
    for k in range(10):
        a = k * 0.6; r = 0.85 - k * 0.05
        box(math.cos(a) * r, math.sin(a) * r + 0.1, top * k / 10 - 0.05, 0.12, 0.05, 0.02, C["dirt"], rot=a + PI / 2, bv=0)
    trees([(-0.9, -0.8), (0.9, -0.85), (-0.95, 0.2)], 0.9, 1)

def sub(x, y, z, s=1.0, ang=0.0):
    R = lambda px, py: rot2(px * s, py * s, ang)
    o = ball(x, y, z + 0.06 * s, 0.1 * s, C["black"], 6.0, 1.0, 0.8, rot=ang)
    sx_, sy_ = R(0.15, 0); box(x + sx_, y + sy_, z + 0.1 * s, 0.14 * s, 0.035 * s, 0.1 * s, C["black"], rot=ang, bv=0.01 * s)
    px, py = R(0.15, 0); box(x + px, y + py, z + 0.16 * s, 0.03 * s, 0.17 * s, 0.01 * s, C["black"], rot=ang, bv=0)
    tx, ty = R(-0.55, 0); box(x + tx, y + ty, z + 0.06 * s, 0.05 * s, 0.17 * s, 0.01 * s, C["black"], rot=ang, bv=0); box(x + tx, y + ty, z + 0.03 * s, 0.05 * s, 0.01 * s, 0.12 * s, C["black"], rot=ang, bv=0)

def housing(L):
    plot("grass" if L < 3 else "pave")
    if L == 1:   # suburb: rows of family homes, gardens and cars
        road(0, 0, 2.2, 0.14, 0.0, False); road(0, 0.62, 2.2, 0.12, 0.0, False); road(0, -0.62, 2.2, 0.12, 0.0, False)
        walls = [C["cream"], C["white"], C["sand"], C["teal"]]; roofs = [C["redroof"], C["slateroof"], C["greenroof"]]
        k = 0
        for y in (-0.33, 0.3, 0.9, -0.92):
            for x in (-0.85, -0.5, -0.15, 0.2, 0.55, 0.9):
                house(x, y, 0.2, 0.16, 0.11, 0.0, walls[k % 4], roofs[k % 3]); k += 1
        for (x, y) in [(-0.6, 0.0), (0.3, 0.0), (0.7, 0.62)]: car(x, y, 0.0)
        trees([(-0.3, -0.33), (0.4, 0.3), (-0.65, 0.9), (0.75, -0.92)], 0.7)
        return
    if L == 2:   # apartment blocks around a park
        road(0, -0.95, 2.2, 0.14, 0.0, False)
        for (x, y, h, m) in [(-0.6, -0.4, 0.45, C["fac_brick"]), (0.6, -0.4, 0.5, C["fac_office"]), (-0.6, 0.45, 0.55, C["fac_office"]), (0.6, 0.45, 0.42, C["fac_brick"])]:
            box(x, y, 0, 0.6, 0.5, h, m)
            box(x, y, h, 0.62, 0.52, 0.03, C["concrete"])
        cyl(0, 0, 0, 0.3, 0.02, C["grass2"]); cyl(0, 0, 0.02, 0.1, 0.03, C["water"])
        trees([(-0.2, 0.1), (0.2, -0.15), (0.0, 0.25), (0.15, 0.2)], 0.75)
        for i in range(4): car(-0.8 + i * 0.5, -0.95, 0.0)
        return
    # dense district: towers, a plaza and a metro station
    for (x, y, w, h, m) in [(-0.6, -0.5, 0.45, 1.05, C["fac_glass"]), (0.0, -0.55, 0.4, 0.8, C["fac_office"]), (0.6, -0.45, 0.42, 1.25, C["fac_glass2"]),
                             (-0.55, 0.45, 0.48, 0.9, C["fac_office"]), (0.55, 0.5, 0.45, 1.0, C["fac_teal"])]:
        tower(x, y, w, w, h, m)
    box(0, 0.3, 0, 0.4, 0.3, 0.06, C["concrete"]); box(0, 0.3, 0.06, 0.3, 0.04, 0.12, C["glass"]); trees([(-0.05, 0.75), (0.15, 0.85)], 0.6)

def intel(L):
    plot("concrete")
    fence([(-1.0, -1.0), (1.0, -1.0), (1.0, 1.0), (-1.0, 1.0), (-1.0, -1.0)], C["steel"], 0.09)
    if L == 1:   # discreet low building, satellite dishes and a mast
        box(-0.15, 0.1, 0, 1.0, 0.6, 0.28, C["fac_office"]); box(-0.15, 0.1, 0.28, 1.02, 0.62, 0.03, C["dark"])
        for (x, y) in [(0.6, -0.5), (0.75, 0.55)]:
            cyl(x, y, 0, 0.03, 0.18, C["steel"], v=8); o = ball(x, y, 0.25, 0.14, C["white"], 1.0, 1.0, 0.35, seg=20); o.rotation_euler = (0.6, 0, 0.4)
        lattice_tower(-0.7, -0.6, 0, 0.8, 0.06, C["steel"], 6)
        for i in range(3): car(-0.5 + i * 0.25, -0.6, 0.0, C["black"])
        return
    # headquarters: a dark glass block, radomes and an antenna farm
    box(0, 0.25, 0, 1.2, 0.7, 0.55, C["fac_glass2"]); box(0, 0.25, 0.55, 1.22, 0.72, 0.03, C["dark"])
    box(0, 0.25, 0.58, 0.4, 0.3, 0.12, C["concrete"])
    for (x, y, r) in [(-0.6, -0.55, 0.2), (0.0, -0.6, 0.16), (0.65, -0.5, 0.22)]:
        cyl(x, y, 0, r * 0.8, 0.1, C["concrete"], v=24); ball(x, y, 0.1, r, C["white"], seg=24)
    lattice_tower(0.85, 0.75, 0, 1.1, 0.07, C["steel"], 8); lattice_tower(-0.85, 0.8, 0, 0.9, 0.06, C["steel"], 7)
    flag(0.0, 0.25, 0.7, C["navy"], 0.3)

def fbi(L):
    plot("concrete")
    if L == 1:   # brick field office behind bollards, black SUVs and a flag
        box(0.0, 0.2, 0, 1.15, 0.7, 0.42, C["fac_brick"]); box(0.0, 0.2, 0.42, 1.18, 0.73, 0.04, C["dark"])
        box(0.0, -0.18, 0, 0.35, 0.08, 0.3, C["fac_glass2"]); box(0.0, -0.2, 0.3, 0.45, 0.14, 0.03, C["concrete"])
        for i in range(7): cyl(-0.6 + i * 0.2, -0.45, 0, 0.03, 0.09, C["concrete"], v=10)
        for i in range(3): car(-0.55 + i * 0.3, -0.75, 0.0, C["black"])
        flag(0.75, -0.3, 0, C["navy"], 0.6)
        lattice_tower(-0.8, 0.75, 0, 0.6, 0.05, C["steel"], 5)
        return
    # headquarters: a heavy brutalist block with an inner courtyard and deep-set windows
    for (x, y, w, d) in [(0, 0.62, 1.6, 0.36), (0, -0.42, 1.6, 0.36), (-0.62, 0.1, 0.36, 0.7), (0.62, 0.1, 0.36, 0.7)]:
        box(x, y, 0, w, d, 0.78 if y > 0.5 else 0.5, C["fac_cream"])
    box(0, 0.62, 0.78, 1.64, 0.4, 0.05, C["concrete"]); box(0, -0.42, 0.5, 1.64, 0.4, 0.05, C["concrete"])
    box(0, 0.1, 0, 0.88, 0.7, 0.03, mat("courtgrass", (0.25, 0.42, 0.22)))
    for i in range(8): box(-0.7 + i * 0.2, -0.61, 0.06, 0.1, 0.01, 0.38, C["dark"])
    box(0, -0.62, 0, 0.36, 0.04, 0.22, C["fac_glass2"])
    flag(-0.3, -0.85, 0, C["navy"], 0.55); flag(0.3, -0.85, 0, C["red"] if "red" in C else C["navy"], 0.55)
    for i in range(4): car(0.75, -0.95 + i * 0.0, 0.0, C["black"]) if i == 0 else None
    lattice_tower(0.85, 0.85, 0.78, 0.5, 0.05, C["steel"], 4)

def sea_plot():
    o = box(0, 0, -0.16, 2.3, 2.3, 0.12, C["water"], bv=0.0); bevel(o, 0.08, 4)

def turbine(x, y, z, h, s=1.0, rot=0.0):
    cyl(x, y, z, 0.035 * s, h, C["white"], v=12); box(x, y, z + h, 0.06 * s, 0.14 * s, 0.06 * s, C["white"])
    for k in range(3):
        a = rot + k * 2 * PI / 3
        o = box(x - 0.08 * s, y, z + h + 0.03 * s, 0.01, 0.035 * s, 0.5 * s, C["white"], bv=0); o.rotation_euler = (a, 0, 0)

def oilrig(L):
    sea_plot()
    if L == 1:   # jack-up platform
        for (x, y) in [(-0.4, -0.4), (0.4, -0.4), (0.4, 0.4), (-0.4, 0.4)]: cyl(x, y, -0.15, 0.05, 0.75, C["yellow"], v=12)
        box(0, 0, 0.45, 1.0, 1.0, 0.12, C["darksteel"]); box(-0.15, 0.15, 0.57, 0.45, 0.4, 0.2, C["white"])
        lattice_tower(0.25, -0.2, 0.57, 0.8, 0.12, C["red"], 8); smoke(0.45, 0.4, 0.75, 0.6, 3)
        cyl(0.45, 0.4, 0.57, 0.02, 0.2, C["steel"], v=8); cone(0.45, 0.4, 0.77, 0.05, 0.15, C["fire"], v=12)
        return
    for (x, y) in [(-0.55, -0.5), (0.55, -0.5), (0.55, 0.5), (-0.55, 0.5)]: cyl(x, y, -0.15, 0.09, 0.8, C["yellow"], v=16)
    box(0, 0, 0.5, 1.4, 1.3, 0.14, C["darksteel"]); box(-0.3, 0.3, 0.64, 0.6, 0.5, 0.3, C["white"]); box(-0.3, 0.3, 0.94, 0.62, 0.52, 0.03, C["hazard"])
    cyl(0.4, 0.45, 0.64, 0.25, 0.02, C["hazard"], v=24)   # helideck
    lattice_tower(0.35, -0.3, 0.64, 1.0, 0.16, C["red"], 9); crane(-0.6, -0.5, 0.5, PI * 0.3, C["orange"], 0.5)
    o = box(0.75, -0.6, 0.5, 0.7, 0.04, 0.04, C["steel"]); o.rotation_euler = (0, -0.5, 0.3); cone(1.05, -0.75, 0.68, 0.06, 0.2, C["fire"], v=12)
    ship(-0.7, -0.95, -0.12, 0.35, 0.3, "cargo")

def fishfarm(L):
    sea_plot()
    n = 3 if L == 1 else 6
    pts = [(-0.55, -0.45), (0.1, -0.5), (0.65, -0.35), (-0.5, 0.35), (0.15, 0.4), (0.7, 0.55)][:n]
    for (x, y) in pts:
        torus(x, y, -0.03, 0.24, 0.025, C["orange"] if L == 1 else C["yellow"]); cyl(x, y, -0.1, 0.23, 0.08, C["dark"], v=24)
        for k in range(8): a = k * PI / 4; cyl(x + math.cos(a) * 0.24, y + math.sin(a) * 0.24, -0.05, 0.012, 0.08, C["steel"], v=6)
    box(-0.1, 0.9, -0.08, 1.0, 0.15, 0.05, C["wood"]); box(0.65, 0.95, -0.03, 0.4, 0.3, 0.18, C["white"]); gable(0.65, 0.95, 0.15, 0.4, 0.3, 0.08, C["blue"])
    if L == 2: ship(-0.75, 0.0, -0.1, 0.3, 1.2, "cargo")

def windfarm(L):
    sea_plot()
    pts = [(-0.5, -0.45), (0.45, -0.2), (-0.2, 0.5)] if L == 1 else [(-0.7, -0.6), (0.0, -0.65), (0.7, -0.55), (-0.65, 0.2), (0.05, 0.15), (0.7, 0.3), (-0.3, 0.85), (0.45, 0.9)]
    for i, (x, y) in enumerate(pts):
        cyl(x, y, -0.12, 0.07, 0.12, C["yellow"], v=12); turbine(x, y, 0.0, 0.85 if L == 1 else 0.7, 1.0 if L == 1 else 0.8, i * 0.7)
    if L == 2: box(0.95, -0.95, -0.05, 0.3, 0.3, 0.2, C["darksteel"])

BUILD = {"housing": (housing, 3), "intel": (intel, 2), "fbi": (fbi, 2), "rig": (oilrig, 2), "fishfarm": (fishfarm, 2), "windfarm": (windfarm, 2), "city": (city, 3), "factory": (factory, 3), "bank": (bank, 3), "hospital": (hospital, 3), "univ": (univ, 3), "techhub": (techhub, 2), "port": (port, 3),
         "embassy": (embassy, 3), "culture": (culture, 3), "post": (post, 3), "barracks": (barracks, 3), "airbase": (airbase, 3), "silo": (silo, 1), "shield": (shield, 2),
         "farm": (farm, 3), "lumber": (lumber, 3), "mine": (mine, 3), "oilwell": (oilwell, 3), "nuclear": (nuclear, 2),
         "fin": (fin, 2), "silicon": (silicon, 2), "steel": (steel, 2), "petro": (petro, 2), "temple": (temple, 2), "terraces": (terraces, 2), "reserve": (reserve, 2),
         "hacienda": (hacienda, 2), "shipyard": (shipyard, 2), "fortress": (fortress, 2)}

# ======================================================================= UNITS (modelled facing +X)
def artillery(x, y, z, s=1.0, ang=0.0):
    tank(x, y, z, s * 0.95, ang, C["olive"])
    for o in list(bpy.context.scene.objects)[-3:]: pass
    R = lambda px, py: rot2(px * s, py * s, ang)
    bx, by = R(0.15, 0); o = hcyl(x + bx, y + by, z + 0.3 * s, 0.022 * s, 0.75 * s, C["darksteel"], ang=ang, v=12, tilt=0.35)
    tx, ty = R(-0.1, 0); box(x + tx, y + ty, z + 0.15 * s, 0.32 * s, 0.24 * s, 0.13 * s, C["olive"], rot=ang, bv=0.01 * s)

def sam(x, y, z, s=1.0, ang=0.0):
    truck(x, y, z, s, ang, cargo=None)
    R = lambda px, py: rot2(px * s, py * s, ang)
    bx, by = R(-0.12, 0); o = box(x + bx, y + by, z + 0.1 * s, 0.36 * s, 0.2 * s, 0.16 * s, C["olive"], rot=ang, bv=0.01 * s); o.rotation_euler[1] = -0.55
    for i in range(2):
        for j in range(2):
            cx, cy = R(-0.12 + 0.17, -0.05 + j * 0.1); o = cyl(x + cx, y + cy, z + 0.2 * s + i * 0.08 * s, 0.03 * s, 0.005 * s, C["dark"], v=12); o.rotation_euler = (0, PI / 2 - 0.55, ang)

def battleship(x, y, z, s=1.0, ang=0.0):
    ship(x, y, z, s * 1.15, ang, "destroyer", C["darksteel"])
    R = lambda px, py: rot2(px * s, py * s, ang)
    for px in (0.32, -0.42):
        gx, gy = R(px, 0); cyl(x + gx, y + gy, z + 0.125 * s, 0.065 * s, 0.045 * s, C["darksteel"], v=16)
        for d in (-0.02, 0.02):
            bx, by = R(px + (0.12 if px > 0 else -0.12), d); hcyl(x + bx, y + by, z + 0.15 * s, 0.008 * s, 0.2 * s, C["dark"], ang=ang, v=8)

def drone(x, y, z, s=1.0, ang=0.0):
    R = lambda px, py: rot2(px * s, py * s, ang)
    o = hcyl(x, y, z + 0.05 * s, 0.045 * s, 0.7 * s, C["jet"], ang=ang, v=16)
    nx, ny = R(0.36, 0); ball(x + nx, y + ny, z + 0.06 * s, 0.06 * s, C["jet"], 1.2, 1, 0.9, seg=16, rot=ang)
    box(x, y, z + 0.07 * s, 0.1 * s, 1.4 * s, 0.012 * s, C["jet"], rot=ang, bv=0.003)
    for side in (-1, 1):
        tx, ty = R(-0.33, side * 0.08); o = box(x + tx, y + ty, z + 0.06 * s, 0.08 * s, 0.14 * s, 0.01 * s, C["jet"], rot=ang, bv=0); o.rotation_euler[0] = side * 0.6
    px, py = R(-0.38, 0); o = cyl(x + px, y + py, z + 0.05 * s, 0.1 * s, 0.004 * s, C["dark"], v=3); o.rotation_euler = (0, PI / 2, ang)
    for side in (-1, 1):
        mx, my = R(0.05, side * 0.3); hcyl(x + mx, y + my, z + 0.03 * s, 0.012 * s, 0.18 * s, C["darksteel"], ang=ang, v=8)

def missile(x, y, z, s=1.0, ang=0.0, hyper=False):
    R = lambda px, py: rot2(px * s, py * s, ang)
    m = C["dark"] if hyper else C["white"]
    hcyl(x, y, z + 0.05 * s, 0.045 * s, 0.75 * s, m, ang=ang, v=16)
    nx, ny = R(0.5, 0)
    bpy.ops.mesh.primitive_cone_add(vertices=16, radius1=0.045 * s, radius2=0.002 * s, depth=(0.35 if hyper else 0.15) * s, location=(x + nx, y + ny, z + 0.05 * s), rotation=(0, PI / 2, ang)); put(smooth(bpy.context.object), m)
    if hyper:
        for side in (-1, 1):
            fx, fy = R(-0.25, side * 0.07); o = box(x + fx, y + fy, z + 0.05 * s, 0.2 * s, 0.1 * s, 0.006 * s, m, rot=ang, bv=0)
        tx, ty = R(-0.45, 0); cone(x + tx, y + ty, z + 0.05 * s - 0.03 * s, 0.035 * s, 0.06 * s, C["fire"], v=12).rotation_euler = (0, -PI / 2, ang)
        return
    box(x, y, z + 0.06 * s, 0.08 * s, 0.6 * s, 0.008 * s, m, rot=ang, bv=0)
    for k in range(4):
        tx, ty = R(-0.33, 0); o = box(x + tx, y + ty, z + 0.05 * s, 0.08 * s, 0.16 * s, 0.006 * s, m, rot=ang, bv=0); o.rotation_euler[0] = k * PI / 4
    fx, fy = R(-0.42, 0); blob(x + fx, y + fy, z + 0.05 * s, 0.05 * s, C["fire"], 1, 2, 1.6, 0.8, 0.8)
    for k in range(4): blob(x + fx - (k + 1) * 0.12 * s * math.cos(ang), y + fy - (k + 1) * 0.12 * s * math.sin(ang), z + 0.05 * s, (0.05 + k * 0.025) * s, C["smoke"], 1, k)

def landing(x, y, z, s=1.0, ang=0.0):
    R = lambda px, py: rot2(px * s, py * s, ang)
    poly([(0.4, -0.15), (0.45, -0.12), (0.45, 0.12), (0.4, 0.15), (-0.4, 0.15), (-0.42, 0.1), (-0.42, -0.1), (-0.4, -0.15)], x, y, z, 0.1 * s, C["navy"], ang, s, bv=0.008)
    poly([(0.36, -0.12), (0.36, 0.12), (-0.3, 0.12), (-0.3, -0.12)], x, y, z + 0.1 * s, 0.002 * s, C["deck"], ang, s)
    bx, by = R(-0.33, 0); box(x + bx, y + by, z + 0.1 * s, 0.1 * s, 0.24 * s, 0.12 * s, C["navy"], rot=ang); box(x + bx, y + by, z + 0.2 * s, 0.11 * s, 0.25 * s, 0.025 * s, C["glassDark"], rot=ang, bv=0)
    rx, ry = R(0.45, 0); o = box(x + rx, y + ry, z + 0.1 * s, 0.02 * s, 0.28 * s, 0.12 * s, C["navy"], rot=ang); o.rotation_euler[1] = 0.3
    for i in range(2):
        tx, ty = R(-0.05 + i * 0.22, 0); tank(x + tx, y + ty, z + 0.1 * s, 0.26 * s, ang)

UNITS = {"truck": lambda: truck(0, 0, 0, 2.2), "tank": lambda: tank(0, 0, 0, 2.3), "destroyer": lambda: ship(0, 0, 0, 1.25), "carrier": lambda: ship(0, 0, 0, 1.15, kind="carrier"),
         "heli": lambda: heli(0, 0, 0.3, 1.25), "fighter": lambda: jet(0, 0, 0.2, 1.6), "bomber": lambda: jet(0, 0, 0.2, 1.5, stealth=True),
         "artillery": lambda: artillery(0, 0, 0, 2.2), "sam": lambda: sam(0, 0, 0, 2.2), "sub": lambda: sub(0, 0, 0, 2.1), "battleship": lambda: battleship(0, 0, 0, 1.15),
         "drone": lambda: drone(0, 0, 0.2, 2.0), "missile": lambda: missile(0, 0, 0.2, 2.3), "landing": lambda: landing(0, 0, 0, 2.2), "blackhawk": lambda: heli(0, 0, 0.3, 1.2, 0.0, C["dark"], "utility"),
         "hyper": lambda: missile(0, 0, 0.2, 2.3, hyper=True)}

# ======================================================================= RESOURCE ICONS
def res_grain():
    for k in range(18):
        a = k * 0.7; r = 0.06 * (k % 3); x, y = math.cos(a) * r, math.sin(a) * r; tilt = 0.12 * (k % 3)
        beam((x * 0.3, y * 0.3, 0), (x * 2 + math.cos(a) * tilt, y * 2 + math.sin(a) * tilt, 1.0), 0.02, C["wheat"], 6)
        ball(x * 2 + math.cos(a) * tilt, y * 2 + math.sin(a) * tilt, 1.12, 0.07, C["gold"], 0.8, 0.8, 2.2, seg=12)
    torus(0, 0, 0.4, 0.09, 0.025, C["wood"])
def res_timber():
    for k in range(3):
        for j in range(3 - k):
            hcyl(0, (j - (2 - k) / 2) * 0.32, 0.16 + k * 0.28, 0.15, 1.1, C["bark"], ang=0.4, v=20)
            x, y = rot2(0.55, (j - (2 - k) / 2) * 0.32, 0.4); o = cyl(x, y, 0.16 + k * 0.28, 0.14, 0.01, C["wood"], v=20); o.rotation_euler = (0, PI / 2, 0.4); o.location.z = 0.16 + k * 0.28
def res_iron():
    for (x, y, z) in [(-0.18, 0, 0), (0.18, 0, 0), (0, 0, 0.17)]:
        o = poly([(-0.3, -0.13), (0.3, -0.13), (0.3, 0.13), (-0.3, 0.13)], x, y, z, 0.17, C["darksteel"], 0.4, 1.0, bv=0.02)
def res_coal():
    for k, (x, y, z, r) in enumerate([(0, 0, 0.2, 0.3), (0.3, -0.1, 0.12, 0.2), (-0.28, 0.05, 0.12, 0.22), (0.05, 0.25, 0.4, 0.18), (0.1, -0.25, 0.1, 0.16)]):
        blob(x, y, z, r, C["coal"], 1, k)
def res_oil():
    cyl(0, 0, 0, 0.32, 0.9, C["blue"], v=40, bv=0.02)
    for z in (0.2, 0.45, 0.7): torus(0, 0, z, 0.325, 0.02, C["darksteel"])
    cyl(0.12, 0.1, 0.9, 0.05, 0.03, C["darksteel"], v=16); ball(-0.3, -0.25, 0.08, 0.1, C["black"], 1.2, 1.2, 0.3)
def res_gold():
    for (x, y, z) in [(-0.2, 0, 0), (0.2, 0, 0), (0, 0, 0.16)]:
        poly([(-0.28, -0.12), (0.28, -0.12), (0.28, 0.12), (-0.28, 0.12)], x, y, z, 0.15, C["gold"], 0.4, 1.0, bv=0.03)
    for k in range(3): cyl(0.4, -0.35, k * 0.04, 0.12, 0.035, C["gold"], v=32)
def res_uranium():
    cyl(0, 0, 0, 0.3, 0.8, C["hazard"], v=40, bv=0.02)
    for z in (0.15, 0.65): torus(0, 0, z, 0.305, 0.02, C["dark"])
    for k in range(3):
        a = k * 2 * PI / 3 + PI / 2; o = cyl(math.cos(a) * 0.15, math.sin(a) * 0.15 - 0.3, 0.42, 0.07, 0.01, C["dark"], v=3)
    cyl(0, 0, 0.8, 0.12, 0.12, C["uranium"], v=24)
def res_rare():
    for k, (x, y, h, r, t) in enumerate([(0, 0, 0.9, 0.12, 0), (0.15, 0.05, 0.6, 0.09, 0.3), (-0.15, 0.05, 0.65, 0.09, -0.3), (0.05, -0.15, 0.5, 0.08, 0.25), (-0.05, 0.18, 0.45, 0.07, -0.25)]):
        o = lathe(x, y, 0, [(r, 0), (r, h * 0.8), (0.0, h)], C["crystal"], 6, sm=False); o.rotation_euler = (t, t * 0.5, k)
    blob(0, 0, 0, 0.28, C["rock"], 2, 4, 1.2, 1.2, 0.35)
def res_spices():
    for k, (x, y, col) in enumerate([(-0.28, -0.1, (0.85, 0.35, 0.08)), (0.25, -0.15, (0.75, 0.12, 0.08)), (0.0, 0.25, (0.95, 0.75, 0.15))]):
        m = mat("spice%d" % k, col, rough=0.9); sack = mat("sack", (0.72, 0.6, 0.42), rough=0.95)
        lathe(x, y, 0, [(0.18, 0), (0.22, 0.12), (0.22, 0.32), (0.2, 0.38), (0.0, 0.38)], sack, 28)
        lathe(x, y, 0.36, [(0.19, 0), (0.12, 0.1), (0.0, 0.14)], m, 28)
    for k in range(9):
        a = k * 0.7; ball(0.42 + math.cos(a) * 0.08, 0.3 + math.sin(a) * 0.08, 0.04, 0.035, mat("pepper", (0.12, 0.08, 0.06), rough=0.8), seg=10)
def res_fish():
    scale = mat("fishscale", (0.55, 0.68, 0.78), metal=0.6, rough=0.35); fin = mat("fin", (0.3, 0.45, 0.6), rough=0.5)
    poly([(-0.62, -0.5), (0.62, -0.5), (0.62, 0.55), (-0.62, 0.55)], 0, 0, -0.02, 0.06, mat("ice", (0.82, 0.9, 0.96), rough=0.25), bv=0.02)
    for k, (x, y, z, a, sc) in enumerate([(-0.08, -0.18, 0.16, 0.25, 1.0), (0.18, 0.26, 0.14, -0.5, 0.8)]):
        o = ball(x, y, z, 0.2 * sc, scale, 2.0, 0.75, 0.8, seg=28); o.rotation_euler = (0, 0, a)
        tx, ty = x - math.cos(a) * 0.38 * sc, y - math.sin(a) * 0.38 * sc
        poly([(0.05, 0), (-0.2, 0.17), (-0.2, -0.17)], tx, ty, z - 0.02 * sc, 0.04, fin, a, sc, bv=0.01)
        poly([(0.12, 0), (-0.12, 0.0), (0, 0.001)], x, y, z + 0.14 * sc, 0.1, fin, a, sc)
        ball(x + math.cos(a) * 0.3 * sc - math.sin(a) * 0.06, y + math.sin(a) * 0.3 * sc + math.cos(a) * 0.06 * 0, z + 0.05, 0.03, mat("eye", (0.02, 0.02, 0.02), rough=0.2), seg=10)
def res_cotton():
    stem = mat("stem", (0.35, 0.25, 0.15), rough=0.8); boll = mat("boll", (0.97, 0.97, 0.95), rough=1.0)
    for k, (x, y, h) in enumerate([(0, 0, 0.75), (0.28, -0.15, 0.5), (-0.25, 0.12, 0.55)]):
        beam((x, y, 0), (x, y, h), 0.04, stem, 6)
        for j in range(5): a = j * 1.26; blob(x + math.cos(a) * 0.1, y + math.sin(a) * 0.1, h + 0.05, 0.13, boll, 2, k * 7 + j)
        for j in range(4): a = j * PI / 2 + 0.4; o = cone(x + math.cos(a) * 0.08, y + math.sin(a) * 0.08, h - 0.08, 0.05, 0.1, mat("leafc", (0.25, 0.4, 0.15)), v=3)
def res_copper():
    cu = mat("cuore", (0.78, 0.42, 0.22), metal=1.0, rough=0.3); ver = mat("verdigris", (0.3, 0.65, 0.55), rough=0.8)
    for (x, y, z) in [(-0.2, 0, 0), (0.2, 0, 0), (0, 0, 0.16)]:
        poly([(-0.28, -0.12), (0.28, -0.12), (0.26, 0.12), (-0.26, 0.12)], x, y, z, 0.15, cu, 0.4, 1.0, bv=0.03)
    blob(0.38, -0.32, 0.08, 0.16, ver, 2, 3, 1.2, 1.0, 0.7); blob(-0.4, 0.3, 0.06, 0.12, cu, 2, 5)
def res_rubber():
    bark = mat("rbark", (0.5, 0.42, 0.32), rough=0.9); latex = mat("latex", (0.96, 0.94, 0.86), rough=0.3)
    cyl(0, 0.1, 0, 0.14, 1.0, bark, v=24)
    for k in range(5): torus(0, 0.1, 0.3 + k * 0.06, 0.145, 0.008, mat("cut", (0.85, 0.82, 0.7)))
    cyl(0.17, -0.05, 0.22, 0.09, 0.12, mat("cup", (0.45, 0.3, 0.2), rough=0.7), v=24); cyl(0.17, -0.05, 0.31, 0.08, 0.02, latex, v=24)
    for k, (x, y) in enumerate([(-0.3, -0.3), (0.35, -0.3), (0.05, -0.42)]):
        torus(x, y, 0.07, 0.11, 0.06, mat("tyre", (0.08, 0.08, 0.09), rough=0.6))
    for k in range(6): a = k * 1.05; cone(math.cos(a) * 0.3, 0.1 + math.sin(a) * 0.3, 1.0, 0.18, 0.08, mat("rleaf", (0.18, 0.45, 0.2)), v=3)
def res_silver():
    ag = mat("silverm", (0.85, 0.87, 0.9), metal=1.0, rough=0.18)
    for (x, y, z) in [(-0.2, 0, 0), (0.2, 0, 0), (0, 0, 0.16)]:
        poly([(-0.28, -0.12), (0.28, -0.12), (0.28, 0.12), (-0.28, 0.12)], x, y, z, 0.15, ag, 0.4, 1.0, bv=0.03)
    for k in range(4): cyl(0.42, -0.3, k * 0.045, 0.13, 0.04, ag, v=36)
def res_diamonds():
    gem = mat("diamond", (0.82, 0.95, 1.0), rough=0.02, alpha=0.75, coat=1.0); rock = mat("kimber", (0.25, 0.27, 0.3), rough=0.9)
    o = lathe(0, 0, 0.05, [(0.0, 0), (0.42, 0.42), (0.3, 0.56), (0.0, 0.56)], gem, 8, sm=False)
    o = lathe(0.45, -0.25, 0.0, [(0.0, 0), (0.18, 0.18), (0.13, 0.24), (0.0, 0.24)], gem, 8, sm=False)
    blob(-0.4, 0.25, 0.0, 0.2, rock, 2, 6, 1.2, 1.1, 0.6)
def res_gas():
    tank = mat("gastank", (0.92, 0.92, 0.9), metal=0.3, rough=0.35)
    ball(0, 0.05, 0.42, 0.36, tank, seg=32)
    for k in range(4): a = k * PI / 2 + PI / 4; beam((math.cos(a) * 0.3, 0.05 + math.sin(a) * 0.3, 0), (math.cos(a) * 0.26, 0.05 + math.sin(a) * 0.26, 0.4), 0.025, mat("legs", (0.3, 0.3, 0.32), metal=0.8), 6)
    cyl(0.4, -0.3, 0, 0.04, 0.5, mat("pipe", (0.85, 0.65, 0.1), metal=0.5, rough=0.4), v=12)
    cone(0.4, -0.3, 0.5, 0.11, 0.34, mat("flame", (0.3, 0.55, 1.0), emit=(0.35, 0.6, 1.0), estr=12.0), v=16)
    torus(0, 0.05, 0.42, 0.362, 0.03, mat("gasband", (0.25, 0.45, 0.85), rough=0.4))
def res_lithium():
    cell = mat("cellbody", (0.2, 0.75, 0.5), rough=0.35, coat=0.6); cap = mat("cellcap", (0.8, 0.8, 0.82), metal=1.0, rough=0.25)
    for k, (x, y) in enumerate([(-0.17, 0), (0.17, 0)]):
        cyl(x, y, 0, 0.15, 0.7, cell, v=32, bv=0.01); cyl(x, y, 0.7, 0.15, 0.03, cap, v=32); cyl(x, y, 0.73, 0.06, 0.04, cap, v=24)
        box(x, y - 0.151, 0.35, 0.08, 0.005, 0.14, mat("bolt", (0.98, 0.95, 0.3), emit=(0.98, 0.9, 0.2), estr=1.5))
    blob(0.42, -0.35, 0.0, 0.14, mat("lisalt", (0.92, 0.94, 0.96), rough=0.6), 2, 9, 1.3, 1.0, 0.5)
def res_marble():
    mb = noisy("marble", (0.82, 0.8, 0.78), var=0.3, scale=5.0, rough=0.3, bump=0.05)
    box(0, 0, 0, 0.75, 0.5, 0.42, mb, bv=0.03); box(0.12, 0.05, 0.42, 0.42, 0.34, 0.3, mb, bv=0.03)
    cyl(-0.45, -0.32, 0, 0.08, 0.6, mb, v=16)
RESICONS = {"grain": res_grain, "timber": res_timber, "iron": res_iron, "coal": res_coal, "oil": res_oil, "gold": res_gold, "uranium": res_uranium, "rare": res_rare,
            "spices": res_spices, "fish": res_fish, "cotton": res_cotton, "copper": res_copper, "rubber": res_rubber, "silver": res_silver, "diamonds": res_diamonds, "gas": res_gas, "lithium": res_lithium, "marble": res_marble}

# ======================================================================= render
def setup_scene(res=512):
    sc = bpy.context.scene
    for eng in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE", "BLENDER_WORKBENCH"):
        try: sc.render.engine = eng; break
        except Exception: pass
    for attr, val in (("view_transform", "Standard"), ("look", "Medium High Contrast")):
        try: setattr(sc.view_settings, attr, val)
        except Exception:
            try: setattr(sc.view_settings, attr, "Standard" if attr == "view_transform" else "None")
            except Exception: pass
    try: sc.view_settings.exposure = -0.15
    except Exception: pass
    sc.render.film_transparent = True
    sc.render.resolution_x = res; sc.render.resolution_y = res; sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = "PNG"; sc.render.image_settings.color_mode = "RGBA"
    e = sc.eevee
    for attr, val in (("taa_render_samples", 64), ("use_gtao", True), ("gtao_distance", 0.4), ("use_soft_shadows", True), ("use_raytracing", True), ("use_shadows", True),
                      ("shadow_ray_count", 2), ("shadow_step_count", 8), ("use_fast_gi", True), ("fast_gi_method", "GLOBAL_ILLUMINATION")):
        try: setattr(e, attr, val)
        except Exception: pass
    try: sc.render.filter_size = 1.2
    except Exception: pass

def rig(top=False, scale=3.7, target=0.55):
    cd = bpy.data.cameras.new("cam"); cd.type = "ORTHO"; cd.ortho_scale = scale; cd.clip_end = 100
    cam = link(bpy.data.objects.new("cam", cd))
    if top: cam.location = Vector((0, 0, 12)); cam.rotation_euler = (0, 0, 0)
    else: cam.location = Vector((6, -6, 5.2)); cam.rotation_euler = (Vector((0, 0, target)) - cam.location).to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.camera = cam
    for name, energy, rot, ang in (("sun", 3.6, (48, 8, -35), 2.5), ("fill", 0.6, (65, 0, 150), 10.0), ("rim", 0.9, (70, 0, 60), 5.0)):
        ld = bpy.data.lights.new(name, "SUN"); ld.energy = energy
        try: ld.angle = math.radians(ang)
        except Exception: pass
        if name != "sun":
            try: ld.use_shadow = False
            except Exception: pass
        else: ld.color = (1.0, 0.96, 0.9)
        lo = link(bpy.data.objects.new(name, ld)); lo.rotation_euler = tuple(math.radians(a) for a in rot)
    w = bpy.context.scene.world or bpy.data.worlds.new("world"); bpy.context.scene.world = w; w.use_nodes = True
    nt = w.node_tree; bg = nt.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.55, 0.65, 0.8, 1); bg.inputs[1].default_value = 0.55

def shoot(path):
    bpy.context.scene.render.filepath = path
    bpy.ops.render.render(write_still=True)

def run():
    random.seed(4)
    build_mats(); setup_scene(512); done = []
    def want(n): return ONLY is None or n in ONLY
    for name, (fn, levels) in BUILD.items():
        for L in range(1, levels + 1):
            key = "%s_%d" % (name, L)
            if not want(key) and not want(name): continue
            clear(); random.seed(hash(key) & 0xffff); fn(L); rig(); shoot(os.path.join(OUT, key + ".png")); done.append(key)
            print("WE4", key, flush=True)
    for name, fn in UNITS.items():
        if not want("unit_" + name) and not want("units"): continue
        clear(); fn(); rig(top=False, scale=2.6, target=0.2); shoot(os.path.join(OUT, "unit_%s.png" % name))
        clear(); fn(); rig(top=True, scale=2.7); shoot(os.path.join(OUT, "unit_%s_top.png" % name)); done.append("unit_" + name)
    for name, fn in RESICONS.items():
        if not want("res_" + name) and not want("res"): continue
        clear(); fn(); rig(top=False, scale=1.75, target=0.45); shoot(os.path.join(OUT, "res_%s.png" % name)); done.append("res_" + name)
    with open(os.path.join(OUT, "done.txt"), "w") as f: f.write(" ".join(done))
    print("WORLD ENGINE v4: rendered", len(done))

run()
