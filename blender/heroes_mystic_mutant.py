"""
HERO-TABLETOP — Mystic & Mutant Hero-Tabletop Miniature Sculptors (Blender 5.2.1)

Museum-grade WizKids Hero-Tabletop collectible sculptors built on `sculpt_core.py`:
  1. `build_hero_wolverine(models_dir, mobile_dir)` -> exports `hero_wolverine`
  2. `build_villain_loki(models_dir, mobile_dir)`   -> exports `villain_loki`

Coordinate conventions:
  - Blender Z-up, character faces -Y, Right is +X, Left is -X.
  - Diorama plinth bottom rests cleanly at Z = 0.0 with footprint radius <= 0.34
    so each sculpt seats squarely on the Hero-Tabletop TopPlinth without overhang.
  - Dual-exported via `export_hero_dual(..., mobile_target_tris=3400)` to BOTH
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


def _finalize_bmesh(name, bm, mat, parent=None, smooth=True, solidify=0.0, bevel=0.0, subsurf=0):
    """Convert a BMesh into a scene mesh object with optional Solidify/Bevel/Subsurf applied."""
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


def _paint_solid_cavity(obj, base_hex, cavity_strength=0.52, rim_hex=None):
    """Apply Hero-Tabletop crevice-wash vertex shading to a cloth, leather, or stone sculpt."""
    base_rgb = hex_to_srgb(base_hex)
    rim_rgb = hex_to_srgb(rim_hex) if rim_hex else None

    def _fn(wpos, wnorm):
        if rim_rgb is not None:
            up_f = max(0.0, min(1.0, wnorm.z * 0.5 + 0.5))
            return lerp_rgb(base_rgb, rim_rgb, up_f * 0.40)
        return base_rgb

    paint_statue_vertex_colors(obj, _fn, cavity_strength=cavity_strength)


def _bm_add_quad_grid(bm, grid, closed_u=False):
    """Build quad faces from a 2D list of BMesh vertices grid[row][col]."""
    rows = len(grid)
    cols = len(grid[0])
    for r in range(rows - 1):
        c_end = cols if closed_u else (cols - 1)
        for c in range(c_end):
            nc = (c + 1) % cols
            bm.faces.new((grid[r][c], grid[r][nc], grid[r + 1][nc], grid[r + 1][c]))


def _bm_add_swept_tube(bm, points, radii, segs=6, cap_ends=True, closed=False, rx_scale=1.0, flute_amp=0.0, flute_freq=4.0):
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
    Build a razor-sharp solid 4-sided diamond/airfoil swept blade or energy slash ribbon.
    Closed 3D volume guarantees 100% crisp visibility from all camera angles (zero backface culling).
    """
    n_pts = len(center_pts)
    if n_pts < 2:
        return
    rings = []
    for i in range(n_pts):
        c = Vector(center_pts[i])
        wd = Vector(width_dirs[i]).normalized()
        td = Vector(thick_dirs[i]).normalized()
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


def _project_to_statue(statue_obj, ray_origin_w, ray_dir_w, normal_offset=0.003, max_dist=0.28):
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


def _add_bone_collar_cuff(bm, bone, t_bot, t_top, r_bot_x, r_bot_y, r_top_x, r_top_y, segs=14, v_front_lift=0.0, side_flare=0.0):
    """Append a contoured flared cuff (boot cuff, gauntlet flare, waist belt) around a BoneFrame."""
    rings = []
    for t, rx, ry, lift_s in [
        (t_bot, r_bot_x, r_bot_y, 0.0),
        ((t_bot + t_top) * 0.5, (r_bot_x + r_top_x) * 0.52, (r_bot_y + r_top_y) * 0.52, 0.45),
        (t_top, r_top_x, r_top_y, 1.0),
    ]:
        ring = []
        for k in range(segs):
            a = 2.0 * math.pi * k / segs
            ca, sa = math.cos(a), math.sin(a)
            # Optional classic comic V-peak on front (+fy -> sa > 0) and side wing flares (|ca|)
            front_v = (max(0.0, sa) ** 2.2) * v_front_lift * lift_s
            side_v = (abs(ca) ** 2.6) * side_flare * lift_s
            rad_boost = 1.0 + abs(side_v) * 0.55
            p = bone.point(t + front_v + side_v, ca * rx * rad_boost, sa * ry)
            ring.append(bm.verts.new(p))
        rings.append(ring)
    _bm_add_quad_grid(bm, rings, closed_u=True)


def _add_curved_armor_plate(bm, center, basis, rx_r, ry_r, rz_r, arc_span, u_segs=7, v_segs=5):
    """Append a curved spherical-patch armor shell (pauldrons, shoulder fins) into an existing BMesh."""
    grid = []
    for iv in range(v_segs):
        v = (iv / (v_segs - 1)) * 2.0 - 1.0
        row = []
        for iu in range(u_segs):
            u = ((iu / (u_segs - 1)) - 0.5) * arc_span
            px = math.sin(u) * rx_r * math.cos(v * 0.62)
            py = -math.cos(u) * ry_r * math.cos(v * 0.62)
            pz = math.sin(v * 0.80) * rz_r
            row.append(bm.verts.new(center + basis @ Vector((px, py, pz))))
        grid.append(row)
    _bm_add_quad_grid(bm, grid, closed_u=False)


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

    # Cap both ends cleanly with 3 convex quads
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

def _build_wolverine_cowl_and_snarl(head, s, mat_cowl_black, mat_eye_glow, mat_teeth, mat_mouth_dark):
    """
    Sculpt Wolverine's unmistakable iconic X-Men Cowl features in `head` local space:
      - Sweeping sculpted black cowl eye-wings hugging brows & temples
      - TWO bold, sharply swept-back curved black cowl ear-fins flaring behind his head
      - Fierce glowing pure-white eye slits angled sharply toward his nosebridge
      - Ferocious snarling bared white teeth & fangs over dark recessed mouth cavity
    """
    objs = []

    # A) Sculpted Black Cowl Mask Wings + Twin Iconic Swept-Back Curved Ear-Fins!
    bm_cowl = bmesh.new()
    for sign in (-1.0, 1.0):
        # 1. Contoured black eye-mask wing hugging front brow, outer cheek & temple
        mask_rows = [
            # (t_top, t_bot, rx, fy_top, fy_bot)
            (0.560, 0.395, 0.011, 0.085, 0.084),  # inner nose-bridge notch
            (0.620, 0.360, 0.034, 0.082, 0.079),  # across eye socket
            (0.670, 0.340, 0.059, 0.062, 0.058),  # outer brow/cheekbone wrap
            (0.700, 0.370, 0.072, 0.020, 0.020),  # temple anchor where ear-fin erupts
            (0.685, 0.425, 0.070, -0.022, -0.018),  # rear temple wrap
        ]
        mask_grid = []
        for tt, tb, rxm, fyt, fyb in mask_rows:
            row = []
            for iv in range(4):
                v = iv / 3.0  # 0=bot, 1=top
                tv = tb + (tt - tb) * v
                fyv = fyb + (fyt - fyb) * v
                bulge = 0.0045 * math.sin(v * math.pi)
                p = head.point(tv, sign * (rxm + bulge) * s, (fyv + bulge) * s)
                row.append(bm_cowl.verts.new(p))
            mask_grid.append(row)
        _bm_add_quad_grid(bm_cowl, mask_grid, closed_u=False)

        # 2. ICONIC SWEPT-BACK CURVED BLACK COWL EAR-FIN flaring high & sharp behind head!
        # Built as a solid sculpted thick airfoil crescent blade flaring out, back, and sharply UP!
        fin_stations = [
            # (t_lo, t_hi, rx_lo, rx_hi, fy_lo, fy_hi, half_thick)
            (0.36, 0.72, 0.070, 0.070,  0.024,  0.018, 0.0140),  # sturdy temple root
            (0.46, 0.88, 0.092, 0.098, -0.022, -0.032, 0.0122),  # sweeping boldly back & out
            (0.64, 1.06, 0.122, 0.134, -0.074, -0.082, 0.0098),  # dramatic upward flare curve
            (0.88, 1.24, 0.150, 0.162, -0.122, -0.128, 0.0070),  # sleek swept upper wing
            (1.16, 1.38, 0.168, 0.172, -0.156, -0.158, 0.0042),  # razor-tapered upper crescent
            (1.36, 1.44, 0.166, 0.168, -0.172, -0.174, 0.0018),  # iconic sharp ear-fin apex tip!
        ]
        fin_rings = []
        # Outward-normal direction perpendicular to the fin blade surface
        blade_norm = (head.basis @ Vector((sign * 0.72, 0.64, -0.26))).normalized()
        for t_lo, t_hi, rx_lo, rx_hi, fy_lo, fy_hi, ht in fin_stations:
            p_lo = head.point(t_lo, sign * rx_lo * s, fy_lo * s)
            p_hi = head.point(t_hi, sign * rx_hi * s, fy_hi * s)
            p_mid = (p_lo + p_hi) * 0.5
            # Slight sculptural curve outward on outer face for crisp comic highlight ridge
            ring = [
                bm_cowl.verts.new(p_hi),
                bm_cowl.verts.new(p_mid + blade_norm * (ht * s)),
                bm_cowl.verts.new(p_lo),
                bm_cowl.verts.new(p_mid - blade_norm * (ht * 0.75 * s)),
            ]
            fin_rings.append(ring)

        for i in range(len(fin_rings) - 1):
            ra, rb = fin_rings[i], fin_rings[i + 1]
            for k in range(4):
                nk = (k + 1) % 4
                bm_cowl.faces.new((ra[k], ra[nk], rb[nk], rb[k]))
        bm_cowl.faces.new(list(reversed(fin_rings[0])))
        bm_cowl.faces.new(fin_rings[-1])

    objs.append(_finalize_bmesh("WolverineCowlWings", bm_cowl, mat_cowl_black, smooth=True, solidify=0.0045 * s))

    # B) Fierce Pure-White Glowing Eye Slits angled sharply downward toward nosebridge!
    bm_eyes = bmesh.new()
    for sign in (-1.0, 1.0):
        # Sharp triangular/almond white comic slit conforming cleanly outside black eye-wing
        e_in = head.point(0.460, sign * 0.015 * s, 0.088 * s)
        e_top = head.point(0.550, sign * 0.045 * s, 0.076 * s)
        e_out = head.point(0.520, sign * 0.052 * s, 0.069 * s)
        e_bot = head.point(0.455, sign * 0.033 * s, 0.083 * s)
        fwd_out = (head.basis @ Vector((sign * 0.36, -0.92, 0.08))).normalized()
        pts_f = [p + fwd_out * (0.0048 * s) for p in (e_in, e_top, e_out, e_bot)]
        pts_b = [p - fwd_out * (0.0032 * s) for p in (e_in, e_top, e_out, e_bot)]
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

    # C) Ferocious Snarling Lower-Jaw Grimace (dark mouth cavity + bared white teeth/fangs!)
    bm_mouth = bmesh.new()
    ret = bmesh.ops.create_uvsphere(bm_mouth, u_segments=10, v_segments=6, radius=1.0)
    xf_m = (
        Matrix.Translation(head.point(0.215, 0.0, 0.074 * s))
        @ head.basis.to_4x4()
        @ Matrix.Diagonal((0.030 * s, 0.014 * s, 0.013 * s, 1.0))
    )
    bmesh.ops.transform(bm_mouth, matrix=xf_m, verts=ret["verts"])
    objs.append(_finalize_bmesh("WolverineMouthCavity", bm_mouth, mat_mouth_dark, smooth=True))

    bm_teeth = bmesh.new()
    # Sculpted curved upper and lower snarling teeth bars with feral corner fangs!
    for row_sign, t_row in ((1.0, 0.246), (-1.0, 0.184)):
        for ti, rx_t in enumerate([-0.019, -0.011, -0.0035, 0.0035, 0.011, 0.019]):
            is_fang = abs(rx_t) > 0.014
            fy_t = (0.0835 - abs(rx_t) * 0.26) * s
            h_tooth = (0.0110 if is_fang else 0.0080) * s
            w_tooth = (0.0054 if is_fang else 0.0064) * s
            t_pos = head.point(t_row - row_sign * (0.010 if is_fang else 0.0), rx_t * s, fy_t)
            ret_t = bmesh.ops.create_cube(bm_teeth, size=1.0)
            t_rot = head.basis @ rot_deg(0.0, 0.0, -rx_t * 320.0)
            xf_t = (
                Matrix.Translation(t_pos)
                @ t_rot.to_4x4()
                @ Matrix.Diagonal((w_tooth, 0.0070 * s, h_tooth, 1.0))
            )
            bmesh.ops.transform(bm_teeth, matrix=xf_t, verts=ret_t["verts"])
    objs.append(_finalize_bmesh("WolverineSnarlingTeeth", bm_teeth, mat_teeth, smooth=False, bevel=0.0008 * s))

    return objs


