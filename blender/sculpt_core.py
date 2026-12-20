"""
HERO-TABLETOP — ZBrush-Style Anatomical Miniature Sculpting & Dual Export Engine (Blender 5.2.1)

Replaces primitive cylinder/ball figures with true 8-head comic-book posed anatomical clay
sculpts fused via Blender Voxel Remesh + Laplacian/Corrective Smooth, cavity-wash vertex
shading, hard-surface armor overlays, pleated cloth drapery, and translucent Hero-Tabletop stands.

Exports BOTH:
  1. High-detail PBR .glb models -> public/models/<id>.glb (Three.js desktop)
  2. Compact smooth-normal quantized vertex-color meshes -> blender/mobile_meshes/<id>.json
     (pure-JS WebGL2 mobile GPU renderer)
"""

import json
import math
import os
import bpy
import bmesh
from mathutils import Euler, Matrix, Vector


# ---------------------------------------------------------------------------
# Scene & Material Helpers (Blender 5.2.1 Compatible)
# ---------------------------------------------------------------------------

def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = 'METRIC'
    scene.unit_settings.scale_length = 1.0


def srgb_to_lin(c):
    c = max(0.0, min(1.0, c))
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def hex_to_srgb(h):
    h = h.lstrip('#')
    return (int(h[0:2], 16) / 255.0, int(h[2:4], 16) / 255.0, int(h[4:6], 16) / 255.0)


def hex_to_lin_rgba(h, alpha=1.0):
    r, g, b = hex_to_srgb(h)
    return (srgb_to_lin(r), srgb_to_lin(g), srgb_to_lin(b), alpha)


def lerp_rgb(c1, c2, t):
    t = max(0.0, min(1.0, t))
    return (c1[0] + (c2[0] - c1[0]) * t, c1[1] + (c2[1] - c1[1]) * t, c1[2] + (c2[2] - c1[2]) * t)


def make_pbr_mat(
    name,
    color_hex='#cccccc',
    metallic=0.05,
    roughness=0.42,
    coat=0.18,
    coat_roughness=0.22,
    sheen=0.0,
    emission_hex=None,
    emission_strength=0.0,
    alpha=1.0,
    use_vertex_color=False,
    mobile_mat_type=0,  # 0=satin, 1=metallic, 2=glossy, 3=emissive, 4=translucent
):
    mat = bpy.data.materials.new(name=name)
    if not mat.node_tree:
        mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF") or nt.nodes.new("ShaderNodeBsdfPrincipled")

    if use_vertex_color:
        vcol = nt.nodes.new("ShaderNodeVertexColor")
        vcol.layer_name = "Col"
        nt.links.new(vcol.outputs["Color"], bsdf.inputs["Base Color"])
    else:
        bsdf.inputs["Base Color"].default_value = hex_to_lin_rgba(color_hex, 1.0)

    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = coat
    if "Coat Roughness" in bsdf.inputs:
        bsdf.inputs["Coat Roughness"].default_value = coat_roughness
    if "Sheen Weight" in bsdf.inputs:
        bsdf.inputs["Sheen Weight"].default_value = sheen
    if emission_hex and emission_strength > 0.0:
        bsdf.inputs["Emission Color"].default_value = hex_to_lin_rgba(emission_hex, 1.0)
        bsdf.inputs["Emission Strength"].default_value = emission_strength
    if alpha < 0.999:
        bsdf.inputs["Alpha"].default_value = alpha
        if hasattr(mat, "surface_render_method"):
            mat.surface_render_method = 'BLENDED'
        elif hasattr(mat, "blend_method"):
            mat.blend_method = 'BLEND'

    # Store hint for our WebGL2 mobile exporter
    mat["mobile_mat_type"] = mobile_mat_type
    mat["mobile_hex"] = color_hex
    mat["mobile_alpha"] = float(alpha)
    return mat


def link_obj(obj, parent=None, loc=(0, 0, 0), rot=(0, 0, 0)):
    bpy.context.scene.collection.objects.link(obj)
    if parent is not None:
        obj.parent = parent
    obj.location = loc
    obj.rotation_euler = rot
    return obj


def make_empty(name, parent=None, loc=(0, 0, 0), rot=(0, 0, 0)):
    e = bpy.data.objects.new(name, None)
    e.empty_display_size = 0.04
    return link_obj(e, parent=parent, loc=loc, rot=rot)


def set_smooth(obj):
    if obj.type == 'MESH' and obj.data:
        for p in obj.data.polygons:
            p.use_smooth = True


def apply_modifiers(obj):
    if not obj.modifiers:
        return
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    for mod in list(obj.modifiers):
        bpy.ops.object.modifier_apply(modifier=mod.name)
    obj.select_set(False)


# ---------------------------------------------------------------------------
# True 8-Head Heroic Comic-Book Poseable Skeleton (Blender Z-up, faces -Y)
# ---------------------------------------------------------------------------

class BoneFrame:
    """Oriented 3D bone segment with local Right (+X), Forward (-Y), Up (+Z) basis."""
    def __init__(self, name, start, end, basis3):
        self.name = name
        self.start = Vector(start)
        self.end = Vector(end)
        self.basis = basis3.copy()  # columns: right, back(+Y), up(+Z)
        self.vec = self.end - self.start
        self.length = max(1e-5, self.vec.length)
        self.mid = (self.start + self.end) * 0.5

    def point(self, t=0.5, rx=0.0, fy=0.0, uz=0.0):
        """Point along bone at fraction t with local offsets (rx=right, fy=forward toward -Y, uz=along bone)."""
        p = self.start.lerp(self.end, t)
        right = self.basis @ Vector((1, 0, 0))
        fwd = self.basis @ Vector((0, -1, 0))
        up = self.basis @ Vector((0, 0, 1))
        return p + right * rx + fwd * fy + up * uz

    def world_to_local(self, pt):
        """Return (t_along, rx_right, fy_forward) relative to this bone segment."""
        rel = pt - self.start
        inv = self.basis.transposed()
        loc = inv @ rel
        # Compute projection along bone axis
        t = rel.dot(self.vec) / (self.length * self.length)
        # Local right = loc.x, forward = -loc.y
        return t, loc.x, -loc.y

    def dist_to_segment(self, pt):
        rel = pt - self.start
        t = max(0.0, min(1.0, rel.dot(self.vec) / (self.length * self.length)))
        closest = self.start + self.vec * t
        return (pt - closest).length, t


