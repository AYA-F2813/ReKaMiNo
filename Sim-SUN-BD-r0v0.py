"""
Micro-Nova Visualization for Blender 4.x
Red Kachina - The Cleansing
Based on L/T-Theory: T-Raum manifestation of L-Raum energy transfer
"""

import bpy
import bmesh
import math
import random
from mathutils import Vector, Euler
import numpy as np

# ============================================
# CONFIGURATION
# ============================================

SEED = 2813
random.seed(SEED)
np.random.seed(SEED)

FRAME_START = 1
FRAME_BUILDUP = 120  # Energy accumulation phase
FRAME_TRIGGER = 150  # The spark
FRAME_NOVA = 200  # Maximum expansion
FRAME_END = 400  # Dissipation

SUN_RADIUS = 2.0
CORONA_RADIUS = 3.5
CME_PARTICLES = 5000
NOVA_PARTICLES = 15000


# ============================================
# CLEANUP
# ============================================

def clear_scene():
    """Remove all objects, materials, particles, caches"""
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)

    for collection in bpy.data.collections:
        bpy.data.collections.remove(collection)

    for material in bpy.data.materials:
        bpy.data.materials.remove(material)

    for particle in bpy.data.particles:
        bpy.data.particles.remove(particle)

    for mesh in bpy.data.meshes:
        bpy.data.meshes.remove(mesh)


clear_scene()

# ============================================
# SCENE SETUP
# ============================================

scene = bpy.context.scene
scene.frame_start = FRAME_START
scene.frame_end = FRAME_END
scene.render.engine = 'CYCLES'
scene.cycles.device = 'GPU'
scene.cycles.samples = 64
scene.render.resolution_x = 1920
scene.render.resolution_y = 1080
scene.render.fps = 30

# Enable HDR and color management
scene.view_settings.view_transform = 'Filmic'
scene.view_settings.look = 'High Contrast'

# ============================================
# WORLD - SPACE BACKGROUND
# ============================================

world = bpy.data.worlds.new("MicroNova_World")
scene.world = world
world.use_nodes = True
nodes = world.node_tree.nodes
links = world.node_tree.links
nodes.clear()

# Background nodes
bg_node = nodes.new('ShaderNodeBackground')
bg_node.inputs['Color'].default_value = (0.005, 0.003, 0.01, 1.0)
bg_node.inputs['Strength'].default_value = 0.1

output_node = nodes.new('ShaderNodeOutputWorld')
links.new(bg_node.outputs['Background'], output_node.inputs['Surface'])


# ============================================
# SUN CORE - EMISSION SHADER WITH ANIMATION
# ============================================

