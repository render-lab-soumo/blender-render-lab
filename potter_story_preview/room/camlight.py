"""Classroom lighting and GPU settings."""
from math import radians
import bpy
from mathutils import Vector

from set_props import BULB_Z, LAMP_XY, material, place, _hot_glass


def choose_gpu():
    cycles = bpy.context.preferences.addons.get('cycles')
    if cycles is None:
        return None
    prefs = cycles.preferences
    for backend in ('OPTIX','CUDA','HIP','METAL','ONEAPI'):
        try:
            prefs.compute_device_type = backend
            devices = prefs.get_devices_for_type(backend)
        except (TypeError, ValueError, RuntimeError):
            continue
        cards = [d for d in devices if d.type == backend]
        if cards:
            for d in devices:
                d.use = d.type == backend
            print('Cycles',backend,[d.name for d in cards],flush=True)
            return backend
    return None


def configure(scene, samples, percent, engine='CYCLES'):
    if engine not in ('CYCLES','EEVEE'):
        raise ValueError('ENGINE must be CYCLES or EEVEE')
    render = scene.render
    render.resolution_x,render.resolution_y = 1080,1920
    render.pixel_aspect_x = render.pixel_aspect_y = 1
    render.resolution_percentage = percent
    render.fps = 30
    render.image_settings.file_format = 'PNG'
    render.image_settings.color_mode = 'RGB'
    render.image_settings.color_depth = '8'
    render.film_transparent = False
    render.use_file_extension = True
    render.use_persistent_data = False
    render.dither_intensity = 0.
    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.look = 'AgX - Medium High Contrast'
    scene.view_settings.exposure = -.36
    if engine == 'CYCLES' and choose_gpu():
        render.engine = 'CYCLES'
        cy = scene.cycles
        cy.device = 'GPU'
        cy.samples = samples
        cy.seed = 3901
        cy.use_adaptive_sampling = True
        cy.adaptive_threshold = .016
        cy.max_bounces = 5
        cy.diffuse_bounces = 2
        cy.glossy_bounces = 2
        cy.transmission_bounces = 1
        cy.sample_clamp_indirect = 4.
        cy.use_denoising = True
        cy.denoiser = 'OPENIMAGEDENOISE'
        cy.denoising_use_gpu = True
    elif engine == 'CYCLES':
        print('No Cycles GPU found. Using Cycles CPU + OIDN.', flush=True)
        render.engine = 'CYCLES'
        cy = scene.cycles
        cy.device = 'CPU'
        render.threads_mode = 'AUTO'
        cy.samples = samples
        cy.seed = 3901
        cy.use_adaptive_sampling = True
        cy.adaptive_threshold = .022
        cy.max_bounces = 5
        cy.diffuse_bounces = 2
        cy.glossy_bounces = 2
        cy.transmission_bounces = 1
        cy.sample_clamp_indirect = 4.
        cy.use_denoising = True
        cy.denoiser = 'OPENIMAGEDENOISE'
        cy.denoising_use_gpu = False
    else:
        render.engine = 'BLENDER_EEVEE'
        scene.eevee.taa_render_samples = samples
    print(render.engine,samples,'samples at',percent,'percent',flush=True)


def _sky(scene, night):
    """The white sky is visible through the windows and in the tin reflections."""
    world = bpy.data.worlds.new('Dusk' if night else 'Skylight')
    scene.world = world
    if world.node_tree is None:
        world.use_nodes = True
    tree = world.node_tree
    tree.nodes.clear()
    out = tree.nodes.new('ShaderNodeOutputWorld')
    bg = tree.nodes.new('ShaderNodeBackground')
    bg.location = (-240, 0)
    bg.inputs['Color'].default_value = (.24,.48,1.,1.) if night else (.91,.965,1.,1.)
    tree.links.new(bg.outputs['Background'],out.inputs['Surface'])
    rays = tree.nodes.new('ShaderNodeLightPath')
    rays.location = (-940, 0)
    direct = tree.nodes.new('ShaderNodeMath')
    direct.operation = 'ADD'
    direct.location = (-720, 0)
    tree.links.new(rays.outputs['Is Camera Ray'],direct.inputs[0])
    tree.links.new(rays.outputs['Is Glossy Ray'],direct.inputs[1])
    power = tree.nodes.new('ShaderNodeMath')
    power.operation = 'MULTIPLY_ADD'
    power.location = (-490, 0)
    tree.links.new(direct.outputs[0],power.inputs[0])
    power.inputs[1].default_value = .38 if night else 7.5
    power.inputs[2].default_value = .018 if night else .047
    tree.links.new(power.outputs[0],bg.inputs['Strength'])