def rot_deg(pitch=0.0, roll=0.0, yaw=0.0):
    """Euler XYZ rotation in degrees (pitch around +X, roll around +Y, yaw around +Z)."""
    return Euler((math.radians(pitch), math.radians(roll), math.radians(yaw)), 'XYZ').to_matrix()


class HeroSkeleton:
    """
    8-Head Comic-Book Proportion Skeleton (Default total standing height = 1.28 units):
      - 1 Head = 0.160 units
      - Feet = 0.00, Knees = 0.34, Crotch/Hips = 0.64 (EXACT 50% height!)
      - Waist = 0.78, Chest = 0.96, Shoulders = 1.03, Neck = 1.08, Head = 1.13..1.28
      - Shoulder span = ~2.4 head widths -> dramatic heroic comic V-taper!
    """
    def __init__(self, scale=1.0, bulk=1.0, pose=None):
        self.scale = scale
        self.bulk = bulk
        p = pose or {}

        s = scale
        b = bulk

        # Base proportions (8-head heroic male/athletic canon)
        pelvis_z = 0.65 * s
        pelvis_off = Vector(p.get("pelvis_offset", (0.0, 0.0, 0.0))) * s
        pelvis_pos = Vector((0.0, 0.0, pelvis_z)) + pelvis_off
        pelvis_mat = rot_deg(*p.get("pelvis_rot", (0, 0, 0)))

        # Spine -> Chest -> Neck -> Head chain
        spine_mat = pelvis_mat @ rot_deg(*p.get("spine_rot", (0, 0, 0)))
        waist_end = pelvis_pos + spine_mat @ Vector((0, 0, 0.145 * s))

        chest_mat = spine_mat @ rot_deg(*p.get("chest_rot", (0, 0, 0)))
        chest_end = waist_end + chest_mat @ Vector((0, 0, 0.255 * s))

        neck_mat = chest_mat @ rot_deg(*p.get("neck_rot", (0, 0, 0)))
        neck_end = chest_end + neck_mat @ Vector((0, 0, 0.072 * s))

        head_mat = neck_mat @ rot_deg(*p.get("head_rot", (0, 0, 0)))
        head_end = neck_end + head_mat @ Vector((0, 0, 0.160 * s))

        self.bones = {}
        self.bones["pelvis"] = BoneFrame("pelvis", pelvis_pos + pelvis_mat @ Vector((0, 0, -0.05 * s)), pelvis_pos + pelvis_mat @ Vector((0, 0, 0.04 * s)), pelvis_mat)
        self.bones["abdomen"] = BoneFrame("abdomen", pelvis_pos, waist_end, spine_mat)
        self.bones["chest"] = BoneFrame("chest", waist_end, chest_end, chest_mat)
        self.bones["neck"] = BoneFrame("neck", chest_end, neck_end, neck_mat)
        self.bones["head"] = BoneFrame("head", neck_end, head_end, head_mat)

        # Arms (Left = -X, Right = +X when facing -Y? Wait: facing -Y -> viewer looking from -Y toward +Y sees -X on left, +X on right -> character's RIGHT is -X, character's LEFT is +X! Keep L=-1, R=+1 consistent!)
        sh_x = 0.188 * b * s
        sh_z = 0.205 * s  # relative to waist_end along chest
        uarm_len = 0.235 * s
        farm_len = 0.215 * s
        hand_len = 0.115 * s

        for side, sign in [("L", -1.0), ("R", 1.0)]:
            sh_origin = waist_end + chest_mat @ Vector((sign * sh_x, 0.0, sh_z))
            sh_rot = p.get(f"shoulder_{side}", (0, -sign * 14, 0))
            uarm_mat = chest_mat @ rot_deg(*sh_rot)
            elbow_pos = sh_origin + uarm_mat @ Vector((0, 0, -uarm_len))

            # Positive elbow flexion bends forearm FORWARD (-Y in local arm frame -> pitch around -X!)
            elb_deg = p.get(f"elbow_{side}", 18.0)
            elb_twist = p.get(f"elbow_twist_{side}", 0.0)
            farm_mat = uarm_mat @ rot_deg(-elb_deg, 0.0, elb_twist)
            wrist_pos = elbow_pos + farm_mat @ Vector((0, 0, -farm_len))

            w_rot = p.get(f"wrist_{side}", (0, 0, 0))
            hand_mat = farm_mat @ rot_deg(*w_rot)
            hand_end = wrist_pos + hand_mat @ Vector((0, 0, -hand_len))

            self.bones[f"uarm_{side}"] = BoneFrame(f"uarm_{side}", sh_origin, elbow_pos, uarm_mat)
            self.bones[f"farm_{side}"] = BoneFrame(f"farm_{side}", elbow_pos, wrist_pos, farm_mat)
            self.bones[f"hand_{side}"] = BoneFrame(f"hand_{side}", wrist_pos, hand_end, hand_mat)

        # Legs (8-head proportion: thigh=0.31, shin=0.285, foot=0.06 -> 0.655 total!)
        hip_x = 0.092 * b * s
        thigh_len = 0.305 * s
        shin_len = 0.280 * s
        foot_len = 0.145 * s

        for side, sign in [("L", -1.0), ("R", 1.0)]:
            hip_origin = pelvis_pos + pelvis_mat @ Vector((sign * hip_x, 0.0, -0.025 * s))
            h_rot = p.get(f"hip_{side}", (0, -sign * 6, 0))
            thigh_mat = pelvis_mat @ rot_deg(*h_rot)
            knee_pos = hip_origin + thigh_mat @ Vector((0, 0, -thigh_len))

            # Positive knee flexion bends shin BACKWARD (+Y -> pitch around +X!)
            knee_deg = p.get(f"knee_{side}", 12.0)
            shin_mat = thigh_mat @ rot_deg(knee_deg, 0.0, 0.0)
            ankle_pos = knee_pos + shin_mat @ Vector((0, 0, -shin_len))

            ank_rot = p.get(f"ankle_{side}", (0, 0, 0))
            foot_mat = shin_mat @ rot_deg(*ank_rot)
            toe_pos = ankle_pos + foot_mat @ Vector((0, -foot_len, -0.042 * s))

            self.bones[f"thigh_{side}"] = BoneFrame(f"thigh_{side}", hip_origin, knee_pos, thigh_mat)
            self.bones[f"shin_{side}"] = BoneFrame(f"shin_{side}", knee_pos, ankle_pos, shin_mat)
            self.bones[f"foot_{side}"] = BoneFrame(f"foot_{side}", ankle_pos, toe_pos, foot_mat)

    def b(self, name):
        return self.bones[name]

    def closest_bone(self, pt):
        best_name, best_d, best_t = "chest", 1e9, 0.5
        for name, bone in self.bones.items():
            d, t = bone.dist_to_segment(pt)
            if d < best_d:
                best_d, best_name, best_t = d, name, t
        return best_name, best_t, best_d