def create_sun_core():
    """Create the central star with animated emission"""
    bpy.ops.mesh.primitive_uv_sphere_add(
        segments=128, ring_count=64, radius=SUN_RADIUS, location=(0, 0, 0)
    )
    sun = bpy.context.active_object
    sun.name = "Sun_Core"

    # Smooth shading
    bpy.ops.object.shade_smooth()

    # Subdivision surface for detail
    subsurf = sun.modifiers.new(name="Subdivision", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 3

    # Material - animated emission
    mat = bpy.data.materials.new(name="Sun_Core_Material")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    # Noise texture for surface turbulence
    noise_tex = nodes.new('ShaderNodeTexNoise')
    noise_tex.inputs['Scale'].default_value = 8.0
    noise_tex.inputs['Detail'].default_value = 8.0
    noise_tex.inputs['Roughness'].default_value = 0.7

    # Color ramp for temperature gradient
    ramp = nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].color = (0.8, 0.2, 0.05, 1.0)  # Deep red
    ramp.color_ramp.elements[1].color = (1.0, 0.6, 0.1, 1.0)  # Orange
    ramp.color_ramp.elements.new(position=0.7)
    ramp.color_ramp.elements[2].color = (1.0, 0.9, 0.5, 1.0)  # Yellow-white
    ramp.color_ramp.elements.new(position=0.9)
    ramp.color_ramp.elements[3].color = (0.9, 0.95, 1.0, 1.0)  # White-blue

    links.new(noise_tex.outputs['Fac'], ramp.inputs['Fac'])

    # Emission shader
    emission = nodes.new('ShaderNodeEmission')

    # Animated emission strength
    fcurve = emission.inputs[1].driver_add("default_value")
    driver = fcurve.driver
    driver.type = 'SCRIPTED'
    driver.expression = f"10 + 90 * max(0, (frame - {FRAME_BUILDUP}) / ({FRAME_TRIGGER} - {FRAME_BUILDUP}))**2 + 500 * max(0, (frame - {FRAME_TRIGGER}) / ({FRAME_NOVA} - {FRAME_TRIGGER}))**0.5 * exp(-(frame - {FRAME_TRIGGER}) / 50)"

    links.new(ramp.outputs['Color'], emission.inputs['Color'])

    output = nodes.new('ShaderNodeOutputMaterial')
    links.new(emission.outputs['Emission'], output.inputs['Surface'])

    sun.data.materials.append(mat)

    # Animate noise scale for turbulence
    noise_tex.inputs['Scale'].driver_add("default_value").driver.expression = (
        f"8 + 20 * max(0, (frame - {FRAME_BUILDUP}) / ({FRAME_TRIGGER} - {FRAME_BUILDUP}))"
    )

    return sun


sun_core = create_sun_core()


# ============================================
# CORONA - VOLUMETRIC ATMOSPHERE
# ============================================

def create_corona():
    """Volumetric corona with animated density"""
    bpy.ops.mesh.primitive_uv_sphere_add(
        segments=64, ring_count=32, radius=CORONA_RADIUS, location=(0, 0, 0)
    )
    corona = bpy.context.active_object
    corona.name = "Corona"

    bpy.ops.object.shade_smooth()

    # Solidify modifier for volume
    solidify = corona.modifiers.new(name="Volume", type='SOLIDIFY')
    solidify.thickness = 1.5
    solidify.offset = 0

    # Material - volumetric scattering
    mat = bpy.data.materials.new(name="Corona_Material")
    mat.use_nodes = True
    mat.blend_method = 'BLEND'
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    # Volume scatter
    scatter = nodes.new('ShaderNodeVolumeScatter')
    scatter.inputs['Density'].default_value = 0.5
    scatter.inputs['Color'].default_value = (1.0, 0.4, 0.1, 1.0)

    # Animated density driver
    fcurve = scatter.inputs['Density'].driver_add("default_value")
    driver = fcurve.driver
    driver.type = 'SCRIPTED'
    driver.expression = (
        f"0.3 + 2.0 * max(0, (frame - {FRAME_BUILDUP}) / ({FRAME_TRIGGER} - {FRAME_BUILDUP})) + "
        f"15.0 * max(0, (frame - {FRAME_TRIGGER}) / ({FRAME_NOVA} - {FRAME_TRIGGER})) * "
        f"exp(-(frame - {FRAME_TRIGGER}) / 80)"
    )

    output = nodes.new('ShaderNodeOutputMaterial')
    links.new(scatter.outputs['Volume'], output.inputs['Volume'])

    corona.data.materials.append(mat)

    return corona


corona = create_corona()


# ============================================
# CME PARTICLE SYSTEM - CORONAL MASS EJECTION
# ============================================

