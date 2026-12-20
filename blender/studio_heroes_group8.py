"""
HERO-TABLETOP — Studio Heroes Group 8 (Avengers Legends, Blender 5.2.1):
  1. hero_hawkeye       (Archetype: athletic — Classic Comic Winged-Mask Archer, Vertical Recurve Bow, Taut String, Quiver)
  2. hero_scarlet_witch (Archetype: female_heroic — Winged M-Tiara, Flowing Auburn Hair, Crimson Cape, Hex-Magic Orbs)
  3. hero_vision        (Archetype: heroic — Crimson Android Head, Mind Stone, High Yellow Collar/Cape, Solar Phase Column)
"""

import math
import os
import sys
import bpy
import bmesh
import numpy as np
from mathutils import Euler, Matrix, Vector

_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(_SCRIPT_DIR)
if _SCRIPT_DIR not in sys.path:
    sys.path.insert(0, _SCRIPT_DIR)

from sculpt_core import (
    add_faceted_box,
    add_faceted_cylinder,
    apply_modifiers,
    enforce_body_clearance,
    export_hero_dual,
    ground_scene_objects,
    link_obj,
    make_pbr_mat,
    rot_deg,
    set_smooth,
)
from studio_hero_engine import (
    FINGER_SETS,
    FS_EARS,
    FS_EYELIDS,
    FS_FARM_L,
    FS_FARM_R,
    FS_HAND_L_ALL,
    FS_HAND_R_ALL,
    FS_HEAD_ALL,
    FS_LIPS,
    StudioHero,
    add_sphere_part,
    build_flowing_cape,
    build_sculpted_hair_shell,
    hex_rgb01,
    render_hero_verification_sheet,
)


# ---------------------------------------------------------------------------
# Shared Clean Sculpting & Geometry Helpers
# ---------------------------------------------------------------------------

def _bezier3(p0, p1, p2, p3, t):
    u = 1.0 - t
    return (
        p0 * (u * u * u)
        + p1 * (3.0 * u * u * t)
        + p2 * (3.0 * u * t * t)
        + p3 * (t * t * t)
    )


def _log_export_stats(hero_id, objs):
    v_cnt = sum(len(o.data.vertices) for o in objs if o.type == 'MESH')
    t_cnt = sum(sum(max(0, len(p.vertices) - 2) for p in o.data.polygons) for o in objs if o.type == 'MESH')
    print(f"[DESKTOP MESH] {hero_id}: {v_cnt} verts, {t_cnt} tris ({len([o for o in objs if o.type == 'MESH'])} parts)")


def _make_bmesh_obj(name, bm, mat, smooth=True):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    md = bpy.data.meshes.new(name)
    bm.to_mesh(md)
    bm.free()
    obj = bpy.data.objects.new(name, md)
    link_obj(obj)
    if mat is not None:
        obj.data.materials.append(mat)
    if smooth:
        set_smooth(obj)
    else:
        for p in obj.data.polygons:
            p.use_smooth = False
    return obj


def _solidify_and_apply(obj, thickness, offset=0.0, subsurf=0, smooth=True):
    if thickness > 1e-5:
        sol = obj.modifiers.new("Solidify", 'SOLIDIFY')
        sol.thickness = thickness
        sol.offset = offset
        sol.use_rim = True
        sol.use_even_offset = False
    if subsurf > 0:
        ss = obj.modifiers.new("Subsurf", 'SUBSURF')
        ss.levels = subsurf
        ss.render_levels = subsurf
    apply_modifiers(obj)
    if smooth:
        set_smooth(obj)
    else:
        for p in obj.data.polygons:
            p.use_smooth = False
    return obj


def _loft_tube(bm, pts, rads, segs=10, aspect_x=1.0, aspect_y=1.0, cap_start=True, cap_end=True, up_hint=None):
    """Loft a smooth closed tubular mesh along a 3D polyline with parallel-transport framing."""
    n = len(pts)
    if n < 2:
        return
    tangents = []
    for i in range(n):
        if i == 0:
            t = pts[1] - pts[0]
        elif i == n - 1:
            t = pts[-1] - pts[-2]
        else:
            t = pts[i + 1] - pts[i - 1]
        tangents.append(t.normalized() if t.length > 1e-6 else Vector((0, 0, 1)))

    ref = up_hint.normalized() if (up_hint is not None and up_hint.length > 1e-5) else Vector((0, 1, 0))
    if abs(tangents[0].dot(ref)) > 0.92:
        ref = Vector((1, 0, 0)) if abs(tangents[0].x) < 0.85 else Vector((0, 0, 1))
    ax = (ref - tangents[0] * ref.dot(tangents[0])).normalized()
    ay = tangents[0].cross(ax).normalized()

    rings = []
    for i, (pt, rad, td) in enumerate(zip(pts, rads, tangents)):
        if i > 0:
            q = tangents[i - 1].rotation_difference(td)
            ax = (q @ ax)
            ax = (ax - td * ax.dot(td)).normalized()
            ay = td.cross(ax).normalized()
        ring = []
        for k in range(segs):
            a = 2.0 * math.pi * k / segs
            v_pos = pt + ax * (math.cos(a) * rad * aspect_x) + ay * (math.sin(a) * rad * aspect_y)
            ring.append(bm.verts.new(v_pos))
        rings.append(ring)

    for ri in range(n - 1):
        ra, rb = rings[ri], rings[ri + 1]
        for k in range(segs):
            nk = (k + 1) % segs
            bm.faces.new((ra[k], ra[nk], rb[nk], rb[k]))
    if cap_start:
        bm.faces.new(list(reversed(rings[0])))
    if cap_end:
        bm.faces.new(rings[-1])


def _build_torus_ribbon(name, center, radius, band_w, band_t, rot_mat, mat, segs=36, arc_frac=1.0, wave_amp=0.0, wave_freq=3.0):
    """Sleek translucent energy ring / partial arc ribbon."""
    bm = bmesh.new()
    n = max(8, int(round(segs * arc_frac)))
    closed = arc_frac >= 0.995
    rings = []
    for i in range(n + (0 if closed else 1)):
        t = i / float(segs)
        ang = 2.0 * math.pi * t
        ca, sa = math.cos(ang), math.sin(ang)
        z_w = math.sin(ang * wave_freq) * wave_amp
        rad_dir = Vector((ca, sa, 0.0))
        c_pt = Vector((ca * radius, sa * radius, z_w))
        taper = 1.0
        if not closed:
            u = i / float(n)
            taper = math.sin(u * math.pi) ** 0.45
        hw = band_w * 0.5 * taper
        ht = band_t * 0.5 * taper
        p0 = c_pt - rad_dir * hw + Vector((0, 0, -ht))
        p1 = c_pt + rad_dir * hw + Vector((0, 0, -ht))
        p2 = c_pt + rad_dir * hw + Vector((0, 0,  ht))
        p3 = c_pt - rad_dir * hw + Vector((0, 0,  ht))
        rings.append([bm.verts.new(Vector(center) + (rot_mat @ p)) for p in (p0, p1, p2, p3)])
    count = len(rings) if closed else len(rings) - 1
    for i in range(count):
        ra = rings[i]
        rb = rings[(i + 1) % len(rings)]
        for k in range(4):
            nk = (k + 1) % 4
            bm.faces.new((ra[k], ra[nk], rb[nk], rb[k]))
    if not closed:
        bm.faces.new(list(reversed(rings[0])))
        bm.faces.new(rings[-1])
    return _make_bmesh_obj(name, bm, mat, smooth=True)


def _add_diorama_disc(name, radius, height, mat, segs=24, z_base=0.0, bevel=0.008, center_xy=(0.0, 0.0)):
    return add_faceted_cylinder(
        name,
        Vector((center_xy[0], center_xy[1], z_base + height * 0.5)),
        radius * 1.03,
        radius,
        height,
        None,
        mat,
        segs=segs,
        bevel=bevel,
        smooth=False,
    )


def _recenter_hero_xy(hero, bones, ref_xy):
    """Shift all posed hero objects & bone snapshots horizontally so ref_xy lands cleanly at (0, 0)
    (guarantees plinth sits centered on the circular Oreo clix_base with ZERO overhang!)."""
    dx, dy = -float(ref_xy[0]), -float(ref_xy[1])
    shift = Vector((dx, dy, 0.0))
    for o in hero.all_objs:
        if o.type == 'MESH':
            for v in o.data.vertices:
                v.co.x += dx
                v.co.y += dy
            o.data.update()
    for binfo in bones.values():
        binfo["head"] = binfo["head"] + shift
        binfo["tail"] = binfo["tail"] + shift
        m4 = binfo["matrix"].copy()
        m4.translation = m4.translation + shift
        binfo["matrix"] = m4


def _measure_body_fs_center(hero, fs_set):
    pts = [
        v.co.copy()
        for vi, v in enumerate(hero.body.data.vertices)
        if (hero.vert_fs[vi] & fs_set)
    ]
    if not pts:
        return Vector()
    return sum(pts, Vector()) / len(pts)


def _add_fletched_arrow(name_prefix, p_nock, p_tip, mat_shaft, mat_fletch, mat_head, mat_glow=None, radius=0.0042, fletch_len=0.072, is_trick_head=False):
    """Build a crisp carbon-shaft arrow from p_nock -> p_tip with 3 angled feather vanes and a sculpted broadhead."""
    objs = []
    vec = p_tip - p_nock
    length = vec.length
    if length < 1e-4:
        return objs
    axis = vec.normalized()
    ref = Vector((0, 0, 1)) if abs(axis.z) < 0.88 else Vector((1, 0, 0))
    ax1 = ref.cross(axis).normalized()
    ax2 = axis.cross(ax1).normalized()
    rot3 = Matrix((ax1, ax2, axis)).transposed()

    shaft_len = length * 0.90
    shaft_c = p_nock + axis * (shaft_len * 0.5)
    objs.append(add_faceted_cylinder(
        f"{name_prefix}_Shaft", shaft_c, radius, radius * 0.95, shaft_len, rot3, mat_shaft, segs=8, bevel=0.0, smooth=True,
    ))
    objs.append(add_faceted_cylinder(
        f"{name_prefix}_Nock", p_nock + axis * 0.008, radius * 1.35, radius * 1.15, 0.018, rot3, mat_fletch, segs=8, bevel=0.001, smooth=True,
    ))

    # 3 angled comic feather fletching vanes near p_nock
    bm_fl = bmesh.new()
    fl_start = p_nock + axis * 0.018
    for k in range(3):
        ang = math.radians(k * 120.0 + 30.0)
        rad_dir = ax1 * math.cos(ang) + ax2 * math.sin(ang)
        side_dir = axis.cross(rad_dir).normalized()
        ht = 0.0016
        vane_h = 0.0175
        p0 = fl_start + rad_dir * (radius * 0.8)
        p1 = fl_start + axis * (fletch_len * 0.18) + rad_dir * (radius + vane_h)
        p2 = fl_start + axis * (fletch_len * 0.84) + rad_dir * (radius + vane_h * 0.88)
        p3 = fl_start + axis * fletch_len + rad_dir * (radius * 0.8)
        f_ring = [bm_fl.verts.new(p + side_dir * ht) for p in (p0, p1, p2, p3)]
        b_ring = [bm_fl.verts.new(p - side_dir * ht) for p in (p0, p1, p2, p3)]
        bm_fl.faces.new(f_ring)
        bm_fl.faces.new(list(reversed(b_ring)))
        for idx in range(4):
            ni = (idx + 1) % 4
            bm_fl.faces.new((f_ring[idx], b_ring[idx], b_ring[ni], f_ring[ni]))
    objs.append(_make_bmesh_obj(f"{name_prefix}_Fletch", bm_fl, mat_fletch, smooth=False))

    head_base = p_nock + axis * shaft_len
    head_len = length - shaft_len
    if is_trick_head:
        objs.append(add_faceted_cylinder(
            f"{name_prefix}_Collar", head_base + axis * (head_len * 0.16),
            radius * 1.9, radius * 1.7, head_len * 0.34, rot3, mat_head, segs=10, bevel=0.0015, smooth=True,
        ))
        if mat_glow is not None:
            objs.append(add_faceted_cylinder(
                f"{name_prefix}_GlowCore", head_base + axis * (head_len * 0.48),
                radius * 2.1, radius * 1.9, head_len * 0.34, rot3, mat_glow, segs=12, bevel=0.002, smooth=True,
            ))
        bm_hd = bmesh.new()
        ret_cone = bmesh.ops.create_cone(
            bm_hd, cap_ends=True, cap_tris=False, segments=6,
            radius1=radius * 1.85, radius2=0.0012, depth=head_len * 0.56,
        )
        cone_c = head_base + axis * (head_len * 0.78)
        bmesh.ops.transform(bm_hd, matrix=Matrix.Translation(cone_c) @ rot3.to_4x4(), verts=ret_cone["verts"])
        for k in range(3):
            ang = math.radians(k * 120.0)
            r_dir = ax1 * math.cos(ang) + ax2 * math.sin(ang)
            s_dir = axis.cross(r_dir).normalized()
            bt = 0.0018
            q0 = head_base + axis * (head_len * 0.25) + r_dir * (radius * 1.3)
            q1 = head_base + axis * (head_len * 0.42) + r_dir * (radius * 4.0)
            q2 = p_tip + axis * 0.006
            fr = [bm_hd.verts.new(p + s_dir * bt) for p in (q0, q1, q2)]
            br = [bm_hd.verts.new(p - s_dir * bt) for p in (q0, q1, q2)]
            bm_hd.faces.new(fr)
            bm_hd.faces.new(list(reversed(br)))
            for idx in range(3):
                ni = (idx + 1) % 3
                bm_hd.faces.new((fr[idx], br[idx], br[ni], fr[ni]))
        objs.append(_make_bmesh_obj(f"{name_prefix}_Head", bm_hd, mat_head, smooth=False))
    else:
        objs.append(add_faceted_cylinder(
            f"{name_prefix}_Head", head_base + axis * (head_len * 0.5),
            radius * 1.8, 0.001, head_len, rot3, mat_head, segs=6, bevel=0.0, smooth=False,
        ))
    return objs


# ===========================================================================
# 1. HERO HAWKEYE — Classic Comic Avengers Archer (Athletic, height_mult=1.00)
# ===========================================================================

