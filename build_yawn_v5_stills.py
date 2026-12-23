"""
yawn_v5_zack_proof — 4 Reverse-Engineered Zack D. Films Hero Proof Stills (720x1280, Cycles CPU)
Applies EVERY verified trait from real @zackdfilms Shorts (aMG9oMNiRXg, mCQOfy300tw),
Moment Zero (Qw_G8p-e4ds), and zack-d-films-style/SKILL.md + METHOD.md:
  - Frame 1: Vivid Zack-blue studio (#52A4DE) X-ray skull cutaway + white I-shaped ruler + warm-gold key outline
  - Frame 2: Crushed pitch-black (#03060D) rich rose brain + thick glowing cyan/white neural shockwave rings + 3D text
  - Frame 3: Split thermal brain cutaway + fiery orange vs electric cyan + glowing 3D directional arrows + white label
  - Frame 4: Deep venous crimson heart macro (8:1 rim contrast, matte/wet breakup, ZERO tomato balloon!) + glowing pulse ring
"""
import bpy, bmesh, math, os, sys
from mathutils import Vector, Matrix, Euler

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT_BLEND = os.path.abspath(argv[0] if argv else "renders/yawn_v5_proof.blend")
ASSETS_DIR = os.path.abspath(argv[1] if len(argv) > 1 else "assets")

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.fps = 24
sc.frame_start = 1
sc.frame_end = 4
sc.render.resolution_x = 720
sc.render.resolution_y = 1280
sc.render.resolution_percentage = 100
sc.render.engine = "CYCLES"
sc.cycles.device = "CPU"

# AgX color management — preserves saturated Zack blue & deep blacks without milky washout
sc.view_settings.view_transform = "AgX"
for lk in ("AgX - Punchy", "AgX - Medium High Contrast", "None"):
    try:
        sc.view_settings.look = lk
        print("VIEW_LOOK=", lk, flush=True)
        break
    except Exception:
        pass
sc.view_settings.exposure = 0.0
sc.view_settings.gamma = 1.0

# ── Helpers ───────────────────────────────────────────────────────────────────
def make_col(name):
    c = bpy.data.collections.new(name)
    sc.collection.children.link(c)
    return c

def link_only(obj, col):
    for uc in list(obj.users_collection):
        uc.objects.unlink(obj)
    col.objects.link(obj)

