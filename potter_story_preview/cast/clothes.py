"""clothes.py: garments draped from the smooth body shell (MakeHuman's tights helper), weighted like the body.

Everything is made at rest and follows the rig. Attributes: rest (position), edge (metres to the hem), dirt, seam."""
import bpy, bmesh, math, os
import numpy as np
from mathutils import Vector
import bodylib as B
from hairlib import unit
import clothfolds


def attrs(o, **kw):
    me = o.data; n = len(me.vertices)
    co = np.empty(n * 3, np.float32); me.vertices.foreach_get('co', co)
    r = me.attributes.get('rest') or me.attributes.new('rest', 'FLOAT_VECTOR', 'POINT'); r.data.foreach_set('vector', co)
    for k, v in kw.items():
        a = me.attributes.get(k) or me.attributes.new(k, 'FLOAT', 'POINT'); a.data.foreach_set('value', np.asarray(v, np.float32))
    return co.reshape(-1, 3)


def co_of(o):
    a = np.empty(len(o.data.vertices) * 3, np.float32); o.data.vertices.foreach_get('co', a); return a.reshape(-1, 3).astype(float)


def set_co(o, C):
    o.data.vertices.foreach_set('co', C.astype(np.float32).ravel()); o.data.update()


def frac(cast, bone, C):
    b = cast['rig'].data.bones[bone]; h, t = np.array(b.head_local), np.array(b.tail_local); d = t - h
    return ((C - h) @ d) / (d @ d)


def region(cast, spec):
    """spec {bone prefix: (lo, hi)} along the bone -> keep() for bodylib.part"""
    who = B.dominant(cast)
    def keep(idx, C):
        ok = np.zeros(len(idx), bool)
        for i, v in enumerate(idx):
            w = who[v]
            if w is None: continue
            for k, (lo, hi) in spec.items():
                if w.split('.')[0].startswith(k):
                    f = 0.5 if (lo, hi) == (-9, 9) else frac(cast, w, C[i])
                    ok[i] = lo <= f <= hi; break
        return ok
    return keep


ALL = (-9, 9)
_drapes = {}; KEYS = {}


def stored(cast, which, C):
    """real folds from the cloth simulation (drapes.npz) for this person in this pose, or None. They are looked up by where a
    point sits on the flat pattern: Blender numbers the points differently on processors with more or fewer threads"""
    from mathutils.kdtree import KDTree
    p = os.path.join(B.HERE, 'drapes.npz')
    if os.environ.get('DRAPE_KEYS'): KEYS[f"keys/{cast['name']}/{which}"] = C.copy()
    if not cast.get('pose') or not os.path.exists(p): return None
    if not _drapes: z = np.load(p); _drapes.update({k: z[k] for k in z.files})
    d, k = _drapes.get(f"{cast['name']}/{cast['pose']}/{which}"), _drapes.get(f"keys/{cast['name']}/{which}")
    if d is None or k is None or len(d) != len(C): return None
    t = KDTree(len(k)); [t.insert(q, i) for i, q in enumerate(k.astype(float) * 1e-4)]; t.balance(); f = [t.find(q) for q in C]
    if max(x[2] for x in f) > .004: print('DRAPE KEYS FAR OFF', cast['name'], which, round(max(x[2] for x in f), 4), flush=True); return None
    return d[[x[1] for x in f]].astype(float) * 1e-4


