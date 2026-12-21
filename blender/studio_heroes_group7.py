"""
HERO-TABLETOP — Studio Heroes Group 7 (Classic Villains + Mutant Goddess Storm, Blender 5.2.1):
  1. villain_doc_ock  (Doctor Octopus — Stocky genius, sleek comic bowl-cut hair, glowing emerald
                       goggles, emerald & gold jumpsuit, conformed steel dorsal harness + 4 thick
                       segmented brushed-titanium tentacles with 3-pronged pincer claws & glowing
                       orange actuator cores hoisting him dynamically over a fractured NYC street)
  2. villain_mystique (Mystique — Native female_agile cobalt-blue assassin, glowing yellow eyes,
                       deep crimson lips, swept-back crimson mane, sleek sleeveless white halter
                       bodice, flowing draped front/back side-slit dress panels, opera gloves,
                       seamless thigh-high white boots, fitted 7-skull waist belt + 2-skull hip
                       chain, upright gunmetal tactical sidearm locked in right hand, spy deck)
  3. hero_storm       (Storm — Native female_heroic mutant weather goddess, warm mahogany skin,
                       pure-white glowing eyes, plum-rose lips, gold ruby tiara, majestic voluminous
                       flowing silver-white hair, matte black & gold X-Men cutout bodysuit, gold
                       X-belt, chest-locked gold shoulder clasps & ruby throat clasp, gold bracers,
                       seamless thigh-high black boots w/ gold V-cuff trim, sweeping gold-trimmed
                       wing-cape, levitating atop ethereal translucent blue-white cyclone & jagged
                       golden-white lightning arcs)
"""

import math
import os
import sys
import bpy
import bmesh
import numpy as np
from mathutils import Euler, Matrix, Vector

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(_HERE)
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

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
    FS_EARS,
    FS_EYELIDS,
    FS_HAND_L_ALL,
    FS_HAND_R_ALL,
    FS_HEAD_ALL,
    FS_LIPS,
    FS_NOSE,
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

def _make_mesh_obj(name, bm, mat, smooth=True):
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
    return obj


def _catmull_rom(pts, samples_per_seg=6):
    """Smooth Catmull-Rom spline interpolation through 3D control points."""
    pts = [Vector(p) for p in pts]
    if len(pts) < 2:
        return pts
    ext = [pts[0] + (pts[0] - pts[1])] + pts + [pts[-1] + (pts[-1] - pts[-2])]
    out = []
    for i in range(1, len(ext) - 2):
        p0, p1, p2, p3 = ext[i - 1], ext[i], ext[i + 1], ext[i + 2]
        n = samples_per_seg if i < len(ext) - 3 else samples_per_seg + 1
        for s in range(n):
            t = s / float(samples_per_seg)
            t2 = t * t
            t3 = t2 * t
            p = 0.5 * (
                (2.0 * p1)
                + (-p0 + p2) * t
                + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * t2
                + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * t3
            )
            out.append(p)
    return out


def _parallel_transport_frames(pts, up_hint=None):
    """Compute twist-free parallel-transport (tangent, ax, ay) orthonormal frames along polyline `pts`."""
    n = len(pts)
    tangents = []
    for i in range(n):
        if i == 0:
            t = pts[1] - pts[0]
        elif i == n - 1:
            t = pts[-1] - pts[-2]
        else:
            t = pts[i + 1] - pts[i - 1]
        tangents.append(t.normalized() if t.length > 1e-6 else Vector((0.0, 0.0, 1.0)))

    ref = up_hint.normalized() if (up_hint is not None and up_hint.length > 1e-5) else Vector((0.0, 0.0, 1.0))
    if abs(tangents[0].dot(ref)) > 0.90:
        ref = Vector((0.0, 1.0, 0.0)) if abs(tangents[0].y) < 0.85 else Vector((1.0, 0.0, 0.0))
    ax = (ref - tangents[0] * ref.dot(tangents[0])).normalized()
    ay = tangents[0].cross(ax).normalized()

    frames = [(tangents[0], ax.copy(), ay.copy())]
    for i in range(1, n):
        td = tangents[i]
        q = tangents[i - 1].rotation_difference(td)
        ax = q @ ax
        ax = (ax - td * ax.dot(td))
        if ax.length < 1e-5:
            ref2 = Vector((1.0, 0.0, 0.0)) if abs(td.x) < 0.85 else Vector((0.0, 1.0, 0.0))
            ax = (ref2 - td * ref2.dot(td))
        ax.normalize()
        ay = td.cross(ax).normalized()
        frames.append((td, ax.copy(), ay.copy()))
    return frames


def _loft_tube(bm, pts, rads, segs=12, aspect_x=1.0, aspect_y=1.0, cap_start=True, cap_end=True, up_hint=None):
    """Loft a smooth tubular mesh along `pts` using twist-free parallel-transport framing."""
    if len(pts) < 2:
        return
    frames = _parallel_transport_frames(pts, up_hint=up_hint)
    rings = []
    for pt, rad, (_, ax, ay) in zip(pts, rads, frames):
        ring = []
        for k in range(segs):
            a = 2.0 * math.pi * k / segs
            v_pos = pt + ax * (math.cos(a) * rad * aspect_x) + ay * (math.sin(a) * rad * aspect_y)
            ring.append(bm.verts.new(v_pos))
        rings.append(ring)
    for ri in range(len(rings) - 1):
        ra, rb = rings[ri], rings[ri + 1]
        for k in range(segs):
            nk = (k + 1) % segs
            bm.faces.new((ra[k], ra[nk], rb[nk], rb[k]))
    if cap_start:
        bm.faces.new(list(reversed(rings[0])))
    if cap_end:
        bm.faces.new(rings[-1])


def _sample_polyline_by_arclen(pts, n_samples):
    """Resample polyline uniformly by arc length, returning (pts_u, ts_u)."""
    cum = [0.0]
    for i in range(1, len(pts)):
        cum.append(cum[-1] + (pts[i] - pts[i - 1]).length)
    total = max(1e-6, cum[-1])
    out_pts = []
    out_ts = []
    j = 0
    for k in range(n_samples):
        target = total * (k / float(max(1, n_samples - 1)))
        while j < len(cum) - 2 and cum[j + 1] < target:
            j += 1
        seg_len = max(1e-6, cum[j + 1] - cum[j])
        f = max(0.0, min(1.0, (target - cum[j]) / seg_len))
        out_pts.append(pts[j].lerp(pts[j + 1], f))
        out_ts.append(target / total)
    return out_pts, out_ts


def _paint_comic_face_details(
    rgb,
    X,
    Y,
    Z,
    NY,
    FS,
    skin_col,
    lip_col,
    brow_col,
    front_mask,
    dz=0.0,
    brow_arch=0.009,
    brow_thick=0.0040,
    eyeliner_col=None,
    cheek_tint=None,
    lip_blend=0.78,
):
    """Paint crisp comic-realistic eyebrows, eyeliner, cheek contour, and true outer Cupid's-bow lips
    calibrated for BOTH Studio male (`dz=0.0`) and female (`dz=-0.0435`) base topologies!"""
    Zf = Z - dz
    ax = np.abs(X)

    # 1. Arched eyebrows
    brow_curve = (
        1.595
        + brow_arch * np.sin(np.clip((ax - 0.011) / 0.043, 0.0, 1.0) * math.pi)
        - 0.0045 * np.clip(1.0 - ax / 0.025, 0.0, 1.0)
    )
    brow = front_mask & (ax > 0.011) & (ax < 0.055) & (np.abs(Zf - brow_curve) < brow_thick) & (Y < -0.102)
    rgb[brow] = rgb[brow] * 0.16 + brow_col * 0.84

    # 2. Outer visible lips (on female mesh, FS 8 is inner mouth cavity while outer lips lie on FS 17 & 22 around Z=1.454..1.477!)
    if dz < -0.01:
        # Exact female outer lip contour (mouth parting line at Z = 1.4660 => Zf = 1.5095)
        u_w = np.clip(ax / 0.0235, 0.0, 1.2)
        # Upper lip Cupid's bow peaks near ax=0.007, dips slightly at center, tapers cleanly to mouth corners
        cupid = 0.0022 * np.sin(np.clip(ax / 0.015, 0.0, 1.0) * math.pi)
        lip_top = 1.4730 + cupid - 0.0072 * (u_w ** 2)
        lip_bot = 1.4565 + 0.0095 * (u_w ** 2)
        outer_lips = front_mask & (Y < -0.130) & (ax < 0.0245) & (Z >= lip_bot) & (Z <= lip_top)
        lip_mask = outer_lips | ((FS == 8) & (Y < -0.105))
        rgb[lip_mask] = rgb[lip_mask] * (1.0 - lip_blend) + lip_col * lip_blend
        # Crisp subtle mouth parting crease line
        mouth_line = outer_lips & (np.abs(Z - 1.4658) < 0.0014) & (ax < 0.021)
        rgb[mouth_line] = rgb[mouth_line] * 0.62
    else:
        lips = ((FS == 8) & (Y < -0.105)) | (front_mask & (Y < -0.128) & (ax < 0.024) & (Z > 1.498) & (Z < 1.517))
        rgb[lips] = rgb[lips] * (1.0 - lip_blend) + lip_col * lip_blend

    # 3. Subtle cheekbone contour warmth / highlight
    if cheek_tint is not None:
        cheek = front_mask & (ax > 0.022) & (ax < 0.064) & (Zf > 1.522) & (Zf < 1.568) & (Y < -0.088)
        rgb[cheek] = rgb[cheek] * 0.78 + cheek_tint * 0.22

    # 4. Crisp upper/lower lash eyeliner on FS_EYELIDS (2, 3)
    lash_col = eyeliner_col if eyeliner_col is not None else brow_col
    lash = np.isin(FS, list(FS_EYELIDS)) & (Y < -0.102) & (Zf > 1.563) & (Zf < 1.590)
    rgb[lash] = rgb[lash] * 0.45 + lash_col * 0.55


def _build_sleek_female_hair(hero, name, mat_hair, is_long=True, extra_volume=1.0):
    """Build a gorgeous, cohesive, comic-book sculpted female hairstyle hugging the actual Studio female skull:
    NO chunky flat clay paddles/horns over the forehead, NO sticking-out spider-leg sticks!
    Clean swept-back hairline exposing forehead/tiara/brows, framing temples organically, and billowing
    into a rich volumetric layered S-curved mane behind the head & shoulders."""
    hb = hero.get_head_bounds()
    hc = hb["center"]
    hw = hb["width"] * 0.5
    hd = hb["depth"] * 0.5
    hh = hb["height"]
    crown_z = hb["max_z"]
    front_y = hb["min_y"]
    back_y  = hb["max_y"]
    dz = hero.z_shift_head

    # 1. Snug rounded crown hair cap sitting cleanly ABOVE forehead/tiara line (zero eye/tiara occlusion!)
    hero.extract_shell(
        f"{name}_Cap",
        lambda rx, ry, rz, fs: (fs in FS_HEAD_ALL) and (
            ((rz - dz) > 1.616 and ry > -0.106)
            or ((rz - dz) > 1.552 and ry > -0.036)
            or ((rz - dz) > 1.495 and ry > 0.008)
        ),
        mat_hair,
        offset=0.006,
        thickness=0.015 * extra_volume,
        smooth_iters=3,
    )

    bm = bmesh.new()

    # 2. Sleek swept-back hairline wave crest curving smoothly from crown part back over both temples!
    #    (Slender sculpted locks hugging close to temples — ZERO puffy cheek rolls or forehead horns!)
    for sgn in (-1.0, 1.0):
        for layer, z_off, x_mult, y_push, r_sc in (
            (0,  0.012, 0.94, 0.02, 0.145),
            (1, -0.028, 1.00, 0.10, 0.138),
        ):
            p0 = Vector((sgn * hw * 0.12, front_y + hd * (0.50 + y_push), crown_z + hh * (0.03 + z_off)))
            p1 = Vector((sgn * hw * (0.82 * x_mult), front_y + hd * (0.48 + y_push), crown_z - hh * (0.06 - z_off)))
            p2 = Vector((sgn * hw * (1.06 * x_mult), hc.y + hd * (0.34 + y_push), hc.z - hh * (0.05 + 0.08 * layer)))
            p3 = Vector((sgn * hw * (1.14 * x_mult), back_y + hd * (0.34 + y_push), hb["min_z"] - hh * (0.36 if is_long else 0.08)))
            pts = _catmull_rom([p0, p1, p2, p3], samples_per_seg=4)
            n = len(pts)
            rads = [
                hw * r_sc * extra_volume * (0.62 + 0.42 * math.sin((i / float(n - 1)) * math.pi * 0.85))
                for i in range(n)
            ]
            rads[-1] *= 0.38
            _loft_tube(bm, pts, rads, segs=8, aspect_x=0.58, aspect_y=1.18, up_hint=Vector((0.0, 1.0, 0.0)))

    # 3. Cohesive Volumetric Layered S-Curved Hair Curtain billowing smoothly off the crown & back!
    u_s, v_s = 22, 18
    drop_mult = 2.38 if is_long else 1.08
    sweep_mult = 0.92 if is_long else 0.46
    wind_mult = 0.48 if is_long else 0.18
    flare_w = 0.88 if is_long else 0.26

    grid = []
    for iv in range(v_s + 1):
        tv = iv / float(v_s)
        row = []
        # Starts smoothly embedded inside upper crown cap (tv=0) and cascades grandly over shoulders & cape!
        z_arch = hh * (0.07 if is_long else 0.035) * math.sin(min(1.0, tv * 2.4) * math.pi) * extra_volume
        z_h = (crown_z - hh * 0.02) + z_arch - (hh * drop_mult) * (tv ** 0.95)
        y_base = (hc.y + hd * 0.24) + hd * (0.68 * tv + sweep_mult * (tv ** 1.32)) + hd * 0.18 * math.sin(tv * math.pi * 1.4)
        x_wind = hw * wind_mult * (tv ** 1.32)
        arc_span = 1.20 + (0.28 if is_long else 0.08) * (tv ** 0.8)
        rad_x = hw * (0.94 + flare_w * (tv ** 0.78)) * (0.95 + 0.06 * extra_volume)

        for iu in range(u_s + 1):
            tu = (iu / float(u_s)) * 2.0 - 1.0  # -1..+1
            ang = tu * arc_span
            # Rich organic sculpted hair-wave ridges (NOT separate tubes!)
            wave = hw * 0.12 * math.sin(tu * math.pi * 5.0 + tv * 2.6) * (0.18 + 0.82 * tv)
            # Tapered comic-book V-tip silhouette at lower hem
            taper_z = -hh * (0.28 if is_long else 0.14) * (1.0 - tu * tu) * (tv ** 1.55)
            # Soft inward pinch near top so top edge tucks seamlessly inside HairCap
            top_tuck = 0.86 + 0.14 * min(1.0, tv * 4.0)
            px = math.sin(ang) * rad_x * top_tuck + x_wind
            py = hc.y + math.cos(ang) * hd * (0.58 + 0.36 * tv) * top_tuck + (y_base - (hc.y + hd * 0.58)) + wave
            row.append(bm.verts.new(Vector((px, py, z_h + taper_z))))
        grid.append(row)

    for iv in range(v_s):
        for iu in range(u_s):
            bm.faces.new((grid[iv][iu], grid[iv][iu + 1], grid[iv + 1][iu + 1], grid[iv + 1][iu]))

    obj = _make_mesh_obj(name, bm, mat_hair, smooth=True)
    sol = obj.modifiers.new("Solidify", 'SOLIDIFY')
    sol.thickness = (0.024 if is_long else 0.019) * hero.total_scale * extra_volume
    sol.offset = 0.0
    sol.use_rim = True
    sol.use_even_offset = False
    apply_modifiers(obj)
    set_smooth(obj)
    hero.attach_rigid_to_bone(obj, "head")
    return obj


def _log_export_stats(hero_id, objs):
    v_cnt = sum(len(o.data.vertices) for o in objs if o.type == 'MESH')
    t_cnt = sum(sum(max(0, len(p.vertices) - 2) for p in o.data.polygons) for o in objs if o.type == 'MESH')
    print(f"[DESKTOP MESH] {hero_id}: {v_cnt} verts, {t_cnt} tris ({len([o for o in objs if o.type == 'MESH'])} parts)")


# ===========================================================================
# 1. VILLAIN DOC OCK — Doctor Octopus (Stocky, 4 Articulated Titanium Tentacles)
# ===========================================================================