def create_cme_particles():
    """Particle system for coronal mass ejection"""

    # Emitter mesh (icosphere)
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=SUN_RADIUS * 1.05, location=(0, 0, 0))
    emitter = bpy.context.active_object
    emitter.name = "CME_Emitter"

    # Particle settings
    ps = emitter.modifiers.new("CME_Particles", type='PARTICLE_SYSTEM')
    particle_system = emitter.particle_systems[0]
    settings = particle_system.settings

    settings.name = "CME_Particles"
    settings.count = CME_PARTICLES
    settings.frame_start = FRAME_BUILDUP
    settings.frame_end = FRAME_NOVA
    settings.lifetime = 250
    settings.lifetime_random = 0.3

    # Physics
    settings.physics_type = 'NEWTON'
    settings.mass = 0.1
    settings.particle_size = 0.15
    settings.size_random = 0.8

    # Velocity - radial outward
    settings.normal_factor = 5.0
    settings.factor_random = 0.5  # Geändert von normal_random

    # Gravity off (space)
    settings.effector_weights.gravity = 0.0

    # Brownian motion for turbulence
    settings.brownian_factor = 0.5
    settings.drag_factor = 0.1

    # Render as halo
    settings.render_type = 'OBJECT'

    # Create particle object (small glowing sphere)
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=0.08, location=(10, 10, 10))
    particle_obj = bpy.context.active_object
    particle_obj.name = "CME_Particle"

    # Particle material - hot plasma
    pmat = bpy.data.materials.new("CME_Particle_Material")
    pmat.use_nodes = True
    nodes = pmat.node_tree.nodes
    links = pmat.node_tree.links
    nodes.clear()

    emission = nodes.new('ShaderNodeEmission')
    emission.inputs['Color'].default_value = (1.0, 0.3, 0.05, 1.0)
    emission.inputs['Strength'].default_value = 50.0

    output = nodes.new('ShaderNodeOutputMaterial')
    links.new(emission.outputs['Emission'], output.inputs['Surface'])

    particle_obj.data.materials.append(pmat)
    particle_obj.hide_render = True
    particle_obj.hide_viewport = True

    settings.instance_object = particle_obj

    # Animate normal_factor driver for increasing ejection velocity
    driver = settings.driver_add("normal_factor")
    driver.driver.type = 'SCRIPTED'
    driver.driver.expression = (
        f"2.0 + 8.0 * max(0, (frame - {FRAME_BUILDUP}) / ({FRAME_TRIGGER} - {FRAME_BUILDUP})) + "
        f"50.0 * max(0, (frame - {FRAME_TRIGGER}) / ({FRAME_NOVA} - {FRAME_TRIGGER}))**0.3"
    )

    return emitter


cme_emitter = create_cme_particles()


# ============================================
# NOVA EXPLOSION - MAIN EVENT
# ============================================

def create_nova_explosion():
    """The micro-nova explosion - directional energy burst"""

    # Main explosion emitter
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=4, radius=SUN_RADIUS, location=(0, 0, 0))
    nova_emitter = bpy.context.active_object
    nova_emitter.name = "Nova_Emitter"

    ps = nova_emitter.modifiers.new("Nova_Particles", type='PARTICLE_SYSTEM')
    particle_system = nova_emitter.particle_systems[0]
    settings = particle_system.settings

    settings.name = "Nova_Particles"
    settings.count = NOVA_PARTICLES
    settings.frame_start = FRAME_TRIGGER
    settings.frame_end = FRAME_TRIGGER + 5  # Quick burst
    settings.lifetime = 300
    settings.lifetime_random = 0.5

    # High velocity ejection
    settings.normal_factor = 40.0
    settings.factor_random = 0.3

    # Physics
    settings.physics_type = 'NEWTON'
    settings.mass = 0.05
    settings.particle_size = 0.2
    settings.size_random = 1.0

    settings.effector_weights.gravity = 0.0
    settings.brownian_factor = 2.0
    settings.drag_factor = 0.05

    # Render as object
    settings.render_type = 'OBJECT'

    # Create nova particle - larger, hotter
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=0.12, location=(20, 20, 20))
    nova_particle = bpy.context.active_object
    nova_particle.name = "Nova_Particle"

    nmat = bpy.data.materials.new("Nova_Particle_Material")
    nmat.use_nodes = True
    nodes = nmat.node_tree.nodes
    links = nmat.node_tree.links
    nodes.clear()

    # Color ramp for cooling
    ramp = nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].color = (0.6, 0.8, 1.0, 1.0)  # Blue-white (hottest)
    ramp.color_ramp.elements[1].color = (1.0, 0.9, 0.5, 1.0)  # Yellow
    ramp.color_ramp.elements.new(position=0.7)
    ramp.color_ramp.elements[2].color = (1.0, 0.3, 0.05, 1.0)  # Red
    ramp.color_ramp.elements.new(position=0.95)
    ramp.color_ramp.elements[3].color = (0.2, 0.05, 0.05, 1.0)  # Dark red

    # Particle info for age-based color
    info = nodes.new('ShaderNodeParticleInfo')
    links.new(info.outputs['Age'], ramp.inputs['Fac'])

    # Divide by lifetime to normalize
    math_div = nodes.new('ShaderNodeMath')
    math_div.operation = 'DIVIDE'
    math_div.inputs[1].default_value = 300.0
    links.new(info.outputs['Age'], math_div.inputs[0])
    links.new(math_div.outputs['Value'], ramp.inputs['Fac'])

    emission = nodes.new('ShaderNodeEmission')
    links.new(ramp.outputs['Color'], emission.inputs['Color'])
    emission.inputs['Strength'].default_value = 200.0

    output = nodes.new('ShaderNodeOutputMaterial')
    links.new(emission.outputs['Emission'], output.inputs['Surface'])

    nova_particle.data.materials.append(nmat)
    nova_particle.hide_render = True
    nova_particle.hide_viewport = True

    settings.instance_object = nova_particle

    return nova_emitter


