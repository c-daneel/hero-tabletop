"""
HERO-TABLETOP — Brawler Superhero Miniature Sculptors (Blender 5.2.1)

Museum-grade WizKids Hero-Tabletop collectible sculptors built on `sculpt_core.py`:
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
    add_sculpted_rock_mound,
    add_tapered_curve_mesh,
    apply_modifiers,
    build_anatomical_statue,
    clear_scene,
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


def _finalize_bmesh(name, bm, mat, parent=None, smooth=True, solidify=0.0, bevel=0.0, subsurf=0):
    """Finalize a BMesh into a linked Blender object with optional modifiers applied."""
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    link_obj(obj, parent=parent)
    if mat is not None:
        obj.data.materials.append(mat)

    if solidify > 0.0:
        sol = obj.modifiers.new("Solidify", 'SOLIDIFY')
        sol.thickness = solidify
        sol.offset = 0.0
    if bevel > 0.0:
        bv = obj.modifiers.new("Bevel", 'BEVEL')
        bv.width = bevel
        bv.segments = 2
        bv.limit_method = 'ANGLE'
        bv.angle_limit = math.radians(34)
    if subsurf > 0:
        sub = obj.modifiers.new("Subsurf", 'SUBSURF')
        sub.levels = subsurf
        sub.render_levels = subsurf

    if obj.modifiers:
        apply_modifiers(obj)
    if smooth:
        set_smooth(obj)
    return obj


def _paint_solid_cavity(obj, base_hex, cavity_strength=0.52, rim_hex=None):
    """Apply WizKids Hero-Tabletop cavity-wash vertex paint (`Col`) to cloth, brick, or stone."""
    base_rgb = hex_to_srgb(base_hex)
    rim_rgb = hex_to_srgb(rim_hex) if rim_hex else None

    def _fn(wpos, wnorm):
        if rim_rgb is not None:
            up_f = max(0.0, min(1.0, wnorm.z * 0.5 + 0.5))
            return lerp_rgb(base_rgb, rim_rgb, up_f * 0.40)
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


def _bm_add_swept_tube(bm, points, radii, segs=6, cap_ends=True, closed=False):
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
    """Append an oriented anatomical ellipsoid clay form directly into `bm`."""
    ret = bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=rings, radius=1.0)
    verts = ret["verts"]
    scale_m = Matrix.Diagonal((radii[0], radii[1], radii[2], 1.0))
    rm = rot_mat3.to_4x4() if rot_mat3 is not None else Matrix.Identity(4)
    xf = Matrix.Translation(Vector(center)) @ rm @ scale_m
    bmesh.ops.transform(bm, matrix=xf, verts=verts)


def _bm_add_capsule(bm, p0, p1, r0, r1, rx_ratio=1.0, segs=12):
    """Tapered organic muscle capsule bridging p0 -> p1 with mid-belly swell."""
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


def _project_to_statue(statue_obj, ray_origin_w, ray_dir_w, normal_offset=0.004, max_dist=0.30):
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


def _in_five_point_star_2d(px, py, r_outer, r_inner):
    """Exact 2D point-in-5-point-star test (apex pointing along +Y)."""
    r = math.hypot(px, py)
    if r > r_outer:
        return False
    if r <= r_inner * 0.85:
        return True
    # Angle measured from +Y apex (0 = top tip)
    ang = math.atan2(px, py)
    sector = 2.0 * math.pi / 5.0
    a = abs(((ang + sector * 0.5) % sector) - sector * 0.5)  # 0 at tip, pi/5 at valley
    half_sec = math.pi / 5.0
    # Ray-segment intersection from origin to edge connecting (r_outer, 0) -> (r_inner, half_sec)
    x0, y0 = r_outer, 0.0
    x1, y1 = r_inner * math.cos(half_sec), r_inner * math.sin(half_sec)
    dx, dy = math.cos(a), math.sin(a)
    # Solve t*(dx, dy) = (1-u)*(x0, y0) + u*(x1, y1)
    ex, ey = x1 - x0, y1 - y0
    denom = dx * ey - dy * ex
    if abs(denom) < 1e-8:
        return r <= r_inner
    t_edge = (x0 * ey - y0 * ex) / denom
    return r <= t_edge


def _star_outline_2d(r_outer, r_inner):
    """Return 10 alternating (outer tip, inner valley) 2D points for a crisp 5-point star (+Y up)."""
    pts = []
    for i in range(10):
        ang = math.pi * 0.5 - i * (math.pi / 5.0)
        rad = r_outer if (i % 2 == 0) else r_inner
        pts.append((math.cos(ang) * rad, math.sin(ang) * rad))
    return pts


def _add_curved_belt(name, bone, t_along, rx_rad, fy_rad, height, thickness, mat, segs=24):
    """Wrap a thick sculpted elliptical leather utility belt cleanly around a waist BoneFrame."""
    bm = bmesh.new()
    rings = []
    for z_off in (-height * 0.5, height * 0.5):
        ring = []
        for i in range(segs):
            a = 2.0 * math.pi * i / segs
            rx = math.sin(a) * rx_rad
            fy = math.cos(a) * fy_rad
            dip = -height * 0.10 * (max(0.0, math.cos(a)) ** 2)
            p = bone.point(t_along, rx, fy, z_off + dip)
            ring.append(bm.verts.new(p))
        rings.append(ring)

    for i in range(segs):
        ni = (i + 1) % segs
        bm.faces.new((rings[0][i], rings[0][ni], rings[1][ni], rings[1][i]))

    return _finalize_bmesh(name, bm, mat, smooth=True, solidify=thickness)


def _add_buccaneer_cuff(
    name,
    bone,
    t_prox,
    t_dist,
    r_prox_x,
    r_prox_y,
    r_dist_x,
    r_dist_y,
    mat,
    segs=16,
    flare_mult=1.24,
    v_dip=0.0,
    thickness=0.011,
):
    """
    Sculpt a classic folded-over flared comic-book Captain America buccaneer gauntlet or boot cuff:
    hugs limb at t_dist (distal end), swells into a crisp turned-down folded collar lip at t_prox!
    """
    bm = bmesh.new()
    # 4 vertical stations creating a genuine folded buccaneer trumpet silhouette
    # Note: along limb bones (farm/shin), smaller t is proximal (closer to elbow/knee), larger t is distal!
    t_mid = t_prox * 0.55 + t_dist * 0.45
    t_lip = t_prox - (t_dist - t_prox) * 0.14
    stations = [
        (t_dist, r_dist_x, r_dist_y, 0.0),
        (t_mid,  r_prox_x * 1.06, r_prox_y * 1.06, 0.35),
        (t_prox, r_prox_x * flare_mult, r_prox_y * flare_mult, 1.00),
        (t_lip,  r_prox_x * (flare_mult * 0.96), r_prox_y * (flare_mult * 0.96), 0.90),
    ]
    rings = []
    for t_val, rx, ry, v_scale in stations:
        ring = []
        for k in range(segs):
            a = 2.0 * math.pi * k / segs
            ca, sa = math.cos(a), math.sin(a)
            # Classic front V-peak/notch on front (+fy -> sa > 0)
            front_mod = (max(0.0, sa) ** 2.0) * v_dip * v_scale
            p = bone.point(t_val + front_mod, ca * rx, sa * ry)
            ring.append(bm.verts.new(p))
        rings.append(ring)

    _bm_add_quad_grid(bm, rings, closed_u=True)
    return _finalize_bmesh(name, bm, mat, smooth=True, solidify=thickness)


# ---------------------------------------------------------------------------
# HERO 1: CAPTAIN AMERICA — FIRST AVENGER SUPER-SOLDIER
# ---------------------------------------------------------------------------

def _build_cap_chest_star(statue_obj, chest, s, mat_white):
    """
    Sculpt Captain America's raised gleaming pure-white 5-point chest star projected
    millimeter-tight onto his sculpted pectorals with a crisp faceted center ridge!
    """
    bm = bmesh.new()
    star_2d = _star_outline_2d(0.072 * s, 0.0285 * s)
    c_t = 0.67
    fy_probe = 0.22 * s

    front_pts = []
    back_pts = []
    for ux, uy in star_2d:
        t_v = c_t + uy / (0.255 * s)
        ro = chest.point(t_v, ux * 1.05, fy_probe)
        tgt = chest.point(t_v, ux * 0.25, 0.0)
        p_s, n_s = _project_to_statue(statue_obj, ro, (tgt - ro).normalized(), normal_offset=0.0)
        front_pts.append(p_s + n_s * (0.0075 * s))
        back_pts.append(p_s - n_s * (0.0045 * s))

    ro_c = chest.point(c_t, 0.0, fy_probe)
    tgt_c = chest.point(c_t, 0.0, 0.0)
    pc, nc = _project_to_statue(statue_obj, ro_c, (tgt_c - ro_c).normalized(), normal_offset=0.0)

    # Raised pyramidal center apex makes every star facet catch tabletop highlights!
    v_fc = bm.verts.new(pc + nc * (0.0125 * s))
    v_bc = bm.verts.new(pc - nc * (0.0045 * s))
    f_ring = [bm.verts.new(p) for p in front_pts]
    b_ring = [bm.verts.new(p) for p in back_pts]

    n = len(star_2d)
    for i in range(n):
        ni = (i + 1) % n
        bm.faces.new((v_fc, f_ring[ni], f_ring[i]))
        bm.faces.new((v_bc, b_ring[i], b_ring[ni]))
        bm.faces.new((f_ring[ni], b_ring[ni], b_ring[i], f_ring[i]))

    return _finalize_bmesh("CapChestStar", bm, mat_white, smooth=False)


def _build_cap_helmet_emblems_and_wings(statue_obj, head, s, mat_cowl_blue, mat_white):
    """
    Sculpt Captain America's unmistakable cowl helmet details:
      - Contoured 3D cobalt-blue cowl brow/cheek rim & jawline chinstrap framing his chiseled face
      - Crisp raised sculpted white forehead "A" emblem projected onto his brow
      - Twin sculpted white mini side-wings (3 overlapping swept-back airfoil feathers per temple)
    """
    objs = []

    # 1. Raised 3D Cobalt-Blue Helmet Brow Rim & Cheek-to-Jaw Chinstrap Trim
    bm_rim = bmesh.new()
    # Sculpted brow/temple arch framing the eye openings & nose guard
    brow_arch = [
        head.point(0.32, -0.058 * s, 0.044 * s),
        head.point(0.45, -0.056 * s, 0.055 * s),
        head.point(0.57, -0.044 * s, 0.068 * s),
        head.point(0.54, -0.014 * s, 0.079 * s),
        head.point(0.46,  0.000 * s, 0.084 * s),  # crisp nosebridge V-peak!
        head.point(0.54,  0.014 * s, 0.079 * s),
        head.point(0.57,  0.044 * s, 0.068 * s),
        head.point(0.45,  0.056 * s, 0.055 * s),
        head.point(0.32,  0.058 * s, 0.044 * s),
    ]
    brow_rads = [0.0065 * s, 0.0075 * s, 0.0080 * s, 0.0072 * s, 0.0076 * s,
                 0.0072 * s, 0.0080 * s, 0.0075 * s, 0.0065 * s]
    _bm_add_swept_tube(bm_rim, brow_arch, brow_rads, segs=6, cap_ends=True)

    # Side cheek guard & contoured chinstrap framing his chiseled square jaw
    for sign in (-1.0, 1.0):
        strap_pts = [
            head.point(0.42, sign * 0.062 * s, 0.022 * s),
            head.point(0.28, sign * 0.058 * s, 0.036 * s),
            head.point(0.16, sign * 0.046 * s, 0.046 * s),
            head.point(0.08, sign * 0.028 * s, 0.040 * s),
        ]
        _bm_add_swept_tube(bm_rim, strap_pts, [0.0075 * s, 0.0070 * s, 0.0065 * s, 0.0055 * s], segs=6)
    objs.append(_finalize_bmesh("CapHelmetRim", bm_rim, mat_cowl_blue, smooth=True))

    # 2. Raised Sculpted Pure-White Forehead "A" Emblem (3 crisp surface-projected solid bars!)
    bm_a = bmesh.new()

    def _proj_head(rx_s, t_val, lift_s=0.0065):
        ro = head.point(t_val, rx_s * s, 0.16 * s)
        tgt = head.point(t_val, 0.0, -0.01 * s)
        ps, ns = _project_to_statue(statue_obj, ro, (tgt - ro).normalized(), normal_offset=0.0)
        return ps + ns * (lift_s * s), ns

    def _add_bar_on_forehead(p_uv0, p_uv1, half_w_s):
        p0, n0 = _proj_head(p_uv0[0], p_uv0[1], 0.0068)
        p1, n1 = _proj_head(p_uv1[0], p_uv1[1], 0.0068)
        pm, nm = _proj_head((p_uv0[0] + p_uv1[0]) * 0.5, (p_uv0[1] + p_uv1[1]) * 0.5, 0.0072)
        seg_dir = (p1 - p0).normalized()
        avg_n = (n0 + nm + n1).normalized()
        side = avg_n.cross(seg_dir).normalized() * (half_w_s * s)
        back = -avg_n * (0.0095 * s)
        # 3 stations along curved forehead so the "A" conforms seamlessly!
        pts_c = [p0, pm, p1]
        rings = []
        for pc in pts_c:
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

    # Bold comic-book "A": Left slanted leg, Right slanted leg, crisp horizontal crossbar!
    _add_bar_on_forehead((-0.022, 0.625), (-0.001, 0.845), 0.0056)
    _add_bar_on_forehead(( 0.022, 0.625), ( 0.001, 0.845), 0.0056)
    _add_bar_on_forehead((-0.015, 0.705), ( 0.015, 0.705), 0.0046)
    objs.append(_finalize_bmesh("CapForeheadA", bm_a, mat_white, smooth=False))

    # 3. Twin Sculpted Pure-White Mini Side-Wings on Left & Right Temples!
    bm_wings = bmesh.new()
    up_dir = head.basis @ Vector((0.0, 0.0, 1.0))

    for sign in (-1.0, 1.0):
        # Small circular sculpted wing mount boss at temple
        boss_pos = head.point(0.62, sign * 0.068 * s, 0.012 * s)
        ret = bmesh.ops.create_uvsphere(bm_wings, u_segments=8, v_segments=6, radius=1.0)
        xf = Matrix.Translation(boss_pos) @ head.basis.to_4x4() @ Matrix.Diagonal((0.010 * s, 0.013 * s, 0.016 * s, 1.0))
        bmesh.ops.transform(bm_wings, matrix=xf, verts=ret["verts"])

        # 3 overlapping crisp swept-back feathered white airfoil blades per temple wing!
        out_dir = (head.basis @ Vector((sign, 0.14, 0.06))).normalized()
        feather_specs = [
            # (t_root, fy_root, rx_tip, fy_tip, t_tip, bow, width)
            (0.67,  0.014, 0.104, -0.056, 0.90, 0.012, 0.020),  # Top primary swept feather
            (0.62,  0.008, 0.102, -0.060, 0.76, 0.011, 0.018),  # Mid feather
            (0.57,  0.002, 0.094, -0.052, 0.62, 0.009, 0.015),  # Lower feather
        ]
        for tr, fyr, rxt, fyt, tt, bow, fw in feather_specs:
            v0 = head.point(tr, sign * 0.066 * s, fyr * s)
            v1 = head.point(tt, sign * rxt * s, fyt * s)
            span = (v1 - v0).normalized()
            edge_dir = span.cross(out_dir).normalized()
            if edge_dir.dot(up_dir) < 0.0:
                edge_dir = -edge_dir

            stations = [
                (0.00, 0.55, 0.0048),
                (0.35, 1.00, 0.0056),
                (0.75, 0.78, 0.0040),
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


def _build_cap_utility_belt(abd, s, b, mat_leather, mat_leather_dark, mat_silver):
    """Sculpt Captain America's dark-brown tactical utility belt, 6 beveled ammo pouches & silver buckle."""
    objs = []

    # 1. Contoured heavy leather waist strap
    objs.append(_add_curved_belt(
        "CapUtilityBelt", abd, 0.10,
        0.128 * b * s, 0.102 * s, 0.052 * s, 0.015 * s,
        mat_leather, segs=22,
    ))

    # 2. Gleaming Metallic Silver Center Buckle (outer frame + inner pin!)
    buckle_pos = abd.point(0.10, 0.0, 0.109 * s)
    objs.append(add_faceted_box(
        "CapBeltBuckle", buckle_pos, (0.056 * s, 0.018 * s, 0.050 * s),
        abd.basis, mat_silver, bevel=0.004 * s, smooth=False,
    ))
    objs.append(add_faceted_box(
        "CapBeltBuckleCore", abd.point(0.10, 0.0, 0.114 * s),
        (0.032 * s, 0.014 * s, 0.030 * s),
        abd.basis, mat_leather_dark, bevel=0.002 * s, smooth=False,
    ))

    # 3. 6 Sculpted Tactical Ammo Pouches with overhanging flaps & metallic silver snap studs!
    pouch_angles_deg = [-42.0, 42.0, -90.0, 90.0, -142.0, 142.0]
    for pi, deg in enumerate(pouch_angles_deg):
        ang = math.radians(deg)
        sa, ca = math.sin(ang), math.cos(ang)
        rx_p = sa * (0.136 * b * s)
        fy_p = ca * (0.108 * s)
        p_pos = abd.point(0.09, rx_p, fy_p)
        out_dir = (abd.basis @ Vector((sa, -ca, 0.0))).normalized()
        up_ax = (abd.basis @ Vector((0.0, 0.0, 1.0))).normalized()
        right_ax = up_ax.cross(out_dir).normalized()
        p_basis = Matrix((right_ax, -out_dir, up_ax)).transposed()

        # Pouch body
        objs.append(add_faceted_box(
            f"CapBeltPouch_{pi}", p_pos, (0.044 * s, 0.032 * s, 0.058 * s),
            p_basis, mat_leather, bevel=0.005 * s, smooth=False,
        ))
        # Overhanging folded leather flap on top front of pouch
        flap_pos = p_pos + up_ax * (0.018 * s) + out_dir * (0.006 * s)
        objs.append(add_faceted_box(
            f"CapBeltPouchFlap_{pi}", flap_pos, (0.046 * s, 0.026 * s, 0.022 * s),
            p_basis, mat_leather_dark, bevel=0.003 * s, smooth=False,
        ))
        # Gleaming metallic silver snap button
        snap_pos = p_pos + up_ax * (0.008 * s) + out_dir * (0.019 * s)
        snap_basis = _basis_from_z(out_dir, up_ax)
        objs.append(add_faceted_cylinder(
            f"CapBeltPouchSnap_{pi}", snap_pos, 0.0058 * s, 0.0050 * s, 0.006 * s,
            snap_basis, mat_silver, segs=8, bevel=0.0, smooth=True,
        ))

    return objs