def _build_wolverine_tiger_stripes_and_costume(statue_obj, skel, s, b, mat_blue_armor, mat_black_stripe, mat_crimson, mat_silver_trim):
    """
    Layer crisp 3D comic-book Hero-Tabletop costume overlays onto Wolverine's muscular statue:
      - Bold upturned cobalt-blue shoulder wing-pads flaring off his shoulders
      - Sculpted cobalt-blue flared gauntlet cuffs & iconic V-pointed flared Wolverine boot cuffs
      - Razor-crisp surface-projected black horizontal tiger-stripe wedges along both flanks
      - Sculpted crimson utility belt + raised crimson-and-black circular "X" buckle!
    """
    objs = []
    chest = skel.b("chest")
    abd = skel.b("abdomen")

    # A) Cobalt-Blue Flared Shoulder Wing-Pads + Gauntlet Cuffs + Pointed Boot Cuffs
    bm_blue = bmesh.new()
    for side, sign in [("L", -1.0), ("R", 1.0)]:
        ua = skel.b(f"uarm_{side}")
        fa = skel.b(f"farm_{side}")
        sh = skel.b(f"shin_{side}")

        # Classic Jim Lee / Byrne pointed cobalt-blue shoulder fin-pad flaring up & out over deltoid!
        # Sized cleanly outside Wolverine's heavy 1.38x musculature deltoid cap!
        pad_stations = [
            # (t_chest, rx_mult, fy_f, fy_b, z_lift)
            (0.90, 0.130,  0.095, -0.088, 0.044),  # inner seam on trapezius/collar
            (0.94, 0.192,  0.108, -0.098, 0.062),  # mid deltoid cap crest
            (0.92, 0.252,  0.096, -0.086, 0.082),  # iconic upturned flared wing!
            (0.88, 0.292,  0.056, -0.050, 0.098),  # sharp outer pointed fin flare!
        ]
        pad_grid = []
        for tc, rxm, fyf, fyb, zl in pad_stations:
            row = []
            for ic in range(5):
                u = (ic / 4.0) * 2.0 - 1.0  # -1 (back) .. +1 (front)
                fy = fyb + (fyf - fyb) * (ic / 4.0)
                arch_z = zl + 0.022 * (1.0 - u * u)
                p = chest.point(tc, sign * rxm * b * s, fy * s) + (chest.basis @ Vector((0.0, 0.0, arch_z * s)))
                row.append(bm_blue.verts.new(p))
            pad_grid.append(row)
        _bm_add_quad_grid(bm_blue, pad_grid, closed_u=False)

        # Flared Cobalt-Blue Gauntlet Cuff wrapping lower muscular forearm cleanly
        _add_bone_collar_cuff(
            bm_blue, fa, 0.44, 0.62,
            0.066 * b * s, 0.064 * b * s,
            0.052 * b * s, 0.050 * b * s,
            segs=12, v_front_lift=-0.06, side_flare=-0.08,
        )

        # Iconic Pointed Flared Wolverine Boot Cuff with sweeping side/front wing tips!
        _add_bone_collar_cuff(
            bm_blue, sh, 0.18, 0.36,
            0.078 * b * s, 0.096 * s,
            0.062 * b * s, 0.076 * s,
            segs=14, v_front_lift=-0.12, side_flare=-0.16,
        )

    objs.append(_finalize_bmesh("WolverineBluePadsAndCuffs", bm_blue, mat_blue_armor, smooth=True, solidify=0.011 * s))

    # B) Crisp Surface-Projected Black Horizontal Tiger-Stripe Wedges on Both Flanks!
    # Guarantees razor-sharp comic tiger stripes even after mobile 3400-tri decimation!
    bm_stripes = bmesh.new()
    stripe_defs = [
        # (bone, t_center, height_t, fy_start, fy_end, half_w_start, half_w_end)
        (chest, 0.56, 0.095, -0.085,  0.078, 0.016, 0.005),
        (chest, 0.28, 0.092, -0.078,  0.072, 0.015, 0.005),
        (abd,   0.74, 0.145, -0.068,  0.066, 0.014, 0.004),
        (abd,   0.42, 0.135, -0.062,  0.062, 0.013, 0.004),
    ]
    for sign in (-1.0, 1.0):
        for bn, tc, ht, fy0, fy1, r0, r1 in stripe_defs:
            pts = []
            rads = []
            n_steps = 7
            for k in range(n_steps):
                f = k / float(n_steps - 1)
                fy_cur = fy0 + (fy1 - fy0) * f
                # Gently angle stripe slightly downward toward front abs like classic Jim Lee stripes!
                t_cur = tc - 0.06 * f
                # Cast ray from outside flank cleanly inward toward torso spine
                ro = bn.point(t_cur, sign * 0.25 * b * s, fy_cur * s)
                tgt = bn.point(t_cur, 0.0, fy_cur * 0.45 * s)
                ps, _ = _project_to_statue(statue_obj, ro, (tgt - ro).normalized(), normal_offset=0.0032 * s)
                pts.append(ps)
                # Broad on flank tapering to razor claw-tip point on front/back!
                taper = math.sin(f * math.pi) ** 0.55
                rads.append(max(0.0030 * s, (r0 * (1.0 - f) + r1 * f) * (0.45 + 0.65 * taper) * s))
            _bm_add_swept_tube(bm_stripes, pts, rads, segs=5, cap_ends=True)

    objs.append(_finalize_bmesh("WolverineTigerStripes", bm_stripes, mat_black_stripe, smooth=True))

    # C) Crimson Utility Belt + Side Pouches + Raised Crimson-and-Black Circular "X" Buckle!
    bm_belt = bmesh.new()
    _add_bone_collar_cuff(
        bm_belt, abd, -0.06, 0.16,
        0.144 * b * s, 0.124 * b * s,
        0.140 * b * s, 0.120 * b * s,
        segs=18, v_front_lift=-0.05,
    )
    objs.append(_finalize_bmesh("WolverineCrimsonBelt", bm_belt, mat_crimson, smooth=True, solidify=0.012 * s))

    # Small rugged tactical crimson belt pouches along both hips
    for sign in (-1.0, 1.0):
        for pi, (ang_deg, pw) in enumerate([(42, 0.036), (78, 0.038)]):
            a = math.radians(sign * ang_deg)
            p_pos = abd.point(0.04, math.sin(a) * 0.152 * b * s, math.cos(a) * 0.130 * b * s)
            p_rot = abd.basis @ rot_deg(0.0, 0.0, -sign * ang_deg)
            objs.append(add_faceted_box(
                f"WolverinePouch_{'L' if sign < 0 else 'R'}_{pi}",
                p_pos, (pw * s, 0.022 * s, 0.042 * s),
                p_rot, mat_crimson, bevel=0.004 * s, smooth=False,
            ))

    # Iconic Raised Circular Crimson-and-Black "X" Buckle right at front waist center!
    buckle_center = abd.point(0.04, 0.0, 0.130 * b * s)
    # Local +Z points straight forward (-Y of abd) so cylinder face faces forward!
    buckle_basis = _basis_from_z(abd.basis @ Vector((0.0, -1.0, 0.0)), abd.basis @ Vector((0.0, 0.0, 1.0)))
    buck_fwd = abd.basis @ Vector((0.0, -1.0, 0.0))

    # Outer bold crimson circular buckle housing
    objs.append(add_faceted_cylinder(
        "WolverineXBuckleRim", buckle_center,
        0.046 * s, 0.044 * s, 0.020 * s,
        buckle_basis, mat_crimson, segs=18, bevel=0.003 * s, smooth=True,
    ))
    # Recessed jet-black circular inner disc
    objs.append(add_faceted_cylinder(
        "WolverineXBuckleDisc", buckle_center + buck_fwd * (0.005 * s),
        0.036 * s, 0.036 * s, 0.016 * s,
        buckle_basis, mat_black_stripe, segs=16, bevel=0.0015 * s, smooth=True,
    ))
    # Proud raised beveled crimson "X" bars crossing the black disc!
    for xi, roll_deg in enumerate([45.0, -45.0]):
        x_rot = abd.basis @ rot_deg(0.0, roll_deg, 0.0)
        objs.append(add_faceted_box(
            f"WolverineXBuckleBar_{xi}",
            buckle_center + buck_fwd * (0.013 * s),
            (0.068 * s, 0.012 * s, 0.014 * s),
            x_rot, mat_crimson, bevel=0.002 * s, smooth=False,
        ))
    # Subtle metallic silver outer rim ring accent around the X-buckle
    objs.append(add_faceted_cylinder(
        "WolverineXBuckleRing", buckle_center - buck_fwd * (0.002 * s),
        0.050 * s, 0.048 * s, 0.012 * s,
        buckle_basis, mat_silver_trim, segs=18, bevel=0.002 * s, smooth=True,
    ))

    return objs


def _build_wolverine_adamantium_claws_and_slash(skel, s, b, mat_adamantium, mat_slash_arc, mat_slash_core):
    """
    Sculpt 6 gleaming silver-chrome Adamantium claws (3 long tapered curved blades per fist)
    extending cleanly from raised metallic knuckle housings on BOTH hands, PLUS a sweeping
    translucent icy-silver/gold triple-claw energy slash arc in front of his striking right claws!
    """
    objs = []
    bm_claws = bmesh.new()

    right_claw_roots = []
    right_claw_tips = []
    right_punch_dir = None
    right_across_dir = None
    right_palm_dir = None

    for side, sign in [("L", -1.0), ("R", 1.0)]:
        ha = skel.b(f"hand_{side}")
        # Punch direction = along clenched fist (+t direction = hand.basis @ (0, 0, -1))
        punch_dir = (ha.end - ha.start).normalized()
        across_dir = (ha.basis @ Vector((1.0, 0.0, 0.0))).normalized()   # across knuckles
        palm_dir = (ha.basis @ Vector((0.0, -1.0, 0.0))).normalized()    # toward curled palm (+fy)

        if side == "R":
            right_punch_dir = punch_dir
            right_across_dir = across_dir
            right_palm_dir = palm_dir

        # 3 claws per fist: outer-left, center (slightly longest!), outer-right
        claw_specs = [
            (-0.023 * b, 0.250, -0.055),
            ( 0.000,     0.282,  0.000),
            ( 0.023 * b, 0.250,  0.055),
        ]
        for ci, (rx_off, c_len, splay_rad) in enumerate(claw_specs):
            # 1. Raised cylindrical metallic Adamantium knuckle-housing port on back of fist!
            port_pos = ha.point(0.68, rx_off * s, -0.018 * s)
            port_basis = _basis_from_z(punch_dir, palm_dir)
            objs.append(add_faceted_cylinder(
                f"WolverineClawPort_{side}_{ci}",
                port_pos, 0.0085 * s, 0.0072 * s, 0.022 * s,
                port_basis, mat_adamantium, segs=8, bevel=0.0012 * s, smooth=True,
            ))

            # 2. Long tapered curved diamond-section razor Adamantium blade!
            blade_dir = (punch_dir + across_dir * splay_rad).normalized()
            n_stations = 7
            pts = []
            w_dirs = []
            t_dirs = []
            h_ws = []
            h_ts = []
            for k in range(n_stations):
                f = k / float(n_stations - 1)
                dist = (0.008 + f * c_len) * s
                # Subtle menacing comic claw curve dipping gently toward palm_dir!
                curve_off = (f ** 1.85) * 0.036 * s
                p = port_pos + blade_dir * dist + palm_dir * curve_off
                pts.append(p)
                # Blade width lies in the (punch, palm) plane for crisp katana-like silhouette!
                w_dirs.append(palm_dir)
                t_dirs.append(across_dir)
                # Broad sturdy base tapering cleanly to a needle-sharp Adamantium tip!
                hw = (0.0078 * (1.0 - 0.84 * (f ** 1.45)) + 0.0010) * s
                ht = (0.0040 * (1.0 - 0.82 * (f ** 1.35)) + 0.0007) * s
                h_ws.append(hw)
                h_ts.append(ht)

            _bm_add_blade_ribbon(bm_claws, pts, w_dirs, t_dirs, h_ws, h_ts, cap_ends=True)

            if side == "R":
                right_claw_roots.append(pts[2])
                right_claw_tips.append(pts[-1])

    # Crisp flat-faceted metallic blades catch dazzling Hero-Tabletop chrome edge reflections!
    objs.append(_finalize_bmesh("WolverineAdamantiumClaws", bm_claws, mat_adamantium, smooth=False))

    # 3. Translucent Icy-Silver/Gold Triple-Claw Energy Slash Arc sweeping in front of RIGHT claws!
    # Build 3 parallel swept curved slash crescent ribbons trailing diagonally from upper-right-front
    # directly into the 3 striking right-hand Adamantium claw tips!
    bm_arc = bmesh.new()
    bm_core = bmesh.new()

    # Define sweep plane orthogonal to `right_across_dir` so all 3 slash arcs run crisply parallel!
    e1 = right_punch_dir - right_across_dir * right_punch_dir.dot(right_across_dir)
    e1 = e1.normalized()
    # Trail sweep swings back-up-right (where Wolverine's berserker right slash started!)
    trail_hint = Vector((0.76, 0.08, 0.64)).normalized()
    e2 = trail_hint - right_across_dir * trail_hint.dot(right_across_dir) - e1 * trail_hint.dot(e1)
    if e2.length < 1e-4:
        e2 = right_palm_dir
    else:
        e2.normalize()
    arc_normal = e1.cross(e2).normalized()

    # Center of slash sweep arc behind/above right fist so arc sweeps cleanly right through the 3 claw tips!
    mid_tip = right_claw_tips[1]
    mid_root = right_claw_roots[1]
    sweep_r = 0.34 * s
    arc_center = mid_tip - e1 * sweep_r

    for ci, spacing_idx in enumerate([-1.0, 0.0, 1.0]):
        # Align each ribbon offset directly with its corresponding right Adamantium claw!
        claw_off = right_across_dir * (spacing_idx * 0.032 * b * s)
        r_ribbon = sweep_r + (0.022 * s if ci == 1 else 0.0)

        # Sweep from theta = +108 deg (upper-right-front start) down to theta = -14 deg (leading claw flare!)
        n_steps = 15
        c_pts = []
        w_dirs = []
        t_dirs = []
        h_ws = []
        h_ts = []

        core_pts = []
        core_rads = []

        for k in range(n_steps):
            u = k / float(n_steps - 1)  # 0 = trailing tail, 1 = blazing leading tip past claws
            ang = math.radians(104.0 * (1.0 - u) - 16.0 * u)
            radial = (e1 * math.cos(ang) + e2 * math.sin(ang)).normalized()
            # Gently spiral outward slightly toward the striking impact crest for comic speed energy!
            rad_cur = r_ribbon * (0.86 + 0.18 * (u ** 0.85))
            pt = arc_center + claw_off + radial * rad_cur
            c_pts.append(pt)
            w_dirs.append(radial)
            t_dirs.append(arc_normal)

            # Broad dramatic crescent width peaking right near the striking right claws!
            env = math.sin(u * math.pi) ** 0.72 * (0.35 + 0.65 * u)
            hw = (0.004 + (0.036 if ci == 1 else 0.028) * env) * s
            ht = (0.0025 + 0.0045 * env) * s
            h_ws.append(hw)
            h_ts.append(ht)

            # Bright leading-edge silver-gold glint core thread along outer arc crest
            if u > 0.22:
                core_pts.append(pt + radial * (hw * 0.65))
                core_rads.append((0.0042 * math.sin(((u - 0.22) / 0.78) * math.pi) + 0.0014) * s)

        _bm_add_blade_ribbon(bm_arc, c_pts, w_dirs, t_dirs, h_ws, h_ts, cap_ends=True)
        _bm_add_swept_tube(bm_core, core_pts, core_rads, segs=5, cap_ends=True)

    objs.append(_finalize_bmesh("WolverineTripleSlashArc", bm_arc, mat_slash_arc, smooth=True))
    objs.append(_finalize_bmesh("WolverineSlashCoreGlint", bm_core, mat_slash_core, smooth=True))
    return objs


