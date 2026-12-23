"""film.py: the engine. One global clock (30 fps, frame 1 = 0.0 s), six takes, one flying camera per take.

  blender -b --factory-startup -P film.py -- TAKE OUTDIR [SAMPLES=40] [PERCENT=100]
  ONLY=205,300-320   just these film frames     STEP=10   every tenth frame (a quick look)
Frames that are already in OUTDIR are skipped, so a stopped render carries on where it was."""
import bpy, sys, os, json, math, time, importlib
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
for p in ('.', 'takes', 'cast', 'room'):
    sys.path.insert(0, os.path.join(HERE, p))
from mathutils import Vector, Matrix, Quaternion

TL = json.load(open(os.path.join(HERE, 'timeline.json'), encoding='utf-8')); FPS = TL['fps']
TAKE = {t['id']: t for t in TL['takes']}
F = lambda sec: int(round(sec * FPS)) + 1                # seconds -> film frame


def ease(x):
    x = min(1.0, max(0.0, x)); return x * x * x * (x * (x * 6 - 15) + 10)


class Camera:
    """views in order; between two views the camera flies (about 0.4 s), inside a view it keeps drifting"""
    def __init__(s, take):
        s.take = TAKE[take]; s.v = []; d = bpy.data.cameras.new('Camera'); s.o = bpy.data.objects.new('Camera', d); bpy.context.scene.collection.objects.link(s.o); bpy.context.scene.camera = s.o
        d.sensor_fit = 'VERTICAL'; d.sensor_height = 36; d.clip_start = .01; d.clip_end = 60; d.dof.use_dof = True; d.dof.aperture_blades = 8
        L = bpy.data.lights.new('Eye light', 'AREA'); L.shape = 'DISK'; L.size = .34; L.energy = 1.6; L.color = (1, .97, .93); e = bpy.data.objects.new('Eye light', L); bpy.context.scene.collection.objects.link(e); e.parent = s.o; e.location = (.30, .42, .05)

    def view(s, land, eye, aim, focus=None, lens=50, stop=2.8, fly=13, push=.045, drift=(0, 0, 0), turn=(0, 0, 0), arc=(0, 0, 0), rack=None, roll=0.0, aim_arc=(0, 0, 0)):
        """land = frame where the flight ends; fly = its length; push = how much closer it creeps until the next flight;
        drift/turn move the eye/aim during the hold; arc bends the flight; rack = [(frame, focus point), ...]"""
        E, A = Vector(eye), Vector(aim); s.v.append(dict(land=land, leave0=land - fly, e0=E, a0=A, e1=E + (A - E) * push + Vector(drift), a1=A + Vector(turn), f=Vector(focus or aim), lens=lens, stop=stop, arc=Vector(arc), rack=rack or [], roll=roll, aarc=Vector(aim_arc))); return s

    def at(s, f):
        v = s.v; i = max([k for k in range(len(v)) if k == 0 or f >= v[k]['leave0']])
        def hold(k, f):
            q = v[k]; a = q['land'] if k else s.take['first']; b = v[k + 1]['leave0'] if k + 1 < len(v) else s.take['last']; x = min(1, max(0, (f - a) / max(1, b - a)))
            fo = q['f']; pts = [(a, q['f'])] + [(t, Vector(p)) for t, p in q['rack']]
            for (t0, p0), (t1, p1) in zip(pts, pts[1:]):
                if f >= t0: fo = p0.lerp(p1, ease((f - (t1 - 12)) / 12))
            return q['e0'].lerp(q['e1'], x), q['a0'].lerp(q['a1'], x), fo, q['lens'], q['stop'], q['roll']
        H = hold(i, f); q = v[i]
        if i and f < q['land']:
            x = ease((f - q['leave0']) / (q['land'] - q['leave0'])); P = hold(i - 1, f); mix = lambda a, b: a + (b - a) * x; bend = q['arc'] * (4 * x * (1 - x)); abend = q['aarc'] * (4 * x * (1 - x))
            H = (P[0].lerp(H[0], x) + bend, P[1].lerp(H[1], x) + abend, P[2].lerp(H[2], x), mix(P[3], H[3]), mix(P[4], H[4]), mix(P[5], H[5]))
        return H

    def bake(s):
        last = None; d = s.o.data; s.o.rotation_mode = 'QUATERNION'
        for f in range(s.take['first'] - 1, s.take['last'] + 2):
            e, a, fo, lens, stop, roll = s.at(f); ax = (a - e).normalized(); q = ax.to_track_quat('-Z', 'Y') @ Quaternion((0, 0, 1), math.radians(roll)); q = -q if last and last.dot(q) < 0 else q; last = q.copy()
            s.o.location = e; s.o.rotation_quaternion = q; d.lens = lens; d.dof.focus_distance = max(.05, (fo - e).dot(ax)); d.dof.aperture_fstop = stop
            for o, p in ((s.o, 'location'), (s.o, 'rotation_quaternion'), (d, 'lens'), (d.dof, 'focus_distance'), (d.dof, 'aperture_fstop')):
                (o.id_data if o is d.dof else o).keyframe_insert(('dof.' if o is d.dof else '') + p, frame=f)
        linear(s.o); linear(d)


