"""story_preview.py: New original 6-shot story preview built on potter-mug-kit engine.
Title: "The Honest Vessel" (fresh cast lead: braids, fresh staging, original story beats).

Usage:
  blender -b --factory-startup -P potter_story_preview/story_preview.py -- --shot 1 --out /work/out/raw_1.png --samples 28 --pct 50
"""
import argparse
import math
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
for sub in (".", "takes", "cast", "room"):
    p = os.path.join(HERE, sub)
    if p not in sys.path:
        sys.path.insert(0, p)

import bpy
from mathutils import Vector, Quaternion

import actor
import camlight
import clay
import fx
import set_props as studio
from common import D, at_wheel, carrier, lighter, BAT

V = Vector


def _clear_scene():
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)


def _setup_camera(scene, eye, aim, focus=None, lens=50, stop=2.8, roll=0.0):
    d = bpy.data.cameras.new("Camera")
    cam_obj = bpy.data.objects.new("Camera", d)
    scene.collection.objects.link(cam_obj)
    scene.camera = cam_obj
    d.sensor_fit = "VERTICAL"
    d.sensor_height = 36
    d.clip_start = 0.01
    d.clip_end = 60.0
    d.dof.use_dof = True
    d.dof.aperture_blades = 8

    # Parented subtle eye-light (exact Zack D / kit trick!)
    ld = bpy.data.lights.new("Eye light", "AREA")
    ld.shape = "DISK"
    ld.size = 0.34
    ld.energy = 1.6
    ld.color = (1.0, 0.97, 0.93)
    eye_l = bpy.data.objects.new("Eye light", ld)
    scene.collection.objects.link(eye_l)
    eye_l.parent = cam_obj
    eye_l.location = (0.30, 0.42, 0.05)

    E, A = V(eye), V(aim)
    F = V(focus if focus is not None else aim)
    ax = (A - E).normalized()
    q = ax.to_track_quat("-Z", "Y") @ Quaternion((0, 0, 1), math.radians(roll))
    cam_obj.location = E
    cam_obj.rotation_mode = "QUATERNION"
    cam_obj.rotation_quaternion = q
    d.lens = lens
    d.dof.focus_distance = max(0.05, (F - E).dot(ax))
    d.dof.aperture_fstop = stop
    return cam_obj


def shot_1(scene, frame=10):
    """Beat 1 (day): She got the cracked clay. Braids leans over cracked vessel, yellow rim glow."""
    room = studio.classroom()
    studio.shade_shelves(room, [(1, 0.58)])
    camlight.lighting(scene, "day")
    desk = studio.station(room, hero=True)
    wheel = V((0, 0, BAT))

    # Background classmates working quietly
    for r, x, y, yw, sd in (
        ("hero", 0.10, 1.62, -8, 1),
        ("sly", 1.38, 1.72, 7, 2),
        ("puffs", -1.42, 1.66, -4, 4),
    ):
        studio.station(room, (x, y, 0), yw, dressed=False)
        at_wheel(r, x, y, yw, 1, 30, sd)

    # Freshly cracked tall vessel right on her wheel
    vessel = clay.cracked(0.88)
    vessel.location = wheel
    vessel.rotation_euler.z = math.radians(22)
    fx.glow(vessel, (frame - 8, frame + 18), fx.YELLOW)

    # Lead character: braids
    h = actor.Actor("braids", pose="sit")
    h.place((0, 0.377), 0, seat=0.440, knees=0.27, feet={"L": (0.29, -0.30), "R": (-0.29, -0.30)})
    w = h.world
    C = wheel + V((0, 0, 0.052))

    # Hands hover back in shock right beside the cracking walls
    h.hand("L", frame, at=C + V((0.125, 0.025, 0.075)), palm=(-0.72, -0.38, -0.58),
           fingers=(0.08, -0.82, 0.55), grip="spread", elbow=w((0.44, 0.06, 0.64)))
    h.hand("R", frame, at=C + V((-0.125, 0.022, 0.078)), palm=(0.72, -0.38, -0.58),
           fingers=(-0.08, -0.82, 0.55), grip="spread", elbow=w((-0.44, 0.06, 0.64)))
    h.lean(frame, 18, 0, -2)
    h.head(frame, -4, 19, -2)
    h.gaze(frame, C)
    h.face(frame, "gasp", 0.95)
    h.alive(0.35, 2)

    e = h.lm["eyeL"][2]
    _setup_camera(
        scene,
        eye=(-0.22, -0.96, 1.12),
        aim=(0.0, -0.02, 0.81),
        focus=C,
        lens=44,
        stop=2.2,
    )
    return frame