def _build_wolverine_ibeam_rock_plinth(skel, s, mat_rock, mat_steel, mat_slash_glow):
    """
    Build Wolverine's Slashed Industrial Steel I-Beam & Cracked Rock Diorama Plinth:
      - Flat bottom resting cleanly at Z = 0.0 after grounding, footprint strictly <= 0.335
      - Craggy dark cracked concrete/basalt rock supporting BOTH crouching boots solidly
      - Heavy angled industrial steel I-beam jutting diagonally under his forward left boot
      - 3 gleaming freshly-slashed glowing Adamantium claw gouge scars cut right across the steel flange!
      - Sheared twisted steel rebar rods emerging from the fractured concrete!
    """
    objs = []
    foot_L = skel.b("foot_L")
    foot_R = skel.b("foot_R")

    sole_L_z = min(foot_L.start.z, foot_L.end.z) - 0.024 * s
    sole_R_z = min(foot_R.start.z, foot_R.end.z) - 0.024 * s
    z_floor = min(sole_L_z, sole_R_z) - 0.082

    rock_objs = []
    # 1. Central cracked concrete/granite tactical rock foundation (strictly inside r <= 0.33)
    rock_objs.append(add_sculpted_rock_mound(
        "WolvRockMain", (0.02, -0.02, z_floor), (0.315, 0.305, 0.095), mat_rock, seed=19,
    ))
    # Raised rock shelf directly supporting right crouched boot
    r_boot_h = max(0.065, (sole_R_z - z_floor) + 0.018)
    rock_objs.append(add_sculpted_rock_mound(
        "WolvRockShelfR", (foot_R.mid.x * 0.85, foot_R.mid.y * 0.85, z_floor),
        (0.185, 0.180, r_boot_h), mat_rock, seed=31,
    ))
    # Front-left fractured concrete anchor cradling the angled steel I-beam
    l_boot_h = max(0.070, (sole_L_z - z_floor) + 0.008)
    rock_objs.append(add_sculpted_rock_mound(
        "WolvRockAnchorL", (foot_L.mid.x * 0.82, foot_L.mid.y * 0.78, z_floor),
        (0.190, 0.175, l_boot_h * 0.90), mat_rock, seed=47,
    ))
    # Angular beveled fractured concrete slab embedded into the rubble
    rock_objs.append(add_faceted_box(
        "WolvConcreteSlab", (0.04, 0.06, z_floor + 0.042), (0.38, 0.28, 0.072),
        rot_deg(4, -5, 22), mat_rock, bevel=0.010, smooth=False,
    ))
    _clamp_plinth_xy(rock_objs, max_radius=0.330, z_floor=z_floor)

    # Cavity-wash vertex paint cracked industrial concrete & granite rubble
    c_granite = hex_to_srgb("#3e434c")
    c_concrete = hex_to_srgb("#666c75")
    c_char = hex_to_srgb("#22252b")

    def paint_wolv_rock(wpos, wnorm):
        n = math.sin(wpos.x * 24.0 + wpos.y * 19.0) * math.cos(wpos.z * 28.0 - wpos.x * 11.0)
        col = lerp_rgb(c_granite, c_concrete, 0.28 + 0.42 * max(0.0, wnorm.z) + 0.18 * n)
        crack = abs(math.sin(wpos.x * 21.0 + math.sin(wpos.y * 14.0) * 1.5))
        if crack < 0.09:
            col = lerp_rgb(col, c_char, 0.62)
        return col

    for ro in rock_objs:
        paint_statue_vertex_colors(ro, paint_wolv_rock, cavity_strength=0.58)
    objs.extend(rock_objs)

    # 2. Heavy Angled Slashed Industrial Steel I-Beam jutting diagonally right under left boot!
    # Endpoints cleanly inside r <= 0.32 so flanges fit comfortably within r <= 0.335!
    # Positioned so left crouched boot plants solidly onto upper flange at t ~ 0.21!
    beam_p0 = Vector((-0.245, -0.155, max(z_floor + 0.042, sole_L_z - 0.052)))
    beam_p1 = Vector(( 0.145, -0.235, sole_L_z + 0.060))
    # Compute beam center right beneath foot_L so left boot plants solidly onto upper flange!
    bm_beam = bmesh.new()
    u_ax, v_ax, z_ax = _bm_add_ibeam(
        bm_beam, beam_p0, beam_p1, Vector((0.0, 0.0, 1.0)),
        flange_w=0.072, beam_h=0.076, thick=0.014, n_segs=6, bend_mid=0.008,
    )
    # 3 Twisted Broken Industrial Rebar Rods bursting out of the concrete rubble!
    rebar_paths = [
        [(-0.22, 0.12, z_floor + 0.03), (-0.25, 0.17, z_floor + 0.09), (-0.21, 0.21, z_floor + 0.14)],
        [( 0.22, -0.14, z_floor + 0.03), ( 0.27, -0.16, z_floor + 0.085), ( 0.25, -0.19, z_floor + 0.135)],
        [( 0.06,  0.22, z_floor + 0.03), ( 0.09,  0.26, z_floor + 0.08),  ( 0.04,  0.28, z_floor + 0.12)],
    ]
    for r_pts in rebar_paths:
        _bm_add_swept_tube(bm_beam, r_pts, [0.0085, 0.0078, 0.0060], segs=6, cap_ends=True)

    beam_obj = _finalize_bmesh("WolvSlashedIBeam", bm_beam, mat_steel, smooth=False)
    _clamp_plinth_xy([beam_obj], max_radius=0.334, z_floor=z_floor)
    objs.append(beam_obj)

    # 3. THREE FRESHLY-SLASHED GLOWING ADAMANTIUM CLAW GOUGE SCARS across the I-beam upper flange!
    # Placed prominently on the exposed front-right upper flange so viewers see shredded hot steel!
    bm_gouges = bmesh.new()
    slash_center = beam_p0.lerp(beam_p1, 0.72) + v_ax * 0.042
    slash_dir = (u_ax * 0.88 + z_ax * 0.48).normalized()
    for gi, g_off in enumerate([-0.022, 0.0, 0.022]):
        gc = slash_center + z_ax * g_off
        g_pts = [
            gc - slash_dir * 0.036 - v_ax * 0.004,
            gc + v_ax * 0.004,
            gc + slash_dir * 0.036 - v_ax * 0.004,
        ]
        _bm_add_swept_tube(bm_gouges, g_pts, [0.0025, 0.0052, 0.0025], segs=5, cap_ends=True)
    objs.append(_finalize_bmesh("WolvBeamSlashScars", bm_gouges, mat_slash_glow, smooth=True))

    return objs, z_floor


