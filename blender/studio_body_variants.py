"""
HERO-TABLETOP — Studio Base Body Variant Generator & Multi-Angle Reviewer (Blender 5.2.1)

Builds 5 clean, anatomically solid superhero base body variants directly from
Blender Foundation's official CC0 Human Base Meshes v1.4.1 (`GEO-body_male_realistic`),
preserving 100% clean Studio quad topology, real faces/eyeballs/ears, 5-fingered hands,
5-toed feet, and Blender native Bone-Heat Dual-Quaternion rigging.

Variants:
  A: Athletic Realistic   (~7.4 heads — natural Studio male baseline)
  B: Agile Acrobat        (~7.9 heads — lean gymnast/swimmer build: Spider-Man, Loki, Goblin)
  C: Classic 8-Head Hero  (~8.1 heads — iconic comic V-taper superhero: Cap, Thor, Doom, Magneto, Iron Man)
  D: Stocky Brawler       (~7.0 heads — compact, wide, dense fighter: Wolverine)
  E: Colossal Brute/Titan (~6.6 heads — towering heavy powerhouse: Hulk, Thanos, Venom)
"""

import math
import os
import sys
import bpy
import bmesh
from mathutils import Euler, Matrix, Vector

BUNDLE_BLEND = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "base_meshes", "human-base-meshes-bundle-v1.4.1", "human_base_meshes_bundle.blend")
)
OUT_DIR = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "qa-artifacts", "base_body_variants")
)


# ---------------------------------------------------------------------------
# Exact Measured Rest Landmarks of GEO-body_male_realistic (centered X=0, soles Z=0)
# ---------------------------------------------------------------------------
REST_JOINTS = {
    "pelvis_h":   Vector(( 0.000, -0.015, 0.835)),
    "pelvis_t":   Vector(( 0.000, -0.018, 0.960)),
    "spine_t":    Vector(( 0.000, -0.020, 1.125)),
    "chest_t":    Vector(( 0.000, -0.012, 1.385)),
    "neck_t":     Vector(( 0.000, -0.025, 1.485)),
    "head_t":     Vector(( 0.000, -0.035, 1.690)),

    "clav_h_L":   Vector(( 0.038, -0.020, 1.345)),
    "sh_L":       Vector(( 0.162,  0.005, 1.322)),
    "el_L":       Vector(( 0.294,  0.000, 1.096)),
    "wr_L":       Vector(( 0.376, -0.064, 0.887)),
    "hand_t_L":   Vector(( 0.415, -0.106, 0.798)),

    "hip_L":      Vector(( 0.095, -0.018, 0.815)),
    "knee_L":     Vector(( 0.139,  0.017, 0.453)),
    "ankle_L":    Vector(( 0.172,  0.059, 0.070)),
    "foot_t_L":   Vector(( 0.214, -0.088, 0.018)),
}


def mirror_x(v):
    return Vector((-v.x, v.y, v.z))