# ---------------------------------------------------------------------------
# Clay Muscle Packing + Voxel Remesh Continuous Statue Builder
# ---------------------------------------------------------------------------

def _bm_add_ellipsoid(bm, center, radii, rot_mat3=None, segs=14, rings=9):
    ret = bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=rings, radius=1.0)
    verts = ret["verts"]
    scale_m = Matrix.Diagonal((radii[0], radii[1], radii[2], 1.0))
    rm = rot_mat3.to_4x4() if rot_mat3 is not None else Matrix.Identity(4)
    xf = Matrix.Translation(center) @ rm @ scale_m
    bmesh.ops.transform(bm, matrix=xf, verts=verts)


def _bm_add_capsule(bm, p0, p1, r0, r1, rx_ratio=1.0, segs=12):
    """Tapered anatomical muscle segment bridging p0 -> p1 with rounded ends."""
    v0 = Vector(p0)
    v1 = Vector(p1)
    d = v1 - v0
    length = d.length
    if length < 1e-4:
        _bm_add_ellipsoid(bm, v0, (r0, r0, r0), segs=segs)
        return
    z_ax = d.normalized()
    ref = Vector((0, 1, 0)) if abs(z_ax.y) < 0.85 else Vector((1, 0, 0))
    x_ax = ref.cross(z_ax).normalized()
    y_ax = z_ax.cross(x_ax).normalized()
    rm = Matrix((x_ax, y_ax, z_ax)).transposed()

    # Build tapered 5-ring organic bulge loft (slightly fuller at 38% for muscle belly!)
    rings_def = [
        (0.00, r0 * 0.65),
        (0.10, r0 * 0.96),
        (0.38, (r0 * 0.68 + r1 * 0.32) * 1.08),
        (0.82, r1 * 0.98),
        (1.00, r1 * 0.62),
    ]
    vrings = []
    for t, rad in rings_def:
        ring = []
        pos = v0 + d * t
        for i in range(segs):
            a = 2.0 * math.pi * i / segs
            loc = Vector((math.cos(a) * rad * rx_ratio, math.sin(a) * rad, 0.0))
            ring.append(bm.verts.new(pos + rm @ loc))
        vrings.append(ring)
    for ri in range(len(vrings) - 1):
        ra, rb = vrings[ri], vrings[ri + 1]
        for i in range(segs):
            ni = (i + 1) % segs
            bm.faces.new((ra[i], ra[ni], rb[ni], rb[i]))
    bm.faces.new(list(reversed(vrings[0])))
    bm.faces.new(vrings[-1])


