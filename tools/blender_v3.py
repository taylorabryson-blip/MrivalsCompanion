# World Engine v2: every building at each upgrade level, plus military units.
# Output: Documents/WorldEngine3D/v2/<type>_<level>.png, unit_<name>_top.png (map, top-down), unit_<name>.png (3/4 view), and .glb models.
import bpy, os, math
from mathutils import Vector

OUT = os.path.join(os.path.expanduser("~"), "Documents", "WorldEngine3D", "v2")
os.makedirs(OUT, exist_ok=True)
PI = math.pi

def clear():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete()
    for block in (bpy.data.meshes, bpy.data.lights, bpy.data.cameras):
        for b in list(block):
            if b.users == 0:
                block.remove(b)

MATS = {}
def mat(name, rgb, metal=0.0, rough=0.6, emit=None):
    if name in MATS:
        return MATS[name]
    m = bpy.data.materials.new(name)
    try: m.use_nodes = True
    except Exception: pass
    b = m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (*rgb, 1)
    b.inputs["Metallic"].default_value = metal
    b.inputs["Roughness"].default_value = rough
    if emit:
        for key in ("Emission Color", "Emission"):
            if key in b.inputs:
                b.inputs[key].default_value = (*emit, 1)
                break
        if "Emission Strength" in b.inputs:
            b.inputs["Emission Strength"].default_value = 3.0
    m.diffuse_color = (*rgb, 1)
    MATS[name] = m
    return m

def put(o, m):
    o.data.materials.append(m)
    return o

def box(x, y, z, sx, sy, sz, m, rot=0.0):
    bpy.ops.mesh.primitive_cube_add(size=1, location=(x, y, z + sz / 2))
    o = bpy.context.object; o.scale = (sx, sy, sz); o.rotation_euler[2] = rot
    return put(o, m)

def cyl(x, y, z, r, h, m, v=32):
    bpy.ops.mesh.primitive_cylinder_add(vertices=v, radius=r, depth=h, location=(x, y, z + h / 2))
    return put(bpy.context.object, m)

def hcyl(x, y, z, r, length, m, ang=0.0, v=24):
    # horizontal cylinder along direction ang (radians from +X)
    bpy.ops.mesh.primitive_cylinder_add(vertices=v, radius=r, depth=length, location=(x, y, z), rotation=(0, PI / 2, ang))
    return put(bpy.context.object, m)

def cone(x, y, z, r, h, m, v=32, r2=0.0):
    bpy.ops.mesh.primitive_cone_add(vertices=v, radius1=r, radius2=r2, depth=h, location=(x, y, z + h / 2))
    return put(bpy.context.object, m)

def ball(x, y, z, r, m, sz=1.0):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r, location=(x, y, z), segments=24, ring_count=12)
    o = bpy.context.object; bpy.ops.object.shade_smooth(); o.scale.z = sz
    return put(o, m)

def poly(pts, x, y, z, h, m, ang=0.0, s=1.0):
    ca, sa = math.cos(ang), math.sin(ang); n = len(pts)
    P2 = [(x + (px * ca - py * sa) * s, y + (px * sa + py * ca) * s) for (px, py) in pts]
    verts = [(a, b, z) for (a, b) in P2] + [(a, b, z + h * s) for (a, b) in P2]
    faces = [list(range(n))[::-1], list(range(n, 2 * n))] + [[i, (i + 1) % n, n + (i + 1) % n, n + i] for i in range(n)]
    me = bpy.data.meshes.new("poly"); me.from_pydata(verts, [], faces); me.update()
    o = bpy.data.objects.new("poly", me); bpy.context.scene.collection.objects.link(o)
    return put(o, m)

def roof(x, y, z, length, width, h, m, along_x=True):
    bpy.ops.mesh.primitive_cylinder_add(vertices=3, radius=1, depth=length, location=(x, y, z + h * 0.5))
    o = bpy.context.object
    if along_x:
        o.rotation_euler = (0, PI / 2, 0); o.scale = (h, width / 1.732, 1)
    else:
        o.rotation_euler = (PI / 2, 0, 0); o.scale = (width / 1.732, h, 1)
    return put(o, m)

C = {k: mat(k, *v) if isinstance(v[0], tuple) else mat(k, v) for k, v in {
    "concrete": (0.62, 0.62, 0.6), "white": (0.9, 0.9, 0.87), "brick": (0.62, 0.3, 0.22), "slate": (0.3, 0.32, 0.36),
    "dark": (0.15, 0.16, 0.18), "red": (0.8, 0.12, 0.12), "blue": (0.15, 0.35, 0.8), "wood": (0.45, 0.32, 0.2),
    "smoke": (0.55, 0.55, 0.55), "sand": (0.7, 0.62, 0.45), "stone": (0.55, 0.5, 0.42), "olive": (0.32, 0.36, 0.22),
    "yellow": (0.95, 0.8, 0.2), "tarmac": (0.18, 0.18, 0.2), "lawn": (0.3, 0.5, 0.28), "dirt": (0.5, 0.44, 0.32),
    "navy": (0.38, 0.42, 0.48), "deck": (0.3, 0.32, 0.34), "camo": (0.36, 0.4, 0.26), "jet": (0.48, 0.52, 0.56), "stealth": (0.12, 0.13, 0.15),
}.items()}
C["glass"] = mat("glass", (0.25, 0.5, 0.75), metal=0.6, rough=0.15)
C["glassDark"] = mat("glassDark", (0.12, 0.25, 0.42), metal=0.7, rough=0.1)
C["gold"] = mat("gold", (0.85, 0.65, 0.2), metal=0.9, rough=0.3)
C["steel"] = mat("steel", (0.55, 0.58, 0.62), metal=0.8, rough=0.35)
C["water"] = mat("water", (0.1, 0.35, 0.55), metal=0.2, rough=0.1)
C["glow"] = mat("glow", (0.4, 0.8, 1.0), emit=(0.4, 0.8, 1.0))
C["canopy"] = mat("canopy", (0.2, 0.45, 0.6), metal=0.5, rough=0.1)

