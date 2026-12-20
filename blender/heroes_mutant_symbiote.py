"""
HERO-TABLETOP — Mutant & Symbiote Supervillain Miniature Sculptors (Blender 5.2.1)

Collector-grade anatomical miniature sculptors built on `sculpt_core.py`:
  1. `build_villain_magneto(models_dir, mobile_dir)` -> exports `villain_magneto`
  2. `build_villain_venom(models_dir, mobile_dir)`   -> exports `villain_venom`

All coordinates follow `sculpt_core.py` conventions: Blender Z-up, character faces -Y
(exported via Y-up glTF so Three.js & WebGL2 mobile render characters facing +Z).
"""

import math
import bpy
import bmesh
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

from sculpt_core import (
    HeroSkeleton,
    add_draped_cape,
    add_faceted_box,
    add_faceted_cylinder,
    add_fitted_bone_collar,
    add_sculpted_rock_mound,
    add_tapered_curve_mesh,
    apply_modifiers,
    build_anatomical_statue,
    clear_scene,
    enforce_body_clearance,
    export_hero_dual,
    ground_scene_objects,
    hex_to_srgb,
    lerp_rgb,
    link_obj,
    make_pbr_mat,
    paint_statue_vertex_colors,
    rot_deg,
    set_smooth,
)
from anatomy_sculpt import (
    add_apose_fitted_belt,
    add_apose_fitted_sleeve_or_cuff,
    add_sculpted_eyebrows,
    bake_bvh_ao_and_paint,
    build_rigged_superhero_statue,
    hand_axes,
)


# ---------------------------------------------------------------------------
# Precision Procedural Sculpting, Spline & BVH Surface-Projection Helpers
# ---------------------------------------------------------------------------

def _orient_shell_outward(bm, ref_center):
    """Ensure open-shell normals point consistently outward away from ref_center."""
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ref = Vector(ref_center)
    score = 0.0
    for f in bm.faces:
        f.normal_update()
        score += (f.calc_center_median() - ref).dot(f.normal)
    if score < 0.0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces)


def _finalize_bmesh(
    name,
    bm,
    mat,
    smooth=True,
    solidify=0.0,
    solidify_offset=0.0,
    subsurf=0,
    bevel=0.0,
    orient_from=None,
):
    """Convert bmesh to a linked Blender mesh object with optional modifiers."""
    if orient_from is not None:
        _orient_shell_outward(bm, orient_from)
    else:
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    link_obj(obj)
    obj.data.materials.append(mat)
    if solidify > 0.0:
        sol = obj.modifiers.new("Solidify", 'SOLIDIFY')
        sol.thickness = solidify
        sol.offset = solidify_offset
    if bevel > 0.0:
        bv = obj.modifiers.new("Bevel", 'BEVEL')
        bv.width = bevel
        bv.segments = 2
        bv.limit_method = 'ANGLE'
        bv.angle_limit = math.radians(35)
    if subsurf > 0:
        sub = obj.modifiers.new("Subsurf", 'SUBSURF')
        sub.levels = subsurf
        sub.render_levels = subsurf
    if obj.modifiers:
        apply_modifiers(obj)
    if smooth:
        set_smooth(obj)
    return obj


def _solidify_outward_after_clearance(obj, body_objs, min_gap=0.008, thickness=0.011, push_bias=None, smooth_iters=2):
    """Clear an open armor shell cleanly outside body_objs BEFORE solidifying strictly outward."""
    enforce_body_clearance(
        obj,
        body_objs,
        min_gap=min_gap,
        push_bias=push_bias,
        smooth_iters=smooth_iters,
    )
    if thickness > 0.0:
        sol = obj.modifiers.new("ArmorSolidify", 'SOLIDIFY')
        sol.thickness = thickness
        sol.offset = 1.0  # strictly outward away from body!
        apply_modifiers(obj)
    set_smooth(obj)
    return obj


def _catmull_rom_chain(control_pts, total_samples=24):
    """Evaluate a C1-continuous centripetal Catmull-Rom spline through 3D control points."""
    pts = [Vector(p) for p in control_pts]
    n = len(pts)
    if n < 2:
        return pts
    if n == 2:
        return [pts[0].lerp(pts[1], i / max(1, total_samples - 1)) for i in range(total_samples)]

    # Phantom endpoints for natural smooth tangents at start & tip
    ext = [pts[0] * 2.0 - pts[1]] + pts + [pts[-1] * 2.0 - pts[-2]]
    n_segs = n - 1
    out = []
    for si in range(total_samples):
        u_global = (si / max(1, total_samples - 1)) * n_segs
        seg_i = min(n_segs - 1, int(u_global))
        t = u_global - seg_i
        p0, p1, p2, p3 = ext[seg_i], ext[seg_i + 1], ext[seg_i + 2], ext[seg_i + 3]
        t2 = t * t
        t3 = t2 * t
        pos = 0.5 * (
            (2.0 * p1)
            + (-p0 + p2) * t
            + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * t2
            + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * t3
        )
        out.append(pos)
    return out


def _bm_add_swept_tube(bm, points, radii, segs=8, cap_ends=True, closed=False):
    """Append a parallel-transport swept tube directly into an existing BMesh."""
    pts = [Vector(p) for p in points]
    n_pts = len(pts)
    if n_pts < 2:
        return

    tans = []
    for i in range(n_pts):
        if closed:
            t = pts[(i + 1) % n_pts] - pts[(i - 1) % n_pts]
        elif i == 0:
            t = pts[1] - pts[0]
        elif i == n_pts - 1:
            t = pts[-1] - pts[-2]
        else:
            t = pts[i + 1] - pts[i - 1]
        tans.append(t.normalized() if t.length > 1e-6 else Vector((0, 0, 1)))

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
        r = max(0.0008, r)
        ring = []
        for k in range(segs):
            a = 2.0 * math.pi * k / segs
            ring.append(bm.verts.new(p + (n_vec * math.cos(a) + b_vec * math.sin(a)) * r))
        rings.append(ring)

    ring_pairs = n_pts if closed else (n_pts - 1)
    for i in range(ring_pairs):
        ra = rings[i]
        rb = rings[(i + 1) % n_pts]
        for k in range(segs):
            nk = (k + 1) % segs
            bm.faces.new((ra[k], ra[nk], rb[nk], rb[k]))

    if cap_ends and not closed:
        bm.faces.new(list(reversed(rings[0])))
        bm.faces.new(rings[-1])


def _bm_add_quad_grid(bm, grid, closed_u=False):
    """Build quad faces from a 2D list of BMesh vertices grid[row][col]."""
    rows = len(grid)
    cols = len(grid[0])
    for r in range(rows - 1):
        c_end = cols if closed_u else (cols - 1)
        for c in range(c_end):
            nc = (c + 1) % cols
            bm.faces.new((grid[r][c], grid[r][nc], grid[r + 1][nc], grid[r + 1][c]))


def _bm_add_bent_ibeam(bm, points, twists_deg, flange_w=0.042, beam_h=0.052, thick=0.010):
    """
    Sweep an authentic 12-vertex rolled-steel I-beam cross-section along a curved,
    magnetically twisted 3D spine! Produces crisp hard-surface girder gleams.
    """
    pts = [Vector(p) for p in points]
    n_pts = len(pts)
    if n_pts < 2:
        return

    hw = flange_w * 0.5
    hh = beam_h * 0.5
    tw = thick * 0.5
    ft = thick

    profile = [
        (-hw, -hh), (hw, -hh), (hw, -hh + ft), (tw, -hh + ft),
        (tw, hh - ft), (hw, hh - ft), (hw, hh), (-hw, hh),
        (-hw, hh - ft), (-tw, hh - ft), (-tw, -hh + ft), (-hw, -hh + ft),
    ]

    tans = []
    for i in range(n_pts):
        if i == 0:
            t = pts[1] - pts[0]
        elif i == n_pts - 1:
            t = pts[-1] - pts[-2]
        else:
            t = pts[i + 1] - pts[i - 1]
        tans.append(t.normalized() if t.length > 1e-6 else Vector((0, 0, 1)))

    ref = Vector((0, 0, 1)) if abs(tans[0].z) < 0.85 else Vector((1, 0, 0))
    n_vec = tans[0].cross(ref).normalized()
    b_vec = tans[0].cross(n_vec).normalized()

    rings = []
    for i, p in enumerate(pts):
        if i > 0:
            q = tans[i - 1].rotation_difference(tans[i])
            n_vec = (q @ n_vec).normalized()
            b_vec = tans[i].cross(n_vec).normalized()
        ang = math.radians(twists_deg[i] if isinstance(twists_deg, (list, tuple)) else twists_deg)
        ca, sa = math.cos(ang), math.sin(ang)
        u_ax = n_vec * ca + b_vec * sa
        v_ax = -n_vec * sa + b_vec * ca
        ring = [bm.verts.new(p + u_ax * pu + v_ax * pv) for (pu, pv) in profile]
        rings.append(ring)

    n_prof = len(profile)
    for i in range(n_pts - 1):
        ra, rb = rings[i], rings[i + 1]
        for k in range(n_prof):
            nk = (k + 1) % n_prof
            bm.faces.new((ra[k], ra[nk], rb[nk], rb[k]))

    for end_ring, flip in ((rings[0], True), (rings[-1], False)):
        quads = [
            (end_ring[0], end_ring[1], end_ring[2], end_ring[11]),
            (end_ring[10], end_ring[3], end_ring[4], end_ring[9]),
            (end_ring[8], end_ring[5], end_ring[6], end_ring[7]),
        ]
        for qv in quads:
            bm.faces.new(tuple(reversed(qv)) if flip else qv)


class _BodySurfaceProjector:
    """
    BVHTree wrapper around a character body mesh that ray-marches cleanly past raised
    arms/limbs to project armor shells, belts, pauldrons, and raised 3D emblems flush
    onto exact torso/limb surfaces with reliable outward normals.
    """
    def __init__(self, body_obj, skel):
        bpy.context.view_layer.update()
        depsgraph = bpy.context.evaluated_depsgraph_get()
        self.body_obj = body_obj
        self.skel = skel
        self.mw = body_obj.matrix_world.copy()
        self.inv_mw = self.mw.inverted_safe()
        self.rot3 = self.mw.to_3x3()
        self.inv_rot3 = self.inv_mw.to_3x3()
        self.tree = BVHTree.FromObject(body_obj, depsgraph)

    def project_ray(self, target_center, out_dir, start_dist=0.34, skip_bones=None, fallback_dist=0.14):
        """Cast inward from target_center + out_dir * start_dist toward target_center."""
        c = Vector(target_center)
        od = Vector(out_dir).normalized()
        in_dir_w = -od
        in_dir_l = (self.inv_rot3 @ in_dir_w).normalized()
        cur_origin = c + od * start_dist
        rem_dist = start_dist + 0.02

        best_pt = None
        best_norm = od
        first_front_pt = None
        first_front_norm = od

        for _ in range(5):
            if rem_dist <= 0.01:
                break
            loc_l, norm_l, _idx, hit_d = self.tree.ray_cast(self.inv_mw @ cur_origin, in_dir_l, rem_dist)
            if loc_l is None:
                break
            hit_w = self.mw @ loc_l
            radial_proj = (hit_w - c).dot(od)
            if radial_proj <= 0.012:
                # Crossed past centerline into opposite side of torso — stop marching!
                break
            norm_w = (self.rot3 @ norm_l).normalized()
            if norm_w.dot(od) < 0.0:
                norm_w = -norm_w
            if first_front_pt is None:
                first_front_pt = hit_w
                first_front_norm = norm_w
            if skip_bones:
                bname, _, _ = self.skel.closest_bone(hit_w)
                if bname in skip_bones:
                    step = hit_d + 0.018
                    cur_origin = cur_origin + in_dir_w * step
                    rem_dist -= step
                    continue
            best_pt = hit_w
            best_norm = norm_w
            break

        if best_pt is None and first_front_pt is not None:
            best_pt, best_norm = first_front_pt, first_front_norm

        if best_pt is None:
            probe = c + od * fallback_dist
            loc_l, norm_l, _idx, _d = self.tree.find_nearest(self.inv_mw @ probe)
            if loc_l is not None:
                best_pt = self.mw @ loc_l
                best_norm = (self.rot3 @ norm_l).normalized()
                if best_norm.dot(od) < 0.0:
                    best_norm = od
            else:
                best_pt = probe
                best_norm = od
        return best_pt, best_norm


def _bm_add_surface_ribbon(bm, surf_pts, surf_norms, widths, lift_outer=0.0115, lift_inner=0.0028):
    """
    Append a watertight, beveled 3D raised strap/spider-leg ribbon hugging a surface curve.
    Sits strictly outside the underlying surface (lift_inner .. lift_outer) with crisp edges.
    """
    n_pts = len(surf_pts)
    if n_pts < 2:
        return
    rings = []
    for i in range(n_pts):
        p = surf_pts[i]
        n = surf_norms[i].normalized()
        if i == 0:
            tan = surf_pts[1] - surf_pts[0]
        elif i == n_pts - 1:
            tan = surf_pts[-1] - surf_pts[-2]
        else:
            tan = surf_pts[i + 1] - surf_pts[i - 1]
        if tan.length < 1e-6:
            tan = Vector((0, 0, 1))
        else:
            tan = tan.normalized()
        lat = tan.cross(n)
        if lat.length < 1e-5:
            lat = Vector((1, 0, 0)).cross(n)
        lat = lat.normalized()

        w = widths[i] if isinstance(widths, (list, tuple)) else widths
        w = max(0.0018, w)
        # 4-vertex beveled trapezoid cross-section (crisp sculpted ridge + clean seating)
        v_top_l = bm.verts.new(p + n * lift_outer - lat * (w * 0.68))
        v_top_r = bm.verts.new(p + n * lift_outer + lat * (w * 0.68))
        v_bot_r = bm.verts.new(p + n * lift_inner + lat * w)
        v_bot_l = bm.verts.new(p + n * lift_inner - lat * w)
        rings.append((v_top_l, v_top_r, v_bot_r, v_bot_l))

    for i in range(n_pts - 1):
        ra = rings[i]
        rb = rings[i + 1]
        for k in range(4):
            nk = (k + 1) % 4
            bm.faces.new((ra[k], ra[nk], rb[nk], rb[k]))

    bm.faces.new((rings[0][3], rings[0][2], rings[0][1], rings[0][0]))
    bm.faces.new((rings[-1][0], rings[-1][1], rings[-1][2], rings[-1][3]))


