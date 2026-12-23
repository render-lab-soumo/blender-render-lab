"""
"2 Seconds to Impact" — Vangani Station (17 April 2021, Mayur Shelke True Story)
Moment-Zero-style REAL, DENSE Indian Railway Station World — 6 Preview Stills (NO video!)
Zero floating organs, zero neon donuts, zero empty void!
Uses REAL Poly Haven CC0 PBR textures (concrete, gravel/ballast, rusted steel, corrugated iron, wood)
+ REAL Poly Haven golden-hour sky HDRI (packed inside .blend for AWS Lambda Blender 5.2.6!).
Wide/back/silhouette human framing (NO uncanny close-up faces — Moment Zero rule!).
"""
import bpy, bmesh, math, os, sys, random
from mathutils import Vector, Matrix, Euler

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT_BLEND = os.path.abspath(argv[0] if argv else "renders/vangani_preview.blend")
TEX_DIR = os.path.abspath(argv[1] if len(argv) > 1 else "tex")
HDRI_PATH = os.path.abspath(argv[2]) if len(argv) > 2 and argv[2] else ""

random.seed(42)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.fps = 24
sc.frame_start = 1
sc.frame_end = 6
sc.render.resolution_x = 720
sc.render.resolution_y = 1280
sc.render.resolution_percentage = 100
sc.render.engine = "CYCLES"
sc.cycles.device = "CPU"

# AgX + Punchy for warm golden-hour Mumbai dusk richness
sc.view_settings.view_transform = "AgX"
for lk in ("AgX - Punchy", "AgX - Medium High Contrast", "None"):
    try:
        sc.view_settings.look = lk
        print("VIEW_LOOK=", lk, flush=True)
        break
    except Exception:
        pass
sc.view_settings.exposure = -0.15
sc.view_settings.gamma = 1.0

# ── Helpers ───────────────────────────────────────────────────────────────────
def make_col(name):
    c = bpy.data.collections.new(name)
    sc.collection.children.link(c)
    return c

def link_only(o, c):
    for uc in list(o.users_collection):
        uc.objects.unlink(o)
    c.objects.link(o)

def box(name, col, loc, size, mat=None, rot=(0, 0, 0), bevel=0.0):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc, rotation=rot)
    o = bpy.context.active_object
    o.name = name
    o.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if bevel > 0:
        bv = o.modifiers.new("Bevel", "BEVEL")
        bv.width = bevel
        bv.segments = 2
    link_only(o, col)
    if mat:
        o.data.materials.append(mat)
    return o

def cyl(name, col, loc, r, h, mat=None, rot=(0, 0, 0), verts=16):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=r, depth=h, location=loc, rotation=rot)
    o = bpy.context.active_object
    o.name = name
    link_only(o, col)
    if mat:
        o.data.materials.append(mat)
    return o

def make_pbr_mat(name, base_rgb=(0.5, 0.5, 0.5), rough=0.65, metal=0.0,
                 diff_file=None, rough_file=None, nor_file=None, uv_scale=(1.0, 1.0, 1.0),
                 tint=None, coat=0.0, nor_str=0.8):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    b = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(b.outputs["BSDF"], out.inputs["Surface"])
    b.inputs["Base Color"].default_value = (*base_rgb, 1.0)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if "Coat Weight" in b.inputs:
        b.inputs["Coat Weight"].default_value = coat

    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = uv_scale
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])

    def load_img(fname, non_color=False):
        if not fname:
            return None
        p = os.path.join(TEX_DIR, fname)
        if not os.path.exists(p):
            return None
        im = bpy.data.images.load(p, check_existing=True)
        if non_color:
            im.colorspace_settings.name = "Non-Color"
        im.pack()
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.projection = "BOX"
        tex.projection_blend = 0.25
        tex.image = im
        nt.links.new(mp.outputs["Vector"], tex.inputs["Vector"])
        return tex

    t_d = load_img(diff_file, False)
    if t_d:
        if tint is not None:
            mx = nt.nodes.new("ShaderNodeMix")
            mx.data_type = "RGBA"
            mx.blend_type = "MULTIPLY"
            mx.inputs["Factor"].default_value = 0.85
            mx.inputs["B"].default_value = (*tint, 1.0)
            nt.links.new(t_d.outputs["Color"], mx.inputs["A"])
            nt.links.new(mx.outputs["Result"], b.inputs["Base Color"])
        else:
            nt.links.new(t_d.outputs["Color"], b.inputs["Base Color"])
    else:
        # Procedural dirt/variation fallback so nothing stays flat!
        nz = nt.nodes.new("ShaderNodeTexNoise")
        nz.inputs["Scale"].default_value = 6.0
        nz.inputs["Detail"].default_value = 6.0
        nt.links.new(mp.outputs["Vector"], nz.inputs["Vector"])
        cr = nt.nodes.new("ShaderNodeValToRGB")
        cr.color_ramp.elements[0].color = (base_rgb[0] * 0.65, base_rgb[1] * 0.65, base_rgb[2] * 0.65, 1.0)
        cr.color_ramp.elements[1].color = (min(1, base_rgb[0] * 1.15), min(1, base_rgb[1] * 1.15), min(1, base_rgb[2] * 1.15), 1.0)
        nt.links.new(nz.outputs["Fac"], cr.inputs["Fac"])
        nt.links.new(cr.outputs["Color"], b.inputs["Base Color"])

    t_r = load_img(rough_file, True)
    if t_r:
        nt.links.new(t_r.outputs["Color"], b.inputs["Roughness"])

    t_n = load_img(nor_file, True)
    if t_n:
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nm.inputs["Strength"].default_value = nor_str
        nt.links.new(t_n.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], b.inputs["Normal"])
    return m