def new_mat(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return m, nt, bsdf, out, nt.links.new

def set_in(node, name, val):
    if name in node.inputs:
        node.inputs[name].default_value = val

def mat_emit(name, rgb, strength=6.0, alpha=1.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (*rgb, 1.0)
    em.inputs["Strength"].default_value = strength
    if alpha >= 0.999:
        nt.links.new(em.outputs[0], out.inputs[0])
    else:
        tr = nt.nodes.new("ShaderNodeBsdfTransparent")
        mx = nt.nodes.new("ShaderNodeMixShader")
        mx.inputs[0].default_value = alpha
        nt.links.new(tr.outputs[0], mx.inputs[1])
        nt.links.new(em.outputs[0], mx.inputs[2])
        nt.links.new(mx.outputs[0], out.inputs[0])
    return m

def import_glb_unit(glb_name, target_size, col):
    path = os.path.join(ASSETS_DIR, glb_name)
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    objs = [o for o in bpy.data.objects if o not in before]
    meshes = [o for o in objs if o.type == "MESH"]
    roots = [o for o in objs if o.parent is None]
    bpy.context.view_layer.update()
    pts = []
    for m in meshes:
        for c in m.bound_box:
            pts.append(m.matrix_world @ Vector(c))
    mn = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    mx = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    ctr = (mn + mx) * 0.5
    span = max(mx.x - mn.x, mx.y - mn.y, mx.z - mn.z, 1e-5)
    sf = target_size / span

    pivot = bpy.data.objects.new(glb_name + "_PIVOT", None)
    off = bpy.data.objects.new(glb_name + "_OFFSET", None)
    col.objects.link(pivot)
    col.objects.link(off)
    off.parent = pivot
    off.scale = (sf, sf, sf)
    off.location = (-ctr.x * sf, -ctr.y * sf, -ctr.z * sf)
    for r in roots:
        r.parent = off
        r.matrix_parent_inverse = Matrix.Identity(4)
    for o in objs:
        link_only(o, col)
    print(f"IMPORTED {glb_name}: meshes={len(meshes)} span={span:.3f} -> {target_size}", flush=True)
    return pivot, meshes

def make_3d_text(body, col, loc, rot=(math.radians(90), 0, 0), size=0.14, mat=None, align="CENTER", extrude=0.008):
    cu = bpy.data.curves.new("TXT_" + body[:12], "FONT")
    cu.body = body
    cu.size = size
    cu.extrude = extrude
    cu.bevel_depth = 0.0015
    cu.align_x = align
    cu.align_y = "CENTER"
    o = bpy.data.objects.new("TXT_" + body[:12], cu)
    o.location = Vector(loc)
    o.rotation_euler = Euler(rot, "XYZ")
    col.objects.link(o)
    if mat:
        o.data.materials.append(mat)
    return o

def make_ruler_i(col, x, y, z0, z1, tick_w=0.10, thick=0.012, mat=None, label=None, label_dx=0.12, label_size=0.12):
    """Clean white I-shaped Zack D. Films measurement ruler (straight from SKILL.md!)."""
    objs = []
    # Main vertical bar
    h = z1 - z0
    zc = (z0 + z1) * 0.5
    for name, loc, sc_v in [
        ("bar", (x, y, zc), (thick, thick, h)),
        ("top", (x, y, z1), (tick_w, thick, thick)),
        ("bot", (x, y, z0), (tick_w, thick, thick)),
    ]:
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc)
        o = bpy.context.active_object
        o.name = f"RULER_{name}"
        o.scale = sc_v
        link_only(o, col)
        if mat:
            o.data.materials.append(mat)
        objs.append(o)
    if label:
        t = make_3d_text(label, col, (x + label_dx, y, zc), size=label_size, mat=mat, align="LEFT", extrude=0.004)
        objs.append(t)
    return objs

def make_curved_arrow(col, pts, radius=0.022, head_r=0.068, head_len=0.15, mat=None, name="ARROW"):
    """Glowing 3D curved explainer arrow (inspired by Zack D. Pencil mCQOfy300tw!)."""
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = radius
    cu.bevel_resolution = 6
    sp = cu.splines.new("BEZIER")
    sp.bezier_points.add(len(pts) - 1)
    for i, p in enumerate(pts):
        bp = sp.bezier_points[i]
        bp.co = Vector(p)
        bp.handle_left_type = "AUTO"
        bp.handle_right_type = "AUTO"
    tube = bpy.data.objects.new(name + "_shaft", cu)
    col.objects.link(tube)
    if mat:
        tube.data.materials.append(mat)

    p_end = Vector(pts[-1])
    d = (p_end - Vector(pts[-2])).normalized()
    bpy.ops.mesh.primitive_cone_add(vertices=20, radius1=head_r, radius2=0.0, depth=head_len, location=p_end + d * (head_len * 0.42))
    head = bpy.context.active_object
    head.name = name + "_head"
    head.rotation_mode = "QUATERNION"
    head.rotation_quaternion = d.to_track_quat("Z", "Y")
    link_only(head, col)
    if mat:
        head.data.materials.append(mat)
    return [tube, head]

def make_ring(col, loc, rot, major_r, minor_r=0.016, mat=None, name="RING"):
    bpy.ops.mesh.primitive_torus_add(major_segments=64, minor_segments=16, major_radius=major_r, minor_radius=minor_r, location=loc, rotation=rot)
    o = bpy.context.active_object
    o.name = name
    link_only(o, col)
    if mat:
        o.data.materials.append(mat)
    return o

def make_world(name, top_rgb, bot_rgb, strength=1.0, camera_only_bg=True):
    w = bpy.data.worlds.new(name)
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    cr = nt.nodes.new("ShaderNodeValToRGB")
    cr.color_ramp.elements[0].position = 0.25
    cr.color_ramp.elements[0].color = (*bot_rgb, 1.0)
    cr.color_ramp.elements[1].position = 0.85
    cr.color_ramp.elements[1].color = (*top_rgb, 1.0)
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Strength"].default_value = strength
    out = nt.nodes.new("ShaderNodeOutputWorld")
    nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])
    nt.links.new(sep.outputs["Z"], cr.inputs["Fac"])
    nt.links.new(cr.outputs["Color"], bg.inputs["Color"])
    if camera_only_bg:
        bg_dark = nt.nodes.new("ShaderNodeBackground")
        bg_dark.inputs["Color"].default_value = (0.01, 0.015, 0.025, 1.0)
        bg_dark.inputs["Strength"].default_value = 0.05
        lp = nt.nodes.new("ShaderNodeLightPath")
        mx = nt.nodes.new("ShaderNodeMixShader")
        nt.links.new(lp.outputs["Is Camera Ray"], mx.inputs["Fac"])
        nt.links.new(bg_dark.outputs[0], mx.inputs[1])
        nt.links.new(bg.outputs[0], mx.inputs[2])
        nt.links.new(mx.outputs[0], out.inputs[0])
    else:
        nt.links.new(bg.outputs[0], out.inputs[0])
    return w

