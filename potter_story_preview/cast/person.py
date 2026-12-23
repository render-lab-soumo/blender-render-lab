"""person.py: one spec -> one finished character (rig, body, eyes, teeth, lashes, brows, hair, clothes)."""
import bpy, math
import handskin
import numpy as np
from mathutils import Vector, Matrix
import bodylib as B, looks as K, hairlib as H, clothes as W
from hairlib import unit

BAKING = False
BODY_CUT = ('spine', 'breast', 'pelvis', 'root', 'upperleg', 'lowerleg', 'foot', 'toe', 'metatars')


def paint(o, idx, cast, lm):
    """lips / flush / lid shade from the anatomy, plus the rest position"""
    a = cast['arr']; C = a['co'][idx]; n = len(C)
    g = dict(a['w'].get('lips', [])); lips = np.array([g.get(int(i), 0.0) for i in idx]); eL, eR = lm['eyeL'], lm['eyeR']; r = lm['eye_r']
    fl = np.zeros(n); lid = np.zeros(n); mz = float(np.average(C[:, 2], weights=lips + 1e-9)); my = float(np.average(C[:, 1], weights=lips + 1e-9))
    for e in (eL, eR):
        s = np.sign(e[0]); ck = np.array([e[0] + s * .012, my + .010, (e[2] * .55 + mz * .45)]); fl = np.maximum(fl, np.exp(-(((C - ck) / np.array([.020, .03, .015])) ** 2).sum(1)) * .85)
        d = np.linalg.norm(C - e, axis=1); lid = np.maximum(lid, np.clip(1 - (d - r * 1.0) / (r * .85), 0, 1) * (C[:, 1] < e[1] + .004))
        ear = np.exp(-(((C - np.array([s * lm['head_bb'][1][0], e[1] + .088, e[2] - .012])) / np.array([.012, .03, .03])) ** 2).sum(1)); fl = np.maximum(fl, ear * .75)
    tip = C[np.argmin(np.where(np.abs(C[:, 0]) < .01, C[:, 1], 9))]; fl = np.maximum(fl, np.exp(-(((C - tip) / np.array([.012, .014, .010])) ** 2).sum(1)) * .8)
    who = B.dominant(cast)[idx]
    for i, w in enumerate(who):
        if w and w.startswith('finger'): fl[i] = max(fl[i], .30 if '-1' in w else .42)
    col = np.column_stack([lips, fl, lid, np.ones(n)]).astype(np.float32)
    at = o.data.attributes.new('paint', 'FLOAT_COLOR', 'POINT'); at.data.foreach_set('color', col.ravel()); az, el = polar(C, head_frame(lm)); sc = np.clip((el - hairline(38, 28, 2, -27)(az)) / 6, 0, 1) * (C[:, 2] > lm['head'][2] - .02)
    ng = dict(a['w'].get('fingernails', [])); W.attrs(o, scalp=sc, face=np.array([1.0 if (w or '').startswith(('head', 'jaw', 'oris', 'oculi', 'levator', 'orbic', 'special', 'temporalis', 'risorius', 'tongue', 'neck')) else .18 for w in B.dominant(cast)[idx]]), nail=np.array([ng.get(int(i), 0.0) for i in idx]), **handskin.attributes(cast, C, idx))