def build_hero_wolverine(models_dir, mobile_dir):
    """
    Build & dual-export WizKids Hero-Tabletop WOLVERINE (Berserker Tiger-Stripe):
      - Low, coiled berserker slashing crouch/pounce (~0.92x height, wide 7.5-head brawler build)
      - Bare muscular tan-flesh arms & shoulders + yellow-and-blue X-Men Tiger-Stripe suit
      - Crisp black flank tiger stripes, cobalt shoulder fins/gauntlets/pointed boots, red "X" belt
      - Iconic yellow-and-black Wolverine cowl with twin swept-back ear-fins, white eyes & snarl
      - 6 gleaming silver-chrome Adamantium claws + translucent icy-silver/gold triple-claw slash arc
      - Slashed industrial steel I-beam & cracked rock diorama plinth (Z = 0.0, r <= 0.34)
    """
    clear_scene()
    all_objs = []

    # Stocky compact 7.5-head berserker powerhouse proportions (~0.91x height, 1.24x muscular breadth!)
    s = 0.91
    b = 1.24
    pose = {
        "pelvis_offset": (-0.01, -0.01, -0.22),
        "pelvis_rot": (16, -4, 14),
        "spine_rot": (18, 2, -8),
        "chest_rot": (14, 4, -18),
        "neck_rot": (-16, 0, 6),
        "head_rot": (-28, -4, 10),
        # Coiled berserker crouch: L foot planted high on slashed steel I-beam, R foot braced on rock!
        "hip_L": (-74, 12, -12),
        "knee_L": 102,
        "ankle_L": (-42, 0, 0),
        "hip_R": (-46, -16, 10),
        "knee_R": 80,
        "ankle_R": (-46, 0, 0),
        # Right arm slashing diagonally across/forward; Left arm coiled low & back ready to pounce!
        "shoulder_R": (-94, -44, 24),
        "elbow_R": 50,
        "elbow_twist_R": -28,
        "wrist_R": (6, 0, -8),
        "shoulder_L": (8, 36, -18),
        "elbow_L": 78,
        "elbow_twist_L": 24,
        "wrist_L": (-10, 0, 8),
    }
    skel = HeroSkeleton(scale=s, bulk=b, pose=pose)

    # PBR Materials (Desktop Principled BSDF + Mobile WebGL2 material type hints)
    mat_body = make_pbr_mat(
        "WolvStatueBody", color_hex="#f4c41c",
        metallic=0.05, roughness=0.40, coat=0.18, coat_roughness=0.25,
        sheen=0.16, use_vertex_color=True, mobile_mat_type=0,
    )
    mat_blue_armor = make_pbr_mat(
        "WolvCobaltArmor", color_hex="#1544ad",
        metallic=0.16, roughness=0.34, coat=0.32, coat_roughness=0.22,
        mobile_mat_type=0,
    )
    mat_cowl_black = make_pbr_mat(
        "WolvCowlBlack", color_hex="#10131a",
        metallic=0.10, roughness=0.28, coat=0.40, coat_roughness=0.20,
        mobile_mat_type=2,
    )
    mat_crimson = make_pbr_mat(
        "WolvCrimsonBelt", color_hex="#cf1d25",
        metallic=0.12, roughness=0.34, coat=0.30,
        mobile_mat_type=0,
    )
    mat_adamantium = make_pbr_mat(
        "WolvAdamantiumChrome", color_hex="#e4edf7",
        metallic=0.96, roughness=0.10, coat=0.48, coat_roughness=0.08,
        mobile_mat_type=1,
    )
    mat_steel = make_pbr_mat(
        "WolvIndustrialSteel", color_hex="#4e5866",
        metallic=0.86, roughness=0.34, coat=0.14,
        mobile_mat_type=1,
    )
    mat_rock = make_pbr_mat(
        "WolvCrackedRock", color_hex="#4b5059",
        metallic=0.04, roughness=0.84, coat=0.04,
        use_vertex_color=True, mobile_mat_type=0,
    )
    mat_eye_glow = make_pbr_mat(
        "WolvWhiteEyeSlits", color_hex="#f8fbff",
        metallic=0.0, roughness=0.10, coat=0.70,
        emission_hex="#e6f2ff", emission_strength=2.2, mobile_mat_type=3,
    )
    mat_teeth = make_pbr_mat(
        "WolvSnarlTeeth", color_hex="#f5f3e8",
        metallic=0.02, roughness=0.22, coat=0.45, mobile_mat_type=0,
    )
    mat_mouth_dark = make_pbr_mat(
        "WolvMouthDark", color_hex="#26080c",
        metallic=0.0, roughness=0.65, mobile_mat_type=0,
    )
    mat_slash_arc = make_pbr_mat(
        "WolvTripleSlashArc", color_hex="#f4f0d8",
        metallic=0.08, roughness=0.12, coat=0.65,
        emission_hex="#c8e6ff", emission_strength=2.2, alpha=0.58,
        mobile_mat_type=4,
    )
    mat_slash_core = make_pbr_mat(
        "WolvSlashCoreGlint", color_hex="#fff9e0",
        metallic=0.0, roughness=0.08,
        emission_hex="#ffe89c", emission_strength=4.2, mobile_mat_type=3,
    )
    mat_slash_glow = make_pbr_mat(
        "WolvBeamHotGouge", color_hex="#ffd080",
        metallic=0.35, roughness=0.18,
        emission_hex="#ff7b24", emission_strength=3.6, mobile_mat_type=3,
    )

    # 1. Seamless Heavy-Muscled Voxel-Remeshed Compact Brawler Statue
    statue = build_anatomical_statue(
        "WolverineBodySculpt",
        skel,
        cfg={
            "musculature": 1.38,
            "lean": 1.06,
            "include_head": True,
            "include_boots": True,
            "voxel_size": 0.0064,
            "smooth_iters": 6,
            "decimate_ratio": 0.34,
            "hands": {"L": "fist", "R": "fist"},
        },
        mat=mat_body,
    )
    all_objs.append(statue)
    bpy.context.view_layer.update()

    # 2. Classic Comic X-Men Yellow-and-Blue Tiger-Stripe Tampo Paint + Bare Muscular Tan Arms!
    YELLOW = hex_to_srgb("#f4c41c")
    YELLOW_HI = hex_to_srgb("#ffd840")
    COBALT = hex_to_srgb("#1544ad")
    COBALT_DARK = hex_to_srgb("#0d2c7a")
    BLACK = hex_to_srgb("#0e1017")
    CRIMSON = hex_to_srgb("#cf1d25")
    SKIN = hex_to_srgb("#d8986c")
    SKIN_HAIR = hex_to_srgb("#7a5036")
    STUBBLE = hex_to_srgb("#946244")

    chest = skel.b("chest")
    abd = skel.b("abdomen")
    pelv = skel.b("pelvis")
    head = skel.b("head")

    def paint_wolverine(wpos, wnorm):
        bname, bt, _ = skel.closest_bone(wpos)
        t_c, rx_c, fy_c = chest.world_to_local(wpos)
        t_a, rx_a, fy_a = abd.world_to_local(wpos)
        t_h, rx_h, fy_h = head.world_to_local(wpos)

        # Unmistakable Wolverine Cowl: yellow crown/nape, black mask wings, exposed snarling flesh jaw!
        if bname == "head":
            # Exposed tan flesh lower jaw/mouth/chin beneath cowl nose-tip opening
            if fy_h > 0.020 * s and t_h < 0.35 and abs(rx_h) < 0.048 * s:
                # Subtle rugged dark-brown jaw stubble along chin/lower cheek
                if t_h < 0.16 or abs(rx_h) > 0.032 * s:
                    return lerp_rgb(SKIN, STUBBLE, 0.42)
                return SKIN
            # Black mask cheek/eye-wing contour band wrapping from nose-sides back to temples
            if 0.34 < t_h < 0.68 and abs(rx_h) > 0.011 * s and fy_h > -0.022 * s:
                return BLACK
            return YELLOW

        # Muscular yellow cowl neck collar blending cleanly from skull to chest
        if bname == "neck":
            if fy_h > 0.028 * s and t_h > -0.08:
                return SKIN
            return YELLOW

        # Bare muscular tan-flesh arms & shoulders with cobalt-blue shoulder wing seam!
        if bname.startswith("uarm"):
            if abs(rx_c) < 0.188 * b * s and 0.62 < t_c < 1.05 and bt < 0.22:
                return COBALT
            if abs(rx_c) < 0.165 * b * s and t_c <= 0.62 and bt < 0.18:
                return YELLOW
            return SKIN

        # Bare hairy muscular upper forearms transitioning crisply into cobalt-blue gauntlets!
        if bname.startswith("farm"):
            if bt >= 0.46:
                return COBALT_DARK if bt < 0.52 else COBALT
            # Subtle Logan forearm hair stipple texture on outer forearm
            hair_n = 0.5 + 0.5 * math.sin(wpos.x * 95.0) * math.cos(wpos.y * 88.0 + wpos.z * 92.0)
            return lerp_rgb(SKIN, SKIN_HAIR, 0.22 * hair_n)

        # Clenched cobalt-blue gauntleted fists
        if bname.startswith("hand"):
            return COBALT

        # Canary-gold torso with bold black horizontal tiger stripes along BOTH flanks & ribs!
        if bname == "chest":
            # Cobalt shoulder yoke trim along extreme upper outer delts
            if t_c > 0.80 and abs(rx_c) > 0.135 * b * s:
                return COBALT
            # Crisp black tiger-stripe bands biting inward from ribs/flanks!
            if abs(rx_c) > 0.068 * b * s:
                if (0.48 < t_c < 0.62) or (0.20 < t_c < 0.34):
                    return BLACK
            return lerp_rgb(YELLOW, YELLOW_HI, max(0.0, wnorm.z) * 0.28)

        # Canary-gold abdomen with lower black flank stripes + crimson belt + cobalt trunks!
        if bname == "abdomen":
            if -0.10 < t_a < 0.18:
                return CRIMSON
            if abs(rx_a) > 0.056 * b * s:
                if (0.62 < t_a < 0.84) or (0.30 < t_a < 0.50):
                    return BLACK
            return YELLOW

        # Bold cobalt-blue comic superhero V-cut trunks!
        if bname == "pelvis":
            if t_a > 0.02 and t_a < 0.20:
                return CRIMSON
            return COBALT

        # Canary-gold muscular thighs transitioning cleanly out of cobalt-blue trunks!
        if bname.startswith("thigh"):
            t_p, rx_p, fy_p = pelv.world_to_local(wpos)
            # Classic comic angled V-cut leg-line for blue trunks
            if bt < 0.18 - 0.06 * abs(fy_p / (0.08 * s)):
                return COBALT
            return lerp_rgb(YELLOW, YELLOW_HI, max(0.0, wnorm.z) * 0.25)

        # Canary-gold upper shins + bold cobalt-blue flared pointed Wolverine boots!
        if bname.startswith("shin"):
            sh_b = skel.b(bname)
            ts, rxs, fys = sh_b.world_to_local(wpos)
            # Angled V-peak boot cuff line dipping cleanly on front shin
            boot_line = 0.28 - 0.08 * max(0.0, fys / (0.055 * s))
            if ts >= boot_line:
                return COBALT_DARK if ts < boot_line + 0.06 else COBALT
            return YELLOW

        if bname.startswith("foot"):
            return COBALT_DARK if wnorm.z < -0.45 else COBALT

        return YELLOW

    paint_statue_vertex_colors(statue, paint_wolverine, cavity_strength=0.50)

    # 3. Unmistakable Wolverine Cowl (Swept-Back Ear-Fins, Glowing White Eyes, Snarling Teeth)
    all_objs.extend(_build_wolverine_cowl_and_snarl(
        head, s, mat_cowl_black, mat_eye_glow, mat_teeth, mat_mouth_dark,
    ))

    # 4. Sculpted Cobalt Shoulder Wing-Pads, Boot/Gauntlet Cuffs, Crisp 3D Tiger Stripes & Red X-Buckle
    all_objs.extend(_build_wolverine_tiger_stripes_and_costume(
        statue, skel, s, b, mat_blue_armor, mat_cowl_black, mat_crimson, mat_adamantium,
    ))

    # 5. 6 Gleaming Chrome Adamantium Claws + Translucent Icy-Silver/Gold Triple-Claw Energy Slash Arc
    all_objs.extend(_build_wolverine_adamantium_claws_and_slash(
        skel, s, b, mat_adamantium, mat_slash_arc, mat_slash_core,
    ))

    # 6. Slashed Industrial Steel I-Beam & Cracked Rock Diorama Plinth (r <= 0.34, Z = 0.0)
    plinth_objs, _ = _build_wolverine_ibeam_rock_plinth(skel, s, mat_rock, mat_steel, mat_slash_glow)
    all_objs.extend(plinth_objs)

    bpy.context.view_layer.update()
    ground_scene_objects(all_objs, target_min_z=0.0)
    export_hero_dual("hero_wolverine", all_objs, models_dir, mobile_dir, mobile_target_tris=3400)


# ===========================================================================
# 2. VILLAIN LOKI — ASGARDIAN SORCERER-TRICKSTER MINIATURE
# ===========================================================================