def _build_doc_ock_tentacle(
    name,
    ctrl_pts,
    r_start,
    r_end,
    mat_steel,
    mat_dark_joint,
    mat_glow,
    n_rings=16,
    claw_spread_deg=34.0,
    claw_scale=1.0,
):
    """Build ONE richly segmented brushed-titanium Doc Ock tentacle:
      - continuous dark inner hydraulic core spine
      - n_rings raised beveled brushed-steel ring collars with crisp dark joint grooves
      - gleaming 3-pronged articulated pincer claw with glowing orange-red inner actuator core!
    """
    raw_pts = _catmull_rom(ctrl_pts, samples_per_seg=8)
    pts, ts = _sample_polyline_by_arclen(raw_pts, max(40, n_rings * 3))
    frames = _parallel_transport_frames(pts, up_hint=Vector((0.0, 0.0, 1.0)))

    # 1. Dark inner flexible hydraulic spine core
    bm_core = bmesh.new()
    core_rads = [(r_start * (1.0 - t) + r_end * t) * 0.78 for t in ts]
    _loft_tube(bm_core, pts, core_rads, segs=12, cap_start=True, cap_end=True, up_hint=Vector((0.0, 0.0, 1.0)))
    core_obj = _make_mesh_obj(f"{name}_Core", bm_core, mat_dark_joint, smooth=True)

    # 2. Alternating raised beveled brushed-titanium segmented ring collars
    bm_steel = bmesh.new()
    collar_pts, collar_ts = _sample_polyline_by_arclen(raw_pts, n_rings + 2)
    collar_frames = _parallel_transport_frames(collar_pts, up_hint=Vector((0.0, 0.0, 1.0)))
    seg_spacings = [
        (collar_pts[min(len(collar_pts) - 1, i + 1)] - collar_pts[max(0, i - 1)]).length * 0.5
        for i in range(len(collar_pts))
    ]

    for i in range(1, len(collar_pts) - 1):
        pt = collar_pts[i]
        t = collar_ts[i]
        td, ax, ay = collar_frames[i]
        r_outer = (r_start * (1.0 - t) + r_end * t) * 1.05
        r_chamf = r_outer * 0.90
        half_len = seg_spacings[i] * 0.37
        prof = [
            (-half_len,        r_chamf),
            (-half_len * 0.62, r_outer),
            ( half_len * 0.62, r_outer),
            ( half_len,        r_chamf),
        ]
        segs = 12
        vrings = []
        for dz_c, rc in prof:
            c_pos = pt + td * dz_c
            ring = []
            for k in range(segs):
                a = 2.0 * math.pi * k / segs
                ring.append(bm_steel.verts.new(c_pos + ax * (math.cos(a) * rc) + ay * (math.sin(a) * rc)))
            vrings.append(ring)
        for ri in range(len(vrings) - 1):
            ra, rb = vrings[ri], vrings[ri + 1]
            for k in range(segs):
                nk = (k + 1) % segs
                bm_steel.faces.new((ra[k], ra[nk], rb[nk], rb[k]))
        bm_steel.faces.new(list(reversed(vrings[0])))
        bm_steel.faces.new(vrings[-1])

    # 3. Tapered metallic actuator wrist bell & 3-Pronged Articulated Pincer Claws!
    tip_pt = pts[-1]
    tip_td, tip_ax, tip_ay = frames[-1]
    bell_r0 = r_end * 1.02 * claw_scale
    bell_r1 = r_end * 1.38 * claw_scale
    bell_len = 0.056 * claw_scale

    bell_prof = [
        (-0.010 * claw_scale, bell_r0 * 0.92),
        ( 0.008 * claw_scale, bell_r0 * 1.15),
        ( bell_len * 0.72,    bell_r1),
        ( bell_len,           bell_r1 * 0.88),
    ]
    b_rings = []
    b_segs = 12
    for z_o, r_o in bell_prof:
        cp = tip_pt + tip_td * z_o
        b_rings.append([
            bm_steel.verts.new(cp + tip_ax * (math.cos(2.0 * math.pi * k / b_segs) * r_o)
                               + tip_ay * (math.sin(2.0 * math.pi * k / b_segs) * r_o))
            for k in range(b_segs)
        ])
    for ri in range(len(b_rings) - 1):
        for k in range(b_segs):
            nk = (k + 1) % b_segs
            bm_steel.faces.new((b_rings[ri][k], b_rings[ri][nk], b_rings[ri + 1][nk], b_rings[ri + 1][k]))
    bm_steel.faces.new(list(reversed(b_rings[0])))
    bm_steel.faces.new(b_rings[-1])

    spr = math.radians(claw_spread_deg)
    for k in range(3):
        ang = k * (2.0 * math.pi / 3.0) + 0.35
        rad_dir = (tip_ax * math.cos(ang) + tip_ay * math.sin(ang)).normalized()
        tan_dir = tip_td.cross(rad_dir).normalized()

        p_base = tip_pt + tip_td * (bell_len * 0.82) + rad_dir * (bell_r1 * 0.78)
        p_knuckle = p_base + tip_td * (0.056 * claw_scale * math.cos(spr)) + rad_dir * (0.056 * claw_scale * math.sin(spr))
        p_mid = p_knuckle + tip_td * (0.052 * claw_scale) - rad_dir * (0.012 * claw_scale)
        p_tip = p_mid + tip_td * (0.044 * claw_scale) - rad_dir * (0.036 * claw_scale)

        prong_pts = [p_base, p_knuckle, p_mid, p_tip]
        p_widths = [0.014 * claw_scale, 0.013 * claw_scale, 0.0098 * claw_scale, 0.0028 * claw_scale]
        p_thicks = [0.010 * claw_scale, 0.0092 * claw_scale, 0.0070 * claw_scale, 0.0020 * claw_scale]
        pr_rings = []
        for idx_p, (pp, pw, pt_h) in enumerate(zip(prong_pts, p_widths, p_thicks)):
            if idx_p == 0:
                seg_d = (prong_pts[1] - prong_pts[0]).normalized()
            elif idx_p == len(prong_pts) - 1:
                seg_d = (prong_pts[-1] - prong_pts[-2]).normalized()
            else:
                seg_d = (prong_pts[idx_p + 1] - prong_pts[idx_p - 1]).normalized()
            r_out = tan_dir.cross(seg_d).normalized()
            if r_out.dot(rad_dir) < 0:
                r_out = -r_out
            prof_2d = [
                (-pw * 0.75, -pt_h),
                ( pw * 0.75, -pt_h),
                ( pw,         0.0),
                ( pw * 0.65,  pt_h),
                (-pw * 0.65,  pt_h),
                (-pw,         0.0),
            ]
            pr_rings.append([bm_steel.verts.new(pp + tan_dir * dx + r_out * dy) for (dx, dy) in prof_2d])
        for ri in range(len(pr_rings) - 1):
            ra, rb = pr_rings[ri], pr_rings[ri + 1]
            for j in range(6):
                nj = (j + 1) % 6
                bm_steel.faces.new((ra[j], ra[nj], rb[nj], rb[j]))
        bm_steel.faces.new(list(reversed(pr_rings[0])))
        bm_steel.faces.new(pr_rings[-1])

        ret_h = bmesh.ops.create_cone(
            bm_steel, cap_ends=True, cap_tris=False, segments=8,
            radius1=0.0088 * claw_scale, radius2=0.0088 * claw_scale, depth=0.025 * claw_scale,
        )
        rm_h = tan_dir.to_track_quat('Z', 'Y').to_matrix().to_4x4()
        bmesh.ops.transform(bm_steel, matrix=Matrix.Translation(p_knuckle) @ rm_h, verts=ret_h["verts"])

    steel_obj = _make_mesh_obj(f"{name}_Armor", bm_steel, mat_steel, smooth=False)

    # 4. Glowing Orange-Red Inner Actuator Core seated right inside the pincer palm!
    core_pos = tip_pt + tip_td * (bell_len * 0.96)
    glow_rot = tip_td.to_track_quat('Z', 'Y').to_matrix()
    glow_obj = add_sphere_part(
        f"{name}_ActuatorCore",
        core_pos,
        bell_r1 * 0.56,
        mat_glow,
        segs=12,
        rings=8,
        scale_vec=(1.0, 1.0, 0.72),
        rot_mat=glow_rot,
    )
    return [core_obj, steel_obj, glow_obj]


