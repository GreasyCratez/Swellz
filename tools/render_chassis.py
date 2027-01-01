"""Optional art bake: blender -b -P tools/render_chassis.py [-- --draft] [-- --desk] [-- --dry]
(Blender 5.x), after python tools/desk_wood.py.
The normal MPC build uses this script's checked-in plates and screen anchors in tools/chassis/: machine.png (the drum
machine on a transparent film with its own shadow), lever_on/off.png (the switch patches), desk.png (--desk: the
butcher-block desk alone under the same camera and lights) and anchors.json. --dry prints the framing and stops.
All geometry, materials and lighting are original. Positions below are in model space.
"""

import json
import math
import sys
from pathlib import Path

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

TOOLS = Path(__file__).resolve().parent
OUT = TOOLS / "chassis"
OUT.mkdir(exist_ok=True)
DRAFT = "--draft" in sys.argv
DESK = "--desk" in sys.argv          # the desk alone (desk.png)
DRY = "--dry" in sys.argv            # print the framing, render nothing
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.samples = 24 if DRAFT else 220
scene.cycles.use_denoising = True
# Use an available GPU for the bake; CPU produces the same geometry.
prefs = bpy.context.preferences.addons["cycles"].preferences
for backend in ("OPTIX", "CUDA", "HIP", "METAL"):
    try:
        prefs.compute_device_type = backend
        prefs.refresh_devices()
        if any(dev.type == backend for dev in prefs.devices):
            for dev in prefs.devices:
                dev.use = dev.type == backend
            scene.cycles.device = "GPU"
            break
    except (TypeError, RuntimeError):
        continue
scene.render.resolution_x, scene.render.resolution_y = 1280, 628
scene.render.resolution_percentage = 100
scene.render.film_transparent = not DESK
scene.render.image_settings.color_mode = "RGB" if DESK else "RGBA"
scene.world = bpy.data.worlds.new("Softbox room")
scene.world.use_nodes = True
scene.world.node_tree.nodes["Background"].inputs[0].default_value = (0.30, 0.34, 0.35, 1)
scene.world.node_tree.nodes["Background"].inputs[1].default_value = 0.38
scene.view_settings.view_transform = "Standard" if DESK else "AgX"   # Standard on the desk: the house wood tone


def material(name, color, metal=0, rough=0.4, grain=0):
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*color, 1)
    m.use_nodes = True
    nodes, links = m.node_tree.nodes, m.node_tree.links
    p = nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = (*color, 1)
    p.inputs["Metallic"].default_value = metal
    p.inputs["Roughness"].default_value = rough
    if grain:
        noise = nodes.new("ShaderNodeTexNoise")
        tex = nodes.new("ShaderNodeTexCoord")
        links.new(tex.outputs["Object"], noise.inputs["Vector"])
        noise.inputs["Scale"].default_value = grain
        noise.inputs["Detail"].default_value = 2
        bump = nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.21
        bump.inputs["Distance"].default_value = 0.008
        links.new(noise.outputs["Fac"], bump.inputs["Height"])
        links.new(bump.outputs["Normal"], p.inputs["Normal"])
    return m


enamel = material("Olive brass hammered enamel", (0.34, 0.284, 0.052), 0.66, 0.35, 49)
edge = material("Polished warm edge", (0.70, 0.48, 0.17), 0.86, 0.23)
gold = material("Satin champagne", (0.70, 0.55, 0.30), 0.78, 0.27, 170)
steel = material("Nickel", (0.59, 0.63, 0.62), 0.93, 0.24)
black = material("Black phenolic", (0.015, 0.013, 0.011), 0.13, 0.26)
ink = material("Ivory gold screen ink", (0.91, 0.73, 0.42), 0.25, 0.37)
rubber = material("Rubber", (0.009, 0.011, 0.010), 0, 0.57)
cap_finish = material("Satin bronze-grey drum cap", (0.19, 0.15, 0.097), 0.40, 0.54, 120)
panel = material("Espresso instrument glass", (0.022, 0.020, 0.017), 0.28, 0.30, 175)
dark = material("Oxidised cast frame", (0.06, 0.065, 0.054), 0.71, 0.36)
copper = material("Copper leads", (0.34, 0.118, 0.041), 0.58, 0.32)
glass = material("Clear moulded cover", (0.92, 0.99, 0.96), 0, 0.065)
p = glass.node_tree.nodes["Principled BSDF"]
p.inputs["Transmission Weight"].default_value = 1
p.inputs["IOR"].default_value = 1.47