def shot_2(scene, frame=10):
    """Beat 2 (day): Everyone told her to patch it. Macro BASIC tin (RED glow) + guilty rack focus."""
    room = studio.classroom()
    studio.shade_shelves(room, [(1, 0.58)])
    camlight.lighting(scene, "day")
    desk = studio.station(room, hero=True)
    wheel = V((0, 0, BAT))

    kids = {o.name.split(".")[0]: o for o in desk.children}
    basic = kids["BASIC"]
    lid = next(o for o in basic.children if o.name.startswith("Snap lid"))
    lid.location = (-0.02, -0.145, 0.004)
    lid.rotation_euler = (0, 0, 0)
    fx.glow([o for o in basic.children if o.name.startswith(("Rolled wall", "Foot bead"))],
            (frame - 8, frame + 18), fx.RED)

    # Background classmates
    for r, x, y, yw, sd in (("blond", -1.42, 1.66, -4, 3), ("hero", 0.25, 1.64, -6, 1)):
        studio.station(room, (x, y, 0), yw, dressed=False)
        at_wheel(r, x, y, yw, 1, 30, sd)

    ball = clay.small_ball()
    h = actor.Actor("braids", pose="sit")
    h.place((0, 0.377), 0, seat=0.440, knees=0.27, feet={"L": (0.29, -0.30), "R": (-0.29, -0.30)})
    w = h.world
    e = h.lm["eyeL"][2]

    low_r = w((-0.075, -0.30, 0.82 - h._dz + 0.12))
    h.hand("R", frame, at=low_r, palm=(0.72, -0.28, 0.15), fingers=(0.30, -0.45, 0.80),
           grip="pinch", point="pinch", elbow=w((-0.44, 0.0, 0.62)))
    ball.location = low_r - V((0, 0, 0.013))
    rim = V((0.158, 0.128, BAT + 0.044))
    h.hand("L", frame, at=rim, palm=(-0.30, -0.15, -1), fingers=(-0.42, -0.90, -0.22),
           grip="rest", elbow=w((0.46, 0.16, 0.66)))

    tin_pos = V((-0.135, -0.309, studio.TABLE))
    h.lean(frame, 13, -3, 0)
    h.head(frame, 11, 12, 3)
    h.gaze(frame, tin_pos + V((0.02, 0, 0.12)))
    h.face(frame, "guilty", 1.0)
    h.alive(0.35, 5)

    _setup_camera(
        scene,
        eye=(-0.29, -0.84, 0.86),
        aim=(-0.06, -0.05, 0.82),
        focus=w((0, -0.18, e - 0.06)),
        lens=40,
        stop=2.0,
    )
    return frame


def shot_3(scene, frame=10):
    """Beat 3 (morning): Their jars looked flawless. Blond & Puffs laughing loudly holding big mugs."""
    room = studio.classroom()
    studio.shade_shelves(room, [(1, 0.58)])
    camlight.lighting(scene, "morning")

    # Hero tray partially visible in near foreground with small honest mug
    b = carrier("braids", -1.18, 2.52, 10, frame, room, tiny=True, mug_yaw=-62)
    b.lean(frame, 4)
    b.head(frame, -14, 14, -2)
    b.gaze(frame, b.spot)
    b.face(frame, "sad", 0.85)
    b.alive(0.3, 1)

    # Blond and Puffs laughing with open mouths, teeth & raised cheeks
    bl = carrier("blond", -0.58, 2.38, -14, frame, room, mug_yaw=165, colour="A97A6A")
    bl.lean(frame, 2, -2, -4)
    bl.head(frame, -22, -6, 3)
    bl.shrug(frame, 4)
    bl.gaze(frame, b.world((0, -0.12, b.lm["eyeL"][2])))
    bl.face(frame, "howl", 1.0)
    bl.alive(0.4, 2)

    pf = carrier("puffs", -0.02, 2.42, -20, frame, room, mug_yaw=30, colour="B08472")
    pf.lean(frame, 4, 2, -3)
    pf.head(frame, -16, -2, -4)
    pf.shrug(frame, 3)
    pf.gaze(frame, b.world((0, -0.12, b.lm["eyeL"][2])))
    pf.face(frame, "laugh", 0.95)
    pf.alive(0.4, 3)

    bl_eyes = bl.world((0, -0.12, bl.lm["eyeL"][2]))
    _setup_camera(
        scene,
        eye=(-1.42, 1.56, 1.38),
        aim=(-0.44, 2.36, 1.28),
        focus=bl_eyes,
        lens=44,
        stop=3.2,
    )
    return frame


