"""
HERO-TABLETOP — Brawler Superhero Miniature Sculptors (Blender 5.2.1)

Collector-grade anatomical miniature sculptors built on `sculpt_core.py`:
  1. `build_hero_captain_america(models_dir, mobile_dir)` -> exports `hero_captain_america`
  2. `build_hero_hulk(models_dir, mobile_dir)`            -> exports `hero_hulk`

Coordinate convention (`sculpt_core.py`):
  - Blender Z-up, character faces -Y, Right is +X, Left is -X
  - Diorama plinth bottom rests cleanly at Z = 0.0 (footprint radius <= 0.34 / 0.35)
  - Dual-exported via `export_hero_dual` to desktop `.glb` and WebGL2 mobile `.json`
"""

import math
import bpy
import bmesh
from mathutils import Matrix, Vector

from sculpt_core import (
    HeroSkeleton,
    add_faceted_box,
    add_faceted_cylinder,
    add_fitted_bone_collar,
    add_sculpted_rock_mound,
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
# Shared Precision Sculpting & Surface-Projection Helpers
# ---------------------------------------------------------------------------

def _basis_from_z(z_dir, ref=None):
    """Build a right-handed 3x3 rotation matrix whose local +Z aligns with z_dir."""
    z = Vector(z_dir)
    if z.length < 1e-6:
        z = Vector((0.0, 0.0, 1.0))
    else:
        z.normalize()
    if ref is None:
        r = Vector((0.0, 1.0, 0.0)) if abs(z.y) < 0.85 else Vector((1.0, 0.0, 0.0))
    else:
        r = Vector(ref)
        if r.length < 1e-6 or abs(z.dot(r.normalized())) > 0.96:
            r = Vector((1.0, 0.0, 0.0)) if abs(z.x) < 0.85 else Vector((0.0, 0.0, 1.0))
    x = r.cross(z).normalized()
    y = z.cross(x).normalized()
    return Matrix((x, y, z)).transposed()


def _ensure_outward_normals(bm, ref_center):
    """Guarantee an open manifold shell has outward-pointing normals before SOLIDIFY(offset=1.0)."""
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ref = Vector(ref_center)
    score = 0.0
    for f in bm.faces:
        score += (f.calc_center_median() - ref).dot(f.normal)
    if score < 0.0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces)


def _finalize_bmesh(
    name,
    bm,
    mat,
    parent=None,
    smooth=True,
    solidify=0.0,
    solidify_offset=0.0,
    bevel=0.0,
    subsurf=0,
    outward_ref=None,
):
    """Finalize a BMesh into a linked Blender object with optional modifiers applied."""
    if outward_ref is not None:
        _ensure_outward_normals(bm, outward_ref)
    else:
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    link_obj(obj, parent=parent)
    if mat is not None:
        obj.data.materials.append(mat)

    if subsurf > 0:
        sub = obj.modifiers.new("Subsurf", 'SUBSURF')
        sub.levels = subsurf
        sub.render_levels = subsurf
    if solidify > 0.0:
        sol = obj.modifiers.new("Solidify", 'SOLIDIFY')
        sol.thickness = solidify
        sol.offset = solidify_offset
    if bevel > 0.0:
        bv = obj.modifiers.new("Bevel", 'BEVEL')
        bv.width = bevel
        bv.segments = 2
        bv.limit_method = 'ANGLE'
        bv.angle_limit = math.radians(34)

    if obj.modifiers:
        apply_modifiers(obj)
    if smooth:
        set_smooth(obj)
    return obj


def _paint_solid_cavity(obj, base_hex, cavity_strength=0.48, rim_hex=None):
    """Apply collector-grade cavity-wash vertex paint (`Col`) to cloth, hair, brick, or stone."""
    base_rgb = hex_to_srgb(base_hex)
    rim_rgb = hex_to_srgb(rim_hex) if rim_hex else None

    def _fn(wpos, wnorm):
        if rim_rgb is not None:
            up_f = max(0.0, min(1.0, wnorm.z * 0.5 + 0.5))
            return lerp_rgb(base_rgb, rim_rgb, up_f * 0.38)
        return base_rgb

    paint_statue_vertex_colors(obj, _fn, cavity_strength=cavity_strength)


def _bm_add_quad_grid(bm, grid, closed_u=False):
    """Create quad faces across a 2D list of BMesh vertices `grid[row][col]`."""
    rows = len(grid)
    cols = len(grid[0])
    for r in range(rows - 1):
        c_end = cols if closed_u else (cols - 1)
        for c in range(c_end):
            nc = (c + 1) % cols
            bm.faces.new((grid[r][c], grid[r][nc], grid[r + 1][nc], grid[r + 1][c]))


def _bm_add_swept_tube(bm, points, radii, segs=8, cap_ends=True, closed=False):
    """Append a parallel-transport tapered 3D tube directly into an existing BMesh."""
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


def _bm_add_ellipsoid(bm, center, radii, rot_mat3=None, segs=14, rings=9):
    """Append an oriented clay ellipsoid directly into `bm`."""
    ret = bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=rings, radius=1.0)
    verts = ret["verts"]
    scale_m = Matrix.Diagonal((radii[0], radii[1], radii[2], 1.0))
    rm = rot_mat3.to_4x4() if rot_mat3 is not None else Matrix.Identity(4)
    xf = Matrix.Translation(Vector(center)) @ rm @ scale_m
    bmesh.ops.transform(bm, matrix=xf, verts=verts)


def _bm_add_capsule(bm, p0, p1, r0, r1, rx_ratio=1.0, segs=12):
    """Tapered organic clay capsule bridging p0 -> p1 with rounded ends."""
    v0 = Vector(p0)
    v1 = Vector(p1)
    d = v1 - v0
    if d.length < 1e-4:
        _bm_add_ellipsoid(bm, v0, (r0, r0, r0), segs=segs)
        return
    z_ax = d.normalized()
    ref = Vector((0.0, 1.0, 0.0)) if abs(z_ax.y) < 0.85 else Vector((1.0, 0.0, 0.0))
    x_ax = ref.cross(z_ax).normalized()
    y_ax = z_ax.cross(x_ax).normalized()
    rm = Matrix((x_ax, y_ax, z_ax)).transposed()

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


def _project_to_statue(statue_obj, ray_origin_w, ray_dir_w, normal_offset=0.004, max_dist=0.36):
    """Raycast onto the voxel-remeshed statue with closest_point fallback for millimeter-tight relief."""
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


def _star_outline_2d(r_outer, r_inner):
    """Return 10 alternating (outer tip, inner valley) 2D points for a crisp 5-point star (+Y up)."""
    pts = []
    for i in range(10):
        ang = math.pi * 0.5 - i * (math.pi / 5.0)
        rad = r_outer if (i % 2 == 0) else r_inner
        pts.append((math.cos(ang) * rad, math.sin(ang) * rad))
    return pts


# ---------------------------------------------------------------------------
# HERO 1: CAPTAIN AMERICA — FIRST AVENGER SUPER-SOLDIER
# ---------------------------------------------------------------------------

def _build_cap_torso_star(name, statue_obj, chest, s, mat_star, side_sign=1.0, c_t=0.67):
    """
    Sculpt a crisp raised 3D metallic-silver 5-point star projected millimeter-tight onto
    Captain America's front chest (`side_sign=+1.0`) OR upper back (`side_sign=-1.0`)!
    """
    bm = bmesh.new()
    r_out = (0.068 if side_sign > 0.0 else 0.062) * s
    r_in = r_out * 0.40
    star_2d = _star_outline_2d(r_out, r_in)
    fy_probe = side_sign * 0.24 * s

    front_pts = []
    back_pts = []
    for ux, uy in star_2d:
        # Mirror ux on the back so winding and upright apex stay crisp from behind
        rx_u = ux * side_sign
        t_v = c_t + uy / (0.255 * s)
        ro = chest.point(t_v, rx_u * 1.04, fy_probe)
        tgt = chest.point(t_v, rx_u * 0.22, 0.0)
        p_s, n_s = _project_to_statue(statue_obj, ro, (tgt - ro).normalized(), normal_offset=0.0)
        front_pts.append(p_s + n_s * (0.0072 * s))
        back_pts.append(p_s - n_s * (0.0045 * s))

    ro_c = chest.point(c_t, 0.0, fy_probe)
    tgt_c = chest.point(c_t, 0.0, 0.0)
    pc, nc = _project_to_statue(statue_obj, ro_c, (tgt_c - ro_c).normalized(), normal_offset=0.0)

    v_fc = bm.verts.new(pc + nc * (0.0120 * s))
    v_bc = bm.verts.new(pc - nc * (0.0045 * s))
    f_ring = [bm.verts.new(p) for p in front_pts]
    b_ring = [bm.verts.new(p) for p in back_pts]

    n = len(star_2d)
    for i in range(n):
        ni = (i + 1) % n
        bm.faces.new((v_fc, f_ring[ni], f_ring[i]))
        bm.faces.new((v_bc, b_ring[i], b_ring[ni]))
        bm.faces.new((f_ring[ni], b_ring[ni], b_ring[i], f_ring[i]))

    return _finalize_bmesh(name, bm, mat_star, smooth=False)


def _build_cap_torso_stripes_and_seam(statue_obj, chest, abd, s, mat_crimson, mat_cowl_blue):
    """
    Sculpt razor-sharp physical 3D crimson vertical torso stripe bands wrapping front, sides,
    and back of Captain America's white abdomen/lower-chest field, capped cleanly by a crisp
    cobalt-blue chest-seam trim band! Eliminates blurry vertex-color interpolation completely!
    """
    objs = []

    # Helper to sample a point along the abdomen->lower-chest vertical centerline (v in [0, 1])
    def _torso_center(v):
        if v <= 0.65:
            ta = 0.10 + (v / 0.65) * 0.90  # abd t = 0.10 -> 1.00
            return abd.point(ta, 0.0, 0.0), abd.basis
        tc = ((v - 0.65) / 0.35) * 0.32  # chest t = 0.00 -> 0.32 (right beneath pectorals!)
        return chest.point(tc, 0.0, 0.0), chest.basis

    def _proj_torso(v, ang, lift_s):
        c_pt, basis = _torso_center(v)
        rad_dir = (basis @ Vector((math.sin(ang), -math.cos(ang), 0.0))).normalized()
        # Start cleanly at 0.195*s (outside ribcage/obliques, strictly inside both raised arms!)
        ro = c_pt + rad_dir * (0.195 * s)
        p_s, n_s = _project_to_statue(statue_obj, ro, -rad_dir, normal_offset=0.0, max_dist=0.19 * s)
        return p_s + n_s * (lift_s * s), n_s

    # 1. Six Crisp Physical 3D Raised Crimson Vertical Stripes evenly spaced around 360 deg:
    #    0 deg (front center), +/-60 deg (front flanks), +/-120 deg (back flanks), 180 deg (back center)
    bm_stripes = bmesh.new()
    stripe_centers_deg = [0.0, 60.0, -60.0, 120.0, -120.0, 180.0]
    half_ang = math.radians(13.5)  # 27 deg red / 33 deg crisp pure white between every band!
    n_rows = 8
    n_cols = 4

    for deg in stripe_centers_deg:
        ang_c = math.radians(deg)
        grid_f = []
        grid_b = []
        for ir in range(n_rows):
            v = ir / (n_rows - 1)
            row_f = []
            row_b = []
            for ic in range(n_cols):
                u = (ic / (n_cols - 1)) * 2.0 - 1.0
                ang = ang_c + u * half_ang
                pf, ns = _proj_torso(v, ang, 0.0046)
                pb = pf - ns * (0.0080 * s)  # back embedded cleanly inside white torso surface
                row_f.append(bm_stripes.verts.new(pf))
                row_b.append(bm_stripes.verts.new(pb))
            grid_f.append(row_f)
            grid_b.append(row_b)

        _bm_add_quad_grid(bm_stripes, grid_f, closed_u=False)
        # Reversed back faces
        for ir in range(n_rows - 1):
            for ic in range(n_cols - 1):
                bm_stripes.faces.new((
                    grid_b[ir][ic],
                    grid_b[ir + 1][ic],
                    grid_b[ir + 1][ic + 1],
                    grid_b[ir][ic + 1],
                ))
        # Left & right crisp vertical side walls
        for ir in range(n_rows - 1):
            bm_stripes.faces.new((grid_f[ir][0], grid_f[ir + 1][0], grid_b[ir + 1][0], grid_b[ir][0]))
            bm_stripes.faces.new((grid_f[ir][-1], grid_b[ir][-1], grid_b[ir + 1][-1], grid_f[ir + 1][-1]))
        # Top & bottom end caps
        for ic in range(n_cols - 1):
            bm_stripes.faces.new((grid_f[0][ic], grid_b[0][ic], grid_b[0][ic + 1], grid_f[0][ic + 1]))
            bm_stripes.faces.new((grid_f[-1][ic], grid_f[-1][ic + 1], grid_b[-1][ic + 1], grid_b[-1][ic]))

    objs.append(_finalize_bmesh("CapTorsoCrimsonStripes", bm_stripes, mat_crimson, smooth=True))

    # 2. Crisp Cobalt-Blue Chest-Seam Piping Band sealing top of stripes at chest t = 0.39!
    bm_seam = bmesh.new()
    segs = 32
    seam_pts = []
    for k in range(segs):
        ang = 2.0 * math.pi * k / segs
        p_s, _ = _proj_torso(0.98, ang, 0.0042)
        seam_pts.append(p_s)
    _bm_add_swept_tube(bm_seam, seam_pts, 0.0058 * s, segs=6, closed=True)
    objs.append(_finalize_bmesh("CapChestSeamTrim", bm_seam, mat_cowl_blue, smooth=True))

    return objs