def add_area_light(col, name, loc, target, energy, rgb, size=2.0, size_y=None):
    ld = bpy.data.lights.new(name, "AREA")
    ld.energy = energy
    ld.color = rgb
    if size_y is not None:
        ld.shape = "RECTANGLE"
        ld.size = size
        ld.size_y = size_y
    else:
        ld.size = size
    lo = bpy.data.objects.new(name, ld)
    lo.location = Vector(loc)
    lo.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    col.objects.link(lo)
    return lo

def make_cam(col, name, loc, target, lens=55.0, fstop=2.8):
    cd = bpy.data.cameras.new(name)
    cd.lens = lens
    cd.sensor_width = 36.0
    cd.dof.use_dof = True
    cd.dof.focus_distance = (Vector(target) - Vector(loc)).length
    cd.dof.aperture_fstop = fstop
    co = bpy.data.objects.new(name, cd)
    co.location = Vector(loc)
    co.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    col.objects.link(co)
    return co

# ── Shared Cinema Materials ───────────────────────────────────────────────────
m_white_ui = mat_emit("UI_White", (0.98, 0.99, 1.0), strength=2.6)
m_gold_glow = mat_emit("UI_GoldGlow", (1.0, 0.72, 0.16), strength=7.5)
m_cyan_glow = mat_emit("UI_CyanGlow", (0.14, 0.90, 1.0), strength=8.5)
m_red_glow = mat_emit("UI_RedGlow", (1.0, 0.22, 0.08), strength=7.5)

# X-ray skull (crisp Fresnel glass bone for bright Zack-blue studio!)
m_skull, nt, b, out, L = new_mat("SkullXrayZack")
lw = nt.nodes.new("ShaderNodeLayerWeight"); lw.inputs["Blend"].default_value = 0.34
cr_a = nt.nodes.new("ShaderNodeValToRGB")
cr_a.color_ramp.elements[0].position = 0.08; cr_a.color_ramp.elements[0].color = (0.10, 0.10, 0.10, 1.0)
cr_a.color_ramp.elements[1].position = 0.80; cr_a.color_ramp.elements[1].color = (0.86, 0.86, 0.86, 1.0)
L(lw.outputs["Facing"], cr_a.inputs["Fac"])
L(cr_a.outputs["Color"], b.inputs["Alpha"])
set_in(b, "Base Color", (0.86, 0.94, 1.0, 1.0))
set_in(b, "Roughness", 0.18)
set_in(b, "Coat Weight", 0.7)
me = nt.nodes.new("ShaderNodeMath"); me.operation = "MULTIPLY"; me.inputs[1].default_value = 0.95
L(lw.outputs["Facing"], me.inputs[0])
set_in(b, "Emission Color", (0.78, 0.93, 1.0, 1.0))
L(me.outputs["Value"], b.inputs["Emission Strength"])

# Rich anatomical cortex (deep burgundy sulci + warm peach-rose gyri + dual micro-bump!)
def make_cortex_mat(name, gyrus=(0.66, 0.30, 0.30), sulcus=(0.11, 0.025, 0.035), rough=0.38, coat=0.35, sss=0.22):
    m, nt, b, out, L = new_mat(name)
    ao = nt.nodes.new("ShaderNodeAmbientOcclusion"); ao.samples = 4; ao.only_local = True; ao.inputs["Distance"].default_value = 0.11
    cr = nt.nodes.new("ShaderNodeValToRGB")
    cr.color_ramp.elements[0].position = 0.22; cr.color_ramp.elements[0].color = (*sulcus, 1.0)
    cr.color_ramp.elements[1].position = 0.86; cr.color_ramp.elements[1].color = (*gyrus, 1.0)
    L(ao.outputs["AO"], cr.inputs["Fac"])
    L(cr.outputs["Color"], b.inputs["Base Color"])
    tc = nt.nodes.new("ShaderNodeTexCoord")
    n1 = nt.nodes.new("ShaderNodeTexNoise"); n1.inputs["Scale"].default_value = 34.0; n1.inputs["Detail"].default_value = 6.0; n1.inputs["Roughness"].default_value = 0.62
    n2 = nt.nodes.new("ShaderNodeTexNoise"); n2.inputs["Scale"].default_value = 110.0; n2.inputs["Detail"].default_value = 4.0
    bp1 = nt.nodes.new("ShaderNodeBump"); bp1.inputs["Strength"].default_value = 0.16; bp1.inputs["Distance"].default_value = 0.005
    bp2 = nt.nodes.new("ShaderNodeBump"); bp2.inputs["Strength"].default_value = 0.09; bp2.inputs["Distance"].default_value = 0.002
    L(tc.outputs["Object"], n1.inputs["Vector"]); L(tc.outputs["Object"], n2.inputs["Vector"])
    L(n1.outputs["Fac"], bp1.inputs["Height"]); L(bp1.outputs["Normal"], bp2.inputs["Normal"])
    L(n2.outputs["Fac"], bp2.inputs["Height"]); L(bp2.outputs["Normal"], b.inputs["Normal"])
    mr = nt.nodes.new("ShaderNodeMapRange"); mr.inputs["From Min"].default_value = 0.30; mr.inputs["From Max"].default_value = 0.72
    mr.inputs["To Min"].default_value = max(0.18, rough - 0.16); mr.inputs["To Max"].default_value = min(0.75, rough + 0.18)
    L(n1.outputs["Fac"], mr.inputs["Value"]); L(mr.outputs["Result"], b.inputs["Roughness"])
    set_in(b, "Coat Weight", coat); set_in(b, "Coat Roughness", 0.22)
    set_in(b, "Subsurface Weight", sss); set_in(b, "Subsurface Scale", 0.025)
    return m