def _build_loki_horned_helmet_face_and_hair(head, chest, s, mat_gold, mat_hair, mat_eye_emerald, mat_lip_smirk):
    """
    Sculpt Loki's iconic regal head ensemble:
      - Sleek metallic gold Asgardian brow circlet/tiara-helm with sharp brow V-peak & cheek guards
      - TWO UNMISTAKABLE LONG SWEEPING GRACEFULLY CURVED GOLDEN HORNS soaring high above his head
      - Piercing glowing emerald-green sorcerer eyes, mischievously arched dark brows & sly smirk
      - 12 sleek dark slicked-back shoulder-length hair locks cascading beneath the back of his helm
    """
    objs = []

    # A) Metallic Gold Open-Face Asgardian Tiara-Helm & Cheek/Temple Guards
    bm_helm = bmesh.new()
    u_segs = 24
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

            # Iconic Asgardian open-face brow tiara rim:
            # sharp regal V-peak dipping between eyebrows, arching over eyes, sleek angular side temple guards!
            if abs_th < 0.42:
                u = abs_th / 0.42
                t_rim = 0.495 + 0.115 * (u ** 0.90)
            elif abs_th < 1.25:
                u = (abs_th - 0.42) / (1.25 - 0.42)
                t_rim = 0.610 - 0.275 * math.sin(u * math.pi)
            else:
                u = (abs_th - 1.25) / (math.pi - 1.25)
                t_rim = 0.565 - 0.085 * u

            # Sleek open-crown circlet/helm hugging forehead & upper skull dome
            t_top = 1.065 - 0.050 * (abs_th / math.pi)
            t_val = t_rim + (t_top - t_rim) * (vf ** 0.88)

            dome_r = math.cos(vf * math.pi * 0.47)
            rx_rad = (0.074 * s) * (0.16 + 0.84 * dome_r)
            fy_rad = (0.089 * s) * (0.16 + 0.84 * dome_r)
            brow_flare = 1.0 + 0.075 * ((1.0 - vf) ** 2.0) * max(0.0, c_th)

            rx = s_th * rx_rad * brow_flare
            fy = c_th * fy_rad * brow_flare + 0.002 * s
            ring.append(bm_helm.verts.new(head.point(t_val, rx, fy)))
        grid.append(ring)

    _bm_add_quad_grid(bm_helm, grid, closed_u=True)
    # Close crown apex cleanly
    apex = bm_helm.verts.new(head.point(1.085, 0.0, -0.004 * s))
    top_ring = grid[-1]
    for iu in range(u_segs):
        niu = (iu + 1) % u_segs
        bm_helm.faces.new((top_ring[iu], top_ring[niu], apex))

    # Central sculpted Asgardian golden crown ridge crest running from brow V-peak over crown
    crest_pts = [
        head.point(0.495, 0.0, 0.097 * s),
        head.point(0.660, 0.0, 0.098 * s),
        head.point(0.860, 0.0, 0.077 * s),
        head.point(1.055, 0.0, 0.030 * s),
        head.point(1.090, 0.0, -0.032 * s),
        head.point(0.930, 0.0, -0.082 * s),
    ]
    _bm_add_swept_tube(bm_helm, crest_pts, [0.0045 * s, 0.0085 * s, 0.0095 * s, 0.0088 * s, 0.0075 * s, 0.0055 * s], segs=6)

    objs.append(_finalize_bmesh("LokiGoldenHelmet", bm_helm, mat_gold, smooth=True, solidify=0.0095 * s))

    # B) TWO UNMISTAKABLE LONG SWEEPING GRACEFULLY CURVED GOLDEN HORNS!
    bm_horns = bmesh.new()
    for side, sign in [("L", -1.0), ("R", 1.0)]:
        # Sculpted fluted golden mounting collar boss at upper temple
        root_local = head.point(0.71, sign * 0.048 * s, 0.056 * s)
        p0 = root_local
        # Sweep boldly FORWARD and OUTWARD, then soar GRACEFULLY HIGH UPWARD & subtly backward!
        p1 = head.point(0.90, sign * 0.132 * s,  0.172 * s)
        p2 = head.point(2.12, sign * 0.214 * s,  0.118 * s)
        p3 = head.point(3.06, sign * 0.184 * s, -0.048 * s)

        horn_pts = _cubic_bezier(p0, p1, p2, p3, steps=16)
        horn_rads = []
        for i in range(len(horn_pts)):
            f = i / float(len(horn_pts) - 1)
            # Flared sturdy metallic root collar -> sweeping regal mid-horn -> razor-graceful tip!
            collar_boost = 0.006 * math.exp(-((f / 0.09) ** 2))
            r = (0.0225 * ((1.0 - f) ** 0.92) + 0.0026 + collar_boost) * s
            horn_rads.append(r)

        # Fluted 8-sided ridge profile catches crisp metallic gold highlights along the full sweep!
        _bm_add_swept_tube(
            bm_horns, horn_pts, horn_rads,
            segs=8, cap_ends=True, rx_scale=0.88, flute_amp=0.10, flute_freq=4.0,
        )

    objs.append(_finalize_bmesh("LokiGoldenHorns", bm_horns, mat_gold, smooth=True))

    # C) Piercing Emerald Eyes + Mischievously Arched Dark Brows + Subtle Aristocratic Sly Smirk!
    bm_eyes = bmesh.new()
    for sign in (-1.0, 1.0):
        ec = head.point(0.462, sign * 0.0245 * s, 0.0755 * s)
        ret = bmesh.ops.create_uvsphere(bm_eyes, u_segments=8, v_segments=6, radius=1.0)
        e_rot = head.basis @ rot_deg(2, sign * -8, sign * 18)
        xf = Matrix.Translation(ec) @ e_rot.to_4x4() @ Matrix.Diagonal((0.0115 * s, 0.0060 * s, 0.0052 * s, 1.0))
        bmesh.ops.transform(bm_eyes, matrix=xf, verts=ret["verts"])
    objs.append(_finalize_bmesh("LokiEmeraldEyes", bm_eyes, mat_eye_emerald, smooth=True))

    # Mischievous asymmetrical sly smirk curve on pale aristocratic mouth!
    bm_smirk = bmesh.new()
    smirk_pts = [
        head.point(0.222, -0.020 * s, 0.075 * s),
        head.point(0.218, -0.006 * s, 0.080 * s),
        head.point(0.224,  0.008 * s, 0.079 * s),
        head.point(0.244,  0.023 * s, 0.071 * s),  # iconic upturned right-corner Trickster smirk!
    ]
    _bm_add_swept_tube(bm_smirk, smirk_pts, [0.0026 * s, 0.0034 * s, 0.0032 * s, 0.0024 * s], segs=5)
    objs.append(_finalize_bmesh("LokiSlySmirk", bm_smirk, mat_lip_smirk, smooth=True))

    # D) 12 Sleek Dark Slicked-Back Shoulder-Length Hair Locks + Arched Dark Brows
    bm_hair = bmesh.new()
    # Sleek aristocratic eyebrows (right brow subtly arched higher for trickster expression!)
    for sign, arch in [(-1.0, 0.0), (1.0, 0.016)]:
        b_pts = [
            head.point(0.505, sign * 0.008 * s, 0.082 * s),
            head.point(0.538 + arch, sign * 0.026 * s, 0.079 * s),
            head.point(0.525 + arch * 0.6, sign * 0.042 * s, 0.070 * s),
        ]
        _bm_add_swept_tube(bm_hair, b_pts, [0.0038 * s, 0.0044 * s, 0.0030 * s], segs=5)

    # 12 slicked-back wavy jet-black locks flowing out from under back & sides of his golden helm!
    for hi in range(12):
        u = hi / 11.0
        theta = 0.44 * math.pi + u * 1.12 * math.pi  # wraps smoothly from left temple around nape to right temple
        s_th = math.sin(theta)
        c_th = math.cos(theta)  # negative = back of head

        p_root = head.point(0.50 + 0.05 * math.sin(u * math.pi), s_th * 0.062 * s, c_th * 0.074 * s)
        strand_len = (0.21 + 0.08 * math.sin(u * math.pi) + 0.025 * math.cos(hi * 1.9)) * s

        pts = []
        rads = []
        for k in range(6):
            f = k / 5.0
            # Sleek slicked-back sweep curling gracefully just past his collar & trapezius
            drop = Vector((0.0, 0.0, -strand_len * (0.86 * f + 0.14 * f * f)))
            sweep_back = Vector((s_th * 0.048 * f, 0.078 * (f ** 1.15), 0.0)) * s
            curl = Vector((
                math.sin(f * math.pi * 1.5 + hi) * 0.010 * f,
                math.cos(f * math.pi * 1.3 + hi * 0.7) * 0.012 * f,
                0.0,
            )) * s
            pts.append(p_root + drop + sweep_back + curl)
            rads.append((0.0145 * (1.0 - 0.74 * (f ** 1.25)) + 0.0022) * s)
        _bm_add_swept_tube(bm_hair, pts, rads, segs=6, cap_ends=True)

    objs.append(_finalize_bmesh("LokiDarkHair", bm_hair, mat_hair, smooth=True))
    return objs


def _build_loki_royal_armor_and_coat(skel, s, b, mat_gold, mat_emerald_cloth, mat_emerald_gem):
    """
    Sculpt Loki's regal Asgardian gold armor trim & split emerald royal tunic coat-tails:
      - Sculpted metallic gold Chest V-Plate, layered diagonal gold ribs & royal gorget collar
      - Sleek upturned layered metallic gold Asgardian Pauldrons
      - Ornate gold waist belt with central faceted emerald medallion buckle
      - Armored gold-trimmed forearm bracers & high V-pointed gold-trimmed Asgardian boot cuffs
      - Twin ornate golden shoulder cape clasps + draped gold catenary clasp chain
      - Sculpted split draped emerald tunic coat-tails / front pointed tabard with gold borders
    """
    objs = []
    chest = skel.b("chest")
    abd = skel.b("abdomen")
    pelv = skel.b("pelvis")

    # A) Metallic Gold Chest V-Plate, Layered Ribs, Pauldrons, Belt, Bracer & Boot Trim!
    bm_gold = bmesh.new()

    # 1. Sweeping Regal Gold Chest V-Plate & Ribbed Asgardian Harness framing chest!
    for sign in (-1.0, 1.0):
        # Main iconic V-chevron armor band sweeping from sternum apex up over clavicles
        v_main = [
            chest.point(0.24, 0.0, 0.116 * s),
            chest.point(0.46, sign * 0.056 * b * s, 0.118 * s),
            chest.point(0.70, sign * 0.118 * b * s, 0.098 * s),
            chest.point(0.90, sign * 0.156 * b * s, 0.046 * s),
            chest.point(0.88, sign * 0.148 * b * s, -0.056 * s),
            chest.point(0.56, sign * 0.098 * b * s, -0.104 * s),
        ]
        _bm_add_swept_tube(bm_gold, v_main, [0.0115 * s, 0.0125 * s, 0.0130 * s, 0.0115 * s, 0.010 * s, 0.0085 * s], segs=6)

        # Layered Asgardian diagonal gold rib chevrons descending smoothly across pecs & abs!
        for ri, (t_mid, t_out, rx_out, fy_m, fy_o) in enumerate([
            (0.68, 0.80, 0.108, 0.116, 0.100),
            (0.48, 0.58, 0.112, 0.114, 0.094),
            (0.28, 0.38, 0.104, 0.110, 0.088),
        ]):
            r_pts = [
                chest.point(t_mid, sign * 0.010 * s, fy_m * s),
                chest.point((t_mid + t_out) * 0.5, sign * (rx_out * 0.55) * b * s, (fy_m + fy_o) * 0.52 * s),
                chest.point(t_out, sign * rx_out * b * s, fy_o * s),
            ]
            _bm_add_swept_tube(bm_gold, r_pts, [0.0072 * s, 0.0078 * s, 0.0062 * s], segs=5)

    # Raised royal gold gorget collar framing base of neck
    gorget_pts = []
    for k in range(15):
        a = -math.pi * 0.78 + (k / 14.0) * math.pi * 1.56
        # V-dip neatly at front throat (a=0)
        dip = -0.06 * (max(0.0, math.cos(a)) ** 2.0)
        gorget_pts.append(chest.point(0.95 + dip, math.sin(a) * 0.095 * b * s, math.cos(a) * 0.085 * s))
    _bm_add_swept_tube(bm_gold, gorget_pts, 0.011 * s, segs=6)

    # 2. Layered Sleek Upturned Gold Asgardian Pauldrons (regal, angular, NOT bulky!)
    for side, sign in [("L", -1.0), ("R", 1.0)]:
        ua = skel.b(f"uarm_{side}")
        # Two tiered overlapping curved gold shoulder plates sweeping gracefully off each deltoid
        for tier_i, (t_off, rx_r, ry_r, rz_r, tilt) in enumerate([
            (0.03, 0.074, 0.076, 0.056, -22.0),
            (0.16, 0.068, 0.070, 0.046, -12.0),
        ]):
            p_ctr = ua.point(t_off, sign * 0.018 * s, 0.0)
            p_basis = ua.basis @ rot_deg(0.0, sign * tilt, sign * -90.0)
            _add_curved_armor_plate(
                bm_gold, p_ctr, p_basis,
                rx_r * b * s, ry_r * s, rz_r * s,
                arc_span=math.radians(138), u_segs=7, v_segs=4,
            )

    # 3. Sculpted Gold Waist Belt wrapping lean Asgardian abdomen
    _add_bone_collar_cuff(
        bm_gold, abd, -0.04, 0.18,
        0.140 * b * s, 0.116 * b * s,
        0.136 * b * s, 0.112 * b * s,
        segs=18, v_front_lift=-0.10,
    )

    # 4. Armored Gold Bracer Flanges & Chevron Spines on both forearms
    for side in ("L", "R"):
        fa = skel.b(f"farm_{side}")
        _add_bone_collar_cuff(
            bm_gold, fa, 0.36, 0.48,
            0.052 * b * s, 0.050 * s,
            0.045 * b * s, 0.044 * s,
            segs=12, v_front_lift=-0.06,
        )
        _add_bone_collar_cuff(
            bm_gold, fa, 0.84, 0.96,
            0.038 * b * s, 0.036 * s,
            0.035 * b * s, 0.033 * s,
            segs=12, v_front_lift=0.04,
        )
        # Sleek metallic dorsal bracer ridge running down outer forearm
        _bm_add_swept_tube(
            bm_gold,
            [fa.point(0.38, 0.0, -0.048 * s), fa.point(0.66, 0.0, -0.042 * s), fa.point(0.92, 0.0, -0.034 * s)],
            [0.007 * s, 0.0085 * s, 0.006 * s], segs=5,
        )

    # 5. Gold-Trimmed High V-Pointed Asgardian Boot Cuffs & Shin Armor Ridges!
    for side in ("L", "R"):
        sh = skel.b(f"shin_{side}")
        _add_bone_collar_cuff(
            bm_gold, sh, 0.14, 0.28,
            0.064 * b * s, 0.070 * s,
            0.056 * b * s, 0.062 * s,
            segs=14, v_front_lift=-0.14,
        )
        # Sleek gold vertical shin-guard crest down front of each high boot
        _bm_add_swept_tube(
            bm_gold,
            [sh.point(0.12, 0.0, 0.064 * s), sh.point(0.52, 0.0, 0.054 * s), sh.point(0.92, 0.0, 0.042 * s)],
            [0.0075 * s, 0.0082 * s, 0.0060 * s], segs=5,
        )

    # 6. Draped Catenary Gold Cape Clasp Chain bridging both shoulders!
    clasp_L = chest.point(0.88, -0.132 * b * s, 0.074 * s)
    clasp_R = chest.point(0.88,  0.132 * b * s, 0.074 * s)
    chain_pts = []
    for k in range(11):
        f = k / 10.0
        p = clasp_L.lerp(clasp_R, f)
        sag = math.sin(f * math.pi)
        p += (chest.basis @ Vector((0.0, -0.022 * sag * s, -0.045 * sag * s)))
        chain_pts.append(p)
    _bm_add_swept_tube(bm_gold, chain_pts, 0.0062 * s, segs=6)

    objs.append(_finalize_bmesh("LokiGoldArmorTrim", bm_gold, mat_gold, smooth=True, solidify=0.0085 * s))

    # 7. Twin Ornate Faceted Gold Shoulder Cape Clasps + Diamond Belt Buckle with Emerald Jewel!
    for side, sign in [("L", -1.0), ("R", 1.0)]:
        cp = clasp_L if sign < 0 else clasp_R
        c_rot = chest.basis @ rot_deg(66, 0, sign * 20)
        objs.append(add_faceted_cylinder(
            f"LokiCapeClasp_{side}", cp,
            0.032 * s, 0.026 * s, 0.018 * s,
            c_rot, mat_gold, segs=8, bevel=0.003 * s, smooth=False,
        ))

    buckle_pos = abd.point(0.04, 0.0, 0.114 * s)
    b_rot = abd.basis @ rot_deg(6, 45, 0)
    objs.append(add_faceted_box(
        "LokiBeltBuckleGold", buckle_pos, (0.054 * s, 0.022 * s, 0.054 * s),
        b_rot, mat_gold, bevel=0.005 * s, smooth=False,
    ))
    objs.append(add_faceted_box(
        "LokiBeltBuckleGem", abd.point(0.04, 0.0, 0.126 * s), (0.028 * s, 0.012 * s, 0.028 * s),
        b_rot, mat_emerald_gem, bevel=0.003 * s, smooth=False,
    ))

    # B) Sculpted Split Draped Long Emerald Asgardian Tunic Coat-Tails & Pointed Front Tabard!
    th_L = skel.b("thigh_L")
    th_R = skel.b("thigh_R")
    bm_coat = bmesh.new()

    # 1. Central pointed royal front tabard panel hanging cleanly between lean thighs
    t_rows = 7
    t_cols = 5
    f_grid = []
    p_top = pelv.point(0.85, 0.0, 0.102 * s)
    p_bot = (th_L.point(0.95, 0.0, 0.075 * s) + th_R.point(0.95, 0.0, 0.075 * s)) * 0.5
    p_bot.z -= 0.04 * s
    p_right = (pelv.basis @ Vector((1.0, 0.0, 0.0))).normalized()
    p_fwd = (pelv.basis @ Vector((0.0, -1.0, 0.0))).normalized()
    for ir in range(t_rows):
        v = ir / float(t_rows - 1)
        # Taper into an elegant medieval/Asgardian V-point at bottom hem!
        w_half = (0.068 * (1.0 - 0.12 * v) * (1.0 - 0.72 * max(0.0, (v - 0.70) / 0.30))) * b * s
        row = []
        for ic in range(t_cols):
            u = (ic / float(t_cols - 1)) * 2.0 - 1.0
            billow = (0.020 * math.sin(v * math.pi) + 0.007 * math.cos(u * math.pi * 2.0) * v) * s
            pt = p_top.lerp(p_bot, v) + p_right * (u * w_half) + p_fwd * billow
            row.append(bm_coat.verts.new(pt))
        f_grid.append(row)
    _bm_add_quad_grid(bm_coat, f_grid, closed_u=False)

    # 2. Sweeping side-back split coat-tail panels curving gracefully around outer hips/thighs!
    for sign in (-1.0, 1.0):
        th = th_L if sign < 0 else th_R
        s_grid = []
        for ir in range(7):
            v = ir / 6.0
            row = []
            for ic in range(5):
                u = ic / 4.0  # 0=front-side slit .. 1=back tail
                ang = math.radians(sign * (42.0 + u * 112.0))
                rx_r = (0.122 + 0.056 * (v ** 1.15)) * b * s
                fy_r = (0.104 + 0.052 * (v ** 1.15)) * s
                pleat = math.sin(u * math.pi * 2.5 + v * 1.4) * 0.010 * v * s
                z_drop = -0.34 * v * s
                p_hip = pelv.point(0.75, math.sin(ang) * (rx_r + pleat), math.cos(ang) * (fy_r + pleat))
                # Gently follow thigh pose slightly while flaring gracefully outward in motion
                pt = p_hip + Vector((sign * 0.025 * v * s, 0.028 * v * s, z_drop))
                row.append(bm_coat.verts.new(pt))
            s_grid.append(row)
        _bm_add_quad_grid(bm_coat, s_grid, closed_u=False)

    coat_obj = _finalize_bmesh("LokiEmeraldCoatTails", bm_coat, mat_emerald_cloth, smooth=True, solidify=0.011 * s)
    # Vertex paint deep emerald coat-tails with gleaming gold hem border trim!
    c_em = hex_to_srgb("#0f5a2f")
    c_em_hi = hex_to_srgb("#1d8247")
    c_gold_trim = hex_to_srgb("#e2b43c")
    min_coat_z = min(v.co.z for v in coat_obj.data.vertices)

    def paint_coat(wpos, wnorm):
        if wpos.z < min_coat_z + 0.030 * s:
            return c_gold_trim
        return lerp_rgb(c_em, c_em_hi, max(0.0, wnorm.z) * 0.36)

    paint_statue_vertex_colors(coat_obj, paint_coat, cavity_strength=0.58)
    objs.append(coat_obj)

    return objs


