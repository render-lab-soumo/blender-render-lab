"""looks.py: the materials of the cast. All procedural, driven by point attributes painted on the meshes. No images."""
import bpy
import handskin


def new(name):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; return m, nt, next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')


def node(nt, t, **kw):
    n = nt.nodes.new(t)
    for k, v in kw.items():
        if k.startswith('i_'):
            n.inputs[int(k[2:])].default_value = v
        else:
            setattr(n, k, v)
    return n


def attr(nt, name):
    return node(nt, 'ShaderNodeAttribute', attribute_name=name)


def math(nt, op, a, b=None, clamp=False):
    n = node(nt, 'ShaderNodeMath', operation=op, use_clamp=clamp)
    for i, x in enumerate((a, b)):
        if x is None: continue
        if isinstance(x, (int, float)): n.inputs[i].default_value = x
        else: nt.links.new(x, n.inputs[i])
    return n.outputs[0]


def mix(nt, fac, a, b, mode='MIX'):
    n = node(nt, 'ShaderNodeMix', data_type='RGBA', blend_type=mode)
    for i, x in ((0, fac), (6, a), (7, b)):
        if isinstance(x, tuple): n.inputs[i].default_value = (*x, 1) if len(x) == 3 else x
        elif isinstance(x, (int, float)): n.inputs[i].default_value = x
        else: nt.links.new(x, n.inputs[i])
    return n.outputs[2]


def noise(nt, scale, detail=4, rough=.5, vec=None, dist=0.0):
    n = node(nt, 'ShaderNodeTexNoise'); n.inputs['Scale'].default_value = scale; n.inputs['Detail'].default_value = detail
    n.inputs['Roughness'].default_value = rough; n.inputs['Distortion'].default_value = dist
    if vec is not None: nt.links.new(vec, n.inputs['Vector'])
    return n.outputs[0]


def ramp(nt, x, a, b):
    n = node(nt, 'ShaderNodeMapRange', interpolation_type='SMOOTHSTEP'); nt.links.new(x, n.inputs[0])
    n.inputs[1].default_value = a; n.inputs[2].default_value = b
    return n.outputs[0]


def bump(nt, bsdf, h, strength, dist, prev=None):
    n = node(nt, 'ShaderNodeBump'); n.inputs['Strength'].default_value = strength; n.inputs['Distance'].default_value = dist
    nt.links.new(h, n.inputs['Height'])
    if prev is not None: nt.links.new(prev, n.inputs['Normal'])
    nt.links.new(n.outputs[0], bsdf.inputs['Normal']); return n.outputs[0]