m_cortex_warm = make_cortex_mat("CortexWarm", gyrus=(0.74, 0.34, 0.32), sulcus=(0.13, 0.028, 0.036), rough=0.36, coat=0.40, sss=0.26)
m_cortex_dark = make_cortex_mat("CortexDark", gyrus=(0.56, 0.22, 0.24), sulcus=(0.06, 0.012, 0.020), rough=0.40, coat=0.45, sss=0.20)

# Thermal split cortex (fiery orange-red left/front vs electric icy cyan right/back!)
m_therm, nt, b, out, L = new_mat("CortexThermalSplit")
ao = nt.nodes.new("ShaderNodeAmbientOcclusion"); ao.samples = 4; ao.only_local = True; ao.inputs["Distance"].default_value = 0.10
gm = nt.nodes.new("ShaderNodeNewGeometry"); sep = nt.nodes.new("ShaderNodeSeparateXYZ")
nw = nt.nodes.new("ShaderNodeTexNoise"); nw.inputs["Scale"].default_value = 4.2; nw.inputs["Detail"].default_value = 3.0
L(gm.outputs["Position"], sep.inputs["Vector"]); L(gm.outputs["Position"], nw.inputs["Vector"])
mrw = nt.nodes.new("ShaderNodeMapRange"); mrw.inputs["To Min"].default_value = -0.14; mrw.inputs["To Max"].default_value = 0.14
L(nw.outputs["Fac"], mrw.inputs["Value"])
ay = nt.nodes.new("ShaderNodeMath"); ay.operation = "ADD"; L(sep.outputs["Y"], ay.inputs[0]); L(mrw.outputs["Result"], ay.inputs[1])
cr_t = nt.nodes.new("ShaderNodeValToRGB")
cr_t.color_ramp.elements[0].position = 0.42; cr_t.color_ramp.elements[0].color = (0.95, 0.14, 0.02, 1.0)
e_mid = cr_t.color_ramp.elements.new(0.50); e_mid.color = (0.98, 0.96, 1.0, 1.0)
cr_t.color_ramp.elements[2].position = 0.58; cr_t.color_ramp.elements[2].color = (0.04, 0.62, 0.98, 1.0)
mry = nt.nodes.new("ShaderNodeMapRange"); mry.inputs["From Min"].default_value = -0.8; mry.inputs["From Max"].default_value = 0.8
L(ay.outputs["Value"], mry.inputs["Value"]); L(mry.outputs["Result"], cr_t.inputs["Fac"])
# Multiply AO crevices for deep sculpted gyri
mul = nt.nodes.new("ShaderNodeMix"); mul.data_type = "RGBA"; mul.blend_type = "MULTIPLY"; mul.inputs["Factor"].default_value = 0.82
L(cr_t.outputs["Color"], mul.inputs["A"]); L(ao.outputs["AO"], mul.inputs["B"])
L(mul.outputs["Result"], b.inputs["Base Color"])
L(mul.outputs["Result"], b.inputs["Emission Color"])
set_in(b, "Emission Strength", 0.72)
tc = nt.nodes.new("ShaderNodeTexCoord")
nz = nt.nodes.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 42.0; nz.inputs["Detail"].default_value = 5.0
bp = nt.nodes.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = 0.15; bp.inputs["Distance"].default_value = 0.004
L(tc.outputs["Object"], nz.inputs["Vector"]); L(nz.outputs["Fac"], bp.inputs["Height"]); L(bp.outputs["Normal"], b.inputs["Normal"])
set_in(b, "Roughness", 0.34); set_in(b, "Coat Weight", 0.55)