def eyes(cast, lm, iris, coll):
    m = K.eye(cast['name'] + '_eye', iris); out = []
    for s, e in (('L', lm['eyeL']), ('R', lm['eyeR'])):
        r = lm['eye_r'] * 1.0; nu, nv = 48, 40; V, A, Z = [], [], []
        for i in range(nv + 1):
            t = math.pi * (i / nv) ** 1.25
            for j in range(nu):
                p = 2 * math.pi * j / nu; bulge = 1 + .035 * max(0, 1 - (t / .52) ** 2)
                V.append((e[0] + r * bulge * math.sin(t) * math.cos(p), e[1] - r * bulge * math.cos(t), e[2] + r * bulge * math.sin(t) * math.sin(p))); A.append(t); Z.append(j / nu)
        F = [(i * nu + j, i * nu + (j + 1) % nu, (i + 1) * nu + (j + 1) % nu, (i + 1) * nu + j) for i in range(nv) for j in range(nu)]
        me = bpy.data.meshes.new('eye'); me.from_pydata(V, [], F); o = bpy.data.objects.new(f"{cast['name']}_eye{s}", me); coll.objects.link(o)
        for nm, v in (('ang', A), ('azi', Z)): me.attributes.new(nm, 'FLOAT', 'POINT').data.foreach_set('value', np.asarray(v, np.float32))
        me.materials.append(m); me.polygons.foreach_set('use_smooth', [True] * len(F))
        o.vertex_groups.new(name='eye.' + s).add(list(range(len(V))), 1.0, 'REPLACE'); B.bind(o, cast['rig']); out.append(o)
    return out


def lashes(cast, S, lm, mat, coll, rng, upper=.0056, lower=.0022, n=88):
    C = cast['arr']['co']; P = []
    for e, lo in ((lm['eyeL'], 14742), (lm['eyeR'], 14867)):
        q = C[lo:lo + 125]; d = q - e; rad = np.linalg.norm(d, axis=1)
        for up in (True, False):
            m = (d[:, 2] > -.001) if up else (d[:, 2] <= .001); near = m & (rad < np.percentile(rad[m], 45)); o = np.argsort(d[near][:, 0]); line = H_line(q[near][o])
            t = np.sort(rng.random(n if up else int(n * .55))) * .92 + .05
            root = np.column_stack([np.interp(t, np.linspace(0, 1, len(line)), line[:, i]) for i in range(3)]); sx = np.sign(e[0]); out_ = (root[:, 0] - e[0]) * sx / (lm['eye_r'])
            L = (upper if up else lower) * (.75 + .35 * np.clip(out_ + .4, 0, 1.2)) * (.85 + .3 * rng.random(len(t))); fan = np.column_stack([sx * (.15 + .55 * out_), -np.ones(len(t)), (.10 if up else -.45) * np.ones(len(t))]); fan = unit(fan)
            K_ = 6; R = np.zeros((len(t), K_, 3)); R[:, 0] = root + np.array([0, .0006, 0]); dd = fan.copy()
            for k in range(1, K_): dd = unit(dd + np.array([0, 0, (.42 if up else -.05)])); R[:, k] = R[:, k - 1] + dd * L[:, None] / (K_ - 1)
            P.append(R)
    P = np.vstack(P); ti, ba = nearest(S, P[:, 0]); rad = np.linspace(.00015, .00002, 6)[None]
    return H.on_face(cast['name'] + '_lashes', S, ti, ba, P, rad, mat, coll, cast['rig'])


def H_line(q):
    x = q[:, 0]; t = np.linspace(x.min(), x.max(), 24); return np.column_stack([t, np.interp(t, x, q[:, 1]), np.interp(t, x, q[:, 2])])


def nearest(S, P):
    ti = np.empty(len(P), int); ba = np.empty((len(P), 3))
    for i, p in enumerate(P):
        loc, nn, k, d = S.bvh.find_nearest(Vector(p)); ti[i] = k; A, Bb, C = S.co[S.tri[k]]; v0, v1, v2 = Bb - A, C - A, np.array(loc) - A
        d00, d01, d11, d20, d21 = v0 @ v0, v0 @ v1, v1 @ v1, v2 @ v0, v2 @ v1; dn = d00 * d11 - d01 * d01 + 1e-18; v = (d11 * d20 - d01 * d21) / dn; w = (d00 * d21 - d01 * d20) / dn; ba[i] = (1 - v - w, v, w)
    return ti, ba