def _build_vibranium_shield_and_shockwave(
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
    mat_kinetic_core,
):
    """
    Build Captain America's iconic circular domed metallic Vibranium Shield mounted cleanly on
    his left forearm (`farm_L`), PLUS a sweeping Hero-Tabletop translucent cyan-white kinetic
    ricochet shockwave arc (`mobile_mat_type=4`) flaring off its leading rim!

    Each concentric ring & raised 5-point star is its own beveled metallic shell (`mobile_mat_type=1`)
    for razor-sharp color boundaries and authentic specular gleam on both desktop & mobile.
    """
    objs = []

    # Shield placement: strapped to the outer-forward face of left forearm, angled ~29 deg forward-left
    # so BOTH the full concentric shield face AND Cap's chest star/stripes shine cleanly from the front!
    sh_norm = Vector((-0.48, -0.86, 0.15)).normalized()
    sh_u = Vector((0.0, 0.0, 1.0)).cross(sh_norm).normalized()
    # Flip sh_u so +u points to viewer's right along shield plane, +v points UP (+Z)!
    sh_v = sh_norm.cross(sh_u).normalized()
    if sh_v.z < 0.0:
        sh_u = -sh_u
        sh_v = -sh_v

    anchor_arm = farm_L.point(0.62, 0.0, 0.0)
    sh_center = anchor_arm + sh_norm * (0.032 * s) + sh_u * (-0.014 * s)

    R = 0.246 * s
    dome_depth = 0.044 * s

    def _dome_pt(r_frac, ang, z_extra=0.0):
        rad = r_frac * R
        # Smooth spherical dish curvature: peak at center (r=0), drops dome_depth at rim (r=1)
        z_dome = dome_depth * (1.0 - (r_frac * r_frac)) + z_extra
        return sh_center + sh_u * (math.cos(ang) * rad) + sh_v * (math.sin(ang) * rad) + sh_norm * z_dome

    def _make_concentric_ring(name, r0, r1, mat, segs=28, z_lift=0.0, thick=0.014 * s):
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
        # Back side faces (reversed winding)
        for ri in range(len(rings_b) - 1):
            ra, rb = rings_b[ri], rings_b[ri + 1]
            for i in range(segs):
                ni = (i + 1) % segs
                bm.faces.new((ra[i], rb[i], rb[ni], ra[ni]))

        # Outer & inner rim walls
        for i in range(segs):
            ni = (i + 1) % segs
            bm.faces.new((rings_f[-1][i], rings_f[-1][ni], rings_b[-1][ni], rings_b[-1][i]))
            if r0 > 0.01:
                bm.faces.new((rings_f[0][ni], rings_f[0][i], rings_b[0][i], rings_b[0][ni]))

        # Center cap for inner royal-blue field
        if r0 <= 0.01:
            vf_c = bm.verts.new(_dome_pt(0.0, 0.0, z_lift))
            vb_c = bm.verts.new(_dome_pt(0.0, 0.0, z_lift - thick))
            for i in range(segs):
                ni = (i + 1) % segs
                bm.faces.new((vf_c, rings_f[0][i], rings_f[0][ni]))
                bm.faces.new((vb_c, rings_b[0][ni], rings_b[0][i]))

        return _finalize_bmesh(name, bm, mat, smooth=True)

    # 1. Four Crisp Concentric Vibranium Metallic Rings (Outer Red, White, Inner Red, Royal Blue Field!)
    objs.append(_make_concentric_ring("CapShieldRing_OuterRed", 0.775, 1.000, mat_red,   segs=30, z_lift=0.0010 * s, thick=0.015 * s))
    objs.append(_make_concentric_ring("CapShieldRing_White",    0.575, 0.778, mat_white, segs=28, z_lift=0.0016 * s, thick=0.014 * s))
    objs.append(_make_concentric_ring("CapShieldRing_InnerRed", 0.375, 0.578, mat_red,   segs=26, z_lift=0.0020 * s, thick=0.014 * s))
    objs.append(_make_concentric_ring("CapShieldField_Blue",    0.000, 0.379, mat_blue,  segs=24, z_lift=0.0024 * s, thick=0.014 * s))

    # 2. Raised Gleaming Metallic Silver 5-Point Star right in the center of the Royal Blue Field!
    bm_star = bmesh.new()
    star_pts = _star_outline_2d(0.355, 0.140)
    # Build faceted pyramidal raised silver star conforming cleanly to the spherical blue dome
    v_apex = bm_star.verts.new(_dome_pt(0.0, 0.0, 0.0135 * s))
    v_back_c = bm_star.verts.new(_dome_pt(0.0, 0.0, 0.0005 * s))
    f_star = []
    b_star = []
    for ux, uy in star_pts:
        rf = math.hypot(ux, uy)
        ang = math.atan2(uy, ux)
        f_star.append(bm_star.verts.new(_dome_pt(rf, ang, 0.0075 * s)))
        b_star.append(bm_star.verts.new(_dome_pt(rf, ang, 0.0010 * s)))
    for i in range(10):
        ni = (i + 1) % 10
        bm_star.faces.new((v_apex, f_star[i], f_star[ni]))
        bm_star.faces.new((v_back_c, b_star[ni], b_star[i]))
        bm_star.faces.new((f_star[i], b_star[i], b_star[ni], f_star[ni]))
    objs.append(_finalize_bmesh("CapShieldCenterStar", bm_star, mat_silver, smooth=False))

    # 3. Brushed Steel Concave Rear Backing + Twin Dark-Brown Leather Forearm Straps
    objs.append(_make_concentric_ring("CapShieldSteelBack", 0.000, 0.945, mat_steel_back, segs=22, z_lift=-0.0125 * s, thick=0.006 * s))

    bm_straps = bmesh.new()
    for t_strap, r_loop in [(0.38, 0.044 * s), (0.82, 0.038 * s)]:
        p_arm = farm_L.point(t_strap, 0.0, 0.0)
        arm_dir = farm_L.vec.normalized()
        ax_a = (sh_norm - arm_dir * sh_norm.dot(arm_dir)).normalized()
        ax_b = arm_dir.cross(ax_a).normalized()
        loop_pts = []
        for k in range(10):
            a = 2.0 * math.pi * k / 10
            # Stretch slightly toward shield inner back so strap anchors solidly into steel backing
            ca, sa = math.cos(a), math.sin(a)
            rad_a = r_loop * (1.70 if ca > 0.0 else 0.95)
            loop_pts.append(p_arm + ax_a * (ca * rad_a) + ax_b * (sa * r_loop))
        _bm_add_swept_tube(bm_straps, loop_pts, 0.0072 * s, segs=6, closed=True)
    objs.append(_finalize_bmesh("CapShieldLeatherStraps", bm_straps, mat_leather, smooth=True))

    # 4. Signature Translucent Cyan-White Kinetic Ricochet Shockwave Arc (`mobile_mat_type=4`, alpha=0.58)!
    # Sweeping crescent blast wave flaring off the outer-upper-forward rim of the Vibranium Shield!
    bm_arc = bmesh.new()
    n_arc = 15
    n_rad = 4
    arc_grid = []
    # Span outer-left & upper-forward leading rim (ang from ~25 deg through 150 deg to 215 deg in shield UV!)
    a_start = math.radians(32.0)
    a_end = math.radians(222.0)
    for ir in range(n_rad):
        v = ir / (n_rad - 1)  # 0 = hugs shield rim -> 1 = flared sweeping outer shockwave crest
        row = []
        for ia in range(n_arc):
            u = ia / (n_arc - 1)
            ang = a_start + (a_end - a_start) * u
            taper = math.sin(u * math.pi) ** 0.72
            # Flare dramatically outward from shield rim (1.02R -> 1.48R) and sweep slightly backward along wind!
            r_cur = 1.005 + (0.04 + 0.44 * taper) * v
            z_sweep = -0.025 * (v ** 1.2) + 0.045 * taper * math.sin(v * math.pi * 0.75)
            ripple = 0.012 * s * math.sin(u * math.pi * 4.0) * v
            p = _dome_pt(r_cur, ang, z_sweep * s + ripple)
            row.append(bm_arc.verts.new(p))
        arc_grid.append(row)
    _bm_add_quad_grid(bm_arc, arc_grid, closed_u=False)
    objs.append(_finalize_bmesh("CapKineticShockwaveArc", bm_arc, mat_kinetic_arc, smooth=True, solidify=0.009 * s))

    # 3 Sleek Kinetic Ricochet Energy Streaks arcing off the deflection impact rim!
    bm_streaks = bmesh.new()
    streak_specs = [
        # (ang_deg, sweep_deg, r_start, r_end, z_flare, rad_base)
        (118.0, -58.0, 1.02, 1.56,  0.048, 0.0115),
        (142.0,  62.0, 1.03, 1.60,  0.032, 0.0105),
        ( 86.0, -44.0, 1.04, 1.44, -0.015, 0.0090),
    ]
    for a0_d, sw_d, rs, re, zf, rb in streak_specs:
        pts = []
        rads = []
        for k in range(7):
            t = k / 6.0
            ang = math.radians(a0_d + sw_d * t)
            rr = rs + (re - rs) * (t ** 0.85)
            zz = (zf * math.sin(t * math.pi * 0.85) - 0.035 * (t ** 1.4)) * s
            pts.append(_dome_pt(rr, ang, zz))
            rads.append(rb * s * (1.0 - 0.84 * (t ** 1.3)) + 0.0018 * s)
        _bm_add_swept_tube(bm_streaks, pts, rads, segs=6, cap_ends=True)
    objs.append(_finalize_bmesh("CapKineticRicochetStreaks", bm_streaks, mat_kinetic_arc, smooth=True))

    # Crisp Emissive Cyan-White Ricochet Impact Spark Starburst right at the deflection point!
    impact_pt = _dome_pt(1.03, math.radians(126.0), 0.010 * s)
    bm_spark = bmesh.new()
    ret = bmesh.ops.create_icosphere(bm_spark, subdivisions=1, radius=0.022 * s)
    bmesh.ops.transform(bm_spark, matrix=Matrix.Translation(impact_pt), verts=ret["verts"])
    objs.append(_finalize_bmesh("CapKineticImpactCore", bm_spark, mat_kinetic_core, smooth=True))

    return objs


