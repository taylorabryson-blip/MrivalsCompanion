# World Engine: build and render the 14 buildings in Blender.
# Output: Documents/WorldEngine3D/<name>.png (isometric sprite, transparent) and <name>.glb (3D model)
import bpy, os, math
from mathutils import Vector

OUT = os.path.join(os.path.expanduser("~"), "Documents", "WorldEngine3D")
os.makedirs(OUT, exist_ok=True)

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
    o = bpy.context.object
    o.scale = (sx, sy, sz)
    o.rotation_euler[2] = rot
    return put(o, m)

def cyl(x, y, z, r, h, m, v=32):
    bpy.ops.mesh.primitive_cylinder_add(vertices=v, radius=r, depth=h, location=(x, y, z + h / 2))
    return put(bpy.context.object, m)

def cone(x, y, z, r, h, m, v=32, r2=0.0):
    bpy.ops.mesh.primitive_cone_add(vertices=v, radius1=r, radius2=r2, depth=h, location=(x, y, z + h / 2))
    return put(bpy.context.object, m)

def ball(x, y, z, r, m):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r, location=(x, y, z), segments=24, ring_count=12)
    o = bpy.context.object
    bpy.ops.object.shade_smooth()
    return put(o, m)

def prism(x, y, z, length, width, h, m, along_x=True):
    # gable roof: a triangular prism lying on its side
    bpy.ops.mesh.primitive_cylinder_add(vertices=3, radius=1, depth=length, location=(x, y, z))
    o = bpy.context.object
    o.rotation_euler = (0, math.pi / 2, 0) if along_x else (math.pi / 2, 0, 0)
    o.rotation_euler[0 if along_x else 1] += 0
    o.scale = (h, width / 1.732, 1) if along_x else (width / 1.732, h, 1)
    o.location.z = z + h * 0.5
    return put(o, m)

def base(m=None):
    return cyl(0, 0, -0.08, 1.45, 0.08, m or mat("ground", (0.32, 0.42, 0.28)), v=48)

C = {
    "concrete": mat("concrete", (0.62, 0.62, 0.6)),
    "white": mat("white", (0.9, 0.9, 0.87), rough=0.5),
    "glass": mat("glass", (0.25, 0.5, 0.75), metal=0.6, rough=0.15),
    "glassDark": mat("glassDark", (0.12, 0.25, 0.42), metal=0.7, rough=0.1),
    "brick": mat("brick", (0.62, 0.3, 0.22)),
    "roof": mat("roof", (0.45, 0.18, 0.14)),
    "slate": mat("slate", (0.3, 0.32, 0.36)),
    "gold": mat("gold", (0.85, 0.65, 0.2), metal=0.9, rough=0.3),
    "steel": mat("steel", (0.55, 0.58, 0.62), metal=0.8, rough=0.35),
    "dark": mat("dark", (0.15, 0.16, 0.18)),
    "red": mat("red", (0.8, 0.12, 0.12)),
    "blue": mat("blue", (0.15, 0.35, 0.8)),
    "water": mat("water", (0.1, 0.35, 0.55), metal=0.2, rough=0.1),
    "wood": mat("wood", (0.45, 0.32, 0.2)),
    "smoke": mat("smoke", (0.55, 0.55, 0.55), rough=1.0),
    "sand": mat("sand", (0.7, 0.62, 0.45)),
    "stone": mat("stone", (0.55, 0.5, 0.42)),
    "olive": mat("olive", (0.32, 0.36, 0.22)),
    "glow": mat("glow", (0.4, 0.8, 1.0), emit=(0.4, 0.8, 1.0)),
    "yellow": mat("yellow", (0.95, 0.8, 0.2)),
    "tarmac": mat("tarmac", (0.18, 0.18, 0.2), rough=0.9),
    "green": mat("green", (0.2, 0.5, 0.3)),
}

def flag(x, y, z, m):
    cyl(x, y, z, 0.02, 0.8, C["steel"], v=8)
    box(x + 0.15, y, z + 0.55, 0.3, 0.02, 0.2, m)

