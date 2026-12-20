"""
HERO-TABLETOP — Cosmic Titan & Aerial Goblin Supervillain Miniature Sculptors (Blender 5.2.1)

Museum-grade collectible sculptors built on `sculpt_core.py`:
  1. `build_villain_goblin(models_dir, mobile_dir)` -> exports `villain_goblin` (mobile_target_tris=2250)
  2. `build_villain_thanos(models_dir, mobile_dir)` -> exports `villain_thanos` (mobile_target_tris=2250)

Coordinate convention: Blender Z-up, character faces -Y, Right is +X, Left is -X,
base plinth/exhaust bottom rests cleanly at Z = 0.0 within the TopPlinth footprint.
"""

import math
import bpy
import bmesh
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

from sculpt_core import (
    HeroSkeleton,
    add_faceted_box,
    add_faceted_cylinder,
    add_fitted_bone_collar,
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


# ---------------------------------------------------------------------------
# Shared Precision Sculpting, BVH Clearance & BMesh Utility Helpers
# ---------------------------------------------------------------------------

def _basis_from_z(z_dir, ref=None):
    """Build a right-handed 3x3 rotation matrix whose +Z column aligns with z_dir."""
    z_ax = Vector(z_dir)
    if z_ax.length < 1e-6:
        z_ax = Vector((0.0, 0.0, 1.0))
    else:
        z_ax.normalize()
    if ref is None:
        r_vec = Vector((0.0, 1.0, 0.0)) if abs(z_ax.y) < 0.85 else Vector((1.0, 0.0, 0.0))
    else:
        r_vec = Vector(ref)
        if r_vec.length < 1e-6 or abs(z_ax.dot(r_vec.normalized())) > 0.96:
            r_vec = Vector((1.0, 0.0, 0.0)) if abs(z_ax.x) < 0.85 else Vector((0.0, 0.0, 1.0))
    x_ax = r_vec.cross(z_ax).normalized()
    y_ax = z_ax.cross(x_ax).normalized()
    return Matrix((x_ax, y_ax, z_ax)).transposed()


def _cubic_bezier(p0, p1, p2, p3, steps=14):
    """Sample a smooth cubic Bezier curve in 3D from p0 to p3."""
    v0, v1, v2, v3 = Vector(p0), Vector(p1), Vector(p2), Vector(p3)
    pts = []
    for i in range(steps + 1):
        t = i / float(steps)
        u = 1.0 - t
        pts.append(
            v0 * (u * u * u)
            + v1 * (3.0 * u * u * t)
            + v2 * (3.0 * u * t * t)
            + v3 * (t * t * t)
        )
    return pts


def _project_onto_axis(pt, origin, axis_dir):
    """Closest point on infinite line (origin + t * axis_dir) to pt."""
    d = axis_dir.normalized()
    return origin + d * (pt - origin).dot(d)


def _orient_bm_outward(bm, ref_point_fn):
    """Guarantee every face normal in a single-sheet BMesh points strictly away from ref_point_fn(center)."""
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.normal_update()
    for f in bm.faces:
        c = f.calc_center_median()
        ref = ref_point_fn(c)
        if (c - ref).dot(f.normal) < 0.0:
            f.normal_flip()
    bm.normal_update()


def _finalize_bmesh(name, bm, mat, parent=None, smooth=True, solidify=0.0, solidify_offset=0.0, bevel=0.0, subsurf=0):
    """Convert a BMesh to a linked Blender mesh object with optional modifiers applied."""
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
        sol.offset = solidify_offset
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


def _finalize_cleared_shell(
    name,
    bm,
    mat,
    blocker_objs,
    ref_point_fn,
    min_gap=0.018,
    thickness=0.010,
    push_bias=None,
    smooth_iters=3,
    pin_top_z=None,
    subsurf=0,
    parent=None,
):
    """
    Zero-clipping cloth/armor shell finalizer:
      1. Orients every single-sheet face normal strictly OUTWARD from ref_point_fn.
      2. Applies optional Subsurf so BVH clearance drapes smoothly without jagged kinks.
      3. Runs `enforce_body_clearance` against all blocker_objs.
      4. Applies `Solidify(offset=1.0)` strictly OUTWARD so inner surface stays >= min_gap clear!
    """
    _orient_bm_outward(bm, ref_point_fn)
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
        apply_modifiers(obj)

    if blocker_objs:
        enforce_body_clearance(
            obj,
            blocker_objs,
            min_gap=min_gap,
            push_bias=push_bias,
            smooth_iters=smooth_iters,
            pin_top_z=pin_top_z,
        )

    if thickness > 0.0:
        sol = obj.modifiers.new("Solidify", 'SOLIDIFY')
        sol.thickness = thickness
        sol.offset = 1.0  # strictly outward away from body!
        apply_modifiers(obj)

    set_smooth(obj)
    return obj


def _shift_clear_of_blockers(prop_objs, blocker_objs, push_dir, min_gap=0.012, max_steps=6):
    """
    Rigidly translate a solid prop assembly (e.g. leather satchel + flap + clasp + spare bomb)
    along push_dir until every vertex clears all blocker_objs by >= min_gap with zero distortion!
    """
    if not prop_objs or not blocker_objs:
        return
    p_dir = Vector(push_dir).normalized()
    if p_dir.length < 1e-5:
        return

    bpy.context.view_layer.update()
    depsgraph = bpy.context.evaluated_depsgraph_get()
    trees = []
    for b_obj in blocker_objs:
        if b_obj is None or b_obj.type != 'MESH' or len(b_obj.data.polygons) == 0:
            continue
        mw_b = b_obj.matrix_world
        trees.append((BVHTree.FromObject(b_obj, depsgraph), mw_b, mw_b.inverted_safe(), mw_b.to_3x3()))
    if not trees:
        return

    for _ in range(max_steps):
        bpy.context.view_layer.update()
        worst_deficit = 0.0
        for obj in prop_objs:
            if obj is None or obj.type != 'MESH':
                continue
            mw = obj.matrix_world
            for v in obj.data.vertices:
                wp = mw @ v.co
                for tree, mw_b, inv_b, rot_b in trees:
                    loc, norm, _idx, _dist = tree.find_nearest(inv_b @ wp)
                    if loc is None:
                        continue
                    wloc = mw_b @ loc
                    wnorm = (rot_b @ norm).normalized()
                    signed = (wp - wloc).dot(wnorm)
                    if signed < min_gap:
                        deficit = min_gap - signed
                        if deficit > worst_deficit:
                            worst_deficit = deficit
        if worst_deficit <= 1e-4:
            break
        shift = p_dir * (worst_deficit + 0.004)
        for obj in prop_objs:
            if obj is not None and obj.parent is None:
                obj.location += shift


def _bm_add_quad_grid(bm, grid, closed_u=False):
    """Build quad faces from a 2D list of BMVerts grid[row][col]."""
    rows = len(grid)
    cols = len(grid[0])
    for r in range(rows - 1):
        c_end = cols if closed_u else (cols - 1)
        for c in range(c_end):
            nc = (c + 1) % cols
            bm.faces.new((grid[r][c], grid[r][nc], grid[r + 1][nc], grid[r + 1][c]))


def _bm_add_swept_tube(bm, points, radii, segs=6, cap_ends=True, closed=False):
    """Append a parallel-transport tapered 3D swept tube directly into an existing BMesh."""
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
        r = max(0.0008, float(r))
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


def _paint_solid_cavity(obj, base_hex, cavity_strength=0.45, rim_hex=None):
    """Apply clean collector crevice-wash vertex shading to a cloth, skin, or stone sculpt."""
    base_rgb = hex_to_srgb(base_hex)
    rim_rgb = hex_to_srgb(rim_hex) if rim_hex else None

    def _fn(wpos, wnorm):
        if rim_rgb is not None:
            up_f = max(0.0, min(1.0, wnorm.z * 0.5 + 0.5))
            return lerp_rgb(base_rgb, rim_rgb, up_f * 0.34)
        return base_rgb

    paint_statue_vertex_colors(obj, _fn, cavity_strength=cavity_strength)


def _add_curved_armor_shell(
    name,
    center,
    basis,
    rx_r,
    ry_r,
    rz_r,
    arc_span,
    mat,
    u_segs=10,
    v_segs=7,
    thickness=0.012,
    rib_count=0,
    rib_amp=0.0,
    blocker_objs=None,
    min_gap=0.010,
    push_bias=None,
    taper_bottom=1.0,
):
    """Curved smooth metallic armor plate shell with optional horizontal ribs & BVH body clearance."""
    bm = bmesh.new()
    grid = []
    for iv in range(v_segs):
        v = (iv / float(v_segs - 1)) * 2.0 - 1.0  # -1 (bottom) .. +1 (top)
        t_v = 0.5 * (1.0 - v)  # 0 at top, 1 at bottom
        w_taper = 1.0 + (taper_bottom - 1.0) * (t_v ** 1.3)
        rib_bump = rib_amp * (0.5 + 0.5 * math.cos(v * math.pi * rib_count)) if rib_count > 0 else 0.0
        row = []
        for iu in range(u_segs):
            u = ((iu / float(u_segs - 1)) - 0.5) * arc_span * w_taper
            dome = math.cos(v * 0.58)
            px = math.sin(u) * (rx_r + rib_bump) * dome
            py = -math.cos(u) * (ry_r + rib_bump) * dome
            pz = math.sin(v * 0.84) * rz_r
            row.append(bm.verts.new(center + basis @ Vector((px, py, pz))))
        grid.append(row)
    _bm_add_quad_grid(bm, grid, closed_u=False)

    c_vec = Vector(center)
    if blocker_objs:
        return _finalize_cleared_shell(
            name,
            bm,
            mat,
            blocker_objs=blocker_objs,
            ref_point_fn=lambda _p: c_vec,
            min_gap=min_gap,
            thickness=thickness,
            push_bias=push_bias,
            smooth_iters=2,
            subsurf=0,
        )
    _orient_bm_outward(bm, lambda _p: c_vec)
    return _finalize_bmesh(name, bm, mat, smooth=True, solidify=thickness, solidify_offset=1.0)


# ===========================================================================
# 1. VILLAIN GREEN GOBLIN — CACKLING AERIAL SWOOP ON BAT-WINGED GLIDER
# ===========================================================================

def _build_goblin_head_and_hood(head, neck, body_obj, s, m_skin, m_purple_cloth, m_eye_yellow, m_maw_dark, m_teeth):
    """
    Sculpt Green Goblin's unmistakable maniacal cackling head & organically draped purple cap:
      - Long razor-pointed emerald Goblin ears piercing cleanly out the sides of his cap
      - Wicked steeply arched eyebrows, hooked Goblin nose, gaunt cheeks & sharp chin
      - Glowing demonic yellow slanted almond eyes (`mobile_mat_type=3`)
      - Wide ear-to-ear toothy maniacal grin with 10 sculpted ivory-white teeth
      - Resculpted royal-purple Goblin cap hugging his skull snugly and curving organically
        backward & downward into a soft draped pointed cloth tail (NO stiff banana-cone!).
    """
    objs = []

    # A) Pointed Goblin Ears + Wicked Arched Brows + Hooked Nose + Gaunt Chin (clean smooth emerald!)
    bm_feat = bmesh.new()

    for sign in (-1.0, 1.0):
        # Twin long swept pointed Goblin ears jutting sharply out & back-up from temples
        ear_stations = [
            # (t_c, rx_c, fy_c, h_r, th_r)
            (0.45, 0.056, -0.002, 0.023, 0.010),
            (0.50, 0.086, -0.012, 0.020, 0.0085),
            (0.56, 0.114, -0.024, 0.014, 0.0065),
            (0.63, 0.138, -0.036, 0.0075, 0.0038),
        ]
        ear_rings = []
        for tc, rxc, fyc, hr, thr in ear_stations:
            ring = []
            for k in range(6):
                a = 2.0 * math.pi * k / 6.0
                dt = math.sin(a) * hr / 0.16
                dfy = math.cos(a) * thr
                ring.append(bm_feat.verts.new(head.point(tc + dt, sign * rxc * s, (fyc + dfy) * s)))
            ear_rings.append(ring)
        _bm_add_quad_grid(bm_feat, ear_rings, closed_u=True)
        tip_v = bm_feat.verts.new(head.point(0.69, sign * 0.156 * s, -0.044 * s))
        last_r = ear_rings[-1]
        for k in range(6):
            nk = (k + 1) % 6
            bm_feat.faces.new((last_r[k], last_r[nk], tip_v))
        bm_feat.faces.new(list(reversed(ear_rings[0])))

        # Wicked steeply arched comic Goblin eyebrow ridges
        brow_pts = [
            head.point(0.515, sign * 0.008 * s, 0.074 * s),
            head.point(0.585, sign * 0.029 * s, 0.075 * s),
            head.point(0.620, sign * 0.050 * s, 0.058 * s),
        ]
        _bm_add_swept_tube(bm_feat, brow_pts, [0.008 * s, 0.009 * s, 0.006 * s], segs=6, cap_ends=True)

        # Gaunt sinister cheekbones framing his wide cackling grin
        ret_ck = bmesh.ops.create_uvsphere(bm_feat, u_segments=8, v_segments=6, radius=1.0)
        ck_xf = (
            Matrix.Translation(head.point(0.36, sign * 0.045 * s, 0.054 * s))
            @ (head.basis @ rot_deg(0, 0, sign * 24)).to_4x4()
            @ Matrix.Diagonal((0.021 * s, 0.021 * s, 0.014 * s, 1.0))
        )
        bmesh.ops.transform(bm_feat, matrix=ck_xf, verts=ret_ck["verts"])

    # Hooked pointed Goblin nose
    nose_pts = [
        head.point(0.51, 0.0, 0.070 * s),
        head.point(0.42, 0.0, 0.092 * s),
        head.point(0.35, 0.0, 0.102 * s),
        head.point(0.31, 0.0, 0.090 * s),
    ]
    _bm_add_swept_tube(bm_feat, nose_pts, [0.0115 * s, 0.011 * s, 0.008 * s, 0.0036 * s], segs=6, cap_ends=True)

    # Sharp wickedly jutting pointed Goblin chin
    chin_pts = [
        head.point(0.11, 0.0, 0.054 * s),
        head.point(0.03, 0.0, 0.074 * s),
        head.point(-0.02, 0.0, 0.084 * s),
    ]
    _bm_add_swept_tube(bm_feat, chin_pts, [0.023 * s, 0.017 * s, 0.0085 * s], segs=7, cap_ends=True)

    feat_obj = _finalize_bmesh("GoblinFaceFeatures", bm_feat, m_skin, smooth=True)
    _paint_solid_cavity(feat_obj, "#16a34a", cavity_strength=0.42, rim_hex="#22c55e")
    objs.append(feat_obj)

    # B) Glowing Yellow Demonic Eyes (`mobile_mat_type=3`)
    bm_eyes = bmesh.new()
    for sign in (-1.0, 1.0):
        e_pts = [
            head.point(0.470, sign * 0.012 * s, 0.073 * s),
            head.point(0.505, sign * 0.028 * s, 0.073 * s),
            head.point(0.555, sign * 0.047 * s, 0.060 * s),
        ]
        _bm_add_swept_tube(bm_eyes, e_pts, [0.0040 * s, 0.0102 * s, 0.0035 * s], segs=6, cap_ends=True)
    objs.append(_finalize_bmesh("GoblinDemonicEyes", bm_eyes, m_eye_yellow, smooth=True))

    # C) Wide Maniacal Dark Grinning Maw Cavity + 10 Gleaming Ivory-White Grinning Teeth
    bm_maw = bmesh.new()
    maw_pts = []
    maw_rads = []
    for k in range(9):
        u = (k / 8.0) * 2.0 - 1.0
        ang = u * math.radians(64)
        t_m = 0.175 + 0.120 * (u * u)
        rx_m = math.sin(ang) * 0.055 * s
        fy_m = math.cos(ang) * 0.073 * s + 0.006 * s
        maw_pts.append(head.point(t_m, rx_m, fy_m))
        maw_rads.append((0.019 * (1.0 - 0.55 * (u * u))) * s)
    _bm_add_swept_tube(bm_maw, maw_pts, maw_rads, segs=6, cap_ends=True)
    objs.append(_finalize_bmesh("GoblinGrinCavity", bm_maw, m_maw_dark, smooth=True))

    bm_teeth = bmesh.new()
    for ang_d in (-46, -28, -10, 10, 28, 46):
        u = ang_d / 64.0
        ang = math.radians(ang_d)
        ca, sa = math.cos(ang), math.sin(ang)
        t_top = 0.244 + 0.102 * (u * u)
        rx_t = sa * 0.056 * s
        fy_t = ca * 0.079 * s + 0.007 * s
        flen = 0.021 if abs(ang_d) in (28, 46) else 0.017
        p0 = head.point(t_top, rx_t, fy_t)
        p1 = head.point(t_top - flen / 0.16, rx_t * 0.96, fy_t + 0.003 * s)
        _bm_add_swept_tube(bm_teeth, [p0, p1], [0.0054 * s, 0.0018 * s], segs=5, cap_ends=True)

    for ang_d in (-32, -11, 11, 32):
        u = ang_d / 64.0
        ang = math.radians(ang_d)
        ca, sa = math.cos(ang), math.sin(ang)
        t_bot = 0.114 + 0.102 * (u * u)
        rx_t = sa * 0.053 * s
        fy_t = ca * 0.079 * s + 0.007 * s
        p0 = head.point(t_bot, rx_t, fy_t)
        p1 = head.point(t_bot + 0.016 / 0.16, rx_t * 0.96, fy_t + 0.002 * s)
        _bm_add_swept_tube(bm_teeth, [p0, p1], [0.0050 * s, 0.0018 * s], segs=5, cap_ends=True)
    objs.append(_finalize_bmesh("GoblinGrinTeeth", bm_teeth, m_teeth, smooth=True))

    # D) Resculpted Iconic Purple Goblin Cap — Snug Skull-Hugging Cowl + Organic Drooping Cloth Tail!
    # Hugs forehead/temples with a sinister widow's peak (clearing pointed ears cleanly!), wraps
    # smoothly around the cranium, and drapes organically BACKWARD & DOWNWARD over his upper back
    # with natural soft cloth folds and a gently curled cloth tip (NO stiff sticking-up banana-cone!).
    bm_hood = bmesh.new()
    u_segs = 20
    # Cross-section stations from snug hairline brow -> skull dome -> gathered cloth fold -> drooping tail
    hood_rings_def = [
        # (t_center, t_half, rx_rad, fy_top, fy_side, fy_bot, x_drape, fold_amp)
        (0.58, 0.28, 0.072,  0.072,  0.012, -0.058,  0.000, 0.002),  # Snug brow hairline -> temples -> nape
        (0.66, 0.45, 0.078,  0.036, -0.022, -0.078, -0.004, 0.004),  # High skull-hugging cranium crown
        (0.62, 0.45, 0.075, -0.024, -0.068, -0.098, -0.010, 0.006),  # Rear occiput crown dome
        (0.52, 0.30, 0.058, -0.090, -0.114, -0.126, -0.018, 0.008),  # Softly gathered cloth fold behind head
        (0.30, 0.20, 0.044, -0.148, -0.162, -0.170, -0.028, 0.007),  # Naturally curving downward over upper back
        (0.04, 0.13, 0.030, -0.198, -0.206, -0.212, -0.036, 0.005),  # Draped drooping cloth mid-tail
        (-0.22, 0.08, 0.018, -0.236, -0.242, -0.246, -0.040, 0.003), # Slender curved hanging cloth taper
        (-0.42, 0.04, 0.009, -0.262, -0.266, -0.268, -0.042, 0.001), # Soft naturally curled pointed cloth tip!
    ]
    hood_grid = []
    ring_centers = []
    for ri, (tc, th, rxr, fyt, fys, fyb, xd, famp) in enumerate(hood_rings_def):
        ring = []
        ring_centers.append(head.point(tc, xd * s, fys * s))
        for iu in range(u_segs):
            a = 2.0 * math.pi * iu / u_segs  # 0=top crown, pi=bottom nape
            ca, sa = math.cos(a), math.sin(a)
            # Sinister widow's peak V-dip at center forehead!
            brow_v = -0.080 * (max(0.0, ca) ** 3.0) if ri == 0 else (-0.025 * (max(0.0, ca) ** 3.0) if ri == 1 else 0.0)
            # Subtle ear-arch lift on the sides at front hairline so pointed ears pierce cleanly below!
            ear_lift = 0.040 * (abs(sa) ** 2.2) if ri == 0 else 0.0
            fold = math.sin(a * 4.0 + ri * 0.95) * famp
            t_val = tc + ca * (th + fold * 1.1) + brow_v + ear_lift
            rx_val = sa * (rxr + fold) * s + xd * s
            if ca >= 0.0:
                fy_val = (fys * (1.0 - ca) + fyt * ca) * s
            else:
                fy_val = (fys * (1.0 + ca) + fyb * (-ca)) * s
            ring.append(bm_hood.verts.new(head.point(t_val, rx_val, fy_val)))
        hood_grid.append(ring)

    _bm_add_quad_grid(bm_hood, hood_grid, closed_u=True)
    # Close soft curled pointed cloth tip cleanly
    hood_tip_v = bm_hood.verts.new(head.point(-0.50, -0.044 * s, -0.278 * s))
    last_ring = hood_grid[-1]
    for iu in range(u_segs):
        niu = (iu + 1) % u_segs
        bm_hood.faces.new((last_ring[iu], last_ring[niu], hood_tip_v))

    def _hood_ref(pt):
        best_c = ring_centers[0]
        best_d = 1e9
        for rc in ring_centers:
            d = (pt - rc).length
            if d < best_d:
                best_d, best_c = d, rc
        return best_c

    hood_obj = _finalize_cleared_shell(
        "GoblinPointedHood",
        bm_hood,
        m_purple_cloth,
        blocker_objs=[body_obj],
        ref_point_fn=_hood_ref,
        min_gap=0.010,
        thickness=0.008 * s,
        push_bias=Vector((0.0, 0.55, 0.55)),
        smooth_iters=3,
        pin_top_z=None,
        subsurf=1,
    )
    _paint_solid_cavity(hood_obj, "#7e22ce", cavity_strength=0.48, rim_hex="#a855f7")
    objs.append(hood_obj)

    return objs


def _build_goblin_costume_props(skel, body_obj, s, b, m_purple_cloth, m_leather, m_brass, m_pumpkin_spare):
    """
    Sculpt Green Goblin's sleek classic comic-book cloth & leather costume overlays with BVH clearance:
      - Sleek naturally contoured royal-purple tunic with layered jagged medieval hem (zero thigh clipping!)
      - Scalloped royal-purple shoulder collar mantle
      - Crisp 3D flared purple glove cuffs & turned-down pirate/elf boot cuffs
      - Sleek gracefully curved upturned elf-boot toes
      - Contoured brown leather waist belt + brass buckle
      - Flat-ribbon diagonal leather bandolier strap cleared cleanly over torso/tunic via BVH
      - Sculpted rounded leather pumpkin-bomb satchel + folded flap + brass clasp + spare pumpkin bomb!
    """
    objs = []
    chest = skel.b("chest")
    abd = skel.b("abdomen")
    pelv = skel.b("pelvis")
    neck = skel.b("neck")

    pelv_origin = pelv.point(0.5, 0.0, 0.0)
    pelv_up = pelv.basis @ Vector((0.0, 0.0, 1.0))
    chest_origin = chest.point(0.5, 0.0, 0.0)
    chest_up = chest.basis @ Vector((0.0, 0.0, 1.0))

    # 1) Sleek Contoured Belted Purple Tunic with Layered Jagged Medieval Hem (NO stiff bell!)
    bm_tunic = bmesh.new()
    u_segs = 28
    rows = 8
    skirt_grid = []
    for r in range(rows):
        v = r / float(rows - 1)  # 0=snug waist -> 1=layered jagged medieval hem
        row = []
        for iu in range(u_segs):
            a = 2.0 * math.pi * iu / u_segs  # 0=front (+fy), pi=back (-fy)
            ca, sa = math.cos(a), math.sin(a)
            # 6 crisp medieval pointed tunic lappets around the hem (front tabard, 2 front-sides, 2 rear-sides, back)
            point_hem = 0.044 * s * (v ** 1.35) * (0.5 + 0.5 * math.cos(a * 6.0))
            # Natural upward contour arch over raised crouching front thighs so hem flows sleekly clear!
            thigh_arch = 0.036 * s * (v ** 1.1) * max(0.0, ca) * (abs(sa) ** 0.7)
            pleat = math.sin(a * 6.0 + v * 0.8) * 0.008 * s * (0.2 + 0.8 * v)
            # Sleek tailored waist tapering gently over hips (NOT a wide stiff bell cone!)
            rx_rad = (0.138 + 0.052 * (v ** 1.05)) * b * s + pleat
            fy_rad = (0.104 + 0.044 * (v ** 1.05)) * s + pleat
            wind_bk = -0.042 * s * (v ** 1.45)
            front_lift = 0.022 * s * (v ** 1.1) * max(0.0, ca)
            rx = sa * rx_rad
            fy = ca * fy_rad + wind_bk + front_lift
            uz = 0.042 * s - (0.168 * s * v + point_hem - thigh_arch)
            row.append(bm_tunic.verts.new(pelv.point(0.62, rx, fy, uz)))
        skirt_grid.append(row)
    _bm_add_quad_grid(bm_tunic, skirt_grid, closed_u=True)

    tunic_obj = _finalize_cleared_shell(
        "GoblinPurpleTunic",
        bm_tunic,
        m_purple_cloth,
        blocker_objs=[body_obj],
        ref_point_fn=lambda pt: _project_onto_axis(pt, pelv_origin, pelv_up),
        min_gap=0.018,
        thickness=0.0085 * s,
        push_bias=Vector((0.0, 0.25, 0.14)),
        smooth_iters=4,
        pin_top_z=None,
        subsurf=1,
    )
    _paint_solid_cavity(tunic_obj, "#7e22ce", cavity_strength=0.46, rim_hex="#a855f7")
    objs.append(tunic_obj)

    # 2) Scalloped Royal-Purple Shoulder Collar Mantle (BVH-cleared cleanly over clavicles!)
    bm_collar = bmesh.new()
    m_segs = 22
    m_rows = [
        (neck,  0.42, 0.068 * b, 0.064),
        (chest, 0.94, 0.136 * b, 0.098),
        (chest, 0.80, 0.172 * b, 0.110),
    ]
    m_grid = []
    for ri, (mb, tc, rxr, fyr) in enumerate(m_rows):
        row = []
        for iu in range(m_segs):
            a = 2.0 * math.pi * iu / m_segs
            scallop = -0.042 * (0.5 + 0.5 * math.cos(a * 6.0)) * (ri / 2.0) if mb is chest else 0.0
            row.append(bm_collar.verts.new(mb.point(tc + scallop, math.sin(a) * rxr * s, math.cos(a) * fyr * s)))
        m_grid.append(row)
    _bm_add_quad_grid(bm_collar, m_grid, closed_u=True)

    collar_obj = _finalize_cleared_shell(
        "GoblinPurpleCollar",
        bm_collar,
        m_purple_cloth,
        blocker_objs=[body_obj],
        ref_point_fn=lambda pt: _project_onto_axis(pt, chest_origin, chest_up),
        min_gap=0.012,
        thickness=0.008 * s,
        push_bias=Vector((0.0, 0.0, 0.35)),
        smooth_iters=3,
        subsurf=1,
    )
    _paint_solid_cavity(collar_obj, "#7e22ce", cavity_strength=0.46, rim_hex="#a855f7")
    objs.append(collar_obj)

    # 3) Crisp 3D Flared Purple Pirate Boot Cuffs & Glove Gauntlet Cuffs (BVH-cleared!)
    for side in ("L", "R"):
        sh = skel.b(f"shin_{side}")
        bm_bc = bmesh.new()
        b_segs = 18
        b_rings = []
        for t_s, rx_s, ry_s, flare_v in [
            (0.46, 0.047 * b * s, 0.049 * s, 0.0),   # Snug ankle/mid-shin sleeve base
            (0.36, 0.056 * b * s, 0.058 * s, 0.45),  # Mid flared turn-down cuff
            (0.26, 0.065 * b * s, 0.068 * s, 1.0),   # Iconic pointed pirate boot rim!
        ]:
            ring = []
            for k in range(b_segs):
                a = 2.0 * math.pi * k / b_segs
                ca, sa = math.cos(a), math.sin(a)
                v_peak = -0.10 * (max(0.0, sa) ** 2.0) * flare_v
                ring.append(bm_bc.verts.new(sh.point(t_s + v_peak, ca * rx_s, sa * ry_s)))
            b_rings.append(ring)
        _bm_add_quad_grid(bm_bc, b_rings, closed_u=True)
        bc_obj = _finalize_cleared_shell(
            f"GoblinBootCuff_{side}",
            bm_bc,
            m_purple_cloth,
            blocker_objs=[body_obj],
            ref_point_fn=lambda pt, b_=sh: _project_onto_axis(pt, b_.start, b_.vec),
            min_gap=0.008,
            thickness=0.0085 * s,
            smooth_iters=2,
        )
        _paint_solid_cavity(bc_obj, "#7e22ce", cavity_strength=0.45, rim_hex="#a855f7")
        objs.append(bc_obj)

        # Crisp 3D Flared Purple Glove Gauntlet Cuff on each forearm!
        fa = skel.b(f"farm_{side}")
        bm_gc = bmesh.new()
        g_segs = 16
        g_rings = []
        for t_s, rx_s, ry_s, flare_v in [
            (0.58, 0.039 * b * s, 0.038 * s, 0.0),
            (0.47, 0.047 * b * s, 0.046 * s, 0.5),
            (0.36, 0.055 * b * s, 0.054 * s, 1.0),
        ]:
            ring = []
            for k in range(g_segs):
                a = 2.0 * math.pi * k / g_segs
                ca, sa = math.cos(a), math.sin(a)
                v_peak = -0.07 * (max(0.0, sa) ** 2.0) * flare_v
                ring.append(bm_gc.verts.new(fa.point(t_s + v_peak, ca * rx_s, sa * ry_s)))
            g_rings.append(ring)
        _bm_add_quad_grid(bm_gc, g_rings, closed_u=True)
        gc_obj = _finalize_cleared_shell(
            f"GoblinGloveCuff_{side}",
            bm_gc,
            m_purple_cloth,
            blocker_objs=[body_obj],
            ref_point_fn=lambda pt, b_=fa: _project_onto_axis(pt, b_.start, b_.vec),
            min_gap=0.007,
            thickness=0.0075 * s,
            smooth_iters=2,
        )
        _paint_solid_cavity(gc_obj, "#7e22ce", cavity_strength=0.45, rim_hex="#a855f7")
        objs.append(gc_obj)

    # 4) Sleek Curved Upturned Elf-Boot Toes (proportional, sharp & classic — never clown-long!)
    bm_toes = bmesh.new()
    for side in ("L", "R"):
        ft = skel.b(f"foot_{side}")
        ft_fwd = ft.basis @ Vector((0.0, -1.0, 0.0))
        ft_up = ft.basis @ Vector((0.0, 0.0, 1.0))
        toe_anchor = ft.point(0.84, 0.0, 0.0)
        toe_pts = [
            toe_anchor,
            toe_anchor + ft_fwd * (0.026 * s) + ft_up * (0.005 * s),
            toe_anchor + ft_fwd * (0.048 * s) + ft_up * (0.022 * s),
            toe_anchor + ft_fwd * (0.058 * s) + ft_up * (0.044 * s),
        ]
        _bm_add_swept_tube(bm_toes, toe_pts, [0.028 * s, 0.021 * s, 0.012 * s, 0.0038 * s], segs=8, cap_ends=True)
    toes_obj = _finalize_bmesh("GoblinPointedBootToes", bm_toes, m_purple_cloth, smooth=True)
    _paint_solid_cavity(toes_obj, "#7e22ce", cavity_strength=0.45, rim_hex="#a855f7")
    objs.append(toes_obj)

    # 5) Contoured Brown Leather Waist Belt (BVH-cleared over tunic!) + Beveled Brass Buckle
    bm_belt = bmesh.new()
    belt_segs = 22
    belt_rings = []
    for t_b, rx_b, fy_b in [
        (-0.04, 0.146 * b * s, 0.114 * s),
        ( 0.09, 0.144 * b * s, 0.112 * s),
        ( 0.22, 0.142 * b * s, 0.110 * s),
    ]:
        ring = []
        for k in range(belt_segs):
            a = 2.0 * math.pi * k / belt_segs
            ring.append(bm_belt.verts.new(abd.point(t_b, math.sin(a) * rx_b, math.cos(a) * fy_b)))
        belt_rings.append(ring)
    _bm_add_quad_grid(bm_belt, belt_rings, closed_u=True)
    belt_obj = _finalize_cleared_shell(
        "GoblinWaistBelt",
        bm_belt,
        m_leather,
        blocker_objs=[body_obj, tunic_obj],
        ref_point_fn=lambda pt: _project_onto_axis(pt, pelv_origin, pelv_up),
        min_gap=0.006,
        thickness=0.0085 * s,
        smooth_iters=2,
    )
    objs.append(belt_obj)

    belt_buckle = add_faceted_box(
        "GoblinBeltBuckle",
        abd.point(0.09, 0.0, 0.120 * s),
        (0.052 * s, 0.020 * s, 0.044 * s),
        abd.basis,
        m_brass,
        bevel=0.0045 * s,
        smooth=False,
    )
    _shift_clear_of_blockers([belt_buckle], [body_obj, tunic_obj], abd.basis @ Vector((0.0, -1.0, 0.0)), min_gap=0.004)
    objs.append(belt_buckle)

    # 6) Sleek Flat-Ribbon Diagonal Leather Bandolier Strap Draped Cleanly Over Torso (BVH-cleared!)
    # Sweeps diagonally from left shoulder across chest -> right hip satchel -> across back -> left shoulder!
    strap_ctrl = [
        chest.point(0.93, -0.098 * b * s,  0.042 * s),
        chest.point(0.76, -0.052 * b * s,  0.114 * s),
        chest.point(0.52,  0.012 * b * s,  0.124 * s),
        abd.point(0.70,    0.086 * b * s,  0.110 * s),
        pelv.point(0.54,   0.148 * b * s,  0.022 * s),   # Right hip satchel anchor
        abd.point(0.54,    0.110 * b * s, -0.090 * s),
        chest.point(0.40,  0.036 * b * s, -0.114 * s),
        chest.point(0.70, -0.046 * b * s, -0.116 * s),
        chest.point(0.94, -0.098 * b * s, -0.036 * s),
    ]
    # Upsample loop smoothly via Catmull-Rom-like subdivision (27 smooth stations around torso)
    n_ctrl = len(strap_ctrl)
    strap_loop = []
    for i in range(n_ctrl):
        p_prev = strap_ctrl[(i - 1) % n_ctrl]
        p0 = strap_ctrl[i]
        p1 = strap_ctrl[(i + 1) % n_ctrl]
        p_next = strap_ctrl[(i + 2) % n_ctrl]
        for sub_k in range(3):
            t = sub_k / 3.0
            t2 = t * t
            t3 = t2 * t
            # Centripetal-like Catmull-Rom interpolation
            pt = 0.5 * (
                (2.0 * p0)
                + (-p_prev + p1) * t
                + (2.0 * p_prev - 5.0 * p0 + 4.0 * p1 - p_next) * t2
                + (-p_prev + 3.0 * p0 - 3.0 * p1 + p_next) * t3
            )
            strap_loop.append(pt)

    torso_center = chest.point(0.42, 0.0, 0.0)
    bm_strap = bmesh.new()
    strap_w = 0.016 * s  # half-width -> 3.2cm sleek flat leather strap
    strap_grid = [[], [], []]
    n_sl = len(strap_loop)
    for i in range(n_sl):
        p = strap_loop[i]
        tan = (strap_loop[(i + 1) % n_sl] - strap_loop[(i - 1) % n_sl]).normalized()
        out_n = (p - torso_center).normalized()
        side_v = tan.cross(out_n)
        if side_v.length < 1e-5:
            side_v = Vector((1.0, 0.0, 0.0))
        else:
            side_v.normalize()
        strap_grid[0].append(bm_strap.verts.new(p - side_v * strap_w))
        strap_grid[1].append(bm_strap.verts.new(p + out_n * (0.002 * s)))
        strap_grid[2].append(bm_strap.verts.new(p + side_v * strap_w))
    _bm_add_quad_grid(bm_strap, strap_grid, closed_u=True)

    strap_obj = _finalize_cleared_shell(
        "GoblinLeatherBandolierStrap",
        bm_strap,
        m_leather,
        blocker_objs=[body_obj, tunic_obj, collar_obj, belt_obj],
        ref_point_fn=lambda _pt: torso_center,
        min_gap=0.008,
        thickness=0.007 * s,
        smooth_iters=3,
    )
    objs.append(strap_obj)

    # Brass chest strap buckle clamped cleanly onto the front cleared bandolier strap!
    strap_clasp = add_faceted_box(
        "GoblinStrapBuckle",
        chest.point(0.60, -0.016 * b * s, 0.134 * s),
        (0.030 * s, 0.014 * s, 0.034 * s),
        chest.basis @ rot_deg(0, 0, 36),
        m_brass,
        bevel=0.003 * s,
        smooth=False,
    )
    _shift_clear_of_blockers([strap_clasp], [body_obj, tunic_obj, collar_obj], chest.basis @ Vector((0.0, -1.0, 0.0)), min_gap=0.007)
    objs.append(strap_clasp)

    # 7) Sculpted Rounded Brown Leather Pumpkin-Bomb Satchel Pouch at Right Hip (BVH-cleared!)
    pouch_center = pelv.point(0.28, 0.195 * b * s, -0.012 * s)
    pouch_rot = pelv.basis @ rot_deg(10.0, -16.0, -10.0)
    satchel_parts = []

    # Contoured rounded saddle-bag pouch body (smooth organic leather curve, NOT a harsh cube!)
    bm_bag = bmesh.new()
    ret_bg = bmesh.ops.create_uvsphere(bm_bag, u_segments=14, v_segments=10, radius=1.0)
    for v in ret_bg["verts"]:
        # Flatten back slightly against hip, round outer saddle-bag belly, slightly squashed rectangular saddle silhouette
        vx, vy, vz = v.co.x, v.co.y, v.co.z
        vx = math.copysign(abs(vx) ** 0.80, vx) * (0.044 * s)
        vy = math.copysign(abs(vy) ** 0.72, vy) * (0.072 * s)
        vz = math.copysign(abs(vz) ** 0.74, vz) * (0.068 * s)
        v.co = pouch_center + pouch_rot @ Vector((vx, vy, vz))
    bag_body = _finalize_bmesh("GoblinBombSatchelBody", bm_bag, m_leather, smooth=True)
    satchel_parts.append(bag_body)

    # Folded curved leather satchel flap
    flap_pos = pouch_center + pouch_rot @ Vector((0.014 * s, 0.0, 0.042 * s))
    bag_flap = add_faceted_box(
        "GoblinBombSatchelFlap",
        flap_pos,
        (0.066 * s, 0.136 * s, 0.046 * s),
        pouch_rot @ rot_deg(0.0, 18.0, 0.0),
        m_leather,
        bevel=0.012 * s,
        smooth=True,
    )
    satchel_parts.append(bag_flap)

    # Gleaming brass latch clasp on satchel flap
    clasp_pos = pouch_center + pouch_rot @ Vector((0.045 * s, 0.0, 0.008 * s))
    bag_clasp = add_faceted_box(
        "GoblinBombSatchelClasp",
        clasp_pos,
        (0.013 * s, 0.026 * s, 0.030 * s),
        pouch_rot,
        m_brass,
        bevel=0.003 * s,
        smooth=False,
    )
    satchel_parts.append(bag_clasp)

    # Spare glowing orange pumpkin bomb peeking out from under the leather flap!
    bm_spare = bmesh.new()
    ret_sp = bmesh.ops.create_icosphere(bm_spare, subdivisions=1, radius=0.028 * s)
    spare_pos = pouch_center + pouch_rot @ Vector((0.010 * s, -0.036 * s, 0.056 * s))
    bmesh.ops.transform(bm_spare, matrix=Matrix.Translation(spare_pos), verts=ret_sp["verts"])
    bag_spare = _finalize_bmesh("GoblinSparePumpkin", bm_spare, m_pumpkin_spare, smooth=True)
    satchel_parts.append(bag_spare)

    # Rigidly clear entire satchel assembly from body & purple tunic hem (ZERO clipping!)
    hip_out_dir = (pouch_center - pelv_origin).normalized()
    _shift_clear_of_blockers(satchel_parts, [body_obj, tunic_obj], hip_out_dir, min_gap=0.012)
    objs.extend(satchel_parts)

    return objs


def _build_goblin_glider(skel, s, m_gunmetal, m_purple_steel, m_chrome, m_thruster_glow):
    """
    Build the sleek metallic Bat-Winged Goblin Glider locked directly underneath BOTH elf-boots:
      - Calibrated bright metallic slate-steel airfoil bat-wings (`#64748b, metallic=0.62, roughness=0.28`)
      - Central beveled armored spine, menacing bat-prow cowling & glowing amber sensor slits
      - Twin serrated gleaming chrome-steel nose fangs jutting boldly forward
      - Armored foot pads & curved chrome stirrup arches locking BOTH elf-boots squarely onto the deck
      - Twin sleek rear jet thruster nozzles with glowing amber cores!
    Returns (objs, thruster_anchors, glider_center).
    """
    objs = []
    foot_L = skel.b("foot_L")
    foot_R = skel.b("foot_R")

    # Exact sole positions beneath both level crouching boots!
    sole_L = foot_L.point(0.48, 0.0, 0.0) - Vector((0.0, 0.0, 0.030 * s))
    sole_R = foot_R.point(0.48, 0.0, 0.0) - Vector((0.0, 0.0, 0.030 * s))

    # Build orthonormal glider basis: X = wing span (L->R), Y = rear (+Y), Z = deck normal (+Z)
    g_right = sole_R - sole_L
    g_right.y *= 0.25  # Keep glider aimed squarely forward (-Y) with dynamic bank matching feet!
    g_right.normalize()
    fwd_hint = Vector((0.02, -1.0, 0.01)).normalized()
    g_up = g_right.cross(-fwd_hint).normalized()
    if g_up.z < 0.0:
        g_up = -g_up
    g_back = g_up.cross(g_right).normalized()
    g_basis = Matrix((g_right, g_back, g_up)).transposed()

    # Position glider fuselage deck cleanly below boot soles so boots rest flush on foot pads!
    center = (sole_L + sole_R) * 0.5 - g_up * 0.028

    def _g_pt(x, y, z):
        return center + g_basis @ Vector((x, y, z))

    # 1) Central Sculpted Metallic Armored Glider Fuselage Spine & Menacing Bat-Prow
    objs.append(add_faceted_box(
        "GliderFuselageCore", _g_pt(0.0, 0.005, -0.008),
        (0.148, 0.330, 0.050), g_basis, m_gunmetal, bevel=0.011, smooth=False,
    ))
    objs.append(add_faceted_box(
        "GliderNoseCowl", _g_pt(0.0, -0.165, -0.002),
        (0.112, 0.118, 0.042), g_basis @ rot_deg(10.0, 0.0, 0.0), m_purple_steel, bevel=0.009, smooth=False,
    ))
    for sign in (-1.0, 1.0):
        objs.append(add_faceted_box(
            f"GliderHeadlight_{'L' if sign < 0 else 'R'}",
            _g_pt(sign * 0.027, -0.220, 0.004),
            (0.023, 0.010, 0.010), g_basis @ rot_deg(8.0, 0.0, -sign * 18.0),
            m_thruster_glow, bevel=0.002, smooth=False,
        ))

    # 2) Swept Jagged Scalloped Bat-Wing Blades (Left & Right) — true solid beveled 3D airfoils!
    bm_wings = bmesh.new()
    for sign in (-1.0, 1.0):
        # 5 chordwise airfoil rib stations from fuselage root out to swept upturned razor bat-wingtip
        wing_stations = [
            # (x_out, y_lead, y_trail, z_mid, thick_z)
            (0.064, -0.150,  0.140, -0.004, 0.022),  # Root fairing into fuselage
            (0.185, -0.130,  0.100,  0.002, 0.018),  # Wide stable boot deck station!
            (0.278, -0.102,  0.156,  0.012, 0.015),  # Sharp scalloped bat-cusp peak 1
            (0.352, -0.052,  0.084,  0.028, 0.011),  # Outer bat-wing scallop 2
            (0.432,  0.028,  0.138,  0.056, 0.007),  # Swept-back razor upturned bat wingtip!
        ]
        w_rings = []
        for x_o, yl, yt, zm, th in wing_stations:
            ym = yl * 0.62 + yt * 0.38
            ring = [
                bm_wings.verts.new(_g_pt(sign * x_o, yl, zm)),
                bm_wings.verts.new(_g_pt(sign * x_o, ym, zm + th)),
                bm_wings.verts.new(_g_pt(sign * x_o, yt, zm - 0.002)),
                bm_wings.verts.new(_g_pt(sign * x_o, ym, zm - th * 0.85)),
            ]
            w_rings.append(ring)
        _bm_add_quad_grid(bm_wings, w_rings, closed_u=True)
        bm_wings.faces.new(list(reversed(w_rings[0])))
        bm_wings.faces.new(w_rings[-1])

        # Raised purple-steel bat-wing leading-edge spine rib
        spar_pts = [
            _g_pt(sign * 0.070, -0.142, 0.012),
            _g_pt(sign * 0.215, -0.110, 0.018),
            _g_pt(sign * 0.350, -0.048, 0.036),
            _g_pt(sign * 0.438,  0.032, 0.062),
        ]
        objs.append(add_tapered_curve_mesh(
            f"GliderWingRib_{'L' if sign < 0 else 'R'}",
            spar_pts, [0.013, 0.011, 0.0085, 0.0038], m_purple_steel, segs=6, cap_ends=True,
        ))
        # Diagonal chrome bat-membrane finger strut pointing back to scallop cusp
        cusp_pts = [
            _g_pt(sign * 0.145, -0.092, 0.014),
            _g_pt(sign * 0.280,  0.162, 0.014),
        ]
        objs.append(add_tapered_curve_mesh(
            f"GliderBatCuspRib_{'L' if sign < 0 else 'R'}",
            cusp_pts, [0.009, 0.0032], m_chrome, segs=5, cap_ends=True,
        ))

    objs.append(_finalize_bmesh("GliderBatWings", bm_wings, m_gunmetal, smooth=False, bevel=0.003))

    # 3) Front Twin Serrated Gleaming Chrome Nose Fangs jutting boldly forward!
    bm_spikes = bmesh.new()
    for sign in (-1.0, 1.0):
        sp_pts = [
            _g_pt(sign * 0.056, -0.136, 0.002),
            _g_pt(sign * 0.086, -0.232, 0.008),
            _g_pt(sign * 0.070, -0.320, 0.020),
        ]
        _bm_add_swept_tube(bm_spikes, sp_pts, [0.017, 0.012, 0.0026], segs=5, cap_ends=True)
        for by, bx_off in [(-0.192, 0.021), (-0.252, 0.019)]:
            b0 = _g_pt(sign * 0.076, by, 0.006)
            b1 = _g_pt(sign * (0.076 + bx_off), by - 0.022, 0.010)
            _bm_add_swept_tube(bm_spikes, [b0, b1], [0.007, 0.0018], segs=4, cap_ends=True)
    objs.append(_finalize_bmesh("GliderSerratedSpikes", bm_spikes, m_chrome, smooth=False))

    # 4) Armored Foot Deck Plates & Curved Chrome Foot Stirrups Locking BOTH Boots Squarely Onto Glider!
    bm_stir = bmesh.new()
    for side, sole_pt, ft_bone in [("L", sole_L, foot_L), ("R", sole_R, foot_R)]:
        ft_fwd = (ft_bone.basis @ Vector((0.0, -1.0, 0.0)))
        ft_fwd_flat = (ft_fwd - g_up * ft_fwd.dot(g_up)).normalized()
        ft_r_flat = ft_fwd_flat.cross(g_up).normalized()
        pad_basis = Matrix((ft_r_flat, -ft_fwd_flat, g_up)).transposed()

        # Armored traction deck pad resting squarely under boot sole & anchored cleanly into wing top
        pad_pos = sole_pt - g_up * 0.006
        objs.append(add_faceted_box(
            f"GliderFootPad_{side}", pad_pos, (0.098, 0.160, 0.020),
            pad_basis, m_purple_steel, bevel=0.004, smooth=False,
        ))
        # Curved chrome stirrup arch hugging cleanly over the boot instep!
        arch_pts = []
        for k in range(11):
            a = (k / 10.0) * math.pi
            arch_pts.append(
                sole_pt
                + ft_r_flat * (math.cos(a) * 0.052 * s)
                + g_up * (math.sin(a) * 0.064 * s + 0.002)
            )
        _bm_add_swept_tube(bm_stir, arch_pts, 0.008 * s, segs=6, cap_ends=True)
    objs.append(_finalize_bmesh("GliderFootStirrups", bm_stir, m_chrome, smooth=True))

    # 5) Twin Sleek Rear Jet Thruster Nozzles + Glowing Amber Cores + Recessed Ventral Stabilizer Ring
    thruster_anchors = []
    noz_basis = _basis_from_z(g_back, g_up)
    for sign, tag in [(-1.0, "L"), (1.0, "R")]:
        noz_pos = _g_pt(sign * 0.072, 0.162, -0.012)
        objs.append(add_faceted_cylinder(
            f"GliderRearNozzle_{tag}", noz_pos, 0.036, 0.028, 0.074,
            noz_basis, m_gunmetal, segs=14, bevel=0.004, smooth=True,
        ))
        # Gleaming chrome nozzle exhaust rim ring
        objs.append(add_faceted_cylinder(
            f"GliderNozzleRim_{tag}", noz_pos + g_back * 0.032, 0.032, 0.030, 0.012,
            noz_basis, m_chrome, segs=14, bevel=0.002, smooth=True,
        ))
        core_pos = noz_pos + g_back * 0.030
        objs.append(add_faceted_cylinder(
            f"GliderThrusterGlow_{tag}", core_pos, 0.024, 0.019, 0.020,
            noz_basis, m_thruster_glow, segs=12, bevel=0.002, smooth=True,
        ))
        thruster_anchors.append((core_pos, g_back))

    # Sleek recessed ventral gyro-stabilizer housing underneath fuselage
    ventral_pos = _g_pt(0.0, 0.0, -0.038)
    v_basis = _basis_from_z(-g_up, g_right)
    objs.append(add_faceted_cylinder(
        "GliderVentralStabilizer", ventral_pos, 0.046, 0.036, 0.022,
        v_basis, m_purple_steel, segs=12, bevel=0.003, smooth=True,
    ))

    return objs, thruster_anchors, center


def _build_pumpkin_bomb(hand_R, s, m_pumpkin_shell, m_stem_metal, m_bomb_glow, m_flame_trans):
    """
    Build Green Goblin's signature Glowing Flaming Pumpkin Bomb cradled high in his raised right hand:
      - 8-lobed sculpted ridged orange pumpkin sphere with incandescent seams
      - Metallic green-steel top stem collar & fuse
      - Blazing carved jack-o'-lantern eyes & jagged grin (`mobile_mat_type=3`)
      - Sleek swirling translucent orange-gold flame tongues licking upward (`mobile_mat_type=4`).
    """
    objs = []
    bomb_center = hand_R.point(0.56, 0.0, 0.068 * s)
    bomb_r = 0.058 * s

    # 1) Sculpted 8-Lobed Ridged Pumpkin Bomb Sphere
    bm_p = bmesh.new()
    u_segs = 24
    v_rings = 11
    grid = []
    for iv in range(1, v_rings):
        phi = (iv / float(v_rings)) * math.pi
        sp = math.sin(phi)
        cp = math.cos(phi)
        row = []
        for iu in range(u_segs):
            th = (iu / float(u_segs)) * 2.0 * math.pi
            rib = 1.0 + 0.13 * (abs(math.sin(th * 4.0)) ** 0.72) * sp
            x = math.cos(th) * bomb_r * sp * rib
            y = math.sin(th) * bomb_r * sp * rib
            z = cp * bomb_r * 0.90
            row.append(bm_p.verts.new(bomb_center + Vector((x, y, z))))
        grid.append(row)
    _bm_add_quad_grid(bm_p, grid, closed_u=True)
    top_v = bm_p.verts.new(bomb_center + Vector((0.0, 0.0, bomb_r * 0.84)))
    bot_v = bm_p.verts.new(bomb_center + Vector((0.0, 0.0, -bomb_r * 0.84)))
    for iu in range(u_segs):
        niu = (iu + 1) % u_segs
        bm_p.faces.new((grid[0][niu], grid[0][iu], top_v))
        bm_p.faces.new((grid[-1][iu], grid[-1][niu], bot_v))

    pumpkin_obj = _finalize_bmesh("GoblinPumpkinBombShell", bm_p, m_pumpkin_shell, smooth=True)
    c_orange = hex_to_srgb("#f97316")
    c_deep = hex_to_srgb("#c2410c")
    c_hot = hex_to_srgb("#fde047")

    def paint_pumpkin(wpos, wnorm):
        rel = wpos - bomb_center
        ang = math.atan2(rel.y, rel.x)
        rib_val = abs(math.sin(ang * 4.0))
        if rib_val < 0.25:
            return c_hot
        up_t = max(0.0, min(1.0, (rel.z / bomb_r) * 0.5 + 0.5))
        return lerp_rgb(c_deep, c_orange, 0.35 + 0.65 * up_t)

    paint_statue_vertex_colors(pumpkin_obj, paint_pumpkin, cavity_strength=0.22)
    objs.append(pumpkin_obj)

    # 2) Metallic Green-Steel Stem Cap & Fuse Collar
    objs.append(add_faceted_cylinder(
        "GoblinPumpkinStemCollar", bomb_center + Vector((0.0, 0.0, bomb_r * 0.88)),
        0.022 * s, 0.015 * s, 0.018 * s, None, m_stem_metal, segs=8, bevel=0.002 * s, smooth=False,
    ))
    objs.append(add_faceted_cylinder(
        "GoblinPumpkinFuseTip", bomb_center + Vector((0.0, 0.0, bomb_r * 1.04)),
        0.008 * s, 0.005 * s, 0.022 * s, rot_deg(12.0, -10.0, 0.0), m_stem_metal, segs=6, bevel=0.001, smooth=True,
    ))

    # 3) Carved Blazing Glowing Jack-o'-Lantern Eyes & Jagged Grin
    bm_carve = bmesh.new()
    for sign in (-1.0, 1.0):
        e_c = bomb_center + Vector((sign * 0.022 * s, -bomb_r * 0.96, 0.016 * s))
        v0 = bm_carve.verts.new(e_c + Vector((-sign * 0.010 * s, -0.006 * s, -0.006 * s)))
        v1 = bm_carve.verts.new(e_c + Vector(( sign * 0.012 * s,  0.002 * s, -0.003 * s)))
        v2 = bm_carve.verts.new(e_c + Vector(( sign * 0.003 * s, -0.003 * s,  0.014 * s)))
        v0b = bm_carve.verts.new(e_c + Vector((-sign * 0.010 * s,  0.010 * s, -0.006 * s)))
        v1b = bm_carve.verts.new(e_c + Vector(( sign * 0.012 * s,  0.014 * s, -0.003 * s)))
        v2b = bm_carve.verts.new(e_c + Vector(( sign * 0.003 * s,  0.011 * s,  0.014 * s)))
        if sign > 0:
            bm_carve.faces.new((v0, v1, v2))
            bm_carve.faces.new((v2b, v1b, v0b))
        else:
            bm_carve.faces.new((v2, v1, v0))
            bm_carve.faces.new((v0b, v1b, v2b))
        bm_carve.faces.new((v0, v0b, v1b, v1))
        bm_carve.faces.new((v1, v1b, v2b, v2))
        bm_carve.faces.new((v2, v2b, v0b, v0))

    grin_pts = [
        bomb_center + Vector((-0.036 * s, -bomb_r * 0.84, -0.004 * s)),
        bomb_center + Vector((-0.022 * s, -bomb_r * 0.98, -0.018 * s)),
        bomb_center + Vector((-0.008 * s, -bomb_r * 1.03, -0.011 * s)),
        bomb_center + Vector(( 0.008 * s, -bomb_r * 1.03, -0.020 * s)),
        bomb_center + Vector(( 0.022 * s, -bomb_r * 0.98, -0.011 * s)),
        bomb_center + Vector(( 0.036 * s, -bomb_r * 0.84, -0.003 * s)),
    ]
    _bm_add_swept_tube(bm_carve, grin_pts, [0.004 * s, 0.0075 * s, 0.008 * s, 0.008 * s, 0.0075 * s, 0.004 * s], segs=5, cap_ends=True)

    ret_core = bmesh.ops.create_icosphere(bm_carve, subdivisions=1, radius=0.020 * s)
    bmesh.ops.transform(bm_carve, matrix=Matrix.Translation(bomb_center + Vector((0.0, 0.0, bomb_r * 0.94))), verts=ret_core["verts"])
    objs.append(_finalize_bmesh("GoblinPumpkinGlowFace", bm_carve, m_bomb_glow, smooth=True))

    # 4) Sleek Swirling Translucent Fiery Orange-Gold Flame Cap
    bm_flames = bmesh.new()
    flame_defs = [
        (  0.0, 0.005, 0.125,  0.010,  0.022, 0.022),
        ( 72.0, 0.022, 0.095,  0.028,  0.030, 0.015),
        (150.0, 0.024, 0.088, -0.020,  0.036, 0.014),
        (230.0, 0.022, 0.092, -0.026,  0.018, 0.014),
        (310.0, 0.023, 0.100,  0.022,  0.012, 0.015),
    ]
    for ang_d, r_st, fh, dx, dy, r0 in flame_defs:
        ang = math.radians(ang_d)
        pts = []
        rads = []
        for k in range(6):
            f = k / 5.0
            swirl = ang + f * 1.3
            rc = r_st * (1.0 - 0.65 * f) + 0.008 * math.sin(f * math.pi)
            p = bomb_center + Vector((
                math.cos(swirl) * rc * s + dx * (f ** 1.3) * s,
                math.sin(swirl) * rc * s + dy * (f ** 1.3) * s,
                bomb_r * 0.74 + fh * f * s,
            ))
            pts.append(p)
            rads.append((r0 * (1.0 - 0.86 * (f ** 1.15))) * s)
        _bm_add_swept_tube(bm_flames, pts, rads, segs=6, cap_ends=True)
    objs.append(_finalize_bmesh("GoblinPumpkinFlames", bm_flames, m_flame_trans, smooth=True))

    return objs


def _build_goblin_exhaust_stand(thruster_anchors, glider_center, m_exhaust_plume, m_thruster_glow):
    """
    Build Green Goblin's sleek sculpted twin-jet translucent orange-gold exhaust plume stand
    (`mobile_mat_type=4`, `alpha=0.58`), tapering smoothly from the glider's dual rear thrusters
    down into a sleek low-profile swirling vortex base disc resting cleanly at Z = 0.0 (r <= 0.31)!
    Replaces all lumpy blobby spheres with aerodynamic, razor-clean sculpted dual jet streams.
    """
    objs = []
    (pL, dirL), (pR, dirR) = thruster_anchors
    base_cx = glider_center.x * 0.65
    base_cy = glider_center.y * 0.45

    # 1) Incandescent Twin Inner Rocket Flame Spears blasting cleanly out of both rear thrusters!
    bm_jets = bmesh.new()
    for p_noz, d_noz, side_sign in [(pL, dirL, -1.0), (pR, dirR, 1.0)]:
        j_pts = _cubic_bezier(
            p_noz,
            p_noz + d_noz * 0.065 + Vector((side_sign * 0.008, 0.0, -0.012)),
            p_noz + d_noz * 0.125 + Vector((side_sign * 0.014, 0.0, -0.048)),
            p_noz + d_noz * 0.165 + Vector((side_sign * 0.016, 0.0, -0.105)),
            steps=8,
        )
        j_rads = [0.022 * ((1.0 - i / 8.0) ** 0.72) + 0.003 for i in range(len(j_pts))]
        _bm_add_swept_tube(bm_jets, j_pts, j_rads, segs=10, cap_ends=True)
    objs.append(_finalize_bmesh("GoblinTwinJetCores", bm_jets, m_thruster_glow, smooth=True))

    # 2) Sleek Sculpted Aerodynamic Twin-Jet Translucent Orange-Gold Exhaust Plumes -> Smooth Vortex Base!
    bm_plume = bmesh.new()

    def _add_fluted_jet_plume(pts, rad_fn, segs=16, flute_amp=0.075, flute_n=6, twist=1.8):
        """Swept parallel-transport aerodynamic jet plume with crisp subtle helical Mach flutes."""
        n_pts = len(pts)
        tans = []
        for i in range(n_pts):
            if i == 0:
                t = pts[1] - pts[0]
            elif i == n_pts - 1:
                t = pts[-1] - pts[-2]
            else:
                t = pts[i + 1] - pts[i - 1]
            tans.append(t.normalized() if t.length > 1e-6 else Vector((0.0, 0.0, -1.0)))

        ref = Vector((1.0, 0.0, 0.0)) if abs(tans[0].x) < 0.85 else Vector((0.0, 1.0, 0.0))
        n_vec = tans[0].cross(ref).normalized()
        b_vec = tans[0].cross(n_vec).normalized()

        rings = []
        for i, p in enumerate(pts):
            if i > 0:
                q = tans[i - 1].rotation_difference(tans[i])
                n_vec = (q @ n_vec).normalized()
                b_vec = tans[i].cross(n_vec).normalized()
            f = i / float(n_pts - 1)
            r_base = rad_fn(f)
            flute_env = math.sin(f * math.pi) * flute_amp
            ring = []
            for k in range(segs):
                a = 2.0 * math.pi * k / segs
                r = r_base * (1.0 + flute_env * math.cos(a * flute_n + f * twist))
                pt = p + (n_vec * math.cos(a) + b_vec * math.sin(a)) * r
                if i == n_pts - 1:
                    pt.z = 0.0
                elif pt.z < 0.0:
                    pt.z = 0.0
                ring.append(bm_plume.verts.new(pt))
            rings.append(ring)
        _bm_add_quad_grid(bm_plume, rings, closed_u=True)
        bm_plume.faces.new(list(reversed(rings[0])))
        bm_plume.faces.new(rings[-1])

    # Twin sleek S-curved exhaust jet streams sweeping smoothly from L & R thrusters to the base!
    for p_noz, d_noz, side_sign in [(pL, dirL, -1.0), (pR, dirR, 1.0)]:
        jet_pts = _cubic_bezier(
            p_noz,
            p_noz + d_noz * 0.14 + Vector((side_sign * 0.045, 0.02, -0.05)),
            Vector((base_cx + side_sign * 0.105, base_cy + 0.12, 0.16)),
            Vector((base_cx + side_sign * 0.068, base_cy + 0.01, 0.012)),
            steps=16,
        )
        _add_fluted_jet_plume(
            jet_pts,
            rad_fn=lambda f: 0.027 + 0.048 * (f ** 0.85) + 0.016 * (f ** 2.6),
            segs=16,
            flute_amp=0.075,
            flute_n=6,
            twist=side_sign * 2.2,
        )

        # Delicate sleek outer slipstream energy ribbon hugging each twin jet gracefully!
        wisp_pts = []
        wisp_rads = []
        for k in range(13):
            f = k / 12.0
            base_p = jet_pts[min(len(jet_pts) - 1, int(round(f * (len(jet_pts) - 1))))]
            ang = side_sign * (0.6 + f * 3.8)
            orb = 0.036 + 0.044 * (f ** 0.9)
            wp = base_p + Vector((math.cos(ang) * orb, math.sin(ang) * orb * 0.85, 0.008))
            wp.z = max(0.008, wp.z)
            wisp_pts.append(wp)
            wisp_rads.append(0.0105 * math.sin(max(0.08, f) * math.pi * 0.92) + 0.002)
        _bm_add_swept_tube(bm_plume, wisp_pts, wisp_rads, segs=6, cap_ends=True)

    # Sleek Sculpted Aerodynamic Swirling Vortex Base Pad resting flat at Z = 0.0 (footprint r <= 0.305!)
    # Smoothly flared low-profile jet-wash disc where the twin jets disperse cleanly onto the plinth!
    base_segs = 32
    base_profiles = [
        # (z_h, radius, swirl_wave_amp)
        (0.000, 0.295, 0.010),
        (0.014, 0.280, 0.012),
        (0.034, 0.225, 0.012),
        (0.060, 0.145, 0.008),
        (0.082, 0.078, 0.004),
    ]
    b_rings = []
    for zi, (zh, rad, wamp) in enumerate(base_profiles):
        ring = []
        for k in range(base_segs):
            a = 2.0 * math.pi * k / base_segs
            swirl_r = rad + wamp * math.sin(a * 4.0 + zi * 0.55)
            x = base_cx + math.cos(a) * swirl_r
            y = base_cy + math.sin(a) * swirl_r * 0.94
            ring.append(bm_plume.verts.new(Vector((x, y, zh))))
        b_rings.append(ring)
    _bm_add_quad_grid(bm_plume, b_rings, closed_u=True)
    bm_plume.faces.new(list(reversed(b_rings[0])))
    bm_plume.faces.new(b_rings[-1])

    # Strict flat base (Z >= 0.0) & TopPlinth footprint clamp (r <= 0.315)
    for v in bm_plume.verts:
        if v.co.z < 0.0:
            v.co.z = 0.0
        if v.co.z < 0.14:
            r_xy = math.hypot(v.co.x, v.co.y)
            if r_xy > 0.315:
                sc = 0.315 / r_xy
                v.co.x *= sc
                v.co.y *= sc

    plume_obj = _finalize_bmesh("GoblinTwinJetExhaustPlume", bm_plume, m_exhaust_plume, smooth=True)

    # Smooth luminous vertex-color gradient: incandescent gold-white at nozzles -> radiant amber-gold -> vivid orange base!
    c_white_gold = hex_to_srgb("#fef08a")
    c_amber_gold = hex_to_srgb("#f59e0b")
    c_vivid_orange = hex_to_srgb("#f97316")
    c_deep_orange = hex_to_srgb("#ea580c")

    def paint_exhaust(wpos, wnorm):
        d_noz = min((wpos - pL).length, (wpos - pR).length)
        if d_noz < 0.11:
            return lerp_rgb(c_white_gold, c_amber_gold, d_noz / 0.11)
        elif d_noz < 0.28:
            return lerp_rgb(c_amber_gold, c_vivid_orange, (d_noz - 0.11) / 0.17)
        else:
            t_low = max(0.0, min(1.0, (0.24 - wpos.z) / 0.24))
            return lerp_rgb(c_vivid_orange, c_deep_orange, 0.25 + 0.55 * t_low)

    paint_statue_vertex_colors(plume_obj, paint_exhaust, cavity_strength=0.16)
    objs.append(plume_obj)
    return objs


def build_villain_goblin(models_dir, mobile_dir):
    """
    Build & dual-export GREEN GOBLIN (`villain_goblin`):
      - Wiry, cackling athletic build (`scale=0.98, bulk=0.92, lean=0.90, smooth_iters=16, decimate_ratio=0.44`)
        with clean smooth emerald-green limbs (`#16a34a`, zero noisy camo mottling!)
      - Naturally contoured royal-purple tunic with layered jagged medieval hem cleared via BVH
        (`enforce_body_clearance(..., min_gap=0.018)`), plus brown leather pumpkin-bomb satchel &
        flat-ribbon diagonal bandolier strap draped cleanly over his torso with BVH clearance
      - Resculpted organic drooping purple Goblin cap hugging his pointed-eared green skull
      - Crisp 3D purple cuffed gloves & curved elf-boots locked squarely onto the foot stirrups
        of his sleek metallic bat-winged Goblin Glider (`#64748b, metallic=0.62, roughness=0.28`)
      - Glowing fiery carved Pumpkin Bomb raised high in his right hand
      - Sleek sculpted twin-jet translucent orange-gold exhaust plume tapering cleanly from the
        glider's dual rear thrusters to Z = 0.0 (footprint radius <= 0.315).
    """
    clear_scene()
    all_objs = []

    s = 0.98
    b = 0.92
    pose = {
        "pelvis_offset": (0.0, 0.02, 0.35),
        "pelvis_rot": (14, -3, 6),
        "spine_rot": (24, 2, -5),
        "chest_rot": (20, 2, -5),
        "neck_rot": (-20, 0, 2),
        "head_rot": (-32, -2, 4),
        # Agile athletic surfer crouch with BOTH boot soles planted flat & square onto the glider deck!
        "hip_L": (-40, 13, -10),
        "knee_L": 70,
        "ankle_L": (-46, -5, 0),
        "hip_R": (-36, -13, 10),
        "knee_R": 68,
        "ankle_R": (-46, 5, 0),
        # Left arm flung wide for aerial balance; Right arm cocked HIGH cradling flaming Pumpkin Bomb!
        "shoulder_L": (-18, 58, -22),
        "elbow_L": 24,
        "elbow_twist_L": -12,
        "wrist_L": (16, 0, 0),
        "shoulder_R": (-194, 44, -12),
        "elbow_R": 42,
        "elbow_twist_R": -14,
        "wrist_R": (30, 0, -15),
    }
    skel = HeroSkeleton(scale=s, bulk=b, pose=pose)

    # Calibrated PBR Materials (metallic <= 0.68 so Three.js directional + hemisphere lighting gleams!)
    m_body = make_pbr_mat(
        "GoblinBodySuit", "#16a34a", metallic=0.10, roughness=0.34, coat=0.26,
        use_vertex_color=True, mobile_mat_type=0,
    )
    m_skin = make_pbr_mat(
        "GoblinEmeraldSkin", "#16a34a", metallic=0.04, roughness=0.38, coat=0.22,
        use_vertex_color=True, mobile_mat_type=0,
    )
    m_purple_cloth = make_pbr_mat(
        "GoblinRoyalPurple", "#7e22ce", metallic=0.05, roughness=0.46, coat=0.10, sheen=0.42,
        use_vertex_color=True, mobile_mat_type=0,
    )
    m_leather = make_pbr_mat(
        "GoblinSatchelLeather", "#7c3f1d", metallic=0.06, roughness=0.56, coat=0.14,
        mobile_mat_type=0,
    )
    m_brass = make_pbr_mat(
        "GoblinBrassBuckle", "#f59e0b", metallic=0.64, roughness=0.24, coat=0.38,
        mobile_mat_type=1,
    )
    m_eye_yellow = make_pbr_mat(
        "GoblinDemonicYellowEyes", "#fef08a", metallic=0.0, roughness=0.10, coat=0.75,
        emission_hex="#facc15", emission_strength=3.8, mobile_mat_type=3,
    )
    m_maw_dark = make_pbr_mat(
        "GoblinMawDark", "#240a16", metallic=0.02, roughness=0.22, coat=0.65,
        mobile_mat_type=2,
    )
    m_teeth = make_pbr_mat(
        "GoblinGrinTeethMat", "#f8f4e3", metallic=0.02, roughness=0.22, coat=0.65,
        mobile_mat_type=2,
    )
    m_gunmetal = make_pbr_mat(
        "GliderGunmetalSteel", "#64748b", metallic=0.62, roughness=0.28, coat=0.35,
        mobile_mat_type=1,
    )
    m_purple_steel = make_pbr_mat(
        "GliderPurpleSilverSteel", "#7c6aa6", metallic=0.58, roughness=0.26, coat=0.38,
        mobile_mat_type=1,
    )
    m_chrome = make_pbr_mat(
        "GliderChromeBlade", "#cbd5e1", metallic=0.68, roughness=0.18, coat=0.42,
        mobile_mat_type=1,
    )
    m_thruster_glow = make_pbr_mat(
        "GliderAmberThrusterGlow", "#fde047", metallic=0.0, roughness=0.10, coat=0.55,
        emission_hex="#f59e0b", emission_strength=4.2, mobile_mat_type=3,
    )
    m_pumpkin_shell = make_pbr_mat(
        "PumpkinBombShell", "#f97316", metallic=0.14, roughness=0.24, coat=0.50,
        emission_hex="#ea580c", emission_strength=0.40,
        use_vertex_color=True, mobile_mat_type=2,
    )
    m_pumpkin_spare = make_pbr_mat(
        "PumpkinBombSpare", "#f97316", metallic=0.10, roughness=0.28, coat=0.42,
        emission_hex="#f59e0b", emission_strength=1.0, mobile_mat_type=3,
    )
    m_stem_metal = make_pbr_mat(
        "PumpkinBombStem", "#2f6f44", metallic=0.52, roughness=0.32, mobile_mat_type=1,
    )
    m_bomb_glow = make_pbr_mat(
        "PumpkinBombGlowCore", "#fef08a", metallic=0.0, roughness=0.08, coat=0.70,
        emission_hex="#f59e0b", emission_strength=4.6, mobile_mat_type=3,
    )
    m_flame_trans = make_pbr_mat(
        "PumpkinBombFlamesMat", "#f97316", metallic=0.0, roughness=0.16, coat=0.30,
        emission_hex="#f59e0b", emission_strength=2.2, alpha=0.60, mobile_mat_type=4,
    )
    m_exhaust_plume = make_pbr_mat(
        "GoblinExhaustPlumeMat", "#f97316", metallic=0.0, roughness=0.22, coat=0.35,
        emission_hex="#f59e0b", emission_strength=0.85, alpha=0.58,
        use_vertex_color=True, mobile_mat_type=4,
    )

    # 1) Seamless Voxel-Remeshed Wiry Athletic 8-Head Goblin Anatomy
    body_obj = build_anatomical_statue(
        "GoblinBody",
        skel,
        cfg={
            "musculature": 1.02,
            "lean": 0.90,
            "include_head": True,
            "include_boots": True,
            "voxel_size": 0.0060 * s,
            "smooth_iters": 16,
            "decimate_ratio": 0.44,
            "hands": {"L": "claw", "R": "claw"},
        },
        mat=m_body,
    )
    all_objs.append(body_obj)

    # 2) Clean Smooth Emerald-Green Limbs (`#16a34a`, NO noisy camo mottling!) + Royal-Purple Tunic/Gloves/Boots
    c_emerald = hex_to_srgb("#16a34a")
    c_emerald_hi = hex_to_srgb("#22c55e")
    c_socket = hex_to_srgb("#0d3b1e")
    c_maw = hex_to_srgb("#240a16")
    c_purple = hex_to_srgb("#7e22ce")
    c_purple_dark = hex_to_srgb("#581c87")
    c_sole = hex_to_srgb("#261838")

    chest_b = skel.b("chest")
    head_b = skel.b("head")

    def _clean_emerald(wnorm):
        """Clean smooth emerald-green limb & skin tone with subtle zenithal highlight (zero blotches!)."""
        up_t = max(0.0, min(1.0, wnorm.z * 0.5 + 0.5))
        return lerp_rgb(c_emerald, c_emerald_hi, up_t * 0.24)

    def paint_goblin(wpos, wnorm):
        bname, bt, _ = skel.closest_bone(wpos)
        if bname == "head":
            th, rxh, fyh = head_b.world_to_local(wpos)
            # Crown/back under purple cap painted purple so zero green peeks through hairline
            if th > 0.72 or fyh < -0.020 * s:
                return c_purple
            # Dark shadowed demonic eye sockets
            if fyh > 0.036 * s and 0.44 < th < 0.56 and 0.010 * s < abs(rxh) < 0.048 * s:
                return c_socket
            # Dark cavernous laughing mouth shadow
            if fyh > 0.036 * s and 0.12 < th < 0.30 and abs(rxh) < 0.048 * s:
                return c_maw
            return _clean_emerald(wnorm)

        if bname == "neck":
            return _clean_emerald(wnorm) if bt > 0.34 else c_purple_dark

        if bname in ("chest", "abdomen", "pelvis"):
            return lerp_rgb(c_purple_dark, c_purple, 0.55 + 0.45 * max(0.0, wnorm.z * 0.5 + 0.5))

        if bname.startswith("uarm"):
            _tc, rx_c, _ = chest_b.world_to_local(wpos)
            if abs(rx_c) < 0.160 * b * s and bt < 0.18:
                return c_purple
            return _clean_emerald(wnorm)

        if bname.startswith("farm"):
            # Purple glove begins cleanly INSIDE the 3D flared purple glove cuff (t = 0.48)!
            return c_purple if bt >= 0.48 else _clean_emerald(wnorm)

        if bname.startswith("hand"):
            return c_purple

        if bname.startswith("thigh"):
            return c_purple_dark if bt < 0.10 else _clean_emerald(wnorm)

        if bname.startswith("shin"):
            # Purple elf-boot begins cleanly INSIDE the 3D flared purple boot cuff (t = 0.38)!
            return c_purple if bt >= 0.38 else _clean_emerald(wnorm)

        if bname.startswith("foot"):
            return c_sole if wnorm.z < -0.45 else c_purple

        return c_purple

    paint_statue_vertex_colors(body_obj, paint_goblin, cavity_strength=0.38)

    # 3) Sculpted Goblin Head (Pointed Ears, Demonic Yellow Eyes, Maniacal Toothy Grin & Organic Drooping Purple Cap!)
    all_objs.extend(_build_goblin_head_and_hood(
        head_b, skel.b("neck"), body_obj, s, m_skin, m_purple_cloth, m_eye_yellow, m_maw_dark, m_teeth,
    ))

    # 4) Contoured Purple Tunic, Scalloped Collar, Crisp 3D Cuffs, Elf Toes & BVH-Cleared Leather Satchel/Strap!
    all_objs.extend(_build_goblin_costume_props(
        skel, body_obj, s, b, m_purple_cloth, m_leather, m_brass, m_pumpkin_spare,
    ))

    # 5) Sleek Metallic Bat-Winged Goblin Glider Locked Directly Beneath Both Elf-Boots!
    glider_objs, thruster_anchors, glider_center = _build_goblin_glider(
        skel, s, m_gunmetal, m_purple_steel, m_chrome, m_thruster_glow,
    )
    all_objs.extend(glider_objs)

    # 6) Glowing Flaming Carved Orange Pumpkin Bomb Cradled High in His Raised Right Hand!
    all_objs.extend(_build_pumpkin_bomb(
        skel.b("hand_R"), s, m_pumpkin_shell, m_stem_metal, m_bomb_glow, m_flame_trans,
    ))

    # 7) Sleek Sculpted Twin-Jet Translucent Orange-Gold Exhaust Plume Stand (Z = 0.0, r <= 0.315!)
    all_objs.extend(_build_goblin_exhaust_stand(
        thruster_anchors, glider_center, m_exhaust_plume, m_thruster_glow,
    ))

    bpy.context.view_layer.update()
    ground_scene_objects(all_objs, target_min_z=0.0)
    export_hero_dual("villain_goblin", all_objs, models_dir, mobile_dir, mobile_target_tris=2250)


# ===========================================================================
# 2. VILLAIN THANOS — REGAL MAD TITAN WITH THE 6-STONE INFINITY GAUNTLET
# ===========================================================================

def _build_thanos_head_and_helmet(head, body_obj, s, m_titan_skin, m_gold, m_cobalt_armor, m_eye_glow):
    """
    Sculpt Thanos's regal chiseled Mad Titan face & sleek fitted Golden Warlord Helmet:
      - Chiseled square lavender-violet Titan jaw with 5 sharp sculpted vertical chin furrows
      - Stern overhanging brow ridge, grim mouth & broad Titan nose seamlessly integrated with face
      - Glowing pale-blue/white cosmic eyes (`mobile_mat_type=3`)
      - Sleek fitted radiant-gold warlord helmet (`#f59e0b, metallic=0.64`) with regal forehead
        crest fin, swept cheek guards, gold ear bosses & royal-cobalt temple stripes!
    """
    objs = []

    # A) Chiseled Ribbed Lavender-Violet Titan Chin, Square Jaw & Heavy Stern Brow
    bm_face = bmesh.new()

    n_u = 19
    n_v = 7
    chin_grid = []
    for iv in range(n_v):
        v = iv / float(n_v - 1)  # 0=under-chin bottom -> 1=lower lip rim
        row = []
        for iu in range(n_u):
            u = (iu / float(n_u - 1)) * 2.0 - 1.0
            ang = u * math.radians(70)
            # 5 crisp vertical Thanos chin furrows across front chin center
            furrow_env = max(0.0, 1.0 - (abs(u) / 0.74) ** 2.2) * math.sin(v * math.pi)
            furrow = -0.0058 * s * (0.5 - 0.5 * math.cos(u * math.pi * 5.0)) * furrow_env
            jaw_bulge = 0.009 * s * math.sin(v * math.pi)
            t_val = -0.01 + 0.240 * v + 0.042 * (u * u) * (1.0 - v)
            rx = math.sin(ang) * (0.052 + 0.006 * v) * s
            fy = math.cos(ang) * (0.064 * s + jaw_bulge) + 0.009 * s + furrow
            row.append(bm_face.verts.new(head.point(t_val, rx, fy)))
        chin_grid.append(row)
    _bm_add_quad_grid(bm_face, chin_grid, closed_u=False)
    chin_bot_c = bm_face.verts.new(head.point(0.0, 0.0, 0.028 * s))
    for iu in range(n_u - 1):
        bm_face.faces.new((chin_grid[0][iu + 1], chin_grid[0][iu], chin_bot_c))

    # Stern scowling overhanging Titan brow ridge
    brow_pts = [
        head.point(0.56, -0.051 * s, 0.052 * s),
        head.point(0.54, -0.025 * s, 0.074 * s),
        head.point(0.505, 0.000,     0.077 * s),
        head.point(0.54,  0.025 * s, 0.074 * s),
        head.point(0.56,  0.051 * s, 0.052 * s),
    ]
    _bm_add_swept_tube(bm_face, brow_pts, [0.009 * s, 0.0125 * s, 0.0115 * s, 0.0125 * s, 0.009 * s], segs=6, cap_ends=True)

    # Grim clenched Titan lip ridge
    lip_pts = [
        head.point(0.245, -0.032 * s, 0.064 * s),
        head.point(0.266,  0.000,     0.074 * s),
        head.point(0.245,  0.032 * s, 0.064 * s),
    ]
    _bm_add_swept_tube(bm_face, lip_pts, [0.007 * s, 0.0095 * s, 0.007 * s], segs=6, cap_ends=True)

    # Broad stern Titan nose
    nose_pts = [
        head.point(0.50, 0.0, 0.070 * s),
        head.point(0.36, 0.0, 0.083 * s),
    ]
    _bm_add_swept_tube(bm_face, nose_pts, [0.0115 * s, 0.0145 * s], segs=6, cap_ends=True)

    face_obj = _finalize_bmesh("ThanosRibbedChinAndFace", bm_face, m_titan_skin, smooth=True, solidify=0.007 * s)
    c_skin = hex_to_srgb("#8b5cf6")
    c_furrow = hex_to_srgb("#5b21b6")
    c_hi = hex_to_srgb("#a78bfa")

    def paint_thanos_face(wpos, wnorm):
        th, rxh, fyh = head.world_to_local(wpos)
        if th < 0.24 and fyh > 0.044 * s and abs(rxh) < 0.042 * s:
            u_c = rxh / (0.052 * s)
            groove = 0.5 - 0.5 * math.cos(u_c * math.pi * 5.0)
            return lerp_rgb(c_skin, c_furrow, 0.65 * groove)
        return lerp_rgb(c_skin, c_hi, max(0.0, wnorm.z) * 0.26)

    paint_statue_vertex_colors(face_obj, paint_thanos_face, cavity_strength=0.46)
    objs.append(face_obj)

    # B) Glowing Pale-Blue/White Cosmic Titan Eyes (`mobile_mat_type=3`)
    bm_eyes = bmesh.new()
    for sign in (-1.0, 1.0):
        ec = head.point(0.465, sign * 0.025 * s, 0.070 * s)
        ret = bmesh.ops.create_uvsphere(bm_eyes, u_segments=8, v_segments=6, radius=1.0)
        er = head.basis @ rot_deg(4.0, sign * -12.0, sign * 18.0)
        xf = Matrix.Translation(ec) @ er.to_4x4() @ Matrix.Diagonal((0.0138 * s, 0.0064 * s, 0.0052 * s, 1.0))
        bmesh.ops.transform(bm_eyes, matrix=xf, verts=ret["verts"])
    objs.append(_finalize_bmesh("ThanosCosmicEyes", bm_eyes, m_eye_glow, smooth=True))

    # C) Sleek Fitted Radiant-Gold Warlord Helmet (`#f59e0b, metallic=0.64`)
    bm_helm = bmesh.new()
    n_phi = 24
    n_vh = 8

    def _helm_rim_t(abs_phi):
        if abs_phi < 0.42:
            u = abs_phi / 0.42
            return 0.530 + 0.110 * (u ** 0.90)
        elif abs_phi < 1.08:
            u = (abs_phi - 0.42) / 0.66
            return 0.640 - 0.425 * (u * u * (3.0 - 2.0 * u))
        elif abs_phi < 1.55:
            u = (abs_phi - 1.08) / 0.47
            return 0.215 + 0.075 * u
        else:
            u = (abs_phi - 1.55) / (math.pi - 1.55)
            return 0.290 - 0.095 * math.sin(u * math.pi * 0.5)

    def _helm_pt(phi, v):
        abs_phi = abs(phi)
        t_rim = _helm_rim_t(abs_phi)
        t_top = 1.060
        t = t_rim + (t_top - t_rim) * v
        crown_rad = math.sin(min(1.0, max(0.0, (1.0 - v) * 0.93 + 0.07)) * math.pi * 0.52)
        base_rx = 0.071 * s
        base_fy = 0.084 * s
        brow_out = 0.009 * s * math.exp(-((abs_phi / 0.38) ** 2)) * ((1.0 - v) ** 1.4)
        nape_out = 0.010 * s * max(0.0, (abs_phi - 1.75) / 1.39) * ((1.0 - v) ** 1.5)
        rx = math.sin(phi) * (base_rx + nape_out * 0.40) * crown_rad
        fy = math.cos(phi) * (base_fy + nape_out) * crown_rad + brow_out - 0.002 * s
        return head.point(t, rx, fy)

    h_grid = []
    for iv in range(n_vh):
        v = iv / float(n_vh - 1)
        if iv == n_vh - 1:
            v = 0.96
        row = []
        for ip in range(n_phi):
            phi = -math.pi + (2.0 * math.pi * ip) / n_phi
            row.append(bm_helm.verts.new(_helm_pt(phi, v)))
        h_grid.append(row)
    _bm_add_quad_grid(bm_helm, h_grid, closed_u=True)
    crown_v = bm_helm.verts.new(head.point(1.070, 0.0, -0.002 * s))
    for ip in range(n_phi):
        nip = (ip + 1) % n_phi
        bm_helm.faces.new((h_grid[-1][ip], h_grid[-1][nip], crown_v))

    # Forward-curving fitted gold cheek-wings framing his chiseled chin
    for sign in (-1.0, 1.0):
        ck_rows = [
            (0.46, 0.36, 0.070, 0.060, -0.004, 0.052),
            (0.32, 0.24, 0.068, 0.055,  0.008, 0.060),
            (0.18, 0.12, 0.060, 0.049,  0.022, 0.058),
        ]
        ck_plate = []
        for tb, tf, rxb, rxf, fyb, fyf in ck_rows:
            r_v = []
            for ic in range(4):
                u = ic / 3.0
                r_v.append(bm_helm.verts.new(head.point(
                    tb + (tf - tb) * u,
                    sign * (rxb + (rxf - rxb) * u) * s,
                    (fyb + (fyf - fyb) * u) * s,
                )))
            ck_plate.append(r_v)
        _bm_add_quad_grid(bm_helm, ck_plate, closed_u=False)

    head_mid = head.point(0.55, 0.0, 0.0)
    objs.append(_finalize_cleared_shell(
        "ThanosGoldHelmetDome",
        bm_helm,
        m_gold,
        blocker_objs=[body_obj],
        ref_point_fn=lambda _p: head_mid,
        min_gap=0.005,
        thickness=0.009 * s,
        smooth_iters=2,
    ))

    # Sleek Regal Central Forehead Crest Fin sweeping over the crown
    bm_crest = bmesh.new()
    crest_stations = [
        (0.51,  0.088, 0.55,  0.100, 0.012, 0.006),
        (0.68,  0.084, 0.78,  0.106, 0.014, 0.007),
        (0.92,  0.060, 1.09,  0.074, 0.014, 0.007),
        (1.05,  0.004, 1.20,  0.002, 0.013, 0.006),
        (0.95, -0.060, 1.07, -0.080, 0.011, 0.005),
        (0.70, -0.088, 0.75, -0.104, 0.009, 0.004),
    ]
    c_rings = []
    for tb, fyb, tt, fyt, hwb, hwt in crest_stations:
        c_rings.append([
            bm_crest.verts.new(head.point(tb, -hwb * s, fyb * s)),
            bm_crest.verts.new(head.point(tb,  hwb * s, fyb * s)),
            bm_crest.verts.new(head.point(tt,  hwt * s, fyt * s)),
            bm_crest.verts.new(head.point(tt, -hwt * s, fyt * s)),
        ])
    _bm_add_quad_grid(bm_crest, c_rings, closed_u=True)
    bm_crest.faces.new(list(reversed(c_rings[0])))
    bm_crest.faces.new(c_rings[-1])
    objs.append(_finalize_bmesh("ThanosHelmetCrestFin", bm_crest, m_gold, smooth=False, bevel=0.0022 * s))

    # Vibrant Royal-Cobalt Helmet Temple Inlay Stripes & Gold Ear Bosses
    for sign in (-1.0, 1.0):
        inlay_pts = [
            head.point(0.68, sign * 0.050 * s, 0.064 * s),
            head.point(0.84, sign * 0.065 * s, 0.018 * s),
            head.point(0.82, sign * 0.058 * s, -0.054 * s),
        ]
        objs.append(add_tapered_curve_mesh(
            f"ThanosHelmetBlueStripe_{'L' if sign < 0 else 'R'}",
            inlay_pts, [0.0075 * s, 0.0095 * s, 0.0075 * s], m_cobalt_armor, segs=6, cap_ends=True,
        ))
        ear_pos = head.point(0.45, sign * 0.072 * s, -0.004 * s)
        ear_basis = _basis_from_z(head.basis @ Vector((sign, 0.0, 0.0)), head.basis @ Vector((0, 0, 1)))
        objs.append(add_faceted_cylinder(
            f"ThanosHelmetEarBoss_{'L' if sign < 0 else 'R'}",
            ear_pos, 0.020 * s, 0.016 * s, 0.012 * s, ear_basis, m_gold, segs=12, bevel=0.0025 * s, smooth=True,
        ))

    return objs


def _build_contoured_sabaton(side, foot_bone, s, b, m_gold, m_cobalt_armor):
    """
    Sculpt a sleek, anatomically contoured armored Titan sabaton wrapping foot_bone
    (smooth domed instep with overlapping gold lamellar bands + sleek tapered armored toe cap
    + clean beveled armored sole — completely replacing clunky rectangular boot-bricks!).
    """
    objs = []
    ft = foot_bone
    ft_right = ft.basis @ Vector((1.0, 0.0, 0.0))
    ft_fwd = ft.basis @ Vector((0.0, -1.0, 0.0))
    ft_up = ft.basis @ Vector((0.0, 0.0, 1.0))

    # 1) Main Smooth Contoured Domed Armored Sabaton Shell (sleek golden vamp & clean flat armored sole!)
    bm_sab = bmesh.new()
    # 7 cross-section stations from heel -> ankle instep -> mid-foot arch -> tapered armored toe apex
    sab_stations = [
        # (t_f, z_bot, z_top, half_w, arch_y_bias)
        (-0.18, -0.056,  0.016, 0.040 * b, 0.0),
        ( 0.04, -0.056,  0.025, 0.048 * b, 0.0),
        ( 0.28, -0.056,  0.027, 0.052 * b, 0.0),
        ( 0.54, -0.055,  0.019, 0.052 * b, 0.0),
        ( 0.78, -0.054,  0.008, 0.048 * b, 0.0),
        ( 0.96, -0.053, -0.005, 0.038 * b, 0.0),
        ( 1.08, -0.051, -0.018, 0.024 * b, 0.0),
    ]
    u_segs = 14
    s_rings = []
    for tf, zb, zt, hw, _ in sab_stations:
        c_base = ft.start + ft_fwd * (tf * 0.145 * s)
        z_mid = (zb + zt) * 0.5
        z_rad = (zt - zb) * 0.5
        ring = []
        for k in range(u_segs):
            a = 2.0 * math.pi * k / u_segs  # 0=right, pi/2=top dome, pi=left, 3pi/2=flat sole
            ca, sa = math.cos(a), math.sin(a)
            # Crisp flat bottom armored sole + smooth domed top instep!
            if sa < 0.0:
                z_off = zb + (1.0 + sa) * (z_rad * 0.18)
                w_off = ca * hw * (0.94 + 0.06 * (1.0 + sa))
            else:
                z_off = z_mid + (sa ** 0.85) * z_rad
                w_off = ca * hw
            ring.append(bm_sab.verts.new(c_base + ft_right * (w_off * s) + ft_up * (z_off * s)))
        s_rings.append(ring)
    _bm_add_quad_grid(bm_sab, s_rings, closed_u=True)
    # Close heel & sleek tapered armored toe cap
    bm_sab.faces.new(list(reversed(s_rings[0])))
    toe_tip = bm_sab.verts.new(ft.start + ft_fwd * (1.14 * 0.145 * s) + ft_up * (-0.036 * s))
    for k in range(u_segs):
        nk = (k + 1) % u_segs
        bm_sab.faces.new((s_rings[-1][k], s_rings[-1][nk], toe_tip))

    objs.append(_finalize_bmesh(f"ThanosSabatonShell_{side}", bm_sab, m_gold, smooth=True))

    # 2) Sleek Overlapping Curved Royal-Cobalt Instep Armor Bands
    bm_lam = bmesh.new()
    for tf_b, hw_b, z_top_b in [
        (0.24, 0.053 * b, 0.030),
        (0.50, 0.054 * b, 0.022),
        (0.74, 0.050 * b, 0.011),
    ]:
        c_arc = ft.start + ft_fwd * (tf_b * 0.145 * s)
        band_pts = []
        for k in range(9):
            a = (k / 8.0) * math.pi  # 0=right sole -> pi/2=instep crest -> pi=left sole
            ca, sa = math.cos(a), math.sin(a)
            pt = (
                c_arc
                + ft_right * (ca * hw_b * s)
                + ft_up * ((-0.044 + (z_top_b + 0.044) * (sa ** 0.85)) * s)
                - ft_fwd * (0.012 * s * sa)
            )
            band_pts.append(pt)
        _bm_add_swept_tube(bm_lam, band_pts, 0.0068 * s, segs=6, cap_ends=True)
    objs.append(_finalize_bmesh(f"ThanosSabatonBands_{side}", bm_lam, m_cobalt_armor, smooth=True))

    return objs


def _build_thanos_armor(skel, body_obj, s, b, m_gold, m_gold_trim, m_cobalt_armor):
    """
    Sculpt Thanos's Regal Royal-Cobalt & Radiant-Gold Mad Titan Warlord Armor (ZERO boxy stumps/skirts!):
      - Snug curved golden collar yoke & chestplate harness framing his broad royal-cobalt cuirass
      - Smooth proportional curved ribbed golden shoulder pauldrons + royal-cobalt under-trim (BVH-cleared!)
      - Contoured golden abdominal armor ribs + sculpted Titan war-belt + octagonal gold/cobalt buckle
      - 6 sleek curved overlapping royal-cobalt & radiant-gold armored tassets/faulds flaring cleanly
        clear of his muscular thighs via `enforce_body_clearance` (NO stiff flat skirt boards!)
      - Sleek contoured golden right forearm bracer (`add_fitted_bone_collar`)
      - Anatomically tapered muscular royal-cobalt thighs with golden cuisse trim collars,
        smooth curved diamond golden knee poleyns, contoured royal-cobalt & radiant-gold shin greaves
        (`add_fitted_bone_collar` + sculpted tibia crest), and sleek contoured armored Titan sabatons!
    """
    objs = []
    chest = skel.b("chest")
    abd = skel.b("abdomen")
    pelv = skel.b("pelvis")

    chest_origin = chest.point(0.5, 0.0, 0.0)
    chest_up = chest.basis @ Vector((0.0, 0.0, 1.0))
    pelv_origin = pelv.point(0.5, 0.0, 0.0)
    pelv_up = pelv.basis @ Vector((0.0, 0.0, 1.0))

    # 1) Snug Radiant-Gold Titan Collar Yoke & Sweeping Ribbed Chestplate Harness (BVH-cleared!)
    bm_yoke = bmesh.new()
    y_segs = 24
    y_rows = [
        (0.96, 0.118 * b, 0.098,  0.024),  # High gold warlord gorget rim
        (0.85, 0.198 * b, 0.128,  0.010),  # Sweeping snugly across traps & clavicles
        (0.71, 0.222 * b, 0.136, -0.008),  # Flared upper-chest harness flange
    ]
    y_grid = []
    for ri, (tc, rxm, fym, uzo) in enumerate(y_rows):
        row = []
        for iu in range(y_segs):
            a = 2.0 * math.pi * iu / y_segs  # 0=front (+fy), pi=back (-fy)
            ca, sa = math.cos(a), math.sin(a)
            v_plunge = -0.25 * (max(0.0, ca) ** 1.8) * (ri / 2.0) - 0.14 * (max(0.0, -ca) ** 2.0) * (ri / 2.0)
            rib_bump = 0.0065 * s * (0.5 + 0.5 * math.cos(a * 10.0)) if ri == 1 else 0.0
            rx = sa * (rxm * s + rib_bump)
            fy = ca * (fym * s + rib_bump)
            row.append(bm_yoke.verts.new(chest.point(tc + v_plunge, rx, fy, uzo * s)))
        y_grid.append(row)
    _bm_add_quad_grid(bm_yoke, y_grid, closed_u=True)
    yoke_obj = _finalize_cleared_shell(
        "ThanosGoldChestHarness",
        bm_yoke,
        m_gold,
        blocker_objs=[body_obj],
        ref_point_fn=lambda pt: _project_onto_axis(pt, chest_origin, chest_up),
        min_gap=0.010,
        thickness=0.012 * s,
        smooth_iters=3,
    )
    objs.append(yoke_obj)

    # Sculpted Beveled Golden Sternum Crest Plate + Royal-Cobalt Center Medallion
    sternum_gold = add_faceted_box(
        "ThanosSternumCrest",
        chest.point(0.55, 0.0, 0.128 * s),
        (0.088 * b * s, 0.028 * s, 0.118 * s),
        chest.basis @ rot_deg(-6.0, 0.0, 0.0),
        m_gold,
        bevel=0.008 * s,
        smooth=False,
    )
    sternum_cobalt = add_faceted_box(
        "ThanosSternumCobaltInlay",
        chest.point(0.55, 0.0, 0.140 * s),
        (0.044 * b * s, 0.012 * s, 0.068 * s),
        chest.basis @ rot_deg(-6.0, 0.0, 0.0),
        m_cobalt_armor,
        bevel=0.004 * s,
        smooth=False,
    )
    _shift_clear_of_blockers([sternum_gold, sternum_cobalt], [body_obj], chest.basis @ Vector((0.0, -1.0, 0.0)), min_gap=0.006)
    objs.extend([sternum_gold, sternum_cobalt])

    # Curved Angled Golden Comic-Thanos Chest Harness Ribs hugging his royal-cobalt pectorals!
    for sign in (-1.0, 1.0):
        for ri, (t0, t1, rx0, rx1, fy0, fy1) in enumerate([
            (0.84, 0.44, 0.156, 0.042, 0.120, 0.132),
            (0.68, 0.34, 0.162, 0.048, 0.116, 0.128),
        ]):
            mid_rx = (rx0 + rx1) * 0.52
            mid_fy = max(fy0, fy1) + 0.010
            p0 = chest.point(t0, sign * rx0 * b * s, fy0 * s)
            pm = chest.point((t0 + t1) * 0.5, sign * mid_rx * b * s, mid_fy * s)
            p1 = chest.point(t1, sign * rx1 * b * s, fy1 * s)
            objs.append(add_tapered_curve_mesh(
                f"ThanosChestRib_{'L' if sign < 0 else 'R'}_{ri}",
                [p0, pm, p1], [0.014 * s, 0.015 * s, 0.012 * s], m_gold, segs=8, cap_ends=True,
            ))

    # 2) Smooth Curved Proportional Radiant-Gold Shoulder Pauldrons + Royal-Cobalt Under-Trim (BVH-cleared!)
    for side, sign in [("L", -1.0), ("R", 1.0)]:
        p_center = chest.point(0.83, sign * 0.172 * b * s, 0.004 * s)
        out_dir = (chest.basis @ Vector((sign * 0.90, -0.06, 0.42))).normalized()
        y_col = -out_dir
        x_col = y_col.cross(chest_up).normalized()
        z_col = x_col.cross(y_col).normalized()
        shell_basis = Matrix((x_col, y_col, z_col)).transposed()

        objs.append(_add_curved_armor_shell(
            f"ThanosGoldPauldron_{side}",
            p_center,
            shell_basis,
            0.106 * b * s, 0.104 * b * s, 0.088 * s,
            2.25, m_gold, u_segs=12, v_segs=7, thickness=0.012 * s,
            rib_count=3, rib_amp=0.007 * s,
            blocker_objs=[body_obj], min_gap=0.010, push_bias=out_dir,
        ))
        objs.append(_add_curved_armor_shell(
            f"ThanosPauldronCobaltTrim_{side}",
            p_center - out_dir * (0.010 * s) - chest_up * (0.022 * s),
            shell_basis,
            0.098 * b * s, 0.096 * b * s, 0.064 * s,
            2.05, m_cobalt_armor, u_segs=10, v_segs=5, thickness=0.009 * s,
            blocker_objs=[body_obj], min_gap=0.008, push_bias=out_dir,
        ))

    # 3) Contoured Golden Abdominal Armor Ribs + Sculpted Titan War-Belt + Octagonal Gold/Cobalt Buckle
    bm_abs = bmesh.new()
    for ab_t, ab_w, ab_fy in [(0.74, 0.124, 0.106), (0.44, 0.118, 0.104)]:
        ab_pts = []
        for k in range(11):
            u = (k / 10.0) * 2.0 - 1.0
            a = u * math.radians(78)
            ab_pts.append(abd.point(ab_t, math.sin(a) * ab_w * b * s, math.cos(a) * ab_fy * s))
        _bm_add_swept_tube(bm_abs, ab_pts, 0.0125 * s, segs=8, cap_ends=True)
    objs.append(_finalize_bmesh("ThanosGoldAbsRibs", bm_abs, m_gold, smooth=True))

    # Smooth Contoured Golden Titan War-Belt wrapping waist/pelvis cleanly over tasset tops (BVH-cleared!)
    bm_belt = bmesh.new()
    belt_segs = 24
    b_rings = []
    for t_b, rx_b, fy_b, v_drop in [
        (-0.14, 0.146 * b * s, 0.124 * s, -0.07),
        ( 0.05, 0.144 * b * s, 0.122 * s, -0.03),
        ( 0.24, 0.140 * b * s, 0.118 * s,  0.00),
    ]:
        ring = []
        for k in range(belt_segs):
            a = 2.0 * math.pi * k / belt_segs
            ca, sa = math.cos(a), math.sin(a)
            v_front = (max(0.0, ca) ** 2.0) * v_drop
            ring.append(bm_belt.verts.new(abd.point(t_b + v_front, sa * rx_b, ca * fy_b)))
        b_rings.append(ring)
    _bm_add_quad_grid(bm_belt, b_rings, closed_u=True)
    belt_obj = _finalize_cleared_shell(
        "ThanosGoldWarBelt",
        bm_belt,
        m_gold,
        blocker_objs=[body_obj],
        ref_point_fn=lambda pt: _project_onto_axis(pt, pelv_origin, pelv_up),
        min_gap=0.022,
        thickness=0.013 * s,
        smooth_iters=2,
    )
    objs.append(belt_obj)

    buckle_gold = add_faceted_box(
        "ThanosBeltBuckleGold",
        abd.point(0.04, 0.0, 0.132 * s),
        (0.090 * b * s, 0.028 * s, 0.078 * s),
        abd.basis,
        m_gold,
        bevel=0.009 * s,
        smooth=False,
    )
    buckle_cobalt = add_faceted_box(
        "ThanosBeltBuckleCobalt",
        abd.point(0.04, 0.0, 0.144 * s),
        (0.048 * b * s, 0.013 * s, 0.042 * s),
        abd.basis,
        m_cobalt_armor,
        bevel=0.004 * s,
        smooth=False,
    )
    _shift_clear_of_blockers([buckle_gold, buckle_cobalt], [body_obj, belt_obj], abd.basis @ Vector((0.0, -1.0, 0.0)), min_gap=0.002)
    objs.extend([buckle_gold, buckle_cobalt])

    # 4) Sleek Curved Overlapping Royal-Cobalt & Radiant-Gold Armored Tassets / Faulds (BVH-cleared!)
    # Completely replaces the old stiff boxy rectangular slabs with curved, tapered armored panels!
    def _build_curved_tasset(tag, a_center_deg, arc_deg, rx_top, fy_top, flare_r, drop_len, chevron_drop, mat, rib_n=0, min_gap=0.018, thickness=0.010):
        bm_t = bmesh.new()
        u_n = 9
        v_n = 7
        a_c = math.radians(a_center_deg)
        a_half = math.radians(arc_deg * 0.5)
        t_grid = []
        for iv in range(v_n):
            v = iv / float(v_n - 1)  # 0=belt line -> 1=tapered armored tip
            taper_u = 1.0 - 0.16 * (v ** 1.4)
            rib = (0.0055 * s * (0.5 + 0.5 * math.cos(v * math.pi * rib_n))) if rib_n > 0 else 0.0
            row = []
            for iu in range(u_n):
                u = (iu / float(u_n - 1)) * 2.0 - 1.0  # -1..+1 across panel width
                a = a_c + u * a_half * taper_u
                ca, sa = math.cos(a), math.sin(a)
                # Graceful royal chevron taper at bottom center of each tasset panel!
                chev = chevron_drop * s * (v ** 1.3) * max(0.0, 1.0 - abs(u))
                r_flare = flare_r * s * (v ** 1.08) + rib
                rx = sa * (rx_top * b * s + r_flare)
                fy = ca * (fy_top * s + r_flare)
                uz = 0.016 * s - (drop_len * s * v + chev)
                row.append(bm_t.verts.new(pelv.point(0.35, rx, fy, uz)))
            t_grid.append(row)
        _bm_add_quad_grid(bm_t, t_grid, closed_u=False)

        out_bias = (pelv.basis @ Vector((math.sin(a_c), -math.cos(a_c), 0.18))).normalized()
        return _finalize_cleared_shell(
            f"ThanosTasset_{tag}",
            bm_t,
            mat,
            blocker_objs=[body_obj],
            ref_point_fn=lambda pt: _project_onto_axis(pt, pelv_origin, pelv_up),
            min_gap=min_gap,
            thickness=thickness * s,
            push_bias=out_bias,
            smooth_iters=3,
            pin_top_z=None,
        )

    # Front-center Royal-Cobalt war-tabard framed cleanly by a slightly wider Radiant-Gold chevron border backing!
    objs.append(_build_curved_tasset("FrontCenterGoldTrim", 0.0, 50.0, 0.136, 0.118, 0.042, 0.228, 0.056, m_gold, rib_n=0, min_gap=0.018, thickness=0.009))
    objs.append(_build_curved_tasset("FrontCenterCobalt",   0.0, 40.0, 0.143, 0.128, 0.048, 0.212, 0.044, m_cobalt_armor, rib_n=0, min_gap=0.025, thickness=0.009))
    # Sculpted curved ribbed Radiant-Gold front-side armored thigh tassets!
    objs.append(_build_curved_tasset("FrontLGold", -52.0, 46.0, 0.138, 0.120, 0.056, 0.185, 0.032, m_gold, rib_n=3, min_gap=0.018, thickness=0.010))
    objs.append(_build_curved_tasset("FrontRGold",  52.0, 46.0, 0.138, 0.120, 0.056, 0.185, 0.032, m_gold, rib_n=3, min_gap=0.018, thickness=0.010))
    # Curved Royal-Cobalt outer hip fauld plates!
    objs.append(_build_curved_tasset("SideLCobalt", -104.0, 44.0, 0.140, 0.118, 0.052, 0.175, 0.026, m_cobalt_armor, rib_n=2, min_gap=0.018, thickness=0.010))
    objs.append(_build_curved_tasset("SideRCobalt",  104.0, 44.0, 0.140, 0.118, 0.052, 0.175, 0.026, m_cobalt_armor, rib_n=2, min_gap=0.018, thickness=0.010))
    # Rear curved Royal-Cobalt war-tabard framed by Radiant-Gold chevron border backing!
    objs.append(_build_curved_tasset("RearGoldTrim", 180.0, 72.0, 0.140, 0.120, 0.052, 0.222, 0.048, m_gold, rib_n=0, min_gap=0.018, thickness=0.009))
    objs.append(_build_curved_tasset("RearCobalt",   180.0, 60.0, 0.147, 0.130, 0.058, 0.208, 0.038, m_cobalt_armor, rib_n=0, min_gap=0.025, thickness=0.009))

    # 5) Sleek Contoured Radiant-Gold Right Forearm Bracer (`add_fitted_bone_collar`)
    farm_R = skel.b("farm_R")
    objs.append(add_fitted_bone_collar(
        "ThanosRightGoldBracer", farm_R, 0.44, 0.94,
        0.042 * b * s, 0.032 * b * s, m_gold, segs=18, thickness=0.009 * s,
    ))
    objs.append(add_fitted_bone_collar(
        "ThanosRightBracerCuff", farm_R, 0.40, 0.50,
        0.047 * b * s, 0.045 * b * s, m_gold_trim, segs=18, thickness=0.008 * s,
    ))
    objs.append(add_fitted_bone_collar(
        "ThanosRightBracerCobaltBand", farm_R, 0.64, 0.76,
        0.041 * b * s, 0.039 * b * s, m_cobalt_armor, segs=18, thickness=0.006 * s,
    ))

    # 6) Sleek Contoured Armored Thigh Trim + Curved Golden Knee Poleyns + Anatomically Tapered Shin Greaves + Armored Sabatons!
    for side, sign in [("L", -1.0), ("R", 1.0)]:
        th = skel.b(f"thigh_{side}")
        sh = skel.b(f"shin_{side}")
        ft = skel.b(f"foot_{side}")

        # Sleek golden cuisse armor trim band accenting his muscular royal-cobalt thighs!
        objs.append(add_fitted_bone_collar(
            f"ThanosThighGoldTrim_{side}", th, 0.76, 0.87,
            0.053 * b * s, 0.050 * b * s, m_gold, segs=20, thickness=0.007 * s,
        ))

        # Sculpted Smooth-Curved Diamond-Chevron Golden Knee Poleyn (NO boxy brick!)
        knee_center = th.end + sh.basis @ Vector((0.0, 0.005 * s, 0.012 * s))
        knee_fwd = (sh.basis @ Vector((0.0, -1.0, 0.14))).normalized()
        objs.append(_add_curved_armor_shell(
            f"ThanosGoldKneePoleyn_{side}",
            knee_center,
            sh.basis @ rot_deg(-8.0, 0.0, sign * 4.0),
            0.056 * b * s, 0.056 * s, 0.058 * s,
            1.75, m_gold, u_segs=10, v_segs=7, thickness=0.010 * s,
            rib_count=1, rib_amp=0.005 * s,
            blocker_objs=[body_obj], min_gap=0.009, push_bias=knee_fwd, taper_bottom=0.78,
        ))

        # Anatomically Tapered Contoured Royal-Cobalt Shin Greave (follows real calf-to-ankle flow!)
        bm_gr = bmesh.new()
        gr_segs = 20
        # 6 anatomical calf-contour stations (snug below knee -> calf belly -> sleek tapered ankle!)
        gr_stations = [
            # (t_sh, rx_r, fy_r, back_calf_shift)
            (0.14, 0.049 * b * s, 0.050 * b * s, -0.004 * s),
            (0.28, 0.052 * b * s, 0.053 * b * s, -0.010 * s),
            (0.46, 0.048 * b * s, 0.049 * b * s, -0.008 * s),
            (0.66, 0.042 * b * s, 0.043 * b * s, -0.004 * s),
            (0.82, 0.037 * b * s, 0.038 * b * s, -0.002 * s),
            (0.94, 0.036 * b * s, 0.038 * b * s,  0.000),
        ]
        gr_rings = []
        for t_sh, rx_r, fy_r, bk_sh in gr_stations:
            ring = []
            for k in range(gr_segs):
                a = 2.0 * math.pi * k / gr_segs
                ca, sa = math.cos(a), math.sin(a)
                # Subtle sculpted vertical shin keel along front tibia (sa > 0)
                shin_keel = 0.005 * s * (max(0.0, sa) ** 3.0)
                ring.append(bm_gr.verts.new(sh.point(t_sh, ca * rx_r, sa * fy_r + bk_sh + shin_keel)))
            gr_rings.append(ring)
        _bm_add_quad_grid(bm_gr, gr_rings, closed_u=True)
        greave_obj = _finalize_cleared_shell(
            f"ThanosCobaltShinGreave_{side}",
            bm_gr,
            m_cobalt_armor,
            blocker_objs=[body_obj],
            ref_point_fn=lambda pt, b_=sh: _project_onto_axis(pt, b_.start, b_.vec),
            min_gap=0.006,
            thickness=0.0085 * s,
            smooth_iters=2,
        )
        objs.append(greave_obj)

        # Gleaming Radiant-Gold Fitted Greave Cuff Collars (`add_fitted_bone_collar`) + Front Shin Crest!
        objs.append(add_fitted_bone_collar(
            f"ThanosGreaveTopGoldCuff_{side}", sh, 0.10, 0.21,
            0.056 * b * s, 0.057 * b * s, m_gold, segs=20, thickness=0.009 * s,
        ))
        objs.append(add_fitted_bone_collar(
            f"ThanosGreaveAnkleGoldCuff_{side}", sh, 0.82, 0.94,
            0.044 * b * s, 0.045 * b * s, m_gold, segs=20, thickness=0.008 * s,
        ))
        # Sleek curved radiant-gold front tibia crest stripe running proudly down the cobalt shin greave!
        crest_pts = [
            sh.point(0.20, 0.0, 0.063 * b * s),
            sh.point(0.46, 0.0, 0.060 * b * s),
            sh.point(0.72, 0.0, 0.053 * b * s),
            sh.point(0.88, 0.0, 0.050 * b * s),
        ]
        objs.append(add_tapered_curve_mesh(
            f"ThanosShinGoldCrest_{side}",
            crest_pts, [0.012 * s, 0.011 * s, 0.009 * s, 0.008 * s], m_gold, segs=6, cap_ends=True,
        ))

        # Sleek Contoured Armored Titan Sabaton (NO rectangular brick!)
        objs.extend(_build_contoured_sabaton(side, ft, s, b, m_gold, m_cobalt_armor))

    return objs


def _build_infinity_gauntlet(skel, s, b, m_gauntlet_gold, m_gauntlet_trim, stone_mats):
    """
    Build the iconic, PROPORTIONAL gleaming golden INFINITY GAUNTLET on Thanos's raised left forearm & hand:
      - Smooth anatomically tapered golden forearm sleeve (`r = 0.053*b*s -> 0.038*b*s`, NOT swollen!)
        with crisp longitudinal armor flutes, flared elbow collar & stepped wrist articulation rings
      - Sculpted contoured metallic gold hand casing & dorsal knuckle ridge (proportional heroic hand!)
      - 4 individually sculpted smooth-shaded armored golden fingers + opposing golden thumb
      - ALL 6 GLOWING VIVID INFINITY STONES (`mobile_mat_type=3`) seated in chamfered golden bezels:
          1. Mind (Yellow)   — prominent central oval in center of back of hand
          2. Power (Purple)  — index knuckle
          3. Space (Blue)    — middle knuckle
          4. Reality (Red)   — ring knuckle
          5. Soul (Orange)   — pinky knuckle
          6. Time (Green)    — prominently mounted on the raised golden thumb!
    Returns (objs, gauntlet_center_w, arm_axis).
    """
    objs = []
    fa = skel.b("farm_L")
    ha = skel.b("hand_L")

    # 1) Smooth Anatomically Tapered Golden Forearm Gauntlet Sleeve (proportional, sleek & fluted!)
    bm_fa = bmesh.new()
    fa_segs = 20
    # 6 smooth stations from flared elbow guard -> muscular tapered forearm -> trim articulated wrist!
    fa_stations = [
        # (t_f, r_x, r_y)
        (0.10, 0.054 * b * s, 0.053 * b * s),  # Flared chamfered elbow lip
        (0.24, 0.052 * b * s, 0.051 * b * s),
        (0.45, 0.048 * b * s, 0.047 * b * s),
        (0.68, 0.043 * b * s, 0.042 * b * s),
        (0.86, 0.039 * b * s, 0.038 * b * s),  # Sleek articulated wrist taper
        (0.97, 0.041 * b * s, 0.039 * b * s),  # Wrist cuff flare into hand housing
    ]
    fa_rings = []
    for tf, rx_r, ry_r in fa_stations:
        ring = []
        for k in range(fa_segs):
            a = 2.0 * math.pi * k / fa_segs
            # Crisp subtle 8-flute architectural gauntlet facets
            flute = 1.0 + 0.028 * math.cos(a * 8.0)
            ring.append(bm_fa.verts.new(fa.point(tf, math.cos(a) * rx_r * flute, math.sin(a) * ry_r * flute)))
        fa_rings.append(ring)
    _bm_add_quad_grid(bm_fa, fa_rings, closed_u=True)
    bm_fa.faces.new(list(reversed(fa_rings[0])))
    bm_fa.faces.new(fa_rings[-1])
    objs.append(_finalize_bmesh("InfinityGauntletForearm", bm_fa, m_gauntlet_gold, smooth=True))

    # Crisp Stepped Golden Elbow Guard Collar & Wrist Articulation Rings (`add_fitted_bone_collar`)
    objs.append(add_fitted_bone_collar(
        "InfinityGauntletElbowCollar", fa, 0.08, 0.20,
        0.056 * b * s, 0.053 * b * s, m_gauntlet_trim, segs=20, thickness=0.006 * s,
    ))
    objs.append(add_fitted_bone_collar(
        "InfinityGauntletWristRing", fa, 0.88, 0.98,
        0.041 * b * s, 0.043 * b * s, m_gauntlet_trim, segs=20, thickness=0.006 * s,
    ))
    # 4 Sleek Raised Longitudinal Forearm Flutes
    bm_ribs = bmesh.new()
    for ri in range(4):
        ang = ri * (math.pi * 0.5) + 0.4
        r0 = 0.053 * b * s
        r1 = 0.040 * b * s
        p0 = fa.point(0.18, math.cos(ang) * r0, math.sin(ang) * r0)
        p1 = fa.point(0.88, math.cos(ang) * r1, math.sin(ang) * r1)
        _bm_add_swept_tube(bm_ribs, [p0, p1], [0.0065 * s, 0.0050 * s], segs=6, cap_ends=True)
    objs.append(_finalize_bmesh("InfinityGauntletFlutes", bm_ribs, m_gauntlet_trim, smooth=True))

    # 2) Sculpted Proportional Contoured Golden Gauntlet Hand Housing (Dorsal Plate + Armored Palm!)
    # In HeroSkeleton hand_L frame: +rx is thumb/inward (+X), -fy is DORSAL (facing viewer -Y!), +fy is PALM!
    bm_hand = bmesh.new()
    ret_h = bmesh.ops.create_uvsphere(bm_hand, u_segments=16, v_segments=12, radius=1.0)
    h_center = ha.point(0.38, 0.0, 0.0)
    for v in ret_h["verts"]:
        # Contoured armored super-ellipsoid hand plate (tapered at wrist, fuller across knuckles!)
        vx, vy, vz = v.co.x, v.co.y, v.co.z
        # In hand_L basis: local -Z is toward fingertips (t increasing), local +Y is dorsal (-fy)!
        knuckle_taper = 1.0 - 0.14 * vz  # slightly wider toward -Z (knuckles), narrower toward +Z (wrist)
        sx = math.copysign(abs(vx) ** 0.72, vx) * (0.046 * b * s) * knuckle_taper
        sy = math.copysign(abs(vy) ** 0.74, vy) * (0.027 * s)
        sz = math.copysign(abs(vz) ** 0.76, vz) * (0.052 * s)
        v.co = h_center + ha.basis @ Vector((sx, sy, sz))
    objs.append(_finalize_bmesh("InfinityGauntletHandCore", bm_hand, m_gauntlet_gold, smooth=True))

    # Sleek Sculpted Dorsal Knuckle Armor Bar framing the 4 knuckle Infinity Stones!
    objs.append(add_faceted_box(
        "InfinityGauntletKnuckleBar", ha.point(0.76, 0.0, -0.022 * s),
        (0.098 * b * s, 0.024 * s, 0.026 * s),
        ha.basis @ rot_deg(-8.0, 0.0, 0.0), m_gauntlet_trim, bevel=0.006 * s, smooth=True,
    ))

    # 3) 4 Individually Sculpted Smooth-Shaded Articulated Armored Golden Fingers + Opposing Thumb!
    finger_specs = [
        # (rx_base, splay_x, len_mult, curl_mult, rad_base)
        ( 0.036,  0.012, 0.98, 0.84, 0.0118),  # Index
        ( 0.012,  0.004, 1.06, 0.94, 0.0124),  # Middle
        (-0.012, -0.004, 1.00, 1.02, 0.0118),  # Ring
        (-0.035, -0.012, 0.84, 1.10, 0.0104),  # Pinky
    ]
    bm_fingers = bmesh.new()
    for rxb, spl, lm, cm, rb in finger_specs:
        p0 = ha.point(0.76, rxb * b * s, 0.0)
        p1 = ha.point(0.76 + 0.30 * lm, (rxb + spl * 0.45) * b * s, 0.014 * cm * s)
        p2 = ha.point(0.76 + 0.56 * lm, (rxb + spl * 0.78) * b * s, 0.038 * cm * s)
        p3 = ha.point(0.76 + 0.74 * lm, (rxb + spl * 0.95) * b * s, 0.062 * cm * s)
        _bm_add_swept_tube(
            bm_fingers, [p0, p1, p2, p3],
            [rb * b * s, rb * 0.90 * b * s, rb * 0.78 * b * s, rb * 0.60 * b * s],
            segs=8, cap_ends=True,
        )
        # Sculpted armored knuckle joint rings
        for pj, rj in [(p1, rb * 0.96 * b * s), (p2, rb * 0.84 * b * s)]:
            ret_k = bmesh.ops.create_uvsphere(bm_fingers, u_segments=8, v_segments=6, radius=rj)
            bmesh.ops.transform(bm_fingers, matrix=Matrix.Translation(pj), verts=ret_k["verts"])

    # Opposing Sculpted Armored Golden Thumb showcasing the Green Time Stone!
    th_p0 = ha.point(0.24, 0.044 * b * s, 0.004 * s)
    th_p1 = ha.point(0.45, 0.068 * b * s, 0.016 * s)
    th_p2 = ha.point(0.65, 0.080 * b * s, 0.034 * s)
    th_p3 = ha.point(0.80, 0.078 * b * s, 0.054 * s)
    _bm_add_swept_tube(
        bm_fingers, [th_p0, th_p1, th_p2, th_p3],
        [0.0155 * b * s, 0.0138 * b * s, 0.0118 * b * s, 0.0092 * b * s],
        segs=8, cap_ends=True,
    )
    objs.append(_finalize_bmesh("InfinityGauntletFingers", bm_fingers, m_gauntlet_gold, smooth=True))

    # 4) ALL 6 GLOWING VIVID INFINITY STONES (`mobile_mat_type=3`) IN CHAMFERED GOLD BEZELS!
    dorsal_n = (ha.basis @ Vector((0.0, 1.0, 0.0))).normalized()        # -fy = dorsal facing viewer!
    thumb_out = (ha.basis @ Vector((0.40, 0.91, 0.08))).normalized()  # proud toward front-3/4 viewer!

    stone_defs = [
        # (name, pos_world, out_normal, bezel_r, gem_radii_xyz, mat_key)
        # 1. MIND STONE (Yellow) — large oval central gem on back of hand!
        (
            "MindStone_Yellow",
            ha.point(0.36, 0.0, -0.029 * s),
            dorsal_n,
            0.020 * s,
            (0.0155 * s, 0.0200 * s, 0.0120 * s),
            "mind_yellow",
        ),
        # 2. POWER STONE (Purple) — index knuckle!
        (
            "PowerStone_Purple",
            ha.point(0.75, 0.036 * b * s, -0.033 * s),
            dorsal_n,
            0.0138 * s,
            (0.0108 * s, 0.0134 * s, 0.0100 * s),
            "power_purple",
        ),
        # 3. SPACE STONE (Blue) — middle knuckle!
        (
            "SpaceStone_Blue",
            ha.point(0.78, 0.012 * b * s, -0.034 * s),
            dorsal_n,
            0.0138 * s,
            (0.0108 * s, 0.0134 * s, 0.0100 * s),
            "space_blue",
        ),
        # 4. REALITY STONE (Red) — ring knuckle!
        (
            "RealityStone_Red",
            ha.point(0.77, -0.012 * b * s, -0.034 * s),
            dorsal_n,
            0.0138 * s,
            (0.0108 * s, 0.0134 * s, 0.0100 * s),
            "reality_red",
        ),
        # 5. SOUL STONE (Orange) — pinky knuckle!
        (
            "SoulStone_Orange",
            ha.point(0.73, -0.035 * b * s, -0.032 * s),
            dorsal_n,
            0.0132 * s,
            (0.0102 * s, 0.0128 * s, 0.0096 * s),
            "soul_orange",
        ),
        # 6. TIME STONE (Green) — prominently on the raised golden thumb!
        (
            "TimeStone_Green",
            ha.point(0.46, 0.075 * b * s, 0.002 * s),
            thumb_out,
            0.0155 * s,
            (0.0120 * s, 0.0152 * s, 0.0112 * s),
            "time_green",
        ),
    ]

    for sname, spos, snorm, bez_r, g_rad, mkey in stone_defs:
        s_basis = _basis_from_z(snorm, ha.vec)
        objs.append(add_faceted_cylinder(
            f"Bezel_{sname}", spos, bez_r, bez_r * 0.85, 0.011 * s,
            s_basis, m_gauntlet_trim, segs=8, bevel=0.0018 * s, smooth=False,
        ))
        bm_gem = bmesh.new()
        ret_g = bmesh.ops.create_icosphere(bm_gem, subdivisions=1, radius=1.0)
        gem_center = spos + snorm * (0.0078 * s)
        xf_g = (
            Matrix.Translation(gem_center)
            @ s_basis.to_4x4()
            @ Matrix.Diagonal((g_rad[0], g_rad[1], g_rad[2], 1.0))
        )
        bmesh.ops.transform(bm_gem, matrix=xf_g, verts=ret_g["verts"])
        objs.append(_finalize_bmesh(f"Infinity_{sname}", bm_gem, stone_mats[mkey], smooth=False))

    gauntlet_center = ha.point(0.45, 0.0, 0.0)
    arm_axis = (gauntlet_center - fa.start).normalized()
    return objs, gauntlet_center, arm_axis


def _build_thanos_cosmic_halo(gauntlet_center, arm_axis, s, m_aura_violet, m_aura_gold):
    """
    Build Thanos's sleek, restrained translucent violet-gold cosmic energy halo ring
    orbiting cleanly around his raised Infinity Gauntlet (`mobile_mat_type=4`, `alpha=0.48`).
    Zero messy tangled white ribbons or cluttered squiggles!
    """
    objs = []
    a_basis = _basis_from_z(arm_axis, Vector((0.0, 0.0, 1.0)))
    ax_u = a_basis @ Vector((1.0, 0.0, 0.0))
    ax_v = a_basis @ Vector((0.0, 1.0, 0.0))

    # 1) Primary Sleek Tilted Translucent Violet Cosmic Halo Ring orbiting the raised Gauntlet!
    bm_v = bmesh.new()
    halo_c = gauntlet_center + arm_axis * (0.025 * s)
    h_u = (ax_u * 0.94 + arm_axis * 0.34).normalized()
    h_v = (ax_v * 0.95 - arm_axis * 0.30).normalized()
    v_pts = []
    v_rads = []
    n_ring = 32
    for k in range(n_ring):
        a = (k / float(n_ring)) * 2.0 * math.pi
        v_pts.append(halo_c + (h_u * math.cos(a) + h_v * math.sin(a)) * (0.126 * s))
        v_rads.append((0.0052 + 0.0014 * math.sin(a * 2.0)) * s)
    _bm_add_swept_tube(bm_v, v_pts, v_rads, segs=8, closed=True)
    objs.append(_finalize_bmesh("ThanosGauntletCosmicHaloViolet", bm_v, m_aura_violet, smooth=True))

    # 2) Delicate Counter-Tilted Inner Translucent Gold Energy Accent Ring!
    bm_g = bmesh.new()
    g_u = (ax_u * 0.95 - arm_axis * 0.30).normalized()
    g_v = (ax_v * 0.94 + arm_axis * 0.34).normalized()
    g_pts = []
    g_rads = []
    for k in range(n_ring):
        a = (k / float(n_ring)) * 2.0 * math.pi
        g_pts.append(halo_c + (g_u * math.cos(a) + g_v * math.sin(a)) * (0.104 * s))
        g_rads.append((0.0036 + 0.0009 * math.cos(a * 2.0)) * s)
    _bm_add_swept_tube(bm_g, g_pts, g_rads, segs=8, closed=True)
    objs.append(_finalize_bmesh("ThanosGauntletCosmicHaloGold", bm_g, m_aura_gold, smooth=True))

    return objs


def _build_thanos_cosmic_plinth(foot_L, foot_R, s, m_obsidian, m_gold, m_crack_glow):
    """
    Sculpt Thanos's Shattered Cosmic Slate-Obsidian & Gold Temple Ruin Plinth:
      - Flat-bottomed octagonal cosmic obsidian foundation slab (strict footprint radius <= 0.345!)
      - Stepped fractured obsidian flagstones solidly supporting BOTH armored Titan sabatons
      - Radiant metallic gold temple floor trim ring & broken gilded obsidian column chunk
      - Subtle glowing cosmic violet hairline energy fissures between shattered stones!
    """
    objs = []
    sole_L = Vector((foot_L.point(0.50).x, foot_L.point(0.50).y, foot_L.start.z - 0.056 * s))
    sole_R = Vector((foot_R.point(0.50).x, foot_R.point(0.50).y, foot_R.start.z - 0.056 * s))
    z_floor = min(sole_L.z, sole_R.z) - 0.100
    dais_top = min(sole_L.z, sole_R.z) + 0.004
    plinth_h = dais_top - z_floor

    # 1) Main Stepped Octagonal Cosmic Obsidian Foundation Plinth
    base_plinth = add_faceted_cylinder(
        "ThanosObsidianBase",
        Vector((0.0, 0.0, z_floor + plinth_h * 0.45)),
        0.340, 0.316, plinth_h * 0.90,
        rot_deg(0.0, 0.0, 22.5), m_obsidian, segs=8, bevel=0.012, smooth=False,
    )
    objs.append(base_plinth)

    # Radiant Metallic Gold Temple Trim Ring inlay
    objs.append(add_faceted_cylinder(
        "ThanosPlinthGoldTrim",
        Vector((0.0, 0.0, z_floor + plinth_h * 0.72)),
        0.330, 0.324, 0.016,
        rot_deg(0.0, 0.0, 22.5), m_gold, segs=8, bevel=0.003, smooth=False,
    ))

    # 2) Shattered Tiered Obsidian Flagstones supporting BOTH Titan Sabatons solidly!
    slab_specs = [
        ("Slab_BootL",   sole_L.x + 0.02, sole_L.y + 0.01, sole_L.z + 0.010, 0.22, 0.23, 0.036, ( 2.0, -1.5,  14.0)),
        ("Slab_BootR",   sole_R.x - 0.02, sole_R.y - 0.01, sole_R.z + 0.008, 0.22, 0.23, 0.044, (-1.5,  2.0, -12.0)),
        ("Slab_Front",  -0.02, -0.21, dais_top + 0.004, 0.19, 0.13, 0.030, ( 5.0, -3.0,   8.0)),
        ("Slab_Rear",    0.02,  0.19, dais_top + 0.016, 0.23, 0.15, 0.044, (-5.0,  3.5, -16.0)),
    ]
    obsidian_objs = [base_plinth]
    for sname, sx_p, sy_p, zt, wx, wy, wz, rdeg in slab_specs:
        sl = add_faceted_box(
            f"Thanos{sname}",
            Vector((sx_p, sy_p, zt - wz * 0.5)),
            (wx, wy, wz), rot_deg(*rdeg), m_obsidian, bevel=0.008, smooth=False,
        )
        objs.append(sl)
        obsidian_objs.append(sl)

    # 3) Shattered Tilted Obsidian & Gold Temple Ruin Pillar Stub behind rear-left flank
    pillar_pos = Vector((-0.18, 0.19, dais_top + 0.072))
    pillar_rot = rot_deg(-12.0, -14.0, 24.0)
    pillar_obs = add_faceted_cylinder(
        "ThanosRuinPillar", pillar_pos, 0.084, 0.072, 0.175,
        pillar_rot, m_obsidian, segs=6, bevel=0.008, smooth=False,
    )
    objs.append(pillar_obs)
    obsidian_objs.append(pillar_obs)
    objs.append(add_faceted_cylinder(
        "ThanosRuinPillarGoldBand",
        pillar_pos + pillar_rot @ Vector((0.0, 0.0, 0.032)),
        0.082, 0.078, 0.022, pillar_rot, m_gold, segs=6, bevel=0.003, smooth=False,
    ))
    objs.append(add_faceted_box(
        "ThanosGoldTempleBar", Vector((0.12, -0.21, dais_top + 0.006)),
        (0.110, 0.032, 0.016), rot_deg(8.0, -6.0, -28.0), m_gold, bevel=0.004, smooth=False,
    ))

    # Strict flat base (Z >= z_floor) & TopPlinth footprint clamp (r <= 0.344)
    for o in objs:
        for v in o.data.vertices:
            if v.co.z < z_floor:
                v.co.z = z_floor
            r_xy = math.hypot(v.co.x, v.co.y)
            if r_xy > 0.344:
                sc = 0.344 / r_xy
                v.co.x *= sc
                v.co.y *= sc
        o.data.update()

    # Calibrated cosmic slate-obsidian stone paint (readable dark indigo-slate with violet edge sheen!)
    for obs in obsidian_objs:
        _paint_solid_cavity(obs, "#27223d", cavity_strength=0.46, rim_hex="#5b4b8a")

    # 4) Subtle Glowing Violet Energy Fissures pulsing between shattered flagstones
    crack_paths = [
        [
            Vector((-0.02, -0.02, dais_top + 0.006)),
            Vector(( 0.04, -0.13, dais_top + 0.004)),
            Vector((-0.04, -0.24, dais_top - 0.004)),
        ],
        [
            Vector((-0.02, -0.02, dais_top + 0.006)),
            Vector((-0.14,  0.04, dais_top + 0.007)),
            Vector((-0.23,  0.12, dais_top + 0.004)),
        ],
        [
            Vector(( 0.02,  0.02, dais_top + 0.007)),
            Vector(( 0.14,  0.10, dais_top + 0.009)),
            Vector(( 0.21,  0.17, dais_top + 0.004)),
        ],
    ]
    for ci, cpts in enumerate(crack_paths):
        objs.append(add_tapered_curve_mesh(
            f"ThanosPlinthCrack_{ci}", cpts, [0.007, 0.005, 0.0028], m_crack_glow, segs=5, cap_ends=True,
        ))

    return objs, dais_top


def build_villain_thanos(models_dir, mobile_dir):
    """
    Build & dual-export THANOS (The Mad Titan, `villain_thanos`):
      - Imposing, regal, monumentally proportioned Mad Titan (`scale=1.18, bulk=1.24, musculature=1.12,
        smooth_iters=18, decimate_ratio=0.42`) in rich lavender-violet Titan skin (`#8b5cf6` / `#7c3aed`)
      - Vibrant Royal Cobalt (`#1d4ed8`, `metallic=0.52, roughness=0.30, coat=0.42`) & Radiant Titan
        Gold (`#f59e0b`, `metallic=0.64, roughness=0.22, coat=0.48`) Warlord Armor
      - Sleek contoured muscular armored thighs, curved golden knee poleyns, anatomically tapered
        royal-cobalt & gold shin greaves (`add_fitted_bone_collar`), and contoured armored Titan sabatons!
      - 6 sleek curved royal-cobalt & gold armored tassets/faulds flaring cleanly clear of his thighs
        via `enforce_body_clearance` + smooth curved golden pauldrons & snug chestplate harness
      - Proportional gleaming golden Infinity Gauntlet with sculpted armored fingers & all 6 vivid
        glowing Infinity Stones + sleek restrained translucent violet-gold cosmic energy halo ring!
    """
    clear_scene()
    all_objs = []

    s = 1.18
    b = 1.24
    pose = {
        "pelvis_offset": (0.0, 0.0, -0.02),
        "pelvis_rot": (2, -2, -8),
        "spine_rot": (-4, 2, 6),
        "chest_rot": (-4, 1, 6),
        "neck_rot": (5, 0, -2),
        "head_rot": (5, 1, -4),
        # Grounded regal Mad Titan warlord stance well inside r <= 0.345 plinth!
        "hip_L": (-14, 4, 5),
        "knee_L": 16,
        "ankle_L": (-4, -2, 0),
        "hip_R": (6, -4, -5),
        "knee_R": 10,
        "ankle_R": (-16, 2, 0),
        # Right fist clenched heavily at side
        "shoulder_R": (6, -16, -6),
        "elbow_R": 24,
        "elbow_twist_R": 10,
        # Left arm raised powerfully forward/upward showcasing the 6-Stone Infinity Gauntlet toward viewer!
        "shoulder_L": (-68, 22, -26),
        "elbow_L": 82,
        "elbow_twist_L": -12,
        "wrist_L": (-26, 0, -10),
    }
    skel = HeroSkeleton(scale=s, bulk=b, pose=pose)

    # Calibrated Regal PBR Materials (metallic <= 0.68 so Three.js directional + hemisphere lighting gleams!)
    m_body = make_pbr_mat(
        "ThanosTitanBody", "#8b5cf6", metallic=0.14, roughness=0.36, coat=0.26,
        use_vertex_color=True, mobile_mat_type=0,
    )
    m_titan_skin = make_pbr_mat(
        "ThanosTitanSkin", "#8b5cf6", metallic=0.04, roughness=0.38, coat=0.20,
        use_vertex_color=True, mobile_mat_type=0,
    )
    m_gold = make_pbr_mat(
        "ThanosTitanGoldArmor", "#f59e0b", metallic=0.64, roughness=0.22, coat=0.48, coat_roughness=0.14,
        mobile_mat_type=1,
    )
    m_gold_trim = make_pbr_mat(
        "ThanosTitanGoldTrim", "#d97706", metallic=0.60, roughness=0.26, coat=0.40,
        mobile_mat_type=1,
    )
    m_gauntlet_gold = make_pbr_mat(
        "InfinityGauntletGold", "#fbbf24", metallic=0.66, roughness=0.20, coat=0.52, coat_roughness=0.12,
        mobile_mat_type=1,
    )
    m_gauntlet_trim = make_pbr_mat(
        "InfinityGauntletTrimGold", "#d97706", metallic=0.62, roughness=0.24, coat=0.42,
        mobile_mat_type=1,
    )
    m_cobalt_armor = make_pbr_mat(
        "ThanosRoyalCobaltArmor", "#1d4ed8", metallic=0.52, roughness=0.30, coat=0.42,
        mobile_mat_type=1,
    )
    m_obsidian = make_pbr_mat(
        "ThanosCosmicObsidian", "#27223d", metallic=0.14, roughness=0.54, coat=0.20,
        use_vertex_color=True, mobile_mat_type=0,
    )
    m_eye_glow = make_pbr_mat(
        "ThanosCosmicEyesMat", "#e0f2fe", metallic=0.0, roughness=0.08, coat=0.75,
        emission_hex="#7dd3fc", emission_strength=3.6, mobile_mat_type=3,
    )
    m_crack_glow = make_pbr_mat(
        "ThanosPlinthCrackGlow", "#d8b4fe", metallic=0.0, roughness=0.14,
        emission_hex="#a855f7", emission_strength=2.4, mobile_mat_type=3,
    )

    # ALL 6 VIVID GLOWING EMISSIVE INFINITY STONE MATERIALS (rich saturated jewel glow without whiteout!)
    stone_mats = {
        "power_purple": make_pbr_mat(
            "InfinityStone_Power", "#d8b4fe", metallic=0.0, roughness=0.08, coat=0.80,
            emission_hex="#a855f7", emission_strength=3.8, mobile_mat_type=3,
        ),
        "space_blue": make_pbr_mat(
            "InfinityStone_Space", "#7dd3fc", metallic=0.0, roughness=0.08, coat=0.80,
            emission_hex="#0ea5e9", emission_strength=3.8, mobile_mat_type=3,
        ),
        "reality_red": make_pbr_mat(
            "InfinityStone_Reality", "#fca5a5", metallic=0.0, roughness=0.08, coat=0.80,
            emission_hex="#ef4444", emission_strength=3.8, mobile_mat_type=3,
        ),
        "soul_orange": make_pbr_mat(
            "InfinityStone_Soul", "#fdba74", metallic=0.0, roughness=0.08, coat=0.80,
            emission_hex="#f97316", emission_strength=3.8, mobile_mat_type=3,
        ),
        "time_green": make_pbr_mat(
            "InfinityStone_Time", "#86efac", metallic=0.0, roughness=0.08, coat=0.80,
            emission_hex="#22c55e", emission_strength=3.8, mobile_mat_type=3,
        ),
        "mind_yellow": make_pbr_mat(
            "InfinityStone_Mind", "#fef08a", metallic=0.0, roughness=0.08, coat=0.80,
            emission_hex="#facc15", emission_strength=4.0, mobile_mat_type=3,
        ),
    }

    # Sleek Restrained Translucent Violet-Gold Cosmic Halo Materials (NO whiteout!)
    m_aura_violet = make_pbr_mat(
        "ThanosCosmicAuraViolet", "#a855f7", metallic=0.0, roughness=0.14, coat=0.45,
        emission_hex="#9333ea", emission_strength=1.35, alpha=0.48, mobile_mat_type=4,
    )
    m_aura_gold = make_pbr_mat(
        "ThanosCosmicAuraGold", "#fbbf24", metallic=0.0, roughness=0.14, coat=0.45,
        emission_hex="#f59e0b", emission_strength=1.25, alpha=0.46, mobile_mat_type=4,
    )

    # 1) Seamless Monumental Regal Voxel-Remeshed Mad Titan Statue
    body_obj = build_anatomical_statue(
        "ThanosBody",
        skel,
        cfg={
            "musculature": 1.12,
            "lean": 1.04,
            "include_head": True,
            "include_boots": True,
            "voxel_size": 0.0062 * s,
            "smooth_iters": 18,
            "decimate_ratio": 0.42,
            "hands": {"L": "fist", "R": "fist"},
        },
        mat=m_body,
    )
    all_objs.append(body_obj)

    # Tuck left forearm (above elbow cuff) & left hand vertices cleanly inside the sleek proportional
    # Infinity Gauntlet so zero purple skin can ever poke out between the golden armor plates or fingers!
    farm_L = skel.b("farm_L")
    hand_L = skel.b("hand_L")
    palm_anchor = hand_L.point(0.34, 0.0, 0.0)
    for v in body_obj.data.vertices:
        bname, bt, _ = skel.closest_bone(v.co)
        if bname == "hand_L":
            v.co = palm_anchor.lerp(v.co, 0.40)
        elif bname == "farm_L" and bt > 0.16:
            axis_pt = farm_L.start.lerp(farm_L.end, max(0.0, min(1.0, bt)))
            shrink = 0.86 - 0.14 * max(0.0, min(1.0, (bt - 0.16) / 0.84))
            v.co = axis_pt.lerp(v.co, shrink)
    body_obj.data.update()

    # 2) Regal Cavity-Wash Vertex Paint: Rich Lavender-Violet Titan Skin + Vibrant Royal Cobalt Undersuit!
    c_skin = hex_to_srgb("#8b5cf6")
    c_skin_deep = hex_to_srgb("#6d28d9")
    c_skin_hi = hex_to_srgb("#a78bfa")
    c_cobalt = hex_to_srgb("#1d4ed8")
    c_cobalt_deep = hex_to_srgb("#1e3a8a")
    c_cobalt_hi = hex_to_srgb("#3b82f6")
    c_gold_v = hex_to_srgb("#f59e0b")
    c_sole = hex_to_srgb("#1e293b")
    c_eye_sock = hex_to_srgb("#4c1d95")

    chest_b = skel.b("chest")
    head_b = skel.b("head")

    def paint_thanos(wpos, wnorm):
        bname, bt, _ = skel.closest_bone(wpos)
        up_t = max(0.0, min(1.0, wnorm.z * 0.5 + 0.5))

        if bname == "head":
            th, rxh, fyh = head_b.world_to_local(wpos)
            if th > 0.64 or fyh < -0.006 * s:
                return c_gold_v
            if fyh > 0.040 * s and 0.42 < th < 0.52 and 0.012 * s < abs(rxh) < 0.042 * s:
                return c_eye_sock
            if th < 0.24 and fyh > 0.042 * s and abs(rxh) < 0.042 * s:
                u_c = rxh / (0.052 * s)
                groove = 0.5 - 0.5 * math.cos(u_c * math.pi * 5.0)
                return lerp_rgb(c_skin, c_skin_deep, 0.62 * groove)
            return lerp_rgb(c_skin, c_skin_hi, up_t * 0.22)

        if bname == "neck":
            return lerp_rgb(c_skin, c_skin_hi, up_t * 0.22) if bt > 0.28 else c_gold_v

        if bname in ("chest", "abdomen", "pelvis"):
            t_c, _rx_c, _ = chest_b.world_to_local(wpos)
            if bname == "chest" and t_c > 0.80:
                return c_gold_v
            return lerp_rgb(c_cobalt_deep, c_cobalt_hi, 0.35 + 0.45 * up_t)

        if bname.startswith("uarm"):
            _tc, rx_c, _ = chest_b.world_to_local(wpos)
            if abs(rx_c) < 0.195 * b * s and bt < 0.20:
                return c_cobalt
            return lerp_rgb(c_skin, c_skin_hi, up_t * 0.26)

        if bname in ("farm_L", "hand_L"):
            return c_gold_v if (bname == "hand_L" or bt > 0.12) else lerp_rgb(c_skin, c_skin_hi, up_t * 0.22)

        if bname == "farm_R":
            return c_gold_v if bt > 0.46 else lerp_rgb(c_skin, c_skin_hi, up_t * 0.24)

        if bname == "hand_R":
            return lerp_rgb(c_skin, c_skin_deep, 0.14 if bt > 0.65 else 0.0)

        if bname.startswith("thigh"):
            return lerp_rgb(c_cobalt, c_cobalt_hi, up_t * 0.34)

        if bname.startswith("shin"):
            return lerp_rgb(c_cobalt, c_cobalt_hi, up_t * 0.30)

        if bname.startswith("foot"):
            return c_sole if wnorm.z < -0.45 else c_gold_v

        return c_cobalt

    paint_statue_vertex_colors(body_obj, paint_thanos, cavity_strength=0.38)

    # 3) Chiseled Ribbed-Chin Face, Glowing Cosmic Eyes & Sleek Fitted Golden Warlord Helmet!
    all_objs.extend(_build_thanos_head_and_helmet(
        head_b, body_obj, s, m_titan_skin, m_gold, m_cobalt_armor, m_eye_glow,
    ))

    # 4) Vibrant Royal-Cobalt & Radiant-Gold Warlord Armor (Curved Tassets, Pauldrons, Contoured Greaves & Sabatons!)
    all_objs.extend(_build_thanos_armor(
        skel, body_obj, s, b, m_gold, m_gold_trim, m_cobalt_armor,
    ))

    # 5) Proportional Gleaming Golden INFINITY GAUNTLET with ALL 6 Vivid Glowing Infinity Stones!
    gauntlet_objs, gauntlet_center, arm_axis = _build_infinity_gauntlet(
        skel, s, b, m_gauntlet_gold, m_gauntlet_trim, stone_mats,
    )
    all_objs.extend(gauntlet_objs)

    # 6) Shattered Cosmic Obsidian & Gold Temple Ruin Plinth (Z = 0.0, footprint radius <= 0.345!)
    plinth_objs, _dais_top = _build_thanos_cosmic_plinth(
        skel.b("foot_L"), skel.b("foot_R"), s, m_obsidian, m_gold, m_crack_glow,
    )
    all_objs.extend(plinth_objs)

    # 7) Sleek Restrained Translucent Violet-Gold Cosmic Energy Halo Ring around Raised Gauntlet!
    all_objs.extend(_build_thanos_cosmic_halo(
        gauntlet_center, arm_axis, s, m_aura_violet, m_aura_gold,
    ))

    bpy.context.view_layer.update()
    ground_scene_objects(all_objs, target_min_z=0.0)
    export_hero_dual("villain_thanos", all_objs, models_dir, mobile_dir, mobile_target_tris=2250)
