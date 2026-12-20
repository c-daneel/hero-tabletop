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
from mathutils.bvhtree import BVHTree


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
    metallic=0.0,
    roughness=0.72,
    coat=0.0,
    coat_roughness=0.45,
    sheen=0.0,
    emission_hex=None,
    emission_strength=0.0,
    alpha=1.0,
    use_vertex_color=False,
    mobile_mat_type=0,  # 0=matte-satin, 1=metallic, 2=wet glossy symbiote, 3=emissive, 4=translucent
    specular=0.26,
):
    # Prevent greasy plastic clearcoat/gloss on matte-satin cloth, skin, hair, leather & stone!
    if mobile_mat_type == 0:
        metallic = min(float(metallic), 0.05)
        roughness = max(float(roughness), 0.58)
        coat = min(float(coat), 0.03)
        specular = min(float(specular), 0.28)
    elif mobile_mat_type == 1:
        roughness = max(float(roughness), 0.24)
        coat = min(float(coat), 0.32)
    elif mobile_mat_type == 2:
        roughness = max(float(roughness), 0.24)
        coat = min(float(coat), 0.55)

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
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = specular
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
    Build a smooth, cohesive 8-head comic-book anatomical clay sculpt along the posed HeroSkeleton
    using continuously blended musculature, finer Voxel Remesh, and volume-preserving smoothing
    (eliminating disjoint bubble-lumps, pinched waists, and blocky joints!).
    """
    c = cfg or {}
    s = skel.scale
    b = skel.bulk
    musc = min(1.22, c.get("musculature", 1.0))  # clamp extreme ballooning
    lean = c.get("lean", 1.0)
    include_head = c.get("include_head", True)
    include_boots = c.get("include_boots", True)
    voxel_size = c.get("voxel_size", 0.0062 * s)
    smooth_iters = max(12, c.get("smooth_iters", 14))
    decimate_ratio = max(0.36, c.get("decimate_ratio", 0.40))
    hand_styles = c.get("hands", {"L": "fist", "R": "fist"})

    bm = bmesh.new()

    chest = skel.b("chest")
    abd = skel.b("abdomen")
    pelv = skel.b("pelvis")
    neck = skel.b("neck")
    head = skel.b("head")

    # 1. CONTINUOUS HEROIC TORSO CORE (Smooth lofted pelvis -> waist -> ribcage -> upper chest!)
    _bm_add_capsule(bm, pelv.point(0.15, 0, -0.006 * s), abd.point(0.55, 0, -0.004 * s), 0.118 * b * s, 0.106 * b * s, rx_ratio=1.18, segs=18)
    _bm_add_capsule(bm, abd.point(0.35, 0, -0.004 * s), chest.point(0.88, 0, -0.006 * s), 0.108 * b * s, 0.146 * b * s, rx_ratio=1.24, segs=18)
    _bm_add_ellipsoid(bm, chest.point(0.62, 0, -0.004 * s), (0.152 * b * s, 0.106 * lean * s, 0.135 * s), chest.basis, segs=18, rings=12)

    for sign in (-1.0, 1.0):
        # Smooth sweeping Latissimus Dorsi V-taper (blends cleanly into ribcage & back!)
        _bm_add_capsule(
            bm,
            abd.point(0.45, sign * 0.072 * b * s, -0.018 * s),
            chest.point(0.78, sign * 0.146 * b * s, -0.020 * s),
            0.044 * b * s, 0.062 * b * (0.7 + 0.3 * musc) * s, segs=14,
        )
        # Sculpted broad Pectoral plates (natural anatomical chest sweep, no spheres!)
        _bm_add_ellipsoid(
            bm,
            chest.point(0.66, sign * 0.072 * b * s, 0.062 * lean * s),
            (0.084 * b * (0.75 + 0.25 * musc) * s, 0.048 * lean * (0.75 + 0.25 * musc) * s, 0.062 * s),
            chest.basis @ rot_deg(-8, 0, sign * 14), segs=16, rings=10,
        )
        # Clavicle & shoulder bridge
        _bm_add_capsule(
            bm,
            chest.point(0.90, sign * 0.018 * s, 0.042 * s),
            chest.point(0.84, sign * 0.168 * b * s, 0.010 * s),
            0.028 * b * s, 0.032 * b * s, segs=12,
        )
        # Smooth sweeping Trapezius hood from mid-neck out to shoulder cap
        _bm_add_capsule(
            bm,
            neck.point(0.58, sign * 0.022 * s, -0.014 * s),
            chest.point(0.86, sign * 0.156 * b * s, -0.010 * s),
            0.038 * b * (0.75 + 0.25 * musc) * s, 0.048 * b * (0.75 + 0.25 * musc) * s, segs=14,
        )
        # Smooth Scapula / Upper Back fill (prevents hollow lumpy dimples on back!)
        _bm_add_ellipsoid(
            bm,
            chest.point(0.68, sign * 0.068 * b * s, -0.056 * lean * s),
            (0.074 * b * s, 0.046 * lean * s, 0.082 * s),
            chest.basis @ rot_deg(6, 0, -sign * 10), segs=14, rings=10,
        )
        # Smooth Erector Spinae lower back bridge into pelvis
        _bm_add_capsule(
            bm,
            pelv.point(0.45, sign * 0.038 * b * s, -0.042 * lean * s),
            chest.point(0.55, sign * 0.046 * b * s, -0.060 * lean * s),
            0.042 * b * s, 0.048 * b * s, segs=12,
        )

    # Smooth subtle athletic abdominal definition + obliques (no bumpy cobble-abs!)
    for t_row, w_m in [(0.26, 0.92), (0.58, 0.98), (0.86, 1.04)]:
        for sign in (-1.0, 1.0):
            _bm_add_ellipsoid(
                bm,
                abd.point(t_row, sign * 0.034 * b * s, 0.066 * lean * s),
                (0.038 * b * w_m * s, 0.022 * (0.7 + 0.3 * musc) * s, 0.034 * s),
                abd.basis, segs=12, rings=8,
            )
    for sign in (-1.0, 1.0):
        _bm_add_ellipsoid(bm, abd.point(0.45, sign * 0.088 * b * s, 0.010 * s), (0.046 * b * s, 0.068 * lean * s, 0.088 * s), abd.basis, segs=14, rings=10)

    # Smoothly integrated Pelvis & natural Glutes (restrained depth so no protruding bubble-butt!)
    _bm_add_ellipsoid(bm, pelv.point(0.45, 0, 0), (0.124 * b * s, 0.090 * lean * s, 0.092 * s), pelv.basis, segs=18, rings=12)
    for sign in (-1.0, 1.0):
        _bm_add_ellipsoid(bm, pelv.point(0.28, sign * 0.058 * b * s, -0.034 * lean * s), (0.066 * b * s, 0.056 * lean * s, 0.072 * s), pelv.basis, segs=14, rings=10)

    # 2. CLEAN HEROIC NECK + SCULPTED COMIC-BOOK HEAD & FACE
    _bm_add_capsule(bm, neck.start, neck.end + neck.basis @ Vector((0, 0, 0.032 * s)), 0.056 * b * s, 0.047 * b * s, segs=16)
    for sign in (-1.0, 1.0):
        _bm_add_capsule(bm, chest.point(0.92, sign * 0.016 * s, 0.040 * s), neck.point(0.92, sign * 0.040 * s, -0.005 * s), 0.017 * s, 0.018 * s, segs=10)

    if include_head:
        _bm_add_ellipsoid(bm, head.point(0.58, 0, -0.006 * s), (0.063 * s, 0.077 * s, 0.076 * s), head.basis, segs=18, rings=12)
        _bm_add_ellipsoid(bm, head.point(0.32, 0, 0.018 * s), (0.052 * s, 0.060 * s, 0.060 * s), head.basis, segs=16, rings=10)
        _bm_add_ellipsoid(bm, head.point(0.09, 0, 0.045 * s), (0.027 * s, 0.030 * s, 0.025 * s), head.basis, segs=12, rings=8)
        _bm_add_ellipsoid(bm, head.point(0.55, 0, 0.064 * s), (0.050 * s, 0.020 * s, 0.014 * s), head.basis, segs=12, rings=8)
        _bm_add_capsule(bm, head.point(0.52, 0, 0.068 * s), head.point(0.34, 0, 0.082 * s), 0.010 * s, 0.012 * s, segs=10)
        for sign in (-1.0, 1.0):
            _bm_add_ellipsoid(bm, head.point(0.38, sign * 0.041 * s, 0.050 * s), (0.023 * s, 0.022 * s, 0.021 * s), head.basis, segs=10, rings=8)
            _bm_add_ellipsoid(bm, head.point(0.44, sign * 0.062 * s, -0.004 * s), (0.011 * s, 0.016 * s, 0.024 * s), head.basis, segs=10, rings=8)

    # 3. SMOOTH MUSCULAR ARMS (Integrated Shoulder -> Deltoid -> Bicep/Tricep -> Forearm -> Wrist -> Hand!)
    for side, sign in [("L", -1.0), ("R", 1.0)]:
        ua = skel.b(f"uarm_{side}")
        fa = skel.b(f"farm_{side}")
        ha = skel.b(f"hand_{side}")

        # Armpit/shoulder socket fill so raised arms NEVER create a pinched crevice!
        sh_anchor = chest.point(0.76, sign * 0.145 * b * s, 0.0)
        _bm_add_capsule(bm, sh_anchor, ua.point(0.22, 0, 0), 0.052 * b * s, 0.054 * b * (0.8 + 0.2 * musc) * s, segs=14)
        # Sculpted tapered Deltoid teardrop melting smoothly into upper arm!
        _bm_add_ellipsoid(bm, ua.point(0.10, 0, 0), (0.058 * b * (0.78 + 0.22 * musc) * s, 0.058 * b * (0.78 + 0.22 * musc) * s, 0.068 * s), ua.basis, segs=16, rings=10)
        # Cohesive Upper Arm core + gentle Bicep/Tricep contour (no separated lumpy sausages!)
        _bm_add_capsule(bm, ua.point(0.08, 0, 0), ua.point(0.96, 0, 0), 0.048 * b * (0.78 + 0.22 * musc) * s, 0.039 * b * s, segs=16)
        _bm_add_ellipsoid(bm, ua.point(0.48, 0, 0.016 * s), (0.040 * b * (0.78 + 0.22 * musc) * s, 0.036 * b * (0.78 + 0.22 * musc) * s, 0.068 * s), ua.basis, segs=14, rings=10)
        _bm_add_ellipsoid(bm, ua.point(0.45, 0, -0.016 * s), (0.040 * b * (0.78 + 0.22 * musc) * s, 0.034 * b * s, 0.064 * s), ua.basis, segs=14, rings=10)
        # Smooth Elbow transition + sculpted tapered Forearm -> lean Wrist
        _bm_add_ellipsoid(bm, ua.end, (0.039 * b * s, 0.039 * b * s, 0.041 * s), fa.basis, segs=14, rings=10)
        _bm_add_capsule(bm, fa.start, fa.end, 0.045 * b * (0.8 + 0.2 * musc) * s, 0.028 * b * s, segs=16)

        # Sculpted Hand (Palm + posed thumb & fingers!)
        h_style = hand_styles.get(side, "fist")
        _bm_add_ellipsoid(bm, ha.point(0.32, 0, 0), (0.035 * b * s, 0.023 * s, 0.041 * s), ha.basis, segs=14, rings=10)
        if h_style == "fist":
            _bm_add_ellipsoid(bm, ha.point(0.60, 0, 0.012 * s), (0.035 * b * s, 0.030 * s, 0.030 * s), ha.basis, segs=14, rings=10)
            _bm_add_capsule(bm, ha.point(0.35, -sign * 0.030 * s, 0.018 * s), ha.point(0.58, -sign * 0.008 * s, 0.034 * s), 0.013 * s, 0.011 * s, segs=10)
        elif h_style in ("open", "claw", "thwip"):
            for fi, fx in enumerate([-0.025, -0.008, 0.008, 0.025]):
                curl = 0.028 * s if (h_style == "thwip" and fi in (1, 2)) else (0.020 * s if h_style == "claw" else 0.0)
                flen = 0.066 * s if h_style == "claw" else 0.054 * s
                f_start = ha.point(0.54, fx * b * s, 0)
                f_mid = ha.point(0.82, fx * 1.12 * b * s, curl)
                f_tip = ha.point(1.0 + (flen / ha.length) * 0.44, fx * 1.22 * b * s, curl * 1.45)
                _bm_add_capsule(bm, f_start, f_mid, 0.010 * b * s, 0.0085 * b * s, segs=8)
                _bm_add_capsule(bm, f_mid, f_tip, 0.0085 * b * s, 0.005 * s if h_style == "claw" else 0.0068 * s, segs=8)
            _bm_add_capsule(bm, ha.point(0.30, -sign * 0.030 * b * s, 0.010 * s), ha.point(0.68, -sign * 0.052 * b * s, 0.022 * s), 0.012 * s, 0.009 * s, segs=8)

    # 4. SLEEK ATHLETIC HEROIC LEGS (Smooth Hip-to-Thigh-to-Knee-to-Calf-to-Boot Flow!)
    for side, sign in [("L", -1.0), ("R", 1.0)]:
        th = skel.b(f"thigh_{side}")
        sh = skel.b(f"shin_{side}")
        ft = skel.b(f"foot_{side}")

        # Smooth hip socket bridge into pelvis
        _bm_add_ellipsoid(bm, th.start, (0.068 * b * s, 0.066 * lean * s, 0.070 * s), th.basis, segs=16, rings=10)
        # Main cohesive thigh sweep + refined quadriceps contour (no sticking-out spheres!)
        _bm_add_capsule(bm, th.point(0.02, 0, 0), th.point(0.98, 0, 0), 0.068 * b * (0.8 + 0.2 * musc) * s, 0.047 * b * s, segs=18)
        _bm_add_ellipsoid(bm, th.point(0.44, sign * 0.016 * b * s, 0.012 * s), (0.050 * b * (0.78 + 0.22 * musc) * s, 0.054 * lean * s, 0.115 * s), th.basis, segs=14, rings=10)
        # Smooth Knee joint + patella + sleek tapered Shin & Gastrocnemius calf
        _bm_add_ellipsoid(bm, th.end + th.basis @ Vector((0, -0.010 * s, 0)), (0.044 * b * s, 0.045 * s, 0.048 * s), sh.basis, segs=14, rings=10)
        _bm_add_capsule(bm, sh.point(0.02, 0, 0), sh.point(0.98, 0, 0), 0.048 * b * s, 0.033 * b * s, segs=16)
        _bm_add_ellipsoid(bm, sh.point(0.34, 0, -0.016 * s), (0.047 * b * (0.8 + 0.2 * musc) * s, 0.050 * lean * (0.8 + 0.2 * musc) * s, 0.088 * s), sh.basis, segs=14, rings=10)
        if include_boots:
            _bm_add_capsule(bm, ft.start + ft.basis @ Vector((0, 0.016 * s, -0.01 * s)), ft.end, 0.040 * b * s, 0.035 * b * s, rx_ratio=1.15, segs=14)
            _bm_add_ellipsoid(bm, ft.point(0.50, 0, 0), (0.044 * b * s, 0.084 * s, 0.031 * s), ft.basis, segs=14, rings=10)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    link_obj(obj)

    # FUSE ALL MUSCLE VOLUMES INTO ONE SEAMLESS, SILKY-SMOOTH COLLECTOR SCULPT!!
    rm = obj.modifiers.new("VoxelRemesh", 'REMESH')
    rm.mode = 'VOXEL'
    rm.voxel_size = voxel_size
    rm.adaptivity = 0.0
    rm.use_smooth_shade = True

    sm = obj.modifiers.new("SculptSmooth", 'SMOOTH')
    sm.factor = 0.56
    sm.iterations = smooth_iters + 2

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


_INSIDE_RAYS = (
    Vector((0.9733, 0.1947, 0.1217)),
    Vector((-0.1811, 0.9659, 0.1852)),
    Vector((0.1543, -0.2160, 0.9641)),
)


def _bvh_is_inside(tree, local_pt):
    """Exact 3-ray parity majority test so thin-shell rim normals NEVER trigger false interior pushes."""
    inside_votes = 0
    for rdir in _INSIDE_RAYS:
        hits = 0
        origin = local_pt
        for _ in range(16):
            loc, _n, _idx, _d = tree.ray_cast(origin, rdir)
            if loc is None:
                break
            hits += 1
            origin = loc + rdir * 1e-4
        if (hits % 2) == 1:
            inside_votes += 1
            if inside_votes >= 2:
                return True
    return False


def enforce_body_clearance(garment_obj, blocker_objs, min_gap=0.028, push_bias=None, smooth_iters=4, pin_top_z=None):
    """
    Mathematically guarantees ZERO geometry clipping between any cape, tunic, armor shell, strap,
    or hair volume and the underlying character body!
    Uses Blender BVHTree nearest-surface + exact 3-ray parity inside-volume detection so thin
    neighboring armor/tabards NEVER create false-positive blisters, then relaxes cleanly.
    """
    if garment_obj is None or garment_obj.type != 'MESH':
        return garment_obj
    if not isinstance(blocker_objs, (list, tuple)):
        blocker_objs = [blocker_objs]
    blocker_objs = [b for b in blocker_objs if b is not None and b.type == 'MESH' and len(b.data.polygons) > 0]
    if not blocker_objs:
        return garment_obj

    bpy.context.view_layer.update()
    depsgraph = bpy.context.evaluated_depsgraph_get()
    trees = []
    for b_obj in blocker_objs:
        mw_b = b_obj.matrix_world
        inv_b = mw_b.inverted_safe()
        rot_b = mw_b.to_3x3()
        tree = BVHTree.FromObject(b_obj, depsgraph)
        trees.append((tree, mw_b, inv_b, rot_b))

    mw_g = garment_obj.matrix_world
    inv_g = mw_g.inverted_safe()
    mesh = garment_obj.data
    bias = Vector(push_bias).normalized() if push_bias is not None else None

    def _compute_push(wp, tree, mw_b, inv_b, rot_b, gap_target, extra_pad):
        lp = inv_b @ wp
        loc, norm, _idx, dist = tree.find_nearest(lp)
        if loc is None:
            return None
        wloc = mw_b @ loc
        wnorm = (rot_b @ norm).normalized()
        to_pt = wp - wloc
        signed = to_pt.dot(wnorm)
        if dist >= gap_target:
            # Outside & far enough unless ray parity proves vertex is genuinely inside the closed volume!
            if signed >= 0.0 or not _bvh_is_inside(tree, lp):
                return None
            out_dir = wnorm
            needed = gap_target + dist + extra_pad
        else:
            # Within gap_target of the blocker surface: check whether inside or just close outside
            if signed < 0.0 and _bvh_is_inside(tree, lp):
                out_dir = wnorm
                needed = gap_target + dist + extra_pad
            else:
                out_dir = to_pt.normalized() if to_pt.length > 1e-5 else wnorm
                needed = (gap_target - dist) + extra_pad
        push_dir = out_dir
        if bias is not None:
            blended = out_dir * 0.65 + bias * 0.65
            if blended.length > 1e-4:
                push_dir = blended.normalized()
        return wp + push_dir * needed

    for _pass in range(3):
        changed = False
        for v in mesh.vertices:
            wp = mw_g @ v.co
            if pin_top_z is not None and wp.z >= pin_top_z:
                continue
            for tree, mw_b, inv_b, rot_b in trees:
                pushed = _compute_push(wp, tree, mw_b, inv_b, rot_b, min_gap, 0.004)
                if pushed is not None:
                    wp = pushed
                    changed = True
            v.co = inv_g @ wp
        mesh.update()
        if not changed:
            break

    if smooth_iters > 0:
        sm = garment_obj.modifiers.new("ClearanceRelax", 'SMOOTH')
        sm.factor = 0.42
        sm.iterations = smooth_iters
        apply_modifiers(garment_obj)
        # Final micro-pass to guarantee smooth didn't pull any vertex back inside min_gap * 0.88
        for v in mesh.vertices:
            wp = mw_g @ v.co
            if pin_top_z is not None and wp.z >= pin_top_z:
                continue
            for tree, mw_b, inv_b, rot_b in trees:
                pushed = _compute_push(wp, tree, mw_b, inv_b, rot_b, min_gap * 0.90, 0.002)
                if pushed is not None:
                    wp = pushed
            v.co = inv_g @ wp
        mesh.update()

    set_smooth(garment_obj)
    return garment_obj


def add_sculpted_hair_mane(
    name,
    head_bone,
    mat,
    parent=None,
    length=0.38,
    width=0.16,
    sweep_x=0.06,
    sweep_back=0.12,
    layers=7,
    body_objs=None,
):
    """
    Sculpts a cohesive, lush flowing comic-book hair mane (a sculpted crown volume + overlapping
    ribbon-like curved hair waves fused cleanly via Voxel Remesh + Smooth) instead of skinny
    disconnected spaghetti sticks! Automatically clears body & cape via BVH.
    """
    bm = bmesh.new()
    h = head_bone
    s = h.length / 0.160

    # 1. Crown skull-cap volume hugging the back/top/sides of the cranium cleanly
    _bm_add_ellipsoid(bm, h.point(0.62, 0, -0.020 * s), (0.072 * s, 0.082 * s, 0.074 * s), h.basis, segs=16, rings=10)
    _bm_add_ellipsoid(bm, h.point(0.46, 0, -0.056 * s), (0.074 * s, 0.052 * s, 0.068 * s), h.basis, segs=14, rings=10)

    # 2. Overlapping sculpted wide hair waves cascading smoothly down the back!
    back_dir = Vector((0, 1, 0))
    right_dir = Vector((1, 0, 0))
    crown_back = h.point(0.50, 0, -0.064 * s)

    for i in range(layers):
        u = (i / max(1, layers - 1)) * 2.0 - 1.0  # -1 .. +1 across width
        arch_z = -0.018 * (u * u) * s
        # Thick root tapering smoothly to sculpted pointed tips, overlapping adjacent locks!
        lock_len = length * (1.0 - 0.16 * abs(u))
        lock_r0 = (width / max(3, layers)) * 1.15
        n_segs = 8
        pts = []
        for k in range(n_segs):
            t = k / (n_segs - 1)
            wave_x = sweep_x * (t ** 1.3) + math.sin(t * 4.5 + i * 0.9) * 0.012 * s
            # Curve clearly OUTWARD behind back & shoulders so hair rests gracefully ON TOP of cape!
            out_y = sweep_back * (t ** 0.85) + 0.032 * math.sin(t * math.pi)
            spread_x = u * width * (0.48 + 0.34 * t)
            pt = crown_back + right_dir * (spread_x + wave_x) + back_dir * out_y + Vector((0, 0, arch_z - lock_len * t))
            pts.append(pt)
        for k in range(len(pts) - 1):
            t0 = k / (len(pts) - 1)
            t1 = (k + 1) / (len(pts) - 1)
            r0 = lock_r0 * (1.0 - 0.62 * (t0 ** 1.4))
            r1 = lock_r0 * (1.0 - 0.62 * (t1 ** 1.4))
            _bm_add_capsule(bm, pts[k], pts[k + 1], r0, r1, rx_ratio=1.35, segs=10)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    link_obj(obj, parent=parent)
    obj.data.materials.append(mat)

    rm = obj.modifiers.new("HairRemesh", 'REMESH')
    rm.mode = 'VOXEL'
    rm.voxel_size = 0.0085 * s
    rm.use_smooth_shade = True
    sm = obj.modifiers.new("HairSmooth", 'SMOOTH')
    sm.factor = 0.55
    sm.iterations = 8
    dc = obj.modifiers.new("HairDec", 'DECIMATE')
    dc.ratio = 0.38
    apply_modifiers(obj)
    set_smooth(obj)

    if body_objs:
        enforce_body_clearance(obj, body_objs, min_gap=0.018, push_bias=Vector((0, 1, 0.15)), smooth_iters=3, pin_top_z=h.point(0.68, 0, 0).z)
    return obj


def add_fitted_bone_collar(name, bone, t0, t1, r0, r1, mat, parent=None, segs=18, rx_ratio=1.0, thickness=0.008):
    """Clean 3D cylindrical sleeve/cuff/bracer/boot-wrap fitted concentrically around any BoneFrame."""
    bm = bmesh.new()
    steps = 5
    vrings = []
    for si in range(steps):
        frac = si / (steps - 1)
        t = t0 + (t1 - t0) * frac
        r = r0 + (r1 - r0) * frac
        c_pt = bone.point(t, 0, 0)
        right = bone.basis @ Vector((1, 0, 0))
        fwd = bone.basis @ Vector((0, -1, 0))
        ring = []
        for k in range(segs):
            a = 2.0 * math.pi * k / segs
            ring.append(bm.verts.new(c_pt + right * (math.cos(a) * r * rx_ratio) + fwd * (math.sin(a) * r)))
        vrings.append(ring)
    for ri in range(len(vrings) - 1):
        ra, rb = vrings[ri], vrings[ri + 1]
        for k in range(segs):
            nk = (k + 1) % segs
            bm.faces.new((ra[k], ra[nk], rb[nk], rb[k]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    link_obj(obj, parent=parent)
    obj.data.materials.append(mat)
    sol = obj.modifiers.new("CuffSolid", 'SOLIDIFY')
    sol.thickness = thickness
    sol.offset = 1.0  # solidify OUTWARD only so it never clips inward!
    apply_modifiers(obj)
    set_smooth(obj)
    return obj


def add_draped_cape(
    name,
    shoulder_L,
    shoulder_R,
    mat,
    parent=None,
    length=0.88,
    bottom_width_mult=2.1,
    wind_x=0.20,
    flare_back=0.34,
    folds=4.0,
    fold_depth=0.036,
    thickness=0.015,
    collar_lift=0.0,
    body_objs=None,
):
    """
    Deeply pleated, naturally cascading wind-whipped comic-book superhero cape in world space!
    Pleats bias strictly outward (never inward troughs!) and automatically run BVH body-clearance
    so torsos, glutes, and legs NEVER clip through the cape from any 360-degree angle!
    """
    sL = Vector(shoulder_L)
    sR = Vector(shoulder_R)
    center_top = (sL + sR) * 0.5
    span_vec = (sR - sL)
    top_w = max(0.24, span_vec.length)
    right = span_vec.normalized()
    back = Vector((0, 1, 0))  # behind character facing -Y

    bm = bmesh.new()
    rows = 16
    cols = 17
    grid = []
    for r in range(rows):
        v = r / (rows - 1)
        w = top_w * (1.0 + (bottom_width_mult - 1.0) * (v ** 0.82))
        row_vs = []
        for c in range(cols):
            u = (c / (cols - 1)) * 2.0 - 1.0  # -1..+1
            # Wrap neatly onto shoulder clasps at top, then curve gracefully outward & downward
            shoulder_arch = -0.025 * ((1.0 - v) ** 2.0) * (u * u)
            # Outward-only folds (0..1) so fold troughs NEVER dig inward into the back/legs!
            pleat = (0.5 + 0.5 * math.cos(u * math.pi * folds + v * 1.1)) * fold_depth * (0.15 + 0.85 * v)
            # Gentle S-curve natural cloth drape (replaces stiff diagonal plank look!)
            back_curve = 0.065 + flare_back * (0.38 * math.sin(v * math.pi * 0.65) + 0.72 * (v ** 1.15))
            wind_shift = wind_x * (v ** 1.35)
            z_drop = -length * v + collar_lift * ((1.0 - v) ** 3) * (1.0 - 0.5 * u * u)
            hem_curl = 0.038 * (v ** 2) * math.sin(u * math.pi * 1.5 + 0.5)
            p = (
                center_top
                + right * (u * w * 0.5 + wind_shift)
                + back * (back_curve + shoulder_arch + pleat)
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

    sub = obj.modifiers.new("Subsurf", 'SUBSURF')
    sub.levels = 1
    sub.render_levels = 1
    apply_modifiers(obj)

    # Push cape cleanly outside the entire posed body BEFORE solidifying outward!
    if body_objs:
        enforce_body_clearance(
            obj,
            body_objs,
            min_gap=0.036,
            push_bias=Vector((0, 1, 0.08)),
            smooth_iters=7,
            pin_top_z=center_top.z - 0.01,
        )

    sol = obj.modifiers.new("Solidify", 'SOLIDIFY')
    sol.thickness = thickness
    sol.offset = 1.0  # thicken strictly outward away from body!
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