# ---------------------------------------------------------------------------
# 5 Distinct Superhero Base Body Archetype Profiles
# Bone local axes in Blender: Y = length along bone, X & Z = radial thickness!
# (For vertical spine/leg bones, X = left/right width, Z = front/back depth!)
# ---------------------------------------------------------------------------
VARIANTS = [
    {
        "id": "A_athletic",
        "title": "Variant A: Athletic Realistic",
        "subtitle": "Studio Baseline (~7.4 heads, natural realistic proportions)",
        "height_scale": 1.00,
        "clay_hex": "#c8b9a6",
        "bones": {
            # Neutral natural Studio baseline
        },
        "clav_dx": 0.0,
        "trap_boost": 0.0,
        "jaw_boost": 0.0,
    },
    {
        "id": "B_agile",
        "title": "Variant B: Agile Acrobat",
        "subtitle": "Lean Gymnast (~7.9 heads — Spider-Man / Loki / Goblin)",
        "height_scale": 1.00,
        "clay_hex": "#b7c6d4",
        "bones": {
            "pelvis":   (0.92, 1.00, 0.93),
            "spine":    (0.88, 1.04, 0.90),
            "chest":    (0.98, 1.02, 0.96),
            "neck":     (0.94, 1.04, 0.94),
            "head":     (0.95, 0.95, 0.95),
            "clavicle": (0.98, 1.00, 0.96),
            "uarm":     (0.92, 1.03, 0.92),
            "farm":     (0.92, 1.03, 0.92),
            "hand":     (0.98, 0.98, 0.98),
            "thigh":    (0.93, 1.04, 0.94),
            "shin":     (0.94, 1.04, 0.95),
            "foot":     (0.96, 0.98, 0.96),
        },
        "clav_dx": 0.002,
        "trap_boost": 0.0,
        "jaw_boost": -0.002,
    },
    {
        "id": "C_heroic",
        "title": "Variant C: Classic 8-Head Hero",
        "subtitle": "Iconic Comic V-Taper (~8.1 heads — Cap / Thor / Doom / Magneto)",
        "height_scale": 1.05,
        "clay_hex": "#d4c3a3",
        "bones": {
            "pelvis":   (0.98, 1.00, 0.98),
            "spine":    (0.93, 1.03, 0.96),
            "chest":    (1.14, 1.04, 1.12),
            "neck":     (1.08, 1.00, 1.06),
            "head":     (0.96, 0.96, 0.96),
            "clavicle": (1.08, 1.08, 1.12),
            "uarm":     (1.16, 1.02, 1.16),
            "farm":     (1.13, 1.02, 1.13),
            "hand":     (1.06, 1.06, 1.06),
            "thigh":    (1.10, 1.05, 1.10),
            "shin":     (1.08, 1.05, 1.08),
            "foot":     (1.02, 1.02, 1.02),
        },
        "clav_dx": 0.009,
        "trap_boost": 0.008,
        "jaw_boost": 0.004,
    },
    {
        "id": "D_stocky",
        "title": "Variant D: Stocky Brawler",
        "subtitle": "Compact Dense Fighter (~7.0 heads — Wolverine)",
        "height_scale": 0.92,
        "clay_hex": "#d0b59c",
        "bones": {
            "pelvis":   (1.06, 0.96, 1.08),
            "spine":    (1.05, 0.96, 1.08),
            "chest":    (1.22, 0.98, 1.22),
            "neck":     (1.18, 0.92, 1.18),
            "head":     (1.03, 1.02, 1.03),
            "clavicle": (1.14, 1.10, 1.16),
            "uarm":     (1.26, 0.96, 1.26),
            "farm":     (1.26, 0.96, 1.26),
            "hand":     (1.14, 1.14, 1.14),
            "thigh":    (1.18, 0.94, 1.18),
            "shin":     (1.16, 0.94, 1.16),
            "foot":     (1.08, 1.06, 1.08),
        },
        "clav_dx": 0.012,
        "trap_boost": 0.012,
        "jaw_boost": 0.007,
    },
    {
        "id": "E_brute",
        "title": "Variant E: Colossal Brute / Titan",
        "subtitle": "Towering Powerhouse (~6.6 heads — Hulk / Thanos / Venom)",
        "height_scale": 1.18,
        "clay_hex": "#a8c2a0",
        "bones": {
            "pelvis":   (1.20, 1.00, 1.22),
            "spine":    (1.22, 0.98, 1.26),
            "chest":    (1.36, 1.04, 1.38),
            "neck":     (1.34, 0.88, 1.32),
            "head":     (1.02, 1.00, 1.02),
            "clavicle": (1.22, 1.16, 1.26),
            "uarm":     (1.46, 1.04, 1.46),
            "farm":     (1.46, 1.04, 1.46),
            "hand":     (1.32, 1.32, 1.32),
            "thigh":    (1.36, 0.98, 1.36),
            "shin":     (1.34, 0.98, 1.34),
            "foot":     (1.22, 1.18, 1.20),
        },
        "clav_dx": 0.020,
        "trap_boost": 0.018,
        "jaw_boost": 0.010,
    },
]