# Deep venous crimson myocardium (MATTE-WET muscle fiber breakup — zero glossy red balloon!)
m_heart, nt, b, out, L = new_mat("HeartCrimsonPro")
ao = nt.nodes.new("ShaderNodeAmbientOcclusion"); ao.samples = 4; ao.only_local = True; ao.inputs["Distance"].default_value = 0.16
tc = nt.nodes.new("ShaderNodeTexCoord")
mp = nt.nodes.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (1.6, 5.5, 1.6)
L(tc.outputs["Object"], mp.inputs["Vector"])
n_fib = nt.nodes.new("ShaderNodeTexNoise"); n_fib.inputs["Scale"].default_value = 18.0; n_fib.inputs["Detail"].default_value = 8.0; n_fib.inputs["Roughness"].default_value = 0.68
n_vein = nt.nodes.new("ShaderNodeTexVoronoi"); n_vein.feature = "DISTANCE_TO_EDGE"; n_vein.inputs["Scale"].default_value = 9.0
L(mp.outputs["Vector"], n_fib.inputs["Vector"]); L(tc.outputs["Object"], n_vein.inputs["Vector"])
cr_v = nt.nodes.new("ShaderNodeValToRGB")
cr_v.color_ramp.elements[0].position = 0.0; cr_v.color_ramp.elements[0].color = (0.045, 0.008, 0.015, 1.0)
cr_v.color_ramp.elements[1].position = 0.14; cr_v.color_ramp.elements[1].color = (0.34, 0.032, 0.038, 1.0)
L(n_vein.outputs["Distance"], cr_v.inputs["Fac"])
cr_ao = nt.nodes.new("ShaderNodeValToRGB")
cr_ao.color_ramp.elements[0].position = 0.15; cr_ao.color_ramp.elements[0].color = (0.06, 0.008, 0.012, 1.0)
cr_ao.color_ramp.elements[1].position = 0.85; cr_ao.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1.0)
L(ao.outputs["AO"], cr_ao.inputs["Fac"])
mul = nt.nodes.new("ShaderNodeMix"); mul.data_type = "RGBA"; mul.blend_type = "MULTIPLY"; mul.inputs["Factor"].default_value = 0.90
L(cr_v.outputs["Color"], mul.inputs["A"]); L(cr_ao.outputs["Color"], mul.inputs["B"])
L(mul.outputs["Result"], b.inputs["Base Color"])
# Strong roughness variation: dry muscle fibers vs moist epicardial ridges
mr = nt.nodes.new("ShaderNodeMapRange"); mr.inputs["From Min"].default_value = 0.25; mr.inputs["From Max"].default_value = 0.78
mr.inputs["To Min"].default_value = 0.22; mr.inputs["To Max"].default_value = 0.62
L(n_fib.outputs["Fac"], mr.inputs["Value"]); L(mr.outputs["Result"], b.inputs["Roughness"])
bp1 = nt.nodes.new("ShaderNodeBump"); bp1.inputs["Strength"].default_value = 0.32; bp1.inputs["Distance"].default_value = 0.008
bp2 = nt.nodes.new("ShaderNodeBump"); bp2.inputs["Strength"].default_value = 0.22; bp2.inputs["Distance"].default_value = 0.005
L(n_fib.outputs["Fac"], bp1.inputs["Height"]); L(bp1.outputs["Normal"], bp2.inputs["Normal"])
L(n_vein.outputs["Distance"], bp2.inputs["Height"]); L(bp2.outputs["Normal"], b.inputs["Normal"])
set_in(b, "Coat Weight", 0.38); set_in(b, "Coat Roughness", 0.20)
set_in(b, "Subsurface Weight", 0.14); set_in(b, "Subsurface Scale", 0.02)

# Subtle compositor Fog Glow (gives crisp halos around gold/cyan rings & arrows)
def setup_comp(scene):
    if hasattr(scene, "compositing_node_group"):
        ng = bpy.data.node_groups.new("ZackComp_" + scene.name, "CompositorNodeTree")
        scene.compositing_node_group = ng
        if hasattr(ng, "interface"):
            ng.interface.new_socket(name="Image", in_out="OUTPUT", socket_type="NodeSocketColor")
        rl = ng.nodes.new("CompositorNodeRLayers")
        gl = ng.nodes.new("CompositorNodeGlare")
        if hasattr(gl, "glare_type"): gl.glare_type = "FOG_GLOW"
        if "Type" in gl.inputs:
            try: gl.inputs["Type"].default_value = "Fog Glow"
            except Exception: pass
        if "Threshold" in gl.inputs: gl.inputs["Threshold"].default_value = 1.2
        elif hasattr(gl, "threshold"): gl.threshold = 1.2
        if "Mix" in gl.inputs: gl.inputs["Mix"].default_value = -0.58
        elif hasattr(gl, "mix"): gl.mix = -0.58
        if "Size" in gl.inputs:
            try: gl.inputs["Size"].default_value = 7
            except Exception: pass
        out = ng.nodes.new("NodeGroupOutput")
        ng.links.new(rl.outputs["Image"], gl.inputs["Image"])
        ng.links.new(gl.outputs["Image"], out.inputs[0])