def make_emit(name, rgb, strength=10.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (*rgb, 1.0)
    em.inputs["Strength"].default_value = strength
    nt.links.new(em.outputs[0], out.inputs[0])
    return m

def make_text_sign(body, col, loc, rot, size=0.45, mat=None, extrude=0.015):
    cu = bpy.data.curves.new("SIGN_" + body[:8], "FONT")
    cu.body = body
    cu.size = size
    cu.extrude = extrude
    cu.align_x = "CENTER"
    cu.align_y = "CENTER"
    o = bpy.data.objects.new("SIGN_" + body[:8], cu)
    o.location = Vector(loc)
    o.rotation_euler = Euler(rot, "XYZ")
    col.objects.link(o)
    if mat:
        o.data.materials.append(mat)
    return o

# ── Materials (Real Poly Haven CC0 PBR!) ──────────────────────────────────────
m_concrete = make_pbr_mat("Concrete", (0.42, 0.40, 0.37), 0.78, 0.0,
                          "concrete_diff.jpg", "concrete_rough.jpg", "concrete_nor.jpg",
                          uv_scale=(0.35, 0.35, 0.35), tint=(0.92, 0.88, 0.84), nor_str=0.85)
m_plat_wall = make_pbr_mat("PlatWall", (0.28, 0.25, 0.22), 0.86, 0.0,
                           "concrete_diff.jpg", "concrete_rough.jpg", "concrete_nor.jpg",
                           uv_scale=(0.5, 0.5, 0.5), tint=(0.55, 0.50, 0.46), nor_str=1.0)
m_yellow_line = make_pbr_mat("YellowLine", (0.90, 0.64, 0.05), 0.68, 0.0,
                             "concrete_diff.jpg", "concrete_rough.jpg", "concrete_nor.jpg",
                             uv_scale=(0.7, 0.7, 0.7), tint=(1.0, 0.76, 0.12), nor_str=0.5)
m_ballast = make_pbr_mat("Ballast", (0.18, 0.16, 0.14), 0.94, 0.0,
                         "gravel_diff.jpg", "gravel_rough.jpg", "gravel_nor.jpg",
                         uv_scale=(0.65, 0.65, 0.65), tint=(0.52, 0.48, 0.44), nor_str=1.35)
m_sleeper = make_pbr_mat("Sleeper", (0.34, 0.32, 0.30), 0.84, 0.0,
                         "concrete_diff.jpg", "concrete_rough.jpg", "concrete_nor.jpg",
                         uv_scale=(0.8, 0.8, 0.8), tint=(0.72, 0.69, 0.65), nor_str=0.7)
m_rail_top = make_pbr_mat("RailTop", (0.58, 0.59, 0.62), 0.24, 0.92,
                          "rust_diff.jpg", "rust_rough.jpg", "rust_nor.jpg",
                          uv_scale=(0.9, 0.9, 0.9), tint=(0.95, 0.95, 1.0), nor_str=0.25)
m_rust = make_pbr_mat("RustSteel", (0.24, 0.15, 0.11), 0.62, 0.65,
                      "rust_diff.jpg", "rust_rough.jpg", "rust_nor.jpg",
                      uv_scale=(0.8, 0.8, 0.8), tint=(0.75, 0.58, 0.48), nor_str=0.9)
m_canopy = make_pbr_mat("Canopy", (0.28, 0.34, 0.38), 0.55, 0.42,
                        "corrugated_diff.jpg", "corrugated_rough.jpg", "corrugated_nor.jpg",
                        uv_scale=(0.5, 0.5, 0.5), tint=(0.65, 0.72, 0.78), nor_str=1.1)
m_wood = make_pbr_mat("WoodBench", (0.24, 0.14, 0.07), 0.68, 0.0,
                      "wood_diff.jpg", "wood_rough.jpg", "wood_nor.jpg",
                      uv_scale=(0.8, 0.8, 0.8), nor_str=0.75)
m_sign_bg = make_pbr_mat("SignYellow", (0.94, 0.70, 0.06), 0.42, 0.05)
m_sign_txt = make_pbr_mat("SignBlack", (0.04, 0.04, 0.05), 0.55, 0.0)
m_pillar = make_pbr_mat("PillarGreen", (0.14, 0.25, 0.20), 0.52, 0.38,
                        "rust_diff.jpg", "rust_rough.jpg", "rust_nor.jpg",
                        uv_scale=(0.6, 0.6, 0.6), tint=(0.48, 0.72, 0.60), nor_str=0.45)

# Indian Railways WAP-7 / Udayan Express colors (crisp royal blue + silver + red stripe!)
m_loco_white = make_pbr_mat("LocoWhite", (0.76, 0.77, 0.78), 0.32, 0.35, coat=0.45)
m_loco_red = make_pbr_mat("LocoRed", (0.62, 0.07, 0.06), 0.30, 0.25, coat=0.55)
m_loco_blue = make_pbr_mat("LocoBlue", (0.06, 0.18, 0.46), 0.30, 0.32, coat=0.55)
m_glass_dark = make_pbr_mat("LocoGlass", (0.02, 0.03, 0.05), 0.08, 0.15, coat=0.9)
m_headlight = make_emit("Headlight", (1.0, 0.90, 0.66), strength=55.0)
m_lamp = make_emit("StationLamp", (1.0, 0.76, 0.42), strength=18.0)
m_clock_face = make_emit("ClockFace", (0.98, 0.95, 0.86), strength=2.2)

# People materials (silhouette/back-view — realistic clothing, zero plastic doll faces!)
m_skin = make_pbr_mat("Skin", (0.34, 0.20, 0.13), 0.62, 0.0)
m_hivis = make_pbr_mat("HiVisOrange", (0.95, 0.28, 0.03), 0.62, 0.0)
m_stripe = make_emit("ReflectiveStripe", (0.85, 0.94, 1.0), strength=1.4)
m_navy = make_pbr_mat("NavyPants", (0.05, 0.07, 0.14), 0.78, 0.0)
m_saree = make_pbr_mat("MotherSaree", (0.58, 0.12, 0.18), 0.74, 0.0)
m_kid_tee = make_pbr_mat("KidShirt", (0.14, 0.48, 0.78), 0.72, 0.0)
m_hair = make_pbr_mat("Hair", (0.03, 0.025, 0.022), 0.58, 0.0)
m_white_cane = make_pbr_mat("WhiteCane", (0.92, 0.92, 0.92), 0.35, 0.2)
m_foliage = make_pbr_mat("PalmLeaf", (0.10, 0.22, 0.07), 0.62, 0.0)
m_bark = make_pbr_mat("PalmTrunk", (0.20, 0.14, 0.09), 0.88, 0.0)
m_house = make_pbr_mat("DistantWall", (0.52, 0.44, 0.34), 0.85, 0.0)

# ── World: Dense Vangani Railway Station (X across, Y along tracks!) ──────────
# Track center: X = 0.0; Platform 2: X = 1.65 .. 7.2, top Z = 1.05 m (authentic high Indian platform!)
C_ENV = make_col("Environment")
C_TRAIN = make_col("Train")
C_CHARS = make_col("Characters")

# Ballast bed (long track corridor Y = -25 .. +85)
box("BallastBed", C_ENV, (0.0, 30.0, -0.05), (11.0, 120.0, 0.12), m_ballast)
# Low opposite embankment & distant houses/trees on left (X < -3.0) so ZERO empty horizon!
box("LeftEmbank", C_ENV, (-9.0, 30.0, 0.18), (11.0, 120.0, 0.42), m_ballast)
for i in range(6):
    hx = -8.5 - (i % 2) * 3.5
    hy = -6.0 + i * 15.0
    hh = 3.2 + (i % 3) * 0.8
    box(f"House_{i}", C_ENV, (hx, hy, hh * 0.5), (4.8, 6.2, hh), m_house, bevel=0.05)
    box(f"Roof_{i}", C_ENV, (hx, hy, hh + 0.22), (5.3, 6.7, 0.35), m_canopy, rot=(0.0, math.radians(-10), 0.0))

# Concrete sleepers + twin steel rails (Indian broad gauge 1.676 m!)
RAIL_X = 0.84
for y in range(-22, 82, 1):
    yy = y * 0.68
    box(f"Slp_{y}", C_ENV, (0.0, yy, 0.05), (2.72, 0.22, 0.11), m_sleeper, bevel=0.01)
for sx in (-RAIL_X, RAIL_X):
    box(f"RailBase_{sx}", C_ENV, (sx, 30.0, 0.13), (0.14, 118.0, 0.06), m_rust)
    box(f"RailHead_{sx}", C_ENV, (sx, 30.0, 0.20), (0.075, 118.0, 0.09), m_rail_top, bevel=0.012)
# Second parallel track farther left (X = -4.2) for station realism!
for sx in (-4.2 - RAIL_X, -4.2 + RAIL_X):
    box(f"Rail2_{sx}", C_ENV, (sx, 30.0, 0.19), (0.075, 118.0, 0.11), m_rust)

# Platform 2 (X = 1.65 .. 7.4, Z = 0 .. 1.05 m) + dark concrete coping wall + yellow tactile line!
box("PlatWall", C_ENV, (1.68, 30.0, 0.50), (0.20, 120.0, 1.02), m_plat_wall)
box("PlatCoping", C_ENV, (1.76, 30.0, 1.02), (0.48, 120.0, 0.10), m_concrete, bevel=0.015)
box("PlatDeck", C_ENV, (4.60, 30.0, 0.52), (5.55, 120.0, 1.04), m_concrete)
box("YellowStripe", C_ENV, (2.32, 30.0, 1.052), (0.28, 118.0, 0.016), m_yellow_line)

# Platform back wall / railing + canopy pillars + corrugated roof + warm practical lamps!
for i, py in enumerate(range(-12, 62, 8)):
    cyl(f"Pillar_{i}", C_ENV, (4.25, py, 2.75), 0.11, 3.5, m_pillar, verts=12)
    box(f"PillarBase_{i}", C_ENV, (4.25, py, 1.18), (0.34, 0.34, 0.28), m_plat_wall, bevel=0.02)
    # Crossbeam arm over platform edge
    box(f"Truss_{i}", C_ENV, (3.45, py, 4.35), (3.4, 0.14, 0.18), m_pillar)
    # Practical warm station tube/sodium lamp hanging under canopy
    box(f"LampHousing_{i}", C_ENV, (2.85, py + 4.0, 4.10), (0.26, 0.90, 0.08), m_rust)
    box(f"LampBulb_{i}", C_ENV, (2.85, py + 4.0, 4.04), (0.18, 0.80, 0.04), m_lamp)
    pl_d = bpy.data.lights.new(f"PtLamp_{i}", "POINT")
    pl_d.energy = 110.0; pl_d.color = (1.0, 0.72, 0.38); pl_d.shadow_soft_size = 0.25
    pl_o = bpy.data.objects.new(f"PtLamp_{i}", pl_d)
    pl_o.location = (2.85, py + 4.0, 3.85)
    C_ENV.objects.link(pl_o)

# Sloped corrugated station canopy roof covering Y = -14 .. +64
box("CanopyRoof", C_ENV, (3.90, 26.0, 4.62), (4.65, 80.0, 0.10), m_canopy, rot=(0.0, math.radians(6), 0.0))
box("CanopyFascia", C_ENV, (1.64, 26.0, 4.34), (0.10, 80.0, 0.28), m_pillar)

# Classic yellow Indian Railways station nameboard ("VANGANI") + black steel posts
box("SignPost1", C_ENV, (5.2, 6.2, 1.85), (0.09, 0.09, 1.7), m_sign_txt)
box("SignPost2", C_ENV, (5.2, 9.8, 1.85), (0.09, 0.09, 1.7), m_sign_txt)
box("VanganiBoard", C_ENV, (5.16, 8.0, 2.55), (0.12, 4.2, 0.88), m_sign_bg, bevel=0.02)
make_text_sign("VANGANI", C_ENV, (5.08, 8.0, 2.66), (math.radians(90), 0, math.radians(-90)), size=0.52, mat=m_sign_txt, extrude=0.01)
make_text_sign("PLATFORM 2", C_ENV, (5.08, 8.0, 2.28), (math.radians(90), 0, math.radians(-90)), size=0.22, mat=m_sign_txt, extrude=0.008)

# Station hanging analog clock (classic round double-face clock!)
cyl("ClockRim", C_ENV, (2.65, 5.2, 3.45), 0.34, 0.14, m_sign_txt, rot=(math.radians(90), 0, 0), verts=32)
cyl("ClockFace", C_ENV, (2.65, 5.12, 3.45), 0.29, 0.04, m_clock_face, rot=(math.radians(90), 0, 0), verts=32)
box("ClockH1", C_ENV, (2.65, 5.09, 3.55), (0.025, 0.02, 0.20), m_sign_txt)
box("ClockH2", C_ENV, (2.74, 5.09, 3.45), (0.18, 0.02, 0.025), m_sign_txt)

# Wooden station benches along platform
for by in (1.5, 13.5, 25.5):
    box(f"BenchSeat_{by}", C_ENV, (4.85, by, 1.48), (0.58, 2.2, 0.07), m_wood, bevel=0.01)
    box(f"BenchBack_{by}", C_ENV, (5.12, by, 1.78), (0.07, 2.2, 0.45), m_wood, rot=(0, math.radians(10), 0))
    for dy in (-0.85, 0.85):
        box(f"BenchLeg_{by}_{dy}", C_ENV, (4.85, by + dy, 1.27), (0.52, 0.08, 0.44), m_rust)

# Overhead electric catenary masts & wires (unmistakably Indian Railways!)
for gy in range(-8, 76, 16):
    box(f"MastL_{gy}", C_ENV, (-2.3, gy, 3.3), (0.20, 0.20, 6.8), m_rust)
    box(f"Boom_{gy}", C_ENV, (-0.8, gy, 5.65), (3.4, 0.14, 0.16), m_rust)
cyl("ContactWire", C_ENV, (0.0, 30.0, 5.15), 0.018, 118.0, m_sign_txt, rot=(math.radians(90), 0, 0), verts=8)
cyl("CatenaryWire", C_ENV, (0.0, 30.0, 5.85), 0.016, 118.0, m_sign_txt, rot=(math.radians(90), 0, 0), verts=8)

# Distant tropical palm trees behind embankment & behind platform (fills skyline organically!)
def add_palm(name, x, y, h=7.5):
    lean = random.uniform(-0.10, 0.10)
    cyl(name + "_t", C_ENV, (x, y, h * 0.5), 0.20, h, m_bark, rot=(random.uniform(-0.06, 0.06), lean, 0), verts=8)
    top = Vector((x + math.sin(lean) * h * 0.5, y, h))
    for a in range(7):
        ang = a * (2 * math.pi / 7)
        fx = top.x + math.cos(ang) * 1.6
        fy = top.y + math.sin(ang) * 1.6
        box(f"{name}_l{a}", C_ENV, (fx, fy, top.z - 0.15), (2.9, 0.55, 0.06), m_foliage,
            rot=(0.0, math.radians(22), ang))

for idx, (px, py, ph) in enumerate([(-6.2, 4, 8.2), (-6.8, 19, 9.0), (-5.8, 35, 7.6), (8.6, 12, 8.8), (8.2, 28, 9.4), (7.9, 44, 8.0), (-7.2, 52, 8.5)]):
    add_palm(f"Palm_{idx}", px, py, ph)

# ── Express Train (Indian Railways WAP-7 Locomotive + Coaches!) ───────────────
loco_root = bpy.data.objects.new("UdayanExpress", None)
C_TRAIN.objects.link(loco_root)

def tp(o):
    o.parent = loco_root
    return o

# Main beveled locomotive body (3.1m wide, 3.9m tall, 14m long — front nose at local y = 0!)
tp(box("LocoBody", C_TRAIN, (0.0, 7.0, 2.55), (3.10, 14.0, 3.05), m_loco_white, bevel=0.14))
tp(box("LocoRedBand", C_TRAIN, (0.0, 7.0, 1.52), (3.16, 14.05, 0.52), m_loco_red, bevel=0.04))
tp(box("LocoBlueBand", C_TRAIN, (0.0, 7.0, 2.15), (3.15, 14.04, 0.24), m_loco_blue))
tp(box("LocoNose", C_TRAIN, (0.0, -0.05, 2.15), (2.95, 0.45, 2.20), m_loco_white, bevel=0.12))
tp(box("CowCatcher", C_TRAIN, (0.0, -0.35, 0.80), (2.85, 0.62, 0.82), m_loco_red, rot=(math.radians(-18), 0, 0), bevel=0.04))
# Windshields (dark reflective cab glass!)
for wx in (-0.72, 0.72):
    tp(box(f"CabWin_{wx}", C_TRAIN, (wx, -0.26, 3.02), (0.98, 0.08, 0.72), m_glass_dark, bevel=0.02))
# Underframe & wheels/bogies
tp(box("LocoChassis", C_TRAIN, (0.0, 7.0, 0.72), (2.65, 13.6, 0.58), m_rust))
for wy in (2.2, 4.0, 10.2, 12.0):
    for wx in (-RAIL_X, RAIL_X):
        tp(cyl(f"Whl_{wy}_{wx}", C_TRAIN, (wx, wy, 0.52), 0.44, 0.14, m_rust, rot=(0, math.radians(90), 0), verts=16))
# Blazing twin headlights (upper center + lower nose!)
tp(cyl("HL_Top", C_TRAIN, (0.0, -0.30, 3.72), 0.19, 0.12, m_headlight, rot=(math.radians(90), 0, 0), verts=20))
tp(cyl("HL_Low", C_TRAIN, (0.0, -0.32, 1.50), 0.21, 0.12, m_headlight, rot=(math.radians(90), 0, 0), verts=20))
# Actual directional spotlight beam projecting forward down the track!
sp_d = bpy.data.lights.new("TrainBeam", "SPOT")
sp_d.energy = 26000.0
sp_d.color = (1.0, 0.88, 0.64)
sp_d.spot_size = math.radians(38)
sp_d.spot_blend = 0.45
sp_d.shadow_soft_size = 0.25
sp_o = bpy.data.objects.new("TrainBeam", sp_d)
sp_o.location = (0.0, -0.65, 2.25)
sp_o.rotation_euler = Euler((math.radians(82), 0, math.radians(180)), "XYZ")
C_TRAIN.objects.link(sp_o)
tp(sp_o)
# 2 passenger coaches trailing behind locomotive!
for ci in (1, 2):
    cy = 14.8 + (ci - 1) * 16.5 + 7.8
    tp(box(f"Coach_{ci}", C_TRAIN, (0.0, cy, 2.48), (3.08, 16.0, 2.95), m_loco_blue, bevel=0.10))
    tp(box(f"CoachStripe_{ci}", C_TRAIN, (0.0, cy, 1.60), (3.12, 16.0, 0.30), m_loco_white))

# ── Simple Articulated Silhouette Figures (back/wide — NO uncanny close-up faces!) ──
def build_person(name, h_scale, shirt_mat, pants_mat, hi_vis=False, cane=False):
    root = bpy.data.objects.new(name, None)
    C_CHARS.objects.link(root)
    def pp(o):
        o.parent = root
        return o
    s = h_scale
    pp(box(name + "_legL", C_CHARS, (-0.10 * s, 0, 0.42 * s), (0.14 * s, 0.16 * s, 0.82 * s), pants_mat, bevel=0.04 * s))
    pp(box(name + "_legR", C_CHARS, (0.10 * s, 0, 0.42 * s), (0.14 * s, 0.16 * s, 0.82 * s), pants_mat, bevel=0.04 * s))
    pp(box(name + "_torso", C_CHARS, (0.0, 0, 1.12 * s), (0.38 * s, 0.22 * s, 0.60 * s), shirt_mat, bevel=0.06 * s))
    if hi_vis:
        pp(box(name + "_str1", C_CHARS, (0.0, 0, 1.02 * s), (0.39 * s, 0.23 * s, 0.05 * s), m_stripe))
        pp(box(name + "_str2", C_CHARS, (0.0, 0, 1.24 * s), (0.39 * s, 0.23 * s, 0.05 * s), m_stripe))
    pp(box(name + "_armL", C_CHARS, (-0.25 * s, 0.05 * s, 1.08 * s), (0.11 * s, 0.12 * s, 0.54 * s), shirt_mat, rot=(math.radians(14), 0, 0), bevel=0.03 * s))
    pp(box(name + "_armR", C_CHARS, (0.25 * s, -0.05 * s, 1.08 * s), (0.11 * s, 0.12 * s, 0.54 * s), shirt_mat, rot=(math.radians(-18), 0, 0), bevel=0.03 * s))
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.115 * s, location=(0, 0, 1.56 * s))
    hd = bpy.context.active_object; hd.name = name + "_head"; link_only(hd, C_CHARS); hd.data.materials.append(m_skin); pp(hd)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.122 * s, location=(0, 0.015 * s, 1.59 * s))
    hr = bpy.context.active_object; hr.name = name + "_hair"; hr.scale = (1.0, 0.96, 0.86); link_only(hr, C_CHARS); hr.data.materials.append(m_hair); pp(hr)
    if cane:
        pp(cyl(name + "_cane", C_CHARS, (-0.30 * s, -0.45 * s, 0.48 * s), 0.012, 1.15, m_white_cane, rot=(math.radians(38), 0, 0)))
    return root