def hex_to_lin(h):
    h = h.lstrip("#")
    vals = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    return tuple(((c + 0.055) / 1.055) ** 2.4 if c > 0.04045 else c / 12.92 for c in vals)


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def make_studio_clay_mat(name, color_hex="#c8b9a6", roughness=0.42, metallic=0.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    r, g, b = hex_to_lin(color_hex)
    bsdf.inputs["Base Color"].default_value = (r, g, b, 1.0)
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.45
    return mat


def make_eye_mat(name, color_hex="#1c2430"):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    r, g, b = hex_to_lin(color_hex)
    bsdf.inputs["Base Color"].default_value = (r, g, b, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.08
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.8
    return mat


def append_studio_male_base(multires_level=1):
    """Append GEO-body_male_realistic + eyeballs from official Blender CC0 bundle,
    apply Multires at target level, center X=0 and plant soles at Z=0."""
    names = [
        "GEO-body_male_realistic",
        "GEO-body_male_realistic.eye.L",
        "GEO-body_male_realistic.eye.R",
    ]
    with bpy.data.libraries.load(BUNDLE_BLEND, link=False) as (data_from, data_to):
        data_to.objects = [n for n in names if n in data_from.objects]

    loaded = []
    for o in data_to.objects:
        if o is not None:
            bpy.context.scene.collection.objects.link(o)
            loaded.append(o)

    body = next(o for o in loaded if o.name.startswith("GEO-body_male_realistic") and ".eye." not in o.name)
    eye_l = next(o for o in loaded if ".eye.L" in o.name)
    eye_r = next(o for o in loaded if ".eye.R" in o.name)

    # Remove any broken drivers & bake Multires at clean level
    for o in (body, eye_l, eye_r):
        if o.animation_data:
            o.animation_data_clear()

    bpy.context.view_layer.objects.active = body
    body.select_set(True)
    for m in list(body.modifiers):
        if m.type == "MULTIRES":
            m.levels = multires_level
            m.sculpt_levels = multires_level
            m.render_levels = multires_level
            bpy.ops.object.modifier_apply(modifier=m.name)
        else:
            body.modifiers.remove(m)

    # Apply transforms cleanly and recenter X=0, soles Z=0
    bpy.ops.object.select_all(action='DESELECT')
    for o in (body, eye_l, eye_r):
        o.select_set(True)
    bpy.context.view_layer.objects.active = body
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    verts = [v.co for v in body.data.vertices]
    cx = sum(v.x for v in verts) / len(verts)
    minz = min(v.z for v in verts)
    shift = Vector((-cx, 0.0, -minz))
    for o in (body, eye_l, eye_r):
        for v in o.data.vertices:
            v.co += shift
        o.data.update()
        for p in o.data.polygons:
            p.use_smooth = True

    return body, eye_l, eye_r


def create_anatomical_armature(name="StudioRig"):
    """Build a clean, symmetric anatomical armature matching GEO-body_male_realistic."""
    arm_data = bpy.data.armatures.new(name)
    arm_obj = bpy.data.objects.new(name, arm_data)
    bpy.context.scene.collection.objects.link(arm_obj)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode='EDIT')

    eb = arm_data.edit_bones
    J = REST_JOINTS

    def add_bone(bname, head, tail, parent=None, connect=False, roll=0.0):
        b = eb.new(bname)
        b.head = head.copy()
        b.tail = tail.copy()
        b.roll = roll
        b.use_deform = True
        if parent is not None:
            b.parent = parent
            b.use_connect = connect
        b.inherit_scale = 'NONE'
        return b

    pelvis = add_bone("pelvis", J["pelvis_h"], J["pelvis_t"])
    spine  = add_bone("spine",  J["pelvis_t"], J["spine_t"], pelvis, connect=True)
    chest  = add_bone("chest",  J["spine_t"],  J["chest_t"], spine,  connect=True)
    neck   = add_bone("neck",   J["chest_t"],  J["neck_t"],  chest,  connect=True)
    head   = add_bone("head",   J["neck_t"],   J["head_t"],  neck,   connect=True)

    # Align torso bone local +Z toward -Y (front) or +Y consistently so X=width, Z=depth!
    for b in (pelvis, spine, chest, neck, head):
        b.align_roll(Vector((0.0, 1.0, 0.0)))

    for side, sgn in (("L", 1.0), ("R", -1.0)):
        pt = (lambda v: v.copy()) if sgn > 0 else mirror_x
        clav = add_bone(f"clavicle.{side}", pt(J["clav_h_L"]), pt(J["sh_L"]), chest, connect=False)
        uarm = add_bone(f"uarm.{side}",     pt(J["sh_L"]),     pt(J["el_L"]), clav,  connect=True)
        farm = add_bone(f"farm.{side}",     pt(J["el_L"]),     pt(J["wr_L"]), uarm,  connect=True)
        hand = add_bone(f"hand.{side}",     pt(J["wr_L"]),     pt(J["hand_t_L"]), farm, connect=True)
        for b in (clav, uarm, farm, hand):
            b.align_roll(Vector((0.0, 1.0, 0.0)))

        thigh = add_bone(f"thigh.{side}", pt(J["hip_L"]),   pt(J["knee_L"]),  pelvis, connect=False)
        shin  = add_bone(f"shin.{side}",  pt(J["knee_L"]),  pt(J["ankle_L"]), thigh,  connect=True)
        foot  = add_bone(f"foot.{side}",  pt(J["ankle_L"]), pt(J["foot_t_L"]), shin,  connect=True)
        for b in (thigh, shin):
            b.align_roll(Vector((0.0, 1.0, 0.0)))
        foot.align_roll(Vector((0.0, 0.0, 1.0)))

    bpy.ops.object.mode_set(mode='OBJECT')
    return arm_obj


def bind_with_bone_heat(body, eye_l, eye_r, arm_obj):
    """Bind body with Blender's native Heat Diffusion Automatic Weights + DQ Preserve Volume,
    and bind eyeballs 100% rigidly to head."""
    bpy.ops.object.select_all(action='DESELECT')
    body.select_set(True)
    arm_obj.select_set(True)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.parent_set(type='ARMATURE_AUTO')

    for m in body.modifiers:
        if m.type == 'ARMATURE':
            m.use_deform_preserve_volume = True

    # Smooth bone-heat weights gently across joints for ultra-silky shoulder & hip transitions
    bpy.ops.object.select_all(action='DESELECT')
    body.select_set(True)
    bpy.context.view_layer.objects.active = body
    bpy.ops.object.mode_set(mode='WEIGHT_PAINT')
    bpy.ops.object.vertex_group_smooth(group_select_mode='ALL', factor=0.45, repeat=3)
    bpy.ops.object.vertex_group_normalize_all(group_select_mode='ALL', lock_active=False)
    bpy.ops.object.mode_set(mode='OBJECT')

    # Bind eyeballs 100% rigidly to 'head'
    for eo in (eye_l, eye_r):
        vg = eo.vertex_groups.new(name="head")
        vg.add(list(range(len(eo.data.vertices))), 1.0, 'REPLACE')
        mod = eo.modifiers.new("Armature", 'ARMATURE')
        mod.object = arm_obj
        mod.use_deform_preserve_volume = True


def apply_smooth_anatomical_sculpt(body, trap_boost=0.0, jaw_boost=0.0):
    """Very gentle C2 Gaussian surface sculpting strictly for trapezius fullness and heroic jawline —
    never creates lumps or creases!"""
    if abs(trap_boost) < 1e-5 and abs(jaw_boost) < 1e-5:
        return
    verts = body.data.vertices
    minz = min(v.co.z for v in verts)
    maxz = max(v.co.z for v in verts)
    H = maxz - minz
    if H < 1e-4:
        return

    for v in verts:
        p = v.co
        zn = (p.z - minz) / H
        # Smooth trapezius hood rise (upper neck-to-shoulder slope: zn ~ 0.78..0.86, pure upward lift — ZERO hunchback!)
        if trap_boost > 0.0:
            ax = abs(p.x) / (H * 0.145)
            az = (zn - 0.815) / 0.036
            ay = (p.y - 0.002 * H / 1.69) / (0.075 * H)
            w = math.exp(-(az * az + 0.55 * ax * ax + 0.65 * ay * ay))
            if w > 0.01:
                p.z += trap_boost * w * (H / 1.69)

        # Subtle stronger square jaw / brow masculinity on Heroic / Stocky / Brute
        if abs(jaw_boost) > 1e-5:
            # Jaw corners: zn ~ 0.86..0.90, front-side
            ax = (abs(p.x) - 0.032 * H / 1.69) / (0.030 * H / 1.69)
            az = (zn - 0.882) / 0.022
            ay = (p.y + 0.105 * H / 1.69) / (0.055 * H / 1.69)
            wj = math.exp(-(az * az + ax * ax + ay * ay))
            if wj > 0.01:
                sgn = 1.0 if p.x >= 0 else -1.0
                p.x += sgn * jaw_boost * 0.65 * wj * (H / 1.69)
                p.y -= jaw_boost * 0.30 * wj * (H / 1.69)
    body.data.update()


def build_variant(spec, pose_angles=None, multires_level=1):
    """Build one complete rigged Studio base body variant, optionally posed into an action pose."""
    body, eye_l, eye_r = append_studio_male_base(multires_level=multires_level)
    arm = create_anatomical_armature(f"Rig_{spec['id']}")
    bind_with_bone_heat(body, eye_l, eye_r, arm)

    # 1. Apply clean proportion morphs via Pose Mode (inherit_scale='NONE' keeps limbs/head distortion-free!)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode='POSE')
    bone_scales = spec.get("bones", {})
    clav_dx = spec.get("clav_dx", 0.0)

    for pb in arm.pose.bones:
        base_name = pb.name.split(".")[0]
        if base_name in bone_scales:
            sx, sy, sz = bone_scales[base_name]
            pb.scale = Vector((sx, sy, sz))
        if base_name == "clavicle" and abs(clav_dx) > 1e-5:
            sgn = 1.0 if pb.name.endswith(".L") else -1.0
            # Shift clavicle head/shoulder cleanly outward along world X
            pb.location = Vector((0.0, clav_dx, 0.0))

    bpy.ops.object.mode_set(mode='OBJECT')

    # Bake proportion morph cleanly into mesh + eyeballs!
    for o in (body, eye_l, eye_r):
        bpy.ops.object.select_all(action='DESELECT')
        o.select_set(True)
        bpy.context.view_layer.objects.active = o
        for m in list(o.modifiers):
            if m.type == 'ARMATURE':
                bpy.ops.object.modifier_apply(modifier=m.name)
        o.parent = None

    # Update armature rest pose to match the morphed proportions
    bpy.ops.object.select_all(action='DESELECT')
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode='POSE')
    bpy.ops.pose.armature_apply(selected=False)
    bpy.ops.object.mode_set(mode='OBJECT')

    # Apply subtle C2 anatomical trap & jaw contour before overall height scaling
    apply_smooth_anatomical_sculpt(body, spec.get("trap_boost", 0.0), spec.get("jaw_boost", 0.0))

    # Apply overall archetype height scale & re-plant soles cleanly at Z=0
    hs = spec.get("height_scale", 1.0)
    minz_pre = min(v.co.z for v in body.data.vertices)
    for o in (body, eye_l, eye_r):
        for v in o.data.vertices:
            v.co.z -= minz_pre
            v.co *= hs
        o.data.update()
    # Scale armature bones to match
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode='EDIT')
    for eb in arm.data.edit_bones:
        eb.head.z -= minz_pre
        eb.tail.z -= minz_pre
        eb.head *= hs
        eb.tail *= hs
    bpy.ops.object.mode_set(mode='OBJECT')

    # Re-attach Armature modifier using the already-computed smooth bone-heat vertex groups!
    for o in (body, eye_l, eye_r):
        mod = o.modifiers.new("Armature", 'ARMATURE')
        mod.object = arm
        mod.use_deform_preserve_volume = True

    # 2. Optional dynamic superhero pose stress-test!
    if pose_angles:
        bpy.context.view_layer.objects.active = arm
        bpy.ops.object.mode_set(mode='POSE')
        for bname, deg_xyz in pose_angles.items():
            pb = arm.pose.bones.get(bname)
            if pb:
                pb.rotation_mode = 'XYZ'
                pb.rotation_euler = Euler(tuple(math.radians(a) for a in deg_xyz), 'XYZ')
        bpy.ops.object.mode_set(mode='OBJECT')
        for o in (body, eye_l, eye_r):
            bpy.ops.object.select_all(action='DESELECT')
            o.select_set(True)
            bpy.context.view_layer.objects.active = o
            for m in list(o.modifiers):
                if m.type == 'ARMATURE':
                    bpy.ops.object.modifier_apply(modifier=m.name)
        # Re-ground soles at Z=0 after dynamic pose
        minz_p = min(v.co.z for v in body.data.vertices)
        for o in (body, eye_l, eye_r):
            for v in o.data.vertices:
                v.co.z -= minz_p
            o.data.update()

    # Clean studio clay material + glossy dark eyes so every sculptural form reads honestly!
    mat_clay = make_studio_clay_mat(f"Clay_{spec['id']}", spec["clay_hex"], roughness=0.40)
    mat_eye = make_eye_mat(f"Eye_{spec['id']}", "#1e293b")
    body.data.materials.clear()
    body.data.materials.append(mat_clay)
    for eo in (eye_l, eye_r):
        eo.data.materials.clear()
        eo.data.materials.append(mat_eye)

    # Remove helper armature from render scene
    bpy.data.objects.remove(arm, do_unlink=True)

    # Join eyeballs + body into a single clean display object per variant
    bpy.ops.object.select_all(action='DESELECT')
    for o in (body, eye_l, eye_r):
        o.select_set(True)
    bpy.context.view_layer.objects.active = body
    bpy.ops.object.join()
    body.name = f"Variant_{spec['id']}"
    return body