def build_anatomical_statue(name, skel, cfg=None, mat=None):
    """
    Pack 48+ anatomical muscle clay forms along the posed 8-head HeroSkeleton, then fuse them
    into ONE SEAMLESS CONTINUOUS COMIC-BOOK SCULPT using Blender Voxel Remesh + Smooth!
    """
    c = cfg or {}
    s = skel.scale
    b = skel.bulk
    musc = c.get("musculature", 1.0)
    lean = c.get("lean", 1.0)
    include_head = c.get("include_head", True)
    include_boots = c.get("include_boots", True)
    voxel_size = c.get("voxel_size", 0.0072 * s)
    smooth_iters = c.get("smooth_iters", 6)
    decimate_ratio = c.get("decimate_ratio", 0.28)
    hand_styles = c.get("hands", {"L": "fist", "R": "fist"})

    bm = bmesh.new()

    chest = skel.b("chest")
    abd = skel.b("abdomen")
    pelv = skel.b("pelvis")
    neck = skel.b("neck")
    head = skel.b("head")

    # 1. TORSO — Ribcage + Paired Pectorals + Lats + 6-Pack Abs + Obliques + Traps + Pelvis/Glutes!
    # Barrel ribcage core
    _bm_add_ellipsoid(bm, chest.point(0.55, 0, -0.01 * s), (0.142 * b * s, 0.105 * lean * s, 0.145 * s), chest.basis)
    # Sweeping Latissimus Dorsi V-taper wings!
    for sign in (-1.0, 1.0):
        _bm_add_capsule(
            bm,
            abd.point(0.45, sign * 0.085 * b * s, -0.025 * s),
            chest.point(0.80, sign * 0.165 * b * s, -0.030 * s),
            0.044 * b * s, 0.068 * b * musc * s,
        )
        # Sculpted paired Pectoral muscle slabs spanning sternum cleft to deltoid!
        _bm_add_ellipsoid(
            bm,
            chest.point(0.68, sign * 0.078 * b * s, 0.072 * lean * s),
            (0.082 * b * musc * s, 0.056 * lean * musc * s, 0.068 * s),
            chest.basis @ rot_deg(-8, 0, sign * 16),
        )
        # Clavicle ridge
        _bm_add_capsule(
            bm,
            chest.point(0.92, sign * 0.02 * s, 0.052 * s),
            chest.point(0.86, sign * 0.175 * b * s, 0.015 * s),
            0.024 * s, 0.026 * s,
        )
        # Sweeping Trapezius hood sloping smoothly from neck/skull out to shoulders (NO stick neck!)
        _bm_add_capsule(
            bm,
            neck.point(0.65, sign * 0.028 * s, -0.015 * s),
            chest.point(0.88, sign * 0.165 * b * s, -0.012 * s),
            0.036 * b * musc * s, 0.048 * b * musc * s,
        )
        # Erector spinae back columns
        _bm_add_capsule(
            bm,
            abd.point(0.15, sign * 0.042 * b * s, -0.062 * s),
            chest.point(0.72, sign * 0.052 * b * s, -0.078 * s),
            0.036 * b * s, 0.044 * b * s,
        )

    # Tapered athletic abdomen + 6-pack blocks + obliques
    _bm_add_capsule(bm, abd.point(0.0, 0, -0.008 * s), chest.point(0.35, 0, -0.005 * s), 0.112 * b * s, 0.128 * b * s, rx_ratio=1.18)
    for row_i, t_row in enumerate([0.22, 0.56, 0.88]):
        for sign in (-1.0, 1.0):
            _bm_add_ellipsoid(
                bm,
                abd.point(t_row, sign * 0.036 * b * s, 0.076 * lean * s),
                (0.036 * b * musc * s, 0.026 * musc * s, 0.030 * s),
                abd.basis,
            )
    for sign in (-1.0, 1.0):
        _bm_add_ellipsoid(bm, abd.point(0.42, sign * 0.098 * b * s, 0.015 * s), (0.042 * b * s, 0.068 * lean * s, 0.078 * s), abd.basis)

    # Pelvis, Iliac crest & sculpted Glutes
    _bm_add_ellipsoid(bm, pelv.point(0.45, 0, 0), (0.125 * b * s, 0.092 * lean * s, 0.088 * s), pelv.basis)
    for sign in (-1.0, 1.0):
        _bm_add_ellipsoid(bm, pelv.point(0.25, sign * 0.066 * b * s, -0.052 * lean * s), (0.072 * b * s, 0.070 * lean * s, 0.078 * s), pelv.basis)

    # 2. THICK HEROIC NECK + SCULPTED HUMAN HEAD & FACIAL ANATOMY!
    _bm_add_capsule(bm, neck.start, neck.end + neck.basis @ Vector((0, 0, 0.03 * s)), 0.056 * b * s, 0.048 * b * s)
    for sign in (-1.0, 1.0):
        # Sternocleidomastoid neck tendons
        _bm_add_capsule(bm, chest.point(0.94, sign * 0.018 * s, 0.045 * s), neck.point(0.95, sign * 0.044 * s, -0.005 * s), 0.016 * s, 0.018 * s)

    if include_head:
        # Cranium + parietal sides
        _bm_add_ellipsoid(bm, head.point(0.58, 0, -0.006 * s), (0.064 * s, 0.078 * s, 0.076 * s), head.basis)
        # Sculpted face/jawline wedge (narrower athletic jaw + strong comic chin!)
        _bm_add_ellipsoid(bm, head.point(0.32, 0, 0.018 * s), (0.054 * s, 0.062 * s, 0.062 * s), head.basis)
        _bm_add_ellipsoid(bm, head.point(0.08, 0, 0.046 * s), (0.028 * s, 0.032 * s, 0.026 * s), head.basis)  # chin
        # Brow ridge + cheekbones + nose bridge/tip + ears!
        _bm_add_ellipsoid(bm, head.point(0.55, 0, 0.066 * s), (0.052 * s, 0.022 * s, 0.014 * s), head.basis)  # brow
        _bm_add_capsule(bm, head.point(0.52, 0, 0.070 * s), head.point(0.34, 0, 0.084 * s), 0.011 * s, 0.013 * s)  # nose
        for sign in (-1.0, 1.0):
            _bm_add_ellipsoid(bm, head.point(0.38, sign * 0.042 * s, 0.052 * s), (0.024 * s, 0.024 * s, 0.022 * s), head.basis)  # cheek
            _bm_add_ellipsoid(bm, head.point(0.44, sign * 0.064 * s, -0.004 * s), (0.012 * s, 0.018 * s, 0.026 * s), head.basis)  # ear

    # 3. MUSCULAR ARMS (3-Head Deltoids, Biceps, Triceps, Forearms & Posed Hands!)
    for side, sign in [("L", -1.0), ("R", 1.0)]:
        ua = skel.b(f"uarm_{side}")
        fa = skel.b(f"farm_{side}")
        ha = skel.b(f"hand_{side}")

        # 3-head anatomical deltoid cap (seamless melt into torso & upper arm!)
        _bm_add_ellipsoid(bm, ua.point(0.08, 0, 0), (0.064 * b * musc * s, 0.066 * b * musc * s, 0.072 * s), ua.basis)
        _bm_add_ellipsoid(bm, ua.point(0.18, sign * 0.012 * s, 0.022 * s), (0.050 * b * musc * s, 0.048 * s, 0.062 * s), ua.basis)
        # Distinct Bicep (front) + Tricep (back)
        _bm_add_capsule(bm, ua.point(0.16, 0, 0.012 * s), ua.point(0.92, 0, 0.008 * s), 0.046 * b * musc * s, 0.038 * b * s)
        _bm_add_capsule(bm, ua.point(0.16, 0, -0.016 * s), ua.point(0.88, 0, -0.012 * s), 0.046 * b * musc * s, 0.036 * b * s)
        # Elbow bridge + powerful Forearm brachioradialis tapering to lean wrist
        _bm_add_ellipsoid(bm, ua.end, (0.038 * b * s, 0.038 * b * s, 0.040 * s), fa.basis)
        _bm_add_capsule(bm, fa.start, fa.end, 0.046 * b * musc * s, 0.028 * b * s)

        # Sculpted Hand (Palm + posed thumb & fingers!)
        h_style = hand_styles.get(side, "fist")
        _bm_add_ellipsoid(bm, ha.point(0.32, 0, 0), (0.036 * b * s, 0.024 * s, 0.042 * s), ha.basis)
        if h_style == "fist":
            _bm_add_ellipsoid(bm, ha.point(0.62, 0, 0.012 * s), (0.036 * b * s, 0.032 * s, 0.032 * s), ha.basis)
            _bm_add_capsule(bm, ha.point(0.35, -sign * 0.032 * s, 0.018 * s), ha.point(0.58, -sign * 0.008 * s, 0.036 * s), 0.014 * s, 0.012 * s)
        elif h_style in ("open", "claw", "thwip"):
            for fi, fx in enumerate([-0.026, -0.009, 0.009, 0.026]):
                curl = 0.028 * s if (h_style == "thwip" and fi in (1, 2)) else (0.020 * s if h_style == "claw" else 0.0)
                flen = 0.068 * s if h_style == "claw" else 0.056 * s
                f_start = ha.point(0.55, fx * b * s, 0)
                f_mid = ha.point(0.82, fx * 1.15 * b * s, curl)
                f_tip = ha.point(1.0 + (flen / ha.length) * 0.45, fx * 1.25 * b * s, curl * 1.5)
                _bm_add_capsule(bm, f_start, f_mid, 0.011 * b * s, 0.009 * b * s)
                _bm_add_capsule(bm, f_mid, f_tip, 0.009 * b * s, 0.005 * s if h_style == "claw" else 0.007 * s)
            # Thumb
            _bm_add_capsule(bm, ha.point(0.30, -sign * 0.032 * b * s, 0.010 * s), ha.point(0.68, -sign * 0.054 * b * s, 0.024 * s), 0.013 * s, 0.009 * s)

    # 4. ATHLETIC HEROIC LEGS (Sweeping Quads, Knees, Gastrocnemius Calves & Boots!)
    for side, sign in [("L", -1.0), ("R", 1.0)]:
        th = skel.b(f"thigh_{side}")
        sh = skel.b(f"shin_{side}")
        ft = skel.b(f"foot_{side}")

        # Hip melt + Rectus Femoris + Vastus Lateralis quad sweep + Hamstring!
        _bm_add_ellipsoid(bm, th.start, (0.072 * b * s, 0.070 * lean * s, 0.074 * s), th.basis)
        _bm_add_capsule(bm, th.point(0.05, 0, 0.012 * s), th.point(0.95, 0, 0.006 * s), 0.068 * b * musc * s, 0.048 * b * s)
        _bm_add_ellipsoid(bm, th.point(0.42, sign * 0.026 * b * s, 0.008 * s), (0.056 * b * musc * s, 0.064 * lean * s, 0.115 * s), th.basis)
        _bm_add_capsule(bm, th.point(0.10, 0, -0.024 * s), th.point(0.90, 0, -0.016 * s), 0.058 * b * s, 0.042 * b * s)
        # Patella kneecap + gastrocnemius calf sweep + narrow Achilles ankle!
        _bm_add_ellipsoid(bm, th.end + th.basis @ Vector((0, -0.016 * s, 0)), (0.042 * b * s, 0.044 * s, 0.046 * s), sh.basis)
        _bm_add_capsule(bm, sh.point(0.04, 0, 0), sh.point(0.98, 0, 0), 0.048 * b * s, 0.032 * b * s)
        _bm_add_ellipsoid(bm, sh.point(0.32, 0, -0.022 * s), (0.052 * b * musc * s, 0.056 * lean * musc * s, 0.090 * s), sh.basis)
        if include_boots:
            _bm_add_capsule(bm, ft.start + ft.basis @ Vector((0, 0.018 * s, -0.01 * s)), ft.end, 0.042 * b * s, 0.036 * b * s, rx_ratio=1.15)
            _bm_add_ellipsoid(bm, ft.point(0.52, 0, 0), (0.046 * b * s, 0.088 * s, 0.032 * s), ft.basis)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    link_obj(obj)

    # FUSE ALL 48 MUSCLE VOLUMES INTO ONE SEAMLESS SCULPTED COMIC-BOOK STATUE!!
    rm = obj.modifiers.new("VoxelRemesh", 'REMESH')
    rm.mode = 'VOXEL'
    rm.voxel_size = voxel_size
    rm.adaptivity = 0.0
    rm.use_smooth_shade = True

    sm = obj.modifiers.new("SculptSmooth", 'SMOOTH')
    sm.factor = 0.62
    sm.iterations = smooth_iters

    if decimate_ratio < 0.99:
        dc = obj.modifiers.new("Decimate", 'DECIMATE')
        dc.ratio = decimate_ratio

    apply_modifiers(obj)
    set_smooth(obj)
    if mat is not None:
        obj.data.materials.append(mat)
    return obj