def _build_loki_golden_scepter(hand_R, plinth_top_z, s, mat_gold, mat_leather, mat_tesseract_core, mat_tesseract_aura):
    """
    Build Loki's Tall Ornate Golden Asgardian Scepter:
      - Planted heroically onto the rune stone plinth (r <= 0.30) and gripped cleanly in right hand!
      - Fluted metallic gold shaft, pointed butt-finial, dark-emerald wrapped grip & gold rings
      - Iconic twin curved golden scepter blades forming a sweeping spearhead cage
      - Faceted glowing cyan-blue Tesseract energy gem + translucent cyan aura halo!
    """
    objs = []
    grip_pt = hand_R.point(0.50, 0.0, 0.008 * s)
    # Plant scepter butt cleanly onto front-right of carved rune stone plinth (radius ~0.26 <= 0.33!)
    base_pt = Vector((0.235, -0.105, plinth_top_z + 0.006))

    axis = (grip_pt - base_pt).normalized()
    # Blade face plane oriented cleanly toward front 3/4 viewer for unmistakable iconic silhouette!
    blade_fwd = Vector((0.25, -0.96, 0.0)).normalized()
    blade_fwd = (blade_fwd - axis * blade_fwd.dot(axis)).normalized()
    blade_side = axis.cross(blade_fwd).normalized()
    s_basis = Matrix((blade_side, blade_fwd, axis)).transposed()

    shaft_len_below = (grip_pt - base_pt).length
    shaft_len_above = 0.54 * s
    collar_pt = grip_pt + axis * shaft_len_above
    total_shaft = shaft_len_below + shaft_len_above
    shaft_mid = base_pt + axis * (total_shaft * 0.5)

    # 1. Main Ornate Metallic Gold Staff Shaft + Lower Spear Butt-Finial + Grip Collars
    objs.append(add_faceted_cylinder(
        "LokiScepterShaft", shaft_mid,
        0.0145 * s, 0.0175 * s, total_shaft,
        s_basis, mat_gold, segs=12, bevel=0.0018 * s, smooth=True,
    ))
    # Pointed gold finial butt-cap planted in rune stone
    objs.append(add_faceted_cylinder(
        "LokiScepterButtCap", base_pt + axis * (0.045 * s),
        0.008 * s, 0.022 * s, 0.090 * s,
        s_basis, mat_gold, segs=8, bevel=0.002 * s, smooth=False,
    ))
    # Dark-emerald wrapped leather grip sleeve directly inside & flanking right fist
    objs.append(add_faceted_cylinder(
        "LokiScepterGripWrap", grip_pt,
        0.0195 * s, 0.0195 * s, 0.165 * s,
        s_basis, mat_leather, segs=12, bevel=0.002 * s, smooth=True,
    ))
    # Ornate gold collar rings framing grip & upper shaft
    for ri, off_l in enumerate([-0.10, 0.10, 0.30, 0.48]):
        objs.append(add_faceted_cylinder(
            f"LokiScepterRing_{ri}", grip_pt + axis * (off_l * s),
            0.024 * s, 0.022 * s, 0.020 * s,
            s_basis, mat_gold, segs=10, bevel=0.0025 * s, smooth=False,
        ))

    # 2. Ornate Flared Golden Winged Head Housing + Iconic Twin Curved Golden Scepter Blades!
    bm_head = bmesh.new()
    # Sculpted flared neck housing cradling the gem cavity
    neck_pts = [
        collar_pt - axis * (0.03 * s),
        collar_pt + axis * (0.03 * s),
        collar_pt + axis * (0.08 * s),
    ]
    _bm_add_swept_tube(bm_head, neck_pts, [0.020 * s, 0.030 * s, 0.022 * s], segs=8, rx_scale=0.75)

    # Primary sweeping OUTER curved golden crescent spear-blade (soaring boldly forward & UP!)
    b1_pts = _cubic_bezier(
        collar_pt + axis * (0.02 * s) + blade_fwd * (0.010 * s),
        collar_pt + axis * (0.11 * s) + blade_fwd * (0.115 * s),
        collar_pt + axis * (0.24 * s) + blade_fwd * (0.075 * s),
        collar_pt + axis * (0.34 * s) - blade_fwd * (0.015 * s),
        steps=10,
    )
    b1_wdirs, b1_tdirs, b1_hw, b1_ht = [], [], [], []
    for i in range(len(b1_pts)):
        f = i / float(len(b1_pts) - 1)
        tan = (b1_pts[min(i + 1, len(b1_pts) - 1)] - b1_pts[max(i - 1, 0)]).normalized()
        wd = tan.cross(blade_side).normalized()
        b1_wdirs.append(wd)
        b1_tdirs.append(blade_side)
        b1_hw.append((0.022 * math.sin(f * math.pi * 0.85 + 0.15) * (1.0 - 0.68 * f) + 0.0030) * s)
        b1_ht.append((0.0095 * (1.0 - 0.72 * f) + 0.0018) * s)
    _bm_add_blade_ribbon(bm_head, b1_pts, b1_wdirs, b1_tdirs, b1_hw, b1_ht, cap_ends=True)

    # Secondary sweeping INNER counter-curved golden blade prong cradling the back of the gem!
    b2_pts = _cubic_bezier(
        collar_pt + axis * (0.02 * s) - blade_fwd * (0.010 * s),
        collar_pt + axis * (0.09 * s) - blade_fwd * (0.095 * s),
        collar_pt + axis * (0.19 * s) - blade_fwd * (0.068 * s),
        collar_pt + axis * (0.26 * s) + blade_fwd * (0.005 * s),
        steps=9,
    )
    b2_wdirs, b2_tdirs, b2_hw, b2_ht = [], [], [], []
    for i in range(len(b2_pts)):
        f = i / float(len(b2_pts) - 1)
        tan = (b2_pts[min(i + 1, len(b2_pts) - 1)] - b2_pts[max(i - 1, 0)]).normalized()
        wd = tan.cross(blade_side).normalized()
        b2_wdirs.append(wd)
        b2_tdirs.append(blade_side)
        b2_hw.append((0.018 * math.sin(f * math.pi * 0.85 + 0.15) * (1.0 - 0.70 * f) + 0.0028) * s)
        b2_ht.append((0.0082 * (1.0 - 0.74 * f) + 0.0016) * s)
    _bm_add_blade_ribbon(bm_head, b2_pts, b2_wdirs, b2_tdirs, b2_hw, b2_ht, cap_ends=True)

    # Subtle lower decorative golden side-wings flanking the scepter collar
    for wsign in (-1.0, 1.0):
        w_pts = [
            collar_pt - axis * (0.01 * s),
            collar_pt + blade_fwd * (wsign * 0.048 * s) - axis * (0.045 * s),
            collar_pt + blade_fwd * (wsign * 0.068 * s) - axis * (0.095 * s),
        ]
        _bm_add_swept_tube(bm_head, w_pts, [0.009 * s, 0.007 * s, 0.0025 * s], segs=5)

    # Delicate curved golden containment prongs cradling the glowing Tesseract gem
    gem_center = collar_pt + axis * (0.155 * s) + blade_fwd * (0.006 * s)
    for pi in range(4):
        pa = pi * math.pi * 0.5 + math.pi * 0.25
        pr = (blade_side * math.cos(pa) + blade_fwd * math.sin(pa))
        p_pts = [
            collar_pt + axis * (0.075 * s) + pr * (0.016 * s),
            gem_center - axis * (0.018 * s) + pr * (0.040 * s),
            gem_center + axis * (0.022 * s) + pr * (0.032 * s),
        ]
        _bm_add_swept_tube(bm_head, p_pts, [0.0055 * s, 0.0048 * s, 0.0028 * s], segs=5)

    objs.append(_finalize_bmesh("LokiScepterBlades", bm_head, mat_gold, smooth=False))

    # 3. Radiant Faceted Glowing Cyan-Blue Tesseract Energy Gem + Translucent Cyan Aura Halo!
    bm_gem = bmesh.new()
    ret = bmesh.ops.create_icosphere(bm_gem, subdivisions=1, radius=1.0)
    xf_g = Matrix.Translation(gem_center) @ s_basis.to_4x4() @ Matrix.Diagonal((0.028 * s, 0.032 * s, 0.044 * s, 1.0))
    bmesh.ops.transform(bm_gem, matrix=xf_g, verts=ret["verts"])
    objs.append(_finalize_bmesh("LokiTesseractGem", bm_gem, mat_tesseract_core, smooth=False))

    bm_aura = bmesh.new()
    ret_a = bmesh.ops.create_uvsphere(bm_aura, u_segments=12, v_segments=8, radius=1.0)
    xf_a = Matrix.Translation(gem_center) @ s_basis.to_4x4() @ Matrix.Diagonal((0.044 * s, 0.048 * s, 0.062 * s, 1.0))
    bmesh.ops.transform(bm_aura, matrix=xf_a, verts=ret_a["verts"])
    objs.append(_finalize_bmesh("LokiTesseractAura", bm_aura, mat_tesseract_aura, smooth=True))

    return objs