def denser(o, levels=1):
    """bake a subdivision into the rest mesh, keeping weights"""
    arm = [m for m in o.modifiers]
    for m in arm: o.modifiers.remove(m)
    s = o.modifiers.new('s', 'SUBSURF'); s.levels = levels; s.render_levels = levels
    dg = bpy.context.evaluated_depsgraph_get(); dg.update()
    me = bpy.data.meshes.new_from_object(o.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
    old = o.data; o.modifiers.clear(); o.data = me; bpy.data.meshes.remove(old)


def boundary(o):
    bm = bmesh.new(); bm.from_mesh(o.data); loops = []
    es = {e for e in bm.edges if e.is_boundary}
    while es:
        e = es.pop(); lp = [e.verts[0].index, e.verts[1].index]; v = e.verts[1]
        while True:
            nx = [x for x in v.link_edges if x in es]
            if not nx: break
            es.discard(nx[0]); v = nx[0].other_vert(v)
            if v.index == lp[0]: break
            lp.append(v.index)
        loops.append(lp)
    bm.free(); return loops


def edge_dist(C, loops):
    from mathutils.kdtree import KDTree
    pts = [p for lp in loops for i in range(len(lp)) for p in (C[lp[i]], (C[lp[i]] + C[lp[(i + 1) % len(lp)]]) / 2)]
    kd = KDTree(len(pts))
    for i, p in enumerate(pts): kd.insert(Vector(p), i)
    kd.balance(); return np.array([kd.find(Vector(c))[2] for c in C])


def smooth(o, C, it, f=.5, pin=None):
    e = np.empty(len(o.data.edges) * 2, np.int32); o.data.edges.foreach_get('vertices', e); e = e.reshape(-1, 2)
    n = len(C); deg = np.bincount(e.ravel(), minlength=n)[:, None]
    for _ in range(it):
        s = np.zeros_like(C); np.add.at(s, e[:, 0], C[e[:, 1]]); np.add.at(s, e[:, 1], C[e[:, 0]])
        D = C + f * (s / np.maximum(deg, 1) - C)
        if pin is not None: D[pin] = C[pin]
        C = D
    return C


def wob(P, seed, f):
    """cheap smooth noise -1..1 from summed sines"""
    r = np.random.default_rng(seed); v = np.zeros(len(P))
    for _ in range(7):
        k = r.normal(0, 1, 3) * f; v += np.sin(P @ k + r.random() * 6.28)
    return v / 3.2


def finish(o, cast, mat, thick=.0016, sub=1, corr=0):
    o.data.materials.clear(); o.data.materials.append(mat)
    B.bind(o, cast['rig'], False); o.modifiers['Armature'].use_deform_preserve_volume = False
    if corr:
        c = o.modifiers.new('Relax', 'CORRECTIVE_SMOOTH'); c.iterations = corr; c.factor = .5; c.use_only_smooth = False
    s = o.modifiers.new('Solid', 'SOLIDIFY'); s.thickness = thick; s.offset = 0
    if sub:
        d = o.modifiers.new('Sub', 'SUBSURF'); d.levels = 0; d.render_levels = sub
    o.data.polygons.foreach_set('use_smooth', [True] * len(o.data.polygons)); return o


def torso_frame(cast):
    b = cast['rig'].data.bones
    zs, ys = [], []
    for n in ('spine05', 'spine04', 'spine03', 'spine02', 'spine01', 'neck01'):
        zs.append(b[n].head_local.z); ys.append(b[n].head_local.y)
    o = np.argsort(zs); return np.array(zs)[o], np.array(ys)[o] - .035


def drape(cast, C, sel, ease, z_top, fall, flare=0.0):
    """below z_top the cloth hangs: at every angle it keeps at least the radius it had higher up"""
    zs, ys = torso_frame(cast); cy = np.interp(C[:, 2], zs, ys)
    x, y = C[:, 0], C[:, 1] - cy; th = np.arctan2(x, -y); r = np.hypot(x, y)
    nt, nz = 60, 46; z0, z1 = C[sel, 2].min(), C[sel, 2].max()
    ti = np.clip(((th + math.pi) / (2 * math.pi) * nt).astype(int), 0, nt - 1); zi = np.clip(((C[:, 2] - z0) / (z1 - z0 + 1e-6) * nz).astype(int), 0, nz - 1)
    G = np.zeros((nz, nt)); np.maximum.at(G, (zi[sel], ti[sel]), r[sel])
    for _ in range(12):                                          # fill empty cells from their neighbours
        nb = np.maximum.reduce([np.roll(G, 1, 1), np.roll(G, -1, 1), np.vstack([G[1:], G[-1:]]), np.vstack([G[:1], G[:-1]])]); G = np.where(G == 0, nb, G)
    dz = (z1 - z0) / nz; kt = int(np.clip((z_top - z0) / dz, 1, nz - 2))
    H = G.copy()
    for k in range(kt, -1, -1): H[k] = np.maximum(G[k], H[k + 1] - fall * dz)
    for _ in range(3): H = (np.roll(H, 1, 1) + H * 2 + np.roll(H, -1, 1)) / 4
    H[1:-1] = (H[:-2] + 2 * H[1:-1] + H[2:]) / 4
    fz = np.clip((C[:, 2] - z0) / dz - .5, 0, nz - 1.001); ft = ((th + math.pi) / (2 * math.pi) * nt - .5) % nt
    a, b = fz.astype(int), ft.astype(int); u, v = fz - a, ft - b; b2 = (b + 1) % nt; a2 = np.minimum(a + 1, nz - 1)
    R = (H[a, b % nt] * (1 - v) + H[a, b2] * v) * (1 - u) + (H[a2, b % nt] * (1 - v) + H[a2, b2] * v) * u
    down = np.clip((z_top - C[:, 2]) / max(1e-6, z_top - z0), 0, 1)
    R = np.maximum(R, r) + ease * (.45 + .55 * np.clip((z_top + .10 - C[:, 2]) / .14, 0, 1)) + flare * down
    k = np.where(sel, R / np.maximum(r, 1e-6), 1); D = C.copy(); D[:, 0] = x * k; D[:, 1] = cy + y * k
    return D


def sleeve(cast, C, sel, bones, side, ease, loose):
    """an even tube round the arm with a little drop on the lower side"""
    b = cast['rig'].data.bones; h = np.array(b[bones[0] + side].head_local); t = np.array(b[bones[-1] + side].tail_local)
    ax = unit(t - h); rel = C - h; s = rel @ ax; per = rel - s[:, None] * ax; r = np.linalg.norm(per, axis=1)
    if not sel.any(): return C
    rmax = np.percentile(r[sel], 80); k = np.clip(s / np.linalg.norm(t - h), 0, 1)
    want = np.maximum(r + ease, rmax * (.96 + loose * k)); low = np.array([0, 0, -1.0]) - ax * (-ax[2]); low = unit(low)
    fade = np.clip(s / .10, 0, 1); D = C.copy()
    out = h + s[:, None] * ax + unit(per) * want[:, None] + low * (.010 * loose * 4 * k)[:, None]
    D[sel] = (C + (out - C) * fade[:, None])[sel]; return D


TEE = {'spine': ALL, 'breast': ALL, 'clavicle': ALL, 'shoulder': ALL, 'upperarm01': ALL, 'upperarm02': (-1, .25), 'root': ALL, 'pelvis': ALL,
       'upperleg': ALL, 'neck01': (-3, .05)}
LONG = {**{k: v for k, v in TEE.items() if not k.startswith('upperarm')}, 'upperarm': ALL, 'lowerarm01': ALL, 'lowerarm02': (-3, .93)}
JEANS = {'pelvis': ALL, 'root': ALL, 'spine05': (-3, 1.0), 'upperleg': ALL, 'lowerleg01': ALL, 'lowerleg02': (-3, .90)}


def hang(o, cast, z_cut, drop, rings=2, flare=.10):
    """cut flat at z_cut and grow the hem straight down from that ring"""
    me = o.data; bm = bmesh.new(); bm.from_mesh(me)
    bmesh.ops.bisect_plane(bm, geom=list(bm.verts) + list(bm.edges) + list(bm.faces), plane_co=(0, 0, z_cut), plane_no=(0, 0, -1), clear_outer=True)
    es = [e for e in bm.edges if e.is_boundary and all(abs(v.co.z - z_cut) < 1e-4 for v in e.verts)]; vs = {v for e in es for v in e.verts}; c = sum((v.co for v in vs), Vector()) / len(vs)
    for k in range(rings):
        r = bmesh.ops.extrude_edge_only(bm, edges=es)['geom']; nv = [g for g in r if isinstance(g, bmesh.types.BMVert)]; es = [g for g in r if isinstance(g, bmesh.types.BMEdge)]
        for v in nv:
            d = Vector((v.co.x - c.x, v.co.y - c.y, 0)); v.co += Vector((0, 0, -drop / rings)) + d.normalized() * (drop / rings * flare)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(me); bm.free(); me.update()


def tee(cast, mat, coll, name='tee', long=False, ease=.0055, fall=.17, flare=.006, folds=.0070, dirt=False, drop=.040, loose=.42):
    spec = dict(LONG if long else TEE)
    o, _ = B.part(cast, 'tights', keep=region(cast, spec), coll=coll, with_keys=False, name=f"{cast['name']}_{name}")
    b0 = cast['rig'].data.bones; hang(o, cast, b0['upperleg01.L'].head_local.z - .012, drop); denser(o, 1); C = co_of(o)
    names = [g.name for g in o.vertex_groups]; dom = np.array([max(((g.weight, names[g.group]) for g in v.groups), default=(0, ''))[1] for v in o.data.vertices])
    pre = np.array([d.split('.')[0] for d in dom]); arm = np.char.startswith(pre.astype(str), 'upperarm') | np.char.startswith(pre.astype(str), 'lowerarm')
    left = np.char.endswith(dom.astype(str), '.L'); tor = ~arm
    chest = cast['rig'].data.bones['spine02'].head_local.z + .01
    C0 = C.copy(); n0 = np.empty(len(C) * 3, np.float32); o.data.vertices.foreach_get('normal', n0); n0 = n0.reshape(-1, 3)
    fd = np.clip((chest + .045 - C[:, 2]) / .07, 0, 1)[:, None]; C = np.where(tor[:, None], (C + n0 * ease * .8) * (1 - fd) + drape(cast, C, tor, ease, chest, fall, flare) * fd, C)
    seg = ['upperarm01', 'upperarm02'] + (['lowerarm01', 'lowerarm02'] if long else [])
    if not long:
        for s, m in (('.L', left), ('.R', ~left)): C = sleeve(cast, C, arm & m, seg, s, ease, loose)
    else:
        for s, m in (('.L', left), ('.R', ~left)):
            for sg in (seg[:2], seg[2:]):
                q = arm & m & np.isin(pre, sg); C = sleeve(cast, C, q, sg, s, ease * 1.1, .20)
    lps = boundary(o); C = smooth(o, C, 7, .5)
    for lp in lps:                                                      # even edges
        for _ in range(16): C[lp] = (np.roll(C[lp], 1, 0) + 2 * C[lp] + np.roll(C[lp], -1, 0)) / 4
    C = smooth(o, C, 3, .5, pin=np.array(sum(lps, [])))
    set_co(o, C); nn = np.empty(len(C) * 3, np.float32); o.data.vertices.foreach_get('normal', nn); nn = nn.reshape(-1, 3)
    dr = stored(cast, name, C); folds = 0 if dr is not None or cast.get('baking') else folds
    # soft vertical folds from the chest down, diagonal pulls at the armpits, bunching low on the sleeve
    down = np.clip((chest + .05 - C[:, 2]) / .25, 0, 1) * tor
    f = wob(C * np.array([1, 1, .16]), 11, 30) * down * 1.15 + .8 * wob(C * np.array([.8, .8, .5]), 5, 42) * arm + .45 * wob(C, 8, 24) * tor
    zl = C[tor, 2].min(); f += .9 * wob(C * np.array([.45, .45, 1.6]), 17, 30) * np.exp(-((C[:, 2] - zl - .10) / .05) ** 2) * tor; ap = np.exp(-((C[:, 2] - chest - .035) / .05) ** 2) * np.clip((np.abs(C[:, 0]) - .06) / .05, 0, 1); f += .8 * wob(C @ np.array([[.7, 0, .7], [0, .4, 0], [-.7, 0, .7]]) * np.array([1, 1, .3]), 23, 38) * ap
    C = C + nn * (f * folds)[:, None]; C = smooth(o, C, 1, .5)
    detail = {}
    if long and not cast.get('baking'):
        # Draw on the flat pattern, before the stored cloth and rig move it.
        relief, detail = clothfolds.sleeves(cast['rig'], mat, C, arm, left, lps)
        C += relief
    C = C if dr is None else C + dr
    if dr is not None:                                                    # a calm hem: the last centimetres are evened out
        low = C0[:, 2] < C0[:, 2].min() + .045; C = smooth(o, C, 10, .5, pin=~low)
        for lp in lps:
            if C0[lp, 2].mean() < C0[:, 2].min() + .03:
                for _ in range(14): C[lp] = (np.roll(C[lp], 1, 0) + 2 * C[lp] + np.roll(C[lp], -1, 0)) / 4
        C = smooth(o, C, 3, .5, pin=~low)
    arms = []
    if long and not cast.get('baking'): C, arms = wrists(cast, C, lps)
    set_co(o, C)
    ed = edge_dist(C, lps); z = C[:, 2]
    d = np.clip((chest - z) / .2, 0, 1) * np.clip((z - z.min() - .16) / .08, 0, 1) * (C[:, 1] < 0) if dirt else np.zeros(len(C))
    attrs(o, edge=ed, dirt=d, **detail); neck = max(lps, key=lambda l: C[l, 2].mean())
    if long:
        for lp in lps:
            c0 = C[lp].mean(0)
            if lp is neck or abs(c0[0]) < .25: continue
            ax = unit(cast['rig'].data.bones['lowerarm02' + ('.L' if c0[0] > 0 else '.R')].tail_local - cast['rig'].data.bones['lowerarm02' + ('.L' if c0[0] > 0 else '.R')].head_local); R = resample(C[lp], 48) + np.array(ax) * .006
            q = tube(f"{cast['name']}_cuff{c0[0] > 0}", R, .0050, .034, mat, coll, tuple(ax))
            if arms: set_co(q, arms[c0[0] > 0](co_of(q), (c0 + np.array(ax) * .006)))
            n = len(q.data.vertices)
            attrs(q, edge=np.ones(n), dirt=np.zeros(n), **clothfolds.cuff(co_of(q), R, ax))
            copy_weights(q, o); B.bind(q, cast['rig'], False)
    cast['neckline'] = C[neck].copy(); finish(o, cast, mat); return o, C, neck


def wrists(cast, C, lps, clear=.0027, reach=.085):
    """the end of a long sleeve narrows down to the real arm inside it, so the cuff sits on the wrist and no dark ring opens.
    Returns the points and, for each side, a function that lets a cuff follow the taper of the wrist"""
    from mathutils.bvhtree import BVHTree
    a = cast['arr']; n = B.PARTS['body'][0][1] + 1; bv = BVHTree.FromPolygons(a['co'][:n].tolist(), [list(map(int, p)) for p in a['polys'] if max(p) < n]); C = C.copy(); follow = {}
    for sd, sg in (('L', 1), ('R', -1)):
        lp = max(lps, key=lambda l: sg * C[l, 0].mean()); b = cast['rig'].data.bones['lowerarm02.' + sd]; h = np.array(b.head_local); ax = unit(np.array(b.tail_local) - h)
        def split(P): s_ = (P - h) @ ax; m = h + s_[:, None] * ax; v = P - m; r = np.linalg.norm(v, axis=1); return s_, m, v / np.maximum(r, 1e-6)[:, None], r
        def arm(m, d): return np.array([(bv.ray_cast(Vector(q), Vector(e), .09)[3] or .028) for q, e in zip(m, d)])
        s0 = float(((C[lp] - h) @ ax).mean()); s_, m, d, r = split(C); k = np.where((sg * C[:, 0] > .25) & (s_ > s0 - reach) & (r < .12))[0]
        t = np.clip((s0 - s_[k]) / reach, 0, 1); t = t * t * (3 - 2 * t); skin = arm(m[k], d[k]) + clear; r1 = np.maximum(skin + (r[k] - skin) * t, skin); C[k] = m[k] + d[k] * r1[:, None]
        C[lp] += ((s0 - (C[lp] - h) @ ax)[:, None] * ax)
        def taper(P, c0, h=h, ax=ax, split=split, arm=arm): s_, m, d, r = split(P); z = np.broadcast_to(h + float((c0 - h) @ ax) * ax, P.shape); return m + d * (r + arm(m, d) - arm(z, d))[:, None]
        follow[sg > 0] = taper
    return C, follow


def tube(name, path, w, h, mat, coll, up, closed=True, n=10, lean=0.0):
    """a flat-oval band swept along a path"""
    P = np.asarray(path, float); N = len(P); T_ = unit(np.roll(P, -1, 0) - np.roll(P, 1, 0)) if closed else unit(np.gradient(P, axis=0))
    U = unit(np.broadcast_to(up, P.shape) - T_ * (np.broadcast_to(up, P.shape) * T_).sum(1, keepdims=True)); S_ = np.cross(T_, U)
    if lean: U, S_ = U * math.cos(lean) + S_ * math.sin(lean), S_ * math.cos(lean) - U * math.sin(lean)
    an = np.linspace(0, 2 * math.pi, n, endpoint=False)
    sg = lambda x: np.sign(x) * np.abs(x) ** .7
    V = (P[:, None] + (sg(np.cos(an)) * h / 2)[None, :, None] * U[:, None] + (sg(np.sin(an)) * w / 2)[None, :, None] * S_[:, None]).reshape(-1, 3)
    F = [(i * n + j, i * n + (j + 1) % n, ((i + 1) % N) * n + (j + 1) % n, ((i + 1) % N) * n + j) for i in range(N if closed else N - 1) for j in range(n)]
    if not closed: F += [tuple(range(n))[::-1], tuple((N - 1) * n + j for j in range(n))]
    me = bpy.data.meshes.new(name); me.from_pydata(V.tolist(), [], F); o = bpy.data.objects.new(name, me); coll.objects.link(o)
    if mat: me.materials.append(mat)
    me.polygons.foreach_set('use_smooth', [True] * len(F)); return o


def resample(P, n, closed=True, it=4):
    P = np.asarray(P, float); Q = np.vstack([P, P[:1]]) if closed else P
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(Q, axis=0), axis=1))]; t = np.linspace(0, s[-1], n, endpoint=not closed)
    R = np.column_stack([np.interp(t, s, Q[:, i]) for i in range(3)])
    for _ in range(it):
        if closed: R = (np.roll(R, 1, 0) + 2 * R + np.roll(R, -1, 0)) / 4
        else: R[1:-1] = (R[:-2] + 2 * R[1:-1] + R[2:]) / 4
    return R