def skin(name, base, lips, freckle=0.0, age=0.0, stubble=None, scalp=(.05, .03, .02), brow=(.05, .03, .02), gloss=1.0):
    """reads the point attributes 'paint' (R lips, G flush: cheeks, nose, ears, knuckles, B lid shade) and 'rest' (rest position)"""
    m, nt, b = new(name); L = nt.links.new
    rest = attr(nt, 'rest').outputs['Vector']
    sep = node(nt, 'ShaderNodeSeparateColor'); L(attr(nt, 'paint').outputs['Color'], sep.inputs[0])
    var = noise(nt, 28, 5, .6, rest)
    c = mix(nt, ramp(nt, var, .3, .75), tuple(x * .91 for x in base), tuple(min(1, x * 1.06) for x in base))
    flush = (min(1, base[0] * 1.02), base[1] * .66, base[2] * .60)
    c = mix(nt, math(nt, 'MULTIPLY', sep.outputs[1], .62), c, flush)
    if freckle:
        v = node(nt, 'ShaderNodeTexVoronoi', feature='F1'); v.inputs['Scale'].default_value = 400; L(rest, v.inputs['Vector'])
        spots = math(nt, 'SUBTRACT', 1.0, ramp(nt, v.outputs['Distance'], .10, .34))
        keep = ramp(nt, noise(nt, 130, 2, .5, rest), .42, .58)
        f = math(nt, 'MULTIPLY', math(nt, 'MULTIPLY', spots, keep), math(nt, 'MULTIPLY', ramp(nt, sep.outputs[1], .15, .7), freckle))
        c = mix(nt, f, c, (base[0] * .52, base[1] * .36, base[2] * .27))
    c = mix(nt, math(nt, 'MULTIPLY', sep.outputs[2], .72), c, (base[0] * .55, base[1] * .38, base[2] * .35))
    nl = attr(nt, 'nail').outputs['Fac']; rim = math(nt, 'SUBTRACT', 1.0, math(nt, 'MULTIPLY', math(nt, 'ABSOLUTE', math(nt, 'SUBTRACT', nl, .42)), 3.2), clamp=True); c = mix(nt, math(nt, 'MULTIPLY', rim, .50), c, (base[0] * .55, base[1] * .36, base[2] * .32))
    c = mix(nt, math(nt, 'MULTIPLY', ramp(nt, nl, .55, .9), .80), c, (min(1, base[0] * 1.30 + .05), min(1, base[1] * 1.22 + .04), min(1, base[2] * 1.22 + .04)))
    c = mix(nt, math(nt, 'MULTIPLY', sep.outputs[0], .82), c, lips)
    c = mix(nt, math(nt, 'MULTIPLY', attr(nt, 'scalp').outputs['Fac'], .80), c, scalp)
    c = mix(nt, math(nt, 'MULTIPLY', attr(nt, 'browtint').outputs['Fac'], .34), c, brow)
    if stubble:
        c = mix(nt, math(nt, 'MULTIPLY', attr(nt, 'beard').outputs['Fac'], .55), c, stubble)
    L(c, b.inputs['Base Color'])
    r = ramp(nt, noise(nt, 160, 3, .6, rest), .2, .8)
    rg = node(nt, 'ShaderNodeMapRange'); L(r, rg.inputs[0]); rg.inputs[3].default_value = .40 + .14 * (1 - gloss); rg.inputs[4].default_value = .60 + .10 * (1 - gloss)
    L(math(nt, 'SUBTRACT', math(nt, 'SUBTRACT', rg.outputs[0], math(nt, 'MULTIPLY', sep.outputs[0], .13)), math(nt, 'MULTIPLY', nl, .27)), b.inputs['Roughness'])
    b.inputs['Subsurface Weight'].default_value = .28 - .14 * age
    b.inputs['Subsurface Radius'].default_value = (1.0, .32, .16); b.inputs['Subsurface Scale'].default_value = .008 - .003 * age
    b.inputs['Specular IOR Level'].default_value = .52 * (.45 + .55 * gloss)
    pores = noise(nt, 900, 2, .5, rest)
    p = bump(nt, b, pores, .30, .0007)
    p = bump(nt, b, noise(nt, 120, 4, .55, rest), .12 + .05 * age, .0015, p)
    mp = node(nt, 'ShaderNodeMapping'); L(rest, mp.inputs[0]); mp.inputs['Scale'].default_value = (.35, .6, 1.9)                       # fine lines across the forehead and round the eyes
    ln = math(nt, 'ABSOLUTE', math(nt, 'SUBTRACT', noise(nt, 46, 3, .5, mp.outputs[0], .9), .5)); lines = bump(nt, b, ramp(nt, ln, 0, .10), .04 + .07 * age, .0016, p); lb = b.inputs['Normal'].links[0].from_node; L(math(nt, 'MULTIPLY', attr(nt, 'face').outputs['Fac'], .04 + .07 * age), lb.inputs['Strength'])
    handskin.shade(nt, b, base)
    return m


