"""
Crowd Child — 1-frame Blender preview test (Zack D style, max detailing)
A small child sits on the ground crying in the middle of a dense crowd.
Procedural bpy, Cycles CPU, vertical 720x1280.
Usage: blender -b --factory-startup -P build_crowd_child_preview.py -- --out /work/out/crowd_child.png --samples 48
"""
import bpy, math, os, random, sys
from mathutils import Vector, Euler

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
def arg(name, default):
    return argv[argv.index(name) + 1] if name in argv else default
OUT = os.path.abspath(arg("--out", "crowd_child.png"))
SAMPLES = int(arg("--samples", "48"))
random.seed(20261223)

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = "CYCLES"
sc.cycles.device = "CPU"
sc.cycles.samples = SAMPLES
sc.cycles.use_denoising = True
try:
    sc.cycles.denoiser = "OPENIMAGEDENOISE"
except Exception:
    pass
PCT = int(arg("--pct", "50"))
sc.render.resolution_x = 1080
sc.render.resolution_y = 1920
sc.render.resolution_percentage = PCT
sc.render.image_settings.file_format = "PNG"
sc.view_settings.view_transform = "AgX"
for lk in ("AgX - Punchy", "AgX - Medium High Contrast", "None"):
    try:
        sc.view_settings.look = lk
        break
    except Exception:
        pass

# ---------------- materials ----------------
_mats = {}
def mat(name, rgb, rough=0.75, metallic=0.0):
    if name in _mats:
        return _mats[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*rgb, 1.0)
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metallic
    _mats[name] = m
    return m

def mat_noise(name, c1, c2, scale=6.0, rough=0.9):
    if name in _mats:
        return _mats[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = rough
    tex = nt.nodes.new("ShaderNodeTexCoord")
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = scale
    noise.inputs["Detail"].default_value = 5.0
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (*c1, 1.0)
    ramp.color_ramp.elements[1].color = (*c2, 1.0)
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.25
    nt.links.new(tex.outputs["Object"], noise.inputs["Vector"])
    nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    _mats[name] = m
    return m

SKINS = [(0.45,0.28,0.18),(0.55,0.36,0.24),(0.65,0.45,0.32),(0.38,0.23,0.15),(0.72,0.52,0.38)]
SHIRTS = [(0.75,0.16,0.14),(0.10,0.30,0.65),(0.90,0.65,0.10),(0.12,0.55,0.30),(0.85,0.85,0.82),
          (0.45,0.15,0.55),(0.90,0.40,0.10),(0.15,0.15,0.18),(0.85,0.45,0.60),(0.20,0.60,0.65),
          (0.55,0.35,0.20),(0.30,0.45,0.20)]
PANTS = [(0.10,0.12,0.25),(0.15,0.15,0.16),(0.35,0.28,0.20),(0.25,0.35,0.55),(0.45,0.42,0.40)]
HAIRS = [(0.03,0.02,0.02),(0.08,0.05,0.03),(0.25,0.15,0.08),(0.45,0.42,0.40)]

# ---------------- primitive helpers ----------------
def link(obj, material=None):
    if material:
        obj.data.materials.append(material)
    return obj

def box(name, loc, dims, material, rot=(0,0,0), bevel=0.0):
    bpy.ops.mesh.primitive_cube_add(location=loc, rotation=rot)
    o = bpy.context.active_object
    o.name = name
    o.dimensions = dims
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if bevel > 0:
        mod = o.modifiers.new("bev", "BEVEL")
        mod.width = bevel
        mod.segments = 2
    return link(o, material)

def sphere(name, loc, radius, material, scale=(1,1,1)):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=radius, location=loc, segments=24, ring_count=16)
    o = bpy.context.active_object
    o.name = name
    o.scale = scale
    bpy.ops.object.shade_smooth()
    return link(o, material)