def base(m):
    return cyl(0, 0, -0.08, 1.45, 0.08, m, v=48)

def flag(x, y, z, m, h=0.8):
    cyl(x, y, z, 0.02, h, C["steel"], v=8); box(x + 0.15, y, z + h - 0.25, 0.3, 0.02, 0.2, m)

def tower(x, y, w, d, h, m, top=None):
    box(x, y, 0, w, d, h, m)
    if top: box(x, y, h, w * 0.7, d * 0.7, 0.12, top)

# ---------------- small units used as props and as standalone renders ----------------
def tank(x, y, z, s=1.0, ang=0.0, m=None):
    m = m or C["camo"]; ca, sa = math.cos(ang), math.sin(ang)
    box(x, y, z, 0.62 * s, 0.36 * s, 0.13 * s, C["dark"], rot=ang)
    box(x, y, z + 0.1 * s, 0.56 * s, 0.32 * s, 0.1 * s, m, rot=ang)
    cyl(x - 0.04 * s * ca, y - 0.04 * s * sa, z + 0.2 * s, 0.12 * s, 0.09 * s, m, v=16)
    hcyl(x + 0.2 * s * ca, y + 0.2 * s * sa, z + 0.25 * s, 0.025 * s, 0.42 * s, C["dark"], ang=ang, v=8)

def ship(x, y, z, s=1.0, ang=0.0, hull=None, kind="destroyer"):
    hull = hull or C["navy"]; ca, sa = math.cos(ang), math.sin(ang)
    L = 1.6 * s if kind == "destroyer" else 2.0 * s
    box(x, y, z, L, 0.3 * s if kind == "destroyer" else 0.5 * s, 0.14 * s, hull, rot=ang)
    bpy.ops.mesh.primitive_cylinder_add(vertices=3, radius=0.17 * s if kind == "destroyer" else 0.27 * s, depth=0.14 * s, location=(x + (L / 2) * ca, y + (L / 2) * sa, z + 0.07 * s), rotation=(0, 0, ang))
    put(bpy.context.object, hull)
    if kind == "destroyer":
        box(x - 0.1 * s * ca, y - 0.1 * s * sa, z + 0.14 * s, 0.4 * s, 0.2 * s, 0.18 * s, C["white"], rot=ang)
        box(x - 0.12 * s * ca, y - 0.12 * s * sa, z + 0.32 * s, 0.14 * s, 0.12 * s, 0.14 * s, C["navy"], rot=ang)
        cyl(x + 0.42 * s * ca, y + 0.42 * s * sa, z + 0.14 * s, 0.07 * s, 0.06 * s, C["deck"], v=12)
        hcyl(x + 0.52 * s * ca, y + 0.52 * s * sa, z + 0.2 * s, 0.015 * s, 0.22 * s, C["dark"], ang=ang, v=6)
        cyl(x - 0.45 * s * ca, y - 0.45 * s * sa, z + 0.14 * s, 0.06 * s, 0.06 * s, C["deck"], v=12)
        cyl(x - 0.25 * s * ca, y - 0.25 * s * sa, z + 0.32 * s, 0.01 * s, 0.3 * s, C["steel"], v=6)
    else:
        box(x, y, z + 0.14 * s, L * 1.05, 0.62 * s, 0.03 * s, C["deck"], rot=ang)
        box(x - 0.1 * s * ca + 0.24 * s * sa, y - 0.1 * s * sa - 0.24 * s * ca, z + 0.17 * s, 0.34 * s, 0.1 * s, 0.3 * s, C["navy"], rot=ang)
        for k in range(3):
            jet(x + (0.45 - k * 0.38) * s * ca - 0.08 * s * sa, y + (0.45 - k * 0.38) * s * sa + 0.08 * s * ca, z + 0.2 * s, 0.32 * s, ang)

