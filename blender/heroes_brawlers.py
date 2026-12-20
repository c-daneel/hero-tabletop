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
        tc = ((v - 0.65) / 0.35) * 0.40  # chest t = 0.00 -> 0.40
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
    Sculpt Captain America's iconic winged cowl helmet details conformed tightly onto his head:
      - Contoured 3D cobalt-blue cowl brow/cheek rim & chinstrap framing his determined jaw
      - Crisp raised sculpted white forehead "A" emblem projected onto his brow
      - Twin sculpted white mini temple side-wings rooted solidly inside the helmet temples
    """
    objs = []

    def _proj_head(rx_s, t_val, lift_s=0.0060):
        ro = head.point(t_val, rx_s * s, 0.16 * s)
        tgt = head.point(t_val, 0.0, -0.01 * s)
        ps, ns = _project_to_statue(statue_obj, ro, (tgt - ro).normalized(), normal_offset=0.0)
        return ps + ns * (lift_s * s), ns

    # 1. Contoured 3D Cobalt-Blue Helmet Brow Rim & Cheek-to-Jaw Chinstrap Trim (surface-conformed!)
    bm_rim = bmesh.new()
    brow_uvs = [
        (-0.056, 0.32),
        (-0.054, 0.44),
        (-0.042, 0.56),
        (-0.014, 0.54),
        ( 0.000, 0.45),  # crisp nosebridge V-peak
        ( 0.014, 0.54),
        ( 0.042, 0.56),
        ( 0.054, 0.44),
        ( 0.056, 0.32),
    ]
    brow_pts = [_proj_head(u, t, 0.0022)[0] for u, t in brow_uvs]
    brow_rads = [0.0058 * s, 0.0066 * s, 0.0070 * s, 0.0064 * s, 0.0068 * s,
                 0.0064 * s, 0.0070 * s, 0.0066 * s, 0.0058 * s]
    _bm_add_swept_tube(bm_rim, brow_pts, brow_rads, segs=6, cap_ends=True)

    for sign in (-1.0, 1.0):
        strap_pts = []
        for t_st, rx_st, fy_st in [
            (0.42, sign * 0.062, 0.018),
            (0.28, sign * 0.058, 0.032),
            (0.16, sign * 0.046, 0.044),
            (0.08, sign * 0.026, 0.040),
        ]:
            ro = head.point(t_st, rx_st * 2.2 * s, fy_st * 2.2 * s)
            tgt = head.point(t_st, 0.0, 0.0)
            ps, ns = _project_to_statue(statue_obj, ro, (tgt - ro).normalized(), normal_offset=0.0020 * s)
            strap_pts.append(ps)
        _bm_add_swept_tube(bm_rim, strap_pts, [0.0066 * s, 0.0064 * s, 0.0060 * s, 0.0052 * s], segs=6)
    objs.append(_finalize_bmesh("CapHelmetRim", bm_rim, mat_cowl_blue, smooth=True))

    # 2. Raised Sculpted Pure-White Forehead "A" Emblem (3 crisp surface-projected solid bars!)
    bm_a = bmesh.new()

    def _add_bar_on_forehead(p_uv0, p_uv1, half_w_s):
        p0, n0 = _proj_head(p_uv0[0], p_uv0[1], 0.0068)
        p1, n1 = _proj_head(p_uv1[0], p_uv1[1], 0.0068)
        pm, nm = _proj_head((p_uv0[0] + p_uv1[0]) * 0.5, (p_uv0[1] + p_uv1[1]) * 0.5, 0.0072)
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

    _add_bar_on_forehead((-0.021, 0.625), (-0.001, 0.845), 0.0055)
    _add_bar_on_forehead(( 0.021, 0.625), ( 0.001, 0.845), 0.0055)
    _add_bar_on_forehead((-0.014, 0.705), ( 0.014, 0.705), 0.0046)
    objs.append(_finalize_bmesh("CapForeheadA", bm_a, mat_white, smooth=False))

    # 3. Twin Sculpted Pure-White Mini Side-Wings rooted cleanly inside the smoothed helmet temples!
    bm_wings = bmesh.new()
    up_dir = head.basis @ Vector((0.0, 0.0, 1.0))

    for sign in (-1.0, 1.0):
        # Raycast temple surface so boss & feather roots embed solidly with zero air gap!
        ro_t = head.point(0.62, sign * 0.16 * s, 0.010 * s)
        tgt_t = head.point(0.62, 0.0, 0.004 * s)
        p_temple, _ = _project_to_statue(statue_obj, ro_t, (tgt_t - ro_t).normalized(), normal_offset=-0.002 * s)
        ret = bmesh.ops.create_uvsphere(bm_wings, u_segments=10, v_segments=6, radius=1.0)
        xf = Matrix.Translation(p_temple) @ head.basis.to_4x4() @ Matrix.Diagonal((0.011 * s, 0.013 * s, 0.016 * s, 1.0))
        bmesh.ops.transform(bm_wings, matrix=xf, verts=ret["verts"])

        out_dir = (head.basis @ Vector((sign, 0.14, 0.06))).normalized()
        feather_specs = [
            (0.67,  0.012, 0.100, -0.056, 0.90, 0.011, 0.019),
            (0.62,  0.006, 0.098, -0.060, 0.76, 0.010, 0.017),
            (0.57,  0.000, 0.090, -0.052, 0.62, 0.008, 0.014),
        ]
        for tr, fyr, rxt, fyt, tt, bow, fw in feather_specs:
            # Root cleanly at 0.052*s inside the temple side so zero floating gap!
            v0 = head.point(tr, sign * 0.052 * s, fyr * s)
            v1 = head.point(tt, sign * rxt * s, fyt * s)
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
    rough_norm = Vector((-0.58, -0.80, 0.14)).normalized()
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
    Build & dual-export CAPTAIN AMERICA (First Avenger) — collector-grade anatomical miniature:
      - Heroic athletic super-soldier physique (`bulk=1.02, musculature=1.02, smooth_iters=16`) in
        vibrant cobalt blue (`#1d4ed8`)
      - Crisp raised 3D silver 5-point Chest Star AND matching Back Star
      - Physical 3D raised crimson vertical torso stripes over clean pure-white torso + cobalt seam trim
      - Surface-conformed dark-brown tactical utility belt with 6 beveled ammo pouches & silver buckle
      - Crisp cuffed crimson pirate boots & red cuffed gauntlets (`add_fitted_bone_collar`) cleanly
        clearing shins and forearms
      - Winged cowl helmet with crisp white forehead 'A', twin 3-feather temple wings, determined jaw
      - Iconic domed Vibranium Shield (`metallic=0.55`) mounted flush & parallel on left forearm with
        clean dark-brown leather straps strictly on the concave back + clean outer ricochet swoosh!
    """
    clear_scene()
    all_objs = []

    s = 1.03
    b = 1.02
    pose = {
        "pelvis_offset": (0.00, 0.02, -0.04),
        "pelvis_rot": (6, -2, 14),
        "spine_rot": (4, 2, -6),
        "chest_rot": (4, 2, -14),
        "neck_rot": (-6, 0, 5),
        "head_rot": (-5, -2, 4),
        # Dynamic grounded athletic lunge — BOTH boots flat & level inside plinth r <= 0.34!
        "hip_L": (-28, 5, -6),
        "knee_L": 32,
        "ankle_L": (-14, 0, 0),
        "hip_R": (-6, -6, 6),
        "knee_R": 20,
        "ankle_R": (-24, 0, 0),
        # Left arm held heroically forward-left with forearm sweeping TANGENT to shield plane!
        "shoulder_L": (-28, 56, 12),
        "elbow_L": 106,
        "elbow_twist_L": 10,
        # Right fist cocked powerfully back ready to strike!
        "shoulder_R": (22, -44, 42),
        "elbow_R": 102,
        "elbow_twist_R": -16,
    }
    skel = HeroSkeleton(scale=s, bulk=b, pose=pose)

    # PBR Materials (calibrated metallic <= 0.62 & vibrant albedo for clean Three.js + mobile lighting)
    mat_body = make_pbr_mat(
        "CapStatueBody", color_hex="#1d4ed8", metallic=0.08, roughness=0.38,
        coat=0.22, coat_roughness=0.24, use_vertex_color=True, mobile_mat_type=0,
    )
    mat_cowl_blue = make_pbr_mat(
        "CapCowlBlue", color_hex="#1d4ed8", metallic=0.12, roughness=0.34,
        coat=0.30, mobile_mat_type=0,
    )
    mat_crimson = make_pbr_mat(
        "CapCrimsonLeather", color_hex="#dc2626", metallic=0.06, roughness=0.36,
        coat=0.26, mobile_mat_type=0,
    )
    mat_white = make_pbr_mat(
        "CapPureWhite", color_hex="#f8fafc", metallic=0.05, roughness=0.28,
        coat=0.32, mobile_mat_type=0,
    )
    mat_star_silver = make_pbr_mat(
        "CapStarSilver", color_hex="#f1f5f9", metallic=0.58, roughness=0.20,
        coat=0.44, coat_roughness=0.12, mobile_mat_type=1,
    )
    mat_leather = make_pbr_mat(
        "CapTacticalBrown", color_hex="#5c341a", metallic=0.04, roughness=0.58,
        coat=0.12, mobile_mat_type=0,
    )
    mat_leather_dark = make_pbr_mat(
        "CapTacticalBrownDark", color_hex="#3d2210", metallic=0.04, roughness=0.64,
        mobile_mat_type=0,
    )
    mat_silver = make_pbr_mat(
        "CapMetallicSilver", color_hex="#e2e8f0", metallic=0.62, roughness=0.20,
        coat=0.42, coat_roughness=0.12, mobile_mat_type=1,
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
        "CapCobblestone", color_hex="#525b69", metallic=0.04, roughness=0.84,
        use_vertex_color=True, mobile_mat_type=0,
    )
    mat_brick = make_pbr_mat(
        "CapShatteredBrick", color_hex="#9a4030", metallic=0.02, roughness=0.80,
        use_vertex_color=True, mobile_mat_type=0,
    )

    # 1. Super-Clean Heroic Athletic Super-Soldier Statue
    statue = build_anatomical_statue(
        "CapBodySculpt",
        skel,
        cfg={
            "musculature": 1.02,
            "lean": 0.98,
            "include_head": True,
            "include_boots": True,
            "voxel_size": 0.0058 * s,
            "smooth_iters": 16,
            "decimate_ratio": 0.44,
            "hands": {"L": "fist", "R": "fist"},
        },
        mat=mat_body,
    )
    all_objs.append(statue)

    # 2. Clean Vibrant Cobalt-Blue Costume + Crisp Pure-White Stripe Base + Determined Face Paint!
    COBALT = hex_to_srgb("#1d4ed8")
    COBALT_HI = hex_to_srgb("#3b82f6")
    COBALT_DARK = hex_to_srgb("#1e3a8a")
    CRIMSON = hex_to_srgb("#dc2626")
    CRIMSON_DARK = hex_to_srgb("#88131d")
    STRIPE_WHITE = hex_to_srgb("#f8fafc")
    BELT_BROWN = hex_to_srgb("#4f2c16")
    SKIN = hex_to_srgb("#e6b38a")
    SKIN_SHADOW = hex_to_srgb("#c48a62")
    LIPS = hex_to_srgb("#b5725c")
    EYE_WHITE = hex_to_srgb("#f8fafc")
    EYE_BLUE = hex_to_srgb("#2563eb")
    SOLE_DARK = hex_to_srgb("#271118")

    chest = skel.b("chest")
    abd = skel.b("abdomen")
    head = skel.b("head")

    def paint_cap(wpos, wnorm):
        bname, bt, _ = skel.closest_bone(wpos)
        tc, rxc, fyc = chest.world_to_local(wpos)
        ta, rxa, fya = abd.world_to_local(wpos)

        # Winged Cobalt-Blue Helmet + Exposed Blue Eyes + Determined Square Jaw!
        if bname == "head":
            th, rxh, fyh = head.world_to_local(wpos)
            if fyh > 0.020 * s and th < 0.37 and abs(rxh) < 0.047 * s:
                if 0.18 < th < 0.24 and abs(rxh) < 0.019 * s and fyh > 0.048 * s:
                    return LIPS
                return SKIN
            if fyh > 0.044 * s and 0.42 < th < 0.525 and 0.014 * s < abs(rxh) < 0.041 * s:
                if 0.44 < th < 0.50 and 0.018 * s < abs(rxh) < 0.033 * s:
                    if 0.022 * s < abs(rxh) < 0.029 * s and 0.45 < th < 0.495:
                        return EYE_BLUE
                    return EYE_WHITE
                return SKIN_SHADOW
            return COBALT

        if bname == "neck":
            return COBALT_DARK if wnorm.z < -0.25 else COBALT

        # Cobalt-Blue Upper Chest (with subtle scale-mail shimmer) + Clean White Base under 3D Crimson Stripes!
        if bname == "chest":
            if tc >= 0.38:
                scale_shimmer = 0.5 + 0.5 * math.sin(tc * 34.0) * math.cos(rxc * 55.0)
                return lerp_rgb(COBALT, COBALT_HI, scale_shimmer * 0.22)
            return STRIPE_WHITE

        if bname == "abdomen":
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
            return CRIMSON if ts >= 0.30 else COBALT

        if bname in ("foot_L", "foot_R"):
            return SOLE_DARK if wnorm.z < -0.48 else CRIMSON

        return COBALT

    paint_statue_vertex_colors(statue, paint_cap, cavity_strength=0.40)

    # 3. Crisp Raised 3D Metallic-Silver Chest Star AND Matching Back Star!
    all_objs.append(_build_cap_torso_star("CapChestStar", statue, chest, s, mat_star_silver, side_sign=1.0, c_t=0.67))
    all_objs.append(_build_cap_torso_star("CapBackStar",  statue, chest, s, mat_star_silver, side_sign=-1.0, c_t=0.66))

    # 4. Crisp Physical 3D Raised Crimson Vertical Torso Stripes + Cobalt Chest-Seam Trim!
    all_objs.extend(_build_cap_torso_stripes_and_seam(statue, chest, abd, s, mat_crimson, mat_cowl_blue))

    # 5. Contoured Helmet Brow/Chinstrap + Raised White Forehead 'A' + Twin Temple Side-Wings!
    all_objs.extend(_build_cap_helmet_emblems_and_wings(statue, head, s, mat_cowl_blue, mat_white))

    # 6. Surface-Conformed Tactical Utility Belt + 6 Sculpted Ammo Pouches + Silver Buckle!
    all_objs.extend(_build_cap_utility_belt(statue, abd, s, mat_leather, mat_leather_dark, mat_silver))

    # 7. Crisp Cuffed Crimson Pirate Boots & Red Cuffed Gauntlets via `add_fitted_bone_collar`
    #    (outward solidify + clean radial clearance around forearms & calves — ZERO clipping!)
    for side in ("L", "R"):
        fa = skel.b(f"farm_{side}")
        # Fitted crimson gauntlet sleeve + flared buccaneer pirate gauntlet cuff
        all_objs.append(add_fitted_bone_collar(
            f"CapGauntletSleeve_{side}", fa, 0.44, 0.94,
            0.044 * b * s, 0.032 * b * s, mat_crimson, segs=18, thickness=0.007 * s,
        ))
        all_objs.append(add_fitted_bone_collar(
            f"CapGauntletCuff_{side}", fa, 0.34, 0.50,
            0.056 * b * s, 0.047 * b * s, mat_crimson, segs=18, thickness=0.010 * s,
        ))

        sh = skel.b(f"shin_{side}")
        # Flared buccaneer pirate boot cuff (generous radius cleanly clears calf muscle 360 deg!)
        all_objs.append(add_fitted_bone_collar(
            f"CapBootCuff_{side}", sh, 0.22, 0.40,
            0.074 * b * s, 0.065 * b * s, mat_crimson, segs=20, thickness=0.011 * s,
        ))
        # Lower crimson boot shaft trim cleanly joining cuff into ankle/boot
        all_objs.append(add_fitted_bone_collar(
            f"CapBootShaft_{side}", sh, 0.36, 0.92,
            0.063 * b * s, 0.042 * b * s, mat_crimson, segs=18, thickness=0.007 * s,
        ))

    # 8. Domed Brushed-Metallic Vibranium Shield (flush on left forearm, clean rear leather straps!)
    #    + Clean Translucent Outer Ricochet Swoosh (strictly outside rim — ZERO intersection!)
    all_objs.extend(_build_vibranium_shield_and_swoosh(
        skel.b("farm_L"), skel.b("hand_L"), s,
        mat_shield_red, mat_shield_white, mat_shield_blue, mat_silver,
        mat_steel_back, mat_leather, mat_kinetic_arc,
    ))

    # 9. Cracked Cobblestone & Shattered Brick Diorama Plinth (Z = 0.0, footprint radius <= 0.34)!
    all_objs.extend(_build_cap_cobblestone_brick_plinth(
        skel.b("foot_L"), skel.b("foot_R"), s, mat_cobble, mat_brick,
    ))

    ground_scene_objects(all_objs, target_min_z=0.0)
    export_hero_dual("hero_captain_america", all_objs, models_dir, mobile_dir, mobile_target_tris=2200)