def limb(name, p1, p2, radius, material, taper=0.82):
    """Capsule-ish limb between two points (cone + sphere joints)."""
    a, b = Vector(p1), Vector(p2)
    mid = (a + b) / 2
    length = (b - a).length
    bpy.ops.mesh.primitive_cone_add(radius1=radius, radius2=radius*taper, depth=length,
                                    location=mid, vertices=14)
    o = bpy.context.active_object
    o.name = name
    o.rotation_mode = "QUATERNION"
    o.rotation_quaternion = Vector((0,0,1)).rotation_difference((b-a).normalized())
    bpy.ops.object.shade_smooth()
    link(o, material)
    sphere(name+"_j1", tuple(a), radius*0.98, material)
    sphere(name+"_j2", tuple(b), radius*taper*0.98, material)
    return o

def cyl(name, loc, radius, depth, material, rot=(0,0,0), verts=20):
    bpy.ops.mesh.primitive_cylinder_add(radius=radius, depth=depth, location=loc,
                                        rotation=rot, vertices=verts)
    o = bpy.context.active_object
    o.name = name
    bpy.ops.object.shade_smooth()
    return link(o, material)

# ---------------- ground / street ----------------
ground_mat = mat_noise("Pavement", (0.42,0.40,0.38), (0.58,0.56,0.52), scale=3.0)
box("Ground", (0, 3, -0.05), (34, 34, 0.1), ground_mat)
groove = mat("Groove", (0.22,0.21,0.20), 0.95)
for i in range(-8, 9):
    box(f"GrooveX{i}", (i*1.2, 3, 0.002), (0.035, 24, 0.006), groove)
    box(f"GrooveY{i}", (0, 3+i*1.2, 0.002), (20, 0.035, 0.006), groove)
# warm pool of light disc under child (subtle focal)
cyl("WarmPool", (0, 0, 0.004), 1.05, 0.008, mat("WarmPool", (0.72,0.60,0.42), 0.9), verts=36)
# scattered leaves / paper bits
leaf_mats = [mat("Leaf1",(0.55,0.38,0.12)), mat("Leaf2",(0.35,0.45,0.15)), mat("Paper",(0.85,0.83,0.78))]
for i in range(90):
    x, y = random.uniform(-6,6), random.uniform(-3.5,8)
    if math.hypot(x,y) < 0.55:
        continue
    box(f"Leaf{i}", (x,y,0.008), (random.uniform(0.05,0.13), random.uniform(0.04,0.09), 0.004),
        random.choice(leaf_mats), rot=(0,0,random.uniform(0,3.14)))