def brows(cast, S, lm, mat, coll, rng, thick=.0085, n=760, lift=.88, arch=.15, length=.0068, inner=1.02, outer=1.46, dens=1.0, flat=1.0):
    """single hairs, sparse and upright beside the nose, full in the middle, thinning out toward the temple; no hard edge anywhere"""
    P = []; fade = lambda x: np.clip(x, 0, 1) ** 2 * (3 - 2 * np.clip(x, 0, 1))
    for e in (lm['eyeL'], lm['eyeR']):
        s = np.sign(e[0]); r = lm['eye_r']; t = rng.random(int(n * dens)); t = t[rng.random(len(t)) < (.10 + .90 * fade(t / .34)) * (.12 + .88 * fade((1.02 - t) / .42))]
        w = thick * (.70 + .30 * fade(t / .30)) * (1 - .66 * fade((t - .45) / .55)); u = rng.normal(0, .40, len(t)); v = u[np.abs(u) < 1.15]; t, w = t[np.abs(u) < 1.15], w[np.abs(u) < 1.15]; v = v * w; t = t + rng.normal(0, .025, len(t))
        x = e[0] + s * r * (-inner + (inner + outer) * t); z = e[2] + r * (lift + arch * np.sin(math.pi * np.clip(t * .92 + .10, 0, 1)) - .34 * np.clip((t - .6) / .4, 0, 1) ** 1.5) + v
        for xx, zz, tt, vv in zip(x, z, t, v / np.maximum(w, 1e-6)):
            h = S.bvh.ray_cast(Vector((xx, e[1] - .12, zz)), Vector((0, 1, 0)))
            if h[0] is None: continue
            nn = np.array(h[1]); d = np.array([s * (.18 + 1.10 * tt), 0, 1.0 - 1.45 * tt - .7 * vv]) + rng.normal(0, .24, 3); d = unit(d - nn * (d @ nn)); L = length * (.45 + .85 * rng.random()) * (.75 + .25 * min(1, tt / .25)) * (1 - .35 * tt); q = np.array(h[0]); R = [q - nn * .0004]
            for k in range(1, 5):
                d2 = unit(d + nn * (.30 * flat - .16 * k)); q = q + d2 * L / 4; loc, n2, _, _ = S.bvh.find_nearest(Vector(q)); off = (q - np.array(loc)) @ np.array(n2)
                if off < .0004: q = np.array(loc) + np.array(n2) * .0005
                R.append(q)
            P.append(R)
    P = np.asarray(P); ti, ba = nearest(S, P[:, 0]); rad = np.array([.00007, .000085, .000075, .00005, .00002])[None]
    return H.on_face(cast['name'] + '_brows', S, ti, ba, P, rad, mat, coll, cast['rig'])


def glasses(cast, S, lm, mat, lens, coll, r=.0250):
    e = lm['eyeL']; y = e[1] - .0215; out = []; circ = lambda cx: np.array([[cx + r * math.cos(t), y + .10 * (abs(cx + r * math.cos(t)) - .03) ** 2 * 40 * .1, e[2] - .004 + r * .94 * math.sin(t)] for t in np.linspace(0, 2 * math.pi, 48, endpoint=False)])
    gx = e[0] + .0035
    for s in (1, -1):
        out.append(W.tube(f"{cast['name']}_rim{s}", circ(s * gx), .0034, .0024, mat, coll, (0, 1, 0)))
        h = S.bvh.ray_cast(Vector((s * .2, e[1] + .070, e[2] + .004)), Vector((-s, 0, 0))); ex = abs(h[0].x) + .003 if h[0] else .078
        out.append(W.tube(f"{cast['name']}_temple{s}", W.resample([[s * (gx + r * .98), y + .001, e[2] + .004], [s * (gx + r * 1.03), y + .006, e[2] + .005], [s * ((gx + r) * .62 + ex * .38 + .001), y + .030, e[2] + .005], [s * (ex + .0005), e[1] + .058, e[2] + .004], [s * (ex - .001), e[1] + .092, e[2] + .001], [s * (ex - .004), e[1] + .110, e[2] - .018]], 40, False, 8), .0034, .0026, mat, coll, (0, 0, 1), closed=False, n=8))
    h = S.bvh.ray_cast(Vector((0, e[1] - .2, e[2] + .006)), Vector((0, 1, 0))); by = min(y - .003, (h[0].y if h[0] else y) - .0028)
    out.append(W.tube(f"{cast['name']}_bridge", W.resample([[gx - r, y, e[2] + .003], [.006, by, e[2] + .0085], [-.006, by, e[2] + .0085], [-gx + r, y, e[2] + .003]], 20, False, 4), .003, .0024, mat, coll, (0, 1, 0), closed=False, n=8))
    for o in out: H.to_head(o, cast['rig'])
    return out