def finish(obj, name, mat, bevel=0):
    obj.name = name
    obj.data.materials.append(mat)
    if bevel:
        mod = obj.modifiers.new("Rolled edge", "BEVEL")
        mod.width = bevel
        mod.segments = 4
        normal = obj.modifiers.new("Machined normals", "WEIGHTED_NORMAL")
        normal.keep_sharp = True
    return obj


def box(name, loc, dims, mat, bevel=0.035, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    o = bpy.context.object
    o.dimensions = dims
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    o.rotation_euler = rot
    return finish(o, name, mat, bevel)


def cyl(name, loc, r, h, mat, rot=(0, 0, 0), bevel=0.012, n=80):
    bpy.ops.mesh.primitive_cylinder_add(vertices=n, radius=r, depth=h, location=loc, rotation=rot)
    o = bpy.context.object
    for f in o.data.polygons:
        f.use_smooth = len(f.vertices) == 4
    return finish(o, name, mat, bevel)


def path(name, points, mat, r):
    curve = bpy.data.curves.new(name, "CURVE")
    curve.dimensions = "3D"
    curve.bevel_depth = r
    curve.bevel_resolution = 2
    line = curve.splines.new("POLY")
    line.points.add(len(points) - 1)
    for k, pt in enumerate(points):
        line.points[k].co = (*pt, 1)
    ob = bpy.data.objects.new(name, curve)
    scene.collection.objects.link(ob)
    curve.materials.append(mat)


def print_type(name, body, pos, size, mat, font, rot=(math.pi / 2, 0, 0), spacing=1, shear=0):
    cu = bpy.data.curves.new(name, "FONT")
    cu.body = body
    cu.font = font
    cu.align_x = "CENTER"
    cu.align_y = "CENTER"
    cu.size = size
    cu.space_character = spacing
    cu.shear = shear
    cu.extrude = 0.0018
    o = bpy.data.objects.new(name, cu)
    scene.collection.objects.link(o)
    o.location = pos
    o.rotation_euler = rot
    cu.materials.append(mat)
    return o


semi = bpy.data.fonts.load(str(TOOLS / "fonts/BarlowSemiCondensed-SemiBold.ttf"))
serif = bpy.data.fonts.load(str(TOOLS / "fonts/DejaVuSerif.ttf"))
bold = bpy.data.fonts.load(str(TOOLS / "fonts/DejaVuSerif-Bold.ttf"))
front = (math.pi / 2, 0, 0)
axle = (0, math.pi / 2, 0)

# The desk: an oiled butcher-block top (tools/desk_wood.py draws the colour and relief). Under the machine it is the
# shadow catcher, so the plate carries the real shadow and the wood's warm bounce; with --desk it is the page
# background. The camera looks down at only about 28 degrees, so the texture is stretched front to back to keep the
# staves about as wide on screen as on the other pedals.
TABLE_W, TABLE_H, TABLE_CY = 24.0, 20.0, 4.0
wood = bpy.data.materials.new("Butcher block")
wood.use_nodes = True
wn = wood.node_tree
wb = wn.nodes["Principled BSDF"]
wtc = wn.nodes.new("ShaderNodeTexCoord")
wmp = wn.nodes.new("ShaderNodeMapping")
wmp.inputs["Location"].default_value = (0.5, 0.5 - TABLE_CY / TABLE_H, 0)
wmp.inputs["Scale"].default_value = (1.0 / TABLE_W, 1.0 / TABLE_H, 1)
wcol = wn.nodes.new("ShaderNodeTexImage")
wcol.image = bpy.data.images.load(str(OUT / "desk_albedo.png"))
wcol.interpolation = "Cubic"
whgt = wn.nodes.new("ShaderNodeTexImage")
whgt.image = bpy.data.images.load(str(OUT / "desk_height.png"))
whgt.image.colorspace_settings.name = "Non-Color"
wbump = wn.nodes.new("ShaderNodeBump")
wbump.inputs["Strength"].default_value = 0.22
wbump.inputs["Distance"].default_value = 0.012
wrough = wn.nodes.new("ShaderNodeMapRange")       # pores and seams stay matt, the sanded wood takes the oil
wrough.inputs["To Min"].default_value = 0.68
wrough.inputs["To Max"].default_value = 0.50
wn.links.new(wtc.outputs["Object"], wmp.inputs["Vector"])
wn.links.new(wmp.outputs["Vector"], wcol.inputs["Vector"])
wn.links.new(wmp.outputs["Vector"], whgt.inputs["Vector"])
wn.links.new(wcol.outputs["Color"], wb.inputs["Base Color"])
wn.links.new(whgt.outputs["Color"], wbump.inputs["Height"])
wn.links.new(wbump.outputs["Normal"], wb.inputs["Normal"])
wn.links.new(whgt.outputs["Color"], wrough.inputs["Value"])
wn.links.new(wrough.outputs["Result"], wb.inputs["Roughness"])
wb.inputs["Coat Weight"].default_value = 0.10
wb.inputs["Coat Roughness"].default_value = 0.34
bpy.ops.mesh.primitive_plane_add(size=80, location=(0, 0, 0))
catcher = bpy.context.object
catcher.name = "Desk"
catcher.data.materials.append(wood)
catcher.is_shadow_catcher = not DESK
if not DESK:
    # Only the camera sees wood. Reflections and bounce see the neutral petrol floor the machine was lit over, or the
    # brass knob tops pick up the wood and turn copper orange. The shadow on the desk is unchanged.
    flat = wn.nodes.new("ShaderNodeBsdfPrincipled")
    flat.inputs["Base Color"].default_value = (0.024, 0.038, 0.036, 1)
    flat.inputs["Metallic"].default_value = 0.12
    flat.inputs["Roughness"].default_value = 0.72
    mix = wn.nodes.new("ShaderNodeMixShader")
    rays = wn.nodes.new("ShaderNodeLightPath")
    wn.links.new(rays.outputs["Is Camera Ray"], mix.inputs["Fac"])
    wn.links.new(flat.outputs["BSDF"], mix.inputs[1])
    wn.links.new(wb.outputs["BSDF"], mix.inputs[2])
    wn.links.new(mix.outputs["Shader"], wn.nodes["Material Output"].inputs["Surface"])
for x in (-3.58, 3.58):
    for y in (-1.72, 1.66):
        cyl("Isolating foot", (x, y, 0.17), 0.30, 0.32, rubber)
box("Folded chassis", (0, 0, 1.43), (8.17, 4.22, 2.42), enamel, 0.115)
box("Lower rolled seam", (0, 0, 0.33), (8.19, 4.23, 0.085), edge, 0.035)
box("Face gasket", (0, -2.118, 1.47), (7.76, 0.06, 2.06), rubber, 0.065)
box("Screen printed face", (0, -2.157, 1.47), (7.70, 0.055, 2.00), panel, 0.065)
# Open lid with a deep return, heel, and two knuckle hinges.
lid_a = math.radians(13)


def lidpos(x, h, depth=0):
    return (
        x,
        1.92 + h * math.sin(lid_a) - depth * math.cos(lid_a),
        2.65 + h * math.cos(lid_a) + depth * math.sin(lid_a),
    )


lidrot = (-lid_a, 0, 0)
box("Lid back", lidpos(0, 1.17), (8.02, 0.13, 2.34), enamel, 0.097, lidrot)
for x in (-3.94, 3.94):
    box("Lid return", lidpos(x, 1.19, 0.13), (0.11, 0.36, 2.31), enamel, 0.05, lidrot)
for h in (0.06, 2.28):
    box("Rolled lip", lidpos(0, h, 0.15), (7.94, 0.37, 0.105), enamel, 0.045, lidrot)
for x in (-2.9, 2.87):
    box("Hinge leaf", (x, 1.77, 2.663), (0.89, 0.40, 0.045), gold, 0.025)
    for j in (-1, 0, 1):
        cyl("Hinge knuckle", (x + j * 0.282, 1.90, 2.71), 0.08, 0.267, steel, axle)
# Raised lettering is cast into the back of the lid with engraved parallel wings.
lidtext = (math.pi / 2 - lid_a, 0, 0)
print_type("Badge rim", "Swellz", lidpos(0.008, 1.415, 0.098), 1.23, edge, bold, lidtext, 0.99, 0.20)
print_type("Cast name", "Swellz", lidpos(0, 1.43, 0.128), 1.22, panel, bold, lidtext, 0.99, 0.20)
print_type(
    "Lid lettering", "M A G N E T I C   D R U M   E C H O", lidpos(0, 0.82, 0.075), 0.295, panel, semi, lidtext
)
for side in (-1, 1):
    for j in range(3):
        length = 1.43 - j * 0.22
        box(
            "Stamped speedline",
            lidpos(side * (1.86 + length / 2), 1.32 - j * 0.095, 0.085),
            (length, 0.027, 0.026),
            dark,
            0.012,
            lidrot,
        )

# Transport. Four pickup blocks wrap the near arc of the drum. Separated sections
# of the transparent shell give it a hollow interior and proper edge refraction.
cx, cy = 0.95, 0.12
box("Transport gasket", (cx, 0.03, 2.652), (5.23, 3.35, 0.05), rubber, 0.13)
box("Transport bed", (cx, 0.03, 2.69), (5.16, 3.29, 0.080), dark, 0.12)
cyl("Bearing sleeve", (cx, cy, 2.81), 1.26, 0.17, black)
cyl("Drum flywheel", (cx, cy, 3.018), 1.26, 0.29, steel, bevel=0.035)
for i in range(4):
    cyl("Wound rim", (cx, cy, 2.92 + i * 0.044), 1.268, 0.013, dark, bevel=0.004)
cyl("Nickel cap rim", (cx, cy, 3.187), 1.252, 0.053, steel, bevel=0.015, n=160)
cyl("Plain drum top", (cx, cy, 3.209), 1.185, 0.024, cap_finish, bevel=0.008, n=160)

# Lay the house screen print on the cap before the cover refracts it.
drum_ink = material("Warm white drum ink", (0.97, 0.95, 0.89), rough=0.65)
mask = drum_ink.node_tree.nodes.new("ShaderNodeTexImage")
mask.image = bpy.data.images.load(str(TOOLS / "brand/greasy-wtf-mask.png"))
mask.image.colorspace_settings.name = "Non-Color"
drum_ink.node_tree.links.new(mask.outputs["Color"], drum_ink.node_tree.nodes["Principled BSDF"].inputs["Alpha"])
bpy.ops.mesh.primitive_plane_add(size=1, location=(cx, cy, 3.222), rotation=(0, 0, math.radians(32)))
decal = bpy.context.object
print_width = 1.98
decal.scale = (print_width, print_width * mask.image.size[1] / mask.image.size[0], 1)
finish(decal, "Greasy.wtf cap print", drum_ink)
for x in (-1, 1):
    for y in (-1, 1):
        sx, sy = cx + 2.43 * x, 0.03 + 1.48 * y
        cyl("Cover post", (sx, sy, 2.96), 0.082, 0.51, steel)
        cyl("Cover fastener", (sx, sy, 3.39), 0.071, 0.04, steel)
        box("Fastener slot", (sx, sy, 3.413), (0.095, 0.016, 0.004), black, 0.002, (0, 0, 0.62 * x * y))
head_lamps = []
for i, angle in enumerate((-151, -111, -69, -29, 39, 142)):
    a = math.radians(angle)
    dx, dy = math.cos(a), math.sin(a)
    x, y = cx + 1.55 * dx, cy + 1.55 * dy
    rz = (0, 0, a)
    box("Head shoe", (x, y, 2.81), (0.52, 0.405, 0.16), gold, 0.035, rz)
    box("Laminated pickup", (x - 0.09 * dx, y - 0.09 * dy, 2.99), (0.42, 0.32, 0.29), steel, 0.042, rz)
    box("Pole gap", (x - 0.21 * dx, y - 0.21 * dy, 3.135), (0.036, 0.276, 0.012), black, 0.004, rz)
    path(
        "Head lead",
        [
            (x + 0.07 * dx, y + 0.07 * dy, 2.83),
            (x + 0.31 * dx, y + 0.31 * dy, 2.78),
            (x + 0.44 * dx, y + 0.29 * dy, 2.75),
            (x + 0.60 * dx, y + 0.12 * dy, 2.74),
        ],
        copper,
        0.025,
    )
    cyl("Through-deck return", (x + 0.60 * dx, y + 0.12 * dy, 2.735), 0.064, 0.035, rubber)
    if i < 4:
        cyl("Head pilot", (x, y, 3.145), 0.070, 0.023, black)
        head_lamps.append((x, y, 3.16))
box("Cover crown", (cx, 0.03, 3.355), (5.17, 3.27, 0.041), glass, 0.019)
for x in (-1, 1):
    box("Cover side", (cx + x * 2.567, 0.03, 3.025), (0.035, 3.25, 0.66), glass, 0.016)
for y in (-1, 1):
    box("Cover end", (cx, 0.03 + y * 1.618, 3.025), (5.1, 0.034, 0.66), glass, 0.016)
# Left switch plinth and ventilation stamped in the exposed deck.
for i in range(7):
    box("Vent slot", (-2.83, 1.24 - i * 0.145, 2.65), (1.28, 0.055, 0.018), rubber, 0.022)
box("Switch escutcheon", (-2.85, -0.915, 2.66), (0.91, 0.98, 0.052), gold, 0.075)
box("Switch recess", (-2.85, -0.915, 2.694), (0.25, 0.60, 0.022), rubber, 0.050)
# Face knobs project toward the listener. The dynamic pointers are drawn on the
# cap plane by the skin builder using the projected centre and two radii below.
face_x = {"Control": -2.94, "Length": -1.27, "Vol": 1.23, "Switch": 2.92}
knob_z = 1.32
anchors = {}


def screw(x, z):
    cyl("Escutcheon screw", (x, -2.209, z), 0.066, 0.033, steel, front, 0.01)
    box("Turned screw slot", (x, -2.23, z), (0.088, 0.005, 0.014), black, 0.003, (0, 0.43, 0))


for x in (-3.67, 3.67):
    for z in (0.67, 2.28):
        screw(x, z)
for name, x in face_x.items():
    z = knob_z
    cyl("Washer", (x, -2.207, z), 0.535, 0.04, gold, front, 0.013)
    cyl("Skirt", (x, -2.255, z), 0.488, 0.078, black, front, 0.035)
    cyl("Fluted knob", (x, -2.385, z), 0.364, 0.25, black, front, 0.045)
    for j in range(32):
        a = j * math.tau / 32
        cyl(
            "Bakelite flute",
            (x + 0.35 * math.sin(a), -2.379, z + 0.35 * math.cos(a)),
            0.025,
            0.195,
            black,
            front,
            0.012,
            12,
        )
    cyl("Brass cap", (x, -2.524, z), 0.321, 0.059, gold, front, 0.024)
    cyl("Turned face", (x, -2.56, z), 0.289, 0.021, edge, front, 0.01)
    anchors[name] = [(x, -2.573, z), (x + 0.28, -2.573, z), (x, -2.573, z + 0.28)]
    for j in range(25):
        a = math.radians(-140 + j * 280 / 24)
        inner = 0.57 if j % 3 == 0 else 0.608
        path(
            "Dial graduation",
            [(x + rad * math.sin(a), -2.19, z + rad * math.cos(a)) for rad in (inner, 0.648)],
            ink,
            0.009 if j % 3 else 0.013,
        )
eye = (0, -2.245, 1.48)
cyl("Eye ring", eye, 0.237, 0.103, gold, front, 0.03)


# Lighting and camera: a long lens keeps the front legends almost square to the screen.
def area(name, loc, power, color, size, shape="DISK", height=1):
    bpy.ops.object.light_add(type="AREA", location=loc)
    ob = bpy.context.object
    ob.name = name
    ob.rotation_euler = (Vector((0, 0, 2)) - ob.location).to_track_quat("-Z", "Y").to_euler()
    ob.data.energy = power
    ob.data.color = color
    ob.data.shape = shape
    ob.data.size = size
    if shape == "RECTANGLE":
        ob.data.size_y = height


area("Left softbox", (-6, -5, 10), 1140, (1, 0.89, 0.71), 7, "RECTANGLE", 4)
area("Right edge", (7, 1, 7), 1100, (0.74, 0.85, 1), 5, "RECTANGLE", 2.3)
area("Warm strip", (-2, 5, 8), 850, (1, 0.79, 0.44), 5, "RECTANGLE", 1.1)
area("Face bounce", (1, -7, 5), 420, (1, 0.95, 0.84), 6, "RECTANGLE", 1)
target = Vector((0, 0, 2.10))
bpy.ops.object.camera_add(location=(0.45, -30, 18.3))
cam = bpy.context.object
cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
cam.data.type = "PERSP"
cam.data.lens = 79.8                  # the machine at 95 %, wood round it (0.1.3)
cam.data.shift_x = 0.1985
cam.data.shift_y = 0.021
scene.camera = cam
bpy.context.view_layer.update()


def pixel(pos):
    v = world_to_camera_view(scene, cam, Vector(pos))
    return [round(1280 * v.x, 2), round(628 * (1 - v.y), 2)]


layout = {k: [pixel(p) for p in pts] for k, pts in anchors.items()}
layout["heads"] = [pixel(p) for p in head_lamps]
layout["eye"] = pixel((0, -2.309, 1.48))
layout["lever"] = pixel((-2.85, -0.915, 2.71))
layout["brand"] = pixel((-2.15, -2.194, 2.185))
layout["model"] = pixel((2.02, -2.194, 2.175))
layout["legends"] = {k: pixel((x, -2.192, 0.675)) for k, x in face_x.items()}
layout["pilot_label"] = pixel((0, -2.195, 1.04))
corners = [pixel((x, y, z)) for x in (-4.1, 4.1) for y in (-2.16, 2.12) for z in (0.01, 2.65)]
corners += [pixel(lidpos(x, h, d)) for x in (-4.01, 4.01) for h in (0, 2.34) for d in (0, 0.3)]
print("BOX", [min(c[0] for c in corners), min(c[1] for c in corners),
              max(c[0] for c in corners), max(c[1] for c in corners)])
if DRY:
    sys.exit(0)
if DESK:
    for ob in scene.objects:
        if ob.type != "LIGHT" and ob.type != "CAMERA" and ob is not catcher:
            ob.hide_render = True
    # an even warm lift for the desk only: the softboxes fall off toward the far side, and the margins live there
    sun = bpy.data.lights.new("Desk lift", "SUN")
    sun.energy, sun.color, sun.angle = 1.1, (1.0, 0.93, 0.84), math.radians(40)
    sl = bpy.data.objects.new("Desk lift", sun)
    sl.rotation_euler = (math.radians(20), math.radians(-25), 0)
    scene.collection.objects.link(sl)
    scene.render.filepath = str(OUT / ("desk_draft.png" if DRAFT else "desk.png"))
    bpy.ops.render.render(write_still=True)
    sys.exit(0)
(OUT / "anchors.json").write_text(json.dumps(layout, indent=2) + "\n")
scene.render.filepath = str(OUT / ("machine_draft.png" if DRAFT else "machine.png"))
bpy.ops.render.render(write_still=True)
if DRAFT:
    sys.exit(0)


# Bake just the switch patch in each position. The border uses whole screen
# pixels so the local shadow and perspective align with the full-size colour plate.
lx, ly = map(round, layout["lever"])
ly -= 9
sw, sh = 88, 104
scene.render.use_border = True
scene.render.use_crop_to_border = True
scene.render.border_min_x = (lx - sw // 2 + 0.01) / 1280
scene.render.border_max_x = (lx + sw // 2 + 0.01) / 1280
scene.render.border_min_y = (628 - ly - sh // 2 + 0.01) / 628
scene.render.border_max_y = (628 - ly + sh // 2 + 0.01) / 628
ivory = material("Ivory switch cap", (0.83, 0.77, 0.59), 0.11, 0.26)
pivot = Vector((-2.85, -0.915, 2.74))
cyl("Switch collar", pivot, 0.127, 0.046, steel)
for state, angle in (("on", -0.60), ("off", 0.67)):
    direction = Vector((0, -math.sin(angle), math.cos(angle)))
    stem = cyl("Switch spindle", pivot + 0.173 * direction, 0.061, 0.37, steel, (angle, 0, 0), 0.017)
    bat = cyl("Ivory bat", pivot + 0.385 * direction, 0.094, 0.25, ivory, (angle, 0, 0), 0.059)
    scene.render.filepath = str(OUT / ("lever_" + state + ".png"))
    bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(stem, do_unlink=True)
    bpy.data.objects.remove(bat, do_unlink=True)
