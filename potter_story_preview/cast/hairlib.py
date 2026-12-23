"""hairlib.py: hair as real strands, combed in code.

grow() + children() + curves()  strands on the skull -> one curves object, parented to the head bone (person.hair)
on_face() brows, lashes, beard -> thin mesh ribbons that copy skin weights and expression keys from the skin under their
         roots, so they move with every expression in any render engine"""
import bpy, math
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree


def unit(a, ax=-1):
    return a / np.maximum(np.linalg.norm(a, axis=ax, keepdims=True), 1e-9)


class Surface:
    """triangles of a mesh object at rest, with smooth normals"""
    def __init__(s, o):
        me = o.data; n = len(me.vertices); s.o = o
        co = np.empty(n * 3, np.float32); me.vertices.foreach_get('co', co); s.co = co.reshape(-1, 3).astype(np.float64)
        me.calc_loop_triangles(); t = np.empty(len(me.loop_triangles) * 3, np.int32); me.loop_triangles.foreach_get('vertices', t); s.tri = t.reshape(-1, 3)
        nn = np.empty(n * 3, np.float32); me.vertices.foreach_get('normal', nn); s.no = nn.reshape(-1, 3).astype(np.float64)
        p = s.co[s.tri]; s.area = np.linalg.norm(np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]), axis=1) / 2; s.mid = p.mean(1)
        s.bvh = BVHTree.FromPolygons([Vector(v) for v in s.co], [tuple(map(int, x)) for x in s.tri])

    def sample(s, n, density, rng):
        """density(points) -> 0..1; returns tri index, barycentrics, points, normals"""
        w = s.area * density(s.mid); w = w / w.sum()
        out = []
        ti = rng.choice(len(w), n, p=w); r = rng.random((n, 2)); f = r.sum(1) > 1; r[f] = 1 - r[f]
        ba = np.column_stack([1 - r.sum(1), r]); pt = (s.co[s.tri[ti]] * ba[..., None]).sum(1); no = unit((s.no[s.tri[ti]] * ba[..., None]).sum(1))
        keep = rng.random(n) < np.clip(density(pt) * 1.25, 0, 1)
        return ti[keep], ba[keep], pt[keep], no[keep]


def curves(name, P, rad, mat, coll, t=None, rnd=None):
    """P: (strands, points, 3)"""
    N, K, _ = P.shape
    h = bpy.data.hair_curves.new(name); h.add_curves([K] * N)
    h.attributes['position'].data.foreach_set('vector', P.astype(np.float32).ravel())
    r = h.attributes.get('radius') or h.attributes.new('radius', 'FLOAT', 'POINT'); r.data.foreach_set('value', np.broadcast_to(rad, (N, K)).astype(np.float32).ravel())
    a = h.attributes.new('t', 'FLOAT', 'POINT'); a.data.foreach_set('value', np.broadcast_to(np.linspace(0, 1, K), (N, K)).astype(np.float32).ravel())
    b = h.attributes.new('rnd', 'FLOAT', 'POINT'); rr = np.random.default_rng(3).random(N) if rnd is None else rnd
    b.data.foreach_set('value', np.repeat(rr, K).astype(np.float32))
    o = bpy.data.objects.new(name, h); coll.objects.link(o); h.materials.append(mat)
    return o


def grow(S, pt, no, style, K, center, rng):
    """guides: walk each strand outward. style(pt, no) -> dict(length, flow (N,3), lift, grav, stiff)"""
    g = style(pt, no); N = len(pt); L = g['length'][:, None]; P = np.empty((N, K, 3)); P[:, 0] = pt - no * .001
    d = unit(no * g['lift'][:, None] + g['flow'] * (1 - g['lift'][:, None]))
    for k in range(1, K):
        s = k / (K - 1)
        want = unit(g['flow'] + np.array([0, 0, -1.0]) * (g['grav'][:, None] * s))
        d = unit(d * g['stiff'] + want * (1 - g['stiff']))
        q = P[:, k - 1] + d * L / (K - 1)
        for i in range(N):                                   # stay outside the head
            loc, nn, _, dist = S.bvh.find_nearest(Vector(q[i]))
            if loc is None: continue
            off = Vector(q[i]) - loc; gap = g['gap'] * min(1, s * 4)
            if off.dot(nn) < gap and dist < .05:
                q[i] = np.array(loc + nn * gap)
        d = unit(q - P[:, k - 1]); P[:, k] = P[:, k - 1] + d * L / (K - 1)
    return P


