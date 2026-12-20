"""
HERO-TABLETOP — Production-Grade Anatomical Sculpting, Armature Dual-Quaternion Posing,
Layered Comic Hair, and Multi-Ray BVH Ambient Occlusion Engine (Blender 5.2.1).

Replaces rough posed sphere-soup with a genuine 3D character sculpting pipeline:
  1. True A-pose anatomical ecorche with smooth hemisphere-capped muscle bellies (ZERO flat end-caps!):
     - Full sculpted torso (clavicles, squared pectorals, 6/8-pack abs, serratus anterior, obliques,
       trapezius diamond, scapulae, flaring lats, spinal furrow, erector spinae, athletic glutes).
     - Sculpted comic-book head & face (brow ridge, deep recessed orbital eye sockets + eyelids +
       inset glossy eyeballs, sculpted nasal bridge/tip/nostrils, cheekbones, chiseled jawline/chin,
       ears, and sculpted closed lips OR open roaring snarl with curved individual teeth!).
     - 3-head deltoids, bicep/brachialis/horseshoe-tricep, muscular forearms, and REAL 5-fingered
       sculpted hands (palm pads, 4 knuckles, 4 articulated segmented fingers + opposable thumb).
     - Sweeping teardrop quadriceps, crisp patella kneecap (ZERO doll-hinge rings!), dual-head
       gastrocnemius calves, Achilles tendon, ankle malleoli, and 5-toed bare feet OR contoured boots.
  2. Fine Voxel Remesh + minimal micro-smooth (preserves crisp anatomy — NO Play-Doh melting!).
  3. Real Blender Armature with Dual-Quaternion volume-preserving skinning (`use_deform_preserve_volume`)
     and smooth deterministic bone-capsule weights so joints flex naturally in dynamic poses!
  4. Layered tapered diamond-ridge comic hair blades (NO mushroom bowl-cuts or spaghetti tubes!).
  5. Multi-ray BVH Ambient Occlusion + artistic warm/cool shadow-hue collector paint shading!
"""

import math
import bpy
import bmesh
from mathutils import Euler, Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree

from sculpt_core import (
    BoneFrame,
    apply_modifiers,
    hex_to_srgb,
    lerp_rgb,
    link_obj,
    rot_deg,
    set_smooth,
    srgb_to_lin,
)


# ---------------------------------------------------------------------------
# Archetype Proportion Profiles (Balanced Heroic / Titan / Brute / Agile)
# ---------------------------------------------------------------------------

ARCHETYPES = {
    "brute": {
        # Hulk — colossal Gamma Titan (~6.8-head proportions: fierce wide square head, NOT a pinhead!)
        "scale": 1.24,
        "head_scale": 1.26,       # Proportional heavy comic Hulk skull + jaw!
        "head_width": 1.12,
        "jaw_width": 1.24,
        "neck_rad": 1.48,
        "shoulder_x": 0.255,      # Massive broad heroic shoulders
        "chest_w": 1.42,
        "chest_d": 1.32,
        "waist_w": 1.18,
        "waist_d": 1.12,
        "hip_x": 0.128,
        "pelvis_w": 1.28,
        "arm_thick": 1.46,
        "forearm_thick": 1.54,
        "hand_scale": 1.62,       # HUGE smashing knuckled brawling fists!
        "leg_thick": 1.42,
        "calf_thick": 1.44,
        "foot_scale": 1.38,
        "musc": 1.18,
        "brow_scowl": 1.0,
        "mouth_style": "roar",
        "barefoot": True,
        "voxel_size": 0.0052,
        "smooth_iters": 6,
        "decimate_ratio": 0.56,
    },
    "titan": {
        # Thanos / Thor — monumental cosmic/Asgardian god build (~7.7-head heroic proportions)
        "scale": 1.14,
        "head_scale": 1.10,
        "head_width": 1.05,
        "jaw_width": 1.14,
        "neck_rad": 1.24,
        "shoulder_x": 0.228,
        "chest_w": 1.26,
        "chest_d": 1.18,
        "waist_w": 1.06,
        "waist_d": 1.04,
        "hip_x": 0.112,
        "pelvis_w": 1.14,
        "arm_thick": 1.24,
        "forearm_thick": 1.26,
        "hand_scale": 1.28,
        "leg_thick": 1.22,
        "calf_thick": 1.22,
        "foot_scale": 1.18,
        "musc": 1.18,
        "brow_scowl": 0.65,
        "mouth_style": "grim",
        "barefoot": False,
        "voxel_size": 0.0052,
        "smooth_iters": 6,
        "decimate_ratio": 0.56,
    },
    "heroic": {
        # Captain America, Iron Man, Doctor Doom, Magneto — classic 8-head Jim Lee athletic build
        "scale": 1.06,
        "head_scale": 1.02,
        "head_width": 1.00,
        "jaw_width": 1.04,
        "neck_rad": 1.04,
        "shoulder_x": 0.205,
        "chest_w": 1.10,
        "chest_d": 1.04,
        "waist_w": 0.94,
        "waist_d": 0.94,
        "hip_x": 0.098,
        "pelvis_w": 1.00,
        "arm_thick": 1.06,
        "forearm_thick": 1.06,
        "hand_scale": 1.08,
        "leg_thick": 1.06,
        "calf_thick": 1.06,
        "foot_scale": 1.05,
        "musc": 1.06,
        "brow_scowl": 0.40,
        "mouth_style": "hero",
        "barefoot": False,
        "voxel_size": 0.0050,
        "smooth_iters": 6,
        "decimate_ratio": 0.56,
    },
    "stocky": {
        # Wolverine — compact ferocious feral brawler (~7.1-head wide muscular frame)
        "scale": 0.96,
        "head_scale": 1.05,
        "head_width": 1.04,
        "jaw_width": 1.12,
        "neck_rad": 1.18,
        "shoulder_x": 0.218,
        "chest_w": 1.20,
        "chest_d": 1.14,
        "waist_w": 1.02,
        "waist_d": 1.00,
        "hip_x": 0.104,
        "pelvis_w": 1.08,
        "arm_thick": 1.22,
        "forearm_thick": 1.26,
        "hand_scale": 1.22,
        "leg_thick": 1.18,
        "calf_thick": 1.20,
        "foot_scale": 1.10,
        "musc": 1.22,
        "brow_scowl": 0.90,
        "mouth_style": "roar",
        "barefoot": False,
        "voxel_size": 0.0048,
        "smooth_iters": 6,
        "decimate_ratio": 0.56,
    },
    "agile": {
        # Spider-Man, Loki, Green Goblin — sleek lean gymnast / regal sorcerer build
        "scale": 1.02,
        "head_scale": 1.00,
        "head_width": 0.96,
        "jaw_width": 0.94,
        "neck_rad": 0.92,
        "shoulder_x": 0.186,
        "chest_w": 0.96,
        "chest_d": 0.92,
        "waist_w": 0.84,
        "waist_d": 0.84,
        "hip_x": 0.090,
        "pelvis_w": 0.92,
        "arm_thick": 0.92,
        "forearm_thick": 0.90,
        "hand_scale": 1.02,
        "leg_thick": 0.96,
        "calf_thick": 0.96,
        "foot_scale": 1.00,
        "musc": 0.94,
        "brow_scowl": 0.25,
        "mouth_style": "hero",
        "barefoot": False,
        "voxel_size": 0.0048,
        "smooth_iters": 6,
        "decimate_ratio": 0.56,
    },
    "symbiote": {
        # Venom — hulking monstrous alien predator build
        "scale": 1.18,
        "head_scale": 1.20,
        "head_width": 1.10,
        "jaw_width": 1.22,
        "neck_rad": 1.38,
        "shoulder_x": 0.248,
        "chest_w": 1.36,
        "chest_d": 1.26,
        "waist_w": 1.04,
        "waist_d": 1.02,
        "hip_x": 0.116,
        "pelvis_w": 1.16,
        "arm_thick": 1.38,
        "forearm_thick": 1.42,
        "hand_scale": 1.50,
        "leg_thick": 1.30,
        "calf_thick": 1.32,
        "foot_scale": 1.28,
        "musc": 1.30,
        "brow_scowl": 0.95,
        "mouth_style": "roar",
        "barefoot": False,
        "voxel_size": 0.0054,
        "smooth_iters": 6,
        "decimate_ratio": 0.54,
    },
}


# ---------------------------------------------------------------------------
# Smooth Organic Muscle Primitives (ZERO Flat End-Caps!)
# ---------------------------------------------------------------------------

def _add_ellipsoid(bm, center, radii, rot_mat3=None, segs=16, rings=10):
    ret = bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=rings, radius=1.0)
    verts = ret["verts"]
    scale_m = Matrix.Diagonal((radii[0], radii[1], radii[2], 1.0))
    rm = rot_mat3.to_4x4() if rot_mat3 is not None else Matrix.Identity(4)
    xf = Matrix.Translation(Vector(center)) @ rm @ scale_m
    bmesh.ops.transform(bm, matrix=xf, verts=verts)


def _add_muscle_spindle(bm, p0, p1, r0, r_mid, r1, rx_ratio=1.0, peak_t=0.45, segs=14, roll_deg=0.0):
    """
    True rounded organic muscle spindle between p0 -> p1 with hemisphere pole tips
    (ZERO flat polygonal end-caps that create ugly boxy chest shelves!).
    """
    v0 = Vector(p0)
    v1 = Vector(p1)
    d = v1 - v0
    length = d.length
    if length < 1e-5:
        _add_ellipsoid(bm, v0, (r_mid * rx_ratio, r_mid, r_mid), segs=segs)
        return

    z_ax = d.normalized()
    ref = Vector((0.0, 1.0, 0.0)) if abs(z_ax.y) < 0.85 else Vector((1.0, 0.0, 0.0))
    x_ax = ref.cross(z_ax).normalized()
    y_ax = z_ax.cross(x_ax).normalized()
    if abs(roll_deg) > 1e-4:
        c, s_a = math.cos(math.radians(roll_deg)), math.sin(math.radians(roll_deg))
        x_ax, y_ax = (x_ax * c + y_ax * s_a), (-x_ax * s_a + y_ax * c)
    rm = Matrix((x_ax, y_ax, z_ax)).transposed()

    # Smooth profile with genuine hemispherical rounded poles at t=0 and t=1
    t_vals = [0.04, 0.12, 0.26, peak_t, 0.68, 0.86, 0.96]

    def _rad_at(t):
        # Smooth interpolation r0 -> r_mid (at peak_t) -> r1, modulated by smooth spherical caps
        if t <= peak_t:
            u = t / max(1e-4, peak_t)
            base = r0 + (r_mid - r0) * math.sin(u * math.pi * 0.5)
        else:
            u = (t - peak_t) / max(1e-4, 1.0 - peak_t)
            base = r1 + (r_mid - r1) * math.cos(u * math.pi * 0.5)
        # Smooth spherical end-cap taper on the outermost 12% of each tip
        cap = 1.0
        if t < 0.14:
            cap = math.sin((t / 0.14) * math.pi * 0.5)
        elif t > 0.86:
            cap = math.sin(((1.0 - t) / 0.14) * math.pi * 0.5)
        return max(1e-4, base * (0.18 + 0.82 * cap))

    v_start = bm.verts.new(v0)
    v_end = bm.verts.new(v1)
    vrings = []
    for t in t_vals:
        rad = _rad_at(t)
        pos = v0 + d * t
        ring = []
        for i in range(segs):
            a = 2.0 * math.pi * i / segs
            loc = Vector((math.cos(a) * rad * rx_ratio, math.sin(a) * rad, 0.0))
            ring.append(bm.verts.new(pos + rm @ loc))
        vrings.append(ring)

    # Pole fans + quad strips
    first_r = vrings[0]
    last_r = vrings[-1]
    for i in range(segs):
        ni = (i + 1) % segs
        bm.faces.new((v_start, first_r[ni], first_r[i]))
        bm.faces.new((v_end, last_r[i], last_r[ni]))
    for ri in range(len(vrings) - 1):
        ra, rb = vrings[ri], vrings[ri + 1]
        for i in range(segs):
            ni = (i + 1) % segs
            bm.faces.new((ra[i], ra[ni], rb[ni], rb[i]))


def _add_muscle_strap(bm, points, radii_x, radii_y, segs=12):
    """Smooth rounded-tip curved muscle strap swept along 3+ world points (traps, pecs, lats, veins)."""
    pts = [Vector(p) for p in points]
    n = len(pts)
    if n < 2:
        return
    # Interpolate subtle extra end-cap stations so tips close cleanly with rounded poles
    tans = []
    for i in range(n):
        if i == 0:
            t = pts[1] - pts[0]
        elif i == n - 1:
            t = pts[-1] - pts[-2]
        else:
            t = pts[i + 1] - pts[i - 1]
        tans.append(t.normalized() if t.length > 1e-6 else Vector((0, 0, 1)))

    ref = Vector((0, 0, 1)) if abs(tans[0].z) < 0.85 else Vector((1, 0, 0))
    n_vec = tans[0].cross(ref).normalized()
    b_vec = tans[0].cross(n_vec).normalized()

    v_start = bm.verts.new(pts[0] - tans[0] * (radii_y[0] * 0.45))
    v_end = bm.verts.new(pts[-1] + tans[-1] * (radii_y[-1] * 0.45))
    rings = []
    for i, p in enumerate(pts):
        if i > 0:
            q = tans[i - 1].rotation_difference(tans[i])
            n_vec = (q @ n_vec).normalized()
            b_vec = tans[i].cross(n_vec).normalized()
        rx = radii_x[i]
        ry = radii_y[i]
        ring = []
        for k in range(segs):
            a = 2.0 * math.pi * k / segs
            ring.append(bm.verts.new(p + n_vec * (math.cos(a) * rx) + b_vec * (math.sin(a) * ry)))
        rings.append(ring)

    for k in range(segs):
        nk = (k + 1) % segs
        bm.faces.new((v_start, rings[0][nk], rings[0][k]))
        bm.faces.new((v_end, rings[-1][k], rings[-1][nk]))
    for ri in range(len(rings) - 1):
        ra, rb = rings[ri], rings[ri + 1]
        for k in range(segs):
            nk = (k + 1) % segs
            bm.faces.new((ra[k], ra[nk], rb[nk], rb[k]))