def _build_cap_cobblestone_brick_plinth(foot_L, foot_R, s, mat_cobble, mat_brick):
    """
    Build a compact cracked cobblestone & shattered brick Hero-Tabletop diorama plinth
    strictly within footprint radius <= 0.34, flat underside ready for Z = 0.0,
    solidly cradling BOTH lunging Captain America boots!
    """
    objs = []
    sole_L = min(foot_L.start.z, foot_L.end.z) - 0.026 * s
    sole_R = min(foot_R.start.z, foot_R.end.z) - 0.026 * s
    base_z = min(sole_L, sole_R) - 0.072

    # 1. Stepped Cracked Mortar & Cobblestone Roadbed Foundation (max XY radius <= 0.335!)
    slab_h_main = max(0.058, sole_R - base_z + 0.012)
    slab_h_front = max(0.068, sole_L - base_z + 0.014)

    # Rounded octagonal-beveled street rubble core keeping all corners inside r <= 0.335!
    foundation = add_faceted_cylinder(
        "CapPlinthCore",
        (0.01, -0.01, base_z + slab_h_main * 0.5),
        0.322, 0.305, slab_h_main,
        None, mat_cobble, segs=14, bevel=0.008, smooth=False,
    )
    objs.append(foundation)

    # Slightly raised cracked street curb under forward-lunging left boot (strictly inside r <= 0.34!)
    curb_L = add_faceted_box(
        "CapPlinthCurbL",
        (foot_L.mid.x * 0.84, foot_L.mid.y * 0.84, base_z + slab_h_front * 0.5),
        (0.20, 0.18, slab_h_front),
        rot_deg(2, -2, 12), mat_cobble, bevel=0.007, smooth=False,
    )
    objs.append(curb_L)

    # 2. 12 Individual Sculpted Beveled Cobblestone Pavers embedded tightly across the top surface!
    # Every stone center + half-size stays strictly inside radius <= 0.335!
    cobble_specs = [
        # (x, y, z_off, sx, sy, sz, rot_deg_xyz)
        (-0.18, -0.14, 0.012, 0.095, 0.078, 0.028, ( 3, -4, 14)),
        (-0.07, -0.21, 0.010, 0.092, 0.074, 0.028, (-2,  3, -8)),
        ( 0.06, -0.20, 0.006, 0.098, 0.078, 0.026, ( 5,  4, 10)),
        ( 0.18, -0.13, 0.004, 0.088, 0.076, 0.026, ( 4,  8,-18)),
        (-0.22, -0.01, 0.010, 0.086, 0.082, 0.028, (-4, -6, 22)),
        (-0.04, -0.05, 0.008, 0.102, 0.088, 0.026, ( 2, -2,  6)),
        ( 0.12, -0.02, 0.004, 0.096, 0.082, 0.026, (-3,  4,-12)),
        ( 0.22,  0.04, 0.006, 0.082, 0.078, 0.028, ( 6, -5, 16)),
        (-0.17,  0.14, 0.008, 0.094, 0.080, 0.028, (-6,  4,-14)),
        (-0.02,  0.17, 0.006, 0.096, 0.076, 0.026, (-4, -3,  8)),
        ( 0.14,  0.16, 0.010, 0.092, 0.082, 0.028, (-3,  5,-10)),
        ( 0.02,  0.25, 0.004, 0.088, 0.068, 0.024, (-8,  2,  4)),
    ]
    top_ref_z = base_z + slab_h_main
    for ci, (cx, cy, dz, sx, sy, sz, cr) in enumerate(cobble_specs):
        objs.append(add_faceted_box(
            f"CapCobblestone_{ci}",
            (cx, cy, top_ref_z + dz),
            (sx, sy, sz), rot_deg(*cr), mat_cobble, bevel=0.005, smooth=False,
        ))

    # Paint all cobblestones & foundation with weathered European/NYC street stone wash
    for co in objs:
        _paint_solid_cavity(co, "#4c5360", cavity_strength=0.58, rim_hex="#7c8594")

    # 3. 7 Shattered Weathered Red-Terracotta Bricks scattered & upturned along cracked masonry edge!
    brick_objs = []
    brick_specs = [
        # (x, y, z_off, sx, sy, sz, rot_deg_xyz)
        ( 0.21, -0.17, 0.024, 0.092, 0.048, 0.032, ( 18,  22, -32)),
        (-0.23,  0.12, 0.026, 0.088, 0.046, 0.030, (-22, -16,  38)),
        ( 0.14, -0.24, 0.018, 0.076, 0.044, 0.028, ( 12,  -8,  18)),
        (-0.18, -0.22, 0.022, 0.068, 0.044, 0.028, ( 24, -18, -24)),
        ( 0.24,  0.11, 0.020, 0.074, 0.046, 0.030, (-14,  24,  44)),
        (-0.08,  0.24, 0.022, 0.084, 0.046, 0.028, (-20,  10, -16)),
        ( 0.02, -0.13, 0.016, 0.056, 0.042, 0.024, (  8, -14,  52)),
    ]
    for bi, (bx, by, dz, sx, sy, sz, br) in enumerate(brick_specs):
        bo = add_faceted_box(
            f"CapShatteredBrick_{bi}",
            (bx, by, top_ref_z + dz),
            (sx, sy, sz), rot_deg(*br), mat_brick, bevel=0.004, smooth=False,
        )
        _paint_solid_cavity(bo, "#913b2c", cavity_strength=0.55, rim_hex="#c25e48")
        brick_objs.append(bo)

    objs.extend(brick_objs)
    return objs