def beard(cast, S, lm, mat, coll, rng, n=5200, length=.0095, top=.60):
    """short full beard and moustache; the region is drawn round the mouth and along the jaw"""
    a = cast['arr']; w = dict(a['w'].get('lips', [])); L = np.array([a['co'][i] for i in w]); mz, my, mx = L[:, 2].mean(), L[:, 1].min(), L[:, 0].max(); e = lm['eyeL']; c = head_frame(lm)
    lipkd = np.array([a['co'][i] for i, x in w.items() if x > .5])
    def den(p):
        x = np.abs(p[:, 0]); back = np.clip((p[:, 1] - my) / .085, 0, 1); line = mz + (e[2] - mz) * (.12 + (top - .12) * back ** 1.3); d = np.clip((line - p[:, 2]) / .010 + .5, 0, 1)
        d *= np.clip((p[:, 2] - (mz - .068 + .012 * back)) / .012, 0, 1) * np.clip((.012 + e[1] + .088 - p[:, 1]) / .012, 0, 1)
        dl = np.min(np.linalg.norm(p[:, None] - lipkd[None], axis=2), axis=1) if len(p) < 40000 else 1; d *= np.clip((dl - .0015) / .003, 0, 1)
        mo = np.exp(-(((p[:, 2] - mz - .0145) / .0060) ** 2)) * np.clip((mx * 1.05 - x) / .008, 0, 1) * (p[:, 1] < my + .03); return np.maximum(d, mo * np.clip((dl - .001) / .002, 0, 1))
    ti, ba, pt, no = S.sample(n, den, rng); g = np.array([0, -.10, -1.0]) + np.column_stack([np.sign(pt[:, 0]) * .35, np.zeros(len(pt)), np.zeros(len(pt))]) + rng.normal(0, .22, (len(pt), 3)); d = unit(no * .42 + unit(g) * .90)
    ln = length * (.6 + .7 * rng.random(len(pt))) * (.55 + .55 * np.clip((mz + .02 - pt[:, 2]) / .05, 0, 1)); P = np.empty((len(pt), 5, 3)); P[:, 0] = pt - no * .0005
    for k in range(1, 5): d = unit(d + unit(g) * .40); P[:, k] = P[:, k - 1] + d * ln[:, None] / 4
    return H.on_face(cast['name'] + '_beard', S, ti, ba, P, np.array([.00015, .00015, .00013, .0001, .00004])[None], mat, coll, cast['rig'])


def strands(cast, P, mat, coll, name, rad=(.00013, .00005), bone='head'):
    k = P.shape[1]; o = H.curves(f"{cast['name']}_{name}", P, np.linspace(rad[0], rad[1], k)[None], mat, coll); H.to_head(o, cast['rig'], bone); return o