# ── Build ALL 4 Proof Collections (1 frame each: f=1,2,3,4!) ──────────────────
C1 = make_col("Shot1_ZackBlue")
C2 = make_col("Shot2_NeuralDark")
C3 = make_col("Shot3_ThermalArrows")
C4 = make_col("Shot4_HeartCrimson")

# --- Shot 1 (f=1): Vivid Zack-Blue Studio (#52A4DE) X-ray Skull + Brain + Gold Outline + White Ruler ---
sk1, sk1_m = import_glb_unit("skull.glb", 1.75, C1)
br1, br1_m = import_glb_unit("brain.glb", 1.05, C1)
sk1.rotation_euler = Euler((0, 0, -0.32), "XYZ")
br1.location = Vector((0.02, 0.04, 0.24))
br1.rotation_euler = Euler((0, 0, -0.32), "XYZ")
for m in sk1_m:
    m.data.materials.clear(); m.data.materials.append(m_skull)
for m in br1_m:
    m.data.materials.clear(); m.data.materials.append(m_cortex_warm)
# Warm-gold glowing highlight ring around mirror-neuron cortex (Zack D signature!)
make_ring(C1, (0.04, -0.10, 0.30), (math.radians(82), math.radians(12), -0.32), 0.62, 0.018, m_gold_glow, "S1_GoldHalo")
make_ruler_i(C1, 0.96, 0.0, -0.58, 0.72, tick_w=0.14, thick=0.018, mat=m_white_ui, label="2.0 SEC", label_dx=0.14, label_size=0.16)
make_3d_text("YAWN TRIGGER", C1, (0.0, -0.1, 1.15), size=0.22, mat=m_white_ui, extrude=0.01)
add_area_light(C1, "S1_Key", (-2.6, -2.8, 2.2), (0, 0, 0.15), 240.0, (1.0, 0.95, 0.88), size=2.4)
add_area_light(C1, "S1_Rim", (2.8, 2.0, 1.8), (0, 0, 0.15), 320.0, (1.0, 0.84, 0.56), size=1.8)
add_area_light(C1, "S1_Fill", (2.5, -2.4, -0.6), (0, 0, 0.15), 65.0, (0.55, 0.82, 1.0), size=2.6)
cam1 = make_cam(C1, "Cam1", (-0.55, -4.45, 0.28), (0.18, 0.0, 0.22), lens=52.0, fstop=3.2)

# --- Shot 2 (f=2): Pitch-Black Neural Surge (#03060D) + Thick Glowing Cyan Rings + Bold 3D Text ---
br2, br2_m = import_glb_unit("brain.glb", 1.55, C2)
br2.rotation_euler = Euler((math.radians(82), 0.0, 0.12), "XYZ")
for m in br2_m:
    m.data.materials.clear(); m.data.materials.append(m_cortex_dark)
# 3 dramatic expanding glowing cyan shockwave rings (inspired by Pencil yellow rings!)
for idx, (rr, zz, th) in enumerate([(0.48, 0.05, 0.022), (0.76, -0.02, 0.016), (1.04, -0.08, 0.011)]):
    make_ring(C2, (0.0, -0.18, zz), (math.radians(16), 0.0, 0.12), rr, th, m_cyan_glow, f"S2_PulseRing_{idx}")
make_3d_text("MIRROR NEURONS", C2, (0.0, -0.20, 1.08), size=0.19, mat=m_white_ui, extrude=0.01)
make_curved_arrow(C2, [(-0.78, -0.35, 0.18), (-0.42, -0.45, 0.42), (0.0, -0.46, 0.50)], radius=0.020, head_r=0.062, head_len=0.14, mat=m_cyan_glow, name="S2_ArrL")
make_curved_arrow(C2, [(0.78, -0.35, 0.18), (0.42, -0.45, 0.42), (0.0, -0.46, 0.50)], radius=0.020, head_r=0.062, head_len=0.14, mat=m_cyan_glow, name="S2_ArrR")
add_area_light(C2, "S2_Key", (-2.4, -2.5, 2.0), (0, 0, 0.0), 170.0, (1.0, 0.72, 0.66), size=2.0)
add_area_light(C2, "S2_Rim", (2.6, 1.8, 1.6), (0, 0, 0.0), 420.0, (0.18, 0.88, 1.0), size=1.5)
add_area_light(C2, "S2_Kick", (0.0, -2.8, -1.6), (0, 0, 0.0), 90.0, (0.12, 0.65, 1.0), size=2.0)
cam2 = make_cam(C2, "Cam2", (0.0, -4.35, 0.18), (0.0, 0.0, 0.16), lens=50.0, fstop=2.8)