# ---------------- background: buildings, trees, lamps, banners ----------------
bld_cols = [(0.72,0.62,0.50),(0.62,0.55,0.48),(0.78,0.70,0.60),(0.55,0.50,0.46),(0.68,0.52,0.42)]
win_mat = mat("Window", (0.16,0.24,0.34), 0.25, 0.4)
win_lit = mat("WindowLit", (0.95,0.75,0.42), 0.4)
for bi in range(9):
    bx = -13 + bi*3.3 + random.uniform(-0.4,0.4)
    bh = random.uniform(5.5, 10.5)
    bw = random.uniform(2.4, 3.4)
    by = random.uniform(11.5, 15.5)
    box(f"Bld{bi}", (bx, by, bh/2), (bw, 2.5, bh),
        mat_noise(f"BldM{bi}", bld_cols[bi % len(bld_cols)], (0.5,0.45,0.4), scale=2.0))
    box(f"BldRoof{bi}", (bx, by, bh+0.12), (bw+0.25, 2.75, 0.24), mat("Roof",(0.35,0.28,0.24)))
    for wy in range(int(bh//1.3)):
        for wx in range(3):
            if random.random() < 0.25:
                continue
            box(f"Win{bi}_{wy}_{wx}", (bx-bw/2+0.45+wx*(bw-0.9)/2, by-1.28, 0.9+wy*1.3),
                (0.5, 0.05, 0.75), win_lit if random.random() < 0.18 else win_mat)
# side buildings for depth
for si, sx in enumerate((-8.5, 8.5)):
    box(f"SideBld{si}", (sx, 5, 3.4), (3.2, 12, 6.8), mat_noise(f"SideM{si}", (0.66,0.56,0.46), (0.5,0.44,0.38), scale=2.0))
    for wy in range(5):
        for wz in range(4):
            box(f"SideWin{si}_{wy}_{wz}", (sx + (1.63 if sx < 0 else -1.63), 1.5+wy*2.0, 1.1+wz*1.4),
                (0.05, 0.8, 0.85), win_mat)

trunk_mat = mat_noise("Trunk", (0.25,0.17,0.11), (0.38,0.27,0.18), scale=8.0)
leaf_green = [mat_noise(f"Canopy{i}", (0.10,0.32,0.12), (0.22,0.48,0.18), scale=7.0) for i in range(3)]
def tree(x, y, s=1.0):
    cyl(f"Trunk{x}", (x,y,1.1*s), 0.11*s, 2.2*s, trunk_mat)
    for k in range(6):
        sphere(f"Canopy{x}_{k}",
               (x+random.uniform(-0.7,0.7)*s, y+random.uniform(-0.5,0.5)*s, (2.6+random.uniform(0,0.9))*s),
               random.uniform(0.75,1.15)*s, random.choice(leaf_green),
               scale=(1, 0.85, 0.9))
for tx, ty, ts in [(-4.6,6.5,1.15),(4.8,7.0,1.25),(-6.5,3.0,1.0),(6.6,2.6,1.05),(-3.4,9.5,1.3),(3.6,10.0,1.2)]:
    tree(tx, ty, ts)

lamp_mat = mat("LampPost", (0.12,0.13,0.14), 0.5, 0.6)
for lx in (-3.8, 3.8):
    cyl(f"LampPole{lx}", (lx, 4.6, 1.9), 0.045, 3.8, lamp_mat)
    sphere(f"LampGlobe{lx}", (lx, 4.6, 3.9), 0.14, mat("Globe",(0.95,0.88,0.70),0.35))
# festive banner string across background
banner_cols = [(0.85,0.2,0.15),(0.95,0.7,0.1),(0.15,0.5,0.8),(0.2,0.7,0.3),(0.85,0.45,0.65)]
for i in range(17):
    t = i/16
    bx = -5.2 + t*10.4
    bz = 4.35 - math.sin(t*math.pi)*0.55
    box(f"Banner{i}", (bx, 7.8, bz), (0.34, 0.02, 0.44),
        mat(f"Ban{i%5}", banner_cols[i%5], 0.85), rot=(0, 0, math.radians(random.uniform(-6,6))))

# ---------------- people ----------------
def person(idx, x, y, facing, h=1.7, child=False):
    """Stylized detailed person. facing = yaw radians (0 = facing -Y toward camera)."""
    s = h / 1.7
    skin = mat(f"Skin{idx%5}", SKINS[idx % len(SKINS)], 0.55)
    shirt = mat(f"Shirt{idx%12}", SHIRTS[idx % len(SHIRTS)], 0.8)
    pants = mat(f"Pants{idx%5}", PANTS[idx % len(PANTS)], 0.85)
    hair_m = mat(f"Hair{idx%4}", HAIRS[idx % len(HAIRS)], 0.9)
    female = (idx % 3 == 1)
    walk = random.uniform(-1, 1)
    root = bpy.data.objects.new(f"Person{idx}", None)
    sc.collection.objects.link(root)
    root.location = (x, y, 0)
    root.rotation_euler = (0, 0, facing)
    parts = []
    def P(o):
        parts.append(o)
        return o
    hip_y = 0.86*s
    # legs (walking stride)
    for side, ph in ((-1, walk), (1, -walk)):
        hip = (side*0.10*s, 0, hip_y)
        knee = (side*0.11*s, ph*0.22*s, 0.46*s)
        foot = (side*0.11*s, ph*0.42*s, 0.05*s)
        if female and idx % 2 == 0:
            pass  # skirt covers upper legs
        else:
            P(limb(f"P{idx}Thigh{side}", hip, knee, 0.085*s, pants))
        P(limb(f"P{idx}Shin{side}", knee, foot, 0.065*s, pants if not female else skin))
        P(box(f"P{idx}Shoe{side}", (foot[0], foot[1]-0.06*s, 0.035*s),
              (0.10*s, 0.26*s, 0.07*s), mat(f"Shoe{idx%4}", [(0.9,0.9,0.9),(0.1,0.1,0.1),(0.7,0.15,0.12),(0.2,0.3,0.6)][idx%4], 0.6),
              bevel=0.02*s))
    if female and idx % 2 == 0:
        # saree/dress cone skirt
        bpy.ops.mesh.primitive_cone_add(radius1=0.30*s, radius2=0.16*s, depth=0.78*s,
                                        location=(0,0,0.52*s), vertices=20)
        sk = bpy.context.active_object; sk.name = f"P{idx}Skirt"
        bpy.ops.object.shade_smooth(); link(sk, shirt); P(sk)
    # torso (tapered)
    bpy.ops.mesh.primitive_cone_add(radius1=0.20*s, radius2=0.155*s, depth=0.62*s,
                                    location=(0,0,1.16*s), vertices=18)
    torso = bpy.context.active_object; torso.name = f"P{idx}Torso"
    torso.scale = (1.15, 0.72, 1.0)
    bpy.ops.object.shade_smooth(); link(torso, shirt); P(torso)
    # arms swinging opposite to legs
    for side, ph in ((-1, -walk), (1, walk)):
        sh = (side*0.24*s, 0, 1.40*s)
        el = (side*0.29*s, ph*0.16*s, 1.08*s)
        ha = (side*0.27*s, ph*0.30*s, 0.80*s)
        P(limb(f"P{idx}ArmU{side}", sh, el, 0.062*s, shirt))
        P(limb(f"P{idx}ArmL{side}", el, ha, 0.052*s, skin))
        P(sphere(f"P{idx}Hand{side}", ha, 0.055*s, skin, scale=(0.8,1.1,1.2)))
    # neck + head + hair + face hint
    P(cyl(f"P{idx}Neck", (0,0,1.52*s), 0.055*s, 0.12*s, skin))
    head_c = (0, 0, 1.68*s)
    P(sphere(f"P{idx}Head", head_c, 0.135*s, skin, scale=(0.92, 0.98, 1.08)))
    if female:
        P(sphere(f"P{idx}Hair", (0, 0.045*s, 1.72*s), 0.145*s, hair_m, scale=(1.0, 1.0, 1.12)))
        P(box(f"P{idx}HairBack", (0, 0.13*s, 1.38*s), (0.24*s, 0.09*s, 0.55*s), hair_m, bevel=0.04*s))
    else:
        P(sphere(f"P{idx}Hair", (0, 0.03*s, 1.735*s), 0.14*s, hair_m, scale=(0.98, 1.0, 0.88)))
        if idx % 5 == 0:  # cap
            P(cyl(f"P{idx}Cap", (0,0,1.79*s), 0.145*s, 0.07*s, shirt))
            P(box(f"P{idx}CapBrim", (0,-0.16*s,1.765*s), (0.20*s,0.14*s,0.02*s), shirt))
    # eyes (tiny, catches light in close crowd)
    eye_m = mat("Eye", (0.02,0.02,0.02), 0.3)
    for side in (-1, 1):
        P(sphere(f"P{idx}Eye{side}", (side*0.05*s, -0.125*s, 1.70*s), 0.016*s, eye_m))
    # bag / backpack on some
    if idx % 4 == 2:
        P(box(f"P{idx}Bag", (0.30*s, 0.02*s, 0.95*s), (0.12*s, 0.30*s, 0.38*s),
              mat(f"Bag{idx%3}", [(0.6,0.2,0.15),(0.15,0.3,0.5),(0.75,0.6,0.2)][idx%3], 0.85), bevel=0.03*s))
    if idx % 6 == 3:
        P(box(f"P{idx}Pack", (0, 0.19*s, 1.18*s), (0.34*s, 0.16*s, 0.46*s),
              mat(f"Pack{idx%3}", [(0.2,0.2,0.25),(0.65,0.25,0.2),(0.2,0.45,0.35)][idx%3], 0.85), bevel=0.05*s))
    for o in parts:
        o.parent = root
    return root

# crowd rings — dense, varied, clear corridor toward camera center
idx = 0
placed = []
def try_place(x, y, min_d=0.62):
    for (px, py) in placed:
        if math.hypot(x-px, y-py) < min_d:
            return False
    placed.append((x, y))
    return True

for ring_r, count in [(1.55, 9), (2.3, 13), (3.2, 17), (4.3, 20), (5.6, 22)]:
    for k in range(count):
        ang = (k / count) * math.pi * 2 + random.uniform(-0.12, 0.12)
        x = math.sin(ang) * ring_r * random.uniform(0.92, 1.1)
        y = math.cos(ang) * ring_r * 0.82 + 0.7
        if y < -1.15 and abs(x) < 1.5:
            continue  # camera corridor
        if not try_place(x, y):
            continue
        facing = math.atan2(x, -(y - 0)) + random.uniform(-0.9, 0.9)  # mostly walking past
        if random.random() < 0.35:
            facing = random.uniform(0, math.pi*2)
        h = random.uniform(1.52, 1.86)
        if idx % 11 == 5:
            h = random.uniform(1.05, 1.25)  # older kids in crowd
        person(idx, x, y, facing, h=h)
        idx += 1
# foreground blurred backs (frame edges)
for fx, fy, ff in [(-1.55,-2.6,0.25),(1.65,-2.75,-0.3),(-2.3,-1.9,0.7),(2.4,-2.0,-0.65)]:
    person(idx, fx, fy, ff, h=random.uniform(1.65,1.8)); idx += 1
print(f"CROWD_COUNT={idx}", flush=True)

# ---------------- the crying child (hero, detailed) ----------------
skin_c = mat("ChildSkin", (0.62,0.42,0.29), 0.5)
shirt_c = mat("ChildShirt", (0.92,0.62,0.08), 0.8)      # warm yellow = focal
shorts_c = mat("ChildShorts", (0.12,0.28,0.62), 0.85)
hair_c = mat("ChildHair", (0.04,0.03,0.03), 0.9)
# seated: hips low, knees up, shins down, feet flat
for side in (-1, 1):
    hip = (side*0.09, 0.05, 0.16)
    knee = (side*0.13, -0.24, 0.34)
    ankle = (side*0.13, -0.30, 0.05)
    limb(f"ChildThigh{side}", hip, knee, 0.065, shorts_c)
    limb(f"ChildShin{side}", knee, ankle, 0.048, skin_c)
    box(f"ChildShoe{side}", (side*0.13, -0.38, 0.035), (0.09, 0.22, 0.07),
        mat("ChildShoe",(0.85,0.18,0.14),0.6), bevel=0.02)
    box(f"ChildSole{side}", (side*0.13, -0.38, 0.012), (0.095, 0.23, 0.025),
        mat("Sole",(0.92,0.92,0.90),0.7), bevel=0.01)
# torso leaning forward over knees
bpy.ops.mesh.primitive_cone_add(radius1=0.155, radius2=0.12, depth=0.42,
                                location=(0, -0.02, 0.40), vertices=20)
torso = bpy.context.active_object; torso.name = "ChildTorso"
torso.scale = (1.18, 0.78, 1.0)
torso.rotation_euler = (math.radians(-24), 0, 0)
bpy.ops.object.shade_smooth(); link(torso, shirt_c)
# arms hugging shins, hands clasped
for side in (-1, 1):
    sh = (side*0.17, -0.10, 0.56)
    el = (side*0.24, -0.26, 0.34)
    ha = (side*0.05, -0.34, 0.16)
    limb(f"ChildArmU{side}", sh, el, 0.05, shirt_c)
    limb(f"ChildArmL{side}", el, ha, 0.042, skin_c)
    sphere(f"ChildHand{side}", ha, 0.045, skin_c, scale=(0.85,1.15,1.1))
# head bowed down between knees, face partly visible to camera
head_c = Vector((0, -0.17, 0.66))
sphere("ChildHead", tuple(head_c), 0.145, skin_c, scale=(0.94, 0.98, 1.06))
sphere("ChildHair", (0, -0.115, 0.715), 0.152, hair_c, scale=(1.0, 1.02, 0.95))
# ears
for side in (-1, 1):
    sphere(f"ChildEar{side}", (side*0.135, -0.16, 0.65), 0.035, skin_c, scale=(0.5,0.8,1.0))
# closed crying eyes (curved dark slits), brows, open sobbing mouth, nose, cheeks
dark = mat("FaceDark", (0.05,0.03,0.03), 0.5)
for side in (-1, 1):
    box(f"ChildEye{side}", (side*0.055, -0.30, 0.635), (0.045, 0.012, 0.010), dark,
        rot=(math.radians(18), 0, math.radians(side*-22)))
    box(f"ChildBrow{side}", (side*0.058, -0.298, 0.685), (0.05, 0.012, 0.012), dark,
        rot=(math.radians(18), 0, math.radians(side*28)))
sphere("ChildNose", (0, -0.315, 0.60), 0.022, skin_c, scale=(0.9,0.8,1.1))
sphere("ChildMouth", (0, -0.30, 0.545), 0.030, mat("Mouth",(0.35,0.10,0.10),0.45), scale=(1.15,0.55,0.85))
for side in (-1, 1):
    sphere(f"ChildCheek{side}", (side*0.085, -0.285, 0.575), 0.038,
           mat("Cheek",(0.78,0.42,0.34),0.6), scale=(1.0,0.45,0.8))
# tears: glossy droplets on cheeks + falling + puddle spots
tear_m = bpy.data.materials.new("Tear")
tear_m.use_nodes = True
tb = tear_m.node_tree.nodes["Principled BSDF"]
tb.inputs["Base Color"].default_value = (0.75, 0.88, 1.0, 1.0)
tb.inputs["Roughness"].default_value = 0.05
if "Transmission Weight" in tb.inputs:
    tb.inputs["Transmission Weight"].default_value = 0.85
elif "Transmission" in tb.inputs:
    tb.inputs["Transmission"].default_value = 0.85
for side in (-1, 1):
    for k in range(4):
        sphere(f"Tear{side}_{k}", (side*(0.055+k*0.012), -0.305+k*0.004, 0.615-k*0.045),
               0.013-k*0.0015, tear_m, scale=(0.8,0.6,1.35))
    sphere(f"TearFall{side}", (side*0.07, -0.33, 0.38), 0.014, tear_m, scale=(0.8,0.8,1.5))
    cyl(f"TearPuddle{side}", (side*0.10, -0.42, 0.006), 0.055, 0.006, tear_m, verts=20)
# small dropped toy beside child (story detail)
sphere("ToyBall", (0.42, -0.30, 0.075), 0.075, mat("ToyRed",(0.85,0.16,0.14),0.45))
cyl("ToyStripe", (0.42, -0.30, 0.075), 0.077, 0.03, mat("ToyWhite",(0.94,0.94,0.92),0.5),
    rot=(math.radians(90),0,0), verts=24)

# ---------------- sky, lights ----------------
w = bpy.data.worlds.new("DaySky")
w.use_nodes = True
wn, wl = w.node_tree.nodes, w.node_tree.links
wn.clear()
wo = wn.new("ShaderNodeOutputWorld")
bg = wn.new("ShaderNodeBackground")
bg.inputs["Strength"].default_value = 0.55
tc = wn.new("ShaderNodeTexCoord")
grad = wn.new("ShaderNodeTexGradient")
grad.gradient_type = "LINEAR"
ramp = wn.new("ShaderNodeValToRGB")
ramp.color_ramp.elements[0].color = (0.98, 0.82, 0.62, 1.0)   # warm horizon
ramp.color_ramp.elements[1].color = (0.30, 0.55, 0.88, 1.0)   # Zack blue zenith
mp = wn.new("ShaderNodeMapping")
mp.inputs["Rotation"].default_value = (math.radians(90), 0, 0)
wl.new(tc.outputs["Generated"], mp.inputs["Vector"])
wl.new(mp.outputs["Vector"], grad.inputs["Vector"])
wl.new(grad.outputs["Fac"], ramp.inputs["Fac"])
wl.new(ramp.outputs["Color"], bg.inputs["Color"])
wl.new(bg.outputs[0], wo.inputs[0])
sc.world = w

sun_d = bpy.data.lights.new("Sun", "SUN")
sun_d.energy = 4.2
sun_d.color = (1.0, 0.86, 0.68)
sun_d.angle = math.radians(2.2)
sun_o = bpy.data.objects.new("Sun", sun_d)
sun_o.rotation_euler = Euler((math.radians(52), 0, math.radians(-38)), "XYZ")
sc.collection.objects.link(sun_o)

# warm rim/spot on child vs cooler crowd
spot_d = bpy.data.lights.new("ChildSpot", "SPOT")
spot_d.energy = 55.0
spot_d.color = (1.0, 0.78, 0.52)
spot_d.spot_size = math.radians(34)
spot_d.spot_blend = 0.65
spot_d.shadow_soft_size = 0.18
spot_o = bpy.data.objects.new("ChildSpot", spot_d)
spot_o.location = (1.7, -1.9, 2.6)
spot_o.rotation_euler = (Vector((0,-0.1,0.4)) - spot_o.location).to_track_quat("-Z","Y").to_euler()
sc.collection.objects.link(spot_o)

fill_d = bpy.data.lights.new("Fill", "AREA")
fill_d.energy = 26.0
fill_d.color = (0.82, 0.90, 1.0)
fill_d.shape = "DISK"
fill_d.size = 4.0
fill_o = bpy.data.objects.new("Fill", fill_d)
fill_o.location = (-2.6, -3.2, 2.4)
fill_o.rotation_euler = (Vector((0,0.6,0.8)) - fill_o.location).to_track_quat("-Z","Y").to_euler()
sc.collection.objects.link(fill_o)

# ---------------- camera ----------------
cd = bpy.data.cameras.new("Cam")
cd.lens = 42.0
cd.sensor_width = 36.0
cd.dof.use_dof = True
cd.dof.aperture_fstop = 2.1
cam = bpy.data.objects.new("Cam", cd)
sc.collection.objects.link(cam)
cam_loc = Vector((0.12, -4.35, 1.28))
target = Vector((0, -0.05, 0.52))
cam.location = cam_loc
cam.rotation_euler = (target - cam_loc).to_track_quat("-Z", "Y").to_euler()
cd.dof.focus_distance = (Vector((0,-0.17,0.66)) - cam_loc).length
sc.camera = cam

os.makedirs(os.path.dirname(OUT) or ".", exist_ok=True)
sc.render.filepath = OUT
print(f"RENDER_START out={OUT} samples={SAMPLES} objects={len(bpy.data.objects)}", flush=True)
bpy.ops.render.render(write_still=True)
print(f"RENDER_DONE {OUT} exists={os.path.exists(OUT)}", flush=True)