def _add_contour_loft(bm, slices, segs=24):
    """
    Smoothly loft a continuous anatomical torso/limb volume through a list of
    (center_vec, rx_front, rx_back, fy_front, fy_back, waist_pinch) slices with
    rounded hemispherical top & bottom poles — ZERO sharp box shelves!
    Each slice dict: {pos: Vector, rx: float, ry_front: float, ry_back: float, flat_front: float, flat_back: float}
    """
    rings = []
    for sl in slices:
        c = Vector(sl["pos"])
        rx = sl["rx"]
        ry_f = sl.get("ry_f", sl.get("ry", rx * 0.72))
        ry_b = sl.get("ry_b", sl.get("ry", rx * 0.72))
        sq = sl.get("super", 0.0)  # subtle superellipse squaring (0 = ellipse, 0.18 = heroic athletic chest!)
        groove_f = sl.get("groove_f", 0.0)  # sternum / linea alba groove depth!
        groove_b = sl.get("groove_b", 0.0)  # spinal furrow depth!
        ring = []
        for i in range(segs):
            a = 2.0 * math.pi * i / segs
            ca = math.cos(a)  # +X right, -X left
            sa = math.sin(a)  # -Y front when negated -> let's use y = -sa so sa>0 is FRONT (-Y)!
            # Apply subtle comic-hero squaring
            s_ca = math.copysign(abs(ca) ** (1.0 - sq), ca)
            s_sa = math.copysign(abs(sa) ** (1.0 - sq), sa)
            ry = ry_f if sa >= 0.0 else ry_b
            x = s_ca * rx
            y = -s_sa * ry  # -Y is front!
            # Subtle anatomical midline furrow (sternum/abs in front, spine in back!)
            if sa > 0.35 and groove_f > 0.0:
                mid = max(0.0, 1.0 - abs(ca) / 0.38) ** 2.0
                y += groove_f * mid
            elif sa < -0.35 and groove_b > 0.0:
                mid = max(0.0, 1.0 - abs(ca) / 0.34) ** 2.0
                y -= groove_b * mid
            ring.append(bm.verts.new(c + Vector((x, y, 0.0))))
        rings.append(ring)

    # Rounded bottom & top dome poles
    p_bot = Vector(slices[0]["pos"]) + Vector((0.0, 0.0, -slices[0]["rx"] * 0.25))
    p_top = Vector(slices[-1]["pos"]) + Vector((0.0, 0.0, slices[-1]["rx"] * 0.22))
    v_bot = bm.verts.new(p_bot)
    v_top = bm.verts.new(p_top)
    for i in range(segs):
        ni = (i + 1) % segs
        bm.faces.new((v_bot, rings[0][ni], rings[0][i]))
        bm.faces.new((v_top, rings[-1][i], rings[-1][ni]))
    for ri in range(len(rings) - 1):
        ra, rb = rings[ri], rings[ri + 1]
        for i in range(segs):
            ni = (i + 1) % segs
            bm.faces.new((ra[i], ra[ni], rb[ni], rb[i]))


# ---------------------------------------------------------------------------
# Clean A-Pose Anatomical Skeleton Definition
# ---------------------------------------------------------------------------

def _build_apose_joints(prof):
    """
    Construct exact symmetrical A-pose joint coordinates in Blender Z-up (-Y forward).
    Arms hang naturally at 38 degrees down-outward; legs stand at 7 degrees apart.
    """
    s = prof["scale"]
    sh_x = prof["shoulder_x"] * s
    hip_x = prof["hip_x"] * s

    # Vertical landmarks (feet rest at Z = 0.0)
    z_ankle = 0.068 * s
    z_knee = z_ankle + 0.295 * s
    z_hip = z_knee + 0.310 * s
    z_pelvis = z_hip + 0.030 * s
    z_waist = z_pelvis + 0.145 * s
    z_chest_mid = z_waist + 0.165 * s
    z_chest_top = z_waist + 0.275 * s
    z_neck_top = z_chest_top + 0.072 * s
    z_head_top = z_neck_top + 0.180 * prof["head_scale"] * s

    joints = {
        "pelvis_head": Vector((0.0, 0.0, z_pelvis)),
        "pelvis_tail": Vector((0.0, 0.0, z_waist)),
        "spine_head": Vector((0.0, 0.0, z_waist)),
        "spine_tail": Vector((0.0, 0.0, z_chest_mid)),
        "chest_head": Vector((0.0, 0.0, z_chest_mid)),
        "chest_tail": Vector((0.0, 0.0, z_chest_top)),
        "neck_head": Vector((0.0, 0.0, z_chest_top)),
        "neck_tail": Vector((0.0, 0.0, z_neck_top)),
        "head_head": Vector((0.0, 0.0, z_neck_top)),
        "head_tail": Vector((0.0, 0.0, z_head_top)),
    }

    uarm_len = 0.245 * s
    farm_len = 0.230 * s
    hand_len = 0.105 * prof["hand_scale"] * s
    # Classic Character-Artist T-Pose (4 deg natural drop): open armpits & minimal rotation for raised OR lowered arms!
    arm_ang = math.radians(4.0)
    arm_dir = Vector((math.cos(arm_ang), 0.0, -math.sin(arm_ang))).normalized()

    for side, sign in [("L", -1.0), ("R", 1.0)]:
        d_arm = Vector((sign * arm_dir.x, arm_dir.y, arm_dir.z))
        sh = Vector((sign * sh_x, 0.0, z_chest_top - 0.045 * s))
        el = sh + d_arm * uarm_len
        wr = el + d_arm * farm_len
        ht = wr + d_arm * hand_len

        joints[f"uarm_{side}_head"] = sh
        joints[f"uarm_{side}_tail"] = el
        joints[f"farm_{side}_head"] = el
        joints[f"farm_{side}_tail"] = wr
        joints[f"hand_{side}_head"] = wr
        joints[f"hand_{side}_tail"] = ht

        # Legs (slightly splayed 6 deg outward so thighs never fuse during Voxel Remesh!)
        hp = Vector((sign * hip_x, 0.0, z_hip))
        kn = Vector((sign * (hip_x + 0.022 * s), -0.010 * s, z_knee))
        an = Vector((sign * (hip_x + 0.036 * s), 0.008 * s, z_ankle))
        ft = Vector((sign * (hip_x + 0.044 * s), -0.145 * prof["foot_scale"] * s, 0.024 * s))

        joints[f"thigh_{side}_head"] = hp
        joints[f"thigh_{side}_tail"] = kn
        joints[f"shin_{side}_head"] = kn
        joints[f"shin_{side}_tail"] = an
        joints[f"foot_{side}_head"] = an
        joints[f"foot_{side}_tail"] = ft

    return joints


# ---------------------------------------------------------------------------
# High-Craft Sculpted Comic-Book Head, 5-Fingered Hands & Sculpted Feet
# ---------------------------------------------------------------------------

def _sculpt_comic_head(bm, head_base, head_top, prof, return_inserts=True):
    """
    Sculpt a genuine comic-book superhero head with real facial anatomy:
      - Cranium + temporal planes + occipital contour
      - Furrowed supraorbital brow ridge + recessed orbital eye sockets + upper/lower eyelids
      - Defined nasal bridge, nasal tip, and alae/nostrils
      - Zygomatic cheekbones + square chiseled comic jawline + cleft chin + ears
      - Sculpted lips OR fierce open roaring comic maw!
    Returns optional insert geometry specs (recessed eyeballs, curved individual teeth, dark maw)
    so they weight cleanly to the `head` bone and NEVER float outside the face!
    """
    s = prof["scale"]
    hs = prof["head_scale"] * s
    hw = prof["head_width"]
    jw = prof["jaw_width"]
    scowl = prof["brow_scowl"]
    mouth_style = prof["mouth_style"]

    h_len = (head_top - head_base).length
    c = lambda rx, fy, tz: head_base + Vector((rx * hs, -fy * hs, tz * h_len))

    # 1. Cranium & Temporal Planes (solid anatomical skull dome — NOT a tiny egg!)
    _add_ellipsoid(bm, c(0.0, -0.008, 0.60), (0.068 * hw * hs, 0.084 * hs, 0.080 * hs), segs=20, rings=14)
    # Upper forehead dome
    _add_ellipsoid(bm, c(0.0, 0.032, 0.67), (0.058 * hw * hs, 0.056 * hs, 0.052 * hs), segs=18, rings=12)
    # Occipital rear skull base merging cleanly into neck/traps
    _add_ellipsoid(bm, c(0.0, -0.044, 0.44), (0.058 * hw * hs, 0.056 * hs, 0.056 * hs), segs=16, rings=10)

    # 2. Midface Maxilla & Powerful Square Comic Mandible / Jawline!
    #    Smooth comic facial planes (NO bumpy jowls!) with clean open roaring mouth recess!
    if mouth_style == "roar":
        _add_ellipsoid(bm, c(0.0, 0.026, 0.42), (0.056 * hw * hs, 0.056 * hs, 0.042 * hs), segs=18, rings=12)
        _add_ellipsoid(bm, c(0.0, -0.008, 0.24), (0.046 * hw * hs, 0.036 * hs, 0.044 * hs), segs=16, rings=10)
    else:
        _add_ellipsoid(bm, c(0.0, 0.024, 0.36), (0.056 * hw * hs, 0.062 * hs, 0.054 * hs), segs=18, rings=12)
    # Square heroic/brute jaw corners (gonion) sweeping cleanly to strong chiseled chin!
    for sign in (-1.0, 1.0):
        # Crisp planar zygomatic cheekbone
        _add_muscle_spindle(
            bm,
            c(sign * 0.028 * hw, 0.060, 0.41),
            c(sign * 0.058 * hw, 0.020, 0.45),
            0.015 * hs, 0.017 * hs, 0.014 * hs, segs=12,
        )
        # Clean chiseled jaw ramus -> angle -> chin corner
        _add_muscle_spindle(
            bm,
            c(sign * 0.054 * jw, 0.000, 0.36),
            c(sign * 0.045 * jw, 0.042, 0.13),
            0.020 * hs, 0.022 * hs, 0.020 * hs, segs=12,
        )
        _add_muscle_spindle(
            bm,
            c(sign * 0.045 * jw, 0.042, 0.13),
            c(sign * 0.016 * jw, 0.066, 0.055),
            0.019 * hs, 0.020 * hs, 0.018 * hs, segs=12,
        )
        # Sculpted Ear (helix rim + tragus)
        _add_ellipsoid(
            bm, c(sign * 0.067 * hw, -0.008, 0.44),
            (0.012 * hs, 0.020 * hs, 0.030 * hs), rot_deg(0, sign * 12, -sign * 14), segs=12, rings=8,
        )

    # Strong sculpted square chin block (with subtle heroic chin cleft!)
    for sign in (-1.0, 1.0):
        _add_ellipsoid(bm, c(sign * 0.014 * jw, 0.065, 0.068), (0.021 * jw * hs, 0.020 * hs, 0.018 * hs), segs=12, rings=8)

    # 3. Heavy Furrowed Supraorbital Brow Ridge + Sculpted Lower Orbital Rim framing REAL Eye Sockets!
    for sign in (-1.0, 1.0):
        p_in = c(sign * 0.008 * hw, 0.084, 0.558 - 0.026 * scowl)
        p_mid = c(sign * 0.033 * hw, 0.082, 0.588 + 0.006 * scowl)
        p_out = c(sign * 0.057 * hw, 0.056, 0.562)
        _add_muscle_strap(
            bm, [p_in, p_mid, p_out],
            [0.013 * hs, 0.015 * hs, 0.012 * hs],
            [0.012 * hs, 0.014 * hs, 0.011 * hs],
            segs=10,
        )
        _add_muscle_spindle(
            bm,
            c(sign * 0.014 * hw, 0.068, 0.435),
            c(sign * 0.052 * hw, 0.052, 0.452),
            0.008 * hs, 0.009 * hs, 0.008 * hs, segs=10,
        )

    # 4. Sculpted Nose (crisp bridge, rounded nasal tip, and flared nostril wings!)
    _add_muscle_spindle(
        bm,
        c(0.0, 0.074, 0.53),
        c(0.0, 0.096, 0.365),
        0.010 * hw * hs, 0.012 * hw * hs, 0.013 * hw * hs, rx_ratio=0.95, segs=12,
    )
    _add_ellipsoid(bm, c(0.0, 0.095, 0.355), (0.014 * hw * hs, 0.013 * hs, 0.011 * hs), segs=12, rings=8)
    for sign in (-1.0, 1.0):
        _add_ellipsoid(bm, c(sign * 0.014 * hw, 0.085, 0.345), (0.009 * hw * hs, 0.009 * hs, 0.008 * hs), segs=10, rings=6)

    # 5. Sculpted Mouth / Lips & Expression Folds
    if mouth_style == "roar":
        # Fierce snarling upper & lower lip framing a crisp open roaring mouth!
        _add_muscle_strap(
            bm,
            [
                c(-0.044 * jw, 0.058, 0.242),
                c(-0.022 * jw, 0.078, 0.292),
                c(0.0,         0.083, 0.302),
                c( 0.022 * jw, 0.078, 0.292),
                c( 0.044 * jw, 0.058, 0.242),
            ],
            [0.007 * hs, 0.008 * hs, 0.008 * hs, 0.008 * hs, 0.007 * hs],
            [0.006 * hs, 0.007 * hs, 0.007 * hs, 0.007 * hs, 0.006 * hs],
            segs=10,
        )
        _add_muscle_strap(
            bm,
            [
                c(-0.042 * jw, 0.056, 0.184),
                c(-0.020 * jw, 0.073, 0.128),
                c(0.0,         0.077, 0.120),
                c( 0.020 * jw, 0.073, 0.128),
                c( 0.042 * jw, 0.056, 0.184),
            ],
            [0.007 * hs, 0.008 * hs, 0.009 * hs, 0.008 * hs, 0.007 * hs],
            [0.006 * hs, 0.007 * hs, 0.008 * hs, 0.007 * hs, 0.006 * hs],
            segs=10,
        )
    else:
        _add_muscle_strap(
            bm,
            [c(-0.026 * jw, 0.068, 0.235), c(0.0, 0.080, 0.246), c(0.026 * jw, 0.068, 0.235)],
            [0.007 * hs, 0.009 * hs, 0.007 * hs],
            [0.006 * hs, 0.008 * hs, 0.006 * hs],
            segs=8,
        )
        _add_muscle_strap(
            bm,
            [c(-0.023 * jw, 0.066, 0.206), c(0.0, 0.078, 0.200), c(0.023 * jw, 0.066, 0.206)],
            [0.007 * hs, 0.0095 * hs, 0.007 * hs],
            [0.006 * hs, 0.0085 * hs, 0.006 * hs],
            segs=8,
        )

    if not return_inserts:
        return None

    # Exact anatomical anchors for recessed gleaming eyeballs & roaring teeth visible cleanly inside face!
    return {
        "head_base": head_base.copy(),
        "head_top": head_top.copy(),
        "hs": hs,
        "hw": hw,
        "jw": jw,
        "h_len": h_len,
        "mouth_style": mouth_style,
        "eye_L": c(-0.028 * hw, 0.072, 0.496),
        "eye_R": c( 0.028 * hw, 0.072, 0.496),
        "eye_rad": 0.0125 * hs,
        "mouth_center": c(0.0, 0.068, 0.214),
    }


