"""Preview render of the farm fields kit (wheat, pasture, tall grass blocks beside people-high cylinders), for looking at the pieces
before they are registered (the user's rule: show a render before registering; nothing hand-modelled).

  blender -b content/models/farmfields/farmfields-kit-v01.blend -t 2 -P tools/scripts/models/render_farmfields_preview.py -- <output prefix>

Writes <prefix>-game.png, <prefix>-low.png, <prefix>-close.png. Add a `put('farmfields-<piece>', x, y)` line for each new piece.
"""
import bpy, math, sys
from mathutils import Vector
out = sys.argv[sys.argv.index('--') + 1]
scene = bpy.context.scene
objs = {o.name: o for o in scene.objects if o.type == 'MESH'}
for o in objs.values(): o.location = (0, 500, 0)
W, D = 12.124, 7.5
def put(name, x, y):
    if name not in objs:
        return
    o = objs[name].copy(); scene.collection.objects.link(o); o.location = (x, y, 0)
for bx in range(3):
    for by in range(2):
        put('farmfields-wheat-field', bx * W, by * D + (0 if True else 0))
for bx in range(2):
    put('farmfields-pasture-field', bx * W, -D - 3.0)
put('farmfields-pasture-plot', -W / 2 - 3.5, -D - 1.5)
for by in range(2):
    put('farmfields-tallgrass-field', 3 * W, by * D)
put('farmfields-tallgrass-plot', 3 * W - 3.46, -D - 1.5)
put('farmfields-tallgrass-row', 3 * W + 3.5, -D * 0.5 - 0.9)
photos = 'farmfields-vegetable-row' in objs
put('farmfields-vegetable-row', -6, 0)
put('farmfields-fence-run', 0, 0)
put('farmfields-stonewall-run', 6, 0)
put('farmfields-hedge-run', -6, 6)
put('farmfields-wildflowers-plot', 0, 6)
put('farmfields-sheaves', 6, 6)
put('farmfields-scarecrow', -6, 12)
put('farmfields-scarecrow-grim', 0, 12)
put('farmfields-haystack', 6, 12)
def ground(x0, y0, x1, y1, path, tile, z):
    bpy.ops.mesh.primitive_plane_add(size=1, location=((x0 + x1) / 2, (y0 + y1) / 2, z))
    p = bpy.context.object; p.scale = (x1 - x0, y1 - y0, 1)
    m = bpy.data.materials.new('ground'); m.use_nodes = True
    nt = m.node_tree; tex = nt.nodes.new('ShaderNodeTexImage'); tex.image = bpy.data.images.load(path)
    mp = nt.nodes.new('ShaderNodeMapping'); tc = nt.nodes.new('ShaderNodeTexCoord')
    mp.inputs['Scale'].default_value = ((x1 - x0) / tile, (y1 - y0) / tile, 1)
    nt.links.new(tc.outputs['UV'], mp.inputs['Vector']); nt.links.new(mp.outputs['Vector'], tex.inputs['Vector'])
    nt.links.new(tex.outputs['Color'], nt.nodes['Principled BSDF'].inputs['Base Color'])
    nt.nodes['Principled BSDF'].inputs['Roughness'].default_value = 1.0
    p.data.materials.append(m)
R = 'C:/EmberEngineB/content/'
ground(-60, -60, 100, 80, R + 'ground/plains-grass-ground-v03-seamless.png', 10.0, 0.0)
ground(-W / 2 - 0.9, -D / 2 - 0.2, 2.5 * W + 0.9, 1.5 * D + 0.2, R + 'models/textures/farmlands-tilled-soil-v01.jpg', 4.0, 0.01)
ground(-60, -5.3, 100, -4.0, R + 'models/textures/farmlands-tilled-soil-v01.jpg', 6.0, 0.012)   # a lane
if not photos:
    bpy.ops.mesh.primitive_cylinder_add(radius=0.38, depth=2.65, location=(W * 0.8, 1.0, 1.325))
    bpy.ops.mesh.primitive_cylinder_add(radius=0.38, depth=2.65, location=(W * 1.3, -4.6, 1.325))
    bpy.ops.mesh.primitive_cylinder_add(radius=0.38, depth=2.65, location=(W * 3.0, 1.0, 1.325))
sun = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN')); scene.collection.objects.link(sun)
sun.data.energy = 4.5; sun.data.angle = math.radians(2); sun.rotation_euler = (math.radians(52), 0, math.radians(40))
scene.world = scene.world or bpy.data.worlds.new('w'); scene.world.use_nodes = True
scene.world.node_tree.nodes['Background'].inputs[0].default_value = (0.55, 0.66, 0.85, 1)
scene.world.node_tree.nodes['Background'].inputs[1].default_value = 1.0
for e in ('BLENDER_EEVEE_NEXT', 'BLENDER_EEVEE'):
    try:
        scene.render.engine = e; break
    except Exception: pass
scene.render.resolution_x, scene.render.resolution_y = 1600, 900
scene.view_settings.view_transform = 'Standard'
cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); scene.collection.objects.link(cam); scene.camera = cam
shots = (('game', (W * 1.5, -38.0, 38.0), (W * 1.5, 0.5, 0.5), 50), ('low', (W * 1.3, -24.0, 5.5), (W * 2.3, 2.0, 0.8), 35),
         ('close', (W * 2.9, -12.0, 4.5), (W * 2.9, 1.0, 0.9), 40))
if photos:
    shots = (('game', (2, -19, 23), (0, 5.5, 0.9), 37),
             ('low', (-4, -23, 9), (0, 5.5, 1.0), 43),
             ('close', (2, -4, 7), (0, 10, 1.35), 29))
for tag, pos, look, lens in shots:
    cam.location = pos; cam.data.lens = lens
    cam.rotation_euler = (Vector(look) - Vector(pos)).to_track_quat('-Z', 'Y').to_euler()
    scene.render.filepath = f'{out}-{tag}.png'
    bpy.ops.render.render(write_still=True)