def _build_loki_rune_plinth_and_illusion_fx(skel, s, mat_stone, mat_rune_glow, mat_mist_trans, mat_magic_core, mat_gold):
    """
    Build Loki's Carved Asgardian Rune Stone Plinth & Swirling Translucent Emerald-Gold Illusion Magic:
      - Stepped octagonal dark obsidian/slate Asgardian rune stone plinth (Z = 0.0, r <= 0.335)
      - Glowing etched emerald-gold Norse rune circle & glyph bars inset along the stone bevel
      - Swirling translucent emerald-gold illusion mist billows & 4 rising helical ribbons at base
      - Floating glowing emerald-gold illusion orb, tilted arcane ring & 3 conjuration ribbons around left hand!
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

    # A) Stepped Octagonal Carved Asgardian Rune Stone Plinth (strictly inside r <= 0.33!)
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
    # Slight raised carved rune tablet directly under his forward-stepping left boot!
    step_h = max(0.024, (sole_L_z - plinth_top_z) + 0.020)
    stone_objs.append(add_faceted_box(
        "LokiRuneStepL", (foot_L.mid.x * 0.92, foot_L.mid.y * 0.88, plinth_top_z + step_h * 0.5 - 0.008),
        (0.165, 0.215, step_h), rot_deg(0, 0, -14), mat_stone, bevel=0.006, smooth=False,
    ))
    # Subtle craggy ancient stone fracture accents around rim
    for ri, (rx, ry, rsz) in enumerate([
        (-0.23, 0.16, (0.09, 0.08, 0.055)),
        ( 0.24, 0.14, (0.08, 0.09, 0.052)),
        ( 0.04, -0.25, (0.10, 0.07, 0.045)),
    ]):
        stone_objs.append(add_sculpted_rock_mound(
            f"LokiStoneShard_{ri}", (rx, ry, z_floor), rsz, mat_stone, seed=61 + ri * 9,
        ))
    _clamp_plinth_xy(stone_objs, max_radius=0.330, z_floor=z_floor)

    c_obsidian = hex_to_srgb("#1d242c")
    c_slate = hex_to_srgb("#374452")
    c_moss = hex_to_srgb("#143828")

    def paint_rune_stone(wpos, wnorm):
        n = math.sin(wpos.x * 20.0 + wpos.y * 18.0) * math.cos(wpos.z * 26.0)
        col = lerp_rgb(c_obsidian, c_slate, 0.30 + 0.40 * max(0.0, wnorm.z) + 0.16 * n)
        if wnorm.z > 0.55 and math.hypot(wpos.x, wpos.y) > 0.21:
            col = lerp_rgb(col, c_moss, 0.35)
        return col

    for so in stone_objs:
        paint_statue_vertex_colors(so, paint_rune_stone, cavity_strength=0.58)
    objs.extend(stone_objs)

    # B) Glowing Carved Emerald-Gold Asgardian Rune Circle & Runic Glyph Inlays on Stone!
    bm_runes = bmesh.new()
    rune_z = plinth_top_z + 0.004
    ring_pts = []
    n_ring = 24
    for k in range(n_ring):
        a = 2.0 * math.pi * k / n_ring
        ring_pts.append((-0.01 + math.cos(a) * 0.238, -0.01 + math.sin(a) * 0.238, rune_z))
    _bm_add_swept_tube(bm_runes, ring_pts, 0.0045, segs=5, closed=True)

    # 8 glowing angular Norse rune strokes arrayed around the stone perimeter
    for k in range(8):
        a = (k / 8.0) * 2.0 * math.pi + 0.2
        ca, sa = math.cos(a), math.sin(a)
        p_in = Vector((-0.01 + ca * 0.212, -0.01 + sa * 0.212, rune_z + 0.001))
        p_out = Vector((-0.01 + ca * 0.256, -0.01 + sa * 0.256, rune_z + 0.001))
        tan = Vector((-sa, ca, 0.0))
        _bm_add_swept_tube(bm_runes, [p_in, p_out], 0.0036, segs=4)
        # Diagonal rune tick branch
        _bm_add_swept_tube(bm_runes, [p_in.lerp(p_out, 0.55), p_out + tan * 0.018], 0.0030, segs=4)
    objs.append(_finalize_bmesh("LokiGlowingRunes", bm_runes, mat_rune_glow, smooth=False))

    # C) Swirling Translucent Emerald-Gold Illusion Mist Billows & Rising Helical Ribbons!
    bm_mist = bmesh.new()

    # 1. Sculpted billowing translucent mist collar curling smoothly around the plinth base!
    mist_lobes = [
        (-0.24, -0.14, z_floor + 0.048, (0.095, 0.085, 0.056), 1.3),
        (-0.12, -0.25, z_floor + 0.044, (0.088, 0.075, 0.050), 2.7),
        ( 0.14, -0.24, z_floor + 0.046, (0.092, 0.078, 0.052), 4.1),
        ( 0.25, -0.04, z_floor + 0.052, (0.086, 0.096, 0.058), 5.5),
        ( 0.20,  0.19, z_floor + 0.050, (0.094, 0.084, 0.056), 6.9),
        (-0.18,  0.22, z_floor + 0.054, (0.098, 0.088, 0.062), 8.3),
    ]
    for cx, cy, cz, rads, sd in mist_lobes:
        ret = bmesh.ops.create_icosphere(bm_mist, subdivisions=2, radius=1.0)
        for v in ret["verts"]:
            co = v.co
            n = 1.0 + 0.18 * math.sin(co.x * 4.5 + sd) * math.cos(co.y * 4.1 - sd)
            p = Vector((cx + co.x * rads[0] * n, cy + co.y * rads[1] * n, cz + co.z * rads[2] * n))
            r_xy = math.hypot(p.x, p.y)
            if r_xy > 0.332:
                p.x *= 0.332 / r_xy
                p.y *= 0.332 / r_xy
            if p.z < z_floor + 0.004:
                p.z = z_floor + 0.004
            v.co = p

    # 2. 4 Sweeping Translucent Helical Emerald-Gold Illusion Ribbons spiraling up from base around boots!
    base_ribbons = [
        ( 20.0, 0.95, 0.305, 0.265, 0.285, plinth_top_z + 0.42, 0.017),
        (115.0, 1.05, 0.300, 0.255, 0.240, plinth_top_z + 0.56, 0.015),
        (210.0, 0.90, 0.310, 0.275, 0.310, plinth_top_z + 0.48, 0.016),
        (305.0, 0.85, 0.295, 0.245, 0.250, plinth_top_z + 0.34, 0.014),
    ]
    for a0_deg, turns, r0, rm, r1, z_end, rb in base_ribbons:
        pts, rads = [], []
        n_st = 13
        a0 = math.radians(a0_deg)
        for k in range(n_st):
            t = k / float(n_st - 1)
            ang = a0 + t * turns * 2.0 * math.pi
            rad = (1.0 - t) ** 2 * r0 + 2.0 * (1.0 - t) * t * rm + (t ** 2) * r1
            z = (z_floor + 0.036) + (z_end - (z_floor + 0.036)) * (t ** 0.92)
            pts.append((math.cos(ang) * rad, math.sin(ang) * rad, z))
            rads.append(rb * (1.0 - 0.84 * (t ** 1.35)) + 0.0022)
        _bm_add_swept_tube(bm_mist, pts, rads, segs=6, cap_ends=True)

    # D) Left-Hand Conjured Floating Emerald-Gold Illusion Orb, Arcane Ring & Swirling Casting Ribbons!
    orb_center = hand_L.point(0.92, -0.01 * s, 0.048 * s) + Vector((-0.02, -0.04, 0.085)) * s

    # Glowing solid emerald-white illusion core orb (`mobile_mat_type=3`)
    bm_core = bmesh.new()
    ret_c = bmesh.ops.create_icosphere(bm_core, subdivisions=2, radius=0.046 * s)
    bmesh.ops.transform(bm_core, matrix=Matrix.Translation(orb_center), verts=ret_c["verts"])

    # Outer translucent emerald aura shell around orb (`mobile_mat_type=4`)
    ret_o = bmesh.ops.create_uvsphere(bm_mist, u_segments=12, v_segments=8, radius=0.072 * s)
    bmesh.ops.transform(bm_mist, matrix=Matrix.Translation(orb_center), verts=ret_o["verts"])

    # 3 Spiraling Translucent Emerald-Gold Illusion Magic Ribbons erupting from left hand orb & curling down arm!
    hand_u = Vector((1.0, 0.0, 0.0))
    hand_v = Vector((0.0, 1.0, 0.0))
    for ri, (ang_off, z_span, r_orb) in enumerate([
        (0.0,  0.26, 0.098),
        (2.1, -0.34, 0.112),
        (4.2,  0.18, 0.085),
    ]):
        r_pts, r_rads = [], []
        for k in range(13):
            t = k / float(12)
            ang = ang_off + t * math.pi * 2.6
            rad = (0.048 + r_orb * math.sin(t * math.pi * 0.85)) * s
            # Second ribbon cascades gracefully toward forearm/elbow for dramatic spell flow!
            anchor = orb_center.lerp(farm_L.point(0.35), t * 0.72) if ri == 1 else orb_center + Vector((0.0, 0.0, z_span * t * s))
            pt = anchor + (hand_u * math.cos(ang) + hand_v * math.sin(ang)) * rad
            r_pts.append(pt)
            r_rads.append((0.0115 * math.sin(t * math.pi) + 0.0024) * s)
        _bm_add_swept_tube(bm_mist, r_pts, r_rads, segs=5, cap_ends=True)

    # Tilted glowing golden-emerald arcane sigil ring orbiting his floating illusion orb!
    bm_ring = bmesh.new()
    sigil_rot = rot_deg(36, -24, 18)
    s_pts = []
    for k in range(20):
        a = 2.0 * math.pi * k / 20.0
        s_pts.append(orb_center + sigil_rot @ Vector((math.cos(a) * 0.105 * s, math.sin(a) * 0.105 * s, 0.0)))
    _bm_add_swept_tube(bm_ring, s_pts, 0.0055 * s, segs=5, closed=True)
    # Second smaller counter-tilted rune ring
    sigil_rot2 = rot_deg(-48, 32, -12)
    s_pts2 = []
    for k in range(18):
        a = 2.0 * math.pi * k / 18.0
        s_pts2.append(orb_center + sigil_rot2 @ Vector((math.cos(a) * 0.080 * s, math.sin(a) * 0.080 * s, 0.0)))
    _bm_add_swept_tube(bm_ring, s_pts2, 0.0044 * s, segs=5, closed=True)

    objs.append(_finalize_bmesh("LokiIllusionMistAndRibbons", bm_mist, mat_mist_trans, smooth=True))
    objs.append(_finalize_bmesh("LokiIllusionOrbCore", bm_core, mat_magic_core, smooth=True))
    objs.append(_finalize_bmesh("LokiArcaneSigilRings", bm_ring, mat_gold, smooth=True))

    return objs, plinth_top_z, z_floor


def build_villain_loki(models_dir, mobile_dir):
    """
    Build & dual-export WizKids Hero-Tabletop LOKI (Asgardian God of Mischief):
      - Tall, lithe, aristocratic 8.4-head Sorcerer-Trickster poised mid-conjuration (~1.05x height)
      - Regal dark emerald-green Asgardian tunic, split gold-trimmed coat-tails & sculpted gold armor
      - Dramatic draped pleated emerald cloak (`add_draped_cape`) with gold clasps & clasp chain
      - Pale aristocratic sculpted face with sly smirk, emerald eyes, slicked-back dark hair &
        UNMISTAKABLE LOKI GOLDEN HORNED HELMET with twin sweeping curved golden horns!
      - Tall ornate Golden Asgardian Scepter with twin curved blades & glowing cyan Tesseract gem
      - Swirling translucent emerald-gold illusion mist, hand orb & carved rune stone plinth (Z=0.0, r<=0.34)
    """
    clear_scene()
    all_objs = []

    # Tall, lithe, aristocratic 8.4-head Asgardian sorcerer proportions (~1.07x scale, lean 0.89x breadth!)
    s = 1.07
    b = 0.89
    pose = {
        "pelvis_offset": (0.0, 0.02, 0.0),
        "pelvis_rot": (-2, 3, -10),
        "spine_rot": (-3, -2, 6),
        "chest_rot": (-3, -2, 8),
        "neck_rot": (5, 2, -4),
        "head_rot": (2, 4, -8),
        # Graceful contrapposto stance lightly poised atop the rune stone plinth (r <= 0.29!)
        "hip_L": (-15, 4, -6),
        "knee_L": 19,
        "ankle_L": (-6, 0, 0),
        "hip_R": (8, -8, 10),
        "knee_R": 14,
        "ankle_R": (-20, 0, 0),
        # Right hand gripping tall Golden Scepter; Left hand raised casting emerald illusion magic!
        "shoulder_R": (-12, -16, 8),
        "elbow_R": 46,
        "elbow_twist_R": -16,
        "wrist_R": (-8, 0, 0),
        "shoulder_L": (-66, 36, -34),
        "elbow_L": 44,
        "elbow_twist_L": 18,
        "wrist_L": (-22, 10, -14),
    }
    skel = HeroSkeleton(scale=s, bulk=b, pose=pose)

    # PBR Materials (Desktop Principled BSDF + Mobile WebGL2 material type hints)
    mat_body = make_pbr_mat(
        "LokiStatueBody", color_hex="#0e522c",
        metallic=0.10, roughness=0.42, coat=0.18, coat_roughness=0.26,
        sheen=0.24, use_vertex_color=True, mobile_mat_type=0,
    )
    mat_gold = make_pbr_mat(
        "LokiAsgardGold", color_hex="#e6b638",
        metallic=0.92, roughness=0.18, coat=0.32, coat_roughness=0.14,
        mobile_mat_type=1,
    )
    mat_emerald_cloth = make_pbr_mat(
        "LokiEmeraldCloth", color_hex="#0f5c30",
        metallic=0.04, roughness=0.52, coat=0.06, sheen=0.46,
        use_vertex_color=True, mobile_mat_type=0,
    )
    mat_hair = make_pbr_mat(
        "LokiDarkHairMat", color_hex="#11131a",
        metallic=0.06, roughness=0.30, coat=0.38, coat_roughness=0.24,
        mobile_mat_type=2,
    )
    mat_leather = make_pbr_mat(
        "LokiDarkEmeraldLeather", color_hex="#092919",
        metallic=0.06, roughness=0.58, mobile_mat_type=0,
    )
    mat_stone = make_pbr_mat(
        "LokiRuneStone", color_hex="#262f3a",
        metallic=0.08, roughness=0.82,
        use_vertex_color=True, mobile_mat_type=0,
    )
    mat_eye_emerald = make_pbr_mat(
        "LokiEmeraldEyeGlow", color_hex="#3df588",
        metallic=0.0, roughness=0.10, coat=0.65,
        emission_hex="#1de06c", emission_strength=2.6, mobile_mat_type=3,
    )
    mat_lip_smirk = make_pbr_mat(
        "LokiSmirkTone", color_hex="#b57a6c",
        metallic=0.0, roughness=0.46, mobile_mat_type=0,
    )
    mat_emerald_gem = make_pbr_mat(
        "LokiBeltEmeraldGem", color_hex="#22e874",
        metallic=0.12, roughness=0.12, coat=0.72,
        emission_hex="#10c85c", emission_strength=1.6, mobile_mat_type=3,
    )
    mat_tesseract_core = make_pbr_mat(
        "LokiTesseractGemCore", color_hex="#68f2ff",
        metallic=0.05, roughness=0.08, coat=0.80,
        emission_hex="#1cd8ff", emission_strength=5.4, mobile_mat_type=3,
    )
    mat_tesseract_aura = make_pbr_mat(
        "LokiTesseractAuraMat", color_hex="#3ce4ff",
        metallic=0.0, roughness=0.14,
        emission_hex="#18c8ff", emission_strength=2.8, alpha=0.46,
        mobile_mat_type=4,
    )
    mat_rune_glow = make_pbr_mat(
        "LokiRuneGlowMat", color_hex="#72ffa8",
        metallic=0.0, roughness=0.14,
        emission_hex="#2cf07c", emission_strength=3.6, mobile_mat_type=3,
    )
    mat_magic_core = make_pbr_mat(
        "LokiIllusionCoreMat", color_hex="#b8ffd4",
        metallic=0.0, roughness=0.10,
        emission_hex="#26f57e", emission_strength=4.6, mobile_mat_type=3,
    )
    mat_mist_trans = make_pbr_mat(
        "LokiIllusionMistMat", color_hex="#28e878",
        metallic=0.04, roughness=0.16, coat=0.55,
        emission_hex="#28d868", emission_strength=2.1, alpha=0.54,
        mobile_mat_type=4,
    )

    # 1. Seamless Lithe Aristocratic Voxel-Remeshed Asgardian Sorcerer Statue
    statue = build_anatomical_statue(
        "LokiBodySculpt",
        skel,
        cfg={
            "musculature": 0.92,
            "lean": 0.85,
            "include_head": True,
            "include_boots": True,
            "voxel_size": 0.0068,
            "smooth_iters": 6,
            "decimate_ratio": 0.34,
            "hands": {"L": "claw", "R": "fist"},
        },
        mat=mat_body,
    )
    all_objs.append(statue)
    bpy.context.view_layer.update()

    # 2. Regal Emerald-Green & Gold Asgardian Tunic + Pale Aristocratic Face Vertex Paint
    SKIN_PALE = hex_to_srgb("#ebd4c3")
    SKIN_SHADE = hex_to_srgb("#c9aa96")
    HAIR_DARK = hex_to_srgb("#11131a")
    EMERALD = hex_to_srgb("#0f5a2f")
    EMERALD_HI = hex_to_srgb("#1b7c44")
    EMERALD_DARK = hex_to_srgb("#092c1a")
    LEATHER_DARK = hex_to_srgb("#0e1c16")
    GOLD_PAINT = hex_to_srgb("#e0b036")
    GOLD_DARK = hex_to_srgb("#a87d1e")

    chest = skel.b("chest")
    abd = skel.b("abdomen")
    head = skel.b("head")

    def paint_loki(wpos, wnorm):
        bname, bt, _ = skel.closest_bone(wpos)
        t_c, rx_c, fy_c = chest.world_to_local(wpos)
        t_a, rx_a, fy_a = abd.world_to_local(wpos)
        t_h, rx_h, fy_h = head.world_to_local(wpos)

        # Pale aristocratic face with subtle chiseled cheekbone shadow + dark slicked-back hair back!
        if bname == "head":
            if t_h > 0.66 or fy_h < 0.004 * s:
                return HAIR_DARK
            # Subtle sculpted cheekbone contour shade
            if 0.24 < t_h < 0.42 and abs(rx_h) > 0.036 * s:
                return lerp_rgb(SKIN_PALE, SKIN_SHADE, 0.45)
            return SKIN_PALE

        # Pale throat rising smoothly from dark emerald-and-gold Asgardian collar
        if bname == "neck":
            if t_c < 0.92:
                return EMERALD_DARK
            return SKIN_PALE

        # Regal dark emerald sleeved upper arms with subtle ribbed leather sheen
        if bname.startswith("uarm"):
            rib = 0.5 + 0.5 * math.sin(bt * 24.0)
            return lerp_rgb(EMERALD_DARK, EMERALD, 0.45 + 0.35 * rib)

        # Armored emerald & gold forearm bracers
        if bname.startswith("farm"):
            if bt > 0.38:
                if bt < 0.48 or bt > 0.86:
                    return GOLD_PAINT
                return EMERALD_DARK
            return EMERALD

        # Pale aristocratic casting & scepter-gripping hands (dark fingerless leather bracer wrap at wrist)
        if bname.startswith("hand"):
            if bt < 0.14:
                return LEATHER_DARK
            return SKIN_PALE

        # Regal emerald chest tunic with subtle gold V-chevron under-paint framing the 3D gold V-plate
        if bname == "chest":
            if fy_c > 0.04 * s:
                v_dist = abs(abs(rx_c) - (0.015 + 0.145 * max(0.0, t_c - 0.18)) * b * s)
                if v_dist < 0.016 * s and t_c > 0.20:
                    return GOLD_PAINT
            panel = 0.5 + 0.5 * math.sin(t_c * 20.0 + abs(rx_c) * 24.0)
            return lerp_rgb(EMERALD, EMERALD_HI, panel * 0.25)

        # Lean waist tunic & ornate metallic gold belt band
        if bname in ("abdomen", "pelvis"):
            if -0.10 < t_a < 0.20:
                return GOLD_PAINT if (t_a > 0.12 or t_a < -0.02) else GOLD_DARK
            return EMERALD if bname == "abdomen" else EMERALD_DARK

        # Sleek dark emerald-charcoal Asgardian armored leggings
        if bname.startswith("thigh"):
            rib = 0.5 + 0.5 * math.sin(bt * 26.0)
            return lerp_rgb(LEATHER_DARK, EMERALD_DARK, 0.40 + 0.40 * rib)

        # High Asgardian boots: dark emerald-black leather with crisp metallic gold knee cuff & shin trim
        if bname.startswith("shin"):
            sh_b = skel.b(bname)
            ts, rxs, fys = sh_b.world_to_local(wpos)
            if ts < 0.14:
                return EMERALD_DARK
            if ts < 0.26:
                return GOLD_PAINT
            if fys > 0.032 * s and abs(rxs) < 0.016 * s:
                return GOLD_PAINT
            return LEATHER_DARK

        if bname.startswith("foot"):
            if bt > 0.74:
                return GOLD_PAINT
            return LEATHER_DARK

        return EMERALD

    paint_statue_vertex_colors(statue, paint_loki, cavity_strength=0.46)

    # 3. Iconic Loki Golden Horned Helmet, Sweeping Curved Golden Horns, Sly Smirk & Slicked-Back Dark Hair!
    all_objs.extend(_build_loki_horned_helmet_face_and_hair(
        head, chest, s, mat_gold, mat_hair, mat_eye_emerald, mat_lip_smirk,
    ))

    # 4. Regal Sculpted Gold Armor Trim (Chest V-Plate, Pauldrons, Bracers, Boot Trim) & Split Coat-Tails
    all_objs.extend(_build_loki_royal_armor_and_coat(
        skel, s, b, mat_gold, mat_emerald_cloth, mat_emerald_gem,
    ))

    # 5. Carved Rune Stone Plinth + Swirling Translucent Emerald-Gold Illusion Mist, Hand Orb & Ribbons
    fx_objs, plinth_top_z, z_floor = _build_loki_rune_plinth_and_illusion_fx(
        skel, s, mat_stone, mat_rune_glow, mat_mist_trans, mat_magic_core, mat_gold,
    )
    all_objs.extend(fx_objs)

    # 6. Tall Ornate Golden Asgardian Scepter with Twin Curved Blades & Glowing Cyan Tesseract Gem!
    all_objs.extend(_build_loki_golden_scepter(
        skel.b("hand_R"), plinth_top_z, s, mat_gold, mat_leather, mat_tesseract_core, mat_tesseract_aura,
    ))

    # 7. Dramatic Draped Pleated Emerald Cloak (`add_draped_cape`) cascading smoothly behind shoulders!
    cloak_sh_L = chest.point(0.92, -0.165 * b * s, -0.014 * s)
    cloak_sh_R = chest.point(0.92,  0.165 * b * s, -0.014 * s)
    cloak_top_z = (cloak_sh_L.z + cloak_sh_R.z) * 0.5
    cloak_len = min(1.04, max(0.88, cloak_top_z - (plinth_top_z + 0.03)))
    cloak_obj = add_draped_cape(
        "LokiEmeraldCloak",
        cloak_sh_L,
        cloak_sh_R,
        mat_emerald_cloth,
        length=cloak_len,
        bottom_width_mult=2.35,
        wind_x=-0.22,
        flare_back=0.34,
        folds=5.0,
        fold_depth=0.044,
        thickness=0.015,
        collar_lift=0.048,
    )
    # Sweep lower hem gracefully over the rune stone plinth without dipping below plinth_top_z!
    hem_floor = plinth_top_z + 0.018
    for v in cloak_obj.data.vertices:
        if v.co.z < hem_floor:
            overshoot = hem_floor - v.co.z
            v.co.z = hem_floor
            v.co.y += overshoot * 0.42
    cloak_obj.data.update()

    # Hand-washed emerald cloak vertex paint with gleaming royal-gold bottom hem border!
    min_cz = min(v.co.z for v in cloak_obj.data.vertices)
    c_cloak_base = hex_to_srgb("#0d582d")
    c_cloak_hi = hex_to_srgb("#1d864a")
    c_cloak_gold = hex_to_srgb("#e4b63a")

    def paint_loki_cloak(wpos, wnorm):
        if wpos.z < min_cz + 0.036:
            return c_cloak_gold
        up_f = max(0.0, min(1.0, wnorm.z * 0.5 + 0.5))
        return lerp_rgb(c_cloak_base, c_cloak_hi, up_f * 0.42)

    paint_statue_vertex_colors(cloak_obj, paint_loki_cloak, cavity_strength=0.62)
    all_objs.append(cloak_obj)

    bpy.context.view_layer.update()
    ground_scene_objects(all_objs, target_min_z=0.0)
    export_hero_dual("villain_loki", all_objs, models_dir, mobile_dir, mobile_target_tris=3400)