# ---------------------------------------------------------------------------
# HERO 2: THE INCREDIBLE HULK — COHESIVE GAMMA TITAN POWERHOUSE
# ---------------------------------------------------------------------------

def _build_hulk_tattered_shorts(statue_obj, skel, s, b, mat_purple):
    """
    Build ONE cohesive, manifold, surface-conformed tattered purple shorts garment wrapping
    Hulk's waist, hips, glutes, crotch, and upper thighs with an organic sculpted jagged torn hem!
    Every trunk ring is raycast-projected directly onto Hulk's sculpted statue (plus gentle taut-cloth
    smoothing over the glute cleft) so the waistband hugs his muscular waist snugly with ZERO
    boxy flare, ZERO rear slit/pinch, and ZERO body clipping!
    """
    bm = bmesh.new()
    abd = skel.b("abdomen")
    pelv = skel.b("pelvis")
    th_R = skel.b("thigh_R")
    th_L = skel.b("thigh_L")

    # 1. Surface-Conformed Waist-to-Pelvis Trunk (N = 26 verts -> exact symmetric front/back split!)
    #    Indices 0..12 = Right half (+rx), Indices 13..25 = Left half (-rx);
    #    Front center seam straddles (25, 0); Back center seam straddles (12, 13).
    n_waist = 26
    trunk_specs = [
        # (bone, t_val, waist_rip_amp, pad_s, min_rx_bs, min_fy_bs)
        (abd,   0.15, 0.018, 0.0085, 0.118, 0.110),  # Snug stretched waistband gripping lower abs/obliques
        (abd,   0.02, 0.006, 0.0105, 0.124, 0.116),  # Lower waist transition
        (pelv,  0.76, 0.000, 0.0125, 0.132, 0.122),  # Upper hips
        (pelv,  0.48, 0.000, 0.0135, 0.138, 0.126),  # Mid hips / upper glutes
        (pelv,  0.20, 0.000, 0.0145, 0.142, 0.128),  # Full glute drape
        (pelv, -0.05, 0.000, 0.0155, 0.144, 0.126),  # Hip-fork level right above crotch split
    ]

    trunk_rings = []
    for bone, t_val, rip_a, pad_s, min_rx_bs, min_fy_bs in trunk_specs:
        raw_pts = []
        raw_rads = []
        centers = []
        rad_dirs = []
        for k in range(n_waist):
            phi = (2.0 * math.pi / n_waist) * (k + 0.5)
            t_cur = t_val + rip_a * math.sin(phi * 5.0 + 0.6)
            c_pt = bone.point(t_cur, 0.0, 0.0)
            # In BoneFrame: rx is +X (right), fy is -Y (front), so (+sin(phi), -cos(phi), 0) aligns with (rx, fy)!
            r_dir = (bone.basis @ Vector((math.sin(phi), -math.cos(phi), 0.0))).normalized()
            ro = c_pt + r_dir * (0.40 * s)
            ps, _ = _project_to_statue(statue_obj, ro, -r_dir, normal_offset=pad_s * s, max_dist=0.38 * s)
            # Measure radial distance from bone axis and enforce smooth taut-cloth floor (bridges glute cleft!)
            proj_r = (ps - c_pt).dot(r_dir)
            floor_r = math.hypot(math.sin(phi) * min_rx_bs * b * s, math.cos(phi) * min_fy_bs * b * s)
            r_clamped = max(proj_r, floor_r)
            raw_rads.append(r_clamped)
            centers.append(c_pt)
            rad_dirs.append(r_dir)
            raw_pts.append(c_pt + r_dir * r_clamped)

        # 3-pass taut-fabric radial smooth (eliminates any inward pinch across glute cleft or hip creases!)
        sm_rads = list(raw_rads)
        for _ in range(3):
            nxt = []
            for k in range(n_waist):
                avg_r = 0.25 * sm_rads[(k - 1) % n_waist] + 0.50 * sm_rads[k] + 0.25 * sm_rads[(k + 1) % n_waist]
                # Keep outward envelope so taut fabric bridges cleanly over valleys without dipping inside!
                nxt.append(max(sm_rads[k], avg_r))
            sm_rads = nxt

        ring = []
        for k in range(n_waist):
            phi = (2.0 * math.pi / n_waist) * (k + 0.5)
            fold = 0.0022 * s * math.cos(phi * 6.0)
            pt = centers[k] + rad_dirs[k] * (sm_rads[k] + fold)
            ring.append(bm.verts.new(pt))
        trunk_rings.append(ring)

    _bm_add_quad_grid(bm, trunk_rings, closed_u=True)
    row_fork = trunk_rings[-1]

    # 2. Manifold Crotch Gusset Bridge splitting the waist tube cleanly into TWO 16-vert leg openings!
    gusset_L = []
    gusset_R = []
    for t_p, fy_g in [(-0.22, 0.064 * b * s), (-0.30, 0.000), (-0.22, -0.064 * b * s)]:
        gusset_L.append(bm.verts.new(pelv.point(t_p, -0.015 * b * s, fy_g)))
        gusset_R.append(bm.verts.new(pelv.point(t_p,  0.015 * b * s, fy_g)))

    # 4 manifold crotch-floor quads connecting front fly (25, 0) to back seam (12, 13)
    bm.faces.new((row_fork[25], row_fork[0], gusset_R[0], gusset_L[0]))
    bm.faces.new((gusset_L[0], gusset_R[0], gusset_R[1], gusset_L[1]))
    bm.faces.new((gusset_L[1], gusset_R[1], gusset_R[2], gusset_L[2]))
    bm.faces.new((gusset_L[2], gusset_R[2], row_fork[12], row_fork[13]))

    # Two 16-vertex closed leg opening loops
    loop_R = [row_fork[k] for k in range(0, 13)] + [gusset_R[2], gusset_R[1], gusset_R[0]]
    loop_L = [row_fork[k] for k in range(13, 26)] + [gusset_L[0], gusset_L[1], gusset_L[2]]

    # 3. Smoothly Loft Both Upper-Thigh Shorts Legs Down to Organic Sculpted Jagged Torn Hems!
    for side, th, start_loop, phase in [
        ("R", th_R, loop_R, 0.45),
        ("L", th_L, loop_L, 2.15),
    ]:
        n_loop = len(start_loop)
        raw_angs = []
        start_coords = []
        for v in start_loop:
            p0 = v.co.copy()
            start_coords.append(p0)
            _, rxl, fyl = th.world_to_local(p0)
            raw_angs.append(math.atan2(rxl, fyl))

        angs = [raw_angs[0]]
        for k in range(1, n_loop):
            a = raw_angs[k]
            while a - angs[-1] < -math.pi:
                a += 2.0 * math.pi
            while a - angs[-1] > math.pi:
                a -= 2.0 * math.pi
            angs.append(a)

        leg_rings = [start_loop]
        n_leg_rows = 6
        for jr in range(1, n_leg_rows + 1):
            frac = jr / float(n_leg_rows)  # 0 -> 1 down to jagged torn hem!
            ring = []
            for k in range(n_loop):
                ang = angs[k]
                t_hem = (
                    0.56
                    + 0.085 * math.sin(ang * 5.0 + phase)
                    + 0.045 * math.cos(ang * 8.0 - phase)
                    + 0.025 * math.sin(ang * 3.0 + 1.2)
                )
                t_cur = 0.08 + (t_hem - 0.08) * frac
                base_r = (0.094 * (1.0 - 0.16 * t_cur) + 0.011 * (frac ** 2.0)) * b * s
                pleat = 0.004 * s * math.cos(ang * 6.0 + phase) * frac
                target_pt = th.point(t_cur, math.sin(ang) * (base_r + pleat), math.cos(ang) * (base_r * 0.98 + pleat))
                blend = min(1.0, frac / 0.34)
                blend_s = blend * blend * (3.0 - 2.0 * blend)
                pt = start_coords[k].lerp(target_pt, blend_s) if frac < 0.34 else target_pt
                ring.append(bm.verts.new(pt))
            leg_rings.append(ring)

        _bm_add_quad_grid(bm, leg_rings, closed_u=True)

    # Finalize BEFORE solidify so Subsurf + BVH clearance run cleanly on the single-wall cloth shell!
    _ensure_outward_normals(bm, pelv.point(0.35, 0.0, 0.0))
    mesh = bpy.data.meshes.new("HulkTatteredPurpleShorts")
    bm.to_mesh(mesh)
    bm.free()

    shorts = bpy.data.objects.new("HulkTatteredPurpleShorts", mesh)
    link_obj(shorts)
    shorts.data.materials.append(mat_purple)

    # 1. Subdivide smoothly for organic cloth folds & sculpted torn-hem curves
    sub = shorts.modifiers.new("ShortsSubsurf", 'SUBSURF')
    sub.levels = 1
    sub.render_levels = 1
    apply_modifiers(shorts)

    # 2. Enforce guaranteed ZERO clipping against Hulk's sculpted body BEFORE solidifying outward!
    enforce_body_clearance(shorts, [statue_obj], min_gap=0.013, smooth_iters=5)

    # 3. Solidify strictly OUTWARD so inner surface stays >= 0.013 clear and outer hem reads thick & crisp!
    sol = shorts.modifiers.new("ShortsThick", 'SOLIDIFY')
    sol.thickness = 0.011 * s
    sol.offset = 1.0
    apply_modifiers(shorts)
    set_smooth(shorts)

    _paint_solid_cavity(shorts, "#7c3aed", cavity_strength=0.46, rim_hex="#a78bfa")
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
    Build & dual-export THE INCREDIBLE HULK — collector-grade cohesive Gamma Titan sculpt:
      - ONE unified, massively powerful, smoothly-sculpted Gamma Titan physique built cleanly via
        `build_anatomical_statue(scale=1.22, bulk=1.34, musculature=1.18, smooth_iters=18,
        voxel_size=0.0068, decimate_ratio=0.42)` — ZERO protruding balloon spheres!
      - Vivid green gamma skin (`#22c55e` / `#16a34a` with natural deep-forest cavity wash)
      - ONE cohesive manifold sculpted tattered purple shorts garment (`enforce_body_clearance`,
        `min_gap=0.014`) with organic sculpted jagged torn hem (NO bulbous balls or flat spikes!)
      - Cohesive voxel-remeshed tousled dark-emerald/black comic Hulk hair volume, fierce shadowed
        brows, glowing gamma eyes, and crisp sculpted white gritted teeth
      - Both massive bare feet firmly grounded into cracked gamma-glowing earth rubble (`r <= 0.35`)!
    """
    clear_scene()
    all_objs = []

    s = 1.22
    b = 1.34
    pose = {
        "pelvis_offset": (0.00, 0.00, -0.05),
        "pelvis_rot": (6, -2, 8),
        "spine_rot": (7, 2, -5),
        "chest_rot": (8, 2, -8),
        "neck_rot": (-12, 0, 4),
        "head_rot": (-10, -2, 4),
        # Grounded level Gamma-Stomp stance centered solidly inside r <= 0.35 crater plinth!
        "hip_L": (-22, 4, -5),
        "knee_L": 30,
        "ankle_L": (-18, 0, 0),
        "hip_R": (-10, -4, 5),
        "knee_R": 20,
        "ankle_R": (-20, 0, 0),
        # Towering colossal right smash fist cocked high overhead-outward!
        "shoulder_R": (-155, 22, -16),
        "elbow_R": 48,
        "elbow_twist_R": -16,
        # Powerful left smash fist driving aggressively forward-low!
        "shoulder_L": (-52, 26, -14),
        "elbow_L": 58,
        "elbow_twist_L": 16,
    }
    skel = HeroSkeleton(scale=s, bulk=b, pose=pose)

    # PBR Materials (vivid comic gamma green, rich violet shorts, dark-emerald/black hair)
    mat_body = make_pbr_mat(
        "HulkGammaBody", color_hex="#16a34a", metallic=0.03, roughness=0.44,
        coat=0.14, coat_roughness=0.30, use_vertex_color=True, mobile_mat_type=0,
    )
    mat_purple_cloth = make_pbr_mat(
        "HulkTatteredPurple", color_hex="#7c3aed", metallic=0.02, roughness=0.70,
        sheen=0.34, use_vertex_color=True, mobile_mat_type=0,
    )
    mat_hair = make_pbr_mat(
        "HulkTousledHair", color_hex="#0f1f18", metallic=0.04, roughness=0.58,
        sheen=0.18, use_vertex_color=True, mobile_mat_type=0,
    )
    mat_teeth = make_pbr_mat(
        "HulkGrittedTeeth", color_hex="#f8fafc", metallic=0.02, roughness=0.22,
        coat=0.52, mobile_mat_type=2,
    )
    mat_eye = make_pbr_mat(
        "HulkGammaEye", color_hex="#dcfce7", metallic=0.0, roughness=0.12,
        emission_hex="#4ade80", emission_strength=2.2, mobile_mat_type=3,
    )
    mat_asphalt = make_pbr_mat(
        "HulkCraterEarth", color_hex="#282e38", metallic=0.04, roughness=0.86,
        use_vertex_color=True, mobile_mat_type=0,
    )
    mat_concrete = make_pbr_mat(
        "HulkCraterConcrete", color_hex="#606a78", metallic=0.02, roughness=0.88,
        use_vertex_color=True, mobile_mat_type=0,
    )
    mat_gamma_core = make_pbr_mat(
        "HulkGammaFissure", color_hex="#86efac", metallic=0.0, roughness=0.12,
        emission_hex="#22c55e", emission_strength=4.2, mobile_mat_type=3,
    )

    # 1. ONE Cohesive, Massively Powerful, Smoothly-Sculpted Gamma Titan Physique!
    statue = build_anatomical_statue(
        "HulkBodySculpt",
        skel,
        cfg={
            "musculature": 1.18,
            "lean": 1.06,
            "include_head": True,
            "include_boots": True,
            "voxel_size": 0.0068,
            "smooth_iters": 18,
            "decimate_ratio": 0.42,
            "hands": {"L": "fist", "R": "fist"},
        },
        mat=mat_body,
    )
    all_objs.append(statue)

    # 2. Vivid Green Gamma Skin (`#22c55e` / `#16a34a`) with Natural Cavity Wash & Fierce Face Shading!
    GAMMA_HI = hex_to_srgb("#22c55e")
    GAMMA_BASE = hex_to_srgb("#16a34a")
    GAMMA_DEEP = hex_to_srgb("#14532d")
    GAMMA_SHORTS_SHADOW = hex_to_srgb("#114226")
    MAW_DARK = hex_to_srgb("#240b12")
    HAIR_ROOT = hex_to_srgb("#0d1c15")

    head = skel.b("head")

    def paint_hulk(wpos, wnorm):
        bname, bt, _ = skel.closest_bone(wpos)

        if bname == "head":
            th, rxh, fyh = head.world_to_local(wpos)
            # Dark snarling mouth interior recessed behind sculpted white gritted teeth
            if fyh > 0.042 * s and 0.14 < th < 0.27 and abs(rxh) < 0.042 * s:
                return MAW_DARK
            # Dark-emerald/black scalp beneath cohesive tousled hair volume
            if th > 0.70 or (fyh < -0.012 * s and th > 0.34):
                return HAIR_ROOT
            # Deep fierce shadowed eye-sockets & angry brow crease
            if fyh > 0.046 * s and 0.42 < th < 0.54 and abs(rxh) < 0.044 * s:
                return GAMMA_DEEP

        # Subtle natural ambient shadow on inner pelvis/upper-thigh skin tucked inside hollow purple shorts
        if bname == "pelvis":
            return GAMMA_SHORTS_SHADOW
        if bname in ("thigh_L", "thigh_R"):
            tt, _, _ = skel.b(bname).world_to_local(wpos)
            if tt < 0.35:
                return GAMMA_SHORTS_SHADOW

        # Vivid comic green gamma skin with natural top-lit emerald ridges & deep forest shadow valleys
        sun = max(0.0, min(1.0, wnorm.z * 0.55 - wnorm.y * 0.25 + 0.36))
        if sun > 0.52:
            return lerp_rgb(GAMMA_BASE, GAMMA_HI, (sun - 0.52) / 0.48 * 0.85)
        return lerp_rgb(GAMMA_DEEP, GAMMA_BASE, sun / 0.52)

    paint_statue_vertex_colors(statue, paint_hulk, cavity_strength=0.46)

    # 3. ONE Cohesive Smooth Sculpted Tattered Purple Shorts Garment (`enforce_body_clearance`)!
    all_objs.append(_build_hulk_tattered_shorts(statue, skel, s, b, mat_purple_cloth))

    # 4. Cohesive Voxel-Remeshed Tousled Dark-Emerald/Black Hair + Furrowed Brows + Eyes + Gritted Teeth!
    all_objs.extend(_build_hulk_head_hair_and_face(statue, head, s, mat_hair, mat_teeth, mat_eye))

    # 5. Grounded Cracked Gamma-Glowing Earth & Shattered Concrete Rubble Plinth (`r <= 0.35`, `Z = 0.0`)!
    all_objs.extend(_build_hulk_gamma_rubble_plinth(
        skel.b("foot_L"), skel.b("foot_R"), s,
        mat_asphalt, mat_concrete, mat_gamma_core,
    ))

    ground_scene_objects(all_objs, target_min_z=0.0)
    export_hero_dual("hero_hulk", all_objs, models_dir, mobile_dir, mobile_target_tris=2200)