def children(S, G, gpt, density, n, rng, clump=.6, spread=1.0, frizz=.0015, curl=None, K=None, lenvar=.18):
    """strands between the guides: each root takes its nearest guides' shape, then pulls into its clump"""
    ti, ba, pt, no = S.sample(n, density, rng); M = len(pt)
    from mathutils.kdtree import KDTree
    kd = KDTree(len(gpt))
    for i, p in enumerate(gpt): kd.insert(Vector(p), i)
    kd.balance()
    idx = np.empty((M, 3), int); w = np.empty((M, 3))
    for i, p in enumerate(pt):
        r = kd.find_n(Vector(p), 3); idx[i] = [x[1] for x in r]; w[i] = [1 / (x[2] + 1e-4) for x in r]
    w /= w.sum(1, keepdims=True)
    rel = G - G[:, :1]
    if K and K != G.shape[1]:
        src = np.linspace(0, 1, G.shape[1]); dst = np.linspace(0, 1, K); j = np.clip(np.searchsorted(src, dst) - 1, 0, len(src) - 2)
        f = ((dst - src[j]) / (src[j + 1] - src[j]))[None, :, None]; rel = rel[:, j] * (1 - f) + rel[:, j + 1] * f
    K = rel.shape[1]; s = np.linspace(0, 1, K)[None, :, None]
    own = (rel[idx] * w[..., None, None]).sum(1)
    lead = rel[idx[:, 0]]; base = pt - G[idx[:, 0], 0]                 # offset from its clump's guide
    P = pt[:, None] + own * (1 - clump * s) + (lead - base[:, None] * spread) * (clump * s)
    scale = 1 - lenvar * rng.random((M, 1, 1)); P = pt[:, None] + (P - pt[:, None]) * scale
    if curl:
        rad, turns, tight = curl                                         # clump-coherent corkscrew
        ph = (idx[:, 0] * 2.399963) % (2 * math.pi) + rng.normal(0, tight, M)
        ax = unit(lead[:, -1] - lead[:, 0]); u = unit(np.cross(ax, np.array([.3, .5, .81]))); v = np.cross(ax, u)
        tn = turns * (.8 + .4 * ((idx[:, 0] * .618) % 1)); an = ph[:, None] + tn[:, None] * 2 * math.pi * s[..., 0]
        amp = rad * np.minimum(1, s[..., 0] * 3.0) * (.75 + .5 * rng.random((M, 1)))
        P = P + (np.cos(an) * amp)[..., None] * u[:, None] + (np.sin(an) * amp)[..., None] * v[:, None]
    P = P + np.cumsum(rng.normal(0, 1, (M, K, 3)), 1) * frizz / math.sqrt(K) * s
    for i in range(M):                                                    # no strand dives into the skull
        for k in range(1, K):
            loc, nn, _, dist = S.bvh.find_nearest(Vector(P[i, k]), .03)
            if loc is not None and (Vector(P[i, k]) - loc).dot(nn) < .0012:
                P[i, k] = np.array(loc + nn * .0016)
    P[:, 0] = pt - no * .0012
    return P, idx[:, 0]


def on_face(name, S, ti, ba, P, rad, mat, coll, rig):
    """P (N,K,3) ribbons with a 3-sided section; weights + expression keys come from the skin triangle under the root"""
    o = S.o; me0 = o.data; N, K, _ = P.shape
    tan = unit(np.gradient(P, axis=1)); up = unit(P[:, :1] - P.mean((0, 1)) + np.array([0, -.3, .1])); a = unit(np.cross(tan, up)); b = np.cross(tan, a)
    r = np.broadcast_to(rad, (N, K))[..., None]
    ring = [P + r * (math.cos(x) * a + math.sin(x) * b) for x in (0, 2.094, 4.189)]
    V = np.stack(ring, 2).reshape(-1, 3); nv = K * 3
    f0 = []
    for k in range(K - 1):
        for j in range(3):
            q = (j + 1) % 3; f0.append((k * 3 + j, k * 3 + q, k * 3 + 3 + q, k * 3 + 3 + j))
    F = (np.asarray(f0)[None] + (np.arange(N) * nv)[:, None, None]).reshape(-1, 4)
    me = bpy.data.meshes.new(name); me.from_pydata(V.tolist(), [], F.tolist()); ob = bpy.data.objects.new(name, me); coll.objects.link(ob)
    for nm, val in (('t', np.tile(np.repeat(np.linspace(0, 1, K), 3), N)), ('rnd', np.repeat(np.random.default_rng(5).random(N), nv))):
        at = me.attributes.new(nm, 'FLOAT', 'POINT'); at.data.foreach_set('value', val.astype(np.float32))
    tri = S.tri[ti]
    gw = [{g.group: g.weight for g in v.groups} for v in me0.vertices] if len(me0.vertices) < 60000 else None
    acc = {}
    for i in range(N):
        d = {}
        for c in range(3):
            for g, w in gw[tri[i, c]].items(): d[g] = d.get(g, 0) + w * ba[i, c]
        for g, w in d.items(): acc.setdefault(g, []).append((i, w))
    for g, lst in acc.items():
        vg = ob.vertex_groups.new(name=o.vertex_groups[g].name)
        for i, w in lst: vg.add(list(range(i * nv, i * nv + nv)), min(1, w), 'REPLACE')
    if me0.shape_keys:
        ob.shape_key_add(name='Basis')
        for kb in me0.shape_keys.key_blocks[1:]:
            q = np.empty(len(me0.vertices) * 3, np.float32); kb.points.foreach_get('co', q); dl = q.reshape(-1, 3) - S.co
            dr = (dl[tri] * ba[..., None]).sum(1)
            if np.abs(dr).max() > 1e-5:
                nk = ob.shape_key_add(name=kb.name); nk.points.foreach_set('co', (V + np.repeat(dr, nv, 0)).astype(np.float32).ravel()); nk.value = 0
    m = ob.modifiers.new('Armature', 'ARMATURE'); m.object = rig; ob.parent = rig
    me.materials.append(mat)
    for p in me.polygons: p.use_smooth = True
    return ob


def to_head(o, rig, bone='head'):
    """rigid parent to the head bone, keeping the rest position"""
    b = rig.data.bones[bone]; o.parent = rig; o.parent_type = 'BONE'; o.parent_bone = bone
    from mathutils import Matrix
    o.matrix_parent_inverse = (b.matrix_local @ Matrix.Translation((0, b.length, 0))).inverted()