def _build_cap_helmet_emblems_and_wings(statue_obj, head, s, mat_cowl_blue, mat_white):
    """
    Sculpt Captain America's iconic winged comic cowl helmet conformed tightly onto his sculpted head:
      - Contoured 3D Cobalt-Blue Helmet Shell hugging cranium, forehead, temples, nosebridge & cheeks
        with crisp openings framing his sculpted eyes, nose, cheekbones, determined lips & square jaw!
      - Contoured 3D Chinstrap wrapping cleanly under his square jaw
      - Crisp raised sculpted white forehead "A" emblem projected onto his brow
      - Twin sculpted white 3-feather temple side-wings rooted solidly inside the helmet temples
    """
    objs = []
    head_core = head.point(0.54, 0.0, 0.0)
    hs = head.length / 0.180

    def _proj_head(rx_s, t_val, lift_s=0.0060):
        ro = head.point(t_val, rx_s * hs, 0.17 * hs)
        tgt = head.point(t_val, 0.0, -0.01 * hs)
        ps, ns = _project_to_statue(statue_obj, ro, (tgt - ro).normalized(), normal_offset=0.0)
        return ps + ns * (lift_s * s), ns

    # 1. Contoured 3D Cobalt-Blue Helmet Dome + Nosebridge & Cheek-Guard Rim (crisp blue-to-skin edge!)
    bm_helm = bmesh.new()
    # Sculpt upper dome & rear cowl cleanly from brow ridge (t=0.56 front, t=0.14 back/sides) up to crown (t=1.02)
    n_az = 28
    n_el = 8
    grid_h = []
    for ie in range(n_el):
        v = ie / float(n_el - 1)  # 0 = lower rim -> 1 = near crown apex
        row = []
        for ia in range(n_az):
            ang = 2.0 * math.pi * ia / n_az  # 0 = front (+fy), pi = back (-fy)
            front_w = max(0.0, math.cos(ang))
            side_w = abs(math.sin(ang))
            # Lower rim sits cleanly ABOVE his eyes across the brow (0.585), dips at nosebridge (0.460),
            # wraps smoothly down temples/cheeks (0.28) and covers back of skull down to nape (0.08)!
            ang_s = ang if ang <= math.pi else ang - 2.0 * math.pi
            eye_notch = math.exp(-((abs(ang_s) - 0.36) / 0.24) ** 2)
            nose_dip = math.exp(-((ang_s / 0.14) ** 2))
            t_bot = 0.08 + 0.49 * (front_w ** 1.35) + 0.095 * eye_notch - 0.115 * nose_dip + 0.14 * (side_w ** 2) * (1.0 - front_w)
            t_cur = t_bot + (0.985 - t_bot) * (v ** 0.85)
            r_probe = 0.15 * hs * (1.0 - 0.55 * (v ** 2.2))
            ro = head.point(t_cur, math.sin(ang) * r_probe, math.cos(ang) * r_probe)
            tgt = head.point(min(0.68, t_cur), 0.0, -0.005 * hs)
            if v > 0.96:
                ro = head.point(1.16, math.sin(ang) * 0.020 * hs, math.cos(ang) * 0.020 * hs)
                tgt = head.point(0.62, 0.0, 0.0)
            ps, ns = _project_to_statue(statue_obj, ro, (tgt - ro).normalized(), normal_offset=0.0038 * s)
            row.append(bm_helm.verts.new(ps))
        grid_h.append(row)
    _bm_add_quad_grid(bm_helm, grid_h, closed_u=True)
    # Cap crown apex cleanly
    ro_top = head.point(1.22, 0.0, 0.0)
    p_top, _ = _project_to_statue(statue_obj, ro_top, (head.point(0.55, 0, 0) - ro_top).normalized(), normal_offset=0.0040 * s)
    v_top = bm_helm.verts.new(p_top)
    for ia in range(n_az):
        ni = (ia + 1) % n_az
        bm_helm.faces.new((grid_h[-1][ia], grid_h[-1][ni], v_top))

    helm_obj = _finalize_bmesh(
        "CapHelmetShell", bm_helm, mat_cowl_blue,
        smooth=True, solidify=0.0045 * s, solidify_offset=1.0, outward_ref=head_core,
    )
    objs.append(helm_obj)

    # 2. Contoured 3D Cobalt-Blue Helmet Brow Rim & Cheek-to-Jaw Chinstrap Trim (frames eyes & square jaw!)
    bm_rim = bmesh.new()
    brow_uvs = [
        (-0.058, 0.34),
        (-0.056, 0.48),
        (-0.044, 0.605),
        (-0.015, 0.590),
        ( 0.000, 0.465),  # crisp nosebridge V-peak cleanly between both eyes!
        ( 0.015, 0.590),
        ( 0.044, 0.605),
        ( 0.056, 0.48),
        ( 0.058, 0.34),
    ]
    brow_pts = [_proj_head(u, t, 0.0048)[0] for u, t in brow_uvs]
    brow_rads = [0.0052 * s, 0.0058 * s, 0.0062 * s, 0.0056 * s, 0.0062 * s,
                 0.0056 * s, 0.0062 * s, 0.0058 * s, 0.0052 * s]
    _bm_add_swept_tube(bm_rim, brow_pts, brow_rads, segs=7, cap_ends=True)

    # Chinstrap wrapping neatly from temples along jawline corners under chin!
    for sign in (-1.0, 1.0):
        strap_pts = []
        for t_st, rx_st, fy_st in [
            (0.42, sign * 0.068, 0.010),
            (0.26, sign * 0.062, 0.026),
            (0.14, sign * 0.048, 0.044),
            (0.05, sign * 0.026, 0.046),
        ]:
            ro = head.point(t_st, rx_st * 2.2 * hs, fy_st * 2.2 * hs)
            tgt = head.point(t_st, 0.0, 0.0)
            ps, _ = _project_to_statue(statue_obj, ro, (tgt - ro).normalized(), normal_offset=0.0038 * s)
            strap_pts.append(ps)
        _bm_add_swept_tube(bm_rim, strap_pts, [0.0062 * s, 0.0058 * s, 0.0054 * s, 0.0046 * s], segs=7)
    objs.append(_finalize_bmesh("CapHelmetRim", bm_rim, mat_cowl_blue, smooth=True))

    # 3. Raised Sculpted Pure-White Forehead "A" Emblem (3 crisp surface-projected solid bars!)
    bm_a = bmesh.new()

    def _add_bar_on_forehead(p_uv0, p_uv1, half_w_s):
        p0, n0 = _proj_head(p_uv0[0], p_uv0[1], 0.0112)
        p1, n1 = _proj_head(p_uv1[0], p_uv1[1], 0.0112)
        pm, nm = _proj_head((p_uv0[0] + p_uv1[0]) * 0.5, (p_uv0[1] + p_uv1[1]) * 0.5, 0.0118)
        seg_dir = (p1 - p0).normalized()
        avg_n = (n0 + nm + n1).normalized()
        side = avg_n.cross(seg_dir).normalized() * (half_w_s * s)
        back = -avg_n * (0.0105 * s)
        rings = []
        for pc in (p0, pm, p1):
            rings.append([
                bm_a.verts.new(pc - side),
                bm_a.verts.new(pc + side),
                bm_a.verts.new(pc + side + back),
                bm_a.verts.new(pc - side + back),
            ])
        for ri in range(len(rings) - 1):
            ra, rb = rings[ri], rings[ri + 1]
            for k in range(4):
                nk = (k + 1) % 4
                bm_a.faces.new((ra[k], ra[nk], rb[nk], rb[k]))
        bm_a.faces.new(list(reversed(rings[0])))
        bm_a.faces.new(rings[-1])

    _add_bar_on_forehead((-0.022, 0.625), (-0.001, 0.855), 0.0055)
    _add_bar_on_forehead(( 0.022, 0.625), ( 0.001, 0.855), 0.0055)
    _add_bar_on_forehead((-0.014, 0.710), ( 0.014, 0.710), 0.0046)
    objs.append(_finalize_bmesh("CapForeheadA", bm_a, mat_white, smooth=False))

    # 4. Twin Sculpted Pure-White Mini Side-Wings rooted cleanly inside the helmet temples!
    bm_wings = bmesh.new()
    up_dir = head.basis @ Vector((0.0, 0.0, 1.0))

    for sign in (-1.0, 1.0):
        ro_t = head.point(0.62, sign * 0.17 * hs, 0.010 * hs)
        tgt_t = head.point(0.62, 0.0, 0.004 * hs)
        p_temple, _ = _project_to_statue(statue_obj, ro_t, (tgt_t - ro_t).normalized(), normal_offset=0.002 * s)
        ret = bmesh.ops.create_uvsphere(bm_wings, u_segments=10, v_segments=6, radius=1.0)
        xf = Matrix.Translation(p_temple) @ head.basis.to_4x4() @ Matrix.Diagonal((0.011 * s, 0.013 * s, 0.016 * s, 1.0))
        bmesh.ops.transform(bm_wings, matrix=xf, verts=ret["verts"])

        out_dir = (head.basis @ Vector((sign, 0.14, 0.06))).normalized()
        feather_specs = [
            (0.67,  0.012, 0.106, -0.056, 0.92, 0.011, 0.020),
            (0.62,  0.006, 0.102, -0.060, 0.78, 0.010, 0.018),
            (0.57,  0.000, 0.094, -0.052, 0.64, 0.008, 0.015),
        ]
        for tr, fyr, rxt, fyt, tt, bow, fw in feather_specs:
            v0 = head.point(tr, sign * 0.058 * hs, fyr * hs)
            v1 = head.point(tt, sign * rxt * hs, fyt * hs)
            span = (v1 - v0).normalized()
            edge_dir = span.cross(out_dir).normalized()
            if edge_dir.dot(up_dir) < 0.0:
                edge_dir = -edge_dir

            stations = [
                (0.00, 0.58, 0.0048),
                (0.38, 1.00, 0.0054),
                (0.76, 0.76, 0.0038),
                (1.00, 0.14, 0.0016),
            ]
            rings = []
            for frac, w_mult, th in stations:
                c = v0.lerp(v1, frac) + out_dir * (math.sin(frac * math.pi) * bow * s)
                hw = fw * 0.5 * w_mult * s
                th_s = th * s
                rings.append([
                    bm_wings.verts.new(c + edge_dir * hw),
                    bm_wings.verts.new(c + out_dir * th_s),
                    bm_wings.verts.new(c - edge_dir * hw),
                    bm_wings.verts.new(c - out_dir * th_s),
                ])
            for ri in range(len(rings) - 1):
                ra, rb = rings[ri], rings[ri + 1]
                for k in range(4):
                    nk = (k + 1) % 4
                    bm_wings.faces.new((ra[k], ra[nk], rb[nk], rb[k]))
            bm_wings.faces.new(list(reversed(rings[0])))
            bm_wings.faces.new(rings[-1])

    objs.append(_finalize_bmesh("CapTempleWings", bm_wings, mat_white, smooth=False))
    return objs