def eye(name, iris):
    """'ang' = angle from the gaze axis (0 at the pupil), 'azi' = 0..1 around it"""
    m, nt, b = new(name); L = nt.links.new
    a = attr(nt, 'ang').outputs['Fac']; z = attr(nt, 'azi').outputs['Fac']
    comb = node(nt, 'ShaderNodeCombineXYZ'); L(math(nt, 'MULTIPLY', math(nt, 'SINE', math(nt, 'MULTIPLY', z, 6.28318)), 1.0), comb.inputs[0])
    L(math(nt, 'COSINE', math(nt, 'MULTIPLY', z, 6.28318)), comb.inputs[1]); L(math(nt, 'MULTIPLY', a, .8), comb.inputs[2])
    st = ramp(nt, noise(nt, 14, 3, .65, comb.outputs[0]), .32, .68)
    ir = mix(nt, st, tuple(x * .22 for x in iris), tuple(min(1, x * .85) for x in iris))
    ir = mix(nt, ramp(nt, a, .35, .49), ir, tuple(x * .07 for x in iris))                      # dark limbal ring
    white = mix(nt, ramp(nt, a, .7, 1.5), (.40, .385, .365), (.33, .21, .185))                   # redder toward the corners
    c = mix(nt, ramp(nt, a, .490, .545), ir, white)
    c = mix(nt, ramp(nt, a, .195, .225), (.003, .003, .004), c)                                 # pupil
    L(c, b.inputs['Base Color'])
    b.inputs['Roughness'].default_value = .22; b.inputs['Coat Weight'].default_value = 1; b.inputs['Coat Roughness'].default_value = .02
    b.inputs['Coat IOR'].default_value = 1.45; b.inputs['Specular IOR Level'].default_value = .25
    b.inputs['Subsurface Weight'].default_value = .1; b.inputs['Subsurface Scale'].default_value = .004
    return m


def plain(name, col, rough=.5, sss=0, spec=.4, coat=0):
    m, nt, b = new(name); b.inputs['Base Color'].default_value = (*col, 1); b.inputs['Roughness'].default_value = rough
    b.inputs['Subsurface Weight'].default_value = sss; b.inputs['Subsurface Scale'].default_value = .004; b.inputs['Specular IOR Level'].default_value = spec
    b.inputs['Coat Weight'].default_value = coat
    return m


def hair(name, root, tip, rough=.36):
    """'t' = 0 root .. 1 tip, 'rnd' = per strand"""
    m, nt, b = new(name); L = nt.links.new
    t = attr(nt, 't').outputs['Fac']; r = attr(nt, 'rnd').outputs['Fac']
    c = mix(nt, ramp(nt, t, .05, .9), root, tip)
    v = node(nt, 'ShaderNodeHueSaturation'); L(c, v.inputs['Color'])
    k = node(nt, 'ShaderNodeMapRange'); L(r, k.inputs[0]); k.inputs[3].default_value = .62; k.inputs[4].default_value = 1.42; L(k.outputs[0], v.inputs['Value'])
    L(v.outputs[0], b.inputs['Base Color'])
    b.inputs['Roughness'].default_value = rough; b.inputs['Specular IOR Level'].default_value = .55
    b.inputs['Sheen Weight'].default_value = .08
    return m