mayur = build_person("Mayur", 1.0, m_hivis, m_navy, hi_vis=True)
kid = build_person("Child", 0.62, m_kid_tee, m_navy)
mom = build_person("Mother", 0.92, m_saree, m_saree, cane=True)

# ── World: Real Poly Haven Golden-Hour Dusk Sky HDRI ───────────────────────────
w = bpy.data.worlds.new("VanganiDusk")
w.use_nodes = True
wn = w.node_tree.nodes; wl = w.node_tree.links; wn.clear()
wo = wn.new("ShaderNodeOutputWorld")
bg = wn.new("ShaderNodeBackground")
if HDRI_PATH and os.path.exists(HDRI_PATH):
    tc = wn.new("ShaderNodeTexCoord"); mp = wn.new("ShaderNodeMapping")
    mp.inputs["Rotation"].default_value = (0, 0, math.radians(125))
    ev = wn.new("ShaderNodeTexEnvironment")
    im = bpy.data.images.load(HDRI_PATH, check_existing=True); im.pack()
    ev.image = im
    bg.inputs["Strength"].default_value = 0.78
    wl.new(tc.outputs["Generated"], mp.inputs["Vector"])
    wl.new(mp.outputs["Vector"], ev.inputs["Vector"])
    wl.new(ev.outputs["Color"], bg.inputs["Color"])
    wl.new(bg.outputs[0], wo.inputs[0])
    print("HDRI_OK=", HDRI_PATH, flush=True)
