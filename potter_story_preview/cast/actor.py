"""actor.py: poses for the cast. Say where a hand is and which way the palm faces; the arm follows.

  a = Actor('hero', pose='sit'); a.place((x, y), yaw=0, seat=.44)            # yaw 0 looks toward -Y; seat = height of the stool top
  a.hand('R', 1, at=(x, y, z), palm=(0, 0, -1), fingers=(0, -1, 0), grip='cup', point='palm')
  a.head(1, yaw=0, pitch=20, roll=0); a.gaze(1, (x, y, z)); a.face(1, 'worry'); a.lean(1, forward=12, side=0, twist=0)
Times are film frames. The same call at two times makes a move between them (smooth)."""
import bpy, math
import numpy as np
from mathutils import Vector, Matrix, Quaternion
import person, roles

FACES = {
    'flat': {}, 'focus': {'eyebrows-left-down': .55, 'eyebrows-right-down': .55, 'eye-left-slit': .25, 'eye-right-slit': .25, 'mouth-compression': .35},
    'worry': {'mouth-open': .16, 'mouth-depression': .45, 'eyebrows-left-inner-up': 1.0, 'eyebrows-right-inner-up': 1.0, 'eye-left-opened-up': .75, 'eye-right-opened-up': .75},
    'sad': {'mouth-depression': .55, 'eyebrows-left-inner-up': .85, 'eyebrows-right-inner-up': .85, 'eye-left-opened-up': .45, 'eye-right-opened-up': .45, 'mouth-compression': .2},
    'shock': {'mouth-open': .32, 'eyebrows-left-up': .9, 'eyebrows-right-up': .9, 'eye-left-opened-up': .85, 'eye-right-opened-up': .85},
    'think': {'mouth-compression': .4, 'eyebrows-left-up': .75, 'eyebrows-right-inner-up': .4, 'mouth-pursing': .25, 'eye-left-opened-up': .55, 'eye-right-opened-up': .55},
    'smile': {'mouth-corner-puller': .85, 'eye-left-slit': .10, 'eye-right-slit': .10, 'eyebrows-left-up': .25, 'eyebrows-right-up': .25},
    'half': {'mouth-corner-puller': .55, 'eyebrows-left-up': .35, 'eyebrows-right-up': .20, 'eye-left-opened-up': .25, 'eye-right-opened-up': .25},
    'giggle': {'mouth-corner-puller': .85, 'mouth-compression': .15, 'eye-left-slit': .45, 'eye-right-slit': .45, 'eyebrows-left-up': .30, 'eyebrows-right-up': .30, 'nose-compression': .2},
    'grin': {'mouth-corner-puller': .85, 'mouth-part-later': .20, 'mouth-open': .04, 'mouth-upward-retraction': .20, 'eye-left-slit': .45, 'eye-right-slit': .45, 'eyebrows-left-up': .35, 'eyebrows-right-up': .35},
    'warm': {'mouth-corner-puller': .95, 'mouth-compression': .22, 'eyebrows-left-up': .28, 'eyebrows-right-up': .28, 'eye-left-opened-up': .30, 'eye-right-opened-up': .30},
    'laugh': {'mouth-open': .40, 'mouth-corner-puller': 1.0, 'mouth-upward-retraction': .45, 'eye-left-slit': .22, 'eye-right-slit': .22, 'eyebrows-left-up': .75, 'eyebrows-right-up': .75},
    'sly': {'mouth-corner-puller': .60, 'mouth-compression': .30, 'eye-left-slit': .50, 'eye-right-slit': .50, 'eyebrows-left-down': .30, 'eyebrows-right-extern-up': .75},
    'gasp': {'mouth-open': .30, 'mouth-depression': .30, 'mouth-upward-retraction': .18, 'eyebrows-left-inner-up': 1.0, 'eyebrows-right-inner-up': 1.0, 'eyebrows-left-up': .25, 'eyebrows-right-up': .25, 'eye-left-opened-up': .9, 'eye-right-opened-up': .9},
    'guilty': {'mouth-compression': .75, 'mouth-depression': .35, 'mouth-pursing': .15, 'eyebrows-left-inner-up': .9, 'eyebrows-right-inner-up': .9, 'eye-left-opened-up': .35, 'eye-right-opened-up': .35},
    'howl': {'mouth-open': .62, 'mouth-corner-puller': 1.0, 'mouth-upward-retraction': .65, 'eye-left-slit': .45, 'eye-right-slit': .45, 'eyebrows-left-up': .85, 'eyebrows-right-up': .85, 'nose-compression': .25},
    'beam': {'mouth-open': .015, 'mouth-corner-puller': 1.0, 'mouth-upward-retraction': .30, 'mouth-part-later': .20, 'eyebrows-left-up': .70, 'eyebrows-right-up': .70, 'eye-left-opened-up': 1.0, 'eye-right-opened-up': 1.0},
    'proud': {'mouth-open': .10, 'mouth-corner-puller': .95, 'mouth-upward-retraction': .40, 'mouth-part-later': .20, 'eyebrows-left-up': .45, 'eyebrows-right-up': .45, 'eyebrows-left-inner-up': .30, 'eyebrows-right-inner-up': .30, 'eye-left-opened-up': .55, 'eye-right-opened-up': .55},
    'relief': {'mouth-open': .14, 'mouth-pursing': .55, 'eyebrows-left-inner-up': .7, 'eyebrows-right-inner-up': .7, 'eye-left-slit': .3, 'eye-right-slit': .3},
}
# finger angles in degrees (knuckle, middle, tip) for index..little; thumb = (across the palm, flex, tip); spread
GRIPS = {
    'open': ([(8, 10, 6)] * 4, (12, 8, 5), 3), 'flat': ([(2, 4, 3)] * 4, (5, 4, 4), 2), 'rest': ([(18, 26, 14), (22, 30, 16), (26, 33, 18), (30, 36, 20)], (22, 14, 12), 2),
    'cup': ([(30, 34, 20), (32, 36, 22), (34, 38, 22), (36, 40, 24)], (38, 12, 10), 4), 'press': ([(12, 30, 22), (12, 32, 24), (14, 32, 24), (18, 34, 24)], (30, 20, 18), 6),
    'pinch': ([(48, 42, 18), (58, 48, 22), (70, 62, 30), (76, 68, 34)], (52, 22, 26), 1), 'ball': ([(42, 44, 28), (44, 46, 30), (50, 52, 32), (56, 56, 34)], (48, 24, 22), 3),
    'fist': ([(78, 92, 55), (80, 94, 55), (82, 94, 55), (84, 94, 55)], (55, 42, 40), 0), 'pointing': ([(4, 5, 3), (72, 88, 45), (76, 90, 45), (78, 90, 45)], (48, 40, 32), 0),
    'spread': ([(-4, 14, 8)] * 4, (-8, 4, 4), 13), 'tray': ([(1, 6, 4), (1, 6, 4), (1, 6, 4), (2, 7, 5)], (42, 10, 14), 5), 'plate': ([(-3, 3, 2), (-3, 3, 2), (-3, 3, 2), (-2, 4, 3)], (2, 4, 4), 9), 'dig': ([(34, 40, 30), (36, 42, 30), (38, 44, 32), (40, 46, 34)], (40, 26, 22), 2),
}