def cloth(name, col, weave=1500, rough=.88, dirt=None, melange=0.0, sheen=.22, folds=.0):
    """knitted cotton: fine weave bump, soft folds come from the mesh; optional clay smears where 'dirt' is painted"""
    m, nt, b = new(name); L = nt.links.new
    rest = attr(nt, 'rest').outputs['Vector']
    n1 = noise(nt, 9, 4, .6, rest)
    c = mix(nt, ramp(nt, n1, .25, .8), tuple(x * .86 for x in col), tuple(min(1, x * 1.08) for x in col))
    if melange:
        c = mix(nt, math(nt, 'MULTIPLY', ramp(nt, noise(nt, 700, 2, .5, rest), .4, .65), melange), c, tuple(x * .55 for x in col))
    if dirt:
        f = math(nt, 'MULTIPLY', attr(nt, 'dirt').outputs['Fac'], ramp(nt, noise(nt, 26, 6, .68, rest, .6), .46, .60))
        c = mix(nt, f, c, dirt)
    L(c, b.inputs['Base Color']); b.inputs['Roughness'].default_value = rough
    b.inputs['Sheen Weight'].default_value = sheen; b.inputs['Sheen Roughness'].default_value = .4; b.inputs['Specular IOR Level'].default_value = .2
    e = attr(nt, 'edge').outputs['Fac']                                                        # a stitched hem 16 mm from every edge
    st = ramp(nt, math(nt, 'ABSOLUTE', math(nt, 'SUBTRACT', e, .018)), .0003, .0016)
    L(mix(nt, st, tuple(x * .80 for x in col), c), b.inputs['Base Color'])
    p = bump(nt, b, noise(nt, weave, 1, .5, rest), .35, .0007)
    p = bump(nt, b, st, .35, .0010, p)
    p = bump(nt, b, noise(nt, 55, 5, .6, rest, .3), .20, .0022, p)
    mp = node(nt, 'ShaderNodeMapping'); L(rest, mp.inputs[0]); mp.inputs['Scale'].default_value = (1, 1, .30); mp.inputs['Rotation'].default_value = (.10, .22, 0)   # soft drapes
    f1 = noise(nt, 11, 1.6, .42, mp.outputs[0], .8); f1 = math(nt, 'ABSOLUTE', math(nt, 'SUBTRACT', f1, .5)); p = bump(nt, b, ramp(nt, f1, 0, .20), folds, .013, p)
    mq = node(nt, 'ShaderNodeMapping'); L(rest, mq.inputs[0]); mq.inputs['Scale'].default_value = (.42, .42, 1.5); f2 = noise(nt, 21, 2, .5, mq.outputs[0], .8)            # gathers low on the body
    bump(nt, b, f2, folds * .55, .010, p)
    return m


def denim(name, col, dirt=None, crease=.0):
    m, nt, b = new(name); L = nt.links.new
    rest = attr(nt, 'rest').outputs['Vector']
    w = node(nt, 'ShaderNodeTexWave', wave_type='BANDS', bands_direction='DIAGONAL'); w.inputs['Scale'].default_value = 330
    w.inputs['Distortion'].default_value = 14; w.inputs['Detail'].default_value = 3; w.inputs['Detail Scale'].default_value = 6; L(rest, w.inputs['Vector'])
    fade = ramp(nt, noise(nt, 6, 5, .62, rest), .30, .74)
    c = mix(nt, fade, tuple(x * .86 for x in col), tuple(min(1, x * 1.18 + .008) for x in col))
    fine = noise(nt, 900, 2, .6, rest); c = mix(nt, math(nt, 'MULTIPLY', ramp(nt, fine, .45, .75), .22), c, (.42, .46, .52))
    c = mix(nt, math(nt, 'MULTIPLY', attr(nt, 'fade').outputs['Fac'], math(nt, 'ADD', .35, math(nt, 'MULTIPLY', ramp(nt, noise(nt, 34, 5, .6, rest), .3, .7), .45))), c, tuple(min(1, x * 1.9 + .10) for x in col))
    c = mix(nt, math(nt, 'MULTIPLY', attr(nt, 'seam').outputs['Fac'], .5), c, (.42, .30, .15))
    if dirt:
        f = math(nt, 'MULTIPLY', attr(nt, 'dirt').outputs['Fac'], ramp(nt, noise(nt, 11, 7, .66, rest, .5), .55, .66))
        c = mix(nt, f, c, dirt)
    L(c, b.inputs['Base Color']); b.inputs['Roughness'].default_value = .86; b.inputs['Sheen Weight'].default_value = .15
    b.inputs['Specular IOR Level'].default_value = .2
    p = bump(nt, b, fine, .25, .0005)
    p = bump(nt, b, noise(nt, 40, 5, .6, rest, .5), .30, .003, p)
    mp = node(nt, 'ShaderNodeMapping'); L(rest, mp.inputs[0]); mp.inputs['Scale'].default_value = (.6, .6, 1.15); f1 = noise(nt, 13, 1.8, .45, mp.outputs[0], .7)
    f1 = math(nt, 'ABSOLUTE', math(nt, 'SUBTRACT', f1, .5)); bump(nt, b, ramp(nt, f1, 0, .18), crease, .012, p)
    return m