def shot_4(scene, frame=10):
    """Beat 4 (evening): Secret heat-lamp test. Moody blue/amber room + GREEN glowing pure core."""
    room = studio.classroom()
    camlight.lighting(scene, "evening")
    bench = next(o for o in room.children if o.name.startswith("Worktable"))
    bucket = next(o for o in bench.children if o.name.startswith("SPECIAL"))

    origin = V((*studio.LAMP_XY, 0))
    d = D(180)
    bw = lambda x, y, z: origin + d(x, y, z)

    for o in [bench] + list(bench.children_recursive):
        if o.type == "MESH" and o.name.startswith("Maple slab"):
            o.data = o.data.copy()
            o.data.materials[0] = studio.material("5E3D27", "wood")
        if o.type == "MESH" and o.parent and o.parent.name.startswith("Kiln tray") and o.name.startswith("Turned edge"):
            o.data = o.data.copy()
            o.data.materials[0] = studio.material("4A4E53", "metal", 0.42)

    bucket.location = (0.454, 0.054, studio.BENCH_Z)
    bucket.rotation_euler.z = math.radians(-8)

    # Cracked crust revealing pure glowing green core in teacher's hand
    centre = studio.group(bench, "Clay in transit")
    centre.location = (0.148, 0.106, 1.535)
    centre.scale = (1.0, 1.0, 1.0)
    shell = clay.crust(0.92)
    shell.parent = centre
    shell.location = (0, 0, -0.050)
    for i, part in enumerate(shell.children):
        if part.name.startswith("Soft heart"):
            part.location.z = 0.035
            fx.glow(part, (frame - 8, frame + 18), fx.GREEN)
        else:
            drop = 0.28 + 0.20 * ((i * 37) % 83) / 82
            part.location.z = -1.6 * drop * drop
            r1, r2 = math.sin(i * 12.9 + 1.3), math.cos(i * 37.7 + 0.7)
            part.location.x, part.location.y = 0.12 * r1 * drop, 0.08 * r2 * drop
            part.rotation_euler = (3.5 * r2 * drop, 4.0 * r1 * drop, 5.0 * r1 * drop)

    teacher = actor.Actor("teacher", pose="stand")
    teacher.place(bw(0.230, 0.520, 0), 180)
    teacher.hand("L", frame, bw(0.525, 0.328, 1.015), d(-0.55, 0, -0.8), d(-0.08, -0.6, -0.8),
                 "rest", elbow=bw(0.78, 0.48, 1.17))
    core_grip = ([(44, 44, 18), (56, 52, 26), (66, 60, 32), (74, 66, 36)], (46, 22, 23), 2)
    at = V((0.148, 0.106, 1.535)) + V((0.011, 0.002, -0.006))
    teacher.hand("R", frame, bw(*at), d(-0.60, 0.36, 0.77), d(0.55, -0.50, 0.66),
                 core_grip, "pinch", elbow=bw(-0.42, 0.16, 0.45))

    # Hide lamp reflector so close-up portrait stays unobstructed (like t4.py)
    lamp = next(o for o in bench.children_recursive if o.name.startswith("Reflector")).parent
    for o in [lamp] + list(lamp.children_recursive):
        if o.type == "MESH":
            o.hide_render = True
            o.hide_viewport = True

    q = bpy.data.lights.new("Lamp from below", "AREA")
    q.size = 0.14
    q.color = (1.0, 0.28, 0.05)
    q.energy = 8.2
    up = bpy.data.objects.new("Lamp from below", q)
    scene.collection.objects.link(up)
    up.location = bw(-0.06, -0.20, 1.22)
    up.rotation_euler = (bw(0.13, 0.12, 1.50) - up.location).to_track_quat("-Z", "Y").to_euler()
    up.visible_glossy = False
    up.visible_camera = False

    teacher.lean(frame, 6, 1, 0)
    teacher.head(frame, -3, 19, 3)
    teacher.gaze(frame, bw(0.148, 0.106, 1.535))
    teacher.face(frame, "think", 0.68)
    teacher.alive(0.35, 4)

    _setup_camera(
        scene,
        eye=bw(0.12, -0.60, 1.46),
        aim=bw(0.165, 0.15, 1.55),
        focus=bw(0.148, 0.106, 1.535),
        lens=48,
        stop=2.2,
    )
    return frame