def _sculpt_5finger_hand(bm, wrist_pos, arm_dir, sign, prof, style="fist"):
    """
    Build a REAL, properly scaled 5-fingered comic-book hand (NO smooth marshmallow nubs!!):
      - Broad sculpted metacarpal palm + muscular thenar (thumb) & hypothenar pads
      - 4 distinct knuckle ridges across the back of the fist
      - 4 individually sculpted 3-segment fingers curled into a tight smashing fist (or claw/open/thwip)
      - Proper 2-segment opposable thumb locked across the curled fingers!
    """
    hs = prof["hand_scale"] * prof["scale"]
    # Local hand frame in A-pose:
    #   fwd = arm_dir (wrist -> knuckles)
    #   palm_in = toward body/down-front (so palm faces slightly forward/inward naturally!)
    fwd = arm_dir.normalized()
    # In A-pose: thumbs point forward (-Y), palm faces inward-forward, back of hand faces outward-back!
    thumb_dir = Vector((0.0, -1.0, 0.0))
    thumb_dir = (thumb_dir - fwd * thumb_dir.dot(fwd)).normalized()
    back_dir = fwd.cross(thumb_dir).normalized()
    # Ensure back_dir unconditionally points UP (+Z) in T-pose for BOTH hands!
    if back_dir.z < 0.0:
        back_dir = -back_dir
    palm_dir = -back_dir

    # Helper to convert local hand coords (along_fwd, toward_thumb, toward_back)
    hp = lambda a, th, bk: wrist_pos + fwd * (a * hs) + thumb_dir * (th * hs) + back_dir * (bk * hs)

    # 1. Broad Sculpted Metacarpal Palm + Thenar & Hypothenar Muscle Pads
    for u in (-0.022, -0.007, 0.008, 0.023):
        _add_muscle_spindle(
            bm,
            hp(0.005, u * 0.85, 0.002),
            hp(0.066, u * 1.15, 0.003),
            0.014 * hs, 0.017 * hs, 0.015 * hs, segs=10,
        )
    # Muscular Thenar (thumb base) & Hypothenar (pinky edge) palm mounds
    _add_ellipsoid(bm, hp(0.032, 0.024, -0.012), (0.022 * hs, 0.018 * hs, 0.018 * hs), segs=12, rings=8)
    _add_ellipsoid(bm, hp(0.036, -0.026, -0.009), (0.018 * hs, 0.014 * hs, 0.015 * hs), segs=10, rings=8)

    # 2. Four Distinct Sculpted Knuckle Ridges + Individual Articulated Fingers!
    finger_specs = [
        # (thumb_offset, length_mult, rad)
        ( 0.028, 0.96, 0.0112),  # Index
        ( 0.010, 1.04, 0.0116),  # Middle
        (-0.009, 0.98, 0.0110),  # Ring
        (-0.027, 0.84, 0.0098),  # Pinky
    ]
    for fi, (f_th, fl, fr) in enumerate(finger_specs):
        knuckle = hp(0.068, f_th, 0.007)
        # Distinct sculpted MCP knuckle bump!
        _add_ellipsoid(bm, knuckle, (fr * 1.18 * hs, fr * 1.18 * hs, fr * 1.15 * hs), segs=10, rings=6)

        if style == "fist":
            # Tight powerful curled brawling fist: proximal -> middle -> distal tucked into palm!
            p1 = knuckle + fwd * (0.029 * fl * hs) + palm_dir * (0.016 * fl * hs)
            p2 = p1 + fwd * (0.005 * fl * hs) + palm_dir * (0.029 * fl * hs)
            p3 = p2 - fwd * (0.022 * fl * hs) + palm_dir * (0.008 * fl * hs)
        elif style == "claw":
            # Aggressive hooked combat claw
            spread = (1.5 - fi) * 0.010 * hs
            p1 = knuckle + fwd * (0.034 * fl * hs) + palm_dir * (0.005 * hs) + thumb_dir * spread
            p2 = p1 + fwd * (0.024 * fl * hs) + palm_dir * (0.020 * fl * hs) + thumb_dir * (spread * 0.6)
            p3 = p2 + fwd * (0.008 * fl * hs) + palm_dir * (0.024 * fl * hs)
        elif style == "thwip" and fi in (1, 2):
            p1 = knuckle + fwd * (0.026 * fl * hs) + palm_dir * (0.018 * fl * hs)
            p2 = p1 - fwd * (0.004 * hs) + palm_dir * (0.026 * fl * hs)
            p3 = p2 - fwd * (0.020 * hs) + palm_dir * (0.006 * hs)
        else:
            # Open heroic / casting hand
            spread = (1.5 - fi) * 0.009 * hs
            p1 = knuckle + fwd * (0.034 * fl * hs) + palm_dir * (0.004 * hs) + thumb_dir * spread
            p2 = p1 + fwd * (0.026 * fl * hs) + palm_dir * (0.007 * hs) + thumb_dir * (spread * 0.5)
            p3 = p2 + fwd * (0.018 * fl * hs) + palm_dir * (0.008 * hs)

        _add_muscle_spindle(bm, knuckle, p1, fr * 1.05 * hs, fr * 1.08 * hs, fr * 0.96 * hs, segs=10)
        _add_muscle_spindle(bm, p1, p2, fr * 0.96 * hs, fr * 0.94 * hs, fr * 0.86 * hs, segs=10)
        _add_muscle_spindle(bm, p2, p3, fr * 0.86 * hs, fr * 0.82 * hs, fr * 0.72 * hs, segs=10)

    # 3. Opposable 2-Segment Sculpted Thumb (wraps powerfully across fist fingers!)
    th_base = hp(0.028, 0.034, -0.008)
    if style == "fist":
        th_mid = hp(0.068, 0.044, -0.026)
        th_tip = hp(0.072, 0.004, -0.042)
    else:
        th_mid = hp(0.056, 0.056, -0.014)
        th_tip = hp(0.080, 0.066, -0.016)
    _add_muscle_spindle(bm, th_base, th_mid, 0.016 * hs, 0.015 * hs, 0.013 * hs, segs=10)
    _add_muscle_spindle(bm, th_mid, th_tip, 0.013 * hs, 0.0125 * hs, 0.010 * hs, segs=10)


def _sculpt_foot(bm, ankle_pos, toe_pos, sign, prof):
    """Build either a muscular 5-toed bare foot (Hulk) or a sleek sculpted heroic boot."""
    fs = prof["foot_scale"] * prof["scale"]
    s = prof["scale"]
    fwd = (toe_pos - ankle_pos)
    fwd.z = 0.0
    fwd = fwd.normalized() if fwd.length > 1e-5 else Vector((0.0, -1.0, 0.0))
    right = Vector((0.0, 0.0, 1.0)).cross(fwd).normalized()
    if right.x < 0.0:
        right = -right
    # `out_dir` points toward pinky/outer edge (+sign * X)
    out_dir = right * sign
    up = Vector((0.0, 0.0, 1.0))

    heel = Vector((ankle_pos.x, ankle_pos.y + 0.032 * fs, 0.026 * s))
    ball = Vector((toe_pos.x, toe_pos.y + 0.036 * fs, 0.024 * s))
    instep = ankle_pos.lerp(ball, 0.45) + up * (0.016 * s)

    # Ankle malleoli (inner & outer ankle bones) + Achilles tendon heel
    _add_ellipsoid(bm, heel, (0.036 * fs, 0.042 * fs, 0.028 * fs), segs=14, rings=8)
    _add_muscle_spindle(bm, heel + up * (0.010 * s), ball, 0.034 * fs, 0.042 * fs, 0.044 * fs, rx_ratio=1.18, segs=14)
    _add_muscle_spindle(bm, ankle_pos, instep, 0.036 * fs, 0.038 * fs, 0.034 * fs, segs=12)

    if prof.get("barefoot", False):
        # 5 Individually Sculpted Muscular Toes gripping the ground (big toe inward, 4 graduated outward!)
        toe_specs = [
            (-0.028, 0.042, 0.0145),  # Big toe (hallux, inner side)
            (-0.010, 0.040, 0.0108),  # 2nd toe
            ( 0.006, 0.036, 0.0100),  # 3rd toe
            ( 0.020, 0.030, 0.0092),  # 4th toe
            ( 0.032, 0.024, 0.0084),  # Pinky toe (outer side)
        ]
        for lat, tlen, trad in toe_specs:
            t_root = ball + out_dir * (lat * fs) + fwd * (0.010 * fs)
            t_tip = t_root + fwd * (tlen * fs) - up * (0.005 * fs)
            _add_muscle_spindle(bm, t_root, t_tip, trad * 1.05 * fs, trad * 1.00 * fs, trad * 0.86 * fs, segs=10)
    else:
        # Sleek contoured superhero boot toe box & sole
        toe_front = ball + fwd * (0.046 * fs)
        _add_muscle_spindle(bm, ball, toe_front, 0.042 * fs, 0.038 * fs, 0.026 * fs, rx_ratio=1.12, segs=14)


# ---------------------------------------------------------------------------
# Complete A-Pose Ecorche Builder + Deterministic Armature DQ Skinning
# ---------------------------------------------------------------------------

