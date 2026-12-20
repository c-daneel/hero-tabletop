"""
HERO-TABLETOP — Mystic & Mutant Miniature Sculptors (Blender 5.2.1)

Museum-grade collectible tabletop sculptors built on `sculpt_core.py`:
  1. `build_hero_wolverine(models_dir, mobile_dir)` -> exports `hero_wolverine`
  2. `build_villain_loki(models_dir, mobile_dir)`   -> exports `villain_loki`

Coordinate conventions:
  - Blender Z-up, character faces -Y, Right is +X, Left is -X.
  - Diorama plinth bottom rests cleanly at Z = 0.0 with footprint radius <= 0.34
    so each sculpt seats squarely on the TopPlinth without overhang.
  - Dual-exported via `export_hero_dual(..., mobile_target_tris=2200)` to BOTH
    `public/models/<id>.glb` and `blender/mobile_meshes/<id>.json`.
"""

import math
import bpy
import bmesh
from mathutils import Matrix, Vector

from sculpt_core import (
    HeroSkeleton,
    add_draped_cape,
    add_faceted_box,
    add_faceted_cylinder,
    add_fitted_bone_collar,
    add_sculpted_hair_mane,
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
    add_layered_comic_hair,
    add_sculpted_eyebrows,
    bake_bvh_ao_and_paint,
    build_rigged_superhero_statue,
    hand_axes,
)


# ---------------------------------------------------------------------------
# Shared Precision Geometric & Sculpting Helpers
# ---------------------------------------------------------------------------

def _basis_from_z(z_dir, ref=None):
    """Build a right-handed 3x3 rotation matrix whose +Z column aligns with z_dir."""
    z = Vector(z_dir)
    if z.length < 1e-6:
        z = Vector((0.0, 0.0, 1.0))
    else:
        z.normalize()
    if ref is None:
        r = Vector((0.0, 1.0, 0.0)) if abs(z.y) < 0.85 else Vector((1.0, 0.0, 0.0))
    else:
        r = Vector(ref)
        if r.length < 1e-6 or abs(z.dot(r.normalized())) > 0.95:
            r = Vector((1.0, 0.0, 0.0)) if abs(z.x) < 0.85 else Vector((0.0, 0.0, 1.0))
    x = r.cross(z).normalized()
    y = z.cross(x).normalized()
    return Matrix((x, y, z)).transposed()


def _cubic_bezier(p0, p1, p2, p3, steps=12):
    """Sample a smooth 3D cubic Bezier curve from p0 to p3."""
    v0, v1, v2, v3 = Vector(p0), Vector(p1), Vector(p2), Vector(p3)
    pts = []
    for i in range(steps + 1):
        t = i / float(steps)
        u = 1.0 - t
        pt = (
            v0 * (u * u * u)
            + v1 * (3.0 * u * u * t)
            + v2 * (3.0 * u * t * t)
            + v3 * (t * t * t)
        )
        pts.append(pt)
    return pts


def _orient_bm_islands_outward(bm, outward_fn):
    """
    Guarantee every connected face island in `bm` has normals oriented strictly
    outward according to `outward_fn(face_center) -> outward_vec`, so `Solidify`
    with `offset = 1.0` ALWAYS thickens strictly outward away from the character!
    """
    bm.faces.ensure_lookup_table()
    bm.normal_update()
    visited = set()
    for f0 in bm.faces:
        if f0.index in visited:
            continue
        island = []
        stack = [f0]
        visited.add(f0.index)
        while stack:
            f = stack.pop()
            island.append(f)
            for e in f.edges:
                for nf in e.link_faces:
                    if nf.index not in visited:
                        visited.add(nf.index)
                        stack.append(nf)
        dot_sum = 0.0
        for f in island:
            fc = f.calc_center_median()
            ow = outward_fn(fc)
            if ow.length > 1e-6:
                dot_sum += f.normal.dot(ow.normalized())
        if dot_sum < 0.0:
            bmesh.ops.reverse_faces(bm, faces=island)
    bm.normal_update()


def _finalize_bmesh(
    name,
    bm,
    mat,
    parent=None,
    smooth=True,
    solidify=0.0,
    solidify_offset=1.0,
    bevel=0.0,
    subsurf=0,
    outward_fn=None,
    clearance_objs=None,
    clearance_gap=0.008,
    clearance_bias=None,
    clearance_smooth=2,
    clearance_pin_z=None,
):
    """
    Convert a BMesh into a scene mesh object with optional outward-normal orientation,
    BVH body clearance (run BEFORE Solidify!), Solidify, Bevel, and Subsurf.
    """
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if outward_fn is not None:
        _orient_bm_islands_outward(bm, outward_fn)

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    link_obj(obj, parent=parent)
    if mat is not None:
        obj.data.materials.append(mat)

    if clearance_objs:
        enforce_body_clearance(
            obj,
            clearance_objs,
            min_gap=clearance_gap,
            push_bias=clearance_bias,
            smooth_iters=clearance_smooth,
            pin_top_z=clearance_pin_z,
        )

    if solidify > 0.0:
        sol = obj.modifiers.new("Solidify", 'SOLIDIFY')
        sol.thickness = solidify
        sol.offset = solidify_offset
    if bevel > 0.0:
        bv = obj.modifiers.new("Bevel", 'BEVEL')
        bv.width = bevel
        bv.segments = 2
        bv.limit_method = 'ANGLE'
        bv.angle_limit = math.radians(32)
    if subsurf > 0:
        sub = obj.modifiers.new("Subsurf", 'SUBSURF')
        sub.levels = subsurf
        sub.render_levels = subsurf

    if obj.modifiers:
        apply_modifiers(obj)
    if smooth:
        set_smooth(obj)
    return obj


def _bm_add_quad_grid(bm, grid, closed_u=False):
    """Build quad faces from a 2D list of BMesh vertices grid[row][col]."""
    rows = len(grid)
    cols = len(grid[0])
    for r in range(rows - 1):
        c_end = cols if closed_u else (cols - 1)
        for c in range(c_end):
            nc = (c + 1) % cols
            bm.faces.new((grid[r][c], grid[r][nc], grid[r + 1][nc], grid[r + 1][c]))


def _bm_add_swept_tube(
    bm,
    points,
    radii,
    segs=6,
    cap_ends=True,
    closed=False,
    rx_scale=1.0,
    flute_amp=0.0,
    flute_freq=4.0,
):
    """Parallel-transport swept tube with optional elliptical/fluted cross-section."""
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
        tans.append(t.normalized() if t.length > 1e-6 else Vector((0.0, 0.0, 1.0)))

    ref = Vector((0.0, 0.0, 1.0)) if abs(tans[0].z) < 0.85 else Vector((1.0, 0.0, 0.0))
    n_vec = tans[0].cross(ref).normalized()
    b_vec = tans[0].cross(n_vec).normalized()

    rings = []
    for i, p in enumerate(pts):
        if i > 0:
            q = tans[i - 1].rotation_difference(tans[i])
            n_vec = (q @ n_vec).normalized()
            b_vec = tans[i].cross(n_vec).normalized()
        r = radii[i] if isinstance(radii, (list, tuple)) else radii
        r = max(0.0010, r)
        ring = []
        for k in range(segs):
            a = 2.0 * math.pi * k / segs
            fl = 1.0 + flute_amp * math.cos(a * flute_freq) if flute_amp > 0.0 else 1.0
            ring.append(bm.verts.new(p + (n_vec * (math.cos(a) * rx_scale) + b_vec * math.sin(a)) * (r * fl)))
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


def _bm_add_blade_ribbon(bm, center_pts, width_dirs, thick_dirs, half_widths, half_thicks, cap_ends=True):
    """
    Build a razor-sharp solid 4-sided diamond/airfoil swept blade, tiger stripe, or tip glint.
    Closed 3D volume guarantees 100% crisp visibility from all camera angles (zero backface culling).
    """
    n_pts = len(center_pts)
    if n_pts < 2:
        return
    rings = []
    for i in range(n_pts):
        c = Vector(center_pts[i])
        wd = Vector(width_dirs[i])
        wd = wd.normalized() if wd.length > 1e-6 else Vector((0.0, 0.0, 1.0))
        td = Vector(thick_dirs[i])
        td = td.normalized() if td.length > 1e-6 else Vector((1.0, 0.0, 0.0))
        hw = max(0.0009, half_widths[i])
        ht = max(0.0007, half_thicks[i])
        ring = [
            bm.verts.new(c + wd * hw),
            bm.verts.new(c + td * ht),
            bm.verts.new(c - wd * hw),
            bm.verts.new(c - td * ht),
        ]
        rings.append(ring)

    for i in range(n_pts - 1):
        ra, rb = rings[i], rings[i + 1]
        for k in range(4):
            nk = (k + 1) % 4
            bm.faces.new((ra[k], ra[nk], rb[nk], rb[k]))

    if cap_ends:
        bm.faces.new(list(reversed(rings[0])))
        bm.faces.new(rings[-1])


def _project_to_statue(statue_obj, ray_origin_w, ray_dir_w, normal_offset=0.003, max_dist=0.34):
    """Raycast onto the voxel-remeshed statue surface in world space with closest_point fallback."""
    mw = statue_obj.matrix_world
    mw_inv = mw.inverted()
    rot_norm = mw.to_3x3().inverted_safe().transposed()

    orig_l = mw_inv @ Vector(ray_origin_w)
    dir_l = (mw_inv.to_3x3() @ Vector(ray_dir_w)).normalized()

    hit, loc, norm, _ = statue_obj.ray_cast(orig_l, dir_l, distance=max_dist)
    if not hit:
        probe = mw_inv @ (Vector(ray_origin_w) + Vector(ray_dir_w).normalized() * (max_dist * 0.45))
        hit, loc, norm, _ = statue_obj.closest_point_on_mesh(probe)
    if not hit:
        return Vector(ray_origin_w), (-Vector(ray_dir_w)).normalized()

    wloc = mw @ loc
    wnorm = (rot_norm @ norm).normalized()
    return wloc + wnorm * normal_offset, wnorm


def _add_surface_fitted_belt(
    name,
    statue_obj,
    bone,
    t_vals,
    mat,
    segs=24,
    probe_r=0.26,
    normal_offset=0.004,
    thickness=0.010,
    v_front_dip=0.0,
):
    """
    Build a form-fitting sculpted 3D belt hugging the EXACT raycast waist silhouette
    of `statue_obj` — zero floating gap and zero clipping!
    """
    bm = bmesh.new()
    rings = []
    for t_base in t_vals:
        ring = []
        for k in range(segs):
            a = 2.0 * math.pi * k / segs
            ca, sa = math.cos(a), math.sin(a)
            t_cur = t_base - v_front_dip * (max(0.0, sa) ** 2.2)
            ro = bone.point(t_cur, ca * probe_r, sa * probe_r)
            tgt = bone.point(t_cur, 0.0, 0.0)
            ps, _ = _project_to_statue(statue_obj, ro, (tgt - ro).normalized(), normal_offset=normal_offset)
            ring.append(bm.verts.new(ps))
        rings.append(ring)
    _bm_add_quad_grid(bm, rings, closed_u=True)

    mid_ref = bone.point((t_vals[0] + t_vals[-1]) * 0.5, 0.0, 0.0)
    return _finalize_bmesh(
        name,
        bm,
        mat,
        smooth=True,
        solidify=thickness,
        solidify_offset=1.0,
        outward_fn=lambda p: p - mid_ref,
        clearance_objs=[statue_obj],
        clearance_gap=normal_offset,
        clearance_smooth=2,
    )


def _bm_add_ibeam(bm, p_start, p_end, up_hint, flange_w=0.068, beam_h=0.072, thick=0.013, n_segs=6, bend_mid=0.0):
    """Build a crisp 12-vertex rolled industrial steel I-beam between p_start and p_end."""
    v0 = Vector(p_start)
    v1 = Vector(p_end)
    dv = v1 - v0
    z_ax = dv.normalized()
    uh = Vector(up_hint).normalized()
    if abs(z_ax.dot(uh)) > 0.94:
        uh = Vector((0.0, 0.0, 1.0)) if abs(z_ax.z) < 0.85 else Vector((1.0, 0.0, 0.0))
    u_ax = z_ax.cross(uh).normalized()
    v_ax = u_ax.cross(z_ax).normalized()

    hw = flange_w * 0.5
    hh = beam_h * 0.5
    tw = thick * 0.5
    ft = thick

    profile = [
        (-hw, -hh), (hw, -hh), (hw, -hh + ft), (tw, -hh + ft),
        (tw, hh - ft), (hw, hh - ft), (hw, hh), (-hw, hh),
        (-hw, hh - ft), (-tw, hh - ft), (-tw, -hh + ft), (-hw, -hh + ft),
    ]

    rings = []
    for i in range(n_segs + 1):
        t = i / float(n_segs)
        c = v0.lerp(v1, t) + v_ax * (math.sin(t * math.pi) * bend_mid)
        ring = [bm.verts.new(c + u_ax * pu + v_ax * pv) for (pu, pv) in profile]
        rings.append(ring)

    n_prof = len(profile)
    for i in range(n_segs):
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

    return u_ax, v_ax, z_ax


def _clamp_plinth_xy(objs, max_radius=0.334, z_floor=None):
    """Guarantee diorama plinth vertices rest flat at z_floor and inside max_radius for TopPlinth fit."""
    for o in objs:
        if o.type != 'MESH' or not o.data:
            continue
        for v in o.data.vertices:
            r = math.hypot(v.co.x, v.co.y)
            if r > max_radius:
                scale = max_radius / r
                v.co.x *= scale
                v.co.y *= scale
            if z_floor is not None and v.co.z < z_floor:
                v.co.z = z_floor
        o.data.update()


# ===========================================================================
# 1. HERO WOLVERINE — BERSERKER X-MEN TIGER-STRIPE MINIATURE
# ===========================================================================

