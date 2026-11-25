"""Build an original walnut-and-brass clock and key it from the GIS events."""
import argparse
import json
import math
import sys
from pathlib import Path

import bpy

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/processed"
CAMERA_SCALE = 5.24
CAMERA_Y = -.13


def material(name, color, metallic=0, roughness=.45, texture=None):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    surface = next(node for node in nodes if node.type == "BSDF_PRINCIPLED")
    surface.inputs["Base Color"].default_value = (*color, 1)
    surface.inputs["Metallic"].default_value = metallic
    surface.inputs["Roughness"].default_value = roughness
    if texture:
        low, high, scale, stretch, strength = texture
        coords = nodes.new("ShaderNodeTexCoord")
        multiply = nodes.new("ShaderNodeVectorMath")
        multiply.operation = "MULTIPLY"
        multiply.inputs[1].default_value = stretch
        noise = nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = scale
        noise.inputs["Roughness"].default_value = .61
        ramp = nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].position = .21
        ramp.color_ramp.elements[0].color = (*low, 1)
        ramp.color_ramp.elements[1].position = .78
        ramp.color_ramp.elements[1].color = (*high, 1)
        bump = nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = strength
        bump.inputs["Distance"].default_value = .025
        links.new(coords.outputs["Object"], multiply.inputs[0])
        links.new(multiply.outputs[0], noise.inputs["Vector"])
        links.new(noise.outputs["Fac"], ramp.inputs[0])
        links.new(noise.outputs["Fac"], bump.inputs["Height"])
        links.new(ramp.outputs[0], surface.inputs["Base Color"])
        links.new(bump.outputs[0], surface.inputs["Normal"])
    return mat


def finish(obj, name, mat, bevel=0):
    obj.name = name
    obj.data.materials.append(mat)
    if bevel:
        modifier = obj.modifiers.new("Soft machined edge", "BEVEL")
        modifier.width, modifier.segments = bevel, 4
        obj.modifiers.new("Face normals", "WEIGHTED_NORMAL")
    return obj


def disc(name, radius, depth, xyz, mat, bevel=.02):
    bpy.ops.mesh.primitive_cylinder_add(vertices=96, radius=radius, depth=depth, location=xyz)
    return finish(bpy.context.object, name, mat, bevel)


def block(name, xyz, dims, mat, bevel=.04):
    bpy.ops.mesh.primitive_cube_add(size=1, location=xyz)
    obj = bpy.context.object
    obj.dimensions = dims
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return finish(obj, name, mat, bevel)


def trim(name, radius, thickness, z, mat, xy=(0, 0)):
    bpy.ops.mesh.primitive_torus_add(major_segments=128, minor_segments=12,
                                    major_radius=radius, minor_radius=thickness,
                                    location=(*xy, z))
    obj = finish(bpy.context.object, name, mat)
    for face in obj.data.polygons:
        face.use_smooth = True
    return obj


def engraving(name, word, xyz, size, mat, font):
    curve = bpy.data.curves.new(name, "FONT")
    curve.body, curve.size, curve.font = word, size, font
    curve.align_x, curve.align_y = "CENTER", "CENTER"
    obj = bpy.data.objects.new(name, curve)
    bpy.context.collection.objects.link(obj)
    obj.location = xyz
    return finish(obj, name, mat)


def marks(name, segments, mat, width=.004):
    curve = bpy.data.curves.new(name, "CURVE")
    curve.dimensions, curve.bevel_depth, curve.bevel_resolution = "3D", width, 2
    for values in segments:
        points = curve.splines.new("POLY")
        points.points.add(len(values)-1)
        for point, (x, y, z) in zip(points.points, values):
            point.co = (x, y, z, 1)
    obj = bpy.data.objects.new(name, curve)
    bpy.context.collection.objects.link(obj)
    return finish(obj, name, mat)


def at(radius, angle, z):
    return radius*math.sin(angle), radius*math.cos(angle), z


def illuminate(name, xyz, energy, color, size):
    source = bpy.data.lights.new(name, "AREA")
    source.energy, source.color, source.shape, source.size = energy, color, "DISK", size
    source_obj = bpy.data.objects.new(name, source)
    bpy.context.collection.objects.link(source_obj)
    source_obj.location = xyz
    source_obj.rotation_euler = (-source_obj.location).to_track_quat("-Z", "Y").to_euler()