# --- Shot 3 (f=3): Split Thermal Brain + Fiery Orange vs Electric Cyan + Glowing 3D Directional Arrows! ---
br3, br3_m = import_glb_unit("brain.glb", 1.62, C3)
br3.rotation_euler = Euler((0.0, 0.0, math.radians(-85)), "XYZ")
for m in br3_m:
    m.data.materials.clear(); m.data.materials.append(m_therm)
# Glowing directional airflow arrows entering front -> sweeping through cortex (like Pencil green -> arrows!)
for zoff, yoff in [(0.36, -0.22), (0.06, -0.26), (-0.24, -0.20)]:
    make_curved_arrow(C3, [(-1.12, yoff, zoff - 0.14), (-0.65, yoff - 0.12, zoff + 0.06), (-0.18, yoff - 0.06, zoff + 0.04)],
                      radius=0.022, head_r=0.072, head_len=0.16, mat=m_cyan_glow, name=f"S3_Air_{zoff:.2f}")
make_ruler_i(C3, -0.82, -0.25, 0.68, 0.96, tick_w=0.08, thick=0.012, mat=m_white_ui)
make_3d_text("COOLING AIR", C3, (0.0, -0.20, 1.05), size=0.20, mat=m_white_ui, extrude=0.01)
make_3d_text("99.4°F", C3, (0.58, -0.25, 0.72), size=0.16, mat=m_red_glow, extrude=0.008)
make_3d_text("98.6°F", C3, (-0.56, -0.25, 0.72), size=0.16, mat=m_cyan_glow, extrude=0.008)
add_area_light(C3, "S3_WarmKey", (2.8, -2.0, 1.8), (0, 0, 0.0), 260.0, (1.0, 0.36, 0.10), size=1.8)
add_area_light(C3, "S3_CoolRim", (-2.8, 1.6, 1.6), (0, 0, 0.0), 340.0, (0.12, 0.86, 1.0), size=1.8)
cam3 = make_cam(C3, "Cam3", (0.0, -4.55, 0.16), (0.0, 0.0, 0.18), lens=50.0, fstop=2.8)

# --- Shot 4 (f=4): Deep Venous Crimson Heart Macro (8:1 Rim Contrast, ZERO Balloon!) + Pulse Ring ---
hr4, hr4_m = import_glb_unit("heart.glb", 1.52, C4)
hr4.rotation_euler = Euler((-0.14, 0.16, -0.24), "XYZ")
for m in hr4_m:
    m.data.materials.clear(); m.data.materials.append(m_heart)
make_ring(C4, (0.0, -0.10, 0.0), (math.radians(82), math.radians(-14), -0.22), 0.90, 0.016, m_gold_glow, "S4_Ring1")
make_ring(C4, (0.0, -0.10, 0.0), (math.radians(82), math.radians(-14), -0.22), 1.12, 0.009, m_red_glow, "S4_Ring2")
make_3d_text("+15% PULSE", C4, (0.0, -0.20, 1.10), size=0.21, mat=m_white_ui, extrude=0.01)
add_area_light(C4, "S4_Key", (-2.6, -1.6, 2.2), (0, 0, 0.0), 210.0, (1.0, 0.72, 0.62), size=1.3)
add_area_light(C4, "S4_Rim", (2.6, 2.0, 1.4), (0, 0, 0.0), 540.0, (0.48, 0.88, 1.0), size=1.2)
add_area_light(C4, "S4_Under", (0.2, -1.8, -2.5), (0, 0, 0.0), 65.0, (1.0, 0.18, 0.12), size=1.4)
cam4 = make_cam(C4, "Cam4", (0.18, -4.35, 0.12), (0.0, 0.0, 0.12), lens=54.0, fstop=2.8)

# ── Worlds (vivid Zack-blue #52A4DE for S1, crushed pitch-black for S2/S3/S4!) ─
# Exact RGB(82, 164, 222) linear approx ~ (0.084, 0.371, 0.730)
w_zack_blue = make_world("WorldZackBlue", (0.065, 0.30, 0.68), (0.14, 0.48, 0.82), strength=0.95, camera_only_bg=True)
w_pitch_black = make_world("WorldPitchBlack", (0.002, 0.004, 0.010), (0.001, 0.002, 0.006), strength=1.0, camera_only_bg=False)

# Animate visibility per frame (1..4) — works natively with existing Lambda handler.py!
sc.world = w_pitch_black
for c_idx, col in enumerate((C1, C2, C3, C4), 1):
    for f in (1, 2, 3, 4):
        hv = (f != c_idx)
        for o in col.objects:
            o.hide_viewport = False
            o.hide_render = hv
            o.keyframe_insert(data_path="hide_render", frame=f)