def _build_apose_ecorche_bmesh(joints, prof, hand_styles=None, include_head=True):
    """Build the complete, deeply anatomical comic-book A-pose ecorche with ZERO flat end-caps."""
    bm = bmesh.new()
    s = prof["scale"]
    cw = prof["chest_w"]
    cd = prof["chest_d"]
    ww = prof["waist_w"]
    wd = prof["waist_d"]
    pw = prof["pelvis_w"]
    at = prof["arm_thick"]
    ft = prof["forearm_thick"]
    lt = prof["leg_thick"]
    ct = prof["calf_thick"]
    m = prof["musc"]
    hands = hand_styles or {"L": "fist", "R": "fist"}

    pelv_0 = joints["pelvis_head"]
    waist_0 = joints["spine_head"]
    chest_m = joints["chest_head"]
    chest_t = joints["chest_tail"]
    neck_t = joints["neck_tail"]
    head_t = joints["head_tail"]

    # 1. CONTINUOUS SCULPTED ANATOMICAL TORSO CORE (Smooth lofted organic ribcage -> waist -> pelvis!)
    #    ZERO flat box shelves! Smooth superellipse athletic cross-sections with sternum & spinal furrows!
    torso_slices = [
        {"pos": pelv_0 + Vector((0, 0, -0.055 * s)), "rx": 0.125 * pw * s, "ry_f": 0.088 * wd * s, "ry_b": 0.092 * wd * s, "super": 0.06},
        {"pos": pelv_0,                              "rx": 0.146 * pw * s, "ry_f": 0.098 * wd * s, "ry_b": 0.104 * wd * s, "super": 0.08},
        {"pos": pelv_0.lerp(waist_0, 0.55),          "rx": 0.136 * ww * s, "ry_f": 0.096 * wd * s, "ry_b": 0.094 * wd * s, "super": 0.10, "groove_f": 0.008 * s, "groove_b": 0.014 * s},
        {"pos": waist_0,                             "rx": 0.130 * ww * s, "ry_f": 0.098 * wd * s, "ry_b": 0.094 * wd * s, "super": 0.10, "groove_f": 0.010 * s, "groove_b": 0.016 * s},
        {"pos": waist_0.lerp(chest_m, 0.58),         "rx": 0.152 * cw * s, "ry_f": 0.112 * cd * s, "ry_b": 0.106 * cd * s, "super": 0.12, "groove_f": 0.012 * s, "groove_b": 0.018 * s},
        {"pos": chest_m + Vector((0, 0, 0.025 * s)), "rx": 0.172 * cw * s, "ry_f": 0.118 * cd * s, "ry_b": 0.114 * cd * s, "super": 0.14, "groove_f": 0.014 * s, "groove_b": 0.020 * s},
        {"pos": chest_t + Vector((0, 0, -0.032 * s)),"rx": 0.168 * cw * s, "ry_f": 0.102 * cd * s, "ry_b": 0.108 * cd * s, "super": 0.12, "groove_f": 0.010 * s, "groove_b": 0.016 * s},
        {"pos": chest_t + Vector((0, 0, -0.006 * s)),"rx": 0.115 * cw * s, "ry_f": 0.072 * cd * s, "ry_b": 0.080 * cd * s, "super": 0.06},
    ]
    _add_contour_loft(bm, torso_slices, segs=28)

    # 2. SCULPTED CHEST, TRAPS, CLAVICLES, ABS, SERRATUS, OBLIQUES & BACK ECORCHE!
    for sign in (-1.0, 1.0):
        sh_p = joints[f"uarm_{'L' if sign < 0 else 'R'}_head"]
        # A) Integrated Heroic Squared Pectoralis Major (sweeps smoothly into torso core & anterior deltoid!)
        pec_in_hi = Vector((sign * 0.024 * cw * s, -0.094 * cd * s, chest_t.z - 0.044 * s))
        pec_in_lo = Vector((sign * 0.024 * cw * s, -0.102 * cd * s, chest_m.z + 0.012 * s))
        pec_out_m = sh_p + Vector((-sign * 0.024 * s, -0.046 * cd * s, -0.014 * s))
        _add_muscle_spindle(bm, pec_in_hi, pec_out_m, 0.032 * m * s, 0.044 * m * s, 0.032 * m * s, rx_ratio=0.85, segs=16)
        _add_muscle_spindle(bm, pec_in_lo, pec_out_m + Vector((0, 0.006 * s, -0.012 * s)), 0.036 * m * s, 0.048 * m * s, 0.030 * m * s, rx_ratio=0.82, segs=16)
        _add_ellipsoid(
            bm,
            Vector((sign * 0.076 * cw * s, -0.088 * cd * s, chest_m.z + 0.048 * s)),
            (0.068 * cw * s, 0.038 * cd * m * s, 0.056 * s),
            rot_deg(-6.0, sign * 5.0, sign * 14.0), segs=16, rings=10,
        )

        # B) Defined Clavicle Collarbone ridge
        _add_muscle_spindle(
            bm,
            Vector((sign * 0.020 * s, -0.072 * cd * s, chest_t.z - 0.014 * s)),
            sh_p + Vector((-sign * 0.016 * s, -0.024 * s, 0.034 * s)),
            0.016 * s, 0.018 * s, 0.020 * s, segs=10,
        )

        # C) Streamlined Muscular Trapezius Hood (smooth sculptural sweep — ZERO protruding wing humps!)
        trap_neck = Vector((sign * 0.032 * prof["neck_rad"] * s, 0.018 * s, neck_t.z - 0.008 * s))
        trap_sh = sh_p + Vector((-sign * 0.022 * s, 0.010 * s, 0.038 * s))
        trap_mid = Vector((sign * 0.038 * cw * s, 0.072 * cd * s, chest_m.z + 0.038 * s))
        trap_low = Vector((sign * 0.016 * cw * s, 0.066 * cd * s, waist_0.z + 0.058 * s))
        _add_muscle_spindle(bm, trap_neck, trap_sh, 0.030 * m * s, 0.038 * m * s, 0.032 * m * s, segs=14)
        _add_muscle_spindle(bm, trap_sh, trap_mid, 0.028 * m * s, 0.036 * m * s, 0.028 * m * s, segs=14)
        _add_muscle_spindle(bm, trap_mid, trap_low, 0.028 * m * s, 0.026 * m * s, 0.016 * m * s, segs=12)

        # D) Sweeping V-Taper Latissimus Dorsi + Integrated Scapula Back Contour (NO wing shelves!)
        lat_lo = Vector((sign * 0.064 * ww * s, 0.048 * wd * s, waist_0.z + 0.015 * s))
        lat_mid = Vector((sign * 0.132 * cw * s, 0.034 * cd * s, chest_m.z + 0.012 * s))
        lat_hi = sh_p + Vector((-sign * 0.036 * s, 0.022 * s, -0.038 * s))
        _add_muscle_strap(
            bm, [lat_lo, lat_mid, lat_hi],
            [0.028 * m * s, 0.042 * m * s, 0.030 * m * s],
            [0.022 * m * s, 0.032 * m * s, 0.024 * m * s],
            segs=12,
        )
        # Subtle integrated Scapula / Infraspinatus contour (tucked cleanly against upper ribcage!)
        _add_ellipsoid(
            bm,
            Vector((sign * 0.080 * cw * s, 0.066 * cd * s, chest_m.z + 0.058 * s)),
            (0.052 * cw * s, 0.032 * cd * s, 0.056 * s),
            rot_deg(8.0, 0.0, -sign * 12.0), segs=14, rings=10,
        )
        # Erector Spinae lumbar back columns flanking spinal furrow
        _add_muscle_spindle(
            bm,
            Vector((sign * 0.036 * ww * s, 0.062 * wd * s, pelv_0.z + 0.020 * s)),
            Vector((sign * 0.042 * cw * s, 0.072 * cd * s, chest_m.z + 0.020 * s)),
            0.030 * m * s, 0.034 * m * s, 0.030 * m * s, segs=12,
        )

        # E) Sculpted 6-Pack Rectus Abdominis + Serratus Anterior Ribs + External Obliques (Adonis V!)
        ab_rows = [
            (chest_m.z - 0.035 * s, 0.040 * ww * s, -0.096 * wd * s, 0.038 * ww * s, 0.025 * m * s, 0.030 * s),
            (waist_0.z + 0.058 * s, 0.038 * ww * s, -0.094 * wd * s, 0.037 * ww * s, 0.024 * m * s, 0.029 * s),
            (waist_0.z + 0.002 * s, 0.034 * ww * s, -0.090 * wd * s, 0.035 * ww * s, 0.023 * m * s, 0.029 * s),
            (pelv_0.z + 0.068 * s,  0.026 * ww * s, -0.084 * wd * s, 0.032 * ww * s, 0.020 * m * s, 0.036 * s),
        ]
        for az, ax, ay, rx_a, ry_a, rz_a in ab_rows:
            _add_ellipsoid(bm, Vector((sign * ax, ay, az)), (rx_a, ry_a, rz_a), rot_deg(0, 0, sign * 6.0), segs=12, rings=8)

        # 3 Serratus Anterior rib digitations fanning cleanly beneath outer pecs!
        for si in range(3):
            sz = chest_m.z - (0.012 + si * 0.032) * s
            _add_muscle_spindle(
                bm,
                Vector((sign * 0.132 * cw * s, -0.010 * s, sz + 0.012 * s)),
                Vector((sign * 0.092 * ww * s, -0.074 * wd * s, sz - 0.010 * s)),
                0.016 * m * s, 0.019 * m * s, 0.013 * m * s, segs=10,
            )

        # External Oblique flank slab sweeping cleanly down to iliac crest V-line!
        _add_muscle_spindle(
            bm,
            Vector((sign * 0.118 * ww * s, -0.020 * wd * s, waist_0.z + 0.055 * s)),
            Vector((sign * 0.106 * pw * s, -0.054 * wd * s, pelv_0.z + 0.022 * s)),
            0.034 * m * s, 0.044 * m * s, 0.036 * m * s, segs=12,
        )

        # Athletic Gluteus Maximus + Gluteus Medius (natural sculpted curves!)
        _add_ellipsoid(
            bm,
            Vector((sign * 0.068 * pw * s, 0.064 * wd * s, pelv_0.z - 0.018 * s)),
            (0.072 * pw * s, 0.062 * wd * s, 0.082 * s), segs=14, rings=10,
        )

    # 3. NECK & STERNOCLEIDOMASTOID V-MUSCLES
    _add_muscle_spindle(
        bm,
        chest_t + Vector((0.0, 0.006 * s, -0.025 * s)),
        neck_t + Vector((0.0, -0.004 * s, 0.035 * s)),
        0.058 * prof["neck_rad"] * s, 0.054 * prof["neck_rad"] * s, 0.050 * prof["neck_rad"] * s, segs=18,
    )
    for sign in (-1.0, 1.0):
        _add_muscle_spindle(
            bm,
            Vector((sign * 0.016 * s, -0.066 * cd * s, chest_t.z - 0.012 * s)),
            Vector((sign * 0.044 * prof["neck_rad"] * s, -0.006 * s, neck_t.z + 0.018 * s)),
            0.018 * s, 0.020 * s, 0.017 * s, segs=10,
        )

    # 4. SCULPTED COMIC-BOOK HEAD & FACE (NO PINHEADS!)
    face_info = None
    if include_head:
        face_info = _sculpt_comic_head(bm, neck_t, head_t, prof, return_inserts=True)

    # 5. SCULPTED ARMS (3-Head Deltoids -> Bicep/Brachialis/Tricep -> Muscular Forearm -> 5-FINGER HAND!)
    for side, sign in [("L", -1.0), ("R", 1.0)]:
        sh = joints[f"uarm_{side}_head"]
        el = joints[f"uarm_{side}_tail"]
        wr = joints[f"farm_{side}_tail"]
        u_dir = (el - sh).normalized()
        f_dir = (wr - el).normalized()
        front = Vector((0.0, -1.0, 0.0))
        up_arm = Vector((0.0, 0.0, 1.0))

        # Armpit / Shoulder core integration (seamless, zero pinch!)
        _add_muscle_spindle(bm, sh - u_dir * (0.042 * s), sh + u_dir * (0.095 * s), 0.050 * at * s, 0.058 * at * s, 0.048 * at * s, segs=14)

        # 3-Head Sculpted Deltoid Cap (Anterior, Lateral, Posterior!)
        delt_ins = sh + u_dir * (0.110 * s)
        _add_muscle_spindle(bm, sh + front * (0.036 * s) + up_arm * (0.030 * s), delt_ins + front * (0.014 * s), 0.034 * at * s, 0.042 * at * s, 0.022 * at * s, segs=12)
        _add_muscle_spindle(bm, sh + up_arm * (0.042 * s), delt_ins, 0.040 * at * s, 0.050 * at * s, 0.024 * at * s, segs=14)
        _add_muscle_spindle(bm, sh - front * (0.036 * s) + up_arm * (0.028 * s), delt_ins - front * (0.014 * s), 0.034 * at * s, 0.042 * at * s, 0.022 * at * s, segs=12)

        # Upper Arm Structural Core + Distinct Bicep Peak + Brachialis + Horseshoe Tricep!
        _add_muscle_spindle(bm, sh + u_dir * (0.04 * s), el, 0.046 * at * s, 0.048 * at * s, 0.040 * at * s, segs=16)
        # Biceps Brachii (front-inner peak!)
        _add_muscle_spindle(
            bm,
            sh + u_dir * (0.055 * s) + front * (0.026 * at * s),
            el - u_dir * (0.022 * s) + front * (0.022 * at * s),
            0.026 * at * s, 0.040 * at * m * 0.92 * s, 0.022 * at * s, segs=14,
        )
        # Triceps Horseshoe (rear-outer sweep!)
        _add_muscle_spindle(
            bm,
            sh + u_dir * (0.048 * s) - front * (0.028 * at * s),
            el - u_dir * (0.014 * s) - front * (0.020 * at * s),
            0.028 * at * s, 0.042 * at * m * 0.92 * s, 0.024 * at * s, segs=14,
        )

        # Smooth Full-Width Elbow Bridge + Muscular Forearm + Continuous Wrist Bridge (ZERO pinched rings!)
        elbow_r = 0.050 * max(at, ft) * s
        _add_muscle_spindle(
            bm,
            el - u_dir * (0.075 * s),
            el + f_dir * (0.085 * s),
            elbow_r * 0.96, elbow_r * 1.04, elbow_r * 0.96, segs=16,
        )
        _add_ellipsoid(bm, el, (elbow_r, elbow_r, elbow_r * 1.04), segs=14, rings=10)
        _add_muscle_spindle(bm, el, wr + f_dir * (0.018 * s), 0.044 * ft * s, 0.048 * ft * s, 0.036 * ft * s, peak_t=0.30, segs=16)
        # Smooth Wrist-to-Palm Bridge (prevents hemisphere pinch on bare wrists like Venom/Hulk!)
        wrist_r = 0.035 * ft * s
        _add_muscle_spindle(
            bm,
            wr - f_dir * (0.048 * s),
            wr + f_dir * (0.042 * s),
            wrist_r * 1.02, wrist_r * 0.98, wrist_r * 0.92, segs=14,
        )
        # Outer Brachioradialis sweep (gives iconic comic-book Popeye/Hulk forearm taper!)
        _add_muscle_spindle(
            bm,
            el - u_dir * (0.035 * s) + front * (0.018 * ft * s) + up_arm * (0.016 * ft * s),
            el + f_dir * (0.145 * s) + front * (0.020 * ft * s),
            0.022 * ft * s, 0.035 * ft * m * 0.92 * s, 0.018 * ft * s, peak_t=0.40, segs=12,
        )
        # Inner Forearm Flexor belly
        _add_muscle_spindle(
            bm,
            el + f_dir * (0.015 * s) - up_arm * (0.018 * ft * s),
            wr - f_dir * (0.035 * s) - up_arm * (0.008 * ft * s),
            0.026 * ft * s, 0.034 * ft * m * 0.90 * s, 0.018 * ft * s, peak_t=0.35, segs=12,
        )

        # REAL 5-FINGERED SCULPTED HAND!
        _sculpt_5finger_hand(bm, wr, f_dir, sign, prof, style=hands.get(side, "fist"))

    # 6. SCULPTED MUSCULAR LEGS (Teardrop Quads -> Real Patella -> Diamond Calves -> 5-Toed Foot / Boot!)
    for side, sign in [("L", -1.0), ("R", 1.0)]:
        hp = joints[f"thigh_{side}_head"]
        kn = joints[f"thigh_{side}_tail"]
        an = joints[f"shin_{side}_tail"]
        ft_p = joints[f"foot_{side}_tail"]
        th_dir = (kn - hp).normalized()
        sh_dir = (an - kn).normalized()
        out_x = Vector((sign, 0.0, 0.0))
        front = Vector((0.0, -1.0, 0.0))

        # Hip socket bridge + solid anatomical thigh core
        _add_ellipsoid(bm, hp, (0.068 * lt * s, 0.068 * lt * s, 0.072 * s), segs=16, rings=10)
        _add_muscle_spindle(bm, hp, kn, 0.066 * lt * s, 0.068 * lt * s, 0.050 * lt * s, peak_t=0.38, segs=18)

        # Vastus Lateralis (outer sweeping thigh flare!)
        _add_muscle_spindle(
            bm,
            hp + th_dir * (0.035 * s) + out_x * (0.026 * lt * s),
            kn - th_dir * (0.035 * s) + out_x * (0.022 * lt * s) + front * (0.010 * s),
            0.034 * lt * s, 0.048 * lt * m * 0.90 * s, 0.026 * lt * s, peak_t=0.46, segs=14,
        )
        # Rectus Femoris (central front thigh sweep!)
        _add_muscle_spindle(
            bm,
            hp + th_dir * (0.025 * s) + front * (0.028 * lt * s),
            kn - th_dir * (0.020 * s) + front * (0.024 * lt * s),
            0.032 * lt * s, 0.045 * lt * m * 0.90 * s, 0.024 * lt * s, peak_t=0.42, segs=14,
        )
        # Vastus Medialis (iconic teardrop muscle right above inner knee!)
        _add_muscle_spindle(
            bm,
            hp + th_dir * (0.120 * s) - out_x * (0.022 * lt * s) + front * (0.014 * lt * s),
            kn - th_dir * (0.018 * s) - out_x * (0.018 * lt * s) + front * (0.018 * lt * s),
            0.026 * lt * s, 0.038 * lt * m * 0.90 * s, 0.024 * lt * s, peak_t=0.62, segs=12,
        )
        # Hamstrings (back thigh mass)
        _add_muscle_spindle(
            bm,
            hp + th_dir * (0.030 * s) - front * (0.026 * lt * s),
            kn - th_dir * (0.025 * s) - front * (0.016 * lt * s),
            0.036 * lt * s, 0.044 * lt * s, 0.028 * lt * s, peak_t=0.44, segs=12,
        )

        # Clean Anatomical Knee (Continuous front bridge + smooth condyles + Patella — ZERO crease ring!)
        _add_muscle_spindle(
            bm,
            kn - th_dir * (0.085 * s) + front * (0.014 * lt * s),
            kn + sh_dir * (0.085 * s) + front * (0.014 * lt * s),
            0.046 * lt * s, 0.050 * lt * s, 0.044 * lt * s, segs=16,
        )
        _add_ellipsoid(bm, kn, (0.050 * lt * s, 0.050 * lt * s, 0.058 * s), segs=16, rings=10)
        _add_ellipsoid(bm, kn + front * (0.036 * lt * s), (0.025 * lt * s, 0.018 * lt * s, 0.028 * s), segs=12, rings=8)

        # Shin Core + Dual-Head Diamond Gastrocnemius Calves + Tibialis Anterior + Achilles!
        _add_muscle_spindle(bm, kn, an, 0.048 * ct * s, 0.046 * ct * s, 0.032 * ct * s, peak_t=0.35, segs=16)
        # Medial calf head (fuller, sits slightly lower)
        _add_muscle_spindle(
            bm,
            kn + sh_dir * (0.035 * s) - out_x * (0.016 * ct * s) - front * (0.020 * ct * s),
            an - sh_dir * (0.082 * s) - out_x * (0.010 * ct * s) - front * (0.018 * ct * s),
            0.024 * ct * s, 0.038 * ct * m * 0.90 * s, 0.016 * ct * s, peak_t=0.45, segs=12,
        )
        # Lateral calf head (sits slightly higher)
        _add_muscle_spindle(
            bm,
            kn + sh_dir * (0.025 * s) + out_x * (0.020 * ct * s) - front * (0.018 * ct * s),
            an - sh_dir * (0.105 * s) + out_x * (0.014 * ct * s) - front * (0.014 * ct * s),
            0.024 * ct * s, 0.035 * ct * m * 0.90 * s, 0.016 * ct * s, peak_t=0.40, segs=12,
        )
        # Tibialis Anterior outer shin ridge
        _add_muscle_spindle(
            bm,
            kn + sh_dir * (0.045 * s) + out_x * (0.014 * ct * s) + front * (0.020 * ct * s),
            an - sh_dir * (0.045 * s) + front * (0.016 * ct * s),
            0.020 * ct * s, 0.026 * ct * s, 0.016 * ct * s, peak_t=0.38, segs=10,
        )
        # Achilles tendon into heel
        _add_muscle_spindle(bm, an - sh_dir * (0.10 * s) - front * (0.016 * ct * s), an - front * (0.024 * ct * s) + Vector((0, 0, -0.025 * s)), 0.016 * ct * s, 0.014 * ct * s, 0.018 * ct * s, segs=10)

        # Sculpted Foot (5 toes if barefoot, sleek heroic boot otherwise!)
        _sculpt_foot(bm, an, ft_p, sign, prof)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm, face_info