def copy_weights(o, src):
    """nearest-vertex weights from another garment, then bind"""
    from mathutils.kdtree import KDTree
    S = co_of(src); kd = KDTree(len(S))
    for i, p in enumerate(S): kd.insert(Vector(p), i)
    kd.balance(); acc = {}
    for i, p in enumerate(co_of(o)):
        near = kd.find_n(Vector(p), 4); W = sum(1 / (x[2] + .002) for x in near)
        for x in near:
            for g in src.data.vertices[x[1]].groups: acc.setdefault(g.group, {}).setdefault(i, 0.0); acc[g.group][i] += g.weight * (1 / (x[2] + .002)) / W
    for g, d in acc.items():
        vg = o.vertex_groups.new(name=src.vertex_groups[g].name)
        for i, w in d.items(): vg.add([i], w, 'REPLACE')


def collar(cast, shirt, C, loop, mat, coll, h=.0125, w=.0042, lift=.002):
    P = resample(C[loop], 72, it=14); Q = co_of(shirt); near = P[np.linalg.norm(Q[loop][:, None] - P[None], axis=2).argmin(1)]; Q[loop] = Q[loop] if cast.get('baking') else near; set_co(shirt, Q); P[:, 2] += lift    # the shirt's edge follows the band, so no gap opens
    o = tube(f"{cast['name']}_collar", P, w, h, mat, coll, (0, 0, 1), lean=0.0); attrs(o, edge=np.ones(len(o.data.vertices)), dirt=np.zeros(len(o.data.vertices)))
    copy_weights(o, shirt); B.bind(o, cast['rig'], False); return o