def jet(x, y, z, s=1.0, ang=0.0, m=None, stealth=False):
    m = m or (C["stealth"] if stealth else C["jet"]); ca, sa = math.cos(ang), math.sin(ang)
    if stealth:
        poly([(0.55, 0), (-0.3, 1.0), (-0.45, 0.85), (-0.28, 0.55), (-0.45, 0.3), (-0.3, 0), (-0.45, -0.3), (-0.28, -0.55), (-0.45, -0.85), (-0.3, -1.0)], x, y, z, 0.07, m, ang, s)
        ball(x + 0.12 * s * ca, y + 0.12 * s * sa, z + 0.07 * s, 0.16 * s, m, sz=0.45)
        box(x + 0.2 * s * ca, y + 0.2 * s * sa, z + 0.1 * s, 0.16 * s, 0.14 * s, 0.03 * s, C["canopy"], rot=ang)
        return
    hcyl(x, y, z + 0.06 * s, 0.075 * s, 1.0 * s, m, ang=ang, v=12)
    bpy.ops.mesh.primitive_cone_add(vertices=12, radius1=0.075 * s, radius2=0, depth=0.3 * s, location=(x + 0.65 * s * ca, y + 0.65 * s * sa, z + 0.06 * s), rotation=(0, PI / 2, ang))
    put(bpy.context.object, m)
    poly([(0.25, 0), (-0.32, 0.55), (-0.45, 0.55), (-0.4, 0), (-0.45, -0.55), (-0.32, -0.55)], x, y, z + 0.04, 0.03, m, ang, s)
    poly([(-0.35, 0.06), (-0.55, 0.25), (-0.62, 0.25), (-0.58, 0.06), (-0.58, -0.06), (-0.62, -0.25), (-0.55, -0.25), (-0.35, -0.06)], x, y, z + 0.05, 0.02, m, ang, s)
    for side in (-1, 1):
        box(x - 0.48 * s * ca - 0.07 * s * side * sa, y - 0.48 * s * sa + 0.07 * s * side * ca, z + 0.1 * s, 0.18 * s, 0.02 * s, 0.18 * s, m, rot=ang)
    ball(x + 0.25 * s * ca, y + 0.25 * s * sa, z + 0.12 * s, 0.07 * s, C["canopy"], sz=0.7).scale = (1.8 * s, 0.8 * s, 0.5 * s)
    bpy.context.object.rotation_euler[2] = ang

def heli(x, y, z, s=1.0, ang=0.0, m=None):
    m = m or C["camo"]; ca, sa = math.cos(ang), math.sin(ang)
    ball(x, y, z, 0.22 * s, m, sz=0.85).scale = (1.7, 1.05, 0.95)
    o = bpy.context.object; o.rotation_euler[2] = ang
    hcyl(x - 0.45 * s * ca, y - 0.45 * s * sa, z + 0.05 * s, 0.045 * s, 0.6 * s, m, ang=ang, v=10)
    box(x - 0.76 * s * ca, y - 0.76 * s * sa, z + 0.08 * s, 0.1 * s, 0.03 * s, 0.22 * s, m, rot=ang)
    ball(x + 0.17 * s * ca, y + 0.17 * s * sa, z + 0.06 * s, 0.11 * s, C["canopy"], sz=0.8)
    cyl(x, y, z + 0.18 * s, 0.03 * s, 0.1 * s, C["dark"], v=8)
    for k in range(4):
        box(x, y, z + 0.28 * s, 1.3 * s, 0.05 * s, 0.015 * s, C["dark"], rot=ang + k * PI / 4 + 0.3)
    for side in (-1, 1):
        box(x + 0.02 * s * sa * side, y - 0.02 * s * ca * side, z - 0.22 * s, 0.5 * s, 0.03 * s, 0.03 * s, C["dark"], rot=ang)
        box(x - 0.18 * s * sa * side, y + 0.18 * s * ca * side, z - 0.22 * s, 0.5 * s, 0.03 * s, 0.03 * s, C["dark"], rot=ang)

def truck(x, y, z, s=1.0, ang=0.0):
    ca, sa = math.cos(ang), math.sin(ang)
    box(x - 0.08 * s * ca, y - 0.08 * s * sa, z + 0.06 * s, 0.42 * s, 0.26 * s, 0.22 * s, C["olive"], rot=ang)
    box(x + 0.22 * s * ca, y + 0.22 * s * sa, z + 0.06 * s, 0.16 * s, 0.24 * s, 0.16 * s, C["camo"], rot=ang)
    box(x, y, z, 0.6 * s, 0.28 * s, 0.07 * s, C["dark"], rot=ang)

# ---------------- buildings, each with a level ----------------
def city(L):
    base(C["concrete"])
    if L == 1:
        for (x, y) in [(-0.6, -0.4), (0.1, -0.6), (0.6, -0.1), (-0.4, 0.4), (0.3, 0.45), (-0.05, -0.05)]:
            box(x, y, 0, 0.42, 0.42, 0.32, C["white"]); roof(x, y, 0.32, 0.42, 0.42, 0.2, C["brick"])
        return
    blocks = [(-0.6, -0.5, 0.5, 0.5, 0.6, "brick"), (0.1, -0.6, 0.45, 0.45, 0.9, "white"), (0.6, -0.1, 0.45, 0.6, 0.5, "brick"),
              (-0.5, 0.3, 0.5, 0.5, 1.1, "glass"), (0.2, 0.3, 0.55, 0.55, 1.7, "glassDark"), (0.75, 0.6, 0.35, 0.35, 0.7, "white"), (-0.1, -0.05, 0.3, 0.3, 0.4, "brick")]
    if L == 3:
        blocks = [(x, y, w, d, h * 1.2 + 0.25, "glassDark" if i % 2 else "glass") for i, (x, y, w, d, h, mm) in enumerate(blocks)]
    for (x, y, w, d, h, mm) in blocks:
        box(x, y, 0, w, d, h, C[mm])
    top = max(b[4] for b in blocks)
    box(0.2, 0.3, top, 0.3, 0.3, 0.25, C["steel"]); cyl(0.2, 0.3, top + 0.25, 0.02, 0.5 if L == 3 else 0.35, C["steel"], v=8)
    if L == 3:
        cone(0.2, 0.3, top + 0.25, 0.1, 0.35, C["glow"], v=4)