else:
    bg.inputs["Color"].default_value = (0.38, 0.24, 0.16, 1.0)
    bg.inputs["Strength"].default_value = 0.6
    wl.new(bg.outputs[0], wo.inputs[0])
sc.world = w

# Warm golden-hour side Sun (long dramatic shadows — Moment Zero & METHOD.md!)
sun_d = bpy.data.lights.new("DuskSun", "SUN")
sun_d.energy = 3.8
sun_d.color = (1.0, 0.72, 0.44)
sun_d.angle = math.radians(2.8)
sun_o = bpy.data.objects.new("DuskSun", sun_d)
sun_o.rotation_euler = Euler((math.radians(74), 0, math.radians(-58)), "XYZ")
C_ENV.objects.link(sun_o)

# ── Camera + 6 Storyboard Preview States (frames 1..6!) ───────────────────────
cd = bpy.data.cameras.new("StoryCam")
cd.sensor_width = 36.0
cd.dof.use_dof = True
cam = bpy.data.objects.new("StoryCam", cd)
sc.collection.objects.link(cam)
sc.camera = cam

def set_pose(obj, f, loc, rot_deg):
    obj.location = Vector(loc)
    obj.rotation_euler = Euler([math.radians(x) for x in rot_deg], "XYZ")
    obj.keyframe_insert("location", frame=f)
    obj.keyframe_insert("rotation_euler", frame=f)