def _build_facial_inserts(face_info, mat_eye_white, mat_iris, mat_teeth, mat_maw, include_eyes=True):
    """
    Create recessed realistic eyeballs (sclera + colored iris/pupil) AND curved individual teeth +
    dark mouth interior seated strictly INSIDE the sculpted sockets/maw (NEVER floating decals!).
    Returns list of Mesh objects (to be skinned to `head` bone so they track head pose 100%!).
    """
    objs = []
    hs = face_info["hs"]
    hw = face_info["hw"]
    jw = face_info["jw"]
    h_len = face_info["h_len"]
    hb = face_info["head_base"]
    c = lambda rx, fy, tz: hb + Vector((rx * hs, -fy * hs, tz * h_len))

    # 1. Recessed Glossy Eyeballs (Natural Sclera + Bold Colored Iris + Crisp Jet-Black Pupil!)
    if include_eyes and mat_eye_white is not None and mat_iris is not None:
        bm_sclera = bmesh.new()
        bm_iris = bmesh.new()
        bm_pupil = bmesh.new()
        er = face_info["eye_rad"]
        for side_key in ("eye_L", "eye_R"):
            ep = face_info[side_key]
            ret = bmesh.ops.create_uvsphere(bm_sclera, u_segments=14, v_segments=10, radius=er)
            bmesh.ops.transform(bm_sclera, matrix=Matrix.Translation(ep), verts=ret["verts"])
            ir = bmesh.ops.create_uvsphere(bm_iris, u_segments=14, v_segments=8, radius=er * 0.64)
            bmesh.ops.transform(
                bm_iris,
                matrix=Matrix.Translation(ep + Vector((0.0, -er * 0.68, 0.0))) @ Matrix.Diagonal((1.0, 0.42, 1.0, 1.0)),
                verts=ir["verts"],
            )
            pu = bmesh.ops.create_uvsphere(bm_pupil, u_segments=12, v_segments=6, radius=er * 0.36)
            bmesh.ops.transform(
                bm_pupil,
                matrix=Matrix.Translation(ep + Vector((0.0, -er * 0.94, 0.0))) @ Matrix.Diagonal((1.0, 0.32, 1.0, 1.0)),
                verts=pu["verts"],
            )

        for nm, bm_x, mat_x in [
            ("SculptEyeSclera", bm_sclera, mat_eye_white),
            ("SculptEyeIris", bm_iris, mat_iris),
            ("SculptEyePupil", bm_pupil, mat_maw if mat_maw is not None else mat_iris),
        ]:
            bmesh.ops.recalc_face_normals(bm_x, faces=bm_x.faces)
            m_d = bpy.data.meshes.new(nm)
            bm_x.to_mesh(m_d)
            bm_x.free()
            o = bpy.data.objects.new(nm, m_d)
            link_obj(o)
            o.data.materials.append(mat_x)
            set_smooth(o)
            objs.append(o)

    # 2. Roaring Maw Dark Interior + Curved Individual Tapered Teeth (clearly framed inside open lips!)
    if face_info["mouth_style"] == "roar" and mat_teeth is not None:
        if mat_maw is not None:
            bm_m = bmesh.new()
            ret_m = bmesh.ops.create_uvsphere(bm_m, u_segments=14, v_segments=10, radius=1.0)
            xf_m = Matrix.Translation(c(0.0, 0.064, 0.214)) @ Matrix.Diagonal((0.036 * jw * hs, 0.020 * hs, 0.030 * hs, 1.0))
            bmesh.ops.transform(bm_m, matrix=xf_m, verts=ret_m["verts"])
            bmesh.ops.recalc_face_normals(bm_m, faces=bm_m.faces)
            md_m = bpy.data.meshes.new("SculptMawInterior")
            bm_m.to_mesh(md_m)
            bm_m.free()
            om = bpy.data.objects.new("SculptMawInterior", md_m)
            link_obj(om)
            om.data.materials.append(mat_maw)
            set_smooth(om)
            objs.append(om)

        bm_t = bmesh.new()
        for row_sign, tz_base in ((1.0, 0.252), (-1.0, 0.174)):
            n_teeth = 8
            for ti in range(n_teeth):
                u = (ti / float(n_teeth - 1)) * 2.0 - 1.0
                ang = u * 0.88
                rx = math.sin(ang) * 0.032 * jw
                fy = 0.060 + math.cos(ang) * 0.022
                is_canine = abs(abs(u) - 0.56) < 0.18
                tw = (0.0052 if is_canine else 0.0062) * hs
                th = (0.0140 if is_canine else 0.0102) * hs
                tz = tz_base - row_sign * (0.005 if is_canine else 0.0)
                tp = c(rx, fy, tz)
                ret_t = bmesh.ops.create_cube(bm_t, size=1.0)
                t_rot = rot_deg(0.0, 0.0, math.degrees(-ang))
                xf_t = Matrix.Translation(tp) @ t_rot.to_4x4() @ Matrix.Diagonal((tw, 0.0068 * hs, th, 1.0))
                bmesh.ops.transform(bm_t, matrix=xf_t, verts=ret_t["verts"])
        bmesh.ops.recalc_face_normals(bm_t, faces=bm_t.faces)
        md_t = bpy.data.meshes.new("SculptTeeth")
        bm_t.to_mesh(md_t)
        bm_t.free()
        ot = bpy.data.objects.new("SculptTeeth", md_t)
        link_obj(ot)
        ot.data.materials.append(mat_teeth)
        bv = ot.modifiers.new("ToothBevel", 'BEVEL')
        bv.width = 0.0008 * hs
        bv.segments = 1
        apply_modifiers(ot)
        set_smooth(ot)
        objs.append(ot)

    return objs


# ---------------------------------------------------------------------------
# Real Blender Armature + Smooth Deterministic Weights + DQ Skinning
# ---------------------------------------------------------------------------

BONE_HIERARCHY = [
    ("pelvis", None, True),
    ("spine", "pelvis", True),
    ("chest", "spine", True),
    ("neck", "chest", True),
    ("head", "neck", True),
    ("uarm_L", "chest", False),
    ("farm_L", "uarm_L", True),
    ("hand_L", "farm_L", True),
    ("uarm_R", "chest", False),
    ("farm_R", "uarm_R", True),
    ("hand_R", "farm_R", True),
    ("thigh_L", "pelvis", False),
    ("shin_L", "thigh_L", True),
    ("foot_L", "shin_L", True),
    ("thigh_R", "pelvis", False),
    ("shin_R", "thigh_R", True),
    ("foot_R", "shin_R", True),
]


def _dist_pt_seg(pt, a, b):
    ab = b - a
    l2 = ab.length_squared
    if l2 < 1e-10:
        return (pt - a).length, 0.0
    t = max(0.0, min(1.0, (pt - a).dot(ab) / l2))
    return (pt - (a + ab * t)).length, t