def factory(L):
    base(C["concrete"])
    halls = 1 if L == 1 else 1 if L == 2 else 2
    for h in range(halls):
        oy = 0 if halls == 1 else (-0.35 + h * 0.75)
        w = 1.0 if L == 1 else 1.6
        box(-0.1, oy, 0, w, 0.9 if halls == 1 else 0.6, 0.45, C["brick"])
        for i in range(2 if L == 1 else 4):
            bpy.ops.mesh.primitive_cylinder_add(vertices=3, radius=0.22 if halls == 1 else 0.16, depth=0.9 if halls == 1 else 0.6, location=(-0.1 - w / 2 + 0.25 + i * 0.4, oy, 0.55), rotation=(PI / 2, 0, PI / 6))
            put(bpy.context.object, C["slate"])
    stacks = [(0.45, 0.55)] if L == 1 else [(0.45, 0.55), (0.75, 0.55)] if L == 2 else [(0.55, 0.75), (0.85, 0.75), (0.85, -0.85)]
    for (x, y) in stacks:
        cyl(x, y, 0, 0.11, 1.6, C["brick"]); cyl(x, y, 1.6, 0.13, 0.08, C["dark"])
        ball(x + 0.05, y, 1.85, 0.16, C["smoke"]); ball(x + 0.15, y + 0.05, 2.05, 0.12, C["smoke"])
    if L == 3:
        for k in range(3):
            tank(-0.85 + k * 0.42, -0.95, 0, 0.6, 0.0)

def bank(L):
    base(C["stone"])
    steps = [(1.7, 0), (1.55, 0.08), (1.4, 0.16)] if L > 1 else [(1.3, 0)]
    for (w, z) in steps:
        box(0, 0, z, w, w * 0.8, 0.08, C["white"])
    s = 1.0 if L > 1 else 0.75; z0 = steps[-1][1] + 0.08
    for i in range(6 if L > 1 else 4):
        cyl((-0.55 + i * 0.22) * s if L > 1 else -0.33 + i * 0.22, -0.42 * s, z0, 0.06, 0.75 * s, C["white"], v=16)
    box(0, 0.1 * s, z0, 1.3 * s, 0.75 * s, 0.75 * s, C["stone"])
    box(0, 0, z0 + 0.75 * s, 1.4 * s, 1.1 * s, 0.08, C["white"])
    roof(0, 0, z0 + 0.83 * s, 1.4 * s, 1.1 * s, 0.3 * s, C["white"])
    if L == 3:
        tower(0.75, 0.75, 0.45, 0.45, 2.1, C["glassDark"], C["gold"]); cone(0.75, 0.75, 2.22, 0.15, 0.4, C["gold"], v=4)

def hospital(L):
    base(C["concrete"])
    h = 0.6 if L == 1 else 0.9
    box(-0.2, 0, 0, 1.2 if L > 1 else 0.9, 0.6, h, C["white"])
    if L > 1:
        box(0.45, 0.35, 0, 0.5, 0.9, 0.6, C["white"])
    box(-0.2, 0, h, 0.5, 0.14, 0.04, C["red"]); box(-0.2, 0, h, 0.14, 0.5, 0.04, C["red"])
    for i in range(5 if L > 1 else 3):
        box(-0.72 + i * 0.26 if L > 1 else -0.46 + i * 0.26, -0.31, 0.25, 0.14, 0.02, 0.3, C["glass"])
    cyl(0.45, -0.55, 0, 0.3, 0.03, C["dark"]); box(0.45, -0.55, 0.03, 0.18, 0.04, 0.01, C["yellow"])
    if L == 3:
        tower(-0.65, 0.55, 0.5, 0.5, 1.6, C["white"]); box(-0.65, 0.26, 0.4, 0.4, 0.02, 1.0, C["glass"])
        heli(0.45, -0.55, 0.28, 0.45, 0.6, C["white"])

def univ(L):
    base(C["lawn"])
    box(0, 0.15, 0, 1.6 if L > 1 else 1.1, 0.9, 0.7, C["brick"])
    cols = 6 if L > 1 else 4
    for i in range(cols):
        cyl(-0.5 + i * 0.2 if L > 1 else -0.3 + i * 0.2, -0.4, 0, 0.05, 0.7, C["white"], v=16)
    box(0, -0.4, 0.7, 1.3 if L > 1 else 0.9, 0.2, 0.08, C["white"])
    if L == 1:
        roof(0, 0.15, 0.7, 1.1, 0.9, 0.3, C["slate"]); return
    cyl(0, 0.15, 0.7, 0.35, 0.25, C["white"]); ball(0, 0.15, 0.95, 0.38, C["gold"], sz=0.8); cyl(0, 0.15, 1.25, 0.03, 0.25, C["gold"], v=8)
    if L == 3:
        cyl(0.85, 0.75, 0, 0.28, 0.6, C["white"]); ball(0.85, 0.75, 0.6, 0.28, C["steel"])
        tower(-0.85, 0.7, 0.3, 0.3, 1.5, C["brick"], C["white"]); cone(-0.85, 0.7, 1.62, 0.18, 0.4, C["slate"], v=4)