def _build_wolverine_cowl_and_snarl(statue_obj, head, s, mat_yellow_cowl, mat_cowl_black, mat_eye_glow):
    """
    Sculpt Wolverine's unmistakable iconic Jim Lee / Tiger-Stripe X-Men Cowl snugly fitted to his
    sculpted roaring anatomical head (NO rabbit ears on an egg, NO blurry yellow/skin bleed!):
      - Contoured 3D Yellow Cowl Hood hugging cranium, forehead, temples, cheeks & nape with a clean
        sculpted jaw cutout exposing his stubbled chin, nose tip & real curved roaring teeth!
      - Sweeping 3D Black Cowl Eye-Mask flaring seamlessly across brow/cheeks into BOLD, SWEPT-BACK
        sculptural comic cowl wings (wide curved airfoil fins framing his head!)
      - Fierce glowing pure-white comic eye slits inset crisply inside the black cowl wings!
    """
    objs = []
    head_core = head.point(0.54, 0.0, 0.0)
    hs = head.length / 0.180

    # A) Contoured 3D Yellow Cowl Hood Shell (razor-sharp cowl-to-jaw cutout edge!)
    bm_hood = bmesh.new()
    n_az = 28
    n_el = 8
    grid_h = []
    for ie in range(n_el):
        v = ie / float(n_el - 1)
        row = []
        for ia in range(n_az):
            ang = 2.0 * math.pi * ia / n_az  # 0 = front (+fy), pi = back (-fy)
            ang_s = ang if ang <= math.pi else ang - 2.0 * math.pi
            front_w = max(0.0, math.cos(ang))
            # Cutout rises cleanly over nose/mouth/chin in front (t_bot ~ 0.365 over nose, 0.30 cheeks)
            # and hugs down to nape/jawline in back & sides (0.04)!
            jaw_cut = math.exp(-((ang_s / 0.72) ** 2))
            nose_peak = math.exp(-((ang_s / 0.22) ** 2))
            t_bot = 0.05 + 0.30 * jaw_cut + 0.055 * nose_peak
            t_cur = t_bot + (0.985 - t_bot) * (v ** 0.85)
            r_probe = 0.16 * hs * (1.0 - 0.56 * (v ** 2.2))
            ro = head.point(t_cur, math.sin(ang) * r_probe, math.cos(ang) * r_probe)
            tgt = head.point(min(0.68, t_cur), 0.0, -0.005 * hs)
            if v > 0.96:
                ro = head.point(1.18, math.sin(ang) * 0.020 * hs, math.cos(ang) * 0.020 * hs)
                tgt = head.point(0.62, 0.0, 0.0)
            ps, _ = _project_to_statue(statue_obj, ro, (tgt - ro).normalized(), normal_offset=0.0036 * s)
            row.append(bm_hood.verts.new(ps))
        grid_h.append(row)
    _bm_add_quad_grid(bm_hood, grid_h, closed_u=True)
    ro_top = head.point(1.24, 0.0, 0.0)
    p_top, _ = _project_to_statue(statue_obj, ro_top, (head.point(0.55, 0, 0) - ro_top).normalized(), normal_offset=0.0038 * s)
    v_top = bm_hood.verts.new(p_top)
    for ia in range(n_az):
        ni = (ia + 1) % n_az
        bm_hood.faces.new((grid_h[-1][ia], grid_h[-1][ni], v_top))

    objs.append(_finalize_bmesh(
        "WolverineYellowCowl", bm_hood, mat_yellow_cowl,
        smooth=True, solidify=0.0038 * s, solidify_offset=1.0,
        outward_fn=lambda p: p - head_core,
    ))

    # B) Surface-Projected Sweeping Black Cowl Eye-Mask Wings (hugging brows, cheeks & temples!)
    bm_mask = bmesh.new()
    for sign in (-1.0, 1.0):
        mask_cols = [
            (0.555, 0.395, 0.010,  0.125),  # crisp inner nosebridge notch
            (0.625, 0.355, 0.046,  0.120),  # across furrowed brow & upper cheek
            (0.685, 0.335, 0.095,  0.088),  # sweeping outer cheekbone wrap
            (0.720, 0.365, 0.125,  0.024),  # wide temple root where comic wing flares!
            (0.695, 0.435, 0.118, -0.036),  # rear temple anchor
        ]
        mask_grid = []
        for tt, tb, rxp, fyp in mask_cols:
            row = []
            for iv in range(4):
                v = iv / 3.0
                tv = tb + (tt - tb) * v
                ro = head.point(tv, sign * rxp * hs, fyp * hs)
                tgt = head.point(tv, 0.0, -0.005 * hs)
                ps, _ = _project_to_statue(statue_obj, ro, (tgt - ro).normalized(), normal_offset=0.0085 * s)
                row.append(bm_mask.verts.new(ps))
            mask_grid.append(row)
        _bm_add_quad_grid(bm_mask, mask_grid, closed_u=False)

    objs.append(_finalize_bmesh(
        "WolverineCowlMaskWings",
        bm_mask,
        mat_cowl_black,
        smooth=True,
        solidify=0.0046 * s,
        solidify_offset=1.0,
        outward_fn=lambda p: p - head_core,
    ))

    # C) Twin Iconic Jim Lee Swept-Back Curved Black Cowl Wings (broad graceful comic crescent fins,
    #    sweeping smoothly back & slightly outward — NEVER skinny vertical rabbit ears!)
    bm_fins = bmesh.new()
    for sign in (-1.0, 1.0):
        ro_lo = head.point(0.36, sign * 0.13 * hs, 0.022 * hs)
        ro_hi = head.point(0.71, sign * 0.13 * hs, 0.018 * hs)
        root_lo, _ = _project_to_statue(statue_obj, ro_lo, (head.point(0.36, 0, 0) - ro_lo).normalized(), normal_offset=0.004 * s)
        root_hi, _ = _project_to_statue(statue_obj, ro_hi, (head.point(0.71, 0, 0) - ro_hi).normalized(), normal_offset=0.004 * s)

        # Swept back-and-up BROAD Jim Lee comic crescent cowl wings (classic wide bat-wing flare!)
        fin_stations = [
            # (t_lo, t_hi, rx_lo, rx_hi, fy_lo, fy_hi, half_thick)
            (0.38, 0.82, 0.090, 0.100, -0.020, -0.032, 0.0145),
            (0.50, 0.98, 0.122, 0.138, -0.072, -0.088, 0.0120),
            (0.68, 1.12, 0.146, 0.160, -0.126, -0.140, 0.0088),
            (0.88, 1.22, 0.158, 0.166, -0.172, -0.180, 0.0052),
            (1.08, 1.24, 0.158, 0.160, -0.206, -0.208, 0.0020),
        ]
        blade_norm = (head.basis @ Vector((sign * 0.78, 0.56, -0.24))).normalized()

        p_mid0 = (root_lo + root_hi) * 0.5
        fin_rings = [[
            bm_fins.verts.new(root_hi),
            bm_fins.verts.new(p_mid0 + blade_norm * (0.014 * s)),
            bm_fins.verts.new(root_lo),
            bm_fins.verts.new(p_mid0 - blade_norm * (0.010 * s)),
        ]]
        for t_lo, t_hi, rx_lo, rx_hi, fy_lo, fy_hi, ht in fin_stations:
            p_lo = head.point(t_lo, sign * rx_lo * hs, fy_lo * hs)
            p_hi = head.point(t_hi, sign * rx_hi * hs, fy_hi * hs)
            p_mid = (p_lo + p_hi) * 0.5
            fin_rings.append([
                bm_fins.verts.new(p_hi),
                bm_fins.verts.new(p_mid + blade_norm * (ht * s)),
                bm_fins.verts.new(p_lo),
                bm_fins.verts.new(p_mid - blade_norm * (ht * 0.75 * s)),
            ])

        for i in range(len(fin_rings) - 1):
            ra, rb = fin_rings[i], fin_rings[i + 1]
            for k in range(4):
                nk = (k + 1) % 4
                bm_fins.faces.new((ra[k], ra[nk], rb[nk], rb[k]))
        bm_fins.faces.new(list(reversed(fin_rings[0])))
        bm_fins.faces.new(fin_rings[-1])

    objs.append(_finalize_bmesh("WolverineCowlEarFins", bm_fins, mat_cowl_black, smooth=True))

    # D) Fierce Pure-White Glowing Eye Slits seated proudly on the black eye-mask wings!
    bm_eyes = bmesh.new()
    for sign in (-1.0, 1.0):
        raw_pts = [
            (0.468, sign * 0.016, 0.125),
            (0.556, sign * 0.049, 0.112),
            (0.520, sign * 0.056, 0.100),
            (0.458, sign * 0.036, 0.118),
        ]
        proj_pts = []
        proj_norms = []
        for tv, rxv, fyv in raw_pts:
            ro = head.point(tv, rxv * hs, fyv * hs)
            tgt = head.point(tv, 0.0, 0.0)
            ps, wn = _project_to_statue(statue_obj, ro, (tgt - ro).normalized(), normal_offset=0.0138 * s)
            proj_pts.append(ps)
            proj_norms.append(wn)
        pts_f = [p + n * (0.0028 * s) for p, n in zip(proj_pts, proj_norms)]
        pts_b = [p - n * (0.0042 * s) for p, n in zip(proj_pts, proj_norms)]
        if sign < 0.0:
            pts_f.reverse()
            pts_b.reverse()
        vf = [bm_eyes.verts.new(p) for p in pts_f]
        vb = [bm_eyes.verts.new(p) for p in pts_b]
        bm_eyes.faces.new(vf)
        bm_eyes.faces.new(list(reversed(vb)))
        for k in range(4):
            nk = (k + 1) % 4
            bm_eyes.faces.new((vf[k], vb[k], vb[nk], vf[nk]))
    objs.append(_finalize_bmesh("WolverineEyeSlits", bm_eyes, mat_eye_glow, smooth=False))

    return objs


def _build_wolverine_apose_tiger_stripes(apose_statue, apose_skel, mat_black):
    """
    Sculpt 6 crisp 3D black flank tiger-stripe chevrons directly on the symmetrical T-pose ribcage
    & obliques (arms are straight out sideways -> ZERO chance of ray-hitting bare arms!!).
    Deformed cleanly by the Armature so stripes hug his flexing lats & ribs seamlessly!
    """
    s = apose_skel.scale
    b = apose_skel.bulk
    chest = apose_skel.b("chest")
    abd = apose_skel.b("spine")
    bm = bmesh.new()
    stripe_defs = [
        (chest, 0.60, 0.44, -0.068, 0.074, 0.0170),
        (chest, 0.28, 0.10, -0.064, 0.070, 0.0160),
        (abd,   0.76, 0.54, -0.056, 0.064, 0.0150),
    ]
    for sign in (-1.0, 1.0):
        for bn, t_b, t_f, fy_b, fy_f, peak_hw in stripe_defs:
            pts, norms = [], []
            n_steps = 11
            for k in range(n_steps):
                f = k / float(n_steps - 1)
                t_cur = t_b + (t_f - t_b) * f
                fy_cur = (fy_b + (fy_f - fy_b) * f) * s
                ro = bn.point(t_cur, sign * 0.26 * b * s, fy_cur)
                tgt = bn.point(t_cur, 0.0, fy_cur * 0.35)
                ps, wn = _project_to_statue(apose_statue, ro, (tgt - ro).normalized(), normal_offset=0.0048 * s)
                pts.append(ps)
                norms.append(wn)
            w_dirs, hws, hts = [], [], []
            for k in range(n_steps):
                f = k / float(n_steps - 1)
                tan = pts[min(k + 1, n_steps - 1)] - pts[max(k - 1, 0)]
                tan = tan.normalized() if tan.length > 1e-6 else Vector((0.0, -1.0, 0.0))
                hd = norms[k].cross(tan)
                hd = hd.normalized() if hd.length > 1e-6 else Vector((0.0, 0.0, 1.0))
                w_dirs.append(hd)
                env = math.sin(f * math.pi) ** 0.65
                hws.append((0.0022 + peak_hw * env) * s)
                hts.append((0.0020 + 0.0032 * env) * s)
            _bm_add_blade_ribbon(bm, pts, w_dirs, norms, hws, hts, cap_ends=True)
    return _finalize_bmesh("WolverineTigerStripes", bm, mat_black, smooth=False)