def braid(path, rng, r=.0105, turns=5.5, per=420, K_=90, taper=.55, tail=.10):
    """a three-strand plait made of hairs, along a path (list of points)"""
    C = W.resample(path, K_, False, 6); T_ = unit(np.gradient(C, axis=0)); u = unit(np.cross(T_, np.array([0, -1.0, .15]))); v = np.cross(T_, u); s = np.linspace(0, 1, K_); q = np.minimum(s / (1 - tail), 1)
    size = r * (1 - (1 - taper) * q); size = np.where(s > 1 - tail, size * (.55 + 1.1 * (s - 1 + tail) / tail), size); mixw = np.clip((1 - tail - s) / .03, 0, 1); out = []
    for k in range(3):
        ph = 2 * math.pi * (turns * q + k / 3); ox, oy = np.sin(ph) * .95 * mixw, np.sin(2 * ph) * .52 * mixw; a = rng.random(per) * 6.283; rr = np.sqrt(rng.random(per)) * .62; tw = 1.4 * ph
        X = ox[None] + rr[:, None] * np.cos(a[:, None] + tw[None]); Y = oy[None] + rr[:, None] * np.sin(a[:, None] + tw[None]) * .9; J = np.cumsum(rng.normal(0, .012, (per, K_)), 1)
        out.append(C[None] + ((X + J) * size)[..., None] * u[None] + ((Y + J[:, ::-1]) * size)[..., None] * v[None])
    return np.vstack(out)


def head_frame(lm):
    """centre of the skull + radii: strands are placed by direction from here (azimuth 0 = face, elevation)"""
    lo, hi = lm['head_bb']; e = lm['eyeL']; return np.array([0, (lo[1] + hi[1]) / 2 + .012, e[2] + .012])


def polar(p, c):
    d = p - c; az = np.degrees(np.arctan2(np.abs(d[:, 0]), -d[:, 1])); el = np.degrees(np.arctan2(d[:, 2], np.hypot(d[:, 0], d[:, 1]))); return az, el


def hairline(front=36, temple=25, side=2, nape=-34):
    """lowest elevation where hair grows, by azimuth from the face"""
    A = [0, 28, 48, 62, 74, 92, 108, 128, 150, 180]; E = [front, front - 3, temple + 4, temple - 6, side + 2, side + 12, side - 8, nape + 14, nape + 2, nape]
    return lambda az: np.interp(az, A, E)


def scalp_density(c, line, soft=5.0):
    def f(p):
        az, el = polar(p, c); el = el + 2.6 * np.sin(p[:, 0] * 210 + 1.3) * np.cos(p[:, 1] * 150) + 1.4 * np.sin(p[:, 0] * 520); return np.clip((el - line(az)) / soft + .5, 0, 1)
    return f


def hair(cast, S, lm, mat, coll, style, rng, guides=620, n=13000, K_=14, line=None, clump=.62, frizz=.002, curl=None, rad=(.00011, .00004), spread=.9, lenvar=.18, name='hair', soft=5.0, bone='head', thin=.45):
    c = head_frame(lm); den = scalp_density(c, line or hairline(), soft); ti, ba, pt, no = S.sample(guides, den, rng); ln = line or hairline()
    def soft_style(p, q):
        g = style(p, q, c); az, el = polar(p, c); g['length'] = g['length'] * (thin + (1 - thin) * np.clip((el - ln(az)) / 16, 0, 1) ** .8); return g
    G = H.grow(S, pt, no, soft_style, K_, c, rng)
    P, idx = H.children(S, G, pt, den, n, rng, clump=clump, frizz=frizz, curl=curl, K=22 if curl else K_, spread=spread, lenvar=lenvar)
    k = P.shape[1]; o = H.curves(f"{cast['name']}_{name}", P, np.linspace(rad[0], rad[1], k)[None], mat, coll); H.to_head(o, cast['rig'], bone); return o


def tint_brow(o, lm, thick, lift, arch, inner, outer):
    """a soft shadow on the skin where the brow grows, so the hairs melt into the face"""
    C = W.co_of(o); f = np.zeros(len(C))
    for e in (lm['eyeL'], lm['eyeR']):
        s = np.sign(e[0]); r = lm['eye_r']; t = ((C[:, 0] - e[0]) * s / r + inner) / (inner + outer); z = e[2] + r * (lift + arch * np.sin(math.pi * np.clip(t * .92 + .10, 0, 1)) - .34 * np.clip((t - .6) / .4, 0, 1) ** 1.5)
        f = np.maximum(f, np.exp(-((C[:, 2] - z) / (thick * .62)) ** 2) * np.clip(t / .12 + .3, 0, 1) * np.clip((1.05 - t) / .35, 0, 1) * (C[:, 1] < e[1] + .02))
    W.attrs(o, browtint=f)