nova_emitter = create_nova_explosion()


# ============================================
# SHOCKWAVE - EXPANDING RING
# ============================================

def create_shockwave():
    """Expanding shockwave ring"""
    bpy.ops.mesh.primitive_torus_add(
        major_radius=SUN_RADIUS, minor_radius=0.05,
        major_segments=128, minor_segments=16,
        location=(0, 0, 0)
    )
    shockwave = bpy.context.active_object
    shockwave.name = "Shockwave"

    bpy.ops.object.shade_smooth()

    # Material - bright emission
    mat = bpy.data.materials.new("Shockwave_Material")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    emission = nodes.new('ShaderNodeEmission')
    emission.inputs['Color'].default_value = (0.8, 0.9, 1.0, 1.0)
    emission.inputs['Strength'].default_value = 0.0  # Will be animated

    output = nodes.new('ShaderNodeOutputMaterial')
    links.new(emission.outputs['Emission'], output.inputs['Surface'])

    shockwave.data.materials.append(mat)

    # Animate scale - starts at FRAME_TRIGGER
    shockwave.scale = (0.01, 0.01, 0.01)
    shockwave.keyframe_insert(data_path="scale", frame=FRAME_TRIGGER)

    shockwave.scale = (40, 40, 40)
    shockwave.keyframe_insert(data_path="scale", frame=FRAME_NOVA)

    shockwave.scale = (80, 80, 80)
    shockwave.keyframe_insert(data_path="scale", frame=FRAME_END)

    # Animate emission strength
    emission.inputs['Strength'].keyframe_insert(data_path="default_value", frame=FRAME_TRIGGER - 1)
    emission.inputs['Strength'].default_value = 1000.0
    emission.inputs['Strength'].keyframe_insert(data_path="default_value", frame=FRAME_TRIGGER)
    emission.inputs['Strength'].default_value = 200.0
    emission.inputs['Strength'].keyframe_insert(data_path="default_value", frame=FRAME_NOVA)
    emission.inputs['Strength'].default_value = 10.0
    emission.inputs['Strength'].keyframe_insert(data_path="default_value", frame=FRAME_END)

    # Rotate shockwave for dramatic effect
    shockwave.rotation_euler = (math.radians(75), 0, 0)
    shockwave.keyframe_insert(data_path="rotation_euler", frame=FRAME_START)
    shockwave.rotation_euler = (math.radians(75), 0, math.radians(180))
    shockwave.keyframe_insert(data_path="rotation_euler", frame=FRAME_END)

    return shockwave