def build_hero_captain_america(models_dir, mobile_dir):
    """
    Build & dual-export CAPTAIN AMERICA (First Avenger) — WizKids Hero-Tabletop collectible sculpt:
      - 8.1-head athletic super-soldier charging lunge over cracked cobblestone & shattered brick plinth
      - Left arm extended forward-left bracing his circular metallic Vibranium Shield in a defensive-strike arc
      - Right crimson gauntlet fist cocked fiercely back ready to smash; heroic torso twist
      - Royal cobalt-blue upper chest with raised 3D white 5-point chest star + crisp red-and-white vertical torso stripes
      - Dark-brown tactical utility belt with 6 beveled leather pouches & metallic silver buckle
      - Flared crimson buccaneer gauntlet cuffs & folded-cuff crimson boots
      - Cobalt-blue cowl helmet with chiseled flesh jaw/chin, raised white forehead "A" & twin white temple wings
      - Iconic multi-ring metallic Vibranium Shield + translucent cyan-white kinetic ricochet shockwave arc!
    """
    clear_scene()
    all_objs = []

    s = 1.03
    b = 1.08
    pose = {
        "pelvis_offset": (0.00, 0.03, -0.05),
        "pelvis_rot": (7, -3, 18),
        "spine_rot": (5, 2, -10),
        "chest_rot": (4, 2, -18),
        "neck_rot": (-8, 0, 6),
        "head_rot": (-6, -2, 6),
        # Dynamic heroic charging lunge centered tightly inside plinth r <= 0.34!
        "hip_L": (-38, 6, -8),
        "knee_L": 44,
        "ankle_L": (-12, 0, 0),
        "hip_R": (-6, -6, 6),
        "knee_R": 24,
        "ankle_R": (-20, 0, 0),
        # Left arm extended forward-left in defensive-strike arc wielding Vibranium Shield!
        "shoulder_L": (-70, 32, -20),
        "elbow_L": 54,
        "elbow_twist_L": 22,
        # Right fist cocked powerfully back & outward ready to launch a devastating punch!
        "shoulder_R": (22, -48, 46),
        "elbow_R": 106,
        "elbow_twist_R": -18,
    }
    skel = HeroSkeleton(scale=s, bulk=b, pose=pose)

    # PBR Materials (Desktop Principled BSDF + WebGL2 Mobile Material Type Hints)
    mat_body = make_pbr_mat(
        "CapStatueBody", color_hex="#16449c", metallic=0.10, roughness=0.40,
        coat=0.22, coat_roughness=0.24, use_vertex_color=True, mobile_mat_type=0,
    )
    mat_cowl_blue = make_pbr_mat(
        "CapCowlBlue", color_hex="#16449c", metallic=0.14, roughness=0.34,
        coat=0.32, mobile_mat_type=0,
    )
    mat_crimson = make_pbr_mat(
        "CapCrimsonLeather", color_hex="#c61924", metallic=0.08, roughness=0.36,
        coat=0.28, mobile_mat_type=0,
    )
    mat_white = make_pbr_mat(
        "CapPureWhite", color_hex="#f4f7fb", metallic=0.06, roughness=0.28,
        coat=0.34, mobile_mat_type=0,
    )
    mat_leather = make_pbr_mat(
        "CapTacticalBrown", color_hex="#4d2a16", metallic=0.04, roughness=0.62,
        coat=0.10, mobile_mat_type=0,
    )
    mat_leather_dark = make_pbr_mat(
        "CapTacticalBrownDark", color_hex="#321a0d", metallic=0.04, roughness=0.68,
        mobile_mat_type=0,
    )
    mat_silver = make_pbr_mat(
        "CapMetallicSilver", color_hex="#e6eef8", metallic=0.94, roughness=0.14,
        coat=0.48, coat_roughness=0.10, mobile_mat_type=1,
    )
    mat_shield_red = make_pbr_mat(
        "CapShieldRed", color_hex="#c81622", metallic=0.86, roughness=0.18,
        coat=0.52, coat_roughness=0.12, mobile_mat_type=1,
    )
    mat_shield_white = make_pbr_mat(
        "CapShieldWhite", color_hex="#edf3fa", metallic=0.82, roughness=0.16,
        coat=0.56, coat_roughness=0.10, mobile_mat_type=1,
    )
    mat_shield_blue = make_pbr_mat(
        "CapShieldBlue", color_hex="#13429c", metallic=0.86, roughness=0.18,
        coat=0.52, coat_roughness=0.12, mobile_mat_type=1,
    )
    mat_steel_back = make_pbr_mat(
        "CapShieldSteelBack", color_hex="#64748b", metallic=0.88, roughness=0.30,
        mobile_mat_type=1,
    )
    mat_kinetic_arc = make_pbr_mat(
        "CapKineticShockwave", color_hex="#7ee8ff", metallic=0.02, roughness=0.12,
        coat=0.68, emission_hex="#4fd6ff", emission_strength=2.5, alpha=0.58,
        mobile_mat_type=4,
    )
    mat_kinetic_core = make_pbr_mat(
        "CapKineticCore", color_hex="#ebfcff", metallic=0.0, roughness=0.08,
        emission_hex="#8cf0ff", emission_strength=5.2, mobile_mat_type=3,
    )
    mat_cobble = make_pbr_mat(
        "CapCobblestone", color_hex="#4c5360", metallic=0.04, roughness=0.86,
        use_vertex_color=True, mobile_mat_type=0,
    )
    mat_brick = make_pbr_mat(
        "CapShatteredBrick", color_hex="#913b2c", metallic=0.02, roughness=0.82,
        use_vertex_color=True, mobile_mat_type=0,
    )

    # 1. Seamless Striated Voxel-Remeshed Super-Soldier Statue
    statue = build_anatomical_statue(
        "CapBodySculpt",
        skel,
        cfg={
            "musculature": 1.18,
            "lean": 0.96,
            "include_head": True,
            "include_boots": True,
            "voxel_size": 0.0066,
            "smooth_iters": 6,
            "decimate_ratio": 0.30,
            "hands": {"L": "fist", "R": "fist"},
        },
        mat=mat_body,
    )
    all_objs.append(statue)

    # 2. High-Contrast Comic-Book Tampo Vertex Painting + Crevice Wash!
    COBALT = hex_to_srgb("#16449c")
    COBALT_HI = hex_to_srgb("#255fc4")
    COBALT_DARK = hex_to_srgb("#0d2861")
    CRIMSON = hex_to_srgb("#c81824")
    CRIMSON_DARK = hex_to_srgb("#6e0d15")
    STRIPE_WHITE = hex_to_srgb("#f4f7fb")
    STAR_WHITE = (1.10, 1.12, 1.16)
    BELT_BROWN = hex_to_srgb("#4a2815")
    SKIN = hex_to_srgb("#e3ad84")
    SKIN_SHADOW = hex_to_srgb("#c48b64")
    LIPS = hex_to_srgb("#b5745e")
    EYE_WHITE = hex_to_srgb("#f4f8ff")
    EYE_BLUE = hex_to_srgb("#2474e0")
    SOLE_DARK = hex_to_srgb("#291015")

    chest = skel.b("chest")
    abd = skel.b("abdomen")
    head = skel.b("head")

    def _cap_vertical_stripe(rx_val, fy_val):
        """Crisp 10-band alternating comic crimson & pure-white vertical torso stripes."""
        ang = math.atan2(rx_val, fy_val)  # 0 at dead center front
        band_w = 2.0 * math.pi / 10.0
        idx = int(math.floor((ang + band_w * 0.5) / band_w))
        return CRIMSON if (idx % 2 == 0) else STRIPE_WHITE

    def paint_cap(wpos, wnorm):
        bname, bt, _ = skel.closest_bone(wpos)
        tc, rxc, fyc = chest.world_to_local(wpos)
        ta, rxa, fya = abd.world_to_local(wpos)

        # Cobalt-Blue Cowl Helmet + Exposed Eyes + Chiseled Flesh Jaw/Mouth/Chin!
        if bname == "head":
            th, rxh, fyh = head.world_to_local(wpos)
            # Exposed chiseled lower face (mouth, lower nose, strong square chin!)
            if fyh > 0.022 * s and th < 0.37 and abs(rxh) < 0.048 * s:
                if 0.18 < th < 0.24 and abs(rxh) < 0.020 * s and fyh > 0.052 * s:
                    return LIPS
                return SKIN
            # Sculpted eye openings revealing fierce heroic blue eyes!
            if fyh > 0.046 * s and 0.42 < th < 0.525 and 0.014 * s < abs(rxh) < 0.042 * s:
                if 0.44 < th < 0.50 and 0.018 * s < abs(rxh) < 0.034 * s:
                    if 0.022 * s < abs(rxh) < 0.030 * s and 0.45 < th < 0.495:
                        return EYE_BLUE
                    return EYE_WHITE
                return SKIN_SHADOW
            # Subtle forehead "A" white backing under 3D letter
            if fyh > 0.050 * s and 0.63 < th < 0.84 and abs(rxh) < 0.018 * s:
                return COBALT_HI
            return COBALT

        if bname == "neck":
            return COBALT_DARK if wnorm.z < -0.25 else COBALT

        # Royal Cobalt-Blue Scale-Mail Upper Chest + Crisp White Chest/Back Star + Red/White Lower Stripes!
        if bname == "chest":
            if tc >= 0.36:
                # Crisp white 5-point chest star backing (and matching upper-back star!)
                star_y = (tc - 0.67) * (0.255 * s)
                if abs(fyc) > 0.035 * s and _in_five_point_star_2d(rxc, star_y, 0.070 * s, 0.0275 * s):
                    return STAR_WHITE
                # Subtle classic Cap chainmail scale shimmer across upper chest & traps
                scale_shimmer = 0.5 + 0.5 * math.sin(tc * 34.0) * math.cos(rxc * 55.0)
                if tc < 0.39:
                    return COBALT_DARK
                return lerp_rgb(COBALT, COBALT_HI, scale_shimmer * 0.26)
            return _cap_vertical_stripe(rxc, fyc)

        # Crisp Red-and-White Vertical Torso Stripes above the Tactical Utility Belt!
        if bname == "abdomen":
            if ta <= 0.22:
                return BELT_BROWN
            return _cap_vertical_stripe(rxa, fya)

        if bname == "pelvis":
            return COBALT

        # Royal Cobalt-Blue Sleeves -> Vibrant Crimson Buccaneers Gauntlets & Gloves
        if bname in ("uarm_L", "uarm_R"):
            scale_shimmer = 0.5 + 0.5 * math.sin(bt * 24.0)
            return lerp_rgb(COBALT, COBALT_HI, scale_shimmer * 0.20)

        if bname in ("farm_L", "farm_R"):
            tf, _, _ = skel.b(bname).world_to_local(wpos)
            return CRIMSON if tf >= 0.42 else COBALT

        if bname in ("hand_L", "hand_R"):
            return CRIMSON_DARK if bt < 0.08 else CRIMSON

        # Cobalt-Blue Athletic Thighs
        if bname in ("thigh_L", "thigh_R"):
            return COBALT

        # Folded-Cuff Crimson Buccaneer Boots
        if bname in ("shin_L", "shin_R"):
            ts, _, _ = skel.b(bname).world_to_local(wpos)
            return CRIMSON if ts >= 0.28 else COBALT

        if bname in ("foot_L", "foot_R"):
            return SOLE_DARK if wnorm.z < -0.50 else CRIMSON

        return COBALT

    paint_statue_vertex_colors(statue, paint_cap, cavity_strength=0.46)

    # 3. Raised Sculpted White 5-Point Chest Star!
    all_objs.append(_build_cap_chest_star(statue, chest, s, mat_white))

    # 4. Sculpted Blue Cowl Trim + Raised White Forehead "A" + Twin White Temple Side-Wings!
    all_objs.extend(_build_cap_helmet_emblems_and_wings(statue, head, s, mat_cowl_blue, mat_white))

    # 5. Dark-Brown Tactical Utility Belt + 6 Sculpted Leather Pouches + Metallic Silver Buckle!
    all_objs.extend(_build_cap_utility_belt(abd, s, b, mat_leather, mat_leather_dark, mat_silver))

    # 6. Flared Crimson Buccaneer Gauntlet Cuffs & Folded-Cuff Crimson Boots!
    for side in ("L", "R"):
        fa = skel.b(f"farm_{side}")
        all_objs.append(_add_buccaneer_cuff(
            f"CapGauntletCuff_{side}", fa, 0.36, 0.58,
            0.052 * b * s, 0.050 * s, 0.039 * b * s, 0.038 * s,
            mat_crimson, segs=14, flare_mult=1.24, v_dip=-0.04, thickness=0.010 * s,
        ))
        sh = skel.b(f"shin_{side}")
        all_objs.append(_add_buccaneer_cuff(
            f"CapBootCuff_{side}", sh, 0.20, 0.44,
            0.062 * b * s, 0.066 * s, 0.050 * b * s, 0.054 * s,
            mat_crimson, segs=16, flare_mult=1.25, v_dip=0.08, thickness=0.011 * s,
        ))

    # 7. Iconic Circular Multi-Ring Metallic Vibranium Shield + Translucent Cyan-White Shockwave Arc!
    all_objs.extend(_build_vibranium_shield_and_shockwave(
        skel.b("farm_L"), skel.b("hand_L"), s,
        mat_shield_red, mat_shield_white, mat_shield_blue, mat_silver,
        mat_steel_back, mat_leather, mat_kinetic_arc, mat_kinetic_core,
    ))

    # 8. Cracked Cobblestone & Shattered Brick Diorama Plinth (Z = 0.0, footprint radius <= 0.34)!
    all_objs.extend(_build_cap_cobblestone_brick_plinth(
        skel.b("foot_L"), skel.b("foot_R"), s, mat_cobble, mat_brick,
    ))

    ground_scene_objects(all_objs, target_min_z=0.0)
    export_hero_dual("hero_captain_america", all_objs, models_dir, mobile_dir, mobile_target_tris=3300)