def set_cam(f, loc, tgt, lens, fstop=3.2):
    lv, tv = Vector(loc), Vector(tgt)
    cam.location = lv
    cam.rotation_euler = (tv - lv).to_track_quat("-Z", "Y").to_euler()
    cd.lens = lens
    cd.dof.focus_distance = (tv - lv).length
    cd.dof.aperture_fstop = fstop
    cam.keyframe_insert("location", frame=f)
    cam.keyframe_insert("rotation_euler", frame=f)
    cd.keyframe_insert("lens", frame=f)
    cd.dof.keyframe_insert("focus_distance", frame=f)
    cd.dof.keyframe_insert("aperture_fstop", frame=f)

# Frame 1: Low Rail-Level Hook — Blazing Udayan Express racing toward the tiny child on the track!
set_pose(loco_root, 1, (0.0, 22.0, 0.0), (0, 0, 0))
set_pose(kid, 1, (0.35, 3.0, 0.14), (0, 0, 180))
set_pose(mom, 1, (2.35, 2.8, 1.05), (0, 0, -90))
set_pose(mayur, 1, (3.20, -4.0, 1.05), (0, 0, 0))
set_cam(1, (0.15, -2.5, 0.42), (0.35, 16.0, 1.55), lens=32.0, fstop=4.0)