def city():
    base(C["concrete"])
    for (x, y, w, d, h, mm) in [(-0.6, -0.5, 0.5, 0.5, 0.6, "brick"), (0.1, -0.6, 0.45, 0.45, 0.9, "white"), (0.6, -0.1, 0.45, 0.6, 0.5, "brick"),
                                (-0.5, 0.3, 0.5, 0.5, 1.1, "glass"), (0.2, 0.3, 0.55, 0.55, 1.7, "glassDark"), (0.75, 0.6, 0.35, 0.35, 0.7, "white"), (-0.1, -0.05, 0.3, 0.3, 0.4, "brick")]:
        box(x, y, 0, w, d, h, C[mm])
    box(0.2, 0.3, 1.7, 0.3, 0.3, 0.25, C["steel"])
    cyl(0.2, 0.3, 1.95, 0.02, 0.35, C["steel"], v=8)

def factory():
    base(C["concrete"])
    box(-0.1, 0, 0, 1.6, 1.0, 0.45, C["brick"])
    for i in range(4):
        bpy.ops.mesh.primitive_cylinder_add(vertices=3, radius=0.22, depth=1.0, location=(-0.75 + i * 0.4, 0, 0.55), rotation=(math.pi / 2, 0, math.pi / 6))
        put(bpy.context.object, C["slate"])
    for x in (0.45, 0.75):
        cyl(x, 0.55, 0, 0.11, 1.6, C["brick"])
        cyl(x, 0.55, 1.6, 0.13, 0.08, C["dark"])
        ball(x + 0.05, 0.55, 1.85, 0.16, C["smoke"]); ball(x + 0.15, 0.6, 2.05, 0.12, C["smoke"])

def bank():
    base(C["stone"])
    for i, (w, z) in enumerate([(1.7, 0), (1.55, 0.08), (1.4, 0.16)]):
        box(0, 0, z, w, w * 0.8, 0.08, C["white"])
    for i in range(6):
        cyl(-0.55 + i * 0.22, -0.42, 0.24, 0.06, 0.75, C["white"], v=16)
    box(0, 0.1, 0.24, 1.3, 0.75, 0.75, C["stone"])
    box(0, 0, 0.99, 1.4, 1.1, 0.08, C["white"])
    prism(0, 0, 1.07, 1.4, 1.1, 0.3, C["white"])
    box(0, -0.43, 0.99, 0.3, 0.02, 0.12, C["gold"])

def hospital():
    base(C["concrete"])
    box(-0.2, 0, 0, 1.2, 0.6, 0.9, C["white"])
    box(0.45, 0.35, 0, 0.5, 0.9, 0.6, C["white"])
    box(-0.2, 0, 0.9, 0.5, 0.14, 0.04, C["red"]); box(-0.2, 0, 0.9, 0.14, 0.5, 0.04, C["red"])
    for i in range(5):
        box(-0.72 + i * 0.26, -0.31, 0.3, 0.14, 0.02, 0.4, C["glass"])
    cyl(0.45, -0.55, 0, 0.3, 0.03, C["dark"]); box(0.45, -0.55, 0.03, 0.18, 0.04, 0.01, C["yellow"])

def univ():
    base(mat("lawn", (0.3, 0.5, 0.28)))
    box(0, 0.15, 0, 1.6, 0.9, 0.7, C["brick"])
    for i in range(6):
        cyl(-0.5 + i * 0.2, -0.4, 0, 0.05, 0.7, C["white"], v=16)
    box(0, -0.4, 0.7, 1.3, 0.2, 0.08, C["white"])
    cyl(0, 0.15, 0.7, 0.35, 0.25, C["white"])
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.38, location=(0, 0.15, 0.95), segments=24, ring_count=12)
    o = bpy.context.object; bpy.ops.object.shade_smooth(); put(o, C["gold"]); o.scale.z = 0.8
    cyl(0, 0.15, 1.25, 0.03, 0.25, C["gold"], v=8)

def techhub():
    base(C["concrete"])
    for (x, y, r, h) in [(-0.45, 0.2, 0.32, 1.4), (0.35, -0.25, 0.3, 2.0), (0.4, 0.55, 0.22, 0.9)]:
        cyl(x, y, 0, r, h, C["glassDark"], v=6)
        cyl(x, y, h, r * 0.9, 0.06, C["glow"], v=6)
    box(-0.4, -0.55, 0, 0.6, 0.35, 0.3, C["glass"])