# ---------------------------------------------------------------------------
# HERO 2: THE INCREDIBLE HULK — COLOSSAL GAMMA POWERHOUSE
# ---------------------------------------------------------------------------

def _build_hulk_colossal_statue(name, skel, mat):
    """
    Pack 70+ hyper-muscular colossal gamma powerhouse clay volumes along the posed HeroSkeleton
    (scale ~ 1.33, bulk ~ 1.44), including towering hunched gorilla traps, oversized barrel pecs,
    deep-cut 6-pack abs, gigantic Hulk Smash boulder fists, tree-trunk quads/calves, massive bare
    stomping feet with 5 sculpted toes each, and a furious roaring brow/jaw head — then fuse into
    ONE SEAMLESS COMIC-BOOK STATUE via Blender Voxel Remesh + Smooth + Decimate!
    """
    s = skel.scale
    b = skel.bulk
    musc = 1.48
    lean = 1.18

    bm = bmesh.new()
    chest = skel.b("chest")
    abd = skel.b("abdomen")
    pelv = skel.b("pelvis")
    neck = skel.b("neck")
    head = skel.b("head")

    # 1. COLOSSAL BARREL TORSO — Monster Ribcage, Huge Pecs, Towering Traps, Sweeping Lats, 6-Pack Abs!
    _bm_add_ellipsoid(bm, chest.point(0.54, 0.0, -0.010 * s), (0.155 * b * s, 0.118 * lean * s, 0.156 * s), chest.basis)

    for sign in (-1.0, 1.0):
        # Colossal sweeping Latissimus Dorsi V-taper wings
        _bm_add_capsule(
            bm,
            abd.point(0.38, sign * 0.092 * b * s, -0.025 * s),
            chest.point(0.82, sign * 0.175 * b * s, -0.032 * s),
            0.052 * b * s, 0.078 * b * musc * s,
        )
        # Massive double-thickness striated Pectoral muscle slabs!
        _bm_add_ellipsoid(
            bm,
            chest.point(0.68, sign * 0.082 * b * s, 0.084 * lean * s),
            (0.088 * b * musc * s, 0.066 * lean * musc * s, 0.074 * s),
            chest.basis @ rot_deg(-10, 0, sign * 15),
        )
        # Upper clavicular pectoral swell
        _bm_add_capsule(
            bm,
            chest.point(0.92, sign * 0.024 * s, 0.064 * s),
            chest.point(0.86, sign * 0.180 * b * s, 0.026 * s),
            0.032 * s, 0.036 * s,
        )
        # TOWERING HUNCHED GAMMA TRAPEZIUS MOUNTAINS rising high behind bull-neck!
        _bm_add_capsule(
            bm,
            neck.point(0.92, sign * 0.036 * b * s, -0.026 * s),
            chest.point(0.90, sign * 0.178 * b * s, -0.018 * s),
            0.052 * b * musc * s, 0.062 * b * musc * s,
        )
        _bm_add_ellipsoid(
            bm,
            chest.point(0.96, sign * 0.095 * b * s, -0.036 * s),
            (0.082 * b * s, 0.068 * lean * s, 0.068 * s),
            chest.basis,
        )
        # Massive upper-back trapezius & erector spinae columns
        _bm_add_capsule(
            bm,
            abd.point(0.15, sign * 0.048 * b * s, -0.072 * s),
            chest.point(0.76, sign * 0.062 * b * s, -0.092 * s),
            0.044 * b * s, 0.056 * b * s,
        )
        # Serratus rib ridges along flanks
        for si_rib, t_rib in enumerate([0.28, 0.42]):
            _bm_add_ellipsoid(
                bm,
                chest.point(t_rib, sign * 0.128 * b * s, 0.032 * lean * s),
                (0.032 * b * s, 0.038 * lean * s, 0.024 * s),
                chest.basis,
            )

    # Powerhouse Abdomen + Ripped Deep-Cut 6-Pack Abs + Thick Oblique Walls
    _bm_add_capsule(bm, abd.point(0.0, 0.0, -0.008 * s), chest.point(0.35, 0.0, -0.004 * s), 0.124 * b * s, 0.142 * b * s, rx_ratio=1.18)
    for t_row in (0.20, 0.54, 0.88):
        for sign in (-1.0, 1.0):
            _bm_add_ellipsoid(
                bm,
                abd.point(t_row, sign * 0.042 * b * s, 0.088 * lean * s),
                (0.042 * b * musc * s, 0.032 * musc * s, 0.034 * s),
                abd.basis,
            )
    for sign in (-1.0, 1.0):
        _bm_add_ellipsoid(
            bm, abd.point(0.42, sign * 0.112 * b * s, 0.018 * s),
            (0.050 * b * s, 0.078 * lean * s, 0.086 * s), abd.basis,
        )

    # Heavy Pelvis & Massive Glutes
    _bm_add_ellipsoid(bm, pelv.point(0.45, 0.0, 0.0), (0.138 * b * s, 0.104 * lean * s, 0.096 * s), pelv.basis)
    for sign in (-1.0, 1.0):
        _bm_add_ellipsoid(
            bm, pelv.point(0.24, sign * 0.072 * b * s, -0.060 * lean * s),
            (0.080 * b * s, 0.078 * lean * s, 0.084 * s), pelv.basis,
        )

    # 2. THICK BULL NECK + SCULPTED ANGRY ROARING COMIC HULK HEAD!
    _bm_add_capsule(bm, neck.start, neck.end + neck.basis @ Vector((0.0, 0.0, 0.035 * s)), 0.072 * b * s, 0.060 * b * s)
    for sign in (-1.0, 1.0):
        _bm_add_capsule(
            bm,
            chest.point(0.92, sign * 0.025 * s, 0.056 * s),
            neck.point(0.95, sign * 0.054 * s, -0.004 * s),
            0.022 * s, 0.024 * s,
        )

    # Broad cranium + massive square gorilla jaw + recessed roaring mouth + heavy chin + furrowed brow!
    _bm_add_ellipsoid(bm, head.point(0.58, 0.0, -0.008 * s), (0.072 * s, 0.084 * s, 0.078 * s), head.basis)
    # Heavy wide angry Hulk lower jaw / chin block (recessed slightly at mouth line so white teeth gleam!)
    _bm_add_ellipsoid(bm, head.point(0.24, 0.0, 0.014 * s), (0.064 * s, 0.064 * s, 0.056 * s), head.basis)
    _bm_add_ellipsoid(bm, head.point(0.04, 0.0, 0.058 * s), (0.044 * s, 0.036 * s, 0.028 * s), head.basis)  # heavy square chin!
    # Massive overhanging furrowed comic brow ridge!
    for sign in (-1.0, 1.0):
        _bm_add_ellipsoid(
            bm,
            head.point(0.58, sign * 0.028 * s, 0.076 * s),
            (0.034 * s, 0.026 * s, 0.017 * s),
            head.basis @ rot_deg(0, sign * -14, sign * 12),
        )
        # Thick roaring cheekbones & jaw masseters
        _bm_add_ellipsoid(bm, head.point(0.36, sign * 0.052 * s, 0.056 * s), (0.028 * s, 0.028 * s, 0.025 * s), head.basis)
        _bm_add_ellipsoid(bm, head.point(0.18, sign * 0.054 * s, 0.034 * s), (0.026 * s, 0.030 * s, 0.032 * s), head.basis)
        _bm_add_ellipsoid(bm, head.point(0.44, sign * 0.072 * s, -0.006 * s), (0.014 * s, 0.020 * s, 0.028 * s), head.basis)
    # Broad angry flared nose
    _bm_add_capsule(bm, head.point(0.52, 0.0, 0.078 * s), head.point(0.35, 0.0, 0.096 * s), 0.015 * s, 0.019 * s)
    # Snarling upper & lower lip ridges framing the clenched white teeth opening
    _bm_add_ellipsoid(bm, head.point(0.285, 0.0, 0.078 * s), (0.045 * s, 0.020 * s, 0.012 * s), head.basis)
    _bm_add_ellipsoid(bm, head.point(0.095, 0.0, 0.075 * s), (0.043 * s, 0.020 * s, 0.013 * s), head.basis)

    # 3. GARGANTUAN GAMMA ARMS & COLOSSAL "HULK SMASH" CLENCHED BOULDER FISTS!
    for side, sign in [("L", -1.0), ("R", 1.0)]:
        ua = skel.b(f"uarm_{side}")
        fa = skel.b(f"farm_{side}")
        ha = skel.b(f"hand_{side}")

        # Massive 3-head cannonball deltoid boulder!
        _bm_add_ellipsoid(bm, ua.point(0.06, 0.0, 0.0), (0.076 * b * musc * s, 0.078 * b * musc * s, 0.084 * s), ua.basis)
        _bm_add_ellipsoid(bm, ua.point(0.20, sign * 0.016 * s, 0.024 * s), (0.058 * b * musc * s, 0.056 * s, 0.072 * s), ua.basis)
        # Towering Peak Bicep + Massive Horseshoe Tricep
        _bm_add_capsule(bm, ua.point(0.14, 0.0, 0.016 * s), ua.point(0.92, 0.0, 0.010 * s), 0.056 * b * musc * s, 0.046 * b * s)
        _bm_add_ellipsoid(bm, ua.point(0.52, 0.0, 0.036 * s), (0.048 * b * musc * s, 0.050 * musc * s, 0.074 * s), ua.basis)
        _bm_add_capsule(bm, ua.point(0.14, 0.0, -0.022 * s), ua.point(0.88, 0.0, -0.016 * s), 0.054 * b * musc * s, 0.044 * b * s)
        # Massive Elbow + Popeye-Thick Gamma Forearms!
        _bm_add_ellipsoid(bm, ua.end, (0.048 * b * s, 0.048 * b * s, 0.050 * s), fa.basis)
        _bm_add_capsule(bm, fa.start, fa.end, 0.058 * b * musc * s, 0.040 * b * s)
        _bm_add_ellipsoid(bm, fa.point(0.32, sign * 0.016 * s, 0.014 * s), (0.054 * b * musc * s, 0.050 * s, 0.088 * s), fa.basis)

        # COLOSSAL OVERSIZED CLENCHED "HULK SMASH" BOULDER FIST (1.30x oversized!)
        f_scale = 1.28
        _bm_add_ellipsoid(bm, ha.point(0.34, 0.0, 0.0), (0.048 * b * f_scale * s, 0.036 * f_scale * s, 0.052 * f_scale * s), ha.basis)
        # Thick curled finger block with 4 bold sculpted knuckle ridges!
        _bm_add_ellipsoid(bm, ha.point(0.68, 0.0, 0.022 * s), (0.050 * b * f_scale * s, 0.044 * f_scale * s, 0.042 * f_scale * s), ha.basis)
        for kn_x in (-0.034, -0.011, 0.011, 0.034):
            _bm_add_ellipsoid(
                bm, ha.point(0.76, kn_x * b * f_scale * s, 0.016 * s),
                (0.016 * b * s, 0.020 * s, 0.020 * s), ha.basis, segs=8, rings=6,
            )
        # Massive thick wrapping Hulk thumb locked across curled fingers
        _bm_add_capsule(
            bm,
            ha.point(0.32, -sign * 0.046 * b * f_scale * s, 0.024 * s),
            ha.point(0.62, -sign * 0.010 * b * f_scale * s, 0.054 * s),
            0.022 * f_scale * s, 0.018 * f_scale * s,
        )

    # 4. TREE-TRUNK THIGHS, MASSIVE CALVES & GIANT BARE STOMPING HULK FEET WITH 5 SCULPTED TOES!
    for side, sign in [("L", -1.0), ("R", 1.0)]:
        th = skel.b(f"thigh_{side}")
        sh = skel.b(f"shin_{side}")
        ft = skel.b(f"foot_{side}")

        # Massive Quad Sweep + Teardrop Vastus Medialis + Thick Hamstring!
        _bm_add_ellipsoid(bm, th.start, (0.084 * b * s, 0.080 * lean * s, 0.082 * s), th.basis)
        _bm_add_capsule(bm, th.point(0.04, 0.0, 0.016 * s), th.point(0.95, 0.0, 0.008 * s), 0.078 * b * musc * s, 0.056 * b * s)
        _bm_add_ellipsoid(bm, th.point(0.42, sign * 0.032 * b * s, 0.012 * s), (0.066 * b * musc * s, 0.072 * lean * s, 0.125 * s), th.basis)
        _bm_add_capsule(bm, th.point(0.10, 0.0, -0.028 * s), th.point(0.90, 0.0, -0.018 * s), 0.068 * b * s, 0.050 * b * s)

        # Heavy Knee + Colossal Gastrocnemius Calves + Thick Ankle!
        _bm_add_ellipsoid(bm, th.end + th.basis @ Vector((0.0, -0.020 * s, 0.0)), (0.050 * b * s, 0.052 * s, 0.054 * s), sh.basis)
        _bm_add_capsule(bm, sh.point(0.04, 0.0, 0.0), sh.point(0.98, 0.0, 0.0), 0.058 * b * s, 0.042 * b * s)
        _bm_add_ellipsoid(bm, sh.point(0.32, 0.0, -0.028 * s), (0.062 * b * musc * s, 0.066 * lean * musc * s, 0.102 * s), sh.basis)

        # GIANT BARE STOMPING HULK FOOT (Broad muscular arch, heavy heel + 5 distinct sculpted toes!)
        _bm_add_ellipsoid(bm, ft.point(0.18, 0.0, 0.0), (0.050 * b * s, 0.054 * s, 0.038 * s), ft.basis)
        _bm_add_ellipsoid(bm, ft.point(0.56, 0.0, 0.0), (0.060 * b * s, 0.088 * s, 0.034 * s), ft.basis)
        # 5 Bare Toes gripping the shattered crater (big toe on inner side = -sign!)
        toe_defs = [
            # (rx_frac_from_inner, len_mult, r_mult)
            (-0.78, 1.06, 1.38),  # Massive Big Toe!
            (-0.36, 1.04, 1.02),
            ( 0.04, 0.98, 0.96),
            ( 0.42, 0.90, 0.88),
            ( 0.78, 0.78, 0.82),  # Pinky toe
        ]
        for rx_f, l_m, r_m in toe_defs:
            rx_t = sign * rx_f * (0.052 * b * s)
            t_root = ft.point(0.76, rx_t, 0.0)
            t_tip = ft.point(0.76 + 0.34 * l_m, rx_t * 1.08, -0.004 * s)
            _bm_add_capsule(bm, t_root, t_tip, 0.0155 * r_m * s, 0.0125 * r_m * s, segs=8)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    link_obj(obj)

    # Fuse ALL 70+ gamma muscle clay forms into ONE SEAMLESS COLOSSAL HULK STATUE!
    rm = obj.modifiers.new("VoxelRemesh", 'REMESH')
    rm.mode = 'VOXEL'
    rm.voxel_size = 0.0086 * (s / 1.33)
    rm.adaptivity = 0.0
    rm.use_smooth_shade = True

    sm = obj.modifiers.new("SculptSmooth", 'SMOOTH')
    sm.factor = 0.56
    sm.iterations = 5

    dc = obj.modifiers.new("Decimate", 'DECIMATE')
    dc.ratio = 0.34

    apply_modifiers(obj)
    set_smooth(obj)
    if mat is not None:
        obj.data.materials.append(mat)
    return obj