def build_hero_hawkeye(models_dir, mobile_dir, audit_dir=None):
    hero = StudioHero(
        archetype="athletic",
        height_mult=1.00,
        hand_styles={"L": "grip", "R": "point"},
        expression={"brow": 0.65},
    )
    hs = hero.total_scale
    hb = hero.get_head_bounds()

    # 1. Crisp 1024x1024 UV-painted Classic Comic Hawkeye Costume (rich saturated royal-purple + midnight-navy!)
    c_purple   = hex_rgb01("#5b21b6")
    c_purple_d = hex_rgb01("#3b0764")
    c_navy     = hex_rgb01("#172554")
    c_navy_d   = hex_rgb01("#0f172a")
    c_silver   = hex_rgb01("#e2e8f0")
    c_skin     = hex_rgb01("#dfa985")
    c_skin_s   = hex_rgb01("#c08662")
    c_lip      = hex_rgb01("#aa685c")
    c_brow     = hex_rgb01("#4c3520")

    def paint_hawkeye(X, Y, Z, NY, FS):
        rgb = np.empty(X.shape + (3,), dtype=np.float32)
        rgb[:] = c_purple

        ax = np.abs(X)
        is_head = np.isin(FS, list(FS_HEAD_ALL))
        is_arms = np.isin(FS, [20, 21, 11, 12])
        is_hands = np.isin(FS, list(FS_HAND_L_ALL | FS_HAND_R_ALL))
        is_torso = (~is_head) & (~is_arms) & (~is_hands)

        # Fine chainmail scale pattern across royal-purple upper tunic (chest & upper back)
        tunic_upper = (Z > 0.96) & (Z < 1.44) & is_torso
        scale_pat = 0.5 + 0.5 * np.sin(X * 265.0) * np.sin(Z * 265.0)
        rgb[tunic_upper] = c_purple * (0.88 + 0.16 * scale_pat[tunic_upper, None])

        # Iconic Classic Midnight-Navy (#172554) V-shaped chest panels & flank seams!
        front_chest = (Y < -0.025) & (Z > 0.96) & (Z < 1.42) & is_torso
        # Bold midnight-navy V-chest panel plunging cleanly to sternum + clean geometric shoulder trim
        chest_v_front = front_chest & (Z > 1.13 + ax * 1.48) & (Z < 1.39) & (ax < 0.130)
        rgb[chest_v_front] = c_navy * (0.90 + 0.14 * scale_pat[chest_v_front, None])
        v_border = front_chest & (np.abs((Z - 1.13) - ax * 1.48) < 0.009) & (ax < 0.132)
        rgb[v_border] = c_purple_d
        # Clean midnight-navy back Y-panel & tailored torso flanks
        back_v = (Y > 0.025) & (Z > 1.15 + ax * 1.25) & (Z < 1.41) & (ax < 0.140) & is_torso
        rgb[back_v] = c_navy
        flanks = (Z > 0.94) & (Z < 1.27) & (ax > 0.106) & (ax < 0.175) & is_torso
        rgb[flanks] = c_navy

        # Legs: rich royal-purple archer tights with subtle midnight-navy outer thigh panel
        leg_outer = (Z > 0.36) & (Z < 0.88) & (ax > 0.148)
        rgb[leg_outer] = c_navy
        rgb[Z < 0.35] = c_purple_d

        # Silky Smooth-SDF Sleeveless Armholes -> Warm Athletic Bare Arms (ZERO shoulder seam smudge!)
        front_w = np.clip((-Y + 0.02) / 0.12, 0.0, 1.0)
        dz_a = np.clip((Z - 1.285) / 0.138, -1.6, 1.6)
        armhole_x = 0.148 - 0.008 * (dz_a * dz_a) - 0.006 * front_w
        d_arm = armhole_x - ax
        arm_skin_w = np.clip((0.0020 - d_arm) / 0.0055, 0.0, 1.0)
        arm_skin_w = np.where((Z > 1.02) & (~is_head), arm_skin_w, 0.0)
        arm_skin_w = np.where(is_arms | is_hands, 1.0, arm_skin_w)
        piping = np.exp(-(((d_arm - 0.0050) / 0.0034) ** 2)) * np.where((Z > 1.16) & is_torso, 1.0, 0.0)
        rgb = rgb * (1.0 - piping[..., None] * 0.65) + c_navy_d * (piping[..., None] * 0.65)

        arm_col = np.where((NY > 0.18)[..., None], c_skin * 0.86 + c_skin_s * 0.14, c_skin)
        rgb = rgb * (1.0 - arm_skin_w[..., None]) + arm_col * arm_skin_w[..., None]

        # Sleek dark charcoal-navy archery shooting tab on right drawing fingers
        r_finger_fs = set(sum([FINGER_SETS["R"][k] for k in ("index", "middle", "ring")], []))
        rgb[np.isin(FS, list(r_finger_fs))] = c_navy_d

        # Iconic Winged Purple Cowl Mask: wraps crown, temples, brow & sleek V-nose-bridge; open lower face/jaw & eyes!
        rgb[is_head] = c_purple
        front_face = is_head & (Y < -0.045)
        # Sleek pointed V-nosepiece on bridge, open nose tip, cheeks, mouth & chiseled jaw!
        nose_v_drop = 0.018 * np.clip(1.0 - ax / 0.024, 0.0, 1.0)
        lower_face = front_face & (Z < (1.552 - nose_v_drop) - 0.16 * ax) & (Z > 1.430) & (ax < 0.068)
        neck_front = (Z > 1.375) & (Z < 1.455) & (Y < -0.015) & (ax < 0.072)
        eye_cut_l = front_face & (((X - 0.032) / 0.0215) ** 2 + ((Z - 1.576) / 0.0120) ** 2 < 1.0)
        eye_cut_r = front_face & (((X + 0.032) / 0.0215) ** 2 + ((Z - 1.576) / 0.0120) ** 2 < 1.0)
        face_skin = lower_face | neck_front | eye_cut_l | eye_cut_r
        rgb[face_skin] = c_skin

        # Jawline shadow & heroic comic lips/brows
        jaw_sh = lower_face & (Z < 1.476) & (ax > 0.020)
        rgb[jaw_sh] = rgb[jaw_sh] * 0.85 + c_skin_s * 0.15
        lips = (FS == 8) & (Y < -0.104)
        rgb[lips] = c_skin * 0.36 + c_lip * 0.64
        brow_z = 1.588 + 0.004 * np.clip((ax - 0.015) / 0.035, 0.0, 1.0)
        rgb[(eye_cut_l | eye_cut_r) & (np.abs(Z - brow_z) < 0.0034)] = c_brow

        # Crisp pale-silver 'H' painted on cowl forehead beneath 3D embossed 'H'
        fh = is_head & (Y < -0.110) & (Z > 1.608) & (Z < 1.656) & (ax < 0.026)
        h_l = (np.abs(X - 0.011) < 0.0040) & (Z > 1.612) & (Z < 1.652)
        h_r = (np.abs(X + 0.011) < 0.0040) & (Z > 1.612) & (Z < 1.652)
        h_bar = (np.abs(Z - 1.632) < 0.0038) & (ax < 0.013)
        rgb[fh & (h_l | h_r | h_bar)] = c_silver

        return rgb

    hero.paint_body_uv_texture("hero_hawkeye", paint_hawkeye, res=1024, roughness=0.74, metallic=0.0, coat=0.0, mobile_mat_type=0)
    hero.paint_eyeballs(sclera_hex="#f4f6fa", iris_hex="#2563eb", pupil_hex="#090c14")

    # 2. PBR Materials (rich matte-satin royal-purple gear/leather vs crisp metallic recurve bow & hardware!)
    mat_purple_gear = make_pbr_mat("HawkPurpleGear", "#5b21b6", metallic=0.02, roughness=0.70, coat=0.0, specular=0.22, mobile_mat_type=0)
    mat_purple_dark = make_pbr_mat("HawkPurpleDark", "#3b0764", metallic=0.02, roughness=0.74, coat=0.0, specular=0.20, mobile_mat_type=0)
    mat_dark_gear   = make_pbr_mat("HawkDarkGear",   "#161d2e", metallic=0.04, roughness=0.72, coat=0.0, specular=0.20, mobile_mat_type=0)
    mat_dark_sole   = make_pbr_mat("HawkBootSole",   "#10131c", metallic=0.02, roughness=0.84, coat=0.0, specular=0.18, mobile_mat_type=0)
    mat_quiver_lth  = make_pbr_mat("HawkQuiverLth",  "#4c1d95", metallic=0.02, roughness=0.74, coat=0.0, specular=0.20, mobile_mat_type=0)
    mat_silver      = make_pbr_mat("HawkSilver",     "#dde5f0", metallic=0.88, roughness=0.24, coat=0.22, mobile_mat_type=1)
    mat_bow_black   = make_pbr_mat("HawkBowBlack",   "#181d29", metallic=0.84, roughness=0.26, coat=0.20, mobile_mat_type=1)
    mat_bow_purple  = make_pbr_mat("HawkBowPurple",  "#6d28d9", metallic=0.84, roughness=0.24, coat=0.22, mobile_mat_type=1)
    mat_carbon      = make_pbr_mat("HawkCarbon",     "#181b22", metallic=0.20, roughness=0.48, coat=0.0, mobile_mat_type=0)
    mat_fletch_purp = make_pbr_mat("HawkFletchPurp", "#7e22ce", metallic=0.00, roughness=0.72, coat=0.0, mobile_mat_type=0)
    mat_fletch_gold = make_pbr_mat("HawkFletchGold", "#d99b06", metallic=0.04, roughness=0.68, coat=0.0, mobile_mat_type=0)
    mat_arrow_gold  = make_pbr_mat("HawkArrowGold",  "#eab308", metallic=0.88, roughness=0.24, coat=0.20, mobile_mat_type=1)
    mat_arrow_glow  = make_pbr_mat("HawkTrickGlow",  "#ff223a", metallic=0.00, roughness=0.14, emission_hex="#ef4444", emission_strength=4.2, mobile_mat_type=3)
    mat_string      = make_pbr_mat("HawkBowString",  "#e2e8f0", metallic=0.82, roughness=0.26, mobile_mat_type=1)

    # 3. Purple Fitted Archer Boots with Flared Pirate Cuffs (`top_z=0.38`, `cuff_flare=0.022`)
    hero.build_fitted_boots(
        "HawkBoots",
        mat_purple_gear,
        top_z=0.38,
        cuff_flare=0.022,
        sole_mat=mat_dark_sole,
        trim_mat=mat_purple_dark,
        trim_band=0.022,
    )

    # 4. Sleek Dark Archery Wrist-Guard Bracer on LEFT Forearm + slim right wrist strap
    hero.extract_shell(
        "HawkLeftBracer",
        lambda rx, ry, rz, fs: (fs == FS_FARM_L) and (0.892 <= rz <= 1.032),
        mat_dark_gear,
        offset=0.0055,
        thickness=0.008,
        cuff_z_band=(0.995, 1.032),
        cuff_flare=0.007,
        smooth_iters=2,
    )
    hero.extract_shell(
        "HawkRightWristBand",
        lambda rx, ry, rz, fs: (fs == FS_FARM_R) and (0.892 <= rz <= 0.940),
        mat_dark_gear,
        offset=0.0045,
        thickness=0.006,
        smooth_iters=2,
    )

    # 5. Dark Utility Belt + Silver 'H' Buckle + Hip-Hugged Side Pouches (strictly filtered to pelvis FS!)
    hero.extract_shell(
        "HawkBelt",
        lambda rx, ry, rz, fs: (0.938 <= rz <= 0.996) and (fs in (18, 19)) and (abs(rx) < 0.20),
        mat_dark_gear,
        offset=0.0085,
        thickness=0.011,
        smooth_iters=2,
    )

    body_vs = [v.co for v in hero.body.data.vertices]
    pelvis_vs = [v.co for vi, v in enumerate(hero.body.data.vertices) if (18 in hero.vert_fs[vi]) or (19 in hero.vert_fs[vi])]
    bz = 0.967 * hs
    near_b = [p.y for p in pelvis_vs if abs(p.z - bz) < 0.022 * hs and abs(p.x) < 0.035 * hs and p.y < 0]
    y_b = (min(near_b) if near_b else -0.128 * hs) - 0.018 * hs
    hero.attach_rigid_to_bone(
        add_faceted_box("HawkBucklePlate", Vector((0.0, y_b, bz)), (0.068 * hs, 0.018 * hs, 0.052 * hs), None, mat_dark_gear, bevel=0.004 * hs),
        "pelvis",
    )
    for h_name, loc, sz in [
        ("HawkBuckleH_L", Vector(( 0.014 * hs, y_b - 0.010 * hs, bz)), (0.009 * hs, 0.008 * hs, 0.036 * hs)),
        ("HawkBuckleH_R", Vector((-0.014 * hs, y_b - 0.010 * hs, bz)), (0.009 * hs, 0.008 * hs, 0.036 * hs)),
        ("HawkBuckleH_M", Vector(( 0.000,      y_b - 0.010 * hs, bz)), (0.032 * hs, 0.008 * hs, 0.009 * hs)),
    ]:
        hero.attach_rigid_to_bone(add_faceted_box(h_name, loc, sz, None, mat_silver, bevel=0.0018 * hs), "pelvis")

    # Side tactical arrow-tip pouches hugging actual hip waist (STRICTLY pelvis_vs — ZERO floating!)
    for sgn, sname in ((1.0, "L"), (-1.0, "R")):
        near_sx = [p.x for p in pelvis_vs if abs(p.z - bz) < 0.025 * hs and p.x * sgn > 0.08 * hs and abs(p.y) < 0.06 * hs]
        px = (max(near_sx) if sgn > 0 else min(near_sx)) if near_sx else (sgn * 0.155 * hs)
        hero.attach_rigid_to_bone(
            add_faceted_box(
                f"HawkPouch_{sname}",
                Vector((px + sgn * 0.010 * hs, -0.018 * hs, bz - 0.003 * hs)),
                (0.024 * hs, 0.044 * hs, 0.048 * hs),
                rot_deg(0, 0, sgn * 10),
                mat_dark_gear,
                bevel=0.004 * hs,
            ),
            "pelvis",
        )

    # 6. Sleek Smooth Diagonal Leather Quiver Harness Strap (hugging actual torso contour, ZERO staircase!)
    torso_vs = [v.co for vi, v in enumerate(hero.body.data.vertices) if (1 in hero.vert_fs[vi]) or (19 in hero.vert_fs[vi])]
    bm_st = bmesh.new()
    st_n = 28
    strap_pts_f = []
    strap_pts_b = []
    # Trace cleanly from right collarbone (-0.103, 1.38) -> front diagonal across chest -> left hip (+0.133, 0.98) -> back up to right collarbone!
    for k in range(st_n):
        ang = 2.0 * math.pi * k / st_n  # 0=front center, pi/2=left hip, pi=back center, 3pi/2=right collarbone
        ca, sa = math.cos(ang), math.sin(ang)
        # Parametric diagonal ellipse around torso (medial of bare right deltoid!)
        sx = 0.118 * hs * sa + 0.015 * hs
        sz = 1.185 * hs - 0.195 * hs * sa
        want_front = (ca >= 0.0)
        # Snap to exact nearest torso surface vertex at (sx, sz) on front/back side!
        cands = [p for p in torso_vs if abs(p.z - sz) < 0.045 * hs and abs(p.x - sx) < 0.055 * hs and ((p.y < 0) if want_front else (p.y >= 0))]
        if cands:
            best = min(cands, key=lambda p: p.y) if want_front else max(cands, key=lambda p: p.y)
            sy = best.y + (-0.009 * hs if want_front else 0.009 * hs)
        else:
            sy = (-0.135 if want_front else 0.115) * hs * (0.4 + 0.6 * abs(ca))
        # Raise slightly over top of right shoulder crest
        if sa < -0.82:
            sz += 0.025 * hs * ((-sa - 0.82) / 0.18)
        strap_pts_f.append(Vector((sx, sy, sz)))

    # Smooth the polyline cleanly with 3 Laplacian passes
    for _ in range(3):
        sm = []
        for k in range(st_n):
            p_prev = strap_pts_f[(k - 1) % st_n]
            p_curr = strap_pts_f[k]
            p_next = strap_pts_f[(k + 1) % st_n]
            sm.append(p_curr.lerp((p_prev + p_next) * 0.5, 0.35))
        strap_pts_f = sm

    # Build clean flat rectangular leather belt strap along the closed loop
    strap_rings = []
    for k in range(st_n):
        p = strap_pts_f[k]
        t_dir = (strap_pts_f[(k + 1) % st_n] - strap_pts_f[(k - 1) % st_n]).normalized()
        out_n = Vector((p.x, p.y, 0.0))
        if out_n.length < 1e-4:
            out_n = Vector((0, -1, 0))
        out_n.normalize()
        # Orthogonalize out_n against tangent
        out_n = (out_n - t_dir * out_n.dot(t_dir)).normalized()
        w_dir = t_dir.cross(out_n).normalized()
        hw_s = 0.0185 * hs
        ht_s = 0.0045 * hs
        strap_rings.append([
            bm_st.verts.new(p - w_dir * hw_s - out_n * ht_s),
            bm_st.verts.new(p + w_dir * hw_s - out_n * ht_s),
            bm_st.verts.new(p + w_dir * hw_s + out_n * ht_s),
            bm_st.verts.new(p - w_dir * hw_s + out_n * ht_s),
        ])
    for k in range(st_n):
        ra = strap_rings[k]
        rb = strap_rings[(k + 1) % st_n]
        for j in range(4):
            nj = (j + 1) % 4
            bm_st.faces.new((ra[j], ra[nj], rb[nj], rb[j]))
    hero.attach_rigid_to_bone(_make_bmesh_obj("HawkQuiverStrap", bm_st, mat_dark_gear, smooth=True), "chest")

    # 7. Iconic Winged Purple Cowl + Crisp 3D 'H' + Broad Flared Swept-Back Comic Mask Wings!
    # Clean smooth cowl wrapping cranium, brow & temples (NO lumpy round nose pill!)
    hero.extract_shell(
        "HawkCowl",
        lambda rx, ry, rz, fs: (
            (fs in FS_HEAD_ALL)
            and (
                (rz > 1.594)
                or (ry > -0.052 and rz > 1.495)
                or (abs(rx) > 0.056 and rz > 1.538)
            )
        ),
        mat_purple_gear,
        offset=0.005,
        thickness=0.0075,
        smooth_iters=3,
    )

    # Crisp 3D Pale-Silver Forehead 'H'
    fh_pts = [
        v.co for vi, v in enumerate(hero.body.data.vertices)
        if (hero.vert_fs[vi] & FS_HEAD_ALL)
        and abs(v.co.x) < 0.020 * hs
        and (hb["eye_z"] + 0.028 * hs) < v.co.z < (hb["eye_z"] + 0.066 * hs)
        and v.co.y < hb["center"].y - 0.04 * hs
    ]
    fh_y = min((p.y for p in fh_pts), default=hb["min_y"] + 0.008 * hs) - 0.0115 * hs
    hz_mid = hb["eye_z"] + 0.046 * hs
    bm_h = bmesh.new()
    for p0, p1, w_bar in [
        (Vector((-0.0115 * hs, fh_y + 0.001 * hs, hz_mid - 0.016 * hs)),
         Vector((-0.0115 * hs, fh_y + 0.006 * hs, hz_mid + 0.017 * hs)), 0.0050 * hs),
        (Vector(( 0.0115 * hs, fh_y + 0.001 * hs, hz_mid - 0.016 * hs)),
         Vector(( 0.0115 * hs, fh_y + 0.006 * hs, hz_mid + 0.017 * hs)), 0.0050 * hs),
        (Vector((-0.0110 * hs, fh_y + 0.003 * hs, hz_mid)),
         Vector(( 0.0110 * hs, fh_y + 0.003 * hs, hz_mid)),             0.0048 * hs),
    ]:
        d = p1 - p0
        ret = bmesh.ops.create_cube(bm_h, size=1.0)
        if d.length > 1e-5:
            rm = d.normalized().to_track_quat('Z', 'Y').to_matrix().to_4x4()
            xf = Matrix.Translation((p0 + p1) * 0.5) @ rm @ Matrix.Diagonal((w_bar, 0.0065 * hs, d.length + 0.002 * hs, 1.0))
        else:
            xf = Matrix.Translation(p0) @ Matrix.Diagonal((w_bar, 0.0065 * hs, w_bar, 1.0))
        bmesh.ops.transform(bm_h, matrix=xf, verts=ret["verts"])
    hero.attach_rigid_to_bone(_make_bmesh_obj("HawkForeheadH", bm_h, mat_silver, smooth=False), "head")

    # Classic Broad Swept-Back Comic Hawkeye Mask Wings (bold sculptural wing blades, NOT thin antennae!)
    for sgn, sname in ((1.0, "L"), (-1.0, "R")):
        bm_w = bmesh.new()
        n_st = 11
        # Broad chord spanning from cheekbone/temple up over brow, flaring heroically OUT & BACK!
        le_p0 = Vector((sgn * hb["width"] * 0.34, hb["eye_y"] - 0.006 * hs, hb["eye_z"] + 0.010 * hs))
        le_p1 = Vector((sgn * hb["width"] * 0.68, hb["eye_y"] + 0.018 * hs, hb["eye_z"] + 0.044 * hs))
        le_p2 = Vector((sgn * hb["width"] * 0.94, hb["eye_y"] + 0.072 * hs, hb["max_z"] + 0.032 * hs))
        le_p3 = Vector((sgn * hb["width"] * 1.12, hb["eye_y"] + 0.132 * hs, hb["max_z"] + 0.048 * hs))

        te_p0 = Vector((sgn * hb["width"] * 0.40, hb["eye_y"] + 0.056 * hs, hb["eye_z"] - 0.034 * hs))
        te_p1 = Vector((sgn * hb["width"] * 0.68, hb["eye_y"] + 0.092 * hs, hb["eye_z"] - 0.008 * hs))
        te_p2 = Vector((sgn * hb["width"] * 0.90, hb["eye_y"] + 0.126 * hs, hb["max_z"] + 0.002 * hs))
        te_p3 = le_p3

        rings = []
        for i in range(n_st):
            t = i / float(n_st - 1)
            le = _bezier3(le_p0, le_p1, le_p2, le_p3, t)
            te = _bezier3(te_p0, te_p1, te_p2, te_p3, t)
            mid = le.lerp(te, 0.44)
            thick = (0.0135 * (1.0 - 0.84 * (t ** 1.25)) + 0.0022) * hs
            out_n = Vector((sgn * 0.84, -0.34, 0.28)).normalized()
            if i == n_st - 1:
                rings.append([bm_w.verts.new(le_p3)])
            else:
                v_le = bm_w.verts.new(le)
                v_of = bm_w.verts.new(le.lerp(mid, 0.55) + out_n * (thick * 0.96))
                v_ob = bm_w.verts.new(mid.lerp(te, 0.45) + out_n * (thick * 0.84))
                v_te = bm_w.verts.new(te)
                v_ib = bm_w.verts.new(mid.lerp(te, 0.45) - out_n * (thick * 0.65))
                v_if = bm_w.verts.new(le.lerp(mid, 0.55) - out_n * (thick * 0.72))
                ring = [v_le, v_of, v_ob, v_te, v_ib, v_if]
                if sgn < 0:
                    ring = list(reversed(ring))
                rings.append(ring)
        for ri in range(len(rings) - 2):
            ra, rb = rings[ri], rings[ri + 1]
            m = len(ra)
            for k in range(m):
                nk = (k + 1) % m
                bm_w.faces.new((ra[k], ra[nk], rb[nk], rb[k]))
        bm_w.faces.new(list(reversed(rings[0])))
        last_r = rings[-2]
        tip_v = rings[-1][0]
        for k in range(len(last_r)):
            nk = (k + 1) % len(last_r)
            bm_w.faces.new((last_r[k], last_r[nk], tip_v))
        hero.attach_rigid_to_bone(_make_bmesh_obj(f"HawkMaskWing_{sname}", bm_w, mat_purple_gear, smooth=True), "head")

    # 8. Sculpted Purple Leather Back Quiver + 6 Fletched Trick Arrows (anchored rigidly to 'chest'!)
    back_pts = [p.y for p in torso_vs if 1.05 * hs < p.z < 1.35 * hs and abs(p.x) < 0.10 * hs and p.y > 0.02 * hs]
    back_y = max(back_pts) if back_pts else 0.115 * hs
    q_top = Vector((-0.115 * hs, back_y + 0.048 * hs, 1.375 * hs))
    q_bot = Vector(( 0.085 * hs, back_y + 0.038 * hs, 0.995 * hs))
    q_axis = (q_top - q_bot).normalized()
    q_lat = Vector((0, 1, 0)).cross(q_axis).normalized()
    q_dep = q_axis.cross(q_lat).normalized()
    q_rot = Matrix((q_lat, q_dep, q_axis)).transposed()

    bm_q = bmesh.new()
    q_st = [(0.0, 0.036, 0.028), (0.25, 0.042, 0.032), (0.75, 0.050, 0.036), (0.94, 0.055, 0.039), (1.0, 0.058, 0.041)]
    q_segs = 14
    q_rings = []
    for t, rx_q, ry_q in q_st:
        cp = q_bot.lerp(q_top, t)
        q_rings.append([bm_q.verts.new(cp + q_lat * (math.cos(2 * math.pi * k / q_segs) * rx_q * hs) + q_dep * (math.sin(2 * math.pi * k / q_segs) * ry_q * hs)) for k in range(q_segs)])
    for ri in range(len(q_rings) - 1):
        ra, rb = q_rings[ri], q_rings[ri + 1]
        for k in range(q_segs):
            nk = (k + 1) % q_segs
            bm_q.faces.new((ra[k], ra[nk], rb[nk], rb[k]))
    bm_q.faces.new(list(reversed(q_rings[0])))
    in_ring = [bm_q.verts.new(q_top - q_axis * (0.018 * hs) + q_lat * (math.cos(2 * math.pi * k / q_segs) * 0.046 * hs) + q_dep * (math.sin(2 * math.pi * k / q_segs) * 0.032 * hs)) for k in range(q_segs)]
    for k in range(q_segs):
        nk = (k + 1) % q_segs
        bm_q.faces.new((q_rings[-1][k], q_rings[-1][nk], in_ring[nk], in_ring[k]))
    bm_q.faces.new(in_ring)
    hero.attach_rigid_to_bone(_make_bmesh_obj("HawkQuiver", bm_q, mat_quiver_lth, smooth=True), "chest")

    for t_b, r_m, mat_b in ((0.96, 1.03, mat_dark_gear), (0.55, 0.94, mat_dark_gear), (0.12, 0.80, mat_silver)):
        bc = q_bot.lerp(q_top, t_b)
        band = add_faceted_cylinder(f"HawkQuiverBand_{int(t_b*100)}", bc, 0.056 * r_m * hs, 0.056 * r_m * hs, 0.026 * hs, q_rot, mat_b, segs=14, bevel=0.003 * hs)
        for v in band.data.vertices:
            rel = v.co - bc
            v.co -= q_dep * (rel.dot(q_dep) * 0.28)
        band.data.update()
        hero.attach_rigid_to_bone(band, "chest")

    quiver_arrow_offsets = [
        (-0.022, -0.010,  0.145, -0.08,  0.05, True),
        ( 0.000, -0.014,  0.162,  0.02, -0.06, False),
        ( 0.022, -0.008,  0.150,  0.10,  0.04, True),
        (-0.016,  0.012,  0.158, -0.06, -0.08, False),
        ( 0.008,  0.014,  0.142,  0.04,  0.09, True),
        ( 0.026,  0.009,  0.154,  0.12, -0.04, False),
    ]
    for ai, (ox, oy, stick_out, tilt_l, tilt_d, use_gold_fl) in enumerate(quiver_arrow_offsets):
        a_dir = (q_axis + q_lat * tilt_l + q_dep * tilt_d).normalized()
        p_in = q_top - a_dir * (0.11 * hs) + q_lat * (ox * hs) + q_dep * (oy * hs)
        p_nk = q_top + a_dir * (stick_out * hs) + q_lat * (ox * hs) + q_dep * (oy * hs)
        fl_mat = mat_fletch_gold if use_gold_fl else mat_fletch_purp
        for ao in _add_fletched_arrow(
            f"HawkQArrow_{ai}", p_nk, p_in, mat_carbon, fl_mat, mat_silver,
            radius=0.0040 * hs, fletch_len=0.068 * hs, is_trick_head=False,
        ):
            hero.attach_rigid_to_bone(ao, "chest")

    # 9. Sleek Metallic Black-and-Purple VERTICAL Recurve Bow Built Directly in LEFT Hand Frame (`hand.L`)!
    hf_l = hero.get_hand_frame("L")
    g_c = hf_l["grip_center"]
    bow_up = hf_l["grip_axis"].normalized()  # pinky -> index (maps to WORLD +Z vertical with negative arm.L twist!)
    f_dir = hf_l["finger_dir"].normalized()
    bow_fwd = (f_dir - bow_up * f_dir.dot(bow_up)).normalized()  # front of bow aiming straight at target!
    bow_lat = bow_fwd.cross(bow_up).normalized()
    bow_rot = Matrix((bow_lat, bow_fwd, bow_up)).transposed()

    riser_pts = []
    riser_rads = []
    for k in range(11):
        u = (k / 10.0) * 2.0 - 1.0
        fwd_curve = (0.019 * (u * u) + 0.008 * math.sin(u * math.pi * 0.5)) * hs
        riser_pts.append(g_c + bow_up * (u * 0.170 * hs) + bow_fwd * fwd_curve)
        r = (0.0115 + 0.0058 * (abs(u) ** 1.4)) * hs
        riser_rads.append(r)
    bm_riser = bmesh.new()
    _loft_tube(bm_riser, riser_pts, riser_rads, segs=10, aspect_x=0.72, aspect_y=1.24, up_hint=bow_lat)
    hero.attach_rigid_to_bone(_make_bmesh_obj("HawkBowRiser", bm_riser, mat_bow_black, smooth=True), "hand.L")

    for sgn_u, lbl in ((1.0, "Top"), (-1.0, "Bot")):
        pc = g_c + bow_up * (sgn_u * 0.128 * hs) + bow_fwd * (0.016 * hs)
        hero.attach_rigid_to_bone(
            add_faceted_box(f"HawkBowRiserAccent_{lbl}", pc, (0.022 * hs, 0.032 * hs, 0.072 * hs), bow_rot, mat_bow_purple, bevel=0.004 * hs),
            "hand.L",
        )

    for sgn_u, lbl in ((1.0, "Top"), (-1.0, "Bot")):
        p0 = g_c + bow_up * (sgn_u * 0.160 * hs) + bow_fwd * (0.017 * hs)
        p1 = g_c + bow_up * (sgn_u * 0.365 * hs) - bow_fwd * (0.038 * hs)
        p2 = g_c + bow_up * (sgn_u * 0.555 * hs) - bow_fwd * (0.155 * hs)
        p3 = g_c + bow_up * (sgn_u * 0.675 * hs) - bow_fwd * (0.106 * hs)

        n_l = 14
        l_pts = [_bezier3(p0, p1, p2, p3, i / float(n_l - 1)) for i in range(n_l)]
        l_rads = [(0.0148 * (1.0 - 0.58 * (i / float(n_l - 1)))) * hs for i in range(n_l)]
        bm_limb = bmesh.new()
        _loft_tube(bm_limb, l_pts, l_rads, segs=8, aspect_x=1.28, aspect_y=0.52, up_hint=bow_lat)
        hero.attach_rigid_to_bone(_make_bmesh_obj(f"HawkBowLimb_{lbl}", bm_limb, mat_bow_purple, smooth=True), "hand.L")

        tip_dir = (l_pts[-1] - l_pts[-2]).normalized()
        nock_c = p3 + tip_dir * (0.008 * hs)
        hero.attach_rigid_to_bone(
            add_sphere_part(f"HawkBowNock_{lbl}", nock_c, 0.0105 * hs, mat_bow_black, segs=10, rings=8),
            "hand.L",
        )

    # Metallic arrow-rest & sight pin just above left index finger
    rest_c = g_c + bow_up * (0.048 * hs) + bow_fwd * (0.020 * hs) + bow_lat * (0.018 * hs)
    hero.attach_rigid_to_bone(
        add_sphere_part("HawkArrowRest", rest_c, 0.0075 * hs, mat_silver, segs=8, rings=6),
        "hand.L",
    )

    # 10. TRUE COMIC ARCHERY LUNGE POSE (Left shoulder leading toward bow, Right shoulder pulled cleanly back ->
    #     crisp muscular ~98 deg draw arm with ZERO shoulder crush, razor-vertical bow, open chest & face sightline!)
    pose_angles = {
        "pelvis":     (-5, -10, 0),
        "spine":      (-3,  -8, 0),
        "chest":      (-2,  -8, 0),
        "neck":       ( 2,  26, 0),
        "head":       ( 2,  34, 0),
        "clavicle.L": ( 0,   0, 0),
        "clavicle.R": ( 0,   0, 0),
    }
    ik_targets = {
        "leg.L": {
            "target": ( 0.26 * hs, -0.16 * hs, 0.08 * hs),
            "pole":   ( 0.36 * hs, -0.62 * hs, 0.48 * hs),
        },
        "leg.R": {
            "target": (-0.24 * hs,  0.14 * hs, 0.08 * hs),
            "pole":   (-0.32 * hs, -0.36 * hs, 0.48 * hs),
        },
        # Left bow arm extended strongly & cleanly toward target (+X, -Y) with negative roll so bow stands 100% VERTICAL!
        "arm.L": {
            "target": ( 0.52 * hs, -0.38 * hs, 1.25 * hs),
            "pole":   ( 0.44 * hs,  0.12 * hs, 1.12 * hs),
            "twist":  -36.0,
            "hand_euler": (0.0, 0.0, 0.0),
        },
        # Right draw arm anchored cleanly beside cheek/jaw IN FRONT of chest -> dead-level horizontal arrow & ZERO chest string graze!
        "arm.R": {
            "target": (-0.08 * hs, -0.26 * hs, 1.38 * hs),
            "pole":   (-0.56 * hs,  0.22 * hs, 1.44 * hs),
            "twist":   0.0,
            "hand_euler": (0.0, 0.0, 0.0),
        },
    }
    bones = hero.pose_and_finalize(
        pose_angles=pose_angles,
        target_scale=0.88,
        floor_z=0.056,
        pelvis_offset=(0.0, 0.0, -0.10 * hs),
        ik_targets=ik_targets,
        level_feet=("L", "R"),
        hand_twists={"L": -26.0, "R": -12.0},
    )

    fb = hero.get_posed_mesh_bounds(lambda n: "bootfoot" in n.lower())
    _recenter_hero_xy(hero, bones, (fb["center"].x, fb["center"].y))

    # 11. Post-Pose Tailored Trapezoidal Purple Loin-Flap Skirt Panels (ZERO clipping!)
    pel_c = bones["pelvis"]["head"]
    belt_z = bones["pelvis"]["tail"].z - 0.014
    p_rot = bones["pelvis"]["matrix"].to_3x3()
    pel_back = (p_rot @ Vector((0.0, 0.0, 1.0)))
    pel_back.z = 0.0
    pel_back = pel_back.normalized() if pel_back.length > 1e-4 else Vector((0.0, 1.0, 0.0))
    pel_fwd = -pel_back
    pel_side = Vector((pel_fwd.y, -pel_fwd.x, 0.0)).normalized()

    for pname, out_d, top_hw, bot_hw, drop_l in [
        ("HawkLoinFlap_Front", pel_fwd,  0.088, 0.098, 0.245),
        ("HawkLoinFlap_Back",  pel_back, 0.098, 0.112, 0.265),
    ]:
        u_s, v_s = 8, 7
        bm_lf = bmesh.new()
        grid = []
        for iv in range(v_s + 1):
            tv = iv / float(v_s)
            hw = top_hw + (bot_hw - top_hw) * tv
            row = []
            for iu in range(u_s + 1):
                tu = (iu / float(u_s)) * 2.0 - 1.0
                # Crisp classic comic archer V-pointed tunic hem!
                v_point = -0.055 * (1.0 - abs(tu)) * (tv ** 1.35)
                out_off = 0.116 + 0.044 * (tv ** 0.85) + 0.008 * (1.0 - tu * tu)
                pt = (
                    Vector((pel_c.x, pel_c.y, belt_z - drop_l * tv + v_point))
                    + pel_side * (tu * hw)
                    + out_d * out_off
                )
                row.append(bm_lf.verts.new(pt))
            grid.append(row)
        for iv in range(v_s):
            for iu in range(u_s):
                bm_lf.faces.new((grid[iv][iu], grid[iv][iu + 1], grid[iv + 1][iu + 1], grid[iv + 1][iu]))
        lf_obj = _make_bmesh_obj(pname, bm_lf, mat_purple_gear, smooth=True)
        enforce_body_clearance(lf_obj, [hero.body], min_gap=0.014, push_bias=out_d, smooth_iters=3, pin_top_z=belt_z - 0.02)
        _solidify_and_apply(lf_obj, 0.0075, offset=1.0)
        hero.add_post_prop(lf_obj)

    # 12. Post-Pose TAUT SILVER BOWSTRING & DRAWN TRICK ARROW!
    nock_top = hero.get_posed_mesh_bounds(lambda n: n == "HawkBowNock_Top")["center"]
    nock_bot = hero.get_posed_mesh_bounds(lambda n: n == "HawkBowNock_Bot")["center"]
    rest_pt  = hero.get_posed_mesh_bounds(lambda n: n == "HawkArrowRest")["center"]

    r_draw_fs = {FINGER_SETS["R"]["index"][1], FINGER_SETS["R"]["index"][2], FINGER_SETS["R"]["middle"][1]}
    draw_pt = _measure_body_fs_center(hero, r_draw_fs)
    aim_dir = (rest_pt - draw_pt).normalized()
    draw_nock = draw_pt + aim_dir * 0.012

    print(f"[HAWKEYE CHECK] Bow Top->Bot vec: {(nock_top - nock_bot).normalized()} | Aim dir: {aim_dir} | Draw len: {(rest_pt - draw_nock).length:.3f}")

    bm_str = bmesh.new()
    for p_a, p_b in ((nock_top, draw_nock), (draw_nock, nock_bot)):
        _loft_tube(bm_str, [p_a, p_a.lerp(p_b, 0.5), p_b], [0.0024, 0.0024, 0.0024], segs=6)
    hero.add_post_prop(_make_bmesh_obj("HawkBowString", bm_str, mat_string, smooth=True))

    arrow_tip = rest_pt + aim_dir * 0.155
    for ao in _add_fletched_arrow(
        "HawkDrawnArrow",
        draw_nock,
        arrow_tip,
        mat_carbon,
        mat_fletch_purp,
        mat_arrow_gold,
        mat_glow=mat_arrow_glow,
        radius=0.0046,
        fletch_len=0.078,
        is_trick_head=True,
    ):
        hero.add_post_prop(ao)

    # 13. Avengers Rooftop Tactical Plinth (`radius <= 0.41`, centered cleanly on Oreo clix_base!)
    mat_roof_conc = make_pbr_mat("HawkRoofConc",  "#475161", metallic=0.02, roughness=0.84, coat=0.0, mobile_mat_type=0)
    mat_roof_trim = make_pbr_mat("HawkRoofSteel", "#283242", metallic=0.38, roughness=0.58, coat=0.0, mobile_mat_type=0)
    mat_vent_slat = make_pbr_mat("HawkVentSteel", "#64748b", metallic=0.82, roughness=0.30, mobile_mat_type=1)

    base_h = 0.056
    hero.add_post_prop(_add_diorama_disc("HawkBase", 0.41, base_h, mat_roof_conc, segs=16, bevel=0.009))
    hero.add_post_prop(_add_diorama_disc("HawkRoofPad", 0.37, 0.010, mat_roof_trim, segs=16, z_base=base_h - 0.003, bevel=0.003))
    hero.add_post_prop(add_faceted_box(
        "HawkRoofVent", Vector((0.20, 0.17, base_h + 0.042)), (0.14, 0.11, 0.074), rot_deg(0, 0, -24), mat_roof_trim, bevel=0.006,
    ))
    for k in range(3):
        off_s = (k - 1) * 0.028
        hero.add_post_prop(add_faceted_box(
            f"HawkVentSlat_{k}", Vector((0.20 + off_s * 0.4, 0.17 + off_s * 0.9, base_h + 0.080)),
            (0.11, 0.014, 0.008), rot_deg(0, 0, -24), mat_vent_slat, bevel=0.001,
        ))

    ground_scene_objects(hero.all_objs, 0.0)
    _log_export_stats("hero_hawkeye", hero.all_objs)
    export_hero_dual("hero_hawkeye", hero.all_objs, models_dir, mobile_dir, mobile_target_tris=1850)
    if audit_dir:
        render_hero_verification_sheet(
            "hero_hawkeye",
            os.path.join(models_dir, "hero_hawkeye.glb"),
            os.path.join(audit_dir, "hero_hawkeye_sheet.png"),
            base_glb_path=os.path.join(models_dir, "clix_base.glb"),
        )