def techhub(L):
    base(C["concrete"])
    towers = [(-0.45, 0.2, 0.32, 1.4), (0.35, -0.25, 0.3, 2.0), (0.4, 0.55, 0.22, 0.9)]
    if L == 2:
        towers = [(-0.45, 0.2, 0.32, 1.9), (0.35, -0.25, 0.3, 2.6), (0.4, 0.55, 0.22, 1.4), (-0.6, -0.6, 0.2, 1.1), (0.85, 0.15, 0.2, 1.6)]
    for (x, y, r, h) in towers:
        cyl(x, y, 0, r, h, C["glassDark"], v=6); cyl(x, y, h, r * 0.9, 0.06, C["glow"], v=6)
    box(-0.4, -0.55, 0, 0.6, 0.35, 0.3, C["glass"])
    if L == 2:
        bpy.ops.mesh.primitive_torus_add(major_radius=0.55, minor_radius=0.03, location=(0.35, -0.25, 1.4)); put(bpy.context.object, C["glow"])

def port(L):
    base(C["water"])
    if L == 1:
        box(-0.55, 0, 0, 0.5, 1.6, 0.14, C["wood"])
        for i in range(2): box(0.0, -0.4 + i * 0.8, 0, 0.5, 0.1, 0.1, C["wood"])
        box(-0.7, -0.3, 0.14, 0.25, 0.4, 0.25, C["brick"])
        box(0.45, 0.4, 0, 0.25, 0.7, 0.12, C["wood"]); cyl(0.45, 0.4, 0.12, 0.015, 0.6, C["wood"], v=6); box(0.45, 0.48, 0.3, 0.02, 0.3, 0.3, C["white"])
        return
    box(-0.55, 0, 0, 0.7, 2.4, 0.18, C["concrete"])
    for i in range(3): box(0.15, -0.8 + i * 0.8, 0, 0.6, 0.12, 0.12, C["wood"])
    box(-0.75, -0.6, 0.18, 0.3, 0.5, 0.35, C["brick"]); box(-0.75, 0.3, 0.18, 0.3, 0.5, 0.35, C["blue"])
    cranes = [0.0] if L == 2 else [-0.5, 0.45]
    for cy in cranes:
        box(-0.35, cy, 0.18, 0.08, 0.08, 1.2, C["yellow"]); box(-0.05, cy, 1.32, 0.8, 0.08, 0.08, C["yellow"]); cyl(0.3, cy, 0.9, 0.01, 0.42, C["steel"], v=6)
    if L == 2:
        box(0.55, 0.45, 0, 0.35, 1.0, 0.2, C["dark"]); box(0.55, 0.7, 0.2, 0.28, 0.3, 0.25, C["white"])
        for i in range(3): box(0.55, 0.2 + i * 0.0, 0.2, 0.25, 0.25, 0.15, [C["red"], C["blue"], C["yellow"]][i])
    else:
        ship(0.62, 0.15, 0, 0.75, PI / 2)

def embassy(L):
    base(C["lawn"])
    w = 1.4 if L > 1 else 1.0
    box(0, 0.1, 0, w, 0.8, 0.65 if L < 3 else 0.85, C["white"])
    roof(0, -0.3, 0.65 if L < 3 else 0.85, 0.6, 0.25, 0.18, C["white"])
    for i in range(4): cyl(-0.22 + i * 0.15, -0.38, 0, 0.04, 0.65 if L < 3 else 0.85, C["white"], v=12)
    box(0, 0.1, 0.65 if L < 3 else 0.85, w - 0.1, 0.7, 0.06, C["slate"])
    flags = [(0.55, -0.5, "blue"), (-0.55, -0.5, "red")] if L > 1 else [(0.45, -0.5, "blue")]
    if L == 3:
        cyl(0, 0.1, 0.91, 0.3, 0.2, C["white"]); ball(0, 0.1, 1.11, 0.3, C["steel"], sz=0.8)
        flags = [(-0.9 + i * 0.36, -0.75, ["red", "blue", "yellow", "white", "blue", "red"][i]) for i in range(6)]
    for (x, y, c) in flags: flag(x, y, 0, C[c])