def build_villain_doc_ock(models_dir, mobile_dir, audit_dir=None):
    hero = StudioHero(
        archetype="stocky",
        height_mult=0.96,
        hand_styles={"L": "claw", "R": "fist"},
        expression={"brow": 0.85},
    )
    hs = hero.total_scale

    # Add subtle fierce asymmetrical sneer on Otto's upper lip & mouth corners
    hb_pre = hero.get_head_bounds()
    for vi, v in enumerate(hero.body.data.vertices):
        if (8 in hero.vert_fs[vi]) or ((7 in hero.vert_fs[vi]) and hero.rest_coords[vi].z < 1.525):
            if v.co.x > 0.006 * hs and v.co.y < hb_pre["min_y"] + 0.055 * hs:
                w = max(0.0, min(1.0, (v.co.x - 0.006 * hs) / (0.025 * hs)))
                v.co.z += 0.0042 * hs * w
                v.co.y -= 0.0020 * hs * w
            elif v.co.x < -0.008 * hs and v.co.y < hb_pre["min_y"] + 0.055 * hs:
                w = max(0.0, min(1.0, (-v.co.x - 0.008 * hs) / (0.024 * hs)))
                v.co.z -= 0.0024 * hs * w
    hero.body.data.update()

    # 1. Crisp 1024x1024 UV-painted Emerald-Green & Golden-Yellow Armored Jumpsuit + Fair Stern Face
    c_green    = hex_rgb01("#166b3a")
    c_green_d  = hex_rgb01("#0d4726")
    c_yellow   = hex_rgb01("#eab308")
    c_yellow_d = hex_rgb01("#b48306")
    c_skin     = hex_rgb01("#e2b290")
    c_skin_s   = hex_rgb01("#c48b69")
    c_lip      = hex_rgb01("#a86559")
    c_brow     = hex_rgb01("#3b2314")

    def paint_doc_ock(X, Y, Z, NY, FS):
        rgb = np.empty(X.shape + (3,), dtype=np.float32)
        rgb[:] = c_green

        is_head = np.isin(FS, list(FS_HEAD_ALL))
        ax = np.abs(X)

        # Armored jumpsuit panel seam lines
        seam_ribs = (Z > 0.96) & (Z < 1.38) & (np.abs(ax - 0.095) < 0.0055)
        rgb[seam_ribs] = c_green_d
        leg_stripe = (Z > 0.34) & (Z < 0.88) & (ax > 0.145) & (np.abs(Y) < 0.025)
        rgb[leg_stripe] = c_green_d

        # Iconic Golden-Yellow V-Chevron Chest Panel
        front_chest = (Y < -0.030) & (NY < -0.10) & (~is_head)
        v_top = 1.372 + 0.12 * ax
        v_bot = 1.115 + 0.72 * ax
        in_chev = front_chest & (Z >= v_bot) & (Z <= v_top) & (ax < 0.175) & (Z < 1.405)
        chev_trim = front_chest & (
            ((np.abs(Z - v_bot) < 0.0085) & (ax < 0.178))
            | ((np.abs(Z - v_top) < 0.0075) & (ax < 0.175))
        ) & (Z < 1.410)
        rgb[in_chev] = c_yellow
        rgb[in_chev & (ax < 0.0045)] = c_yellow_d
        rgb[chev_trim] = c_green_d

        # Matching yellow shoulder yoke wrapping onto upper back collar
        back_yoke = (Y >= -0.030) & (~is_head) & (Z > 1.290) & (Z < 1.395) & (ax < 0.165) & (Z > 1.295 + 0.30 * ax)
        rgb[back_yoke] = c_yellow * 0.92

        # Dark-green padded collar ring at neck base
        collar = (~is_head) & (Z >= 1.382) & (Z < 1.448) & (ax < 0.095)
        rgb[collar] = c_green_d

        # Belt, boot & gauntlet underpaint (zero seam bleed)
        belt_band = (Z >= 0.895) & (Z <= 0.995) & (~is_head)
        rgb[belt_band] = c_yellow_d
        rgb[Z < 0.345] = c_yellow * 0.85
        is_glove_zone = np.isin(FS, list(FS_HAND_L_ALL | FS_HAND_R_ALL)) | (np.isin(FS, [11, 12]) & (Z < 1.005))
        rgb[is_glove_zone] = c_yellow * 0.88

        # Fair stern skin on head & upper neck
        neck_skin = (Z >= 1.430) & (~is_head) & (ax < 0.088)
        rgb[is_head | neck_skin] = c_skin

        # Facial detail: furrowed dark-brown brows, stern cheek shadows, fierce sneering lips
        front_h = is_head & (Y < -0.045)
        _paint_comic_face_details(
            rgb, X, Y, Z, NY, FS, c_skin, c_lip, c_brow, front_h,
            dz=0.0, brow_arch=0.004, brow_thick=0.0048,
            cheek_tint=c_skin * 0.85 + c_skin_s * 0.15, lip_blend=0.68,
        )
        frown = front_h & (ax < 0.012) & (Z > 1.582) & (Z < 1.608) & (Y < -0.105)
        rgb[frown] = rgb[frown] * 0.70 + c_skin_s * 0.30
        jaw_sh = front_h & (Z > 1.445) & (Z < 1.505) & (ax > 0.032)
        rgb[jaw_sh] = rgb[jaw_sh] * 0.84 + c_skin_s * 0.16

        # Dark-brown hairline underpaint on scalp
        scalp = is_head & (((Z > 1.602) & (Y > -0.140)) | ((Z > 1.520) & (Y > -0.055)))
        rgb[scalp] = c_brow
        return rgb

    hero.paint_body_uv_texture("villain_doc_ock", paint_doc_ock, res=1024, roughness=0.74, metallic=0.0, coat=0.0, mobile_mat_type=0)
    hero.paint_eyeballs(sclera_hex="#f1f5f9", iris_hex="#334155", pupil_hex="#090c12")

    # 2. PBR Materials
    mat_yellow     = make_pbr_mat("DocOckYellow",     "#eab308", metallic=0.02, roughness=0.66, coat=0.0,  specular=0.24, mobile_mat_type=0)
    mat_yellow_d   = make_pbr_mat("DocOckYellowDark", "#ca9a06", metallic=0.04, roughness=0.68, coat=0.0,  specular=0.24, mobile_mat_type=0)
    mat_dark_sole  = make_pbr_mat("DocOckSole",       "#181c22", metallic=0.02, roughness=0.82, coat=0.0,  specular=0.18, mobile_mat_type=0)
    mat_brown_hair = make_pbr_mat("DocOckHair",       "#3b2314", metallic=0.0,  roughness=0.78, coat=0.0,  specular=0.20, mobile_mat_type=0)
    mat_goggle_rim = make_pbr_mat("DocOckGoggleRim",  "#28303b", metallic=0.88, roughness=0.24, coat=0.22, mobile_mat_type=1)
    mat_lens_glow  = make_pbr_mat("DocOckLens",       "#15803d", metallic=0.12, roughness=0.12, coat=0.55,
                                  emission_hex="#22c55e", emission_strength=1.7, mobile_mat_type=3)
    mat_titanium   = make_pbr_mat("DocOckTitanium",   "#b8c4d0", metallic=0.90, roughness=0.24, coat=0.22, mobile_mat_type=1)
    mat_harness    = make_pbr_mat("DocOckHarness",    "#475569", metallic=0.84, roughness=0.30, coat=0.15, mobile_mat_type=1)
    mat_dark_joint = make_pbr_mat("DocOckJoint",      "#202731", metallic=0.72, roughness=0.40, coat=0.08, mobile_mat_type=1)
    mat_actuator   = make_pbr_mat("DocOckActuator",   "#fb923c", metallic=0.0,  roughness=0.18, coat=0.0,
                                  emission_hex="#f97316", emission_strength=4.2, mobile_mat_type=3)

    # 3. Yellow Fitted Boots (top_z=0.35), Yellow Gauntlets, Armored Yellow Belt + Conformed Steel Harness Strap!
    hero.build_fitted_boots(
        "DocOckBoots",
        mat_yellow,
        top_z=0.35,
        cuff_flare=0.016,
        sole_mat=mat_dark_sole,
    )
    hero.extract_shell(
        "DocOckGauntlets",
        lambda rx, ry, rz, fs: (fs in FS_HAND_L_ALL) or (fs in FS_HAND_R_ALL) or ((fs in (11, 12)) and rz < 1.005),
        mat_yellow,
        offset=0.0045,
        thickness=0.0075,
        cuff_z_band=(0.955, 1.005),
        cuff_flare=0.015,
        smooth_iters=2,
    )
    hero.extract_shell(
        "DocOckBelt",
        lambda rx, ry, rz, fs: (fs in (18, 19)) and (0.898 <= rz <= 0.996),
        mat_yellow_d,
        offset=0.0075,
        thickness=0.011,
        smooth_iters=2,
    )
    # Conformed Metallic Titanium Harness Waist Clamp hugging cleanly strictly OUTSIDE the yellow belt (ZERO overlap smudge!)
    hero.extract_shell(
        "DocOckHarnessStrap",
        lambda rx, ry, rz, fs: (fs in (18, 19)) and (0.928 <= rz <= 0.968),
        mat_harness,
        offset=0.0235,
        thickness=0.0085,
        smooth_iters=2,
    )
    # Front steel harness clamp buckle locked straight onto pelvis/waist front!
    wb_pts = [
        v.co for vi, v in enumerate(hero.body.data.vertices)
        if (hero.vert_fs[vi] & {18, 19}) and (0.920 <= hero.rest_coords[vi].z <= 0.976)
        and abs(hero.rest_coords[vi].x) < 0.04 and hero.rest_coords[vi].y < -0.05
    ]
    bf_y = min((p.y for p in wb_pts), default=-0.12 * hs)
    bf_z = sum(p.z for p in wb_pts) / max(1, len(wb_pts)) if wb_pts else 0.948 * hs
    hero.attach_rigid_to_bone(
        add_faceted_box(
            "DocOckFrontBuckle",
            Vector((0.0, bf_y - 0.016 * hs, bf_z)),
            (0.068 * hs, 0.024 * hs, 0.058 * hs),
            None,
            mat_titanium,
            bevel=0.005 * hs,
        ),
        "pelvis",
    )

    # 4. Signature Sleek Rounded Dark-Brown Comic Bowl-Cut Hair (smooth continuous bowl bob — ZERO blocky crown horns!)
    build_sculpted_hair_shell(hero, "male_bowl_cut", mat_brown_hair)
    # Replace the spiky crown bangs of male_bowl_cut with a sleek rounded comic Otto bowl-cut dome & clean fringe!
    for o in list(hero.extra_objs):
        if o.name == "Hair_male_bowl_cut":
            hero.extra_objs.remove(o)
            bpy.data.objects.remove(o, do_unlink=True)
    hb = hero.get_head_bounds()
    hc = hb["center"]
    hw = hb["width"] * 0.5
    hd = hb["depth"] * 0.5
    hh = hb["height"]
    crown_z = hb["max_z"]
    front_y = hb["min_y"]
    brow_z = hb["eye_z"] + hh * 0.145  # strictly above the round goggles!

    bm_bowl = bmesh.new()
    u_b, v_b = 26, 10
    b_grid = []
    for iv in range(v_b + 1):
        tv = iv / float(v_b)
        row = []
        # Smooth spherical-ellipsoid bowl dome from crown pole (tv=0) down to crisp rounded bowl-cut rim (tv=1)!
        phi = tv * (math.pi * 0.54)
        for iu in range(u_b):
            ang = 2.0 * math.pi * iu / u_b  # 0 = +X, pi/2 = +Y (back), -pi/2 = -Y (front forehead!)
            ca, sa = math.cos(ang), math.sin(ang)
            # Front fringe stops cleanly ABOVE goggles (brow_z + 0.014*hh); sides & back dip lower over ears & nape!
            is_front = max(0.0, -sa)
            rim_z = (hb["eye_z"] - hh * 0.16) + is_front * (hh * 0.305)
            z_top = crown_z + hh * 0.075
            # Smooth rounded bowl profile curving slightly outward then tucking gently inward at rim!
            rad_env = math.sin(phi) ** 0.72 * (1.0 + 0.12 * math.sin(tv * math.pi))
            # Subtle comic hair-strand bevel waves strictly along lower bowl fringe
            fringe_w = 0.025 * math.sin(ang * 14.0) * (tv ** 1.8)
            rx = hw * (1.16 + 0.06 * (1.0 - is_front)) * rad_env * (1.0 + fringe_w)
            ry_back = hd * 1.16 * rad_env * (1.0 + fringe_w)
            ry_front = (hc.y - (front_y + hd * 0.10)) * 1.06 * rad_env
            py = hc.y + (sa * ry_back if sa >= 0 else sa * ry_front)
            px = ca * rx
            pz = z_top - (z_top - rim_z) * (1.0 - math.cos(phi)) / (1.0 - math.cos(math.pi * 0.54))
            row.append(bm_bowl.verts.new(Vector((px, py, pz))))
        b_grid.append(row)
    for iv in range(v_b):
        for iu in range(u_b):
            ni = (iu + 1) % u_b
            bm_bowl.faces.new((b_grid[iv][iu], b_grid[iv][ni], b_grid[iv + 1][ni], b_grid[iv + 1][iu]))
    # Cap crown pole smoothly
    crown_v = bm_bowl.verts.new(Vector((0.0, hc.y, crown_z + hh * 0.082)))
    for iu in range(u_b):
        ni = (iu + 1) % u_b
        bm_bowl.faces.new((b_grid[0][ni], b_grid[0][iu], crown_v))
    bowl_obj = _make_mesh_obj("DocOckBowlCut", bm_bowl, mat_brown_hair, smooth=True)
    sol_b = bowl_obj.modifiers.new("Solidify", 'SOLIDIFY')
    sol_b.thickness = 0.015 * hs
    sol_b.offset = -1.0  # solidify cleanly inward into hair cap!
    sol_b.use_rim = True
    sol_b.use_even_offset = False
    apply_modifiers(bowl_obj)
    set_smooth(bowl_obj)
    hero.attach_rigid_to_bone(bowl_obj, "head")

    # 5. Unmistakable Sculpted Round Metallic-Framed Green-Tinted Goggles (rigidly locked to 'head')
    eye_l = hb["eye_l"]
    eye_r = hb["eye_r"]
    eye_mid = (eye_l + eye_r) * 0.5
    g_y = hb["min_y"] + 0.017 * hs
    r_outer = 0.0272 * hs
    r_inner = 0.0205 * hs
    cup_depth = 0.026 * hs

    bm_rim = bmesh.new()
    bm_lens = bmesh.new()
    for sgn, ec in ((1.0, eye_l), (-1.0, eye_r)):
        yaw_wrap = math.radians(-sgn * 11.0)
        g_rot = Matrix.Rotation(yaw_wrap, 3, 'Z') @ Matrix.Rotation(math.radians(90.0), 3, 'X')
        cup_c = Vector((ec.x * 1.04, g_y + 0.004 * hs, ec.z - 0.0025 * hs))
        g_xf = Matrix.Translation(cup_c) @ g_rot.to_4x4()

        segs = 22
        prof = [
            (r_outer * 0.96, -cup_depth * 0.52),
            (r_outer * 1.06, -cup_depth * 0.30),
            (r_outer * 1.06,  cup_depth * 0.40),
            (r_outer * 0.94,  cup_depth * 0.54),
            (r_inner * 1.02,  cup_depth * 0.52),
            (r_inner * 0.98,  cup_depth * 0.24),
            (r_inner * 0.98, -cup_depth * 0.44),
        ]
        rings = []
        for rad_p, z_p in prof:
            ring = []
            for k in range(segs):
                a = 2.0 * math.pi * k / segs
                ring.append(bm_rim.verts.new(g_xf @ Vector((math.cos(a) * rad_p, math.sin(a) * rad_p, z_p))))
            rings.append(ring)
        for ri in range(len(rings)):
            ra = rings[ri]
            rb = rings[(ri + 1) % len(rings)]
            for k in range(segs):
                nk = (k + 1) % segs
                bm_rim.faces.new((ra[k], ra[nk], rb[nk], rb[k]))

        ret_l = bmesh.ops.create_uvsphere(bm_lens, u_segments=16, v_segments=10, radius=1.0)
        lens_xf = g_xf @ Matrix.Translation(Vector((0.0, 0.0, cup_depth * 0.26))) @ Matrix.Diagonal((r_inner * 1.02, r_inner * 1.02, 0.009 * hs, 1.0))
        bmesh.ops.transform(bm_lens, matrix=lens_xf, verts=ret_l["verts"])

        # Sturdy dark-chrome temple straps tucking cleanly into bowl-cut sides
        p_t0 = cup_c + Vector((sgn * r_outer * 0.92, 0.006 * hs, 0.0))
        p_t1 = Vector((sgn * (hb["width"] * 0.50 + 0.006 * hs), hb["eye_y"] + 0.022 * hs, ec.z + 0.001 * hs))
        p_t2 = Vector((sgn * (hb["width"] * 0.49), hb["center"].y + 0.015 * hs, ec.z + 0.003 * hs))
        _loft_tube(bm_rim, [p_t0, p_t1, p_t2], [0.0085 * hs, 0.0082 * hs, 0.0065 * hs], segs=8, aspect_x=0.55, aspect_y=1.25)

    nb_pts = [
        Vector((eye_r.x * 1.04 + r_outer * 0.85, g_y - 0.002 * hs, eye_mid.z - 0.001 * hs)),
        Vector((0.0, g_y - 0.010 * hs, eye_mid.z + 0.004 * hs)),
        Vector((eye_l.x * 1.04 - r_outer * 0.85, g_y - 0.002 * hs, eye_mid.z - 0.001 * hs)),
    ]
    _loft_tube(bm_rim, nb_pts, [0.0062 * hs, 0.0070 * hs, 0.0062 * hs], segs=8)

    hero.attach_rigid_to_bone(_make_mesh_obj("DocOckGoggleFrames", bm_rim, mat_goggle_rim, smooth=True), "head")
    hero.attach_rigid_to_bone(_make_mesh_obj("DocOckGoggleLenses", bm_lens, mat_lens_glow, smooth=True), "head")

    # 6. Dynamic Hoisted Megalomaniacal Pose (lifted ~0.23 units off NYC plinth by lower tentacles!)
    plinth_h = 0.068
    hover_lift = 0.23
    pose_angles = {
        "pelvis": ( 6,  12, -4),
        "spine":  ( 8,   8,  2),
        "chest":  ( 6,   4,  2),
        "neck":   (-8,  -8,  0),
        "head":   (-6, -14,  3),
    }
    ik_targets = {
        "leg.L": {
            "target": (0.19 * hs, -0.04 * hs, 0.22 * hs),
            "pole":   (0.28 * hs, -0.60 * hs, 0.56 * hs),
        },
        "leg.R": {
            "target": (-0.20 * hs,  0.14 * hs, 0.10 * hs),
            "pole":   (-0.28 * hs, -0.45 * hs, 0.48 * hs),
        },
        # Left clawed hand outstretched imperiously forward-outward gesturing maniacally!
        "arm.L": {
            "target": (0.48 * hs, -0.28 * hs, 1.24 * hs),
            "pole":   (0.64 * hs,  0.22 * hs, 1.08 * hs),
            "hand_euler": (-10.0, 0.0, -14.0),
        },
        # Right fist clenched powerfully tucked tighter & lower near his right rib/waist!
        "arm.R": {
            "target": (-0.28 * hs, -0.18 * hs, 0.96 * hs),
            "pole":   (-0.56 * hs,  0.24 * hs, 1.04 * hs),
            "hand_euler": (12.0, 0.0, 14.0),
        },
    }
    bones = hero.pose_and_finalize(
        pose_angles=pose_angles,
        target_scale=0.88,
        floor_z=plinth_h + hover_lift,
        pelvis_offset=(0.0, 0.0, -0.04 * hs),
        ik_targets=ik_targets,
        level_feet={"L": -18.0, "R": -24.0},
        hand_twists={"L": -18.0, "R": 24.0},
    )

    # 7. Flush-Seated Sculpted Steel Dorsal Spine-Mount Pack (strictly torso vertices — ZERO air gap!)
    sp_h = bones["spine"]["head"]
    sp_t = bones["spine"]["tail"]
    ch_t = bones["chest"]["tail"]
    sp_mid = sp_h.lerp(sp_t, 0.55)

    back_pts = [
        v.co for vi, v in enumerate(hero.body.data.vertices)
        if (hero.vert_fs[vi] & {1, 18, 19})
        and (sp_h.z - 0.03 < v.co.z < ch_t.z - 0.06)
        and (abs(v.co.x - sp_mid.x) < 0.11)
        and (v.co.y > sp_mid.y + 0.02)
    ]
    back_y = max((p.y for p in back_pts), default=sp_mid.y + 0.088)
    back_x = sum(p.x for p in back_pts) / max(1, len(back_pts)) if back_pts else sp_mid.x

    # Dorsal Armored Spine-Mount Pack embedded snugly into his back (ZERO side-view gap!)
    pack_c = Vector((back_x, back_y - 0.004, sp_t.z + 0.022))
    hero.add_post_prop(add_faceted_box(
        "DocOckDorsalPack",
        pack_c,
        (0.185, 0.084, 0.220),
        rot_deg(10, 0, 10),
        mat_harness,
        bevel=0.012,
    ))
    hero.add_post_prop(add_faceted_cylinder(
        "DocOckSpineCore",
        pack_c + Vector((0.0, 0.032, 0.005)),
        0.034, 0.030, 0.200,
        rot_deg(10, 0, 0),
        mat_titanium,
        segs=12,
        bevel=0.004,
    ))

    # 8. THE 4 ARTICULATED TITANIUM TENTACLES (thick industrial steel, smooth single-arch spider-legs!)
    sock_UL = pack_c + Vector(( 0.066, 0.022,  0.058))
    sock_UR = pack_c + Vector((-0.066, 0.022,  0.058))
    sock_LL = pack_c + Vector(( 0.062, 0.022, -0.056))
    sock_LR = pack_c + Vector((-0.062, 0.022, -0.056))

    for sname, sp_pos, s_dir in (
        ("UL", sock_UL, Vector(( 0.45, 0.55,  0.65))),
        ("UR", sock_UR, Vector((-0.45, 0.55,  0.65))),
        ("LL", sock_LL, Vector(( 0.55, 0.50, -0.45))),
        ("LR", sock_LR, Vector((-0.55, 0.50, -0.45))),
    ):
        s_rot = s_dir.normalized().to_track_quat('Z', 'Y').to_matrix()
        hero.add_post_prop(add_faceted_cylinder(
            f"DocOckSocket_{sname}",
            sp_pos + s_dir.normalized() * 0.014,
            0.048, 0.042, 0.050,
            s_rot,
            mat_dark_joint,
            segs=12,
            bevel=0.005,
        ))

    # 2 Lower Support Tentacles: single powerful sweeping spider-leg arches gripping firmly into NYC street!
    claw_land_L = Vector(( 0.255, -0.110, plinth_h + 0.145))
    claw_land_R = Vector((-0.255,  0.095, plinth_h + 0.145))

    pts_LL = [
        sock_LL,
        sock_LL + Vector(( 0.16,  0.14, -0.04)),
        Vector(( 0.36,  0.10,  0.54)),
        Vector(( 0.32, -0.06,  0.32)),
        claw_land_L,
    ]
    pts_LR = [
        sock_LR,
        sock_LR + Vector((-0.16,  0.14, -0.04)),
        Vector((-0.36,  0.18,  0.52)),
        Vector((-0.32,  0.14,  0.31)),
        claw_land_R,
    ]

    # 2 Upper Attack Tentacles: arch high over his shoulders & curl menacingly forward framing head & chest cleanly in all views!
    pts_UL = [
        sock_UL,
        sock_UL + Vector(( 0.13,  0.14,  0.15)),
        Vector(( 0.37,  0.18,  1.54)),
        Vector(( 0.45, -0.04,  1.68)),
        Vector(( 0.38, -0.24,  1.58)),
        Vector(( 0.34, -0.32,  1.54)),
    ]
    pts_UR = [
        sock_UR,
        sock_UR + Vector((-0.13,  0.14,  0.16)),
        Vector((-0.35,  0.16,  1.58)),
        Vector((-0.40, -0.06,  1.72)),
        Vector((-0.30, -0.28,  1.62)),
        Vector((-0.21, -0.37,  1.52)),
    ]

    for tname, tpts, r0, r1, nr, sp_deg, c_sc in (
        ("Tentacle_LL", pts_LL, 0.041, 0.029, 15, 44.0, 1.06),
        ("Tentacle_LR", pts_LR, 0.041, 0.029, 15, 44.0, 1.06),
        ("Tentacle_UL", pts_UL, 0.039, 0.027, 17, 36.0, 1.00),
        ("Tentacle_UR", pts_UR, 0.039, 0.027, 17, 34.0, 1.00),
    ):
        for part in _build_doc_ock_tentacle(
            tname, tpts, r0, r1, mat_titanium, mat_dark_joint, mat_actuator,
            n_rings=nr, claw_spread_deg=sp_deg, claw_scale=c_sc,
        ):
            hero.add_post_prop(part)

    # 9. Fractured Concrete NYC Street Plinth (radius <= 0.43, centered at (0,0)!)
    mat_asphalt  = make_pbr_mat("DocOckAsphalt",  "#2c313a", metallic=0.0,  roughness=0.86, coat=0.0, specular=0.16, mobile_mat_type=0)
    mat_concrete = make_pbr_mat("DocOckConcrete", "#5a626e", metallic=0.0,  roughness=0.84, coat=0.0, specular=0.18, mobile_mat_type=0)
    mat_manhole  = make_pbr_mat("DocOckManhole",  "#3b424d", metallic=0.65, roughness=0.46, coat=0.0, mobile_mat_type=1)
    mat_roadline = make_pbr_mat("DocOckRoadLine", "#d9a514", metallic=0.0,  roughness=0.78, coat=0.0, specular=0.18, mobile_mat_type=0)

    hero.add_post_prop(add_faceted_cylinder(
        "DocOckStreetPlinth",
        Vector((0.0, 0.0, plinth_h * 0.5)),
        0.412, 0.398, plinth_h,
        None, mat_asphalt, segs=24, bevel=0.008, smooth=False,
    ))
    hero.add_post_prop(add_faceted_cylinder(
        "DocOckManhole",
        Vector((-0.02, -0.08, plinth_h + 0.004)),
        0.105, 0.102, 0.018,
        None, mat_manhole, segs=16, bevel=0.002, smooth=False,
    ))
    for off_s in (-0.022, 0.022):
        hero.add_post_prop(add_faceted_box(
            f"DocOckRoadStripe_{off_s:+.3f}",
            Vector((0.03 + off_s, 0.14, plinth_h + 0.0025)),
            (0.018, 0.40, 0.017),
            rot_deg(0, 0, 28),
            mat_roadline,
            bevel=0.001,
        ))
    for impact_lbl, imp_xy in (("L", Vector((0.255, -0.110, 0.0))), ("R", Vector((-0.255, 0.095, 0.0)))):
        for k in range(5):
            ang = k * (2.0 * math.pi / 5.0) + (0.3 if impact_lbl == "L" else 0.9)
            dist = 0.068 + 0.016 * (k % 2)
            cx = imp_xy.x + math.cos(ang) * dist
            cy = imp_xy.y + math.sin(ang) * dist
            r_xy = math.hypot(cx, cy)
            if r_xy > 0.365:
                cx *= 0.365 / r_xy
                cy *= 0.365 / r_xy
            tilt = 22.0 + (k % 3) * 10.0
            slab_rot = Matrix.Rotation(ang, 3, 'Z') @ Matrix.Rotation(math.radians(-tilt), 3, 'Y')
            hero.add_post_prop(add_faceted_box(
                f"DocOckCrackSlab_{impact_lbl}_{k}",
                Vector((cx, cy, plinth_h + 0.016 + 0.008 * (k % 2))),
                (0.072, 0.056, 0.028),
                slab_rot,
                mat_concrete,
                bevel=0.004,
            ))

    ground_scene_objects(hero.all_objs, 0.0)
    _log_export_stats("villain_doc_ock", hero.all_objs)
    export_hero_dual("villain_doc_ock", hero.all_objs, models_dir, mobile_dir, mobile_target_tris=1850)
    if audit_dir:
        render_hero_verification_sheet(
            "villain_doc_ock",
            os.path.join(models_dir, "villain_doc_ock.glb"),
            os.path.join(audit_dir, "villain_doc_ock_sheet.png"),
            os.path.join(models_dir, "clix_base.glb"),
        )


