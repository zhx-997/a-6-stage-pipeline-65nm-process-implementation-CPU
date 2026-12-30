import argparse
import json
import math
from math import cos, sin, pi
from pathlib import Path
import sys
import time

import bpy
from bpy_extras.object_utils import world_to_camera_view
import numpy as np
from mathutils import Vector

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from chapters import CUTS, FPS, SHOTS

GEOMETRY = HERE/"geometry"
XY = {6: (-1.53, .12), 7: (.91, .12)}
SCALE = .00445
SURFACE = .355


def rgb(value):
    return (value, value, value, 1) if isinstance(value, (float, int)) else (*value, 1)


def link(name, data, at):
    item = bpy.data.objects.new(name, data)
    item.location = at
    bpy.context.collection.objects.link(item)
    return item


def shader(name, color, metal=0., rough=.3, grain=0., scale=180., light=0):
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    nodes, links = material.node_tree.nodes, material.node_tree.links
    surf = nodes.get("Principled BSDF")
    surf.inputs["Base Color"].default_value = rgb(color)
    surf.inputs["Metallic"].default_value = metal
    surf.inputs["Roughness"].default_value = rough
    if grain:
        xyz = nodes.new("ShaderNodeTexCoord")
        noise = nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = scale
        noise.inputs["Detail"].default_value = 2.
        noise.inputs["Roughness"].default_value = .68
        links.new(xyz.outputs["Object"], noise.inputs["Vector"])
        bump = nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = grain
        bump.inputs["Distance"].default_value = .003
        links.new(noise.outputs["Fac"], bump.inputs["Height"])
        links.new(bump.outputs["Normal"], surf.inputs["Normal"])
    if light:
        surf.inputs["Emission Color"].default_value = rgb(color)
        surf.inputs["Emission Strength"].default_value = light
    return material


def relief(depth):
    material = shader(f"Masks {depth}", .2, .82, .32)
    nodes, links = material.node_tree.nodes, material.node_tree.links
    surf = nodes["Principled BSDF"]
    tex = nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(str(GEOMETRY/f"surface{depth}.png"))
    tex.image.colorspace_settings.name = "Non-Color"
    tex.extension = "EXTEND"
    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = rgb(.007)
    ramp.color_ramp.elements[1].color = rgb(.54 if depth == 6 else .25)
    ramp.color_ramp.elements.new(.36).color = rgb(.043 if depth == 6 else .025)
    links.new(tex.outputs["Color"], ramp.inputs["Fac"])
    links.new(ramp.outputs["Color"], surf.inputs["Base Color"])
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Distance"].default_value = .0011
    bump.inputs["Strength"].default_value = .34
    links.new(tex.outputs["Color"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], surf.inputs["Normal"])
    return material


def mesh(name, verts, faces, mat, at=(0, 0, 0), bevel=0):
    data = bpy.data.meshes.new(name)
    data.from_pydata(verts, [], faces)
    data.update()
    data.materials.append(mat)
    obj = link(name, data, at)
    if bevel:
        mod = obj.modifiers.new("Edge radius", "BEVEL")
        mod.width = bevel
        mod.segments = 3
        mod.harden_normals = True
        mod.limit_method = "ANGLE"
        obj.modifiers.new("Face normals", "WEIGHTED_NORMAL")
    return obj


UNIT = np.asarray([(0,0,0), (1,0,0), (1,1,0), (0,1,0),
                   (0,0,1), (1,0,1), (1,1,1), (0,1,1)])
FACES = [(3,2,1,0), (4,5,6,7), (0,1,5,4), (1,2,6,5), (2,3,7,6), (3,0,4,7)]


def slab(name, p, size, mat, b=0):
    return mesh(name, ((UNIT-.5)*size).tolist(), FACES, mat, p, b)