def _build_cap_utility_belt(statue_obj, abd, s, mat_leather, mat_leather_dark, mat_silver):
    """
    Sculpt Captain America's physical 3D dark-brown tactical utility belt conformed tightly
    around his waist via surface projection + outward solidify (zero body clipping, zero gap!),
    with 6 beveled ammo pouches & gleaming metallic silver center buckle!
    """
    objs = []
    segs = 28
    belt_h = 0.050 * s
    belt_thick = 0.015 * s

    def _belt_surface_pt(ang, z_off):
        c_pt = abd.point(0.11, 0.0, 0.0, z_off)
        rad_dir = (abd.basis @ Vector((math.sin(ang), -math.cos(ang), 0.0))).normalized()
        ro = c_pt + rad_dir * (0.195 * s)
        ps, ns = _project_to_statue(statue_obj, ro, -rad_dir, normal_offset=0.0035 * s, max_dist=0.19 * s)
        return ps, rad_dir

    # 1. Surface-Conformed Heavy Leather Waist Strap (solidified strictly OUTWARD!)
    bm_belt = bmesh.new()
    rings = []
    for z_off in (-belt_h * 0.5, 0.0, belt_h * 0.5):
        ring = []
        for i in range(segs):
            a = 2.0 * math.pi * i / segs
            dip = -belt_h * 0.08 * (max(0.0, math.cos(a)) ** 2)
            p, _ = _belt_surface_pt(a, z_off + dip)
            ring.append(bm_belt.verts.new(p))
        rings.append(ring)
    _bm_add_quad_grid(bm_belt, rings, closed_u=True)
    belt_obj = _finalize_bmesh(
        "CapUtilityBelt", bm_belt, mat_leather,
        smooth=True, solidify=belt_thick, solidify_offset=1.0,
        outward_ref=abd.point(0.11, 0.0, 0.0),
    )
    objs.append(belt_obj)

    up_ax = (abd.basis @ Vector((0.0, 0.0, 1.0))).normalized()

    # 2. Gleaming Metallic Silver Center Buckle seated proudly on outer front of belt!
    p_front, out_front = _belt_surface_pt(0.0, -belt_h * 0.06)
    buckle_pos = p_front + out_front * (belt_thick + 0.005 * s)
    objs.append(add_faceted_box(
        "CapBeltBuckle", buckle_pos, (0.056 * s, 0.016 * s, 0.048 * s),
        abd.basis, mat_silver, bevel=0.004 * s, smooth=False,
    ))
    objs.append(add_faceted_box(
        "CapBeltBuckleCore", buckle_pos + out_front * (0.005 * s),
        (0.032 * s, 0.012 * s, 0.028 * s),
        abd.basis, mat_leather_dark, bevel=0.002 * s, smooth=False,
    ))

    # 3. 6 Sculpted Tactical Ammo Pouches seated directly onto the conformed outer belt surface!
    pouch_angles_deg = [-44.0, 44.0, -90.0, 90.0, -140.0, 140.0]
    for pi, deg in enumerate(pouch_angles_deg):
        ang = math.radians(deg)
        p_surf, out_dir = _belt_surface_pt(ang, -0.003 * s)
        p_pos = p_surf + out_dir * (belt_thick + 0.012 * s)
        right_ax = up_ax.cross(out_dir).normalized()
        p_basis = Matrix((right_ax, -out_dir, up_ax)).transposed()

        objs.append(add_faceted_box(
            f"CapBeltPouch_{pi}", p_pos, (0.044 * s, 0.030 * s, 0.056 * s),
            p_basis, mat_leather, bevel=0.005 * s, smooth=False,
        ))
        flap_pos = p_pos + up_ax * (0.017 * s) + out_dir * (0.005 * s)
        objs.append(add_faceted_box(
            f"CapBeltPouchFlap_{pi}", flap_pos, (0.046 * s, 0.024 * s, 0.021 * s),
            p_basis, mat_leather_dark, bevel=0.003 * s, smooth=False,
        ))
        snap_pos = p_pos + up_ax * (0.008 * s) + out_dir * (0.017 * s)
        snap_basis = _basis_from_z(out_dir, up_ax)
        objs.append(add_faceted_cylinder(
            f"CapBeltPouchSnap_{pi}", snap_pos, 0.0055 * s, 0.0048 * s, 0.005 * s,
            snap_basis, mat_silver, segs=8, bevel=0.0, smooth=True,
        ))

    return objs


def _build_vibranium_shield_and_swoosh(
    farm_L,
    hand_L,
    s,
    mat_red,
    mat_white,
    mat_blue,
    mat_silver,
    mat_steel_back,
    mat_leather,
    mat_kinetic_arc,
):
    """
    Build Captain America's iconic circular domed brushed-metallic Vibranium Shield mounted
    STRICTLY FLUSH & PARALLEL along his left forearm (`farm_L`), with:
      - Concentric sculpted beveled metallic rings (`red / white / red / blue` + raised silver star)
      - Brushed steel concave rear backing with twin dark-brown leather arm-straps STRICTLY on the
        concave back/inside surface wrapping his forearm & gripping fist (ZERO red peg sticking out!)
      - Subtle translucent cyan-white ricochet swoosh cleanly OUTSIDE the shield perimeter
        (`r = 1.15..1.44 R`, clear visible air gap — ZERO rim intersection from any 360 deg angle!)
    """
    objs = []

    # Orthogonalize shield normal strictly perpendicular to left forearm axis so the shield lies
    # flat along the outer side of his left forearm and his fist curls cleanly behind the dome!
    arm_axis = farm_L.vec.normalized()
    rough_norm = Vector((-0.34, -0.92, 0.14)).normalized()
    sh_norm = (rough_norm - arm_axis * rough_norm.dot(arm_axis)).normalized()

    # In-plane orthonormal basis: +sh_v points UP (+Z), +sh_u points to viewer's right
    sh_u = Vector((0.0, 0.0, 1.0)).cross(sh_norm).normalized()
    sh_v = sh_norm.cross(sh_u).normalized()
    if sh_v.z < 0.0:
        sh_u = -sh_u
        sh_v = -sh_v

    # Position shield center snugly on the outer face of mid-distal forearm (clears forearm, cuff, fist & upper arm!)
    anchor_arm = farm_L.point(0.65, 0.0, 0.0)
    sh_center = anchor_arm + sh_norm * (0.053 * s)

    R = 0.244 * s
    dome_depth = 0.040 * s

    def _dome_pt(r_frac, ang, z_extra=0.0):
        rad = r_frac * R
        z_dome = dome_depth * (1.0 - (r_frac * r_frac)) + z_extra
        return sh_center + sh_u * (math.cos(ang) * rad) + sh_v * (math.sin(ang) * rad) + sh_norm * z_dome

    def _shield_back_point_above(world_pt, z_offset=-0.0175 * s):
        """Project any rear forearm/hand point cleanly onto the concave steel back surface."""
        rel = world_pt - sh_center
        u_c = rel.dot(sh_u)
        v_c = rel.dot(sh_v)
        r_pl = math.hypot(u_c, v_c)
        rf = min(0.88, r_pl / R)
        z_back = dome_depth * (1.0 - rf * rf) + z_offset
        return sh_center + sh_u * u_c + sh_v * v_c + sh_norm * z_back

    def _make_concentric_ring(name, r0, r1, mat, segs=30, z_lift=0.0, thick=0.013 * s):
        bm = bmesh.new()
        r_mid = (r0 + r1) * 0.5
        rings_f = []
        rings_b = []
        r_vals = [r0, r_mid, r1] if r0 > 0.01 else [0.16, r1]
        for rf in r_vals:
            rf_ring = []
            rb_ring = []
            for i in range(segs):
                a = 2.0 * math.pi * i / segs
                rf_ring.append(bm.verts.new(_dome_pt(rf, a, z_lift)))
                rb_ring.append(bm.verts.new(_dome_pt(rf, a, z_lift - thick)))
            rings_f.append(rf_ring)
            rings_b.append(rb_ring)

        _bm_add_quad_grid(bm, rings_f, closed_u=True)
        for ri in range(len(rings_b) - 1):
            ra, rb = rings_b[ri], rings_b[ri + 1]
            for i in range(segs):
                ni = (i + 1) % segs
                bm.faces.new((ra[i], rb[i], rb[ni], ra[ni]))

        for i in range(segs):
            ni = (i + 1) % segs
            bm.faces.new((rings_f[-1][i], rings_f[-1][ni], rings_b[-1][ni], rings_b[-1][i]))
            if r0 > 0.01:
                bm.faces.new((rings_f[0][ni], rings_f[0][i], rings_b[0][i], rings_b[0][ni]))

        if r0 <= 0.01:
            vf_c = bm.verts.new(_dome_pt(0.0, 0.0, z_lift))
            vb_c = bm.verts.new(_dome_pt(0.0, 0.0, z_lift - thick))
            for i in range(segs):
                ni = (i + 1) % segs
                bm.faces.new((vf_c, rings_f[0][i], rings_f[0][ni]))
                bm.faces.new((vb_c, rings_b[0][ni], rings_b[0][i]))

        return _finalize_bmesh(name, bm, mat, smooth=True)

    # 1. Four Crisp Concentric Vibranium Metallic Rings (Outer Red, White, Inner Red, Royal Blue!)
    objs.append(_make_concentric_ring("CapShieldRing_OuterRed", 0.775, 1.000, mat_red,   segs=32, z_lift=0.0010 * s, thick=0.014 * s))
    objs.append(_make_concentric_ring("CapShieldRing_White",    0.575, 0.778, mat_white, segs=30, z_lift=0.0016 * s, thick=0.013 * s))
    objs.append(_make_concentric_ring("CapShieldRing_InnerRed", 0.375, 0.578, mat_red,   segs=28, z_lift=0.0020 * s, thick=0.013 * s))
    objs.append(_make_concentric_ring("CapShieldField_Blue",    0.000, 0.379, mat_blue,  segs=26, z_lift=0.0024 * s, thick=0.013 * s))

    # 2. Raised Gleaming Metallic Silver 5-Point Star right in the center of the Royal Blue Field!
    bm_star = bmesh.new()
    star_pts = _star_outline_2d(0.352, 0.138)
    v_apex = bm_star.verts.new(_dome_pt(0.0, 0.0, 0.0128 * s))
    v_back_c = bm_star.verts.new(_dome_pt(0.0, 0.0, 0.0005 * s))
    f_star = []
    b_star = []
    for ux, uy in star_pts:
        rf = math.hypot(ux, uy)
        ang = math.atan2(uy, ux)
        f_star.append(bm_star.verts.new(_dome_pt(rf, ang, 0.0070 * s)))
        b_star.append(bm_star.verts.new(_dome_pt(rf, ang, 0.0010 * s)))
    for i in range(10):
        ni = (i + 1) % 10
        bm_star.faces.new((v_apex, f_star[i], f_star[ni]))
        bm_star.faces.new((v_back_c, b_star[ni], b_star[i]))
        bm_star.faces.new((f_star[i], b_star[i], b_star[ni], f_star[ni]))
    objs.append(_finalize_bmesh("CapShieldCenterStar", bm_star, mat_silver, smooth=False))

    # 3. Brushed Steel Concave Rear Backing
    objs.append(_make_concentric_ring("CapShieldSteelBack", 0.000, 0.948, mat_steel_back, segs=26, z_lift=-0.0115 * s, thick=0.006 * s))

    # 4. Twin Clean Dark-Brown Leather Forearm & Hand Straps STRICTLY on the Concave Rear Backing!
    #    Each strap forms a flat U-cradle anchored squarely onto the steel back and hugging the back
    #    side of his forearm and gripping wrist — ZERO peg sticking out, ZERO bleed through front!
    bm_straps = bmesh.new()
    perp_arm = arm_axis.cross(sh_norm).normalized()

    strap_defs = [
        # (center_pt, half_span_perp, wrap_radius_behind, strap_width, strap_thick)
        (farm_L.point(0.28, 0.0, 0.0), 0.056 * s, 0.048 * s, 0.028 * s, 0.0065 * s),  # Forearm cradle strap
        (hand_L.point(0.32, 0.0, 0.0), 0.046 * s, 0.036 * s, 0.024 * s, 0.0060 * s),  # Hand-grip strap
    ]
    for p_arm, h_span, r_wrap, s_w, s_th in strap_defs:
        # Build 9-station U-strap path starting on steel back (-perp), curving snugly around rear
        # of arm (-sh_norm), and returning solidly onto steel back (+perp)!
        p_back_c = _shield_back_point_above(p_arm, z_offset=-0.0168 * s)
        p_anchor_L = _shield_back_point_above(p_arm - perp_arm * h_span, z_offset=-0.0155 * s)
        p_anchor_R = _shield_back_point_above(p_arm + perp_arm * h_span, z_offset=-0.0155 * s)

        u_pts = [p_anchor_L]
        for k in range(7):
            ang = math.pi * (k / 6.0)  # 0 (-perp) -> pi/2 (-sh_norm behind arm) -> pi (+perp)
            pt_ring = p_arm - perp_arm * (math.cos(ang) * r_wrap) - sh_norm * (math.sin(ang) * r_wrap)
            # Clamp strictly behind steel backing so strap NEVER penetrates front face!
            rel_s = (pt_ring - p_back_c).dot(sh_norm)
            if rel_s > -0.002 * s:
                pt_ring = pt_ring - sh_norm * (rel_s + 0.002 * s)
            u_pts.append(pt_ring)
        u_pts.append(p_anchor_R)

        # Extrude flat ribbon strap along arm_axis width & outward thickness
        half_w = arm_axis * (s_w * 0.5)
        grid_in = []
        grid_out = []
        for idx, pt in enumerate(u_pts):
            if idx == 0:
                tan = (u_pts[1] - u_pts[0]).normalized()
            elif idx == len(u_pts) - 1:
                tan = (u_pts[-1] - u_pts[-2]).normalized()
            else:
                tan = (u_pts[idx + 1] - u_pts[idx - 1]).normalized()
            out_n = tan.cross(arm_axis).normalized()
            if out_n.dot(pt - p_arm) < 0.0:
                out_n = -out_n
            row_i = [bm_straps.verts.new(pt - half_w), bm_straps.verts.new(pt + half_w)]
            row_o = [
                bm_straps.verts.new(pt - half_w + out_n * s_th),
                bm_straps.verts.new(pt + half_w + out_n * s_th),
            ]
            grid_in.append(row_i)
            grid_out.append(row_o)

        n_st = len(u_pts)
        for i in range(n_st - 1):
            # Outer & inner faces + two side walls
            bm_straps.faces.new((grid_out[i][0], grid_out[i][1], grid_out[i + 1][1], grid_out[i + 1][0]))
            bm_straps.faces.new((grid_in[i][0], grid_in[i + 1][0], grid_in[i + 1][1], grid_in[i][1]))
            bm_straps.faces.new((grid_in[i][0], grid_out[i][0], grid_out[i + 1][0], grid_in[i + 1][0]))
            bm_straps.faces.new((grid_out[i][1], grid_in[i][1], grid_in[i + 1][1], grid_out[i + 1][1]))
        bm_straps.faces.new((grid_in[0][0], grid_in[0][1], grid_out[0][1], grid_out[0][0]))
        bm_straps.faces.new((grid_out[-1][0], grid_out[-1][1], grid_in[-1][1], grid_in[-1][0]))

    objs.append(_finalize_bmesh("CapShieldLeatherStraps", bm_straps, mat_leather, smooth=True))

    # 5. Subtle Translucent Kinetic Ricochet Swoosh Arc — STRICTLY OUTSIDE the Shield Rim!
    #    Starts cleanly at r = 1.15 R (over 3.6 cm air gap outside r = 1.00 R!) with ZERO intersection!
    bm_arc = bmesh.new()
    n_arc = 16
    n_rad = 4
    arc_grid = []
    # Sweep gracefully along outer-upper-left leading edge (65 deg -> 210 deg in shield plane)
    a_start = math.radians(65.0)
    a_end = math.radians(212.0)
    for ir in range(n_rad):
        v = ir / (n_rad - 1)  # 0 = inner swoosh edge (r >= 1.15) -> 1 = tapered outer crest
        row = []
        for ia in range(n_arc):
            u = ia / (n_arc - 1)
            ang = a_start + (a_end - a_start) * u
            taper = math.sin(u * math.pi) ** 0.78
            # Clean visible gap everywhere: inner edge r >= 1.15, outer flares gracefully to 1.44!
            r_cur = 1.15 + (0.03 + 0.26 * taper) * v
            # Keep plane cleanly forward of rim (never curving backward into the shield!)
            z_off = (0.008 + 0.020 * taper * math.sin(v * math.pi * 0.85)) * s
            p = sh_center + sh_u * (math.cos(ang) * r_cur * R) + sh_v * (math.sin(ang) * r_cur * R) + sh_norm * z_off
            row.append(bm_arc.verts.new(p))
        arc_grid.append(row)
    _bm_add_quad_grid(bm_arc, arc_grid, closed_u=False)
    objs.append(_finalize_bmesh(
        "CapKineticRicochetSwoosh", bm_arc, mat_kinetic_arc,
        smooth=True, solidify=0.005 * s, solidify_offset=1.0,
        outward_ref=sh_center - sh_norm * (0.25 * s),
    ))

    # Single sleek outer kinetic trail arc cleanly orbiting outside the swoosh (r = 1.24 -> 1.50)!
    bm_trail = bmesh.new()
    pts_tr = []
    rads_tr = []
    for k in range(9):
        t = k / 8.0
        ang = math.radians(88.0 + 96.0 * t)
        rr = 1.24 + 0.24 * math.sin(t * math.pi * 0.82)
        zz = (0.018 + 0.016 * math.sin(t * math.pi)) * s
        pts_tr.append(sh_center + sh_u * (math.cos(ang) * rr * R) + sh_v * (math.sin(ang) * rr * R) + sh_norm * zz)
        rads_tr.append(0.0062 * s * math.sin(t * math.pi) + 0.0014 * s)
    _bm_add_swept_tube(bm_trail, pts_tr, rads_tr, segs=6, cap_ends=True)
    objs.append(_finalize_bmesh("CapKineticRicochetTrail", bm_trail, mat_kinetic_arc, smooth=True))

    return objs


