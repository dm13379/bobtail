"""用 Blender 4.5 逐项比较 Pine Ledge 的机位、光照、材质与曝光。"""

import argparse
from math import cos, pi, radians, sin
from pathlib import Path

import bpy
import numpy as np

import house
import look
import site_model


OUTPUT = Path(__file__).resolve().parents[1] / ".studies"
DEFAULTS = dict(lens=50, height=16, angle=32, sun_alt=22, sun_dir=55,
                rough=.57, reflection=.07, roof=.39, warm=1, ev=0)
TRIALS = {
    "camera": dict(lens=(28, 50, 75), height=(6, 16, 25), angle=(22, 32, 42)),
    "light": dict(sun_alt=(14, 22, 32), sun_dir=(-35, 30, 55)),
    "material": dict(rough=(.25, .57, .82), reflection=(.025, .07, .16),
                     roof=(.18, .39, .7)),
    "exposure": dict(ev=(-.5, 0, .5), warm=(.25, 1, 3)),
    "guide": {},
}


def configure_cycles(scene):
    scene.render.engine = "CYCLES"
    scene.render.use_persistent_data = True
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = "OPENIMAGEDENOISE"
    scene.cycles.use_adaptive_sampling = False
    scene.cycles.seed = 0
    prefs = bpy.context.preferences.addons["cycles"].preferences
    supported = {entry[0] for entry in prefs.get_device_types(bpy.context)}
    for backend in ("OPTIX", "CUDA"):
        if backend not in supported:
            continue
        devices = prefs.get_devices_for_type(backend)
        if devices:
            prefs.compute_device_type = backend
            for device in devices:
                device.use = device.type == backend
            scene.cycles.device = "GPU"
            print(backend, devices[0].name, flush=True)
            return
    scene.cycles.device = "CPU"
    print("Cycles CPU", flush=True)


def building_points(scene, materials):
    previous = set(scene.objects)
    house.build(materials)
    bpy.context.view_layer.update()
    meshes = []
    for obj in scene.objects:
        if obj in previous or obj.type != "MESH" or obj.hide_render:
            continue
        vertices = obj.data.vertices
        coords = np.empty(3 * len(vertices), dtype=np.float32)
        vertices.foreach_get("co", coords)
        transform = np.asarray(obj.matrix_world)
        meshes.append(coords.reshape(-1, 3) @ transform[:3, :3].T + transform[:3, 3])
    return (np.concatenate(meshes) - (18, 6, 0)).T


def matching_distance(points, lens):
    # 只随镜头匹配距离。机高和方位实验沿用同一水平半径。
    x, y, z = points
    a = radians(DEFAULTS["angle"])
    near = x * sin(a) - y * cos(a)
    scaled = (z - DEFAULTS["height"]) * lens / 24
    low = near.max()
    high = low + np.ptp(scaled) / .74
    while high - low > .001:
        mid = (low + high) / 2
        if np.ptp(scaled / (mid - near)) > .74:
            low = mid
        else:
            high = mid
    return high


def frame(camera, points, distance, lens, height, angle):
    x, y, z = points
    a = radians(angle)
    camera.location = (18 + distance * sin(a), 6 - distance * cos(a), height)
    camera.rotation_euler = (pi / 2, 0, a)
    camera.data.lens = lens
    scale = lens / (36 * (distance - x * sin(a) + y * cos(a)))
    u = (x * cos(a) + y * sin(a)) * scale
    v = (z - height) * scale
    # 水平移轴相机的两项偏移都以传感器宽度为单位。
    camera.data.shift_x = (u.min() + u.max()) / 2 - .03
    camera.data.shift_y = (v.min() + v.max()) / 2 - .01 * 24 / 36


def variants(stage, baseline):
    yield "guide" if stage == "guide" else f"{stage}_base", baseline
    for key, values in TRIALS[stage].items():
        for value in values:
            if value != baseline[key]:
                yield f"{stage}_{key}_{value:g}", baseline | {key: value}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stages", choices=TRIALS, nargs="+")
    for key, value in DEFAULTS.items():
        parser.add_argument("--" + key.replace("_", "-"), type=float, default=value)
    baseline = vars(parser.parse_args())
    stages = baseline.pop("stages")

    OUTPUT.mkdir(exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    configure_cycles(scene)
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.view_settings.view_transform = "AgX"
    materials = look.setup()
    points = building_points(scene, materials)
    site_model.build(materials)
    camera = bpy.data.objects.new("Shift", bpy.data.cameras.new("36x24"))
    scene.collection.objects.link(camera)
    scene.camera = camera
    camera.data.sensor_fit = "HORIZONTAL"
    camera.data.sensor_width = 36
    camera.data.clip_end = 1500

    distances = {}
    for stage in stages:
        width, samples = {
            "camera": (576, 8), "light": (576, 8),
            "material": (1056, 20), "exposure": (1056, 20),
            "guide": (1536, 64),
        }[stage]
        scene.render.resolution_x = width
        scene.render.resolution_y = width * 2 // 3
        scene.cycles.samples = samples
        for name, params in variants(stage, baseline):
            lens = params["lens"]
            if lens not in distances:
                distances[lens] = matching_distance(points, lens)
            distance = distances[lens]
            frame(camera, points, distance, lens, params["height"], params["angle"])
            look.adjust(materials, sun_alt=params["sun_alt"], sun_dir=params["sun_dir"],
                        rough=params["rough"], reflection=params["reflection"],
                        roof=params["roof"], warm=params["warm"])
            scene.view_settings.exposure = params["ev"]
            scene.render.filepath = str(OUTPUT / f"{name}.png")
            print(f"{name} distance={distance:.2f}ft {params}", flush=True)
            bpy.ops.render.render(write_still=True)
    scene.render.use_persistent_data = False


if __name__ == "__main__":
    main()