def shot_5(scene, frame=10):
    """Beat 5 (day): The cheap patch failed first. Sly smirk beside RED glowing BASIC tin, teacher watching."""
    room = studio.classroom()
    studio.shade_shelves(room, [(1, 0.58)])
    camlight.lighting(scene, "day")

    origin = V((1.38, 1.72, 0))
    yaw = 7
    desk = studio.station(room, origin, yaw, hero=True)
    d = D(yaw)
    dw = lambda x, y, z: origin + d(x, y, z)

    girl = actor.Actor("sly", pose="sit")
    girl.place(dw(0, 0.336, 0), yaw, seat=0.440, knees=0.27, feet={"L": (0.29, -0.30), "R": (-0.29, -0.30)})

    basic = next(o for o in desk.children if o.name.startswith("BASIC"))
    lid = next(o for o in basic.children if o.name.startswith("Snap lid"))
    bed = next(o for o in basic.children if o.name.startswith("Basic clay"))
    basic.location = (-0.180, -0.224, studio.TABLE)
    lid.rotation_euler = (0, 0, 0)
    lid.location = (0, -0.166, 0.0042)
    bed.location.z = 0.071
    fx.glow([o for o in basic.children if o.name.startswith(("Rolled wall", "Foot bead"))],
            (frame - 8, frame + 18), fx.RED)

    grey = studio.material("ACA9A2", "clay")
    plug = studio.ball(desk, "Scoop of BASIC", (-0.173, -0.212, 0.718), (0.035, 0.031, 0.027), grey, 36, 20)
    centre = dw(0, 0, BAT + 0.041)
    girl.hand("L", frame, centre + d(0.037, -0.047, 0.004), d(-1, -0.05, -0.08),
              d(-0.14, -1, -0.16), "press", "tips", elbow=dw(0.409, 0.355, 0.636))
    girl.hand("R", frame, desk.location + girl.R @ V((-0.171, -0.224, 0.712)),
              girl.R @ V((0.15, 0.12, -1)), girl.R @ V((0, -0.96, -0.41)),
              "dig", "tips", elbow=girl.world((-0.39, -0.13, 0.97)))

    # Watching teacher softly blurred behind her shoulder
    teacher = actor.Actor("teacher", pose="stand")
    teacher.place(dw(-0.55, 1.35, 0), 178)
    for sd, sg in (("L", 1), ("R", -1)):
        teacher.hand(sd, frame, teacher.world((sg * 0.035, 0.185 + 0.016 * sg, 1.156 + 0.013 * sg)),
                     teacher.R @ V((0, -sg, 0.15)), teacher.R @ V((-sg, 0.06, -0.15)),
                     "rest", elbow=teacher.world((sg * 0.48, 0.33, 1.17)))
    teacher.head(frame, -10, 6, 0)
    teacher.gaze(frame, dw(0, 0.336, 1.1))
    teacher.face(frame, "focus", 0.6)
    lighter(teacher)

    girl.lean(frame, 18, -3, 2)
    girl.head(frame, -12, 10, -3)
    girl.gaze(frame, dw(-0.55, 1.35, 1.55))
    girl.face(frame, "sly", 1.0)
    girl.alive(0.35, 6)

    ge = girl.world((0, -0.12, girl.lm["eyeL"][2]))
    _setup_camera(
        scene,
        eye=dw(0.34, -0.82, 1.06),
        aim=dw(-0.08, 0.18, 0.96),
        focus=ge,
        lens=44,
        stop=2.2,
    )
    return frame