def frame(f, p):
    f = Vector(f).normalized(); p = Vector(p); p = (p - f * p.dot(f)).normalized(); return Matrix((f, p, f.cross(p))).transposed()



class Actor:
    def __init__(s, role, name=None, pose=None):
        s.cast = person.make(roles.ROLES[role], name or role, pose); s.role = role; s.rig = s.cast['rig']; s.lm = s.cast['lm']; s.b = s.rig.data.bones; s.pb = s.rig.pose.bones
        s.root = bpy.data.objects.new((name or role) + '_root', None); s.cast['coll'].objects.link(s.root); s.rig.parent = s.root
        s.meshes = [o for o in s.cast['coll'].objects if o.type == 'MESH' and o.data.shape_keys]; s.last = {}
        for p in s.pb: p.rotation_mode = 'QUATERNION'
        s._axes(); s._ik(); s.eyeT = bpy.data.objects.new(role + '_gaze', None); s.cast['coll'].objects.link(s.eyeT)
        for e in ('eye.L', 'eye.R'):                                            # each eye aims a little to its own side: near things would cross the eyes otherwise
            o = bpy.data.objects.new(f'{role}_gaze{e[-1]}', None); s.cast['coll'].objects.link(o); o.parent = s.eyeT; o.location.x = .55 * s.lm['eye' + e[-1]][0]
            c = s.pb[e].constraints.new('DAMPED_TRACK'); c.target = o; c.track_axis = 'TRACK_Y'; q = s.pb[e].constraints.new('LIMIT_ROTATION'); q.owner_space = 'LOCAL'
            q.use_limit_x = q.use_limit_y = q.use_limit_z = True; q.min_x, q.max_x = -.21, .21; q.min_y = q.max_y = 0; q.min_z, q.max_z = -.42, .42
        s._lids()
        ALL_ACTORS.append(s)
        for sd in 'LR':
            s.fingers(sd, 0, 'rest')

    def _lids(s):
        """the upper lids ride on the eyes: looking down lowers them"""
        for o in s.meshes:
            K = o.data.shape_keys.key_blocks
            for sd, side in (('L', 'left'), ('R', 'right')):
                src = K.get(f'x_eye-{side}-closure')
                if not src: continue
                co = [0.0] * (3 * len(src.data)); src.data.foreach_get('co', co); kb = o.shape_key_add(name='lid_' + sd, from_mix=False); kb.data.foreach_set('co', co)
                d = kb.driver_add('value').driver; d.type = 'SCRIPTED'; v = d.variables.new(); v.name = 'x'; v.type = 'TRANSFORMS'; g = v.targets[0]; g.id = s.rig; g.bone_target = 'eye.' + sd; g.transform_type = 'ROT_X'; g.transform_space = 'LOCAL_SPACE'
                w = d.variables.new(); w.name = 'b'; w.type = 'SINGLE_PROP'; w.targets[0].id_type = 'KEY'; w.targets[0].id = o.data.shape_keys; w.targets[0].data_path = f'key_blocks["{src.name}"].value'
                q = K.get(f'x_eye-{side}-slit'); less = ''
                if q: c = d.variables.new(); c.name = 'c'; c.type = 'SINGLE_PROP'; c.targets[0].id_type = 'KEY'; c.targets[0].id = o.data.shape_keys; c.targets[0].data_path = f'key_blocks["{q.name}"].value'; less = ' * max(.3, 1 - 2.5 * c)'
                d.expression = 'min(.42, max(0, -x * 2)) * (1 - b)' + less         # a blink takes over, a squint already lowers them

    # ---- rest anatomy of the hands
    def _axes(s):
        s.rest = {}
        for sd in 'LR':
            w = s.b['wrist.' + sd].head_local; f = lambda i, j: s.b[f'finger{i}-{j}.{sd}']
            tip = f(3, 3).tail_local; k = [f(i, 1).head_local for i in (2, 3, 4, 5)]; fd = ((k[1] + k[2]) / 2 - w).normalized(); across = (k[0] - k[3]).normalized()
            n = fd.cross(across).normalized()                                   # which side is the palm: the side the thumb tip leans to
            th = f(1, 3).tail_local - (k[0] + k[3]) / 2; n = n if n.dot(th) > 0 else -n
            s.rest[sd] = dict(w=w.copy(), fd=fd, n=n, F=frame(fd, n), palm=(k[0] + k[1] + k[2] + k[3]) / 4 * .62 + w * .38 + n * .018, across=across)

    def _ik(s):
        s.H, s.P, s.Fo, s.K = {}, {}, {}, {}; col = s.cast['coll']
        def empty(n):
            o = bpy.data.objects.new(f'{s.root.name}_{n}', None); o.rotation_mode = 'QUATERNION'; col.objects.link(o); return o
        for sd in 'LR':
            s.H[sd] = empty('hand' + sd); s.P[sd] = empty('elbow' + sd); s.Fo[sd] = empty('foot' + sd); s.K[sd] = empty('knee' + sd)
            for a, tgt, pole, tail, mid in (('upperarm', s.H[sd], s.P[sd], 'lowerarm02.', 'lowerarm01.'), ('upperleg', s.Fo[sd], s.K[sd], 'lowerleg02.', 'lowerleg01.')):
                c = s.pb[tail + sd].constraints.new('IK'); c.target = tgt; c.pole_target = pole; c.chain_count = 4; c.use_rotation = False
                for q in (a + '02.' + sd, tail + sd):
                    for ax in 'xyz': setattr(s.pb[q], 'lock_ik_' + ax, True)
                c.pole_angle = s._pole(a + '01.' + sd, mid + sd, tail + sd); c.name = 'IK'
            c = s.pb['wrist.' + sd].constraints.new('COPY_ROTATION'); c.target = s.H[sd]
            c = s.pb['foot.' + sd].constraints.new('COPY_ROTATION'); c.target = s.Fo[sd]

    def _pole(s, up, mid, tail):
        """pole angle so that a pole on the natural bend side leaves the rest pose alone"""
        A, B_, C = s.b[up].head_local, s.b[mid].head_local, s.b[tail].tail_local; ax = (C - A).normalized(); d = B_ - A; d = d - ax * d.dot(ax)
        bend = d.normalized() if d.length > 1e-4 else Vector((0, 1 if 'arm' in up else -1, 0)); base = s.b[up]; xa = base.matrix_local.to_3x3().col[0]; y = (base.tail_local - base.head_local).normalized()
        pr = (bend - y * bend.dot(y)).normalized(); xa = (xa - y * xa.dot(y)).normalized(); ang = math.atan2(y.dot(xa.cross(pr)), xa.dot(pr)); return -ang if False else -ang

    # ---- placing
    def place(s, xy, yaw=0, seat=None, z=0.0, feet=None, t=None, knees=.26):
        """standing on z, or sitting with the hips on a stool of the given height"""
        s.yaw = math.radians(yaw); hip = s.b['upperleg01.L'].head_local; s.seat = seat; dz = z if seat is None else z + seat + .085 - hip.z
        s.root.location = (xy[0], xy[1], dz); s.root.rotation_euler = (0, 0, s.yaw); s._dz = dz; s.R = Matrix.Rotation(s.yaw, 3, 'Z'); s.O = Vector((xy[0], xy[1], dz))
        if t is not None: s.root.keyframe_insert('location', frame=t); s.root.keyframe_insert('rotation_euler', frame=t)
        for sd, sg in (('L', 1), ('R', -1)):
            an = s.b['foot.' + sd].head_local
            if seat is None: fx, fy, fr = (feet or {}).get(sd, (0, 0, 0)); p = Vector((an.x * .80 + fx, an.y + fy, an.z + z - dz)); kn = Vector((an.x * 1.0 + fx * 1.6, -1.2, .5)); rot = math.radians(fr)
            else:
                fx, fy = (feet or {}).get(sd, (sg * knees * .92, -.36)); p = Vector((fx, fy, an.z + z - dz)); kn = Vector((sg * (knees + .35), -1.6, hip.z + .25)); rot = sg * math.radians(14)
            s.Fo[sd].location = s.O + s.R @ p; q = (s.R @ Matrix.Rotation(rot, 3, 'Z') @ s.b['foot.' + sd].matrix_local.to_3x3()).to_quaternion(); s.Fo[sd].rotation_quaternion = q; s.K[sd].location = s.O + s.R @ kn
            if t is not None:
                for o in (s.Fo[sd], s.K[sd]): o.keyframe_insert('location', frame=t); o.keyframe_insert('rotation_quaternion', frame=t)
        if s.role: s.relax(0 if t is None else t)
        return s

    def world(s, v): return s.O + s.R @ Vector(v)

    def relax(s, t=0):
        """arms hanging by the sides"""
        for sd, sg in (('L', 1), ('R', -1)):
            sh = s.b['upperarm01.' + sd].head_local; ln = sum(s.b[x + sd].length for x in ('upperarm01.', 'upperarm02.', 'lowerarm01.', 'lowerarm02.'))
            s.hand(sd, t, at=s.world((sh.x + sg * .055, sh.y - .03, sh.z - ln * .965)), palm=s.R @ Vector((-sg, .15, 0)), fingers=s.R @ Vector((0, -.12, -1)), grip='rest', point='wrist')

    # ---- rotations
    def _rot(s, bone, Q, t):
        m = s.b[bone].matrix_local.to_3x3(); q = (m.inverted() @ Q.to_matrix() @ m).to_quaternion(); s._quat(s.pb[bone], q, t, 'rotation_quaternion', bone)

    def _quat(s, o, q, t, path, key):
        l = s.last.get(key)
        if l is not None and l.dot(q) < 0: q = -q
        s.last[key] = q.copy(); setattr(o, path, q); o.keyframe_insert(path, frame=t)

    def lean(s, t, forward=0, side=0, twist=0):
        E = lambda k: (Matrix.Rotation(math.radians(twist * k), 3, 'Z') @ Matrix.Rotation(math.radians(forward * k), 3, 'X') @ Matrix.Rotation(math.radians(side * k), 3, 'Y')).to_quaternion()
        for b, k in (('spine05', .22), ('spine04', .22), ('spine03', .20), ('spine02', .18), ('spine01', .18)): s._rot(b, E(k), t)

    def head(s, t, yaw=0, pitch=0, roll=0):
        """pitch > 0 looks down, yaw > 0 turns to the person's left"""
        E = lambda k: (Matrix.Rotation(math.radians(yaw * k), 3, 'Z') @ Matrix.Rotation(math.radians(pitch * k), 3, 'X') @ Matrix.Rotation(math.radians(roll * k), 3, 'Y')).to_quaternion()
        for b, k in (('neck01', .18), ('neck02', .18), ('neck03', .18), ('head', .46)): s._rot(b, E(k), t)

    def gaze(s, t, at): s.eyeT.rotation_euler.z = s.yaw; s.eyeT.location = at; s.eyeT.keyframe_insert('location', frame=t)

    def shrug(s, t, up=0):
        for sd, sg in (('L', -1), ('R', 1)): s._rot('clavicle.' + sd, Matrix.Rotation(math.radians(up * sg), 3, 'Y').to_quaternion(), t)

    # ---- hands
    def fingers(s, sd, t, grip):
        g, th, spread = GRIPS[grip] if isinstance(grip, str) else grip; r = s.rest[sd]
        for i, ang in zip((2, 3, 4, 5), g):
            for j, a in zip((1, 2, 3), ang):
                b = s.b[f'finger{i}-{j}.{sd}']; d = (b.tail_local - b.head_local).normalized(); ax = d.cross(r['n']).normalized(); q = Quaternion(ax, math.radians(a))
                if j == 1: q = Quaternion(r['n'], math.radians(spread * (3.5 - i) * .6) * (1 if r['n'].dot(r['fd'].cross(r['across'])) > 0 else -1)) @ q
                s._rot(b.name, q, t)
        b1 = s.b['finger1-1.' + sd]; d = (b1.tail_local - b1.head_local).normalized(); tgt = (r['n'] * .8 - r['across'] * .55 + r['fd'] * .15).normalized()
        s._rot(b1.name, Quaternion(d.cross(tgt).normalized(), math.radians(th[0])), t)
        for j, a in ((2, th[1]), (3, th[2])):
            b = s.b[f'finger1-{j}.{sd}']; d = (b.tail_local - b.head_local).normalized(); ax = d.cross((r['n'] * .45 - r['across']).normalized()).normalized(); s._rot(b.name, Quaternion(ax, math.radians(a)), t)

    def _offset(s, sd, grip, point):
        """where the asked point of the hand sits, seen from the wrist, at rest orientation"""
        r = s.rest[sd]
        if point == 'wrist': return Vector()
        if point == 'palm': return r['palm'] - r['w']
        g, th, _ = GRIPS[grip] if isinstance(grip, str) else grip
        def tip(i, ang):
            M = Matrix.Identity(3); p = s.b[f'finger{i}-1.{sd}'].head_local.copy()
            for j, a in zip((1, 2, 3), ang):
                b = s.b[f'finger{i}-{j}.{sd}']; d = b.tail_local - b.head_local; ax = d.normalized().cross(r['n']).normalized(); M = M @ Quaternion(ax, math.radians(a)).to_matrix(); p = p + M @ d
            return p
        i1 = tip(2, g[0])
        if point == 'index': return i1 - r['w']
        if point == 'tips': return (tip(2, g[0]) + tip(3, g[1]) + tip(4, g[2])) / 3 - r['w']
        b1 = s.b['finger1-1.' + sd]; d = b1.tail_local - b1.head_local; tgt = (r['n'] * .8 - r['across'] * .55 + r['fd'] * .15).normalized(); M = Quaternion(d.normalized().cross(tgt).normalized(), math.radians(th[0])).to_matrix(); p = b1.head_local + M @ d
        for j, a in ((2, th[1]), (3, th[2])):
            b = s.b[f'finger1-{j}.{sd}']; d = b.tail_local - b.head_local; ax = d.normalized().cross((r['n'] * .45 - r['across']).normalized()).normalized(); M = M @ Quaternion(ax, math.radians(a)).to_matrix(); p = p + M @ d
        return (i1 + p) / 2 - r['w']                                             # 'pinch': between thumb and index

    def hand(s, sd, t, at, palm, fingers, grip=None, point='palm', elbow=None):
        r = s.rest[sd]; Q = frame(fingers, palm) @ r['F'].inverted(); g = grip or s.last.get('grip' + sd, 'rest'); s.last['grip' + sd] = g
        w = Vector(at) - Q @ s._offset(sd, g, point); o = s.H[sd]; o.location = w; o.keyframe_insert('location', frame=t)
        s._quat(o, (Q @ s.b['wrist.' + sd].matrix_local.to_3x3()).to_quaternion(), t, 'rotation_quaternion', 'H' + sd); s.fingers(sd, t, g)
        sg = 1 if sd == 'L' else -1; sh = s.world(s.b['upperarm01.' + sd].head_local); e = Vector(elbow) if elbow else (sh + w) / 2 + s.R @ Vector((sg * .45, .35, -.55)); s.P[sd].location = e; s.P[sd].keyframe_insert('location', frame=t); return w

    # ---- face
    def face(s, t, expr='flat', k=1.0, extra=None):
        d = {'x_' + n: v * k for n, v in FACES[expr].items()}; d.update({'x_' + n: v for n, v in (extra or {}).items()})
        for o in s.meshes:
            for kb in o.data.shape_keys.key_blocks[1:]:
                v = d.get(kb.name, 0.0)
                if v or kb.name in s.last.setdefault('used', set()): kb.value = v; kb.keyframe_insert('value', frame=t)
        for n in d:
            if n not in s.last['used']:
                s.last['used'].add(n)
                for o in s.meshes:                                               # a key first used now was 0 at every earlier face
                    kb = o.data.shape_keys.key_blocks.get(n)
                    if kb:
                        for q in s.last.get('faces', []): kb.value = 0; kb.keyframe_insert('value', frame=q)
                        kb.value = d[n]; kb.keyframe_insert('value', frame=t)
        s.last.setdefault('faces', []).append(t)

    def blink(s, t):
        for o in s.meshes:
            for n in ('x_eye-left-closure', 'x_eye-right-closure'):
                kb = o.data.shape_keys.key_blocks.get(n)
                if kb:
                    for f, v in ((t - 2, 0), (t, 1), (t + 1, 1), (t + 4, 0)): kb.value = v; kb.keyframe_insert('value', frame=f)

    def alive(s, amount=1.0, seed=0):
        """slow breathing and sway on top of the keys, so nobody ever freezes"""
        act = s.rig.animation_data and s.rig.animation_data.action
        if not act: return
        for fc in curves_of(s.rig):
            b = fc.data_path.split('"')[1] if '"' in fc.data_path else ''; a = {'spine03': .010, 'spine01': .010, 'neck02': .014, 'head': .012}.get(b)
            if a and fc.array_index in (1, 2, 3):
                m = fc.modifiers.new('NOISE'); m.strength = a * amount; m.scale = 34 + 7 * fc.array_index; m.phase = seed * 13.7 + fc.array_index * 5.1; m.depth = 1

    def attach(s, obj, sd, loc=(0, 0, 0), rot=None):
        """glue a prop to a hand: loc in metres from the wrist, in the hand's own (fingers, palm, side) axes"""
        o = s.H[sd]; r = s.rest[sd]; B0 = s.b['wrist.' + sd].matrix_local.to_3x3(); M = B0.inverted() @ r['F']; obj.parent = o; obj.matrix_parent_inverse = Matrix.Identity(4)
        obj.location = M @ Vector(loc); obj.rotation_mode = 'QUATERNION'; obj.rotation_quaternion = (M @ (rot or Matrix.Identity(3))).to_quaternion()


ALL_ACTORS = []


def check_reach(scene, tol=.012):
    """prints every hand that cannot get where it was sent (arm too short): lean more, move closer, or use the other hand"""
    bad = {}
    for a in ALL_ACTORS:
        for sd in 'LR':
            c = curves_of(a.H[sd]) if a.H[sd].animation_data else []; fr = sorted({int(k.co.x) for q in c if q.data_path == 'location' for k in q.keyframe_points if k.co.x > 0})
            for f in fr:
                scene.frame_set(f); bpy.context.view_layer.update(); w = a.rig.matrix_world @ a.pb['wrist.' + sd].head; d = (w - a.H[sd].matrix_world.translation).length
                if d > tol: bad.setdefault((a.root.name, sd), []).append(f'{f}:{d * 100:.0f}cm')
    for k, v in bad.items(): print('REACH', *k, ' '.join(v), flush=True)


def curves_of(o):
    a = o.animation_data.action
    if hasattr(a, 'fcurves') and len(getattr(a, 'fcurves')): return list(a.fcurves)
    out = []
    for l in a.layers:
        for st in l.strips:
            for cb in st.channelbags: out += list(cb.fcurves)
    return out