# ===========================================================================
# 2. VILLAIN MYSTIQUE — Cobalt-Blue Shapeshifter Assassin (female_agile)
# ===========================================================================

def _build_mini_skull(name, center, scale, rot_mat, mat_bone, mat_socket):
    """Build ONE unmistakable miniature bone-white sculpted human skull with recessed dark eye sockets,
    prominent cheekbones, nasal triangle & sculpted upper teeth jaw facing local -Y!"""
    bm_bone = bmesh.new()
    bm_sock = bmesh.new()

    # Rounded cranium dome
    ret_c = bmesh.ops.create_uvsphere(bm_bone, u_segments=12, v_segments=9, radius=1.0)
    bmesh.ops.transform(
        bm_bone,
        matrix=Matrix.Translation(Vector((0.0, 0.06, 0.24)) * scale) @ Matrix.Diagonal((0.92 * scale, 1.00 * scale, 0.94 * scale, 1.0)),
        verts=ret_c["verts"],
    )
    # Cheekbones / maxilla flaring cleanly beneath eye sockets
    ret_m = bmesh.ops.create_uvsphere(bm_bone, u_segments=10, v_segments=8, radius=1.0)
    bmesh.ops.transform(
        bm_bone,
        matrix=Matrix.Translation(Vector((0.0, -0.28, -0.24)) * scale) @ Matrix.Diagonal((0.84 * scale, 0.68 * scale, 0.56 * scale, 1.0)),
        verts=ret_m["verts"],
    )
    # Tapered skull jaw / maxilla teeth block
    ret_j = bmesh.ops.create_cube(bm_bone, size=1.0)
    bmesh.ops.transform(
        bm_bone,
        matrix=Matrix.Translation(Vector((0.0, -0.34, -0.68)) * scale) @ Matrix.Diagonal((0.82 * scale, 0.68 * scale, 0.56 * scale, 1.0)),
        verts=ret_j["verts"],
    )

    # Bold recessed dark eye sockets (seated proud enough at -0.82 so they read razor-sharp at miniature scale!)
    for sgn in (-1.0, 1.0):
        ret_e = bmesh.ops.create_uvsphere(bm_sock, u_segments=10, v_segments=7, radius=1.0)
        bmesh.ops.transform(
            bm_sock,
            matrix=Matrix.Translation(Vector((sgn * 0.36, -0.78, -0.02)) * scale) @ Matrix.Diagonal((0.32 * scale, 0.26 * scale, 0.30 * scale, 1.0)),
            verts=ret_e["verts"],
        )
    # Crisp dark nasal triangle cavity
    ret_n = bmesh.ops.create_cone(bm_sock, cap_ends=True, cap_tris=False, segments=6, radius1=0.18 * scale, radius2=0.04 * scale, depth=0.34 * scale)
    bmesh.ops.transform(
        bm_sock,
        matrix=Matrix.Translation(Vector((0.0, -0.86, -0.36)) * scale) @ Matrix.Rotation(math.radians(14.0), 4, 'X'),
        verts=ret_n["verts"],
    )
    # Subtle dark horizontal mouth/teeth slit groove across lower jaw so it reads 100% as a skull!
    ret_t = bmesh.ops.create_cube(bm_sock, size=1.0)
    bmesh.ops.transform(
        bm_sock,
        matrix=Matrix.Translation(Vector((0.0, -0.66, -0.72)) * scale) @ Matrix.Diagonal((0.62 * scale, 0.14 * scale, 0.14 * scale, 1.0)),
        verts=ret_t["verts"],
    )

    xf = Matrix.Translation(center) @ rot_mat.to_4x4()
    bmesh.ops.transform(bm_bone, matrix=xf, verts=bm_bone.verts)
    bmesh.ops.transform(bm_sock, matrix=xf, verts=bm_sock.verts)

    o_bone = _make_mesh_obj(f"{name}_Bone", bm_bone, mat_bone, smooth=True)
    o_sock = _make_mesh_obj(f"{name}_Sockets", bm_sock, mat_socket, smooth=True)
    return [o_bone, o_sock]


def _build_mystique_loin_panel(name, waist_pts, length, bot_width, sweep_vec, side_sway, body_objs, mat, is_front=True):
    """Build ONE graceful silky flowing white cloth loin-panel draped closely down past her thighs
    (hugging her stride smoothly instead of sticking out like a diagonal plank!) with wide open side slits."""
    u_segs = 14
    v_segs = 16
    bm = bmesh.new()

    w_left, w_mid, w_right = waist_pts
    top_w = (w_left - w_right).length
    span_dir = (w_left - w_right).normalized()
    out_dir = sweep_vec.normalized()

    grid = []
    for iv in range(v_segs + 1):
        tv = iv / float(v_segs)
        hw = (top_w * 0.5) * (1.0 - tv * 0.85) + (bot_width * 0.5) * (tv ** 0.82)
        z_drop = -length * (tv ** 0.98)
        # Silky close drape hugging thigh/stride organically (0.012 at waist -> gentle 0.048 flare at hem!)
        out_curve = 0.012 + (0.036 if is_front else 0.056) * (tv ** 1.25) + 0.014 * math.sin(tv * math.pi)
        sway = side_sway * (tv ** 1.35)
        row = []
        for iu in range(u_segs + 1):
            tu = (iu / float(u_segs)) * 2.0 - 1.0
            hip_wrap = -0.022 * (tu * tu) * ((1.0 - tv) ** 1.5)
            pleat = (0.5 + 0.5 * math.cos(tu * math.pi * 2.5 + tv * 0.9)) * 0.014 * (tv ** 0.85)
            hem_dip = -0.026 * (1.0 - tu * tu) * (tv ** 1.8)
            p = (
                w_mid
                + span_dir * (tu * hw + sway)
                + out_dir * (out_curve + hip_wrap + pleat)
                + Vector((0.0, 0.0, z_drop + hem_dip))
            )
            row.append(bm.verts.new(p))
        grid.append(row)

    for iv in range(v_segs):
        for iu in range(u_segs):
            bm.faces.new((grid[iv][iu], grid[iv][iu + 1], grid[iv + 1][iu + 1], grid[iv + 1][iu]))

    obj = _make_mesh_obj(name, bm, mat, smooth=True)
    if body_objs:
        enforce_body_clearance(
            obj,
            body_objs,
            min_gap=0.015,
            push_bias=out_dir + Vector((0.0, 0.0, 0.04)),
            smooth_iters=7,
            pin_top_z=w_mid.z - 0.012,
        )
    sol = obj.modifiers.new("Solidify", 'SOLIDIFY')
    sol.thickness = 0.0085
    sol.offset = 1.0
    sol.use_rim = True
    sol.use_even_offset = False
    apply_modifiers(obj)
    set_smooth(obj)
    return obj


def _build_mystique_crimson_hair(hero, mat_hair):
    """Build Mystique's signature sleek, aristocratic swept-back crimson comic hair:
    smoothly rounded natural crown (ZERO squared-off corners!), silky swept-back side waves
    curving gracefully behind her ears, and a lush tapered shoulder-length crimson wave curtain
    covering the back of her skull seamlessly."""
    hb = hero.get_head_bounds()
    hc = hb["center"]
    hw = hb["width"] * 0.5
    hd = hb["depth"] * 0.5
    hh = hb["height"]
    crown_z = hb["max_z"]
    front_y = hb["min_y"]
    back_y  = hb["max_y"]
    dz = hero.z_shift_head

    # 1. Snug rounded crown scalp shell hugging the skull naturally (thinner at back so wave curtain overlays smoothly!)
    hero.extract_shell(
        "MystiqueHairCap",
        lambda rx, ry, rz, fs: (fs in FS_HEAD_ALL) and (
            ((rz - dz) > 1.610 and ry > -0.106)
            or ((rz - dz) > 1.548 and ry > -0.036)
            or ((rz - dz) > 1.490 and ry > 0.008)
        ),
        mat_hair,
        offset=0.0045,
        thickness=0.010,
        smooth_iters=4,
    )

    bm = bmesh.new()

    # 2. Single C2-Continuous Swept-Back Crimson Mane Sheet (NO piecewise corner kink, ZERO boxy U-frame!)
    #    Curves smoothly over the rounded crown, tucks gracefully behind her ears, and cascades softly to her upper shoulders!
    u_s, v_s = 24, 18
    grid = []
    for iv in range(v_s + 1):
        tv = iv / float(v_s)
        row = []
        # Smooth continuous arch from forehead hairline (tv=0) -> rounded crown crest (tv~0.20) -> shoulder wave hem (tv=1)!
        z_crest = hh * 0.095 * math.sin(min(1.0, tv * 2.2) * math.pi) * ((1.0 - tv) ** 0.7)
        z_h = (crown_z - hh * 0.04) + z_crest - (hh * 1.18) * (tv ** 1.18)

        # Sweeps cleanly BACKWARD behind the temples & ears (stays strictly behind HairCap at back of skull!)
        y_sweep = (front_y + hd * 0.44) + hd * (1.28 * (tv ** 0.72) + 0.52 * (tv ** 1.55)) + hd * 0.08 * math.sin(tv * math.pi * 1.6)

        # Smooth rounded feminine silhouette: narrow rounded forehead hairline -> soft curve over ears -> softly flaring feathered tips!
        rad_x = hw * (0.72 + 0.36 * math.sin(min(1.0, tv * 1.25) * math.pi * 0.5) + 0.24 * (tv ** 1.35))
        # Keep front lateral wrap tucked gracefully behind ears (narrower in mid-height so it NEVER forms vertical side blocks!)
        arc_span = 0.96 + 0.28 * (tv ** 0.85) - 0.10 * math.sin(tv * math.pi)
        x_sway = hw * 0.16 * (tv ** 1.45)

        for iu in range(u_s + 1):
            tu = (iu / float(u_s)) * 2.0 - 1.0  # -1..+1
            tu2 = tu * tu
            ang = tu * arc_span
            # Natural oval/dome curvature across crown so upper corners are 100% ROUNDED, never square!
            dome_drop = -hh * 0.22 * (tu2 ** 1.15) * ((1.0 - tv) ** 0.95)
            # Iconic subtle asymmetric swept-back comic wave crest off right temple -> left crown
            comic_wave = hh * 0.030 * math.exp(-((tu - 0.22) / 0.48) ** 2) * math.sin(min(1.0, tv * 2.8) * math.pi)
            # Soft sculpted silky wave grooves running organically along flow direction
            wave = hw * 0.075 * math.sin(tu * math.pi * 5.0 + tv * 2.4) * (0.14 + 0.86 * tv)
            # Tapered feathered comic V-point hem curving gracefully onto upper shoulders
            hem_taper = -hh * 0.18 * (1.0 - tu2) * (tv ** 1.65)
            # Pull side edges smoothly BACKWARD (+Y) near temples so face stays open & aristocratic!
            temple_sweep_y = hd * 0.28 * (tu2 ** 1.3) * math.sin(tv * math.pi)

            tuck = 0.90 + 0.10 * min(1.0, tv * 4.0)
            px = math.sin(ang) * rad_x * tuck + x_sway
            py = hc.y + math.cos(ang) * hd * (0.36 + 0.54 * tv) * tuck + (y_sweep - (hc.y + hd * 0.36)) + temple_sweep_y + wave
            row.append(bm.verts.new(Vector((px, py, z_h + dome_drop + comic_wave + hem_taper))))
        grid.append(row)

    for iv in range(v_s):
        for iu in range(u_s):
            bm.faces.new((grid[iv][iu], grid[iv][iu + 1], grid[iv + 1][iu + 1], grid[iv + 1][iu]))

    # 3. Sleek tapered temple wisps hugging close over the tops of her ears & flowing softly back into the mane!
    for sgn in (-1.0, 1.0):
        w_mult = 1.05 if sgn > 0 else 0.95
        p0 = Vector((sgn * hw * 0.42, front_y + hd * 0.48, crown_z - hh * 0.09))
        p1 = Vector((sgn * hw * 0.86, front_y + hd * 0.68, crown_z - hh * 0.22))
        p2 = Vector((sgn * hw * 0.98, hc.y + hd * 0.58, hc.z - hh * 0.12))
        p3 = Vector((sgn * hw * 1.06, back_y + hd * 0.42, hb["min_z"] - hh * 0.14))
        pts = _catmull_rom([p0, p1, p2, p3], samples_per_seg=4)
        n = len(pts)
        rads = [
            hw * 0.088 * w_mult * (0.45 + 0.58 * math.sin((i / float(n - 1)) * math.pi * 0.85))
            for i in range(n)
        ]
        rads[0] *= 0.45
        rads[-1] *= 0.25
        _loft_tube(bm, pts, rads, segs=8, aspect_x=0.50, aspect_y=1.12, up_hint=Vector((0.0, 1.0, 0.0)))

    obj = _make_mesh_obj("MystiqueSweptHair", bm, mat_hair, smooth=True)
    sol = obj.modifiers.new("Solidify", 'SOLIDIFY')
    sol.thickness = 0.017 * hero.total_scale
    sol.offset = 0.0
    sol.use_rim = True
    sol.use_even_offset = False
    apply_modifiers(obj)
    set_smooth(obj)
    hero.attach_rigid_to_bone(obj, "head")
    return obj