# ---------------------------------------------------------------------------
# Hero-Tabletop Crevice Wash & Tampo Comic-Book Vertex Paint Engine
# ---------------------------------------------------------------------------

def paint_statue_vertex_colors(obj, paint_fn, cavity_strength=0.45):
    """
    Computes geometric cavity ambient-occlusion wash per vertex (darkening muscle valleys,
    rib shadows, and cloth folds like a hand-washed WizKids Hero-Tabletop miniature!) and paints
    high-contrast comic-book costume colors via paint_fn(world_pos, world_normal).
    """
    mesh = obj.data
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.verts.ensure_lookup_table()
    bm.normal_update()

    mw = obj.matrix_world
    rot_m = mw.to_3x3()

    # Precompute geometric cavity factor per vertex
    v_colors = []
    for v in bm.verts:
        wpos = mw @ v.co
        wnorm = (rot_m @ v.normal).normalized()

        # Neighbor average concavity -> darkens crevices, highlights muscle ridges!
        if v.link_edges:
            avg = Vector((0, 0, 0))
            for e in v.link_edges:
                avg += e.other_vert(v).co
            avg /= len(v.link_edges)
            # Positive if convex ridge, negative if concave muscle valley
            curv = (v.co - avg).dot(v.normal)
            wash = max(0.54, min(1.12, 0.96 + curv * 48.0 * cavity_strength))
        else:
            wash = 1.0

        # Subtle zenithal tabletop lamp gradient (slightly richer shadows underneath)
        zenith = 0.88 + 0.16 * max(-1.0, min(1.0, wnorm.z))

        srgb = paint_fn(wpos, wnorm)
        r = max(0.0, min(1.0, srgb[0] * wash * zenith))
        g = max(0.0, min(1.0, srgb[1] * wash * zenith))
        b = max(0.0, min(1.0, srgb[2] * wash * zenith))
        v_colors.append((srgb_to_lin(r), srgb_to_lin(g), srgb_to_lin(b), 1.0))

    bm.free()

    if "Col" in mesh.color_attributes:
        mesh.color_attributes.remove(mesh.color_attributes["Col"])
    col_attr = mesh.color_attributes.new(name="Col", type='BYTE_COLOR', domain='CORNER')
    for poly in mesh.polygons:
        for loop_idx in poly.loop_indices:
            vi = mesh.loops[loop_idx].vertex_index
            col_attr.data[loop_idx].color = v_colors[vi]