# ---------------------------------------------------------------------------
# 1. VILLAIN MAGNETO — MASTER OF MAGNETISM
# ---------------------------------------------------------------------------

def _build_magneto_helmet_and_eyes(head, s, m_crimson_metal, m_violet_metal):
    """
    Sculpt Magneto's iconic glossy metallic crimson-and-violet winged helmet scaled
    strictly to `head.length / 0.180` so his real sculpted brow & recessed eyes shine cleanly:
      - Contoured skull-hugging dome & flared nape guard (solidified strictly outward!)
      - Sharp angular downward brow V-peak lifted cleanly above his sculpted eyebrows
      - Crisp forward-curving cheek/jaw armor wings framing his stern face cleanly
      - Royal-violet metallic rim piping, cheek-wing border & central crown crest
    """
    objs = []
    s = head.length / 0.180
    head_center = head.point(0.54, 0.0, 0.0)

    def _helmet_rim_t(abs_phi):
        if abs_phi < 0.36:
            u = abs_phi / 0.36
            return 0.54 + 0.16 * (u ** 0.85)
        elif abs_phi < 0.78:
            u = (abs_phi - 0.36) / 0.42
            return 0.70 - 0.25 * (u * u * (3.0 - 2.0 * u))
        elif abs_phi < 1.35:
            u = (abs_phi - 0.78) / 0.57
            return 0.45 - 0.22 * (u * u * (3.0 - 2.0 * u))
        else:
            u = (abs_phi - 1.35) / (math.pi - 1.35)
            return 0.23 - 0.07 * math.sin(u * math.pi * 0.5)

    def _helmet_surface_pt(phi, v):
        abs_phi = abs(phi)
        t_rim = _helmet_rim_t(abs_phi)
        t_top = 1.08
        t = t_rim + (t_top - t_rim) * v

        crown_rad = math.sin(min(1.0, max(0.0, (1.0 - v) * 0.94 + 0.06)) * math.pi * 0.52)
        base_rx = 0.075 * s
        base_fy = 0.089 * s

        brow_push = 0.011 * s * math.exp(-((abs_phi / 0.32) ** 2)) * ((1.0 - v) ** 1.5)
        nape_flare = 0.011 * s * max(0.0, (abs_phi - 1.8) / 1.34) * ((1.0 - v) ** 1.6)
        side_bulge = 1.0 + 0.06 * math.sin(v * math.pi)

        rx = math.sin(phi) * (base_rx * side_bulge + nape_flare * 0.5) * crown_rad
        fy = math.cos(phi) * (base_fy * side_bulge + nape_flare) * crown_rad + brow_push - 0.004 * s
        return head.point(t, rx, fy)

    # A) Main Glossy Metallic Crimson Helmet Dome
    bm_dome = bmesh.new()
    n_phi = 26
    n_v = 7
    grid = []
    for iv in range(n_v):
        v = iv / (n_v - 1)
        if iv == n_v - 1:
            v = 0.96
        row = []
        for ip in range(n_phi):
            phi = -math.pi + (2.0 * math.pi * ip) / n_phi
            row.append(bm_dome.verts.new(_helmet_surface_pt(phi, v)))
        grid.append(row)
    _bm_add_quad_grid(bm_dome, grid, closed_u=True)
    crown_v = bm_dome.verts.new(head.point(1.086, 0.0, -0.004 * s))
    top_row = grid[-1]
    for ip in range(n_phi):
        nip = (ip + 1) % n_phi
        bm_dome.faces.new((top_row[ip], top_row[nip], crown_v))

    objs.append(_finalize_bmesh(
        "MagnetoHelmetDome", bm_dome, m_crimson_metal,
        smooth=True, solidify=0.010 * s, solidify_offset=1.0, orient_from=head_center,
    ))

    # B) Crisp Forward-Curving Cheek/Jaw Armor Wings (separate outward-oriented plates!)
    for side, sign in [("L", -1.0), ("R", 1.0)]:
        bm_wing = bmesh.new()
        wing_stations = [
            (0.52, 0.44, 0.076, 0.069, -0.008, 0.050),
            (0.42, 0.34, 0.076, 0.063, -0.002, 0.066),
            (0.30, 0.23, 0.072, 0.053,  0.008, 0.076),
            (0.20, 0.14, 0.064, 0.046,  0.024, 0.080),
            (0.14, 0.09, 0.054, 0.042,  0.044, 0.078),
        ]
        wing_plate = []
        for t_bk, t_fr, rx_bk, rx_fr, fy_bk, fy_fr in wing_stations:
            row_p = []
            for ic in range(4):
                u = ic / 3.0
                t_val = t_bk + (t_fr - t_bk) * u
                bulge = 0.006 * s * math.sin(u * math.pi)
                rx_val = (rx_bk + (rx_fr - rx_bk) * (u ** 1.15)) * s + bulge
                fy_val = (fy_bk + (fy_fr - fy_bk) * (u ** 0.90)) * s
                row_p.append(bm_wing.verts.new(head.point(t_val, sign * rx_val, fy_val)))
            wing_plate.append(row_p)
        _bm_add_quad_grid(bm_wing, wing_plate, closed_u=False)
        objs.append(_finalize_bmesh(
            f"MagnetoHelmetWing_{side}", bm_wing, m_crimson_metal,
            smooth=True, solidify=0.009 * s, solidify_offset=1.0,
            orient_from=head.point(0.30, 0.0, 0.015 * s),
        ))

    # C) Royal-Violet Metallic Rim Piping, Cheek-Wing Borders & Crown Crest Fin!
    bm_trim = bmesh.new()
    rim_pts = []
    rim_rads = []
    for ip in range(n_phi):
        phi = -math.pi + (2.0 * math.pi * ip) / n_phi
        p_rim = _helmet_surface_pt(phi, 0.0)
        out_dir = head.basis @ Vector((math.sin(phi), -math.cos(phi), 0.0))
        rim_pts.append(p_rim + out_dir * (0.008 * s))
        rad = 0.0095 * s if abs(phi) < 0.75 else 0.0078 * s
        rim_rads.append(rad)
    _bm_add_swept_tube(bm_trim, rim_pts, rim_rads, segs=7, closed=True)

    for sign in (-1.0, 1.0):
        cheek_edge_pts = [
            head.point(0.56, sign * 0.071 * s, 0.044 * s),
            head.point(0.42, sign * 0.065 * s, 0.061 * s),
            head.point(0.28, sign * 0.055 * s, 0.074 * s),
            head.point(0.14, sign * 0.046 * s, 0.080 * s),
            head.point(0.08, sign * 0.051 * s, 0.066 * s),
            head.point(0.13, sign * 0.067 * s, 0.039 * s),
            head.point(0.22, sign * 0.078 * s, 0.008 * s),
        ]
        cheek_rads = [0.0072 * s, 0.0080 * s, 0.0082 * s, 0.0072 * s, 0.0068 * s, 0.0072 * s, 0.0075 * s]
        _bm_add_swept_tube(bm_trim, cheek_edge_pts, cheek_rads, segs=7, cap_ends=True)

    crest_pts = [
        head.point(0.53, 0.0, 0.102 * s),
        head.point(0.68, 0.0, 0.102 * s),
        head.point(0.86, 0.0, 0.082 * s),
        head.point(1.03, 0.0, 0.042 * s),
        head.point(1.11, 0.0, -0.012 * s),
        head.point(1.00, 0.0, -0.066 * s),
        head.point(0.76, 0.0, -0.096 * s),
    ]
    crest_rads = [0.0055 * s, 0.0088 * s, 0.0098 * s, 0.0092 * s, 0.0085 * s, 0.0078 * s, 0.0062 * s]
    _bm_add_swept_tube(bm_trim, crest_pts, crest_rads, segs=7, cap_ends=True)
    objs.append(_finalize_bmesh("MagnetoHelmetTrim", bm_trim, m_violet_metal, smooth=True))

    return objs


def _build_magneto_yoke_collar_and_pauldrons(body_obj, proj, skel, s, b, m_violet_armor, m_collar_violet, m_violet_metal, m_crimson_metal):
    """
    Build Magneto's crisp physical 3D royal-violet upper armor:
      1. Form-fitting BVH-projected 3D Chest/Back V-Yoke (zero blurry vertex-painted edges!)
         with crisp metallic royal-violet border piping along its front & rear V-hem
      2. Layered sculpted 3D Shoulder Pauldrons capping both raised deltoids cleanly
      3. Iconic tall sweeping royal-violet High Standing Collar anchored directly onto the yoke
         with crisp metallic crimson crest piping & cape shoulder clasps!
    """
    chest = skel.b("chest")
    neck = skel.b("neck")
    forearm_bones = {"farm_L", "farm_R", "hand_L", "hand_R"}
    objs = []

    # 1) Sculpted 3D Royal-Violet Chest & Upper-Back V-Yoke (BVH-fitted over crimson suit!)
    bm_yoke = bmesh.new()
    n_phi = 28
    n_v = 7
    yoke_grid = []
    lower_rim_pts = []

    right_c = chest.basis @ Vector((1, 0, 0))
    fwd_c = chest.basis @ Vector((0, -1, 0))

    for iv in range(n_v):
        v = iv / (n_v - 1)  # 0 = lower V-cut armor hem -> 1 = neck/collar seat
        row = []
        for ip in range(n_phi):
            phi = -math.pi + (2.0 * math.pi * ip) / n_phi
            abs_phi = abs(phi)
            # Front V plunges dramatically down to sternum (tc=0.30); sweeps high over shoulders (tc=0.78);
            # Rear V drops cleanly across upper back (tc=0.44) to seat the cape seamlessly!
            if abs_phi <= math.pi * 0.5:
                u = abs_phi / (math.pi * 0.5)
                t_low = 0.30 + 0.48 * (u ** 1.15)
            else:
                u = (abs_phi - math.pi * 0.5) / (math.pi * 0.5)
                t_low = 0.78 - 0.34 * (u ** 1.15)
            t_high = 0.96
            tc = t_low + (t_high - t_low) * v

            c_pt = chest.point(tc, 0.0, 0.0)
            out_dir = (right_c * math.sin(phi) + fwd_c * math.cos(phi)).normalized()
            hit_pt, hit_norm = proj.project_ray(c_pt, out_dir, start_dist=0.30 * s, skip_bones=forearm_bones)
            pt_lifted = hit_pt + hit_norm * (0.009 * s)
            row.append(bm_yoke.verts.new(pt_lifted))
            if iv == 0:
                lower_rim_pts.append(hit_pt + hit_norm * (0.017 * s))
        yoke_grid.append(row)

    _bm_add_quad_grid(bm_yoke, yoke_grid, closed_u=True)
    yoke_obj = _finalize_bmesh(
        "MagnetoChestYoke", bm_yoke, m_violet_armor,
        smooth=True, orient_from=chest.point(0.68, 0.0, 0.0),
    )
    _solidify_outward_after_clearance(yoke_obj, [body_obj], min_gap=0.0085, thickness=0.011 * s, smooth_iters=3)
    objs.append(yoke_obj)

    # Crisp raised metallic royal-violet border piping tracing the exact front & rear V-yoke hem!
    bm_ytrim = bmesh.new()
    _bm_add_swept_tube(bm_ytrim, lower_rim_pts, 0.0082 * s, segs=7, closed=True)
    ytrim_obj = _finalize_bmesh("MagnetoYokeRim", bm_ytrim, m_violet_metal, smooth=True)
    enforce_body_clearance(ytrim_obj, [body_obj], min_gap=0.010, smooth_iters=0)
    objs.append(ytrim_obj)

    # 2) Sculpted 3D Royal-Violet Layered Shoulder Pauldrons capping both raised deltoids!
    for side, sign in [("L", -1.0), ("R", 1.0)]:
        ua = skel.b(f"uarm_{side}")
        bm_pd = bmesh.new()
        n_t = 6
        n_a = 9
        pd_grid = []
        u_right = ua.basis @ Vector((1, 0, 0))
        u_fwd = ua.basis @ Vector((0, -1, 0))
        u_up = ua.basis @ Vector((0, 0, 1))
        for it in range(n_t):
            vt = it / (n_t - 1)
            # Sweeps from upper shoulder socket crest down over outer deltoid cap
            t_arm = -0.06 + 0.42 * vt
            c_arm = ua.point(t_arm, 0.0, 0.0)
            # Slightly flare outer lower pauldron lip for aristocratic comic-armor silhouette
            flare = 0.010 * s * (vt ** 1.6)
            row = []
            for ia in range(n_a):
                # Wrap smoothly from front deltoid (-82 deg) over outer deltoid cap (0 deg) to rear deltoid (+82 deg)
                ang = ((ia / (n_a - 1)) * 2.0 - 1.0) * math.radians(84)
                out_dir = (
                    u_right * (sign * math.cos(ang))
                    + u_fwd * math.sin(ang)
                    + u_up * (0.38 * (1.0 - vt))
                ).normalized()
                hit_pt, hit_norm = proj.project_ray(c_arm, out_dir, start_dist=0.22 * s, fallback_dist=0.065 * s)
                row.append(bm_pd.verts.new(hit_pt + hit_norm * (0.010 * s + flare)))
            pd_grid.append(row)
        _bm_add_quad_grid(bm_pd, pd_grid, closed_u=False)
        pd_obj = _finalize_bmesh(
            f"MagnetoPauldron_{side}", bm_pd, m_violet_armor,
            smooth=True, orient_from=ua.point(0.14, 0.0, 0.0),
        )
        _solidify_outward_after_clearance(pd_obj, [body_obj], min_gap=0.010, thickness=0.011 * s, smooth_iters=2)
        objs.append(pd_obj)

    # 3) Iconic Tall Flared Royal-Violet High Standing Collar anchored into the yoke!
    bm_col = bmesh.new()
    n_u = 15
    n_vc = 6
    col_grid = []
    for iv in range(n_vc):
        v = iv / (n_vc - 1)
        row = []
        for iu in range(n_u):
            u = (iu / (n_u - 1)) * 2.0 - 1.0
            ang = u * math.radians(114)
            height_prof = 0.06 + 0.94 * (math.cos(u * math.pi * 0.48) ** 0.72)
            rad_x = (0.098 + 0.084 * (v ** 1.15) * height_prof) * s
            rad_y = (0.088 + 0.070 * (v ** 1.20) * height_prof) * s
            rx = math.sin(ang) * rad_x
            fy = -math.cos(ang) * rad_y - 0.008 * s
            z_lift = (-0.012 + 0.180 * v * height_prof) * s
            p = chest.point(0.90, rx, fy) + neck.basis @ Vector((0.0, 0.0, z_lift))
            row.append(bm_col.verts.new(p))
        col_grid.append(row)
    _bm_add_quad_grid(bm_col, col_grid, closed_u=False)
    collar_obj = _finalize_bmesh(
        "MagnetoHighCollar", bm_col, m_collar_violet,
        smooth=True, orient_from=neck.point(0.50, 0.0, 0.02 * s),
    )
    _solidify_outward_after_clearance(
        collar_obj, [body_obj], min_gap=0.015, thickness=0.013 * s,
        push_bias=Vector((0, 1, 0.2)), smooth_iters=2,
    )
    objs.append(collar_obj)

    # Crisp metallic crimson crest piping along upper collar rim
    bm_pip = bmesh.new()
    pip_pts = []
    for iu in range(n_u):
        u = (iu / (n_u - 1)) * 2.0 - 1.0
        ang = u * math.radians(114)
        height_prof = 0.06 + 0.94 * (math.cos(u * math.pi * 0.48) ** 0.72)
        rx = math.sin(ang) * (0.098 + 0.084 * height_prof) * s
        fy = -math.cos(ang) * (0.088 + 0.070 * height_prof) * s - 0.008 * s
        z_lift = (-0.012 + 0.180 * height_prof) * s
        pip_pts.append(chest.point(0.90, rx, fy) + neck.basis @ Vector((0.0, 0.0, z_lift)))
    _bm_add_swept_tube(bm_pip, pip_pts, 0.0075 * s, segs=7, cap_ends=True)
    pip_obj = _finalize_bmesh("MagnetoCollarRim", bm_pip, m_crimson_metal, smooth=True)
    enforce_body_clearance(pip_obj, [body_obj], min_gap=0.016, push_bias=Vector((0, 1, 0.2)), smooth_iters=0)
    objs.append(pip_obj)

    # 4) Sculpted Metallic Crimson Shoulder Cape Clasps pinning collar & yoke cleanly!
    for side, sign in [("L", -1.0), ("R", 1.0)]:
        c_origin = chest.point(0.84, sign * 0.112 * b * s, 0.0)
        hit_pt, hit_norm = proj.project_ray(c_origin, fwd_c * 0.88 + right_c * (sign * 0.45), start_dist=0.25 * s, skip_bones=forearm_bones)
        clasp_pos = hit_pt + hit_norm * (0.022 * s)
        clasp_rot = chest.basis @ rot_deg(76, 0, sign * -18)
        objs.append(add_faceted_cylinder(
            f"MagnetoCapeClasp_{side}",
            clasp_pos, 0.028 * s, 0.022 * s, 0.016 * s,
            clasp_rot, m_crimson_metal, segs=14, bevel=0.003,
        ))

    return objs, yoke_obj