def lathe(name, p, profile, mat, b=0, n=96, caps=True):
    verts = [(r*cos(j*2*pi/n), r*sin(j*2*pi/n), z) for r, z in profile for j in range(n)]
    faces = []
    for i in range(len(profile)-1):
        for j in range(n):
            a = n*i+j
            c = n*i+(j+1)%n
            faces.append((a, c, c+n, a+n))
    m = len(verts)
    if caps:
        faces.extend((tuple(reversed(range(n))), tuple(range(m-n, m))))
    item = mesh(name, verts, faces, mat, p, b)
    for i, (u, v) in enumerate(zip(profile, profile[1:])):
        if abs(v[1]-u[1]) > 1e-6:
            for j in range(n):
                item.data.polygons[i*n+j].use_smooth = True
    return item


def cyl(p, radius, h, mat, b=.006, n=96, name="Turned part"):
    return lathe(name, p, [(radius, -h/2), (radius, h/2)], mat, b, n)


def ring(p, radius, width, h, mat, b=.002, n=128):
    return lathe("Rim", p, [(radius, -h/2), (radius, h/2), (radius-width, h/2),
                            (radius-width, -h/2), (radius, -h/2)], mat, b, n, False)


def axial(start, end, r, s, mat, b=.002):
    delta = Vector(end) - Vector(start)
    metal = lathe("Taper", start, [(r, 0), (s, delta.length)], mat, b, 64)
    metal.rotation_euler = delta.to_track_quat("Z", "Y").to_euler()
    return metal


def lettering(s, at, size, mat, align="CENTER"):
    curve = bpy.data.curves.new(s, "FONT")
    curve.body = s
    curve.size = size
    curve.align_x, curve.align_y = align, "CENTER"
    curve.space_character = 1.16
    curve.extrude = .00035
    curve.materials.append(mat)
    return link(s, curve, at)


def bolt(p, r, steel, dark):
    x, y, z = p
    cyl((x, y, z+.17*r), r, .34*r, dark, r*.04, 48)
    ring((x, y, z+.29*r), r*.94, r*.2, r*.36, steel, r*.032, 48)
    cyl((x, y, z+.53*r), r*.69, .62*r, steel, r*.055, 48)
    cyl((x, y, z+.85*r), r*.405, r*.022, dark, 0, 6)


def die(depth, black, steel, marking):
    data = json.loads((GEOMETRY/f"routes{depth}.json").read_text(encoding="utf-8"))
    side = data["side"]*SCALE
    x, y = XY[depth]
    r = side/2
    slab("Specimen mount", (x, y, .251), (side+.20, side+.20, .042), black, .016)
    slab("Ground plane", (x, y, .278), (side+.065, side+.065, .018), steel, .003)
    slab("Silicon", (x, y, .320), (side+.009, side+.009, .069), black, .003)
    for z in [.296, .344, .349]:
        slab("Edge", (x, y, z), (side+.011, side+.011, .0016), steel)
    cap = mesh(f"Core {depth}", [(-r, -r, 0), (r, -r, 0), (r, r, 0), (-r, r, 0)],
               [(0, 1, 2, 3)], relief(depth), (x, y, SURFACE))
    uv = cap.data.uv_layers.new(name="XY")
    for j, pt in enumerate([(0,0), (1,0), (1,1), (0,1)]):
        uv.data[j].uv = pt
    for i in (-1, 1):
        for j in (-1, 1):
            px, py = x+i*(r+.136), y+j*(r+.136)
            slab("Fiducial", (px, py-j*.063, .231), (.009, .133, .001), marking)
            slab("Fiducial", (px-i*.063, py, .231), (.133, .009, .001), marking)
    lettering("0"+str(depth), (x, y-r-.34, .232), .224, marking)
    if depth == 7:
        lettering("RV32I   /   40", (x+.85, y-r-.34, .232), .105, marking)
    for i in (-1, 1):
        slab("Index", (x+i*.33, y-r-.34, .2315), (.18, .008, .001), steel)