def port():
    base(C["water"])
    box(-0.55, 0, 0, 0.7, 2.4, 0.18, C["concrete"])
    for i in range(3):
        box(0.15, -0.8 + i * 0.8, 0, 0.6, 0.12, 0.12, C["wood"])
    box(-0.75, -0.6, 0.18, 0.3, 0.5, 0.35, C["brick"]); box(-0.75, 0.3, 0.18, 0.3, 0.5, 0.35, C["blue"])
    box(-0.35, 0.0, 0.18, 0.08, 0.08, 1.2, C["yellow"]); box(-0.05, 0.0, 1.32, 0.8, 0.08, 0.08, C["yellow"]); cyl(0.3, 0.0, 0.9, 0.01, 0.42, C["steel"], v=6)
    box(0.55, 0.45, 0, 0.35, 1.0, 0.2, C["dark"]); box(0.55, 0.7, 0.2, 0.28, 0.3, 0.25, C["white"])
    for i in range(3):
        box(0.55, 0.2 + i * 0.0, 0.2, 0.25, 0.25, 0.15, [C["red"], C["blue"], C["yellow"]][i])

def embassy():
    base(mat("lawn2", (0.3, 0.48, 0.3)))
    box(0, 0.1, 0, 1.4, 0.8, 0.65, C["white"])
    prism(0, -0.3, 0.65, 0.6, 0.25, 0.18, C["white"])
    for i in range(4):
        cyl(-0.22 + i * 0.15, -0.38, 0, 0.04, 0.65, C["white"], v=12)
    flag(0.55, -0.5, 0, C["blue"]); flag(-0.55, -0.5, 0, C["red"])
    box(0, 0.1, 0.65, 1.3, 0.7, 0.06, C["slate"])

def culture():
    base(C["stone"])
    for i, r in enumerate([1.15, 0.95, 0.75]):
        cyl(0, 0.15, i * 0.12, r, 0.12, C["sand"], v=48)
    cyl(0, 0.15, 0.36, 0.55, 0.03, C["dark"], v=48)
    for i in range(3):
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.45 - i * 0.08, location=(-0.25 + i * 0.25, -0.6, 0.05), segments=24, ring_count=12)
        o = bpy.context.object; bpy.ops.object.shade_smooth(); put(o, C["white"]); o.scale = (0.6, 1.0, 1.3)
    cone(0.75, 0.6, 0, 0.1, 1.1, C["gold"], v=4)

def post():
    base(C["olive"])
    cyl(0, 0, 0, 1.05, 0.3, C["stone"], v=5)
    for i in range(5):
        a = i * 2 * math.pi / 5 + math.pi / 2
        cone(math.cos(a) * 1.05, math.sin(a) * 1.05, 0, 0.28, 0.3, C["stone"], v=4)
    cyl(0, 0, 0.3, 0.85, 0.02, C["olive"], v=5)
    box(0, 0, 0.3, 0.5, 0.5, 0.45, C["stone"]); flag(0, 0, 0.75, C["red"])

def barracks():
    base(mat("dirt", (0.5, 0.44, 0.32)))
    for i in range(3):
        box(-0.6 + i * 0.6, 0.35, 0, 0.42, 1.0, 0.3, C["olive"])
        prism(-0.6 + i * 0.6, 0.35, 0.3, 1.0, 0.42, 0.15, C["dark"], along_x=False)
    flag(0.6, -0.6, 0, C["red"])
    for i in range(4):
        box(-0.6 + i * 0.25, -0.55, 0, 0.06, 0.06, 0.12, C["dark"])

def airbase():
    base(C["olive"])
    box(0, -0.3, 0, 2.6, 0.45, 0.03, C["tarmac"], rot=math.pi / 4)
    for i in range(6):
        box(-0.75 + i * 0.3, -0.3 - 0.75 + i * 0.3, 0.03, 0.12, 0.03, 0.01, C["white"], rot=math.pi / 4)
    bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.35, depth=0.8, location=(0.55, 0.5, 0.0), rotation=(math.pi / 2, 0, 0))
    put(bpy.context.object, C["steel"])
    for (px, py) in [(-0.3, 0.25), (-0.75, 0.75)]:
        r = -math.pi / 4
        box(px, py, 0.2, 0.11, 0.8, 0.1, C["white"], rot=r)
        box(px, py, 0.24, 0.8, 0.16, 0.025, C["white"], rot=r)
        tx, ty = px - 0.247, py - 0.247
        box(tx, ty, 0.25, 0.32, 0.09, 0.02, C["white"], rot=r)
        box(tx, ty, 0.25, 0.025, 0.12, 0.17, C["blue"], rot=r)