def _build_magneto_belt_gauntlets_and_boots(body_obj, proj, skel, s, b, m_violet_armor, m_violet_metal, m_crimson_metal):
    """
    Build crisp physical 3D royal-violet lower armor & cuffs with ZERO blurry paint seams:
      1. Sculpted BVH-fitted Royal-Violet Metallic Waist Belt + geometric Crimson-Metal Buckle & side clasps
      2. Sleek Flared Royal-Violet Wrist Gauntlets via `add_fitted_bone_collar`
      3. Sleek Knee-High Cuffed Royal-Violet Boots via `add_fitted_bone_collar` + sculpted V-front knee cuffs!
    """
    abd = skel.b("abdomen")
    objs = []

    # 1) Sculpted Contoured Royal-Violet Metallic Waist Belt (classic V-dip at front center!)
    bm_belt = bmesh.new()
    n_phi = 24
    n_v = 5
    belt_grid = []
    right_a = abd.basis @ Vector((1, 0, 0))
    fwd_a = abd.basis @ Vector((0, -1, 0))
    belt_top_pts = []
    belt_bot_pts = []

    for iv in range(n_v):
        v = iv / (n_v - 1)  # 0 = lower belt rim -> 1 = upper belt rim
        row = []
        for ip in range(n_phi):
            phi = -math.pi + (2.0 * math.pi * ip) / n_phi
            front_v = max(0.0, math.cos(phi)) ** 2.4
            t_bot = -0.05 - 0.14 * front_v
            t_top = 0.28 - 0.04 * front_v
            ta = t_bot + (t_top - t_bot) * v
            c_pt = abd.point(ta, 0.0, 0.0)
            out_dir = (right_a * math.sin(phi) + fwd_a * math.cos(phi)).normalized()
            hit_pt, hit_norm = proj.project_ray(c_pt, out_dir, start_dist=0.28 * s)
            pt = hit_pt + hit_norm * (0.010 * s)
            row.append(bm_belt.verts.new(pt))
            if iv == 0:
                belt_bot_pts.append(hit_pt + hit_norm * (0.020 * s))
            elif iv == n_v - 1:
                belt_top_pts.append(hit_pt + hit_norm * (0.020 * s))
        belt_grid.append(row)

    _bm_add_quad_grid(bm_belt, belt_grid, closed_u=True)
    belt_obj = _finalize_bmesh(
        "MagnetoBelt", bm_belt, m_violet_metal,
        smooth=True, orient_from=abd.point(0.10, 0.0, 0.0),
    )
    _solidify_outward_after_clearance(belt_obj, [body_obj], min_gap=0.010, thickness=0.013 * s, smooth_iters=2)
    objs.append(belt_obj)

    # Metallic crimson belt trim rails + geometric front centerpiece buckle & side clasps!
    bm_btrim = bmesh.new()
    _bm_add_swept_tube(bm_btrim, belt_top_pts, 0.0052 * s, segs=6, closed=True)
    _bm_add_swept_tube(bm_btrim, belt_bot_pts, 0.0052 * s, segs=6, closed=True)
    btrim_obj = _finalize_bmesh("MagnetoBeltTrim", bm_btrim, m_crimson_metal, smooth=True)
    enforce_body_clearance(btrim_obj, [body_obj], min_gap=0.012, smooth_iters=0)
    objs.append(btrim_obj)

    buck_hit, buck_norm = proj.project_ray(abd.point(0.08, 0.0, 0.0), fwd_a, start_dist=0.28 * s)
    objs.append(add_faceted_box(
        "MagnetoBeltBuckle",
        buck_hit + buck_norm * (0.024 * s),
        (0.068 * s, 0.024 * s, 0.056 * s),
        abd.basis,
        m_crimson_metal,
        bevel=0.005,
        smooth=False,
    ))
    for side, sign in [("L", -1.0), ("R", 1.0)]:
        pod_dir = (right_a * (sign * 0.78) + fwd_a * 0.62).normalized()
        pod_hit, pod_norm = proj.project_ray(abd.point(0.11, 0.0, 0.0), pod_dir, start_dist=0.28 * s)
        objs.append(add_faceted_box(
            f"MagnetoBeltClasp_{side}",
            pod_hit + pod_norm * (0.022 * s),
            (0.030 * s, 0.018 * s, 0.036 * s),
            abd.basis @ rot_deg(0, 0, sign * -48),
            m_crimson_metal,
            bevel=0.003,
            smooth=False,
        ))

    # 2) Flared Royal-Violet Wrist Gauntlets (`add_fitted_bone_collar`) on BOTH forearms!
    for side in ("L", "R"):
        fa = skel.b(f"farm_{side}")
        g_sleeve = add_fitted_bone_collar(
            f"MagnetoGauntletSleeve_{side}",
            fa, 0.44, 0.96, 0.049 * b * s, 0.036 * b * s,
            m_violet_armor, segs=18, rx_ratio=1.02, thickness=0.0085 * s,
        )
        enforce_body_clearance(g_sleeve, [body_obj], min_gap=0.005, smooth_iters=0)
        objs.append(g_sleeve)

        g_flare = add_fitted_bone_collar(
            f"MagnetoGauntletCuff_{side}",
            fa, 0.35, 0.50, 0.061 * b * s, 0.050 * b * s,
            m_violet_metal, segs=18, rx_ratio=1.02, thickness=0.009 * s,
        )
        enforce_body_clearance(g_flare, [body_obj], min_gap=0.007, smooth_iters=0)
        objs.append(g_flare)

        g_band = add_fitted_bone_collar(
            f"MagnetoGauntletBand_{side}",
            fa, 0.48, 0.55, 0.055 * b * s, 0.053 * b * s,
            m_crimson_metal, segs=18, rx_ratio=1.02, thickness=0.0055 * s,
        )
        enforce_body_clearance(g_band, [body_obj], min_gap=0.008, smooth_iters=0)
        objs.append(g_band)

    # 3) Sleek Knee-High Cuffed Royal-Violet Boots (BVH-fitted shin sleeve + sculpted V-front knee cuffs!)
    boot_objs = []
    for side in ("L", "R"):
        sh = skel.b(f"shin_{side}")
        right_s = sh.basis @ Vector((1, 0, 0))
        fwd_s = sh.basis @ Vector((0, -1, 0))

        # Smooth form-fitting knee-to-ankle shin greave cleared cleanly over bulging calf BEFORE outward solidify!
        bm_bs = bmesh.new()
        n_seg = 18
        bs_grid = []
        for iv in range(6):
            frac = iv / 5.0
            ts = 0.18 + 0.74 * frac
            c_sh = sh.point(ts, 0.0, 0.0)
            row = []
            for k in range(n_seg):
                a = 2.0 * math.pi * k / n_seg
                out_dir = (right_s * math.cos(a) + fwd_s * math.sin(a)).normalized()
                hit_pt, hit_norm = proj.project_ray(c_sh, out_dir, start_dist=0.16 * s, fallback_dist=0.052 * b * s)
                row.append(bm_bs.verts.new(hit_pt + hit_norm * (0.0075 * s)))
            bs_grid.append(row)
        _bm_add_quad_grid(bm_bs, bs_grid, closed_u=True)
        b_sleeve = _finalize_bmesh(
            f"MagnetoBootSleeve_{side}", bm_bs, m_violet_armor,
            smooth=True, orient_from=sh.point(0.55, 0.0, 0.0),
        )
        _solidify_outward_after_clearance(b_sleeve, [body_obj], min_gap=0.007, thickness=0.009 * s, smooth_iters=2)
        objs.append(b_sleeve)
        boot_objs.append(b_sleeve)

        # Classic comic-book flared V-peak knee-high boot cuff framing the patella!
        bm_cuff = bmesh.new()
        cuff_grid = []
        for iv, (t_base, r_x, r_y, lift_w) in enumerate([
            (0.06, 0.068 * b * s, 0.074 * s, 1.0),
            (0.14, 0.062 * b * s, 0.068 * s, 0.50),
            (0.24, 0.058 * b * s, 0.064 * s, 0.0),
        ]):
            row = []
            for k in range(n_seg):
                a = 2.0 * math.pi * k / n_seg
                ca, sa = math.cos(a), math.sin(a)
                # Sharp classic upward V-peak on front knee (+fwd -> sa > 0)
                front_v = -0.10 * (max(0.0, sa) ** 2.2) * lift_w
                p = sh.point(t_base + front_v, 0.0, 0.0) + right_s * (ca * r_x) + fwd_s * (sa * r_y)
                row.append(bm_cuff.verts.new(p))
            cuff_grid.append(row)
        _bm_add_quad_grid(bm_cuff, cuff_grid, closed_u=True)
        b_cuff = _finalize_bmesh(
            f"MagnetoBootCuff_{side}", bm_cuff, m_violet_metal,
            smooth=True, orient_from=sh.point(0.15, 0.0, 0.0),
        )
        _solidify_outward_after_clearance(b_cuff, [body_obj], min_gap=0.011, thickness=0.0095 * s, smooth_iters=2)
        objs.append(b_cuff)
        boot_objs.append(b_cuff)

        # Sleek metallic crimson trim ring hugging right below the knee cuff!
        bm_bb = bmesh.new()
        band_pts = []
        c_band = sh.point(0.25, 0.0, 0.0)
        for k in range(n_seg):
            a = 2.0 * math.pi * k / n_seg
            out_dir = (right_s * math.cos(a) + fwd_s * math.sin(a)).normalized()
            hit_pt, hit_norm = proj.project_ray(c_band, out_dir, start_dist=0.16 * s, fallback_dist=0.055 * b * s)
            band_pts.append(hit_pt + hit_norm * (0.018 * s))
        _bm_add_swept_tube(bm_bb, band_pts, 0.0055 * s, segs=6, closed=True)
        b_band = _finalize_bmesh(f"MagnetoBootBand_{side}", bm_bb, m_crimson_metal, smooth=True)
        enforce_body_clearance(b_band, [body_obj], min_gap=0.010, smooth_iters=0)
        objs.append(b_band)

    return objs, belt_obj, boot_objs