def _build_hulk_head_details(head, s, mat_hair, mat_teeth, mat_eye):
    """
    Sculpt Hulk's unmistakable furious comic-book head details:
      - Wide clenched gritted pure-white teeth rows framed inside his roaring mouth
      - Furious gleaming gamma-tinted eyes & heavy furrowed dark-charcoal eyebrows
      - Sculpted wild dark-charcoal Hulk mop/swept hair (base cap + 16 chunky layered comic locks!)
    """
    objs = []

    # 1. Wide Clenched Gritted Pure-White Teeth (Upper & Lower sculpted tooth arches!)
    bm_teeth = bmesh.new()
    for row_t, row_rad in [(0.228, 0.0108 * s), (0.162, 0.0102 * s)]:
        arch_pts = []
        for k in range(9):
            u = (k / 8.0) * 2.0 - 1.0
            ang = u * math.radians(66.0)
            rx = math.sin(ang) * 0.045 * s
            fy = math.cos(ang) * 0.086 * s + 0.009 * s
            # Slight aggressive snarl upward curve at corners
            t_cur = row_t + 0.010 * (u * u) * (1.0 if row_t > 0.20 else -0.5)
            arch_pts.append(head.point(t_cur, rx, fy))
        _bm_add_swept_tube(bm_teeth, arch_pts, row_rad, segs=6, cap_ends=True)

    # Individual sculpted front tooth blocks so the grit reads cleanly up close!
    for ti in range(-3, 4):
        ang = ti * math.radians(14.0)
        rx = math.sin(ang) * 0.046 * s
        fy = math.cos(ang) * 0.089 * s + 0.009 * s
        p_tooth = head.point(0.195, rx, fy)
        t_rot = head.basis @ rot_deg(0, 0, -math.degrees(ang))
        ret = bmesh.ops.create_cube(bm_teeth, size=1.0)
        xf = Matrix.Translation(p_tooth) @ t_rot.to_4x4() @ Matrix.Diagonal((0.0095 * s, 0.010 * s, 0.026 * s, 1.0))
        bmesh.ops.transform(bm_teeth, matrix=xf, verts=ret["verts"])
    objs.append(_finalize_bmesh("HulkGrittedTeeth", bm_teeth, mat_teeth, smooth=False))

    # 2. Piercing Furious Eyes gleaming beneath his heavy overhanging brow!
    bm_eyes = bmesh.new()
    for sign in (-1.0, 1.0):
        eye_p = head.point(0.475, sign * 0.028 * s, 0.081 * s)
        ret = bmesh.ops.create_uvsphere(bm_eyes, u_segments=8, v_segments=6, radius=1.0)
        e_rot = head.basis @ rot_deg(4, sign * -16, sign * 18)
        xf = Matrix.Translation(eye_p) @ e_rot.to_4x4() @ Matrix.Diagonal((0.014 * s, 0.0085 * s, 0.0065 * s, 1.0))
        bmesh.ops.transform(bm_eyes, matrix=xf, verts=ret["verts"])
    objs.append(_finalize_bmesh("HulkFuriousEyes", bm_eyes, mat_eye, smooth=True))

    # 3. Thick Furrowed Dark-Charcoal Eyebrows + Sculpted Wild Comic Mop/Swept Hair!
    bm_hair = bmesh.new()

    # Heavy angry furrowed eyebrows angled fiercely downward toward nose bridge
    for sign in (-1.0, 1.0):
        b_pts = [
            head.point(0.515, sign * 0.008 * s, 0.086 * s),
            head.point(0.558, sign * 0.028 * s, 0.084 * s),
            head.point(0.578, sign * 0.048 * s, 0.074 * s),
        ]
        _bm_add_swept_tube(bm_hair, b_pts, [0.0090 * s, 0.0085 * s, 0.0065 * s], segs=6)

    # Solid sculpted hair skull cap hugging crown, sides & nape (zero green bald spots!)
    n_u = 18
    n_v = 6
    cap_grid = []
    for iv in range(n_v):
        v = iv / (n_v - 1)
        v_safe = min(0.95, v)
        row = []
        for iu in range(n_u):
            phi = -math.pi + (2.0 * math.pi * iu) / n_u  # 0 = forehead, +/-pi = nape
            abs_p = abs(phi)
            if abs_p < 0.72:
                # Jagged heavy mop hairline right above his furrowed brow!
                t_rim = 0.655 + 0.03 * math.sin(phi * 9.0)
            elif abs_p < 1.65:
                u_s = (abs_p - 0.72) / (1.65 - 0.72)
                t_rim = 0.655 - 0.28 * u_s
            else:
                t_rim = 0.375 - 0.16 * ((abs_p - 1.65) / (math.pi - 1.65))

            t_val = t_rim + (1.06 - t_rim) * v_safe
            dome = math.sin(min(1.0, (1.0 - v_safe) * 0.92 + 0.08) * math.pi * 0.52)
            # Chunky wild shaggy volume around crown & temples
            shag = 1.0 + 0.08 * math.sin(phi * 5.0 + v * 3.0)
            rx = math.sin(phi) * 0.078 * s * dome * shag
            fy = math.cos(phi) * 0.092 * s * dome * shag - 0.008 * s
            row.append(bm_hair.verts.new(head.point(t_val, rx, fy)))
        cap_grid.append(row)
    _bm_add_quad_grid(bm_hair, cap_grid, closed_u=True)
    crown_v = bm_hair.verts.new(head.point(1.085, 0.0, -0.010 * s))
    for iu in range(n_u):
        niu = (iu + 1) % n_u
        bm_hair.faces.new((cap_grid[-1][iu], cap_grid[-1][niu], crown_v))

    # 16 Chunky Wild Comic-Book Mop Hair Locks (front bangs, temple spikes, wild swept crown & nape!)
    # Front jagged forehead bangs overhanging his brow
    for bi, (rx0, rx1, t_tip, fy_tip, rad0) in enumerate([
        (-0.044, -0.056, 0.56, 0.084, 0.017),
        (-0.026, -0.032, 0.54, 0.094, 0.018),
        (-0.008, -0.004, 0.56, 0.098, 0.019),
        ( 0.012,  0.018, 0.53, 0.096, 0.018),
        ( 0.032,  0.044, 0.56, 0.088, 0.017),
    ]):
        pts = [
            head.point(0.94, rx0 * 0.7 * s, 0.042 * s),
            head.point(0.76, rx0 * s, 0.086 * s),
            head.point(t_tip, rx1 * s, fy_tip * s),
        ]
        _bm_add_swept_tube(bm_hair, pts, [rad0 * s, rad0 * 0.85 * s, 0.0045 * s], segs=5)

    # Wild swept side-temple & thick shaggy nape hair spikes (11 bold comic hair chunks!)
    for li in range(11):
        u = li / 10.0
        phi = 0.38 * math.pi + u * 1.24 * math.pi  # wraps from left temple around back to right temple
        sp, cp = math.sin(phi), math.cos(phi)
        r_len = 0.085 + 0.035 * math.sin(u * math.pi) + 0.018 * math.cos(li * 2.4)
        p0 = head.point(0.86, sp * 0.052 * s, cp * 0.064 * s - 0.006 * s)
        p1 = head.point(0.62, sp * 0.084 * s, cp * 0.096 * s - 0.012 * s)
        p2 = head.point(
            0.34 - 0.24 * max(0.0, -cp),
            sp * (0.092 + r_len * 0.35) * s,
            cp * (0.100 + r_len * 0.40) * s - 0.018 * s,
        )
        _bm_add_swept_tube(bm_hair, [p0, p1, p2], [0.021 * s, 0.019 * s, 0.0055 * s], segs=5)

    hair_obj = _finalize_bmesh("HulkWildMopHair", bm_hair, mat_hair, smooth=True)
    _paint_solid_cavity(hair_obj, "#1a1f26", cavity_strength=0.55, rim_hex="#343d4a")
    objs.append(hair_obj)
    return objs