def culture(L):
    base(C["stone"])
    rings = [1.15, 0.95, 0.75] if L > 1 else [0.9, 0.7]
    for i, r in enumerate(rings): cyl(0, 0.15, i * 0.12, r, 0.12, C["sand"], v=48)
    cyl(0, 0.15, len(rings) * 0.12, rings[-1] * 0.72, 0.03, C["dark"], v=48)
    if L > 1:
        for i in range(3):
            ball(-0.25 + i * 0.25, -0.6, 0.05, 0.45 - i * 0.08, C["white"]).scale = (0.6, 1.0, 1.3)
    cone(0.75, 0.6, 0, 0.1, 1.1, C["gold"], v=4)
    if L == 3:
        box(-0.75, 0.6, 0, 0.12, 0.12, 2.0, C["steel"]); ball(-0.75, 0.6, 1.5, 0.14, C["white"]); cone(-0.75, 0.6, 2.0, 0.05, 0.4, C["red"], v=8)

def post(L):
    base(C["olive"])
    if L == 1:
        for i in range(16):
            a = i * 2 * PI / 16; cyl(math.cos(a) * 0.95, math.sin(a) * 0.95, 0, 0.07, 0.45, C["wood"], v=8)
        box(0, 0, 0, 0.35, 0.35, 0.9, C["wood"]); roof(0, 0, 0.9, 0.45, 0.45, 0.2, C["brick"]); flag(0.1, 0.1, 1.1, C["red"], 0.5)
        return
    stone = C["stone"] if L == 2 else C["concrete"]
    cyl(0, 0, 0, 1.05, 0.3, stone, v=5)
    for i in range(5):
        a = i * 2 * PI / 5 + PI / 2; cone(math.cos(a) * 1.05, math.sin(a) * 1.05, 0, 0.28, 0.3, stone, v=4)
    cyl(0, 0, 0.3, 0.85, 0.02, C["olive"], v=5)
    box(0, 0, 0.3, 0.5, 0.5, 0.45, stone); flag(0, 0, 0.75, C["red"])
    if L == 3:
        for i in range(5):
            a = i * 2 * PI / 5 + PI / 2; x, y = math.cos(a) * 1.0, math.sin(a) * 1.0
            cyl(x, y, 0.3, 0.12, 0.1, C["dark"], v=12); hcyl(x + 0.12 * math.cos(a), y + 0.12 * math.sin(a), 0.38, 0.02, 0.28, C["dark"], ang=a, v=6)