def _build_magneto_electromagnetic_stand(skel, body_obj, cape_obj, s, m_energy_base, m_energy_ring, m_hand_ring, m_steel):
    """
    Sleek collectible Electromagnetic Levitation Stand anchored cleanly at z=0.0:
      - Low-profile translucent glowing magenta base disc (z=0.0..0.036) + slender curved
        translucent levitation pylon gently supporting Magneto's extended right boot heel
      - 5 smooth concentric translucent magenta electromagnetic energy rings swirling cleanly
        beneath his boots & widening gracefully around his lower hover field (ZERO leg clipping!)
      - 2 graceful Catmull-Rom helical energy trails rising along the outer perimeter
      - 2 crisp bright brushed-steel curved miniature I-beam girders + 4 beveled steel shards
        orbiting smoothly around the OUTER magnetic field (NEVER stabbing through his legs/cape!)
      - Sleek glowing magenta orbital force rings around both outstretched clawed hands!
    """
    objs = []
    foot_R = skel.b("foot_R")
    heel_R = foot_R.point(0.24, 0.0, -0.020 * s)

    # A) Grounded Sleek Translucent Glowing Magenta Energy Base Disc (z=0.0 .. 0.036)
    objs.append(add_faceted_cylinder(
        "MagnetoEnergyBaseDisc",
        Vector((0.0, -0.02, 0.018)),
        0.315, 0.285, 0.036,
        None, m_energy_base, segs=28, bevel=0.006, smooth=True,
    ))

    # Slender graceful translucent levitation pylon connecting base center cleanly to extended right heel
    pylon_ctrl = [
        Vector((0.01, -0.02, 0.024)),
        Vector((0.03,  0.00, 0.095)),
        Vector((heel_R.x * 0.65, heel_R.y * 0.65, heel_R.z * 0.62)),
        Vector((heel_R.x, heel_R.y, max(0.16, heel_R.z))),
    ]
    pylon_pts = _catmull_rom_chain(pylon_ctrl, total_samples=16)
    pylon_rads = [0.068 * ((1.0 - i / 15.0) ** 1.1) + 0.026 for i in range(len(pylon_pts))]
    objs.append(add_tapered_curve_mesh(
        "MagnetoLevitationPylon", pylon_pts, pylon_rads, m_energy_base, segs=12, cap_ends=True,
    ))

    # B) 5 Smooth Concentric Translucent Magenta Electromagnetic Energy Rings swirling beneath boots!
    bm_rings = bmesh.new()
    ring_specs = [
        # (center_xy, z_height, rx, ry, rot_deg_xyz, tube_r, wave_amp)
        (( 0.00, -0.02), 0.044, 0.335, 0.315, (  3,  -2,   0), 0.0115, 0.005),
        (( 0.01, -0.01), 0.105, 0.250, 0.238, ( -7,   5,  18), 0.0105, 0.007),
        (( 0.01, -0.01), 0.168, 0.188, 0.178, (  8,  -7, -14), 0.0095, 0.007),
        (( 0.00, -0.03), 0.235, 0.305, 0.285, (-10,  -8,  28), 0.0090, 0.010),
        (( 0.00, -0.04), 0.315, 0.355, 0.320, ( 11,   9, -22), 0.0080, 0.012),
    ]
    n_loop = 34
    for ri, ((cx, cy), rz, rx, ry, rdeg, tr, wamp) in enumerate(ring_specs):
        rm = rot_deg(*rdeg)
        pts_r = []
        for k in range(n_loop):
            a = 2.0 * math.pi * k / n_loop
            z_w = math.sin(a * 2.0 + ri * 1.1) * wamp
            local_p = Vector((math.cos(a) * rx, math.sin(a) * ry, z_w))
            pts_r.append(Vector((cx, cy, rz)) + rm @ local_p)
        _bm_add_swept_tube(bm_rings, pts_r, tr, segs=8, closed=True)
    rings_obj = _finalize_bmesh("MagnetoEnergyRings", bm_rings, m_energy_ring, smooth=True)
    enforce_body_clearance(rings_obj, [body_obj, cape_obj], min_gap=0.028, smooth_iters=0)
    objs.append(rings_obj)

    # C) 2 Graceful Smooth Helical Translucent Energy Trails along outer orbital perimeter!
    for idx, (a0_deg, r0, r1, z_end) in enumerate([
        (25.0,  0.320, 0.370, 0.42),
        (205.0, 0.315, 0.365, 0.38),
    ]):
        ctrl = []
        for k in range(8):
            t = k / 7.0
            ang = math.radians(a0_deg) + t * 1.15 * 2.0 * math.pi
            rad = r0 + (r1 - r0) * t + 0.018 * math.sin(t * math.pi)
            z = 0.036 + (z_end - 0.036) * t
            ctrl.append(Vector((math.cos(ang) * rad, -0.03 + math.sin(ang) * rad * 0.90, z)))
        pts_s = _catmull_rom_chain(ctrl, total_samples=26)
        rads_s = [0.014 * (1.0 - 0.78 * (i / 25.0) ** 1.3) + 0.0025 for i in range(len(pts_s))]
        rib_obj = add_tapered_curve_mesh(
            f"MagnetoEnergyRibbon_{idx}", pts_s, rads_s, m_energy_ring, segs=8, cap_ends=True,
        )
        enforce_body_clearance(rib_obj, [body_obj, cape_obj], min_gap=0.028, smooth_iters=0)
        objs.append(rib_obj)

    # D) 2 Crisp Bright Brushed-Steel Curved Miniature I-Beams Orbiting Cleanly Outside Legs & Cape!
    bm_beams = bmesh.new()
    girder_specs = [
        # Right outer electromagnetic arc (cleanly outside right leg and in front of cape!)
        (
            [
                (0.30, -0.22, 0.07),
                (0.38, -0.10, 0.19),
                (0.41,  0.04, 0.33),
                (0.36,  0.14, 0.47),
            ],
            [0.0, 22.0, 48.0, 74.0],
            0.034, 0.044, 0.009,
        ),
        # Left outer electromagnetic arc (cleanly outside raised left leg and clear of cape!)
        (
            [
                (-0.31, -0.20, 0.09),
                (-0.39, -0.07, 0.22),
                (-0.42,  0.06, 0.36),
                (-0.36,  0.16, 0.50),
            ],
            [12.0, -18.0, -46.0, -72.0],
            0.034, 0.044, 0.009,
        ),
    ]
    for g_ctrl, twists, fw, bh, th in girder_specs:
        g_pts = _catmull_rom_chain(g_ctrl, total_samples=10)
        g_twists = [twists[0] + (twists[-1] - twists[0]) * (i / 9.0) for i in range(10)]
        _bm_add_bent_ibeam(bm_beams, g_pts, g_twists, flange_w=fw, beam_h=bh, thick=th)
    objs.append(_finalize_bmesh("MagnetoOrbitGirders", bm_beams, m_steel, smooth=False))

    # E) 4 Crisp Beveled Bright Steel Architectural Shards Orbiting Outer Magnetic Field!
    shard_specs = [
        ("MagnetoSteelShard_0", (-0.40, -0.22, 0.68), (0.084, 0.018, 0.042), (24, -34, 38)),
        ("MagnetoSteelShard_1", ( 0.40, -0.18, 0.64), (0.080, 0.018, 0.038), (-28, 26, -46)),
        ("MagnetoSteelShard_2", (-0.43,  0.04, 0.44), (0.074, 0.018, 0.036), (34, 38, -22)),
        ("MagnetoSteelShard_3", ( 0.42,  0.06, 0.36), (0.078, 0.018, 0.038), (-20, -40, 32)),
    ]
    for s_name, loc, sz, rot_d in shard_specs:
        objs.append(add_faceted_box(
            s_name, loc, sz, rot_deg(*rot_d), m_steel, bevel=0.004, smooth=False,
        ))

    # F) Sleek Glowing Magenta Magnetic Force Rings Orbiting BOTH Outstretched 5-Fingered Clawed Hands!
    bm_hrings = bmesh.new()
    for side, sign in [("L", -1.0), ("R", 1.0)]:
        ha = skel.b(f"hand_{side}")
        fwd_h, thumb_h, back_h, palm_h = hand_axes(skel, side)
        center = ha.point(0.75, 0.0, 0.0) + palm_h * (0.048 * s)
        u0 = thumb_h
        v0 = fwd_h
        w0 = palm_h

        for ring_i, (r_u, r_v, tilt_rad, tube_r) in enumerate([
            (0.112 * s, 0.100 * s, math.radians(24 * sign), 0.0072 * s),
            (0.078 * s, 0.088 * s, math.radians(-38 * sign), 0.0060 * s),
        ]):
            pts_r = []
            ct, st = math.cos(tilt_rad), math.sin(tilt_rad)
            ax_a = (u0 * ct + w0 * st).normalized()
            ax_b = (v0 * math.cos(ring_i * 0.7) + w0 * math.sin(ring_i * 0.7)).normalized()
            ax_b = (ax_b - ax_a * ax_b.dot(ax_a)).normalized()
            n_seg_loop = 24
            for k in range(n_seg_loop):
                a = 2.0 * math.pi * k / n_seg_loop
                wob = 1.0 + 0.04 * math.sin(a * 3.0 + ring_i * 1.4)
                pts_r.append(center + (ax_a * (math.cos(a) * r_u) + ax_b * (math.sin(a) * r_v)) * wob)
            _bm_add_swept_tube(bm_hrings, pts_r, tube_r, segs=6, closed=True)

    objs.append(_finalize_bmesh("MagnetoHandForceRings", bm_hrings, m_hand_ring, smooth=True))
    return objs