# ---------------------------------------------------------------------------
# Sculpted Accessory Builders (Draped Capes, Swept Tubes, Plates, Rubble)
# ---------------------------------------------------------------------------

def add_tapered_curve_mesh(name, points, radii, mat, parent=None, segs=10, cap_ends=True):
    """Parallel-transport smooth 3D swept tube (web-lines, hair locks, lightning, tendrils, plumes)."""
    pts = [Vector(p) for p in points]
    if len(pts) < 2:
        return None
    bm = bmesh.new()

    tans = []
    for i in range(len(pts)):
        if i == 0:
            t = (pts[1] - pts[0]).normalized()
        elif i == len(pts) - 1:
            t = (pts[-1] - pts[-2]).normalized()
        else:
            t = (pts[i + 1] - pts[i - 1]).normalized()
        tans.append(t if t.length > 1e-5 else Vector((0, 0, 1)))

    ref = Vector((0, 0, 1)) if abs(tans[0].z) < 0.85 else Vector((1, 0, 0))
    n_vec = tans[0].cross(ref).normalized()
    b_vec = tans[0].cross(n_vec).normalized()

    rings = []
    for i, p in enumerate(pts):
        if i > 0:
            q = tans[i - 1].rotation_difference(tans[i])
            n_vec = (q @ n_vec).normalized()
            b_vec = tans[i].cross(n_vec).normalized()
        r = radii[i] if isinstance(radii, (list, tuple)) else radii
        ring = []
        for k in range(segs):
            a = 2.0 * math.pi * k / segs
            ring.append(bm.verts.new(p + (n_vec * math.cos(a) + b_vec * math.sin(a)) * r))
        rings.append(ring)

    for i in range(len(rings) - 1):
        ra, rb = rings[i], rings[i + 1]
        for k in range(segs):
            nk = (k + 1) % segs
            bm.faces.new((ra[k], ra[nk], rb[nk], rb[k]))

    if cap_ends:
        bm.faces.new(list(reversed(rings[0])))
        bm.faces.new(rings[-1])

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    link_obj(obj, parent=parent)
    obj.data.materials.append(mat)
    set_smooth(obj)
    return obj