# ===========================================================================
# 2. HERO SCARLET WITCH — Chaos-Magic Avenger (Female Heroic, height_mult=0.99)
# ===========================================================================

def build_hero_scarlet_witch(models_dir, mobile_dir, audit_dir=None):
    hero = StudioHero(
        archetype="female_heroic",
        height_mult=0.99,
        hand_styles={"L": "open", "R": "open"},
        expression={"brow": 0.4},
    )
    hs = hero.total_scale
    dz = hero.z_shift_head  # -0.0435 for female Studio head!
    hb = hero.get_head_bounds()

    # 1. Crisp 1024x1024 UV-painted Classic Comic Scarlet Witch Costume + Radiant Expressive Female Face!
    c_crimson   = hex_rgb01("#b91c1c")
    c_crimson_d = hex_rgb01("#7f1d1d")
    c_rose      = hex_rgb01("#e06d91")
    c_rose_sh   = hex_rgb01("#c25276")
    # AgX-calibrated warm radiant Sokovian skin (#d48e6e — warm & natural under AgX, ZERO chalk-white blowout!)
    c_skin      = hex_rgb01("#d48e6e")
    c_skin_sh   = hex_rgb01("#af6c4e")
    c_cheek     = hex_rgb01("#c6645e")
    c_lip       = hex_rgb01("#a81828")
    c_lip_dark  = hex_rgb01("#750d1a")
    c_brow      = hex_rgb01("#381710")
    c_liner     = hex_rgb01("#190807")
    c_hair_base = hex_rgb01("#3f1511")

    def paint_wanda(X, Y, Z, NY, FS):
        rgb = np.empty(X.shape + (3,), dtype=np.float32)
        # Base soft rose-pink comic tights across legs, arms & upper shoulder unitard!
        rgb[:] = c_rose

        ax = np.abs(X)
        Zf = Z - dz  # Exact aligned head/face Z coordinate for female mesh (dz = -0.0435)!
        is_head = np.isin(FS, list(FS_HEAD_ALL))
        is_arms = np.isin(FS, [20, 21, 11, 12])
        is_hands = np.isin(FS, list(FS_HAND_L_ALL | FS_HAND_R_ALL))
        is_torso = (~is_head) & (~is_arms) & (~is_hands)

        # Subtle depth shading on rose-pink tights
        rgb[(~is_head) & (NY > 0.22)] = c_rose * 0.84 + c_rose_sh * 0.16

        # Smooth-SDF Rounded U-Scoop Neckline separating rose-pink shoulders/sleeves from warm fair skin throat!
        # (ZERO jagged shoulder triangles!)
        front_w = np.clip((-Y + 0.02) / 0.10, 0.0, 1.0)
        u_neck_z = 1.298 + 0.088 * (np.clip(ax / 0.105, 0.0, 1.45) ** 2) + 0.036 * (1.0 - front_w)
        skin_neck_w = np.clip((Z - u_neck_z) / 0.008, 0.0, 1.0)
        skin_neck_w = np.where((Z > 1.24) & is_torso, skin_neck_w, 0.0)
        skin_neck_w = np.where(is_head, 1.0, skin_neck_w)
        rgb = rgb * (1.0 - skin_neck_w[..., None]) + c_skin * skin_neck_w[..., None]

        # Rich Crimson-Scarlet Corset Bodysuit (#b91c1c) with classic sweetheart bustline & comic V-cut leotard hips!
        hip_v_z = 0.728 + 0.90 * np.clip(ax - 0.015, 0.0, 0.18)
        sweetheart_z = 1.242 + 0.022 * np.sin(np.clip(ax / 0.095, 0.0, 1.0) * math.pi) - 0.018 * np.exp(-((ax / 0.025) ** 2))
        back_top_z = 1.262
        corset_top_z = sweetheart_z * front_w + back_top_z * (1.0 - front_w)

        torso_core = is_torso & (ax < 0.175)
        corset_mask = torso_core & (Z >= hip_v_z) & (Z <= corset_top_z)
        rgb[corset_mask] = c_crimson

        # Crisp darker-crimson corset boning seams, waist seam & hip trim
        seam_center = corset_mask & (Y < -0.02) & (ax < 0.0052)
        seam_side   = corset_mask & (np.abs(ax - 0.066) < 0.0046)
        seam_waist  = corset_mask & (np.abs(Z - 0.968) < 0.0080)
        seam_top    = torso_core & (np.abs(Z - corset_top_z) < 0.0075)
        seam_hip    = torso_core & (np.abs(Z - hip_v_z) < 0.0075) & (Z < 0.92)
        rgb[seam_center | seam_side | seam_waist | seam_top | seam_hip] = c_crimson_d

        # Dark auburn scalp undercoat behind hairline
        scalp = is_head & ((Zf > 1.615) | ((Y > -0.032) & (Zf > 1.500)))
        rgb[scalp] = c_hair_base

        # GORGEOUS EXPRESSIVE COMIC FEMALE FACE (calibrated to exact measured GEO-body_female_realistic landmarks!)
        front_h = is_head & (Y < -0.060)

        # Warm rose-peach cheekbone blush + subtle under-chin/nose-side contour
        cheek_m = front_h & (ax > 0.022) & (ax < 0.058) & (Zf > 1.522) & (Zf < 1.564) & (Y < -0.088)
        rgb[cheek_m] = rgb[cheek_m] * 0.72 + c_cheek * 0.28
        jaw_sh = is_head & (Zf < 1.488) & (Y > -0.095)
        rgb[jaw_sh] = rgb[jaw_sh] * 0.85 + c_skin_sh * 0.15

        # Crisp dark upper/lower lash eyeliner on FS_EYELIDS framing her emerald-jade eyes!
        eyelash_m = (
            (np.isin(FS, list(FS_EYELIDS)) & (Y < -0.100) & (Zf > 1.563) & (Zf < 1.590))
            | (front_h & (ax > 0.016) & (ax < 0.048) & (Zf > 1.578) & (Zf < 1.588) & (Y < -0.104))
        )
        rgb[eyelash_m] = rgb[eyelash_m] * 0.34 + c_liner * 0.66

        # Rich, sculpted arched dark-auburn eyebrows calibrated to exact female Studio brow ridge (Zf = 1.595..1.606)!
        brow_z = (
            1.595
            + 0.010 * np.sin(np.clip((ax - 0.011) / 0.043, 0.0, 1.0) * math.pi)
            - 0.0045 * np.clip(1.0 - ax / 0.025, 0.0, 1.0)
        )
        brow_band = front_h & (ax > 0.011) & (ax < 0.055) & (np.abs(Zf - brow_z) < 0.0040) & (Y < -0.100)
        rgb[brow_band] = rgb[brow_band] * 0.16 + c_brow * 0.84

        # Lush velvety crimson-ruby comic lips spanning full sculpted mouth width cleanly!
        lip_u = np.clip(ax / 0.0285, 0.0, 1.0)
        lip_mid_zf = 1.5050
        lip_top_zf = lip_mid_zf + 0.0072 * np.cos(lip_u * math.pi * 0.5) * (0.86 + 0.22 * np.sin(np.clip(ax / 0.012, 0.0, 1.0) * math.pi))
        lip_bot_zf = lip_mid_zf - 0.0086 * np.cos(lip_u * math.pi * 0.5)
        outer_lips = front_h & (ax < 0.0285) & (Y < -0.126) & (Zf >= lip_bot_zf) & (Zf <= lip_top_zf)
        lip_crease = outer_lips & (np.abs(Zf - lip_mid_zf) < 0.0016)
        rgb[outer_lips] = c_lip
        rgb[lip_crease] = c_lip_dark

        # Underpaint boot zone deep crimson for clean cuff seam
        rgb[Z < 0.44] = c_crimson_d

        return rgb

    hero.paint_body_uv_texture("hero_scarlet_witch", paint_wanda, res=1024, roughness=0.72, metallic=0.0, coat=0.0, mobile_mat_type=0)
    hero.paint_eyeballs(sclera_hex="#f3f5f8", iris_hex="#059669", pupil_hex="#06120c")

    # 2. PBR Materials (matte-satin crimson fabric/boots/gloves/hair, sheen=0.0 so cape never washes pink-white!)
    mat_crimson_boot  = make_pbr_mat("WandaBootCrim",   "#b91c1c", metallic=0.02, roughness=0.68, coat=0.0, specular=0.22, mobile_mat_type=0)
    mat_crimson_glove = make_pbr_mat("WandaGloveCrim",  "#b91c1c", metallic=0.02, roughness=0.68, coat=0.0, specular=0.22, mobile_mat_type=0)
    mat_dark_sole     = make_pbr_mat("WandaBootSole",   "#1c0d12", metallic=0.02, roughness=0.84, coat=0.0, specular=0.16, mobile_mat_type=0)
    mat_crimson_cape  = make_pbr_mat("WandaCape",       "#a6141e", metallic=0.00, roughness=0.84, coat=0.0, sheen=0.0, specular=0.14, mobile_mat_type=0)
    mat_tiara         = make_pbr_mat("WandaTiara",      "#c81a28", metallic=0.08, roughness=0.58, coat=0.0, specular=0.24, mobile_mat_type=0)
    mat_clasp_metal   = make_pbr_mat("WandaClasp",      "#b91c1c", metallic=0.78, roughness=0.28, coat=0.18, mobile_mat_type=1)
    mat_auburn_hair   = make_pbr_mat("WandaAuburnHair", "#4a1712", metallic=0.00, roughness=0.74, coat=0.0, specular=0.20, mobile_mat_type=0)
    mat_hex_core      = make_pbr_mat("WandaHexCore",    "#ff1e56", metallic=0.00, roughness=0.10, emission_hex="#e11d48", emission_strength=4.8, mobile_mat_type=3)
    mat_hex_aura      = make_pbr_mat("WandaHexAura",    "#dc1648", metallic=0.00, roughness=0.16, emission_hex="#be123c", emission_strength=3.0, alpha=0.50, mobile_mat_type=4)
    mat_hex_ring      = make_pbr_mat("WandaHexRing",    "#f43f5e", metallic=0.00, roughness=0.12, emission_hex="#e11d48", emission_strength=3.8, alpha=0.66, mobile_mat_type=4)

    # 3. Clean Continuous Crimson Superheroine Boots (`top_z=0.45`, sleek flared cuff, ZERO double knee bump!)
    hero.build_fitted_boots(
        "WandaBoots",
        mat_crimson_boot,
        top_z=0.45,
        cuff_flare=0.018,
        sole_mat=mat_dark_sole,
    )

    # 4. Crimson Opera Gloves (sleek elbow-length superheroine gloves!)
    hero.extract_shell(
        "WandaOperaGloves",
        lambda rx, ry, rz, fs: (
            (fs in FS_HAND_L_ALL)
            or (fs in FS_HAND_R_ALL)
            or ((fs in (11, 12)) and rz < 1.085)
            or ((fs in (20, 21)) and rz < 1.120)
        ),
        mat_crimson_glove,
        offset=0.0042,
        thickness=0.0065,
        cuff_z_band=(1.080, 1.120),
        cuff_flare=0.011,
        smooth_iters=2,
    )

    # Subtle tailored crimson waist seam belt + sleek crimson cape shoulder-collar yoke (ZERO back poke-through!)
    hero.extract_shell(
        "WandaCorsetTrim",
        lambda rx, ry, rz, fs: (0.946 <= rz <= 0.990) and (abs(rx) < 0.162) and (fs in (18, 19)),
        mat_crimson_boot,
        offset=0.0055,
        thickness=0.0065,
        smooth_iters=3,
    )
    # Sleek continuous crimson cape collar-yoke wrapping upper back/trapezius smoothly to front clasps (ZERO pink poke!)
    hero.extract_shell(
        "WandaCapeCollar",
        lambda rx, ry, rz, fs: (
            (fs in (1, 20, 21))
            and (abs(rx) < 0.178)
            and (
                (ry >= -0.022 and 1.242 <= rz <= 1.384)
                or (ry < -0.022 and abs(rx) > 0.048 and 1.314 <= rz <= 1.374)
            )
        ),
        mat_crimson_cape,
        offset=0.0095,
        thickness=0.010,
        smooth_iters=4,
    )

    # 5. Sculpted Rounded-Crown Lush Flowing Dark-Auburn Wavy Superheroine Hair (NO boxy vertical side slabs!)
    hw = hb["width"] * 0.5
    hd = hb["depth"] * 0.5
    hh = hb["height"]
    eye_z = hb["eye_z"]
    crown_z = hb["max_z"]
    front_y = hb["min_y"]
    hc = hb["center"]

    # Smooth snug auburn crown cap hugging back/top of skull cleanly behind M-Tiara hairline!
    hero.extract_shell(
        "WandaHairCap",
        lambda rx, ry, rz, fs: (fs in FS_HEAD_ALL) and (
            ((rz - dz) > 1.610 and ry > -0.095)
            or ((rz - dz) > 1.545 and ry > -0.036)
            or ((rz - dz) > 1.490 and ry > 0.008)
        ),
        mat_auburn_hair,
        offset=0.006,
        thickness=0.014,
        smooth_iters=3,
    )

    # Custom rounded-dome volumetric S-wave flowing hair curtain + soft tapered cheek-to-shoulder wave locks!
    bm_wh = bmesh.new()
    u_s, v_s = 24, 18
    hgrid = []
    for iv in range(v_s + 1):
        tv = iv / float(v_s)
        row = []
        # Rounded elliptical crown dome (tv=0..0.28) smoothly transitioning into graceful S-waved shoulder cascade!
        if tv < 0.25:
            st = tv / 0.25
            z_h = (crown_z + 0.012 * hs) - (hh * 0.34) * (st ** 1.35)
            dome_w = 0.42 + 0.68 * math.sin(st * math.pi * 0.5)
        else:
            st = (tv - 0.25) / 0.75
            z_h = (crown_z + 0.012 * hs - hh * 0.34) - (hh * 1.44) * (st ** 0.96)
            # Soft waist taper near jawline/neck, then lush wavy flare over shoulders & upper back!
            dome_w = 1.10 - 0.08 * math.sin(st * math.pi) + 0.42 * (st ** 1.15)

        # Gentle feminine S-wave sweeping naturally back behind shoulders & clearing the crimson M-Tiara!
        s_wave_y = 0.015 * hs * math.sin(tv * math.pi * 2.2)
        y_sweep = (hc.y + hd * 0.14) + hd * (0.48 * (tv ** 0.85) + 0.56 * (tv ** 1.45)) + s_wave_y
        x_wind = hw * 0.28 * (tv ** 1.35)
        arc_span = 1.18 + 0.24 * math.sin(tv * math.pi * 0.65)
        rad_x = hw * dome_w

        for iu in range(u_s + 1):
            tu = (iu / float(u_s)) * 2.0 - 1.0
            ang = tu * arc_span
            # Soft layered wavy hair undulations & gentle feathery V-taper hem!
            wave_r = 0.0095 * hs * math.sin(tu * math.pi * 5.0 + tv * 3.2) * (0.15 + 0.85 * tv)
            wave_x = 0.0085 * hs * math.sin(tv * math.pi * 2.6 + abs(tu) * 1.6) * (1.0 if tu >= 0 else -1.0) * (tv ** 0.8)
            taper_z = -hh * 0.20 * (1.0 - tu * tu) * (tv ** 1.55)
            px = math.sin(ang) * rad_x + x_wind + wave_x
            py = hc.y + math.cos(ang) * hd * (0.58 + 0.34 * tv) + (y_sweep - (hc.y + hd * 0.58)) + wave_r
            # Round the very top crown row smoothly back into skull center so ZERO flat top seam shows!
            if iv == 0:
                px *= 0.45
                py = hc.y + hd * 0.08 + math.cos(ang) * hd * 0.28
            row.append(bm_wh.verts.new(Vector((px, py, z_h + taper_z))))
        hgrid.append(row)

    for iv in range(v_s):
        for iu in range(u_s):
            bm_wh.faces.new((hgrid[iv][iu], hgrid[iv][iu + 1], hgrid[iv + 1][iu + 1], hgrid[iv + 1][iu]))

    # Soft tapered S-curved temple wave locks (curve smoothly round crown & tuck behind M-tiara cheek tips!)
    for sgn in (-1.0, 1.0):
        # Upper soft temple crown wave blending rounded dome smoothly into side hair
        l_pts1 = [
            Vector((sgn * hw * 0.28, hc.y - hd * 0.08, crown_z + 0.006 * hs)),
            Vector((sgn * hw * 0.94, hc.y - hd * 0.06, crown_z - hh * 0.16)),
            Vector((sgn * hw * 1.04, hc.y + hd * 0.16, hc.z - hh * 0.14)),
            Vector((sgn * hw * 0.96, hc.y + hd * 0.44, hb["min_z"] - hh * 0.14)),
            Vector((sgn * hw * 1.12, hc.y + hd * 0.72, hb["min_z"] - hh * 0.52)),
        ]
        _loft_tube(bm_wh, l_pts1, [hw * 0.16, hw * 0.22, hw * 0.21, hw * 0.15, hw * 0.04], segs=8, aspect_x=0.72, aspect_y=1.18)

    hair_obj = _make_bmesh_obj("WandaLushHair", bm_wh, mat_auburn_hair, smooth=True)
    _solidify_and_apply(hair_obj, 0.017 * hs, offset=0.0)
    hero.attach_rigid_to_bone(hair_obj, "head")

    # 6. UNMISTAKABLE Iconic Crimson-Red Winged M-Tiara (`attach_rigid_to_bone("head")`)!

    fh_pts = [
        v.co for vi, v in enumerate(hero.body.data.vertices)
        if (hero.vert_fs[vi] & FS_HEAD_ALL)
        and abs(v.co.x) < 0.025 * hs
        and (eye_z + 0.022 * hs) < v.co.z < (eye_z + 0.065 * hs)
        and v.co.y < hc.y - 0.03 * hs
    ]
    brow_y = min((p.y for p in fh_pts), default=front_y + 0.012 * hs)

    # Sculpt the classic sharp comic M-shaped Scarlet Witch headpiece sitting cleanly IN FRONT of her auburn hair!
    bm_tiara = bmesh.new()
    u_n = 40
    top_row = []
    bot_row = []
    for iu in range(u_n + 1):
        u = (iu / float(u_n)) * 2.0 - 1.0  # -1..+1
        au = abs(u)
        sgn = 1.0 if u >= 0 else -1.0

        # Wrap smoothly across brow & down outer cheekbones
        ang = u * 1.12
        # Bold lateral flare along the iconic twin outer M-wings!
        wing_flare = 0.28 * math.exp(-(((au - 0.62) / 0.24) ** 2))
        r_x = hw * (1.03 + wing_flare)
        px = math.sin(ang) * r_x

        # Forward clearance cleanly ahead of hairline & forehead (ZERO hair clipping!)
        py_base = (brow_y - 0.0115 * hs) + (1.0 - math.cos(ang)) * (hd * 0.72)

        # Classic sharp comic M-silhouette:
        # au=0.00: crisp center V-peak resting cleanly ABOVE her arched eyebrows (eye_z + 0.021*hs)!
        # au=0.58: tall sweeping angular M-wing peaks flaring high above her brow & temples!
        # au=1.00: sleek tapered cheekbone framing tips curving down alongside her eyes/cheeks!
        wing_peak = math.exp(-(((au - 0.58) / 0.22) ** 2))
        center_dip = math.exp(-((au / 0.20) ** 2))
        cheek_drop = max(0.0, (au - 0.68) / 0.32) ** 1.35

        z_bot = (
            (eye_z + 0.033 * hs)
            - 0.016 * hs * center_dip
            + 0.012 * hs * wing_peak
            - 0.066 * hs * cheek_drop
        )
        # Dramatic unmistakable tall angular M-wing points + clean solid brow-band thickness!
        band_h = (
            0.022 * hs
            + 0.098 * hs * (wing_peak ** 1.15)
            - 0.013 * hs * cheek_drop
        )
        z_top = z_bot + band_h

        # Slight upward-outward sweep of the twin M-points for heroic comic drama!
        tip_out_x = sgn * 0.024 * hs * (wing_peak ** 1.25)
        tip_back_y = 0.010 * hs * (wing_peak ** 1.2)

        bot_row.append(bm_tiara.verts.new(Vector((px, py_base, z_bot))))
        top_row.append(bm_tiara.verts.new(Vector((px + tip_out_x, py_base + tip_back_y, z_top))))

    for iu in range(u_n):
        bm_tiara.faces.new((bot_row[iu], bot_row[iu + 1], top_row[iu + 1], top_row[iu]))

    tiara_obj = _make_bmesh_obj("WandaMTiara", bm_tiara, mat_tiara, smooth=True)
    _solidify_and_apply(tiara_obj, 0.0075 * hs, offset=1.0)
    hero.attach_rigid_to_bone(tiara_obj, "head")

    # 7. GRACEFUL ASYMMETRIC CHAOS HEX-MAGIC LEVITATION POSE!
    pose_angles = {
        "pelvis": ( 5, -10,  2),
        "spine":  ( 4,  -6,  0),
        "chest":  ( 3,  -5,  0),
        "neck":   (-2,   8,  0),
        "head":   (-3,  12, -3),
        "foot.L": (-26,  0,  0),
        "foot.R": (-28,  0,  0),
    }
    ik_targets = {
        "leg.L": {
            "target": ( 0.16 * hs, -0.06 * hs, 0.25 * hs),
            "pole":   ( 0.26 * hs, -0.68 * hs, 0.56 * hs),
        },
        "leg.R": {
            "target": (-0.14 * hs,  0.14 * hs, 0.08 * hs),
            "pole":   (-0.20 * hs, -0.40 * hs, 0.46 * hs),
        },
        # Graceful asymmetric bent-elbow sorceress spellcasting arms (crisp ~45 deg bends — ZERO straight sticks!)
        "arm.R": {
            "target": (-0.29 * hs, -0.34 * hs, 1.26 * hs),
            "pole":   (-0.54 * hs,  0.12 * hs, 1.02 * hs),
            "twist":   12.0,
            "hand_euler": (-12.0, 0.0, -14.0),
        },
        "arm.L": {
            "target": ( 0.33 * hs, -0.34 * hs, 1.12 * hs),
            "pole":   ( 0.56 * hs,  0.12 * hs, 0.92 * hs),
            "twist":  -12.0,
            "hand_euler": (-10.0, 0.0,  14.0),
        },
    }
    bones = hero.pose_and_finalize(
        pose_angles=pose_angles,
        target_scale=0.88,
        floor_z=0.125,
        ik_targets=ik_targets,
        hand_twists={"L": -18.0, "R": 18.0},
    )

    fb = hero.get_posed_mesh_bounds(lambda n: "bootfoot" in n.lower())
    _recenter_hero_xy(hero, bones, (fb["center"].x * 0.5, fb["center"].y * 0.5))

    # 8. Dramatic Billowing Matte-Crimson Scarlet Cape seated seamlessly into crimson shoulder collar (ZERO back poke!)
    sh_v = bones["uarm.L"]["head"] - bones["uarm.R"]["head"]
    cape_back = Vector((-sh_v.y, sh_v.x, 0.0))
    if cape_back.y < 0:
        cape_back = -cape_back
    cape_back = cape_back.normalized() if cape_back.length > 1e-4 else Vector((0.0, 1.0, 0.0))

    nk_w = bones["neck"]["head"] + cape_back * 0.062 + Vector((0.0, 0.0, 0.006))
    sh_lw = bones["uarm.L"]["head"] + cape_back * 0.070 + Vector((0.0, 0.0, 0.010))
    sh_rw = bones["uarm.R"]["head"] + cape_back * 0.070 + Vector((0.0, 0.0, 0.010))

    cape_w = build_flowing_cape(
        "WandaCapeMesh",
        sh_lw,
        sh_rw,
        nk_w,
        mat_crimson_cape,
        length=1.26,
        top_w_mult=1.04,
        bot_w=1.18,
        back_sweep=0.50,
        side_sway=0.22,
        folds=6,
        fold_amp=0.056,
        thickness=0.011,
        floor_clear=0.062,
        shoulder_drape=False,
    )
    clear_targets = [hero.body] + ([hair_obj] if hair_obj is not None else [])
    enforce_body_clearance(cape_w, clear_targets, min_gap=0.020, push_bias=cape_back, smooth_iters=4, pin_top_z=None)
    hero.add_post_prop(cape_w)

    # Crisp sculpted crimson-metallic diamond cape clasps seated proudly on front edges of WandaCapeCollar!
    for sgn, s_pt in ((1.0, bones["uarm.L"]["head"]), (-1.0, bones["uarm.R"]["head"])):
        sh_in = bones["neck"]["head"].lerp(s_pt, 0.68)
        clasp_p = sh_in - cape_back * 0.040 + Vector((0.0, 0.0, 0.012))
        c_rot = rot_deg(24.0, 45.0, -sgn * 14.0)
        hero.add_post_prop(add_faceted_box(
            f"WandaCapeClasp_{sgn:+.0f}", clasp_p, (0.020, 0.011, 0.020), c_rot, mat_clasp_metal, bevel=0.003,
        ))

    # 9. Twin Swirling Glowing Crimson-Magenta Hex-Magic Orbs & Orbiting Arcane Rings around BOTH Palms!
    for side, sgn in (("L", 1.0), ("R", -1.0)):
        palm_c = _measure_body_fs_center(hero, {FINGER_SETS[side]["palm"]})
        mid_c  = _measure_body_fs_center(hero, {FINGER_SETS[side]["middle"][1]})
        hb_p = bones[f"hand.{side}"]
        h_dir = (hb_p["tail"] - hb_p["head"]).normalized()
        orb_c = palm_c.lerp(mid_c, 0.55) + Vector((sgn * 0.018, -0.058, 0.032))

        hero.add_post_prop(add_sphere_part(f"WandaHexCore_{side}", orb_c, 0.036, mat_hex_core, segs=14, rings=10))
        hero.add_post_prop(add_sphere_part(f"WandaHexAura_{side}", orb_c, 0.060, mat_hex_aura, segs=16, rings=12))

        q_h = Vector((0, 0, 1)).rotation_difference(h_dir).to_matrix()
        hero.add_post_prop(_build_torus_ribbon(
            f"WandaHexRingA_{side}", orb_c, 0.094, 0.015, 0.005,
            q_h @ rot_deg(28 * sgn, -22, 15), mat_hex_ring, segs=32, arc_frac=0.92, wave_amp=0.008, wave_freq=4.0,
        ))
        hero.add_post_prop(_build_torus_ribbon(
            f"WandaHexRingB_{side}", orb_c, 0.076, 0.009, 0.004,
            q_h @ rot_deg(-36 * sgn, 34, 65), mat_hex_core, segs=28, arc_frac=0.78, wave_amp=0.006, wave_freq=3.0,
        ))
        wisp_pts = [
            hb_p["head"] + Vector((sgn * 0.025, -0.010, -0.010)),
            hb_p["head"].lerp(orb_c, 0.45) + Vector((sgn * 0.052, -0.035, 0.025)),
            orb_c + Vector((-sgn * 0.030, -0.048, 0.052)),
            orb_c + Vector(( sgn * 0.028, -0.025, 0.078)),
        ]
        bm_wp = bmesh.new()
        _loft_tube(bm_wp, wisp_pts, [0.003, 0.007, 0.0055, 0.0018], segs=6)
        hero.add_post_prop(_make_bmesh_obj(f"WandaHexWisp_{side}", bm_wp, mat_hex_ring, smooth=True))

    # 10. Arcane Rune Circle Plinth (`radius <= 0.40`) + Rising Translucent Crimson Chaos Wisps!
    base_h = 0.050
    mat_arcane_stone = make_pbr_mat("WandaArcaneStone", "#241d2e", metallic=0.04, roughness=0.84, coat=0.0, mobile_mat_type=0)
    hero.add_post_prop(_add_diorama_disc("WandaBase", 0.39, base_h, mat_arcane_stone, segs=24, bevel=0.008))

    hero.add_post_prop(_build_torus_ribbon(
        "WandaRuneOuter", Vector((0, 0, base_h + 0.004)), 0.33, 0.016, 0.006, Matrix.Identity(3), mat_hex_core, segs=36,
    ))
    hero.add_post_prop(_build_torus_ribbon(
        "WandaRuneInner", Vector((0, 0, base_h + 0.004)), 0.22, 0.012, 0.005, Matrix.Identity(3), mat_hex_ring, segs=36,
    ))
    bm_hex = bmesh.new()
    for rot_off in (0.0, math.pi / 3.0):
        tri_pts = [
            Vector((math.cos(rot_off + k * 2.0 * math.pi / 3.0) * 0.31, math.sin(rot_off + k * 2.0 * math.pi / 3.0) * 0.31, base_h + 0.005))
            for k in range(3)
        ]
        for k in range(3):
            pa, pb = tri_pts[k], tri_pts[(k + 1) % 3]
            _loft_tube(bm_hex, [pa, pa.lerp(pb, 0.5), pb], [0.0055, 0.0055, 0.0055], segs=6)
    hero.add_post_prop(_make_bmesh_obj("WandaHexagram", bm_hex, mat_hex_core, smooth=False))

    for wi in range(3):
        a0 = wi * (2.0 * math.pi / 3.0) + 0.35
        r_pts = []
        r_rads = []
        for s in range(9):
            t = s / 8.0
            ang = a0 + 1.55 * t
            rad = 0.28 * (1.0 - 0.52 * t) + 0.025 * math.sin(t * math.pi * 2.0)
            zz = base_h + 0.006 + 0.31 * t
            r_pts.append(Vector((math.cos(ang) * rad, math.sin(ang) * rad, zz)))
            r_rads.append(0.014 * (1.0 - 0.55 * t) + 0.004)
        bm_rw = bmesh.new()
        _loft_tube(bm_rw, r_pts, r_rads, segs=6, aspect_x=1.6, aspect_y=0.45)
        hero.add_post_prop(_make_bmesh_obj(f"WandaLevWisp_{wi}", bm_rw, mat_hex_aura, smooth=True))

    ground_scene_objects(hero.all_objs, 0.0)
    _log_export_stats("hero_scarlet_witch", hero.all_objs)
    export_hero_dual("hero_scarlet_witch", hero.all_objs, models_dir, mobile_dir, mobile_target_tris=1850)
    if audit_dir:
        render_hero_verification_sheet(
            "hero_scarlet_witch",
            os.path.join(models_dir, "hero_scarlet_witch.glb"),
            os.path.join(audit_dir, "hero_scarlet_witch_sheet.png"),
            base_glb_path=os.path.join(models_dir, "clix_base.glb"),
        )