def _light(name, pos, target, power, color, size, kind='AREA'):
    data = bpy.data.lights.new(name,kind)
    data.energy = power
    data.use_shadow = True
    data.color = color
    if kind == 'AREA':
        data.shape = 'RECTANGLE'
        data.size, data.size_y = size
    elif kind == 'SUN':
        data.angle = radians(size)
    elif kind == 'SPOT':
        data.spot_size = radians(size)
        data.spot_blend = .85
        data.shadow_soft_size = .029
    if kind == 'AREA' and pos[2] > 2.7:
        data.spread = radians(118)       # lamps close to the ceiling must not graze it with a hard edge
    ob = place(name,data,None,pos)
    ob.rotation_euler = (Vector(target)-Vector(pos)).to_track_quat('-Z','Y').to_euler()
    return ob


def lighting(scene, mode='day'):
    """Build once per set. Returns the lights so a caller can swap rigs."""
    if mode not in ('day','morning','evening'):
        raise ValueError(f'Unknown time of day {mode}')
    night = mode == 'evening'
    _sky(scene, night)
    for ob in scene.objects:
        if ob.name.startswith('Diffuser'):
            ob.data.materials[0] = material('E0EAF0',glow=0 if night else .38)
        elif ob.name.startswith('Infrared bulb'):
            ob.data.materials[0] = _hot_glass() if night else material('E8D8BD','enamel')
        elif ob.name.startswith('Heat filament'):
            ob.data.materials[0] = material('FFBE64',glow=17.) if night else material('573823')
    if night:
        x, y = LAMP_XY
        # T4 faces the bench from the board side. Aim across the teacher
        # instead of lifting the blue ambient light throughout the room.
        teacher = (x-.23,y-.31,1.49)
        return [
            _light('Late sky',(4.57,-1.7,2.4),(x,y,.95),105,(.33,.58,1.),(4.6,2.15)),
            _light('Neutral return',(x-1.19,y+1.26,2.19),teacher,21,(1.,.955,.91),(1.1,1.2)),
            _light('Board spill',(x+.9,y+.66,2.16),(x,-4.36,1.44),15,(.48,.76,1.),(2.4,1.6)),
            # Centre the source just below the glass, above the steel guard.
            _light('Heat pool',(x,y,BULB_Z-.053),(x,y,0),4.6,(1.,.51,.224),103,'SPOT'),
            _light('Warm return',(x+.14,y+.25,1.06),(x,y,.92),.78,(1.,.65,.43),(.31,.22)),
            # Broad lamp-side bounce catches both the raised core and the
            # downturned face, above the small pool on the metal tray.
            _light('Warm return on teacher',(x+.49,y+.31,BULB_Z+.19),teacher,
                   10.,(1.,.56,.33),(.55,.66)),
        ]

    # Move the return and overhead watts into the smaller window banks.
    # The board has a separate wash to keep it legible past the teacher.
    lights = [
        _light('Window key',(4.25,-1.85,2.49),(0,-.12,1.),600,(1.,.934,.84),(1.94,1.68)),
        _light('North window',(4.57,2.13,2.36),(-.15,2.49,1.08),289,(.79,.92,1.),(1.95,1.63)),
        _light('Return',(-2.75,-2.16,2.04),(0,0,1.02),26,(.84,.92,1.),(3.2,2.56)),
        _light('Shelf bounce',(-1.61,3.54,2.88),(0,.3,1.06),55.5,(1.,.86,.75),(2.3,1.62)),
        _light('Overhead',(-.4,.78,3.075),(0,.47,0),42,(.89,.95,1.),(4.5,3.6)),
        _light('Board wash',(.45,-2.26,2.94),(0,-4.32,1.41),70,(1.,.96,.89),(3.1,1.4)),
    ]
    if mode == 'morning':
        for light in lights:
            if light.name.startswith(('Return','Overhead','Shelf bounce')):
                light.data.energy *= .84
        # Project the 2.31 m transom near x=.16 and the first pier near
        # y=.94, in the floor visible between T3's tables and the class.
        lights.append(_light('Low sun',(4.92,.53,2.39),(0,0,0),14.5,
                             (1.,.89,.74),.32,'SUN'))
    return lights