def _build_cap_cobblestone_brick_plinth(foot_L, foot_R, s, mat_cobble, mat_brick):
    """
    Build a compact cracked cobblestone & shattered brick diorama plinth strictly within
    footprint radius <= 0.34, flat underside ready for Z = 0.0, cleanly cradling BOTH level boots!
    """
    objs = []
    sole_L = min(foot_L.start.z, foot_L.end.z) - 0.025 * s
    sole_R = min(foot_R.start.z, foot_R.end.z) - 0.025 * s
    top_z = min(sole_L, sole_R) + 0.008
    base_z = top_z - 0.072
    slab_h = top_z - base_z

    foundation = add_faceted_cylinder(
        "CapPlinthCore",
        (0.01, -0.01, base_z + slab_h * 0.5),
        0.322, 0.308, slab_h,
        None, mat_cobble, segs=16, bevel=0.008, smooth=False,
    )
    objs.append(foundation)

    # 12 Individual Sculpted Beveled Cobblestone Pavers embedded tightly across top surface!
    cobble_specs = [
        (-0.18, -0.14, 0.005, 0.095, 0.078, 0.024, ( 2, -3, 14)),
        (-0.07, -0.21, 0.004, 0.092, 0.074, 0.024, (-2,  2, -8)),
        ( 0.06, -0.20, 0.004, 0.098, 0.078, 0.024, ( 4,  3, 10)),
        ( 0.18, -0.13, 0.004, 0.088, 0.076, 0.024, ( 3,  6,-18)),
        (-0.22, -0.01, 0.005, 0.086, 0.082, 0.024, (-3, -4, 22)),
        (-0.04, -0.05, 0.004, 0.102, 0.088, 0.024, ( 2, -2,  6)),
        ( 0.12, -0.02, 0.004, 0.096, 0.082, 0.024, (-2,  3,-12)),
        ( 0.22,  0.04, 0.005, 0.082, 0.078, 0.024, ( 4, -4, 16)),
        (-0.17,  0.14, 0.005, 0.094, 0.080, 0.024, (-4,  3,-14)),
        (-0.02,  0.17, 0.004, 0.096, 0.076, 0.024, (-3, -2,  8)),
        ( 0.14,  0.16, 0.005, 0.092, 0.082, 0.024, (-2,  4,-10)),
        ( 0.02,  0.24, 0.004, 0.088, 0.068, 0.022, (-5,  2,  4)),
    ]
    for ci, (cx, cy, dz, sx, sy, sz, cr) in enumerate(cobble_specs):
        objs.append(add_faceted_box(
            f"CapCobblestone_{ci}",
            (cx, cy, top_z + dz - sz * 0.28),
            (sx, sy, sz), rot_deg(*cr), mat_cobble, bevel=0.005, smooth=False,
        ))

    for co in objs:
        _paint_solid_cavity(co, "#525b69", cavity_strength=0.52, rim_hex="#848f9f")

    # 6 Shattered Weathered Red-Terracotta Bricks along cracked street edge (strictly inside r <= 0.34!)
    brick_specs = [
        ( 0.21, -0.17, 0.018, 0.088, 0.046, 0.028, ( 14,  18, -32)),
        (-0.23,  0.12, 0.020, 0.084, 0.044, 0.028, (-18, -14,  38)),
        ( 0.14, -0.24, 0.014, 0.074, 0.042, 0.026, ( 10,  -8,  18)),
        (-0.19, -0.21, 0.016, 0.068, 0.042, 0.026, ( 18, -14, -24)),
        ( 0.24,  0.10, 0.016, 0.072, 0.044, 0.028, (-12,  20,  44)),
        (-0.08,  0.24, 0.016, 0.080, 0.044, 0.026, (-16,   8, -16)),
    ]
    for bi, (bx, by, dz, sx, sy, sz, br) in enumerate(brick_specs):
        bo = add_faceted_box(
            f"CapShatteredBrick_{bi}",
            (bx, by, top_z + dz),
            (sx, sy, sz), rot_deg(*br), mat_brick, bevel=0.004, smooth=False,
        )
        _paint_solid_cavity(bo, "#9a4030", cavity_strength=0.50, rim_hex="#c8654f")
        objs.append(bo)

    return objs