def build_villain_magneto(models_dir, mobile_dir):
    """
    Build & dual-export MAGNETO (Master of Magnetism — Production Rigged Sculpt):
      - Commanding 8-head regal physique built on `anatomy_sculpt` DQ-skinned heroic rig with
        5-fingered casting claws, real sculpted stern face, silver eyebrows, and recessed mutant eyes!
      - T-pose rigged royal-violet belt, flared wrist gauntlets, and knee-high cuffed boots +
        BVH-fitted 3D royal-violet chest V-yoke, shoulder pauldrons, tall standing collar & clasps!
      - Crisp winged metallic crimson-and-violet helmet framed cleanly above his sculpted brow
      - Gravity-draped wind-swept crimson cape + concentric translucent magenta electromagnetic
        vortex rings & orbiting brushed-steel I-beam girders!
    """
    clear_scene()
    all_objs = []

    # Commanding balanced regal hover pose (natural forward-flexing elbows, wide magnetic command!)
    pose_cfg = {
        "pelvis_offset": (0.0, 0.0, 0.24),
        "pelvis": (-4, 4, -10),
        "spine": (-4, -2, 5),
        "chest": (-5, -2, 6),
        "neck": (6, 0, 0),
        "head": (6, -2, -4),
        # Arms flung wide-forward in imperious magnetic command (zero torso obstruction!)
        "uarm_L_dir": (-0.76, -0.46, -0.46),
        "farm_L_dir": (-0.50, -0.84, 0.20),
        "hand_L_dir": (-0.42, -0.88, 0.22),
        "uarm_R_dir": (0.70, -0.60, -0.38),
        "farm_R_dir": (0.44, -0.88, 0.16),
        "hand_R_dir": (0.36, -0.90, 0.24),
        # Graceful floating legs: left bent heroically mid-air, right extended with pointed toe
        "thigh_L_dir": (-0.22, -0.52, -0.82),
        "shin_L_dir": (-0.14, 0.34, -0.93),
        "foot_L_dir": (-0.10, -0.70, -0.70),
        "thigh_R_dir": (0.16, 0.18, -0.97),
        "shin_R_dir": (0.14, 0.36, -0.92),
        "foot_R_dir": (0.10, -0.62, -0.78),
    }

    # Deep saturated PBR materials (sheen=0.0 prevents pastel white IBL glare!)
    m_body = make_pbr_mat(
        "MagnetoSuitBody", "#a81518", metallic=0.06, roughness=0.44, coat=0.14,
        sheen=0.0, specular=0.18, use_vertex_color=True, mobile_mat_type=0,
    )
    m_crimson_metal = make_pbr_mat(
        "MagnetoHelmetCrimson", "#c81c1c", metallic=0.58, roughness=0.24, coat=0.52,
        mobile_mat_type=1,
    )
    m_violet_metal = make_pbr_mat(
        "MagnetoHelmetViolet", "#6d28d9", metallic=0.52, roughness=0.26, coat=0.48,
        mobile_mat_type=1,
    )
    m_violet_armor = make_pbr_mat(
        "MagnetoVioletArmor", "#6b21a8", metallic=0.28, roughness=0.32, coat=0.34,
        sheen=0.0, mobile_mat_type=0,
    )
    m_cape_crimson = make_pbr_mat(
        "MagnetoCapeCrimson", "#921414", metallic=0.02, roughness=0.62, coat=0.04, sheen=0.0, specular=0.10,
        mobile_mat_type=0,
    )
    m_collar_violet = make_pbr_mat(
        "MagnetoCollarViolet", "#6d28d9", metallic=0.18, roughness=0.38, coat=0.20, sheen=0.0, specular=0.16,
        mobile_mat_type=0,
    )
    m_eye_white = make_pbr_mat(
        "MagnetoEyeWhite", "#f1f5f9", metallic=0.0, roughness=0.14, coat=0.75,
        emission_hex="#e9d5ff", emission_strength=0.45, mobile_mat_type=3,
    )
    m_eye_glow = make_pbr_mat(
        "MagnetoMutantEyeGlow", "#c084fc", metallic=0.0, roughness=0.12, coat=0.80,
        emission_hex="#a855f7", emission_strength=2.2, mobile_mat_type=3,
    )
    m_pupil = make_pbr_mat(
        "MagnetoPupil", "#1e1033", metallic=0.0, roughness=0.18, coat=0.60, mobile_mat_type=0,
    )
    m_brow_silver = make_pbr_mat(
        "MagnetoSilverBrowsMat", "#cbd5e1", metallic=0.04, roughness=0.74, coat=0.0, specular=0.08,
        mobile_mat_type=0,
    )
    m_energy_base = make_pbr_mat(
        "MagnetoEnergyBaseMat", "#d946ef", metallic=0.04, roughness=0.14, coat=0.65,
        emission_hex="#c026d3", emission_strength=1.4, alpha=0.52, mobile_mat_type=4,
    )
    m_energy_ring = make_pbr_mat(
        "MagnetoEnergyRingMat", "#e879f9", metallic=0.04, roughness=0.12, coat=0.72,
        emission_hex="#d946ef", emission_strength=1.9, alpha=0.64, mobile_mat_type=4,
    )
    m_hand_ring = make_pbr_mat(
        "MagnetoHandRingMat", "#f0abfc", metallic=0.04, roughness=0.10, coat=0.75,
        emission_hex="#d946ef", emission_strength=2.2, alpha=0.76, mobile_mat_type=3,
    )
    m_steel = make_pbr_mat(
        "MagnetoBrushedSteel", "#94a3b8", metallic=0.62, roughness=0.26, coat=0.28,
        mobile_mat_type=1,
    )

    def _build_magneto_apose_gear(apose_statue, apose_skel):
        gear = []
        # Snug T-pose V-dip metallic royal-violet waist belt
        gear.append(add_apose_fitted_belt(
            "MagnetoBelt", apose_statue, apose_skel,
            [-0.06, 0.08, 0.24], m_violet_metal, bone_name="spine",
            segs=28, front_dip=0.14, normal_offset=0.0045,
        ))
        # Snug T-pose flared royal-violet gauntlets & knee-high cuffed boots!
        for side in ("L", "R"):
            gear.append(add_apose_fitted_sleeve_or_cuff(
                f"MagnetoGauntlet_{side}", apose_statue, apose_skel, f"farm_{side}",
                [0.36, 0.46, 0.62, 0.80, 0.98], m_violet_armor, segs=20,
                radial_lifts=[0.014, 0.0075, 0.0042, 0.0038, 0.0032],
            ))
            gear.append(add_apose_fitted_sleeve_or_cuff(
                f"MagnetoBoot_{side}", apose_statue, apose_skel, f"shin_{side}",
                [0.10, 0.20, 0.42, 0.68, 0.96], m_violet_armor, segs=20,
                radial_lifts=[0.014, 0.0075, 0.0045, 0.0040, 0.0035],
            ))
        return gear

    # 1) Production Rigged Regal Mutant Body + Recessed Eyes + T-Pose Rigged Belt/Gauntlets/Boots!
    body_obj, face_inserts, rigged_gear, skel = build_rigged_superhero_statue(
        "MagnetoBody",
        archetype="heroic",
        pose_cfg=pose_cfg,
        hand_styles={"L": "claw", "R": "claw"},
        mat_body=m_body,
        mat_eye_white=m_eye_white,
        mat_iris=m_eye_glow,
        mat_maw=m_pupil,
        include_head=True,
        include_eyes=True,
        profile_overrides={"mouth_style": "grim", "brow_scowl": 0.72},
        extra_rigged_objs_fn=_build_magneto_apose_gear,
    )
    s = skel.scale
    b = skel.bulk
    all_objs.append(body_obj)
    all_objs.extend(face_inserts)

    belt_obj = rigged_gear[0]
    boot_objs = []
    for g_obj in rigged_gear:
        enforce_body_clearance(g_obj, [body_obj], min_gap=0.0035 * s, smooth_iters=1)
        sol = g_obj.modifiers.new("ArmorSolid", 'SOLIDIFY')
        sol.thickness = (0.0095 if g_obj is belt_obj else 0.0072) * s
        sol.offset = 1.0
        sol.use_rim = True
        apply_modifiers(g_obj)
        set_smooth(g_obj)
        all_objs.append(g_obj)
        if "Boot" in g_obj.name:
            boot_objs.append(g_obj)

    head_b = skel.b("head")
    chest_b = skel.b("chest")
    neck_b = skel.b("neck")
    abd_b = skel.b("spine")
    hs = head_b.length / 0.180

    # Shared BVH projector for exact zero-clipping 3D armor fitting
    proj = _BodySurfaceProjector(body_obj, skel)

    # 2) Sculpted Silver Eyebrows + Iconic Winged Metallic Crimson-and-Violet Magneto Helmet!
    brows_obj = add_sculpted_eyebrows(
        "MagnetoSilverBrows", body_obj, head_b, m_brow_silver, scowl=0.72, thick_mult=1.08,
    )
    all_objs.append(brows_obj)
    helm_objs = _build_magneto_helmet_and_eyes(head_b, s, m_crimson_metal, m_violet_metal)
    all_objs.extend(helm_objs)

    # 3) Sculpted 3D Royal-Violet Chest Yoke, Shoulder Pauldrons, High Standing Collar & Clasps
    yoke_parts, _yoke_obj = _build_magneto_yoke_collar_and_pauldrons(
        body_obj, proj, skel, s, b, m_violet_armor, m_collar_violet, m_violet_metal, m_crimson_metal,
    )
    all_objs.extend(yoke_parts)

    # 4) Geometric Metallic Crimson Belt Buckle & Side Clasps seated cleanly on T-pose rigged belt!
    right_a = abd_b.basis @ Vector((1, 0, 0))
    fwd_a = abd_b.basis @ Vector((0, -1, 0))
    buck_hit, buck_norm = proj.project_ray(abd_b.point(0.08, 0.0, 0.0), fwd_a, start_dist=0.28 * s)
    buckle_obj = add_faceted_box(
        "MagnetoBeltBuckle",
        buck_hit + buck_norm * (0.018 * s),
        (0.066 * s, 0.022 * s, 0.054 * s),
        abd_b.basis,
        m_crimson_metal,
        bevel=0.005,
        smooth=False,
    )
    all_objs.append(buckle_obj)
    for side, sign in [("L", -1.0), ("R", 1.0)]:
        pod_dir = (right_a * (sign * 0.78) + fwd_a * 0.62).normalized()
        pod_hit, pod_norm = proj.project_ray(abd_b.point(0.11, 0.0, 0.0), pod_dir, start_dist=0.28 * s)
        all_objs.append(add_faceted_box(
            f"MagnetoBeltClasp_{side}",
            pod_hit + pod_norm * (0.016 * s),
            (0.028 * s, 0.016 * s, 0.034 * s),
            abd_b.basis @ rot_deg(0, 0, sign * -48),
            m_crimson_metal,
            bevel=0.003,
            smooth=False,
        ))

    # 5) Gravity-Draped Wind-Swept Crimson Cape anchored snugly into rear of Shoulder Yoke & Collar!
    sh_L_cape = chest_b.point(0.88, -0.175 * b * s, 0.006 * s)
    sh_R_cape = chest_b.point(0.88,  0.175 * b * s, 0.006 * s)
    cape_obj = add_draped_cape(
        "MagnetoCape",
        sh_L_cape,
        sh_R_cape,
        m_cape_crimson,
        length=0.98,
        bottom_width_mult=2.25,
        wind_x=0.22,
        flare_back=0.26,
        folds=4.5,
        fold_depth=0.036,
        thickness=0.015,
        collar_lift=0.0,
        body_objs=[body_obj, belt_obj] + boot_objs,
    )
    all_objs.append(cape_obj)

    # 6) Sleek Concentric Translucent Magenta Electromagnetic Energy Stand + Orbiting Steel Girders!
    stand_objs = _build_magneto_electromagnetic_stand(
        skel, body_obj, cape_obj, s, m_energy_base, m_energy_ring, m_hand_ring, m_steel,
    )
    all_objs.extend(stand_objs)

    # 7) Rich Crimson & Stern Chiseled Face Paint + Multi-Ray BVH Ambient Occlusion!
    col_crimson = hex_to_srgb("#a81518")
    col_crimson_deep = hex_to_srgb("#7c1012")
    col_violet = hex_to_srgb("#6b21a8")
    col_violet_dark = hex_to_srgb("#4c1d95")
    col_skin = hex_to_srgb("#dfa988")
    col_skin_shadow = hex_to_srgb("#b68162")
    col_lips = hex_to_srgb("#a86c5c")

    def paint_magneto(wpos, wnorm, ao=1.0):
        bname, _, _ = skel.closest_bone(wpos)

        if bname == "head":
            th, rx, fy = head_b.world_to_local(wpos)
            if fy > 0.012 * hs and th < 0.64 and abs(rx) < 0.058 * hs:
                if 0.19 < th < 0.25 and abs(rx) < 0.022 * hs and fy > 0.055 * hs:
                    return col_lips
                if 0.42 < th < 0.51 and 0.012 * hs < abs(rx) < 0.036 * hs and fy > 0.050 * hs:
                    return lerp_rgb(col_skin, col_skin_shadow, 0.34)
                return col_skin
            return col_crimson_deep

        if bname == "neck":
            tn, rx, fy = neck_b.world_to_local(wpos)
            if tn > 0.68 and fy > 0.014 * hs and abs(rx) < 0.042 * hs:
                return col_skin_shadow
            return col_crimson

        if bname in ("hand_L", "hand_R"):
            return col_violet
        if bname in ("farm_L", "farm_R"):
            tf, _, _ = skel.b(bname).world_to_local(wpos)
            return col_violet if tf > 0.44 else col_crimson

        if bname in ("foot_L", "foot_R"):
            return col_violet_dark if wnorm.z < -0.55 else col_violet
        if bname in ("shin_L", "shin_R"):
            ts, _, _ = skel.b(bname).world_to_local(wpos)
            return col_violet if ts > 0.20 else col_crimson

        return col_crimson

    bake_bvh_ao_and_paint(
        body_obj,
        [body_obj, cape_obj, brows_obj, buckle_obj] + helm_objs + yoke_parts + rigged_gear,
        paint_magneto,
        shadow_tint_hex="#26060d",
        ao_strength=0.46,
        cavity_strength=0.34,
        ao_dist=0.24,
    )

    bpy.context.view_layer.update()
    ground_scene_objects(all_objs, target_min_z=0.0)
    export_hero_dual("villain_magneto", all_objs, models_dir, mobile_dir, mobile_target_tris=4000)


# ---------------------------------------------------------------------------
# 2. VILLAIN VENOM — LETHAL SYMBIOTE
# ---------------------------------------------------------------------------