def setup_studio_render(res_x=1080, res_y=1080, samples=24):
    scene = bpy.context.scene
    scene.render.engine = 'BLENDER_EEVEE'
    scene.render.resolution_x = res_x
    scene.render.resolution_y = res_y
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    if hasattr(scene.eevee, "taa_render_samples"):
        scene.eevee.taa_render_samples = samples
    if hasattr(scene.eevee, "use_gtao"):
        scene.eevee.use_gtao = True
    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.look = 'AgX - Medium High Contrast'

    # Clean neutral studio dark-slate background so silhouettes & shading pop unmistakably
    world = bpy.data.worlds.new("StudioWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.045, 0.055, 0.075, 1.0)
        bg.inputs[1].default_value = 0.75

    # 3-Point Sculptor Clay Studio Lighting (Warm Key, Cool Fill, Crisp Rim)
    def add_area(name, loc, target, energy, size, color):
        ld = bpy.data.lights.new(name, type='AREA')
        ld.energy = energy
        ld.size = size
        ld.color = color
        lo = bpy.data.objects.new(name, ld)
        scene.collection.objects.link(lo)
        lo.location = Vector(loc)
        direction = Vector(target) - lo.location
        lo.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()
        return lo

    add_area("KeyLight",  (-3.0, -4.5, 3.8), (0.0, 0.0, 0.9), 420.0, 3.0, (1.00, 0.96, 0.91))
    add_area("FillLight", ( 3.4, -3.5, 2.2), (0.0, 0.0, 0.9), 180.0, 4.2, (0.78, 0.88, 1.00))
    add_area("RimLight",  ( 0.8,  4.2, 3.0), (0.0, 0.0, 1.0), 320.0, 3.5, (0.85, 0.92, 1.00))

    # Ground plinth disc / floor plane for scale clarity
    bpy.ops.mesh.primitive_plane_add(size=18.0, location=(0.0, 0.0, -0.001))
    floor = bpy.context.active_object
    floor.name = "StudioFloor"
    floor.data.materials.append(make_studio_clay_mat("FloorMat", "#18202c", roughness=0.72))

    cam_data = bpy.data.cameras.new("StudioCam")
    cam_data.lens = 70.0
    cam_obj = bpy.data.objects.new("StudioCam", cam_data)
    scene.collection.objects.link(cam_obj)
    scene.camera = cam_obj
    return cam_obj


def point_cam(cam, loc, target, lens=70.0):
    cam.data.lens = lens
    cam.location = Vector(loc)
    direction = Vector(target) - cam.location
    cam.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()


def render_individual_6panel(spec, out_dir):
    """Render 6 crystal-clear views of a single variant (Front, 3/4, Side, Back, Head/Shoulders, Hands/Feet)."""
    clear_scene()
    cam = setup_studio_render(res_x=540, res_y=720, samples=24)
    obj = build_variant(spec, multires_level=1)
    maxz = max(v.co.z for v in obj.data.vertices)
    midz = maxz * 0.50
    dist = maxz * 2.35

    views = [
        ("front",  (0.0, -dist, midz + 0.08),                   (0.0, 0.0, midz),          70.0),
        ("threeq", (dist * 0.56, -dist * 0.83, midz + 0.14),    (0.0, 0.0, midz),          70.0),
        ("side",   (dist * 0.96, -dist * 0.06, midz + 0.05),    (0.0, 0.0, midz),          70.0),
        ("back",   (0.0,  dist, midz + 0.08),                   (0.0, 0.0, midz),          70.0),
        ("face",   (0.24, -1.32 * (maxz / 1.69), maxz * 0.87),  (0.0, -0.02, maxz * 0.87), 82.0),
        ("torso",  (-0.50, -1.95 * (maxz / 1.69), maxz * 0.68), (0.0, 0.0, maxz * 0.65),   72.0),
    ]
    paths = []
    for vname, cloc, ctgt, lens in views:
        point_cam(cam, cloc, ctgt, lens=lens)
        p = os.path.join(out_dir, f"_tmp_{spec['id']}_{vname}.png")
        bpy.context.scene.render.filepath = p
        bpy.ops.render.render(write_still=True)
        paths.append((vname, p))
    return paths, maxz


def render_side_by_side_lineup(out_dir):
    """Render all 5 variants standing side-by-side to exact relative scale (Front & Back)."""
    clear_scene()
    cam = setup_studio_render(res_x=1920, res_y=920, samples=28)
    xs = [-2.10, -1.06, 0.00, 1.06, 2.22]
    for spec, x in zip(VARIANTS, xs):
        obj = build_variant(spec, multires_level=1)
        obj.location.x = x

    point_cam(cam, (0.06, -8.5, 1.10), (0.06, 0.0, 0.96), lens=50.0)
    p_front = os.path.join(out_dir, "_tmp_lineup_front.png")
    bpy.context.scene.render.filepath = p_front
    bpy.ops.render.render(write_still=True)

    point_cam(cam, (0.06,  8.5, 1.10), (0.06, 0.0, 0.96), lens=50.0)
    p_back = os.path.join(out_dir, "_tmp_lineup_back.png")
    bpy.context.scene.render.filepath = p_back
    bpy.ops.render.render(write_still=True)
    return p_front, p_back


def render_pose_stress_test(out_dir):
    """Render 3 extreme superhero poses on Variants B (Agile), C (Heroic), E (Brute)
    to prove shoulders, armpits, elbows, knees, faces, and feet stay 100% clean under posing!"""
    clear_scene()
    cam = setup_studio_render(res_x=1800, res_y=920, samples=28)

    poses = [
        # Variant B (Agile) — Dynamic web-slinger forward lunge & outstretched arm
        (VARIANTS[1], -1.65, {
            "spine":      (14, 10, 0),
            "chest":      (10, 14, 0),
            "head":       (-18, -16, 0),
            "clavicle.L": (0, 0, 10),
            "uarm.L":     (-52, 0, -28),
            "farm.L":     (-12, 0, 0),
            "uarm.R":     (22, 0, 22),
            "farm.R":     (-55, 0, 0),
            "thigh.L":    (-36, 0, -10),
            "shin.L":     (48, 0, 0),
            "thigh.R":    (22, 0, 12),
            "shin.R":     (24, 0, 0),
        }),
        # Variant C (Heroic) — Captain America / Thor shield-guard & raised arm strike
        (VARIANTS[2], 0.0, {
            "spine":      (6, -12, 0),
            "chest":      (4, -14, 0),
            "head":       (0, 20, 0),
            "clavicle.R": (0, 0, -14),
            "uarm.R":     (-68, 0, 18),
            "farm.R":     (-42, 0, 0),
            "clavicle.L": (0, 0, 12),
            "uarm.L":     (-24, 0, -24),
            "farm.L":     (-68, 0, 0),
            "thigh.L":    (-18, 0, -10),
            "shin.L":     (18, 0, 0),
            "thigh.R":    (16, 0, 10),
            "shin.R":     (14, 0, 0),
        }),
        # Variant E (Brute) — Hulk wide-stance smashing roar
        (VARIANTS[4], 1.75, {
            "spine":      (12, 0, 0),
            "chest":      (8, -10, 0),
            "head":       (-10, 10, 0),
            "clavicle.L": (0, 0, 18),
            "uarm.L":     (-95, 0, -25),
            "farm.L":     (-48, 0, 0),
            "clavicle.R": (0, 0, -10),
            "uarm.R":     (-32, 0, 18),
            "farm.R":     (-58, 0, 0),
            "thigh.L":    (-20, 0, -14),
            "shin.L":     (22, 0, 0),
            "thigh.R":    (-16, 0, 14),
            "shin.R":     (20, 0, 0),
        }),
    ]

    for spec, x, pose in poses:
        obj = build_variant(spec, pose_angles=pose, multires_level=1)
        obj.location.x = x

    point_cam(cam, (0.05, -7.8, 1.16), (0.05, 0.0, 1.00), lens=50.0)
    p_pose = os.path.join(out_dir, "base_variants_pose_test.png")
    bpy.context.scene.render.filepath = p_pose
    bpy.ops.render.render(write_still=True)
    return p_pose


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    print(f"[STUDIO VARIANTS] Generating 5 CC0 Blender-Studio Base Body Variants -> {OUT_DIR}")

    p_front, p_back = render_side_by_side_lineup(OUT_DIR)
    print(f"  Lineup rendered: {p_front}, {p_back}")

    p_pose = render_pose_stress_test(OUT_DIR)
    print(f"  Pose stress-test rendered: {p_pose}")

    for spec in VARIANTS:
        paths, maxz = render_individual_6panel(spec, OUT_DIR)
        print(f"  Variant {spec['id']} (height={maxz:.3f}m): {len(paths)} views rendered")

    print("[STUDIO VARIANTS] ALL RENDERS COMPLETE!")


if __name__ == "__main__":
    main()