def build_hero_captain_america(models_dir, mobile_dir):
    """
    Build & dual-export CAPTAIN AMERICA (First Avenger) — production-grade rigged anatomical miniature:
      - Built via `build_rigged_superhero_statue(archetype='heroic')`: true sculpted 8-head athletic
        ecorche with ZERO flat chest shelves, real 5-fingered knuckled fists, sculpted determined comic
        face with recessed glossy blue eyes & pupils, posed cleanly via Dual-Quaternion Armature!
      - Contoured 3D Cobalt-Blue Winged Helmet Shell + chinstrap + raised white forehead 'A' + temple wings
      - Crisp raised 3D silver 5-point Chest Star AND Back Star, 3D raised crimson vertical torso stripes
        over pure-white lower torso + cobalt chest-seam trim
      - T-pose rigged surface-conformed tactical utility belt + 6 beveled ammo pouches & silver buckle
      - T-pose rigged cuffed crimson buccaneer gauntlets & pirate boots (ZERO clipping, ZERO blurry paint!)
      - Iconic domed Vibranium Shield mounted flush along left forearm + clean rear leather straps + swoosh!
      - Multi-ray BVH Ambient Occlusion + collectible paint shading!
    """
    clear_scene()
    all_objs = []

    pose_cfg = {
        "pelvis_offset": (0.00, 0.01, -0.04),
        "pelvis": (4, 0, 14),
        "spine": (4, 0, -6),
        "chest": (3, 0, -10),
        "neck": (-5, 0, 3),
        "head": (-4, 0, 3),
        # Grounded heroic athletic battle stance (both boots planted solidly inside plinth r <= 0.34!)
        "thigh_L_dir": (-0.20, -0.44, -0.88),
        "shin_L_dir": (-0.08,  0.14, -0.98),
        "foot_L_dir": (-0.12, -0.99, -0.06),
        "thigh_R_dir": ( 0.22,  0.06, -0.97),
        "shin_R_dir": ( 0.14,  0.26, -0.95),
        "foot_R_dir": ( 0.14, -0.98, -0.06),
        # Left arm held heroically forward-left displaying gleaming Vibranium Shield cleanly toward front-3/4!
        "uarm_L_dir": (-0.70, -0.52, -0.44),
        "uarm_L_roll": -10.0,
        "farm_L_dir": ( 0.48, -0.76,  0.38),
        "farm_L_roll": 18.0,
        # Right fist cocked powerfully back ready to strike!
        "uarm_R_dir": ( 0.60,  0.24, -0.76),
        "uarm_R_roll": 14.0,
        "farm_R_dir": ( 0.20, -0.88, -0.40),
        "farm_R_roll": -18.0,
    }

    # Studio-calibrated PBR Materials (low specular on leather/cloth -> rich comic color under IBL!)
    mat_body = make_pbr_mat(
        "CapStatueBody", color_hex="#1d4ed8", metallic=0.06, roughness=0.46,
        coat=0.14, coat_roughness=0.30, specular=0.30, use_vertex_color=True, mobile_mat_type=0,
    )
    mat_cowl_blue = make_pbr_mat(
        "CapCowlBlue", color_hex="#1d4ed8", metallic=0.10, roughness=0.38,
        coat=0.22, specular=0.36, mobile_mat_type=0,
    )
    mat_crimson = make_pbr_mat(
        "CapCrimsonLeather", color_hex="#d42026", metallic=0.04, roughness=0.44,
        coat=0.16, specular=0.28, mobile_mat_type=0,
    )
    mat_white = make_pbr_mat(
        "CapPureWhite", color_hex="#f8fafc", metallic=0.04, roughness=0.34,
        coat=0.20, specular=0.32, mobile_mat_type=0,
    )
    mat_star_silver = make_pbr_mat(
        "CapStarSilver", color_hex="#f1f5f9", metallic=0.60, roughness=0.20,
        coat=0.40, coat_roughness=0.14, mobile_mat_type=1,
    )
    mat_leather = make_pbr_mat(
        "CapTacticalBrown", color_hex="#5c341a", metallic=0.02, roughness=0.68,
        coat=0.06, specular=0.14, mobile_mat_type=0,
    )
    mat_leather_dark = make_pbr_mat(
        "CapTacticalBrownDark", color_hex="#3d2210", metallic=0.02, roughness=0.74,
        coat=0.0, specular=0.10, mobile_mat_type=0,
    )
    mat_silver = make_pbr_mat(
        "CapMetallicSilver", color_hex="#e2e8f0", metallic=0.62, roughness=0.20,
        coat=0.38, coat_roughness=0.12, mobile_mat_type=1,
    )
    mat_eye_white = make_pbr_mat(
        "CapEyeSclera", color_hex="#f4f7fa", metallic=0.0, roughness=0.20,
        coat=0.35, specular=0.35, mobile_mat_type=2,
    )
    mat_eye_blue = make_pbr_mat(
        "CapEyeBlue", color_hex="#2563eb", metallic=0.0, roughness=0.14,
        coat=0.45, emission_hex="#3b82f6", emission_strength=0.32, mobile_mat_type=2,
    )
    mat_brow = make_pbr_mat(
        "CapHeroBrow", color_hex="#8a6234", metallic=0.0, roughness=0.78,
        coat=0.0, specular=0.08, mobile_mat_type=0,
    )
    mat_pupil = make_pbr_mat(
        "CapEyePupil", color_hex="#0c1018", metallic=0.0, roughness=0.25,
        coat=0.35, mobile_mat_type=0,
    )
    mat_shield_red = make_pbr_mat(
        "CapShieldRed", color_hex="#dc2626", metallic=0.55, roughness=0.24,
        coat=0.45, coat_roughness=0.14, mobile_mat_type=1,
    )
    mat_shield_white = make_pbr_mat(
        "CapShieldWhite", color_hex="#f1f5f9", metallic=0.52, roughness=0.22,
        coat=0.48, coat_roughness=0.12, mobile_mat_type=1,
    )
    mat_shield_blue = make_pbr_mat(
        "CapShieldBlue", color_hex="#1d4ed8", metallic=0.55, roughness=0.24,
        coat=0.45, coat_roughness=0.14, mobile_mat_type=1,
    )
    mat_steel_back = make_pbr_mat(
        "CapShieldSteelBack", color_hex="#94a3b8", metallic=0.58, roughness=0.30,
        mobile_mat_type=1,
    )
    mat_kinetic_arc = make_pbr_mat(
        "CapKineticSwoosh", color_hex="#bae6fd", metallic=0.02, roughness=0.14,
        coat=0.60, emission_hex="#7dd3fc", emission_strength=1.8, alpha=0.44,
        mobile_mat_type=4,
    )
    mat_cobble = make_pbr_mat(
        "CapCobblestone", color_hex="#525b69", metallic=0.04, roughness=0.86,
        specular=0.14, use_vertex_color=True, mobile_mat_type=0,
    )
    mat_brick = make_pbr_mat(
        "CapShatteredBrick", color_hex="#9a4030", metallic=0.02, roughness=0.84,
        specular=0.12, use_vertex_color=True, mobile_mat_type=0,
    )

    # T-pose rigged garments (belt + cuffed crimson buccaneer gloves & boots -> ZERO floating or blurry seams!)
    def _build_cap_apose_garments(apose_statue, apose_skel):
        g = []
        g.append(add_apose_fitted_belt(
            "CapUtilityBeltRigged", apose_statue, apose_skel,
            t_vals=[-0.04, 0.08, 0.21], mat=mat_leather,
            bone_name="spine", segs=28, front_dip=0.04, normal_offset=0.0055,
        ))
        for side in ("L", "R"):
            # Crisp cuffed crimson buccaneer gauntlet sleeve tapering smoothly into wrist/fist
            g.append(add_apose_fitted_sleeve_or_cuff(
                f"CapGauntletSleeve_{side}", apose_statue, apose_skel, f"farm_{side}",
                t_stations=[0.36, 0.44, 0.50, 0.74, 1.00],
                mat=mat_crimson, segs=20,
                radial_lifts=[0.015, 0.012, 0.005, 0.0040, 0.0028],
            ))
            # Crisp cuffed crimson pirate boot shaft tapering smoothly into boot instep
            g.append(add_apose_fitted_sleeve_or_cuff(
                f"CapBootShaft_{side}", apose_statue, apose_skel, f"shin_{side}",
                t_stations=[0.24, 0.34, 0.42, 0.70, 0.99],
                mat=mat_crimson, segs=22,
                radial_lifts=[0.017, 0.013, 0.0055, 0.0045, 0.0030],
            ))
        return g

    # 1. Production-Grade Rigged & Posed Anatomical Super-Soldier Statue + Face Inserts + Garments!
    statue, face_inserts, rigged_garments, skel = build_rigged_superhero_statue(
        "CapBodySculpt",
        archetype="heroic",
        pose_cfg=pose_cfg,
        hand_styles={"L": "fist", "R": "fist"},
        mat_body=mat_body,
        mat_eye_white=mat_eye_white,
        mat_iris=mat_eye_blue,
        mat_maw=mat_pupil,
        include_head=True,
        include_eyes=True,
        extra_rigged_objs_fn=_build_cap_apose_garments,
    )
    all_objs.append(statue)
    all_objs.extend(face_inserts)
    s = skel.scale

    # Post-pose clearance BEFORE outward Solidify on belt, gauntlets & boots -> ZERO poke-through!
    belt_obj = rigged_garments[0]
    enforce_body_clearance(belt_obj, [statue], min_gap=0.0060 * s, smooth_iters=2)
    sol_b = belt_obj.modifiers.new("BeltThick", 'SOLIDIFY')
    sol_b.thickness = 0.012 * s
    sol_b.offset = 1.0
    apply_modifiers(belt_obj)
    set_smooth(belt_obj)
    all_objs.append(belt_obj)

    for cuff_o in rigged_garments[1:]:
        enforce_body_clearance(cuff_o, [statue], min_gap=0.0048 * s, smooth_iters=2)
        sol_c = cuff_o.modifiers.new("CuffThick", 'SOLIDIFY')
        sol_c.thickness = 0.0075 * s
        sol_c.offset = 1.0
        apply_modifiers(cuff_o)
        set_smooth(cuff_o)
        all_objs.append(cuff_o)

    chest = skel.b("chest")
    abd = skel.b("abdomen")
    head = skel.b("head")

    # 2. Crisp Raised 3D Metallic-Silver Chest Star AND Matching Back Star!
    chest_star = _build_cap_torso_star("CapChestStar", statue, chest, s, mat_star_silver, side_sign=1.0, c_t=0.60)
    back_star = _build_cap_torso_star("CapBackStar", statue, chest, s, mat_star_silver, side_sign=-1.0, c_t=0.58)
    all_objs.extend([chest_star, back_star])

    # 3. Crisp Physical 3D Raised Crimson Vertical Torso Stripes + Cobalt Chest-Seam Trim!
    stripes_objs = _build_cap_torso_stripes_and_seam(statue, chest, abd, s, mat_crimson, mat_cowl_blue)
    all_objs.extend(stripes_objs)

    # 4. Contoured 3D Cobalt Helmet Shell + Brow/Chinstrap + Raised White 'A' + Twin Temple Side-Wings + Brows!
    helm_objs = _build_cap_helmet_emblems_and_wings(statue, head, s, mat_cowl_blue, mat_white)
    all_objs.extend(helm_objs)
    all_objs.append(add_sculpted_eyebrows("CapHeroBrows", statue, head, mat_brow, scowl=0.45, thick_mult=0.82))

    # 5. Silver Center Buckle + 6 Tactical Ammo Pouches seated cleanly onto the rigged belt!
    up_ax = (abd.basis @ Vector((0.0, 0.0, 1.0))).normalized()
    belt_thick = 0.014 * s

    def _belt_pt(ang, z_off=0.0):
        c_pt = abd.point(0.08, 0.0, 0.0, z_off)
        rad_dir = (abd.basis @ Vector((math.sin(ang), -math.cos(ang), 0.0))).normalized()
        ro = c_pt + rad_dir * (0.20 * s)
        ps, _ = _project_to_statue(statue, ro, -rad_dir, normal_offset=0.006 * s, max_dist=0.20 * s)
        return ps, rad_dir

    p_front, out_front = _belt_pt(0.0, -0.003 * s)
    buckle_pos = p_front + out_front * (belt_thick + 0.004 * s)
    all_objs.append(add_faceted_box(
        "CapBeltBuckle", buckle_pos, (0.056 * s, 0.016 * s, 0.048 * s),
        abd.basis, mat_silver, bevel=0.004 * s, smooth=False,
    ))
    all_objs.append(add_faceted_box(
        "CapBeltBuckleCore", buckle_pos + out_front * (0.005 * s),
        (0.032 * s, 0.012 * s, 0.028 * s),
        abd.basis, mat_leather_dark, bevel=0.002 * s, smooth=False,
    ))
    for pi, deg in enumerate([-44.0, 44.0, -90.0, 90.0, -140.0, 140.0]):
        ang = math.radians(deg)
        p_surf, out_dir = _belt_pt(ang, -0.003 * s)
        p_pos = p_surf + out_dir * (belt_thick + 0.011 * s)
        right_ax = up_ax.cross(out_dir).normalized()
        p_basis = Matrix((right_ax, -out_dir, up_ax)).transposed()
        all_objs.append(add_faceted_box(
            f"CapBeltPouch_{pi}", p_pos, (0.044 * s, 0.028 * s, 0.054 * s),
            p_basis, mat_leather, bevel=0.005 * s, smooth=False,
        ))
        all_objs.append(add_faceted_box(
            f"CapBeltPouchFlap_{pi}", p_pos + up_ax * (0.016 * s) + out_dir * (0.005 * s),
            (0.046 * s, 0.022 * s, 0.020 * s),
            p_basis, mat_leather_dark, bevel=0.003 * s, smooth=False,
        ))
        snap_basis = _basis_from_z(out_dir, up_ax)
        all_objs.append(add_faceted_cylinder(
            f"CapBeltPouchSnap_{pi}", p_pos + up_ax * (0.008 * s) + out_dir * (0.016 * s),
            0.0052 * s, 0.0046 * s, 0.005 * s, snap_basis, mat_silver, segs=8, bevel=0.0, smooth=True,
        ))

    # 6. Domed Brushed-Metallic Vibranium Shield (flush on left forearm, clean rear leather straps!)
    shield_objs = _build_vibranium_shield_and_swoosh(
        skel.b("farm_L"), skel.b("hand_L"), s,
        mat_shield_red, mat_shield_white, mat_shield_blue, mat_silver,
        mat_steel_back, mat_leather, mat_kinetic_arc,
    )
    all_objs.extend(shield_objs)

    # 7. Cracked Cobblestone & Shattered Brick Diorama Plinth (Z = 0.0, footprint radius <= 0.34)!
    all_objs.extend(_build_cap_cobblestone_brick_plinth(
        skel.b("foot_L"), skel.b("foot_R"), s, mat_cobble, mat_brick,
    ))

    # 8. Multi-Ray BVH Ambient Occlusion + Collectible Paint Shading across Cap's Sculpted Body!
    COBALT = hex_to_srgb("#1d4ed8")
    COBALT_HI = hex_to_srgb("#3b82f6")
    COBALT_DARK = hex_to_srgb("#173380")
    CRIMSON = hex_to_srgb("#d42026")
    CRIMSON_DARK = hex_to_srgb("#88131d")
    STRIPE_WHITE = hex_to_srgb("#f8fafc")
    BELT_BROWN = hex_to_srgb("#4f2c16")
    SKIN = hex_to_srgb("#f2c29c")
    LIPS = hex_to_srgb("#c47c64")
    SOLE_DARK = hex_to_srgb("#221218")

    def paint_cap(wpos, wnorm, ao):
        bname, bt, _ = skel.closest_bone(wpos)
        tc, rxc, fyc = chest.world_to_local(wpos)
        ta, rxa, fya = abd.world_to_local(wpos)

        if bname == "head":
            th, rxh, fyh = head.world_to_local(wpos)
            # Clean sunlit heroic flesh face under the 3D sculpted helmet shell (keep eyes & cheekbones bright!)
            if fyh > 0.012 * s and th < 0.60 and abs(rxh) < 0.058 * s:
                if 0.18 < th < 0.255 and abs(rxh) < 0.022 * s and fyh > 0.055 * s:
                    return LIPS
                return SKIN
            return COBALT

        if bname == "neck":
            return COBALT_DARK if wnorm.z < -0.25 else COBALT

        if bname == "chest":
            if tc >= 0.31:
                scale_shimmer = 0.5 + 0.5 * math.sin(tc * 34.0) * math.cos(rxc * 55.0)
                return lerp_rgb(COBALT, COBALT_HI, scale_shimmer * 0.22)
            return STRIPE_WHITE

        if bname in ("spine", "abdomen"):
            if ta <= 0.16:
                return BELT_BROWN
            return STRIPE_WHITE

        if bname == "pelvis":
            return COBALT

        if bname in ("uarm_L", "uarm_R"):
            scale_shimmer = 0.5 + 0.5 * math.sin(bt * 24.0)
            return lerp_rgb(COBALT, COBALT_HI, scale_shimmer * 0.18)

        if bname in ("farm_L", "farm_R"):
            tf, _, _ = skel.b(bname).world_to_local(wpos)
            return CRIMSON if tf >= 0.44 else COBALT

        if bname in ("hand_L", "hand_R"):
            return CRIMSON_DARK if bt < 0.08 else CRIMSON

        if bname in ("thigh_L", "thigh_R"):
            return COBALT

        if bname in ("shin_L", "shin_R"):
            ts, _, _ = skel.b(bname).world_to_local(wpos)
            return CRIMSON if ts >= 0.34 else COBALT

        if bname in ("foot_L", "foot_R"):
            return SOLE_DARK if wnorm.z < -0.45 else CRIMSON

        return COBALT

    occluders = [statue, belt_obj] + helm_objs + stripes_objs + rigged_garments[1:]
    bake_bvh_ao_and_paint(
        statue, occluders, paint_cap,
        shadow_tint_hex="#0c1c48", ao_strength=0.60, cavity_strength=0.40, ao_dist=0.24 * s, n_rays=14,
    )

    ground_scene_objects(all_objs, target_min_z=0.0)
    export_hero_dual("hero_captain_america", all_objs, models_dir, mobile_dir, mobile_target_tris=4000)