def _assign_smooth_anatomical_weights(obj, joints, prof, rigid_bone=None):
    """
    Assign seamless, smooth, side-aware anatomical vertex weights to `obj` and run Blender's
    `vertex_group_smooth` so shoulders, armpits, neck, elbows & knees deform with ZERO tearing or spikes!
    """
    s = prof["scale"]
    for bname, _, _ in BONE_HIERARCHY:
        if bname not in obj.vertex_groups:
            obj.vertex_groups.new(name=bname)

    if rigid_bone is not None:
        vg = obj.vertex_groups[rigid_bone]
        vg.add(list(range(len(obj.data.vertices))), 1.0, 'REPLACE')
        return

    segs = {}
    for bname, _, _ in BONE_HIERARCHY:
        h = joints[f"{bname}_head"]
        t = joints[f"{bname}_tail"]
        if bname in ("pelvis", "spine", "chest"):
            rad = 0.115 * s
        elif bname in ("neck", "head"):
            rad = 0.072 * s
        elif bname.startswith("hand") or bname.startswith("foot"):
            rad = 0.062 * s
        else:
            rad = 0.075 * s
        segs[bname] = (h, t, rad)

    z_hip = joints["thigh_L_head"].z
    sh_x_abs = abs(joints["uarm_R_head"].x)
    z_head_base = joints["head_head"].z
    jaw_front_y = -0.042 * prof["neck_rad"] * s

    # Pure-Python topological neighbor weight smoothing (6 passes -> 100% seamless armpits, neck & joints!)
    n_verts = len(obj.data.vertices)
    adj = [[] for _ in range(n_verts)]
    for e in obj.data.edges:
        a, b_v = e.vertices[0], e.vertices[1]
        adj[a].append(b_v)
        adj[b_v].append(a)

    # Store per-vertex sparse weight dicts with HEIGHT-AWARE shoulder isolation:
    #   - Below the armpit (p.z < sh_z - 0.045*s), ribcage/lats stay cleanly on `chest`/`spine`
    #   - At/above shoulder height, the ENTIRE deltoid cap smoothly follows `uarm` -> ZERO shoulder cut or armpit sack!
    sh_z = joints["uarm_R_head"].z
    v_weights = [{} for _ in range(n_verts)]
    for vi, v in enumerate(obj.data.vertices):
        p = v.co
        scores = []
        for bname, (h, t, rad) in segs.items():
            if bname.endswith("_L") and p.x > 0.020 * s:
                continue
            if bname.endswith("_R") and p.x < -0.020 * s:
                continue
            if bname.startswith(("farm_", "hand_")) and abs(p.x) < sh_x_abs * 0.90:
                continue
            if bname.startswith(("thigh_", "shin_", "foot_")) and p.z > z_hip + 0.08 * s:
                continue
            if bname == "head" and p.z < z_head_base - 0.024 * s:
                continue
            # Lock the sculpted chin & lower jaw strictly to `head` so pitching the head back NEVER stretches the chin!
            is_jaw_face = (p.z > z_head_base - 0.022 * s) and (p.y < jaw_front_y)
            if is_jaw_face and bname in ("neck", "chest", "spine"):
                continue

            d, _ = _dist_pt_seg(p, h, t)
            nd = d / rad
            w = math.exp(-2.8 * nd * nd)

            if bname.startswith("uarm_"):
                # At shoulder/deltoid height: ramp starts inside acromion (`sh_x - 0.085*s`) so the FULL deltoid moves!
                # Below the armpit (`p.z < sh_z - 0.05*s`): push ramp strictly outside the ribcage!
                below_pit = max(0.0, min(1.0, ((sh_z - 0.035 * s) - p.z) / (0.075 * s)))
                x_cut = (sh_x_abs - 0.085 * s) + below_pit * (0.090 * s)
                sh_ramp = max(0.0, min(1.0, (abs(p.x) - x_cut) / (0.085 * s)))
                w *= sh_ramp
            elif bname in ("chest", "spine"):
                arm_fade = max(0.0, min(1.0, ((sh_x_abs + 0.060 * s) - abs(p.x)) / (0.115 * s)))
                w *= arm_fade

            if w > 1e-4:
                scores.append((bname, w))

        if not scores:
            best_b = min(segs.keys(), key=lambda bn: _dist_pt_seg(p, segs[bn][0], segs[bn][1])[0])
            v_weights[vi] = {best_b: 1.0}
        else:
            scores.sort(key=lambda kv: kv[1], reverse=True)
            scores = scores[:4]
            tot = sum(w for _, w in scores)
            v_weights[vi] = {bn: w / tot for bn, w in scores}

    # 10 passes of Laplacian weight smoothing across connected mesh edges -> buttery-smooth shoulders, elbows & knees!
    for _ in range(10):
        nxt_weights = [None] * n_verts
        for vi in range(n_verts):
            nbs = adj[vi]
            if not nbs:
                nxt_weights[vi] = v_weights[vi]
                continue
            acc = {}
            for bn, w in v_weights[vi].items():
                acc[bn] = acc.get(bn, 0.0) + w * 0.50
            inv_nb = 0.50 / float(len(nbs))
            for nb in nbs:
                for bn, w in v_weights[nb].items():
                    acc[bn] = acc.get(bn, 0.0) + w * inv_nb
            # Keep top 4 bones & renormalize
            top = sorted(acc.items(), key=lambda kv: kv[1], reverse=True)[:4]
            tot = sum(w for _, w in top)
            nxt_weights[vi] = {bn: w / tot for bn, w in top} if tot > 1e-6 else v_weights[vi]
        v_weights = nxt_weights

    # Write finalized smooth weights into Blender vertex groups
    for vi, wdict in enumerate(v_weights):
        for bn, w in wdict.items():
            obj.vertex_groups[bn].add([vi], w, 'REPLACE')


def _create_and_pose_armature(joints, pose_cfg):
    """
    Create a real Blender Armature matching the A-pose joints and pose it cleanly using EITHER:
      - World-space intuitive target directions (`<bone>_dir`: (x, y, z) + optional `<bone>_roll`: deg), OR
      - Euler delta degrees (`<bone>`: (pitch_x, roll_y, yaw_z)) applied in WORLD space cleanly along the hierarchy!
    """
    arm_data = bpy.data.armatures.new("HeroRigArmature")
    arm_obj = bpy.data.objects.new("HeroRigArmature", arm_data)
    link_obj(arm_obj)

    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode='EDIT')
    ebones = arm_data.edit_bones
    for bname, parent_name, connected in BONE_HIERARCHY:
        eb = ebones.new(bname)
        eb.head = joints[f"{bname}_head"].copy()
        eb.tail = joints[f"{bname}_tail"].copy()
        eb.align_roll(Vector((0.0, 1.0, 0.0)))
        if parent_name:
            eb.parent = ebones[parent_name]
            eb.use_connect = connected
    bpy.ops.object.mode_set(mode='OBJECT')

    p_cfg = pose_cfg or {}
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode='POSE')

    pelv_off = Vector(p_cfg.get("pelvis_offset", (0.0, 0.0, 0.0)))
    pb_pelv = arm_obj.pose.bones["pelvis"]
    rest_pelv_inv = arm_data.bones["pelvis"].matrix_local.to_3x3().inverted_safe()
    pb_pelv.location = rest_pelv_inv @ pelv_off

    # Walk hierarchy parent-before-child so every bone's current world orientation is exact!
    for bname, _, _ in BONE_HIERARCHY:
        pb = arm_obj.pose.bones[bname]
        pb.rotation_mode = 'QUATERNION'
        bpy.context.view_layer.update()

        dir_key = f"{bname}_dir"
        if dir_key in p_cfg and p_cfg[dir_key] is not None:
            # Direct world-space aim direction! Zero Euler guesswork — arms & legs hit exact iconic poses!
            tgt_dir = Vector(p_cfg[dir_key]).normalized()
            cur_mat = pb.matrix.to_3x3()
            cur_dir = (cur_mat @ Vector((0.0, 1.0, 0.0))).normalized()
            world_q = cur_dir.rotation_difference(tgt_dir)
            roll_deg = float(p_cfg.get(f"{bname}_roll", 0.0))
            if abs(roll_deg) > 1e-4:
                world_q = Quaternion(tgt_dir, math.radians(roll_deg)) @ world_q
            # Convert world-space delta rotation into pose-bone local rotation
            local_m = cur_mat.transposed() @ world_q.to_matrix() @ cur_mat
            pb.rotation_quaternion = (pb.rotation_quaternion @ local_m.to_quaternion()).normalized()
        elif bname in p_cfg and p_cfg[bname]:
            rx, ry, rz = p_cfg[bname]
            world_m = Euler((math.radians(rx), math.radians(ry), math.radians(rz)), 'XYZ').to_matrix()
            cur_mat = pb.matrix.to_3x3()
            local_m = cur_mat.transposed() @ world_m @ cur_mat
            pb.rotation_quaternion = (pb.rotation_quaternion @ local_m.to_quaternion()).normalized()

    bpy.context.view_layer.update()
    bpy.ops.object.mode_set(mode='OBJECT')

    # Extract exact posed BoneFrames matching sculpt_core convention:
    #   +col2 (local Z) = bone axis (start -> end)
    #   +col1 (local Y) = BACK of character (so -fy in BoneFrame.point() ALWAYS points FRONT!)
    #   +col0 (local X) = RIGHT of character (+X!)
    posed_frames = {}
    for bname, _, _ in BONE_HIERARCHY:
        pb = arm_obj.pose.bones[bname]
        head_w = arm_obj.matrix_world @ pb.head
        tail_w = arm_obj.matrix_world @ pb.tail
        mat_w = (arm_obj.matrix_world @ pb.matrix).to_3x3()
        z_ax = (tail_w - head_w).normalized()
        # Because eb.align_roll((0,1,0)) aligned Blender bone +Z with world +Y (BACK),
        # mat_w @ (0,0,1) ALWAYS tracks the true anatomical BACK direction of this bone!
        back_raw = (mat_w @ Vector((0.0, 0.0, 1.0))).normalized()
        y_ax = (back_raw - z_ax * back_raw.dot(z_ax))
        y_ax = y_ax.normalized() if y_ax.length > 1e-5 else Vector((0.0, 1.0, 0.0))
        x_ax = y_ax.cross(z_ax).normalized()
        # Keep +X pointing toward anatomical Right (+X of Blender rest bone)
        right_hint = (mat_w @ Vector((1.0, 0.0, 0.0))).normalized()
        if x_ax.dot(right_hint) < 0.0:
            x_ax = -x_ax
        bf_basis = Matrix((x_ax, y_ax, z_ax)).transposed()
        posed_frames[bname] = BoneFrame(bname, head_w, tail_w, bf_basis)

    return arm_obj, posed_frames


class RiggedHeroSkeleton:
    """Drop-in posed skeleton compatible with `sculpt_core.HeroSkeleton` (`b(name)`, `closest_bone(pt)`)."""

    def __init__(self, bones_dict, scale, bulk=1.0):
        self.bones = bones_dict
        self.scale = scale
        self.bulk = bulk

    def b(self, name):
        # Support both `abdomen` alias for `spine` and direct bone names!
        if name == "abdomen" and "abdomen" not in self.bones:
            return self.bones["spine"]
        return self.bones[name]

    def closest_bone(self, pt):
        best_name, best_d, best_t = "chest", 1e9, 0.5
        for name, bone in self.bones.items():
            d, t = bone.dist_to_segment(pt)
            if d < best_d:
                best_d, best_name, best_t = d, name, t
        return best_name, best_t, best_d


def _build_rest_bone_frames(joints):
    """Build clean BoneFrames directly for the symmetrical A-pose skeleton (for A-pose garment sculpting!)."""
    frames = {}
    for bname, _, _ in BONE_HIERARCHY:
        head_w = joints[f"{bname}_head"].copy()
        tail_w = joints[f"{bname}_tail"].copy()
        z_ax = (tail_w - head_w).normalized()
        back_raw = Vector((0.0, 1.0, 0.0))
        y_ax = back_raw - z_ax * back_raw.dot(z_ax)
        y_ax = y_ax.normalized() if y_ax.length > 1e-5 else Vector((0.0, 1.0, 0.0))
        x_ax = y_ax.cross(z_ax).normalized()
        if x_ax.x < 0.0:
            x_ax = -x_ax
        bf_basis = Matrix((x_ax, y_ax, z_ax)).transposed()
        frames[bname] = BoneFrame(bname, head_w, tail_w, bf_basis)
    return frames