# Frame 2: Wide Golden-Hour Establishing — Iconic VANGANI Platform 2 World!
set_pose(loco_root, 2, (0.0, 34.0, 0.0), (0, 0, 0))
set_pose(kid, 2, (0.30, 5.2, 0.14), (0, 0, 170))
set_pose(mom, 2, (2.45, 5.0, 1.05), (0, 0, -95))
set_pose(mayur, 2, (3.10, -0.5, 1.05), (0, 0, 18))
set_cam(2, (2.90, -5.8, 2.75), (2.25, 11.0, 2.05), lens=26.0, fstop=5.6)

# Frame 3: Grounded Tension — Blind mother at yellow edge, tiny child stuck down in gravel pit!
set_pose(loco_root, 3, (0.0, 26.0, 0.0), (0, 0, 0))
set_pose(kid, 3, (0.45, 5.2, 0.14), (0, 0, 90))
set_pose(mom, 3, (2.32, 4.9, 1.05), (0, 0, -85))
set_pose(mayur, 3, (3.25, -2.5, 1.05), (0, 0, 15))
set_cam(3, (3.75, 2.2, 1.95), (1.05, 5.8, 0.95), lens=34.0, fstop=3.5)

# Frame 4: The Sprint — Mayur in orange hi-vis racing straight down the tracks toward the blazing headlight!
set_pose(loco_root, 4, (0.0, 17.5, 0.0), (0, 0, 0))
set_pose(kid, 4, (0.35, 6.2, 0.14), (0, 0, 180))
set_pose(mom, 4, (2.35, 5.8, 1.05), (0, 0, -90))
set_pose(mayur, 4, (0.28, 1.8, 0.14), (16, 0, 0))
set_cam(4, (-0.75, -1.6, 0.95), (0.35, 14.0, 1.85), lens=32.0, fstop=3.2)