def table(steel, black):
    # A perforated optical table behind the sample stage.
    verts, faces = [], []
    steps = 32
    for x in range(-11, 12):
        for y in range(-8, 14):
            m = len(verts)
            for j in range(steps):
                a = 2*pi*j/steps
                u, v = cos(a), sin(a)
                for radius, z in ((.95/max(abs(u), abs(v)), 0), (.167, 0), (.13, -.042), (.13, -.54)):
                    verts.append((1.9*x+u*radius, 1.9*y+v*radius, z))
            for j in range(steps):
                a, b = m+4*j, m+4*((j+1)%steps)
                for k in range(3):
                    faces.append((a+k, b+k, b+k+1, a+k+1))
    mesh("Breadboard", verts, faces, steel, (0, 0, -1.68))
    slab("Shadow", (0, 0, -2.25), (46, 54, .04), black)
    slab("Backdrop", (0, 20, 7), (46, .2, 23), black)


def turret(silver, steel, black, mark):
    x, y = -1.08, 1.44
    # A raised inspection objective, clear of both specimens.
    for z, r, h, finish in ((2.18, .51, .22, black), (2.42, .67, .26, silver),
                            (2.65, .74, .22, black), (3.23, .84, .96, black),
                            (3.96, .92, .54, steel), (4.88, 1.04, 1.33, black),
                            (6.9, 1.2, 2.8, black)):
        cyl((x, y, z), r, h, finish, .024)
    lathe("Objective", (x, y, 0), [(.51, 2.15), (.67, 2.33)], steel, .008)
    lathe("Shoulder", (x, y, 0), [(.73, 2.64), (.84, 2.9)], black, .008)
    ring((x, y, 2.08), .52, .116, .12, steel, .008)
    for i in range(8):
        ring((x, y, 3.04+i*.077), .86, .03, .035, black, .009)
    for z, r in ((2.4,.679), (2.53,.682), (2.9,.85), (3.69,.93), (4.17,.93), (4.32,1.045)):
        ring((x, y, z), r, .016, .021, silver)
    for i in range(120):
        a = i*pi/60
        index = slab("Objective scale", (x+.924*cos(a), y+.924*sin(a), 4.067),
                     (.011, .015, .18 if i%5 == 0 else .10), mark)
        index.rotation_euler.z = a
    cyl((x, 6.4, 3.1), .83, 9.4, steel, .023)
    cyl((x, 6.4, -.6), 1.23, 2.1, black, .06)
    for z in (.31, .51, 4.2, 4.5, 6.5):
        ring((x, 6.4, z), .88, .07, .072, silver, .012)
    slab("Arm", (x, 4.38, 5.2), (2.43, 5.5, 1.18), black, .23)


def manipulator(sign, steel, silver, black):
    x, y = 6.32*sign, .9
    slab("Positioner", (x, y, -1.36), (3.25, 4.12, .64), black, .11)
    for dx in (-1.3, 1.3):
        for dy in (-1.65, 1.65):
            bolt((x+dx, y+dy, -1.04), .216, steel, black)
    slab("Rail", (x, y, -.909), (2.6, 2.54, .26), steel, .05)
    slab("Slide", (x, y, -.45), (2.51, 2.42, .65), black, .064)
    slab("Head", (x, y, .36), (1.45, 1.7, 1.09), black, .069)
    cyl((x, y, 1.01), .48, .31, steel, .047)
    cyl((x, y, 1.4), .39, .57, black, .035)
    for i in range(6):
        ring((x, y, 1.23+i*.063), .41, .04, .038, steel, .006)
    for dx in (-.48, .48):
        bolt((x+dx, y-.57, .907), .125, steel, black)
    axial((x, y, -.49), (x, y-2.1, -.49), .294, .294, steel, .014)
    axial((x, y-1.72, -.49), (x, y-2.36, -.49), .39, .39, black, .038)
    for i in range(6):
        d = y-1.795-.085*i
        axial((x, d, -.49), (x, d-.036, -.49), .412, .412, steel)
    # The two tips hover outside the active areas of the demonstration cores.
    a = Vector((x, y, .48))
    b = Vector((2.22*sign, -.22 if sign == 1 else .18, .405))
    for f, g, r, s, mat in ((.11,.34,.34,.34,silver),(.25,.38,.38,.38,black),
                            (.38,.54,.26,.26,steel),(.54,.58,.27,.27,silver),
                            (.58,.72,.21,.11,black),(.72,.93,.057,.039,silver),
                            (.93,1,.039,.002,steel)):
        axial(a.lerp(b, f), a.lerp(b, g), r, s, mat)
    for i in range(7):
        t = .27+i*.014
        axial(a.lerp(b, t), a.lerp(b, t+.004), .395, .395, steel)