def _build_mystique_halter_straps(hero, mat_cloth):
    """Build ONE silky-smooth, continuous white halter neck-strap ribbon hugging Mystique's exact
    upper chest, collarbones & back of neck (via BVHTree surface snapping + copied Bone-Heat weights
    so it deforms seamlessly with chest/neck — ZERO jagged quad strap spikes front OR back!)."""
    from mathutils.bvhtree import BVHTree

    hs = hero.total_scale
    bm_body = bmesh.new()
    bm_body.from_mesh(hero.body.data)
    bm_body.verts.ensure_lookup_table()
    bm_body.faces.ensure_lookup_table()
    bvh = BVHTree.FromBMesh(bm_body)

    # Exact measured anatomical halter path from R bust crest -> collar -> around neck -> L bust crest!
    raw_ctrl = [
        Vector((-0.064 * hs, -0.140 * hs, 1.215 * hs)),  # embedded cleanly inside smooth bodice bust crest R
        Vector((-0.058 * hs, -0.115 * hs, 1.268 * hs)),  # upper chest R
        Vector((-0.052 * hs, -0.072 * hs, 1.335 * hs)),  # inner collarbone R
        Vector((-0.048 * hs, -0.015 * hs, 1.384 * hs)),  # right side of neck base
        Vector((-0.032 * hs,  0.036 * hs, 1.392 * hs)),  # back-right neck collar
        Vector(( 0.000 * hs,  0.048 * hs, 1.388 * hs)),  # center back neck halter loop
        Vector(( 0.032 * hs,  0.036 * hs, 1.392 * hs)),  # back-left neck collar
        Vector(( 0.048 * hs, -0.015 * hs, 1.384 * hs)),  # left side of neck base
        Vector(( 0.052 * hs, -0.072 * hs, 1.335 * hs)),  # inner collarbone L
        Vector(( 0.058 * hs, -0.115 * hs, 1.268 * hs)),  # upper chest L
        Vector(( 0.064 * hs, -0.140 * hs, 1.215 * hs)),  # embedded cleanly inside smooth bodice bust crest L
    ]
    curve_pts = _catmull_rom(raw_ctrl, samples_per_seg=4)

    # Snap every ribbon centerline point cleanly onto hero.body's true outward surface (+5mm clearance!)
    snapped = []
    surf_norms = []
    for p in curve_pts:
        loc, norm, _, _ = bvh.find_nearest(p)
        if loc is not None and norm is not None:
            n_dir = norm.normalized()
            snapped.append(loc + n_dir * (0.0052 * hs))
            surf_norms.append(n_dir)
        else:
            snapped.append(p)
            surf_norms.append(Vector((0.0, -1.0, 0.0)))

    # Smooth snapped centerline slightly for haute-couture drape
    for _ in range(2):
        sm = [snapped[0]]
        for i in range(1, len(snapped) - 1):
            sm.append(snapped[i] * 0.50 + (snapped[i - 1] + snapped[i + 1]) * 0.25)
        sm.append(snapped[-1])
        # Re-snap after smoothing so it never dips inside skin
        for i in range(len(sm)):
            loc, norm, _, _ = bvh.find_nearest(sm[i])
            if loc is not None and norm is not None:
                sm[i] = loc + norm.normalized() * (0.0052 * hs)
                surf_norms[i] = norm.normalized()
        snapped = sm

    # Extrude sleek flattened oval-beveled white cloth halter strap ribbon along snapped surface normals!
    bm = bmesh.new()
    n_pts = len(snapped)
    rings = []
    segs = 8
    for i, (pt, n_out) in enumerate(zip(snapped, surf_norms)):
        t_dir = (snapped[min(n_pts - 1, i + 1)] - snapped[max(0, i - 1)]).normalized()
        lat = n_out.cross(t_dir)
        if lat.length < 1e-4:
            lat = Vector((1.0, 0.0, 0.0))
        lat.normalize()
        # Slightly wider where straps anchor into bust (ends) & sleek uniform 2.0cm band over collar/neck
        u = i / float(max(1, n_pts - 1))
        end_flare = 1.0 + 0.35 * (max(0.0, 1.0 - min(u, 1.0 - u) / 0.16) ** 1.4)
        half_w = 0.0115 * hs * end_flare
        half_t = 0.0044 * hs
        ring = []
        for k in range(segs):
            a = 2.0 * math.pi * k / segs
            # Flattened pill cross-section hugging surface
            off = lat * (math.cos(a) * half_w) + n_out * (math.sin(a) * half_t)
            ring.append(bm.verts.new(pt + off))
        rings.append(ring)

    for ri in range(len(rings) - 1):
        ra, rb = rings[ri], rings[ri + 1]
        for k in range(segs):
            nk = (k + 1) % segs
            bm.faces.new((ra[k], ra[nk], rb[nk], rb[k]))
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])

    obj = _make_mesh_obj("MystiqueHalterStraps", bm, mat_cloth, smooth=True)

    # Copy exact Bone-Heat vertex group weights from nearest body vertices so straps deform cleanly w/ chest & neck!
    body_vgs = {vg.index: vg.name for vg in hero.body.vertex_groups}
    for vg_name in body_vgs.values():
        obj.vertex_groups.new(name=vg_name)
    for vi, v in enumerate(obj.data.vertices):
        loc, _, f_idx, _ = bvh.find_nearest(v.co)
        if f_idx is not None:
            face = bm_body.faces[f_idx]
            nearest_bv = min(face.verts, key=lambda bv: (bv.co - v.co).length)
            src_v = hero.body.data.vertices[nearest_bv.index]
            for g in src_v.groups:
                if g.weight > 1e-4:
                    obj.vertex_groups[body_vgs[g.group]].add([vi], g.weight, 'REPLACE')
        else:
            obj.vertex_groups["chest"].add([vi], 1.0, 'REPLACE')

    bm_body.free()
    mod = obj.modifiers.new("Armature", 'ARMATURE')
    mod.object = hero.arm
    mod.use_deform_preserve_volume = True
    hero.extra_objs.append(obj)
    return obj