def add_draped_cape(
    name,
    shoulder_L,
    shoulder_R,
    mat,
    parent=None,
    length=0.88,
    bottom_width_mult=2.2,
    wind_x=0.22,
    flare_back=0.34,
    folds=4.0,
    fold_depth=0.042,
    thickness=0.016,
    collar_lift=0.0,
):
    """Deeply pleated, asymmetric wind-whipped comic-book superhero cape in world space!"""
    sL = Vector(shoulder_L)
    sR = Vector(shoulder_R)
    center_top = (sL + sR) * 0.5
    span_vec = (sR - sL)
    top_w = max(0.24, span_vec.length)
    right = span_vec.normalized()
    back = Vector((0, 1, 0))  # behind character facing -Y

    bm = bmesh.new()
    rows = 12
    cols = 15
    grid = []
    for r in range(rows):
        v = r / (rows - 1)
        w = top_w * (1.0 + (bottom_width_mult - 1.0) * (v ** 0.85))
        row_vs = []
        for c in range(cols):
            u = (c / (cols - 1)) * 2.0 - 1.0  # -1..+1
            # Wrap forward slightly over shoulder clasps at top, billow dramatically downward
            shoulder_arch = -0.05 * ((1.0 - v) ** 1.6) * (u * u)
            pleat = math.cos(u * math.pi * folds + v * 1.4) * fold_depth * (0.18 + 0.82 * v)
            wind_shift = wind_x * (v ** 1.35)
            z_drop = -length * v + collar_lift * ((1.0 - v) ** 3) * (1.0 - 0.5 * u * u)
            # Sweeping curled hem lift on windward side
            hem_curl = 0.045 * (v ** 2) * math.sin(u * math.pi * 1.5 + 0.5)
            p = (
                center_top
                + right * (u * w * 0.5 + wind_shift)
                + back * (flare_back * (v ** 1.2) + shoulder_arch + pleat + 0.03)
                + Vector((0, 0, z_drop + hem_curl))
            )
            row_vs.append(bm.verts.new(p))
        grid.append(row_vs)

    for r in range(rows - 1):
        for c in range(cols - 1):
            bm.faces.new((grid[r][c], grid[r][c + 1], grid[r + 1][c + 1], grid[r + 1][c]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    link_obj(obj, parent=parent)
    obj.data.materials.append(mat)

    sol = obj.modifiers.new("Solidify", 'SOLIDIFY')
    sol.thickness = thickness
    sub = obj.modifiers.new("Subsurf", 'SUBSURF')
    sub.levels = 1
    sub.render_levels = 1
    apply_modifiers(obj)
    set_smooth(obj)
    return obj


def add_faceted_box(name, center, size, rot_mat3, mat, parent=None, bevel=0.008, smooth=False):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    rm = rot_mat3.to_4x4() if rot_mat3 is not None else Matrix.Identity(4)
    bmesh.ops.transform(bm, matrix=Matrix.Translation(center) @ rm, verts=bm.verts)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    link_obj(obj, parent=parent)
    obj.data.materials.append(mat)
    if bevel > 0:
        bv = obj.modifiers.new("Bevel", 'BEVEL')
        bv.width = bevel
        bv.segments = 2
        apply_modifiers(obj)
    if smooth:
        set_smooth(obj)
    return obj


def add_faceted_cylinder(name, center, r1, r2, depth, rot_mat3, mat, parent=None, segs=18, bevel=0.004, smooth=True):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs, radius1=r1, radius2=r2, depth=depth)
    rm = rot_mat3.to_4x4() if rot_mat3 is not None else Matrix.Identity(4)
    bmesh.ops.transform(bm, matrix=Matrix.Translation(center) @ rm, verts=bm.verts)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    link_obj(obj, parent=parent)
    obj.data.materials.append(mat)
    if bevel > 0:
        bv = obj.modifiers.new("Bevel", 'BEVEL')
        bv.width = bevel
        bv.segments = 2
        bv.limit_method = 'ANGLE'
        bv.angle_limit = math.radians(35)
        apply_modifiers(obj)
    if smooth:
        set_smooth(obj)
    return obj


def add_sculpted_rock_mound(name, center, radii, mat, parent=None, seed=1):
    """Sculpted craggy concrete/stone Hero-Tabletop tactical diorama base chunk sitting cleanly on z=0."""
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0)
    for idx, v in enumerate(bm.verts):
        n = math.sin(v.co.x * 7.1 + seed) * math.cos(v.co.y * 6.3 - seed) * math.sin(v.co.z * 5.7 + seed * 2)
        f = 1.0 + 0.24 * n
        v.co.x *= radii[0] * f
        v.co.y *= radii[1] * f
        v.co.z = max(0.0, (v.co.z * 0.5 + 0.5) * radii[2] * f)
        v.co += Vector(center)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    link_obj(obj, parent=parent)
    obj.data.materials.append(mat)
    return obj


def ground_scene_objects(objs, target_min_z=0.0):
    """Shift a list of objects vertically so their combined lowest vertex sits cleanly at target_min_z."""
    min_z = 1e9
    for o in objs:
        if o.type != 'MESH':
            continue
        mw = o.matrix_world
        for v in o.data.vertices:
            wz = (mw @ v.co).z
            if wz < min_z:
                min_z = wz
    if min_z < 1e8:
        dz = target_min_z - min_z
        for o in objs:
            if o.parent is None:
                o.location.z += dz
        bpy.context.view_layer.update()


# ---------------------------------------------------------------------------
# Dual Export: High-Detail Desktop .glb + Compact Smooth WebGL2 Mobile Mesh
# ---------------------------------------------------------------------------

def _lin_to_srgb(c):
    c = max(0.0, min(1.0, c))
    return c * 12.92 if c <= 0.0031308 else 1.055 * (c ** (1.0 / 2.4)) - 0.055