def shot_6(scene, frame=10):
    """Beat 6 (morning): Only the honest one survived. Low-angle payoff: braids beams proud with yellow-rimmed vessel + A+."""
    room = studio.classroom()
    studio.shade_shelves(room, [(1, 0.58)])
    camlight.lighting(scene, "morning")

    boy_or_hero = carrier("braids", -1.30, 2.45, 6, frame, room, tiny=True, mug_yaw=-66)
    boy_or_hero.mug.location = boy_or_hero.spot + V((-0.055, 0.035, 0.0004))
    note = boy_or_hero.spot + V((0.030, -0.045, 0.001))
    studio.grade_note(room, note, yaw=-78)
    mug = boy_or_hero.mug.location.copy() + V((0, 0, studio.TINY * 0.5))
    fx.glow(boy_or_hero.mug, (frame - 8, frame + 18), fx.YELLOW)

    teacher_eyes = V((-1.16, 1.77, 1.58))
    hero_eyes = boy_or_hero.world((0, -0.12, boy_or_hero.lm["eyeL"][2]))

    boy_or_hero.lean(frame, 1, 0, 0)
    boy_or_hero.head(frame, 3, -12, -2)
    boy_or_hero.shrug(frame, -1)
    boy_or_hero.gaze(frame, teacher_eyes)
    boy_or_hero.face(frame, "proud", 1.0)
    boy_or_hero.alive(0.35, 3)

    # Background classmates looking on silently
    for i, (role, x, y, yaw, handle, colour) in enumerate((
        ("blond", -0.66, 2.47, -4, 178, "A97A6A"),
        ("puffs", -0.03, 2.45, 5, 20, "B08472"),
    )):
        kid = carrier(role, x, y, yaw, frame, room, mug_yaw=handle, colour=colour)
        kid.lean(frame, 1)
        kid.head(frame, -22, 6, 0)
        kid.gaze(frame, mug)
        kid.face(frame, "worry", 0.42)
        kid.alive(0.3, i + 2)
        lighter(kid)

    between = mug.lerp(note, 0.42)
    _setup_camera(
        scene,
        eye=(-1.62, 1.66, 1.38),
        aim=(-1.30, 2.34, 1.26),
        focus=hero_eyes,
        lens=48,
        stop=2.2,
    )
    return frame


SHOTS = {1: shot_1, 2: shot_2, 3: shot_3, 4: shot_4, 5: shot_5, 6: shot_6}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--shot", type=int, required=True, choices=list(SHOTS))
    ap.add_argument("--out", required=True)
    ap.add_argument("--samples", type=int, default=28)
    ap.add_argument("--pct", type=int, default=50)
    args = ap.parse_args(sys.argv[sys.argv.index("--") + 1:])

    t0 = time.time()
    _clear_scene()
    s = bpy.context.scene
    camlight.configure(s, args.samples, args.pct, engine="CYCLES")
    s.frame_start, s.frame_end = 0, 40

    f = SHOTS[args.shot](s)
    s.frame_set(f)
    bpy.context.view_layer.update()

    # Built-in IK contact audit (from potter-mug-kit!)
    actor.check_reach(s, tol=0.012)

    out = os.path.abspath(args.out)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    s.render.filepath = out
    print(f"HONEST_VESSEL_BUILD_OK shot={args.shot} build_s={time.time()-t0:.2f}", flush=True)
    t1 = time.time()
    bpy.ops.render.render(write_still=True)
    print(f"HONEST_VESSEL_SHOT_{args.shot}_OK render_s={time.time()-t1:.2f} out={out}", flush=True)


if __name__ == "__main__":
    main()