def _build_venom_3d_spider_emblem(body_obj, proj, skel, s, b, m_spider_white):
    """
    Build Venom's razor-sharp PHYSICAL 3D RAISED GLOSSY WHITE SPIDER EMBLEM wrapping cleanly
    onto BOTH his chest AND back (plus crisp 3D glossy white dorsal patches on both clawed hands!):
      - Projected directly onto `body_obj` via BVH ray-marching (skipping arms) so every vertex
        hugs his exact muscle contour at 0.003..0.012*s proud of his midnight-indigo symbiote skin
      - Front & back sculpted spider bodies (pointed teardrop abdomen, pinched waist, diamond
        cephalothorax & curved anterior mandibles)
      - 8 sleek curved beveled 3D spider legs per side, with Pair 1 sweeping continuously UP AND
        OVER his colossal trapezius ridges to unite his front and back spider emblems!
    """
    chest = skel.b("chest")
    abd = skel.b("abdomen")
    arm_bones = {"uarm_L", "uarm_R", "farm_L", "farm_R", "hand_L", "hand_R"}
    objs = []

    def _sample_torso(uz, theta_deg):
        """Sample exact torso surface point & outward normal at vertical uz (in s-units) & azimuth theta_deg."""
        if uz >= -0.01:
            tc = uz / 0.255
            c_pt = chest.point(tc, 0.0, 0.0)
            right = chest.basis @ Vector((1, 0, 0))
            fwd = chest.basis @ Vector((0, -1, 0))
        else:
            ta = 1.0 + uz / 0.145
            c_pt = abd.point(ta, 0.0, 0.0)
            right = abd.basis @ Vector((1, 0, 0))
            fwd = abd.basis @ Vector((0, -1, 0))
        th = math.radians(theta_deg)
        out_dir = (right * math.sin(th) + fwd * math.cos(th)).normalized()
        return proj.project_ray(c_pt, out_dir, start_dist=0.35 * s, skip_bones=arm_bones, fallback_dist=0.14 * b * s)

    def _sample_trap_arch(side_sign, u_over):
        """
        Sample cleanly OVER Venom's trapezius ridge from front upper pec (u_over=-1)
        across top trap crest (u_over=0) to upper rear scapula (u_over=+1).
        """
        right_c = chest.basis @ Vector((1, 0, 0))
        fwd_c = chest.basis @ Vector((0, -1, 0))
        up_c = chest.basis @ Vector((0, 0, 1))
        anchor = chest.point(0.76, side_sign * 0.105 * b * s, 0.0)
        ang = u_over * math.pi * 0.50
        out_dir = (fwd_c * (-math.sin(ang)) + up_c * math.cos(ang) + right_c * (side_sign * 0.20)).normalized()
        return proj.project_ray(anchor, out_dir, start_dist=0.25 * s, skip_bones=arm_bones, fallback_dist=0.09 * s)

    def _add_spider_body_plaque(bm, base_theta_deg):
        """Sculpt a watertight beveled 3D raised comic spider body plaque on front (0 deg) or back (180 deg)."""
        body_profile = [
            # (uz, half_angle_deg)
            (-0.072,  0.8),
            (-0.048,  6.8),
            (-0.014, 14.0),
            ( 0.026, 17.8),
            ( 0.068, 16.5),
            ( 0.102,  9.8),
            ( 0.125,  5.0),  # pinched spider waist
            ( 0.146,  9.8),  # cephalothorax flare
            ( 0.172, 13.2),
            ( 0.194,  9.2),
            ( 0.212,  3.8),
            ( 0.222,  0.8),
        ]
        lat_u = [-1.0, -0.52, 0.0, 0.52, 1.0]
        outer_grid = []
        inner_grid = []
        flip_sign = 1.0 if abs(base_theta_deg) < 90.0 else -1.0

        for uz, hw_deg in body_profile:
            row_o = []
            row_i = []
            for u in lat_u:
                th = base_theta_deg + flip_sign * u * hw_deg
                pt, nm = _sample_torso(uz, th)
                # Slight sculptural crown along spine of spider body
                crown = 1.0 - 0.32 * (u * u)
                lift_o = (0.0085 + 0.0040 * crown) * s
                lift_i = 0.0028 * s
                row_o.append(bm.verts.new(pt + nm * lift_o))
                row_i.append(bm.verts.new(pt + nm * lift_i))
            outer_grid.append(row_o)
            inner_grid.append(row_i)

        n_r = len(outer_grid)
        n_c = len(lat_u)
        # Outer raised face
        for r in range(n_r - 1):
            for c in range(n_c - 1):
                bm.faces.new((outer_grid[r][c], outer_grid[r][c + 1], outer_grid[r + 1][c + 1], outer_grid[r + 1][c]))
        # Inner backing face (reversed winding)
        for r in range(n_r - 1):
            for c in range(n_c - 1):
                bm.faces.new((inner_grid[r][c], inner_grid[r + 1][c], inner_grid[r + 1][c + 1], inner_grid[r][c + 1]))
        # Beveled side perimeter walls (left, right, bottom, top)
        for r in range(n_r - 1):
            bm.faces.new((outer_grid[r][0], outer_grid[r + 1][0], inner_grid[r + 1][0], inner_grid[r][0]))
            bm.faces.new((outer_grid[r][-1], inner_grid[r][-1], inner_grid[r + 1][-1], outer_grid[r + 1][-1]))
        for c in range(n_c - 1):
            bm.faces.new((outer_grid[0][c], inner_grid[0][c], inner_grid[0][c + 1], outer_grid[0][c + 1]))
            bm.faces.new((outer_grid[-1][c], outer_grid[-1][c + 1], inner_grid[-1][c + 1], inner_grid[-1][c]))

        # Two sharp anterior spider mandibles flaring up toward collarbones
        for sgn in (-1.0, 1.0):
            mand_specs = [
                (0.194, base_theta_deg + flip_sign * sgn * 5.5),
                (0.214, base_theta_deg + flip_sign * sgn * 9.5),
                (0.232, base_theta_deg + flip_sign * sgn * 7.8),
            ]
            pts_m, norms_m = [], []
            for uz_m, th_m in mand_specs:
                p_m, n_m = _sample_torso(uz_m, th_m)
                pts_m.append(p_m)
                norms_m.append(n_m)
            _bm_add_surface_ribbon(
                bm, pts_m, norms_m, [0.0085 * s, 0.0062 * s, 0.0022 * s],
                lift_outer=0.0115 * s, lift_inner=0.0028 * s,
            )

    def _add_leg_polyline(bm, ctrl_uz_theta, base_w, tip_w=0.0032, samples_per_seg=4):
        """Build a sleek angular-yet-smooth 3D raised spider leg hugging torso surface."""
        dense = []
        n_segs = len(ctrl_uz_theta) - 1
        for si in range(n_segs):
            u0, t0 = ctrl_uz_theta[si]
            u1, t1 = ctrl_uz_theta[si + 1]
            k_start = 0 if si == 0 else 1
            for k in range(k_start, samples_per_seg + 1):
                f = k / samples_per_seg
                dense.append((u0 + (u1 - u0) * f, t0 + (t1 - t0) * f))
        pts_l, norms_l, ws_l = [], [], []
        n_d = len(dense)
        for i, (uz, th) in enumerate(dense):
            p, n = _sample_torso(uz, th)
            pts_l.append(p)
            norms_l.append(n)
            prog = i / max(1, n_d - 1)
            ws_l.append((base_w * (1.0 - 0.65 * (prog ** 1.35)) + tip_w * (prog ** 1.35)) * s)
        _bm_add_surface_ribbon(bm, pts_l, norms_l, ws_l, lift_outer=0.0115 * s, lift_inner=0.0030 * s)

    # A) FRONT 3D SPIDER EMBLEM (Body + 3 Front-Sweeping Leg Pairs + Continuous Over-Trap Pair 1!)
    bm_front = bmesh.new()
    _add_spider_body_plaque(bm_front, 0.0)

    for sign in (-1.0, 1.0):
        # Pair 1: Iconic Trap-Wrapping Arch Legs uniting Front & Back Spiders seamlessly OVER traps!
        trap_pts, trap_norms, trap_ws = [], [], []
        # Front ascent from cephalothorax up over front upper pec toward trap ridge
        for uz, th, w in [
            (0.178, sign * 11.0, 0.0155),
            (0.205, sign * 23.0, 0.0148),
            (0.232, sign * 35.0, 0.0142),
            (0.244, sign * 44.0, 0.0138),
        ]:
            p, n = _sample_torso(uz, th)
            trap_pts.append(p)
            trap_norms.append(n)
            trap_ws.append(w * s)
        # Smooth continuous crest right over the top of the trapezius ridge!
        for k in range(7):
            u_over = -0.62 + (1.24 * k / 6.0)
            p, n = _sample_trap_arch(sign, u_over)
            trap_pts.append(p)
            trap_norms.append(n)
            trap_ws.append(0.0138 * s)
        # Rear descent cleanly into back spider cephalothorax
        for uz, th, w in [
            (0.244, sign * 136.0, 0.0138),
            (0.232, sign * 145.0, 0.0142),
            (0.205, sign * 157.0, 0.0148),
            (0.178, sign * 169.0, 0.0155),
        ]:
            p, n = _sample_torso(uz, th)
            trap_pts.append(p)
            trap_norms.append(n)
            trap_ws.append(w * s)
        _bm_add_surface_ribbon(bm_front, trap_pts, trap_norms, trap_ws, lift_outer=0.0118 * s, lift_inner=0.0030 * s)

        # Front Pair 2: Sweeping upper pectoral slashing legs
        _add_leg_polyline(bm_front, [
            (0.158, sign * 12.0),
            (0.194, sign * 38.0),
            (0.178, sign * 62.0),
            (0.112, sign * 74.0),
        ], base_w=0.0155, tip_w=0.0035, samples_per_seg=4)

        # Front Pair 3: Mid-rib flaring & flank-slashing legs
        _add_leg_polyline(bm_front, [
            (0.130, sign * 11.0),
            (0.134, sign * 38.0),
            (0.080, sign * 66.0),
            (-0.026, sign * 74.0),
        ], base_w=0.0150, tip_w=0.0032, samples_per_seg=4)

        # Front Pair 4: Lower oblique/abdominal slashing legs
        _add_leg_polyline(bm_front, [
            (0.090, sign * 16.0),
            (0.062, sign * 38.0),
            (-0.018, sign * 48.0),
            (-0.098, sign * 34.0),
        ], base_w=0.0142, tip_w=0.0030, samples_per_seg=4)

    spider_front = _finalize_bmesh("VenomSpiderFront", bm_front, m_spider_white, smooth=True)
    enforce_body_clearance(spider_front, [body_obj], min_gap=0.0055, smooth_iters=0)
    objs.append(spider_front)

    # B) BACK 3D SPIDER EMBLEM (Razor-sharp matching rear body + 3 Back-Sweeping Leg Pairs!)
    bm_back = bmesh.new()
    _add_spider_body_plaque(bm_back, 180.0)

    for sign in (-1.0, 1.0):
        # Back Pair 2: Upper scapula / lat sweeping legs
        _add_leg_polyline(bm_back, [
            (0.158, sign * 168.0),
            (0.194, sign * 142.0),
            (0.178, sign * 118.0),
            (0.112, sign * 106.0),
        ], base_w=0.0155, tip_w=0.0035, samples_per_seg=4)

        # Back Pair 3: Mid-lat flaring & lower-flank slashing legs
        _add_leg_polyline(bm_back, [
            (0.130, sign * 169.0),
            (0.134, sign * 142.0),
            (0.080, sign * 114.0),
            (-0.026, sign * 106.0),
        ], base_w=0.0150, tip_w=0.0032, samples_per_seg=4)

        # Back Pair 4: Lower lumbar / back-oblique slashing legs
        _add_leg_polyline(bm_back, [
            (0.090, sign * 164.0),
            (0.062, sign * 142.0),
            (-0.018, sign * 132.0),
            (-0.098, sign * 146.0),
        ], base_w=0.0142, tip_w=0.0030, samples_per_seg=4)

    spider_back = _finalize_bmesh("VenomSpiderBack", bm_back, m_spider_white, smooth=True)
    enforce_body_clearance(spider_back, [body_obj], min_gap=0.0055, smooth_iters=0)
    objs.append(spider_back)

    # C) Crisp Sleek 3D Raised Glossy White Dorsal Hand Patches on BOTH Massive Clawed Hands!
    bm_hp = bmesh.new()
    for side in ("L", "R"):
        hb = skel.b(f"hand_{side}")
        fwd_h, thumb_h, back_h, palm_h = hand_axes(skel, side)
        dorsal_dir = back_h
        across_dir = thumb_h
        outer_g = []
        inner_g = []
        for it in range(5):
            ft = it / 4.0
            t_h = 0.18 + 0.44 * ft
            # Taper front & wrist ends into sleek comic diamond-shield crest!
            w_taper = 0.48 + 0.52 * math.sin(ft * math.pi)
            ro, ri = [], []
            for ix in range(4):
                ux = ((ix / 3.0) * 2.0 - 1.0) * 0.024 * w_taper * b * s
                c_pt = hb.point(t_h, 0.0, 0.0) + across_dir * ux
                pt, nm = proj.project_ray(c_pt, dorsal_dir, start_dist=0.12 * s, fallback_dist=0.028 * s)
                ro.append(bm_hp.verts.new(pt + nm * (0.0046 * s)))
                ri.append(bm_hp.verts.new(pt + nm * (0.0014 * s)))
            outer_g.append(ro)
            inner_g.append(ri)
        for r in range(4):
            for c in range(3):
                bm_hp.faces.new((outer_g[r][c], outer_g[r][c + 1], outer_g[r + 1][c + 1], outer_g[r + 1][c]))
                bm_hp.faces.new((inner_g[r][c], inner_g[r + 1][c], inner_g[r + 1][c + 1], inner_g[r][c + 1]))
        for r in range(4):
            bm_hp.faces.new((outer_g[r][0], outer_g[r + 1][0], inner_g[r + 1][0], inner_g[r][0]))
            bm_hp.faces.new((outer_g[r][-1], inner_g[r][-1], inner_g[r + 1][-1], outer_g[r + 1][-1]))
        for c in range(3):
            bm_hp.faces.new((outer_g[0][c], inner_g[0][c], inner_g[0][c + 1], outer_g[0][c + 1]))
            bm_hp.faces.new((outer_g[-1][c], outer_g[-1][c + 1], inner_g[-1][c + 1], inner_g[-1][c]))

    hand_patches = _finalize_bmesh("VenomHandPatches", bm_hp, m_spider_white, smooth=True)
    enforce_body_clearance(hand_patches, [body_obj], min_gap=0.0028, smooth_iters=0)
    objs.append(hand_patches)

    return objs