def _build_wolverine_apose_shoulder_pad(name, apose_statue, apose_skel, side, mat_blue):
    """
    Sculpt a crisp contoured cobalt-blue comic shoulder fin-pad directly on the clean symmetrical
    T-pose shoulder seam so it rides naturally over the deltoid & armhole seam with ZERO gap or bleed!
    """
    s = apose_skel.scale
    sign = 1.0 if side == "R" else -1.0
    chest = apose_skel.b("chest")
    ua = apose_skel.b(f"uarm_{side}")
    chest_up = Vector((0.0, 0.0, 1.0))
    chest_fwd = Vector((0.0, -1.0, 0.0))
    chest_out = Vector((sign, 0.0, 0.0))

    anchors = [
        chest.point(0.76, sign * 0.115 * s, 0.0),
        ua.start.lerp(chest.point(0.78, sign * 0.165 * s, 0.0), 0.35),
        ua.point(0.14, 0.0, 0.0),
    ]
    bm_pad = bmesh.new()
    pad_pts = []
    n_arc = 9
    for s_idx, c_anc in enumerate(anchors):
        row_pts = []
        for ic in range(n_arc):
            v = (ic / float(n_arc - 1)) * 2.0 - 1.0  # -1=back .. +1=front
            phi = v * math.radians(74.0)
            out_dir = (
                chest_up * math.cos(phi)
                + chest_fwd * math.sin(phi)
                + chest_out * (0.18 + 0.28 * s_idx)
            ).normalized()
            ro = c_anc + out_dir * (0.18 * s)
            ps, _ = _project_to_statue(apose_statue, ro, -out_dir, normal_offset=0.0055 * s)
            row_pts.append(ps)
        pad_pts.append(row_pts)

    # Upturned pointed classic Jim Lee comic shoulder wing-fin flaring smoothly off deltoid crest!
    p2_mid = pad_pts[2][n_arc // 2]
    wing_row = []
    for ic in range(n_arc):
        v = (ic / float(n_arc - 1)) * 2.0 - 1.0
        p1 = pad_pts[1][ic]
        p2 = pad_pts[2][ic]
        tang = p2 - p1
        tang_n = tang.normalized() if tang.length > 1e-5 else chest_out
        wing_dir = (tang_n * 0.55 + chest_out * 0.50 + chest_up * 0.56).normalized()
        flare_len = (0.048 * (1.0 - 0.42 * abs(v))) * s
        p3 = p2.lerp(p2_mid, 0.42 * (abs(v) ** 1.25)) + wing_dir * flare_len
        wing_row.append(p3)
    pad_pts.append(wing_row)

    grid = [[bm_pad.verts.new(pt) for pt in row] for row in pad_pts]
    _bm_add_quad_grid(bm_pad, grid, closed_u=False)
    delt_ref = ua.point(0.12, 0.0, 0.0)
    return _finalize_bmesh(
        name, bm_pad, mat_blue,
        smooth=True, solidify=0.0, outward_fn=lambda p, ref=delt_ref: p - ref,
    )


def _build_wolverine_tiger_stripes_and_costume(
    statue_obj,
    skel,
    s,
    b,
    mat_blue_armor,
    mat_black_stripe,
    mat_crimson,
    mat_silver_trim,
):
    """
    Layer crisp, gap-free 3D comic-book costume pieces onto Wolverine's muscular statue:
      - Sleek contoured cobalt-blue comic shoulder fin-pads raycast FLUSH against his actual
        posed trapezius & deltoids (ZERO floating gap from front, back, or side!)
      - Clean cuffed blue gloves & finned blue boots via `add_fitted_bone_collar` + sleek boot wing-fins
      - Crisp physical 3D black sculpted tiger-stripe flank chevrons hugging his ribs/obliques
      - Tailored 3D crimson utility belt, side pouches & iconic round red-and-black "X" buckle
    """
    objs = []
    chest = skel.b("chest")
    abd = skel.b("abdomen")

    chest_up = (chest.basis @ Vector((0.0, 0.0, 1.0))).normalized()
    chest_fwd = (chest.basis @ Vector((0.0, -1.0, 0.0))).normalized()

    # A) Sleek Contoured Comic-Book Blue Shoulder Fin-Pads (flush against actual posed deltoids!)
    for side, sign in [("L", -1.0), ("R", 1.0)]:
        ua = skel.b(f"uarm_{side}")
        chest_out = (chest.basis @ Vector((sign, 0.0, 0.0))).normalized()

        # Anchor cores from inner trapezius/clavicle seam across acromion to posed deltoid cap
        anchors = [
            chest.point(0.84, sign * 0.122 * b * s, 0.0),
            ua.start.lerp(chest.point(0.84, sign * 0.162 * b * s, 0.0), 0.35),
            ua.point(0.10, 0.0, 0.0),
        ]
        bm_pad = bmesh.new()
        pad_pts = []
        n_arc = 7

        # Inner 3 stations projected DIRECTLY onto the posed statue shoulder surface!
        for s_idx, c_anc in enumerate(anchors):
            row_pts = []
            for ic in range(n_arc):
                v = (ic / float(n_arc - 1)) * 2.0 - 1.0  # -1=back .. +1=front
                phi = v * math.radians(64.0)
                out_dir = (
                    chest_up * math.cos(phi)
                    + chest_fwd * math.sin(phi)
                    + chest_out * (0.20 + 0.24 * s_idx)
                ).normalized()
                ro = c_anc + out_dir * (0.16 * s)
                ps, _ = _project_to_statue(statue_obj, ro, -out_dir, normal_offset=0.0040 * s)
                row_pts.append(ps)
            pad_pts.append(row_pts)

        # Station 3: Sleek pointed upturned comic shoulder fin flaring smoothly off the deltoid crest!
        p2_mid = pad_pts[2][n_arc // 2]
        wing_row = []
        for ic in range(n_arc):
            v = (ic / float(n_arc - 1)) * 2.0 - 1.0
            p1 = pad_pts[1][ic]
            p2 = pad_pts[2][ic]
            tang = p2 - p1
            tang_n = tang.normalized() if tang.length > 1e-5 else chest_out
            wing_dir = (tang_n * 0.65 + chest_out * 0.42 + chest_up * 0.46).normalized()
            flare_len = (0.042 * (1.0 - 0.34 * abs(v))) * s
            p3 = p2.lerp(p2_mid, 0.38 * (abs(v) ** 1.25)) + wing_dir * flare_len
            wing_row.append(p3)
        pad_pts.append(wing_row)

        grid = [[bm_pad.verts.new(pt) for pt in row] for row in pad_pts]
        _bm_add_quad_grid(bm_pad, grid, closed_u=False)

        delt_ref = ua.point(0.14, 0.0, 0.0)
        objs.append(_finalize_bmesh(
            f"WolverineShoulderPad_{side}",
            bm_pad,
            mat_blue_armor,
            smooth=True,
            solidify=0.010 * s,
            solidify_offset=1.0,
            outward_fn=lambda p, ref=delt_ref: p - ref,
            clearance_objs=[statue_obj],
            clearance_gap=0.0040 * s,
            clearance_bias=(chest_up * 0.65 + chest_out * 0.75).normalized(),
            clearance_smooth=2,
        ))

    # B) Clean Cuffed Blue Gloves & Finned Blue Boots (`add_fitted_bone_collar` + iconic boot fins!)
    for side, sign in [("L", -1.0), ("R", 1.0)]:
        fa = skel.b(f"farm_{side}")
        sh = skel.b(f"shin_{side}")

        # Snug cuffed cobalt-blue gauntlet collar flaring crisply at mid-forearm
        glove_cuff = add_fitted_bone_collar(
            f"WolverineGloveCuff_{side}",
            fa,
            0.43,
            0.60,
            0.046 * b * s,
            0.038 * b * s,
            mat_blue_armor,
            segs=18,
            rx_ratio=1.02,
            thickness=0.0075 * s,
        )
        enforce_body_clearance(glove_cuff, [statue_obj], min_gap=0.0035 * s, smooth_iters=2)
        objs.append(glove_cuff)

        # Snug cobalt-blue boot top cuff wrapping upper calf cleanly
        boot_cuff = add_fitted_bone_collar(
            f"WolverineBootCuff_{side}",
            sh,
            0.27,
            0.44,
            0.056 * b * s,
            0.047 * b * s,
            mat_blue_armor,
            segs=18,
            rx_ratio=0.98,
            thickness=0.0075 * s,
        )
        enforce_body_clearance(boot_cuff, [statue_obj], min_gap=0.0035 * s, smooth_iters=2)
        objs.append(boot_cuff)

        # Iconic pointed comic Wolverine boot side-fins & front V-peak emerging from boot cuff!
        bm_bfin = bmesh.new()
        sh_up = (sh.start - sh.end).normalized()  # upward toward knee
        sh_fwd = (sh.basis @ Vector((0.0, -1.0, 0.0))).normalized()
        for f_sign in (-1.0, 1.0):
            sh_side = (sh.basis @ Vector((f_sign, 0.0, 0.0))).normalized()
            ro_base = sh.point(0.32, f_sign * 0.14 * s, 0.0)
            p_base, _ = _project_to_statue(statue_obj, ro_base, -sh_side, normal_offset=0.005 * s)
            ro_hi = sh.point(0.24, f_sign * 0.14 * s, 0.0)
            p_hi, _ = _project_to_statue(statue_obj, ro_hi, -sh_side, normal_offset=0.006 * s)
            p_tip = p_hi + sh_up * (0.048 * s) + sh_side * (0.030 * s) - sh_fwd * (0.010 * s)
            pts_f = [p_base, p_hi + sh_side * (0.010 * s), p_tip]
            w_dirs = [sh_fwd, sh_fwd, sh_fwd]
            t_dirs = [sh_side, sh_side, sh_side]
            _bm_add_blade_ribbon(
                bm_bfin,
                pts_f,
                w_dirs,
                t_dirs,
                [0.022 * s, 0.018 * s, 0.003 * s],
                [0.006 * s, 0.005 * s, 0.002 * s],
                cap_ends=True,
            )
        # Front V-peak shield crest at top of shin boot cuff
        ro_v0 = sh.point(0.34, 0.0, 0.14 * s)
        p_v0, vn0 = _project_to_statue(statue_obj, ro_v0, -sh_fwd, normal_offset=0.006 * s)
        ro_v1 = sh.point(0.20, 0.0, 0.14 * s)
        p_v1, vn1 = _project_to_statue(statue_obj, ro_v1, -sh_fwd, normal_offset=0.007 * s)
        sh_rx = (sh.basis @ Vector((1.0, 0.0, 0.0))).normalized()
        _bm_add_blade_ribbon(
            bm_bfin,
            [p_v0, p_v0.lerp(p_v1, 0.55), p_v1 + sh_up * (0.020 * s) + sh_fwd * (0.006 * s)],
            [sh_rx, sh_rx, sh_rx],
            [vn0, vn0, vn1],
            [0.030 * s, 0.020 * s, 0.003 * s],
            [0.006 * s, 0.0055 * s, 0.002 * s],
            cap_ends=True,
        )
        objs.append(_finalize_bmesh(f"WolverineBootFins_{side}", bm_bfin, mat_blue_armor, smooth=False))

    # C) Crisp Physical 3D Black Sculpted Tiger-Stripe Flank Chevrons (NO blurry vertex-paint blotches!)
    bm_stripes = bmesh.new()
    stripe_defs = [
        # (bone, t_back, t_front, fy_back, fy_front, peak_half_w)
        (chest, 0.62, 0.48, -0.070, 0.072, 0.0160),
        (chest, 0.34, 0.20, -0.066, 0.068, 0.0155),
        (abd,   0.74, 0.54, -0.058, 0.062, 0.0145),
    ]
    for sign in (-1.0, 1.0):
        for bn, t_b, t_f, fy_b, fy_f, peak_hw in stripe_defs:
            pts = []
            norms = []
            n_steps = 9
            for k in range(n_steps):
                f = k / float(n_steps - 1)
                t_cur = t_b + (t_f - t_b) * f
                fy_cur = (fy_b + (fy_f - fy_b) * f) * s
                ro = bn.point(t_cur, sign * 0.28 * b * s, fy_cur)
                tgt = bn.point(t_cur, 0.0, fy_cur * 0.35)
                ps, wn = _project_to_statue(statue_obj, ro, (tgt - ro).normalized(), normal_offset=0.0062 * s)
                pts.append(ps)
                norms.append(wn)

            w_dirs, hws, hts = [], [], []
            for k in range(n_steps):
                f = k / float(n_steps - 1)
                tan = (pts[min(k + 1, n_steps - 1)] - pts[max(k - 1, 0)])
                tan = tan.normalized() if tan.length > 1e-6 else Vector((0.0, -1.0, 0.0))
                hd = norms[k].cross(tan)
                hd = hd.normalized() if hd.length > 1e-6 else Vector((0.0, 0.0, 1.0))
                w_dirs.append(hd)
                # Broad bold chevron on outer rib/lat flank tapering to razor comic points front & back!
                env = math.sin(f * math.pi) ** 0.68
                hws.append((0.0020 + peak_hw * env) * s)
                hts.append((0.0018 + 0.0028 * env) * s)

            _bm_add_blade_ribbon(bm_stripes, pts, w_dirs, norms, hws, hts, cap_ends=True)

    objs.append(_finalize_bmesh("WolverineTigerStripes", bm_stripes, mat_black_stripe, smooth=False))

    # D) Tailored 3D Crimson Utility Belt + Rugged Side Pouches + Raised Round Red "X" Buckle!
    belt_obj = _add_surface_fitted_belt(
        "WolverineCrimsonBelt",
        statue_obj,
        abd,
        t_vals=[-0.05, 0.06, 0.17],
        mat=mat_crimson,
        segs=24,
        probe_r=0.26 * b * s,
        normal_offset=0.0040 * s,
        thickness=0.011 * s,
        v_front_dip=0.04,
    )
    objs.append(belt_obj)

    for sign in (-1.0, 1.0):
        for pi, (ang_deg, pw) in enumerate([(44, 0.034), (80, 0.036)]):
            a = math.radians(sign * ang_deg)
            ro_p = abd.point(0.05, math.sin(a) * 0.25 * b * s, math.cos(a) * 0.25 * b * s)
            tgt_p = abd.point(0.05, 0.0, 0.0)
            p_pos, p_n = _project_to_statue(statue_obj, ro_p, (tgt_p - ro_p).normalized(), normal_offset=0.016 * s)
            p_rot = abd.basis @ rot_deg(0.0, 0.0, -sign * ang_deg)
            objs.append(add_faceted_box(
                f"WolverinePouch_{'L' if sign < 0 else 'R'}_{pi}",
                p_pos,
                (pw * s, 0.020 * s, 0.040 * s),
                p_rot,
                mat_crimson,
                bevel=0.0035 * s,
                smooth=False,
            ))

    # Iconic Round Crimson & Black Raised 3D "X" Buckle seated cleanly on front waist center!
    ro_bk = abd.point(0.04, 0.0, 0.26 * b * s)
    tgt_bk = abd.point(0.04, 0.0, 0.0)
    buckle_center, buck_fwd = _project_to_statue(statue_obj, ro_bk, (tgt_bk - ro_bk).normalized(), normal_offset=0.014 * s)
    buckle_basis = _basis_from_z(buck_fwd, abd.basis @ Vector((0.0, 0.0, 1.0)))

    objs.append(add_faceted_cylinder(
        "WolverineXBuckleRing",
        buckle_center - buck_fwd * (0.002 * s),
        0.048 * s,
        0.046 * s,
        0.012 * s,
        buckle_basis,
        mat_silver_trim,
        segs=20,
        bevel=0.002 * s,
        smooth=True,
    ))
    objs.append(add_faceted_cylinder(
        "WolverineXBuckleRim",
        buckle_center,
        0.044 * s,
        0.042 * s,
        0.018 * s,
        buckle_basis,
        mat_crimson,
        segs=20,
        bevel=0.003 * s,
        smooth=True,
    ))
    objs.append(add_faceted_cylinder(
        "WolverineXBuckleDisc",
        buckle_center + buck_fwd * (0.004 * s),
        0.034 * s,
        0.034 * s,
        0.015 * s,
        buckle_basis,
        mat_black_stripe,
        segs=18,
        bevel=0.0015 * s,
        smooth=True,
    ))
    for xi, roll_deg in enumerate([45.0, -45.0]):
        x_rot = abd.basis @ rot_deg(0.0, roll_deg, 0.0)
        objs.append(add_faceted_box(
            f"WolverineXBuckleBar_{xi}",
            buckle_center + buck_fwd * (0.012 * s),
            (0.064 * s, 0.011 * s, 0.013 * s),
            x_rot,
            mat_crimson,
            bevel=0.002 * s,
            smooth=False,
        ))

    return objs


def _build_wolverine_adamantium_claws(skel, s, hand_scale, mat_adamantium, mat_tip_glint):
    """
    Sculpt 6 razor-sharp gleaming silver Adamantium claws (3 long curved diamond blades per fist)
    emerging DIRECTLY BETWEEN HIS SCULPTED KNUCKLES on the dorsal back of each fist using exact
    `hand_axes(skel, side)` (NEVER underneath his palm!!), with subtle razor-tight specular tip glints!
    """
    objs = []
    bm_claws = bmesh.new()
    bm_glints = bmesh.new()
    hs = hand_scale * s

    for side in ("L", "R"):
        ha = skel.b(f"hand_{side}")
        fwd_dir, thumb_dir, back_dir, palm_dir = hand_axes(skel, side)
        wrist = ha.start

        # Exact inter-knuckle gaps matching `_sculpt_5finger_hand` (fingers at +0.028, +0.010, -0.009, -0.027)
        claw_specs = [
            ( 0.019, 0.275,  0.045),  # Between Index & Middle knuckles
            ( 0.000, 0.305,  0.000),  # Between Middle & Ring knuckles
            (-0.018, 0.275, -0.045),  # Between Ring & Pinky knuckles
        ]
        for ci, (th_off, c_len, splay_rad) in enumerate(claw_specs):
            # 1. Silver Adamantium knuckle housing port seated squarely on dorsal back of clenched fist!
            port_pos = wrist + fwd_dir * (0.068 * hs) + thumb_dir * (th_off * hs) + back_dir * (0.014 * hs)
            port_basis = _basis_from_z(fwd_dir, back_dir)
            objs.append(add_faceted_cylinder(
                f"WolverineClawPort_{side}_{ci}",
                port_pos,
                0.0076 * s,
                0.0066 * s,
                0.022 * s,
                port_basis,
                mat_adamantium,
                segs=8,
                bevel=0.0012 * s,
                smooth=True,
            ))

            # 2. Razor-sharp curved diamond-section gleaming Adamantium blade extending cleanly along fwd!
            blade_dir = (fwd_dir + thumb_dir * splay_rad).normalized()
            n_stations = 8
            pts, w_dirs, t_dirs, h_ws, h_ts = [], [], [], [], []
            for k in range(n_stations):
                f = k / float(n_stations - 1)
                dist = (0.008 + f * c_len) * s
                # Subtle graceful downward katana curve toward palm
                curve_off = (f ** 1.9) * 0.030 * s
                p = port_pos + blade_dir * dist + palm_dir * curve_off
                pts.append(p)
                w_dirs.append(back_dir)
                t_dirs.append(thumb_dir)
                hw = (0.0078 * (1.0 - 0.86 * (f ** 1.45)) + 0.0009) * s
                ht = (0.0038 * (1.0 - 0.84 * (f ** 1.35)) + 0.0007) * s
                h_ws.append(hw)
                h_ts.append(ht)

            _bm_add_blade_ribbon(bm_claws, pts, w_dirs, t_dirs, h_ws, h_ts, cap_ends=True)

            # 3. Subtle razor-tight slash glint aligned DIRECTLY with each striking right claw tip!
            if side == "R":
                tip_dir = (pts[-1] - pts[-2]).normalized()
                g_pts = [
                    pts[-3] + back_dir * (0.003 * s),
                    pts[-2] + back_dir * (0.004 * s),
                    pts[-1] + back_dir * (0.003 * s),
                    pts[-1] + tip_dir * (0.030 * s) + back_dir * (0.002 * s),
                    pts[-1] + tip_dir * (0.052 * s),
                ]
                _bm_add_blade_ribbon(
                    bm_glints,
                    g_pts,
                    [back_dir] * 5,
                    [thumb_dir] * 5,
                    [0.0020 * s, 0.0062 * s, 0.0076 * s, 0.0046 * s, 0.0010 * s],
                    [0.0010 * s, 0.0018 * s, 0.0022 * s, 0.0014 * s, 0.0006 * s],
                    cap_ends=True,
                )

    objs.append(_finalize_bmesh("WolverineAdamantiumClaws", bm_claws, mat_adamantium, smooth=False))
    objs.append(_finalize_bmesh("WolverineClawTipGlints", bm_glints, mat_tip_glint, smooth=True))
    return objs


def _build_wolverine_ibeam_rock_plinth(skel, s, mat_rock, mat_steel, mat_slash_glow):
    """
    Build Wolverine's Slashed Industrial Steel I-Beam & Cracked Rock Diorama Plinth:
      - Flat bottom resting cleanly at Z = 0.0 after grounding, footprint strictly <= 0.335
      - Craggy dark cracked concrete/basalt rock supporting BOTH crouched boots solidly
      - Heavy angled industrial steel I-beam aligned directly beneath his forward left boot
      - 3 gleaming freshly-slashed glowing Adamantium claw gouge scars cut right across the steel flange!
      - Sheared twisted steel rebar rods emerging from the fractured concrete!
    """
    objs = []
    foot_L = skel.b("foot_L")
    foot_R = skel.b("foot_R")

    sole_L_z = min(foot_L.start.z, foot_L.end.z) - 0.024 * s
    sole_R_z = min(foot_R.start.z, foot_R.end.z) - 0.024 * s
    z_floor = min(sole_L_z, sole_R_z) - 0.080

    rock_objs = []
    rock_objs.append(add_sculpted_rock_mound(
        "WolvRockMain", (0.02, -0.02, z_floor), (0.315, 0.305, 0.092), mat_rock, seed=19,
    ))
    r_boot_h = max(0.065, (sole_R_z - z_floor) + 0.020)
    rock_objs.append(add_sculpted_rock_mound(
        "WolvRockShelfR", (foot_R.mid.x * 0.88, foot_R.mid.y * 0.88, z_floor),
        (0.185, 0.180, r_boot_h), mat_rock, seed=31,
    ))
    l_boot_h = max(0.068, (sole_L_z - z_floor) + 0.006)
    rock_objs.append(add_sculpted_rock_mound(
        "WolvRockAnchorL", (foot_L.mid.x * 0.84, foot_L.mid.y * 0.82, z_floor),
        (0.188, 0.176, l_boot_h * 0.88), mat_rock, seed=47,
    ))
    rock_objs.append(add_faceted_box(
        "WolvConcreteSlab", (0.04, 0.06, z_floor + 0.040), (0.37, 0.28, 0.070),
        rot_deg(4, -5, 22), mat_rock, bevel=0.010, smooth=False,
    ))
    _clamp_plinth_xy(rock_objs, max_radius=0.330, z_floor=z_floor)

    c_granite = hex_to_srgb("#464d57")
    c_concrete = hex_to_srgb("#6e7682")
    c_char = hex_to_srgb("#262b33")

    def paint_wolv_rock(wpos, wnorm):
        n = math.sin(wpos.x * 24.0 + wpos.y * 19.0) * math.cos(wpos.z * 28.0 - wpos.x * 11.0)
        col = lerp_rgb(c_granite, c_concrete, 0.28 + 0.42 * max(0.0, wnorm.z) + 0.18 * n)
        crack = abs(math.sin(wpos.x * 21.0 + math.sin(wpos.y * 14.0) * 1.5))
        if crack < 0.09:
            col = lerp_rgb(col, c_char, 0.60)
        return col

    for ro in rock_objs:
        paint_statue_vertex_colors(ro, paint_wolv_rock, cavity_strength=0.56)
    objs.extend(rock_objs)

    # Heavy angled industrial steel I-beam dynamically centered right under left boot sole!
    lx = max(-0.22, min(-0.08, foot_L.mid.x))
    ly = max(-0.22, min(-0.06, foot_L.mid.y))
    beam_mid = Vector((lx, ly, max(z_floor + 0.040, sole_L_z - 0.034)))
    beam_dir = Vector((0.92, -0.34, 0.19)).normalized()
    beam_p0 = beam_mid - beam_dir * 0.165
    beam_p1 = beam_mid + beam_dir * 0.245
    beam_p0.z = max(z_floor + 0.038, beam_p0.z)

    bm_beam = bmesh.new()
    u_ax, v_ax, z_ax = _bm_add_ibeam(
        bm_beam,
        beam_p0,
        beam_p1,
        Vector((0.0, 0.0, 1.0)),
        flange_w=0.072,
        beam_h=0.074,
        thick=0.014,
        n_segs=6,
        bend_mid=0.008,
    )
    rebar_paths = [
        [(-0.22, 0.12, z_floor + 0.03), (-0.25, 0.17, z_floor + 0.09), (-0.21, 0.21, z_floor + 0.135)],
        [( 0.22, -0.14, z_floor + 0.03), ( 0.26, -0.16, z_floor + 0.085), ( 0.24, -0.19, z_floor + 0.130)],
        [( 0.06,  0.22, z_floor + 0.03), ( 0.09,  0.26, z_floor + 0.08),  ( 0.04,  0.28, z_floor + 0.120)],
    ]
    for r_pts in rebar_paths:
        _bm_add_swept_tube(bm_beam, r_pts, [0.0082, 0.0075, 0.0058], segs=6, cap_ends=True)

    beam_obj = _finalize_bmesh("WolvSlashedIBeam", bm_beam, mat_steel, smooth=False)
    _clamp_plinth_xy([beam_obj], max_radius=0.334, z_floor=z_floor)
    objs.append(beam_obj)

    # 3 Freshly-slashed hot glowing Adamantium claw gouge scars across the exposed front flange!
    bm_gouges = bmesh.new()
    slash_center = beam_p0.lerp(beam_p1, 0.78) + v_ax * 0.041
    slash_dir = (u_ax * 0.88 + z_ax * 0.48).normalized()
    for g_off in (-0.020, 0.0, 0.020):
        gc = slash_center + z_ax * g_off
        g_pts = [
            gc - slash_dir * 0.034 - v_ax * 0.004,
            gc + v_ax * 0.004,
            gc + slash_dir * 0.034 - v_ax * 0.004,
        ]
        _bm_add_swept_tube(bm_gouges, g_pts, [0.0024, 0.0048, 0.0024], segs=5, cap_ends=True)
    objs.append(_finalize_bmesh("WolvBeamSlashScars", bm_gouges, mat_slash_glow, smooth=True))

    return objs, z_floor


def build_hero_wolverine(models_dir, mobile_dir):
    """
    Build & dual-export Hero-Tabletop WOLVERINE (Berserker Tiger-Stripe) — production-grade rigged sculpt:
      - Built via `build_rigged_superhero_statue(archetype='stocky')`: compact muscular anatomical
        ecorche (ZERO boxy chest shelf!), real 5-fingered knuckled fists, sculpted snarling stubbled
        lower face with curved individual teeth & fangs, posed cleanly via Dual-Quaternion Armature!
      - Contoured 3D Yellow Cowl Hood + sweeping Jim Lee Black Cowl Wing-Mask + glowing white eye slits
      - T-pose rigged snug Red X-Belt (ZERO floating arm-hit loops!), T-pose rigged Cobalt Shoulder
        Fin-Pads, Cuffed Blue Gloves & Finned Blue Boots (ZERO blurry blue/yellow/skin vertex bleed!)
      - Crisp 3D Black Tiger-Stripe Flank Chevrons & raised Round X-Buckle
      - 6 gleaming Adamantium claws emerging DIRECTLY BETWEEN HIS SCULPTED KNUCKLES!
      - Multi-ray BVH Ambient Occlusion + collector paint shading!
    """
    clear_scene()
    all_objs = []

    # Ferocious coiled berserker claw-slash pose using exact world aim vectors!
    pose_cfg = {
        "pelvis_offset": (0.0, 0.0, -0.10),
        "pelvis": (6, 0, 12),
        "spine": (8, 0, -6),
        "chest": (7, 0, -8),
        "neck": (-10, 0, 4),
        "head": (-11, 0, 4),
        # Coiled athletic predator stance: left boot braced forward on I-beam, right boot ready to spring!
        "thigh_L_dir": (-0.22, -0.56, -0.80),
        "shin_L_dir": (-0.10,  0.22, -0.97),
        "foot_L_dir": (-0.12, -0.98, -0.10),
        "thigh_R_dir": ( 0.26, -0.10, -0.96),
        "shin_R_dir": ( 0.16,  0.30, -0.94),
        "foot_R_dir": ( 0.16, -0.98, -0.10),
        # Right claw arm slashing boldly forward-outward with 3 gleaming claws aimed straight at enemy!
        "uarm_R_dir": ( 0.62, -0.66, -0.34),
        "uarm_R_roll": 18.0,
        "farm_R_dir": ( 0.14, -0.94,  0.26),
        "farm_R_roll": -16.0,
        # Left claw arm fanned aggressively out-forward (ZERO claws crossing chest!)
        "uarm_L_dir": (-0.78, -0.44, -0.40),
        "uarm_L_roll": -14.0,
        "farm_L_dir": (-0.44, -0.88,  0.14),
        "farm_L_roll": 20.0,
    }

    # Calibrated Comic Collectible PBR Materials
    mat_body = make_pbr_mat(
        "WolvStatueBody", color_hex="#f4c41c",
        metallic=0.02, roughness=0.48, coat=0.10, coat_roughness=0.34,
        specular=0.26, use_vertex_color=True, mobile_mat_type=0,
    )
    mat_yellow_cowl = make_pbr_mat(
        "WolvYellowCowl", color_hex="#f4c41c",
        metallic=0.04, roughness=0.40, coat=0.18, specular=0.30, mobile_mat_type=0,
    )
    mat_blue_armor = make_pbr_mat(
        "WolvCobaltArmor", color_hex="#1d4ed8",
        metallic=0.10, roughness=0.38, coat=0.24, specular=0.34, mobile_mat_type=0,
    )
    mat_cowl_black = make_pbr_mat(
        "WolvCowlBlack", color_hex="#121620",
        metallic=0.06, roughness=0.38, coat=0.22, specular=0.20, mobile_mat_type=2,
    )
    mat_crimson = make_pbr_mat(
        "WolvCrimsonBelt", color_hex="#d42026",
        metallic=0.06, roughness=0.42, coat=0.18, specular=0.26, mobile_mat_type=0,
    )
    mat_adamantium = make_pbr_mat(
        "WolvAdamantiumChrome", color_hex="#e6edf5",
        metallic=0.72, roughness=0.16, coat=0.48, coat_roughness=0.08, mobile_mat_type=1,
    )
    mat_steel = make_pbr_mat(
        "WolvIndustrialSteel", color_hex="#7c8a9b",
        metallic=0.58, roughness=0.34, coat=0.16, mobile_mat_type=1,
    )
    mat_rock = make_pbr_mat(
        "WolvCrackedRock", color_hex="#525a66",
        metallic=0.04, roughness=0.88, coat=0.0, specular=0.12,
        use_vertex_color=True, mobile_mat_type=0,
    )
    mat_eye_glow = make_pbr_mat(
        "WolvWhiteEyeSlits", color_hex="#f8fbff",
        metallic=0.0, roughness=0.10, coat=0.65,
        emission_hex="#e6f2ff", emission_strength=2.0, mobile_mat_type=3,
    )
    mat_teeth = make_pbr_mat(
        "WolvSnarlTeeth", color_hex="#f5f2e8",
        metallic=0.0, roughness=0.26, coat=0.38, mobile_mat_type=2,
    )
    mat_mouth_dark = make_pbr_mat(
        "WolvMouthDark", color_hex="#24080d",
        metallic=0.0, roughness=0.72, mobile_mat_type=0,
    )
    mat_tip_glint = make_pbr_mat(
        "WolvClawTipGlint", color_hex="#f0f9ff",
        metallic=0.12, roughness=0.10, coat=0.65,
        emission_hex="#bae6fd", emission_strength=2.2, alpha=0.52, mobile_mat_type=4,
    )
    mat_slash_glow = make_pbr_mat(
        "WolvBeamHotGouge", color_hex="#ffd080",
        metallic=0.35, roughness=0.18,
        emission_hex="#ff7b24", emission_strength=3.6, mobile_mat_type=3,
    )

    # T-Pose Rigged Costume Pieces: Red X-Belt + Cobalt Shoulder Pads + Cuffed Gloves/Boots + Tiger Stripes!
    def _build_wolv_apose_garments(apose_statue, apose_skel):
        g = []
        # 0: Snug Red Utility Belt (sculpted in T-pose -> ZERO floating loop behind arms!)
        g.append(add_apose_fitted_belt(
            "WolverineCrimsonBelt", apose_statue, apose_skel,
            t_vals=[-0.06, 0.06, 0.19], mat=mat_crimson,
            bone_name="spine", segs=28, front_dip=0.04, normal_offset=0.0055,
        ))
        # 1, 2: Contoured Cobalt-Blue Shoulder Fin-Pads (hug deltoid & armhole seam cleanly!)
        for side in ("L", "R"):
            g.append(_build_wolverine_apose_shoulder_pad(
                f"WolverineShoulderPad_{side}", apose_statue, apose_skel, side, mat_blue_armor,
            ))
        # 3, 4: Cuffed Cobalt-Blue Gloves + 5, 6: Cobalt-Blue Boot Shafts & Cuffs!
        for side in ("L", "R"):
            g.append(add_apose_fitted_sleeve_or_cuff(
                f"WolverineGloveSleeve_{side}", apose_statue, apose_skel, f"farm_{side}",
                t_stations=[0.42, 0.50, 0.57, 0.78, 1.00],
                mat=mat_blue_armor, segs=20,
                radial_lifts=[0.014, 0.011, 0.005, 0.0040, 0.0028],
            ))
            g.append(add_apose_fitted_sleeve_or_cuff(
                f"WolverineBootShaft_{side}", apose_statue, apose_skel, f"shin_{side}",
                t_stations=[0.26, 0.35, 0.43, 0.70, 0.99],
                mat=mat_blue_armor, segs=22,
                radial_lifts=[0.015, 0.011, 0.005, 0.0045, 0.0030],
            ))
        # 7: 6 Crisp 3D Black Tiger-Stripe Chevrons sculpted cleanly on T-pose ribs (NEVER hits bare arms!)
        g.append(_build_wolverine_apose_tiger_stripes(apose_statue, apose_skel, mat_cowl_black))
        return g

    # 1. Production-Grade Rigged & Posed Anatomical Wolverine Statue + Roaring Teeth + Rigged Costume!
    statue, face_inserts, rigged_garments, skel = build_rigged_superhero_statue(
        "WolverineBodySculpt",
        archetype="stocky",
        pose_cfg=pose_cfg,
        hand_styles={"L": "fist", "R": "fist"},
        mat_body=mat_body,
        mat_teeth=mat_teeth,
        mat_maw=mat_mouth_dark,
        include_head=True,
        include_eyes=False,
        extra_rigged_objs_fn=_build_wolv_apose_garments,
    )
    all_objs.append(statue)
    all_objs.extend(face_inserts)
    s = skel.scale
    b = skel.bulk

    # Post-pose clearance BEFORE outward Solidify on belt, shoulder pads, gloves & boots!
    belt_obj = rigged_garments[0]
    enforce_body_clearance(belt_obj, [statue], min_gap=0.0062 * s, smooth_iters=2)
    sol_b = belt_obj.modifiers.new("BeltThick", 'SOLIDIFY')
    sol_b.thickness = 0.011 * s
    sol_b.offset = 1.0
    apply_modifiers(belt_obj)
    set_smooth(belt_obj)
    all_objs.append(belt_obj)

    pad_objs = rigged_garments[1:3]
    for po in pad_objs:
        enforce_body_clearance(po, [statue], min_gap=0.0052 * s, smooth_iters=2)
        sol_p = po.modifiers.new("PadThick", 'SOLIDIFY')
        sol_p.thickness = 0.010 * s
        sol_p.offset = 1.0
        apply_modifiers(po)
        set_smooth(po)
        all_objs.append(po)

    sleeve_objs = rigged_garments[3:7]
    for so in sleeve_objs:
        enforce_body_clearance(so, [statue], min_gap=0.0046 * s, smooth_iters=2)
        sol_s = so.modifiers.new("SleeveThick", 'SOLIDIFY')
        sol_s.thickness = 0.0072 * s
        sol_s.offset = 1.0
        apply_modifiers(so)
        set_smooth(so)
        all_objs.append(so)

    stripes_obj = rigged_garments[7]
    all_objs.append(stripes_obj)

    chest = skel.b("chest")
    abd = skel.b("abdomen")
    pelv = skel.b("pelvis")
    head = skel.b("head")

    # 2. Contoured 3D Yellow Cowl + Sweeping Black Wing-Mask + Glowing White Eye Slits!
    cowl_objs = _build_wolverine_cowl_and_snarl(statue, head, s, mat_yellow_cowl, mat_cowl_black, mat_eye_glow)
    all_objs.extend(cowl_objs)

    # 3. Crisp 3D Black Tiger-Stripe Flank Chevrons + Pointed Boot Side-Fins + Belt Pouches + Round X-Buckle!
    # Boot side-fins & front V-peaks
    for side in ("L", "R"):
        sh = skel.b(f"shin_{side}")
        bm_bfin = bmesh.new()
        sh_up = (sh.start - sh.end).normalized()
        sh_fwd = (sh.basis @ Vector((0.0, -1.0, 0.0))).normalized()
        for f_sign in (-1.0, 1.0):
            sh_side = (sh.basis @ Vector((f_sign, 0.0, 0.0))).normalized()
            ro_base = sh.point(0.34, f_sign * 0.14 * s, 0.0)
            p_base, _ = _project_to_statue(statue, ro_base, -sh_side, normal_offset=0.008 * s)
            ro_hi = sh.point(0.26, f_sign * 0.14 * s, 0.0)
            p_hi, _ = _project_to_statue(statue, ro_hi, -sh_side, normal_offset=0.009 * s)
            p_tip = p_hi + sh_up * (0.048 * s) + sh_side * (0.032 * s) - sh_fwd * (0.010 * s)
            _bm_add_blade_ribbon(
                bm_bfin, [p_base, p_hi + sh_side * (0.010 * s), p_tip],
                [sh_fwd] * 3, [sh_side] * 3,
                [0.022 * s, 0.018 * s, 0.003 * s], [0.006 * s, 0.005 * s, 0.002 * s], cap_ends=True,
            )
        ro_v0 = sh.point(0.35, 0.0, 0.14 * s)
        p_v0, vn0 = _project_to_statue(statue, ro_v0, -sh_fwd, normal_offset=0.009 * s)
        ro_v1 = sh.point(0.22, 0.0, 0.14 * s)
        p_v1, vn1 = _project_to_statue(statue, ro_v1, -sh_fwd, normal_offset=0.010 * s)
        sh_rx = (sh.basis @ Vector((1.0, 0.0, 0.0))).normalized()
        _bm_add_blade_ribbon(
            bm_bfin, [p_v0, p_v0.lerp(p_v1, 0.55), p_v1 + sh_up * (0.020 * s) + sh_fwd * (0.006 * s)],
            [sh_rx] * 3, [vn0, vn0, vn1],
            [0.030 * s, 0.020 * s, 0.003 * s], [0.006 * s, 0.0055 * s, 0.002 * s], cap_ends=True,
        )
        all_objs.append(_finalize_bmesh(f"WolverineBootFins_{side}", bm_bfin, mat_blue_armor, smooth=False))

    # Belt Pouches & Iconic Round Raised Red/Black "X" Buckle seated cleanly proud on front waist!
    for sign in (-1.0, 1.0):
        for pi, (ang_deg, pw) in enumerate([(44, 0.034), (82, 0.036)]):
            a = math.radians(sign * ang_deg)
            ro_p = abd.point(0.06, math.sin(a) * 0.22 * b * s, math.cos(a) * 0.22 * b * s)
            tgt_p = abd.point(0.06, 0.0, 0.0)
            p_pos, _ = _project_to_statue(statue, ro_p, (tgt_p - ro_p).normalized(), normal_offset=0.018 * s)
            p_rot = abd.basis @ rot_deg(0.0, 0.0, -sign * ang_deg)
            all_objs.append(add_faceted_box(
                f"WolverinePouch_{'L' if sign < 0 else 'R'}_{pi}", p_pos,
                (pw * s, 0.020 * s, 0.040 * s), p_rot, mat_crimson, bevel=0.0035 * s, smooth=False,
            ))

    ro_bk = abd.point(0.05, 0.0, 0.24 * b * s)
    tgt_bk = abd.point(0.05, 0.0, 0.0)
    buckle_center, buck_fwd = _project_to_statue(statue, ro_bk, (tgt_bk - ro_bk).normalized(), normal_offset=0.021 * s)
    buckle_basis = _basis_from_z(buck_fwd, abd.basis @ Vector((0.0, 0.0, 1.0)))
    all_objs.append(add_faceted_cylinder(
        "WolverineXBuckleRing", buckle_center - buck_fwd * (0.002 * s),
        0.048 * s, 0.046 * s, 0.012 * s, buckle_basis, mat_adamantium, segs=20, bevel=0.002 * s, smooth=True,
    ))
    all_objs.append(add_faceted_cylinder(
        "WolverineXBuckleRim", buckle_center,
        0.044 * s, 0.042 * s, 0.018 * s, buckle_basis, mat_crimson, segs=20, bevel=0.003 * s, smooth=True,
    ))
    all_objs.append(add_faceted_cylinder(
        "WolverineXBuckleDisc", buckle_center + buck_fwd * (0.004 * s),
        0.034 * s, 0.034 * s, 0.015 * s, buckle_basis, mat_cowl_black, segs=18, bevel=0.0015 * s, smooth=True,
    ))
    # Align red 'X' bars cleanly in buckle plane (+Z = buck_fwd -> rotate around local Z by +/-45 deg!)
    for xi, z_deg in enumerate([45.0, -45.0]):
        x_rot = buckle_basis @ rot_deg(0.0, 0.0, z_deg)
        all_objs.append(add_faceted_box(
            f"WolverineXBuckleBar_{xi}", buckle_center + buck_fwd * (0.013 * s),
            (0.062 * s, 0.012 * s, 0.011 * s), x_rot, mat_crimson, bevel=0.002 * s, smooth=False,
        ))

    # 4. 6 Gleaming Silver Adamantium Claws emerging DIRECTLY BETWEEN HIS SCULPTED KNUCKLES!
    claw_objs = _build_wolverine_adamantium_claws(skel, s, 1.22, mat_adamantium, mat_tip_glint)
    all_objs.extend(claw_objs)

    # 5. Slashed Industrial Steel I-Beam & Cracked Rock Diorama Plinth (r <= 0.34, Z = 0.0)
    plinth_objs, _ = _build_wolverine_ibeam_rock_plinth(skel, s, mat_rock, mat_steel, mat_slash_glow)
    all_objs.extend(plinth_objs)

    # 6. Multi-Ray BVH Ambient Occlusion + Classic X-Men Collector Paint Shading!
    YELLOW = hex_to_srgb("#f4c41c")
    YELLOW_HI = hex_to_srgb("#fde047")
    COBALT = hex_to_srgb("#1d4ed8")
    COBALT_DARK = hex_to_srgb("#133496")
    CRIMSON = hex_to_srgb("#d42026")
    SKIN = hex_to_srgb("#d99a70")
    SKIN_HAIR = hex_to_srgb("#8c5e40")
    STUBBLE = hex_to_srgb("#78523e")

    def paint_wolverine(wpos, wnorm, ao):
        bname, bt, _ = skel.closest_bone(wpos)
        t_c, rx_c, fy_c = chest.world_to_local(wpos)
        t_a, rx_a, fy_a = abd.world_to_local(wpos)
        t_h, rx_h, fy_h = head.world_to_local(wpos)

        # Exposed stubbled lower face under the 3D yellow/black cowl shell!
        if bname == "head":
            if fy_h > 0.010 * s and t_h < 0.42 and abs(rx_h) < 0.056 * s:
                if t_h < 0.22 or abs(rx_h) > 0.028 * s:
                    return lerp_rgb(SKIN, STUBBLE, 0.46)
                return SKIN
            return YELLOW

        if bname == "neck":
            return SKIN if (fy_h > 0.022 * s and t_h > -0.10) else YELLOW

        # Bare muscular arms (keep outer pec/lat chest wall strictly YELLOW so ZERO pink patches bleed onto chest!)
        if bname.startswith("uarm"):
            if abs(rx_c) < 0.195 * s or bt < 0.08:
                return lerp_rgb(YELLOW, YELLOW_HI, max(0.0, wnorm.z) * 0.24)
            return SKIN

        if bname.startswith("farm"):
            if bt >= 0.48:
                return COBALT
            hair_n = 0.5 + 0.5 * math.sin(wpos.x * 95.0) * math.cos(wpos.y * 88.0 + wpos.z * 92.0)
            return lerp_rgb(SKIN, SKIN_HAIR, 0.20 * hair_n)

        if bname.startswith("hand"):
            return COBALT

        if bname == "chest":
            return lerp_rgb(YELLOW, YELLOW_HI, max(0.0, wnorm.z) * 0.26)

        if bname in ("spine", "abdomen"):
            if -0.06 < t_a < 0.18:
                return CRIMSON
            return lerp_rgb(YELLOW, YELLOW_HI, max(0.0, wnorm.z) * 0.22)

        if bname == "pelvis":
            if 0.00 < t_a < 0.18:
                return CRIMSON
            return COBALT

        if bname.startswith("thigh"):
            t_p, rx_p, fy_p = pelv.world_to_local(wpos)
            if bt < 0.19 - 0.06 * abs(fy_p / (0.08 * s)):
                return COBALT
            return lerp_rgb(YELLOW, YELLOW_HI, max(0.0, wnorm.z) * 0.24)

        if bname.startswith("shin"):
            sh_b = skel.b(bname)
            ts, rxs, fys = sh_b.world_to_local(wpos)
            if ts >= 0.34:
                return COBALT
            return YELLOW

        if bname.startswith("foot"):
            return COBALT_DARK if wnorm.z < -0.45 else COBALT

        return YELLOW

    occluders = [statue, belt_obj, stripes_obj] + pad_objs + sleeve_objs + cowl_objs
    bake_bvh_ao_and_paint(
        statue, occluders, paint_wolverine,
        shadow_tint_hex="#69420d", ao_strength=0.60, cavity_strength=0.42, ao_dist=0.22 * s, n_rays=14,
    )

    bpy.context.view_layer.update()
    ground_scene_objects(all_objs, target_min_z=0.0)
    export_hero_dual("hero_wolverine", all_objs, models_dir, mobile_dir, mobile_target_tris=4000)


# ===========================================================================
# 2. VILLAIN LOKI — ASGARDIAN SORCERER-TRICKSTER MINIATURE
# ===========================================================================

def _build_loki_horned_helmet_and_face(statue_obj, hair_obj, head, s_in, mat_gold, mat_hair, mat_lip_smirk):
    """
    Sculpt Loki's iconic regal Asgardian horned crown helmet & aristocratic face details
    (real recessed emerald eyes + pupils come cleanly from the rigged anatomical face!):
      - Sleek metallic gold open-face Asgardian brow tiara-helm with sharp brow V-peak & cheek guards,
        scaled directly to `head.length / 0.180` and cleared over BOTH `statue_obj` AND `hair_obj`!
      - TWO UNMISTAKABLE LONG SWEEPING GRACEFULLY CURVED GOLDEN HORNS seated into sculpted temple bosses
      - Mischievously arched dark brows & aristocratic sly smirk!
    """
    objs = []
    s = head.length / 0.180
    head_core = head.point(0.56, 0.0, -0.008 * s)

    # A) Metallic Gold Open-Face Asgardian Tiara-Helm & Cheek/Temple Guards
    bm_helm = bmesh.new()
    u_segs = 26
    v_rings = 7
    grid = []
    for iv in range(v_rings):
        vf = iv / float(v_rings - 1)  # 0=lower brow rim, 1=upper crown crest rim
        ring = []
        for iu in range(u_segs):
            theta = (iu / float(u_segs)) * 2.0 * math.pi  # 0=front(+fy), pi=back(-fy)
            c_th = math.cos(theta)
            s_th = math.sin(theta)
            abs_th = abs(theta if theta <= math.pi else theta - 2.0 * math.pi)

            if abs_th < 0.42:
                u = abs_th / 0.42
                # Clean golden brow V-peak ABOVE Loki's sculpted emerald eyes & arched brows!
                t_rim = 0.565 + 0.105 * (u ** 0.90)
            elif abs_th < 1.25:
                u = (abs_th - 0.42) / (1.25 - 0.42)
                t_rim = 0.670 - 0.260 * math.sin(u * math.pi)
            else:
                u = (abs_th - 1.25) / (math.pi - 1.25)
                t_rim = 0.600 - 0.060 * u

            t_top = 1.095 - 0.045 * (abs_th / math.pi)
            t_val = t_rim + (t_top - t_rim) * (vf ** 0.88)

            dome_r = math.cos(vf * math.pi * 0.47)
            rx_rad = (0.077 * s) * (0.16 + 0.84 * dome_r)
            fy_rad = (0.094 * s) * (0.16 + 0.84 * dome_r)
            brow_flare = 1.0 + 0.065 * ((1.0 - vf) ** 2.0) * max(0.0, c_th)

            rx = s_th * rx_rad * brow_flare
            fy = c_th * fy_rad * brow_flare - 0.004 * s
            ring.append(bm_helm.verts.new(head.point(t_val, rx, fy)))
        grid.append(ring)

    _bm_add_quad_grid(bm_helm, grid, closed_u=True)
    apex = bm_helm.verts.new(head.point(1.115, 0.0, -0.010 * s))
    top_ring = grid[-1]
    for iu in range(u_segs):
        niu = (iu + 1) % u_segs
        bm_helm.faces.new((top_ring[iu], top_ring[niu], apex))

    blockers = [statue_obj]
    if hair_obj is not None:
        blockers.append(hair_obj)

    helm_obj = _finalize_bmesh(
        "LokiGoldenHelmet",
        bm_helm,
        mat_gold,
        smooth=True,
        solidify=0.0085 * s,
        solidify_offset=1.0,
        outward_fn=lambda p: p - head_core,
        clearance_objs=blockers,
        clearance_gap=0.0040 * s,
        clearance_smooth=2,
    )
    objs.append(helm_obj)

    # Central sculpted Asgardian golden crown ridge crest + Twin Long Sweeping Fluted Golden Horns!
    bm_horns = bmesh.new()
    crest_pts = [
        head.point(0.500, 0.0,  0.100 * s),
        head.point(0.675, 0.0,  0.101 * s),
        head.point(0.880, 0.0,  0.080 * s),
        head.point(1.080, 0.0,  0.030 * s),
        head.point(1.125, 0.0, -0.036 * s),
        head.point(0.955, 0.0, -0.095 * s),
    ]
    _bm_add_swept_tube(bm_horns, crest_pts, [0.0045 * s, 0.0082 * s, 0.0092 * s, 0.0086 * s, 0.0074 * s, 0.0052 * s], segs=6)

    for sign in (-1.0, 1.0):
        # Seat horn base solidly into golden temple helm boss so there is zero floating seam!
        p0 = head.point(0.70, sign * 0.046 * s,  0.062 * s)
        p1 = head.point(0.90, sign * 0.132 * s,  0.174 * s)
        p2 = head.point(2.10, sign * 0.214 * s,  0.118 * s)
        p3 = head.point(3.04, sign * 0.184 * s, -0.048 * s)

        horn_pts = _cubic_bezier(p0, p1, p2, p3, steps=16)
        horn_rads = []
        for i in range(len(horn_pts)):
            f = i / float(len(horn_pts) - 1)
            collar_boost = 0.0065 * math.exp(-((f / 0.09) ** 2))
            r = (0.0225 * ((1.0 - f) ** 0.92) + 0.0026 + collar_boost) * s
            horn_rads.append(r)

        _bm_add_swept_tube(
            bm_horns,
            horn_pts,
            horn_rads,
            segs=8,
            cap_ends=True,
            rx_scale=0.88,
            flute_amp=0.10,
            flute_freq=4.0,
        )

    objs.append(_finalize_bmesh("LokiGoldenHorns", bm_horns, mat_gold, smooth=True))

    # B) Surface-Projected Arched Dark Brows + Aristocratic Sly Smirk (recessed emerald eyes already rigged!)
    bm_brows = bmesh.new()
    for sign, arch in [(-1.0, 0.0), (1.0, 0.018)]:
        raw_b = [
            (0.532, sign * 0.009),
            (0.568 + arch, sign * 0.028),
            (0.550 + arch * 0.6, sign * 0.046),
        ]
        b_pts = []
        for tv, rxv in raw_b:
            ro_b = head.point(tv, rxv * s, 0.140 * s)
            ps, _ = _project_to_statue(statue_obj, ro_b, (head.point(tv, 0.0, 0.0) - ro_b).normalized(), normal_offset=0.0028 * s)
            b_pts.append(ps)
        _bm_add_swept_tube(bm_brows, b_pts, [0.0038 * s, 0.0044 * s, 0.0028 * s], segs=5)
    objs.append(_finalize_bmesh("LokiArchedBrows", bm_brows, mat_hair, smooth=True))

    bm_smirk = bmesh.new()
    raw_smirk = [
        (0.222, -0.020),
        (0.218, -0.006),
        (0.226,  0.009),
        (0.246,  0.024),
    ]
    smirk_pts = []
    for tv, rxv in raw_smirk:
        ro_s = head.point(tv, rxv * s, 0.140 * s)
        ps, _ = _project_to_statue(statue_obj, ro_s, (head.point(tv, 0.0, 0.0) - ro_s).normalized(), normal_offset=0.0020 * s)
        smirk_pts.append(ps)
    _bm_add_swept_tube(bm_smirk, smirk_pts, [0.0022 * s, 0.0028 * s, 0.0026 * s, 0.0020 * s], segs=5)
    objs.append(_finalize_bmesh("LokiSlySmirk", bm_smirk, mat_lip_smirk, smooth=True))

    return objs


def _build_loki_royal_armor_and_coat(statue_obj, skel, s, b, mat_gold, mat_emerald_cloth, mat_emerald_gem):
    """
    Sculpt Loki's tailored emerald-and-gold Asgardian royal armor & split coat-tails:
      - Snugly surface-projected metallic gold standing gorget collar, chest V-filigree,
        layered diagonal ribs & clavicle clasp chain (ZERO floating collar bib gap!)
      - Sleek surface-projected 2-tier gold Asgardian pauldrons hugging his actual deltoids
      - Tailored surface-fitted gold waist belt + faceted diamond emerald buckle
      - Fitted gold forearm bracer cuffs & high boot cuffs via `add_fitted_bone_collar`
      - Sculpted split draped emerald royal coat-tails passed through `enforce_body_clearance`
        BEFORE outward Solidify + physical 3D gleaming gold hem border trim!
    Returns (objs, coat_obj, pauldron_obj, belt_obj) so cloak & hair can reference them cleanly.
    """
    objs = []
    chest = skel.b("chest")
    abd = skel.b("abdomen")
    pelv = skel.b("pelvis")
    neck = skel.b("neck")

    # A) Surface-Projected Golden Royal Collar, Chest V-Filigree, Diagonal Ribs & Trim Cords!
    #    (Closed tubes — NEVER solidified!)
    bm_filigree = bmesh.new()

    # 1. Snug Royal Gold Standing Collar (Gorget) hugging actual collarbone & neck base!
    gorget_pts = []
    for k in range(19):
        a = -math.pi * 0.84 + (k / 18.0) * math.pi * 1.68
        dip = -0.075 * (max(0.0, math.cos(a)) ** 2.0)
        t_cur = 0.94 + dip
        ro = chest.point(t_cur, math.sin(a) * 0.22 * b * s, math.cos(a) * 0.22 * s)
        tgt = chest.point(t_cur, 0.0, 0.0)
        ps, _ = _project_to_statue(statue_obj, ro, (tgt - ro).normalized(), normal_offset=0.0040 * s)
        gorget_pts.append(ps)
    _bm_add_swept_tube(bm_filigree, gorget_pts, 0.0095 * s, segs=6)

    # 2. Tailored Gold Chest V-Chevron Filigree & Diagonal Asgardian Rib Bars (projected flush!)
    for sign in (-1.0, 1.0):
        v_raw = [
            (0.22, 0.000,  0.24),
            (0.44, 0.056,  0.24),
            (0.68, 0.114,  0.22),
            (0.88, 0.146,  0.14),
            (0.87, 0.144, -0.14),
            (0.56, 0.098, -0.22),
        ]
        v_pts = []
        for tv, rx_m, fy_p in v_raw:
            ro = chest.point(tv, sign * rx_m * b * s, fy_p * s)
            tgt = chest.point(tv, 0.0, 0.0)
            ps, _ = _project_to_statue(statue_obj, ro, (tgt - ro).normalized(), normal_offset=0.0042 * s)
            v_pts.append(ps)
        _bm_add_swept_tube(
            bm_filigree,
            v_pts,
            [0.0095 * s, 0.0105 * s, 0.0108 * s, 0.0095 * s, 0.0085 * s, 0.0075 * s],
            segs=6,
        )

        # 3 pairs of sleek diagonal Asgardian chest filigree ribs hugging his emerald coat
        for t_mid, t_out, rx_out in [
            (0.66, 0.78, 0.104),
            (0.46, 0.56, 0.108),
            (0.28, 0.36, 0.098),
        ]:
            r_pts = []
            for f in (0.0, 0.5, 1.0):
                tv = t_mid + (t_out - t_mid) * f
                rxv = (0.010 + (rx_out - 0.010) * f) * b
                ro = chest.point(tv, sign * rxv * s, 0.24 * s)
                tgt = chest.point(tv, 0.0, 0.0)
                ps, _ = _project_to_statue(statue_obj, ro, (tgt - ro).normalized(), normal_offset=0.0038 * s)
                r_pts.append(ps)
            _bm_add_swept_tube(bm_filigree, r_pts, [0.0062 * s, 0.0068 * s, 0.0054 * s], segs=5)

    # 3. Surface-Projected Forearm Dorsal Bracer Ridges & Vertical Shin Crests
    for side in ("L", "R"):
        fa = skel.b(f"farm_{side}")
        fa_back = (fa.basis @ Vector((0.0, 1.0, 0.0))).normalized()
        br_pts = []
        for tf in (0.40, 0.66, 0.90):
            ro = fa.point(tf, 0.0, -0.14 * s)
            ps, _ = _project_to_statue(statue_obj, ro, -fa_back, normal_offset=0.0045 * s)
            br_pts.append(ps)
        _bm_add_swept_tube(bm_filigree, br_pts, [0.0060 * s, 0.0072 * s, 0.0052 * s], segs=5)

        sh = skel.b(f"shin_{side}")
        sh_fwd = (sh.basis @ Vector((0.0, -1.0, 0.0))).normalized()
        sh_pts = []
        for ts in (0.14, 0.52, 0.88):
            ro = sh.point(ts, 0.0, 0.15 * s)
            ps, _ = _project_to_statue(statue_obj, ro, -sh_fwd, normal_offset=0.0048 * s)
            sh_pts.append(ps)
        _bm_add_swept_tube(bm_filigree, sh_pts, [0.0068 * s, 0.0072 * s, 0.0052 * s], segs=5)

    # 4. Twin Surface-Seated Gold Cape Clasps + Draped Chest Clasp Chain (zero floating gap!)
    clasp_pts = {}
    for side, sign in [("L", -1.0), ("R", 1.0)]:
        ro_c = chest.point(0.87, sign * 0.128 * b * s, 0.22 * s)
        tgt_c = chest.point(0.87, sign * 0.060 * b * s, -0.02 * s)
        cp, cn = _project_to_statue(statue_obj, ro_c, (tgt_c - ro_c).normalized(), normal_offset=0.0065 * s)
        clasp_pts[side] = cp
        c_basis = _basis_from_z(cn, chest.basis @ Vector((0.0, 0.0, 1.0)))
        objs.append(add_faceted_cylinder(
            f"LokiCapeClasp_{side}",
            cp,
            0.028 * s,
            0.023 * s,
            0.015 * s,
            c_basis,
            mat_gold,
            segs=8,
            bevel=0.0025 * s,
            smooth=False,
        ))

    chain_pts = []
    for k in range(11):
        f = k / 10.0
        sag = math.sin(f * math.pi)
        base_p = clasp_pts["L"].lerp(clasp_pts["R"], f) - (chest.basis @ Vector((0.0, 0.0, 0.042 * sag * s)))
        ro_ch = base_p + (chest.basis @ Vector((0.0, -0.16 * s, 0.0)))
        tgt_ch = base_p + (chest.basis @ Vector((0.0, 0.08 * s, 0.0)))
        ps, _ = _project_to_statue(statue_obj, ro_ch, (tgt_ch - ro_ch).normalized(), normal_offset=0.0055 * s)
        chain_pts.append(ps)
    _bm_add_swept_tube(bm_filigree, chain_pts, 0.0052 * s, segs=6)

    objs.append(_finalize_bmesh("LokiGoldFiligree", bm_filigree, mat_gold, smooth=True))

    # B) Sleek Surface-Projected 2-Tier Gold Asgardian Shoulder Pauldrons (zero floating gap!)
    chest_up = (chest.basis @ Vector((0.0, 0.0, 1.0))).normalized()
    chest_fwd = (chest.basis @ Vector((0.0, -1.0, 0.0))).normalized()
    bm_pauld = bmesh.new()
    pauld_refs = {}
    for side, sign in [("L", -1.0), ("R", 1.0)]:
        ua = skel.b(f"uarm_{side}")
        chest_out = (chest.basis @ Vector((sign, 0.0, 0.0))).normalized()
        pauld_refs[side] = ua.point(0.14, 0.0, 0.0)

        # Tier 1 (upper acromion/deltoid cap) & Tier 2 (lower deltoid overlap rim)
        for t_u0, t_u1, t_u2, lift_o in [
            (0.00, 0.08, 0.16, 0.0045),
            (0.14, 0.21, 0.28, 0.0065),
        ]:
            anchors = [
                chest.point(0.85, sign * 0.135 * b * s, 0.0) if t_u0 == 0.0 else ua.point(t_u0, 0.0, 0.0),
                ua.point(t_u1, 0.0, 0.0),
                ua.point(t_u2, 0.0, 0.0),
            ]
            grid = []
            for s_idx, c_anc in enumerate(anchors):
                row = []
                for ic in range(6):
                    v = (ic / 5.0) * 2.0 - 1.0
                    phi = v * math.radians(58.0)
                    out_dir = (
                        chest_up * (math.cos(phi) * (0.75 - 0.18 * s_idx))
                        + chest_fwd * (math.sin(phi) * 0.72)
                        + chest_out * (0.45 + 0.28 * s_idx)
                    ).normalized()
                    ro = c_anc + out_dir * (0.16 * s)
                    ps, _ = _project_to_statue(statue_obj, ro, -out_dir, normal_offset=lift_o * s)
                    row.append(bm_pauld.verts.new(ps))
                grid.append(row)
            _bm_add_quad_grid(bm_pauld, grid, closed_u=False)

    pauldron_obj = _finalize_bmesh(
        "LokiGoldPauldrons",
        bm_pauld,
        mat_gold,
        smooth=True,
        solidify=0.0068 * s,
        solidify_offset=1.0,
        outward_fn=lambda p: p - (pauld_refs["L"] if p.x < 0.0 else pauld_refs["R"]),
        clearance_objs=[statue_obj],
        clearance_gap=0.0038 * s,
        clearance_smooth=2,
    )
    objs.append(pauldron_obj)

    # C) Tailored Surface-Fitted Gold Waist Belt + Faceted Diamond Buckle & Glowing Emerald Gem!
    belt_obj = _add_surface_fitted_belt(
        "LokiGoldBelt",
        statue_obj,
        abd,
        t_vals=[-0.05, 0.06, 0.17],
        mat=mat_gold,
        segs=24,
        probe_r=0.24 * b * s,
        normal_offset=0.0040 * s,
        thickness=0.0090 * s,
        v_front_dip=0.09,
    )
    objs.append(belt_obj)

    ro_bk = abd.point(0.03, 0.0, 0.24 * b * s)
    buckle_pos, bk_fwd = _project_to_statue(statue_obj, ro_bk, (abd.point(0.03, 0.0, 0.0) - ro_bk).normalized(), normal_offset=0.0115 * s)
    b_rot = abd.basis @ rot_deg(6, 45, 0)
    objs.append(add_faceted_box(
        "LokiBeltBuckleGold",
        buckle_pos,
        (0.050 * s, 0.020 * s, 0.050 * s),
        b_rot,
        mat_gold,
        bevel=0.0045 * s,
        smooth=False,
    ))
    objs.append(add_faceted_box(
        "LokiBeltBuckleGem",
        buckle_pos + bk_fwd * (0.010 * s),
        (0.026 * s, 0.011 * s, 0.026 * s),
        b_rot,
        mat_emerald_gem,
        bevel=0.0028 * s,
        smooth=False,
    ))

    # D) Snug Gold Bracer Cuffs & High Asgardian Boot Cuffs (`add_fitted_bone_collar`)!
    for side in ("L", "R"):
        fa = skel.b(f"farm_{side}")
        c1 = add_fitted_bone_collar(
            f"LokiBracerUpper_{side}", fa, 0.37, 0.48,
            0.045 * b * s, 0.041 * b * s, mat_gold,
            segs=16, rx_ratio=1.0, thickness=0.0065 * s,
        )
        enforce_body_clearance(c1, [statue_obj], min_gap=0.003 * s, smooth_iters=2)
        objs.append(c1)

        c2 = add_fitted_bone_collar(
            f"LokiBracerWrist_{side}", fa, 0.84, 0.95,
            0.034 * b * s, 0.032 * b * s, mat_gold,
            segs=16, rx_ratio=1.0, thickness=0.0060 * s,
        )
        enforce_body_clearance(c2, [statue_obj], min_gap=0.003 * s, smooth_iters=2)
        objs.append(c2)

        sh = skel.b(f"shin_{side}")
        bc = add_fitted_bone_collar(
            f"LokiBootCuff_{side}", sh, 0.16, 0.28,
            0.055 * b * s, 0.050 * b * s, mat_gold,
            segs=18, rx_ratio=0.96, thickness=0.0070 * s,
        )
        enforce_body_clearance(bc, [statue_obj], min_gap=0.003 * s, smooth_iters=2)
        objs.append(bc)

    # E) Tailored Split Draped Emerald Royal Coat-Tails & Front Pointed Tabard (ZERO leg clipping!)
    th_L = skel.b("thigh_L")
    th_R = skel.b("thigh_R")
    bm_coat = bmesh.new()

    # 1. Central pointed royal front tabard hanging cleanly between lean thighs
    t_rows = 7
    t_cols = 5
    f_grid = []
    ro_top = pelv.point(0.84, 0.0, 0.24 * s)
    p_top, _ = _project_to_statue(statue_obj, ro_top, (pelv.point(0.84, 0.0, 0.0) - ro_top).normalized(), normal_offset=0.012 * s)
    p_bot = (th_L.point(0.92, 0.0, 0.088 * s) + th_R.point(0.92, 0.0, 0.088 * s)) * 0.5
    p_bot.z -= 0.035 * s
    p_right = (pelv.basis @ Vector((1.0, 0.0, 0.0))).normalized()
    p_fwd = (pelv.basis @ Vector((0.0, -1.0, 0.0))).normalized()
    for ir in range(t_rows):
        v = ir / float(t_rows - 1)
        w_half = (0.066 * (1.0 - 0.10 * v) * (1.0 - 0.72 * max(0.0, (v - 0.68) / 0.32))) * b * s
        row = []
        for ic in range(t_cols):
            u = (ic / float(t_cols - 1)) * 2.0 - 1.0
            billow = (0.022 * math.sin(v * math.pi) + 0.006 * math.cos(u * math.pi * 2.0) * v) * s
            pt = p_top.lerp(p_bot, v) + p_right * (u * w_half) + p_fwd * billow
            row.append(bm_coat.verts.new(pt))
        f_grid.append(row)
    _bm_add_quad_grid(bm_coat, f_grid, closed_u=False)

    # 2. Sweeping side-back split coat-tail panels curving gracefully outside hips/thighs!
    side_grids = []
    for sign in (-1.0, 1.0):
        s_grid = []
        for ir in range(7):
            v = ir / 6.0
            row = []
            for ic in range(5):
                u = ic / 4.0
                ang = math.radians(sign * (42.0 + u * 116.0))
                rx_r = (0.126 + 0.062 * (v ** 1.12)) * b * s
                fy_r = (0.106 + 0.056 * (v ** 1.12)) * s
                pleat = math.sin(u * math.pi * 2.4 + v * 1.3) * 0.009 * v * s
                z_drop = -0.35 * v * s
                p_hip = pelv.point(0.76, math.sin(ang) * (rx_r + pleat), math.cos(ang) * (fy_r + pleat))
                pt = p_hip + Vector((sign * 0.026 * v * s, 0.030 * v * s, z_drop))
                row.append(bm_coat.verts.new(pt))
            s_grid.append(row)
        _bm_add_quad_grid(bm_coat, s_grid, closed_u=False)
        side_grids.append(s_grid)

    # Record bottom hem vertex indices BEFORE Solidify so 3D gold hem trim locks onto post-clearance hem!
    bm_coat.verts.index_update()
    hem_index_strips = [
        [v.index for v in f_grid[-1]],
        [v.index for v in side_grids[0][-1]],
        [v.index for v in side_grids[1][-1]],
    ]

    pelv_center = pelv.point(0.45, 0.0, 0.0)
    bmesh.ops.recalc_face_normals(bm_coat, faces=bm_coat.faces)
    _orient_bm_islands_outward(bm_coat, lambda p: Vector((p.x - pelv_center.x, p.y - pelv_center.y, 0.0)))
    coat_mesh = bpy.data.meshes.new("LokiEmeraldCoatTails")
    bm_coat.to_mesh(coat_mesh)
    bm_coat.free()

    coat_obj = bpy.data.objects.new("LokiEmeraldCoatTails", coat_mesh)
    link_obj(coat_obj)
    coat_obj.data.materials.append(mat_emerald_cloth)

    # Enforce ZERO leg/thigh/glute clipping BEFORE outward Solidify!
    enforce_body_clearance(
        coat_obj,
        [statue_obj],
        min_gap=0.020,
        push_bias=Vector((0.0, 0.25, 0.06)),
        smooth_iters=3,
        pin_top_z=pelv.point(0.84, 0.0, 0.0).z,
    )

    # Build crisp physical 3D gleaming gold border trim along the EXACT post-clearance coat hems!
    bm_coat_trim = bmesh.new()
    for idx_strip in hem_index_strips:
        if all(idx < len(coat_obj.data.vertices) for idx in idx_strip):
            h_pts = []
            for idx in idx_strip:
                v_co = coat_obj.data.vertices[idx].co.copy()
                out_xy = Vector((v_co.x - pelv_center.x, v_co.y - pelv_center.y, 0.0))
                if out_xy.length > 1e-5:
                    v_co += out_xy.normalized() * (0.0055 * s)
                h_pts.append(v_co)
            _bm_add_swept_tube(bm_coat_trim, h_pts, 0.0062 * s, segs=6, cap_ends=True)
    objs.append(_finalize_bmesh("LokiCoatGoldTrim", bm_coat_trim, mat_gold, smooth=True))

    sol = coat_obj.modifiers.new("Solidify", 'SOLIDIFY')
    sol.thickness = 0.010 * s
    sol.offset = 1.0  # thicken strictly outward!
    apply_modifiers(coat_obj)
    set_smooth(coat_obj)

    # Vertex paint rich emerald & dark-forest royal coat-tails with antique gold hem border
    c_em = hex_to_srgb("#116636")
    c_em_hi = hex_to_srgb("#1f8c4f")
    c_forest = hex_to_srgb("#0b3e22")
    c_gold_trim = hex_to_srgb("#eab32a")
    min_coat_z = min(v.co.z for v in coat_obj.data.vertices)

    def paint_coat(wpos, wnorm):
        if wpos.z < min_coat_z + 0.026 * s:
            return c_gold_trim
        # Subtle dark-forest interior lining contrast vs vibrant emerald outer royal coat
        if wnorm.dot(Vector((wpos.x - pelv_center.x, wpos.y - pelv_center.y, 0.0))) < 0.0:
            return c_forest
        return lerp_rgb(c_em, c_em_hi, max(0.0, wnorm.z) * 0.38)

    paint_statue_vertex_colors(coat_obj, paint_coat, cavity_strength=0.54)
    objs.append(coat_obj)

    return objs, coat_obj, pauldron_obj, belt_obj


def _build_loki_golden_scepter(hand_R, plinth_top_z, s, mat_gold, mat_leather, mat_tesseract_core, mat_tesseract_aura):
    """
    Build Loki's Tall Sleek Golden Asgardian Scepter:
      - Planted heroically onto the rune stone plinth (r <= 0.28) and gripped securely in right hand!
      - Fluted gleaming gold shaft (#f59e0b, metallic=0.64), pointed butt-finial & dark-emerald grip
      - Iconic twin curved golden scepter blades forming a sweeping spearhead cage
      - Faceted glowing cyan-blue Tesseract jewel + translucent cyan aura halo!
    """
    objs = []
    grip_pt = hand_R.point(0.50, 0.0, 0.010 * s)
    base_pt = Vector((0.238, -0.105, plinth_top_z + 0.006))

    axis = (grip_pt - base_pt).normalized()
    blade_fwd = Vector((0.25, -0.96, 0.0)).normalized()
    blade_fwd = (blade_fwd - axis * blade_fwd.dot(axis)).normalized()
    blade_side = axis.cross(blade_fwd).normalized()
    s_basis = Matrix((blade_side, blade_fwd, axis)).transposed()

    shaft_len_below = (grip_pt - base_pt).length
    shaft_len_above = 0.52 * s
    collar_pt = grip_pt + axis * shaft_len_above
    total_shaft = shaft_len_below + shaft_len_above
    shaft_mid = base_pt + axis * (total_shaft * 0.5)

    objs.append(add_faceted_cylinder(
        "LokiScepterShaft", shaft_mid,
        0.0140 * s, 0.0170 * s, total_shaft,
        s_basis, mat_gold, segs=12, bevel=0.0018 * s, smooth=True,
    ))
    objs.append(add_faceted_cylinder(
        "LokiScepterButtCap", base_pt + axis * (0.044 * s),
        0.008 * s, 0.021 * s, 0.088 * s,
        s_basis, mat_gold, segs=8, bevel=0.002 * s, smooth=False,
    ))
    objs.append(add_faceted_cylinder(
        "LokiScepterGripWrap", grip_pt,
        0.0190 * s, 0.0190 * s, 0.160 * s,
        s_basis, mat_leather, segs=12, bevel=0.002 * s, smooth=True,
    ))
    for ri, off_l in enumerate([-0.10, 0.10, 0.29, 0.46]):
        objs.append(add_faceted_cylinder(
            f"LokiScepterRing_{ri}", grip_pt + axis * (off_l * s),
            0.023 * s, 0.021 * s, 0.019 * s,
            s_basis, mat_gold, segs=10, bevel=0.0024 * s, smooth=False,
        ))

    bm_head = bmesh.new()
    neck_pts = [
        collar_pt - axis * (0.03 * s),
        collar_pt + axis * (0.03 * s),
        collar_pt + axis * (0.08 * s),
    ]
    _bm_add_swept_tube(bm_head, neck_pts, [0.019 * s, 0.028 * s, 0.021 * s], segs=8, rx_scale=0.75)

    b1_pts = _cubic_bezier(
        collar_pt + axis * (0.02 * s) + blade_fwd * (0.010 * s),
        collar_pt + axis * (0.11 * s) + blade_fwd * (0.112 * s),
        collar_pt + axis * (0.24 * s) + blade_fwd * (0.074 * s),
        collar_pt + axis * (0.33 * s) - blade_fwd * (0.014 * s),
        steps=10,
    )
    b1_wdirs, b1_tdirs, b1_hw, b1_ht = [], [], [], []
    for i in range(len(b1_pts)):
        f = i / float(len(b1_pts) - 1)
        tan = (b1_pts[min(i + 1, len(b1_pts) - 1)] - b1_pts[max(i - 1, 0)]).normalized()
        wd = tan.cross(blade_side).normalized()
        b1_wdirs.append(wd)
        b1_tdirs.append(blade_side)
        b1_hw.append((0.021 * math.sin(f * math.pi * 0.85 + 0.15) * (1.0 - 0.68 * f) + 0.0028) * s)
        b1_ht.append((0.0090 * (1.0 - 0.72 * f) + 0.0018) * s)
    _bm_add_blade_ribbon(bm_head, b1_pts, b1_wdirs, b1_tdirs, b1_hw, b1_ht, cap_ends=True)

    b2_pts = _cubic_bezier(
        collar_pt + axis * (0.02 * s) - blade_fwd * (0.010 * s),
        collar_pt + axis * (0.09 * s) - blade_fwd * (0.092 * s),
        collar_pt + axis * (0.19 * s) - blade_fwd * (0.066 * s),
        collar_pt + axis * (0.25 * s) + blade_fwd * (0.005 * s),
        steps=9,
    )
    b2_wdirs, b2_tdirs, b2_hw, b2_ht = [], [], [], []
    for i in range(len(b2_pts)):
        f = i / float(len(b2_pts) - 1)
        tan = (b2_pts[min(i + 1, len(b2_pts) - 1)] - b2_pts[max(i - 1, 0)]).normalized()
        wd = tan.cross(blade_side).normalized()
        b2_wdirs.append(wd)
        b2_tdirs.append(blade_side)
        b2_hw.append((0.017 * math.sin(f * math.pi * 0.85 + 0.15) * (1.0 - 0.70 * f) + 0.0026) * s)
        b2_ht.append((0.0080 * (1.0 - 0.74 * f) + 0.0016) * s)
    _bm_add_blade_ribbon(bm_head, b2_pts, b2_wdirs, b2_tdirs, b2_hw, b2_ht, cap_ends=True)

    for wsign in (-1.0, 1.0):
        w_pts = [
            collar_pt - axis * (0.01 * s),
            collar_pt + blade_fwd * (wsign * 0.046 * s) - axis * (0.044 * s),
            collar_pt + blade_fwd * (wsign * 0.065 * s) - axis * (0.092 * s),
        ]
        _bm_add_swept_tube(bm_head, w_pts, [0.0085 * s, 0.0068 * s, 0.0024 * s], segs=5)

    gem_center = collar_pt + axis * (0.152 * s) + blade_fwd * (0.006 * s)
    for pi in range(4):
        pa = pi * math.pi * 0.5 + math.pi * 0.25
        pr = (blade_side * math.cos(pa) + blade_fwd * math.sin(pa))
        p_pts = [
            collar_pt + axis * (0.074 * s) + pr * (0.015 * s),
            gem_center - axis * (0.018 * s) + pr * (0.038 * s),
            gem_center + axis * (0.022 * s) + pr * (0.030 * s),
        ]
        _bm_add_swept_tube(bm_head, p_pts, [0.0052 * s, 0.0046 * s, 0.0026 * s], segs=5)

    objs.append(_finalize_bmesh("LokiScepterBlades", bm_head, mat_gold, smooth=False))

    bm_gem = bmesh.new()
    ret = bmesh.ops.create_icosphere(bm_gem, subdivisions=1, radius=1.0)
    xf_g = Matrix.Translation(gem_center) @ s_basis.to_4x4() @ Matrix.Diagonal((0.027 * s, 0.031 * s, 0.043 * s, 1.0))
    bmesh.ops.transform(bm_gem, matrix=xf_g, verts=ret["verts"])
    objs.append(_finalize_bmesh("LokiTesseractGem", bm_gem, mat_tesseract_core, smooth=False))

    bm_aura = bmesh.new()
    ret_a = bmesh.ops.create_uvsphere(bm_aura, u_segments=12, v_segments=8, radius=1.0)
    xf_a = Matrix.Translation(gem_center) @ s_basis.to_4x4() @ Matrix.Diagonal((0.042 * s, 0.046 * s, 0.060 * s, 1.0))
    bmesh.ops.transform(bm_aura, matrix=xf_a, verts=ret_a["verts"])
    objs.append(_finalize_bmesh("LokiTesseractAura", bm_aura, mat_tesseract_aura, smooth=True))

    return objs


def _build_loki_rune_plinth_and_illusion_fx(skel, s, mat_stone, mat_rune_glow, mat_mist_trans, mat_magic_core, mat_gold):
    """
    Build Loki's Carved Asgardian Rune Stone Plinth & Graceful Emerald Illusion Swirl:
      - Stepped octagonal dark obsidian/slate Asgardian rune stone plinth (Z = 0.0, r <= 0.335)
      - Glowing etched emerald Norse rune circle & glyph strokes inset along the stone top
      - Graceful translucent emerald illusion ribbons cleanly framing his boots (r = 0.27..0.32)
      - Floating glowing emerald illusion orb, dual tilted golden arcane rings & left-hand wisps!
    """
    objs = []
    foot_L = skel.b("foot_L")
    foot_R = skel.b("foot_R")
    hand_L = skel.b("hand_L")
    farm_L = skel.b("farm_L")

    sole_L_z = min(foot_L.start.z, foot_L.end.z) - 0.026 * s
    sole_R_z = min(foot_R.start.z, foot_R.end.z) - 0.026 * s
    plinth_top_z = min(sole_L_z, sole_R_z) + 0.006
    z_floor = plinth_top_z - 0.090

    stone_objs = []
    lower_h = 0.056
    stone_objs.append(add_faceted_cylinder(
        "LokiRunePlinthLower", (0.0, 0.0, z_floor + lower_h * 0.5),
        0.322, 0.304, lower_h, rot_deg(0, 0, 22.5), mat_stone, segs=8, bevel=0.008, smooth=False,
    ))
    upper_h = max(0.036, (plinth_top_z - z_floor) - lower_h + 0.010)
    stone_objs.append(add_faceted_cylinder(
        "LokiRunePlinthUpper", (-0.01, -0.01, z_floor + lower_h + upper_h * 0.5 - 0.006),
        0.278, 0.264, upper_h, rot_deg(0, 0, 22.5), mat_stone, segs=8, bevel=0.007, smooth=False,
    ))
    step_h = max(0.024, (sole_L_z - plinth_top_z) + 0.020)
    stone_objs.append(add_faceted_box(
        "LokiRuneStepL", (foot_L.mid.x * 0.92, foot_L.mid.y * 0.88, plinth_top_z + step_h * 0.5 - 0.008),
        (0.165, 0.215, step_h), rot_deg(0, 0, -14), mat_stone, bevel=0.006, smooth=False,
    ))
    for ri, (rx, ry, rsz) in enumerate([
        (-0.23, 0.16, (0.088, 0.078, 0.052)),
        ( 0.24, 0.14, (0.078, 0.088, 0.050)),
        ( 0.04, -0.25, (0.096, 0.068, 0.044)),
    ]):
        stone_objs.append(add_sculpted_rock_mound(
            f"LokiStoneShard_{ri}", (rx, ry, z_floor), rsz, mat_stone, seed=61 + ri * 9,
        ))
    _clamp_plinth_xy(stone_objs, max_radius=0.330, z_floor=z_floor)

    c_obsidian = hex_to_srgb("#263140")
    c_slate = hex_to_srgb("#475569")
    c_moss = hex_to_srgb("#184d34")

    def paint_rune_stone(wpos, wnorm):
        n = math.sin(wpos.x * 20.0 + wpos.y * 18.0) * math.cos(wpos.z * 26.0)
        col = lerp_rgb(c_obsidian, c_slate, 0.30 + 0.40 * max(0.0, wnorm.z) + 0.16 * n)
        if wnorm.z > 0.55 and math.hypot(wpos.x, wpos.y) > 0.21:
            col = lerp_rgb(col, c_moss, 0.32)
        return col

    for so in stone_objs:
        paint_statue_vertex_colors(so, paint_rune_stone, cavity_strength=0.56)
    objs.extend(stone_objs)

    # Glowing Carved Emerald Asgardian Rune Circle & Runic Glyph Inlays
    bm_runes = bmesh.new()
    rune_z = plinth_top_z + 0.004
    ring_pts = []
    n_ring = 24
    for k in range(n_ring):
        a = 2.0 * math.pi * k / n_ring
        ring_pts.append((-0.01 + math.cos(a) * 0.238, -0.01 + math.sin(a) * 0.238, rune_z))
    _bm_add_swept_tube(bm_runes, ring_pts, 0.0044, segs=5, closed=True)

    for k in range(8):
        a = (k / 8.0) * 2.0 * math.pi + 0.2
        ca, sa = math.cos(a), math.sin(a)
        p_in = Vector((-0.01 + ca * 0.212, -0.01 + sa * 0.212, rune_z + 0.001))
        p_out = Vector((-0.01 + ca * 0.256, -0.01 + sa * 0.256, rune_z + 0.001))
        tan = Vector((-sa, ca, 0.0))
        _bm_add_swept_tube(bm_runes, [p_in, p_out], 0.0035, segs=4)
        _bm_add_swept_tube(bm_runes, [p_in.lerp(p_out, 0.55), p_out + tan * 0.018], 0.0029, segs=4)
    objs.append(_finalize_bmesh("LokiGlowingRunes", bm_runes, mat_rune_glow, smooth=False))

    # Graceful Emerald Illusion Swirl cleanly framing his boots (keeps boots & shins crisp!)
    bm_mist = bmesh.new()

    # Low sculpted ethereal mist wisps hugging ONLY the outer stone plinth rim (r ~ 0.27..0.32)
    mist_lobes = [
        (-0.27, -0.14, z_floor + 0.042, (0.068, 0.062, 0.038), 1.3),
        (-0.14, -0.27, z_floor + 0.038, (0.065, 0.056, 0.034), 2.7),
        ( 0.14, -0.27, z_floor + 0.040, (0.066, 0.058, 0.036), 4.1),
        ( 0.28, -0.02, z_floor + 0.044, (0.062, 0.070, 0.040), 5.5),
        ( 0.22,  0.22, z_floor + 0.044, (0.068, 0.062, 0.040), 6.9),
        (-0.20,  0.24, z_floor + 0.046, (0.072, 0.064, 0.042), 8.3),
    ]
    for cx, cy, cz, rads, sd in mist_lobes:
        ret = bmesh.ops.create_icosphere(bm_mist, subdivisions=2, radius=1.0)
        for v in ret["verts"]:
            co = v.co
            n = 1.0 + 0.16 * math.sin(co.x * 4.5 + sd) * math.cos(co.y * 4.1 - sd)
            p = Vector((cx + co.x * rads[0] * n, cy + co.y * rads[1] * n, cz + co.z * rads[2] * n))
            r_xy = math.hypot(p.x, p.y)
            if r_xy > 0.332:
                p.x *= 0.332 / r_xy
                p.y *= 0.332 / r_xy
            if p.z < z_floor + 0.004:
                p.z = z_floor + 0.004
            v.co = p

    # 3 Graceful Helical Emerald Illusion Ribbons spiraling cleanly around boots at r = 0.28..0.315
    base_ribbons = [
        ( 35.0, 0.88, 0.310, 0.285, 0.295, plinth_top_z + 0.40, 0.014),
        (155.0, 0.92, 0.305, 0.280, 0.270, plinth_top_z + 0.48, 0.013),
        (268.0, 0.84, 0.312, 0.290, 0.305, plinth_top_z + 0.34, 0.013),
    ]
    for a0_deg, turns, r0, rm, r1, z_end, rb in base_ribbons:
        pts, rads = [], []
        n_st = 14
        a0 = math.radians(a0_deg)
        for k in range(n_st):
            t = k / float(n_st - 1)
            ang = a0 + t * turns * 2.0 * math.pi
            rad = (1.0 - t) ** 2 * r0 + 2.0 * (1.0 - t) * t * rm + (t ** 2) * r1
            z = (z_floor + 0.036) + (z_end - (z_floor + 0.036)) * (t ** 0.92)
            pts.append((math.cos(ang) * rad, math.sin(ang) * rad, z))
            rads.append(rb * (1.0 - 0.84 * (t ** 1.35)) + 0.0020)
        _bm_add_swept_tube(bm_mist, pts, rads, segs=6, cap_ends=True)

    # Left-Hand Conjured Floating Emerald Illusion Orb, Dual Golden Arcane Rings & Casting Wisps!
    orb_center = hand_L.point(0.92, -0.01 * s, 0.048 * s) + Vector((-0.02, -0.04, 0.082)) * s

    bm_core = bmesh.new()
    ret_c = bmesh.ops.create_icosphere(bm_core, subdivisions=2, radius=0.044 * s)
    bmesh.ops.transform(bm_core, matrix=Matrix.Translation(orb_center), verts=ret_c["verts"])

    ret_o = bmesh.ops.create_uvsphere(bm_mist, u_segments=12, v_segments=8, radius=0.068 * s)
    bmesh.ops.transform(bm_mist, matrix=Matrix.Translation(orb_center), verts=ret_o["verts"])

    hand_u = Vector((1.0, 0.0, 0.0))
    hand_v = Vector((0.0, 1.0, 0.0))
    for ri, (ang_off, z_span, r_orb) in enumerate([
        (0.0,  0.24, 0.092),
        (2.1, -0.30, 0.102),
        (4.2,  0.17, 0.082),
    ]):
        r_pts, r_rads = [], []
        for k in range(13):
            t = k / 12.0
            ang = ang_off + t * math.pi * 2.5
            rad = (0.046 + r_orb * math.sin(t * math.pi * 0.85)) * s
            anchor = orb_center.lerp(farm_L.point(0.38), t * 0.68) if ri == 1 else orb_center + Vector((0.0, 0.0, z_span * t * s))
            pt = anchor + (hand_u * math.cos(ang) + hand_v * math.sin(ang)) * rad
            r_pts.append(pt)
            r_rads.append((0.0105 * math.sin(t * math.pi) + 0.0022) * s)
        _bm_add_swept_tube(bm_mist, r_pts, r_rads, segs=5, cap_ends=True)

    bm_ring = bmesh.new()
    sigil_rot = rot_deg(36, -24, 18)
    s_pts = [orb_center + sigil_rot @ Vector((math.cos(2.0 * math.pi * k / 20.0) * 0.100 * s, math.sin(2.0 * math.pi * k / 20.0) * 0.100 * s, 0.0)) for k in range(20)]
    _bm_add_swept_tube(bm_ring, s_pts, 0.0052 * s, segs=5, closed=True)

    sigil_rot2 = rot_deg(-48, 32, -12)
    s_pts2 = [orb_center + sigil_rot2 @ Vector((math.cos(2.0 * math.pi * k / 18.0) * 0.076 * s, math.sin(2.0 * math.pi * k / 18.0) * 0.076 * s, 0.0)) for k in range(18)]
    _bm_add_swept_tube(bm_ring, s_pts2, 0.0042 * s, segs=5, closed=True)

    objs.append(_finalize_bmesh("LokiIllusionMistAndRibbons", bm_mist, mat_mist_trans, smooth=True))
    objs.append(_finalize_bmesh("LokiIllusionOrbCore", bm_core, mat_magic_core, smooth=True))
    objs.append(_finalize_bmesh("LokiArcaneSigilRings", bm_ring, mat_gold, smooth=True))

    return objs, plinth_top_z, z_floor


def _build_loki_cloak_gold_hem_trim(cloak_obj, s, mat_gold):
    """
    Sample the outer bottom hem polyline directly from `cloak_obj` across sorted X-bins
    and sweep a gleaming metallic gold hem trim cord along the sweeping pleated emerald cape!
    """
    verts = [v.co for v in cloak_obj.data.vertices]
    if not verts:
        return None
    min_x = min(p.x for p in verts)
    max_x = max(p.x for p in verts)
    span_x = max(1e-4, max_x - min_x)

    n_bins = 24
    bins = [[] for _ in range(n_bins)]
    for p in verts:
        bi = int(((p.x - min_x) / span_x) * (n_bins - 1))
        bi = max(0, min(n_bins - 1, bi))
        bins[bi].append(p)

    raw_pts = []
    for bucket in bins:
        if not bucket:
            continue
        min_z = min(p.z for p in bucket)
        low_cands = [p for p in bucket if p.z <= min_z + 0.016]
        # Prefer outer-back (+Y) face of the solidified hem
        low_cands.sort(key=lambda p: p.y, reverse=True)
        pick = low_cands[0].copy()
        pick.y += 0.0045 * s
        raw_pts.append(pick)

    if len(raw_pts) < 3:
        return None

    # One gentle Laplacian smoothing pass keeps the golden trim silky across cape pleats
    hem_pts = [raw_pts[0]]
    for i in range(1, len(raw_pts) - 1):
        hem_pts.append(raw_pts[i - 1] * 0.25 + raw_pts[i] * 0.50 + raw_pts[i + 1] * 0.25)
    hem_pts.append(raw_pts[-1])

    bm_trim = bmesh.new()
    _bm_add_swept_tube(bm_trim, hem_pts, 0.0072 * s, segs=6, cap_ends=True)
    return _finalize_bmesh("LokiCloakGoldTrim", bm_trim, mat_gold, smooth=True)


def build_villain_loki(models_dir, mobile_dir):
    """
    Build & dual-export Hero-Tabletop LOKI (Asgardian God of Mischief) — production-grade rigged sculpt:
      - Built via `build_rigged_superhero_statue(archetype='agile')`: tall regal sculpted sorcerer
        anatomy (ZERO boxy chest shelf!), real 5-fingered casting claw & scepter-gripping fist,
        sculpted pale aristocratic face with recessed emerald eyes & pupils!
      - Sleek layered raven-black comic hair blades (`add_layered_comic_hair(..., style='sleek_villain')`)
        — matte/low-specular obsidian, ZERO grey dome or spaghetti sticks!
      - T-pose rigged golden waist belt, gold filigree collar/chest V-trim, 2-tier gold pauldrons,
        split gold-trimmed emerald coat-tails, BVH-cleared emerald cloak with gold hem trim,
        sweeping curved golden horned crown, golden Tesseract scepter & glowing emerald illusion swirl!
    """
    clear_scene()
    all_objs = []

    pose_cfg = {
        "pelvis_offset": (0.0, 0.01, 0.0),
        "pelvis": (-2, 2, -10),
        "spine": (-2, -2, 6),
        "chest": (-2, -1, 6),
        "neck": (3, 1, -4),
        "head": (2, 2, -5),
        # Graceful contrapposto stance poised atop the carved rune stone plinth!
        "thigh_L_dir": (-0.14, -0.26, -0.95),
        "shin_L_dir": (-0.06,  0.04, -0.99),
        "foot_L_dir": (-0.10, -0.99, -0.04),
        "thigh_R_dir": ( 0.16,  0.10, -0.98),
        "shin_R_dir": ( 0.12,  0.20, -0.97),
        "foot_R_dir": ( 0.14, -0.99, -0.04),
        # Right hand gripping tall sleek Golden Tesseract Scepter planted on plinth!
        "uarm_R_dir": ( 0.44, -0.34, -0.82),
        "uarm_R_roll": 12.0,
        "farm_R_dir": ( 0.18, -0.76, -0.60),
        "farm_R_roll": -14.0,
        # Left claw hand raised regally conjuring glowing emerald illusion orb & arcane rings!
        "uarm_L_dir": (-0.64, -0.64,  0.38),
        "uarm_L_roll": -14.0,
        "farm_L_dir": (-0.32, -0.74,  0.58),
        "farm_L_roll": 20.0,
    }

    mat_body = make_pbr_mat(
        "LokiStatueBody", color_hex="#146c3a",
        metallic=0.04, roughness=0.50, coat=0.10, coat_roughness=0.32,
        specular=0.22, use_vertex_color=True, mobile_mat_type=0,
    )
    mat_gold = make_pbr_mat(
        "LokiAsgardGold", color_hex="#f5a512",
        metallic=0.66, roughness=0.22, coat=0.36, coat_roughness=0.14, mobile_mat_type=1,
    )
    mat_emerald_cloth = make_pbr_mat(
        "LokiEmeraldCloth", color_hex="#126b39",
        metallic=0.0, roughness=0.68, coat=0.0, sheen=0.38, specular=0.10,
        use_vertex_color=True, mobile_mat_type=0,
    )
    mat_hair = make_pbr_mat(
        "LokiDarkHairMat", color_hex="#06080d",
        metallic=0.0, roughness=0.90, coat=0.0, sheen=0.0, specular=0.02, mobile_mat_type=0,
    )
    mat_leather = make_pbr_mat(
        "LokiDarkEmeraldLeather", color_hex="#0d3320",
        metallic=0.02, roughness=0.62, coat=0.04, specular=0.12, mobile_mat_type=0,
    )
    mat_stone = make_pbr_mat(
        "LokiRuneStone", color_hex="#334155",
        metallic=0.04, roughness=0.84, specular=0.12,
        use_vertex_color=True, mobile_mat_type=0,
    )
    mat_eye_white = make_pbr_mat(
        "LokiEyeSclera", color_hex="#edf5f0",
        metallic=0.0, roughness=0.20, coat=0.35, specular=0.35, mobile_mat_type=2,
    )
    mat_eye_emerald = make_pbr_mat(
        "LokiEmeraldEyeGlow", color_hex="#22c55e",
        metallic=0.0, roughness=0.14, coat=0.45,
        emission_hex="#16d464", emission_strength=0.65, mobile_mat_type=3,
    )
    mat_pupil = make_pbr_mat(
        "LokiEyePupil", color_hex="#08100c",
        metallic=0.0, roughness=0.25, coat=0.35, mobile_mat_type=0,
    )
    mat_lip_smirk = make_pbr_mat(
        "LokiSmirkTone", color_hex="#b57a6c",
        metallic=0.0, roughness=0.48, mobile_mat_type=0,
    )
    mat_emerald_gem = make_pbr_mat(
        "LokiBeltEmeraldGem", color_hex="#22e874",
        metallic=0.12, roughness=0.12, coat=0.72,
        emission_hex="#10c85c", emission_strength=1.6, mobile_mat_type=3,
    )
    mat_tesseract_core = make_pbr_mat(
        "LokiTesseractGemCore", color_hex="#68f2ff",
        metallic=0.05, roughness=0.08, coat=0.80,
        emission_hex="#1cd8ff", emission_strength=5.0, mobile_mat_type=3,
    )
    mat_tesseract_aura = make_pbr_mat(
        "LokiTesseractAuraMat", color_hex="#3ce4ff",
        metallic=0.0, roughness=0.14,
        emission_hex="#18c8ff", emission_strength=2.4, alpha=0.44, mobile_mat_type=4,
    )
    mat_rune_glow = make_pbr_mat(
        "LokiRuneGlowMat", color_hex="#72ffa8",
        metallic=0.0, roughness=0.14,
        emission_hex="#2cf07c", emission_strength=3.4, mobile_mat_type=3,
    )
    mat_magic_core = make_pbr_mat(
        "LokiIllusionCoreMat", color_hex="#b8ffd4",
        metallic=0.0, roughness=0.10,
        emission_hex="#26f57e", emission_strength=4.2, mobile_mat_type=3,
    )
    mat_mist_trans = make_pbr_mat(
        "LokiIllusionMistMat", color_hex="#28e878",
        metallic=0.02, roughness=0.16, coat=0.50,
        emission_hex="#28d868", emission_strength=1.8, alpha=0.46, mobile_mat_type=4,
    )

    # T-Pose Rigged Gold Waist Belt (zero floating loop!)
    def _build_loki_apose_garments(apose_statue, apose_skel):
        return [
            add_apose_fitted_belt(
                "LokiGoldBeltRigged", apose_statue, apose_skel,
                t_vals=[-0.05, 0.06, 0.18], mat=mat_gold,
                bone_name="spine", segs=26, front_dip=0.08, normal_offset=0.0050,
            ),
        ]

    # 1. Production-Grade Rigged & Posed Tall Regal Asgardian Statue + Sculpted Face & Emerald Eyes!
    statue, face_inserts, rigged_garments, skel = build_rigged_superhero_statue(
        "LokiBodySculpt",
        archetype="agile",
        pose_cfg=pose_cfg,
        hand_styles={"L": "claw", "R": "fist"},
        mat_body=mat_body,
        mat_eye_white=mat_eye_white,
        mat_iris=mat_eye_emerald,
        mat_maw=mat_pupil,
        include_head=True,
        include_eyes=True,
        extra_rigged_objs_fn=_build_loki_apose_garments,
    )
    all_objs.append(statue)
    all_objs.extend(face_inserts)
    s = skel.scale
    b = skel.bulk

    rig_belt = rigged_garments[0]
    enforce_body_clearance(rig_belt, [statue], min_gap=0.0055 * s, smooth_iters=2)
    sol_b = rig_belt.modifiers.new("BeltThick", 'SOLIDIFY')
    sol_b.thickness = 0.0095 * s
    sol_b.offset = 1.0
    apply_modifiers(rig_belt)
    set_smooth(rig_belt)
    all_objs.append(rig_belt)

    chest = skel.b("chest")
    abd = skel.b("abdomen")
    head = skel.b("head")

    # 2. Snug Tailored Gold Collar/Chest Filigree, Pauldrons, Bracers, Boots & Cleared Coat-Tails
    armor_objs, coat_obj, pauldron_obj, belt_obj_old = _build_loki_royal_armor_and_coat(
        statue, skel, s, b, mat_gold, mat_emerald_cloth, mat_emerald_gem,
    )
    # Use the T-pose rigged belt instead of the posed belt so there is ZERO risk of arm ray-hit!
    for ao in armor_objs:
        if ao is belt_obj_old:
            bpy.data.objects.remove(ao, do_unlink=True)
        else:
            all_objs.append(ao)
    belt_obj = rig_belt

    # 3. Carved Rune Stone Plinth + Graceful Emerald Illusion Swirl Framing Boots & Left-Hand Orb
    fx_objs, plinth_top_z, z_floor = _build_loki_rune_plinth_and_illusion_fx(
        skel, s, mat_stone, mat_rune_glow, mat_mist_trans, mat_magic_core, mat_gold,
    )
    all_objs.extend(fx_objs)

    # 4. Emerald-Green Cape with Golden Lining Trim (`add_draped_cape(..., body_objs=...)` -> ZERO clipping!)
    cloak_sh_L = chest.point(0.90, -0.156 * b * s, -0.030 * s)
    cloak_sh_R = chest.point(0.90,  0.156 * b * s, -0.030 * s)
    cloak_top_z = (cloak_sh_L.z + cloak_sh_R.z) * 0.5
    cloak_len = min(1.02, max(0.86, cloak_top_z - (plinth_top_z + 0.03)))
    cloak_obj = add_draped_cape(
        "LokiEmeraldCloak",
        cloak_sh_L,
        cloak_sh_R,
        mat_emerald_cloth,
        length=cloak_len,
        bottom_width_mult=2.22,
        wind_x=-0.18,
        flare_back=0.40,
        folds=4.5,
        fold_depth=0.036,
        thickness=0.014,
        collar_lift=0.032,
        body_objs=[statue, coat_obj, pauldron_obj, belt_obj],
    )
    hem_floor = plinth_top_z + 0.020
    for v in cloak_obj.data.vertices:
        if v.co.z < hem_floor:
            overshoot = hem_floor - v.co.z
            v.co.z = hem_floor
            v.co.y += overshoot * 0.48
    cloak_obj.data.update()

    min_cz = min(v.co.z for v in cloak_obj.data.vertices)
    c_cloak_base = hex_to_srgb("#0f6636")
    c_cloak_hi = hex_to_srgb("#1f8e4f")
    c_cloak_gold = hex_to_srgb("#ebb634")
    c_cloak_lining = hex_to_srgb("#d4a22c")

    def paint_loki_cloak(wpos, wnorm):
        if wpos.z < min_cz + 0.036:
            return c_cloak_gold
        if wnorm.y < -0.35:
            return lerp_rgb(c_cloak_base, c_cloak_lining, min(1.0, (-wnorm.y - 0.35) * 1.35))
        up_f = max(0.0, min(1.0, wnorm.z * 0.5 + 0.5))
        return lerp_rgb(c_cloak_base, c_cloak_hi, up_f * 0.42)

    paint_statue_vertex_colors(cloak_obj, paint_loki_cloak, cavity_strength=0.58)
    all_objs.append(cloak_obj)

    cloak_trim = _build_loki_cloak_gold_hem_trim(cloak_obj, s, mat_gold)
    if cloak_trim is not None:
        all_objs.append(cloak_trim)

    # 5. Sleek Layered Raven-Black Sculpted Hair Blades resting cleanly OVER shoulders & cloak!
    hair_obj = add_layered_comic_hair(
        "LokiDarkHair",
        head,
        mat_hair,
        statue_obj=statue,
        style="sleek_villain",
        scale_mult=1.02,
    )
    enforce_body_clearance(
        hair_obj, [statue, cloak_obj, pauldron_obj],
        min_gap=0.008, push_bias=Vector((0.0, 0.85, 0.25)), smooth_iters=3,
    )
    all_objs.append(hair_obj)

    # 6. Sweeping Curved Golden Horned Crown Helmet (cleared over statue & hair!) + Arched Brows & Smirk!
    helm_objs = _build_loki_horned_helmet_and_face(
        statue, hair_obj, head, s, mat_gold, mat_hair, mat_lip_smirk,
    )
    all_objs.extend(helm_objs)

    # 7. Sleek Ornate Golden Asgardian Scepter with Glowing Cyan Jewel held securely in right hand!
    all_objs.extend(_build_loki_golden_scepter(
        skel.b("hand_R"), plinth_top_z, s, mat_gold, mat_leather, mat_tesseract_core, mat_tesseract_aura,
    ))

    # 8. Multi-Ray BVH Ambient Occlusion + Royal Emerald & Pale Aristocratic Paint!
    SKIN_PALE = hex_to_srgb("#f0d8c6")
    SKIN_SHADE = hex_to_srgb("#d2b09c")
    HAIR_DARK = hex_to_srgb("#0d111a")
    EMERALD = hex_to_srgb("#126b39")
    EMERALD_HI = hex_to_srgb("#1e8c4e")
    EMERALD_DARK = hex_to_srgb("#0b3d22")
    LEATHER_DARK = hex_to_srgb("#12261c")
    GOLD_PAINT = hex_to_srgb("#eab32a")
    GOLD_DARK = hex_to_srgb("#b8861e")

    def paint_loki(wpos, wnorm, ao):
        bname, bt, _ = skel.closest_bone(wpos)
        t_c, rx_c, fy_c = chest.world_to_local(wpos)
        t_a, rx_a, fy_a = abd.world_to_local(wpos)
        t_h, rx_h, fy_h = head.world_to_local(wpos)

        if bname == "head":
            if t_h > 0.66 or fy_h < 0.004 * s:
                return HAIR_DARK
            if 0.24 < t_h < 0.42 and abs(rx_h) > 0.036 * s:
                return lerp_rgb(SKIN_PALE, SKIN_SHADE, 0.35)
            return SKIN_PALE

        if bname == "neck":
            # Strictly keep pale skin on inner upper throat only — ZERO white peeking outside gold collar!
            if bt > 0.36 and abs(rx_c) < 0.052 * s and fy_c > -0.015 * s:
                return SKIN_PALE
            return EMERALD_DARK

        if bname.startswith("uarm"):
            rib = 0.5 + 0.5 * math.sin(bt * 24.0)
            return lerp_rgb(EMERALD_DARK, EMERALD, 0.45 + 0.35 * rib)

        if bname.startswith("farm"):
            if bt > 0.38:
                if bt < 0.48 or bt > 0.86:
                    return GOLD_PAINT
                return EMERALD_DARK
            return EMERALD

        if bname.startswith("hand"):
            return LEATHER_DARK if bt < 0.14 else SKIN_PALE

        if bname == "chest":
            panel = 0.5 + 0.5 * math.sin(t_c * 20.0 + abs(rx_c) * 24.0)
            return lerp_rgb(EMERALD, EMERALD_HI, panel * 0.26)

        if bname in ("spine", "abdomen", "pelvis"):
            if -0.06 < t_a < 0.18:
                return GOLD_PAINT if (t_a > 0.11 or t_a < -0.01) else GOLD_DARK
            return EMERALD if bname in ("spine", "abdomen") else EMERALD_DARK

        if bname.startswith("thigh"):
            rib = 0.5 + 0.5 * math.sin(bt * 26.0)
            return lerp_rgb(LEATHER_DARK, EMERALD_DARK, 0.45 + 0.38 * rib)

        if bname.startswith("shin"):
            sh_b = skel.b(bname)
            ts, _, _ = sh_b.world_to_local(wpos)
            if ts < 0.15:
                return EMERALD_DARK
            if ts < 0.27:
                return GOLD_PAINT
            return LEATHER_DARK

        if bname.startswith("foot"):
            return GOLD_PAINT if bt > 0.74 else LEATHER_DARK

        return EMERALD

    occluders = [statue, belt_obj, coat_obj, pauldron_obj, cloak_obj, hair_obj] + helm_objs[:1]
    bake_bvh_ao_and_paint(
        statue, occluders, paint_loki,
        shadow_tint_hex="#081c14", ao_strength=0.58, cavity_strength=0.40, ao_dist=0.22 * s, n_rays=14,
    )

    bpy.context.view_layer.update()
    ground_scene_objects(all_objs, target_min_z=0.0)
    export_hero_dual("villain_loki", all_objs, models_dir, mobile_dir, mobile_target_tris=4000)
