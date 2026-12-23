"""bodylib.py: the bodies (bodies.npz) -> clean separate meshes with one rig and 34 expression shape keys.

bodies.npz holds seven made-up people as plain numbers (made with MakeHuman's CC0 data). No add-on is needed.
Everyone stands on z = 0 and faces -Y, in metres."""
import bpy, os, json
import numpy as np
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
# which vertices of the shared MakeHuman body belong to which part (first, last)
PARTS = {'body': [(0, 13379)], 'tongue': [(13380, 13605)], 'eyeL': [(14598, 14669)], 'eyeR': [(14670, 14741)],
         'lashes': [(14742, 14991)], 'teeth': [(14992, 15127)], 'tights': [(15328, 18001)]}


_file = {}


def big_eyes(co, keys, k, near=.017, far=.052):
    """the storybook look: grow both eyes by the factor k, fading out over the brows and cheeks (moves every expression along)"""
    out = np.zeros_like(co); f = np.zeros(len(co), np.float32)
    for part_ in ('eyeL', 'eyeR'):
        a, b = PARTS[part_][0]; e = co[a:b + 1].mean(0); d = co - e; t = np.clip((far - np.linalg.norm(d, axis=1)) / (far - near), 0, 1); t = t * t * (3 - 2 * t); out += d * (k * t)[:, None]; f = np.maximum(f, k * t)
    for q in keys: keys[q] = keys[q] * (1 + f)[:, None]
    return co + out


def load(name, eyes=0.0):
    """rebuild one person's arrays and armature from bodies.npz"""
    if not _file:
        z = np.load(os.path.join(HERE, 'bodies.npz')); _file.update({k: z[k] for k in z.files})
    z = _file; g = lambda k: z[f'{name}/{k}']; quad = z['polys']; polys = [tuple(int(v) for v in p if v >= 0) for p in quad]
    starts = np.r_[0, np.cumsum([len(p) for p in polys])[:-1]]; meta = json.loads(bytes(g('meta')).decode()); keys = {}
    for i, k in enumerate(meta['keys']):
        d = np.zeros((len(g('co')), 3), np.float32); a, b = meta['key_at'][i]; d[g('key_i')[a:b]] = g('key_d')[a:b].astype(np.float32) * meta['key_s']; keys[k] = d
    w = {}; wi, wg, ww = g('w_i'), g('w_g'), g('w_w').astype(np.float32) / 65535
    for i, gname in enumerate(meta['groups']):
        m = wg == i; w[gname] = list(zip(wi[m].tolist(), ww[m].tolist()))
    co = g('co').astype(np.float32); co = big_eyes(co, keys, eyes) if eyes else co
    return {'rig': armature(name, meta['bones']), 'name': name,
            'arr': {'co': co, 'keys': keys, 'polys': polys, 'uvs': z['uvs'], 'starts': starts, 'w': w}}


def armature(name, bl):
    ad = bpy.data.armatures.new(name + '_rig'); o = bpy.data.objects.new(name + '_rig', ad); bpy.context.scene.collection.objects.link(o)
    bpy.context.view_layer.objects.active = o; bpy.ops.object.mode_set(mode='EDIT'); eb = ad.edit_bones
    for b in bl:
        e = eb.new(b['n']); e.head, e.tail, e.roll = b['h'], b['t'], b['r']; e.use_deform = b['d']
        if b['n'].startswith('eye.'): e.tail = e.head + Vector((0, -.03, 0)); e.align_roll(Vector((0, 0, 1)))    # straight ahead, so the limits mean up/down and left/right
    for b in bl:
        if b['p']: eb[b['n']].parent = eb[b['p']]; eb[b['n']].use_connect = b['c']
    bpy.ops.object.mode_set(mode='OBJECT'); o.hide_render = True; return o


def bones(rig):
    return {b.name for b in rig.data.bones}


def part(cast, which, material=None, keep=None, coll=None, with_keys=True, name=None, co=None):
    """a new object from one vertex range; keep(index array, coordinates) -> bool mask to cut it further"""
    a = cast['arr']; rig = cast['rig']
    idx = np.concatenate([np.arange(s, e + 1) for s, e in PARTS[which]])
    C = a['co'] if co is None else co
    if keep is not None:
        idx = idx[keep(idx, C[idx])]
    remap = -np.ones(len(a['co']), int); remap[idx] = np.arange(len(idx))
    faces, uv = [], []
    for p, st in zip(a['polys'], a['starts']):
        if all(remap[v] >= 0 for v in p):
            faces.append([int(remap[v]) for v in p]); uv.extend(a['uvs'][st + i] for i in range(len(p)))
    nm = name or f"{cast['name']}_{which}"
    me = bpy.data.meshes.new(nm)
    me.from_pydata(C[idx].tolist(), [], faces)
    ul = me.uv_layers.new(name='UVMap'); ul.data.foreach_set('uv', np.asarray(uv, np.float32).ravel())
    o = bpy.data.objects.new(nm, me); (coll or bpy.context.scene.collection).objects.link(o)
    weights(o, a['w'], remap, bones(rig))
    if with_keys and a['keys']:
        o.shape_key_add(name='Basis')
        for k, dl in a['keys'].items():
            sub = dl[idx]
            if np.abs(sub).max() > 1e-5:
                kb = o.shape_key_add(name=k); kb.points.foreach_set('co', (C[idx] + sub).astype(np.float32).ravel()); kb.value = 0
    bind(o, rig)
    if material:
        me.materials.append(material)
    for p in me.polygons:
        p.use_smooth = True
    return o, idx


def weights(o, w, remap, allowed):
    for g, lst in w.items():
        if g not in allowed:
            continue
        sel = [(int(remap[v]), x) for v, x in lst if remap[v] >= 0]
        if not sel:
            continue
        vg = o.vertex_groups.new(name=g)
        for v, x in sel:
            vg.add([v], x, 'REPLACE')


def bind(o, rig, volume=True):
    m = o.modifiers.new('Armature', 'ARMATURE'); m.object = rig; m.use_deform_preserve_volume = volume
    o.parent = rig


def dominant(cast):
    """index -> name of the bone with the largest weight"""
    a = cast['arr']; bn = bones(cast['rig'])
    best = np.zeros(len(a['co'])); who = np.empty(len(a['co']), object)
    for g, lst in a['w'].items():
        if g in bn:
            for v, x in lst:
                if x > best[v]:
                    best[v] = x; who[v] = g
    return who


def landmarks(cast):
    a = cast['arr']; C = a['co']; b = cast['rig'].data.bones
    eL, eR = C[14598:14670], C[14670:14742]
    cL, cR = (eL.min(0) + eL.max(0)) / 2, (eR.min(0) + eR.max(0)) / 2
    head = C[:13380][np.array([w is not None and w.split('.')[0] in ('head',) for w in dominant(cast)[:13380]])]
    return {'eyeL': cL, 'eyeR': cR, 'eye_r': float((eL.max(0) - eL.min(0)).max() / 2), 'top': float(C[:13380, 2].max()),
            'head': np.array(b['head'].head_local), 'head_bb': (head.min(0), head.max(0))}