def export_mobile_mesh(objs, json_path, target_tris=1900):
    """
    Collect all scene mesh objects, decimate cleanly into a smooth-normal quantized WebGL2
    mesh payload (Y-up glTF coords matching Three.js!) so the pure-JS phone app renders
    the EXACT SAME Blender Voxel-Remeshed superhero statues on the phone's GPU!
    """
    # Compute total triangles first to scale decimation proportionally
    depsgraph = bpy.context.evaluated_depsgraph_get()
    mesh_objs = [o for o in objs if o.type == 'MESH' and len(o.data.polygons) > 0]
    total_polys = sum(len(o.data.polygons) for o in mesh_objs)
    ratio = min(1.0, (target_tris * 0.55) / max(1, total_polys))

    positions = []  # flat int16 (x,y,z * 1000) in glTF Y-up space
    normals = []    # flat int8  (nx,ny,nz * 127)
    colors = []     # flat uint8 (r,g,b, matType)
    indices = []    # flat uint16 triangles

    for orig in mesh_objs:
        # Duplicate temporarily for clean mobile triangulation/decimation without touching desktop mesh
        dup = orig.copy()
        dup.data = orig.data.copy()
        bpy.context.scene.collection.objects.link(dup)

        # Decimate heavy remeshed meshes; keep tiny detailed props/eyes/emblems crisp!
        if len(dup.data.polygons) > 220 and ratio < 0.95:
            dc = dup.modifiers.new("MobDec", 'DECIMATE')
            dc.ratio = max(0.06, min(0.85, ratio * (1.2 if len(dup.data.polygons) < 900 else 0.9)))
            apply_modifiers(dup)

        # Triangulate cleanly
        bm = bmesh.new()
        bm.from_mesh(dup.data)
        bmesh.ops.triangulate(bm, faces=bm.faces)
        bm.to_mesh(dup.data)
        bm.free()
        dup.data.update()

        mat = dup.data.materials[0] if dup.data.materials else None
        mat_type = int(mat.get("mobile_mat_type", 0)) if mat else 0
        fallback_hex = str(mat.get("mobile_hex", "#cccccc")) if mat else "#cccccc"
        fb_r, fb_g, fb_b = hex_to_srgb(fallback_hex)

        col_attr = dup.data.color_attributes.get("Col")
        # Build per-vertex average sRGB color if color attribute exists
        n_verts = len(dup.data.vertices)
        v_rgb = [[0.0, 0.0, 0.0, 0] for _ in range(n_verts)]
        if col_attr is not None:
            if col_attr.domain == 'CORNER':
                for poly in dup.data.polygons:
                    for li in poly.loop_indices:
                        vi = dup.data.loops[li].vertex_index
                        rgba = col_attr.data[li].color
                        v_rgb[vi][0] += _lin_to_srgb(rgba[0])
                        v_rgb[vi][1] += _lin_to_srgb(rgba[1])
                        v_rgb[vi][2] += _lin_to_srgb(rgba[2])
                        v_rgb[vi][3] += 1
            else:
                for vi in range(n_verts):
                    rgba = col_attr.data[vi].color
                    v_rgb[vi] = [_lin_to_srgb(rgba[0]), _lin_to_srgb(rgba[1]), _lin_to_srgb(rgba[2]), 1]

        mw = dup.matrix_world
        rot3 = mw.to_3x3().inverted_safe().transposed()
        base_idx = len(positions) // 3

        for vi, v in enumerate(dup.data.vertices):
            wp = mw @ v.co
            wn = (rot3 @ v.normal).normalized()
            # Blender Z-up (-Y forward) -> glTF Y-up (+Z forward): (x, z, -y)
            gx, gy, gz = wp.x, wp.z, -wp.y
            nx, ny, nz = wn.x, wn.z, -wn.y
            positions.extend((
                max(-32767, min(32767, int(round(gx * 1000)))),
                max(-32767, min(32767, int(round(gy * 1000)))),
                max(-32767, min(32767, int(round(gz * 1000)))),
            ))
            normals.extend((
                max(-127, min(127, int(round(nx * 127)))),
                max(-127, min(127, int(round(ny * 127)))),
                max(-127, min(127, int(round(nz * 127)))),
            ))
            if v_rgb[vi][3] > 0:
                cnt = v_rgb[vi][3]
                cr, cg, cb = v_rgb[vi][0] / cnt, v_rgb[vi][1] / cnt, v_rgb[vi][2] / cnt
            else:
                cr, cg, cb = fb_r, fb_g, fb_b
            colors.extend((
                max(0, min(255, int(round(cr * 255)))),
                max(0, min(255, int(round(cg * 255)))),
                max(0, min(255, int(round(cb * 255)))),
                mat_type,
            ))

        for poly in dup.data.polygons:
            if len(poly.vertices) == 3:
                a, b_i, c_i = poly.vertices
                indices.extend((base_idx + a, base_idx + b_i, base_idx + c_i))

        bpy.data.objects.remove(dup, do_unlink=True)

    os.makedirs(os.path.dirname(json_path), exist_ok=True)
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump({
            "vCount": len(positions) // 3,
            "tCount": len(indices) // 3,
            "pos": positions,
            "norm": normals,
            "col": colors,
            "idx": indices,
        }, f, separators=(",", ":"))
    print(f"[MOBILE MESH] {json_path} ({len(positions)//3} verts, {len(indices)//3} tris)")


def export_hero_dual(hero_id, objs, models_dir, mobile_dir, mobile_target_tris=1950):
    """Wrap all meshes under MiniatureRoot, export full PBR .glb AND quantized WebGL2 mobile mesh!"""
    root = make_empty("MiniatureRoot")
    for o in objs:
        if o.parent is None and o is not root:
            o.parent = root

    bpy.context.view_layer.update()
    glb_path = os.path.join(models_dir, f"{hero_id}.glb")
    os.makedirs(models_dir, exist_ok=True)
    bpy.ops.export_scene.gltf(
        filepath=glb_path,
        export_format='GLB',
        export_yup=True,
        export_materials='EXPORT',
        export_normals=True,
        export_apply=False,
    )
    print(f"[EXPORTED GLB] {glb_path}")

    if mobile_dir:
        export_mobile_mesh(objs, os.path.join(mobile_dir, f"{hero_id}.json"), target_tris=mobile_target_tris)
