"""
HERO-TABLETOP — Unified Blender Studio Character Engine (Blender 5.2.1)

Replaces the old procedural spindle-and-voxel anatomy with official CC0 Blender Studio
quad-topology human base meshes (`GEO-body_male_realistic`), featuring:
  - 5 approved Studio base body archetypes (athletic, agile, heroic, stocky, brute)
  - Native Blender Bone-Heat Automatic Weights + Dual-Quaternion volume preservation
  - True 5-fingered hand posing (fist, grip, claw, thwip, open) via Studio finger face sets
  - Clean anatomical facial expressions (stern, scowl, roar with inset teeth, Titan chin)
  - Conformed clothing/boot/glove/shorts/armor/cowl shells extracted directly from the
    Studio body quads & rigged with identical Bone-Heat weights (ZERO clipping!)
  - Vectorized NumPy 1024x1024 UV texture painting (razor-sharp comic costumes, webs,
    stars, stripes, spider emblems, brows, lips — ZERO jagged vertex-color triangles!)
    + automatic Mobile WebGL2 vertex-color + BVH AO baking!
"""

import math
import os
import struct
import tempfile
import zlib
import bpy
import bmesh
import numpy as np
from mathutils import Euler, Matrix, Vector
from mathutils.bvhtree import BVHTree