# Frame 5: The Hoist — Ledge rescue with the massive Udayan Express towering directly behind!
set_pose(loco_root, 5, (0.0, 9.8, 0.0), (0, 0, 0))
set_pose(kid, 5, (1.58, 4.8, 1.12), (10, 0, 90))
set_pose(mom, 5, (2.65, 5.2, 1.05), (0, 0, -100))
set_pose(mayur, 5, (1.02, 4.5, 0.20), (-12, 0, 75))
set_cam(5, (3.15, 0.65, 1.38), (0.75, 6.8, 1.55), lens=35.0, fstop=3.2)

# Frame 6: Two Seconds After — Train blasting right past the empty yellow edge!
set_pose(loco_root, 6, (0.0, -0.8, 0.0), (0, 0, 0))
set_pose(kid, 6, (3.15, 5.0, 1.05), (0, 0, -60))
set_pose(mom, 6, (3.55, 5.4, 1.05), (0, 0, -120))
set_pose(mayur, 6, (2.62, 4.3, 1.05), (0, 0, -105))
set_cam(6, (3.05, -2.9, 1.55), (0.85, 7.5, 1.95), lens=28.0, fstop=4.0)

# Force CONSTANT interpolation so each frame 1..6 is an exact crisp still
def iter_fc(ad):
    if not ad or not ad.action:
        return []
    a = ad.action
    if hasattr(a, "fcurves"):
        return list(a.fcurves)
    out = []
    if hasattr(a, "layers"):
        for l in a.layers:
            for st in l.strips:
                for cb in st.channelbags:
                    out.extend(cb.fcurves)
    return out

for owner in [loco_root, kid, mom, mayur, cam, cd]:
    for fc in iter_fc(owner.animation_data):
        for kp in fc.keyframe_points:
            kp.interpolation = "CONSTANT"

try:
    bpy.ops.file.pack_all()
except Exception as e:
    print("PACK_WARN:", e, flush=True)

os.makedirs(os.path.dirname(OUT_BLEND), exist_ok=True)
bpy.ops.wm.save_as_mainfile(filepath=OUT_BLEND, compress=True)
print(f"SAVED_VANGANI={OUT_BLEND} MB={os.path.getsize(OUT_BLEND)/1e6:.2f}", flush=True)