def _build_venom_head_sculpt(body_obj, head, s, m_symbiote, m_eye_white, m_maw_crimson, m_fang_white, m_tongue_crimson):
    """
    Sculpt Venom's ferocious monstrous head directly in `head` bone local frame:
      - Snarling protruding glossy midnight-indigo upper snout & roaring open lower mandible jaw
      - Two huge curved jagged pure-white wrap-around symbiote eyes (outward-cleared!)
      - Glistening wet dark-crimson maw & gum arches
      - 14 razor-sharp smoothly curved pure-white fangs lining upper (8) & lower (6) jaws
      - Long sinuous Catmull-Rom smooth curling glossy crimson symbiote tongue (`#dc2626`)
    """
    objs = []
    s = head.length / 0.180
    head_center = head.point(0.45, 0.0, 0.0)

    # 1) Snarling Upper Snout Ridge + Wide-Open Hinged Lower Mandible Jaw
    bm_snout = bmesh.new()
    n_u = 13
    n_v = 4
    snout_grid = []
    for iv in range(n_v):
        v = iv / (n_v - 1)
        row = []
        for iu in range(n_u):
            u = (iu / (n_u - 1)) * 2.0 - 1.0
            ang = u * math.radians(82)
            sneer = 0.022 * (1.0 - abs(u)) * (1.0 - v)
            t_val = 0.30 + 0.18 * v + sneer
            rad_x = (0.065 + 0.008 * v) * s
            rad_y = (0.105 - 0.018 * v) * s
            rx = math.sin(ang) * rad_x
            fy = math.cos(ang) * rad_y + 0.012 * s
            row.append(bm_snout.verts.new(head.point(t_val, rx, fy)))
        snout_grid.append(row)
    _bm_add_quad_grid(bm_snout, snout_grid, closed_u=False)
    objs.append(_finalize_bmesh(
        "VenomUpperSnout", bm_snout, m_symbiote,
        smooth=True, solidify=0.012 * s, solidify_offset=1.0, orient_from=head_center,
    ))

    bm_jaw = bmesh.new()
    jaw_grid = []
    for iv in range(5):
        v = iv / 4.0
        row = []
        for iu in range(n_u):
            u = (iu / (n_u - 1)) * 2.0 - 1.0
            ang = u * math.radians(86)
            front_w = math.cos(ang)
            t_rim = 0.28 - 0.30 * (front_w ** 0.85)
            t_bot = 0.14 - 0.26 * (front_w ** 0.85)
            t_val = t_rim + (t_bot - t_rim) * v
            rad_x = (0.056 + 0.010 * math.sin(v * math.pi) - 0.014 * (v ** 2)) * s
            rad_y = (0.115 - 0.016 * (v ** 1.4)) * s
            rx = math.sin(ang) * rad_x
            fy = math.cos(ang) * rad_y + 0.008 * s
            row.append(bm_jaw.verts.new(head.point(t_val, rx, fy)))
        jaw_grid.append(row)
    _bm_add_quad_grid(bm_jaw, jaw_grid, closed_u=False)
    chin_center = bm_jaw.verts.new(head.point(-0.08, 0.0, 0.058 * s))
    bot_row = jaw_grid[-1]
    for iu in range(n_u - 1):
        bm_jaw.faces.new((bot_row[iu], bot_row[iu + 1], chin_center))
    objs.append(_finalize_bmesh(
        "VenomLowerJaw", bm_jaw, m_symbiote,
        smooth=True, solidify=0.013 * s, solidify_offset=1.0, orient_from=head.point(0.18, 0.0, 0.04 * s),
    ))

    # 2) Glistening Dark-Crimson Maw Interior & Wet Crimson Gum Arches
    bm_maw = bmesh.new()
    ret_maw = bmesh.ops.create_uvsphere(bm_maw, u_segments=12, v_segments=8, radius=1.0)
    maw_pos = head.point(0.17, 0.0, 0.048 * s)
    maw_xf = Matrix.Translation(maw_pos) @ head.basis.to_4x4() @ Matrix.Diagonal((0.044 * s, 0.038 * s, 0.060 * s, 1.0))
    bmesh.ops.transform(bm_maw, matrix=maw_xf, verts=ret_maw["verts"])

    upper_gum_pts, lower_gum_pts = [], []
    for k in range(11):
        u = (k / 10.0) * 2.0 - 1.0
        ang = u * math.radians(74)
        fw = math.cos(ang)
        upper_gum_pts.append(head.point(0.295 + 0.018 * (1.0 - abs(u)), math.sin(ang) * 0.057 * s, math.cos(ang) * 0.099 * s + 0.010 * s))
        lower_gum_pts.append(head.point(0.24 - 0.25 * (fw ** 0.85), math.sin(ang) * 0.050 * s, math.cos(ang) * 0.107 * s + 0.008 * s))
    _bm_add_swept_tube(bm_maw, upper_gum_pts, 0.0095 * s, segs=7, cap_ends=True)
    _bm_add_swept_tube(bm_maw, lower_gum_pts, 0.0090 * s, segs=7, cap_ends=True)
    objs.append(_finalize_bmesh("VenomMawInterior", bm_maw, m_maw_crimson, smooth=True))

    # 3) TWO HUGE CURVED JAGGED PURE-WHITE WRAP-AROUND SYMBIOTE EYES (cleared outside cranium!)
    for side, sign in [("L", -1.0), ("R", 1.0)]:
        bm_eye = bmesh.new()
        eye_stations = [
            # (phi_deg, t_bot, t_top, rad_boost)
            (10.0, 0.45, 0.50, 0.008),
            (22.0, 0.44, 0.59, 0.010),
            (36.0, 0.47, 0.68, 0.011),
            (50.0, 0.52, 0.75, 0.011),
            (64.0, 0.57, 0.73, 0.009),
            (76.0, 0.63, 0.81, 0.010),
            (88.0, 0.70, 0.85, 0.008),
            (99.0, 0.78, 0.81, 0.006),
        ]
        eye_grid = []
        for phi_d, tb, tt, rb in eye_stations:
            phi = sign * math.radians(phi_d)
            row = []
            for frac in (0.0, 0.5, 1.0):
                t_e = tb + (tt - tb) * frac
                brow_dome = math.sin(max(0.12, min(0.95, t_e)) * math.pi)
                rx_rad = (0.068 * (0.78 + 0.26 * brow_dome) + rb) * s
                fy_rad = (0.088 * (0.80 + 0.24 * brow_dome) + rb) * s
                bulge = 0.004 * s * math.sin(frac * math.pi)
                rx_e = math.sin(phi) * (rx_rad + bulge)
                fy_e = math.cos(phi) * (fy_rad + bulge) + 0.005 * s
                row.append(bm_eye.verts.new(head.point(t_e, rx_e, fy_e)))
            eye_grid.append(row)
        _bm_add_quad_grid(bm_eye, eye_grid, closed_u=False)
        eye_obj = _finalize_bmesh(
            f"VenomSymbioteEye_{side}", bm_eye, m_eye_white,
            smooth=True, orient_from=head_center,
        )
        _solidify_outward_after_clearance(eye_obj, [body_obj], min_gap=0.0055, thickness=0.0075 * s, smooth_iters=1)
        objs.append(eye_obj)

    # 4) 14 RAZOR-SHARP SMOOTHLY CURVED PURE-WHITE FANGS (8 Upper + 6 Lower!)
    bm_fangs = bmesh.new()
    upper_fang_defs = [
        (-62.0, 0.036, 0.0062, 0.010),
        (-42.0, 0.056, 0.0082, 0.016),
        (-24.0, 0.042, 0.0068, 0.012),
        ( -8.0, 0.046, 0.0070, 0.013),
        (  8.0, 0.044, 0.0070, 0.013),
        ( 24.0, 0.040, 0.0068, 0.012),
        ( 42.0, 0.058, 0.0082, 0.016),
        ( 62.0, 0.036, 0.0062, 0.010),
    ]
    for ang_d, flen, br, hook in upper_fang_defs:
        ang = math.radians(ang_d)
        ca, sa = math.cos(ang), math.sin(ang)
        t0 = 0.305 + 0.015 * ca
        rx0 = sa * 0.056 * s
        fy0 = ca * 0.100 * s + 0.010 * s
        p0 = head.point(t0, rx0, fy0)
        p1 = head.point(t0 - flen * 0.36 / 0.16, rx0 * 0.98, fy0 + 0.005 * s * ca)
        p2 = head.point(t0 - flen * 0.72 / 0.16, rx0 * 0.93, fy0 - hook * 0.35 * s * ca)
        p3 = head.point(t0 - flen / 0.16, rx0 * 0.86, fy0 - hook * s * ca)
        _bm_add_swept_tube(bm_fangs, [p0, p1, p2, p3], [br * s, br * 0.72 * s, br * 0.38 * s, 0.0012 * s], segs=7, cap_ends=True)

    lower_fang_defs = [
        (-52.0, 0.038, 0.0064, 0.010),
        (-32.0, 0.052, 0.0078, 0.014),
        (-12.0, 0.038, 0.0065, 0.011),
        ( 12.0, 0.040, 0.0065, 0.011),
        ( 32.0, 0.054, 0.0078, 0.014),
        ( 52.0, 0.036, 0.0062, 0.010),
    ]
    for ang_d, flen, br, hook in lower_fang_defs:
        ang = math.radians(ang_d)
        ca, sa = math.cos(ang), math.sin(ang)
        t0 = 0.24 - 0.25 * (ca ** 0.85)
        rx0 = sa * 0.049 * s
        fy0 = ca * 0.107 * s + 0.008 * s
        p0 = head.point(t0, rx0, fy0)
        p1 = head.point(t0 + flen * 0.38 / 0.16, rx0 * 0.98, fy0 + 0.006 * s * ca)
        p2 = head.point(t0 + flen * 0.72 / 0.16, rx0 * 0.92, fy0 - hook * 0.35 * s * ca)
        p3 = head.point(t0 + flen / 0.16, rx0 * 0.85, fy0 - hook * s * ca)
        _bm_add_swept_tube(bm_fangs, [p0, p1, p2, p3], [br * s, br * 0.70 * s, br * 0.36 * s, 0.0012 * s], segs=7, cap_ends=True)

    objs.append(_finalize_bmesh("VenomFangs", bm_fangs, m_fang_white, smooth=True))

    # 5) LONG SINUOUS CATMULL-ROM SMOOTH CURLING GLOSSY CRIMSON SYMBIOTE TONGUE!
    tongue_ctrl = [
        head.point( 0.18, 0.000 * s, 0.046 * s),
        head.point( 0.14, 0.006 * s, 0.095 * s),
        head.point( 0.04, 0.028 * s, 0.155 * s),
        head.point(-0.12, 0.070 * s, 0.208 * s),
        head.point(-0.24, 0.112 * s, 0.238 * s),
        head.point(-0.18, 0.130 * s, 0.248 * s),
        head.point( 0.00, 0.118 * s, 0.254 * s),
        head.point( 0.16, 0.092 * s, 0.264 * s),
        head.point( 0.24, 0.076 * s, 0.276 * s),
    ]
    tongue_pts = _catmull_rom_chain(tongue_ctrl, total_samples=24)
    tongue_rads = [
        (0.023 * ((1.0 - i / 23.0) ** 1.15) + 0.0022) * s
        for i in range(len(tongue_pts))
    ]
    objs.append(add_tapered_curve_mesh(
        "VenomCrimsonTongue", tongue_pts, tongue_rads, m_tongue_crimson, segs=10, cap_ends=True,
    ))

    return objs