def _write_png_rgb(filepath, rgb_float01):
    """Write a 100% spec-compliant 8-bit RGB PNG directly from a (H, W, 3) float32 [0..1] array
    (flipping vertical axis from UV bottom-up to PNG top-down) using Python stdlib zlib+struct."""
    h, w, _ = rgb_float01.shape
    u8 = np.clip(np.round(rgb_float01 * 255.0), 0, 255).astype(np.uint8)
    u8 = np.flipud(u8)  # Blender UV v=0 is bottom; PNG row 0 is top!
    # Prefix each scanline with PNG filter byte 0 (None)
    raw = np.concatenate([np.zeros((h, 1), dtype=np.uint8), u8.reshape(h, w * 3)], axis=1).tobytes()
    comp = zlib.compress(raw, level=6)

    def _chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    with open(filepath, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n")
        f.write(_chunk(b"IHDR", ihdr))
        f.write(_chunk(b"IDAT", comp))
        f.write(_chunk(b"IEND", b""))

from sculpt_core import (
    apply_modifiers,
    clear_scene,
    export_hero_dual,
    ground_scene_objects,
    hex_to_srgb,
    link_obj,
    make_pbr_mat,
    set_smooth,
    srgb_to_lin,
)

BUNDLE_BLEND = os.path.abspath(
    os.path.join(
        os.path.dirname(__file__),
        "base_meshes",
        "human-base-meshes-bundle-v1.4.1",
        "human_base_meshes_bundle.blend",
    )
)

# ---------------------------------------------------------------------------
# Approved Studio Base Body Archetypes (verified in base_body_variants_review.md)
# ---------------------------------------------------------------------------
ARCHETYPE_SPECS = {
    "athletic": {
        "height_scale": 1.00,
        "bones": {},
        "clav_dx": 0.0,
        "trap_boost": 0.0,
        "jaw_boost": 0.0,
    },
    "agile": {
        "height_scale": 1.00,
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
    "heroic": {
        "height_scale": 1.05,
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
    "stocky": {
        "height_scale": 0.92,
        "bones": {
            "pelvis":   (1.04, 0.96, 1.02),
            "spine":    (1.03, 0.96, 1.02),
            "chest":    (1.16, 0.98, 1.08),
            "neck":     (1.14, 0.94, 1.12),
            "head":     (1.02, 1.00, 1.02),
            "clavicle": (1.14, 1.06, 1.12),
            "uarm":     (1.22, 0.96, 1.22),
            "farm":     (1.22, 0.96, 1.22),
            "hand":     (1.12, 1.12, 1.12),
            "thigh":    (1.14, 0.94, 1.14),
            "shin":     (1.12, 0.94, 1.12),
            "foot":     (1.06, 1.04, 1.06),
        },
        "clav_dx": 0.010,
        "trap_boost": 0.010,
        "jaw_boost": 0.006,
    },
    "brute": {
        "height_scale": 1.18,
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
    "female_heroic": {
        "gender": "female",
        "height_scale": 1.01,
        "bones": {
            "pelvis":   (1.00, 1.00, 1.00),
            "spine":    (0.95, 1.02, 0.96),
            "chest":    (1.03, 1.02, 1.03),
            "neck":     (0.96, 1.03, 0.96),
            "head":     (0.96, 0.96, 0.96),
            "clavicle": (1.02, 1.00, 1.00),
            "uarm":     (1.00, 1.02, 1.00),
            "farm":     (0.98, 1.02, 0.98),
            "hand":     (0.98, 0.98, 0.98),
            "thigh":    (1.02, 1.04, 1.02),
            "shin":     (1.00, 1.04, 1.00),
            "foot":     (0.98, 0.98, 0.98),
        },
        "clav_dx": 0.002,
        "trap_boost": 0.0,
        "jaw_boost": 0.0,
    },
    "female_agile": {
        "gender": "female",
        "height_scale": 0.99,
        "bones": {
            "pelvis":   (0.96, 1.00, 0.96),
            "spine":    (0.92, 1.04, 0.93),
            "chest":    (0.98, 1.02, 0.98),
            "neck":     (0.94, 1.04, 0.94),
            "head":     (0.96, 0.96, 0.96),
            "clavicle": (0.99, 1.00, 0.98),
            "uarm":     (0.95, 1.03, 0.95),
            "farm":     (0.94, 1.03, 0.94),
            "hand":     (0.97, 0.97, 0.97),
            "thigh":    (0.97, 1.05, 0.98),
            "shin":     (0.96, 1.05, 0.97),
            "foot":     (0.97, 0.98, 0.97),
        },
        "clav_dx": 0.0,
        "trap_boost": 0.0,
        "jaw_boost": 0.0,
    },
}

# Exact Measured Rest Landmarks of GEO-body_male_realistic (centered X=0, soles Z=0)
REST_JOINTS = {
    "pelvis_h": Vector((0.000, -0.015, 0.835)),
    "pelvis_t": Vector((0.000, -0.018, 0.960)),
    "spine_t":  Vector((0.000, -0.020, 1.125)),
    "chest_t":  Vector((0.000, -0.012, 1.385)),
    "neck_t":   Vector((0.000, -0.025, 1.485)),
    "head_t":   Vector((0.000, -0.035, 1.690)),
    "clav_h_L": Vector((0.038, -0.020, 1.345)),
    "sh_L":     Vector((0.162,  0.005, 1.322)),
    "el_L":     Vector((0.294,  0.000, 1.096)),
    "wr_L":     Vector((0.376, -0.064, 0.887)),
    "hand_t_L": Vector((0.415, -0.106, 0.798)),
    "hip_L":    Vector((0.095, -0.018, 0.815)),
    "knee_L":   Vector((0.139,  0.017, 0.453)),
    "ankle_L":  Vector((0.172,  0.059, 0.070)),
    "foot_t_L": Vector((0.214, -0.088, 0.018)),
}

# Exact Measured Rest Landmarks of GEO-body_female_realistic (centered X=0, soles Z=0, H=1.6417)
REST_JOINTS_FEMALE = {
    "pelvis_h": Vector((0.000, -0.014, 0.815)),
    "pelvis_t": Vector((0.000, -0.027, 0.947)),
    "spine_t":  Vector((0.000, -0.036, 1.060)),
    "chest_t":  Vector((0.000, -0.012, 1.365)),
    "neck_t":   Vector((0.000, -0.024, 1.448)),
    "head_t":   Vector((0.000, -0.034, 1.642)),
    "clav_h_L": Vector((0.032, -0.012, 1.318)),
    "sh_L":     Vector((0.134,  0.009, 1.296)),
    "el_L":     Vector((0.237,  0.028, 1.063)),
    "wr_L":     Vector((0.343, -0.025, 0.864)),
    "hand_t_L": Vector((0.412, -0.090, 0.735)),
    "hip_L":    Vector((0.095, -0.005, 0.797)),
    "knee_L":   Vector((0.108,  0.006, 0.452)),
    "ankle_L":  Vector((0.121,  0.043, 0.076)),
    "foot_t_L": Vector((0.141, -0.133, 0.014)),
}

# Exact Studio Finger Face Sets (proximal -> mid -> distal -> nail)
FINGER_SETS = {
    "L": {
        "palm":   9,
        "thumb":  [80, 81, 82, 83],
        "index":  [76, 77, 78, 79],
        "middle": [72, 73, 74, 75],
        "ring":   [68, 69, 70, 71],
        "pinky":  [64, 65, 66, 67],
    },
    "R": {
        "palm":   10,
        "thumb":  [84, 85, 86, 87],
        "index":  [88, 89, 90, 91],
        "middle": [92, 93, 94, 95],
        "ring":   [96, 97, 98, 99],
        "pinky":  [100, 101, 102, 103],
    },
}

# Face Set ID groups for easy semantic painting & shell extraction
FS_HEAD_ALL = {17, 22, 2, 3, 4, 5, 7, 8}
FS_FACE_ONLY = {17, 22, 2, 3, 7, 8}
FS_EARS = {4, 5}
FS_EYELIDS = {2, 3}
FS_NOSE = {7}
FS_LIPS = {8}
FS_JAW = {22}
FS_CHEST = {1}
FS_ABS = {19}
FS_PELVIS = {18}
FS_UARM_L, FS_UARM_R = 21, 20
FS_FARM_L, FS_FARM_R = 12, 11
FS_HAND_L_ALL = {9} | set(sum(list(FINGER_SETS["L"].values())[1:], []))
FS_HAND_R_ALL = {10} | set(sum(list(FINGER_SETS["R"].values())[1:], []))
FS_THIGH_L, FS_THIGH_R = 24, 23
FS_SHIN_L, FS_SHIN_R = 15, 16
FS_FOOT_L_BASE, FS_FOOT_R_BASE = 14, 13
FS_TOES_R = set(range(26, 46))
FS_TOES_L = {25} | set(range(46, 64))
FS_TOES_ALL = FS_TOES_L | FS_TOES_R
FS_FEET_ALL = {13, 14} | FS_TOES_ALL

# Module-level UV rasterizer cache so building multiple heroes in one run is instant!
_UV_MAP_CACHE = {}


def _mirror_x(v):
    return Vector((-v.x, v.y, v.z))


def hex_rgb01(h):
    r, g, b = hex_to_srgb(h)
    return np.array([r, g, b], dtype=np.float32)


def _create_armature(name="StudioHeroRig", gender="male"):
    arm_data = bpy.data.armatures.new(name)
    arm_obj = bpy.data.objects.new(name, arm_data)
    bpy.context.scene.collection.objects.link(arm_obj)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode='EDIT')

    eb = arm_data.edit_bones
    J = REST_JOINTS_FEMALE if gender == "female" else REST_JOINTS

    def add_bone(bname, head, tail, parent=None, connect=False):
        b = eb.new(bname)
        b.head = head.copy()
        b.tail = tail.copy()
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

    for b in (pelvis, spine, chest, neck, head):
        b.align_roll(Vector((0.0, 1.0, 0.0)))

    for side, sgn in (("L", 1.0), ("R", -1.0)):
        pt = (lambda v: v.copy()) if sgn > 0 else _mirror_x
        clav = add_bone(f"clavicle.{side}", pt(J["clav_h_L"]), pt(J["sh_L"]), chest, connect=False)
        uarm = add_bone(f"uarm.{side}",     pt(J["sh_L"]),     pt(J["el_L"]), clav,  connect=True)
        farm = add_bone(f"farm.{side}",     pt(J["el_L"]),     pt(J["wr_L"]), uarm,  connect=True)
        hand = add_bone(f"hand.{side}",     pt(J["wr_L"]),     pt(J["hand_t_L"]), farm, connect=True)
        # Sibling swing-only deltoid helper bone connected to clavicle.tail (absorbs 100% swing + 22% twist -> ZERO shoulder pinch!)
        udelt = add_bone(f"uarm_deltoid.{side}", pt(J["sh_L"]), pt(J["sh_L"]).lerp(pt(J["el_L"]), 0.48), clav, connect=True)
        udelt.use_deform = False  # Enabled right after ARMATURE_AUTO inside _sharpen_arm_weights!
        for b in (clav, uarm, udelt, farm, hand):
            b.align_roll(Vector((0.0, 1.0, 0.0)))

        thigh = add_bone(f"thigh.{side}", pt(J["hip_L"]),   pt(J["knee_L"]),  pelvis, connect=False)
        shin  = add_bone(f"shin.{side}",  pt(J["knee_L"]),  pt(J["ankle_L"]), thigh,  connect=True)
        foot  = add_bone(f"foot.{side}",  pt(J["ankle_L"]), pt(J["foot_t_L"]), shin,  connect=True)
        for b in (thigh, shin):
            b.align_roll(Vector((0.0, 1.0, 0.0)))
        foot.align_roll(Vector((0.0, 0.0, 1.0)))

    bpy.ops.object.mode_set(mode='OBJECT')
    return arm_obj


def _rasterize_rest_uv_maps(body, rest_coords, poly_fs, res=1024, cache_key="male"):
    """Vectorized NumPy UV rasterizer: maps every pixel of a res x res UV image to its exact
    rest-pose 3D coordinates (X, Y, Z), surface normal NY, face-set ID FS, and coverage mask!"""
    ckey = (cache_key, res)
    if ckey in _UV_MAP_CACHE:
        return _UV_MAP_CACHE[ckey]

    me = body.data
    uv_data = me.uv_layers.active.data

    # Compute rest vertex normals cleanly
    bm = bmesh.new()
    bm.from_mesh(me)
    for v, rc in zip(bm.verts, rest_coords):
        v.co = rc.copy()
    bm.normal_update()
    rest_norms = [v.normal.copy() for v in bm.verts]
    bm.free()

    # Build triangle arrays
    tri_uvs = []
    tri_pos = []
    tri_ny = []
    tri_fs = []
    for pi, poly in enumerate(me.polygons):
        loops = list(poly.loop_indices)
        fs = int(poly_fs[pi])
        for k in range(1, len(loops) - 1):
            l0, l1, l2 = loops[0], loops[k], loops[k + 1]
            v0 = me.loops[l0].vertex_index
            v1 = me.loops[l1].vertex_index
            v2 = me.loops[l2].vertex_index
            u0, u1, u2 = uv_data[l0].uv, uv_data[l1].uv, uv_data[l2].uv
            tri_uvs.append(((u0.x, u0.y), (u1.x, u1.y), (u2.x, u2.y)))
            p0, p1, p2 = rest_coords[v0], rest_coords[v1], rest_coords[v2]
            tri_pos.append(((p0.x, p0.y, p0.z), (p1.x, p1.y, p1.z), (p2.x, p2.y, p2.z)))
            tri_ny.append((rest_norms[v0].y, rest_norms[v1].y, rest_norms[v2].y))
            tri_fs.append(fs)

    X = np.zeros((res, res), dtype=np.float32)
    Y = np.zeros((res, res), dtype=np.float32)
    Z = np.zeros((res, res), dtype=np.float32)
    NY = np.zeros((res, res), dtype=np.float32)
    FS = np.zeros((res, res), dtype=np.int16)
    MASK = np.zeros((res, res), dtype=bool)

    for (uv0, uv1, uv2), (p0, p1, p2), (ny0, ny1, ny2), fs in zip(tri_uvs, tri_pos, tri_ny, tri_fs):
        x0, y0 = uv0[0] * res, uv0[1] * res
        x1, y1 = uv1[0] * res, uv1[1] * res
        x2, y2 = uv2[0] * res, uv2[1] * res

        min_x = max(0, int(math.floor(min(x0, x1, x2))))
        max_x = min(res - 1, int(math.ceil(max(x0, x1, x2))))
        min_y = max(0, int(math.floor(min(y0, y1, y2))))
        max_y = min(res - 1, int(math.ceil(max(y0, y1, y2))))
        if max_x < min_x or max_y < min_y:
            continue

        denom = (y1 - y2) * (x0 - x2) + (x2 - x1) * (y0 - y2)
        if abs(denom) < 1e-8:
            continue
        inv_d = 1.0 / denom

        xs = np.arange(min_x, max_x + 1, dtype=np.float32) + 0.5
        ys = np.arange(min_y, max_y + 1, dtype=np.float32) + 0.5
        gx, gy = np.meshgrid(xs, ys)

        w0 = ((y1 - y2) * (gx - x2) + (x2 - x1) * (gy - y2)) * inv_d
        w1 = ((y2 - y0) * (gx - x2) + (x0 - x2) * (gy - y2)) * inv_d
        w2 = 1.0 - w0 - w1

        eps = -1e-3
        inside = (w0 >= eps) & (w1 >= eps) & (w2 >= eps)
        if not np.any(inside):
            continue

        sub_y = slice(min_y, max_y + 1)
        sub_x = slice(min_x, max_x + 1)
        w0i = w0[inside]
        w1i = w1[inside]
        w2i = w2[inside]

        X[sub_y, sub_x][inside] = w0i * p0[0] + w1i * p1[0] + w2i * p2[0]
        Y[sub_y, sub_x][inside] = w0i * p0[1] + w1i * p1[1] + w2i * p2[1]
        Z[sub_y, sub_x][inside] = w0i * p0[2] + w1i * p1[2] + w2i * p2[2]
        NY[sub_y, sub_x][inside] = w0i * ny0 + w1i * ny1 + w2i * ny2
        FS[sub_y, sub_x][inside] = fs
        MASK[sub_y, sub_x][inside] = True

    result = (X, Y, Z, NY, FS, MASK)
    _UV_MAP_CACHE[ckey] = result
    return result


def _dilate_rgba(rgb, mask, iters=5):
    """Dilate UV islands into margin pixels so mipmapping never bleeds dark seam lines."""
    out = rgb.copy()
    filled = mask.copy()
    for _ in range(iters):
        need = ~filled
        if not np.any(need):
            break
        acc = np.zeros_like(out)
        cnt = np.zeros(filled.shape, dtype=np.float32)
        for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            sh_m = np.roll(np.roll(filled, dy, axis=0), dx, axis=1)
            sh_c = np.roll(np.roll(out, dy, axis=0), dx, axis=1)
            valid = need & sh_m
            acc[valid] += sh_c[valid]
            cnt[valid] += 1.0
        upd = need & (cnt > 0.5)
        out[upd] = acc[upd] / cnt[upd, None]
        filled[upd] = True
    return out


class StudioHero:
    """Complete rigged, UV-paintable, shell-extractable Studio superhero character."""

    def __init__(self, archetype="heroic", height_mult=1.0, hand_styles=None, expression=None, gender=None):
        clear_scene()
        self.archetype = archetype
        self.spec = ARCHETYPE_SPECS[archetype]
        self.gender = gender or self.spec.get("gender", "male")
        self.z_shift_head = -0.0435 if self.gender == "female" else 0.0
        self.height_mult = height_mult
        self.extra_objs = []       # Shells & accessories rigged to self.arm
        self.unrigged_objs = []    # Post-pose props / capes / diorama bases
        self.teeth_objs = []
        self.body_texture_rgb = None
        self.body_texture_res = 0

        # 1. Load official CC0 Blender Studio realistic male or female + eyeballs
        base_prefix = "GEO-body_female_realistic" if self.gender == "female" else "GEO-body_male_realistic"
        names = [
            base_prefix,
            f"{base_prefix}.eye.L",
            f"{base_prefix}.eye.R",
        ]
        with bpy.data.libraries.load(BUNDLE_BLEND, link=False) as (data_from, data_to):
            data_to.objects = [n for n in names if n in data_from.objects]
        loaded = []
        for o in data_to.objects:
            if o is not None:
                bpy.context.scene.collection.objects.link(o)
                loaded.append(o)

        self.body = next(o for o in loaded if ".eye." not in o.name)
        self.eye_l = next(o for o in loaded if ".eye.L" in o.name)
        self.eye_r = next(o for o in loaded if ".eye.R" in o.name)
        self.body.name = "HeroBody"
        self.eye_l.name = "HeroEye_L"
        self.eye_r.name = "HeroEye_R"

        for o in (self.body, self.eye_l, self.eye_r):
            if o.animation_data:
                o.animation_data_clear()

        # 2. Conform pure 10,582-quad base cage to Level-3 Studio sculpt via multires_base_apply!
        bpy.context.view_layer.objects.active = self.body
        self.body.select_set(True)
        for m in list(self.body.modifiers):
            if m.type == "MULTIRES":
                bpy.ops.object.multires_base_apply(modifier=m.name)
                self.body.modifiers.remove(m)
            else:
                self.body.modifiers.remove(m)

        # Clean apply transforms + recenter X=0, soles Z=0
        bpy.ops.object.select_all(action='DESELECT')
        for o in (self.body, self.eye_l, self.eye_r):
            o.select_set(True)
        bpy.context.view_layer.objects.active = self.body
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

        verts = [v.co for v in self.body.data.vertices]
        cx = sum(v.x for v in verts) / len(verts)
        minz = min(v.z for v in verts)
        shift = Vector((-cx, 0.0, -minz))
        for o in (self.body, self.eye_l, self.eye_r):
            for v in o.data.vertices:
                v.co += shift
            o.data.update()
            set_smooth(o)

        # 3. Clean deterministic UV pack into [0,1]x[0,1]
        bpy.ops.object.select_all(action='DESELECT')
        self.body.select_set(True)
        bpy.context.view_layer.objects.active = self.body
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.uv.select_all(action='SELECT')
        bpy.ops.uv.pack_islands(margin=0.008)
        bpy.ops.object.mode_set(mode='OBJECT')

        # 4. Snapshot exact rest coordinates & face-set labels BEFORE morphing/posing!
        self.rest_coords = [v.co.copy() for v in self.body.data.vertices]
        fs_attr = self.body.data.attributes.get(".sculpt_face_set")
        self.poly_fs = [int(fs_attr.data[i].value) for i in range(len(self.body.data.polygons))] if fs_attr else [0] * len(self.body.data.polygons)
        self.vert_fs = [set() for _ in range(len(self.body.data.vertices))]
        for pi, poly in enumerate(self.body.data.polygons):
            fs = self.poly_fs[pi]
            for vi in poly.vertices:
                self.vert_fs[vi].add(fs)

        # 5. Curl real 5-fingered Studio hands cleanly BEFORE armature morphing!
        if hand_styles:
            self._curl_hands(hand_styles.get("L", "open"), hand_styles.get("R", "open"))

        # 6. Apply clean facial expression (brow furrow, jaw roar, Titan chin) BEFORE armature morphing!
        if expression:
            self._apply_expression(expression)

        # 7. Create anatomical Armature + native Blender Bone-Heat Automatic Weights + DQ skinning!
        self.arm = _create_armature("StudioHeroRig", gender=self.gender)
        self._bind_bone_heat()

        # 8. Morph smoothly into approved Archetype proportions (Athletic/Agile/Heroic/Stocky/Brute)
        self._apply_archetype_proportions()

        # 9. Compute exact morphed anatomical hand frames (palm hollow, grip axis, knuckles!)
        self.hand_frames = {
            "L": self._compute_hand_frame("L"),
            "R": self._compute_hand_frame("R"),
        }

    def _curl_hands(self, left_style="open", right_style="open"):
        """Curl real Studio 5-fingered hands anatomically around exact palm-normal hinge axes!"""
        me = self.body.data

        # Build vertex sets per face set
        fs_verts = {}
        for pi, poly in enumerate(me.polygons):
            s = fs_verts.setdefault(self.poly_fs[pi], set())
            for vi in poly.vertices:
                s.add(vi)

        # Curl profiles: (mcp_deg, pip_deg, dip_deg)
        profiles = {
            "open":  {"index": (6, 8, 6),     "middle": (8, 10, 6),   "ring": (10, 12, 8),  "pinky": (12, 14, 8),  "thumb": (8, 10, 8)},
            "claw":  {"index": (26, 56, 44),  "middle": (30, 60, 46), "ring": (34, 62, 46), "pinky": (38, 60, 44), "thumb": (26, 38, 30)},
            "grip":  {"index": (76, 84, 52),  "middle": (78, 86, 54), "ring": (80, 86, 54), "pinky": (82, 84, 50), "thumb": (64, 54, 34)},
            "fist":  {"index": (90, 94, 66),  "middle": (92, 96, 68), "ring": (94, 96, 66), "pinky": (94, 92, 62), "thumb": (72, 62, 44)},
            "thwip": {"index": (4, 6, 4),     "middle": (90, 92, 64), "ring": (90, 92, 64), "pinky": (4, 6, 4),    "thumb": (58, 46, 30)},
            "point": {"index": (4, 4, 2),     "middle": (88, 90, 62), "ring": (90, 90, 62), "pinky": (90, 88, 60), "thumb": (60, 48, 32)},
        }

        for side, style in (("L", left_style), ("R", right_style)):
            if style not in profiles or style == "open":
                continue
            prof = profiles[style]
            sgn = 1.0 if side == "L" else -1.0
            palm_id = FINGER_SETS[side]["palm"]
            palm_vs = fs_verts.get(palm_id, set())

            # Measure EXACT palm-inward normal directly from Studio palm polygons!
            palm_n = Vector((0.0, 0.0, 0.0))
            for pi, poly in enumerate(me.polygons):
                if self.poly_fs[pi] == palm_id:
                    if poly.normal.x * sgn < -0.15:
                        palm_n += poly.normal
            if palm_n.length < 1e-4:
                palm_n = Vector((-sgn * 0.85, -0.03, -0.52))
            palm_n.normalize()

            # Compute exact palm center and pinky/index direction for anatomical flexion
            for fname in ("index", "middle", "ring", "pinky", "thumb"):
                f_ids = FINGER_SETS[side][fname]
                angles = prof[fname]
                # Measure finger direction from proximal -> distal segment centroid
                s0 = fs_verts.get(f_ids[0], set())
                s2 = fs_verts.get(f_ids[2], set())
                if not s0 or not s2:
                    continue
                c0 = sum((me.vertices[vi].co for vi in s0), Vector()) / len(s0)
                c2 = sum((me.vertices[vi].co for vi in s2), Vector()) / len(s2)
                f_dir = (c2 - c0).normalized()

                if fname == "thumb":
                    # Thumb opposes INWARD across the palm toward the curled middle/ring finger!
                    mid_s0 = fs_verts.get(FINGER_SETS[side]["middle"][0], set())
                    mid_c = sum((me.vertices[vi].co for vi in mid_s0), Vector()) / max(1, len(mid_s0))
                    oppose_dir = (mid_c + palm_n * 0.035 - c0).normalized()
                    axis = f_dir.cross(oppose_dir)
                    if axis.length < 1e-4:
                        axis = Vector((sgn * 0.42, 0.35, -0.84))
                    axis.normalize()
                else:
                    # Rotating +ang around f_dir.cross(palm_n) curls finger strictly INTO palm!
                    axis = f_dir.cross(palm_n)
                    if axis.length < 1e-4:
                        axis = Vector((0.0, sgn, 0.0))
                    axis.normalize()

                for ji in range(3):
                    ang = math.radians(angles[ji])
                    if abs(ang) < 1e-4:
                        continue
                    prev_vs = palm_vs if ji == 0 else fs_verts.get(f_ids[ji - 1], set())
                    cur_vs = fs_verts.get(f_ids[ji], set())
                    hinge_vs = prev_vs & cur_vs
                    if not hinge_vs:
                        continue
                    pivot = sum((me.vertices[vi].co for vi in hinge_vs), Vector()) / len(hinge_vs)
                    rot_m = Matrix.Rotation(ang, 3, axis)

                    distal_vs = set()
                    for k in range(ji, len(f_ids)):
                        distal_vs |= fs_verts.get(f_ids[k], set())
                    strict_distal = distal_vs - prev_vs

                    for vi in strict_distal:
                        p = me.vertices[vi].co
                        me.vertices[vi].co = pivot + rot_m @ (p - pivot)
                    half_rot = Matrix.Rotation(ang * 0.45, 3, axis)
                    for vi in hinge_vs:
                        p = me.vertices[vi].co
                        me.vertices[vi].co = pivot + half_rot @ (p - pivot)

        me.update()

    def _apply_expression(self, expr):
        """Clean, vivid anatomical expressions on the Studio head (true parting jaw roar, fierce brow, Titan chin!)."""
        brow_amt = float(expr.get("brow", 0.0))
        jaw_open_deg = float(expr.get("jaw_open", 0.0))
        chin_ridges = bool(expr.get("chin_ridges", False))

        me = self.body.data
        verts = me.vertices
        dz = self.z_shift_head

        # 1. Fierce brow furrow (lowers inner eyebrows & subtly advances brow ridge!)
        if brow_amt > 1e-4:
            for v in verts:
                p = v.co
                pz = p.z - dz
                if 1.560 < pz < 1.638 and p.y < -0.090:
                    wx = math.exp(-((abs(p.x) - 0.017) / 0.030) ** 2)
                    wz = math.exp(-((pz - 1.598) / 0.017) ** 2)
                    wy = max(0.0, min(1.0, (-p.y - 0.100) / 0.035))
                    w = wx * wz * wy
                    if w > 0.01:
                        p.z -= 0.0075 * brow_amt * w
                        p.y -= 0.0055 * brow_amt * w

        # 2. Clean Thanos vertical Titan chin grooves carved gently into the Studio chin!
        if chin_ridges:
            for v in verts:
                p = v.co
                pz = p.z - dz
                if 1.452 < pz < 1.494 and p.y < -0.105 and abs(p.x) < 0.046:
                    wz = math.exp(-((pz - 1.472) / 0.014) ** 2)
                    wx = math.exp(-(p.x / 0.032) ** 2)
                    wy = max(0.0, min(1.0, (-p.y - 0.112) / 0.028))
                    groove = math.cos(p.x * 460.0)
                    p.y -= 0.0028 * groove * wz * wx * wy

        # 3. TRUE Anatomical Jaw-Open Roar cleanly parting FS_LIPS (8 = lower lip/mouth) from FS_NOSE (7 = upper lip)!
        if jaw_open_deg > 1.0:
            tmj = Vector((0.0, -0.050, 1.548 + dz))
            for vi, v in enumerate(verts):
                p = v.co
                pz = p.z - dz
                vfs = self.vert_fs[vi]
                # Upper lip snarl lift (strictly FS 7, NOT FS 8)
                if (7 in vfs) and (8 not in vfs) and pz < 1.526 and p.y < -0.100:
                    snarl_w = max(0.0, min(1.0, (1.526 - pz) / 0.018)) * math.exp(-(p.x / 0.032) ** 2)
                    v.co.z += 0.0062 * min(1.8, jaw_open_deg / 16.0) * snarl_w
                    v.co.y -= 0.0038 * min(1.8, jaw_open_deg / 16.0) * snarl_w
                    continue

                # Lower lip (FS 8 without FS 7) + lower jaw/chin (FS 22 below mouth corner line)
                is_lower_lip = (8 in vfs) and (7 not in vfs)
                is_lower_jaw = (22 in vfs or 17 in vfs) and (7 not in vfs) and (1.425 < pz < 1.518) and (p.y < -0.048) and (abs(p.x) < 0.075)
                if is_lower_lip or is_lower_jaw:
                    if is_lower_lip:
                        tx = max(0.45, min(1.0, (0.044 - abs(p.x)) / 0.018))
                        w = tx
                    else:
                        tz = max(0.0, min(1.0, (1.516 - pz) / 0.016))
                        tz = tz * tz * (3.0 - 2.0 * tz)
                        ty = max(0.0, min(1.0, (-p.y - 0.048) / 0.032))
                        tx = max(0.0, min(1.0, (0.075 - abs(p.x)) / 0.025))
                        w = tz * ty * tx
                    if w > 0.01:
                        # Right-hand rule around +X rotates front (-Y) DOWNWARD (-Z), opening the jaw!
                        rm = Matrix.Rotation(math.radians(+jaw_open_deg * w), 3, 'X')
                        v.co = tmj + rm @ (p - tmj)

            # Seat clean dark inner mouth cavity + curved upper & lower teeth strictly inside the open jaw!
            self._build_roar_teeth(
                jaw_open_deg,
                fang_scale=float(expr.get("fang_scale", 1.0)),
                teeth_hex=expr.get("teeth_hex", "#f1efe6"),
                maw_hex=expr.get("maw_hex", "#24080e"),
            )

        me.update()

    def _build_roar_teeth(self, jaw_open_deg, fang_scale=1.0, teeth_hex="#f1efe6", maw_hex="#24080e"):
        """Build clean curved upper & lower teeth + deep dark maw strictly inside the parted Studio mouth."""
        mat_teeth = make_pbr_mat("StudioTeeth", teeth_hex, metallic=0.0, roughness=0.18, coat=0.55, mobile_mat_type=0)
        mat_maw = make_pbr_mat("StudioMaw", maw_hex, metallic=0.0, roughness=0.72, mobile_mat_type=0)

        tmj = Vector((0.0, -0.050, 1.548))
        rot_lo = Matrix.Rotation(math.radians(+jaw_open_deg * 0.88), 3, 'X')
        gap_h = max(0.012, 0.00115 * jaw_open_deg)

        # Deep dark mouth cavity tucked strictly behind lips
        bm_m = bmesh.new()
        ret = bmesh.ops.create_uvsphere(bm_m, u_segments=14, v_segments=10, radius=1.0)
        xf = Matrix.Translation(Vector((0.0, -0.112, 1.506 - gap_h * 0.35))) @ Matrix.Diagonal((0.028, 0.022, gap_h * 0.85, 1.0))
        bmesh.ops.transform(bm_m, matrix=xf, verts=ret["verts"])
        md_m = bpy.data.meshes.new("HeroMaw")
        bm_m.to_mesh(md_m)
        bm_m.free()
        o_maw = bpy.data.objects.new("HeroMaw", md_m)
        link_obj(o_maw)
        o_maw.data.materials.append(mat_maw)
        set_smooth(o_maw)
        self.teeth_objs.append(o_maw)

        # Clean curved upper & lower tooth arcs (rotating lower row cleanly with jaw!)
        bm_t = bmesh.new()
        n_teeth = 8
        for is_upper in (True, False):
            for i in range(n_teeth):
                ang = (i - (n_teeth - 1) * 0.5) * 0.25
                tx = math.sin(ang) * 0.023
                ty = -0.118 - math.cos(ang) * 0.018
                is_fang = fang_scale > 1.05 and (i in (1, n_teeth - 2))
                is_venom_jagged = fang_scale >= 2.0
                th = (0.0062 if is_fang else 0.0044) * (fang_scale if (is_fang or is_venom_jagged) else 1.0)
                if is_venom_jagged and not is_fang:
                    th *= 0.72
                tw = 0.0025 if not is_venom_jagged else 0.0022
                tip_r = tw * (0.12 if (is_fang or is_venom_jagged) else 0.68)
                ret_t = bmesh.ops.create_cone(
                    bm_t, cap_ends=True, cap_tris=False, segments=8,
                    radius1=tw, radius2=tip_r, depth=th,
                )
                if is_upper:
                    p = Vector((tx, ty, 1.512 - th * 0.32))
                    rot_t = Matrix.Rotation(math.pi, 4, 'X')
                else:
                    p_base = Vector((tx, ty, 1.503 + th * 0.25))
                    p = tmj + rot_lo @ (p_base - tmj)
                    rot_t = rot_lo.to_4x4()
                bmesh.ops.transform(bm_t, matrix=Matrix.Translation(p) @ rot_t, verts=ret_t["verts"])
        bmesh.ops.recalc_face_normals(bm_t, faces=bm_t.faces)
        md_t = bpy.data.meshes.new("HeroTeeth")
        bm_t.to_mesh(md_t)
        bm_t.free()
        o_teeth = bpy.data.objects.new("HeroTeeth", md_t)
        link_obj(o_teeth)
        o_teeth.data.materials.append(mat_teeth)
        set_smooth(o_teeth)
        self.teeth_objs.append(o_teeth)

    def _bind_bone_heat(self):
        bpy.ops.object.select_all(action='DESELECT')
        self.body.select_set(True)
        self.arm.select_set(True)
        bpy.context.view_layer.objects.active = self.arm
        bpy.ops.object.parent_set(type='ARMATURE_AUTO')

        for m in self.body.modifiers:
            if m.type == 'ARMATURE':
                m.use_deform_preserve_volume = True

        bpy.ops.object.select_all(action='DESELECT')
        self.body.select_set(True)
        bpy.context.view_layer.objects.active = self.body
        bpy.ops.object.mode_set(mode='WEIGHT_PAINT')
        # Gentle 1-pass torso/hip smoothing ONLY; arm joints are sharpened anatomically below so elbows NEVER look like rubber noodles!
        bpy.ops.object.vertex_group_smooth(group_select_mode='ALL', factor=0.30, repeat=1)
        bpy.ops.object.vertex_group_normalize_all(group_select_mode='ALL', lock_active=False)
        bpy.ops.object.mode_set(mode='OBJECT')

        self._sharpen_arm_weights()

        # Rigidly bind eyeballs & teeth to 'head'
        for eo in [self.eye_l, self.eye_r] + self.teeth_objs:
            vg = eo.vertex_groups.new(name="head")
            vg.add(list(range(len(eo.data.vertices))), 1.0, 'REPLACE')
            mod = eo.modifiers.new("Armature", 'ARMATURE')
            mod.object = self.arm
            mod.use_deform_preserve_volume = True

    def _sharpen_arm_weights(self):
        """Replace diffuse bone-heat arm weight bleed with crisp anatomical joint transitions:
        - Shoulder (clavicle -> uarm): tight deltoid transition so mid-bicep is 100% rigid uarm (zero wavy bicep sag!)
        - Elbow (uarm -> farm): tight ~5 cm hinge crease so bent elbows have sharp anatomical angles (zero rubber noodles!)
        - Wrist (farm -> hand): tight wrist crease so forearms stay straight & crisp into the hand."""
        me = self.body.data
        vg_map = {g.name: g for g in self.body.vertex_groups}

        def smoothstep(e0, e1, x):
            t = max(0.0, min(1.0, (x - e0) / max(1e-6, e1 - e0)))
            return t * t * (3.0 - 2.0 * t)

        for side, u_fs, f_fs, h_fs in (
            ("L", FS_UARM_L, FS_FARM_L, FS_HAND_L_ALL),
            ("R", FS_UARM_R, FS_FARM_R, FS_HAND_R_ALL),
        ):
            g_clav = vg_map.get(f"clavicle.{side}")
            g_uarm = vg_map.get(f"uarm.{side}")
            g_farm = vg_map.get(f"farm.{side}")
            g_hand = vg_map.get(f"hand.{side}")
            if not (g_clav and g_uarm and g_farm and g_hand):
                continue

            # Enable swing-twist deltoid helper bone now (after ARMATURE_AUTO) so shoulder twists NEVER candy-wrap!
            b_udelt = self.arm.data.bones.get(f"uarm_deltoid.{side}")
            if b_udelt:
                b_udelt.use_deform = True
            g_udelt = vg_map.get(f"uarm_deltoid.{side}") or self.body.vertex_groups.new(name=f"uarm_deltoid.{side}")
            vg_map[f"uarm_deltoid.{side}"] = g_udelt

            b_u = self.arm.data.bones[f"uarm.{side}"]
            b_f = self.arm.data.bones[f"farm.{side}"]
            sh = b_u.head_local.copy()
            el = b_u.tail_local.copy()
            wr = b_f.tail_local.copy()
            u_vec = el - sh
            L_u = max(1e-5, u_vec.length)
            u_dir = u_vec / L_u
            f_vec = wr - el
            L_f = max(1e-5, f_vec.length)
            f_dir = f_vec / L_f
            # Average elbow plane normal (bisector of u_dir and f_dir) for clean elbow slice!
            el_ax = (u_dir + f_dir).normalized()

            for vi, v in enumerate(me.vertices):
                vfs = self.vert_fs[vi]
                in_hand = bool(vfs & h_fs)
                in_farm = (f_fs in vfs)
                in_uarm = (u_fs in vfs)
                # STRICTLY arm face sets ONLY — never touch torso/ribcage vertices!
                if not (in_hand or in_farm or in_uarm):
                    continue
                # Preserve exact chest-shoulder boundary seam vertices untouched so shoulder meets torso seamlessly!
                if (1 in vfs) and not (in_farm or in_hand):
                    continue

                cur_ws = {g.group: g.weight for g in v.groups}
                p = v.co
                tu = (p - sh).dot(u_dir) / L_u
                tf = (p - el).dot(f_dir) / L_f
                s_el = (p - el).dot(el_ax) / (0.5 * (L_u + L_f))

                if in_hand:
                    w_h = smoothstep(0.88, 1.01, tf)
                    w_f = 1.0 - w_h
                    for gid in list(cur_ws.keys()):
                        self.body.vertex_groups[gid].remove([vi])
                    if w_h > 1e-4:
                        g_hand.add([vi], w_h, 'REPLACE')
                    if w_f > 1e-4:
                        g_farm.add([vi], w_f, 'REPLACE')
                    continue

                # Forearm + distal elbow zone (s_el >= -0.14): crisp ~5 cm anatomical elbow hinge!
                if in_farm or (in_uarm and s_el > -0.14):
                    if tf > 0.85:
                        w_h = smoothstep(0.88, 1.01, tf)
                        w_f = 1.0 - w_h
                        for gid in list(cur_ws.keys()):
                            self.body.vertex_groups[gid].remove([vi])
                        if w_f > 1e-4:
                            g_farm.add([vi], w_f, 'REPLACE')
                        if w_h > 1e-4:
                            g_hand.add([vi], w_h, 'REPLACE')
                    else:
                        is_outer_el = (p.y > el.y)
                        e_lo = -0.090 if is_outer_el else -0.115
                        e_hi =  0.100 if is_outer_el else  0.115
                        w_f = smoothstep(e_lo, e_hi, s_el)
                        w_u = 1.0 - w_f
                        for gid in list(cur_ws.keys()):
                            self.body.vertex_groups[gid].remove([vi])
                        if w_u > 1e-4:
                            g_uarm.add([vi], w_u, 'REPLACE')
                        if w_f > 1e-4:
                            g_farm.add([vi], w_f, 'REPLACE')
                    continue

                # Upper Arm Swing-Twist Split (tu in -0.02..0.88):
                #   1. Smoothly ramp total arm authority from shoulder seam (tu=-0.02 -> 0.34) so shoulder meets chest seamlessly!
                #   2. Split arm authority smoothly between uarm_deltoid (swing + 22% twist) and uarm (swing + 100% twist)
                #      across tu=0.18..0.72 -> ZERO candy-wrapper pinch AND ZERO mid-bicep clavicle sag!
                if in_uarm:
                    old_u = cur_ws.get(g_uarm.index, 0.0)
                    if tu >= 0.34:
                        w_arm_tot = 1.0
                    elif tu > -0.02:
                        blend_k = smoothstep(-0.02, 0.34, tu)
                        w_arm_tot = old_u + (1.0 - old_u) * blend_k
                    else:
                        w_arm_tot = old_u

                    # Twist blend along upper arm: 0% twisted at deltoid (tu<=0.18) -> 100% twisted by tu>=0.72!
                    twist_frac = smoothstep(0.18, 0.72, tu)
                    w_u_full = w_arm_tot * twist_frac
                    w_u_delt = w_arm_tot * (1.0 - twist_frac)
                    w_rest = max(0.0, 1.0 - w_arm_tot)
                    non_u_sum = sum(val for gid, val in cur_ws.items() if gid != g_uarm.index and gid != g_udelt.index)

                    for gid in list(cur_ws.keys()):
                        self.body.vertex_groups[gid].remove([vi])
                    if w_u_full > 1e-4:
                        g_uarm.add([vi], w_u_full, 'REPLACE')
                    if w_u_delt > 1e-4:
                        g_udelt.add([vi], w_u_delt, 'REPLACE')
                    if w_rest > 1e-4:
                        if non_u_sum > 1e-4:
                            sc_r = w_rest / non_u_sum
                            for gid, val in cur_ws.items():
                                if gid != g_uarm.index and gid != g_udelt.index and val > 1e-4:
                                    self.body.vertex_groups[gid].add([vi], val * sc_r, 'REPLACE')
                        else:
                            g_clav.add([vi], w_rest, 'REPLACE')

            # Gentle 2-pass topological weight relaxation STRICTLY on the narrow shoulder-seam band (tu in [-0.10, +0.18])
            # so chest->deltoid blends seamlessly without re-blurring the mid-bicep or elbow!
            seam_vs = set()
            for vi, v in enumerate(me.vertices):
                vfs = self.vert_fs[vi]
                if (u_fs in vfs) or (1 in vfs):
                    tu_s = (v.co - sh).dot(u_dir) / L_u
                    proj_s = sh + u_dir * (tu_s * L_u)
                    if -0.10 <= tu_s <= 0.18 and (v.co - proj_s).length < 0.125:
                        seam_vs.add(vi)
            if seam_vs:
                adj = {vi: [] for vi in seam_vs}
                for e in me.edges:
                    a, b = e.vertices[0], e.vertices[1]
                    if a in seam_vs:
                        adj[a].append(b)
                    if b in seam_vs:
                        adj[b].append(a)
                for _ in range(2):
                    snap = {
                        vi: {g.group: g.weight for g in me.vertices[vi].groups}
                        for vi in seam_vs | {n for ns in adj.values() for n in ns}
                    }
                    for vi in seam_vs:
                        nbrs = adj[vi]
                        if not nbrs:
                            continue
                        merged = {}
                        for gid, w in snap[vi].items():
                            merged[gid] = merged.get(gid, 0.0) + w * 0.58
                        inv_n = 0.42 / len(nbrs)
                        for nb in nbrs:
                            for gid, w in snap[nb].items():
                                merged[gid] = merged.get(gid, 0.0) + w * inv_n
                        tot = sum(merged.values())
                        if tot > 1e-6:
                            for gid in list(snap[vi].keys()):
                                self.body.vertex_groups[gid].remove([vi])
                            for gid, w in merged.items():
                                wn = w / tot
                                if wn > 1e-4:
                                    self.body.vertex_groups[gid].add([vi], wn, 'REPLACE')

    def _apply_archetype_proportions(self):
        """Apply approved Studio body proportions cleanly via Pose Mode -> Rest Pose."""
        bpy.context.view_layer.objects.active = self.arm
        bpy.ops.object.mode_set(mode='POSE')
        bone_scales = self.spec.get("bones", {})
        clav_dx = self.spec.get("clav_dx", 0.0)

        for pb in self.arm.pose.bones:
            base_name = pb.name.split(".")[0]
            if base_name in bone_scales:
                pb.scale = Vector(bone_scales[base_name])
            elif base_name == "uarm_deltoid" and "uarm" in bone_scales:
                pb.scale = Vector(bone_scales["uarm"])
            if base_name == "clavicle" and abs(clav_dx) > 1e-5:
                pb.location = Vector((0.0, clav_dx, 0.0))
        bpy.ops.object.mode_set(mode='OBJECT')

        rigid_targets = [self.body, self.eye_l, self.eye_r] + self.teeth_objs
        for o in rigid_targets:
            bpy.ops.object.select_all(action='DESELECT')
            o.select_set(True)
            bpy.context.view_layer.objects.active = o
            for m in list(o.modifiers):
                if m.type == 'ARMATURE':
                    bpy.ops.object.modifier_apply(modifier=m.name)
            o.parent = None

        bpy.ops.object.select_all(action='DESELECT')
        self.arm.select_set(True)
        bpy.context.view_layer.objects.active = self.arm
        bpy.ops.object.mode_set(mode='POSE')
        bpy.ops.pose.armature_apply(selected=False)
        bpy.ops.object.mode_set(mode='OBJECT')

        # Subtle C2 anatomical trap & jaw contour (zero hunchback!)
        trap_boost = self.spec.get("trap_boost", 0.0)
        jaw_boost = self.spec.get("jaw_boost", 0.0)
        if abs(trap_boost) > 1e-5 or abs(jaw_boost) > 1e-5:
            verts = self.body.data.vertices
            minz = min(v.co.z for v in verts)
            maxz = max(v.co.z for v in verts)
            H = max(1e-4, maxz - minz)
            for v in verts:
                p = v.co
                zn = (p.z - minz) / H
                if trap_boost > 0.0:
                    ax = abs(p.x) / (H * 0.145)
                    az = (zn - 0.815) / 0.036
                    ay = (p.y - 0.002 * H / 1.69) / (0.075 * H)
                    w = math.exp(-(az * az + 0.55 * ax * ax + 0.65 * ay * ay))
                    if w > 0.01:
                        p.z += trap_boost * w * (H / 1.69)
                if abs(jaw_boost) > 1e-5:
                    ax = (abs(p.x) - 0.032 * H / 1.69) / (0.030 * H / 1.69)
                    az = (zn - 0.882) / 0.022
                    ay = (p.y + 0.105 * H / 1.69) / (0.055 * H / 1.69)
                    wj = math.exp(-(az * az + ax * ax + ay * ay))
                    if wj > 0.01:
                        sgn = 1.0 if p.x >= 0 else -1.0
                        p.x += sgn * jaw_boost * 0.65 * wj * (H / 1.69)
                        p.y -= jaw_boost * 0.30 * wj * (H / 1.69)
            self.body.data.update()

        # Apply height scale & re-ground soles to Z=0
        hs = self.spec.get("height_scale", 1.0) * self.height_mult
        minz_pre = min(v.co.z for v in self.body.data.vertices)
        for o in rigid_targets:
            for v in o.data.vertices:
                v.co.z -= minz_pre
                v.co *= hs
            o.data.update()

        bpy.context.view_layer.objects.active = self.arm
        bpy.ops.object.mode_set(mode='EDIT')
        # Snapshot ALL bone endpoints before mutating so connected parent/child joints are NEVER double-scaled!
        saved_bones = {
            eb.name: (
                Vector((eb.head.x * hs, eb.head.y * hs, (eb.head.z - minz_pre) * hs)),
                Vector((eb.tail.x * hs, eb.tail.y * hs, (eb.tail.z - minz_pre) * hs)),
                eb.use_connect,
            )
            for eb in self.arm.data.edit_bones
        }
        for eb in self.arm.data.edit_bones:
            eb.use_connect = False
        for eb in self.arm.data.edit_bones:
            h_new, t_new, _ = saved_bones[eb.name]
            eb.head = h_new
            eb.tail = t_new
        for eb in self.arm.data.edit_bones:
            eb.use_connect = saved_bones[eb.name][2]
        bpy.ops.object.mode_set(mode='OBJECT')

        # Re-attach Armature modifier for posing
        for o in rigid_targets:
            mod = o.modifiers.new("Armature", 'ARMATURE')
            mod.object = self.arm
            mod.use_deform_preserve_volume = True

        # Store total_scale & sculpt crisp anatomical superhero arm musculature (deltoid cap, bicep/tricep, tapered forearm!)
        self.total_scale = hs
        self._sculpt_rest_arm_anatomy()

        # Store morphed A-pose coords (for accurate shell extraction & prop placement before posing!)
        self.morphed_coords = [v.co.copy() for v in self.body.data.vertices]

    def _sculpt_rest_arm_anatomy(self):
        """Sculpt clean C2 anatomical arm landmarks in morphed rest space BEFORE shell extraction & posing:
        - Distinct deltoid cap with subtle deltoid-bicep insertion taper (no smooth hose shoulder!)
        - Defined bicep/tricep belly tapering cleanly toward the elbow tendon
        - Muscular upper forearm (brachioradialis) tapering smoothly down to a lean anatomical wrist."""
        bulk_map = {
            "brute":         1.25,
            "stocky":        1.15,
            "heroic":        1.00,
            "athletic":      0.68,
            "agile":         0.55,
            "female_heroic": 0.36,
            "female_agile":  0.28,
        }
        bm = bulk_map.get(self.archetype, 0.65)
        sc = self.total_scale
        me = self.body.data

        for side, sgn, u_fs, f_fs in (("L", 1.0, FS_UARM_L, FS_FARM_L), ("R", -1.0, FS_UARM_R, FS_FARM_R)):
            sh, el, _ = self.get_bone_rest_info(f"uarm.{side}")
            _, wr, _ = self.get_bone_rest_info(f"farm.{side}")
            u_vec = el - sh
            L_u = max(1e-5, u_vec.length)
            u_dir = u_vec / L_u
            f_vec = wr - el
            L_f = max(1e-5, f_vec.length)
            f_dir = f_vec / L_f
            # Front/bicep direction in rest space (-Y perpendicular to bone)
            bicep_ax = (Vector((0.0, -1.0, 0.0)) - u_dir * (-u_dir.y)).normalized()
            lat_ax = u_dir.cross(bicep_ax).normalized()
            if lat_ax.x * sgn < 0:
                lat_ax = -lat_ax

            for vi, v in enumerate(me.vertices):
                vfs = self.vert_fs[vi]
                p = v.co
                if u_fs in vfs:
                    tu = (p - sh).dot(u_dir) / L_u
                    proj = sh + u_dir * (tu * L_u)
                    rad_v = p - proj
                    r_len = rad_v.length
                    if r_len < 1e-4:
                        continue
                    r_hat = rad_v / r_len
                    # 1. Distinct rounded deltoid cap (tu ~ -0.02..0.24) + crisp insertion groove (tu ~ 0.27)
                    w_delt = math.exp(-((tu - 0.08) / 0.13) ** 2)
                    lat_f = max(0.0, r_hat.dot(lat_ax) * 0.7 + 0.3)
                    w_groove = math.exp(-((tu - 0.28) / 0.055) ** 2)
                    # 2. Defined mid-upper-arm bicep (front) & tricep (back) fullness tapering into elbow tendon!
                    w_mid = math.exp(-((tu - 0.54) / 0.20) ** 2)
                    fb_dot = r_hat.dot(bicep_ax)  # +1 = front bicep, -1 = back tricep
                    w_el_taper = math.exp(-((tu - 0.90) / 0.11) ** 2)

                    dr = 0.0
                    dr += (0.0085 * bm * sc) * w_delt * lat_f
                    dr -= (0.0032 * bm * sc) * w_groove * (0.5 + 0.5 * abs(r_hat.dot(lat_ax)))
                    if fb_dot > 0.0:
                        dr += (0.0068 * bm * sc) * w_mid * (fb_dot ** 1.2)
                    else:
                        dr += (0.0055 * bm * sc) * w_mid * ((-fb_dot) ** 1.3)
                    dr -= (0.0038 * bm * sc) * w_el_taper * (1.0 - 0.6 * max(0.0, -fb_dot))
                    v.co = p + r_hat * dr

                elif f_fs in vfs:
                    tf = (p - el).dot(f_dir) / L_f
                    proj = el + f_dir * (tf * L_f)
                    rad_v = p - proj
                    r_len = rad_v.length
                    if r_len < 1e-4:
                        continue
                    r_hat = rad_v / r_len
                    # Muscular proximal forearm (brachioradialis) tapering cleanly to a crisp narrow wrist!
                    w_prox = math.exp(-((tf - 0.25) / 0.19) ** 2)
                    w_wrist = math.exp(-((tf - 0.86) / 0.18) ** 2)
                    dr = (0.0062 * bm * sc) * w_prox - (0.0046 * bm * sc) * w_wrist
                    v.co = p + r_hat * dr
        me.update()

    def _compute_hand_frame(self, side="L"):
        """Measure EXACT morphed Studio hand geometry (curled palm hollow, handle grip axis,
        palm/dorsal normals, and all 5 dorsal knuckle positions) for 100%-locked weapons & props!"""
        me = self.body.data
        sgn = 1.0 if side == "L" else -1.0
        palm_id = FINGER_SETS[side]["palm"]

        fs_verts = {}
        for pi, poly in enumerate(me.polygons):
            s = fs_verts.setdefault(self.poly_fs[pi], set())
            for vi in poly.vertices:
                s.add(vi)

        palm_vs = fs_verts.get(palm_id, set())
        palm_c = sum((me.vertices[vi].co for vi in palm_vs), Vector()) / max(1, len(palm_vs))

        # Exact palm-inward normal from morphed polygons
        palm_n = Vector((0.0, 0.0, 0.0))
        for pi, poly in enumerate(me.polygons):
            if self.poly_fs[pi] == palm_id and poly.normal.x * sgn < -0.15:
                palm_n += poly.normal
        if palm_n.length < 1e-4:
            palm_n = Vector((-sgn * 0.85, -0.04, -0.52))
        palm_n.normalize()
        dorsal_n = -palm_n

        # Knuckle rings (intersection of palm with proximal finger segment!)
        knuckles = {}
        for fname in ("index", "middle", "ring", "pinky", "thumb"):
            f0 = fs_verts.get(FINGER_SETS[side][fname][0], set())
            hinge = palm_vs & f0
            pts = [me.vertices[vi].co for vi in (hinge if hinge else f0)]
            if pts:
                # Pick dorsal-most point near the knuckle center so stones/claws sit strictly on outer knuckle surface!
                kc = sum(pts, Vector()) / len(pts)
                dorsal_pt = max(pts, key=lambda p: (p - kc).dot(dorsal_n))
                knuckles[fname] = kc.lerp(dorsal_pt, 0.85)

        # Back of hand center (for Thanos Mind Stone / Venom white patch!)
        palm_pts = [me.vertices[vi].co for vi in palm_vs]
        dorsal_pts = sorted(palm_pts, key=lambda p: (p - palm_c).dot(dorsal_n), reverse=True)[:max(1, len(palm_pts) // 6)]
        knuckles["hand_back"] = sum(dorsal_pts, Vector()) / max(1, len(dorsal_pts))

        # Exact across-palm grip axis (index -> pinky): a hammer/scepter shaft along this axis sits
        # DEAD-CENTER inside the curled 4-finger hollow!
        idx_k = knuckles.get("index", palm_c + Vector((0, -0.04, 0)))
        pnk_k = knuckles.get("pinky", palm_c + Vector((0,  0.04, 0)))
        grip_axis = (idx_k - pnk_k).normalized()  # Points from pinky toward index (weapon head direction!)

        # Exact center of curled finger hollow (average of inner palm + mid-finger curled vertices)
        mid_vs = fs_verts.get(FINGER_SETS[side]["middle"][1], set()) | fs_verts.get(FINGER_SETS[side]["ring"][1], set())
        mid_c = sum((me.vertices[vi].co for vi in mid_vs), Vector()) / max(1, len(mid_vs))
        # Inner palm surface centroid
        inner_palm_pts = sorted(palm_pts, key=lambda p: (p - palm_c).dot(palm_n), reverse=True)[:max(1, len(palm_pts) // 6)]
        inner_palm_c = sum(inner_palm_pts, Vector()) / max(1, len(inner_palm_pts))
        grip_center = inner_palm_c.lerp(mid_c, 0.52)

        # Finger pointing direction (wrist -> middle knuckle)
        hb_h, hb_t, _ = self.get_bone_rest_info(f"hand.{side}")
        finger_dir = (knuckles.get("middle", hb_t) - hb_h).normalized()

        return {
            "palm_center": palm_c,
            "inner_palm": inner_palm_c,
            "grip_center": grip_center,
            "grip_axis": grip_axis,
            "palm_normal": palm_n,
            "dorsal_normal": dorsal_n,
            "finger_dir": finger_dir,
            "knuckles": knuckles,
        }

    def get_hand_frame(self, side="L"):
        return self.hand_frames[side]

    def get_forearm_outer_frame(self, side="L"):
        """Measure EXACT outer dorsal surface of forearm & fist clearance in rest space
        so arm-mounted shields (Captain America!) NEVER clip through the hand or forearm!"""
        me = self.body.data
        sgn = 1.0 if side == "L" else -1.0
        farm_fs = FS_FARM_L if side == "L" else FS_FARM_R
        hand_fs = FS_HAND_L_ALL if side == "L" else FS_HAND_R_ALL
        f_h, f_t, _ = self.get_bone_rest_info(f"farm.{side}")
        f_axis = (f_t - f_h).normalized()
        dorsal_n = self.hand_frames[side]["dorsal_normal"]
        # Orthogonalize dorsal_n cleanly against forearm axis
        out_n = (dorsal_n - f_axis * dorsal_n.dot(f_axis)).normalized()
        side_ax = f_axis.cross(out_n).normalized()
        mid = f_h.lerp(f_t, 0.58)
        # Measure MAXIMUM outward extent across BOTH forearm AND curled hand/fist along out_n!
        limb_pts = [
            v.co for vi, v in enumerate(me.vertices)
            if (farm_fs in self.vert_fs[vi]) or (self.vert_fs[vi] & hand_fs)
        ]
        max_out = max(((p - mid).dot(out_n) for p in limb_pts), default=0.055 * self.total_scale)
        return {
            "center": mid,
            "axis": f_axis,
            "out_normal": out_n,
            "side_axis": side_ax,
            "surface_point": mid + out_n * max_out,
            "max_out": max_out,
        }

    def get_back_shoulder_anchors(self):
        """Measure exact upper-back trapezius/scapula vertices in morphed rest space
        (for Venom tendrils / wing mounts strictly rooted INSIDE the upper back — zero floating!)."""
        me = self.body.data
        sc = self.total_scale
        res = {}
        for side, sgn in (("L", 1.0), ("R", -1.0)):
            pts = [
                v.co for vi, v in enumerate(me.vertices)
                if (1 in self.vert_fs[vi])
                and (1.22 * sc < v.co.z < 1.38 * sc)
                and (sgn * v.co.x > 0.05 * sc)
                and (sgn * v.co.x < 0.17 * sc)
                and (v.co.y > 0.02 * sc)
            ]
            if pts:
                # Pick median back surface point pushed slightly inward (-Y) so tendril base embeds solidly!
                pts_sorted = sorted(pts, key=lambda p: p.y, reverse=True)
                p = pts_sorted[min(len(pts_sorted) - 1, len(pts_sorted) // 4)].copy()
                p.y -= 0.015 * sc
                res[side] = p
            else:
                res[side] = Vector((sgn * 0.11 * sc, 0.06 * sc, 1.30 * sc))
        return res

    def smooth_mask_face(self, smooth_mouth=True, smooth_nose=0.35, smooth_ears=True):
        """Smooth realistic human lips, nostrils, and ears directly into a sleek taut cloth/symbiote
        mask (for Spider-Man and Venom so they do NOT look like painted naked humans!)."""
        bm = bmesh.new()
        bm.from_mesh(self.body.data)
        bm.verts.ensure_lookup_table()
        # Smooth ears flat into skull
        if smooth_ears:
            ear_vs = [bm.verts[vi] for vi in range(len(bm.verts)) if self.vert_fs[vi] & FS_EARS]
            if ear_vs:
                for _ in range(18):
                    bmesh.ops.smooth_vert(bm, verts=ear_vs, factor=0.72, use_axis_x=True, use_axis_y=True, use_axis_z=True)
        # Smooth lips & mouth crease into sleek taut fabric mask (Spider-Man)
        if smooth_mouth:
            mouth_vs = [
                bm.verts[vi] for vi in range(len(bm.verts))
                if (self.vert_fs[vi] & FS_LIPS) or ((7 in self.vert_fs[vi]) and self.rest_coords[vi].z < 1.525)
            ]
            if mouth_vs:
                for _ in range(14):
                    bmesh.ops.smooth_vert(bm, verts=mouth_vs, factor=0.68, use_axis_x=True, use_axis_y=True, use_axis_z=True)
        # Soften nostrils / nose bridge
        if smooth_nose > 0.01:
            nose_vs = [bm.verts[vi] for vi in range(len(bm.verts)) if (7 in self.vert_fs[vi])]
            iters = max(2, int(round(14 * smooth_nose)))
            for _ in range(iters):
                bmesh.ops.smooth_vert(bm, verts=nose_vs, factor=0.55, use_axis_x=True, use_axis_y=True, use_axis_z=True)
        bm.normal_update()
        bm.to_mesh(self.body.data)
        bm.free()
        self.body.data.update()

    def shrink_head_for_helmet(self, amount=0.010, include_face=True, hide_eyes=False):
        """Gently shrink Studio skull/ears/face inward underneath a true hard-surface sculpted helmet
        (Iron Man, Doctor Doom, Magneto) so zero human lips/nose/ears EVER poke through the helmet!"""
        hb = self.get_head_bounds()
        hc = hb["center"]
        sc = self.total_scale
        dz = self.z_shift_head
        for vi, v in enumerate(self.body.data.vertices):
            vfs = self.vert_fs[vi]
            if not (vfs & FS_HEAD_ALL):
                continue
            rc = self.rest_coords[vi]
            if rc.z - dz < 1.445:
                continue
            is_front_face = (rc.y < -0.055) and (abs(rc.x) < 0.068) and (1.455 < rc.z - dz < 1.605)
            if (not include_face) and is_front_face:
                continue
            d = v.co - hc
            if d.length > 1e-4:
                v.co -= d.normalized() * (amount * sc)
        self.body.data.update()
        if hide_eyes:
            for eo in (self.eye_l, self.eye_r):
                for v in eo.data.vertices:
                    v.co = hc.copy()
                eo.data.update()

    def smooth_sock_feet(self):
        """Weld/enclose bare Studio toes into sleek athletic cloth superhero footies (for Spider-Man!)."""
        me = self.body.data
        sc = self.total_scale
        bm = bmesh.new()
        bm.from_mesh(me)
        bm.verts.ensure_lookup_table()
        for side_toes, foot_fs in ((FS_TOES_L, FS_FOOT_L_BASE), (FS_TOES_R, FS_FOOT_R_BASE)):
            toe_vs = [bm.verts[vi] for vi in range(len(bm.verts)) if self.vert_fs[vi] & side_toes]
            if not toe_vs:
                continue
            # Smooth aggressively to eliminate individual toe gaps, then inflate slightly into clean rounded sock!
            for _ in range(22):
                bmesh.ops.smooth_vert(bm, verts=toe_vs, factor=0.75, use_axis_x=True, use_axis_y=True, use_axis_z=True)
            bm.normal_update()
            for v in toe_vs:
                v.co += v.normal * (0.005 * sc)
                if v.co.z < 0.0:
                    v.co.z = 0.0
        bm.normal_update()
        bm.to_mesh(me)
        bm.free()
        me.update()

    def build_fitted_boots(
        self,
        name,
        mat,
        top_z=0.370,
        cuff_flare=0.015,
        sole_mat=None,
        trim_mat=None,
        trim_band=0.024,
        armor_style=False,
    ):
        """Build sleek, production-quality fitted superhero boots (smooth tailored shin/calf cuff +
        sculpted anatomical rounded/armored boot toe-box + solid treaded sole, hiding bare toes!)."""
        sc = self.total_scale
        if sole_mat is None:
            sole_mat = make_pbr_mat(f"{name}_Sole", "#14171f", metallic=0.10, roughness=0.68, mobile_mat_type=0)

        # 1. Silky-smooth tailored shin/calf cuff shell strictly above ankle (rz in 0.072..top_z)
        self.extract_shell(
            f"{name}_Cuff",
            lambda rx, ry, rz, fs: (0.070 <= rz <= top_z) and (fs in (13, 14, 15, 16)),
            mat, offset=0.006, thickness=0.009,
            cuff_z_band=(max(0.12, top_z - 0.055), top_z), cuff_flare=cuff_flare, smooth_iters=2,
        )
        if trim_mat is not None:
            self.extract_shell(
                f"{name}_Trim",
                lambda rx, ry, rz, fs: (top_z - trim_band <= rz <= top_z + 0.005) and (fs in (15, 16)),
                trim_mat, offset=0.012 + cuff_flare * 0.75, thickness=0.007, smooth_iters=2,
            )

        # 2. Sculpt sleek rounded/armored anatomical superhero boot foot + thick sole per side!
        me = self.body.data
        for side, sgn, foot_fs, toe_fs in (("L", 1.0, FS_FOOT_L_BASE, FS_TOES_L), ("R", -1.0, FS_FOOT_R_BASE, FS_TOES_R)):
            f_pts = [
                v.co for vi, v in enumerate(me.vertices)
                if (foot_fs in self.vert_fs[vi]) or (self.vert_fs[vi] & toe_fs)
            ]
            if not f_pts:
                continue
            min_x = min(p.x for p in f_pts)
            max_x = max(p.x for p in f_pts)
            min_y = min(p.y for p in f_pts)
            max_y = max(p.y for p in f_pts)
            min_z = min(p.z for p in f_pts)
            cx = (min_x + max_x) * 0.5
            w = (max_x - min_x) * 0.52
            foot_len = max_y - min_y
            ank_h, foot_t, _ = self.get_bone_rest_info(f"foot.{side}")
            # Boot forward axis along foot (heel -> toes, mostly -Y with slight natural toe-out!)
            fwd = Vector((foot_t.x - ank_h.x, foot_t.y - ank_h.y, 0.0))
            if fwd.length < 1e-4:
                fwd = Vector((sgn * 0.14, -0.99, 0.0))
            fwd.normalize()
            right = Vector((fwd.y, -fwd.x, 0.0)).normalized()
            # Measure heel & toe projections along fwd
            heel_c = Vector((ank_h.x, ank_h.y, min_z))
            projs = [(p - heel_c).dot(fwd) for p in f_pts]
            p_heel = min(projs) - 0.008 * sc
            p_toe = max(projs) + 0.012 * sc
            # Measure lateral center relative to heel_c
            lats = [(p - heel_c).dot(right) for p in f_pts]
            lat_mid = (min(lats) + max(lats)) * 0.5
            lat_hw = (max(lats) - min(lats)) * 0.52

            # Loft a sleek anatomical 7-station superhero boot upper + ankle overlap (zero ankle gap!)
            stations = [
                # (t_along, half_w_mult, top_z_cm, bot_z_cm, round_exp)
                (0.00, 0.72, 0.118, 0.014, 1.0),  # back of heel (extends cleanly inside cuff!)
                (0.16, 0.90, 0.125, 0.011, 1.0),  # ankle collar overlap
                (0.34, 0.92, 0.108, 0.012, 1.0),  # instep / arch
                (0.55, 0.98, 0.076, 0.011, 1.0),  # ball of foot
                (0.76, 0.96, 0.054, 0.010, 1.0),  # vamp
                (0.91, 0.78, 0.042, 0.011, 1.0),  # toe cap
                (1.00, 0.40, 0.029, 0.014, 1.0),  # rounded toe tip!
            ]
            if armor_style:
                stations = [(t, hw * 1.06, tz * 1.08, bz, re) for (t, hw, tz, bz, re) in stations]

            bm_b = bmesh.new()
            segs = 14
            rings = []
            for t, hwm, tz, bz, _ in stations:
                dist = p_heel + (p_toe - p_heel) * t
                hw_s = lat_hw * hwm
                z_lo = min_z + bz * sc
                z_hi = min_z + tz * sc
                z_mid = (z_lo + z_hi) * 0.5
                zh = (z_hi - z_lo) * 0.5
                ring = []
                for k in range(segs):
                    ang = 2.0 * math.pi * k / segs
                    ca, sa = math.cos(ang), math.sin(ang)
                    # Flat sole bottom, smooth arched leather/armor instep top!
                    if sa < 0:
                        zz = z_lo + zh * (1.0 + sa * 0.92) * 0.28
                    else:
                        zz = z_lo + zh * (0.28 + 1.72 * (sa ** 0.82))
                    pos = heel_c + fwd * dist + right * (lat_mid + ca * hw_s)
                    pos.z = zz
                    ring.append(bm_b.verts.new(pos))
                rings.append(ring)

            for ri in range(len(rings) - 1):
                ra, rb = rings[ri], rings[ri + 1]
                for k in range(segs):
                    nk = (k + 1) % segs
                    bm_b.faces.new((ra[k], ra[nk], rb[nk], rb[k]))
            # Cap heel and rounded toe cleanly
            bm_b.faces.new(list(reversed(rings[0])))
            toe_tip = bm_b.verts.new(heel_c + fwd * (p_toe + 0.010 * sc) + right * lat_mid + Vector((0, 0, min_z + 0.021 * sc)))
            for k in range(segs):
                nk = (k + 1) % segs
                bm_b.faces.new((rings[-1][k], rings[-1][nk], toe_tip))
            bmesh.ops.recalc_face_normals(bm_b, faces=bm_b.faces)

            md_b = bpy.data.meshes.new(f"{name}_BootFoot_{side}")
            bm_b.to_mesh(md_b)
            bm_b.free()
            ob = bpy.data.objects.new(f"{name}_BootFoot_{side}", md_b)
            link_obj(ob)
            ob.data.materials.append(mat)
            set_smooth(ob)
            self.attach_rigid_to_bone(ob, f"foot.{side}")

            # Solid dark treaded outsole slab hugging the bottom of the boot!
            bm_s = bmesh.new()
            s_rings = []
            for t, hwm, _, _, _ in stations:
                dist = p_heel + (p_toe - p_heel) * t
                hw_s = lat_hw * hwm * 1.05
                # Slight arch lift in middle of outsole (classic superhero boot heel + forefoot!)
                arch_lift = 0.005 * sc if (0.26 < t < 0.44) else 0.0
                ring_top, ring_bot = [], []
                for k in range(segs):
                    ang = 2.0 * math.pi * k / segs
                    ca, sa = math.cos(ang), math.sin(ang)
                    if sa >= 0:
                        continue
                # Simply build clean left/right profile loops
                p_l = heel_c + fwd * dist + right * (lat_mid - hw_s)
                p_r = heel_c + fwd * dist + right * (lat_mid + hw_s)
                s_rings.append((
                    bm_s.verts.new(Vector((p_l.x, p_l.y, min_z + arch_lift))),
                    bm_s.verts.new(Vector((p_r.x, p_r.y, min_z + arch_lift))),
                    bm_s.verts.new(Vector((p_r.x, p_r.y, min_z + 0.017 * sc))),
                    bm_s.verts.new(Vector((p_l.x, p_l.y, min_z + 0.017 * sc))),
                ))
            for ri in range(len(s_rings) - 1):
                a, b = s_rings[ri], s_rings[ri + 1]
                for k in range(4):
                    nk = (k + 1) % 4
                    bm_s.faces.new((a[k], a[nk], b[nk], b[k]))
            bm_s.faces.new(list(reversed(s_rings[0])))
            bm_s.faces.new(s_rings[-1])
            bmesh.ops.recalc_face_normals(bm_s, faces=bm_s.faces)
            md_s = bpy.data.meshes.new(f"{name}_Sole_{side}")
            bm_s.to_mesh(md_s)
            bm_s.free()
            os_ = bpy.data.objects.new(f"{name}_Sole_{side}", md_s)
            link_obj(os_)
            os_.data.materials.append(sole_mat)
            set_smooth(os_)
            self.attach_rigid_to_bone(os_, f"foot.{side}")

            # Tuck bare Studio foot/toe vertices strictly INSIDE the boot so bare toes NEVER poke out!
            center_f = heel_c + fwd * ((p_heel + p_toe) * 0.45) + right * lat_mid + Vector((0, 0, min_z + 0.032 * sc))
            for vi, v in enumerate(me.vertices):
                if (foot_fs in self.vert_fs[vi]) or (self.vert_fs[vi] & toe_fs):
                    v.co = v.co.lerp(center_f, 0.55)
        me.update()

    def get_bone_rest_info(self, bname):
        eb = self.arm.data.bones.get(bname)
        if not eb:
            return Vector(), Vector((0, 0, 1)), Matrix.Identity(3)
        return eb.head_local.copy(), eb.tail_local.copy(), eb.matrix_local.to_3x3().copy()

    def get_head_bounds(self):
        """Measure exact morphed Studio skull bounds directly from head vertices + eyeballs!"""
        z_cut = 1.445 + self.z_shift_head
        pts = [
            v.co for vi, v in enumerate(self.body.data.vertices)
            if (self.vert_fs[vi] & FS_HEAD_ALL) and self.rest_coords[vi].z > z_cut
        ]
        xs = [p.x for p in pts]
        ys = [p.y for p in pts]
        zs = [p.z for p in pts]
        el = sum((v.co for v in self.eye_l.data.vertices), Vector()) / max(1, len(self.eye_l.data.vertices))
        er = sum((v.co for v in self.eye_r.data.vertices), Vector()) / max(1, len(self.eye_r.data.vertices))
        return {
            "min_x": min(xs), "max_x": max(xs),
            "min_y": min(ys), "max_y": max(ys),
            "min_z": min(zs), "max_z": max(zs),
            "center": Vector((0.0, (min(ys) + max(ys)) * 0.5, (min(zs) + max(zs)) * 0.5)),
            "width": max(xs) - min(xs),
            "depth": max(ys) - min(ys),
            "height": max(zs) - min(zs),
            "eye_l": el,
            "eye_r": er,
            "eye_z": (el.z + er.z) * 0.5,
            "eye_y": (el.y + er.y) * 0.5,
        }

    def attach_rigid_to_bone(self, obj, bone_name):
        """Skin any rigid prop/armor/helmet detail 100% to a bone so it poses automatically."""
        vg = obj.vertex_groups.get(bone_name) or obj.vertex_groups.new(name=bone_name)
        vg.add(list(range(len(obj.data.vertices))), 1.0, 'REPLACE')
        mod = obj.modifiers.new("Armature", 'ARMATURE')
        mod.object = self.arm
        mod.use_deform_preserve_volume = True
        self.extra_objs.append(obj)
        return obj

    def extract_shell(
        self,
        name,
        face_pred,
        mat,
        offset=0.004,
        thickness=0.007,
        cuff_z_band=None,
        cuff_flare=0.0,
        hem_jag_z=None,
        hem_jag_amp=0.0,
        smooth_iters=2,
        subsurf=0,
    ):
        """Extract a perfectly-fitting clothing/boot/glove/shorts/armor/cowl shell directly
        from the Studio body mesh (preserving exact Bone-Heat weights so ZERO clipping occurs!).

        `face_pred(rx, ry, rz, fs)` receives normalized REST coordinates (height=1.69) and face_set ID!
        """
        me_src = self.body.data
        keep_faces = set()
        for pi, poly in enumerate(me_src.polygons):
            rc = sum((self.rest_coords[vi] for vi in poly.vertices), Vector()) / len(poly.vertices)
            if face_pred(rc.x, rc.y, rc.z, self.poly_fs[pi]):
                keep_faces.add(pi)

        if not keep_faces:
            return None

        # Duplicate body object (keeps exact Bone-Heat vertex groups & Armature modifier!)
        shell = self.body.copy()
        shell.data = self.body.data.copy()
        shell.name = name
        bpy.context.scene.collection.objects.link(shell)

        # Delete unselected faces cleanly via bmesh while preserving deform vertex-group layer!
        bm = bmesh.new()
        bm.from_mesh(shell.data)
        bm.faces.ensure_lookup_table()
        del_faces = [f for i, f in enumerate(bm.faces) if i not in keep_faces]
        bmesh.ops.delete(bm, geom=del_faces, context='FACES')
        # Remove loose verts/edges
        loose_v = [v for v in bm.verts if not v.link_faces]
        if loose_v:
            bmesh.ops.delete(bm, geom=loose_v, context='VERTS')
        bm.normal_update()

        # Offset cleanly outward along normals + optional cuff flare / jagged torn hem!
        sc = self.total_scale
        for v in bm.verts:
            extra_off = offset * sc
            if cuff_z_band is not None and abs(cuff_flare) > 1e-5:
                z_lo, z_hi = cuff_z_band
                # Compare in approximate rest Z via vertical ratio
                rz_approx = v.co.z / sc
                if z_lo <= rz_approx <= z_hi:
                    t = (rz_approx - z_lo) / max(1e-4, z_hi - z_lo)
                    extra_off += cuff_flare * sc * (t * t)
            v.co += v.normal * extra_off
            if hem_jag_z is not None and hem_jag_amp > 1e-5:
                rz_approx = v.co.z / sc
                if abs(rz_approx - hem_jag_z) < 0.055:
                    ang = math.atan2(v.co.y, v.co.x)
                    jag = (math.sin(ang * 7.0) * 0.6 + math.cos(ang * 13.0) * 0.4) * hem_jag_amp * sc
                    w = max(0.0, 1.0 - abs(rz_approx - hem_jag_z) / 0.055)
                    v.co.z += jag * w

        if smooth_iters > 0:
            bmesh.ops.smooth_vert(bm, verts=bm.verts, factor=0.42, use_axis_x=True, use_axis_y=True, use_axis_z=True)
            for _ in range(smooth_iters - 1):
                bmesh.ops.smooth_vert(bm, verts=bm.verts, factor=0.35, use_axis_x=True, use_axis_y=True, use_axis_z=True)

        # Tailored Smooth Boundary-Loop Pass: eliminates jagged stair-step quad edges on helmets,
        # armor plates, vests, collars, boot cuffs, and tunics (skipped for intentionally ragged hems!)
        if hem_jag_amp <= 1e-5:
            b_verts = [v for v in bm.verts if v.is_boundary]
            if b_verts:
                for _ in range(12):
                    new_pos = {}
                    for v in b_verts:
                        b_nbrs = [e.other_vert(v) for e in v.link_edges if e.is_boundary]
                        if len(b_nbrs) == 2:
                            mid = (b_nbrs[0].co + b_nbrs[1].co) * 0.5
                            new_pos[v] = v.co.lerp(mid, 0.55)
                    for v, np_v in new_pos.items():
                        v.co = np_v
                # Relax immediate 1-ring interior neighbors gently so quads never crease at the smoothed rim
                inner_ring = set()
                for v in b_verts:
                    for e in v.link_edges:
                        ov = e.other_vert(v)
                        if not ov.is_boundary:
                            inner_ring.add(ov)
                if inner_ring:
                    for _ in range(3):
                        bmesh.ops.smooth_vert(bm, verts=list(inner_ring), factor=0.42, use_axis_x=True, use_axis_y=True, use_axis_z=True)

        # Auto-smooth toe gaps on any legacy boot/greave shell
        if any(k in name.lower() for k in ("boot", "greave")):
            toe_vs = [v for v in bm.verts if (v.co.z / sc) < 0.068 and (v.co.y / sc) < -0.005]
            if toe_vs:
                for _ in range(8):
                    bmesh.ops.smooth_vert(bm, verts=toe_vs, factor=0.65, use_axis_x=True, use_axis_y=True, use_axis_z=True)
                for v in toe_vs:
                    v.co += v.normal * (0.004 * sc)
                    if v.co.z < 0.0:
                        v.co.z = 0.0

        bm.normal_update()
        bm.to_mesh(shell.data)
        bm.free()
        shell.data.update()

        # Remove old modifiers and re-add Solidify BEFORE Armature so thickness deforms smoothly!
        shell.modifiers.clear()
        if thickness > 1e-4:
            sol = shell.modifiers.new("Solidify", 'SOLIDIFY')
            sol.thickness = thickness * sc
            sol.offset = 1.0  # grow strictly outward so inner face never clips body!
            sol.use_rim = True
            sol.use_even_offset = False  # Prevents acute-corner infinity spikes on open shells!
        if subsurf > 0:
            ss = shell.modifiers.new("Subsurf", 'SUBSURF')
            ss.levels = subsurf
            ss.render_levels = subsurf
        arm_m = shell.modifiers.new("Armature", 'ARMATURE')
        arm_m.object = self.arm
        arm_m.use_deform_preserve_volume = True

        shell.data.materials.clear()
        shell.data.materials.append(mat)
        set_smooth(shell)
        shell["is_studio_shell"] = True
        self.extra_objs.append(shell)
        return shell

    def paint_body_uv_texture(
        self,
        hero_id,
        paint_fn,
        res=1024,
        roughness=0.45,
        metallic=0.0,
        coat=0.0,
        mobile_mat_type=0,
    ):
        """Paint a razor-sharp 1024x1024 UV texture directly onto the Studio body using vectorized
        NumPy coordinates (X, Y, Z, NY, FS) in exact rest space (height=1.69)!"""
        X, Y, Z, NY, FS, MASK = _rasterize_rest_uv_maps(self.body, self.rest_coords, self.poly_fs, res=res, cache_key=self.gender)
        rgb = paint_fn(X, Y, Z, NY, FS)  # float32 (res, res, 3) in sRGB [0..1]
        rgb = np.clip(rgb, 0.0, 1.0).astype(np.float32)
        rgb = _dilate_rgba(rgb, MASK, iters=6)
        self.body_texture_rgb = rgb
        self.body_texture_res = res

        # Write guaranteed-valid 8-bit sRGB PNG to disk via stdlib zlib, load & pack into Blender!
        img_name = f"Tex_{hero_id}_Body"
        if img_name in bpy.data.images:
            bpy.data.images.remove(bpy.data.images[img_name])
        tmp_png = os.path.join(tempfile.gettempdir(), f"ht_{hero_id}_uv.png")
        _write_png_rgb(tmp_png, rgb)
        img = bpy.data.images.load(tmp_png)
        img.name = img_name
        img.colorspace_settings.name = 'sRGB'
        img.pack()
        try:
            os.remove(tmp_png)
        except OSError:
            pass

        mat = bpy.data.materials.new(f"Mat_{hero_id}_Body")
        mat.use_nodes = True
        nt = mat.node_tree
        bsdf = nt.nodes.get("Principled BSDF")
        tex_node = nt.nodes.new("ShaderNodeTexImage")
        tex_node.image = img
        tex_node.interpolation = 'Linear'
        nt.links.new(tex_node.outputs["Color"], bsdf.inputs["Base Color"])
        # Calibrate realistic matte-satin response so skin & comic fabric NEVER look like greasy plastic!
        if int(mobile_mat_type) == 0:
            eff_rough = max(0.70, float(roughness))
            eff_metal = min(0.03, float(metallic))
            eff_coat = 0.0
            eff_spec = 0.24
        elif int(mobile_mat_type) == 1:
            eff_rough = max(0.26, float(roughness))
            eff_metal = float(metallic)
            eff_coat = min(0.32, float(coat))
            eff_spec = 0.45
        else:
            eff_rough = max(0.24, float(roughness))
            eff_metal = float(metallic)
            eff_coat = min(0.55, float(coat))
            eff_spec = 0.48

        bsdf.inputs["Metallic"].default_value = eff_metal
        bsdf.inputs["Roughness"].default_value = eff_rough
        if "Specular IOR Level" in bsdf.inputs:
            bsdf.inputs["Specular IOR Level"].default_value = eff_spec
        if "Coat Weight" in bsdf.inputs:
            bsdf.inputs["Coat Weight"].default_value = eff_coat
        if "Sheen Weight" in bsdf.inputs:
            bsdf.inputs["Sheen Weight"].default_value = 0.0
        mat["mobile_mat_type"] = int(mobile_mat_type)
        mat["mobile_hex"] = "#cccccc"

        self.body.data.materials.clear()
        self.body.data.materials.append(mat)
        return mat

    def paint_eyeballs(self, sclera_hex="#f3f5f8", iris_hex="#2563eb", pupil_hex="#080a0f", glow_hex=None, glow_strength=0.0):
        """Paint crisp realistic eyes (sclera + colored iris + jet-black pupil facing -Y) onto Studio eyeballs!"""
        if glow_hex is not None:
            mat = make_pbr_mat(
                "HeroGlowEyes", glow_hex, metallic=0.0, roughness=0.12, coat=0.7,
                emission_hex=glow_hex, emission_strength=glow_strength, mobile_mat_type=3,
            )
            for eo in (self.eye_l, self.eye_r):
                eo.data.materials.clear()
                eo.data.materials.append(mat)
            return

        mat = make_pbr_mat("HeroEyesVCol", "#ffffff", metallic=0.0, roughness=0.08, coat=0.90, mobile_mat_type=0)
        nt = mat.node_tree
        bsdf = nt.nodes.get("Principled BSDF")
        vc = nt.nodes.new("ShaderNodeVertexColor")
        vc.layer_name = "Col"
        nt.links.new(vc.outputs["Color"], bsdf.inputs["Base Color"])

        sclera = hex_to_srgb(sclera_hex)
        iris = hex_to_srgb(iris_hex)
        pupil = hex_to_srgb(pupil_hex)

        for eo in (self.eye_l, self.eye_r):
            me = eo.data
            pts = [v.co for v in me.vertices]
            center = sum(pts, Vector()) / len(pts)
            col_attr = me.color_attributes.get("Col") or me.color_attributes.new(name="Col", type='BYTE_COLOR', domain='CORNER')
            for poly in me.polygons:
                for li in poly.loop_indices:
                    vi = me.loops[li].vertex_index
                    d = (me.vertices[vi].co - center).normalized()
                    # Eyeball front points along -Y!
                    fwd = -d.y
                    if fwd > 0.955:
                        c = pupil
                    elif fwd > 0.855:
                        c = iris
                    else:
                        c = sclera
                    col_attr.data[li].color = (srgb_to_lin(c[0]), srgb_to_lin(c[1]), srgb_to_lin(c[2]), 1.0)
            me.materials.clear()
            me.materials.append(mat)

    def _bake_body_vertex_colors_for_mobile(self):
        """Sample the painted 1024x1024 UV texture cleanly into the 'Col' vertex color layer
        (with subtle crevice AO) so Mobile WebGL2 receives clean, vibrant matching colors!"""
        if self.body_texture_rgb is None:
            return
        me = self.body.data
        uv_layer = me.uv_layers.active
        if not uv_layer:
            return
        res = self.body_texture_res
        rgb = self.body_texture_rgb

        col_attr = me.color_attributes.get("Col") or me.color_attributes.new(name="Col", type='BYTE_COLOR', domain='CORNER')
        for poly in me.polygons:
            for li in poly.loop_indices:
                uv = uv_layer.data[li].uv
                px = max(0, min(res - 1, int(uv.x * res)))
                py = max(0, min(res - 1, int(uv.y * res)))
                c = rgb[py, px]
                col_attr.data[li].color = (srgb_to_lin(float(c[0])), srgb_to_lin(float(c[1])), srgb_to_lin(float(c[2])), 1.0)

    def _solve_two_bone_ik(self, upper_name, lower_name, target_world, pole_world, twist_deg=0.0):
        """Exact anatomical 1-DOF hinge 2-bone IK solver operating directly on Blender Pose Bones!
        Aligns the upper limb's true anatomical elbow-back / kneecap normal into the IK bend plane
        and hinges the lower limb strictly around the true joint axis — ZERO broken/twisted arms!"""
        pb_u = self.arm.pose.bones.get(upper_name)
        pb_l = self.arm.pose.bones.get(lower_name)
        if not pb_u or not pb_l:
            return
        bpy.context.view_layer.update()

        is_arm = upper_name.startswith("uarm.")
        is_leg = upper_name.startswith("thigh.")

        # Natural anatomical clavicle elevation + subtle horizontal follow-through when raising/reaching an arm!
        if is_arm:
            side = upper_name.split(".")[1]
            pb_c = self.arm.pose.bones.get(f"clavicle.{side}")
            if pb_c:
                sh_pos = (self.arm.matrix_world @ pb_u.head).copy()
                rel_t = Vector(target_world) - sh_pos
                lift = rel_t.z
                sgn = 1.0 if side == "L" else -1.0
                shrug_deg = 0.0
                if lift > -0.02 * self.total_scale:
                    shrug_deg = min(22.0, max(0.0, (lift + 0.02 * self.total_scale) / (0.52 * self.total_scale) * 22.0))
                # Subtle protraction/retraction yaw along Z so reaching forward or back moves the shoulder blade cleanly!
                fwd_yaw = max(-9.0, min(11.0, (-rel_t.y / (0.50 * self.total_scale)) * 9.0))
                if abs(shrug_deg) > 0.2 or abs(fwd_yaw) > 0.2:
                    mc = pb_c.matrix.copy()
                    r_shrug = Matrix.Rotation(math.radians(-sgn * shrug_deg), 3, 'Y')
                    r_yaw = Matrix.Rotation(math.radians(-sgn * fwd_yaw), 3, 'Z')
                    mc_new = (r_yaw @ r_shrug @ mc.to_3x3()).to_4x4()
                    mc_new.translation = mc.translation
                    pb_c.matrix = mc_new
                    bpy.context.view_layer.update()

        A = (self.arm.matrix_world @ pb_u.head).copy()
        T = Vector(target_world)
        P = Vector(pole_world)
        L1 = pb_u.bone.length
        L2 = pb_l.bone.length

        d_vec = T - A
        if d_vec.length < 1e-4:
            return
        d = max(abs(L1 - L2) + 1e-3, min((L1 + L2) * 0.996, d_vec.length))
        u = d_vec.normalized()

        # Bend vector strictly in the plane (A, T, P) pointing toward pole P!
        pole_v = (P - A) - u * (P - A).dot(u)
        if pole_v.length < 1e-4:
            ref = Vector((0.0, 1.0, 0.0)) if is_arm else Vector((0.0, -1.0, 0.0))
            if abs(u.dot(ref)) > 0.9:
                ref = Vector((1.0, 0.0, 0.0))
            pole_v = ref - u * ref.dot(u)
        v_bend = pole_v.normalized()

        cos_a = max(-1.0, min(1.0, (L1 * L1 + d * d - L2 * L2) / (2.0 * L1 * d)))
        sin_a = math.sqrt(max(0.0, 1.0 - cos_a * cos_a))
        M = A + u * (L1 * cos_a) + v_bend * (L1 * sin_a)
        E = A + u * d

        # 1. Orient upper bone (+Y -> dir1) AND align its TRUE anatomical bend-out normal
        #    (rest +Y back-of-elbow for arms; rest -Y front-kneecap for legs!) strictly to v_bend!
        dir1 = (M - A).normalized()
        m_u = pb_u.matrix.copy()
        cur_y1 = (m_u.to_3x3() @ Vector((0.0, 1.0, 0.0))).normalized()
        q1 = cur_y1.rotation_difference(dir1)
        rot1 = q1.to_matrix() @ m_u.to_3x3()

        if is_arm or is_leg:
            rest_u_r = pb_u.bone.matrix_local.to_3x3()
            rest_bend_world = Vector((0.0, 1.0, 0.0)) if is_arm else Vector((0.0, -1.0, 0.0))
            rest_bend_local = (rest_u_r.inverted() @ rest_bend_world).normalized()
            cur_bend = rot1 @ rest_bend_local
            cur_bend_perp = cur_bend - dir1 * cur_bend.dot(dir1)
            tgt_bend_perp = v_bend - dir1 * v_bend.dot(dir1)
            if cur_bend_perp.length > 1e-4 and tgt_bend_perp.length > 1e-4:
                q_align = cur_bend_perp.normalized().rotation_difference(tgt_bend_perp.normalized())
                rot1 = q_align.to_matrix() @ rot1

        if abs(twist_deg) > 1e-4:
            rot1 = Matrix.Rotation(math.radians(twist_deg), 3, dir1) @ rot1
        m_u_new = rot1.to_4x4()
        m_u_new.translation = A
        pb_u.matrix = self.arm.matrix_world.inverted() @ m_u_new
        bpy.context.view_layer.update()

        # 2. Orient lower bone STRICTLY as a clean 1-DOF hinge from upper bone (ZERO elbow/knee axial twist!)
        dir2 = (E - M).normalized()
        m_l = pb_l.matrix.copy()
        cur_y2 = (m_l.to_3x3() @ Vector((0.0, 1.0, 0.0))).normalized()
        q2 = cur_y2.rotation_difference(dir2)
        rot2 = q2.to_matrix() @ m_l.to_3x3()
        m_l_new = rot2.to_4x4()
        m_l_new.translation = M
        pb_l.matrix = self.arm.matrix_world.inverted() @ m_l_new
        bpy.context.view_layer.update()

    def _level_foot_bone(self, side="L", pitch_deg=0.0):
        """Rotate foot.{side} cleanly along its shin's forward plane so the sole sits 100% FLAT horizontally
        with ZERO sideways ankle snap — even in ultra-deep Spider-Man / Wolverine crouches!"""
        pb_f = self.arm.pose.bones.get(f"foot.{side}")
        pb_s = self.arm.pose.bones.get(f"shin.{side}")
        if not pb_f:
            return
        bpy.context.view_layer.update()
        # Measure the exact local vector that pointed straight WORLD +Z in rest pose!
        rest_r = pb_f.bone.matrix_local.to_3x3()
        rest_up_local = (rest_r.inverted() @ Vector((0.0, 0.0, 1.0))).normalized()
        rest_fwd_world = (rest_r @ Vector((0.0, 1.0, 0.0))).normalized()
        rest_slope_rad = math.asin(max(-0.99, min(0.99, rest_fwd_world.z)))

        m_f = pb_f.matrix.copy()
        cur_y = (m_f.to_3x3() @ Vector((0.0, 1.0, 0.0))).normalized()

        # Derive true horizontal forward heading from the SHIN/KNEE front direction (never singular when shin pitches!)
        horiz_y = Vector((0.0, 0.0, 0.0))
        if pb_s:
            sr_rest = pb_s.bone.matrix_local.to_3x3()
            # In rest pose, shin front faces -Y (with slight natural outward toe angle)
            sgn = 1.0 if side == "L" else -1.0
            shin_fwd_local = (sr_rest.inverted() @ Vector((sgn * 0.14, -0.99, 0.0))).normalized()
            shin_fwd_w = pb_s.matrix.to_3x3() @ shin_fwd_local
            horiz_y = Vector((shin_fwd_w.x, shin_fwd_w.y, 0.0))
            if horiz_y.length < 0.15:
                # Fallback if shin front itself is near-vertical: use shin's knee-to-ankle negated horizontal vector!
                shin_vec = pb_s.head - pb_s.tail
                horiz_y = Vector((shin_vec.x, shin_vec.y, 0.0))
        if horiz_y.length < 1e-4:
            horiz_y = Vector((cur_y.x, cur_y.y, 0.0))
        if horiz_y.length < 1e-4:
            horiz_y = Vector((0.0, -1.0, 0.0))
        horiz_y.normalize()

        tgt_slope = rest_slope_rad + math.radians(pitch_deg)
        tgt_y = (horiz_y * math.cos(tgt_slope) + Vector((0.0, 0.0, math.sin(tgt_slope)))).normalized()
        q_lvl = cur_y.rotation_difference(tgt_y)
        rot_f = q_lvl.to_matrix() @ m_f.to_3x3()

        # Align the boot's TRUE rest-up vector straight back to World +Z (eliminates sideways foot roll!)
        cur_up = (rot_f @ rest_up_local).normalized()
        up_proj = Vector((0.0, 0.0, 1.0)) - tgt_y * tgt_y.z
        cur_up_perp = cur_up - tgt_y * cur_up.dot(tgt_y)
        if up_proj.length > 1e-4 and cur_up_perp.length > 1e-4:
            q_roll = cur_up_perp.normalized().rotation_difference(up_proj.normalized())
            rot_f = q_roll.to_matrix() @ rot_f

        m_new = rot_f.to_4x4()
        m_new.translation = m_f.translation
        pb_f.matrix = m_new
        bpy.context.view_layer.update()

    def pose_and_finalize(
        self,
        pose_angles=None,
        target_scale=0.88,
        floor_z=0.0,
        pelvis_offset=None,
        ik_targets=None,
        level_feet=None,
        hand_twists=None,
    ):
        """Pose the unified armature (supporting Euler torso/head/clavicle poses, pelvis drop/shift,
        exact analytic 2-bone IK for dynamic heroic arm/leg poses, and automatic flat-foot leveling!),
        apply modifiers cleanly, scale to tabletop miniature height, and ground soles at floor_z!

        Note on coordinates for `pelvis_offset` and `ik_targets`:
        Specify targets in MORPHED HERO SPACE (feet at Z=0, hips ~0.85*hs, shoulders ~1.35*hs, head ~1.70*hs,
        where `hs = hero.total_scale`, facing -Y, Left is +X, Right is -X)!
        `ik_targets` keys: 'arm.L', 'arm.R', 'leg.L', 'leg.R' -> dict(target=(x,y,z), pole=(x,y,z), twist=0.0)
        `hand_twists`: dict like {'L': deg, 'R': deg} twisting forearm/hand around arm axis after IK!
        """
        all_rigged = [self.body, self.eye_l, self.eye_r] + self.teeth_objs + self.extra_objs

        bpy.context.view_layer.objects.active = self.arm
        bpy.ops.object.mode_set(mode='POSE')

        # 1. Optional pelvis world-space drop/shift (crucial for deep heroic crouches & lunges!)
        if pelvis_offset is not None:
            pb_pel = self.arm.pose.bones.get("pelvis")
            if pb_pel:
                rest_r = pb_pel.bone.matrix_local.to_3x3()
                pb_pel.location = rest_r.inverted() @ Vector(pelvis_offset)

        # 2. Apply Euler pose angles for torso, head, clavicles, and any non-IK limbs
        if pose_angles:
            for bname, deg_xyz in pose_angles.items():
                pb = self.arm.pose.bones.get(bname)
                if pb:
                    pb.rotation_mode = 'XYZ'
                    pb.rotation_euler = Euler(tuple(math.radians(a) for a in deg_xyz), 'XYZ')
        bpy.context.view_layer.update()

        # 3. Analytic 2-bone IK for limbs (exact heroic poses: Spider-Man perch, Thor hoist, Cap lunge!)
        if ik_targets:
            ik_map = {
                "arm.L": ("uarm.L", "farm.L"),
                "arm.R": ("uarm.R", "farm.R"),
                "leg.L": ("thigh.L", "shin.L"),
                "leg.R": ("thigh.R", "shin.R"),
            }
            for limb_key, cfg in ik_targets.items():
                if limb_key not in ik_map:
                    continue
                u_bn, l_bn = ik_map[limb_key]
                self._solve_two_bone_ik(
                    u_bn, l_bn,
                    cfg["target"], cfg["pole"],
                    twist_deg=float(cfg.get("twist", 0.0)),
                )
                # Optional wrist/hand fine Euler override AFTER arm IK
                if "hand_euler" in cfg and limb_key.startswith("arm."):
                    side = limb_key.split(".")[1]
                    pb_h = self.arm.pose.bones.get(f"hand.{side}")
                    if pb_h:
                        pb_h.rotation_mode = 'XYZ'
                        pb_h.rotation_euler = Euler(tuple(math.radians(a) for a in cfg["hand_euler"]), 'XYZ')
                        bpy.context.view_layer.update()

        # 4. Anatomical forearm pronation-supination twist AFTER IK (clamped to +-32 deg on forearm
        #    so the elbow NEVER wrings out into a broken candy-wrapper; remainder rolls cleanly at wrist!)
        if hand_twists:
            for side, deg in hand_twists.items():
                if abs(deg) <= 1e-4:
                    continue
                farm_deg = max(-32.0, min(32.0, float(deg)))
                wrist_deg = float(deg) - farm_deg
                pb_f = self.arm.pose.bones.get(f"farm.{side}")
                if pb_f and abs(farm_deg) > 1e-4:
                    m_f = pb_f.matrix.copy()
                    ax_y = (m_f.to_3x3() @ Vector((0.0, 1.0, 0.0))).normalized()
                    rot_new = Matrix.Rotation(math.radians(farm_deg), 3, ax_y) @ m_f.to_3x3()
                    m_new = rot_new.to_4x4()
                    m_new.translation = m_f.translation
                    pb_f.matrix = m_new
                    bpy.context.view_layer.update()
                pb_h = self.arm.pose.bones.get(f"hand.{side}")
                if pb_h and abs(wrist_deg) > 1e-4:
                    m_h = pb_h.matrix.copy()
                    ax_hy = (m_h.to_3x3() @ Vector((0.0, 1.0, 0.0))).normalized()
                    rot_h = Matrix.Rotation(math.radians(wrist_deg), 3, ax_hy) @ m_h.to_3x3()
                    mh_new = rot_h.to_4x4()
                    mh_new.translation = m_h.translation
                    pb_h.matrix = mh_new
                    bpy.context.view_layer.update()

        # 5. Automatic horizontal flat-foot leveling AFTER leg IK!
        if level_feet:
            if isinstance(level_feet, dict):
                for side, pitch in level_feet.items():
                    self._level_foot_bone(side, pitch_deg=float(pitch))
            else:
                for side in level_feet:
                    self._level_foot_bone(side, pitch_deg=0.0)

        # 6. Automatic Swing-Twist Deltoid Alignment (100% swing + 25% axial twist -> ZERO shoulder pinch!)
        self._align_deltoid_swing_twist_bones()

        bpy.ops.object.mode_set(mode='OBJECT')
        bpy.context.view_layer.update()

        # Snapshot posed bone world transforms BEFORE removing armature
        posed_bones = {}
        for pb in self.arm.pose.bones:
            posed_bones[pb.name] = {
                "head": (self.arm.matrix_world @ pb.head).copy(),
                "tail": (self.arm.matrix_world @ pb.tail).copy(),
                "matrix": (self.arm.matrix_world @ pb.matrix).copy(),
            }

        # Apply Solidify + Subsurf + Armature modifiers in clean stack order on every rigged object!
        for o in all_rigged:
            if o.name not in bpy.data.objects:
                continue
            bpy.ops.object.select_all(action='DESELECT')
            o.select_set(True)
            bpy.context.view_layer.objects.active = o
            for m in list(o.modifiers):
                bpy.ops.object.modifier_apply(modifier=m.name)
            o.parent = None
            set_smooth(o)

        # Remove armature object cleanly
        bpy.data.objects.remove(self.arm, do_unlink=True)
        self.arm = None

        # Pose-space anatomical elbow/bicep corrective sculpting (crisp olecranon elbow corner + flexed bicep peak!)
        self._apply_pose_space_arm_correctives(posed_bones)

        # Sample UV texture into 'Col' vertex colors for Mobile WebGL2 export
        self._bake_body_vertex_colors_for_mobile()

        # Scale cleanly to tabletop miniature height + ground LOWEST sole across body & boots to floor_z!
        min_z = min(
            min(v.co.z for v in o.data.vertices)
            for o in all_rigged
            if o.type == 'MESH' and len(o.data.vertices) > 0
            and (o is self.body or "boot" in o.name.lower() or "sole" in o.name.lower())
        )
        for o in all_rigged:
            for v in o.data.vertices:
                v.co.z = (v.co.z - min_z) * target_scale + floor_z
                v.co.x *= target_scale
                v.co.y *= target_scale
            o.data.update()

        for binfo in posed_bones.values():
            h = binfo["head"]
            t = binfo["tail"]
            binfo["head"] = Vector((h.x * target_scale, h.y * target_scale, (h.z - min_z) * target_scale + floor_z))
            binfo["tail"] = Vector((t.x * target_scale, t.y * target_scale, (t.z - min_z) * target_scale + floor_z))
            m4 = binfo["matrix"].copy()
            m4.translation = binfo["head"].copy()
            binfo["matrix"] = m4

        self.all_objs = list(all_rigged)
        self.posed_bones = posed_bones
        return posed_bones

    def _align_deltoid_swing_twist_bones(self):
        """Pose `uarm_deltoid.{side}` using exact Swing-Twist decomposition of `uarm.{side}` relative to
        `clavicle.{side}`: receives 100% of the humerus swing + only 25% of the axial twist!
        Eliminates upper-arm candy-wrapper pinching when arms hoist overhead or twist outward."""
        bpy.context.view_layer.update()
        for side in ("L", "R"):
            pb_c = self.arm.pose.bones.get(f"clavicle.{side}")
            pb_u = self.arm.pose.bones.get(f"uarm.{side}")
            pb_d = self.arm.pose.bones.get(f"uarm_deltoid.{side}")
            if not (pb_c and pb_u and pb_d):
                continue

            # Rest orientation of uarm carried purely by posed clavicle (0 local rotation at shoulder!)
            rc_rest = pb_c.bone.matrix_local.to_3x3()
            ru_rest = pb_u.bone.matrix_local.to_3x3()
            rd_rest = pb_d.bone.matrix_local.to_3x3()
            # Carry uarm_deltoid rest frame rigidly with posed clavicle
            r_clav_delta = pb_c.matrix.to_3x3() @ rc_rest.inverted()
            r_base = r_clav_delta @ rd_rest

            # Shortest-arc SWING from carried rest axis -> final posed uarm axis!
            y_base = (r_base @ Vector((0.0, 1.0, 0.0))).normalized()
            y_target = (pb_u.matrix.to_3x3() @ Vector((0.0, 1.0, 0.0))).normalized()
            q_swing = y_base.rotation_difference(y_target)
            r_swing = q_swing.to_matrix() @ r_base

            # Measure pure axial TWIST angle between r_swing and posed uarm around y_target
            x_swing = (r_swing @ Vector((1.0, 0.0, 0.0))).normalized()
            x_uarm = (pb_u.matrix.to_3x3() @ (ru_rest.inverted() @ (rd_rest @ Vector((1.0, 0.0, 0.0))))).normalized()
            x_uarm = (x_uarm - y_target * x_uarm.dot(y_target))
            if x_uarm.length > 1e-4:
                x_uarm.normalize()
                sin_t = y_target.dot(x_swing.cross(x_uarm))
                cos_t = max(-1.0, min(1.0, x_swing.dot(x_uarm)))
                twist_rad = math.atan2(sin_t, cos_t)
            else:
                twist_rad = 0.0

            # Deltoid takes 100% swing + gentle 22% of axial twist!
            r_delt = Matrix.Rotation(twist_rad * 0.22, 3, y_target) @ r_swing
            m_d = r_delt.to_4x4()
            m_d.translation = pb_u.matrix.translation.copy()
            pb_d.matrix = m_d
        bpy.context.view_layer.update()

    def _apply_pose_space_arm_correctives(self, posed_bones):
        """Pose-Space Deformer (PSD) applied seamlessly to HeroBody AND tight studio clothing shells:
        When an elbow flexes (>18 deg), sharpens the outer bony olecranon elbow point, bulges the flexed
        bicep peak cleanly, and maintains upper-forearm brachioradialis fullness — eliminating rubber-hose arcs!"""
        bulk_map = {
            "brute":         1.20,
            "stocky":        1.10,
            "heroic":        1.00,
            "athletic":      0.75,
            "agile":         0.62,
            "female_heroic": 0.45,
            "female_agile":  0.38,
        }
        bm = bulk_map.get(self.archetype, 0.75)
        sc = self.total_scale
        targets = [self.body] + [o for o in self.extra_objs if o.name in bpy.data.objects and o.get("is_studio_shell")]

        for side in ("L", "R"):
            bu = posed_bones.get(f"uarm.{side}")
            bf = posed_bones.get(f"farm.{side}")
            if not (bu and bf):
                continue
            sh = bu["head"]
            el = bu["tail"]
            wr = bf["tail"]
            u_vec = el - sh
            f_vec = wr - el
            L_u = max(1e-5, u_vec.length)
            L_f = max(1e-5, f_vec.length)
            u_dir = u_vec / L_u
            f_dir = f_vec / L_f
            cos_ang = max(-1.0, min(1.0, (-u_dir).dot(f_dir)))
            bend_deg = 180.0 - math.degrees(math.acos(cos_ang))
            if bend_deg < 18.0:
                continue
            flex = min(1.0, (bend_deg - 18.0) / 82.0)

            out_el = (u_dir - f_dir)
            if out_el.length < 1e-4:
                continue
            out_el.normalize()
            in_el = -out_el
            # Flexion plane inner normal perpendicular to upper arm (points directly toward flexed forearm -> bicep peak!)
            bicep_n = (f_dir - u_dir * f_dir.dot(u_dir))
            if bicep_n.length < 1e-4:
                bicep_n = in_el
            else:
                bicep_n.normalize()

            arm_rad_limit = 0.145 * sc * max(1.0, bm)
            for obj in targets:
                if obj.type != 'MESH':
                    continue
                changed = False
                for v in obj.data.vertices:
                    p = v.co
                    # Quick bounding reject relative to elbow/upper-arm
                    d_el_v = p - el
                    d_el = d_el_v.length
                    dp = Vector((0.0, 0.0, 0.0))

                    # 1. Crisp outer bony olecranon elbow corner
                    if d_el < 0.095 * sc:
                        out_dot = d_el_v.dot(out_el)
                        if out_dot > 0.008 * sc:
                            lat_d = (d_el_v - out_el * out_dot).length
                            w_el = math.exp(-((lat_d / (0.036 * sc)) ** 2)) * math.exp(-(((out_dot - 0.042 * sc) / (0.045 * sc)) ** 2))
                            dp += out_el * (0.0115 * sc * flex * w_el)

                    # 2. Flexed bicep peak bulge on inner upper arm
                    tu = (p - sh).dot(u_dir) / L_u
                    if 0.22 < tu < 0.84:
                        proj_u = sh + u_dir * (tu * L_u)
                        rv = p - proj_u
                        rl = rv.length
                        if 1e-4 < rl < arm_rad_limit:
                            b_dot = (rv / rl).dot(bicep_n)
                            if b_dot > 0.15:
                                w_b = math.exp(-(((tu - 0.54) / 0.19) ** 2)) * ((b_dot - 0.15) / 0.85) ** 1.3
                                dp += bicep_n * (0.0115 * sc * bm * flex * w_b)

                    # 3. Proximal forearm brachioradialis fullness near crease
                    tf = (p - el).dot(f_dir) / L_f
                    if 0.08 < tf < 0.52:
                        proj_f = el + f_dir * (tf * L_f)
                        rv_f = p - proj_f
                        rl_f = rv_f.length
                        if 1e-4 < rl_f < arm_rad_limit:
                            w_f = math.exp(-(((tf - 0.24) / 0.14) ** 2))
                            dp += (rv_f / rl_f) * (0.0048 * sc * bm * flex * w_f)

                    if dp.length_squared > 1e-12:
                        v.co = p + dp
                        changed = True
                if changed:
                    obj.data.update()

    def get_posed_mesh_bounds(self, obj_filter=None):
        """Query exact world-space bounding box of posed character (or filtered sub-mesh) for exact prop alignment!"""
        pts = []
        for o in self.all_objs:
            if o.type != 'MESH':
                continue
            if obj_filter is not None and not obj_filter(o.name):
                continue
            for v in o.data.vertices:
                pts.append(v.co)
        if not pts:
            return {"min": Vector(), "max": Vector(), "center": Vector()}
        mn = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
        mx = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
        return {"min": mn, "max": mx, "center": (mn + mx) * 0.5}

    def add_post_prop(self, obj):
        self.all_objs.append(obj)
        return obj


# ---------------------------------------------------------------------------
# Reusable Clean Studio Accessories (Hair Shells, Flowing Capes, Belts, Weapons)
# ---------------------------------------------------------------------------

def add_sphere_part(name, center, radius, mat, segs=16, rings=12, scale_vec=(1.0, 1.0, 1.0), rot_mat=None):
    bm = bmesh.new()
    ret = bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=rings, radius=radius)
    sm = Matrix.Diagonal((scale_vec[0], scale_vec[1], scale_vec[2], 1.0))
    rm = rot_mat.to_4x4() if rot_mat is not None else Matrix.Identity(4)
    bmesh.ops.transform(bm, matrix=Matrix.Translation(Vector(center)) @ rm @ sm, verts=ret["verts"])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    md = bpy.data.meshes.new(name)
    bm.to_mesh(md)
    bm.free()
    obj = bpy.data.objects.new(name, md)
    link_obj(obj)
    obj.data.materials.append(mat)
    set_smooth(obj)
    return obj

def build_flowing_cape(
    name,
    sh_L,
    sh_R,
    neck_pos,
    mat,
    length=1.18,
    top_w_mult=0.92,
    bot_w=0.90,
    back_sweep=0.38,
    side_sway=0.14,
    folds=6,
    fold_amp=0.046,
    thickness=0.011,
    floor_clear=0.045,
    shoulder_drape=True,
):
    """Build a natural, properly shoulder-seated, billowing comic superhero cape!
    The top collar seam (tv=0) physically anchors across the back of the neck and forward onto
    the collarbones/shoulder tops (ZERO floating cardboard corners sticking up beside the ears!),
    arcs snugly over the upper shoulder blades, and cascades down in rich organic wind folds."""
    # Level both shoulder anchor heights safely to the natural collar line (never lifted beside an ear when an arm raises!)
    base_sh_z = min(sh_L.z, sh_R.z)
    clamped_L = Vector((sh_L.x, sh_L.y, min(sh_L.z, base_sh_z + 0.025)))
    clamped_R = Vector((sh_R.x, sh_R.y, min(sh_R.z, base_sh_z + 0.025)))
    sh_mid = (clamped_L + clamped_R) * 0.5
    sh_vec = clamped_L - clamped_R
    # Cape starts neatly across the inner/mid trapezius & shoulder clasps (NOT floating past outer deltoids!)
    half_top = max(0.11, min(0.18, sh_vec.length * 0.5 * min(top_w_mult, 0.96)))
    sh_dir = Vector((sh_vec.x, sh_vec.y, 0.0))
    if sh_dir.length < 1e-4:
        sh_dir = Vector((1.0, 0.0, 0.0))
    sh_dir.normalize()
    back_dir = Vector((-sh_dir.y, sh_dir.x, 0.0))
    if back_dir.y < 0:
        back_dir = -back_dir
    back_dir.normalize()

    # Anchor center cleanly at base of neck/traps (strictly BELOW chin/ear height!)
    collar_z = min(neck_pos.z - 0.015, base_sh_z + 0.042)
    back_origin = Vector((neck_pos.x * 0.55 + sh_mid.x * 0.45, neck_pos.y * 0.55 + sh_mid.y * 0.45, collar_z))

    u_segs = 28
    v_segs = 20
    bm = bmesh.new()
    grid = []
    for iv in range(v_segs + 1):
        tv = iv / float(v_segs)
        row = []
        # Smoothly widen from fitted shoulder yoke (tv=0) -> full shoulder width (tv=0.14) -> sweeping hem (tv=1.0)
        if tv < 0.14:
            st = tv / 0.14
            hw = half_top * (0.86 + 0.24 * st)
        else:
            st = (tv - 0.14) / 0.86
            hw = half_top * 1.10 + (bot_w * 0.5 - half_top * 1.10) * (st ** 0.82)

        # Draped shoulder-over-back vertical & depth profile:
        # tv=0.00: anchored snugly forward on collarbones / clasps (below traps, tucked onto chest/neck!)
        # tv=0.07: gently crests over top of shoulders/traps (+1.2cm max, ZERO tall rigid flaps!)
        # tv=0.16..1.0: drops cleanly behind upper back blades and billows gracefully back & sideways!
        if tv < 0.16:
            st = tv / 0.16
            # Smooth quadratic shoulder cap arch
            z_profile = collar_z + 0.014 * math.sin(st * math.pi) - 0.095 * (st ** 1.65)
            # Transitions smoothly from tucked front/neck collar -> clearing upper back (+0.095m behind spine center!)
            y_profile = -0.015 * (1.0 - st) ** 1.6 + 0.105 * (st ** 0.85)
        else:
            st = (tv - 0.16) / 0.84
            z_profile = (collar_z - 0.095) - (length - 0.095) * (st ** 0.96)
            y_profile = 0.105 + back_sweep * (st ** 1.18) + 0.055 * math.sin(st * math.pi * 0.95)

        wind_side = side_sway * (max(0.0, tv - 0.10) / 0.90) ** 1.35

        for iu in range(u_segs + 1):
            tu = (iu / float(u_segs)) * 2.0 - 1.0  # -1..+1
            tu2 = tu * tu
            # U-shaped collarbone drape at tv near 0: outer edges tuck FORWARD & slightly DOWN onto shoulder clasps!
            drape_w = max(0.0, 1.0 - tv / 0.24) ** 1.8
            if shoulder_drape:
                edge_fwd = -0.088 * drape_w * tu2 - 0.018 * drape_w * (1.0 - tu2)
                edge_dz  = -0.036 * drape_w * tu2
            else:
                edge_fwd = -0.035 * drape_w * tu2
                edge_dz  = -0.018 * drape_w * tu2

            # Rich organic drapery folds growing strictly BELOW the shoulder yoke (tv > 0.12)!
            fold_env = max(0.0, (tv - 0.10) / 0.90)
            fold1 = math.sin(tu * math.pi * folds * 0.5 + tv * 0.85) * fold_amp * (fold_env ** 0.95)
            fold2 = math.cos(tu * math.pi * (folds - 1.5) * 0.5 - tv * 1.35) * (fold_amp * 0.40) * (fold_env ** 1.15)
            edge_curl_y = 0.042 * (tu ** 4) * (fold_env ** 1.2)
            edge_lift_z = 0.048 * tu2 * (fold_env ** 1.7)
            hem_wave_z = -0.020 * math.cos(tu * math.pi * folds * 0.5) * (fold_env ** 1.9)

            pt = (
                Vector((back_origin.x, back_origin.y, z_profile))
                + sh_dir * (tu * hw + wind_side)
                + back_dir * (y_profile + edge_fwd + fold1 + fold2 + edge_curl_y)
            )
            pt.z = max(floor_clear, z_profile + edge_dz + edge_lift_z + hem_wave_z)
            row.append(bm.verts.new(pt))
        grid.append(row)

    for iv in range(v_segs):
        for iu in range(u_segs):
            bm.faces.new((grid[iv][iu], grid[iv][iu + 1], grid[iv + 1][iu + 1], grid[iv + 1][iu]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    md = bpy.data.meshes.new(name)
    bm.to_mesh(md)
    bm.free()
    obj = bpy.data.objects.new(name, md)
    link_obj(obj)
    obj.data.materials.append(mat)
    sol = obj.modifiers.new("Solidify", 'SOLIDIFY')
    sol.thickness = thickness
    sol.offset = 0.0
    sol.use_rim = True
    sol.use_even_offset = False
    apply_modifiers(obj)
    set_smooth(obj)
    return obj


def build_sculpted_hair_shell(hero, style, mat_hair):
    """Build clean, comic-accurate organic sculpted hair molded tightly to the ACTUAL morphed Studio skull
    (using exact vertex head bounds — NO vertical piano-key tubes, NO floating comb!), skinned to 'head'."""
    hb = hero.get_head_bounds()
    hc = hb["center"]
    hw = hb["width"] * 0.5
    hd = hb["depth"] * 0.5
    hh = hb["height"]
    crown_z = hb["max_z"]
    brow_z  = hb["eye_z"] + hh * 0.14
    front_y = hb["min_y"]
    back_y  = hb["max_y"]
    bm = bmesh.new()

    def _add_lock(pts, radii, flat_ratio=0.58):
        """Smooth tapered sculpted comic hair ribbon/lock."""
        segs = 7
        rings = []
        for idx, (pt, rad) in enumerate(zip(pts, radii)):
            if idx == 0:
                t_dir = (pts[1] - pts[0]).normalized()
            elif idx == len(pts) - 1:
                t_dir = (pts[-1] - pts[-2]).normalized()
            else:
                t_dir = (pts[idx + 1] - pts[idx - 1]).normalized()
            ref = Vector((0, 1, 0)) if abs(t_dir.y) < 0.85 else Vector((1, 0, 0))
            ax = ref.cross(t_dir).normalized()
            ay = t_dir.cross(ax).normalized()
            ring = []
            for k in range(segs):
                a = 2.0 * math.pi * k / segs
                rx = rad * 1.45 * math.cos(a)
                ry = rad * flat_ratio * math.sin(a)
                ring.append(bm.verts.new(pt + ax * rx + ay * ry))
            rings.append(ring)
        for ri in range(len(rings) - 1):
            ra, rb = rings[ri], rings[ri + 1]
            for k in range(segs):
                nk = (k + 1) % segs
                bm.faces.new((ra[k], ra[nk], rb[nk], rb[k]))
        bm.faces.new(list(reversed(rings[0])))
        bm.faces.new(rings[-1])

    if style == "hulk_shaggy":
        # Classic Tousled Comic Hulk Hair: thick sculpted base dome + overlapping sweeping angled tufts
        # across brow, temples, and nape (ZERO vertical piano-key tubes, ZERO weird ponytail!)
        hero.extract_shell(
            "HulkHairCap",
            lambda rx, ry, rz, fs: (fs in FS_HEAD_ALL) and (
                (rz > 1.608 and ry > -0.140)
                or (rz > 1.540 and ry > -0.040)
                or (rz > 1.495 and ry > 0.008)
            ),
            mat_hair, offset=0.006, thickness=0.018, smooth_iters=2,
        )
        # Natural overlapping angled tousled brow tufts (varied angles & lengths, tightly hugging forehead!)
        bang_specs = [
            (-0.78, -0.92, -0.02, 0.25),
            (-0.52, -0.62,  0.03, 0.29),
            (-0.26, -0.34, -0.04, 0.30),
            ( 0.00,  0.06,  0.01, 0.31),
            ( 0.28,  0.38, -0.03, 0.30),
            ( 0.56,  0.68,  0.02, 0.28),
            ( 0.80,  0.94, -0.02, 0.24),
        ]
        for u0, u1, dz_var, rad_m in bang_specs:
            p0 = Vector((u0 * hw * 0.82, hc.y - hd * 0.12, crown_z - hh * 0.03))
            p1 = Vector(((u0 + u1) * 0.5 * hw * 0.96, front_y + hd * (0.14 + 0.42 * u0 * u0), brow_z + hh * 0.14))
            p2 = Vector((u1 * hw * 0.98, front_y + hd * (0.08 + 0.48 * u1 * u1), brow_z + hh * dz_var))
            _add_lock([p0, p1, p2], [hw * rad_m, hw * rad_m * 0.95, hw * 0.08], flat_ratio=0.52)
        # Thick cropped tousled side & nape hair tufts hugging the lower skull (NO ponytail!)
        for i in range(9):
            u = (i / 8.0) * 2.0 - 1.0
            ang = u * 1.45
            sx = math.sin(ang)
            cy = math.cos(ang)
            p0 = Vector((sx * hw * 0.88, hc.y + cy * hd * 0.65, hc.z + hh * 0.18))
            p1 = Vector((sx * hw * 1.02, hc.y + cy * hd * 0.92, hc.z - hh * 0.06))
            p2 = Vector((sx * hw * 0.94, hc.y + cy * hd * 0.86, hb["min_z"] + hh * 0.14))
            _add_lock([p0, p1, p2], [hw * 0.26, hw * 0.24, hw * 0.09], flat_ratio=0.55)
    elif style == "thor_long":
        # Flowing windswept cohesive S-curved golden Asgardian hair cascading over shoulders & upper back!
        # Inner solid volume curtain molded tightly around back of skull + layered sweeping wave locks (ZERO stiff sticks!)
        u_s, v_s = 16, 12
        hgrid = []
        for iv in range(v_s + 1):
            tv = iv / float(v_s)
            row = []
            # Natural wind-swept S-curve flowing down past neck & over upper back
            z_h = (hc.z + hh * 0.14) - (hh * 1.18) * (tv ** 0.95)
            y_curve = (back_y - hd * 0.12) + hd * (0.28 * tv + 0.34 * (tv ** 1.5)) + hd * 0.14 * math.sin(tv * math.pi * 1.4)
            x_wind = hw * 0.36 * (tv ** 1.35)
            arc_span = 1.24 + 0.18 * tv
            rad_x = hw * (1.02 + 0.38 * (tv ** 0.85))
            for iu in range(u_s + 1):
                tu = (iu / float(u_s)) * 2.0 - 1.0
                ang = tu * arc_span
                # Sculpted layered hair-wave ridges (NOT separate rods!)
                wave = 0.012 * hw * 8.0 * math.sin(tu * math.pi * 4.5 + tv * 2.2) * (0.25 + 0.75 * tv)
                taper_z = -hh * 0.14 * (1.0 - tu * tu) * (tv ** 1.6)
                px = math.sin(ang) * rad_x + x_wind
                py = hc.y + math.cos(ang) * hd * (0.68 + 0.32 * tv) + (y_curve - back_y) + wave
                row.append(bm.verts.new(Vector((px, py, z_h + taper_z))))
            hgrid.append(row)
        for iv in range(v_s):
            for iu in range(u_s):
                bm.faces.new((hgrid[iv][iu], hgrid[iv][iu + 1], hgrid[iv + 1][iu + 1], hgrid[iv + 1][iu]))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        # Solidify cleanly into a lush sculpted flowing hair volume
        md_tmp = bpy.data.meshes.new(f"Hair_{style}")
        bm.to_mesh(md_tmp)
        bm.free()
        obj = bpy.data.objects.new(f"Hair_{style}", md_tmp)
        link_obj(obj)
        obj.data.materials.append(mat_hair)
        sol = obj.modifiers.new("Solidify", 'SOLIDIFY')
        sol.thickness = 0.022 * hero.total_scale
        sol.offset = 0.0
        sol.use_even_offset = False
        apply_modifiers(obj)
        set_smooth(obj)
        hero.attach_rigid_to_bone(obj, "head")
        return obj
    elif style == "loki_swept":
        # Sleek swept-back raven-black Loki locks framing neck & collar cleanly!
        for i in range(11):
            u = (i / 10.0) * 2.0 - 1.0
            ang = u * 1.22
            p0 = Vector((math.sin(ang) * hw * 0.92, hc.y + math.cos(ang) * hd * 0.56, hc.z + hh * 0.10))
            p1 = Vector((math.sin(ang) * hw * 1.08, back_y + hd * 0.16, hc.z - hh * 0.24))
            p2 = Vector((math.sin(ang) * hw * 1.16, back_y + hd * 0.30, hb["min_z"] - hh * 0.28))
            _add_lock([p0, p1, p2], [hw * 0.19, hw * 0.21, hw * 0.06], flat_ratio=0.52)
    elif style in ("female_long_flowing", "female_swept_back"):
        # Cohesive sculpted comic superheroine hair: snug crown cap + flowing volumetric S-curved
        # hair curtain + sculpted side temple framing locks (ZERO separate spaghetti tubes!)
        dz = hero.z_shift_head
        hero.extract_shell(
            f"HairCap_{style}",
            lambda rx, ry, rz, fs: (fs in FS_HEAD_ALL) and (
                ((rz - dz) > 1.602 and ry > -0.118)
                or ((rz - dz) > 1.545 and ry > -0.048)
                or ((rz - dz) > 1.490 and ry > 0.005)
            ),
            mat_hair, offset=0.0055, thickness=0.015, smooth_iters=3,
        )
        is_long = (style == "female_long_flowing")
        u_s, v_s = 18, 14
        hgrid = []
        drop_mult = 1.68 if is_long else 1.08
        sweep_mult = 0.56 if is_long else 0.72
        wind_mult = 0.34 if is_long else 0.24
        for iv in range(v_s + 1):
            tv = iv / float(v_s)
            row = []
            z_h = (crown_z - hh * 0.04) - (hh * drop_mult) * (tv ** 0.94)
            y_curve = (hc.y + hd * 0.32) + hd * (0.58 * tv + sweep_mult * (tv ** 1.45)) + hd * 0.14 * math.sin(tv * math.pi * 1.5)
            x_wind = hw * wind_mult * (tv ** 1.35)
            arc_span = 1.38 + (0.20 if is_long else 0.08) * tv
            rad_x = hw * (1.06 + (0.52 if is_long else 0.28) * (tv ** 0.85))
            for iu in range(u_s + 1):
                tu = (iu / float(u_s)) * 2.0 - 1.0
                ang = tu * arc_span
                wave = 0.011 * hw * 8.0 * math.sin(tu * math.pi * 4.5 + tv * 2.6) * (0.22 + 0.78 * tv)
                taper_z = -hh * (0.18 if is_long else 0.12) * (1.0 - tu * tu) * (tv ** 1.5)
                px = math.sin(ang) * rad_x + x_wind
                py = hc.y + math.cos(ang) * hd * (0.64 + 0.34 * tv) + (y_curve - (hc.y + hd * 0.64)) + wave
                row.append(bm.verts.new(Vector((px, py, z_h + taper_z))))
            hgrid.append(row)
        for iv in range(v_s):
            for iu in range(u_s):
                bm.faces.new((hgrid[iv][iu], hgrid[iv][iu + 1], hgrid[iv + 1][iu + 1], hgrid[iv + 1][iu]))
        # Sweeping front temple framing locks (2 per side) blending smoothly from part into back curtain
        for sgn in (-1.0, 1.0):
            p0 = Vector((sgn * hw * 0.16, front_y + hd * 0.24, crown_z + hh * 0.01))
            p1 = Vector((sgn * hw * 0.88, front_y + hd * 0.20, brow_z + hh * 0.06))
            p2 = Vector((sgn * hw * 1.12, hc.y + hd * 0.12, hc.z - hh * 0.18))
            p3 = Vector((sgn * hw * 1.16, back_y + hd * 0.24, hb["min_z"] - hh * (0.36 if is_long else 0.10)))
            _add_lock([p0, p1, p2, p3], [hw * 0.22, hw * 0.28, hw * 0.26, hw * 0.09], flat_ratio=0.52)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        md_tmp = bpy.data.meshes.new(f"Hair_{style}")
        bm.to_mesh(md_tmp)
        bm.free()
        obj = bpy.data.objects.new(f"Hair_{style}", md_tmp)
        link_obj(obj)
        obj.data.materials.append(mat_hair)
        sol = obj.modifiers.new("Solidify", 'SOLIDIFY')
        sol.thickness = 0.020 * hero.total_scale
        sol.offset = 0.0
        sol.use_even_offset = False
        apply_modifiers(obj)
        set_smooth(obj)
        hero.attach_rigid_to_bone(obj, "head")
        return obj
    elif style == "male_tousled_short":
        # Clean comic sculpted short-to-medium windswept male hair (Cyclops, Gambit, Star-Lord crest)
        dz = hero.z_shift_head
        hero.extract_shell(
            "HairCap_Short",
            lambda rx, ry, rz, fs: (fs in FS_HEAD_ALL) and (
                ((rz - dz) > 1.606 and ry > -0.132)
                or ((rz - dz) > 1.545 and ry > -0.042)
                or ((rz - dz) > 1.500 and ry > 0.008)
            ),
            mat_hair, offset=0.0055, thickness=0.015, smooth_iters=2,
        )
        tufts = [
            (-0.70, -0.82,  0.04, 0.24),
            (-0.40, -0.52,  0.09, 0.28),
            (-0.10, -0.22,  0.11, 0.30),
            ( 0.18,  0.04,  0.08, 0.29),
            ( 0.46,  0.34,  0.06, 0.26),
            ( 0.72,  0.66,  0.02, 0.23),
        ]
        for u0, u1, dz_v, rm in tufts:
            p0 = Vector((u0 * hw * 0.78, hc.y + hd * 0.15, crown_z + hh * 0.03))
            p1 = Vector(((u0 + u1) * 0.5 * hw * 0.92, front_y + hd * (0.20 + 0.35 * u0 * u0), crown_z - hh * 0.02 + hh * dz_v))
            p2 = Vector((u1 * hw * 0.96, front_y + hd * (0.10 + 0.44 * u1 * u1), brow_z + hh * (0.08 + dz_v)))
            _add_lock([p0, p1, p2], [hw * rm, hw * rm * 0.92, hw * 0.08], flat_ratio=0.52)
    elif style == "male_bowl_cut":
        # Classic Doctor Octopus thick sculpted bowl-cut hair hugging temples, forehead & nape!
        dz = hero.z_shift_head
        hero.extract_shell(
            "HairCap_Bowl",
            lambda rx, ry, rz, fs: (fs in FS_HEAD_ALL) and (
                ((rz - dz) > 1.594 and ry > -0.145)
                or ((rz - dz) > 1.520 and ry > -0.065)
                or ((rz - dz) > 1.495 and ry > -0.010)
            ),
            mat_hair, offset=0.007, thickness=0.020, smooth_iters=3,
        )
        for i in range(9):
            u = (i / 8.0) * 2.0 - 1.0
            p0 = Vector((u * hw * 0.85, hc.y - hd * 0.05, crown_z - hh * 0.02))
            p1 = Vector((u * hw * 0.96, front_y + hd * (0.12 + 0.45 * u * u), brow_z + hh * 0.12))
            p2 = Vector((u * hw * 0.98, front_y + hd * (0.08 + 0.50 * u * u), brow_z + hh * 0.01))
            _add_lock([p0, p1, p2], [hw * 0.25, hw * 0.24, hw * 0.10], flat_ratio=0.55)

    if len(bm.verts) == 0:
        bm.free()
        return None

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    md = bpy.data.meshes.new(f"Hair_{style}")
    bm.to_mesh(md)
    bm.free()
    obj = bpy.data.objects.new(f"Hair_{style}", md)
    link_obj(obj)
    obj.data.materials.append(mat_hair)
    set_smooth(obj)
    hero.attach_rigid_to_bone(obj, "head")
    return obj


def build_sculpted_beard(hero, mat_hair, length_mult=1.0):
    """Build ONE cohesive, organically sculpted tapered Nordic Viking beard & natural arching mustache
    molded snugly to Thor's Studio jawline & chin (ZERO French-fry vertical rods!)."""
    hb = hero.get_head_bounds()
    hw = hb["width"] * 0.5
    hd = hb["depth"] * 0.5
    hh = hb["height"]
    chin_z = hb["min_z"]
    mouth_z = chin_z + hh * 0.24
    front_y = hb["min_y"]
    sc = hero.total_scale

    # 1. Extract a sleek cohesive jaw-hugging beard volume directly from the lower Studio jaw/chin
    #    and sculpt it smoothly downward into a masculine chiseled Viking beard taper!
    beard_shell = hero.extract_shell(
        "HeroVikingBeardBase",
        lambda rx, ry, rz, fs: (fs in (17, 22)) and (1.445 <= rz <= 1.522) and (ry < -0.052) and (abs(rx) < 0.072)
        and (rz < 1.502 + 0.32 * abs(rx)),
        mat_hair, offset=0.005, thickness=0.009, smooth_iters=3,
    )
    if beard_shell is not None:
        # Taper front-bottom chin smoothly downward into a heroic sculpted Nordic beard silhouette
        for v in beard_shell.data.vertices:
            dx = abs(v.co.x) / max(1e-4, hw)
            dz = (v.co.z - chin_z) / max(1e-4, hh)
            if dz < 0.14 and v.co.y < front_y + hd * 0.65:
                w = max(0.0, 1.0 - dz / 0.14) * max(0.0, 1.0 - dx / 0.85)
                v.co.z -= (0.022 * length_mult * sc) * (w ** 1.3)
                v.co.y -= (0.010 * sc) * w
        beard_shell.data.update()

    # 2. Smooth sculpted arching Nordic mustache blending seamlessly into the jaw beard corners!
    bm = bmesh.new()
    for sgn in (-1.0, 1.0):
        pts = [
            Vector((sgn * hw * 0.03, front_y + hd * 0.05, mouth_z + hh * 0.052)),
            Vector((sgn * hw * 0.24, front_y + hd * 0.11, mouth_z + hh * 0.038)),
            Vector((sgn * hw * 0.44, front_y + hd * 0.22, mouth_z - hh * 0.015)),
            Vector((sgn * hw * 0.56, front_y + hd * 0.36, mouth_z - hh * 0.072)),
        ]
        rads = [hw * 0.082, hw * 0.095, hw * 0.088, hw * 0.048]
        segs = 8
        rings = []
        for idx, (pt, rad) in enumerate(zip(pts, rads)):
            t_dir = (pts[min(len(pts) - 1, idx + 1)] - pts[max(0, idx - 1)]).normalized()
            ref = Vector((0, 1, 0)) if abs(t_dir.y) < 0.85 else Vector((1, 0, 0))
            ax = ref.cross(t_dir).normalized()
            ay = t_dir.cross(ax).normalized()
            rings.append([bm.verts.new(pt + (ax * math.cos(2 * math.pi * k / segs) * 1.15 + ay * math.sin(2 * math.pi * k / segs) * 0.68) * rad) for k in range(segs)])
        for ri in range(len(rings) - 1):
            for k in range(segs):
                nk = (k + 1) % segs
                bm.faces.new((rings[ri][k], rings[ri][nk], rings[ri + 1][nk], rings[ri + 1][k]))
        bm.faces.new(list(reversed(rings[0])))
        bm.faces.new(rings[-1])

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    md = bpy.data.meshes.new("HeroSculptedMustache")
    bm.to_mesh(md)
    bm.free()
    obj = bpy.data.objects.new("HeroSculptedMustache", md)
    link_obj(obj)
    obj.data.materials.append(mat_hair)
    set_smooth(obj)
    hero.attach_rigid_to_bone(obj, "head")
    return obj


# ---------------------------------------------------------------------------
# Fast High-Res 5-Panel Visual Verification Renderer (for EVERY hero!)
# ---------------------------------------------------------------------------

def render_hero_verification_sheet(hero_id, glb_path, out_png, base_glb_path=None):
    """Import exported .glb (plus optional clix_base.glb) and render a 5-panel studio verification
    sheet (Front | 3/4 | Side | Back | Head/Torso Close-Up) in pure Blender+NumPy!"""
    clear_scene()
    scene = bpy.context.scene
    scene.render.engine = 'BLENDER_EEVEE'
    pw, ph = 480, 620
    scene.render.resolution_x = pw
    scene.render.resolution_y = ph
    scene.render.image_settings.file_format = 'PNG'
    if hasattr(scene.eevee, "taa_render_samples"):
        scene.eevee.taa_render_samples = 18
    if hasattr(scene.eevee, "use_gtao"):
        scene.eevee.use_gtao = True
    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.look = 'AgX - Medium High Contrast'

    world = bpy.data.worlds.new("AuditWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.045, 0.058, 0.082, 1.0)
        bg.inputs[1].default_value = 0.85

    def add_area(name, loc, tgt, energy, size, color):
        ld = bpy.data.lights.new(name, type='AREA')
        ld.energy = energy
        ld.size = size
        ld.color = color
        lo = bpy.data.objects.new(name, ld)
        scene.collection.objects.link(lo)
        lo.location = Vector(loc)
        lo.rotation_euler = (Vector(tgt) - lo.location).to_track_quat('-Z', 'Y').to_euler()

    add_area("Key",  (-2.6, -4.0, 3.4), (0, 0, 0.85), 420.0, 3.0, (1.0, 0.96, 0.92))
    add_area("Fill", ( 3.0, -3.2, 2.0), (0, 0, 0.85), 210.0, 4.0, (0.82, 0.90, 1.0))
    add_area("Rim",  ( 0.6,  3.8, 2.8), (0, 0, 0.95), 300.0, 3.2, (0.88, 0.94, 1.0))

    if base_glb_path and os.path.exists(base_glb_path):
        bpy.ops.import_scene.gltf(filepath=base_glb_path)

    before = set(bpy.context.scene.objects)
    bpy.ops.import_scene.gltf(filepath=glb_path)
    hero_objs = [o for o in bpy.context.scene.objects if o not in before]
    for o in hero_objs:
        if o.parent is None and base_glb_path and os.path.exists(base_glb_path):
            o.location.z += 0.156
    bpy.context.view_layer.update()

    all_pts = []
    for o in hero_objs:
        if o.type == 'MESH':
            for v in o.data.vertices:
                all_pts.append(o.matrix_world @ v.co)
    minz = min(p.z for p in all_pts) if all_pts else 0.0
    maxz = max(p.z for p in all_pts) if all_pts else 1.6
    cx = (min(p.x for p in all_pts) + max(p.x for p in all_pts)) * 0.5 if all_pts else 0.0
    h = max(0.8, maxz - minz)
    midz = minz + h * 0.50
    dist = h * 2.35

    cam_d = bpy.data.cameras.new("AuditCam")
    cam_o = bpy.data.objects.new("AuditCam", cam_d)
    scene.collection.objects.link(cam_o)
    scene.camera = cam_o

    def aim(loc, tgt, lens=68.0):
        cam_d.lens = lens
        cam_o.location = Vector(loc)
        cam_o.rotation_euler = (Vector(tgt) - cam_o.location).to_track_quat('-Z', 'Y').to_euler()

    # Find actual head/eye center so CLOSEUP always frames the face & upper chest even when weapons raise overhead!
    eye_pts = []
    for o in hero_objs:
        if o.type == 'MESH' and "eye" in o.name.lower():
            for v in o.data.vertices:
                eye_pts.append(o.matrix_world @ v.co)
    if eye_pts:
        eye_c = sum(eye_pts, Vector()) / len(eye_pts)
        head_x = eye_c.x
        head_y = eye_c.y
        head_z = eye_c.z
    else:
        head_x = cx
        head_y = 0.0
        head_z = minz + h * 0.78

    views = [
        ("FRONT",      (cx, -dist, midz + 0.06),                                    (cx, 0, midz),                68.0),
        ("THREEQ",     (cx + dist * 0.55, -dist * 0.84, midz + 0.14),               (cx, 0, midz),                68.0),
        ("SIDE",       (cx + dist * 0.96, -dist * 0.05, midz + 0.05),               (cx, 0, midz),                68.0),
        ("BACK",       (cx,  dist, midz + 0.06),                                    (cx, 0, midz),                68.0),
        ("CLOSEUP",    (head_x + 0.18, head_y - 1.32, head_z + 0.02),               (head_x, head_y, head_z - 0.12), 78.0),
    ]

    os.makedirs(os.path.dirname(out_png), exist_ok=True)
    pad = 8
    W = pad + len(views) * (pw + pad)
    H = ph + pad * 2
    canvas = np.full((H, W, 4), (0.045, 0.06, 0.095, 1.0), dtype=np.float32)

    for idx, (lbl, loc, tgt, lens) in enumerate(views):
        aim(loc, tgt, lens)
        tp = out_png + f"._{lbl}.png"
        scene.render.filepath = tp
        bpy.ops.render.render(write_still=True)
        im = bpy.data.images.load(tp)
        px = np.empty(pw * ph * 4, dtype=np.float32)
        im.pixels.foreach_get(px)
        arr = px.reshape((ph, pw, 4))
        x0 = pad + idx * (pw + pad)
        canvas[pad:pad + ph, x0:x0 + pw, :] = arr
        bpy.data.images.remove(im)
        try:
            os.remove(tp)
        except OSError:
            pass

    out_img = bpy.data.images.new(f"Sheet_{hero_id}", width=W, height=H, alpha=False)
    out_img.pixels.foreach_set(canvas.ravel())
    out_img.filepath_raw = out_png
    out_img.file_format = 'PNG'
    out_img.save()
    bpy.data.images.remove(out_img)
    print(f"[AUDIT SHEET] {out_png}")