def area(loc, target, size, height, power, tint=1.):
    data = bpy.data.lights.new("Softbox", "AREA")
    data.shape = "RECTANGLE"
    data.size, data.size_y, data.energy = size, height, power
    data.color = rgb(tint)[:3]
    emitter = link("Softbox", data, loc)
    emitter.rotation_euler = (Vector(target)-Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    return emitter


def build_bench():
    steel = shader("Steel", .32, .86, .27, .075)
    silver = shader("Polished metal", .67, .95, .175)
    satin = shader("Satin metal", .26, .78, .315, .147)
    black = shader("Anodized black", .018, .63, .315, .11)
    ceramic = shader("Ceramic", .013, .26, .42, .18)
    mark = shader("Etch", .77, .28, .33)
    table(satin, ceramic)
    cyl((0, 0, -1.22), 4.33, .905, black, .07, 224)
    cyl((0, 0, -.666), 4.58, .23, steel, .029, 224)
    cyl((0, 0, -.367), 4.40, .39, black, .03, 224)
    for z in (-.49, -.42, -.315, -.26):
        ring((0, 0, z), 4.43, .06, .033, silver, .003, 224)
    cyl((0, 0, -.123), 4.38, .24, satin, .048, 256)
    for r, w, h, mat in ((4.31,.055,.02,silver), (4.19,.012,.006,black),
                          (3.81,.016,.006,black), (3.76,.016,.006,black),
                          (3.69,.036,.012,silver), (3.48,.04,.01,black)):
        ring((0, 0, .003), r, w, h, mat, .001, 256)
    for i in range(180):
        a = i*pi/90
        tick = slab("Vernier", (4.01*cos(a), 4.01*sin(a), .002),
                    (.249 if i%5 == 0 else .114, .016, .004), black)
        tick.rotation_euler.z = a
    for i in range(8):
        a = pi/8+i*pi/4
        bolt((3.59*cos(a), 3.59*sin(a), 0), .14, silver, black)
    slab("Base", (0, 0, .057), (5.56, 3.975, .108), black, .038)
    slab("Holder", (0, 0, .131), (5.365, 3.762, .05), steel, .017)
    slab("Carrier", (0, 0, .191), (5.275, 3.676, .078), ceramic, .024)
    for x in (-2.405, 2.405):
        for y in (-1.58, 1.58):
            bolt((x, y, .231), .12, steel, black)
    lettering("CPU117", (-1.53, 1.21, .232), .209, mark)
    for i in range(21):
        h = .086 if i%5 == 0 else .042
        slab("Reticle", (-1.975+i*.0445, .97+.5*h, .231), (.006, h, .001), mark)
    for k in (6, 7):
        die(k, black, silver, mark)
    turret(silver, steel, black, mark)
    for sign in (-1, 1):
        manipulator(sign, steel, silver, black)
    area((-4, -3, 7), (0, 0, 0), 5, 3, 540)
    area((2, 5, 8), (0, 0, 0), 6, 5, 1280)
    area((6, 3, 4), (0, 0, .6), 1.2, 7, 1060)
    area((-7, 2.7, 3.4), (0, 0, 1), .85, 4.7, 840)
    area((0, -8, 3), (0, 0, .4), 6.1, .55, 320)
    area((1, 1, 11), (0, 3, 0), 9, 1.2, 450)


def boxes(name, rows, mat, bevel):
    if len(rows) == 0:
        raise ValueError(name)
    vertices = rows[:, None, :3] + UNIT[None, :, :]*rows[:, None, 3:6]
    faces = np.asarray(FACES)[None, :, :] + 8*np.arange(len(rows))[:, None, None]
    return mesh(name, vertices.reshape(-1, 3).tolist(), faces.reshape(-1, 4).tolist(), mat,
                bevel=bevel)


def build_metal(name):
    cut = CUTS[name]
    with np.load(GEOMETRY/f"{name}.npz", allow_pickle=False) as data:
        if not np.allclose(data["center"], [cut.x, cut.y]):
            raise ValueError(cut)
        rows = data["boxes"]
    unit = 1. if cut.depth == 6 else 2.
    floor = shader("Underlayer", .042, .54, .37)
    slab("Underlayer", (0, 0, rows[:, 2].min()-.07), (150, 150, .12), floor)
    live = []
    for n in range(2*cut.metal-1):
        level = rows[rows[:, 6] == n]
        clear = level[level[:, 7] == 0]
        selected = level[level[:, 7] == 1]
        # Reveal the selected M2-to-M3 via under the address track.
        if len(clear) and not (name == "address" and n in (3, 4)):
            gray = .43 if n%2 else .19+.12*n/(2*cut.metal-2)
            finish = shader(f"Layer {n}", gray, .88, .20 if n%2 else .279)
            boxes(f"Layer {n}", clear, finish, unit*.004)
        if len(selected):
            glow = shader(f"Signal {n}", (1., .435, .095), .69, .24, light=.9)
            boxes(f"Signal {n}", selected, glow, unit*.004)
            live.append(glow.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"])
    for pos, w, h, power in (((-4,-4,8), 6, 1.2, 510), ((3,2,8), 1.6, 8, 460),
                            ((-6,2.2,4.8), 4, 1.1, 280), ((3,7,5), 7, 1.1, 390),
                            ((8,-2,4), .9, 5, 430)):
        area(tuple(a*unit for a in pos), (0, 0, 1.5*unit), w*unit, h*unit, power*unit**2)
    return live


def ease(t):
    return t*t*(3-2*t)


def camera_pose(cam, target, yaw, elevation, width, aperture, lens=62, shift=0):
    a = math.radians(yaw)
    el = math.radians(elevation)
    ray = Vector((sin(a)*cos(el), -cos(a)*cos(el), sin(el)))
    cam.data.lens = lens
    cam.data.shift_x = shift
    cam.data.dof.aperture_fstop = aperture
    dist = width*lens/cam.data.sensor_width
    cam.data.dof.focus_distance = dist
    cam.location = Vector(target)+dist*ray
    cam.rotation_euler = (-ray).to_track_quat("-Z", "Y").to_euler()


def view(cam, shot, t, live):
    u = .45*t+.55*ease(t)
    if shot == "stage":
        camera_pose(cam, (0, 0, .87-.56*u), -27+32*u, 28+17*u, 14.1-7.25*u, .35+.24*u)
    elif shot == "pair":
        camera_pose(cam, (0, 0, .31+.56*u), 5-32*u, 45-17*u, 6.85+7.25*u, .59-.24*u)
    elif shot == "transfer":
        camera_pose(cam, (-1.47+2.38*u, .12, SURFACE), -9+18*u, 49+8*u,
                    2.58+1.79*u+1.42*sin(pi*u), 1.29)
    elif shot in ("six", "seven"):
        depth = 6 if shot == "six" else 7
        side = json.loads((GEOMETRY/f"routes{depth}.json").read_text(encoding="utf-8"))["side"]*SCALE
        angle = (1 if depth == 6 else -1)*(-12+23*u)
        camera_pose(cam, (*XY[depth], SURFACE), angle, 49+9*sin(pi*u),
                    (2.165-.14*sin(pi*u))*side, 3.3, 75, -.165)
    elif shot == "fetch":
        camera_pose(cam, (-.18, .56-.51*u, 1.93-.41*u), 51+25*u, 26-11*u, 5.9-1.65*u, .54, 80)
    elif shot == "address":
        camera_pose(cam, (1.8-1.40*u, .26*u, 2.75+.19*u), 159-34*u, 49-24*u, 13.5-6.5*u, .52, 82)
    elif shot == "return":
        camera_pose(cam, (.18-.19*u, 3.64-3.69*u, 2.21-.22*u), 32+25*u, 54-22*u, 14.8-8.73*u, .52, 78)
    for i, emission in enumerate(live):
        phase = i/(len(live)-1)
        emission.default_value = .54+4.3*math.exp(-((t*1.52-.22-phase)/.22)**2)


def setup(size, samples):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "OPTIX"
    prefs.refresh_devices()
    for device in prefs.devices:
        device.use = device.type == "OPTIX"
    if not any(device.use for device in prefs.devices):
        raise RuntimeError("This render configuration requires an OptiX device")
    c = scene.cycles
    c.device = "GPU"
    c.samples, c.use_adaptive_sampling, c.adaptive_threshold = samples, True, .026
    c.use_denoising, c.denoiser, c.denoising_use_gpu = True, "OPENIMAGEDENOISE", True
    c.max_bounces, c.diffuse_bounces, c.glossy_bounces = 6, 2, 4
    c.caustics_reflective, c.caustics_refractive = False, False
    c.sample_clamp_indirect = 3.5
    scene.render.resolution_x, scene.render.resolution_y = size, size*9//16
    scene.render.resolution_percentage = 100
    scene.render.use_persistent_data = True
    scene.render.fps = FPS
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.image_settings.color_depth = "8"
    scene.render.image_settings.compression = 12
    scene.render.use_stamp = False
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    world = bpy.data.worlds.new("Lab")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = rgb(.042)
    scene.world = world
    camera = bpy.data.cameras.new("Camera")
    camera.clip_start, camera.clip_end = .005, 150
    camera.dof.use_dof, camera.dof.aperture_blades = True, 9
    scene.camera = link("Camera", camera, (0,0,0))
    return scene


def film_shot(args, shot):
    start = time.monotonic()
    scene = setup(args.size, args.samples)
    if shot in CUTS:
        live = build_metal(shot)
    else:
        live = []
        build_bench()
    out = args.out.resolve()/shot
    out.mkdir(parents=True, exist_ok=True)
    count = SHOTS[shot]*FPS
    indices = [round(t*(count-1)) for t in args.stills] if args.stills else range(args.start, count)
    for i in indices:
        if i < 0 or i >= count:
            raise ValueError(i)
        view(scene.camera, shot, i/(count-1), live)
        bpy.context.view_layer.update()
        frame = out/f"{i:04d}.png"
        if shot not in CUTS:
            corners = {}
            for d in (6, 7):
                obj = bpy.data.objects[f"Core {d}"]
                points = [world_to_camera_view(scene, scene.camera, obj.matrix_world @ vert.co)
                          for vert in obj.data.vertices]
                corners[str(d)] = [[pt.x, 1-pt.y] for pt in points]
            frame.with_suffix(".json").write_text(json.dumps(corners), encoding="utf-8")
        scene.render.filepath = str(frame)
        bpy.ops.render.render(write_still=True)
        if i%12 == 0 or i == count-1 or args.stills:
            print("RENDER", shot, i+1, count, round(time.monotonic()-start, 2), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--size", type=int, default=1920)
    parser.add_argument("--samples", type=int, default=32)
    parser.add_argument("--shots", nargs="+", choices=SHOTS, default=list(SHOTS))
    parser.add_argument("--stills", type=float, nargs="+")
    parser.add_argument("--start", type=int, default=0)
    options = parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    for segment in options.shots:
        film_shot(options, segment)