def tint_beard(o, cast, lm):
    a = cast['arr']; w = dict(a['w'].get('lips', [])); L = np.array([a['co'][i] for i in w]); mz, my = L[:, 2].mean(), L[:, 1].min(); C = W.co_of(o); e = lm['eyeL']; back = np.clip((C[:, 1] - my) / .085, 0, 1)
    line = mz + (e[2] - mz) * (.10 + .50 * back ** 1.3); W.attrs(o, beard=np.clip((line - C[:, 2]) / .014 + .5, 0, 1) * np.clip((C[:, 2] - (mz - .075)) / .02, 0, 1) * np.clip((e[1] + .10 - C[:, 1]) / .015, 0, 1))


def tuck(o, neck, who, long, cast):
    """skin that disappears under the shirt sinks a little, so it can never show through the cloth"""
    n = len(o.data.vertices); C = W.co_of(o); q = np.empty(n * 3, np.float32); o.data.vertices.foreach_get('normal', q); q = q.reshape(-1, 3); d = np.linalg.norm((C - neck)[:, :2], axis=1)
    k = np.clip((d - .068) / .02, 0, 1) * (C[:, 2] < neck[2] + .035); own = np.array([bool(w) and w.startswith(('clavicle', 'shoulder', 'spine', 'breast', 'upperarm01')) for w in who]); k = np.where(own, k, 0); sl = np.array([(not long) and bool(w) and w.startswith('upperarm') for w in who]); bb = cast['rig'].data.bones
    def al(p, sd): h, t = np.array(bb['upperarm01' + sd].head_local), np.array(bb['upperarm02' + sd].tail_local); d = t - h; return float((p - h) @ d / (d @ d))
    fr = np.array([al(C[i], w[-2:]) if f else 9 for i, (w, f) in enumerate(zip(who, sl))]); k = np.where(sl, np.clip((.38 - fr) / .09, 0, 1) * .75, k)
    deep = .011 + .016 * np.clip((d - .078) / .028, 0, 1) * own                 # the far rim goes deepest
    D = (-q * (k * deep)[:, None]).astype(np.float32); kb = o.data.shape_keys
    for b in (kb.key_blocks if kb else []):
        c = np.empty(n * 3, np.float32); b.points.foreach_get('co', c); b.points.foreach_set('co', (c.reshape(-1, 3) + D).ravel())
    o.data.vertices.foreach_set('co', (C + D).astype(np.float32).ravel())


def jaw_follow(t, dz=-.013, dy=.004):
    """MakeHuman leaves the tongue high when the mouth opens: let it drop with the jaw"""
    kb = t.data.shape_keys.key_blocks.get('x_mouth-open') if t.data.shape_keys else None
    if kb is None:
        if not t.data.shape_keys: t.shape_key_add(name='Basis')
        kb = t.shape_key_add(name='x_mouth-open'); kb.value = 0
    n = len(t.data.vertices); q = np.empty(n * 3, np.float32); kb.points.foreach_get('co', q); q = q.reshape(-1, 3); q[:, 2] += dz; q[:, 1] += dy; kb.points.foreach_set('co', q.ravel())