def build_rigged_superhero_statue(
    name,
    archetype="heroic",
    pose_cfg=None,
    hand_styles=None,
    mat_body=None,
    mat_eye_white=None,
    mat_iris=None,
    mat_teeth=None,
    mat_maw=None,
    include_head=True,
    include_eyes=True,
    profile_overrides=None,
    extra_rigged_objs_fn=None,
):
    """
    Build a genuine production-grade sculpted superhero statue via:
      A-pose anatomical ecorche -> fine Voxel Remesh + controlled smooth (preserves crisp anatomy!)
      -> optional tight-fitting garments sculpted on clean A-pose body -> Real Blender Armature
      Dual-Quaternion volume-preserving skinning applied simultaneously to body, inserts & garments!
    Returns `(statue_obj, insert_objs, rigged_garment_objs, rigged_skel)` if `extra_rigged_objs_fn`
    is supplied, else `(statue_obj, insert_objs, rigged_skel)`.
    """
    prof = dict(ARCHETYPES[archetype])
    if profile_overrides:
        prof.update(profile_overrides)

    joints = _build_apose_joints(prof)
    bm, face_info = _build_apose_ecorche_bmesh(joints, prof, hand_styles=hand_styles, include_head=include_head)

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()

    statue = bpy.data.objects.new(name, mesh)
    link_obj(statue)

    # FINE VOXEL REMESH + CONTROLLED SMOOTH -> smooth organic muscle junctions WITH crisp anatomical definition!
    rm = statue.modifiers.new("AnatRemesh", 'REMESH')
    rm.mode = 'VOXEL'
    rm.voxel_size = prof["voxel_size"] * prof["scale"]
    rm.adaptivity = 0.0
    rm.use_smooth_shade = True

    sm = statue.modifiers.new("MicroSmooth", 'SMOOTH')
    sm.factor = 0.45
    sm.iterations = prof["smooth_iters"]

    if prof["decimate_ratio"] < 0.99:
        dc = statue.modifiers.new("CleanDec", 'DECIMATE')
        dc.ratio = prof["decimate_ratio"]

    apply_modifiers(statue)
    set_smooth(statue)
    if mat_body is not None:
        statue.data.materials.append(mat_body)

    # Optional: build tight-fitting garments (e.g. Hulk's shredded denim shorts!) cleanly on the symmetrical A-pose body!
    garment_objs = []
    if extra_rigged_objs_fn is not None:
        apose_skel = RiggedHeroSkeleton(_build_rest_bone_frames(joints), scale=prof["scale"], bulk=prof["chest_w"])
        bpy.context.view_layer.update()
        garment_objs = list(extra_rigged_objs_fn(statue, apose_skel) or [])

    # Build separate facial inserts (recessed eyeballs, irises, pupils, curved individual teeth, dark maw)
    insert_objs = []
    if include_head and face_info is not None and (
        (include_eyes and mat_eye_white is not None and mat_iris is not None) or mat_teeth is not None
    ):
        insert_objs = _build_facial_inserts(
            face_info, mat_eye_white, mat_iris, mat_teeth, mat_maw, include_eyes=include_eyes,
        )

    # Rig & pose via Real Blender Armature with Dual-Quaternion volume-preserving deformation!
    arm_obj, posed_frames = _create_and_pose_armature(joints, pose_cfg)

    _assign_smooth_anatomical_weights(statue, joints, prof, rigid_bone=None)
    arm_mod = statue.modifiers.new("HeroArmature", 'ARMATURE')
    arm_mod.object = arm_obj
    arm_mod.use_deform_preserve_volume = True
    apply_modifiers(statue)

    # Subtle 2-pass post-pose relax polishes stretched armpits/shoulders into clay-statue perfection!
    post_sm = statue.modifiers.new("PostPosePolish", 'SMOOTH')
    post_sm.factor = 0.30
    post_sm.iterations = 2
    apply_modifiers(statue)
    set_smooth(statue)

    for g_obj in garment_objs:
        _assign_smooth_anatomical_weights(g_obj, joints, prof, rigid_bone=None)
        gm = g_obj.modifiers.new("GarmentArmature", 'ARMATURE')
        gm.object = arm_obj
        gm.use_deform_preserve_volume = True
        apply_modifiers(g_obj)
        set_smooth(g_obj)

    for ins in insert_objs:
        _assign_smooth_anatomical_weights(ins, joints, prof, rigid_bone="head")
        im = ins.modifiers.new("HeadRig", 'ARMATURE')
        im.object = arm_obj
        im.use_deform_preserve_volume = True
        apply_modifiers(ins)
        set_smooth(ins)

    bpy.data.objects.remove(arm_obj, do_unlink=True)
    bpy.context.view_layer.update()

    skel = RiggedHeroSkeleton(posed_frames, scale=prof["scale"], bulk=prof["chest_w"])
    if extra_rigged_objs_fn is not None:
        return statue, insert_objs, garment_objs, skel
    return statue, insert_objs, skel


# ---------------------------------------------------------------------------
# Crisp Layered Sculpted Comic-Book Hair Blades (NO Mushroom Bowl-Cuts!)
# ---------------------------------------------------------------------------

def add_layered_comic_hair(
    name,
    head_bone,
    mat,
    statue_obj=None,
    style="shaggy_wild",
    scale_mult=1.0,
    base_hex="#0c110e",
    tip_hex="#1c2720",
):
    """
    Sculpts sharp, layered comic-book hair using tapered diamond-ridge blade locks rooted tightly
    to the cranium (NO puffy mushroom afro wigs, NO smooth round helmets, NO spaghetti sticks!).
    """
    bm = bmesh.new()
    h = head_bone
    s = (h.length / 0.180) * scale_mult

    # Helper in head BoneFrame coords: (+X right, -Y front, +Z up from head_base -> head_top)
    hp = lambda rx, fy, tz: h.point(tz, rx * s, fy * s)
    fwd_ax = (h.basis @ Vector((0.0, -1.0, 0.0))).normalized()
    right_ax = (h.basis @ Vector((1.0, 0.0, 0.0))).normalized()
    up_ax = (h.basis @ Vector((0.0, 0.0, 1.0))).normalized()

    def _add_hair_blade(pts, widths, thicks, out_hint):
        n = len(pts)
        rings = []
        for i, p in enumerate(pts):
            if i == 0:
                tan = (pts[1] - pts[0]).normalized()
            elif i == n - 1:
                tan = (pts[-1] - pts[-2]).normalized()
            else:
                tan = (pts[i + 1] - pts[i - 1]).normalized()
            out_n = out_hint - tan * out_hint.dot(tan)
            out_n = out_n.normalized() if out_n.length > 1e-5 else up_ax
            side_n = tan.cross(out_n).normalized()
            hw = widths[i] * 0.5
            ht = thicks[i] * 0.5
            # Crisp 4-point diamond/crescent cross-section (sharp sculpted center ridge + tapered edges!)
            rings.append([
                bm.verts.new(p + side_n * hw),
                bm.verts.new(p + out_n * ht),
                bm.verts.new(p - side_n * hw),
                bm.verts.new(p - out_n * (ht * 0.65)),
            ])
        for ri in range(n - 1):
            ra, rb = rings[ri], rings[ri + 1]
            for k in range(4):
                nk = (k + 1) % 4
                bm.faces.new((ra[k], ra[nk], rb[nk], rb[k]))
        bm.faces.new(list(reversed(rings[0])))
        bm.faces.new(rings[-1])

    # 1. Hidden Inner Scalp Liner (stays strictly INSIDE the thick sculpted hair clumps — ZERO shiny dome!)
    _add_ellipsoid(
        bm, hp(0.0, -0.014, 0.72),
        (0.056 * s, 0.066 * s, 0.044 * s), h.basis, segs=14, rings=8,
    )

    if style == "shaggy_wild":
        # Bold Swept Sculpted Comic Hulk Hair Clumps (Marvel Rivals / Sideshow collectible style!):
        # Sweeps fiercely UP & BACK off his forehead so EYES & FURROWED BROW are 100% UNOBSTRUCTED!
        crown_root = hp(0.0, -0.008, 0.90)
        # A) 18 Bold Overlapping Swept Crown & Temple Clumps (zero bald spots, zero grey dome!)
        for i in range(18):
            ang = (i / 18.0) * 2.0 * math.pi + 0.10
            ca, sa = math.cos(ang), math.sin(ang)  # sa > 0 = front, sa < 0 = back
            is_front = sa > 0.20
            is_back = sa < -0.20
            # Front hair crests HIGH above the furrowed brow (z >= 0.72); sides sweep past temples; back cascades to nape!
            z_tip = 0.74 if is_front else (0.22 if is_back else 0.48)
            r_mid = 0.060 if is_front else (0.076 if is_back else 0.072)
            r_tip = 0.078 if is_front else (0.088 if is_back else 0.082)
            jitter = 0.045 * math.sin(i * 3.7)
            p0 = crown_root + right_ax * (ca * 0.012 * s) + fwd_ax * (sa * 0.012 * s)
            p1 = hp(ca * 0.048, sa * 0.052, 0.93 + jitter * 0.25)
            p2 = hp(ca * r_mid, sa * r_mid * 1.04, (0.92 + z_tip) * 0.5 + jitter * 0.5)
            p3 = hp(ca * r_tip + 0.006 * math.sin(i * 2.3), sa * r_tip * 1.02, z_tip + jitter)
            out_h = (right_ax * ca + fwd_ax * sa + up_ax * 0.60).normalized()
            _add_hair_blade(
                [p0, p1, p2, p3],
                [0.032 * s, 0.044 * s, 0.034 * s, 0.006 * s],
                [0.022 * s, 0.028 * s, 0.020 * s, 0.004 * s],
                out_h,
            )

        # B) Short Fierce Swept-Up Comic Forehead Locks (tz >= 0.72 — NEVER drops over eyes!)
        bang_specs = [
            (-0.048, -0.058, 0.70, 0.068, 0.028),
            (-0.028, -0.034, 0.73, 0.078, 0.032),
            (-0.008, -0.012, 0.72, 0.082, 0.032),
            ( 0.012,  0.018, 0.74, 0.082, 0.032),
            ( 0.032,  0.038, 0.72, 0.076, 0.030),
            ( 0.050,  0.060, 0.70, 0.066, 0.026),
        ]
        for rx0, rx1, tz_t, fy_t, bw in bang_specs:
            p0 = hp(rx0 * 0.55, 0.018, 0.95)
            p1 = hp(rx0 * 0.88, 0.066, 0.86)
            p2 = hp(rx1, fy_t, tz_t)
            _add_hair_blade(
                [p0, p1, p2],
                [bw * 0.85 * s, bw * s, 0.005 * s],
                [0.018 * s, 0.022 * s, 0.004 * s],
                (fwd_ax + up_ax * 0.75).normalized(),
            )

        # C) Layered Shaggy Nape & Back-of-Skull Locks (STRICTLY on the BACK: sin(ang) < 0 -> ang in 1.08*pi..1.92*pi!)
        for i in range(11):
            u = i / 10.0  # 0..1 from left-behind-ear around back of head to right-behind-ear!
            ang = math.pi * (1.08 + u * 0.84)  # 194 deg .. 346 deg -> sin(ang) ALWAYS NEGATIVE (BACK OF HEAD ONLY!)
            ca, sa = math.cos(ang), math.sin(ang)
            edge_f = abs(u * 2.0 - 1.0)
            tz_end = 0.16 + 0.22 * edge_f + 0.04 * math.sin(i * 4.3)
            p0 = hp(ca * 0.062, sa * 0.068, 0.66)
            p1 = hp(ca * 0.072, sa * 0.082, 0.42)
            p2 = hp(ca * 0.080, sa * 0.092, tz_end)
            out_h = (right_ax * ca + fwd_ax * sa).normalized()
            _add_hair_blade(
                [p0, p1, p2],
                [0.032 * s, 0.028 * s, 0.005 * s],
                [0.018 * s, 0.016 * s, 0.004 * s],
                out_h,
            )

    elif style == "norse_mane":
        # Flowing Layered Sculpted Golden Warrior Mane for Thor (broad sculpted waves — ZERO spaghetti sticks!)
        # Emerges cleanly from beneath helmet rim (tz <= 0.56) around temples & back, sweeping down to shoulders!
        for layer_idx, (n_locks, z_start, z_end, r_out, flare_back, w_base) in enumerate([
            (13, 0.54, -0.52, 0.076, 0.082, 0.036),   # Thick inner volume curtain
            (11, 0.58, -0.68, 0.084, 0.112, 0.032),   # Flowing outer golden wave blades
        ]):
            for i in range(n_locks):
                u = i / float(n_locks - 1)  # 0 (left temple) -> 0.5 (center back) -> 1 (right temple)
                # Strictly sides & back of head (ang from 168 deg around 270 deg back to 372 deg -> never blocks face!)
                ang = math.pi * (0.94 + u * 1.12)
                ca, sa = math.cos(ang), math.sin(ang)  # sa <= 0.18 at temples, -1.0 at center back
                back_fac = max(0.0, -sa)
                wind_x = 0.028 * (0.4 + back_fac)
                wave = 0.012 * math.sin(i * 2.7 + layer_idx * 1.4)
                z_tip = z_end + (1.0 - back_fac) * 0.36 + 0.06 * math.sin(i * 3.1)
                p0 = hp(ca * 0.064, sa * 0.066, z_start)
                p1 = hp(ca * r_out + wind_x * 0.25, sa * (r_out + 0.012) - flare_back * 0.25, z_start * 0.45 + z_tip * 0.55 + 0.14)
                p2 = hp(ca * (r_out + 0.018) + wind_x * 0.7 + wave, sa * (r_out + 0.024) - flare_back * 0.65, z_start * 0.18 + z_tip * 0.82)
                p3 = hp(ca * (r_out + 0.024) + wind_x * 1.1 + wave * 1.4, sa * (r_out + 0.026) - flare_back, z_tip)
                out_h = (right_ax * ca + fwd_ax * sa - fwd_ax * 0.35).normalized()
                _add_hair_blade(
                    [p0, p1, p2, p3],
                    [w_base * 0.90 * s, w_base * 1.12 * s, w_base * 0.82 * s, 0.005 * s],
                    [0.018 * s, 0.020 * s, 0.014 * s, 0.004 * s],
                    out_h,
                )

    elif style == "sleek_villain":
        # Lush Two-Layer Aristocratic Swept-Back Raven Hair Blades for Loki (zero gaps, zero grey sheen!)
        for layer_idx, (n_locks, z_start, z_end, r_out, flare_back, w_base) in enumerate([
            (15, 0.58, -0.34, 0.068, 0.044, 0.036),   # Dense lush inner raven curtain
            (13, 0.62, -0.44, 0.075, 0.068, 0.032),   # Sleek sweeping outer raven wave blades
        ]):
            for i in range(n_locks):
                u = i / float(n_locks - 1)
                ang = math.pi * (0.94 + u * 1.12)
                ca, sa = math.cos(ang), math.sin(ang)
                back_fac = max(0.0, -sa)
                z_tip = z_end + (1.0 - back_fac) * 0.34 + 0.04 * math.sin(i * 3.4 + layer_idx)
                curl = 0.012 * math.sin(i * 2.3 + layer_idx * 1.1)
                p0 = hp(ca * 0.058, sa * 0.060, z_start)
                p1 = hp(ca * r_out, sa * (r_out + 0.012) - flare_back * 0.25 * back_fac, z_start * 0.45 + z_tip * 0.55 + 0.14)
                p2 = hp(ca * (r_out + 0.008) + curl, sa * (r_out + 0.020) - flare_back * 0.65 * back_fac, z_tip + 0.14)
                p3 = hp(ca * (r_out + 0.014) + curl * 1.4, sa * (r_out + 0.028) - flare_back * back_fac, z_tip)
                out_h = (right_ax * ca + fwd_ax * sa - fwd_ax * 0.25).normalized()
                _add_hair_blade(
                    [p0, p1, p2, p3],
                    [w_base * 0.90 * s, w_base * 1.10 * s, w_base * 0.80 * s, 0.005 * s],
                    [0.016 * s, 0.018 * s, 0.012 * s, 0.004 * s],
                    out_h,
                )

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    link_obj(obj)
    obj.data.materials.append(mat)
    set_smooth(obj)
    return obj