def _build_hulk_tattered_pants(skel, s, b, mat_purple):
    """
    Sculpt 3D shredded violet-purple tattered pants details hugging Hulk's hips & massive thighs:
      - Stretched ripped purple waistband collar hugging pelvis-abdomen transition
      - 14 jagged uneven torn cloth hem flaps & fluttering shreds hanging around BOTH knees!
    """
    objs = []
    abd = skel.b("abdomen")

    # 1. Stretched Ripped Purple Waistband Ridge
    bm_waist = bmesh.new()
    segs = 22
    rings = []
    for row_i, (t_a, r_mult) in enumerate([(-0.08, 1.03), (0.04, 1.06), (0.14, 1.01)]):
        ring = []
        for k in range(segs):
            a = 2.0 * math.pi * k / segs
            jag = 0.045 * math.sin(a * 5.0 + 0.6) if row_i == 2 else 0.0
            rx = math.sin(a) * (0.140 * b * s * r_mult)
            fy = math.cos(a) * (0.108 * s * r_mult)
            ring.append(bm_waist.verts.new(abd.point(t_a + jag, rx, fy)))
        rings.append(ring)
    _bm_add_quad_grid(bm_waist, rings, closed_u=True)
    wb_obj = _finalize_bmesh("HulkPantsWaistband", bm_waist, mat_purple, smooth=True, solidify=0.014 * s)
    _paint_solid_cavity(wb_obj, "#6e29ab", cavity_strength=0.56, rim_hex="#9248d4")
    objs.append(wb_obj)

    # 2. 14 Sculpted Jagged Torn Purple Hem Flaps hanging unevenly around BOTH tree-trunk thighs!
    bm_flaps = bmesh.new()
    for side, sign in [("L", -1.0), ("R", 1.0)]:
        th = skel.b(f"thigh_{side}")
        n_flaps = 7
        for fi in range(n_flaps):
            ang_c = (2.0 * math.pi * fi / n_flaps) + (0.28 if side == "L" else -0.22)
            # Uneven torn lengths & dramatic comic-book ragged flare around knees!
            t_root = 0.56 + 0.06 * math.sin(fi * 2.3 + sign)
            flap_len = 0.24 + 0.14 * ((fi * 3 + (1 if side == "R" else 0)) % 4) / 3.0
            half_ang = math.radians(24.0 + 5.0 * math.cos(fi * 1.7))

            # Build 4-row tapered serrated cloth strip curving outward slightly off thigh muscle
            strip_grid = []
            for ir in range(4):
                v = ir / 3.0  # 0 = anchored into thigh pants -> 1 = razor jagged torn tip
                t_cur = t_root + flap_len * v
                # Thigh tapers toward knee; flare torn flap tip slightly outward so it silhouettes cleanly!
                base_r = (0.088 * (1.0 - 0.22 * t_cur) + 0.022 * (v ** 1.4)) * b * s
                # Narrow sharply toward pointed ripped tip
                w_scale = 1.0 - 0.78 * (v ** 1.25)
                skew = 0.06 * math.sin(fi * 2.1) * v
                row = []
                for ic in range(3):
                    u = (ic / 2.0) * 2.0 - 1.0  # -1..+1 across strip width
                    ang = ang_c + u * half_ang * w_scale + skew
                    # Subtle crease wave along torn strip
                    curl = (0.008 * s) * (1.0 - abs(u)) * v
                    rx = math.cos(ang) * (base_r + curl)
                    fy = math.sin(ang) * (base_r * 0.96 + curl)
                    row.append(bm_flaps.verts.new(th.point(t_cur, rx, fy)))
                strip_grid.append(row)
            _bm_add_quad_grid(bm_flaps, strip_grid, closed_u=False)

    flaps_obj = _finalize_bmesh("HulkTornPantsFlaps", bm_flaps, mat_purple, smooth=True, solidify=0.012 * s)
    _paint_solid_cavity(flaps_obj, "#6e29ab", cavity_strength=0.60, rim_hex="#944cd6")
    objs.append(flaps_obj)
    return objs


def _build_hulk_gamma_crater_plinth(foot_L, foot_R, s, mat_asphalt, mat_concrete, mat_gamma_core, mat_gamma_wave):
    """
    Build Hulk's colossal cratered shattered asphalt & upturned concrete slabs diorama plinth
    (strictly within footprint radius <= 0.35, resting cleanly at Z = 0.0) PLUS:
      - Glowing radioactive emerald-lime emissive crater impact fissures (`mobile_mat_type=3`)
      - Translucent glowing emerald-lime gamma ground-shatter shockwave ring & 10 jagged impact
        shards erupting upward around his stomping bare feet (`mobile_mat_type=4`)!
    """
    objs = []
    sole_L = min(foot_L.start.z, foot_L.end.z) - 0.028 * s
    sole_R = min(foot_R.start.z, foot_R.end.z) - 0.028 * s
    base_z = min(sole_L, sole_R) - 0.074
    top_z = min(sole_L, sole_R) + 0.008

    # 1. Fractured Crater Asphalt Rim & Broken Concrete Impact Bed (strictly inside r <= 0.345!)
    crater_h = max(0.068, top_z - base_z)
    asphalt_core = add_faceted_cylinder(
        "HulkCraterAsphaltBase",
        (0.00, 0.00, base_z + crater_h * 0.5),
        0.336, 0.320, crater_h,
        None, mat_asphalt, segs=16, bevel=0.008, smooth=False,
    )
    _paint_solid_cavity(asphalt_core, "#222730", cavity_strength=0.60, rim_hex="#434b5a")
    objs.append(asphalt_core)

    # Shattered pale-concrete inner crater slabs cradling both bare stomping Hulk feet
    for tag, fx, fy, rx, ry, sd in [
        ("L", foot_L.mid.x * 0.72, foot_L.mid.y * 0.72, 0.19, 0.18, 17),
        ("R", foot_R.mid.x * 0.72, foot_R.mid.y * 0.72, 0.19, 0.18, 29),
    ]:
        pad = add_sculpted_rock_mound(
            f"HulkConcretePad_{tag}", (fx, fy, base_z), (rx, ry, crater_h * 1.06),
            mat_concrete, seed=sd,
        )
        _paint_solid_cavity(pad, "#5a6370", cavity_strength=0.58, rim_hex="#8b95a6")
        objs.append(pad)

    # 8 Jagged Upturned Shattered Asphalt & Concrete Blast Slabs exploding around crater rim!
    # Every slab sits strictly inside XY radius <= 0.348 so it rests cleanly on Hero-Tabletop TopPlinth!
    slab_specs = [
        # (ang_deg, r_center, sx, sy, sz, tilt_out_deg, is_concrete)
        ( -25.0, 0.265, 0.125, 0.088, 0.036, 32.0, False),
        (  22.0, 0.270, 0.130, 0.092, 0.038, 36.0, True),
        (  68.0, 0.262, 0.118, 0.086, 0.034, 28.0, False),
        ( 116.0, 0.268, 0.128, 0.090, 0.036, 34.0, True),
        ( 162.0, 0.265, 0.132, 0.092, 0.038, 30.0, False),
        (-152.0, 0.262, 0.122, 0.086, 0.034, 34.0, True),
        (-108.0, 0.266, 0.126, 0.088, 0.036, 28.0, False),
        ( -66.0, 0.264, 0.120, 0.086, 0.034, 38.0, True),
    ]
    for si, (a_deg, rc, sx, sy, sz, tilt_d, is_conc) in enumerate(slab_specs):
        ang = math.radians(a_deg)
        ca, sa = math.cos(ang), math.sin(ang)
        cx, cy = ca * rc, sa * rc
        # Orient slab tangentially & tilt outer edge dramatically upward from the crater blast!
        slab_rot = rot_deg(0, 0, a_deg - 90.0) @ rot_deg(-tilt_d, 0, 0)
        s_mat = mat_concrete if is_conc else mat_asphalt
        slab = add_faceted_box(
            f"HulkUpturnedSlab_{si}",
            (cx, cy, top_z + 0.014),
            (sx, sy, sz), slab_rot, s_mat, bevel=0.005, smooth=False,
        )
        _paint_solid_cavity(
            slab,
            "#5a6370" if is_conc else "#242933",
            cavity_strength=0.60,
            rim_hex="#8b95a6" if is_conc else "#475060",
        )
        objs.append(slab)

    # 2. Glowing Radioactive Emerald-Lime Emissive Gamma Fissure Core (`mobile_mat_type=3`)!
    bm_core = bmesh.new()
    # Central glowing impact pool right between Hulk's stomping bare feet
    c_disc = bmesh.ops.create_cone(
        bm_core, cap_ends=True, cap_tris=False, segments=12,
        radius1=0.135, radius2=0.115, depth=0.016,
    )
    bmesh.ops.transform(bm_core, matrix=Matrix.Translation((0.01, -0.02, top_z + 0.004)), verts=c_disc["verts"])

    # 7 Jagged Radial Emissive Gamma Crack Veins branching out through the shattered crater!
    for fi in range(7):
        ang0 = math.radians(fi * (360.0 / 7.0) + 18.0)
        pts_v = []
        rads_v = []
        for k in range(5):
            t = k / 4.0
            ang = ang0 + 0.16 * math.sin(k * 2.4 + fi)
            rr = 0.07 + 0.255 * t
            zz = top_z + 0.010 + 0.022 * (t ** 1.6)
            pts_v.append(Vector((math.cos(ang) * rr, math.sin(ang) * rr, zz)))
            rads_v.append(0.015 * (1.0 - 0.65 * t))
        _bm_add_swept_tube(bm_core, pts_v, rads_v, segs=5, cap_ends=True)
    objs.append(_finalize_bmesh("HulkGammaFissureCore", bm_core, mat_gamma_core, smooth=True))

    # 3. Translucent Glowing Emerald-Lime Gamma Ground-Shatter Shockwave Ring (`mobile_mat_type=4`)!
    bm_wave = bmesh.new()
    n_cols = 24
    n_rows = 4
    wave_grid = []
    for ir in range(n_rows):
        v = ir / (n_rows - 1)  # 0 = anchored in crater rim -> 1 = jagged surging shockwave crest!
        row = []
        for ic in range(n_cols):
            ang = 2.0 * math.pi * ic / n_cols
            # Jagged spiky comic shockwave crest peaks around the circumference!
            spike = abs(math.sin(ang * 5.0 + 0.35)) ** 0.65
            rad = 0.285 + (0.045 + 0.055 * spike) * (v ** 1.15)
            z_cur = top_z - 0.010 + (0.08 + 0.16 * spike) * v
            row.append(bm_wave.verts.new(Vector((math.cos(ang) * rad, math.sin(ang) * rad, z_cur))))
        wave_grid.append(row)
    _bm_add_quad_grid(bm_wave, wave_grid, closed_u=True)
    objs.append(_finalize_bmesh("HulkGammaShockwaveRing", bm_wave, mat_gamma_wave, smooth=False, solidify=0.010))

    # 4. 10 Jagged Faceted Translucent Gamma Energy Impact Shards bursting upward from crater fissures!
    bm_shards = bmesh.new()
    shard_specs = [
        # (ang_deg, r_base, height, width, lean_out_deg)
        ( -15.0, 0.255, 0.34, 0.044, 24.0),
        (  28.0, 0.275, 0.28, 0.038, 30.0),
        (  66.0, 0.260, 0.36, 0.046, 22.0),
        ( 104.0, 0.272, 0.30, 0.040, 28.0),
        ( 142.0, 0.265, 0.38, 0.048, 25.0),
        ( 178.0, 0.270, 0.29, 0.038, 32.0),
        (-146.0, 0.262, 0.35, 0.044, 24.0),
        (-108.0, 0.274, 0.31, 0.040, 28.0),
        ( -72.0, 0.260, 0.37, 0.046, 22.0),
        ( -42.0, 0.272, 0.26, 0.036, 30.0),
    ]
    for a_deg, rb, sh_h, sh_w, lean_d in shard_specs:
        ang = math.radians(a_deg)
        out_xy = Vector((math.cos(ang), math.sin(ang), 0.0))
        tan_xy = Vector((-math.sin(ang), math.cos(ang), 0.0))
        tilt = math.radians(lean_d)
        axis = (out_xy * math.sin(tilt) + Vector((0.0, 0.0, math.cos(tilt)))).normalized()
        perp_out = (out_xy * math.cos(tilt) - Vector((0.0, 0.0, math.sin(tilt)))).normalized()

        p_base = Vector((math.cos(ang) * rb, math.sin(ang) * rb, top_z - 0.005))
        p_mid = p_base + axis * (sh_h * 0.42)
        p_tip = p_base + axis * sh_h

        # Sharp crystal-faceted diamond blast shard (base ring -> widest mid -> razor apex!)
        r_bot = [
            bm_shards.verts.new(p_base + tan_xy * (sh_w * 0.55)),
            bm_shards.verts.new(p_base + perp_out * (sh_w * 0.32)),
            bm_shards.verts.new(p_base - tan_xy * (sh_w * 0.55)),
            bm_shards.verts.new(p_base - perp_out * (sh_w * 0.32)),
        ]
        r_mid = [
            bm_shards.verts.new(p_mid + tan_xy * (sh_w * 0.72)),
            bm_shards.verts.new(p_mid + perp_out * (sh_w * 0.42)),
            bm_shards.verts.new(p_mid - tan_xy * (sh_w * 0.72)),
            bm_shards.verts.new(p_mid - perp_out * (sh_w * 0.42)),
        ]
        v_tip = bm_shards.verts.new(p_tip)

        for k in range(4):
            nk = (k + 1) % 4
            bm_shards.faces.new((r_bot[k], r_bot[nk], r_mid[nk], r_mid[k]))
            bm_shards.faces.new((r_mid[k], r_mid[nk], v_tip))
        bm_shards.faces.new(list(reversed(r_bot)))

    objs.append(_finalize_bmesh("HulkGammaImpactShards", bm_shards, mat_gamma_wave, smooth=False))
    return objs