def screen_seconds(minute, knots):
    for (a, ma), (b, mb) in zip(knots, knots[1:]):
        if mb > minute:
            return a + (b-a)*(minute-ma)/(mb-ma)
    return knots[-2][0]


def cameo(name, index, radius, z, image):
    mat = bpy.data.materials.new("Etched cameo " + name)
    mat.use_nodes = True
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    ink = nodes.new("ShaderNodeTexImage")
    ink.image = image
    ink.extension = "EXTEND"
    surface = next(node for node in nodes if node.type == "BSDF_PRINCIPLED")
    surface.inputs["Roughness"].default_value = .54
    links.new(ink.outputs["Color"], surface.inputs["Base Color"])
    theta = [math.tau*i/64 for i in range(64)]
    verts = [(0,0,0)] + [(.102*math.cos(a),.116*math.sin(a),0) for a in theta]
    faces = [(0,i+1,(i+1)%64+1) for i in range(64)]
    mesh = bpy.data.meshes.new("Oval portrait engraving")
    mesh.from_pydata(verts, [], faces)
    uv = mesh.uv_layers.new()
    column, row = index % 3, 2 - index // 3
    for loop in mesh.loops:
        x, y, _ = verts[loop.vertex_index]
        uv.data[loop.index].uv = ((column+.5+x/.204)/3, (row+.5+y/.232)/3)
    mesh.materials.append(mat)
    obj = bpy.data.objects.new("Portrait " + name,mesh)
    bpy.context.collection.objects.link(obj)
    obj.location = (0,radius,z)
    return obj


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--resolution", type=int, default=1500)
    parser.add_argument("--samples", type=int, default=20)
    parser.add_argument("--proof-only", action="store_true")
    parser.add_argument("--body-only", action="store_true")
    parser.add_argument("--model-only", action="store_true")
    args = parser.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    bpy.ops.wm.read_factory_settings(use_empty=True)
    meta = json.loads((DATA / "simulation_metadata.json").read_text())
    events = json.loads((DATA / "clock_events.json").read_text())
    portrait_image = bpy.data.images.load(str(ROOT / "assets/textures/weasley-cameos.png"))
    fonts = ROOT / "assets/fonts"
    sans = bpy.data.fonts.load(str(fonts / "noto.ttf"))
    serif = bpy.data.fonts.load(str(fonts / "clock-serif.ttf"))
    walnut = material("Satin walnut", (.15,.055,.021), 0,.39,
                      ((.045,.014,.006),(.26,.106,.04),5.5,(1.8,.45,18),.22))
    endgrain = material("Waxed endgrain", (.15,.055,.021), 0,.35,
                        ((.027,.010,.004),(.16,.059,.022),3.5,(5,.76,12),.24))
    brass = material("Aged gilt brass", (.62,.39,.125), .78,.28,
                     ((.23,.12,.029),(.72,.48,.17),18,(1,1,1),.085))
    bright = material("Burnished edge", (.82,.57,.25), .86,.23)
    dark = material("Engraved umber", (.013,.006,.003), 0,.58)
    pale_metal = material("Warm nickel spoon bowls", (.64,.58,.45), .79,.25)
    plate_brass = material("Engraved dark nameplate", (.098,.043,.017), .22,.46)
    plate_ink = material("Ivory lettering inlay", (.89,.70,.39), .04,.51)
    patina = material("Bezel patina", (.19,.105,.044), .62,.41)
    enamel = material("Warm enamel", (.72,.59,.38), .04,.39,
                      ((.72,.56,.34),(.91,.79,.56),24,(1,1,1),.09))
    crimson = material("Iron-oxide engraving", (.17,.024,.018), .06,.45)
    gilt_line = material("Inlaid brass filigree", (.45,.27,.095), .68,.38)
    disc("Rounded walnut case", 2.135, .54, (0,0,0), walnut, .13)
    disc("Turned walnut rim", 2.075, .18, (0,0,.27), endgrain, .07)
    trim("Walnut bead", 2.062, .034, .35, walnut)
    trim("Waxed edge line", 2.04, .013, .365, endgrain)
    block("Plinth underbody", (0,-1.97,-.03), (3.42,.61,.52), walnut, .14)
    block("Stepped walnut plinth", (0,-2.20,.05), (3.78,.23,.60), endgrain, .065)
    block("Plinth fillet", (0,-2.30,.09), (3.9,.10,.64), walnut)
    block("Embedded brass maker’s cartouche", (0,-2.229,.445), (1.29,.186,.044), brass)
    engraving("Maker’s mark", "THE BURROW", (0,-2.229,.471), .094, dark, serif)
    for sign in [-1, 1]:
        disc("Walnut carved rosette", .205, .08, (sign*1.25,-1.92,.255), walnut, .028)
        trim("Rosette inlay", .145, .008, .296, brass, (sign*1.25,-1.92))
        for blade in range(8):
            angle = blade * math.tau / 8
            x, y, z = at(.09, angle, .299)
            disc("Brass petal inlay", .023, .012, (sign*1.25+x, -1.92+y, z), brass, .004)

    disc("Gilt brass bezel", 1.989, .132, (0,0,.35), brass, .049)
    disc("Dark inset bezel seat", 1.925, .075, (0,0,.396), patina, .021)
    disc("Enamel dial", 1.885, .066, (0,0,.404), enamel, .028)
    for r, thick, z, mat in [(1.996,.015,.365,bright),(1.965,.022,.407,bright),
                             (1.915,.012,.438,bright),(1.885,.010,.439,gilt_line),
                             (1.834,.005,.439,dark),(1.500,.004,.439,gilt_line),
                             (1.476,.002,.439,patina),(.296,.003,.439,gilt_line)]:
        trim("Turned concentric molding", r, thick, z, mat)
    fine, divisions, angled = [], [], []
    for i in range(120):
        angle = math.tau*i/120
        inner = 1.794 if i%5==0 else 1.805
        fine.append([at(inner,angle,.440), at(1.822,angle,.440)])
        angled.append([at(1.939,angle,.432), at(1.952,angle+.006,.432)])
    for i, category in enumerate(meta["dial"]):
        angle = math.tau*i/len(meta["dial"])
        gap = angle + math.pi/8
        divisions.append([at(1.50,gap,.440), at(1.792,gap,.440)])
        label = category if category != "Mortal Peril" else "MORTAL PERIL"
        position = (-1.685,.158,.443) if i == 6 else at(
            1.686 if i == 2 else (1.681 if i%2==0 else 1.610),angle,.443)
        size = .146 if i in [2,6] else (.158 if i in [0,1,5] else .177)
        engraving(category, label, position, size, crimson if i==0 else dark, serif)
    marks("Radial engraved divisions", divisions, gilt_line, .0032)
    marks("Engraved dial ticks", fine, dark, .003)
    marks("Guilloché bezel edge", angled, dark, .003)
    for i in range(40):
        angle = math.tau*i/40
        path = [at(.310 + .072*j/10, angle + .083*math.sin(j/10*math.pi), .441) for j in range(11)]
        marks("Fine central rosette", [path], gilt_line, .0017)
    for i in [1,3,5,7]:
        x,y,z = at(1.96, i*math.pi/4,.433)
        disc("Slotted bezel screw", .024,.014,(x,y,z),bright,.004)
        marks("Screw slot",[[(x-.015,y,.442),(x+.015,y,.442)]],dark,.0025)
    disc("Spindle shadow collar", .15,.07,(0,0,.51),patina)
    disc("Machined brass spindle", .102,.11,(0,0,.57),bright)
    disc("Domed spindle cap", .071,.07,(0,0,.64),brass,.026)
    trim("Spindle highlight", .055,.007,.666,bright)

    pivots, hand_objects = {}, []
    for i, name in enumerate(meta["people"]):
        z = .474 + .0018*i
        radius = meta["hand_lengths"][name]
        pivot = bpy.data.objects.new("Hand_" + name, None)
        bpy.context.collection.objects.link(pivot)
        pivots[name] = pivot
        shaft = block("Brass hand " + name, (0,(radius+.10)/2,z), (.032,radius+.12,.018), brass, .012)
        spoon = disc("Spoon bowl " + name, .129, .042, (0,radius,z+.012), pale_metal, .013)
        spoon.scale.x, spoon.scale.y = .83, .93
        portrait = cameo(name, i, radius, z+.038, portrait_image)
        portrait.scale.x, portrait.scale.y = .88, .86
        label = block("Engraving plate " + name, (0,radius,z+.045),
                      (.295 if len(name)>5 else .24,.115,.025), plate_brass,.016)
        text = engraving("Engraved " + name, name.upper(), (0,radius,z+.060), .075, plate_ink, sans)
        ornaments = [spoon, portrait, label, text]
        # A counter-rotated empty holds each spoon bowl, portrait and name flat.
        face = bpy.data.objects.new("Upright cameo " + name,None)
        bpy.context.collection.objects.link(face)
        face.parent = pivot
        face.location.y = radius
        for obj in ornaments:
            obj.parent = face
            obj.location.y -= radius
        shaft.parent = pivot
        hand_objects.extend([shaft, *ornaments])
        prior = None
        for event in (event for event in events if event["person"] == name):
            angle = -meta["hand_angles"][name][event["category"]]
            if prior is not None:
                angle = prior + (angle-prior+math.pi)%math.tau - math.pi
            frame = 1 + round(screen_seconds(event["minute"], meta["timeline"]) * 30)
            if prior is not None:
                pivot.rotation_euler.z = prior
                pivot.keyframe_insert(data_path="rotation_euler", frame=frame)
                for obj in (label, text):
                    obj.keyframe_insert(data_path="location", frame=frame)
            done = frame+11 if prior is not None else 1
            pivot.rotation_euler.z = angle
            pivot.keyframe_insert(data_path="rotation_euler", frame=done)
            cardinal = math.tau * meta["dial"].index(event["category"]) / len(meta["dial"])
            for obj in (label, text):
                obj.location.x = -.3065 * math.sin(cardinal)
                obj.location.y = -.173 * math.cos(cardinal)
                obj.keyframe_insert(data_path="location", frame=done)
            prior = angle
        # Keep a nameplate face readable during rotation.
        driver = face.driver_add("rotation_euler", 2).driver
        var = driver.variables.new()
        var.name, var.type = "turn", "SINGLE_PROP"
        var.targets[0].id, var.targets[0].data_path = pivot, "rotation_euler[2]"
        driver.expression = "-turn"


    scene = bpy.context.scene
    camera_data = bpy.data.cameras.new("Orthographic lens")
    camera_data.type, camera_data.ortho_scale = "ORTHO", CAMERA_SCALE
    camera = bpy.data.objects.new("Straight-on camera", camera_data)
    bpy.context.collection.objects.link(camera)
    camera.location = (0,CAMERA_Y,11)
    scene.camera = camera
    illuminate("Soft window key",(-3,4,6),380,(1,.79,.57),5)
    illuminate("Ivory fill",(3,1.5,5),245,(.88,.94,1),4)
    illuminate("Warm rim",(1,-3,3.5),165,(1,.70,.38),3)
    scene.world = bpy.data.worlds.new("Quiet room")
    scene.world.use_nodes = True
    scene.world.node_tree.nodes["Background"].inputs[0].default_value = (.24,.23,.19,1)
    scene.world.node_tree.nodes["Background"].inputs[1].default_value = .28
    scene.render.engine = "CYCLES"
    scene.cycles.samples, scene.cycles.use_denoising = args.samples, True
    scene.render.film_transparent = True
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.resolution_x = scene.render.resolution_y = args.resolution
    scene.render.resolution_percentage = 100
    scene.render.fps, scene.frame_end = 30, round(meta["duration_seconds"] * 30)
    scene.frame_set(1 + round(screen_seconds(meta["poster_minute"],meta["timeline"])*30))
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=str(ROOT / "assets/models/weasley-clock.blend"))
    if args.model_only:
        return
    if not args.body_only:
        scene.render.filepath = str(ROOT / "assets/textures/clock-proof.png")
        scene.render.resolution_percentage = 100
        bpy.ops.render.render(write_still=True)
    if args.proof_only:
        return
    for obj in hand_objects:
        obj.hide_render = True
    scene.render.resolution_percentage = 100
    scene.render.filepath = str(ROOT / "assets/textures/clock-body.png")
    bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    main()