def make(spec, coll_name=None, pose=None):
    coll = bpy.data.collections.new(coll_name or spec['name']); bpy.context.scene.collection.children.link(coll); rng = np.random.default_rng(spec.get('seed', 1))
    cast = B.load(spec['name'], spec.get('eyes', 0.0)); rig = cast['rig']
    for c in list(rig.users_collection): c.objects.unlink(rig)
    coll.objects.link(rig); lm = B.landmarks(cast); nm = spec['name']; cast['lm'] = lm; cast['pose'] = pose; cast['baking'] = BAKING; who = B.dominant(cast); neck = np.array(rig.data.bones['neck01'].head_local)
    hc0 = spec['hair_col']; sk = spec['skin']; ms = K.skin(nm + '_skin', sk['base'], sk['lips'], sk.get('freckle', 0), sk.get('age', 0), sk.get('stubble'), sk.get('scalp') or spec['hair_col'][0], (spec.get('brow_col') or hc0)[0], gloss=sk.get('gloss', 1.0))
    full, fi = B.part(cast, 'body', ms, coll=coll, name=nm + '_full'); S = H.Surface(full)
    long = spec.get('long'); near = float(spec.get('neck_open', .115))
    bb = rig.data.bones
    def along(p, sd, a='lowerarm01', b='lowerarm02'):
        h, t = np.array(bb[a + sd].head_local), np.array(bb[b + sd].tail_local); d = t - h; return float((p - h) @ d / (d @ d))
    low = lambda p: .075 if p[1] < neck[1] else .028                             # behind the neck the collar sits higher
    def keep(idx, C):
        ok = np.ones(len(idx), bool)
        for i, v in enumerate(idx):
            w = (who[v] or '').split('.')[0]
            if w.startswith(BODY_CUT): ok[i] = np.linalg.norm((C[i] - neck)[:2]) < near and C[i][2] > neck[2] - low(C[i])
            elif w.startswith(('clavicle', 'shoulder')): ok[i] = np.linalg.norm((C[i] - neck)[:2]) < near and C[i][2] > neck[2] - low(C[i])
            elif w.startswith('upperarm'): ok[i] = (not long) and along(C[i], who[v][-2:], 'upperarm01', 'upperarm02') > .20
            elif long and w.startswith('lowerarm'): ok[i] = along(C[i], who[v][-2:]) > .52
        return ok
    body, bi = B.part(cast, 'body', ms, keep=keep, coll=coll, name=nm + '_body'); paint(body, bi, cast, lm); tuck(body, neck, who[bi], long, cast); sub = body.modifiers.new('Sub', 'SUBSURF'); sub.levels = 0; sub.render_levels = 2
    eyes(cast, lm, spec['iris'], coll)
    A_ = cast['arr']['co'].copy(); A_[15060:15128] += np.array([0, -.0016, -.0042], np.float32); keepco = cast['arr']['co']; cast['arr']['co'] = A_
    t, _ = B.part(cast, 'teeth', K.plain(nm + '_teeth', (.78, .74, .66), .22, .15, .5, .4), coll=coll); s = t.modifiers.new('Sub', 'SUBSURF'); s.levels = 0; s.render_levels = 2
    cast['arr']['co'] = keepco
    t, _ = B.part(cast, 'tongue', K.plain(nm + '_tongue', (.52, .16, .15), .35, .3), coll=coll); s = t.modifiers.new('Sub', 'SUBSURF'); s.levels = 0; s.render_levels = 1; jaw_follow(t)
    hc = spec['hair_col']; mh = K.hair(nm + '_hair', *hc); lash = K.hair(nm + '_lash', (.012, .008, .007), (.02, .014, .012)); lashes(cast, S, lm, lash, coll, rng, **spec.get('lash', {}))
    bw = spec.get('brow', {}); tint_brow(body, lm, bw.get('thick', .0085), bw.get('lift', .88), bw.get('arch', .15), bw.get('inner', 1.02), bw.get('outer', 1.46))
    if spec.get('beard_tint'): tint_beard(body, cast, lm)
    brows(cast, S, lm, K.hair(nm + '_brow', *(spec.get('brow_col') or hc)), coll, rng, **spec.get('brow', {})); spec['hair'](cast, S, lm, mh, coll, rng); spec['dress'](cast, S, lm, coll, rng)
    W.under(cast, body, who[bi])
    cast['full'] = full
    if not BAKING: bpy.data.objects.remove(full, do_unlink=True)
    cast['coll'] = coll; cast['body'] = body; return cast