def build_villain_mystique(models_dir, mobile_dir, audit_dir=None):
    hero = StudioHero(
        archetype="female_agile",
        height_mult=0.99,
        hand_styles={"L": "open", "R": "grip"},
        expression={"brow": 0.5},
    )
    hs = hero.total_scale
    dz = hero.z_shift_head  # -0.0435 for female!

    # 1. Crisp 1024x1024 UV-painted Smooth Matte Cobalt-Blue Skin + Sleek White Halter Bodice Underpaint + Fierce Face
    c_blue     = hex_rgb01("#2563c2")
    c_blue_hi  = hex_rgb01("#3b82e0")
    c_blue_sh  = hex_rgb01("#173e85")
    c_white    = hex_rgb01("#f1f5f9")
    c_brow     = hex_rgb01("#0b1d45")
    c_lash     = hex_rgb01("#081330")
    c_lip      = hex_rgb01("#a81038")
    c_hair_u   = hex_rgb01("#991b1b")

    def _mystique_bodice_mask(rx, ry, rz, shrink_top=0.0):
        """Silky smooth sweetheart-top strapless/halter bodice (ZERO jagged diagonal shoulder strap quads!)."""
        ax = np.abs(rx) if isinstance(rx, np.ndarray) else abs(rx)
        is_front = (ry < -0.015) if isinstance(ry, np.ndarray) else (ry < -0.015)
        # Gentle sweetheart bust curve in front, smooth lowered straight cut across upper back (1.196,
        # tapering gently near armpits so raised right clavicle never yanks the back into a sharp slant!)
        if isinstance(rx, np.ndarray):
            bust_arch = 0.022 * np.exp(-(((ax - 0.068) / 0.052) ** 2))
            front_z = 1.224 + bust_arch - 0.018 * np.clip((ax - 0.105) / 0.06, 0.0, 1.0)
            back_z  = 1.196 - 0.016 * np.clip((ax - 0.085) / 0.08, 0.0, 1.0)
            top_z = np.where(is_front, front_z, back_z) - shrink_top
        else:
            bust_arch = 0.022 * math.exp(-(((ax - 0.068) / 0.052) ** 2))
            front_z = 1.224 + bust_arch - 0.018 * max(0.0, min(1.0, (ax - 0.105) / 0.06))
            back_z  = 1.196 - 0.016 * max(0.0, min(1.0, (ax - 0.085) / 0.08))
            top_z = (front_z if is_front else back_z) - shrink_top
        return (rz >= 0.855) & (rz <= top_z) & (ax <= 0.162)

    def paint_mystique(X, Y, Z, NY, FS):
        rgb = np.empty(X.shape + (3,), dtype=np.float32)
        rgb[:] = c_blue

        is_head = np.isin(FS, list(FS_HEAD_ALL))
        ax = np.abs(X)

        hi_mask = (NY < -0.35) & (~is_head)
        sh_mask = (NY > 0.25) & (~is_head)
        rgb[hi_mask] = c_blue * 0.78 + c_blue_hi * 0.22
        rgb[sh_mask] = c_blue * 0.78 + c_blue_sh * 0.22

        # Smooth white bodice underpaint tucked 10mm INSIDE the 3D sweetheart shell rim (ZERO jagged rim bleed!)
        is_torso = np.isin(FS, [1, 19, 18])
        bodice = is_torso & _mystique_bodice_mask(X, Y, Z, shrink_top=0.011)
        # High-cut modest white brief underpaint directly under front/back loin panels (preserving bare cobalt hips!)
        briefs = (FS == 18) & (Z < 0.865) & (Z > 0.750) & (ax < 0.078 + 0.26 * np.clip(Z - 0.750, 0.0, 0.12))
        rgb[bodice | briefs] = c_white

        # Matching white underpaint under opera gloves & seamless thigh-high boots
        is_glove = np.isin(FS, list(FS_HAND_L_ALL | FS_HAND_R_ALL)) | np.isin(FS, [11, 12]) | (np.isin(FS, [20, 21]) & (Z < 1.150))
        rgb[is_glove] = c_white * 0.94
        is_boot = (Z < 0.568) & np.isin(FS, [13, 14, 15, 16, 23, 24])
        rgb[is_boot] = c_white * 0.94

        # Fierce Mystique face: dark-blue brows, dark eyeliner, cerulean cheek glow & DEEP CRIMSON LIPS!
        front_h = is_head & (Y < -0.045)
        _paint_comic_face_details(
            rgb, X, Y, Z, NY, FS, c_blue, c_lip, c_brow, front_h,
            dz=dz, brow_arch=0.011, brow_thick=0.0036,
            eyeliner_col=c_lash, cheek_tint=c_blue_hi, lip_blend=0.88,
        )
        Zf = Z - dz
        scalp = is_head & (((Zf > 1.610) & (Y > -0.106)) | ((Zf > 1.548) & (Y > -0.036)))
        rgb[scalp] = c_hair_u
        return rgb

    hero.paint_body_uv_texture("villain_mystique", paint_mystique, res=1024, roughness=0.74, metallic=0.0, coat=0.0, mobile_mat_type=0)
    hero.paint_eyeballs(glow_hex="#facc15", glow_strength=2.2)

    # 2. PBR Materials
    mat_white_cloth = make_pbr_mat("MystiqueWhite",    "#f1f5f9", metallic=0.0,  roughness=0.72, coat=0.0, sheen=0.15, specular=0.22, mobile_mat_type=0)
    mat_white_boot  = make_pbr_mat("MystiqueBoots",    "#eef2f6", metallic=0.02, roughness=0.62, coat=0.0, specular=0.26, mobile_mat_type=0)
    mat_dark_sole   = make_pbr_mat("MystiqueSole",     "#151820", metallic=0.02, roughness=0.82, coat=0.0, specular=0.18, mobile_mat_type=0)
    mat_crimson     = make_pbr_mat("MystiqueHair",     "#b91c1c", metallic=0.0,  roughness=0.72, coat=0.0, specular=0.22, mobile_mat_type=0)
    mat_bone        = make_pbr_mat("MystiqueSkull",    "#f1f5f9", metallic=0.0,  roughness=0.66, coat=0.0, specular=0.22, mobile_mat_type=0)
    mat_socket      = make_pbr_mat("MystiqueSocket",   "#141b28", metallic=0.0,  roughness=0.86, coat=0.0, specular=0.12, mobile_mat_type=0)
    mat_chain       = make_pbr_mat("MystiqueChain",    "#334155", metallic=0.82, roughness=0.32, coat=0.10, mobile_mat_type=1)
    mat_gunmetal    = make_pbr_mat("MystiqueGunmetal", "#2e3745", metallic=0.82, roughness=0.32, coat=0.12, mobile_mat_type=1)
    mat_gun_grip    = make_pbr_mat("MystiqueGunGrip",  "#161b24", metallic=0.04, roughness=0.76, coat=0.0,  mobile_mat_type=0)
    mat_optic       = make_pbr_mat("MystiqueOptic",    "#ef4444", metallic=0.0,  roughness=0.15, coat=0.0,
                                   emission_hex="#f87171", emission_strength=3.2, mobile_mat_type=3)

    # 3. Smooth Sweetheart White Bodice + Continuous Curved White Halter Neck Straps + Opera Gloves + Thigh Boots
    hero.extract_shell(
        "MystiqueBodice",
        lambda rx, ry, rz, fs: (fs in (1, 19, 18)) and bool(_mystique_bodice_mask(rx, ry, rz)),
        mat_white_cloth,
        offset=0.0040,
        thickness=0.0065,
        smooth_iters=3,
        subsurf=1,
    )
    _build_mystique_halter_straps(hero, mat_white_cloth)
    hero.extract_shell(
        "MystiqueOperaGloves",
        lambda rx, ry, rz, fs: (fs in FS_HAND_L_ALL) or (fs in FS_HAND_R_ALL)
        or (fs in (11, 12)) or ((fs in (20, 21)) and rz < 1.155),
        mat_white_cloth,
        offset=0.0038,
        thickness=0.0065,
        cuff_z_band=(1.115, 1.155),
        cuff_flare=0.008,
        smooth_iters=2,
    )
    # Unified seamless thigh-high white boots (build_fitted_boots for foot/sole + single continuous leg sleeve up to 0.575!)
    hero.build_fitted_boots(
        "MystiqueBoots",
        mat_white_boot,
        top_z=0.135,
        cuff_flare=0.0,
        sole_mat=mat_dark_sole,
    )
    hero.extract_shell(
        "MystiqueBootLeg",
        lambda rx, ry, rz, fs: (0.085 <= rz <= 0.572) and (fs in (13, 14, 15, 16, 23, 24)),
        mat_white_boot,
        offset=0.0060,
        thickness=0.0085,
        cuff_z_band=(0.530, 0.572),
        cuff_flare=0.011,
        smooth_iters=2,
    )

    # 4. Sleek Swept-Back Crimson Comic Hair (rounded crown, tapered silky side waves behind ears!)
    _build_mystique_crimson_hair(hero, mat_crimson)

    # 5. Sleek Matte Gunmetal Futuristic Tactical Sidearm (100% UPRIGHT & locked inside right grip hand!)
    hf_r = hero.get_hand_frame("R")
    grip_c = hf_r["grip_center"]
    gun_up = hf_r["grip_axis"].normalized()          # pinky -> index (points STRAIGHT UP +Z with hand_twists['R']=+44!)
    fh_r, ft_r, _ = hero.get_bone_rest_info("farm.R")
    farm_dir = (ft_r - fh_r).normalized()
    gun_fwd = (farm_dir - gun_up * farm_dir.dot(gun_up)).normalized()  # straight forward out past knuckles!
    gun_right = gun_fwd.cross(gun_up).normalized()
    if gun_right.dot(hf_r["dorsal_normal"]) < 0:
        gun_right = -gun_right
        gun_fwd = gun_up.cross(gun_right).normalized()
    gun_rot = Matrix((gun_right, gun_fwd, gun_up)).transposed()

    grip_rot = gun_rot @ rot_deg(-11.0, 0.0, 0.0)
    hero.attach_rigid_to_bone(
        add_faceted_box(
            "MystiquePistolGrip",
            grip_c + gun_up * (0.002 * hs) - gun_fwd * (0.004 * hs),
            (0.022 * hs, 0.036 * hs, 0.095 * hs),
            grip_rot,
            mat_gun_grip,
            bevel=0.004 * hs,
        ),
        "hand.R",
    )
    hero.attach_rigid_to_bone(
        add_faceted_box(
            "MystiquePistolSlide",
            grip_c + gun_up * (0.056 * hs) + gun_fwd * (0.058 * hs),
            (0.026 * hs, 0.205 * hs, 0.034 * hs),
            gun_rot,
            mat_gunmetal,
            bevel=0.0045 * hs,
        ),
        "hand.R",
    )
    hero.attach_rigid_to_bone(
        add_faceted_box(
            "MystiquePistolRail",
            grip_c + gun_up * (0.032 * hs) + gun_fwd * (0.088 * hs),
            (0.020 * hs, 0.118 * hs, 0.020 * hs),
            gun_rot,
            mat_gun_grip,
            bevel=0.003 * hs,
        ),
        "hand.R",
    )
    barrel_rot = gun_fwd.to_track_quat('Z', 'Y').to_matrix()
    hero.attach_rigid_to_bone(
        add_faceted_cylinder(
            "MystiquePistolBarrel",
            grip_c + gun_up * (0.056 * hs) + gun_fwd * (0.185 * hs),
            0.0115 * hs, 0.0105 * hs, 0.068 * hs,
            barrel_rot,
            mat_gunmetal,
            segs=12,
            bevel=0.002 * hs,
        ),
        "hand.R",
    )
    hero.attach_rigid_to_bone(
        add_faceted_box(
            "MystiqueTriggerGuard",
            grip_c + gun_up * (0.016 * hs) + gun_fwd * (0.032 * hs),
            (0.012 * hs, 0.044 * hs, 0.008 * hs),
            gun_rot,
            mat_gunmetal,
            bevel=0.002 * hs,
        ),
        "hand.R",
    )
    hero.attach_rigid_to_bone(
        add_faceted_box(
            "MystiquePistolSight",
            grip_c + gun_up * (0.078 * hs) - gun_fwd * (0.008 * hs),
            (0.014 * hs, 0.022 * hs, 0.012 * hs),
            gun_rot,
            mat_optic,
            bevel=0.002 * hs,
        ),
        "hand.R",
    )

    # 6. Confident Hip-Cocked Assassin Stride Pose (natural slight elbow bend aiming pistol UPRIGHT forward!)
    plinth_h = 0.056
    pose_angles = {
        "pelvis": (-2, -14,  6),
        "spine":  ( 2,  -6, -4),
        "chest":  (-2,  -6, -2),
        "neck":   ( 2,  12,  1),
        "head":   ( 2,  14, -2),
    }
    ik_targets = {
        "leg.L": {
            "target": (0.15 * hs, -0.16 * hs, 0.08 * hs),
            "pole":   (0.20 * hs, -0.65 * hs, 0.48 * hs),
        },
        "leg.R": {
            "target": (-0.16 * hs,  0.14 * hs, 0.08 * hs),
            "pole":   (-0.22 * hs, -0.40 * hs, 0.48 * hs),
        },
        # Natural tactical spy stance with crisp athletic ~22 deg bend in aiming right elbow!
        "arm.R": {
            "target": (-0.25 * hs, -0.41 * hs, 1.22 * hs),
            "pole":   (-0.48 * hs,  0.06 * hs, 1.02 * hs),
            "hand_euler": (0.0, 0.0, 0.0),
        },
        # Left hand poised gracefully on her upper waist/hip cleanly ABOVE the skull belt (ZERO finger/skull overlap!)
        "arm.L": {
            "target": (0.21 * hs, -0.02 * hs, 1.01 * hs),
            "pole":   (0.52 * hs,  0.18 * hs, 1.08 * hs),
            "hand_euler": (18.0, 0.0, -14.0),
        },
    }
    bones = hero.pose_and_finalize(
        pose_angles=pose_angles,
        target_scale=0.88,
        floor_z=plinth_h,
        pelvis_offset=(0.03 * hs, 0.0, -0.04 * hs),
        ik_targets=ik_targets,
        level_feet=("L", "R"),
        hand_twists={"R": 44.0, "L": 10.0},
    )

    # 7. Measure EXACT Posed Torso Waist Contour (STRICTLY FS {1, 18, 19} — NEVER hands/arms!)
    waist_z = bones["pelvis"]["tail"].z - 0.028
    w_pts = [
        v.co for vi, v in enumerate(hero.body.data.vertices)
        if (hero.vert_fs[vi] & {1, 18, 19}) and abs(v.co.z - waist_z) < 0.026
    ]
    if w_pts:
        wx_c = sum(p.x for p in w_pts) / len(w_pts)
        wy_c = sum(p.y for p in w_pts) / len(w_pts)
        w_min_x = min(p.x for p in w_pts)
        w_max_x = max(p.x for p in w_pts)
        w_min_y = min(p.y for p in w_pts)
        w_max_y = max(p.y for p in w_pts)
    else:
        wx_c, wy_c = 0.0, 0.0
        w_min_x, w_max_x = -0.10, 0.10
        w_min_y, w_max_y = -0.08, 0.08

    pel_m = bones["pelvis"]["matrix"].to_3x3()
    w_right = Vector((pel_m[0][0], pel_m[1][0], 0.0))
    if w_right.length < 1e-4:
        w_right = Vector((1.0, 0.0, 0.0))
    w_right.normalize()
    w_fwd = Vector((w_right.y, -w_right.x, 0.0)).normalized()
    if w_fwd.y > 0:
        w_fwd = -w_fwd
        w_right = -w_right

    waist_rx = (w_max_x - w_min_x) * 0.5
    waist_ry = (w_max_y - w_min_y) * 0.5
    w_center = Vector((wx_c, wy_c, waist_z))

    def _waist_surface_r(dir_xy):
        best = 0.0
        for p in w_pts:
            rel = Vector((p.x - wx_c, p.y - wy_c, 0.0))
            if rel.length > 1e-4 and rel.normalized().dot(dir_xy) > 0.88:
                best = max(best, rel.dot(dir_xy))
        if best < 0.04:
            # Smooth elliptical fallback
            best = math.hypot(dir_xy.dot(w_right) * waist_rx, dir_xy.dot(w_fwd) * waist_ry)
        return best

    # 8. Flowing Sculpted White Front & Back Loin-Panel Dress Skirts (silky close drape + wide open side slits!)
    r_front = _waist_surface_r(w_fwd)
    r_back = _waist_surface_r(-w_fwd)

    front_mid = w_center + w_fwd * (r_front + 0.006)
    front_l = front_mid + w_right * 0.068 - w_fwd * 0.015
    front_r = front_mid - w_right * 0.068 - w_fwd * 0.015
    hero.add_post_prop(_build_mystique_loin_panel(
        "MystiqueFrontSkirt",
        (front_l, front_mid, front_r),
        length=0.41,
        bot_width=0.20,
        sweep_vec=w_fwd,
        side_sway=0.030,
        body_objs=[hero.body],
        mat=mat_white_cloth,
        is_front=True,
    ))

    back_mid = w_center - w_fwd * (r_back + 0.008)
    back_l = back_mid - w_right * 0.078 + w_fwd * 0.015
    back_r = back_mid + w_right * 0.078 + w_fwd * 0.015
    hero.add_post_prop(_build_mystique_loin_panel(
        "MystiqueBackSkirt",
        (back_l, back_mid, back_r),
        length=0.47,
        bot_width=0.24,
        sweep_vec=-w_fwd,
        side_sway=-0.028,
        body_objs=[hero.body],
        mat=mat_white_cloth,
        is_front=False,
    ))

    # 9. ICONIC BELT OF 7 MINIATURE SCULPTED BONE-WHITE HUMAN SKULLS + DANGLING 2-SKULL HIP CHAIN!
    belt_pts_3d = []
    n_belt = 32
    for k in range(n_belt + 1):
        a = 2.0 * math.pi * k / n_belt
        dir_xy = (w_right * math.cos(a) + (-w_fwd) * math.sin(a)).normalized()
        br = _waist_surface_r(dir_xy)
        belt_pts_3d.append(Vector((wx_c, wy_c, waist_z + 0.008)) + dir_xy * (br + 0.012))

    bm_belt = bmesh.new()
    _loft_tube(bm_belt, belt_pts_3d, [0.0095] * len(belt_pts_3d), segs=8, cap_start=False, cap_end=False)
    hero.add_post_prop(_make_mesh_obj("MystiqueSkullBeltCord", bm_belt, mat_chain, smooth=True))

    n_skulls = 7
    hip_anchor = None
    for si in range(n_skulls):
        ang = si * (2.0 * math.pi / n_skulls)
        out_xy = (w_fwd * math.cos(ang) + w_right * math.sin(ang)).normalized()
        br = _waist_surface_r(out_xy)
        sk_pos = Vector((wx_c, wy_c, waist_z + 0.008)) + out_xy * (br + 0.024)
        sk_y = -out_xy
        sk_z = Vector((0.0, 0.0, 1.0))
        sk_x = sk_y.cross(sk_z).normalized()
        sk_rot = Matrix((sk_x, sk_y, sk_z)).transposed()
        sk_scale = 0.0345 if si == 0 else 0.0295
        for part in _build_mini_skull(f"MystiqueBeltSkull_{si}", sk_pos, sk_scale, sk_rot, mat_bone, mat_socket):
            hero.add_post_prop(part)
        if si == 5:
            hip_anchor = sk_pos.copy()

    # Dangling chain of 2 bone-white skulls hanging cleanly along her right hip (-X side!)
    if hip_anchor is None:
        hip_anchor = w_center - w_right * (_waist_surface_r(-w_right) + 0.026)
    r_hip_out = (-w_right * 0.92 + w_fwd * 0.36).normalized()
    chain_pts = [
        hip_anchor + Vector((0.0, 0.0, -0.016)),
        hip_anchor + r_hip_out * 0.028 + Vector((0.0, 0.0, -0.075)),
        hip_anchor + r_hip_out * 0.044 + Vector((0.0, 0.0, -0.145)),
        hip_anchor + r_hip_out * 0.050 + Vector((0.0, 0.0, -0.220)),
    ]
    bm_ch = bmesh.new()
    _loft_tube(bm_ch, _catmull_rom(chain_pts, 4), [0.0058] * 13, segs=6)
    hero.add_post_prop(_make_mesh_obj("MystiqueHipChain", bm_ch, mat_chain, smooth=True))

    for di, (dpos, dsc) in enumerate(((chain_pts[2], 0.0255), (chain_pts[3], 0.0240))):
        sk_y = -r_hip_out
        sk_z = Vector((0.0, 0.0, 1.0))
        sk_x = sk_y.cross(sk_z).normalized()
        sk_rot = Matrix((sk_x, sk_y, sk_z)).transposed()
        for part in _build_mini_skull(f"MystiqueChainSkull_{di}", dpos, dsc, sk_rot, mat_bone, mat_socket):
            hero.add_post_prop(part)

    # 10. Metallic Infiltration Deck Plinth (strictly radius <= 0.42!)
    fb = hero.get_posed_mesh_bounds(lambda n: "bootfoot" in n.lower())
    px = max(-0.04, min(0.04, fb["center"].x))
    py = max(-0.04, min(0.04, fb["center"].y))

    mat_deck      = make_pbr_mat("MystiqueDeck",      "#2c3544", metallic=0.80, roughness=0.34, coat=0.10, mobile_mat_type=1)
    mat_deck_dark = make_pbr_mat("MystiqueDeckDark",  "#181e28", metallic=0.72, roughness=0.42, coat=0.05, mobile_mat_type=1)
    mat_deck_glow = make_pbr_mat("MystiqueDeckStrip", "#38bdf8", metallic=0.0,  roughness=0.18, coat=0.0,
                                 emission_hex="#0ea5e9", emission_strength=2.4, mobile_mat_type=3)

    deck_base_h = plinth_h - 0.014
    hero.add_post_prop(add_faceted_cylinder(
        "MystiqueDeckBase",
        Vector((px, py, deck_base_h * 0.5)),
        0.394, 0.380, deck_base_h,
        None, mat_deck_dark, segs=8, bevel=0.006, smooth=False,
    ))
    hero.add_post_prop(add_faceted_cylinder(
        "MystiqueDeckTop",
        Vector((px, py, plinth_h - 0.010)),
        0.354, 0.348, 0.020,
        None, mat_deck, segs=8, bevel=0.003, smooth=False,
    ))
    for gi, (rx_o, ry_o, sx, sy) in enumerate([
        (-0.270, -0.020, 0.022, 0.220),
        ( 0.270,  0.020, 0.022, 0.220),
        (-0.110, -0.210, 0.140, 0.020),
        ( 0.110,  0.210, 0.140, 0.020),
    ]):
        hero.add_post_prop(add_faceted_box(
            f"MystiqueDeckRib_{gi}",
            Vector((px + rx_o, py + ry_o, plinth_h + 0.0035)),
            (sx, sy, 0.016),
            None, mat_deck_dark, bevel=0.0015,
        ))
    hero.add_post_prop(add_faceted_cylinder(
        "MystiqueDeckGlowRing",
        Vector((px, py, 0.019)),
        0.392, 0.391, 0.008,
        None, mat_deck_glow, segs=8, bevel=0.0, smooth=False,
    ))

    ground_scene_objects(hero.all_objs, 0.0)
    _log_export_stats("villain_mystique", hero.all_objs)
    export_hero_dual("villain_mystique", hero.all_objs, models_dir, mobile_dir, mobile_target_tris=1850)
    if audit_dir:
        render_hero_verification_sheet(
            "villain_mystique",
            os.path.join(models_dir, "villain_mystique.glb"),
            os.path.join(audit_dir, "villain_mystique_sheet.png"),
            os.path.join(models_dir, "clix_base.glb"),
        )


# ===========================================================================
# 3. HERO STORM — Mutant Weather Goddess (female_heroic, Wind Cyclone & Lightning)
# ===========================================================================

def _build_storm_wing_panel(name, sh_pt, elbow_pt, wrist_pt, hip_pt, cape_edge_pt, mat_cloth, mat_gold):
    """Build ONE sleek curved Storm wing-cape fabric panel connecting her chest shoulder clasp cleanly
    along the back-underside of her bent raised arm (sh -> elbow -> wrist) and sweeping down in a
    graceful scalloped bat/manta wing curve to her waist/cape, trimmed in gleaming gold!"""
    u_segs = 16
    v_segs = 10
    bm = bmesh.new()
    back_billow = Vector((0.0, 1.0, 0.0))

    # Smooth quadratic Bezier along shoulder -> elbow -> wrist so wing panel tracks bent arm cleanly!
    ctrl_mid = elbow_pt * 1.15 - (sh_pt + wrist_pt) * 0.075

    grid = []
    for iv in range(v_segs + 1):
        tv = iv / float(v_segs)
        row = []
        for iu in range(u_segs + 1):
            tu = iu / float(u_segs)
            om = 1.0 - tu
            arm_pt = sh_pt * (om * om) + ctrl_mid * (2.0 * om * tu) + wrist_pt * (tu * tu)
            # Top edge tracks cleanly behind/under her raised bent arm from shoulder clasp -> elbow -> wrist bracer
            p_top = arm_pt + Vector((0.0, 0.032, -0.018 * math.sin(tu * math.pi)))
            # Bottom scalloped edge arcs smoothly from hip/cape side up to wrist cuff
            scallop_mid = hip_pt.lerp(cape_edge_pt, 0.58)
            p_bot_base = scallop_mid.lerp(wrist_pt + Vector((0.0, 0.034, -0.042)), tu ** 0.78)
            arch_z = 0.082 * math.sin(tu * math.pi)
            p_bot = p_bot_base + Vector((0.0, 0.072 * math.sin(tu * math.pi * 0.85), arch_z))

            p = p_top.lerp(p_bot, tv)
            billow = 0.044 * math.sin(tv * math.pi) * math.sin(tu * math.pi * 0.9)
            ripple = 0.014 * math.sin(tu * math.pi * 3.0 + tv * 1.4) * tv
            p += back_billow * (billow + ripple)
            row.append(bm.verts.new(p))
        grid.append(row)

    for iv in range(v_segs):
        for iu in range(u_segs):
            f = bm.faces.new((grid[iv][iu], grid[iv][iu + 1], grid[iv + 1][iu + 1], grid[iv + 1][iu]))
            f.material_index = 1 if (iv == v_segs - 1) else 0

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    md = bpy.data.meshes.new(name)
    bm.to_mesh(md)
    bm.free()
    obj = bpy.data.objects.new(name, md)
    link_obj(obj)
    obj.data.materials.append(mat_cloth)
    obj.data.materials.append(mat_gold)
    sol = obj.modifiers.new("Solidify", 'SOLIDIFY')
    sol.thickness = 0.0085
    sol.offset = 0.0
    sol.use_rim = True
    sol.use_even_offset = False
    apply_modifiers(obj)
    set_smooth(obj)
    return obj


def _build_jagged_lightning_bolt(name, ctrl_pts, r_base, r_tip, mat_bolt, seed=1, branch_at=0.55, jitter_amp=0.038):
    """Build ONE crisp, vividly jagged crackling 3D comic lightning bolt with sharp angular bends
    and a forked crackling sub-branch!"""
    bm = bmesh.new()

    def _add_jagged_chain(pts_c, r0, r1, j_amp, s_off, steps=4):
        dense = []
        for i in range(len(pts_c) - 1):
            a, b = Vector(pts_c[i]), Vector(pts_c[i + 1])
            for k in range(steps):
                t = k / float(steps)
                p = a.lerp(b, t)
                if not (i == 0 and k == 0):
                    idx = i * steps + k + s_off * 17
                    # Alternating sharp crisp lightning zigzags!
                    sgn_z = 1.0 if ((idx % 2) == 0) else -1.0
                    jx = sgn_z * (0.55 + 0.45 * math.sin(idx * 2.9 + seed * 1.7)) * j_amp
                    jy = math.cos(idx * 4.3 - seed * 2.1) * j_amp * 0.85
                    jz = math.sin(idx * 3.7 + seed * 0.9) * j_amp * 0.35
                    p += Vector((jx, jy, jz))
                dense.append(p)
        dense.append(Vector(pts_c[-1]))
        rads = [r0 * (1.0 - i / float(max(1, len(dense) - 1))) + r1 * (i / float(max(1, len(dense) - 1))) for i in range(len(dense))]
        _loft_tube(bm, dense, rads, segs=5, cap_start=True, cap_end=True)
        return dense

    main_chain = _add_jagged_chain(ctrl_pts, r_base, r_tip, jitter_amp, s_off=1, steps=4)

    if branch_at is not None and len(main_chain) > 5:
        bi = max(2, min(len(main_chain) - 3, int(len(main_chain) * branch_at)))
        bp0 = main_chain[bi]
        out_v = Vector((bp0.x, bp0.y, 0.0))
        if out_v.length < 1e-3:
            out_v = Vector((1.0, 0.0, 0.0))
        out_v.normalize()
        bp1 = bp0 + out_v * 0.095 + Vector((0.0, -0.02, 0.085))
        bp2 = bp1 + out_v * 0.085 + Vector((0.0, -0.05, 0.095))
        _add_jagged_chain([bp0, bp1, bp2], r_base * 0.62, r_tip * 0.50, jitter_amp * 0.65, s_off=5, steps=3)

    return _make_mesh_obj(name, bm, mat_bolt, smooth=False)