# ---------------------------------------------------------------------------
# HERO 2: THE INCREDIBLE HULK — COHESIVE GAMMA TITAN POWERHOUSE
# ---------------------------------------------------------------------------

def _build_hulk_tattered_shorts(statue_obj, skel, s, b, mat_purple):
    """
    Build tight, strained, tension-wrinkled shredded dark-purple denim shorts hugging Hulk's
    actual sculpted hips, glutes, and massive bulging thighs (2-5mm snug clearance — ZERO hovering
    plastic skirt gap!), with carved cloth wrinkles and ragged uneven torn denim hems!
    """
    bm = bmesh.new()
    abd = skel.b("abdomen")
    pelv = skel.b("pelvis")
    th_R = skel.b("thigh_R")
    th_L = skel.b("thigh_L")

    n_waist = 28
    # Project EVERY waist/hip/glute ring snugly onto Hulk's real sculpted torso/hips!
    trunk_specs = [
        # (bone, t_val, rip_amp, pad_s)
        (abd,   0.18, 0.015, 0.0025),  # Tight strained ripped waistband hugging lower abs & obliques!
        (abd,   0.04, 0.006, 0.0040),
        (pelv,  0.80, 0.000, 0.0052),
        (pelv,  0.52, 0.000, 0.0058),
        (pelv,  0.22, 0.000, 0.0064),
        (pelv, -0.06, 0.000, 0.0070),  # Hip-fork right above leg split
    ]

    trunk_rings = []
    for r_idx, (bone, t_val, rip_a, pad_s) in enumerate(trunk_specs):
        raw_rads = []
        centers = []
        rad_dirs = []
        for k in range(n_waist):
            phi = (2.0 * math.pi / n_waist) * (k + 0.5)
            t_cur = t_val + rip_a * math.sin(phi * 5.0 + 0.6)
            c_pt = bone.point(t_cur, 0.0, 0.0)
            r_dir = (bone.basis @ Vector((math.sin(phi), -math.cos(phi), 0.0))).normalized()
            ro = c_pt + r_dir * (0.45 * s)
            ps, _ = _project_to_statue(statue_obj, ro, -r_dir, normal_offset=pad_s * s, max_dist=0.44 * s)
            proj_r = max(0.08 * s, (ps - c_pt).dot(r_dir))
            raw_rads.append(proj_r)
            centers.append(c_pt)
            rad_dirs.append(r_dir)

        # Gentle taut-fabric radial smooth so fabric bridges the glute cleft cleanly without billowing out!
        sm_rads = list(raw_rads)
        for _ in range(2):
            nxt = []
            for k in range(n_waist):
                avg_r = 0.25 * sm_rads[(k - 1) % n_waist] + 0.50 * sm_rads[k] + 0.25 * sm_rads[(k + 1) % n_waist]
                nxt.append(max(sm_rads[k], avg_r * 0.995))
            sm_rads = nxt

        ring = []
        for k in range(n_waist):
            phi = (2.0 * math.pi / n_waist) * (k + 0.5)
            # Subtle sculpted diagonal denim tension wrinkles radiating from waist & hips!
            wrinkle = 0.0024 * s * math.sin(phi * 9.0 + r_idx * 1.15) * (0.35 + 0.65 * (r_idx / 5.0))
            pt = centers[k] + rad_dirs[k] * (sm_rads[k] + wrinkle)
            ring.append(bm.verts.new(pt))
        trunk_rings.append(ring)

    _bm_add_quad_grid(bm, trunk_rings, closed_u=True)
    row_fork = trunk_rings[-1]

    # Symmetric split at n_waist = 28: 0..13 (Right +X), 14..27 (Left -X)
    half_n = n_waist // 2
    gusset_L = []
    gusset_R = []
    for t_p, fy_g in [(-0.20, 0.075 * s), (-0.28, 0.000), (-0.20, -0.075 * s)]:
        gusset_L.append(bm.verts.new(pelv.point(t_p, -0.016 * s, fy_g)))
        gusset_R.append(bm.verts.new(pelv.point(t_p,  0.016 * s, fy_g)))

    bm.faces.new((row_fork[n_waist - 1], row_fork[0], gusset_R[0], gusset_L[0]))
    bm.faces.new((gusset_L[0], gusset_R[0], gusset_R[1], gusset_L[1]))
    bm.faces.new((gusset_L[1], gusset_R[1], gusset_R[2], gusset_L[2]))
    bm.faces.new((gusset_L[2], gusset_R[2], row_fork[half_n - 1], row_fork[half_n]))

    loop_R = [row_fork[k] for k in range(0, half_n)] + [gusset_R[2], gusset_R[1], gusset_R[0]]
    loop_L = [row_fork[k] for k in range(half_n, n_waist)] + [gusset_L[0], gusset_L[1], gusset_L[2]]

    # 3. Snug A-Pose Conformed Shredded Denim Thigh Legs (arms are high out of the way -> 100% clean raycasts!)
    for side, th, start_loop, phase in [
        ("R", th_R, loop_R, 0.45),
        ("L", th_L, loop_L, 2.35),
    ]:
        n_loop = len(start_loop)
        # Measure starting angles in world XY around thigh center (zero basis sign ambiguity!)
        th_c0 = th.point(0.05, 0.0, 0.0)
        raw_angs = []
        start_coords = []
        for v in start_loop:
            p0 = v.co.copy()
            start_coords.append(p0)
            # phi = 0 is FRONT (-Y), phi = +pi/2 is RIGHT (+X) — matches trunk_rings convention 100%!
            raw_angs.append(math.atan2(p0.x - th_c0.x, -(p0.y - th_c0.y)))

        angs = [raw_angs[0]]
        for k in range(1, n_loop):
            a = raw_angs[k]
            while a - angs[-1] < -math.pi:
                a += 2.0 * math.pi
            while a - angs[-1] > math.pi:
                a -= 2.0 * math.pi
            angs.append(a)

        leg_rings = [start_loop]
        n_leg_rows = 7
        for jr in range(1, n_leg_rows + 1):
            frac = jr / float(n_leg_rows)
            ring = []
            for k in range(n_loop):
                ang = angs[k]
                # Dramatic shredded comic-book ragged denim hem reaching mid-thigh!
                t_hem = (
                    0.56
                    + 0.125 * math.sin(ang * 5.0 + phase)
                    + 0.065 * math.cos(ang * 9.0 - phase)
                    + 0.040 * math.sin(ang * 3.0 + 1.4)
                )
                t_cur = 0.06 + (t_hem - 0.06) * frac
                c_th = th.point(t_cur, 0.0, 0.0)
                r_dir = Vector((math.sin(ang), -math.cos(ang), 0.0)).normalized()
                ro = c_th + r_dir * (0.28 * s)
                ps, _ = _project_to_statue(statue_obj, ro, -r_dir, normal_offset=(0.0055 + 0.0055 * frac) * s, max_dist=0.26 * s)
                dist_th = (ps - c_th).dot(r_dir)
                # Guard inner-thigh rays from hitting the opposite leg
                if dist_th < 0.072 * s or dist_th > 0.140 * s:
                    dist_th = (0.106 * (1.0 - 0.14 * t_cur) + 0.008 * frac) * s
                wrinkle = 0.0025 * s * math.cos(ang * 7.0 + phase + frac * 2.2) * frac
                target_pt = c_th + r_dir * (dist_th + wrinkle)
                blend = min(1.0, frac / 0.25)
                blend_s = blend * blend * (3.0 - 2.0 * blend)
                pt = start_coords[k].lerp(target_pt, blend_s) if frac < 0.25 else target_pt
                ring.append(bm.verts.new(pt))
            leg_rings.append(ring)

        _bm_add_quad_grid(bm, leg_rings, closed_u=True)

    _ensure_outward_normals(bm, pelv.point(0.35, 0.0, 0.0))
    mesh = bpy.data.meshes.new("HulkTatteredPurpleShorts")
    bm.to_mesh(mesh)
    bm.free()

    shorts = bpy.data.objects.new("HulkTatteredPurpleShorts", mesh)
    link_obj(shorts)
    shorts.data.materials.append(mat_purple)

    sub = shorts.modifiers.new("ShortsSubsurf", 'SUBSURF')
    sub.levels = 1
    sub.render_levels = 1
    apply_modifiers(shorts)

    # Keep as clean single-wall cloth shell during Armature posing; BVH clearance & outward Solidify
    # run AFTER posing so ZERO skin ever pokes through the posed waistband or hips!
    enforce_body_clearance(shorts, [statue_obj], min_gap=0.006, smooth_iters=3)
    set_smooth(shorts)
    return shorts