def barracks(L):
    base(C["dirt"])
    if L == 1:
        for i in range(4):
            cone(-0.6 + (i % 2) * 0.7, -0.2 + (i // 2) * 0.7, 0, 0.3, 0.4, C["olive"], v=4)
        flag(0.6, -0.6, 0, C["red"]); return
    for i in range(3):
        box(-0.6 + i * 0.6, 0.35, 0, 0.42, 1.0, 0.3, C["olive"]); roof(-0.6 + i * 0.6, 0.35, 0.3, 1.0, 0.42, 0.15, C["dark"], along_x=False)
    flag(0.6, -0.6, 0, C["red"])
    for i in range(4): box(-0.6 + i * 0.25, -0.55, 0, 0.06, 0.06, 0.12, C["dark"])
    if L == 3:
        for k in range(3): tank(-0.7 + k * 0.45, -0.95, 0, 0.6, 0.0)
        box(0.95, 0.35, 0, 0.35, 0.9, 0.7, C["brick"]); box(0.95, 0.35, 0.7, 0.4, 0.95, 0.06, C["white"])

def airbase(L):
    base(C["olive"])
    box(0, -0.3, 0, 2.6, 0.45, 0.03, C["tarmac"], rot=PI / 4)
    for i in range(6): box(-0.75 + i * 0.3, -1.05 + i * 0.3, 0.03, 0.12, 0.03, 0.01, C["white"], rot=PI / 4)
    hcyl(0.55, 0.5, 0.0, 0.35, 0.8, C["steel"], ang=PI / 2 + PI / 4)
    planes = [(-0.3, 0.25)] if L == 1 else [(-0.3, 0.25), (-0.75, 0.75)] if L == 2 else [(-0.3, 0.25), (-0.75, 0.75), (0.95, -0.2)]
    for (px, py) in planes: jet(px, py, 0.12, 0.55, -PI / 4)
    if L >= 2:
        tower(-0.95, -0.25, 0.22, 0.22, 0.9, C["white"]); box(-0.95, -0.25, 0.9, 0.34, 0.34, 0.16, C["glass"])
    if L == 3:
        hcyl(0.05, 0.95, 0.0, 0.3, 0.7, C["steel"], ang=PI / 2 + PI / 4); ball(0.95, 0.55, 0.0, 0.25, C["white"])

def silo(L):
    base(C["concrete"])
    cyl(0, 0, 0, 0.7, 0.18, C["concrete"]); cyl(0, 0, 0.18, 0.45, 0.02, C["dark"])
    box(0.65, 0, 0.18, 0.5, 0.9, 0.05, C["steel"], rot=0.4)
    cyl(0, 0, 0.18, 0.18, 1.3, C["white"]); cone(0, 0, 1.48, 0.18, 0.4, C["red"])

def shield(L):
    base(C["concrete"])
    box(0, 0, 0, 0.7, 0.7, 0.35, C["concrete"])
    ball(-0.3, 0.35, 0.35, 0.55, C["white"])
    cyl(0.5, -0.4, 0, 0.05, 0.6, C["steel"], v=12)
    o = cone(0.5, -0.4, 0.6, 0.38, 0.18, C["white"], v=32, r2=0.05); o.rotation_euler = (0.9, 0, 0.6)
    for i in range(3): box(0.65, 0.35, 0.35, 0.12, 0.5, 0.12, C["olive"]).rotation_euler = (0.6, 0, 0)
    if L == 2:
        ball(0.75, 0.6, 0.0, 0.35, C["white"]); ball(-0.85, -0.55, 0.0, 0.3, C["white"])
        for k in range(2): box(0.0 + k * 0.4, -0.95, 0.0, 0.3, 0.5, 0.18, C["olive"]).rotation_euler = (0.5, 0, 0.2)


C["green"] = mat("green", (0.2, 0.5, 0.3)); C["wheat"] = mat("wheat", (0.88, 0.75, 0.3))

def farm(L):
    base(C["lawn"])
    rows = 3 if L == 1 else 4
    for i in range(rows):
        box(-0.55 + i * 0.3, 0.35, 0, 0.24, 1.1, 0.03, C["yellow"] if i % 2 == 0 else mat("wheat2", (0.75, 0.62, 0.25)))
    box(0.55, -0.45, 0, 0.5, 0.45, 0.35, C["red"]); roof(0.55, -0.45, 0.35, 0.5, 0.45, 0.25, C["slate"])
    for k in range(1 if L == 1 else 2 if L == 2 else 3):
        cyl(0.95 - k * 0.0, -0.05 - k * 0.42 if False else 0.05 + k * 0.38, 0, 0.14, 0.75 + L * 0.1, C["steel"]); ball(0.95, 0.05 + k * 0.38, 0.85 + L * 0.1, 0.14, C["steel"], sz=0.6)
    if L >= 2:
        box(-0.2, -0.75, 0, 0.35, 0.22, 0.16, C["green"]); cyl(-0.32, -0.75, 0, 0.08, 0.05, C["dark"]); cyl(-0.05, -0.75, 0, 0.1, 0.06, C["dark"])
    if L == 3:
        box(-0.75, -0.6, 0, 0.5, 0.5, 0.5, C["concrete"]); box(-0.75, -0.6, 0.5, 0.1, 0.1, 0.4, C["steel"])

def lumber(L):
    base(C["dirt"])
    for (x, y) in [(-0.85, 0.6), (-0.55, 0.85), (-0.9, 0.1), (0.85, 0.75), (0.6, 0.95)][: 3 + L]:
        cyl(x, y, 0, 0.05, 0.3, C["wood"], v=8); cone(x, y, 0.25, 0.22, 0.65, C["green"], v=10)
    for i in range(3 + L):
        hcyl(0.1, -0.55 + i * 0.09, 0.06 + (i % 2) * 0.09, 0.05, 0.9, C["wood"], ang=0.0, v=10)
    box(-0.25, 0.15, 0, 0.6, 0.45, 0.35, C["wood"] if L < 3 else C["brick"]); roof(-0.25, 0.15, 0.35, 0.6, 0.45, 0.22, C["slate"])
    if L >= 2:
        cyl(0.35, 0.3, 0, 0.18, 0.04, C["steel"], v=24)
    if L == 3:
        cyl(0.05, 0.55, 0, 0.08, 1.1, C["brick"]); ball(0.1, 0.55, 1.25, 0.14, C["smoke"])

def mine(L):
    base(C["stone"])
    h = 0.9 + L * 0.3
    for sx in (-1, 1):
        box(-0.2 + sx * 0.18, 0, 0, 0.06, 0.06, h, C["steel"] if L > 1 else C["wood"])
    box(-0.2, 0, h, 0.5, 0.12, 0.06, C["steel"] if L > 1 else C["wood"])
    bpy.ops.mesh.primitive_torus_add(major_radius=0.16, minor_radius=0.03, location=(-0.2, 0, h + 0.05), rotation=(PI / 2, 0, 0)); put(bpy.context.object, C["red"])
    box(0.45, 0.35, 0, 0.55, 0.5, 0.35, C["brick"] if L > 1 else C["wood"]); roof(0.45, 0.35, 0.35, 0.55, 0.5, 0.2, C["slate"])
    cone(0.6, -0.55, 0, 0.42, 0.35, C["dark"], v=16)
    for k in range(L):
        box(-0.75 + k * 0.32, -0.7, 0, 0.26, 0.16, 0.12, C["dark"]); ball(-0.75 + k * 0.32, -0.7, 0.13, 0.09, mat("ore", (0.45, 0.32, 0.25)), sz=0.6)
    if L == 3:
        cyl(0.85, 0.75, 0, 0.09, 1.3, C["brick"]); ball(0.9, 0.75, 1.45, 0.15, C["smoke"])

def oilwell(L):
    base(C["sand"])
    def jack(x, y, s):
        box(x, y, 0, 0.5 * s, 0.25 * s, 0.06 * s, C["dark"])
        box(x - 0.05 * s, y, 0.06 * s, 0.08 * s, 0.08 * s, 0.45 * s, C["dark"])
        bpy.ops.mesh.primitive_cube_add(size=1, location=(x, y, 0.55 * s)); o = bpy.context.object; o.scale = (0.75 * s, 0.07 * s, 0.07 * s); o.rotation_euler[1] = 0.25; put(o, C["yellow"])
        box(x + 0.34 * s, y, 0.36 * s, 0.1 * s, 0.1 * s, 0.25 * s, C["yellow"])
    jack(-0.4, 0.45, 1.1)
    if L >= 2: jack(0.45, 0.7, 0.9); jack(-0.7, -0.35, 0.85)
    for k in range(1 if L == 1 else 2):
        cyl(0.55 - k * 0.42, -0.5, 0, 0.2, 0.45, C["white"]); cyl(0.55 - k * 0.42, -0.5, 0.45, 0.21, 0.03, C["red"])
    if L == 3:
        for (x, y, h) in [(0.1, 0.0, 1.5), (0.3, 0.15, 1.2)]:
            cyl(x, y, 0, 0.07, h, C["steel"]); 
        cone(0.1, 0.0, 1.5, 0.07, 0.25, mat("flame", (1.0, 0.5, 0.1), emit=(1.0, 0.45, 0.05)), v=10)
        box(-0.05, 0.12, 0.5, 0.5, 0.04, 0.04, C["steel"])

def nuclear(L):
    base(C["concrete"])
    towers = [(-0.45, 0.35)] if L == 1 else [(-0.55, 0.45), (0.1, 0.75)]
    for (x, y) in towers:
        bpy.ops.mesh.primitive_cone_add(vertices=32, radius1=0.42, radius2=0.28, depth=1.0, location=(x, y, 0.5)); put(bpy.context.object, C["white"])
        bpy.ops.mesh.primitive_cone_add(vertices=32, radius1=0.28, radius2=0.31, depth=0.4, location=(x, y, 1.2)); put(bpy.context.object, C["white"])
        ball(x, y, 1.55, 0.3, C["smoke"], sz=0.6); ball(x + 0.15, y + 0.05, 1.8, 0.24, C["smoke"], sz=0.6)
    cyl(0.5, -0.35, 0, 0.32, 0.55, C["concrete"]); ball(0.5, -0.35, 0.55, 0.32, C["white"])
    box(-0.25, -0.5, 0, 0.6, 0.35, 0.35, C["slate"]); box(-0.25, -0.69, 0.18, 0.08, 0.02, 0.08, C["yellow"])
    if L == 2:
        cyl(0.95, 0.15, 0, 0.25, 0.45, C["concrete"]); ball(0.95, 0.15, 0.45, 0.25, C["white"])

def setup_scene():
    sc = bpy.context.scene
    for eng in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE", "BLENDER_WORKBENCH"):
        try:
            sc.render.engine = eng; break
        except Exception:
            pass
    try:
        sc.view_settings.view_transform = "Standard"; sc.view_settings.look = "None"
    except Exception:
        pass
    sc.render.film_transparent = True
    sc.render.resolution_x = 256; sc.render.resolution_y = 256
    sc.render.image_settings.file_format = "PNG"; sc.render.image_settings.color_mode = "RGBA"
    try: sc.eevee.taa_render_samples = 32
    except Exception: pass

def rig(top=False, scale=3.7, target=0.55):
    cam_data = bpy.data.cameras.new("cam"); cam_data.type = "ORTHO"; cam_data.ortho_scale = scale
    cam = bpy.data.objects.new("cam", cam_data); bpy.context.scene.collection.objects.link(cam)
    if top:
        cam.location = Vector((0, 0, 10)); cam.rotation_euler = (0, 0, 0)
    else:
        cam.location = Vector((6, -6, 5.2)); cam.rotation_euler = (Vector((0, 0, target)) - cam.location).to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.camera = cam
    for name, energy, rot in (("sun", 3.0, (50, 10, -30)), ("fill", 0.9, (60, 0, 150))):
        ld = bpy.data.lights.new(name, "SUN"); ld.energy = energy
        lo = bpy.data.objects.new(name, ld); bpy.context.scene.collection.objects.link(lo); lo.rotation_euler = tuple(math.radians(a) for a in rot)
    world = bpy.context.scene.world or bpy.data.worlds.new("world"); bpy.context.scene.world = world
    try: world.use_nodes = True
    except Exception: pass
    bg = world.node_tree.nodes.get("Background") if world.node_tree else None
    if bg:
        bg.inputs[0].default_value = (0.55, 0.6, 0.65, 1); bg.inputs[1].default_value = 0.55

def shoot(path):
    bpy.context.scene.render.filepath = path
    bpy.ops.render.render(write_still=True)

def export(path):
    bpy.ops.object.select_all(action="SELECT")
    try: bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True)
    except Exception as e: print("glb export failed", path, e)


BUILD = {"farm": (farm, 3), "lumber": (lumber, 3), "mine": (mine, 3), "oilwell": (oilwell, 3), "nuclear": (nuclear, 2)}
setup_scene()
done = []
for name, (fn, levels) in BUILD.items():
    for L in range(1, levels + 1):
        clear(); fn(L); export(os.path.join(OUT, "%s_%d.glb" % (name, L))); rig(); shoot(os.path.join(OUT, "%s_%d.png" % (name, L))); done.append("%s_%d" % (name, L))
with open(os.path.join(OUT, "done3.txt"), "w") as f:
    f.write(" ".join(done))