# ===========================================================================
# 3. HERO VISION — Iconic Comic Synthezoid Avenger (Heroic, height_mult=1.02)
# ===========================================================================

def build_hero_vision(models_dir, mobile_dir, audit_dir=None):
    hero = StudioHero(
        archetype="heroic",
        height_mult=1.02,
        hand_styles={"L": "open", "R": "open"},
        expression={"brow": 0.35},
    )
    hs = hero.total_scale
    hb = hero.get_head_bounds()

    # Subtly streamline ears for sleek synthetic android head profile
    bm_e = bmesh.new()
    bm_e.from_mesh(hero.body.data)
    bm_e.verts.ensure_lookup_table()
    ear_vs = [bm_e.verts[vi] for vi in range(len(bm_e.verts)) if hero.vert_fs[vi] & FS_EARS]
    if ear_vs:
        for _ in range(6):
            bmesh.ops.smooth_vert(bm_e, verts=ear_vs, factor=0.45, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    bm_e.normal_update()
    bm_e.to_mesh(hero.body.data)
    bm_e.free()
    hero.body.data.update()

    # 1. Crisp 1024x1024 UV-painted Classic Comic Vision Synthezoid Suit + Crimson Android Head
    c_emerald   = hex_rgb01("#15803d")
    c_emerald_d = hex_rgb01("#0b4d23")
    c_emerald_l = hex_rgb01("#1c9848")
    c_yellow    = hex_rgb01("#dda206")
    c_yellow_d  = hex_rgb01("#a87604")
    c_crimson   = hex_rgb01("#c9242b")
    c_crimson_d = hex_rgb01("#8c141a")
    c_crim_lip  = hex_rgb01("#9c161e")
    c_gold_line = hex_rgb01("#f5c211")

    def paint_vision(X, Y, Z, NY, FS):
        rgb = np.empty(X.shape + (3,), dtype=np.float32)
        rgb[:] = c_emerald

        ax = np.abs(X)
        is_head = np.isin(FS, list(FS_HEAD_ALL))
        is_arms = np.isin(FS, [20, 21, 11, 12])
        is_ears = np.isin(FS, list(FS_EARS))

        # Subtle geometric synthezoid suit panel seams across chest, abs, flanks & thighs!
        torso = (~is_head) & (~is_arms) & (Z > 0.94) & (Z < 1.38)
        pec_seam = torso & (Y < -0.03) & (np.abs(Z - (1.20 - 0.14 * ax)) < 0.0055) & (ax < 0.145)
        abs_seam = torso & (Y < -0.03) & (Z > 0.96) & (Z < 1.20) & ((np.abs(ax - 0.058) < 0.0048) | (ax < 0.0048))
        flank_panel = torso & (ax > 0.108) & (ax < 0.178)
        rgb[flank_panel] = c_emerald * 0.72 + c_emerald_d * 0.28
        rgb[pec_seam | abs_seam] = c_emerald_d

        thigh_seam = (Z > 0.42) & (Z < 0.78) & (np.abs(ax - 0.158) < 0.006)
        rgb[thigh_seam] = c_emerald_d
        shoulder_hi = np.isin(FS, [20, 21]) & (Z > 1.26) & (Z < 1.37)
        rgb[shoulder_hi] = c_emerald * 0.78 + c_emerald_l * 0.22

        # Large Crisp Golden-Yellow Diamond Emblem painted cleanly on chest!
        front_c = (Y < -0.05) & (NY < -0.15) & (Z > 1.12) & (Z < 1.36)
        d_val = (ax / 0.068) + (np.abs(Z - 1.242) / 0.098)
        chest_diamond = front_c & (d_val <= 1.0)
        chest_d_trim  = front_c & (d_val > 0.86) & (d_val <= 1.08)
        rgb[chest_d_trim] = c_emerald_d
        rgb[chest_diamond] = c_yellow

        # Classic Golden-Yellow Trunks / Pelvis!
        trunks = (Z >= 0.768) & (Z <= 0.955) & (ax < 0.205)
        rgb[trunks] = c_yellow
        trunks_seam = (np.abs(Z - 0.770) < 0.007) & (ax < 0.205)
        rgb[trunks_seam] = c_yellow_d

        rgb[Z < 0.36] = c_yellow_d

        # BOLD CRIMSON-RED ANDROID FACE & NECK (#c9242b)!
        neck_zone = (Z > 1.385) & (ax < 0.110) & (~is_arms)
        rgb[is_head | neck_zone] = c_crimson

        # Sleek geometric android face seams along cheekbones, jaw & brow
        front_h = is_head & (Y < -0.045)
        cheek_line = front_h & (Z > 1.468) & (Z < 1.568) & (np.abs(ax - (0.046 + 0.18 * (Z - 1.51))) < 0.0032)
        temple_line = is_head & (Y < 0.02) & (Z > 1.585) & (Z < 1.655) & (np.abs(ax - 0.056) < 0.0032)
        brow_ridge = front_h & (ax > 0.011) & (ax < 0.052) & (np.abs(Z - (1.594 + 0.006 * np.clip((ax - 0.012) / 0.04, 0.0, 1.0))) < 0.0042) & (Y < -0.102)
        rgb[cheek_line | temple_line | brow_ridge] = c_crimson_d

        # Sleek Golden-Yellow Android Ear-Accent Lines & Side-Head Strips!
        ear_accent = is_ears & (Z > 1.535) & (Z < 1.592)
        side_strip = is_head & (ax > 0.068) & (Z > 1.556) & (Z < 1.572) & (Y > -0.055) & (Y < 0.035)
        rgb[ear_accent | side_strip] = c_gold_line

        lips = (FS == 8) & (Y < -0.102)
        rgb[lips] = c_crim_lip

        return rgb

    hero.paint_body_uv_texture("hero_vision", paint_vision, res=1024, roughness=0.72, metallic=0.0, coat=0.0, mobile_mat_type=0)
    hero.paint_eyeballs(glow_hex="#fef08a", glow_strength=3.2)

    # 2. PBR Materials (AgX-calibrated RICH golden-yellow cloth/collar/cape, sheen=0.0 -> ZERO pale cream wash-out!)
    mat_yellow_suit  = make_pbr_mat("VisionYellowSuit",  "#d49806", metallic=0.04, roughness=0.68, coat=0.0, specular=0.22, mobile_mat_type=0)
    mat_yellow_cape  = make_pbr_mat("VisionYellowCape",  "#d69604", metallic=0.00, roughness=0.82, coat=0.0, sheen=0.0, specular=0.14, mobile_mat_type=0)
    mat_yellow_trim  = make_pbr_mat("VisionYellowTrim",  "#ad7704", metallic=0.04, roughness=0.70, coat=0.0, specular=0.20, mobile_mat_type=0)
    mat_dark_sole    = make_pbr_mat("VisionBootSole",    "#14261c", metallic=0.02, roughness=0.84, coat=0.0, specular=0.16, mobile_mat_type=0)
    mat_gold_metal   = make_pbr_mat("VisionGoldMetal",   "#f5bf18", metallic=0.88, roughness=0.22, coat=0.24, mobile_mat_type=1)
    mat_mind_stone   = make_pbr_mat("VisionMindStone",   "#fde047", metallic=0.05, roughness=0.08, coat=0.65, emission_hex="#f59e0b", emission_strength=4.6, mobile_mat_type=3)
    mat_phase_core   = make_pbr_mat("VisionPhaseCore",   "#fde047", metallic=0.00, roughness=0.10, emission_hex="#f59e0b", emission_strength=4.0, mobile_mat_type=3)
    mat_phase_col    = make_pbr_mat("VisionPhaseColumn", "#f59e0b", metallic=0.00, roughness=0.18, emission_hex="#d97706", emission_strength=2.6, alpha=0.38, mobile_mat_type=4)
    mat_phase_ring   = make_pbr_mat("VisionPhaseRing",   "#fbbf24", metallic=0.00, roughness=0.12, emission_hex="#f59e0b", emission_strength=3.4, alpha=0.62, mobile_mat_type=4)

    # 3. Golden-Yellow Fitted Boots (`top_z=0.38`), Gloves, Belt & Shoulder Yoke
    hero.build_fitted_boots(
        "VisionBoots",
        mat_yellow_suit,
        top_z=0.38,
        cuff_flare=0.016,
        sole_mat=mat_dark_sole,
        trim_mat=mat_yellow_trim,
        trim_band=0.020,
    )
    hero.extract_shell(
        "VisionGloves",
        lambda rx, ry, rz, fs: (fs in FS_HAND_L_ALL) or (fs in FS_HAND_R_ALL) or ((fs in (11, 12)) and rz < 1.010),
        mat_yellow_suit,
        offset=0.0045,
        thickness=0.007,
        cuff_z_band=(0.958, 1.010),
        cuff_flare=0.014,
        smooth_iters=2,
    )
    hero.extract_shell(
        "VisionBelt",
        lambda rx, ry, rz, fs: (0.935 <= rz <= 0.992) and (fs in (18, 19)) and (abs(rx) < 0.195),
        mat_yellow_suit,
        offset=0.008,
        thickness=0.010,
        smooth_iters=2,
    )
    hero.extract_shell(
        "VisionShoulderYoke",
        lambda rx, ry, rz, fs: (
            (fs in (1, 20, 21))
            and (abs(rx) < 0.210)
            and (
                (ry >= -0.01 and 1.326 <= rz <= 1.416)
                or (ry < -0.01 and (1.335 - 0.035 * max(0.0, 1.0 - abs(rx) / 0.10)) <= rz <= 1.404)
            )
        ),
        mat_yellow_suit,
        offset=0.007,
        thickness=0.009,
        smooth_iters=4,
    )

    body_vs = [v.co for v in hero.body.data.vertices]
    pel_vs  = [v.co for vi, v in enumerate(hero.body.data.vertices) if (18 in hero.vert_fs[vi]) or (19 in hero.vert_fs[vi])]
    bz = 0.964 * hs
    near_b = [p.y for p in pel_vs if abs(p.z - bz) < 0.022 * hs and abs(p.x) < 0.03 * hs and p.y < 0]
    by_b = (min(near_b) if near_b else -0.130 * hs) - 0.018 * hs
    hero.attach_rigid_to_bone(
        add_faceted_box("VisionBeltDiamond", Vector((0.0, by_b, bz)), (0.048 * hs, 0.016 * hs, 0.048 * hs), rot_deg(0, 45, 0), mat_gold_metal, bevel=0.004 * hs),
        "pelvis",
    )

    # Flush 3D Beveled Golden-Yellow Chest Diamond Badge anchored to EXACT morphed sternum Z of rest Z=1.242!
    chest_vs = [v.co for vi, v in enumerate(hero.body.data.vertices) if (1 in hero.vert_fs[vi]) and v.co.y < -0.05 * hs]
    sternum_m = [
        v.co for vi, v in enumerate(hero.body.data.vertices)
        if (1 in hero.vert_fs[vi])
        and abs(hero.rest_coords[vi].x) < 0.022
        and abs(hero.rest_coords[vi].z - 1.242) < 0.022
        and hero.rest_coords[vi].y < -0.06
    ]
    cz = (sum(p.z for p in sternum_m) / len(sternum_m)) if sternum_m else (1.285 * hs)
    # Match exact morphed width & height of rest diamond (dw=0.068, dh=0.098) cleanly!
    top_m = [v.co.z for vi, v in enumerate(hero.body.data.vertices) if (1 in hero.vert_fs[vi]) and abs(hero.rest_coords[vi].x) < 0.025 and abs(hero.rest_coords[vi].z - 1.340) < 0.022 and hero.rest_coords[vi].y < -0.06]
    bot_m = [v.co.z for vi, v in enumerate(hero.body.data.vertices) if (1 in hero.vert_fs[vi]) and abs(hero.rest_coords[vi].x) < 0.025 and abs(hero.rest_coords[vi].z - 1.144) < 0.022 and hero.rest_coords[vi].y < -0.06]
    dh = ((sum(top_m) / len(top_m)) - (sum(bot_m) / len(bot_m))) * 0.50 if (top_m and bot_m) else (0.102 * hs)
    dw = 0.072 * hs
    dt = 0.011 * hs
    # Measure forward-most pectoral surface across the ENTIRE diamond footprint so upper/mid pecs NEVER poke through!
    pec_zone = [p.y for p in chest_vs if abs(p.x) < dw * 1.05 and abs(p.z - cz) < dh * 1.05]
    pec_front_y = min(pec_zone) if pec_zone else -0.156 * hs

    bm_cd = bmesh.new()
    pts_card = [(0.0, cz + dh), (dw, cz), (0.0, cz - dh), (-dw, cz)]
    d_back = [bm_cd.verts.new(Vector((qx, pec_front_y + 0.024 * hs, qz))) for (qx, qz) in pts_card]
    d_rim  = [bm_cd.verts.new(Vector((qx, pec_front_y - 0.0055 * hs, qz))) for (qx, qz) in pts_card]
    d_front = [bm_cd.verts.new(Vector((qx * 0.72, pec_front_y - dt, cz + (qz - cz) * 0.72))) for (qx, qz) in pts_card]
    apex_d = bm_cd.verts.new(Vector((0.0, pec_front_y - dt * 1.32, cz)))
    for k in range(4):
        nk = (k + 1) % 4
        bm_cd.faces.new((d_back[k], d_back[nk], d_rim[nk], d_rim[k]))
        bm_cd.faces.new((d_rim[k], d_rim[nk], d_front[nk], d_front[k]))
        bm_cd.faces.new((d_front[k], d_front[nk], apex_d))
    bm_cd.faces.new(list(reversed(d_back)))
    hero.attach_rigid_to_bone(_make_bmesh_obj("VisionChestDiamond", bm_cd, mat_yellow_suit, smooth=False), "chest")

    # 4. Unmistakable Beveled Glowing Golden-Yellow MIND STONE Diamond Gem on Forehead!
    fh_pts = [
        v.co for vi, v in enumerate(hero.body.data.vertices)
        if (hero.vert_fs[vi] & FS_HEAD_ALL)
        and abs(v.co.x) < 0.018 * hs
        and (hb["eye_z"] + 0.022 * hs) < v.co.z < (hb["eye_z"] + 0.056 * hs)
        and v.co.y < hb["center"].y - 0.04 * hs
    ]
    ms_y = min((p.y for p in fh_pts), default=hb["min_y"] + 0.007 * hs)
    ms_z = hb["eye_z"] + 0.038 * hs
    ms_c = Vector((0.0, ms_y - 0.002 * hs, ms_z))

    def _build_diamond_gem(name, center, gw, gh, gdepth, mat_g):
        bm_g = bmesh.new()
        r_b = [
            bm_g.verts.new(center + Vector(( 0.0,  gdepth * 0.75,  gh))),
            bm_g.verts.new(center + Vector(( gw,   gdepth * 0.90,  0.0))),
            bm_g.verts.new(center + Vector(( 0.0,  gdepth * 0.75, -gh))),
            bm_g.verts.new(center + Vector((-gw,   gdepth * 0.90,  0.0))),
        ]
        r_f = [
            bm_g.verts.new(center + Vector(( 0.0,       -gdepth * 0.55,  gh * 0.62))),
            bm_g.verts.new(center + Vector(( gw * 0.62, -gdepth * 0.55,  0.0))),
            bm_g.verts.new(center + Vector(( 0.0,       -gdepth * 0.55, -gh * 0.62))),
            bm_g.verts.new(center + Vector((-gw * 0.62, -gdepth * 0.55,  0.0))),
        ]
        tip = bm_g.verts.new(center + Vector((0.0, -gdepth * 1.05, 0.0)))
        for k in range(4):
            nk = (k + 1) % 4
            bm_g.faces.new((r_b[k], r_b[nk], r_f[nk], r_f[k]))
            bm_g.faces.new((r_f[k], r_f[nk], tip))
        bm_g.faces.new(list(reversed(r_b)))
        return _make_bmesh_obj(name, bm_g, mat_g, smooth=False)

    hero.attach_rigid_to_bone(_build_diamond_gem("VisionMindBezel", ms_c + Vector((0, 0.002 * hs, 0)), 0.0155 * hs, 0.0235 * hs, 0.0075 * hs, mat_gold_metal), "head")
    hero.attach_rigid_to_bone(_build_diamond_gem("VisionMindStone", ms_c - Vector((0, 0.002 * hs, 0)), 0.0125 * hs, 0.0195 * hs, 0.0085 * hs, mat_mind_stone), "head")

    # 5. SERENE PHASE-LEVITATION POSE (~0.25 above plinth, calm noble focus, graceful floating stance!)
    pose_angles = {
        "pelvis": ( 3, -6,  0),
        "spine":  ( 2, -4,  0),
        "chest":  ( 2, -4,  0),
        "neck":   (-2,  5,  0),
        "head":   (-5,  8, -4),
        "foot.L": (-26, 0,  0),
        "foot.R": (-28, 0,  0),
    }
    ik_targets = {
        "leg.L": {
            "target": ( 0.17 * hs,  0.05 * hs, 0.28 * hs),
            "pole":   ( 0.25 * hs, -0.68 * hs, 0.56 * hs),
        },
        "leg.R": {
            "target": (-0.15 * hs,  0.10 * hs, 0.06 * hs),
            "pole":   (-0.20 * hs, -0.45 * hs, 0.46 * hs),
        },
        "arm.L": {
            "target": ( 0.44 * hs, -0.14 * hs, 0.90 * hs),
            "pole":   ( 0.56 * hs,  0.22 * hs, 1.06 * hs),
            "twist":  -8.0,
            "hand_euler": (-10.0, 0.0, 12.0),
        },
        "arm.R": {
            "target": (-0.44 * hs, -0.18 * hs, 0.94 * hs),
            "pole":   (-0.56 * hs,  0.22 * hs, 1.08 * hs),
            "twist":   8.0,
            "hand_euler": (-10.0, 0.0, -12.0),
        },
    }
    bones = hero.pose_and_finalize(
        pose_angles=pose_angles,
        target_scale=0.86,
        floor_z=0.285,
        ik_targets=ik_targets,
        hand_twists={"L": -22.0, "R": 22.0},
    )

    pel_xy = (bones["pelvis"]["head"].x, bones["pelvis"]["head"].y)
    _recenter_hero_xy(hero, bones, pel_xy)

    # 6. Post-Pose SLEEK REGAL HIGH FLARED YELLOW COLLAR (seated 100% FLUSH into yoke & cape, ZERO red back gap!)
    nk_h = bones["neck"]["head"]
    sh_l = bones["uarm.L"]["head"]
    sh_r = bones["uarm.R"]["head"]
    sh_v = sh_l - sh_r
    c_right = Vector((sh_v.x, sh_v.y, 0.0)).normalized()
    c_back = Vector((-c_right.y, c_right.x, 0.0))
    if c_back.y < 0:
        c_back = -c_back
    c_back.normalize()

    bm_col = bmesh.new()
    cu_s, cv_s = 24, 6
    col_grid = []
    for iv in range(cv_s + 1):
        tv = iv / float(cv_s)
        row = []
        for iu in range(cu_s + 1):
            u = (iu / float(cu_s)) * 2.0 - 1.0  # -1..+1
            au = abs(u)
            ang = u * math.radians(114.0)
            # Sleek tailored flare (tighter & crisper than loose bowl, with subtle iconic comic points at side corners!)
            flare_r = 0.068 + 0.038 * (tv ** 1.15) * (0.85 + 0.30 * math.exp(-(((au - 0.58) / 0.28) ** 2)))
            # Crisp regal height peaking sharply behind ears/temples, tapering cleanly into collarbone yoke!
            corner_peak = 0.032 * math.exp(-(((au - 0.55) / 0.26) ** 2))
            height_profile = (1.0 - 0.78 * (au ** 2.1)) * (0.148 + corner_peak)
            # Base drops deep & flush into the yellow shoulder yoke & cape seam (ZERO red neck gap from Back!)
            z_base_c = nk_h.z - 0.048 - 0.012 * (au ** 2)
            pz = z_base_c + height_profile * tv
            radial = (c_back * math.cos(ang) + c_right * math.sin(ang))
            pt = Vector((nk_h.x, nk_h.y, pz)) + radial * flare_r
            row.append(bm_col.verts.new(pt))
        col_grid.append(row)
    for iv in range(cv_s):
        for iu in range(cu_s):
            bm_col.faces.new((col_grid[iv][iu], col_grid[iv][iu + 1], col_grid[iv + 1][iu + 1], col_grid[iv + 1][iu]))
    collar_obj = _make_bmesh_obj("VisionHighCollar", bm_col, mat_yellow_cape, smooth=True)
    _solidify_and_apply(collar_obj, 0.011, offset=1.0)
    hero.add_post_prop(collar_obj)

    # 7. Majestic Billowing Golden-Yellow Cape (anchored seamlessly right inside collar base!)
    nk_v = nk_h + c_back * 0.028 - Vector((0.0, 0.0, 0.022))
    sh_lv = sh_l + c_back * 0.028 - Vector((0.0, 0.0, 0.024))
    sh_rv = sh_r + c_back * 0.028 - Vector((0.0, 0.0, 0.024))
    cape_v = build_flowing_cape(
        "VisionCapeMesh",
        sh_lv,
        sh_rv,
        nk_v,
        mat_yellow_cape,
        length=1.28,
        top_w_mult=0.95,
        bot_w=1.10,
        back_sweep=0.44,
        side_sway=0.18,
        folds=6,
        fold_amp=0.052,
        thickness=0.011,
        floor_clear=0.065,
        shoulder_drape=True,
    )
    enforce_body_clearance(cape_v, [hero.body], min_gap=0.018, push_bias=c_back, smooth_iters=3, pin_top_z=nk_v.z - 0.015)
    hero.add_post_prop(cape_v)

    # Soft translucent glowing solar-gold energy halos centered gracefully in each open palm (ZERO dangling finger rings!)
    for side, sgn in (("L", 1.0), ("R", -1.0)):
        palm_c = _measure_body_fs_center(hero, {FINGER_SETS[side]["palm"]})
        mid_c  = _measure_body_fs_center(hero, {FINGER_SETS[side]["middle"][1]})
        hb_p = bones[f"hand.{side}"]
        h_dir = (hb_p["tail"] - hb_p["head"]).normalized()
        glow_c = palm_c.lerp(mid_c, 0.38) + Vector((-sgn * 0.018, -0.024, -0.008))
        hero.add_post_prop(add_sphere_part(f"VisionPalmGlow_{side}", glow_c, 0.022, mat_phase_core, segs=12, rings=8))
        hero.add_post_prop(add_sphere_part(f"VisionPalmAura_{side}", glow_c, 0.042, mat_phase_col, segs=14, rings=10))

    # 8. Sleek Sculptural Translucent SOLAR-GOLD PHASE-SHIFT ENERGY COLUMN & Concentric Hover Rings!
    base_h = 0.052
    mat_av_steel = make_pbr_mat("VisionAvSteel", "#2e3848", metallic=0.72, roughness=0.34, coat=0.14, mobile_mat_type=1)
    mat_av_deck  = make_pbr_mat("VisionAvDeck",  "#1e2532", metallic=0.10, roughness=0.74, coat=0.0,  mobile_mat_type=0)

    hero.add_post_prop(_add_diorama_disc("VisionBase", 0.39, base_h, mat_av_deck, segs=24, bevel=0.008))
    hero.add_post_prop(_build_torus_ribbon("VisionBaseTrim", Vector((0, 0, base_h + 0.003)), 0.355, 0.026, 0.010, Matrix.Identity(3), mat_av_steel, segs=24))
    hero.add_post_prop(_build_torus_ribbon("VisionBaseGlowRing", Vector((0, 0, base_h + 0.006)), 0.255, 0.012, 0.006, Matrix.Identity(3), mat_phase_core, segs=32))

    # Sleek high-translucency tapered solar-gold phase beam terminating cleanly right under his hovering boots (ZERO boot skewering!)
    bm_col_e = bmesh.new()
    col_st = [
        (base_h + 0.002, 0.095),
        (base_h + 0.065, 0.062),
        (base_h + 0.140, 0.044),
        (base_h + 0.205, 0.052),
        (base_h + 0.252, 0.072),
    ]
    c_segs = 18
    c_rings = []
    for cz_s, cr_s in col_st:
        c_rings.append([bm_col_e.verts.new(Vector((math.cos(2 * math.pi * k / c_segs) * cr_s, math.sin(2 * math.pi * k / c_segs) * cr_s, cz_s))) for k in range(c_segs)])
    for ri in range(len(c_rings) - 1):
        ra, rb = c_rings[ri], c_rings[ri + 1]
        for k in range(c_segs):
            nk = (k + 1) % c_segs
            bm_col_e.faces.new((ra[k], ra[nk], rb[nk], rb[k]))
    bm_col_e.faces.new(list(reversed(c_rings[0])))
    bm_col_e.faces.new(c_rings[-1])
    hero.add_post_prop(_make_bmesh_obj("VisionPhaseColumn", bm_col_e, mat_phase_col, smooth=True))

    # 3 Spiraling translucent solar-gold phase ribbons ascending cleanly around his hovering stance!
    for ri in range(3):
        a0 = ri * (2.0 * math.pi / 3.0)
        s_pts = []
        s_rads = []
        for k in range(9):
            t = k / 8.0
            ang = a0 + 1.85 * t
            rad = 0.24 * (1.0 - 0.18 * t) + 0.020 * math.sin(t * math.pi * 2.0)
            zz = base_h + 0.012 + 0.36 * t
            s_pts.append(Vector((math.cos(ang) * rad, math.sin(ang) * rad, zz)))
            s_rads.append(0.0105 * (1.0 - 0.45 * t) + 0.0035)
        bm_sp = bmesh.new()
        _loft_tube(bm_sp, s_pts, s_rads, segs=6, aspect_x=1.5, aspect_y=0.45)
        hero.add_post_prop(_make_bmesh_obj(f"VisionPhaseSpiral_{ri}", bm_sp, mat_phase_ring, smooth=True))

    # Concentric hovering solar-gold rings framing his mid-air phase levitation!
    for idx, (rz, rrad, bw, bt, tilt, mat_r) in enumerate([
        (base_h + 0.065, 0.285, 0.018, 0.006, rot_deg(  4,  -6,  10), mat_phase_ring),
        (base_h + 0.070, 0.285, 0.006, 0.004, rot_deg(  4,  -6,  10), mat_phase_core),
        (base_h + 0.165, 0.250, 0.016, 0.006, rot_deg( -6,   8,  55), mat_phase_ring),
        (base_h + 0.265, 0.270, 0.015, 0.005, rot_deg(  7,   6, 115), mat_phase_ring),
        (base_h + 0.270, 0.270, 0.005, 0.003, rot_deg(  7,   6, 115), mat_phase_core),
    ]):
        hero.add_post_prop(_build_torus_ribbon(
            f"VisionHoverRing_{idx}", Vector((0.0, 0.0, rz)), rrad, bw, bt, tilt, mat_r, segs=36, wave_amp=0.004,
        ))

    ground_scene_objects(hero.all_objs, 0.0)
    _log_export_stats("hero_vision", hero.all_objs)
    export_hero_dual("hero_vision", hero.all_objs, models_dir, mobile_dir, mobile_target_tris=1850)
    if audit_dir:
        render_hero_verification_sheet(
            "hero_vision",
            os.path.join(models_dir, "hero_vision.glb"),
            os.path.join(audit_dir, "hero_vision_sheet.png"),
            base_glb_path=os.path.join(models_dir, "clix_base.glb"),
        )


def main():
    models_dir = os.path.join(_ROOT, "public", "models")
    mobile_dir = os.path.join(_ROOT, "blender", "mobile_meshes")
    audit_dir  = os.path.join(_ROOT, "qa-artifacts", "studio_audit")

    only = None
    for a in sys.argv:
        if a.startswith("--only="):
            only = set(x.strip() for x in a.split("=", 1)[1].split(",") if x.strip())

    tasks = [
        ("hero_hawkeye",       build_hero_hawkeye),
        ("hero_scarlet_witch", build_hero_scarlet_witch),
        ("hero_vision",        build_hero_vision),
    ]
    for hid, fn in tasks:
        if only is None or hid in only:
            print(f"[GROUP 8] Building {hid}...")
            fn(models_dir, mobile_dir, audit_dir)
    print("[GROUP 8] DONE!")


if __name__ == "__main__":
    main()