def _build_hulk_head_hair_and_face(statue_obj, head, s, mat_hair, mat_teeth, mat_eye):
    """
    Sculpt Hulk's furious comic-book head details:
      - ONE cohesive voxel-remeshed tousled dark-emerald/black Hulk hair volume fused smoothly
        onto his heavy browed skull (NO disconnected spiky spaghetti tubes!)
      - Heavy sculpted furrowed dark eyebrows + piercing shadowed gamma eyes
      - Crisp sculpted pure-white gritted upper & lower teeth recessed into his roaring jawline!
    """
    objs = []

    # 1. Cohesive Sculpted Tousled Comic Hulk Hair Volume (Voxel Remesh + Smooth!)
    bm_hair = bmesh.new()

    # Thick sculpted cranium & crown hair mass hugging top, temples, sides & nape seamlessly
    _bm_add_ellipsoid(bm_hair, head.point(0.72, 0.0, -0.012 * s), (0.072 * s, 0.084 * s, 0.068 * s), head.basis, segs=16, rings=10)
    _bm_add_ellipsoid(bm_hair, head.point(0.56, 0.0, -0.044 * s), (0.074 * s, 0.066 * s, 0.064 * s), head.basis, segs=16, rings=10)
    _bm_add_ellipsoid(bm_hair, head.point(0.36, 0.0, -0.056 * s), (0.066 * s, 0.046 * s, 0.052 * s), head.basis, segs=14, rings=10)

    # Overlapping thick sculpted tousled forehead fringe waves overhanging his furious brow
    bang_specs = [
        # (rx_root, rx_tip, t_tip, fy_tip, r0, r1)
        (-0.044, -0.052, 0.59, 0.072, 0.024, 0.013),
        (-0.022, -0.026, 0.57, 0.082, 0.026, 0.014),
        ( 0.002,  0.004, 0.58, 0.085, 0.027, 0.014),
        ( 0.024,  0.028, 0.57, 0.082, 0.025, 0.013),
        ( 0.045,  0.052, 0.59, 0.072, 0.023, 0.012),
    ]
    for rx0, rx1, t_tip, fy_tip, r0, r1 in bang_specs:
        p0 = head.point(0.88, rx0 * 0.72 * s, 0.036 * s)
        p1 = head.point(0.72, rx0 * s, 0.070 * s)
        p2 = head.point(t_tip, rx1 * s, fy_tip * s)
        _bm_add_capsule(bm_hair, p0, p1, r0 * s, r0 * 0.90 * s, rx_ratio=1.25, segs=10)
        _bm_add_capsule(bm_hair, p1, p2, r0 * 0.88 * s, r1 * s, rx_ratio=1.25, segs=10)

    # Broad overlapping tousled temple, sideburn & shaggy nape hair waves (fused seamlessly!)
    for li in range(9):
        u = li / 8.0
        phi = 0.42 * math.pi + u * 1.16 * math.pi
        sp, cp = math.sin(phi), math.cos(phi)
        p0 = head.point(0.84, sp * 0.052 * s, cp * 0.062 * s - 0.008 * s)
        p1 = head.point(0.56, sp * 0.076 * s, cp * 0.084 * s - 0.014 * s)
        p2 = head.point(
            0.30 - 0.16 * max(0.0, -cp),
            sp * 0.082 * s,
            cp * 0.088 * s - 0.022 * s,
        )
        _bm_add_capsule(bm_hair, p0, p1, 0.026 * s, 0.023 * s, rx_ratio=1.28, segs=10)
        _bm_add_capsule(bm_hair, p1, p2, 0.022 * s, 0.013 * s, rx_ratio=1.25, segs=10)

    bmesh.ops.recalc_face_normals(bm_hair, faces=bm_hair.faces)
    hair_mesh = bpy.data.meshes.new("HulkTousledHair")
    bm_hair.to_mesh(hair_mesh)
    bm_hair.free()

    hair_obj = bpy.data.objects.new("HulkTousledHair", hair_mesh)
    link_obj(hair_obj)
    hair_obj.data.materials.append(mat_hair)

    # Fuse ALL overlapping tousled hair waves into ONE cohesive smooth comic hair volume!
    rm = hair_obj.modifiers.new("HairVoxelRemesh", 'REMESH')
    rm.mode = 'VOXEL'
    rm.voxel_size = 0.0065 * s
    rm.use_smooth_shade = True
    sm = hair_obj.modifiers.new("HairSmooth", 'SMOOTH')
    sm.factor = 0.54
    sm.iterations = 8
    dc = hair_obj.modifiers.new("HairDecimate", 'DECIMATE')
    dc.ratio = 0.40
    apply_modifiers(hair_obj)
    set_smooth(hair_obj)

    # Clear lower nape locks cleanly outside neck/traps while keeping crown hugging the skull!
    enforce_body_clearance(
        hair_obj, [statue_obj],
        min_gap=0.008,
        push_bias=Vector((0.0, 1.0, 0.15)),
        smooth_iters=2,
        pin_top_z=head.point(0.40, 0.0, 0.0).z,
    )
    _paint_solid_cavity(hair_obj, "#0f1f18", cavity_strength=0.52, rim_hex="#1e3a2b")
    objs.append(hair_obj)

    # 2. Heavy Sculpted Furrowed Dark Eyebrows projected cleanly onto Hulk's angry brow ridge!
    bm_brows = bmesh.new()
    for sign in (-1.0, 1.0):
        b_pts = []
        for t_b, rx_b in [(0.505, sign * 0.008), (0.545, sign * 0.026), (0.562, sign * 0.044)]:
            ro = head.point(t_b, rx_b * s, 0.16 * s)
            tgt = head.point(t_b, 0.0, 0.0)
            ps, _ = _project_to_statue(statue_obj, ro, (tgt - ro).normalized(), normal_offset=0.0038 * s)
            b_pts.append(ps)
        _bm_add_swept_tube(bm_brows, b_pts, [0.0078 * s, 0.0074 * s, 0.0056 * s], segs=7)
    brows_obj = _finalize_bmesh("HulkFurrowedBrows", bm_brows, mat_hair, smooth=True)
    _paint_solid_cavity(brows_obj, "#0f1f18", cavity_strength=0.45, rim_hex="#1e3a2b")
    objs.append(brows_obj)

    # 3. Fierce Gleaming Gamma Eyes tucked cleanly beneath his shadowed angry brow!
    bm_eyes = bmesh.new()
    for sign in (-1.0, 1.0):
        ro_e = head.point(0.465, sign * 0.025 * s, 0.16 * s)
        tgt_e = head.point(0.465, 0.0, 0.0)
        pe, _ = _project_to_statue(statue_obj, ro_e, (tgt_e - ro_e).normalized(), normal_offset=0.0018 * s)
        ret = bmesh.ops.create_uvsphere(bm_eyes, u_segments=10, v_segments=6, radius=1.0)
        e_rot = head.basis @ rot_deg(4, sign * -14, sign * 16)
        xf = Matrix.Translation(pe) @ e_rot.to_4x4() @ Matrix.Diagonal((0.0125 * s, 0.0072 * s, 0.0058 * s, 1.0))
        bmesh.ops.transform(bm_eyes, matrix=xf, verts=ret["verts"])
    objs.append(_finalize_bmesh("HulkFuriousEyes", bm_eyes, mat_eye, smooth=True))

    # 4. Crisp Sculpted White Gritted Teeth projected cleanly into his snarling jawline!
    bm_teeth = bmesh.new()
    for row_t, row_rad in [(0.238, 0.0072 * s), (0.184, 0.0068 * s)]:
        arch_pts = []
        for k in range(9):
            u = (k / 8.0) * 2.0 - 1.0
            rx = u * 0.033 * s
            t_cur = row_t + 0.008 * (u * u) * (1.0 if row_t > 0.21 else -0.5)
            ro = head.point(t_cur, rx, 0.16 * s)
            tgt = head.point(t_cur, 0.0, 0.0)
            ps, _ = _project_to_statue(statue_obj, ro, (tgt - ro).normalized(), normal_offset=0.0028 * s)
            arch_pts.append(ps)
        _bm_add_swept_tube(bm_teeth, arch_pts, row_rad, segs=6, cap_ends=True)

    # Crisp subtle vertical front teeth blocks along the snarling mouth arc
    for ti in range(-3, 4):
        rx = (ti / 3.0) * 0.028 * s
        ro = head.point(0.212, rx, 0.16 * s)
        tgt = head.point(0.212, 0.0, 0.0)
        pt, nt = _project_to_statue(statue_obj, ro, (tgt - ro).normalized(), normal_offset=0.0032 * s)
        t_rot = _basis_from_z(head.basis @ Vector((0.0, 0.0, 1.0)), nt)
        ret = bmesh.ops.create_cube(bm_teeth, size=1.0)
        xf = Matrix.Translation(pt) @ t_rot.to_4x4() @ Matrix.Diagonal((0.0080 * s, 0.0072 * s, 0.0185 * s, 1.0))
        bmesh.ops.transform(bm_teeth, matrix=xf, verts=ret["verts"])
    objs.append(_finalize_bmesh("HulkGrittedTeeth", bm_teeth, mat_teeth, smooth=False))

    return objs


def _build_hulk_gamma_rubble_plinth(foot_L, foot_R, s, mat_asphalt, mat_concrete, mat_gamma_core):
    """
    Build Hulk's heavy, grounded cracked earth & shattered concrete rubble diorama plinth
    (strictly within footprint radius <= 0.35, resting cleanly at Z = 0.0):
      - Solidly cradles BOTH planted bare Hulk feet with zero floating air gap
      - Chunky beveled upturned fractured concrete & earth chunks around crater rim
      - Glowing emerald-lime gamma impact fissures snaking cleanly inside the cracked earth
        (NO floating flat green triangles cluttering Hulk's calves!)
    """
    objs = []
    sole_L = min(foot_L.start.z, foot_L.end.z) - 0.024 * s
    sole_R = min(foot_R.start.z, foot_R.end.z) - 0.024 * s
    top_z = min(sole_L, sole_R) + 0.010
    base_z = top_z - 0.076
    crater_h = top_z - base_z

    # 1. Fractured Dark Earth / Asphalt Crater Base Slab (strictly inside r <= 0.345!)
    asphalt_core = add_faceted_cylinder(
        "HulkCraterBase",
        (0.00, 0.00, base_z + crater_h * 0.5),
        0.340, 0.324, crater_h,
        None, mat_asphalt, segs=18, bevel=0.009, smooth=False,
    )
    _paint_solid_cavity(asphalt_core, "#282e38", cavity_strength=0.55, rim_hex="#4b5565")
    objs.append(asphalt_core)

    # 2. Grounded Fractured Concrete Pads directly cradling BOTH massive bare feet!
    for tag, ft, sd in [("L", foot_L, 17), ("R", foot_R, 29)]:
        f_sole = min(ft.start.z, ft.end.z) - 0.024 * s
        pad_h = max(crater_h, (f_sole + 0.012) - base_z)
        pad = add_sculpted_rock_mound(
            f"HulkRubblePad_{tag}",
            (ft.mid.x * 0.78, ft.mid.y * 0.78, base_z),
            (0.185, 0.175, pad_h),
            mat_concrete, seed=sd,
        )
        _paint_solid_cavity(pad, "#606a78", cavity_strength=0.54, rim_hex="#929cae")
        objs.append(pad)

    # 3. 8 Low-Profile Chunky Beveled Upturned Earth & Concrete Rubble Slabs around crater rim!
    slab_specs = [
        ( -24.0, 0.272, 0.122, 0.086, 0.034, 24.0, False),
        (  22.0, 0.274, 0.126, 0.088, 0.036, 26.0, True),
        (  68.0, 0.268, 0.116, 0.084, 0.032, 22.0, False),
        ( 116.0, 0.274, 0.124, 0.088, 0.034, 25.0, True),
        ( 162.0, 0.270, 0.128, 0.088, 0.036, 22.0, False),
        (-152.0, 0.268, 0.118, 0.084, 0.032, 26.0, True),
        (-108.0, 0.272, 0.122, 0.086, 0.034, 22.0, False),
        ( -66.0, 0.268, 0.116, 0.084, 0.032, 28.0, True),
    ]
    for si, (a_deg, rc, sx, sy, sz, tilt_d, is_conc) in enumerate(slab_specs):
        ang = math.radians(a_deg)
        cx, cy = math.cos(ang) * rc, math.sin(ang) * rc
        slab_rot = rot_deg(0, 0, a_deg - 90.0) @ rot_deg(-tilt_d, 0, 0)
        s_mat = mat_concrete if is_conc else mat_asphalt
        slab = add_faceted_box(
            f"HulkUpturnedRubble_{si}",
            (cx, cy, top_z + 0.010),
            (sx, sy, sz), slab_rot, s_mat, bevel=0.006, smooth=False,
        )
        _paint_solid_cavity(
            slab,
            "#606a78" if is_conc else "#2a303a",
            cavity_strength=0.56,
            rim_hex="#929cae" if is_conc else "#4d5666",
        )
        objs.append(slab)

    # 4. Glowing Radioactive Emerald-Lime Gamma Earth Fissures embedded cleanly in the crater cracks!
    bm_core = bmesh.new()
    c_disc = bmesh.ops.create_cone(
        bm_core, cap_ends=True, cap_tris=False, segments=14,
        radius1=0.115, radius2=0.095, depth=0.014,
    )
    bmesh.ops.transform(bm_core, matrix=Matrix.Translation((0.01, -0.02, top_z + 0.002)), verts=c_disc["verts"])

    for fi in range(7):
        ang0 = math.radians(fi * (360.0 / 7.0) + 18.0)
        pts_v = []
        rads_v = []
        for k in range(5):
            t = k / 4.0
            ang = ang0 + 0.15 * math.sin(k * 2.4 + fi)
            rr = 0.06 + 0.250 * t
            zz = top_z + 0.006 + 0.012 * (t ** 1.6)
            pts_v.append(Vector((math.cos(ang) * rr, math.sin(ang) * rr, zz)))
            rads_v.append(0.013 * (1.0 - 0.65 * t))
        _bm_add_swept_tube(bm_core, pts_v, rads_v, segs=6, cap_ends=True)
    objs.append(_finalize_bmesh("HulkGammaEarthFissures", bm_core, mat_gamma_core, smooth=True))

    return objs