def channels(o):
    a = o.animation_data and o.animation_data.action
    if not a: return []
    if len(getattr(a, 'fcurves', [])): return list(a.fcurves)
    return [c for l in a.layers for st in l.strips for b in st.channelbags for c in b.fcurves]


def linear(o, kind='LINEAR'):
    for c in channels(o):
        for k in c.keyframe_points: k.interpolation = kind


def family(o):
    out = [o]
    for c in o.children: out += family(c)
    return out


def show(o, first, last):
    """visible only from film frame first to last"""
    for q in family(o):
        for f, h in ((first - 400 if first > 1 else 0, True), (first, False), (last + 1, True)):
            q.hide_render = h; q.keyframe_insert('hide_render', frame=f)
        for c in channels(q):                                # only the switch is stepped, moves keep their curves
            if c.data_path == 'hide_render':
                for k in c.keyframe_points: k.interpolation = 'CONSTANT'


def steps(make, first, last, n, parent=None, pos=(0, 0, 0), a=0.0, b=1.0, keep=0, shape=lambda x: x, yaw=None):
    """a shape that changes: n versions of make(u), each shown for its slice of time; the last one stays 'keep' frames longer"""
    out = []; span = last - first + 1
    for i in range(n):
        f0 = first + round(i * span / n); f1 = first + round((i + 1) * span / n) - 1; o = make(a + (b - a) * shape(i / max(1, n - 1))); o.parent = parent; o.location = pos
        if yaw is not None: o.rotation_euler.z = yaw
        show(o, f0, f1 + (keep if i == n - 1 else 0)); out.append(o)
    return out


def key(o, t, **kw):
    for k, v in kw.items(): setattr(o, k, v); o.keyframe_insert(k, frame=t)


def spin(o, first, last, turns_per_s=1.6):
    r = o.rotation_euler.z; key(o, first, rotation_euler=(0, 0, r)); key(o, last, rotation_euler=(0, 0, r + 2 * math.pi * turns_per_s * (last - first) / FPS)); linear(o)


def save_marks(s, cam, mod, take, out):
    """where named things sit in the picture (0..1 from the top left), for the drawings the edit adds"""
    p = os.path.join(out, f'marks_{take}.json')
    if not hasattr(mod, 'marks') and take != 'T3':
        return
    from bpy_extras.object_utils import world_to_camera_view as w2c
    res = {}
    M = mod.marks() if hasattr(mod, 'marks') else {}
    for name, (a, b, fn) in M.items(): res[name] = {}
    for f in sorted({f for a, b, _ in M.values() for f in range(a, b + 1)}):
        s.frame_set(f); bpy.context.view_layer.update()
        for name, (a, b, fn) in M.items():
            if a <= f <= b: v = w2c(s, cam.o, Vector(fn())); res[name][f] = [round(v.x, 5), round(1 - v.y, 5), round(v.z, 4)]
    with open(p + '.part', 'w', encoding='utf-8') as fp:
        json.dump(res, fp)
    os.replace(p + '.part', p)


def frames_for(take):
    a, b = TAKE[take]['first'], TAKE[take]['last']; only = os.environ.get('ONLY', '').strip()
    if only:
        out = []
        for p in only.split(','):
            q = p.split('-'); out += range(int(q[0]), int(q[-1]) + 1)
        return [f for f in out if a <= f <= b]
    return list(range(a, b + 1, int(os.environ.get('STEP', 1))))


def main():
    take, out, *r = sys.argv[sys.argv.index('--') + 1:]; samples = int(r[0]) if r else 40; pct = int(r[1]) if len(r) > 1 else 100
    out = os.path.abspath(out)                                              # Blender reads a relative path from the drive's root
    s = bpy.context.scene; t0 = time.time(); fr = [f for f in frames_for(take) if not os.path.exists(os.path.join(out, f'f_{f:04d}.png'))]; os.makedirs(out, exist_ok=True)
    if not fr: print('NOTHING TO DO', take); return
    for o in list(bpy.data.objects): bpy.data.objects.remove(o, do_unlink=True)
    import camlight
    camlight.configure(s, samples, pct, os.environ.get('ENGINE', 'CYCLES')); s.frame_start, s.frame_end = 0, TL['frames'] + 10
    cam = Camera(take); mod = importlib.import_module(take.lower()); mod.build(s, cam); cam.bake(); save_marks(s, cam, mod, take, out)
    if os.environ.get('CHECK'):
        import actor; actor.check_reach(s)
    s.render.use_motion_blur = os.environ.get('BLUR', '1') == '1'; s.render.motion_blur_shutter = .5; s.render.use_persistent_data = True
    print('BUILT', take, round(time.time() - t0, 1), 's;', len(fr), 'frames to render', flush=True); t1 = time.time()
    for n, f in enumerate(fr):
        s.frame_set(f); tmp = os.path.join(out, f'part_{f:04d}.png'); s.render.filepath = tmp; bpy.ops.render.render(write_still=True); os.replace(tmp, os.path.join(out, f'f_{f:04d}.png'))
        print(f'FRAME {f} {(time.time() - t1) / (n + 1):.1f} s each, {len(fr) - n - 1} left', flush=True)


if __name__ == '__main__': main()