def silo():
    base(C["concrete"])
    cyl(0, 0, 0, 0.7, 0.18, C["concrete"])
    cyl(0, 0, 0.18, 0.45, 0.02, C["dark"])
    box(0.65, 0, 0.18, 0.5, 0.9, 0.05, C["steel"], rot=0.4)
    cyl(0, 0, 0.18, 0.18, 1.3, C["white"])
    cone(0, 0, 1.48, 0.18, 0.4, C["red"])
    for a in range(4):
        box(math.cos(a * math.pi / 2) * 0.2, math.sin(a * math.pi / 2) * 0.2, 0.18, 0.05, 0.12, 0.25, C["dark"], rot=a * math.pi / 2)

def shield():
    base(C["concrete"])
    box(0, 0, 0, 0.7, 0.7, 0.35, C["concrete"])
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.55, location=(-0.3, 0.35, 0.35), segments=32, ring_count=16)
    o = bpy.context.object; bpy.ops.object.shade_smooth(); put(o, C["white"])
    cyl(0.5, -0.4, 0, 0.05, 0.6, C["steel"], v=12)
    cone(0.5, -0.4, 0.6, 0.38, 0.18, C["white"], v=32, r2=0.05).rotation_euler = (0.9, 0, 0.6)
    for i in range(3):
        box(0.65, 0.35 + i * 0.0, 0.35, 0.12, 0.5, 0.12, C["olive"]).rotation_euler = (0.6, 0, 0)

BUILDINGS = {"city": city, "factory": factory, "bank": bank, "hospital": hospital, "univ": univ, "techhub": techhub, "port": port,
             "embassy": embassy, "culture": culture, "post": post, "barracks": barracks, "airbase": airbase, "silo": silo, "shield": shield}

def setup_scene():
    sc = bpy.context.scene
    for eng in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE", "BLENDER_WORKBENCH"):
        try:
            sc.render.engine = eng
            break
        except Exception:
            pass
    if sc.render.engine == "BLENDER_WORKBENCH":
        sc.display.shading.light = "STUDIO"
        sc.display.shading.color_type = "MATERIAL"
        sc.display.shading.show_shadows = True
    try:
        sc.view_settings.view_transform = "Standard"
        sc.view_settings.look = "None"
    except Exception:
        pass
    sc.render.film_transparent = True
    sc.render.resolution_x = 256
    sc.render.resolution_y = 256
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA"
    try:
        sc.eevee.taa_render_samples = 32
    except Exception:
        pass

def add_camera_and_light():
    cam_data = bpy.data.cameras.new("cam")
    cam_data.type = "ORTHO"
    cam_data.ortho_scale = 3.7
    cam = bpy.data.objects.new("cam", cam_data)
    bpy.context.scene.collection.objects.link(cam)
    cam.location = Vector((6, -6, 5.2))
    cam.rotation_euler = (Vector((0, 0, 0.55)) - cam.location).to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.camera = cam
    sun_data = bpy.data.lights.new("sun", "SUN")
    sun_data.energy = 3.0
    sun = bpy.data.objects.new("sun", sun_data)
    bpy.context.scene.collection.objects.link(sun)
    sun.rotation_euler = (math.radians(50), math.radians(10), math.radians(-30))
    fill_data = bpy.data.lights.new("fill", "SUN")
    fill_data.energy = 0.9
    fill = bpy.data.objects.new("fill", fill_data)
    bpy.context.scene.collection.objects.link(fill)
    fill.rotation_euler = (math.radians(60), 0, math.radians(150))
    world = bpy.context.scene.world or bpy.data.worlds.new("world")
    bpy.context.scene.world = world
    try: world.use_nodes = True
    except Exception: pass
    bg = world.node_tree.nodes.get("Background") if world.node_tree else None
    if bg:
        bg.inputs[0].default_value = (0.55, 0.6, 0.65, 1)
        bg.inputs[1].default_value = 0.55

setup_scene()
done = []
for name, fn in BUILDINGS.items():
    clear()
    fn()
    bpy.ops.object.select_all(action="SELECT")
    try:
        bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, name + ".glb"), export_format="GLB", use_selection=True)
    except Exception as e:
        print("glb export failed", name, e)
    add_camera_and_light()
    bpy.context.scene.render.filepath = os.path.join(OUT, name + ".png")
    bpy.ops.render.render(write_still=True)
    done.append(name)
with open(os.path.join(OUT, "done.txt"), "w") as f:
    f.write(bpy.context.scene.render.engine + " " + " ".join(done))
print("WORLD ENGINE: rendered", len(done), "buildings to", OUT)