def jeans(cast, mat, coll, ease=.007, loose=.10, name='jeans', folds=.0050, spec=None, tuck_above=.030):
    o, _ = B.part(cast, 'tights', keep=region(cast, spec or JEANS), coll=coll, with_keys=False, name=f"{cast['name']}_{name}")
    denser(o, 1); C = co_of(o); b = cast['rig'].data.bones; nn = np.empty(len(C) * 3, np.float32); o.data.vertices.foreach_get('normal', nn); nn = nn.reshape(-1, 3)
    top = b['upperleg01.L'].head_local.z - .012 - tuck_above; tk = np.clip((C[:, 2] - top) / .02, 0, 1)                 # under the shirt the waist lies closer than the cloth over it
    C = C + nn * (ease * (1 - tk) - .0045 * tk)[:, None]
    for s, sg in (('.L', 1), ('.R', -1)):
        hip, knee, ank = (np.array(b[x + s].head_local) for x in ('upperleg01', 'lowerleg01', 'foot')); m = (C[:, 0] * sg > 0) & (C[:, 2] < hip[2] - .06)
        for a, c in ((hip, knee), (knee, ank)):
            q = m & (C[:, 2] <= a[2] + 1e-4) & (C[:, 2] > c[2] - (.2 if c is ank else 0)); ax = unit(c - a); rel = C - a; sx = rel @ ax; per = rel - sx[:, None] * ax; r = np.linalg.norm(per, axis=1)
            k = np.clip(sx / np.linalg.norm(c - a), 0, 1); base = .052 if a is knee else 0
            R = np.maximum(r + loose * .05, base + loose * .06 * k) if a is knee else r + loose * .06 * k
            C[q] = (a + sx[:, None] * ax + unit(per) * R[:, None])[q]
    lps = boundary(o); C = smooth(o, C, 5); set_co(o, C); dr = stored(cast, name, C); folds = 0 if dr is not None or cast.get('baking') else folds
    kz, az = b['lowerleg01.L'].head_local.z, b['foot.L'].head_local.z
    amp = .5 + 1.3 * np.exp(-((C[:, 2] - kz) / .07) ** 2) + 1.6 * np.exp(-((C[:, 2] - az - .04) / .07) ** 2) + 1.0 * np.exp(-((C[:, 2] - b['upperleg01.L'].head_local.z + .05) / .07) ** 2)
    C = C + nn * (wob(C * np.array([.55, .55, 1.5]), 21, 30) * amp * folds * (1 - tk))[:, None]; C = smooth(o, C, 1); C = C if dr is None else C + dr; set_co(o, C)
    ed = edge_dist(C, lps)
    fd = np.zeros(len(C))
    for s, sg in (('.L', 1), ('.R', -1)):
        hp, kn = np.array(b['upperleg01' + s].head_local), np.array(b['lowerleg01' + s].head_local); m = np.exp(-((C[:, 0] - (hp[0] + kn[0]) / 2) / .042) ** 2) * (C[:, 1] < hp[1]); th = np.exp(-((C[:, 2] - (hp[2] * .55 + kn[2] * .45)) / .13) ** 2); kk = .8 * np.exp(-((C[:, 2] - kn[2]) / .045) ** 2); fd = np.maximum(fd, m * np.maximum(th, kk))
    attrs(o, edge=ed, fade=fd, seam=np.exp(-((ed - .016) / .0022) ** 2), dirt=np.zeros(len(C))); finish(o, cast, mat); return o


