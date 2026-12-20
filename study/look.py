"""Daylight and materials for the Pine Ledge scale study. One scene unit is one foot."""

from math import cos, radians, sin

import bpy
from mathutils import Vector


def _node(tree, kind, x, y=0):
    node = tree.nodes.new("ShaderNode" + kind)
    node.location = (x, y)
    return node


def _material(name, shader):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    tree = mat.node_tree
    tree.nodes.clear()
    surface = _node(tree, shader, 0)
    surface.name = "Surface"
    output = _node(tree, "OutputMaterial", 320)
    tree.links.new(surface.outputs[0], output.inputs["Surface"])
    return mat, surface


def _finish(name, color, roughness, metallic=0, *, grain=None, relief=0, variation=0):
    mat, surface = _material(name, "BsdfPrincipled")
    surface.inputs["Base Color"].default_value = (*color, 1)
    surface.inputs["Roughness"].default_value = roughness
    surface.inputs["Metallic"].default_value = metallic
    if grain:
        tree = mat.node_tree
        coords = _node(tree, "TexCoord", -1050)
        stretch = _node(tree, "VectorMath", -840)
        stretch.operation = "MULTIPLY"
        stretch.inputs[1].default_value = grain
        tree.links.new(coords.outputs["Object"], stretch.inputs[0])
        noise = _node(tree, "TexNoise", -630)
        noise.inputs["Scale"].default_value = 1
        noise.inputs["Detail"].default_value = 3
        tree.links.new(stretch.outputs[0], noise.inputs["Vector"])
        tint = _node(tree, "ValToRGB", -370)
        for stop, gain in zip(tint.color_ramp.elements, (1 - variation, 1 + variation)):
            stop.color = (*(c * gain for c in color), 1)
        tree.links.new(noise.outputs["Fac"], tint.inputs["Fac"])
        tree.links.new(tint.outputs["Color"], surface.inputs["Base Color"])
        bump = _node(tree, "Bump", -290, -320)
        bump.inputs["Distance"].default_value = relief
        bump.inputs["Strength"].default_value = 0.4
        tree.links.new(noise.outputs["Fac"], bump.inputs["Height"])
        tree.links.new(bump.outputs["Normal"], surface.inputs["Normal"])
    return mat


def _glazing():
    mat, mix = _material("Clear insulated glazing", "MixShader")
    tree = mat.node_tree
    # Schlick's approximation for a thin pane, independent of mesh winding.
    facing = _node(tree, "LayerWeight", -720, 260)
    facing.inputs["Blend"].default_value = 0.5
    fifth = _node(tree, "Math", -510, 260)
    fifth.operation = "POWER"
    fifth.inputs[1].default_value = 5
    tree.links.new(facing.outputs["Facing"], fifth.inputs[0])
    fresnel = _node(tree, "Math", -300, 260)
    fresnel.name = "Reflectance"
    fresnel.operation = "MULTIPLY_ADD"
    tree.links.new(fifth.outputs[0], fresnel.inputs[0])
    tree.links.new(fresnel.outputs[0], mix.inputs[0])
    clear = _node(tree, "BsdfTransparent", -300, -10)
    clear.inputs["Color"].default_value = (0.87, 0.92, 0.91, 1)
    mirror = _node(tree, "BsdfAnisotropic", -300, -200)
    mirror.inputs["Roughness"].default_value = 0.025
    mirror.inputs["Color"].default_value = (0.98, 0.99, 1, 1)
    tree.links.new(clear.outputs[0], mix.inputs[1])
    tree.links.new(mirror.outputs[0], mix.inputs[2])
    return mat


