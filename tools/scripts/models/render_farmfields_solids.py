"""Open staged opaque Farmlands meshes and render three angles for inspection."""

import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector


stage = Path(sys.argv[sys.argv.index('--') + 1])
crops_only = '--crops' in sys.argv
details = '--details' in sys.argv
fence_only = '--fence' in sys.argv
root = Path(__file__).resolve().parents[3]
scene = bpy.context.scene
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)

layout = {
    'vegetable-row': (-7, 0), 'fence-run': (0, 0), 'stonewall-run': (7, 0),
    'hedge-run': (-7, 4), 'wildflowers-plot': (0, 5), 'sheaves': (7, 5),
    'road-passage': (-8, 9), 'road-exit': (-6, 10), 'scarecrow-grim': (0, 10), 'haystack': (7, 10),
    'pasture-plot': (-7, 15), 'tallgrass-plot': (0, 15), 'wheat-field': (9, 17),
    'stone-hearth': (-7, 21), 'broadleaf': (0, 22),
}
if crops_only:
    layout = {
        'pasture-field': (-11, 0), 'pasture-plot': (0, 0), 'pasture-row': (9, 0),
        'tallgrass-field': (-11, 9), 'tallgrass-plot': (0, 9), 'tallgrass-row': (9, 9),
        'wheat-field': (-11, 18), 'wildflowers-plot': (0, 18), 'vegetable-row': (9, 18),
    }
if details:
    layout = {'sheaves': (0, 0), 'vegetable-row': (0, 7), 'wheat-field': (0, 14)}
if fence_only:
    layout = {'fence-run': (0, 0)}
for key, position in layout.items():
    bpy.ops.import_scene.gltf(filepath=str(stage / f'{key}-solid-v01.glb'))
    for obj in bpy.context.selected_objects:
        obj.location.x += position[0]
        obj.location.y += position[1]

bpy.ops.mesh.primitive_plane_add(size=400)
ground = bpy.context.object
material = bpy.data.materials.new('Farmlands ground')
material.use_nodes = True
nodes = material.node_tree.nodes
tex = nodes.new('ShaderNodeTexImage')
tex.image = bpy.data.images.load(str(root / 'content/backdrops/fields-revisited-ground-v04.jpg'))
uv = nodes.new('ShaderNodeTexCoord')
mapping = nodes.new('ShaderNodeVectorMath')
mapping.operation = 'SCALE'
mapping.inputs['Scale'].default_value = 100
links = material.node_tree.links
links.new(uv.outputs['UV'], mapping.inputs[0])
links.new(mapping.outputs[0], tex.inputs['Vector'])
links.new(tex.outputs['Color'], nodes['Principled BSDF'].inputs['Base Color'])
ground.data.materials.append(material)

scene.world = bpy.data.worlds.new('Overcast daylight')
scene.world.use_nodes = True
scene.world.node_tree.nodes['Background'].inputs[0].default_value = (0.72, 0.76, 0.82, 1)
scene.world.node_tree.nodes['Background'].inputs[1].default_value = 0.45
sun = bpy.data.objects.new('Diffuse daylight', bpy.data.lights.new('Diffuse daylight', 'SUN'))
scene.collection.objects.link(sun)
sun.data.energy = 2
sun.data.angle = math.radians(25)
sun.rotation_euler = (math.radians(24), math.radians(-30), math.radians(10))

camera = bpy.data.objects.new('Preview', bpy.data.cameras.new('Preview'))
scene.collection.objects.link(camera)
scene.camera = camera
scene.render.engine = 'BLENDER_EEVEE'
scene.render.resolution_x, scene.render.resolution_y = 1600, 1000
scene.render.image_settings.file_format = 'PNG'
shots = (
    ('front', (5, -25, 30), (1, 9, 0.8), 36),
    ('side', (26, 0, 14), (1, 6, 1.1), 28),
    ('back', (-12, 28, 13), (0, 7, 1.0), 30),
)
if crops_only:
    shots = (
        ('crops-high', (2, -18, 37), (-3, 9, 0.5), 39),
        ('crops-low', (4, -29, 20), (-3, 8, 0.5), 40),
    )
if details:
    shots = (
        ('sheaves-three-quarter', (3.9, -5.4, 2.7), (0, 0, 0.89), 3.6),
        ('sheaves-side', (5.5, 1.5, 2.4), (0, 0, 0.89), 3.6),
        ('vegetables-detail', (4, 3.0, 2.3), (0, 7, 0.3), 7.0),
        ('wheat-detail', (7.8, 6.1, 2.5), (0, 14, 0.66), 13.8),
    )
if fence_only:
    shots = (
        ('fence-front', (1.8, -10, 3.7), (0, 0, 0.75), 6.9),
        ('fence-oblique', (6.4, -7.1, 4.2), (0, 0, 0.75), 6.25),
    )
for name, position, aim, scale in shots:
    output = stage / f'solids-{name}.png'
    if output.exists():
        raise FileExistsError(output)
    camera.location = position
    camera.rotation_euler = (Vector(aim) - camera.location).to_track_quat('-Z', 'Y').to_euler()
    camera.data.type = 'ORTHO'
    camera.data.ortho_scale = scale
    scene.render.filepath = str(output)
    bpy.ops.render.render(write_still=True)