def shoes(cast, upper, sole, lace, coll):
    """sneakers: the convex hull of the foot, rounded, on a rubber sole"""
    a = cast['arr']; who = B.dominant(cast); C = a['co']; obs = []
    for s in ('.L', '.R'):
        ankle = cast['rig'].data.bones['foot' + s].head_local
        q = np.array([w is not None and w.endswith(s) and w.split('.')[0].startswith(('foot', 'toe', 'metatars', 'lowerleg02')) for w in who[:13380]]) & (C[:13380, 2] < ankle.z + .035)
        P = C[:13380][q]; c = P.mean(0); H = (P - c) * np.array([1.12, 1.07, 1.08]) + c; H[:, 2] = np.maximum(H[:, 2], .020)
        bm = bmesh.new(); [bm.verts.new(p) for p in H]; r = bmesh.ops.convex_hull(bm, input=bm.verts); bmesh.ops.delete(bm, geom=list({g for g in list(r['geom_interior']) + list(r['geom_unused']) if isinstance(g, bmesh.types.BMVert)}), context='VERTS')
        me = bpy.data.meshes.new('shoe'); bm.to_mesh(me); bm.free(); o = bpy.data.objects.new(f"{cast['name']}_shoe{s}", me); coll.objects.link(o)
        m = o.modifiers.new('r', 'REMESH'); m.mode = 'VOXEL'; m.voxel_size = .0065; k = o.modifiers.new('k', 'SMOOTH'); k.factor = .5; k.iterations = 9
        dg = bpy.context.evaluated_depsgraph_get(); dg.update(); me = bpy.data.meshes.new_from_object(o.evaluated_get(dg)); o.modifiers.clear(); o.data = me; me.materials.append(upper)
        xy = H[H[:, 2] < .075]; me2 = bpy.data.meshes.new('sole')
        from mathutils.geometry import convex_hull_2d
        pts = [Vector((p[0], p[1])) for p in (xy - c) * np.array([1.05, 1.03, 1]) + c]; ring = np.array([[*pts[i], 0] for i in convex_hull_2d(pts)]); ring = resample(ring, 64, it=3)
        lv = [(0.0, .955), (.004, 1.0), (.022, 1.012), (.030, .99)]; V = []; cc = ring.mean(0)
        for z, k in lv: V += [(cc + (p - cc) * k + np.array([0, 0, z])).tolist() for p in ring]
        n = 64; F = [(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j) for i in range(3) for j in range(n)] + [tuple(range(n))[::-1], tuple(3 * n + j for j in range(n))]
        me2.from_pydata(V, [], F); q2 = bpy.data.objects.new(f"{cast['name']}_sole{s}", me2); coll.objects.link(q2); me2.materials.append(sole)
        parts = [o, q2]  # laces: short bars over the instep
        from mathutils.bvhtree import BVHTree
        bv = BVHTree.FromPolygons([v.co for v in me.vertices], [tuple(p.vertices) for p in me.polygons]); y0 = ankle.y
        for i in range(5):
            y = y0 - .028 - i * .017; row = []
            for x in np.linspace(-.020, .020, 7):
                h = bv.ray_cast(Vector((ankle.x + x * (1 if s == '.L' else -1) + (.006 if s == '.L' else -.006), y - x * .12, .3)), Vector((0, 0, -1)))
                if h[0]: row.append(np.array(h[0]) + np.array([0, 0, .0022]))
            if len(row) == 7: parts.append(tube(f"{cast['name']}_lace{s}{i}", row, .0062, .0030, lace, coll, (0, 0, 1), closed=False, n=8))
        for p in parts:
            n = len(p.data.vertices); vg = p.vertex_groups.new(name='foot' + s); vg.add(list(range(n)), 1.0, 'REPLACE'); attrs(p, edge=np.ones(n), dirt=np.zeros(n), seam=np.zeros(n)); B.bind(p, cast['rig'], False)
            p.data.polygons.foreach_set('use_smooth', [True] * len(p.data.polygons)); obs.append(p)
    return obs