def _build_venom_tendrils_and_asphalt_base(body_obj, skel, s, b, m_symbiote, m_asphalt, m_concrete):
    """
    Build Venom's shattered asphalt diorama stand & smooth organic tapered symbiote tendrils:
      - Shattered cracked charcoal-slate asphalt & weathered concrete slabs directly beneath planted soles
      - Glossy midnight-indigo symbiote ooze pool seeping through the cracks
      - 6 GRACEFULLY CURVING CATMULL-ROM ORGANIC TAPERED SYMBIOTE TENDRILS rising cleanly off
        his outer upper shoulders/traps & lateral back (keeping his 3D back spider 100% unobstructed!)
      - 2 sleek low symbiote whips uncurling around the outer asphalt rim well clear of his shins!
    """
    objs = []
    chest = skel.b("chest")
    foot_L = skel.b("foot_L")
    foot_R = skel.b("foot_R")

    fL_mid = foot_L.point(0.55, 0.0, 0.0)
    fR_mid = foot_R.point(0.55, 0.0, 0.0)
    mw = body_obj.matrix_world
    min_foot_z = min((mw @ v.co).z for v in body_obj.data.vertices)
    base_z = min_foot_z - 0.068

    # A) Unified Cohesive Shattered Cracked Asphalt Street Slab solidly beneath BOTH soles!
    objs.append(add_sculpted_rock_mound(
        "VenomAsphaltMain_L",
        (fL_mid.x + 0.02, fL_mid.y + 0.01, base_z),
        (0.28, 0.26, 0.092),
        m_asphalt,
        seed=11,
    ))
    objs.append(add_sculpted_rock_mound(
        "VenomAsphaltMain_R",
        (fR_mid.x - 0.02, fR_mid.y - 0.01, base_z),
        (0.27, 0.25, 0.094),
        m_asphalt,
        seed=23,
    ))
    objs.append(add_sculpted_rock_mound(
        "VenomConcreteCenter",
        (0.00, -0.02, base_z),
        (0.32, 0.28, 0.084),
        m_concrete,
        seed=37,
    ))

    crack_plates = [
        ("VenomAsphaltShard_0", (-0.28, -0.26, base_z + 0.068), (0.14, 0.11, 0.030), (22, -16, 30), m_asphalt),
        ("VenomAsphaltShard_1", ( 0.24, -0.24, base_z + 0.064), (0.15, 0.10, 0.028), (18,  20, -24), m_asphalt),
        ("VenomAsphaltShard_2", ( 0.04,  0.26, base_z + 0.074), (0.18, 0.12, 0.034), (-24, -12, 14), m_concrete),
        ("VenomAsphaltShard_3", (-0.30,  0.14, base_z + 0.066), (0.13, 0.11, 0.028), (-18,  24, 46), m_asphalt),
    ]
    for cname, cloc, csz, crot, cmat in crack_plates:
        objs.append(add_faceted_box(cname, cloc, csz, rot_deg(*crot), cmat, bevel=0.006, smooth=False))

    objs.append(add_sculpted_rock_mound(
        "VenomSymbiotePool",
        (0.01, -0.04, base_z + 0.030),
        (0.29, 0.26, 0.046),
        m_symbiote,
        seed=53,
    ))

    # B) 6 SMOOTH, GRACEFULLY CURVING CATMULL-ROM ORGANIC TAPERED SYMBIOTE TENDRILS!
    # Anchored strictly on outer traps & lateral back so the 3D white back spider remains 100% clear!
    trap_L = chest.point(0.84, -0.155 * b * s, -0.055 * s)
    trap_R = chest.point(0.84,  0.155 * b * s, -0.055 * s)
    lat_L = chest.point(0.56, -0.175 * b * s, -0.072 * s)
    lat_R = chest.point(0.56,  0.175 * b * s, -0.072 * s)
    crest_L = chest.point(0.72, -0.145 * b * s, -0.078 * s)
    crest_R = chest.point(0.72,  0.145 * b * s, -0.078 * s)

    tendril_defs = [
        # 0: Towering Left Upper-Trap Liquid Whip arching gracefully high & forward!
        (
            "VenomTendril_TrapL",
            [
                trap_L,
                trap_L + Vector((-0.09,  0.07, 0.13)),
                trap_L + Vector((-0.21,  0.12, 0.27)),
                trap_L + Vector((-0.31,  0.05, 0.41)),
                trap_L + Vector((-0.27, -0.08, 0.50)),
                trap_L + Vector((-0.17, -0.16, 0.46)),
                trap_L + Vector((-0.11, -0.20, 0.51)),
            ],
            0.026 * s, 0.0022 * s, 26,
        ),
        # 1: Towering Right Upper-Trap Predator Whip arching symmetrically-asymmetric high & forward!
        (
            "VenomTendril_TrapR",
            [
                trap_R,
                trap_R + Vector((0.10,  0.08, 0.15)),
                trap_R + Vector((0.23,  0.10, 0.30)),
                trap_R + Vector((0.33, -0.01, 0.43)),
                trap_R + Vector((0.29, -0.13, 0.52)),
                trap_R + Vector((0.18, -0.20, 0.48)),
                trap_R + Vector((0.13, -0.25, 0.53)),
            ],
            0.026 * s, 0.0022 * s, 26,
        ),
        # 2: Sweeping Left Lateral Back S-Whip flaring cleanly outward-and-up!
        (
            "VenomTendril_LatL",
            [
                lat_L,
                lat_L + Vector((-0.12,  0.10, 0.05)),
                lat_L + Vector((-0.25,  0.19, 0.14)),
                lat_L + Vector((-0.36,  0.15, 0.26)),
                lat_L + Vector((-0.41,  0.03, 0.23)),
                lat_L + Vector((-0.36, -0.08, 0.29)),
            ],
            0.022 * s, 0.0020 * s, 24,
        ),
        # 3: Sweeping Right Lateral Back S-Whip curling wide behind right flank!
        (
            "VenomTendril_LatR",
            [
                lat_R,
                lat_R + Vector((0.12,  0.12, 0.04)),
                lat_R + Vector((0.26,  0.21, 0.13)),
                lat_R + Vector((0.37,  0.16, 0.23)),
                lat_R + Vector((0.41,  0.04, 0.20)),
                lat_R + Vector((0.36, -0.07, 0.26)),
            ],
            0.022 * s, 0.0020 * s, 24,
        ),
        # 4: Sleek Secondary Upper-Back Curling Tendril (Left)
        (
            "VenomTendril_CrestL",
            [
                crest_L,
                crest_L + Vector((-0.07,  0.11, 0.09)),
                crest_L + Vector((-0.16,  0.19, 0.20)),
                crest_L + Vector((-0.19,  0.17, 0.31)),
                crest_L + Vector((-0.13,  0.10, 0.37)),
            ],
            0.017 * s, 0.0018 * s, 20,
        ),
        # 5: Sleek Secondary Upper-Back Curling Tendril (Right)
        (
            "VenomTendril_CrestR",
            [
                crest_R,
                crest_R + Vector((0.08,  0.12, 0.10)),
                crest_R + Vector((0.17,  0.20, 0.21)),
                crest_R + Vector((0.20,  0.16, 0.32)),
                crest_R + Vector((0.14,  0.08, 0.38)),
            ],
            0.017 * s, 0.0018 * s, 20,
        ),
        # 6: Outer Asphalt Rim Symbiote Tendril (Left — strictly outside left shin!)
        (
            "VenomTendril_BaseL",
            [
                Vector((-0.18,  0.04, base_z + 0.032)),
                Vector((-0.30, -0.04, base_z + 0.072)),
                Vector((-0.36, -0.14, base_z + 0.155)),
                Vector((-0.34, -0.04, base_z + 0.265)),
                Vector((-0.38,  0.08, base_z + 0.355)),
                Vector((-0.32,  0.14, base_z + 0.420)),
            ],
            0.021 * s, 0.0020 * s, 22,
        ),
        # 7: Outer Asphalt Rim Symbiote Tendril (Right — strictly outside right shin!)
        (
            "VenomTendril_BaseR",
            [
                Vector((0.18, -0.04, base_z + 0.032)),
                Vector((0.29,  0.05, base_z + 0.075)),
                Vector((0.36,  0.14, base_z + 0.165)),
                Vector((0.35,  0.02, base_z + 0.275)),
                Vector((0.39, -0.10, base_z + 0.365)),
                Vector((0.33, -0.16, base_z + 0.430)),
            ],
            0.021 * s, 0.0020 * s, 22,
        ),
    ]

    for tname, ctrl_pts, r_root, r_tip, n_samples in tendril_defs:
        smooth_pts = _catmull_rom_chain(ctrl_pts, total_samples=n_samples)
        rads = []
        for i in range(n_samples):
            t = i / max(1, n_samples - 1)
            # Flared organic symbiote root + gentle liquid ripple tapering smoothly to razor whip tip
            root_flare = 1.0 + 0.16 * ((1.0 - t) ** 4.0)
            ripple = 1.0 + 0.06 * math.sin(t * math.pi * 2.5)
            r = (r_root * ((1.0 - t) ** 1.25) + r_tip * (t ** 0.85)) * root_flare * ripple
            rads.append(max(r_tip, r))
        objs.append(add_tapered_curve_mesh(tname, smooth_pts, rads, m_symbiote, segs=10, cap_ends=True))

    return objs


def build_villain_venom(models_dir, mobile_dir):
    """
    Build & dual-export VENOM (Lethal Symbiote — Production Rigged Sculpt):
      - Hulking alien predator musculature built on `anatomy_sculpt` DQ-skinned `symbiote` rig
        with 5-fingered clawed hands!
      - Rich comic-book obsidian-midnight indigo skin (`#151e36`, `roughness=0.24, coat=0.55`)
        with cool blue-violet ridge highlights + Multi-Ray BVH Ambient Occlusion!
      - Razor-sharp PHYSICAL 3D RAISED GLOSSY WHITE SPIDER EMBLEM wrapping front chest, over
        traps, and back + raised 3D white dorsal hand patches (via `hand_axes`)!
      - Ferocious grinning fanged maw, 14 curved white fangs, smooth Catmull-Rom curling glossy
        crimson tongue, and sweeping wrap-around white symbiote eyes
      - Smooth Catmull-Rom gracefully curving organic tapered symbiote tendrils!
    """
    clear_scene()
    all_objs = []

    # Dynamic grounded predatory symbiote lunge with natural forward-flexing elbows (ZERO pinch!)
    pose_cfg = {
        "pelvis_offset": (-0.02, -0.02, -0.14),
        "pelvis": (10, -4, 12),
        "spine": (12, 4, -8),
        "chest": (10, 3, -10),
        "neck": (-12, 0, 0),
        "head": (-14, -4, 10),
        # Coiled predatory arms flexing naturally inward-forward so elbows stay muscular & seamless!
        "uarm_R_dir": (0.72, -0.52, -0.46),
        "farm_R_dir": (0.38, -0.90, -0.22),
        "hand_R_dir": (0.28, -0.92, -0.26),
        "uarm_L_dir": (-0.74, -0.44, -0.51),
        "farm_L_dir": (-0.42, -0.84, -0.34),
        "hand_L_dir": (-0.34, -0.88, -0.32),
        # Balanced wide predatory crouch
        "thigh_L_dir": (-0.30, -0.66, -0.69),
        "shin_L_dir": (-0.18, 0.26, -0.95),
        "foot_L_dir": (-0.24, -0.97, 0.0),
        "thigh_R_dir": (0.34, -0.42, -0.84),
        "shin_R_dir": (0.22, 0.28, -0.93),
        "foot_R_dir": (0.28, -0.96, 0.0),
    }

    # Deep Comic-Book Glossy Obsidian-Midnight Indigo Symbiote (ZERO sheen prevents grey wash!)
    m_venom_body = make_pbr_mat(
        "VenomSymbioteBody", "#080c18", metallic=0.04, roughness=0.28, coat=0.28, coat_roughness=0.20,
        sheen=0.0, specular=0.26, use_vertex_color=True, mobile_mat_type=2,
    )
    m_symbiote_gloss = make_pbr_mat(
        "VenomSymbioteGloss", "#080c18", metallic=0.04, roughness=0.28, coat=0.28, coat_roughness=0.20,
        sheen=0.0, specular=0.26, mobile_mat_type=2,
    )
    m_spider_white = make_pbr_mat(
        "VenomSpiderWhite", "#f8fafc", metallic=0.02, roughness=0.16, coat=0.72,
        emission_hex="#e2e8f0", emission_strength=0.18, mobile_mat_type=2,
    )
    m_eye_white = make_pbr_mat(
        "VenomEyeWhite", "#f8fafc", metallic=0.0, roughness=0.14, coat=0.78,
        emission_hex="#f1f5f9", emission_strength=0.55, mobile_mat_type=3,
    )
    m_maw_crimson = make_pbr_mat(
        "VenomMawCrimson", "#7f1d1d", metallic=0.04, roughness=0.14, coat=0.90, coat_roughness=0.08,
        mobile_mat_type=2,
    )
    m_fang_white = make_pbr_mat(
        "VenomFangWhite", "#f8fafc", metallic=0.04, roughness=0.16, coat=0.80,
        mobile_mat_type=2,
    )
    m_tongue_crimson = make_pbr_mat(
        "VenomTongueCrimson", "#dc2626", metallic=0.04, roughness=0.12, coat=0.92, coat_roughness=0.06,
        mobile_mat_type=2,
    )
    m_asphalt = make_pbr_mat(
        "VenomCrackedAsphalt", "#384152", metallic=0.04, roughness=0.82, coat=0.04,
        mobile_mat_type=0,
    )
    m_concrete = make_pbr_mat(
        "VenomBrokenConcrete", "#64748b", metallic=0.02, roughness=0.86, coat=0.02,
        mobile_mat_type=0,
    )

    # 1) Production Rigged Hulking Symbiote Predator Body with 5-fingered clawed hands!
    body_obj, _inserts, skel = build_rigged_superhero_statue(
        "VenomBody",
        archetype="symbiote",
        pose_cfg=pose_cfg,
        hand_styles={"L": "claw", "R": "claw"},
        mat_body=m_venom_body,
        include_head=True,
        include_eyes=False,
        profile_overrides={"mouth_style": "hero", "brow_scowl": 0.95},
    )
    s = skel.scale
    b = skel.bulk
    all_objs.append(body_obj)

    head_b = skel.b("head")
    hs = head_b.length / 0.180

    # Shared BVH surface projector for exact zero-clipping 3D raised spider & hand patches
    proj = _BodySurfaceProjector(body_obj, skel)

    # 2) Razor-Sharp PHYSICAL 3D Raised Glossy White Spider Emblem (Front + Over-Trap + Back + Hands!)
    spider_objs = _build_venom_3d_spider_emblem(
        body_obj, proj, skel, s, b, m_spider_white,
    )
    all_objs.extend(spider_objs)

    # 3) Ferocious Sculpted Venom Head: Wrap-Around White Eyes, Gaping Maw, 14 Fangs & Smooth Curling Tongue!
    head_objs = _build_venom_head_sculpt(
        body_obj, head_b, s, m_symbiote_gloss, m_eye_white, m_maw_crimson, m_fang_white, m_tongue_crimson,
    )
    all_objs.extend(head_objs)

    # 4) Shattered Asphalt Base + Symbiote Ooze + 8 Smooth Catmull-Rom Organic Tapered Tendrils!
    base_objs = _build_venom_tendrils_and_asphalt_base(
        body_obj, skel, s, b, m_symbiote_gloss, m_asphalt, m_concrete,
    )
    all_objs.extend(base_objs)

    # 5) Deep Comic-Book Obsidian-Midnight Indigo Shading + Multi-Ray BVH Ambient Occlusion!
    col_indigo_base = hex_to_srgb("#090d1a")
    col_indigo_mid = hex_to_srgb("#131d38")
    col_indigo_ridge = hex_to_srgb("#223666")
    col_maw_dark = hex_to_srgb("#4a0812")

    def paint_venom(wpos, wnorm, ao=1.0):
        bname, _, _ = skel.closest_bone(wpos)
        if bname == "head":
            th, rx, fy = head_b.world_to_local(wpos)
            if th < 0.36 and fy > 0.030 * hs and abs(rx) < 0.048 * hs:
                return col_maw_dark
        up_lift = max(0.0, wnorm.z)
        side_rim = math.sqrt(wnorm.x * wnorm.x + wnorm.y * wnorm.y)
        base_col = lerp_rgb(col_indigo_base, col_indigo_mid, 0.38 * side_rim)
        return lerp_rgb(base_col, col_indigo_ridge, 0.56 * (up_lift ** 1.35))

    bake_bvh_ao_and_paint(
        body_obj,
        [body_obj] + spider_objs + head_objs + base_objs,
        paint_venom,
        shadow_tint_hex="#03040a",
        ao_strength=0.52,
        cavity_strength=0.40,
        ao_dist=0.26,
    )

    bpy.context.view_layer.update()
    ground_scene_objects(all_objs, target_min_z=0.0)
    export_hero_dual("villain_venom", all_objs, models_dir, mobile_dir, mobile_target_tris=4000)