def build_hero_storm(models_dir, mobile_dir, audit_dir=None):
    hero = StudioHero(
        archetype="female_heroic",
        height_mult=1.02,
        hand_styles={"L": "open", "R": "open"},
        expression={"brow": 0.45},
    )
    hs = hero.total_scale
    dz = hero.z_shift_head  # -0.0435 for female!

    # 1. Crisp 1024x1024 UV-painted Warm Deep-Mahogany Skin + Classic Black & Gold Cutout X-Men Bodysuit
    c_skin     = hex_rgb01("#5a3422")
    c_skin_hi  = hex_rgb01("#794a32")
    c_skin_sh  = hex_rgb01("#3b2013")
    c_black    = hex_rgb01("#151922")
    c_black_hi = hex_rgb01("#232938")
    c_gold     = hex_rgb01("#e6b83c")
    c_brow     = hex_rgb01("#1c110c")
    c_lip      = hex_rgb01("#8e334a")
    c_hair_u   = hex_rgb01("#dce3ec")

    def paint_storm(X, Y, Z, NY, FS):
        rgb = np.empty(X.shape + (3,), dtype=np.float32)
        rgb[:] = c_skin

        is_head = np.isin(FS, list(FS_HEAD_ALL))
        ax = np.abs(X)

        hi_skin = (NY < -0.30) & (~is_head)
        sh_skin = (NY > 0.25) & (~is_head)
        rgb[hi_skin] = c_skin * 0.76 + c_skin_hi * 0.24
        rgb[sh_skin] = c_skin * 0.78 + c_skin_sh * 0.22

        # Classic Matte Jet-Black Cutout Superheroine Bodysuit (bare mahogany arms, shoulders & upper thighs!)
        is_torso = np.isin(FS, [1, 19, 18])
        hip_cut = 0.742 + 0.78 * np.clip(ax - 0.042, 0.0, 0.20)
        # Elegant V-cutout chest bodice cleanly framing bust & bare shoulders (smooth hourglass side contour — ZERO armpit notch!)
        neck_top = 1.298 - 0.072 * np.exp(-((ax / 0.055) ** 2)) * (Y < -0.02)
        arm_lim = np.where(
            Y < 0.0,
            0.122 - 0.022 * np.clip((Z - 1.18) / 0.12, 0.0, 1.0),
            0.130 - 0.026 * np.clip((Z - 1.16) / 0.14, 0.0, 1.1),
        )
        in_suit = is_torso & (Z >= hip_cut) & (Z <= neck_top) & (ax <= arm_lim)

        side_cut = (
            is_torso
            & (Z > 0.960) & (Z < 1.132)
            & (ax > 0.070) & (ax < 0.128)
            & (Y < 0.035)
        )
        suit_final = in_suit & (~side_cut)
        rgb[suit_final] = c_black
        seam = suit_final & (Y < -0.04) & (np.abs(ax - 0.058) < 0.004) & (Z > 0.94) & (Z < 1.24)
        rgb[seam] = c_black_hi

        # Crisp gold trim piping bordering chest V-neckline, waist cutouts & hip line
        neck_trim = is_torso & (np.abs(Z - neck_top) < 0.0085) & (ax <= arm_lim) & (Y < -0.02)
        hip_trim = is_torso & (np.abs(Z - hip_cut) < 0.0080) & (Z > 0.745) & (Z < 0.910)
        cut_trim = in_suit & (~suit_final) & (ax < 0.078)
        rgb[neck_trim | hip_trim | cut_trim] = c_gold

        # Seamless black boot underpaint below 0.568
        boot_zone = (Z < 0.568) & np.isin(FS, [13, 14, 15, 16, 23, 24])
        rgb[boot_zone] = c_black

        # Regal Storm face: dark brows, dark lash line, golden-bronze cheek glow, WARM PLUM-ROSE LIPS!
        front_h = is_head & (Y < -0.045)
        _paint_comic_face_details(
            rgb, X, Y, Z, NY, FS, c_skin, c_lip, c_brow, front_h,
            dz=dz, brow_arch=0.011, brow_thick=0.0036,
            eyeliner_col=c_brow, cheek_tint=c_skin_hi, lip_blend=0.82,
        )
        Zf = Z - dz
        scalp = is_head & (((Zf > 1.614) & (Y > -0.106)) | ((Zf > 1.550) & (Y > -0.036)))
        rgb[scalp] = c_hair_u
        return rgb

    hero.paint_body_uv_texture("hero_storm", paint_storm, res=1024, roughness=0.72, metallic=0.0, coat=0.0, mobile_mat_type=0)
    hero.paint_eyeballs(glow_hex="#f8fafc", glow_strength=4.5)

    # 2. PBR Materials (sheen=0.0 on matte jet-black cape so grazing rim light never washes it out to pale silver!)
    mat_black_cloth = make_pbr_mat("StormCapeCloth", "#141820", metallic=0.0,  roughness=0.84, coat=0.0, sheen=0.0, specular=0.14, mobile_mat_type=0)
    mat_black_boot  = make_pbr_mat("StormBoots",     "#161a22", metallic=0.02, roughness=0.64, coat=0.0, specular=0.25, mobile_mat_type=0)
    mat_dark_sole   = make_pbr_mat("StormSole",      "#0d1016", metallic=0.02, roughness=0.84, coat=0.0, specular=0.16, mobile_mat_type=0)
    mat_white_hair  = make_pbr_mat("StormHair",      "#eef3f8", metallic=0.0,  roughness=0.72, coat=0.0, specular=0.22, mobile_mat_type=0)
    mat_gold        = make_pbr_mat("StormGold",      "#e6b83c", metallic=0.90, roughness=0.22, coat=0.24, mobile_mat_type=1)
    mat_gold_dark   = make_pbr_mat("StormGoldDark",  "#b58518", metallic=0.88, roughness=0.28, coat=0.18, mobile_mat_type=1)
    mat_ruby        = make_pbr_mat("StormRuby",      "#e11d48", metallic=0.15, roughness=0.14, coat=0.60,
                                   emission_hex="#f43f5e", emission_strength=2.5, mobile_mat_type=3)
    # Ethereal translucent sky-blue & frosty-white cyclone wind materials (NO opaque traffic cone!)
    mat_cyclone_in  = make_pbr_mat("StormCycloneIn", "#7dd3fc", metallic=0.0,  roughness=0.22, coat=0.15, alpha=0.38, mobile_mat_type=4)
    mat_cyclone_out = make_pbr_mat("StormCycloneOut","#e0f2fe", metallic=0.0,  roughness=0.24, coat=0.12, alpha=0.46, mobile_mat_type=4)
    mat_lightning   = make_pbr_mat("StormLightning", "#fefce8", metallic=0.0,  roughness=0.10, coat=0.0,
                                   emission_hex="#fde047", emission_strength=5.8, mobile_mat_type=3)

    # 3. Seamless Black Thigh-High Boots w/ Gold V-Cuff Trim, Gold Bracers & Gold X-Medallion Waist Belt
    hero.build_fitted_boots(
        "StormBoots",
        mat_black_boot,
        top_z=0.135,
        cuff_flare=0.0,
        sole_mat=mat_dark_sole,
        trim_mat=None,
    )
    hero.extract_shell(
        "StormBootLeg",
        lambda rx, ry, rz, fs: (0.085 <= rz <= 0.570) and (fs in (13, 14, 15, 16, 23, 24)),
        mat_black_boot,
        offset=0.0060,
        thickness=0.0085,
        cuff_z_band=(0.530, 0.570),
        cuff_flare=0.011,
        smooth_iters=2,
    )

    def _storm_vcuff_pred(rx, ry, rz, fs):
        if fs not in (23, 24):
            return False
        leg_cx = 0.102 if rx >= 0 else -0.102
        dx = abs(rx - leg_cx)
        front_w = max(0.0, min(1.0, (-ry - 0.005) / 0.075))
        v_peak = 0.030 * max(0.0, 1.0 - dx / 0.068) * front_w
        z_top = 0.568 + v_peak
        return (z_top - 0.024) <= rz <= (z_top + 0.005)

    hero.extract_shell(
        "StormBootGoldVCuff",
        _storm_vcuff_pred,
        mat_gold,
        offset=0.0155,
        thickness=0.0080,
        smooth_iters=2,
    )

    hero.extract_shell(
        "StormGoldBracers",
        lambda rx, ry, rz, fs: (fs in (11, 12)) and (0.855 <= rz <= 0.948),
        mat_gold,
        offset=0.0055,
        thickness=0.0085,
        cuff_z_band=(0.915, 0.948),
        cuff_flare=0.008,
        smooth_iters=2,
    )

    hero.extract_shell(
        "StormGoldBelt",
        lambda rx, ry, rz, fs: (fs in (18, 19)) and (0.880 <= rz <= 0.935),
        mat_gold,
        offset=0.0075,
        thickness=0.010,
        smooth_iters=2,
    )
    wb_pts = [
        v.co for vi, v in enumerate(hero.body.data.vertices)
        if (hero.vert_fs[vi] & {18, 19}) and (0.885 <= hero.rest_coords[vi].z <= 0.932)
        and abs(hero.rest_coords[vi].x) < 0.035 and hero.rest_coords[vi].y < -0.05
    ]
    b_y = min((p.y for p in wb_pts), default=-0.10 * hs)
    b_z = sum(p.z for p in wb_pts) / max(1, len(wb_pts)) if wb_pts else 0.908 * hs
    med_c = Vector((0.0, b_y - 0.014 * hs, b_z))
    med_rot = Matrix.Rotation(math.radians(90.0), 3, 'X')
    hero.attach_rigid_to_bone(
        add_faceted_cylinder("StormXMedallionRim", med_c, 0.036 * hs, 0.034 * hs, 0.014 * hs, med_rot, mat_gold, segs=18, bevel=0.003 * hs),
        "pelvis",
    )
    hero.attach_rigid_to_bone(
        add_faceted_cylinder("StormXMedallionBack", med_c + Vector((0.0, -0.004 * hs, 0.0)), 0.026 * hs, 0.026 * hs, 0.010 * hs, med_rot, mat_black_boot, segs=16, bevel=0.001 * hs),
        "pelvis",
    )
    for x_ang in (45.0, -45.0):
        x_rot = Matrix.Rotation(math.radians(x_ang), 3, 'Y')
        hero.attach_rigid_to_bone(
            add_faceted_box(
                f"StormXBar_{x_ang:+.0f}",
                med_c + Vector((0.0, -0.009 * hs, 0.0)),
                (0.010 * hs, 0.009 * hs, 0.054 * hs),
                x_rot,
                mat_gold,
                bevel=0.002 * hs,
            ),
            "pelvis",
        )

    # 4. CHEST-LOCKED Twin Sculpted Gold Shoulder Clasps & Glowing Crimson-Ruby Throat Brooch!
    #    (Built in REST SPACE directly on FS 1 collarbones/upper sternum and rigidly bound to 'chest'
    #     so raising her arms overhead NEVER lifts them onto her chin/jaw!)
    clasp_objs = {}
    clasp_rest = {}
    for side, sgn in (("L", 1.0), ("R", -1.0)):
        c_pts = [
            v.co for vi, v in enumerate(hero.body.data.vertices)
            if (1 in hero.vert_fs[vi])
            and (1.272 <= hero.rest_coords[vi].z <= 1.318)
            and (sgn * 0.088 <= hero.rest_coords[vi].x <= sgn * 0.132 if sgn > 0 else -0.132 <= hero.rest_coords[vi].x <= -0.088)
            and hero.rest_coords[vi].y < -0.02
        ]
        if c_pts:
            cx = sum(p.x for p in c_pts) / len(c_pts)
            cy = min(p.y for p in c_pts) - 0.006 * hs
            cz = sum(p.z for p in c_pts) / len(c_pts)
            cp = Vector((cx, cy, cz))
        else:
            cp = Vector((sgn * 0.108 * hs, -0.075 * hs, 1.295 * hs))
        clasp_rest[side] = cp
        c_rot = rot_deg(74.0, 0.0, -sgn * 18.0)
        c_obj = hero.attach_rigid_to_bone(
            add_faceted_cylinder(
                f"StormShoulderClasp_{side}",
                cp, 0.026 * hs, 0.022 * hs, 0.012 * hs, c_rot, mat_gold, segs=12, bevel=0.003 * hs,
            ),
            "chest",
        )
        clasp_objs[side] = c_obj
        hero.attach_rigid_to_bone(
            add_sphere_part(
                f"StormShoulderClaspGem_{side}",
                cp + Vector((0.0, -0.006 * hs, 0.0)),
                0.010 * hs, mat_gold_dark, segs=10, rings=8, scale_vec=(1.0, 0.65, 1.0),
            ),
            "chest",
        )

    # Upper sternum ruby throat brooch (strictly on upper chest below collarbone hollow!)
    st_pts = [
        v.co for vi, v in enumerate(hero.body.data.vertices)
        if (1 in hero.vert_fs[vi])
        and (1.242 <= hero.rest_coords[vi].z <= 1.280)
        and abs(hero.rest_coords[vi].x) < 0.026
        and hero.rest_coords[vi].y < -0.03
    ]
    st_y = min((p.y for p in st_pts), default=-0.095 * hs)
    st_z = sum(p.z for p in st_pts) / max(1, len(st_pts)) if st_pts else 1.262 * hs
    throat_rest = Vector((0.0, st_y - 0.008 * hs, st_z))

    bm_cbar = bmesh.new()
    bar_pts = _catmull_rom([clasp_rest["R"], throat_rest + Vector((0.0, 0.004 * hs, 0.002 * hs)), clasp_rest["L"]], samples_per_seg=6)
    _loft_tube(bm_cbar, bar_pts, [0.0058 * hs] * len(bar_pts), segs=8)
    hero.attach_rigid_to_bone(_make_mesh_obj("StormCollarBar", bm_cbar, mat_gold, smooth=True), "chest")

    hero.attach_rigid_to_bone(
        add_faceted_cylinder(
            "StormThroatBezel",
            throat_rest + Vector((0.0, 0.003 * hs, 0.0)),
            0.022 * hs, 0.019 * hs, 0.012 * hs, rot_deg(85.0, 0.0, 0.0), mat_gold, segs=12, bevel=0.003 * hs,
        ),
        "chest",
    )
    hero.attach_rigid_to_bone(
        add_sphere_part(
            "StormThroatRuby",
            throat_rest + Vector((0.0, -0.005 * hs, 0.0)),
            0.016 * hs, mat_ruby, segs=10, rings=8, scale_vec=(0.90, 0.62, 1.18),
        ),
        "chest",
    )

    # 5. Golden Forehead Tiara Circlet with Small Ruby Gem (locked to 'head', completely unobstructed!)
    hb = hero.get_head_bounds()
    hc = hb["center"]
    hw = hb["width"] * 0.5
    tiara_z = hb["eye_z"] + hb["height"] * 0.145
    fh_pts = [
        v.co for vi, v in enumerate(hero.body.data.vertices)
        if (hero.vert_fs[vi] & FS_HEAD_ALL)
        and abs(v.co.x) < 0.025 * hs
        and (tiara_z - 0.012 * hs < v.co.z < tiara_z + 0.018 * hs)
        and v.co.y < hc.y - 0.04 * hs
    ]
    fh_y = min((p.y for p in fh_pts), default=hb["min_y"] + 0.016 * hs)

    bm_tiara = bmesh.new()
    n_t = 19
    t_pts, t_rads = [], []
    for k in range(n_t):
        u = (k / float(n_t - 1)) * 2.0 - 1.0
        ang = u * 1.48
        px = math.sin(ang) * (hw * 1.04)
        py = hc.y - math.cos(ang) * (hc.y - (fh_y - 0.0045 * hs))
        v_dip = -0.0155 * hs * max(0.0, 1.0 - abs(u) * 3.2) ** 1.4
        pz = tiara_z + v_dip + 0.006 * hs * (u * u)
        t_pts.append(Vector((px, py, pz)))
        t_rads.append(0.0068 * hs * (1.25 - 0.45 * abs(u)))
    _loft_tube(bm_tiara, t_pts, t_rads, segs=8, aspect_x=0.55, aspect_y=1.25, up_hint=Vector((0.0, 0.0, 1.0)))
    hero.attach_rigid_to_bone(_make_mesh_obj("StormTiara", bm_tiara, mat_gold, smooth=True), "head")

    gem_pos = Vector((0.0, fh_y - 0.0085 * hs, tiara_z - 0.0135 * hs))
    hero.attach_rigid_to_bone(
        add_sphere_part("StormTiaraRuby", gem_pos, 0.0095 * hs, mat_ruby, segs=8, rings=6, scale_vec=(0.82, 0.60, 1.25)),
        "head",
    )

    # 6. Majestic Voluminous Flowing Pure Silver-White Hair (ZERO forehead curtains, ZERO side antennae!)
    _build_sleek_female_hair(hero, "StormSilverMane", mat_white_hair, is_long=True, extra_volume=1.18)

    # 7. Levitating Tempest Goddess Pose (hovering ~0.28 above plinth, arms spread wide & raised!)
    plinth_h = 0.056
    hover_lift = 0.28
    pose_angles = {
        "pelvis": (-6,  -6,  4),
        "spine":  (-8,  -4, -2),
        "chest":  (-10, -2, -2),
        "neck":   (-4,   4,  0),
        "head":   (-6,   6,  0),
    }
    ik_targets = {
        "leg.L": {
            "target": (0.12 * hs,  0.03 * hs, 0.12 * hs),
            "pole":   (0.18 * hs, -0.58 * hs, 0.50 * hs),
        },
        "leg.R": {
            "target": (-0.16 * hs,  0.12 * hs, 0.30 * hs),
            "pole":   (-0.24 * hs, -0.62 * hs, 0.62 * hs),
        },
        # Regal bent-elbow tempest-summoning arms (~48 deg crisp athletic elbow bend — ZERO droopy curve!)
        "arm.L": {
            "target": (0.43 * hs, -0.18 * hs, 1.56 * hs),
            "pole":   (0.58 * hs,  0.16 * hs, 1.18 * hs),
            "hand_euler": (-10.0, 0.0, -14.0),
        },
        "arm.R": {
            "target": (-0.43 * hs, -0.18 * hs, 1.54 * hs),
            "pole":   (-0.58 * hs,  0.16 * hs, 1.16 * hs),
            "hand_euler": (-10.0, 0.0, 14.0),
        },
    }
    bones = hero.pose_and_finalize(
        pose_angles=pose_angles,
        target_scale=0.88,
        floor_z=plinth_h + hover_lift,
        pelvis_offset=(0.0, 0.0, 0.0),
        ik_targets=ik_targets,
        level_feet={"L": -30.0, "R": -34.0},
        hand_twists={"L": 18.0, "R": -18.0},
    )

    # Read EXACT posed world centers of the chest-mounted gold shoulder clasps!
    clasp_posed = {}
    for side in ("L", "R"):
        verts_c = clasp_objs[side].data.vertices
        clasp_posed[side] = sum((v.co for v in verts_c), Vector()) / max(1, len(verts_c))

    # 8. ICONIC SWEEPING WING-CAPE (built cleanly behind chest clasps w/ zero body/belt/cyclone clipping & exact edge gold trim!)
    cape_sh_L = clasp_posed["L"] + Vector(( 0.014, 0.122, -0.008))
    cape_sh_R = clasp_posed["R"] + Vector((-0.014, 0.122, -0.008))
    cape_neck = Vector(((cape_sh_L.x + cape_sh_R.x) * 0.5, (cape_sh_L.y + cape_sh_R.y) * 0.5 + 0.022, min(cape_sh_L.z, cape_sh_R.z) - 0.010))

    # Build Storm's billowing wind-swept cape with exact UV-border gold trim (ZERO stray interior gold flecks!)
    sh_vec_c = cape_sh_L - cape_sh_R
    half_top_c = max(0.11, min(0.17, sh_vec_c.length * 0.5 * 0.94))
    sh_dir_c = Vector((sh_vec_c.x, sh_vec_c.y, 0.0)).normalized()
    back_dir_c = Vector((-sh_dir_c.y, sh_dir_c.x, 0.0))
    if back_dir_c.y < 0:
        back_dir_c = -back_dir_c
    back_dir_c.normalize()

    u_c, v_c = 28, 20
    bm_cape = bmesh.new()
    c_grid = []
    cape_len = 1.24
    bot_w_c = 1.10
    back_sw_c = 0.50
    side_sw_c = 0.14
    fl_clear = plinth_h + 0.15

    for iv in range(v_c + 1):
        tv = iv / float(v_c)
        hw_c = half_top_c * (0.94 + 0.18 * (tv / 0.14)) if tv < 0.14 else (
            half_top_c * 1.12 + (bot_w_c * 0.5 - half_top_c * 1.12) * (((tv - 0.14) / 0.86) ** 0.82)
        )
        z_prof = cape_neck.z - cape_len * (tv ** 0.96)
        # Clear arched back, gold belt & lower cyclone cleanly from the very first row!
        y_prof = 0.045 + back_sw_c * (tv ** 1.05) + 0.068 * math.sin(tv * math.pi * 0.92)
        w_side = side_sw_c * (max(0.0, tv - 0.08) / 0.92) ** 1.35
        fold_env = max(0.0, (tv - 0.08) / 0.92)
        row = []
        for iu in range(u_c + 1):
            tu = (iu / float(u_c)) * 2.0 - 1.0
            # Strictly outward-biased drapery folds so cape NEVER dents inward into her back or belt!
            fold1 = (0.5 + 0.5 * math.sin(tu * math.pi * 3.0 + tv * 0.85)) * 0.048 * (fold_env ** 0.92)
            fold2 = (0.5 + 0.5 * math.cos(tu * math.pi * 2.25 - tv * 1.25)) * 0.020 * (fold_env ** 1.10)
            edge_curl = 0.042 * (tu ** 4) * (fold_env ** 1.2)
            edge_lift = 0.045 * (tu * tu) * (fold_env ** 1.7)
            pt = (
                Vector((cape_neck.x, cape_neck.y, z_prof))
                + sh_dir_c * (tu * hw_c + w_side)
                + back_dir_c * (y_prof + fold1 + fold2 + edge_curl)
            )
            pt.z = max(fl_clear, z_prof + edge_lift)
            row.append(bm_cape.verts.new(pt))
        c_grid.append(row)

    for iv in range(v_c):
        for iu in range(u_c):
            f = bm_cape.faces.new((c_grid[iv][iu], c_grid[iv][iu + 1], c_grid[iv + 1][iu + 1], c_grid[iv + 1][iu]))
            # Razor-crisp exact gold hem border ONLY on outer-left, outer-right & bottom hem strips!
            is_border = (iv == v_c - 1) or (iu == 0) or (iu == u_c - 1)
            f.material_index = 1 if is_border else 0

    bmesh.ops.recalc_face_normals(bm_cape, faces=bm_cape.faces)
    md_cape = bpy.data.meshes.new("StormMainCape")
    bm_cape.to_mesh(md_cape)
    bm_cape.free()
    cape = bpy.data.objects.new("StormMainCape", md_cape)
    link_obj(cape)
    cape.data.materials.append(mat_black_cloth)
    cape.data.materials.append(mat_gold)
    sol_c = cape.modifiers.new("Solidify", 'SOLIDIFY')
    sol_c.thickness = 0.010
    sol_c.offset = 1.0  # thicken strictly outward away from back!
    sol_c.use_rim = True
    sol_c.use_even_offset = False
    apply_modifiers(cape)
    set_smooth(cape)
    hero.add_post_prop(cape)

    # Sleek curved wing-fabric panels connecting chest shoulder clasps smoothly along bent elbows out to golden wrist bracers!
    hip_c = bones["pelvis"]["head"]
    for side, sgn in (("L", 1.0), ("R", -1.0)):
        el_p = bones[f"uarm.{side}"]["tail"]
        wr_p = bones[f"hand.{side}"]["head"]
        sh_anchor = clasp_posed[side] + Vector((sgn * 0.022, 0.072, -0.010))
        hip_anchor = Vector((hip_c.x + sgn * 0.14, hip_c.y + 0.11, hip_c.z - 0.04))
        cape_side = Vector((hip_c.x + sgn * 0.25, hip_c.y + 0.22, hip_c.z - 0.10))
        hero.add_post_prop(_build_storm_wing_panel(
            f"StormWingPanel_{side}",
            sh_anchor, el_p, wr_p, hip_anchor, cape_side,
            mat_black_cloth, mat_gold,
        ))

    # 9. Ethereal Translucent Swirling Blue-White Wind Cyclone Funnel + Dark Storm Plinth (radius <= 0.43!)
    mat_storm_plinth = make_pbr_mat("StormPlinth", "#1b2432", metallic=0.06, roughness=0.78, coat=0.0, specular=0.20, mobile_mat_type=0)
    hero.add_post_prop(add_faceted_cylinder(
        "StormBasePlinth",
        Vector((0.0, 0.0, plinth_h * 0.5)),
        0.412, 0.395, plinth_h,
        None, mat_storm_plinth, segs=24, bevel=0.008, smooth=False,
    ))

    ank_L = bones["shin.L"]["tail"]
    ank_R = bones["shin.R"]["tail"]
    leg_c_x = (ank_L.x + ank_R.x) * 0.5
    leg_c_y = (ank_L.y + ank_R.y) * 0.5
    vortex_top_z = min(bones["shin.L"]["head"].z, bones["shin.R"]["head"].z) - 0.08  # stops cleanly below knees so thigh-high gold-V boots shine!

    # A. Slender translucent icy-blue twisted tornado core cradling her lower ankles/boots onto the plinth!
    bm_vin = bmesh.new()
    v_rings = 22
    u_segs = 20
    in_grid = []
    for iv in range(v_rings + 1):
        tv = iv / float(v_rings)
        z_v = plinth_h * 0.85 + (vortex_top_z - plinth_h * 0.85) * tv
        r_base = 0.24 * ((1.0 - tv) ** 1.55) + 0.085 + 0.042 * (tv ** 1.45)
        cx_v = leg_c_x * (tv ** 0.75) + 0.018 * math.sin(tv * math.pi * 2.2)
        cy_v = leg_c_y * (tv ** 0.75) - 0.015 * tv + 0.018 * math.cos(tv * math.pi * 2.2)
        twist = tv * 5.2
        row = []
        for iu in range(u_segs):
            a = 2.0 * math.pi * iu / u_segs + twist
            flute = 1.0 + 0.16 * math.sin(3.0 * a - tv * 5.5)
            r_pt = r_base * flute
            row.append(bm_vin.verts.new(Vector((cx_v + math.cos(a) * r_pt, cy_v + math.sin(a) * r_pt, z_v))))
        in_grid.append(row)
    for iv in range(v_rings):
        for iu in range(u_segs):
            ni = (iu + 1) % u_segs
            bm_vin.faces.new((in_grid[iv][iu], in_grid[iv][ni], in_grid[iv + 1][ni], in_grid[iv + 1][iu]))
    bm_vin.faces.new(list(reversed(in_grid[0])))
    hero.add_post_prop(_make_mesh_obj("StormCycloneCore", bm_vin, mat_cyclone_in, smooth=True))

    # B. 4 Sleek Airy Translucent Blue-White Swirling Wind Ribbons spiraling dynamically (strictly clearing her back cape!)
    bm_vout = bmesh.new()
    for ri in range(4):
        a0 = ri * (math.pi * 0.5) + 0.40
        n_s = 30
        rib_pts = []
        rib_rads = []
        top_z_r = vortex_top_z + (0.24 if (ri % 2 == 0) else 0.14)
        for k in range(n_s):
            t = k / float(n_s - 1)
            z_r = plinth_h + 0.015 + (top_z_r - plinth_h) * t
            rad_orb = 0.340 * ((1.0 - t) ** 1.30) + 0.132 + 0.105 * (t ** 1.35)
            ang = a0 + t * 5.6
            cx_r = leg_c_x * t
            cy_r = leg_c_y * t - 0.025 * t
            px_r = cx_r + math.cos(ang) * rad_orb
            py_r = cy_r + math.sin(ang) * rad_orb
            # Keep upper wind ribbons gracefully in front of her sweeping cape (ZERO piercing through cape back!)
            if z_r > 0.28 and py_r > 0.175:
                py_r = 0.175 + (py_r - 0.175) * 0.25
            rib_pts.append(Vector((px_r, py_r, z_r)))
            env = math.sin(t * math.pi) ** 0.65 if t > 0.08 else 0.72 + 2.8 * t
            rib_rads.append(0.024 * env + 0.005)
        _loft_tube(bm_vout, rib_pts, rib_rads, segs=8, aspect_x=0.38, aspect_y=1.80, cap_start=True, cap_end=True)
    hero.add_post_prop(_make_mesh_obj("StormCycloneRibbons", bm_vout, mat_cyclone_out, smooth=True))

    # 10. 4 Crisp Vividly Jagged Crackling Golden-White Lightning Arcs (mobile_mat_type=3!)
    hand_L = bones["hand.L"]["tail"]
    hand_R = bones["hand.R"]["tail"]

    bolt_specs = [
        # Bolt 0: Spiraling crackling cyclone lightning climbing dynamically up right flank!
        ([
            Vector((-0.34, -0.14, plinth_h + 0.02)),
            Vector((-0.24, -0.26, 0.30)),
            Vector((-0.32,  0.04, 0.58)),
            Vector((-0.24, -0.20, 0.90)),
            Vector((-0.38, -0.16, 1.18)),
        ], 0.0155, 0.0050, 11, 0.52, 0.042),
        # Bolt 1: Spiraling crackling cyclone lightning climbing dynamically up left flank!
        ([
            Vector(( 0.33, -0.12, plinth_h + 0.02)),
            Vector(( 0.28,  0.14, 0.32)),
            Vector(( 0.24, -0.22, 0.64)),
            Vector(( 0.36, -0.16, 0.98)),
            Vector(( 0.42, -0.14, 1.24)),
        ], 0.0155, 0.0050, 23, 0.56, 0.042),
        # Bolt 2: Crackling tempest bolt arcing wildly off her raised left open summoning hand!
        ([
            hand_L + Vector((0.0, -0.01, 0.01)),
            hand_L + Vector((0.10, -0.06, 0.14)),
            hand_L + Vector((0.02, -0.04, 0.28)),
            hand_L + Vector((-0.11, -0.02, 0.40)),
        ], 0.0130, 0.0040, 37, 0.48, 0.036),
        # Bolt 3: Crackling tempest bolt arcing wildly off her raised right open summoning hand!
        ([
            hand_R + Vector((0.0, -0.01, 0.01)),
            hand_R + Vector((-0.10, -0.06, 0.15)),
            hand_R + Vector((-0.02, -0.03, 0.29)),
            hand_R + Vector(( 0.10, -0.02, 0.41)),
        ], 0.0130, 0.0040, 51, 0.50, 0.036),
    ]
    for bi, (bpts, rb, rt, sd, br, jamp) in enumerate(bolt_specs):
        hero.add_post_prop(_build_jagged_lightning_bolt(f"StormLightning_{bi}", bpts, rb, rt, mat_lightning, seed=sd, branch_at=br, jitter_amp=jamp))

    ground_scene_objects(hero.all_objs, 0.0)
    _log_export_stats("hero_storm", hero.all_objs)
    export_hero_dual("hero_storm", hero.all_objs, models_dir, mobile_dir, mobile_target_tris=1850)
    if audit_dir:
        render_hero_verification_sheet(
            "hero_storm",
            os.path.join(models_dir, "hero_storm.glb"),
            os.path.join(audit_dir, "hero_storm_sheet.png"),
            os.path.join(models_dir, "clix_base.glb"),
        )


def main():
    models_dir = os.path.join(_ROOT, "public", "models")
    mobile_dir = os.path.join(_ROOT, "blender", "mobile_meshes")
    audit_dir  = os.path.join(_ROOT, "qa-artifacts", "studio_audit")

    only = None
    for a in sys.argv:
        if a.startswith("--only="):
            only = {x.strip() for x in a.split("=", 1)[1].split(",") if x.strip()}

    tasks = [
        ("villain_doc_ock",  build_villain_doc_ock),
        ("villain_mystique", build_villain_mystique),
        ("hero_storm",       build_hero_storm),
    ]
    for hid, fn in tasks:
        if only is None or hid in only:
            print(f"[GROUP 7] Building {hid}...")
            fn(models_dir, mobile_dir, audit_dir)
    print("[GROUP 7] DONE!")


if __name__ == "__main__":
    main()