# Key active camera via timeline markers (Lambda renders 1 frame per invoke; switch world by frame in driver OR bake separate scenes — even simpler: use a single scene World shader with keyed Mix factor on Is Camera Ray!)
w_mix = bpy.data.worlds.new("WorldMaster")
w_mix.use_nodes = True
wn = w_mix.node_tree.nodes; wl = w_mix.node_tree.links; wn.clear()
tc = wn.new("ShaderNodeTexCoord"); sep = wn.new("ShaderNodeSeparateXYZ")
cr_b = wn.new("ShaderNodeValToRGB")
cr_b.color_ramp.elements[0].position = 0.15; cr_b.color_ramp.elements[0].color = (0.13, 0.46, 0.82, 1.0)
cr_b.color_ramp.elements[1].position = 0.88; cr_b.color_ramp.elements[1].color = (0.045, 0.25, 0.62, 1.0)
bg_blue = wn.new("ShaderNodeBackground"); bg_blue.inputs["Strength"].default_value = 0.92
bg_dark = wn.new("ShaderNodeBackground"); bg_dark.inputs["Color"].default_value = (0.002, 0.004, 0.010, 1.0); bg_dark.inputs["Strength"].default_value = 0.45
bg_amb = wn.new("ShaderNodeBackground"); bg_amb.inputs["Color"].default_value = (0.012, 0.020, 0.032, 1.0); bg_amb.inputs["Strength"].default_value = 0.15
mx_bg = wn.new("ShaderNodeMixShader")
mx_cam = wn.new("ShaderNodeMixShader")
lp = wn.new("ShaderNodeLightPath")
wo = wn.new("ShaderNodeOutputWorld")
wl.new(tc.outputs["Generated"], sep.inputs["Vector"])
wl.new(sep.outputs["Z"], cr_b.inputs["Fac"])
wl.new(cr_b.outputs["Color"], bg_blue.inputs["Color"])
# mx_bg: Fac=0 -> blue (S1), Fac=1 -> pitch black (S2/3/4)
wl.new(bg_blue.outputs[0], mx_bg.inputs[1])
wl.new(bg_dark.outputs[0], mx_bg.inputs[2])
wl.new(lp.outputs["Is Camera Ray"], mx_cam.inputs["Fac"])
wl.new(bg_amb.outputs[0], mx_cam.inputs[1])
wl.new(mx_bg.outputs[0], mx_cam.inputs[2])
wl.new(mx_cam.outputs[0], wo.inputs[0])
sc.world = w_mix

for f, val in [(1, 0.0), (2, 1.0), (3, 1.0), (4, 1.0)]:
    mx_bg.inputs["Fac"].default_value = val
    mx_bg.inputs["Fac"].keyframe_insert(data_path="default_value", frame=f)

# Single animated camera (steps cleanly across 4 shots on frames 1,2,3,4!)
cam_m = make_cam(sc.collection, "MasterCam", cam1.location, (0.18, 0.0, 0.22), lens=52.0, fstop=3.2)
sc.camera = cam_m
for f, src_c, tgt in [
    (1, cam1, (0.18, 0.0, 0.22)),
    (2, cam2, (0.0, 0.0, 0.16)),
    (3, cam3, (0.0, 0.0, 0.18)),
    (4, cam4, (0.0, 0.0, 0.12)),
]:
    cam_m.location = src_c.location.copy()
    cam_m.rotation_euler = src_c.rotation_euler.copy()
    cam_m.data.lens = src_c.data.lens
    cam_m.data.dof.focus_distance = (Vector(tgt) - src_c.location).length
    cam_m.data.dof.aperture_fstop = src_c.data.dof.aperture_fstop
    cam_m.keyframe_insert("location", frame=f)
    cam_m.keyframe_insert("rotation_euler", frame=f)
    cam_m.data.keyframe_insert("lens", frame=f)
    cam_m.data.dof.keyframe_insert("focus_distance", frame=f)
    cam_m.data.dof.keyframe_insert("aperture_fstop", frame=f)
# Remove dummy cameras so nothing interferes
for dc in (cam1, cam2, cam3, cam4):
    bpy.data.objects.remove(dc, do_unlink=True)

# Force CONSTANT interpolation on all actions (exact clean frame states!)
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

for a_owner in list(bpy.data.objects) + [cam_m.data, w_mix.node_tree]:
    for fc in iter_fc(a_owner.animation_data):
        for kp in fc.keyframe_points:
            kp.interpolation = "CONSTANT"

try:
    setup_comp(sc)
except Exception as e:
    print("COMP_SKIP:", e, flush=True)

os.makedirs(os.path.dirname(OUT_BLEND), exist_ok=True)
bpy.ops.wm.save_as_mainfile(filepath=OUT_BLEND, compress=True)
print(f"SAVED_V5_PROOF={OUT_BLEND} MB={os.path.getsize(OUT_BLEND)/1e6:.2f}", flush=True)