def build_hero_hulk(models_dir, mobile_dir):
    """
    Build & dual-export THE INCREDIBLE HULK — true production-grade Gamma Titan collectible:
      - Built via `build_rigged_superhero_statue(archetype='brute')`: real A-pose anatomical ecorche
        (broad squared pecs, 6-pack abs, serratus anterior, towering traps, flaring lats, 3-head deltoids,
        bicep/tricep/forearm muscles, MASSIVE 5-fingered knuckled smashing fists, sweeping teardrop quads,
        real patella, diamond calves, 5 sculpted toes, and a fierce roaring comic-book head with recessed
        eyes & curved individual teeth!) posed cleanly with Blender Armature Dual-Quaternion skinning!
      - Sharp layered shaggy jet-black comic hair blades (`add_layered_comic_hair`) — ZERO bowl-cut wig!
      - Tight, tension-wrinkled shredded dark-plum denim shorts hugging hips & bulging thighs!
      - Multi-ray BVH Ambient Occlusion + earthy Marvel collectible olive-emerald paint shading!
    """
    clear_scene()
    all_objs = []

    # Iconic ferocious crouched HULK SMASH power-roar pose using exact world aim vectors!
    # Head looking straight ahead roaring fiercely, BOTH huge knuckled smash fists coiled forward/raised!
    pose_cfg = {
        "pelvis_offset": (0.0, 0.0, -0.06),
        "pelvis": (4, 0, 8),
        "spine": (6, 0, -5),
        "chest": (5, 0, -5),
        "neck": (-8, 0, 3),
        "head": (-7, 0, 3),
        # Grounded wide crouched Gamma-Stomp stance (both 5-toed bare feet planted solidly on crater rubble!)
        "thigh_L_dir": (-0.22, -0.44, -0.87),
        "shin_L_dir": (-0.12,  0.14, -0.98),
        "foot_L_dir": (-0.14, -0.98, -0.10),
        "thigh_R_dir": ( 0.24, -0.20, -0.95),
        "shin_R_dir": ( 0.16,  0.16, -0.97),
        "foot_R_dir": ( 0.16, -0.98, -0.10),
        # Right smash arm cocked powerfully out-forward, elbow bent fiercely up with massive fist raised!
        "uarm_R_dir": ( 0.78, -0.44,  0.22),
        "uarm_R_roll": 18.0,
        "farm_R_dir": (-0.12, -0.48,  0.86),
        "farm_R_roll": -28.0,
        # Left smash arm braced muscularly down-outward, elbow coiled fiercely forward-inward!
        "uarm_L_dir": (-0.66, -0.34, -0.64),
        "uarm_L_roll": -18.0,
        "farm_L_dir": ( 0.24, -0.90, -0.30),
        "farm_L_roll": 36.0,
    }

    # Earthy Sideshow-Collectible PBR Materials (low specular on hair/denim -> NO grey plastic glare!)
    mat_body = make_pbr_mat(
        "HulkGammaSkin", color_hex="#337d24", metallic=0.0, roughness=0.56,
        coat=0.05, coat_roughness=0.45, specular=0.24, use_vertex_color=True, mobile_mat_type=0,
    )
    mat_purple_denim = make_pbr_mat(
        "HulkTornDenim", color_hex="#472669", metallic=0.0, roughness=0.92,
        coat=0.0, sheen=0.16, specular=0.06, use_vertex_color=True, mobile_mat_type=0,
    )
    mat_hair = make_pbr_mat(
        "HulkShaggyHair", color_hex="#070a08", metallic=0.0, roughness=0.96,
        coat=0.0, sheen=0.0, specular=0.0, use_vertex_color=True, mobile_mat_type=0,
    )
    mat_eye_white = make_pbr_mat(
        "HulkEyeSclera", color_hex="#cfd9cf", metallic=0.0, roughness=0.22,
        coat=0.35, specular=0.35, mobile_mat_type=2,
    )
    mat_iris = make_pbr_mat(
        "HulkGammaIris", color_hex="#16a34a", metallic=0.0, roughness=0.14,
        coat=0.45, emission_hex="#16a34a", emission_strength=0.38, mobile_mat_type=3,
    )
    mat_teeth = make_pbr_mat(
        "HulkIvoryTeeth", color_hex="#f0ede4", metallic=0.0, roughness=0.28,
        coat=0.35, mobile_mat_type=2,
    )
    mat_maw = make_pbr_mat(
        "HulkMawDark", color_hex="#21090e", metallic=0.0, roughness=0.72, mobile_mat_type=0,
    )
    mat_asphalt = make_pbr_mat(
        "HulkCraterEarth", color_hex="#282e38", metallic=0.04, roughness=0.88,
        use_vertex_color=True, mobile_mat_type=0,
    )
    mat_concrete = make_pbr_mat(
        "HulkCraterConcrete", color_hex="#5c6674", metallic=0.02, roughness=0.90,
        use_vertex_color=True, mobile_mat_type=0,
    )
    mat_gamma_core = make_pbr_mat(
        "HulkGammaFissure", color_hex="#86efac", metallic=0.0, roughness=0.14,
        emission_hex="#22c55e", emission_strength=3.6, mobile_mat_type=3,
    )

    # 1. Production-Grade Rigged & Posed Anatomical Hulk Statue + A-Pose Fitted Shredded Shorts + Face Inserts!
    statue, face_inserts, rigged_garments, skel = build_rigged_superhero_statue(
        "HulkBodySculpt",
        archetype="brute",
        pose_cfg=pose_cfg,
        hand_styles={"L": "fist", "R": "fist"},
        mat_body=mat_body,
        mat_eye_white=mat_eye_white,
        mat_iris=mat_iris,
        mat_teeth=mat_teeth,
        mat_maw=mat_maw,
        include_head=True,
        extra_rigged_objs_fn=lambda apose_statue, apose_skel: [
            _build_hulk_tattered_shorts(apose_statue, apose_skel, apose_skel.scale, apose_skel.bulk, mat_purple_denim),
        ],
    )
    all_objs.append(statue)
    all_objs.extend(face_inserts)
    shorts_obj = rigged_garments[0]
    s = skel.scale
    b = skel.bulk
    head = skel.b("head")

    # Enforce strict post-pose clearance BEFORE outward Solidify -> ZERO green skin poke-through anywhere!
    enforce_body_clearance(shorts_obj, [statue], min_gap=0.0105, smooth_iters=3)
    sol_sh = shorts_obj.modifiers.new("ShortsThick", 'SOLIDIFY')
    sol_sh.thickness = 0.0065 * s
    sol_sh.offset = 1.0
    apply_modifiers(shorts_obj)
    set_smooth(shorts_obj)
    all_objs.append(shorts_obj)

    # Fierce Sculpted Dark Eyebrows hugging Hulk's furrowed brow ridge so his angry glare pops!
    bm_brows = bmesh.new()
    for sign in (-1.0, 1.0):
        b_pts = []
        for tz_b, rx_b in [(0.538, sign * 0.009), (0.578, sign * 0.032), (0.562, sign * 0.056)]:
            ro = head.point(tz_b, rx_b * (head.length / 0.180), 0.18 * s)
            tgt = head.point(tz_b, 0.0, 0.0)
            ps, _ = _project_to_statue(statue, ro, (tgt - ro).normalized(), normal_offset=0.003 * s)
            b_pts.append(ps)
        _bm_add_swept_tube(bm_brows, b_pts, [0.0075 * s, 0.0082 * s, 0.0055 * s], segs=7)
    brows_obj = _finalize_bmesh("HulkFurrowedBrows", bm_brows, mat_hair, smooth=True)
    _paint_solid_cavity(brows_obj, "#070b09", cavity_strength=0.40)
    all_objs.append(brows_obj)

    # 2. Sharp Layered Shaggy Jet-Black Comic Hair Blades (ZERO Mushroom Afro, ZERO Eye Obstruction!)
    hair_obj = add_layered_comic_hair(
        "HulkShaggyHairBlades",
        head,
        mat_hair,
        statue_obj=statue,
        style="shaggy_wild",
        scale_mult=1.04,
    )
    all_objs.append(hair_obj)

    # 4. Grounded Cracked Gamma-Glowing Earth & Shattered Concrete Rubble Plinth (`r <= 0.35`)!
    plinth_objs = _build_hulk_gamma_rubble_plinth(
        skel.b("foot_L"), skel.b("foot_R"), s,
        mat_asphalt, mat_concrete, mat_gamma_core,
    )
    all_objs.extend(plinth_objs)

    # 5. Multi-Ray BVH Ambient Occlusion + Collectible Paint Master Shading across Body, Shorts & Hair!
    occluders = [statue, shorts_obj, hair_obj]

    GAMMA_HI = hex_to_srgb("#4da336")    # Sunlit olive-emerald muscle ridge
    GAMMA_BASE = hex_to_srgb("#337d24")  # Rich classic Marvel comic Hulk midtone
    GAMMA_DEEP = hex_to_srgb("#184515")  # Deep organic muscle shadow
    HAIR_ROOT = hex_to_srgb("#0b120d")
    LIP_DARK = hex_to_srgb("#21521a")

    def paint_hulk(wpos, wnorm, ao):
        bname, bt, _ = skel.closest_bone(wpos)
        if bname == "head":
            th, rxh, fyh = head.world_to_local(wpos)
            # Dark hair root blend strictly under scalp/nape
            if th > 0.72 or (fyh < -0.025 * s and th > 0.32):
                return HAIR_ROOT
            # Subtle brow & lip richness
            if fyh > 0.055 * s and 0.14 < th < 0.29 and abs(rxh) < 0.055 * s:
                return LIP_DARK

        sun = max(0.0, min(1.0, wnorm.z * 0.50 - wnorm.y * 0.22 + 0.42))
        if sun > 0.55:
            return lerp_rgb(GAMMA_BASE, GAMMA_HI, ((sun - 0.55) / 0.45) * 0.85)
        return lerp_rgb(GAMMA_DEEP, GAMMA_BASE, sun / 0.55)

    bake_bvh_ao_and_paint(
        statue, occluders, paint_hulk,
        shadow_tint_hex="#0e2610", ao_strength=0.68, cavity_strength=0.45, ao_dist=0.28 * s, n_rays=16,
    )

    DENIM_HI = hex_to_srgb("#552b7d")
    DENIM_BASE = hex_to_srgb("#3b1c59")
    DENIM_FRAY = hex_to_srgb("#6d4496")  # Subtle worn frayed torn denim hem edges!
    min_sh_z = min(v.co.z for v in shorts_obj.data.vertices)

    def paint_shorts(wpos, wnorm, ao):
        if wpos.z < min_sh_z + 0.028 * s:
            return DENIM_FRAY
        up = max(0.0, min(1.0, wnorm.z * 0.5 + 0.5))
        return lerp_rgb(DENIM_BASE, DENIM_HI, up * 0.45)

    bake_bvh_ao_and_paint(
        shorts_obj, occluders, paint_shorts,
        shadow_tint_hex="#180828", ao_strength=0.76, cavity_strength=0.55, ao_dist=0.22 * s, n_rays=14,
    )

    HAIR_DARK = hex_to_srgb("#0b0f0d")
    HAIR_SHEEN = hex_to_srgb("#18241d")

    def paint_hair(wpos, wnorm, ao):
        up = max(0.0, min(1.0, wnorm.z * 0.5 + 0.5))
        return lerp_rgb(HAIR_DARK, HAIR_SHEEN, up * 0.35)

    bake_bvh_ao_and_paint(
        hair_obj, occluders, paint_hair,
        shadow_tint_hex="#050706", ao_strength=0.75, cavity_strength=0.48, ao_dist=0.16 * s, n_rays=12,
    )

    ground_scene_objects(all_objs, target_min_z=0.0)
    export_hero_dual("hero_hulk", all_objs, models_dir, mobile_dir, mobile_target_tris=4200)