shockwave = create_shockwave()


# ============================================
# BROWN DWARF - THE CATALYST
# ============================================

def create_brown_dwarf():
    """The approaching Brown Dwarf - Red Kachina"""
    bpy.ops.mesh.primitive_uv_sphere_add(
        segments=64, ring_count=32, radius=1.5, location=(30, -10, 5)
    )
    bd = bpy.context.active_object
    bd.name = "Brown_Dwarf"

    bpy.ops.object.shade_smooth()

    # Material - dark red, glowing
    mat = bpy.data.materials.new("Brown_Dwarf_Material")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    noise = nodes.new('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value = 5.0
    noise.inputs['Detail'].default_value = 6.0

    ramp = nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].color = (0.1, 0.02, 0.0, 1.0)
    ramp.color_ramp.elements[1].color = (0.4, 0.1, 0.02, 1.0)

    links.new(noise.outputs['Fac'], ramp.inputs['Fac'])

    emission = nodes.new('ShaderNodeEmission')
    emission.inputs['Strength'].default_value = 3.0
    links.new(ramp.outputs['Color'], emission.inputs['Color'])

    output = nodes.new('ShaderNodeOutputMaterial')
    links.new(emission.outputs['Emission'], output.inputs['Surface'])

    bd.data.materials.append(mat)

    # Animate approach - gets closer over time
    bd.location = (30, -10, 5)
    bd.keyframe_insert(data_path="location", frame=FRAME_START)

    bd.location = (15, -5, 2.5)
    bd.keyframe_insert(data_path="location", frame=FRAME_BUILDUP)

    bd.location = (8, -2.5, 1.5)
    bd.keyframe_insert(data_path="location", frame=FRAME_TRIGGER)

    bd.location = (5, -1.5, 1.0)
    bd.keyframe_insert(data_path="location", frame=FRAME_NOVA)

    # Ignition - color shift to bright red
    emission.inputs['Strength'].default_value = 3.0
    emission.inputs['Strength'].keyframe_insert(data_path="default_value", frame=FRAME_NOVA - 1)

    emission.inputs['Strength'].default_value = 200.0
    emission.inputs['Color'].default_value = (1.0, 0.3, 0.05, 1.0)
    emission.inputs['Strength'].keyframe_insert(data_path="default_value", frame=FRAME_NOVA + 10)
    emission.inputs['Color'].keyframe_insert(data_path="default_value", frame=FRAME_NOVA + 10)

    return bd


brown_dwarf = create_brown_dwarf()


# ============================================
# CAMERA
# ============================================

def setup_camera():
    bpy.ops.object.camera_add(location=(0, -25, 5))
    cam = bpy.context.active_object
    cam.name = "MicroNova_Camera"
    scene.camera = cam

    # Track to constraint - always look at sun
    constraint = cam.constraints.new(type='TRACK_TO')
    constraint.target = sun_core
    constraint.track_axis = 'TRACK_NEGATIVE_Z'
    constraint.up_axis = 'UP_Y'

    # Animate camera dolly - pull back during explosion
    cam.location = (0, -25, 5)
    cam.keyframe_insert(data_path="location", frame=FRAME_START)

    cam.location = (0, -30, 8)
    cam.keyframe_insert(data_path="location", frame=FRAME_BUILDUP)

    cam.location = (0, -45, 15)
    cam.keyframe_insert(data_path="location", frame=FRAME_NOVA)

    cam.location = (0, -60, 20)
    cam.keyframe_insert(data_path="location", frame=FRAME_END)

    # Camera settings
    cam.data.lens = 50
    cam.data.sensor_width = 36

    return cam


camera = setup_camera()


# ============================================
# LIGHTING
# ============================================