def _daylight(scene):
    world = bpy.data.worlds.new("Winter sky")
    scene.world = world
    world.use_nodes = True
    tree = world.node_tree
    tree.nodes.clear()
    coords = _node(tree, "TexCoord", -730)
    axis = _node(tree, "SeparateXYZ", -510)
    tree.links.new(coords.outputs["Generated"], axis.inputs[0])
    sky = _node(tree, "ValToRGB", -300)
    sky.color_ramp.elements[0].color = (1.55, 1.84, 2.15, 1)
    sky.color_ramp.elements[1].color = (0.25, 0.49, 0.88, 1)
    sky.color_ramp.elements.new(0.35).color = (0.60, 0.98, 1.51, 1)
    tree.links.new(axis.outputs["Z"], sky.inputs["Fac"])
    background = _node(tree, "Background", 0)
    tree.links.new(sky.outputs["Color"], background.inputs["Color"])
    output = _node(tree, "OutputWorld", 230)
    tree.links.new(background.outputs[0], output.inputs["Surface"])

    sun = bpy.data.lights.new("Morning", "SUN")
    sun.energy = 14
    sun.angle = radians(0.55)
    sun.color = (1, 0.875, 0.73)
    scene.collection.objects.link(bpy.data.objects.new("Morning", sun))
    for z in (7.5, 17.5, 28):
        for x in (7, 19, 30):
            light = bpy.data.lights.new("Interior", "POINT")
            light.color = (1, 0.53, 0.27)
            light.shadow_soft_size = 0.55
            fixture = bpy.data.objects.new("Interior", light)
            fixture.location = (x, 7, z)
            scene.collection.objects.link(fixture)


def setup():
    _daylight(bpy.context.scene)
    lamp, emitter = _material("Lamp diffuser", "Emission")
    emitter.inputs["Color"].default_value = (1, 0.57, 0.31, 1)
    m = {
        "glass": _glazing(),
        "lamp": lamp,
        "metal": _finish("Standing seam", (0.085, 0.10, 0.105), 0.39, 0.65,
                         grain=(0.7, 0.7, 0.7), relief=0.012, variation=0.12),
        "steel": _finish("Dark frames", (0.031, 0.039, 0.041), 0.42, 0.44),
        "block": _finish("Concrete block", (0.255, 0.258, 0.248), 0.85,
                         grain=(4, 4, 4), relief=0.026, variation=0.42),
        "mortar": _finish("Mortar", (0.35, 0.34, 0.32), 0.92),
        "interior": _finish("Plaster", (0.72, 0.65, 0.54), 0.82),
        "floor": _finish("Floorboards", (0.39, 0.225, 0.116), 0.54),
        "snow": _finish("Snow", (0.85, 0.88, 0.91), 0.81,
                        grain=(1.1, 1.1, 1.1), relief=0.06, variation=0.08),
        "pine": _finish("Needles", (0.026, 0.068, 0.044), 0.74),
        "trunk": _finish("Bark", (0.094, 0.059, 0.038), 0.87),
        "lake": _finish("Lake", (0.042, 0.144, 0.196), 0.24),
        "mountain": _finish("Distant slope", (0.16, 0.215, 0.26), 0.94),
    }
    for name, tone in (("wood", (0.31, 0.139, 0.055)), ("wood2", (0.36, 0.175, 0.078)),
                       ("wood3", (0.275, 0.12, 0.049))):
        m[name] = _finish(name, tone, 0.57, grain=(5, 5, 0.38), relief=0.01, variation=0.52)
    adjust(m)
    return m


def adjust(m, *, sun_alt=22, sun_dir=55, rough=0.57, reflection=0.07, roof=0.39, warm=1.0):
    """Set independent study variables. Solar bearing increases from -Y towards +X."""
    alt, azimuth = radians(sun_alt), radians(sun_dir)
    to_sun = Vector((cos(alt) * sin(azimuth), -cos(alt) * cos(azimuth), sin(alt)))
    scene = bpy.context.scene
    scene.objects["Morning"].rotation_euler = to_sun.to_track_quat("Z", "Y").to_euler()
    for name in ("wood", "wood2", "wood3", "metal"):
        surface = m[name].node_tree.nodes["Surface"]
        surface.inputs["Roughness"].default_value = roof if name == "metal" else rough
    fresnel = m["glass"].node_tree.nodes["Reflectance"]
    fresnel.inputs[1].default_value = 1 - reflection
    fresnel.inputs[2].default_value = reflection
    m["lamp"].node_tree.nodes["Surface"].inputs["Strength"].default_value = 4.5 * warm
    for obj in scene.objects:
        if obj.type == "LIGHT" and obj.data.type == "POINT":
            obj.data.energy = 125 * warm