def outside(cast, P):
    """how far points lie outside the neck opening, seen from above, with the way outwards"""
    L = cast['neckline']; c = L[:, :2].mean(0); q = L[:, :2] - c; a = np.arctan2(q[:, 1], q[:, 0]); k = np.argsort(a); r = np.hypot(q[:, 0], q[:, 1])
    v = np.atleast_2d(P)[:, :2] - c; d = np.hypot(v[:, 0], v[:, 1]); return d - np.interp(np.arctan2(v[:, 1], v[:, 0]), a[k], r[k], period=2 * np.pi), v / np.maximum(d, 1e-6)[:, None]


def under(cast, body, who, rim=.018):
    """no skin outside the collar: the skin under the cloth goes, and its last centimetre hangs straight down inside the neck opening"""
    C = co_of(body); ex, way = outside(cast, C); own = np.array([bool(w) and w.startswith(('clavicle', 'shoulder', 'spine', 'breast', 'neck')) for w in who]) & (C[:, 2] < cast['neckline'][:, 2].max() + .03)
    D = np.zeros_like(C); k = own & (ex > -.003) & (ex <= rim); D[k, :2] = -way[k] * (ex[k] + .003)[:, None]; D[k, 2] = -np.clip((ex[k] + .003) * 1.6, 0, .016); kb = body.data.shape_keys
    for b in (kb.key_blocks if kb else []):
        c = np.empty(len(C) * 3, np.float32); b.points.foreach_get('co', c); b.points.foreach_set('co', (c.reshape(-1, 3) + D).astype(np.float32).ravel())
    set_co(body, C + D); bm = bmesh.new(); bm.from_mesh(body.data); bm.verts.ensure_lookup_table(); bmesh.ops.delete(bm, geom=[bm.verts[i] for i in np.where(own & (ex > rim))[0]], context='VERTS'); bm.to_mesh(body.data); bm.free(); body.data.update()