def setup_lighting():
    # Key light from sun
    bpy.ops.object.light_add(type='POINT', location=(0, 0, 0))
    key_light = bpy.context.active_object
    key_light.name = "Sun_Light"
    key_light.data.energy = 10000
    key_light.data.color = (1.0, 0.6, 0.2)
    key_light.data.shadow_soft_size = 3.0

    # Animate light intensity
    key_light.data.energy = 1000
    key_light.data.keyframe_insert(data_path="energy", frame=FRAME_START)

    key_light.data.energy = 5000
    key_light.data.keyframe_insert(data_path="energy", frame=FRAME_BUILDUP)

    key_light.data.energy = 50000
    key_light.data.keyframe_insert(data_path="energy", frame=FRAME_TRIGGER)

    key_light.data.energy = 200000
    key_light.data.keyframe_insert(data_path="energy", frame=FRAME_NOVA)

    key_light.data.energy = 50000
    key_light.data.keyframe_insert(data_path="energy", frame=FRAME_END)

    return key_light


key_light = setup_lighting()


# ============================================
# COMPOSITOR - BLOOM/GLOW
# ============================================

def setup_compositor():
    # Enable compositor nodes via context to ensure proper initialization
    bpy.context.scene.use_nodes = True

    # Access the node tree directly from the scene
    try:
        nt = bpy.context.scene.node_tree
        if nt is None:
            raise AttributeError
    except AttributeError:
        print("Warning: Could not access compositor node tree. Compositor setup skipped.")
        return

    nodes = nt.nodes
    links = nt.links
    nodes.clear()

    render_layers = nodes.new('CompositorNodeRLayers')
    glare = nodes.new('CompositorNodeGlare')
    glare.glare_type = 'BLOOM'
    glare.threshold = 0.8
    glare.quality = 'HIGH'
    glare.size = 8

    composite = nodes.new('CompositorNodeComposite')

    links.new(render_layers.outputs['Image'], glare.inputs['Image'])
    links.new(glare.outputs['Image'], composite.inputs['Image'])


setup_compositor()

# ============================================
# OUTPUT SETTINGS
# ============================================

scene.render.image_settings.file_format = 'PNG'
scene.render.image_settings.color_mode = 'RGBA'
scene.render.image_settings.compression = 15
scene.render.filepath = "//MicroNova_Frame_"


# ============================================
# TIMELINE MARKERS
# ============================================

def add_markers():
    markers = [
        (FRAME_START, "Start"),
        (FRAME_BUILDUP, "Buildup"),
        (FRAME_TRIGGER, "TRIGGER"),
        (FRAME_NOVA, "NOVA"),
        (FRAME_END, "End"),
    ]

    for frame, name in markers:
        scene.timeline_markers.new(name=name, frame=frame)


add_markers()

# ============================================
# PRINT SUMMARY
# ============================================

print("=" * 60)
print("MICRO-NOVA VISUALIZATION - RED KACHINA")
print("=" * 60)
print(f"Timeline: Frame {FRAME_START} to {FRAME_END}")
print(f"  Buildup:  Frame {FRAME_BUILDUP} (Energy accumulation)")
print(f"  Trigger:  Frame {FRAME_TRIGGER} (The Spark)")
print(f"  Nova:     Frame {FRAME_NOVA} (Maximum expansion)")
print(f"  End:      Frame {FRAME_END} (Dissipation)")
print()
print("Objects created:")
print(f"  - Sun Core (radius={SUN_RADIUS})")
print(f"  - Corona (radius={CORONA_RADIUS})")
print(f"  - CME Particles ({CME_PARTICLES})")
print(f"  - Nova Particles ({NOVA_PARTICLES})")
print(f"  - Shockwave (expanding torus)")
print(f"  - Brown Dwarf (approaching)")
print(f"  - Camera (animated dolly)")
print(f"  - Key Light (animated intensity)")
print()
print("Cycles GPU rendering enabled")
print("Bloom/Glow compositor setup complete")
print()
print("Ready to render. Press F12 or run:")
print("  bpy.ops.render.render(animation=True)")
print("=" * 60)

# Set current frame to start
scene.frame_set(FRAME_START)