def hand_axes(skel, side):
    """
    Return exact posed anatomical axes `(fwd, thumb, back, palm)` for `hand_L` or `hand_R`:
      - `fwd`: wrist -> knuckles
      - `thumb`: toward thumb edge
      - `back`: straight out the back of the knuckles (for claws, Infinity Stones, armor dorsal plates!)
      - `palm`: straight out of the palm (for repulsor blasts, weapon grips, web-shooters!)
    """
    ha = skel.b(f"hand_{side}")
    sign = 1.0 if side == "R" else -1.0
    fwd = (ha.end - ha.start).normalized()
    thumb = -(ha.basis @ Vector((0.0, 1.0, 0.0))).normalized()
    back = (fwd.cross(thumb) * (-sign)).normalized()
    palm = -back
    return fwd, thumb, back, palm


def add_sculpted_eyebrows(name, statue_obj, head_bone, mat, scowl=0.55, thick_mult=1.0):
    """Sculpt crisp, surface-projected 3D comic eyebrows hugging any posed head's brow ridge!"""
    bm = bmesh.new()
    h = head_bone
    s = h.length / 0.180
    mw = statue_obj.matrix_world
    mw_inv = mw.inverted()
    rot_norm = mw.to_3x3().inverted_safe().transposed()

    def _proj(p_ro, p_tgt, lift):
        ol = mw_inv @ p_ro
        dl = (mw_inv.to_3x3() @ (p_tgt - p_ro).normalized()).normalized()
        hit, loc, norm, _ = statue_obj.ray_cast(ol, dl, distance=0.28 * s)
        if not hit:
            hit, loc, norm, _ = statue_obj.closest_point_on_mesh(mw_inv @ p_ro.lerp(p_tgt, 0.5))
        if not hit:
            return p_ro.lerp(p_tgt, 0.5)
        return (mw @ loc) + (rot_norm @ norm).normalized() * lift

    for sign in (-1.0, 1.0):
        inner_tz = 0.562 - 0.026 * scowl
        mid_tz = 0.584 + 0.004 * scowl
        out_tz = 0.568
        pts = []
        for tz_b, rx_b in [(inner_tz, sign * 0.008), (mid_tz, sign * 0.030), (out_tz, sign * 0.052)]:
            ro = h.point(tz_b, rx_b * s, 0.18 * s)
            tgt = h.point(tz_b, 0.0, 0.0)
            pts.append(_proj(ro, tgt, 0.0024 * s))
        _add_muscle_strap(
            bm, pts,
            [0.0052 * thick_mult * s, 0.0058 * thick_mult * s, 0.0036 * thick_mult * s],
            [0.0040 * thick_mult * s, 0.0044 * thick_mult * s, 0.0028 * thick_mult * s],
            segs=7,
        )
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    link_obj(obj)
    obj.data.materials.append(mat)
    set_smooth(obj)
    return obj


def add_apose_fitted_belt(
    name,
    apose_statue,
    apose_skel,
    t_vals,
    mat,
    bone_name="spine",
    segs=28,
    front_dip=0.04,
    normal_offset=0.0045,
):
    """
    Build a millimeter-snug single-wall surface-conformed T-pose belt/sash directly onto `apose_statue`
    (arms are straight out sideways -> ZERO risk of ray-hitting an arm or floating belt loops!).
    Return this from `extra_rigged_objs_fn` so it deforms seamlessly with the Armature, then apply
    post-pose `enforce_body_clearance` + outward `SOLIDIFY`!
    """
    s = apose_skel.scale
    bn = apose_skel.b(bone_name)
    mw = apose_statue.matrix_world
    mw_inv = mw.inverted()
    rot_norm = mw.to_3x3().inverted_safe().transposed()
    bm = bmesh.new()
    grid = []
    for tv in t_vals:
        row = []
        for k in range(segs):
            ang = 2.0 * math.pi * k / segs
            t_cur = tv - front_dip * max(0.0, math.cos(ang)) ** 2
            # ang=0 -> front (+fy in BoneFrame.point), ang=pi/2 -> right (+rx)
            ro = bn.point(t_cur, math.sin(ang) * 0.28 * s, math.cos(ang) * 0.28 * s)
            tgt = bn.point(t_cur, 0.0, 0.0)
            ol = mw_inv @ ro
            dl = (mw_inv.to_3x3() @ (tgt - ro).normalized()).normalized()
            hit, loc, norm, _ = apose_statue.ray_cast(ol, dl, distance=0.32 * s)
            if hit:
                pt = (mw @ loc) + (rot_norm @ norm).normalized() * (normal_offset * s)
            else:
                pt = bn.point(t_cur, math.sin(ang) * 0.13 * s, math.cos(ang) * 0.10 * s)
            row.append(bm.verts.new(pt))
        grid.append(row)

    for r in range(len(grid) - 1):
        for c in range(segs):
            nc = (c + 1) % segs
            bm.faces.new((grid[r][c], grid[r][nc], grid[r + 1][nc], grid[r + 1][c]))

    center_ref = bn.point(sum(t_vals) / len(t_vals), 0.0, 0.0)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    score = sum((f.calc_center_median() - center_ref).dot(f.normal) for f in bm.faces)
    if score < 0.0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    link_obj(obj)
    obj.data.materials.append(mat)
    set_smooth(obj)
    return obj


def add_apose_fitted_sleeve_or_cuff(
    name,
    apose_statue,
    apose_skel,
    bone_name,
    t_stations,
    mat,
    segs=20,
    radial_lifts=None,
):
    """
    Raycast-conform a crisp single-wall glove cuff, boot shaft, pirate cuff, or sleeve directly onto
    a clean symmetrical T-pose limb so it hugs every forearm/calf muscle and deforms cleanly with the rig!
    """
    s = apose_skel.scale
    bn = apose_skel.b(bone_name)
    mw = apose_statue.matrix_world
    mw_inv = mw.inverted()
    rot_norm = mw.to_3x3().inverted_safe().transposed()
    lifts = radial_lifts if radial_lifts is not None else [0.004] * len(t_stations)

    bm = bmesh.new()
    grid = []
    for tv, lift in zip(t_stations, lifts):
        row = []
        for k in range(segs):
            ang = 2.0 * math.pi * k / segs
            ro = bn.point(tv, math.sin(ang) * 0.16 * s, math.cos(ang) * 0.16 * s)
            tgt = bn.point(tv, 0.0, 0.0)
            ol = mw_inv @ ro
            dl = (mw_inv.to_3x3() @ (tgt - ro).normalized()).normalized()
            hit, loc, norm, _ = apose_statue.ray_cast(ol, dl, distance=0.18 * s)
            if hit:
                wloc = mw @ loc
                wn = (rot_norm @ norm).normalized()
                pt = wloc + wn * (lift * s)
            else:
                pt = bn.point(tv, math.sin(ang) * 0.06 * s, math.cos(ang) * 0.06 * s)
            row.append(bm.verts.new(pt))
        grid.append(row)

    for r in range(len(grid) - 1):
        for c in range(segs):
            nc = (c + 1) % segs
            bm.faces.new((grid[r][c], grid[r][nc], grid[r + 1][nc], grid[r + 1][c]))

    center_ref = bn.point(sum(t_stations) / len(t_stations), 0.0, 0.0)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    score = sum((f.calc_center_median() - center_ref).dot(f.normal) for f in bm.faces)
    if score < 0.0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    link_obj(obj)
    obj.data.materials.append(mat)
    set_smooth(obj)
    return obj


# ---------------------------------------------------------------------------
# Multi-Ray BVH Ambient Occlusion + Collector Paint Shading
# ---------------------------------------------------------------------------

def _fibonacci_hemisphere_dirs(n_rays=16):
    """Deterministic golden-angle cosine-weighted hemisphere ray directions in tangent space (+Z = normal)."""
    dirs = []
    golden = math.pi * (3.0 - math.sqrt(5.0))
    for i in range(n_rays):
        # Cosine-weighted elevation: z = sqrt((i + 0.5) / n_rays)
        z = math.sqrt((i + 0.5) / float(n_rays))
        r = math.sqrt(max(0.0, 1.0 - z * z))
        theta = i * golden
        dirs.append(Vector((r * math.cos(theta), r * math.sin(theta), z)))
    return dirs


_HEMI_RAYS_16 = _fibonacci_hemisphere_dirs(16)


def bake_bvh_ao_and_paint(
    target_obj,
    occluder_objs,
    paint_fn,
    shadow_tint_hex=None,
    ao_strength=0.62,
    cavity_strength=0.38,
    ao_dist=0.26,
    n_rays=16,
):
    """
    Production-grade vertex shading combining:
      1. True Multi-Ray BVH Hemisphere Ambient Occlusion against the ENTIRE assembled miniature
         (body + shorts/armor + hair + weapons + base -> authentic shadows under pecs, brow, jaw,
         armpits, fingers, shorts hems, and armor seams!).
      2. Local geometric cavity wash (sharpens fine muscle ridges & cloth creases).
      3. Artistic shadow-hue shifting (warm/deep color shadows instead of flat muddy grey!).
    """
    bpy.context.view_layer.update()
    depsgraph = bpy.context.evaluated_depsgraph_get()
    occ_trees = []
    for o in occluder_objs:
        if o is None or o.type != 'MESH' or len(o.data.polygons) == 0:
            continue
        mw_o = o.matrix_world
        inv_o = mw_o.inverted_safe()
        occ_trees.append((BVHTree.FromObject(o, depsgraph), inv_o, inv_o.to_3x3()))

    mesh = target_obj.data
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.verts.ensure_lookup_table()
    bm.normal_update()

    mw = target_obj.matrix_world
    rot_m = mw.to_3x3()
    rays = _HEMI_RAYS_16[:n_rays]
    inv_n = 1.0 / float(len(rays))
    shadow_rgb = hex_to_srgb(shadow_tint_hex) if shadow_tint_hex else None

    v_colors = []
    for v in bm.verts:
        wpos = mw @ v.co
        wnorm = (rot_m @ v.normal).normalized()

        # Tangent frame around wnorm
        ref = Vector((0.0, 0.0, 1.0)) if abs(wnorm.z) < 0.85 else Vector((1.0, 0.0, 0.0))
        tx = ref.cross(wnorm).normalized()
        ty = wnorm.cross(tx).normalized()

        # 1. Multi-Ray BVH Hemisphere AO
        origin_w = wpos + wnorm * 0.0022
        occ_sum = 0.0
        for rd in rays:
            wdir = tx * rd.x + ty * rd.y + wnorm * rd.z
            hit_min = ao_dist
            hit_any = False
            for tree, inv_o, inv_r in occ_trees:
                lo = inv_o @ origin_w
                ld = (inv_r @ wdir).normalized()
                loc, _n, _i, dist = tree.ray_cast(lo, ld, hit_min)
                if loc is not None and dist < hit_min:
                    hit_min = dist
                    hit_any = True
            if hit_any:
                # Smooth distance attenuation (nearby crevices occlude deeply, distant limbs gently!)
                occ_sum += (1.0 - (hit_min / ao_dist)) ** 1.35
        ao = max(0.0, min(1.0, 1.0 - (occ_sum * inv_n) * ao_strength * 1.45))

        # 2. Local Geometric Cavity Wash (pops fine sculpted muscle lines, abs, knuckles & cloth folds!)
        if v.link_edges:
            avg = Vector((0.0, 0.0, 0.0))
            for e in v.link_edges:
                avg += e.other_vert(v).co
            avg /= len(v.link_edges)
            curv = (v.co - avg).dot(v.normal)
            cav = max(0.68, min(1.16, 0.98 + curv * 56.0 * cavity_strength))
        else:
            cav = 1.0

        # 3. Soft zenithal tabletop studio lighting gradient
        zenith = 0.88 + 0.16 * max(-1.0, min(1.0, wnorm.z))

        base_rgb = paint_fn(wpos, wnorm, ao)
        shade = ao * cav * zenith

        if shadow_rgb is not None:
            # Blend into rich artistic shadow hue inside deep AO valleys (Sideshow collectible paint look!)
            shadow_mix = max(0.0, min(0.72, (1.0 - ao) * 0.88))
            col = lerp_rgb(base_rgb, shadow_rgb, shadow_mix)
            r = max(0.0, min(1.0, col[0] * (0.58 + 0.46 * shade)))
            g = max(0.0, min(1.0, col[1] * (0.58 + 0.46 * shade)))
            b = max(0.0, min(1.0, col[2] * (0.58 + 0.46 * shade)))
        else:
            r = max(0.0, min(1.0, base_rgb[0] * shade))
            g = max(0.0, min(1.0, base_rgb[1] * shade))
            b = max(0.0, min(1.0, base_rgb[2] * shade))

        v_colors.append((srgb_to_lin(r), srgb_to_lin(g), srgb_to_lin(b), 1.0))

    bm.free()

    if "Col" in mesh.color_attributes:
        mesh.color_attributes.remove(mesh.color_attributes["Col"])
    col_attr = mesh.color_attributes.new(name="Col", type='BYTE_COLOR', domain='CORNER')
    for poly in mesh.polygons:
        for loop_idx in poly.loop_indices:
            vi = mesh.loops[loop_idx].vertex_index
            col_attr.data[loop_idx].color = v_colors[vi]