def apron(cast, shirt, mat, strap, coll, bottom=.52, half=.165, bib=.115, z_bib=None):
    """denim bib apron: a sheet laid on the front of the shirt, hanging straight from the belly, with neck and waist straps"""
    from mathutils.bvhtree import BVHTree
    bpy.context.view_layer.update(); C = co_of(shirt); bv = BVHTree.FromPolygons([Vector(p) for p in C], [tuple(p.vertices) for p in shirt.data.polygons])
    b = cast['rig'].data.bones; zt = z_bib or b['spine01'].head_local.z - .005; zw = b['spine05'].head_local.z + .03; zb = bottom; zs, ys = torso_frame(cast)
    nx, nz = 40, 64; V = np.zeros((nz, nx, 3)); Z = np.linspace(zt, zb, nz)
    for i, z in enumerate(Z):
        w = bib + (half * 1.28 - bib) * np.clip((zt - z) / (zt - zw), 0, 1) ** 1.6 if z > zw else half * 1.28 + .03 * (zw - z) / (zw - zb); cy = float(np.interp(z, zs, ys))
        for j, u in enumerate(np.linspace(-1, 1, nx)):
            th = u * w / .17; d = Vector((math.sin(th), -math.cos(th), 0)); h = bv.ray_cast(Vector((0, cy, z)) + d * .9, -d); r = (Vector((h[0].x, h[0].y - cy, 0)).length if h[0] else 0) if z > zw - .06 else 0
            V[i, j] = (th, r, z)
    R = V[..., 1]
    for i in range(nz): R[i] = np.where(R[i] <= .02, R[i - 1] if i else .15, R[i])
    for i in range(1, nz): R[i] = np.maximum(R[i], R[i - 1] - .0012)
    for _ in range(4): R[1:-1] = (R[:-2] + 2 * R[1:-1] + R[2:]) / 4; R[:, 1:-1] = (R[:, :-2] + 2 * R[:, 1:-1] + R[:, 2:]) / 4
    R, detail = clothfolds.apron(mat, R + .0075, Z, zw)
    P = np.stack([np.sin(V[..., 0]) * R, np.interp(V[..., 2], zs, ys) - np.cos(V[..., 0]) * R, V[..., 2]], -1); P = P.reshape(-1, 3)
    F = [(i * nx + j, i * nx + j + 1, (i + 1) * nx + j + 1, (i + 1) * nx + j) for i in range(nz - 1) for j in range(nx - 1)]
    me = bpy.data.meshes.new('apron'); me.from_pydata(P.tolist(), [], [f[::-1] for f in F]); o = bpy.data.objects.new(f"{cast['name']}_apron", me); coll.objects.link(o)
    G = P.reshape(nz, nx, 3); e = np.minimum.reduce([np.abs(Z[0] - Z)[:, None] * np.ones(nx), np.abs(Z[-1] - Z)[:, None] * np.ones(nx), np.linalg.norm(G - G[:, :1], axis=2), np.linalg.norm(G - G[:, -1:], axis=2)])
    ii = np.repeat(np.arange(nz), nx) / nz
    attrs(o, edge=e.ravel(), seam=np.zeros(nx * nz), dirt=np.clip(1.25 - np.abs(ii - .52) * 1.9, 0, 1), **detail)
    copy_weights(o, shirt); finish(o, cast, mat, thick=.0030, corr=10); out = [o]
    tl, tr = G[2, 3] + np.array([0, -.003, 0]), G[2, -4] + np.array([0, -.003, 0]); nk = b['neck01'].head_local; back = np.array([0, nk.y + .062, nk.z - .012])
    for p, sg in ((tl, -1), (tr, 1)):
        path = []; nrm = []
        for t in np.linspace(0, 1, 26):
            q = np.array([p[0] * (1 - t) ** .8 + sg * .052 * math.sin(math.pi * min(1, t * 1.05)) * .55, p[1] + (back[1] - p[1]) * t, p[2] + (back[2] + .045 * math.sin(math.pi * t) - p[2]) * t])
            ex, way = outside(cast, q)                                          # the strap lies on the shoulder, outside the collar
            if t > .12: q[:2] += way[0] * max(0, .034 - ex[0]) * min(1, (t - .12) / .2)
            loc, nn, _, dist = bv.find_nearest(Vector(q)); q2 = np.array(loc + nn * .0085) if loc else q; path.append(q2 if t > .12 else q * (1 - t / .12) + q2 * (t / .12)); nrm.append(np.array(nn))
        s = tube(f"{cast['name']}_strap{sg}", resample(path, 40, False, 6), .023, .0030, strap, coll, unit(resample(nrm, 40, False, 8)), closed=False, n=8); n = len(s.data.vertices)
        S = co_of(s); m = n // 40; mid = np.repeat(S.reshape(40, m, 3).mean(1), m, 0)     # no point of the strap under the cloth
        for i in range(n):
            loc, nn, _, _ = bv.find_nearest(Vector(S[i])); h = float((Vector(S[i]) - loc).dot(nn)); up = float(Vector(S[i] - mid[i]).dot(nn)); w = .0040 + (.0052 if up > .0004 else 0)
            if h < w and i // m > 5: S[i] += np.array(nn) * (w - h)
        set_co(s, S)
        attrs(s, edge=np.ones(n), seam=np.zeros(n), dirt=np.zeros(n)); copy_weights(s, shirt); B.bind(s, cast['rig'], False); out.append(s)
    ring = []
    for th in np.linspace(half * 1.28 / .17, 2 * math.pi - half * 1.28 / .17, 60):
        cy = float(np.interp(zw, zs, ys)); d = Vector((math.sin(th), -math.cos(th), 0)); h = bv.ray_cast(Vector((0, cy, zw)) + d * .9, -d); ring.append(np.array(h[0] + d * .005) if h[0] else ring[-1])
    s = tube(f"{cast['name']}_belt", resample(ring, 80, False, 5), .003, .026, strap, coll, (0, 0, 1), closed=False, n=8); n = len(s.data.vertices)
    attrs(s, edge=np.ones(n), seam=np.zeros(n), dirt=np.zeros(n)); copy_weights(s, shirt); B.bind(s, cast['rig'], False); out.append(s); return out