def build_hero_hulk(models_dir, mobile_dir):
    """
    Build & dual-export THE INCREDIBLE HULK — WizKids Hero-Tabletop colossal centerpiece sculpt:
      - Towering ~1.28x height & massive gamma-powerhouse bulk (scale=1.33, bulk=1.44)
      - Roaring Gamma Smash charge stance: towering right boulder fist cocked high overhead,
        massive left smash fist driving forward-low, hunched traps & roaring brow head
      - Custom 70+ clay-volume Voxel-Remeshed hyper-muscular statue with bare 5-toed stomping feet
      - Vivid comic emerald-jade green skin with deep forest-green cavity washes in every muscle valley
      - Shredded violet-purple tattered pants with 14 sculpted 3D jagged hanging cloth flaps
      - Furious comic Hulk head: furrowed brow, gritted pure-white teeth, glowing furious eyes & wild mop hair
      - Cratered shattered asphalt & upturned concrete slabs plinth (Z = 0.0, radius <= 0.35)
      - Emissive radioactive gamma crater fissures + translucent emerald-lime shockwave ring & 10 shards!
    """
    clear_scene()
    all_objs = []

    s = 1.33
    b = 1.44
    pose = {
        "pelvis_offset": (0.00, 0.00, -0.07),
        "pelvis_rot": (9, -2, 10),
        "spine_rot": (10, 2, -6),
        "chest_rot": (10, 2, -10),
        "neck_rot": (-14, 0, 4),
        "head_rot": (-13, -2, 4),
        # Colossal grounded Gamma-Stomp stance centered tightly inside r <= 0.35 crater plinth!
        "hip_L": (-28, 2, -6),
        "knee_L": 36,
        "ankle_L": (-14, 0, 0),
        "hip_R": (-8, -2, 6),
        "knee_R": 22,
        "ankle_R": (-18, 0, 0),
        # Towering colossal right smash fist cocked high overhead-outward!
        "shoulder_R": (-166, 16, -16),
        "elbow_R": 54,
        "elbow_twist_R": -18,
        # Wrecking-ball left smash fist driving aggressively forward-low!
        "shoulder_L": (-58, 22, -10),
        "elbow_L": 62,
        "elbow_twist_L": 18,
    }
    skel = HeroSkeleton(scale=s, bulk=b, pose=pose)

    # PBR Materials (Desktop Principled BSDF + Mobile WebGL2 Material Type Hints)
    mat_body = make_pbr_mat(
        "HulkGammaBody", color_hex="#34b33e", metallic=0.04, roughness=0.44,
        coat=0.16, coat_roughness=0.30, use_vertex_color=True, mobile_mat_type=0,
    )
    mat_purple_cloth = make_pbr_mat(
        "HulkTatteredPurple", color_hex="#6e29ab", metallic=0.02, roughness=0.72,
        sheen=0.36, use_vertex_color=True, mobile_mat_type=0,
    )
    mat_hair = make_pbr_mat(
        "HulkWildHair", color_hex="#1a1f26", metallic=0.04, roughness=0.62,
        sheen=0.16, use_vertex_color=True, mobile_mat_type=0,
    )
    mat_teeth = make_pbr_mat(
        "HulkGrittedTeeth", color_hex="#f4f8f0", metallic=0.02, roughness=0.22,
        coat=0.58, mobile_mat_type=2,
    )
    mat_eye = make_pbr_mat(
        "HulkGammaEye", color_hex="#e6ffd6", metallic=0.0, roughness=0.12,
        emission_hex="#7dff4a", emission_strength=2.0, mobile_mat_type=3,
    )
    mat_asphalt = make_pbr_mat(
        "HulkCraterAsphalt", color_hex="#232832", metallic=0.04, roughness=0.86,
        use_vertex_color=True, mobile_mat_type=0,
    )
    mat_concrete = make_pbr_mat(
        "HulkCraterConcrete", color_hex="#5a6370", metallic=0.02, roughness=0.88,
        use_vertex_color=True, mobile_mat_type=0,
    )
    mat_gamma_core = make_pbr_mat(
        "HulkGammaCore", color_hex="#9eff5c", metallic=0.0, roughness=0.10,
        emission_hex="#4dff1a", emission_strength=5.2, mobile_mat_type=3,
    )
    mat_gamma_wave = make_pbr_mat(
        "HulkGammaShockwave", color_hex="#38f55a", metallic=0.02, roughness=0.14,
        coat=0.62, emission_hex="#22e644", emission_strength=2.8, alpha=0.56,
        mobile_mat_type=4,
    )

    # 1. Custom Colossal Hyper-Muscular Voxel-Remeshed Hulk Statue (bare 5-toed feet + giant fists!)
    statue = _build_hulk_colossal_statue("HulkBodySculpt", skel, mat_body)
    all_objs.append(statue)

    # 2. Vivid Comic Emerald-Jade Green Skin + Deep Forest Cavity Wash + Shredded Purple Pants Paint!
    JADE_BASE = hex_to_srgb("#32b03c")
    JADE_HIGH = hex_to_srgb("#5ed64a")
    JADE_DEEP = hex_to_srgb("#145222")
    PURPLE_BASE = hex_to_srgb("#6d28aa")
    PURPLE_HIGH = hex_to_srgb("#8a42cc")
    PURPLE_DARK = hex_to_srgb("#3c1266")
    MAW_DARK = hex_to_srgb("#280a10")
    HAIR_ROOT = hex_to_srgb("#181c22")

    abd = skel.b("abdomen")
    head = skel.b("head")

    def paint_hulk(wpos, wnorm):
        bname, bt, _ = skel.closest_bone(wpos)

        # Furious Head: recessed dark roaring mouth interior, deep brow shadow, charcoal hair scalp
        if bname == "head":
            th, rxh, fyh = head.world_to_local(wpos)
            # Dark snarling mouth interior recessed right behind sculpted gritted white teeth
            if fyh > 0.046 * s and 0.13 < th < 0.27 and abs(rxh) < 0.046 * s:
                return MAW_DARK
            # Hairline scalp painted dark charcoal so zero green peeks under wild mop hair
            if th > 0.72 or (fyh < -0.015 * s and th > 0.34):
                return HAIR_ROOT
            # Deep forest-green angry brow shadow right above eye sockets
            if fyh > 0.052 * s and 0.42 < th < 0.54 and abs(rxh) < 0.048 * s:
                return JADE_DEEP

        # Shredded Violet-Purple Tattered Pants across Pelvis, Lower Waist & Upper Thighs!
        if bname == "pelvis":
            ridge = max(0.0, wnorm.z * 0.5 + 0.5)
            return lerp_rgb(PURPLE_DARK, PURPLE_BASE, 0.35 + 0.65 * ridge)

        if bname == "abdomen":
            ta, rxa, fya = abd.world_to_local(wpos)
            ang_w = math.atan2(rxa, fya)
            # Jagged uneven ripped waistline around ta ~ 0.12
            rip_waist = 0.12 + 0.055 * math.sin(ang_w * 5.0 + 0.7) + 0.025 * math.cos(ang_w * 9.0)
            if ta < rip_waist:
                return PURPLE_DARK if ta > (rip_waist - 0.04) else PURPLE_BASE

        if bname in ("thigh_L", "thigh_R"):
            tb = skel.b(bname)
            tt, rxt, fyt = tb.world_to_local(wpos)
            ang_t = math.atan2(rxt, fyt)
            phase = 0.5 if bname == "thigh_L" else 2.1
            # Bold jagged lightning-tear hem exposing muscular green lower quads & knees!
            rip_hem = 0.70 + 0.11 * math.sin(ang_t * 5.0 + phase) + 0.05 * math.cos(ang_t * 8.0 - phase)
            if tt < rip_hem:
                if tt > rip_hem - 0.05:
                    return PURPLE_DARK
                ridge = max(0.0, wnorm.z * 0.5 - wnorm.y * 0.3 + 0.3)
                return lerp_rgb(PURPLE_BASE, PURPLE_HIGH, 0.45 * min(1.0, ridge))

        # Vivid Comic Hulk Emerald-Jade Skin with Sunlit Lime-Jade Ridges & Deep Forest Undersides!
        sun = max(0.0, min(1.0, wnorm.z * 0.55 - wnorm.y * 0.25 + 0.35))
        if sun > 0.55:
            return lerp_rgb(JADE_BASE, JADE_HIGH, (sun - 0.55) / 0.45 * 0.75)
        return lerp_rgb(JADE_DEEP, JADE_BASE, sun / 0.55)

    paint_statue_vertex_colors(statue, paint_hulk, cavity_strength=0.64)

    # 3. Sculpted Angry Comic Hulk Head Details (Gritted Teeth, Furious Eyes, Wild Dark-Charcoal Mop Hair!)
    all_objs.extend(_build_hulk_head_details(head, s, mat_hair, mat_teeth, mat_eye))

    # 4. 3D Sculpted Shredded Violet-Purple Tattered Pants Waistband & 14 Jagged Hem Flaps!
    all_objs.extend(_build_hulk_tattered_pants(skel, s, b, mat_purple_cloth))

    # 5. Cratered Shattered Asphalt & Upturned Concrete Plinth + Emissive & Translucent Gamma Shockwave!
    all_objs.extend(_build_hulk_gamma_crater_plinth(
        skel.b("foot_L"), skel.b("foot_R"), s,
        mat_asphalt, mat_concrete, mat_gamma_core, mat_gamma_wave,
    ))

    ground_scene_objects(all_objs, target_min_z=0.0)
    export_hero_dual("hero_hulk", all_objs, models_dir, mobile_dir, mobile_target_tris=3600)
