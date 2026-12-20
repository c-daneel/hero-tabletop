"""
HERO-TABLETOP — Cosmic Titan & Aerial Goblin Supervillain Miniature Sculptors (Blender 5.2.1)

Museum-grade WizKids Hero-Tabletop collectible sculptors built on `sculpt_core.py`:
  1. `build_villain_goblin(models_dir, mobile_dir)` -> exports `villain_goblin` (mobile_target_tris=3500)
  2. `build_villain_thanos(models_dir, mobile_dir)` -> exports `villain_thanos` (mobile_target_tris=3600)

Coordinate convention: Blender Z-up, character faces -Y, Right is +X, Left is -X,
base plinth/exhaust bottom rests cleanly at Z = 0.0 within the Hero-Tabletop TopPlinth footprint.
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
# Shared Precision Sculpting & BMesh Utility Helpers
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


def _finalize_bmesh(name, bm, mat, parent=None, smooth=True, solidify=0.0, bevel=0.0, subsurf=0):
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


def _bm_add_billow_lobe(bm, center, radii, seed=1.0, flat_bottom_z=None, max_radius_xy=None, subdiv=2):
    """Organic billowing exhaust/smoke lobe with clean flat bottom & radial Hero-Tabletop base clamp."""
    ret = bmesh.ops.create_icosphere(bm, subdivisions=subdiv, radius=1.0)
    c = Vector(center)
    rx, ry, rz = radii
    for v in ret["verts"]:
        co = v.co
        n = (
            math.sin(co.x * 4.9 + seed * 1.7) * math.cos(co.y * 4.5 - seed) * 0.14
            + math.sin(co.z * 5.4 + co.x * 3.3 + seed) * 0.09
        )
        f = 1.0 + n
        p = Vector((c.x + co.x * rx * f, c.y + co.y * ry * f, c.z + co.z * rz * f))
        if flat_bottom_z is not None and p.z < flat_bottom_z:
            p.z = flat_bottom_z
        if max_radius_xy is not None:
            r_xy = math.hypot(p.x, p.y)
            if r_xy > max_radius_xy:
                sc = max_radius_xy / r_xy
                p.x *= sc
                p.y *= sc
        v.co = p


def _paint_solid_cavity(obj, base_hex, cavity_strength=0.55, rim_hex=None):
    """Apply WizKids Hero-Tabletop crevice-wash vertex shading to a cloth, skin, or stone sculpt."""
    base_rgb = hex_to_srgb(base_hex)
    rim_rgb = hex_to_srgb(rim_hex) if rim_hex else None

    def _fn(wpos, wnorm):
        if rim_rgb is not None:
            up_f = max(0.0, min(1.0, wnorm.z * 0.5 + 0.5))
            return lerp_rgb(base_rgb, rim_rgb, up_f * 0.44)
        return base_rgb

    paint_statue_vertex_colors(obj, _fn, cavity_strength=cavity_strength)


def _add_bone_collar_cuff(bm, bone, t_bot, t_top, r_bot_x, r_bot_y, r_top_x, r_top_y, segs=14, v_front_lift=0.0):
    """Append a contoured flared medieval/superhero cuff around a BoneFrame."""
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
            front_v = (max(0.0, sa) ** 2.0) * v_front_lift * lift_s
            ring.append(bm.verts.new(bone.point(t + front_v, ca * rx, sa * ry)))
        rings.append(ring)
    _bm_add_quad_grid(bm, rings, closed_u=True)


def _add_curved_armor_shell(name, center, basis, rx_r, ry_r, rz_r, arc_span, mat, u_segs=9, v_segs=6, thickness=0.014, rib_count=0, rib_amp=0.0):
    """Curved beveled metallic armor plate shell with optional sculpted horizontal armor ribs."""
    bm = bmesh.new()
    grid = []
    for iv in range(v_segs):
        v = (iv / float(v_segs - 1)) * 2.0 - 1.0  # -1..+1
        rib_bump = rib_amp * (0.5 + 0.5 * math.cos(v * math.pi * rib_count)) if rib_count > 0 else 0.0
        row = []
        for iu in range(u_segs):
            u = ((iu / float(u_segs - 1)) - 0.5) * arc_span
            dome = math.cos(v * 0.62)
            px = math.sin(u) * (rx_r + rib_bump) * dome
            py = -math.cos(u) * (ry_r + rib_bump) * dome
            pz = math.sin(v * 0.84) * rz_r
            row.append(bm.verts.new(center + basis @ Vector((px, py, pz))))
        grid.append(row)
    _bm_add_quad_grid(bm, grid, closed_u=False)
    return _finalize_bmesh(name, bm, mat, smooth=True, solidify=thickness)


# ===========================================================================
# 1. VILLAIN GREEN GOBLIN — CACKLING AERIAL SWOOP ON BAT-WINGED GLIDER
# ===========================================================================

def _build_goblin_head_and_hood(head, neck, s, m_skin, m_purple_cloth, m_eye_yellow, m_maw_dark, m_teeth):
    """
    Sculpt Green Goblin's unmistakable maniacal cackling head & wind-swept hood:
      - Long razor-pointed emerald Goblin ears piercing cleanly out the sides of his hood
      - Wicked steeply arched eyebrows, hooked Goblin nose, gaunt cheeks & sharp chin
      - Glowing demonic yellow slanted almond eyes (`mobile_mat_type=3`)
      - Wide ear-to-ear toothy maniacal grin with 10 sculpted ivory-white teeth
      - Sculpted drooping pointed royal-purple stocking-hood sweeping dynamically back in the wind!
    """
    objs = []

    # A) Pointed Goblin Ears + Wicked Arched Brows + Hooked Nose + Gaunt Chin (cavity-washed emerald green)
    bm_feat = bmesh.new()

    # 1. Twin Long Swept Pointed Goblin Ears jutting fiercely out & up from temples!
    for sign in (-1.0, 1.0):
        # 5 cross-section stations from skull root -> flared pinna -> sharp elfin goblin ear tip
        ear_stations = [
            # (t_c, rx_c, fy_c, h_r, th_r)
            (0.45, 0.058, -0.002, 0.025, 0.011),
            (0.50, 0.088, -0.012, 0.022, 0.009),
            (0.57, 0.118, -0.024, 0.015, 0.007),
            (0.65, 0.144, -0.036, 0.008, 0.004),
        ]
        ear_rings = []
        for tc, rxc, fyc, hr, thr in ear_stations:
            ring = []
            for k in range(6):
                a = 2.0 * math.pi * k / 6.0
                # Slightly cupped forward ear ridge
                dt = math.sin(a) * hr / 0.16
                dfy = math.cos(a) * thr
                ring.append(bm_feat.verts.new(head.point(tc + dt, sign * rxc * s, (fyc + dfy) * s)))
            ear_rings.append(ring)
        _bm_add_quad_grid(bm_feat, ear_rings, closed_u=True)
        # Razor pointed ear tip apex
        tip_v = bm_feat.verts.new(head.point(0.71, sign * 0.162 * s, -0.044 * s))
        last_r = ear_rings[-1]
        for k in range(6):
            nk = (k + 1) % 6
            bm_feat.faces.new((last_r[k], last_r[nk], tip_v))
        bm_feat.faces.new(list(reversed(ear_rings[0])))

        # Wicked steeply arched comic Goblin eyebrow ridges plunging down at nose bridge
        brow_pts = [
            head.point(0.515, sign * 0.008 * s, 0.075 * s),
            head.point(0.585, sign * 0.030 * s, 0.076 * s),
            head.point(0.625, sign * 0.052 * s, 0.058 * s),
        ]
        _bm_add_swept_tube(bm_feat, brow_pts, [0.0085 * s, 0.0095 * s, 0.0065 * s], segs=6, cap_ends=True)

        # Gaunt sinister protruding cheekbones flanking his grinning mouth
        ret_ck = bmesh.ops.create_uvsphere(bm_feat, u_segments=8, v_segments=6, radius=1.0)
        ck_xf = (
            Matrix.Translation(head.point(0.36, sign * 0.046 * s, 0.054 * s))
            @ (head.basis @ rot_deg(0, 0, sign * 24)).to_4x4()
            @ Matrix.Diagonal((0.022 * s, 0.022 * s, 0.015 * s, 1.0))
        )
        bmesh.ops.transform(bm_feat, matrix=ck_xf, verts=ret_ck["verts"])

    # Hooked pointed Goblin nose curving fiercely downward!
    nose_pts = [
        head.point(0.51, 0.0, 0.070 * s),
        head.point(0.42, 0.0, 0.094 * s),
        head.point(0.35, 0.0, 0.104 * s),
        head.point(0.31, 0.0, 0.092 * s),
    ]
    _bm_add_swept_tube(bm_feat, nose_pts, [0.012 * s, 0.0115 * s, 0.0082 * s, 0.0038 * s], segs=6, cap_ends=True)

    # Sharp wickedly jutting pointed Goblin chin below the wide cackling grin
    chin_pts = [
        head.point(0.11, 0.0, 0.054 * s),
        head.point(0.03, 0.0, 0.076 * s),
        head.point(-0.02, 0.0, 0.086 * s),
    ]
    _bm_add_swept_tube(bm_feat, chin_pts, [0.024 * s, 0.018 * s, 0.009 * s], segs=7, cap_ends=True)

    feat_obj = _finalize_bmesh("GoblinFaceFeatures", bm_feat, m_skin, smooth=True)
    _paint_solid_cavity(feat_obj, "#25a343", cavity_strength=0.60, rim_hex="#46cc5d")
    objs.append(feat_obj)

    # B) Glowing Yellow Demonic Eyes (`mobile_mat_type=3`) angled fiercely under his arched brows!
    bm_eyes = bmesh.new()
    for sign in (-1.0, 1.0):
        # Sharp triangular/almond demonic lens sweeping up toward outer temple
        e_pts = [
            head.point(0.470, sign * 0.012 * s, 0.073 * s),
            head.point(0.505, sign * 0.028 * s, 0.073 * s),
            head.point(0.555, sign * 0.047 * s, 0.060 * s),
        ]
        _bm_add_swept_tube(bm_eyes, e_pts, [0.0042 * s, 0.0105 * s, 0.0036 * s], segs=6, cap_ends=True)
    objs.append(_finalize_bmesh("GoblinDemonicEyes", bm_eyes, m_eye_yellow, smooth=True))

    # C) Wide Maniacal Dark Grinning Maw Cavity + 10 Gleaming Ivory-White Grinning Teeth!
    bm_maw = bmesh.new()
    maw_pts = []
    maw_rads = []
    for k in range(9):
        u = (k / 8.0) * 2.0 - 1.0  # -1..+1 wide ear-to-ear crescent grin!
        ang = u * math.radians(66)
        # Curving high up at the cheek corners into a classic manic Goblin laugh
        t_m = 0.175 + 0.125 * (u * u)
        rx_m = math.sin(ang) * 0.056 * s
        fy_m = math.cos(ang) * 0.074 * s + 0.006 * s
        maw_pts.append(head.point(t_m, rx_m, fy_m))
        maw_rads.append((0.020 * (1.0 - 0.55 * (u * u))) * s)
    _bm_add_swept_tube(bm_maw, maw_pts, maw_rads, segs=6, cap_ends=True)
    objs.append(_finalize_bmesh("GoblinGrinCavity", bm_maw, m_maw_dark, smooth=True))

    bm_teeth = bmesh.new()
    # 6 Upper jagged grinning fangs/teeth
    for ti, ang_d in enumerate([-46, -28, -10, 10, 28, 46]):
        u = ang_d / 66.0
        ang = math.radians(ang_d)
        ca, sa = math.cos(ang), math.sin(ang)
        t_top = 0.245 + 0.105 * (u * u)
        rx_t = sa * 0.057 * s
        fy_t = ca * 0.080 * s + 0.007 * s
        flen = 0.022 if abs(ang_d) in (28, 46) else 0.018
        p0 = head.point(t_top, rx_t, fy_t)
        p1 = head.point(t_top - flen / 0.16, rx_t * 0.96, fy_t + 0.003 * s)
        _bm_add_swept_tube(bm_teeth, [p0, p1], [0.0056 * s, 0.0018 * s], segs=5, cap_ends=True)

    # 4 Lower gleaming grinning teeth rising from lower jaw
    for ti, ang_d in enumerate([-32, -11, 11, 32]):
        u = ang_d / 66.0
        ang = math.radians(ang_d)
        ca, sa = math.cos(ang), math.sin(ang)
        t_bot = 0.112 + 0.105 * (u * u)
        rx_t = sa * 0.054 * s
        fy_t = ca * 0.080 * s + 0.007 * s
        p0 = head.point(t_bot, rx_t, fy_t)
        p1 = head.point(t_bot + 0.017 / 0.16, rx_t * 0.96, fy_t + 0.002 * s)
        _bm_add_swept_tube(bm_teeth, [p0, p1], [0.0052 * s, 0.0018 * s], segs=5, cap_ends=True)
    objs.append(_finalize_bmesh("GoblinGrinTeeth", bm_teeth, m_teeth, smooth=True))

    # D) Sculpted Drooping Pointed Royal-Purple Stocking-Hood Sweeping Dynamically Back in the Wind!
    bm_hood = bmesh.new()
    u_segs = 18
    # Loft from snug forehead/temple hairline back around cranium (clearing ears!) into long wind-swept pointed tail!
    hood_rings_def = [
        # (t_center, t_half, rx_rad, fy_top, fy_side, fy_bot, x_wind, fold_amp)
        (0.68, 0.34, 0.068,  0.072,  0.022, -0.022,  0.000, 0.004),  # Front hairline brow rim (ears pop clean out below!)
        (0.68, 0.37, 0.078,  0.044, -0.012, -0.056, -0.006, 0.008),  # Crown cowl wrapping skull sides
        (0.66, 0.35, 0.076, -0.018, -0.062, -0.088, -0.016, 0.010),  # Rear skull with pleated folds
        (0.64, 0.29, 0.064, -0.095, -0.118, -0.128, -0.032, 0.011),  # Gathering into dynamic stocking cone
        (0.56, 0.21, 0.048, -0.172, -0.184, -0.188, -0.052, 0.009),  # Wind-swept mid-tail curving back-left
        (0.42, 0.14, 0.034, -0.252, -0.258, -0.262, -0.074, 0.006),  # Drooping tapered stocking body
        (0.28, 0.08, 0.021, -0.324, -0.328, -0.330, -0.090, 0.003),  # Whipped slender drooping tail
        (0.24, 0.04, 0.010, -0.382, -0.385, -0.386, -0.096, 0.001),  # Curled upturned wind-flicked stocking tip!
    ]
    hood_grid = []
    for ri, (tc, th, rxr, fyt, fys, fyb, xw, famp) in enumerate(hood_rings_def):
        ring = []
        for iu in range(u_segs):
            a = 2.0 * math.pi * iu / u_segs  # 0=top crown, pi=bottom nape
            ca, sa = math.cos(a), math.sin(a)
            # Subtle peaked brow dip at front center & organic fabric folds along stocking tail
            brow_v = -0.055 * (max(0.0, ca) ** 3.0) if ri == 0 else 0.0
            fold = math.sin(a * 4.0 + ri * 1.15) * famp
            t_val = tc + ca * (th + fold * 1.4) + brow_v
            rx_val = sa * (rxr + fold) * s + xw * s
            if ca >= 0.0:
                fy_val = (fys * (1.0 - ca) + fyt * ca) * s
            else:
                fy_val = (fys * (1.0 + ca) + fyb * (-ca)) * s
            ring.append(bm_hood.verts.new(head.point(t_val, rx_val, fy_val)))
        hood_grid.append(ring)

    _bm_add_quad_grid(bm_hood, hood_grid, closed_u=True)
    # Close pointed wind-flicked stocking tip cleanly
    hood_tip_v = bm_hood.verts.new(head.point(0.27, -0.100 * s, -0.415 * s))
    last_ring = hood_grid[-1]
    for iu in range(u_segs):
        niu = (iu + 1) % u_segs
        bm_hood.faces.new((last_ring[iu], last_ring[niu], hood_tip_v))

    hood_obj = _finalize_bmesh(
        "GoblinPointedHood", bm_hood, m_purple_cloth, smooth=True, solidify=0.011 * s, subsurf=1,
    )
    _paint_solid_cavity(hood_obj, "#6e1fb3", cavity_strength=0.62, rim_hex="#9338e0")
    objs.append(hood_obj)

    return objs


def _build_goblin_costume_props(skel, s, b, m_purple_cloth, m_leather, m_brass, m_pumpkin_orange):
    """
    Sculpt Green Goblin's classic comic-book cloth & leather costume overlays:
      - Royal-purple belted jagged-hem pleated medieval tunic skirt flaring over crouching emerald thighs
      - Scalloped purple shoulder collar/mantle framing his neck
      - Flared turned-down purple pirate boot cuffs + upturned pointed medieval Goblin boot toes!
      - Flared pointed purple glove gauntlet cuffs
      - Waist belt with metallic brass buckle
      - Brown diagonal leather Bomb-Satchel bandolier strap + chunky buckled hip pouch!
    """
    objs = []
    chest = skel.b("chest")
    abd = skel.b("abdomen")
    pelv = skel.b("pelvis")
    neck = skel.b("neck")

    # 1) Sculpted Pleated Jagged-Hem Royal Purple Tunic Skirt flaring dynamically over crouching thighs!
    bm_tunic = bmesh.new()
    u_segs = 22
    rows = 7
    skirt_grid = []
    for r in range(rows):
        v = r / float(rows - 1)  # 0=waist belt, 1=jagged medieval tunic hem
        row = []
        for iu in range(u_segs):
            a = 2.0 * math.pi * iu / u_segs  # 0=front (+fy), pi=back (-fy)
            ca, sa = math.cos(a), math.sin(a)
            # 6 sharp comic medieval tunic points around the bottom hem!
            point_hem = 0.036 * s * (v ** 1.4) * (0.5 + 0.5 * math.cos(a * 6.0))
            pleat = math.sin(a * 5.0 + v * 1.2) * 0.012 * s * (0.2 + 0.8 * v)
            # Flare outward & backward slightly in the glider slipstream so thighs clear cleanly!
            rx_rad = (0.128 + 0.088 * (v ** 1.15)) * b * s + pleat
            fy_rad = (0.102 + 0.072 * (v ** 1.15)) * s + pleat
            wind_bk = -0.055 * s * (v ** 1.5)
            # Lift subtly over raised crouching front thighs
            thigh_clear = 0.025 * s * v * max(0.0, ca)
            rx = sa * rx_rad
            fy = ca * fy_rad + wind_bk + thigh_clear
            uz = 0.030 * s - (0.215 * s * v + point_hem)
            row.append(bm_tunic.verts.new(pelv.point(0.55, rx, fy, uz)))
        skirt_grid.append(row)
    _bm_add_quad_grid(bm_tunic, skirt_grid, closed_u=True)

    # Scalloped royal-purple collar mantle around neck & clavicles
    m_segs = 18
    m_rows = [
        (neck,  0.48, 0.074 * b, 0.070, 0.004),
        (chest, 0.94, 0.145 * b, 0.105, 0.008),
        (chest, 0.80, 0.185 * b, 0.118, 0.012),
    ]
    m_grid = []
    for ri, (mb, tc, rxr, fyr, fa) in enumerate(m_rows):
        row = []
        for iu in range(m_segs):
            a = 2.0 * math.pi * iu / m_segs
            scallop = -0.045 * (0.5 + 0.5 * math.cos(a * 6.0)) * (ri / 2.0) if mb is chest else 0.0
            p = mb.point(tc + scallop, math.sin(a) * rxr * s, math.cos(a) * fyr * s)
            row.append(bm_tunic.verts.new(p))
        m_grid.append(row)
    _bm_add_quad_grid(bm_tunic, m_grid, closed_u=True)

    # 2) Flared Turned-Down Purple Pirate Boot Cuffs + Flared Glove Gauntlet Cuffs!
    for side in ("L", "R"):
        sh = skel.b(f"shin_{side}")
        # Iconic wide turned-down pirate boot bucket cuff with V-split front peak
        _add_bone_collar_cuff(
            bm_tunic, sh, 0.24, 0.44,
            0.068 * b * s, 0.072 * s,
            0.052 * b * s, 0.056 * s,
            segs=14, v_front_lift=-0.12,
        )
        # Flared purple glove gauntlet cuff at mid-forearm
        fa = skel.b(f"farm_{side}")
        _add_bone_collar_cuff(
            bm_tunic, fa, 0.34, 0.56,
            0.058 * b * s, 0.056 * s,
            0.042 * b * s, 0.040 * s,
            segs=12, v_front_lift=-0.08,
        )

    tunic_obj = _finalize_bmesh(
        "GoblinPurpleTunicAndCuffs", bm_tunic, m_purple_cloth, smooth=True, solidify=0.011 * s, subsurf=1,
    )
    _paint_solid_cavity(tunic_obj, "#6e1fb3", cavity_strength=0.60, rim_hex="#9238df")
    objs.append(tunic_obj)

    # 3) Pointed Upturned Pirate/Goblin Boot Toes (L & R)!
    bm_toes = bmesh.new()
    for side in ("L", "R"):
        ft = skel.b(f"foot_{side}")
        # Curving sharply forward & wickedly upward from boot front!
        toe_pts = [
            ft.point(0.74, 0.0, 0.004 * s),
            ft.point(1.06, 0.0, 0.016 * s) + ft.basis @ Vector((0.0, -0.018 * s, 0.008 * s)),
            ft.point(1.32, 0.0, 0.016 * s) + ft.basis @ Vector((0.0, -0.042 * s, 0.032 * s)),
            ft.point(1.48, 0.0, 0.014 * s) + ft.basis @ Vector((0.0, -0.050 * s, 0.056 * s)),
        ]
        _bm_add_swept_tube(bm_toes, toe_pts, [0.034 * s, 0.025 * s, 0.014 * s, 0.004 * s], segs=8, cap_ends=True)
    toes_obj = _finalize_bmesh("GoblinPointedBootToes", bm_toes, m_purple_cloth, smooth=True)
    _paint_solid_cavity(toes_obj, "#6319a3", cavity_strength=0.55, rim_hex="#882fd1")
    objs.append(toes_obj)

    # 4) Brown Leather Waist Belt + Diagonal Bomb-Satchel Bandolier Strap + Chunky Hip Pouch!
    bm_strap = bmesh.new()
    # Waist belt wrapping abdomen base
    _add_bone_collar_cuff(
        bm_strap, abd, -0.04, 0.22,
        0.130 * b * s, 0.105 * s,
        0.126 * b * s, 0.102 * s,
        segs=16, v_front_lift=-0.04,
    )
    # Diagonal bandolier strap sweeping from LEFT shoulder across chest to RIGHT hip pouch & back!
    strap_pts = [
        chest.point(0.92, -0.105 * b * s,  0.048 * s),
        chest.point(0.72, -0.048 * b * s,  0.118 * s),
        chest.point(0.45,  0.024 * b * s,  0.126 * s),
        abd.point(0.62,    0.095 * b * s,  0.110 * s),
        pelv.point(0.50,   0.155 * b * s,  0.018 * s),   # Right hip satchel anchor!
        abd.point(0.48,    0.112 * b * s, -0.088 * s),
        chest.point(0.36,  0.036 * b * s, -0.112 * s),
        chest.point(0.68, -0.046 * b * s, -0.116 * s),
        chest.point(0.94, -0.102 * b * s, -0.040 * s),
    ]
    _bm_add_swept_tube(bm_strap, strap_pts, 0.016 * s, segs=6, closed=True)
    strap_obj = _finalize_bmesh("GoblinLeatherBeltAndStrap", bm_strap, m_leather, smooth=True, solidify=0.008 * s)
    objs.append(strap_obj)

    # Brass waist belt buckle
    objs.append(add_faceted_box(
        "GoblinBeltBuckle", abd.point(0.08, 0.0, 0.110 * s),
        (0.056 * s, 0.022 * s, 0.048 * s), abd.basis, m_brass, bevel=0.005 * s, smooth=False,
    ))
    # Brass chest bandolier clasp buckle
    objs.append(add_faceted_box(
        "GoblinStrapBuckle", chest.point(0.58, -0.012 * b * s, 0.130 * s),
        (0.032 * s, 0.016 * s, 0.036 * s), chest.basis @ rot_deg(0, 0, 38), m_brass, bevel=0.003 * s, smooth=False,
    ))

    # Chunky Sculpted Brown Leather Pumpkin-Bomb Satchel Pouch hanging at his right hip!
    pouch_center = pelv.point(0.32, 0.190 * b * s, -0.005 * s)
    pouch_rot = pelv.basis @ rot_deg(12.0, -14.0, -8.0)
    objs.append(add_faceted_box(
        "GoblinBombSatchelBody", pouch_center,
        (0.082 * s, 0.138 * s, 0.132 * s), pouch_rot, m_leather, bevel=0.016 * s, smooth=True,
    ))
    # Folded leather satchel flap + metallic brass latch clasp
    flap_pos = pouch_center + pouch_rot @ Vector((0.016 * s, 0.0, 0.044 * s))
    objs.append(add_faceted_box(
        "GoblinBombSatchelFlap", flap_pos,
        (0.072 * s, 0.144 * s, 0.052 * s), pouch_rot @ rot_deg(0.0, 16.0, 0.0), m_leather, bevel=0.010 * s, smooth=True,
    ))
    clasp_pos = pouch_center + pouch_rot @ Vector((0.046 * s, 0.0, 0.008 * s))
    objs.append(add_faceted_box(
        "GoblinBombSatchelClasp", clasp_pos,
        (0.014 * s, 0.028 * s, 0.032 * s), pouch_rot, m_brass, bevel=0.003 * s, smooth=False,
    ))
    # Mini spare glowing orange pumpkin bomb peeking cheekily from inside the satchel flap!
    bm_spare = bmesh.new()
    ret_sp = bmesh.ops.create_icosphere(bm_spare, subdivisions=1, radius=0.030 * s)
    spare_pos = pouch_center + pouch_rot @ Vector((0.010 * s, -0.036 * s, 0.056 * s))
    bmesh.ops.transform(bm_spare, matrix=Matrix.Translation(spare_pos), verts=ret_sp["verts"])
    objs.append(_finalize_bmesh("GoblinSparePumpkin", bm_spare, m_pumpkin_orange, smooth=True))

    return objs


def _build_goblin_glider(skel, s, m_gunmetal, m_purple_steel, m_chrome, m_thruster_glow):
    """
    Build the iconic Bat-Winged Metallic Goblin Glider directly beneath Goblin's crouching boots:
      - Swept jagged scalloped 3D airfoil bat-wing blades (wide ~0.76m wingspan)
      - Central beveled armored spine & menacing bat-prow cowling with amber sensor eyes
      - Front twin serrated silver-steel nose spikes jutting boldly forward
      - Sculpted metallic foot stirrups clamping cleanly over BOTH purple pirate boots
      - Twin glowing amber rear thruster nozzles + ventral hover-jet exhaust ring!
    Returns (objs, exhaust_anchors) where exhaust_anchors gives exact thruster nozzle origins & dirs.
    """
    objs = []
    foot_L = skel.b("foot_L")
    foot_R = skel.b("foot_R")

    # Compute exact glider plane anchored cleanly underneath BOTH crouching boots!
    sole_L = foot_L.point(0.46, 0.0, 0.0) - Vector((0.0, 0.0, 0.030 * s))
    sole_R = foot_R.point(0.46, 0.0, 0.0) - Vector((0.0, 0.0, 0.030 * s))
    center = (sole_L + sole_R) * 0.5 - Vector((0.0, 0.0, 0.016))

    # Build orthonormal glider basis: X = wing span (L->R), Y = rear (+Y), Z = deck normal (+Z)
    g_right = (sole_R - sole_L)
    g_right.y *= 0.35  # Keep glider aimed mostly forward (-Y) with wicked dynamic crab-bank!
    g_right.normalize()
    fwd_hint = Vector((0.04, -1.0, -0.10)).normalized()  # Slight predatory nose-down swoop!
    g_up = g_right.cross(-fwd_hint).normalized()
    if g_up.z < 0.0:
        g_up = -g_up
    g_back = g_up.cross(g_right).normalized()  # +Y back of glider; -g_back is forward!
    g_basis = Matrix((g_right, g_back, g_up)).transposed()

    def _g_pt(x, y, z):
        """Point in glider local space (x=right, y=rear/+Y, z=up/+Z)."""
        return center + g_basis @ Vector((x, y, z))

    # 1) Central Sculpted Metallic Armored Glider Fuselage Spine & Menacing Bat-Prow
    objs.append(add_faceted_box(
        "GliderFuselageCore", _g_pt(0.0, 0.01, -0.012),
        (0.155, 0.340, 0.056), g_basis, m_gunmetal, bevel=0.012, smooth=False,
    ))
    # Tapered angular nose prow cowl
    objs.append(add_faceted_box(
        "GliderNoseCowl", _g_pt(0.0, -0.165, -0.004),
        (0.118, 0.120, 0.046), g_basis @ rot_deg(12.0, 0.0, 0.0), m_purple_steel, bevel=0.010, smooth=False,
    ))
    # Menacing glowing amber prow sensor slits on the glider's bat-head front!
    for sign in (-1.0, 1.0):
        objs.append(add_faceted_box(
            f"GliderHeadlight_{'L' if sign < 0 else 'R'}",
            _g_pt(sign * 0.028, -0.222, 0.002),
            (0.024, 0.010, 0.011), g_basis @ rot_deg(8.0, 0.0, -sign * 18.0),
            m_thruster_glow, bevel=0.002, smooth=False,
        ))

    # 2) Swept Jagged Scalloped Bat-Wing Blades (Left & Right) — true solid beveled 3D airfoil wings!
    bm_wings = bmesh.new()
    for sign in (-1.0, 1.0):
        # 5 chordwise airfoil rib stations from fuselage root out to razor upturned bat-wingtip!
        # Each station: (x_out, y_lead, y_trail, z_mid, thick_z)
        wing_stations = [
            (0.068, -0.155,  0.145, -0.006, 0.024),  # Root fairing into fuselage
            (0.175, -0.135,  0.095,  0.004, 0.020),  # Boot deck scallop 1
            (0.270, -0.105,  0.155,  0.012, 0.016),  # Sharp scalloped bat-cusp peak 1!
            (0.345, -0.055,  0.082,  0.026, 0.012),  # Outer bat-wing scallop 2
            (0.425,  0.025,  0.135,  0.054, 0.007),  # Swept-back razor upturned bat wingtip!
        ]
        w_rings = []
        for x_o, yl, yt, zm, th in wing_stations:
            ym = yl * 0.62 + yt * 0.38  # Thickest airfoil camber near leading 38%
            ring = [
                bm_wings.verts.new(_g_pt(sign * x_o, yl, zm)),            # Sharp leading edge
                bm_wings.verts.new(_g_pt(sign * x_o, ym, zm + th)),       # Upper airfoil spine
                bm_wings.verts.new(_g_pt(sign * x_o, yt, zm - 0.002)),    # Sharp scalloped trailing edge
                bm_wings.verts.new(_g_pt(sign * x_o, ym, zm - th * 0.85)),  # Lower airfoil belly
            ]
            w_rings.append(ring)
        _bm_add_quad_grid(bm_wings, w_rings, closed_u=True)
        # Close root & razor wingtip cleanly
        bm_wings.faces.new(list(reversed(w_rings[0])))
        bm_wings.faces.new(w_rings[-1])

        # Raised sharp purple-steel bat-wing leading-edge spine & jagged rear bat-barb!
        spar_pts = [
            _g_pt(sign * 0.072, -0.145, 0.010),
            _g_pt(sign * 0.215, -0.112, 0.018),
            _g_pt(sign * 0.345, -0.050, 0.036),
            _g_pt(sign * 0.435,  0.032, 0.062),
        ]
        objs.append(add_tapered_curve_mesh(
            f"GliderWingRib_{'L' if sign < 0 else 'R'}",
            spar_pts, [0.014, 0.012, 0.009, 0.004], m_purple_steel, segs=6, cap_ends=True,
        ))
        # Secondary diagonal bat-membrane finger strut pointing back to scallop cusp!
        cusp_pts = [
            _g_pt(sign * 0.145, -0.095, 0.014),
            _g_pt(sign * 0.275,  0.165, 0.014),
        ]
        objs.append(add_tapered_curve_mesh(
            f"GliderBatCuspRib_{'L' if sign < 0 else 'R'}",
            cusp_pts, [0.010, 0.0035], m_chrome, segs=5, cap_ends=True,
        ))

    objs.append(_finalize_bmesh("GliderBatWings", bm_wings, m_gunmetal, smooth=False, bevel=0.003))

    # 3) Front Twin Serrated Silver-Steel Nose Spikes / Bat-Fangs jutting boldly forward!
    bm_spikes = bmesh.new()
    for sign in (-1.0, 1.0):
        # Sweeping wicked serrated fang blade jutting forward from nose
        sp_pts = [
            _g_pt(sign * 0.058, -0.140, 0.002),
            _g_pt(sign * 0.088, -0.235, 0.008),
            _g_pt(sign * 0.072, -0.325, 0.022),
        ]
        _bm_add_swept_tube(bm_spikes, sp_pts, [0.018, 0.013, 0.0028], segs=5, cap_ends=True)
        # 2 wicked serrated barb teeth along the outer edge of each nose fang!
        for bi, (by, bx_off) in enumerate([(-0.195, 0.022), (-0.255, 0.020)]):
            b0 = _g_pt(sign * 0.078, by, 0.006)
            b1 = _g_pt(sign * (0.078 + bx_off), by - 0.022, 0.010)
            _bm_add_swept_tube(bm_spikes, [b0, b1], [0.0075, 0.0018], segs=4, cap_ends=True)
    objs.append(_finalize_bmesh("GliderSerratedSpikes", bm_spikes, m_chrome, smooth=False))

    # 4) Sculpted Metallic Foot Stirrups & Deck Plates locking BOTH purple boots solidly onto the glider!
    bm_stir = bmesh.new()
    for side, sole_pt, ft_bone in [("L", sole_L, foot_L), ("R", sole_R, foot_R)]:
        # Armored traction deck pad directly beneath boot sole
        pad_pos = sole_pt - g_up * 0.004
        objs.append(add_faceted_box(
            f"GliderFootPad_{side}", pad_pos, (0.105, 0.165, 0.018),
            g_basis @ rot_deg(0.0, 0.0, 12.0 if side == "L" else -14.0),
            m_purple_steel, bevel=0.004, smooth=False,
        ))
        # Curved metallic stirrup arch clamping cleanly over the boot instep!
        ft_right = ft_bone.basis @ Vector((1.0, 0.0, 0.0))
        ft_up = ft_bone.basis @ Vector((0.0, 0.0, 1.0))
        arch_pts = []
        for k in range(9):
            a = (k / 8.0) * math.pi
            arch_pts.append(
                sole_pt
                + ft_right * (math.cos(a) * 0.056 * s)
                + ft_up * (math.sin(a) * 0.068 * s + 0.004)
            )
        _bm_add_swept_tube(bm_stir, arch_pts, 0.0085 * s, segs=6, cap_ends=True)
    objs.append(_finalize_bmesh("GliderFootStirrups", bm_stir, m_chrome, smooth=True))

    # 5) Twin Rear Jet Thruster Nozzles + Glowing Amber Cores + Ventral Lift-Jet Nozzle!
    thruster_anchors = []
    noz_basis = _basis_from_z(g_back, g_up)  # +Z points out the rear exhaust!
    for sign, tag in [(-1.0, "L"), (1.0, "R")]:
        noz_pos = _g_pt(sign * 0.068, 0.165, -0.014)
        objs.append(add_faceted_cylinder(
            f"GliderRearNozzle_{tag}", noz_pos, 0.036, 0.029, 0.072,
            noz_basis, m_gunmetal, segs=12, bevel=0.004, smooth=True,
        ))
        # Glowing incandescent amber rear thruster vent core!
        core_pos = noz_pos + g_back * 0.028
        objs.append(add_faceted_cylinder(
            f"GliderThrusterGlow_{tag}", core_pos, 0.025, 0.020, 0.022,
            noz_basis, m_thruster_glow, segs=10, bevel=0.002, smooth=True,
        ))
        thruster_anchors.append((core_pos, g_back))

    # Central ventral hover-jet housing underneath glider fuselage!
    ventral_pos = _g_pt(0.0, 0.01, -0.046)
    ventral_dir = (-g_up + g_back * 0.20).normalized()
    v_basis = _basis_from_z(ventral_dir, g_right)
    objs.append(add_faceted_cylinder(
        "GliderVentralJet", ventral_pos, 0.052, 0.040, 0.044,
        v_basis, m_gunmetal, segs=12, bevel=0.004, smooth=True,
    ))
    objs.append(add_faceted_cylinder(
        "GliderVentralCore", ventral_pos + ventral_dir * 0.018, 0.034, 0.026, 0.018,
        v_basis, m_thruster_glow, segs=10, bevel=0.002, smooth=True,
    ))

    return objs, thruster_anchors, (ventral_pos + ventral_dir * 0.016, ventral_dir)


def _build_pumpkin_bomb(hand_R, s, m_pumpkin_shell, m_stem_metal, m_bomb_glow, m_flame_trans):
    """
    Build Green Goblin's signature Glowing Flaming Pumpkin Bomb cradled high in his raised right hand:
      - 8-lobed sculpted ridged orange pumpkin sphere with hot glowing crevices
      - Metallic dark-green/steel top stem collar & ignition ring
      - Blazing carved jack-o'-lantern triangular eyes, nose & jagged grinning mouth (`mobile_mat_type=3`)
      - Swirling translucent fiery orange-yellow flame cap (`mobile_mat_type=4`) licking upward!
    """
    objs = []
    # Cradle bomb cleanly right inside his raised cupped right hand palm!
    bomb_center = hand_R.point(0.56, 0.0, 0.068 * s)
    bomb_r = 0.058 * s

    # 1) Sculpted 8-Lobed Ridged Pumpkin Bomb Sphere!
    bm_p = bmesh.new()
    u_segs = 24
    v_rings = 11
    grid = []
    for iv in range(1, v_rings):
        phi = (iv / float(v_rings)) * math.pi  # 0=top pole, pi=bottom pole
        sp = math.sin(phi)
        cp = math.cos(phi)
        row = []
        for iu in range(u_segs):
            th = (iu / float(u_segs)) * 2.0 * math.pi
            # 8 iconic pumpkin vertical lobes with crisp depressed ribs!
            rib = 1.0 + 0.13 * (abs(math.sin(th * 4.0)) ** 0.72) * sp
            x = math.cos(th) * bomb_r * sp * rib
            y = math.sin(th) * bomb_r * sp * rib
            z = cp * bomb_r * 0.90  # Subtle authentic squashed pumpkin silhouette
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
    # Vertex-paint fiery burnt-orange exterior with sizzling golden-amber glows inside the vertical ribs!
    c_orange = hex_to_srgb("#f25c05")
    c_deep = hex_to_srgb("#b82900")
    c_hot = hex_to_srgb("#ffb703")

    def paint_pumpkin(wpos, wnorm):
        rel = wpos - bomb_center
        ang = math.atan2(rel.y, rel.x)
        rib_val = abs(math.sin(ang * 4.0))
        if rib_val < 0.28:
            return c_hot  # Incandescent molten orange glowing inside pumpkin seams!
        up_t = max(0.0, min(1.0, (rel.z / bomb_r) * 0.5 + 0.5))
        return lerp_rgb(c_deep, c_orange, 0.35 + 0.65 * up_t)

    paint_statue_vertex_colors(pumpkin_obj, paint_pumpkin, cavity_strength=0.25)
    objs.append(pumpkin_obj)

    # 2) Metallic Green-Steel Stem Cap & Fuse Collar crowning the Pumpkin Bomb
    objs.append(add_faceted_cylinder(
        "GoblinPumpkinStemCollar", bomb_center + Vector((0.0, 0.0, bomb_r * 0.88)),
        0.022 * s, 0.015 * s, 0.018 * s, None, m_stem_metal, segs=8, bevel=0.002 * s, smooth=False,
    ))
    objs.append(add_faceted_cylinder(
        "GoblinPumpkinFuseTip", bomb_center + Vector((0.0, 0.0, bomb_r * 1.04)),
        0.008 * s, 0.005 * s, 0.022 * s, rot_deg(12.0, -10.0, 0.0), m_stem_metal, segs=6, bevel=0.001, smooth=True,
    ))

    # 3) Carved Blazing Glowing Jack-o'-Lantern Eyes, Nose & Jagged Grin (`mobile_mat_type=3`, facing -Y!)
    bm_carve = bmesh.new()
    # Twin sharp triangular jack-o'-lantern eyes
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

    # Jagged glowing carved grinning mouth curving across front of pumpkin bomb!
    grin_pts = [
        bomb_center + Vector((-0.036 * s, -bomb_r * 0.84, -0.004 * s)),
        bomb_center + Vector((-0.022 * s, -bomb_r * 0.98, -0.018 * s)),
        bomb_center + Vector((-0.008 * s, -bomb_r * 1.03, -0.011 * s)),
        bomb_center + Vector(( 0.008 * s, -bomb_r * 1.03, -0.020 * s)),
        bomb_center + Vector(( 0.022 * s, -bomb_r * 0.98, -0.011 * s)),
        bomb_center + Vector(( 0.036 * s, -bomb_r * 0.84, -0.003 * s)),
    ]
    _bm_add_swept_tube(bm_carve, grin_pts, [0.004 * s, 0.0075 * s, 0.008 * s, 0.008 * s, 0.0075 * s, 0.004 * s], segs=5, cap_ends=True)

    # Glowing inner crown halo right under the flames
    ret_core = bmesh.ops.create_icosphere(bm_carve, subdivisions=1, radius=0.022 * s)
    bmesh.ops.transform(bm_carve, matrix=Matrix.Translation(bomb_center + Vector((0.0, 0.0, bomb_r * 0.95))), verts=ret_core["verts"])
    objs.append(_finalize_bmesh("GoblinPumpkinGlowFace", bm_carve, m_bomb_glow, smooth=True))

    # 4) Wispy Translucent Fiery Orange-Yellow Flame Cap licking dramatically upward!
    bm_flames = bmesh.new()
    flame_defs = [
        # (ang_deg, rad_start, height, drift_x, drift_y, r0)
        (  0.0, 0.006, 0.135,  0.012,  0.028, 0.026),  # Tall central roaring flame tongue
        ( 65.0, 0.024, 0.105,  0.032,  0.036, 0.018),
        (145.0, 0.026, 0.095, -0.022,  0.044, 0.017),
        (225.0, 0.024, 0.098, -0.030,  0.022, 0.017),
        (305.0, 0.025, 0.110,  0.026,  0.014, 0.018),
    ]
    for ang_d, r_st, fh, dx, dy, r0 in flame_defs:
        ang = math.radians(ang_d)
        pts = []
        rads = []
        for k in range(6):
            f = k / 5.0
            swirl = ang + f * 1.4
            rc = r_st * (1.0 - 0.65 * f) + 0.010 * math.sin(f * math.pi)
            p = bomb_center + Vector((
                math.cos(swirl) * rc * s + dx * (f ** 1.3) * s,
                math.sin(swirl) * rc * s + dy * (f ** 1.3) * s,
                bomb_r * 0.72 + fh * f * s,
            ))
            pts.append(p)
            rads.append((r0 * (1.0 - 0.86 * (f ** 1.15))) * s)
        _bm_add_swept_tube(bm_flames, pts, rads, segs=6, cap_ends=True)
    objs.append(_finalize_bmesh("GoblinPumpkinFlames", bm_flames, m_flame_trans, smooth=True))

    return objs


def _build_goblin_exhaust_stand(thruster_anchors, ventral_anchor, m_exhaust_plume, m_thruster_glow):
    """
    Build Green Goblin's signature WizKids Hero-Tabletop translucent fiery orange-amber billowing
    jet exhaust smoke plume stand (`mobile_mat_type=4`, `alpha=0.60`), connecting the glider's
    thrusters cleanly down to Z = 0.0 with a strict footprint radius <= 0.34!
    """
    objs = []
    (pL, dirL), (pR, dirR) = thruster_anchors
    pV, dirV = ventral_anchor

    # 1) Incandescent Inner Fiery Jet Flame Cones blasting straight out of twin rear thrusters (`mobile_mat_type=3`)!
    bm_jets = bmesh.new()
    for p_noz, d_noz in [(pL, dirL), (pR, dirR), (pV, dirV)]:
        is_ventral = (p_noz is pV)
        j_len = 0.115 if is_ventral else 0.135
        r_start = 0.028 if is_ventral else 0.022
        j_pts = [
            p_noz,
            p_noz + d_noz * (j_len * 0.45),
            p_noz + d_noz * j_len + Vector((0.0, 0.0, -0.028)),
        ]
        _bm_add_swept_tube(bm_jets, j_pts, [r_start, r_start * 0.76, 0.004], segs=7, cap_ends=True)
    objs.append(_finalize_bmesh("GoblinThrusterFlames", bm_jets, m_thruster_glow, smooth=True))

    # 2) Sweeping Translucent Fiery Orange-Amber Billowing Jet Exhaust Smoke Stand (Z = 0.0, r <= 0.335!)
    bm_plume = bmesh.new()
    base_center = Vector((0.01, 0.03, 0.055))

    # Central thick billowing hover-lift smoke column dropping from ventral thruster directly into base cloud
    v_pts = _cubic_bezier(
        pV,
        pV + dirV * 0.14 + Vector((0.02, 0.06, -0.06)),
        Vector((0.03, 0.10, 0.16)),
        base_center + Vector((0.0, 0.01, 0.0)),
        steps=14,
    )
    v_rads = [0.044 + 0.056 * ((i / 14.0) ** 0.85) + 0.012 * math.sin(i * 1.25) for i in range(len(v_pts))]
    _bm_add_swept_tube(bm_plume, v_pts, v_rads, segs=10, cap_ends=True)

    # Twin sweeping rear jet contrails arcing dramatically back & curling down into the fiery base cloud!
    for p_noz, d_noz, side_x in [(pL, dirL, -0.10), (pR, dirR, 0.12)]:
        t_pts = _cubic_bezier(
            p_noz,
            p_noz + d_noz * 0.15 + Vector((side_x * 0.32, 0.06, -0.05)),
            Vector((side_x * 1.05, 0.20, 0.17)),
            base_center + Vector((side_x * 0.55, 0.05, 0.01)),
            steps=14,
        )
        t_rads = [0.026 + 0.046 * ((i / 14.0) ** 0.90) + 0.010 * math.sin(i * 1.15 + side_x * 6.0) for i in range(len(t_pts))]
        _bm_add_swept_tube(bm_plume, t_pts, t_rads, segs=8, cap_ends=True)

    # Dynamic swirling fiery smoke spiral coiling around the central exhaust column!
    sp_pts = []
    sp_rads = []
    for i, mp in enumerate(v_pts):
        f = i / float(len(v_pts) - 1)
        ang = f * math.pi * 3.2
        orb = 0.048 + 0.048 * f
        sp_pts.append(mp + Vector((math.cos(ang) * orb, math.sin(ang) * orb * 0.82, 0.012 * math.sin(ang))))
        sp_rads.append(0.014 + 0.022 * f)
    _bm_add_swept_tube(bm_plume, sp_pts, sp_rads, segs=6, cap_ends=True)

    # Sculpted Hero-Tabletop billowing orange-amber base cloud cluster resting flat at Z = 0.0 (footprint r <= 0.335!)
    cloud_lobes = [
        (( 0.00,  0.02, 0.072), (0.170, 0.165, 0.088), 1.4),
        ((-0.14,  0.05, 0.058), (0.135, 0.130, 0.074), 2.9),
        (( 0.15,  0.06, 0.062), (0.140, 0.135, 0.076), 4.3),
        (( 0.02, -0.12, 0.052), (0.145, 0.125, 0.066), 5.8),
        (( 0.01,  0.16, 0.066), (0.148, 0.135, 0.078), 7.1),
        ((-0.12, -0.10, 0.046), (0.115, 0.110, 0.058), 8.6),
        (( 0.13, -0.10, 0.048), (0.118, 0.112, 0.060), 10.2),
    ]
    for cc, cr, sd in cloud_lobes:
        _bm_add_billow_lobe(bm_plume, cc, cr, seed=sd, flat_bottom_z=0.0, max_radius_xy=0.335, subdiv=2)

    # Strict flat base & Hero-Tabletop TopPlinth footprint clamp on ALL plume vertices!
    for v in bm_plume.verts:
        if v.co.z < 0.0:
            v.co.z = 0.0
        if v.co.z < 0.18:
            r_xy = math.hypot(v.co.x, v.co.y)
            if r_xy > 0.335:
                sc = 0.335 / r_xy
                v.co.x *= sc
                v.co.y *= sc

    plume_obj = _finalize_bmesh("GoblinFieryExhaustStand", bm_plume, m_exhaust_plume, smooth=True)

    # Vertex-paint incandescent yellow-white jet throat -> blazing fiery orange -> smoky amber base cloud!
    c_white_hot = hex_to_srgb("#fff7c2")
    c_gold_fire = hex_to_srgb("#ffb703")
    c_blaze = hex_to_srgb("#fb5607")
    c_smoke_amber = hex_to_srgb("#c83e0b")

    def paint_exhaust(wpos, wnorm):
        d_noz = min((wpos - pL).length, (wpos - pR).length, (wpos - pV).length)
        if d_noz < 0.095:
            return lerp_rgb(c_white_hot, c_gold_fire, d_noz / 0.095)
        elif d_noz < 0.24:
            return lerp_rgb(c_gold_fire, c_blaze, (d_noz - 0.095) / 0.145)
        else:
            t_low = max(0.0, min(1.0, (0.26 - wpos.z) / 0.26))
            swirl = 0.5 + 0.5 * math.sin(wpos.x * 16.0 - wpos.y * 15.0 + wpos.z * 20.0)
            return lerp_rgb(c_blaze, c_smoke_amber, 0.28 + 0.56 * t_low * (0.4 + 0.6 * swirl))

    paint_statue_vertex_colors(plume_obj, paint_exhaust, cavity_strength=0.22)
    objs.append(plume_obj)
    return objs


def build_villain_goblin(models_dir, mobile_dir):
    """
    Build & dual-export WizKids Hero-Tabletop GREEN GOBLIN (`villain_goblin`):
      - Unmistakable cackling aerial swoop standing in a deep wide surfer crouch atop his
        bat-winged metallic Goblin Glider hovering ~0.48m above Z = 0.0!
      - Left arm extended wide for balance, right arm cocked high holding a glowing flaming
        carved orange Pumpkin Bomb ready to hurl!
      - Voxel-remeshed wiry 8-head build painted in emerald-green scaled armor arms/legs,
        royal purple belted tunic & pirate boots/gloves, brown diagonal leather bomb satchel,
        glowing yellow demonic eyes, wide toothy grin, sharp goblin ears & drooping purple hood!
      - Translucent fiery orange-amber billowing jet exhaust smoke plume stand (`alpha=0.60`,
        footprint radius <= 0.34) anchoring the glider cleanly at Z = 0.0!
    """
    clear_scene()
    all_objs = []

    s = 0.98
    b = 0.92
    pose = {
        "pelvis_offset": (0.0, 0.03, 0.36),
        "pelvis_rot": (14, -4, 10),
        "spine_rot": (24, 2, -8),
        "chest_rot": (20, 2, -8),
        "neck_rot": (-20, 0, 4),
        "head_rot": (-32, -3, 6),
        # Deep agile surfer crouch planted solidly on Goblin Glider deck (~0.48m above Z=0!)
        "hip_L": (-44, 14, -12),
        "knee_L": 74,
        "ankle_L": (-38, -6, 0),
        "hip_R": (-34, -14, 14),
        "knee_R": 68,
        "ankle_R": (-40, 6, 0),
        # Left arm flung wide for aerial balance; Right arm cocked HIGH holding flaming Pumpkin Bomb!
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

    # PBR Materials (Desktop Principled BSDF + Mobile WebGL2 material type hints)
    m_body = make_pbr_mat(
        "GoblinBodySuit", "#1e963d", metallic=0.14, roughness=0.36, coat=0.28,
        use_vertex_color=True, mobile_mat_type=0,
    )
    m_skin = make_pbr_mat(
        "GoblinEmeraldSkin", "#25a343", metallic=0.04, roughness=0.40, coat=0.22,
        use_vertex_color=True, mobile_mat_type=0,
    )
    m_purple_cloth = make_pbr_mat(
        "GoblinRoyalPurple", "#6e1fb3", metallic=0.04, roughness=0.52, coat=0.08, sheen=0.42,
        use_vertex_color=True, mobile_mat_type=0,
    )
    m_leather = make_pbr_mat(
        "GoblinSatchelLeather", "#6b3818", metallic=0.05, roughness=0.62, coat=0.12,
        mobile_mat_type=0,
    )
    m_brass = make_pbr_mat(
        "GoblinBrassBuckle", "#d99b26", metallic=0.88, roughness=0.24, coat=0.28,
        mobile_mat_type=1,
    )
    m_eye_yellow = make_pbr_mat(
        "GoblinDemonicYellowEyes", "#fff03b", metallic=0.0, roughness=0.10, coat=0.80,
        emission_hex="#ffd000", emission_strength=4.8, mobile_mat_type=3,
    )
    m_maw_dark = make_pbr_mat(
        "GoblinMawDark", "#1a0710", metallic=0.02, roughness=0.20, coat=0.75,
        mobile_mat_type=2,
    )
    m_teeth = make_pbr_mat(
        "GoblinGrinTeethMat", "#f8f4e3", metallic=0.02, roughness=0.22, coat=0.70,
        mobile_mat_type=2,
    )
    m_gunmetal = make_pbr_mat(
        "GliderGunmetalSteel", "#3a4354", metallic=0.90, roughness=0.24, coat=0.30,
        mobile_mat_type=1,
    )
    m_purple_steel = make_pbr_mat(
        "GliderPurpleSilverSteel", "#68558c", metallic=0.86, roughness=0.22, coat=0.38,
        mobile_mat_type=1,
    )
    m_chrome = make_pbr_mat(
        "GliderChromeBlade", "#b0bccf", metallic=0.95, roughness=0.15, coat=0.35,
        mobile_mat_type=1,
    )
    m_thruster_glow = make_pbr_mat(
        "GliderAmberThrusterGlow", "#ffb833", metallic=0.0, roughness=0.10, coat=0.65,
        emission_hex="#ff8800", emission_strength=5.6, mobile_mat_type=3,
    )
    m_pumpkin_shell = make_pbr_mat(
        "PumpkinBombShell", "#f25c05", metallic=0.18, roughness=0.24, coat=0.55,
        emission_hex="#ff4800", emission_strength=0.45,
        use_vertex_color=True, mobile_mat_type=2,
    )
    m_pumpkin_spare = make_pbr_mat(
        "PumpkinBombSpare", "#f25c05", metallic=0.12, roughness=0.28, coat=0.45,
        emission_hex="#ff6a00", emission_strength=1.2, mobile_mat_type=3,
    )
    m_stem_metal = make_pbr_mat(
        "PumpkinBombStem", "#1d4d2c", metallic=0.78, roughness=0.32, mobile_mat_type=1,
    )
    m_bomb_glow = make_pbr_mat(
        "PumpkinBombGlowCore", "#fff275", metallic=0.0, roughness=0.08, coat=0.75,
        emission_hex="#ffaa00", emission_strength=6.2, mobile_mat_type=3,
    )
    m_flame_trans = make_pbr_mat(
        "PumpkinBombFlamesMat", "#ff7700", metallic=0.0, roughness=0.16, coat=0.30,
        emission_hex="#ff6600", emission_strength=3.2, alpha=0.64, mobile_mat_type=4,
    )
    m_exhaust_plume = make_pbr_mat(
        "GoblinExhaustPlumeMat", "#ff8414", metallic=0.0, roughness=0.26, coat=0.24,
        emission_hex="#ff6200", emission_strength=1.15, alpha=0.60,
        use_vertex_color=True, mobile_mat_type=4,
    )

    # 1) Seamless Voxel-Remeshed Lean Wiry 8-Head Goblin Anatomy
    body_obj = build_anatomical_statue(
        "GoblinBody",
        skel,
        cfg={
            "musculature": 1.08,
            "lean": 0.88,
            "include_head": True,
            "include_boots": True,
            "voxel_size": 0.0068,
            "smooth_iters": 6,
            "decimate_ratio": 0.30,
            "hands": {"L": "claw", "R": "claw"},
        },
        mat=m_body,
    )
    all_objs.append(body_obj)

    # 2) Comic-Book Tampo Vertex Paint: Emerald-Green Scaled Mail Arms & Legs + Royal Purple Tunic/Gloves/Boots!
    c_emerald = hex_to_srgb("#1f963d")
    c_emerald_hi = hex_to_srgb("#3bc459")
    c_emerald_dark = hex_to_srgb("#105923")
    c_skin = hex_to_srgb("#27a846")
    c_socket = hex_to_srgb("#0d3316")
    c_maw = hex_to_srgb("#1c0710")
    c_purple = hex_to_srgb("#6e1fb3")
    c_purple_dark = hex_to_srgb("#4a127d")
    c_sole = hex_to_srgb("#22142e")
    c_leather = hex_to_srgb("#6b3818")

    chest_b = skel.b("chest")
    abd_b = skel.b("abdomen")
    head_b = skel.b("head")

    def _scale_mail_color(t_loc, rx_loc, fy_loc):
        """Procedural comic-book emerald fish-scale chainmail armor pattern."""
        ang = math.atan2(rx_loc, fy_loc)
        row_v = math.sin(t_loc * 38.0)
        col_v = math.cos(ang * 8.0 + (1.57 if row_v > 0 else 0.0))
        sc = 0.5 + 0.5 * (row_v * 0.55 + col_v * 0.45)
        if sc < 0.24:
            return c_emerald_dark
        return lerp_rgb(c_emerald, c_emerald_hi, (sc - 0.24) / 0.76 * 0.72)

    def paint_goblin(wpos, wnorm):
        bname, bt, _ = skel.closest_bone(wpos)
        if bname == "head":
            th, rxh, fyh = head_b.world_to_local(wpos)
            # Back/crown under purple stocking-hood painted purple so zero green peeks at hairline
            if th > 0.74 or fyh < -0.018 * s:
                return c_purple
            # Dark shadowed demonic eye sockets
            if fyh > 0.036 * s and 0.44 < th < 0.56 and 0.010 * s < abs(rxh) < 0.048 * s:
                return c_socket
            # Dark cavernous laughing mouth shadow
            if fyh > 0.036 * s and 0.12 < th < 0.30 and abs(rxh) < 0.048 * s:
                return c_maw
            return c_skin

        if bname == "neck":
            return c_skin if bt > 0.32 else c_purple_dark

        if bname in ("chest", "abdomen", "pelvis"):
            t_a, rx_a, fy_a = abd_b.world_to_local(wpos)
            if bname in ("abdomen", "pelvis") and -0.08 < t_a < 0.22:
                return c_leather
            fold = 0.5 + 0.5 * math.sin(rx_a * 36.0)
            return lerp_rgb(c_purple_dark, c_purple, 0.52 + 0.48 * fold)

        if bname.startswith("uarm"):
            t_c, rx_c, _ = chest_b.world_to_local(wpos)
            if abs(rx_c) < 0.165 * b * s and bt < 0.20:
                return c_purple
            ub = skel.b(bname)
            tu, rxu, fyu = ub.world_to_local(wpos)
            return _scale_mail_color(tu, rxu, fyu)

        if bname.startswith("farm"):
            if bt >= 0.40:
                return c_purple
            fb = skel.b(bname)
            tf, rxf, fyf = fb.world_to_local(wpos)
            return _scale_mail_color(tf, rxf, fyf)

        if bname.startswith("hand"):
            return c_purple

        if bname.startswith("thigh"):
            if bt < 0.12:
                return c_purple_dark
            thb = skel.b(bname)
            tt, rxt, fyt = thb.world_to_local(wpos)
            return _scale_mail_color(tt, rxt, fyt)

        if bname.startswith("shin"):
            if bt >= 0.30:
                return c_purple
            shb = skel.b(bname)
            ts, rxs, fys = shb.world_to_local(wpos)
            return _scale_mail_color(ts, rxs, fys)

        if bname.startswith("foot"):
            return c_sole if wnorm.z < -0.45 else c_purple

        return c_purple

    paint_statue_vertex_colors(body_obj, paint_goblin, cavity_strength=0.52)

    # 3) Iconic Sculpted Goblin Head (Pointed Ears, Demonic Yellow Eyes, Maniacal Toothy Grin & Drooping Purple Hood!)
    all_objs.extend(_build_goblin_head_and_hood(
        head_b, skel.b("neck"), s, m_skin, m_purple_cloth, m_eye_yellow, m_maw_dark, m_teeth,
    ))

    # 4) Pleated Purple Tunic Skirt, Pirate Boot Cuffs, Pointed Boot Toes & Diagonal Leather Bomb-Satchel!
    all_objs.extend(_build_goblin_costume_props(
        skel, s, b, m_purple_cloth, m_leather, m_brass, m_pumpkin_spare,
    ))

    # 5) Bat-Winged Metallic Goblin Glider Directly Beneath His Boots (~0.48m Hover Height!)
    glider_objs, thruster_anchors, ventral_anchor = _build_goblin_glider(
        skel, s, m_gunmetal, m_purple_steel, m_chrome, m_thruster_glow,
    )
    all_objs.extend(glider_objs)

    # 6) Glowing Flaming Carved Orange Pumpkin Bomb Cradled High in His Raised Right Hand!
    all_objs.extend(_build_pumpkin_bomb(
        skel.b("hand_R"), s, m_pumpkin_shell, m_stem_metal, m_bomb_glow, m_flame_trans,
    ))

    # 7) Translucent Fiery Orange-Amber Billowing Jet Exhaust Smoke Plume Stand (`alpha=0.60`, r <= 0.34, Z = 0.0!)
    all_objs.extend(_build_goblin_exhaust_stand(
        thruster_anchors, ventral_anchor, m_exhaust_plume, m_thruster_glow,
    ))

    bpy.context.view_layer.update()
    ground_scene_objects(all_objs, target_min_z=0.0)
    export_hero_dual("villain_goblin", all_objs, models_dir, mobile_dir, mobile_target_tris=3500)


# ===========================================================================
# 2. VILLAIN THANOS — COLOSSAL MAD TITAN WITH THE 6-STONE INFINITY GAUNTLET
# ===========================================================================

def _build_thanos_head_and_helmet(head, s, m_titan_skin, m_gold, m_navy_armor, m_eye_glow):
    """
    Sculpt Thanos's iconic heavy Mad Titan face & gleaming Golden Crested War-Helm:
      - Massive square protruding purple Titan jaw & iconic 5-furrow vertically ribbed chin!
      - Heavy overhanging scowling brow ridge & powerful grim Titan mouth/nose
      - Glowing pale-blue/white cosmic eyes (`mobile_mat_type=3`)
      - Metallic gold open-face Titan War-Helm (`mobile_mat_type=1`) with high central forehead
        crest fin, angled brow guard, cheek wing-guards & royal-navy temple inlays!
    """
    objs = []

    # A) Iconic Sculpted Purple Titan Ribbed Chin, Square Jaw & Heavy Scowling Brow (cavity-washed!)
    bm_face = bmesh.new()

    # 1. Massive Square Protruding Ribbed Titan Chin featuring 5 deep sculpted vertical chin furrows!
    n_u = 19  # High angular resolution so all 5 vertical chin grooves read razor-sharp!
    n_v = 7
    chin_grid = []
    for iv in range(n_v):
        v = iv / float(n_v - 1)  # 0=under-chin bottom -> 1=lower lip rim
        row = []
        for iu in range(n_u):
            u = (iu / float(n_u - 1)) * 2.0 - 1.0  # -1..+1 across square jaw
            ang = u * math.radians(72)
            # 5 unmistakable vertical Thanos chin furrows deepest across front chin center (|u| < 0.72)!
            furrow_env = max(0.0, 1.0 - (abs(u) / 0.74) ** 2.2) * math.sin(v * math.pi)
            furrow = -0.0068 * s * (0.5 - 0.5 * math.cos(u * math.pi * 5.0)) * furrow_env
            # Massive heavy square Mad Titan jaw taper
            jaw_bulge = 0.014 * s * math.sin(v * math.pi)
            t_val = -0.03 + 0.255 * v + 0.045 * (u * u) * (1.0 - v)
            rx = math.sin(ang) * (0.056 + 0.008 * v) * s
            fy = math.cos(ang) * (0.072 * s + jaw_bulge) + 0.012 * s + furrow
            row.append(bm_face.verts.new(head.point(t_val, rx, fy)))
        chin_grid.append(row)
    _bm_add_quad_grid(bm_face, chin_grid, closed_u=False)
    # Close underside of heavy Titan chin cleanly
    chin_bot_c = bm_face.verts.new(head.point(-0.02, 0.0, 0.028 * s))
    for iu in range(n_u - 1):
        bm_face.faces.new((chin_grid[0][iu + 1], chin_grid[0][iu], chin_bot_c))

    # 2. Heavy Scowling Overhanging Purple Titan Brow Ridge + Grim Lip Bar + Wide Nose
    brow_pts = [
        head.point(0.56, -0.054 * s, 0.054 * s),
        head.point(0.54, -0.026 * s, 0.078 * s),
        head.point(0.50,  0.000,     0.082 * s),
        head.point(0.54,  0.026 * s, 0.078 * s),
        head.point(0.56,  0.054 * s, 0.054 * s),
    ]
    _bm_add_swept_tube(bm_face, brow_pts, [0.010 * s, 0.014 * s, 0.013 * s, 0.014 * s, 0.010 * s], segs=6, cap_ends=True)

    # Grim clenched upper lip ridge
    lip_pts = [
        head.point(0.245, -0.034 * s, 0.068 * s),
        head.point(0.268,  0.000,     0.078 * s),
        head.point(0.245,  0.034 * s, 0.068 * s),
    ]
    _bm_add_swept_tube(bm_face, lip_pts, [0.008 * s, 0.011 * s, 0.008 * s], segs=6, cap_ends=True)

    # Broad stern Titan nose
    nose_pts = [
        head.point(0.51, 0.0, 0.074 * s),
        head.point(0.36, 0.0, 0.088 * s),
    ]
    _bm_add_swept_tube(bm_face, nose_pts, [0.013 * s, 0.016 * s], segs=6, cap_ends=True)

    face_obj = _finalize_bmesh("ThanosRibbedChinAndFace", bm_face, m_titan_skin, smooth=True, solidify=0.009 * s)
    # Paint deep violet crease shadows inside all 5 vertical chin furrows so they pop unmistakably!
    c_skin = hex_to_srgb("#7c4e9e")
    c_furrow = hex_to_srgb("#3e1e59")
    c_hi = hex_to_srgb("#986ab8")

    def paint_thanos_face(wpos, wnorm):
        th, rxh, fyh = head.world_to_local(wpos)
        if th < 0.24 and fyh > 0.048 * s and abs(rxh) < 0.044 * s:
            u_c = rxh / (0.056 * s)
            groove = 0.5 - 0.5 * math.cos(u_c * math.pi * 5.0)
            return lerp_rgb(c_skin, c_furrow, 0.72 * groove)
        return lerp_rgb(c_skin, c_hi, max(0.0, wnorm.z) * 0.28)

    paint_statue_vertex_colors(face_obj, paint_thanos_face, cavity_strength=0.66)
    objs.append(face_obj)

    # B) Glowing Pale-Blue/White Cosmic Titan Eyes (`mobile_mat_type=3`) recessed under heavy brow!
    bm_eyes = bmesh.new()
    for sign in (-1.0, 1.0):
        ec = head.point(0.465, sign * 0.026 * s, 0.073 * s)
        ret = bmesh.ops.create_uvsphere(bm_eyes, u_segments=8, v_segments=6, radius=1.0)
        er = head.basis @ rot_deg(4.0, sign * -12.0, sign * 18.0)
        xf = Matrix.Translation(ec) @ er.to_4x4() @ Matrix.Diagonal((0.0145 * s, 0.0068 * s, 0.0056 * s, 1.0))
        bmesh.ops.transform(bm_eyes, matrix=xf, verts=ret["verts"])
    objs.append(_finalize_bmesh("ThanosCosmicEyes", bm_eyes, m_eye_glow, smooth=True))

    # C) Gleaming Metallic Gold Crested Titan Helmet (`mobile_mat_type=1`)!
    bm_helm = bmesh.new()
    n_phi = 24
    n_vh = 8

    def _helm_rim_t(abs_phi):
        if abs_phi < 0.42:
            # Fierce metallic brow guard with central V-dip over nose bridge!
            u = abs_phi / 0.42
            return 0.525 + 0.115 * (u ** 0.90)
        elif abs_phi < 1.08:
            # Sweeping down past temples into heavy sculpted Titan cheek guards!
            u = (abs_phi - 0.42) / 0.66
            return 0.640 - 0.440 * (u * u * (3.0 - 2.0 * u))
        elif abs_phi < 1.55:
            # Jaw-side armor flange rising slightly behind ear hinge
            u = (abs_phi - 1.08) / 0.47
            return 0.200 + 0.080 * u
        else:
            # Flared golden war-helm nape guard wrapping back of skull
            u = (abs_phi - 1.55) / (math.pi - 1.55)
            return 0.280 - 0.100 * math.sin(u * math.pi * 0.5)

    def _helm_pt(phi, v):
        abs_phi = abs(phi)
        t_rim = _helm_rim_t(abs_phi)
        t_top = 1.075
        t = t_rim + (t_top - t_rim) * v
        crown_rad = math.sin(min(1.0, max(0.0, (1.0 - v) * 0.93 + 0.07)) * math.pi * 0.52)
        base_rx = 0.074 * s
        base_fy = 0.088 * s
        brow_out = 0.011 * s * math.exp(-((abs_phi / 0.38) ** 2)) * ((1.0 - v) ** 1.4)
        nape_out = 0.012 * s * max(0.0, (abs_phi - 1.75) / 1.39) * ((1.0 - v) ** 1.5)
        rx = math.sin(phi) * (base_rx + nape_out * 0.45) * crown_rad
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
    crown_v = bm_helm.verts.new(head.point(1.085, 0.0, -0.002 * s))
    for ip in range(n_phi):
        nip = (ip + 1) % n_phi
        bm_helm.faces.new((h_grid[-1][ip], h_grid[-1][nip], crown_v))

    # Forward-curving armored gold cheek-wings framing his ribbed chin cleanly!
    for sign in (-1.0, 1.0):
        ck_rows = [
            (0.46, 0.36, 0.074, 0.064, -0.006, 0.056),
            (0.32, 0.24, 0.072, 0.058,  0.006, 0.064),
            (0.18, 0.12, 0.064, 0.052,  0.022, 0.062),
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

    objs.append(_finalize_bmesh("ThanosGoldHelmetDome", bm_helm, m_gold, smooth=True, solidify=0.011 * s))

    # Iconic HIGH CENTRAL FOREHEAD CREST / FIN rising proudly over the golden war-helm!
    bm_crest = bmesh.new()
    # Closed solid beveled trapezoidal war-crest arch sweeping from brow peak up over crown!
    crest_stations = [
        # (t_base, fy_base, t_top, fy_top, half_w_base, half_w_top)
        (0.51,  0.092, 0.56,  0.106, 0.014, 0.008),  # Forehead brow V-spike!
        (0.68,  0.088, 0.80,  0.112, 0.016, 0.009),  # High proud front forehead crest peak!
        (0.92,  0.064, 1.12,  0.078, 0.016, 0.009),  # Towering apex crown crest!
        (1.06,  0.004, 1.24,  0.002, 0.015, 0.008),  # Sweeping royal mid-crown fin
        (0.96, -0.064, 1.10, -0.086, 0.013, 0.007),  # Rear taper
        (0.70, -0.092, 0.76, -0.110, 0.010, 0.005),  # Nape tail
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
    objs.append(_finalize_bmesh("ThanosHelmetCrestFin", bm_crest, m_gold, smooth=False, bevel=0.0025 * s))

    # Royal-navy recessed side temple helmet accent stripes & gold ear bosses
    for sign in (-1.0, 1.0):
        inlay_pts = [
            head.point(0.68, sign * 0.052 * s, 0.066 * s),
            head.point(0.84, sign * 0.066 * s, 0.018 * s),
            head.point(0.82, sign * 0.060 * s, -0.056 * s),
        ]
        objs.append(add_tapered_curve_mesh(
            f"ThanosHelmetBlueStripe_{'L' if sign < 0 else 'R'}",
            inlay_pts, [0.008 * s, 0.010 * s, 0.008 * s], m_navy_armor, segs=5, cap_ends=True,
        ))
        ear_pos = head.point(0.45, sign * 0.075 * s, -0.004 * s)
        ear_basis = _basis_from_z(head.basis @ Vector((sign, 0.0, 0.0)), head.basis @ Vector((0, 0, 1)))
        objs.append(add_faceted_cylinder(
            f"ThanosHelmetEarBoss_{'L' if sign < 0 else 'R'}",
            ear_pos, 0.022 * s, 0.018 * s, 0.014 * s, ear_basis, m_gold, segs=10, bevel=0.003 * s, smooth=True,
        ))

    return objs


def _build_thanos_armor(skel, s, b, m_gold, m_navy_armor):
    """
    Sculpt Thanos's unmistakable Classic Royal-Blue & Gleaming Gold Mad Titan Warlord Armor:
      - Wide flared golden ribbed shoulder pauldrons sweeping dramatically beyond his colossal deltoids
      - Broad golden ribbed chest harness & raised Titan armored collar yoke framing royal-blue pecs
      - Layered golden abdominal armor plates & heavy golden ribbed Titan war-belt with octagonal buckle
      - Articulated gold-trimmed royal-blue & gold tasset skirt armor plates hanging over navy thighs
      - Right forearm heavy gold armored bracer cuff (leaving massive purple right bicep & fist bare!)
      - Heavy gold-armored knee-high Titan boots (angular golden knee poleyns, ribbed shin greaves & boot caps!)
    """
    objs = []
    chest = skel.b("chest")
    abd = skel.b("abdomen")
    pelv = skel.b("pelvis")

    # 1) Broad Gleaming Gold Titan Collar Yoke & Sweeping Ribbed Chest Harness!
    bm_yoke = bmesh.new()
    # Thick flared high golden warlord neck-collar / chest yoke wrapping clavicles & traps
    y_segs = 22
    y_rows = [
        # (t_c, rx_mult, fy_mult, uz_off)
        (0.96, 0.125 * b, 0.105,  0.028),  # High gold gorget rim cradling neck
        (0.86, 0.215 * b, 0.138,  0.012),  # Sweeping across massive traps & upper chest
        (0.72, 0.242 * b, 0.148, -0.008),  # Broad flared chest harness shoulder flange!
    ]
    y_grid = []
    for ri, (tc, rxm, fym, uzo) in enumerate(y_rows):
        row = []
        for iu in range(y_segs):
            a = 2.0 * math.pi * iu / y_segs  # 0=front (+fy), pi=back (-fy)
            ca, sa = math.cos(a), math.sin(a)
            # Iconic Thanos deep front V-plunge chest harness over sternum & back V-plate!
            v_plunge = -0.26 * (max(0.0, ca) ** 1.8) * (ri / 2.0) - 0.14 * (max(0.0, -ca) ** 2.0) * (ri / 2.0)
            rib_bump = 0.008 * s * (0.5 + 0.5 * math.cos(a * 10.0)) if ri == 1 else 0.0
            rx = sa * (rxm * s + rib_bump)
            fy = ca * (fym * s + rib_bump)
            row.append(bm_yoke.verts.new(chest.point(tc + v_plunge, rx, fy, uzo * s)))
        y_grid.append(row)
    _bm_add_quad_grid(bm_yoke, y_grid, closed_u=True)
    objs.append(_finalize_bmesh("ThanosGoldChestHarness", bm_yoke, m_gold, smooth=True, solidify=0.015 * s))

    # Iconic Raised Golden Chest Ribs / Struts + Beveled Sternum Crest Plate!
    objs.append(add_faceted_box(
        "ThanosSternumCrest", chest.point(0.56, 0.0, 0.132 * s),
        (0.095 * b * s, 0.032 * s, 0.125 * s), chest.basis @ rot_deg(-6.0, 0.0, 0.0),
        m_gold, bevel=0.008 * s, smooth=False,
    ))
    for sign in (-1.0, 1.0):
        # Twin angled iconic golden comic-Thanos chest harness rib bars flanking sternum!
        for ri, (t0, t1, rx0, rx1, fy_b) in enumerate([
            (0.84, 0.44, 0.165, 0.045, 0.138),
            (0.68, 0.34, 0.172, 0.052, 0.132),
        ]):
            p0 = chest.point(t0, sign * rx0 * b * s, fy_b * s)
            p1 = chest.point(t1, sign * rx1 * b * s, (fy_b + 0.004) * s)
            objs.append(add_tapered_curve_mesh(
                f"ThanosChestRib_{'L' if sign < 0 else 'R'}_{ri}",
                [p0, p1], [0.016 * s, 0.013 * s], m_gold, segs=6, cap_ends=True,
            ))

    # 2) Wide Flared Gold Ribbed Shoulder Pauldrons (L & R) — unmistakable broad comic Titan silhouette!
    chest_up = chest.basis @ Vector((0.0, 0.0, 1.0))
    for side, sign in [("L", -1.0), ("R", 1.0)]:
        # Center curved ribbed golden pauldron inside shoulder joint so shell wraps snugly ~0.02m proud over deltoid!
        p_center = chest.point(0.84, sign * 0.176 * b * s, 0.004 * s)
        # Right-handed basis where shell's local -Y (dome apex) points outward/upward along out_dir!
        out_dir = (chest.basis @ Vector((sign * 0.92, -0.05, 0.38))).normalized()
        y_col = -out_dir
        x_col = y_col.cross(chest_up).normalized()
        z_col = x_col.cross(y_col).normalized()
        shell_basis = Matrix((x_col, y_col, z_col)).transposed()

        objs.append(_add_curved_armor_shell(
            f"ThanosGoldPauldron_{side}",
            p_center,
            shell_basis,
            0.130 * b * s, 0.126 * b * s, 0.102 * s,
            2.35, m_gold, u_segs=10, v_segs=7, thickness=0.015 * s,
            rib_count=4, rib_amp=0.009 * s,
        ))
        # Recessed royal-navy under-trim flange beneath the flared gold shoulder wing!
        objs.append(_add_curved_armor_shell(
            f"ThanosPauldronNavyTrim_{side}",
            p_center - out_dir * (0.012 * s) - chest_up * (0.024 * s),
            shell_basis,
            0.118 * b * s, 0.114 * b * s, 0.076 * s,
            2.15, m_navy_armor, u_segs=8, v_segs=5, thickness=0.010 * s,
        ))

    # 3) Golden Segmented Abdominal Armor Plates + Heavy Gold Ribbed Titan War-Belt + Buckle!
    bm_belt = bmesh.new()
    # 2 horizontal curved golden abdominal armor ribs above the belt
    for ab_t, ab_w in [(0.74, 0.132), (0.44, 0.126)]:
        ab_pts = []
        for k in range(9):
            u = (k / 8.0) * 2.0 - 1.0
            a = u * math.radians(78)
            ab_pts.append(abd.point(ab_t, math.sin(a) * ab_w * b * s, math.cos(a) * 0.118 * s))
        _bm_add_swept_tube(bm_belt, ab_pts, 0.0145 * s, segs=6, cap_ends=True)

    # Heavy thick ribbed golden Titan war-belt wrapping waist/pelvis
    _add_bone_collar_cuff(
        bm_belt, abd, -0.14, 0.24,
        0.144 * b * s, 0.118 * s,
        0.138 * b * s, 0.114 * s,
        segs=18, v_front_lift=-0.08,
    )
    objs.append(_finalize_bmesh("ThanosGoldAbsAndBelt", bm_belt, m_gold, smooth=True, solidify=0.014 * s))

    # Imposing Octagonal Metallic Gold War-Belt Buckle Plate with Navy Center Gem-Plate!
    objs.append(add_faceted_box(
        "ThanosBeltBuckleGold", abd.point(0.04, 0.0, 0.124 * s),
        (0.096 * b * s, 0.032 * s, 0.084 * s), abd.basis, m_gold, bevel=0.010 * s, smooth=False,
    ))
    objs.append(add_faceted_box(
        "ThanosBeltBuckleNavy", abd.point(0.04, 0.0, 0.136 * s),
        (0.052 * b * s, 0.014 * s, 0.044 * s), abd.basis, m_navy_armor, bevel=0.004 * s, smooth=False,
    ))

    # 4) Articulated Gold & Royal-Blue Tasset Skirt Armor Plates hanging powerfully over navy thighs!
    # Front central royal-blue war-tabard framed by gleaming golden armor trim
    tasset_specs = [
        # (tag, rx_off, fy_off, z_drop, size_xyz, rot_xyz, mat)
        ("FrontCenterNavy",  0.000,      0.128, -0.105, (0.128 * b, 0.022, 0.245), (-10.0,   0.0,   0.0), m_navy_armor),
        ("FrontCenterGold",  0.000,      0.134, -0.212, (0.144 * b, 0.016, 0.034), (-10.0,   0.0,   0.0), m_gold),
        ("FrontLGold",      -0.118 * b,  0.092, -0.105, (0.108 * b, 0.024, 0.220), (-12.0,  14.0, -34.0), m_gold),
        ("FrontRGold",       0.118 * b,  0.092, -0.105, (0.108 * b, 0.024, 0.220), ( -6.0, -14.0,  34.0), m_gold),
        ("SideLGold",       -0.156 * b, -0.012, -0.105, (0.026,     0.128, 0.215), (  0.0,  16.0,  -8.0), m_gold),
        ("SideRGold",        0.156 * b, -0.012, -0.105, (0.026,     0.128, 0.215), (  0.0, -16.0,   8.0), m_gold),
        ("RearNavy",         0.000,     -0.124, -0.108, (0.175 * b, 0.024, 0.255), ( 12.0,   0.0,   0.0), m_navy_armor),
        ("RearGoldRim",      0.000,     -0.132, -0.218, (0.190 * b, 0.018, 0.044), ( 12.0,   0.0,   0.0), m_gold),
    ]
    for tag, rxo, fyo, z_drop, sz, rdeg, tmat in tasset_specs:
        t_pos = pelv.point(0.32, rxo * s, fyo * s, z_drop * s)
        objs.append(add_faceted_box(
            f"ThanosTasset_{tag}", t_pos,
            (sz[0] * s, sz[1] * s, sz[2] * s),
            pelv.basis @ rot_deg(*rdeg), tmat, bevel=0.007 * s, smooth=False,
        ))

    # 5) Right Forearm Gleaming Gold Armored Bracer (leaving bare muscular purple bicep & right fist raw!)
    farm_R = skel.b("farm_R")
    r_bracer_basis = _basis_from_z(farm_R.vec, farm_R.basis @ Vector((0, -1, 0)))
    objs.append(add_faceted_cylinder(
        "ThanosRightGoldBracer", farm_R.point(0.64),
        0.060 * b * s, 0.046 * b * s, 0.135 * s,
        r_bracer_basis, m_gold, segs=12, bevel=0.005 * s, smooth=False,
    ))
    objs.append(add_faceted_cylinder(
        "ThanosRightBracerRim", farm_R.point(0.42),
        0.066 * b * s, 0.062 * b * s, 0.024 * s,
        r_bracer_basis, m_gold, segs=12, bevel=0.004 * s, smooth=False,
    ))

    # 6) Heavy Gold-Armored Knee-High Titan Boots (Angular Knee Poleyns + Ribbed Shin Greaves + Boot Armor!)
    for side, sign in [("L", -1.0), ("R", 1.0)]:
        th = skel.b(f"thigh_{side}")
        sh = skel.b(f"shin_{side}")
        ft = skel.b(f"foot_{side}")

        # Massive Angular Faceted Golden Knee Poleyn (Kneecap Shield!)
        knee_pos = th.end + sh.basis @ Vector((0.0, -0.056 * s, 0.018 * s))
        objs.append(add_faceted_box(
            f"ThanosGoldKneeGuard_{side}", knee_pos,
            (0.088 * b * s, 0.044 * s, 0.098 * s),
            sh.basis @ rot_deg(-10.0, 0.0, sign * 6.0), m_gold, bevel=0.010 * s, smooth=False,
        ))

        # Fluted Knee-High Gold Armored Shin Greave Shell
        g_basis = _basis_from_z(sh.vec, sh.basis @ Vector((0, -1, 0)))
        objs.append(add_faceted_cylinder(
            f"ThanosGoldShinGreave_{side}", sh.point(0.54),
            0.070 * b * s, 0.052 * b * s, 0.215 * s,
            g_basis, m_gold, segs=12, bevel=0.006 * s, smooth=False,
        ))
        # Raised horizontal golden greave cuff collar below knee
        objs.append(add_faceted_cylinder(
            f"ThanosGoldBootCuff_{side}", sh.point(0.24),
            0.076 * b * s, 0.072 * b * s, 0.032 * s,
            g_basis, m_gold, segs=12, bevel=0.004 * s, smooth=False,
        ))
        # Armored gold instep & sabaton toe plate over massive Titan boot!
        objs.append(add_faceted_box(
            f"ThanosGoldBootToe_{side}", ft.point(0.58, 0.0, 0.018 * s),
            (0.092 * b * s, 0.140 * s, 0.052 * s),
            ft.basis @ rot_deg(-6.0, 0.0, 0.0), m_gold, bevel=0.010 * s, smooth=False,
        ))

    return objs


def _build_infinity_gauntlet(skel, s, b, m_gauntlet_gold, m_gauntlet_trim, stone_mats):
    """
    Build the legendary INFINITY GAUNTLET on Thanos's raised left forearm & hand (`farm_L`, `hand_L`):
      - Fluted metallic gold articulated forearm gauntlet casing with raised armor ribs & elbow flare
      - Broad sculpted dorsal hand plate & armored palm casing cleanly encapsulating hand core
      - 4 individually articulated multi-segment golden fingers splayed & curling in cosmic triumph
      - Opposing articulated golden thumb angled prominently toward the front viewer
      - ALL 6 GLOWING EMISSIVE INFINITY STONES (`mobile_mat_type=3`) seated in raised golden bezels:
          1. Yellow (Mind)   — large central gem in center of back of hand!
          2. Purple (Power)  — index knuckle
          3. Blue (Space)    — middle knuckle
          4. Red (Reality)   — ring knuckle
          5. Orange (Soul)   — pinky knuckle
          6. Green (Time)    — prominently on the raised thumb!
    Returns (objs, gauntlet_center_w, wrist_w, elbow_w) for cosmic Power Stone aura swirling!
    """
    objs = []
    fa = skel.b("farm_L")
    ha = skel.b("hand_L")

    # 1) Sculpted Fluted Metallic Gold Infinity Gauntlet Forearm Casing!
    fa_basis = _basis_from_z(fa.vec, fa.basis @ Vector((0, 1, 0)))
    objs.append(add_faceted_cylinder(
        "InfinityGauntletForearm", fa.point(0.54),
        0.072 * b * s, 0.056 * b * s, 0.215 * s,
        fa_basis, m_gauntlet_gold, segs=14, bevel=0.006 * s, smooth=False,
    ))
    # Flared decorative elbow cuff collar + wrist articulation ring
    objs.append(add_faceted_cylinder(
        "InfinityGauntletElbowCollar", fa.point(0.14),
        0.078 * b * s, 0.070 * b * s, 0.036 * s,
        fa_basis, m_gauntlet_trim, segs=14, bevel=0.005 * s, smooth=False,
    ))
    objs.append(add_faceted_cylinder(
        "InfinityGauntletWristRing", fa.point(0.95),
        0.060 * b * s, 0.062 * b * s, 0.028 * s,
        fa_basis, m_gauntlet_trim, segs=14, bevel=0.004 * s, smooth=False,
    ))
    # 4 Longitudinal raised metallic gold gauntlet forearm flutes/ribs
    bm_ribs = bmesh.new()
    for ri in range(4):
        ang = ri * (math.pi * 0.5) + 0.4
        r0_x, r0_y = math.cos(ang) * 0.071 * b * s, math.sin(ang) * 0.071 * b * s
        r1_x, r1_y = math.cos(ang) * 0.056 * b * s, math.sin(ang) * 0.056 * b * s
        p0 = fa.point(0.16, r0_x, r0_y)
        p1 = fa.point(0.92, r1_x, r1_y)
        _bm_add_swept_tube(bm_ribs, [p0, p1], [0.009 * s, 0.007 * s], segs=5, cap_ends=True)
    objs.append(_finalize_bmesh("InfinityGauntletFlutes", bm_ribs, m_gauntlet_trim, smooth=False))

    # 2) Broad Articulated Metallic Gold Gauntlet Hand Housing (Dorsal Plate + Armored Palm!)
    # Note: In HeroSkeleton hand_L frame: +rx is thumb/inward (+X), -fy is DORSAL (facing camera -Y!), +fy is PALM!
    objs.append(add_faceted_box(
        "InfinityGauntletHandCore", ha.point(0.39, 0.0, 0.002 * s),
        (0.118 * b * s, 0.068 * s, 0.122 * s),
        ha.basis, m_gauntlet_gold, bevel=0.014 * s, smooth=False,
    ))
    # Proud sculpted dorsal knuckle bar across the back of the gauntlet!
    objs.append(add_faceted_box(
        "InfinityGauntletKnuckleBar", ha.point(0.75, 0.0, -0.027 * s),
        (0.128 * b * s, 0.032 * s, 0.034 * s),
        ha.basis @ rot_deg(-8.0, 0.0, 0.0), m_gauntlet_trim, bevel=0.006 * s, smooth=False,
    ))

    # 3) 4 Individually Articulated Splayed & Curling Metallic Gold Fingers (Index -> Pinky)!
    # Positioned from +rx (index) to -rx (pinky) directly behind their knuckle Infinity Stones!
    finger_specs = [
        # (tag, rx_base, splay_x, len_mult, curl_mult, rad_base)
        ("Index",   0.045,  0.018, 1.00, 0.84, 0.0148),
        ("Middle",  0.015,  0.005, 1.08, 0.96, 0.0154),
        ("Ring",   -0.015, -0.006, 1.02, 1.04, 0.0148),
        ("Pinky",  -0.044, -0.018, 0.86, 1.12, 0.0132),
    ]
    bm_fingers = bmesh.new()
    for tag, rxb, spl, lm, cm, rb in finger_specs:
        # 3 articulated phalanx joints curling gracefully in cosmic triumph!
        p0 = ha.point(0.78, rxb * b * s, 0.0)
        p1 = ha.point(0.78 + 0.34 * lm, (rxb + spl * 0.45) * b * s, 0.016 * cm * s)
        p2 = ha.point(0.78 + 0.62 * lm, (rxb + spl * 0.80) * b * s, 0.044 * cm * s)
        p3 = ha.point(0.78 + 0.82 * lm, (rxb + spl * 1.00) * b * s, 0.072 * cm * s)
        _bm_add_swept_tube(
            bm_fingers, [p0, p1, p2, p3],
            [rb * b * s, rb * 0.92 * b * s, rb * 0.80 * b * s, rb * 0.62 * b * s],
            segs=7, cap_ends=True,
        )
        # Raised metallic knuckle armor joint rings on each finger!
        for pj, rj in [(p1, rb * 0.96 * b * s), (p2, rb * 0.84 * b * s)]:
            ret_k = bmesh.ops.create_uvsphere(bm_fingers, u_segments=7, v_segments=5, radius=rj)
            bmesh.ops.transform(bm_fingers, matrix=Matrix.Translation(pj), verts=ret_k["verts"])

    # Opposing Articulated Golden Thumb sweeping inward-forward (+rx, slightly +fy) showcasing Time Stone!
    th_p0 = ha.point(0.24, 0.054 * b * s, 0.004 * s)
    th_p1 = ha.point(0.46, 0.084 * b * s, 0.018 * s)
    th_p2 = ha.point(0.68, 0.100 * b * s, 0.038 * s)
    th_p3 = ha.point(0.84, 0.098 * b * s, 0.062 * s)
    _bm_add_swept_tube(
        bm_fingers, [th_p0, th_p1, th_p2, th_p3],
        [0.019 * b * s, 0.017 * b * s, 0.0145 * b * s, 0.0115 * b * s],
        segs=7, cap_ends=True,
    )
    objs.append(_finalize_bmesh("InfinityGauntletFingers", bm_fingers, m_gauntlet_gold, smooth=False))

    # 4) ALL 6 GLOWING EMISSIVE INFINITY STONES (`mobile_mat_type=3`) IN RAISED METALLIC GOLD BEZELS!
    dorsal_n = (ha.basis @ Vector((0.0, 1.0, 0.0))).normalized()   # -fy = dorsal outward toward viewer!
    thumb_out = (ha.basis @ Vector((0.42, 0.90, 0.08))).normalized()  # angled proudly toward front-3/4 viewer!

    stone_defs = [
        # (name, pos_world, out_normal, bezel_r, gem_radii_xyz, mat_key)
        # 1. BRIGHT YELLOW MIND STONE — Prominent large oval gem in center of back of hand!
        (
            "MindStone_Yellow",
            ha.point(0.34, 0.0, -0.037 * s),
            dorsal_n,
            0.024 * s,
            (0.019 * s, 0.024 * s, 0.015 * s),
            "mind_yellow",
        ),
        # 2. PURPLE POWER STONE — Index finger knuckle!
        (
            "PowerStone_Purple",
            ha.point(0.76, 0.045 * b * s, -0.041 * s),
            dorsal_n,
            0.0165 * s,
            (0.0130 * s, 0.0160 * s, 0.0125 * s),
            "power_purple",
        ),
        # 3. BLUE SPACE STONE — Middle finger knuckle!
        (
            "SpaceStone_Blue",
            ha.point(0.79, 0.015 * b * s, -0.042 * s),
            dorsal_n,
            0.0165 * s,
            (0.0130 * s, 0.0160 * s, 0.0125 * s),
            "space_blue",
        ),
        # 4. RED REALITY STONE — Ring finger knuckle!
        (
            "RealityStone_Red",
            ha.point(0.78, -0.015 * b * s, -0.042 * s),
            dorsal_n,
            0.0165 * s,
            (0.0130 * s, 0.0160 * s, 0.0125 * s),
            "reality_red",
        ),
        # 5. ORANGE SOUL STONE — Pinky finger knuckle!
        (
            "SoulStone_Orange",
            ha.point(0.74, -0.044 * b * s, -0.040 * s),
            dorsal_n,
            0.0160 * s,
            (0.0125 * s, 0.0155 * s, 0.0120 * s),
            "soul_orange",
        ),
        # 6. GREEN TIME STONE — Prominently mounted on the raised golden thumb!
        (
            "TimeStone_Green",
            ha.point(0.47, 0.092 * b * s, 0.002 * s),
            thumb_out,
            0.019 * s,
            (0.0145 * s, 0.0185 * s, 0.0140 * s),
            "time_green",
        ),
    ]

    for sname, spos, snorm, bez_r, g_rad, mkey in stone_defs:
        s_basis = _basis_from_z(snorm, ha.vec)
        # Raised chamfered octagonal gold bezel socket framing each Infinity Stone!
        objs.append(add_faceted_cylinder(
            f"Bezel_{sname}", spos, bez_r, bez_r * 0.86, 0.014 * s,
            s_basis, m_gauntlet_trim, segs=8, bevel=0.002 * s, smooth=False,
        ))
        # Faceted blazing glowing Infinity Stone proud inside the bezel!
        bm_gem = bmesh.new()
        ret_g = bmesh.ops.create_icosphere(bm_gem, subdivisions=1, radius=1.0)
        gem_center = spos + snorm * (0.0095 * s)
        xf_g = (
            Matrix.Translation(gem_center)
            @ s_basis.to_4x4()
            @ Matrix.Diagonal((g_rad[0], g_rad[1], g_rad[2], 1.0))
        )
        bmesh.ops.transform(bm_gem, matrix=xf_g, verts=ret_g["verts"])
        objs.append(_finalize_bmesh(f"Infinity_{sname}", bm_gem, stone_mats[mkey], smooth=False))

    gauntlet_center = ha.point(0.45, 0.0, 0.0)
    return objs, gauntlet_center, fa.end, fa.start


def _build_thanos_cosmic_plinth(foot_L, foot_R, s, m_obsidian, m_gold, m_crack_glow):
    """
    Sculpt Thanos's Shattered Cosmic Obsidian & Gold Temple Ruin Plinth:
      - Flat-bottomed octagonal dark obsidian foundation slab with strict footprint radius <= 0.345!
      - Stepped fractured obsidian flagstones directly supporting BOTH colossal Titan boots
      - Gleaming metallic gold temple floor trim inlays & broken gilded obsidian temple column chunk
      - Glowing cosmic violet hairline energy fissures radiating between the shattered stones!
    """
    objs = []
    sole_L = foot_L.point(0.50, 0.0, 0.0) - Vector((0.0, 0.0, 0.032 * s))
    sole_R = foot_R.point(0.50, 0.0, 0.0) - Vector((0.0, 0.0, 0.032 * s))
    z_floor = min(sole_L.z, sole_R.z) - 0.105
    dais_top = min(sole_L.z, sole_R.z) + 0.008
    plinth_h = dais_top - z_floor

    # 1) Main Stepped Octagonal Cosmic Obsidian Foundation Plinth (radius = 0.342 <= 0.35!)
    base_plinth = add_faceted_cylinder(
        "ThanosObsidianBase",
        Vector((0.0, 0.0, z_floor + plinth_h * 0.45)),
        0.342, 0.318, plinth_h * 0.90,
        rot_deg(0.0, 0.0, 22.5), m_obsidian, segs=8, bevel=0.012, smooth=False,
    )
    objs.append(base_plinth)

    # Gleaming Metallic Gold Temple Trim Ring inlay framing the obsidian plinth edge!
    gold_ring = add_faceted_cylinder(
        "ThanosPlinthGoldTrim",
        Vector((0.0, 0.0, z_floor + plinth_h * 0.72)),
        0.332, 0.326, 0.018,
        rot_deg(0.0, 0.0, 22.5), m_gold, segs=8, bevel=0.003, smooth=False,
    )
    objs.append(gold_ring)

    # 2) Shattered Tiered Obsidian Temple Flagstones supporting BOTH Titan boots!
    slab_specs = [
        # (name, x, y, z_top, sx, sy, sz, rot_deg_xyz)
        ("Slab_BootL",   sole_L.x + 0.02, sole_L.y + 0.01, sole_L.z + 0.012, 0.23, 0.24, 0.036, ( 2.5, -2.0,  14.0)),
        ("Slab_BootR",   sole_R.x - 0.03, sole_R.y - 0.01, sole_R.z + 0.010, 0.23, 0.24, 0.044, (-2.0,  2.5, -12.0)),
        ("Slab_Front",  -0.02, -0.21, dais_top + 0.004, 0.20, 0.13, 0.032, ( 6.0, -3.0,   8.0)),
        ("Slab_Rear",    0.02,  0.19, dais_top + 0.018, 0.24, 0.16, 0.046, (-5.0,  4.0, -16.0)),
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

    # 3) Shattered Tilted Obsidian & Gold Temple Ruin Pillar Stub behind his left/rear flank (inside r <= 0.34!)
    pillar_pos = Vector((-0.18, 0.19, dais_top + 0.075))
    pillar_rot = rot_deg(-12.0, -14.0, 24.0)
    pillar_obs = add_faceted_cylinder(
        "ThanosRuinPillar", pillar_pos, 0.088, 0.076, 0.185,
        pillar_rot, m_obsidian, segs=6, bevel=0.008, smooth=False,
    )
    objs.append(pillar_obs)
    obsidian_objs.append(pillar_obs)
    # Gleaming gold temple capital band wrapping the broken obsidian pillar
    objs.append(add_faceted_cylinder(
        "ThanosRuinPillarGoldBand",
        pillar_pos + pillar_rot @ Vector((0.0, 0.0, 0.035)),
        0.086, 0.082, 0.024, pillar_rot, m_gold, segs=6, bevel=0.003, smooth=False,
    ))
    # Embedded broken metallic gold temple floor rune bar protruding at front-right fracture!
    objs.append(add_faceted_box(
        "ThanosGoldTempleBar", Vector((0.12, -0.22, dais_top + 0.006)),
        (0.115, 0.034, 0.018), rot_deg(8.0, -6.0, -28.0), m_gold, bevel=0.004, smooth=False,
    ))

    # Clamp all plinth vertices strictly inside Hero-Tabletop TopPlinth footprint (r <= 0.346, z >= z_floor)!
    for o in objs:
        for v in o.data.vertices:
            if v.co.z < z_floor:
                v.co.z = z_floor
            r_xy = math.hypot(v.co.x, v.co.y)
            if r_xy > 0.346:
                sc = 0.346 / r_xy
                v.co.x *= sc
                v.co.y *= sc
        o.data.update()

    # Hero-Tabletop cosmic dark obsidian vertex paint with deep violet-indigo specular ridge sheen!
    for obs in obsidian_objs:
        _paint_solid_cavity(obs, "#181426", cavity_strength=0.64, rim_hex="#403166")

    # 4) Glowing Violet Power-Crack Energy Fissures pulsing between the shattered obsidian slabs!
    crack_paths = [
        [
            Vector((-0.02, -0.02, dais_top + 0.006)),
            Vector(( 0.04, -0.13, dais_top + 0.004)),
            Vector((-0.04, -0.25, dais_top - 0.006)),
        ],
        [
            Vector((-0.02, -0.02, dais_top + 0.006)),
            Vector((-0.14,  0.04, dais_top + 0.008)),
            Vector((-0.24,  0.12, dais_top + 0.004)),
        ],
        [
            Vector(( 0.02,  0.02, dais_top + 0.008)),
            Vector(( 0.14,  0.10, dais_top + 0.010)),
            Vector(( 0.22,  0.18, dais_top + 0.004)),
        ],
    ]
    for ci, cpts in enumerate(crack_paths):
        objs.append(add_tapered_curve_mesh(
            f"ThanosPlinthCrack_{ci}", cpts, [0.008, 0.006, 0.003], m_crack_glow, segs=5, cap_ends=True,
        ))

    return objs, dais_top


def _build_thanos_cosmic_aura(gauntlet_center, wrist_w, elbow_w, dais_top, s, m_aura_violet, m_aura_gold):
    """
    Build Thanos's translucent violet-gold cosmic Power Stone energy aura swirl (`mobile_mat_type=4`,
    `alpha=0.55`):
      - 2 sweeping violet Power-Stone energy ribbons spiraling dramatically up his golden forearm & gauntlet
      - 1 interlocking golden cosmic energy ribbon coiling around the raised Infinity Gauntlet
      - 1 tilted translucent cosmic power halo ring orbiting his raised Infinity Gauntlet!
      - 2 rising violet-gold cosmic aura wisps spiraling up from the shattered obsidian base stones!
    """
    objs = []
    arm_axis = (gauntlet_center - elbow_w).normalized()
    a_basis = _basis_from_z(arm_axis, Vector((0.0, 0.0, 1.0)))
    ax_u = a_basis @ Vector((1.0, 0.0, 0.0))
    ax_v = a_basis @ Vector((0.0, 1.0, 0.0))

    # 1) 3 Dramatic Sweeping Cosmic Ribbons spiraling around his raised Infinity Gauntlet!
    ribbon_specs = [
        ("GauntletAuraViolet_0", 0.0,  1.65, 0.105, 0.148, 0.018, m_aura_violet),
        ("GauntletAuraViolet_1", 2.1,  1.50, 0.095, 0.165, 0.015, m_aura_violet),
        ("GauntletAuraGold_0",   4.2,  1.60, 0.100, 0.136, 0.014, m_aura_gold),
    ]
    for rname, ph0, turns, r_lo, r_hi, r_tube, rmat in ribbon_specs:
        pts = []
        rads = []
        n_st = 16
        for k in range(n_st):
            f = k / float(n_st - 1)
            ang = ph0 + f * turns * 2.0 * math.pi
            # Sweep smoothly from elbow cuff up past all 6 glowing Infinity Stones & blossom above fingers!
            along = elbow_w.lerp(gauntlet_center + arm_axis * (0.19 * s), f)
            rad = (r_lo * (1.0 - f) + r_hi * (f ** 0.85)) * s
            pts.append(along + (ax_u * math.cos(ang) + ax_v * math.sin(ang)) * rad)
            rads.append((r_tube * math.sin(max(0.06, f) * math.pi * 0.92) + 0.0025) * s)
        objs.append(add_tapered_curve_mesh(rname, pts, rads, rmat, segs=6, cap_ends=True))

    # 2) Tilted Translucent Violet Cosmic Halo Ring orbiting the raised Infinity Gauntlet!
    halo_pts = []
    halo_c = gauntlet_center + arm_axis * (0.04 * s)
    h_u = (ax_u * 0.92 + arm_axis * 0.38).normalized()
    h_v = (ax_v * 0.94 - arm_axis * 0.32).normalized()
    for k in range(19):
        a = (k / 18.0) * 2.0 * math.pi
        wob = 1.0 + 0.06 * math.sin(a * 3.0)
        halo_pts.append(halo_c + (h_u * math.cos(a) + h_v * math.sin(a)) * (0.145 * s * wob))
    objs.append(add_tapered_curve_mesh(
        "ThanosGauntletCosmicHalo", halo_pts, 0.0085 * s, m_aura_violet, segs=6, cap_ends=False,
    ))

    # 3) 2 Rising Violet & Gold Cosmic Aura Swirl Wisps curling upward from the shattered obsidian base!
    for wi, (a0, dir_sign, wmat, tag) in enumerate([
        (0.5,  1.0, m_aura_violet, "BaseViolet"),
        (3.6, -1.0, m_aura_gold,   "BaseGold"),
    ]):
        w_pts = []
        w_rads = []
        for k in range(12):
            f = k / 11.0
            ang = a0 + dir_sign * f * 3.4
            rad = 0.305 - 0.045 * math.sin(f * math.pi)
            z = dais_top + 0.012 + 0.36 * (f ** 1.15)
            w_pts.append(Vector((math.cos(ang) * rad, math.sin(ang) * rad, z)))
            w_rads.append((0.0145 * (1.0 - 0.80 * (f ** 1.25)) + 0.0025))
        objs.append(add_tapered_curve_mesh(
            f"ThanosCosmicBaseSwirl_{tag}", w_pts, w_rads, wmat, segs=6, cap_ends=True,
        ))

    return objs


def build_villain_thanos(models_dir, mobile_dir):
    """
    Build & dual-export WizKids Hero-Tabletop THANOS (The Mad Titan, `villain_thanos`):
      - Towering colossal ~1.26x scale Mad Titan Warlord standing atop a shattered cosmic
        obsidian & gold temple ruin plinth (Z = 0.0, footprint radius <= 0.35)!
      - Right fist clenched heavily at his side; left arm raised powerfully forward/upward
        showcasing the gleaming articulated gold Infinity Gauntlet with ALL 6 glowing emissive
        Infinity Stones facing boldly forward!
      - Massive comic-Titan purple bare arms & ribbed Titan chin with 5 sculpted vertical chin
        furrows, glowing pale-blue/white cosmic eyes, golden crested Titan helmet, wide flared
        gold ribbed shoulder pauldrons, chest harness, abs plates, tasset skirt & gold boots!
      - Translucent violet-gold cosmic Power Stone energy aura swirl (`alpha=0.55`) spiraling
        around the Infinity Gauntlet and base stones!
    """
    clear_scene()
    all_objs = []

    s = 1.26
    b = 1.32
    pose = {
        "pelvis_offset": (0.0, 0.0, -0.02),
        "pelvis_rot": (2, -2, -8),
        "spine_rot": (-4, 2, 6),
        "chest_rot": (-4, 1, 6),
        "neck_rot": (5, 0, -2),
        "head_rot": (5, 1, -4),
        # Grounded colossal Mad Titan warlord stance well inside r <= 0.35 plinth!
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
        # Left arm raised powerfully forward/upward showcasing the 6-Stone Infinity Gauntlet toward camera!
        "shoulder_L": (-68, 22, -26),
        "elbow_L": 82,
        "elbow_twist_L": -12,
        "wrist_L": (-26, 0, -10),
    }
    skel = HeroSkeleton(scale=s, bulk=b, pose=pose)

    # PBR Materials (Desktop Principled BSDF + Mobile WebGL2 material type hints)
    m_body = make_pbr_mat(
        "ThanosTitanBody", "#7c4e9e", metallic=0.08, roughness=0.38, coat=0.20,
        use_vertex_color=True, mobile_mat_type=0,
    )
    m_titan_skin = make_pbr_mat(
        "ThanosTitanSkin", "#7c4e9e", metallic=0.04, roughness=0.40, coat=0.18,
        use_vertex_color=True, mobile_mat_type=0,
    )
    m_gold = make_pbr_mat(
        "ThanosTitanGoldArmor", "#eab308", metallic=0.93, roughness=0.19, coat=0.42, coat_roughness=0.14,
        mobile_mat_type=1,
    )
    m_gauntlet_gold = make_pbr_mat(
        "InfinityGauntletGold", "#f5be20", metallic=0.95, roughness=0.16, coat=0.52, coat_roughness=0.12,
        mobile_mat_type=1,
    )
    m_gauntlet_trim = make_pbr_mat(
        "InfinityGauntletTrimGold", "#d49612", metallic=0.92, roughness=0.22, coat=0.38,
        mobile_mat_type=1,
    )
    m_navy_armor = make_pbr_mat(
        "ThanosRoyalNavyArmor", "#152b69", metallic=0.24, roughness=0.34, coat=0.30,
        mobile_mat_type=0,
    )
    m_obsidian = make_pbr_mat(
        "ThanosCosmicObsidian", "#1a1529", metallic=0.16, roughness=0.58, coat=0.18,
        use_vertex_color=True, mobile_mat_type=0,
    )
    m_eye_glow = make_pbr_mat(
        "ThanosCosmicEyesMat", "#e6faff", metallic=0.0, roughness=0.08, coat=0.80,
        emission_hex="#8be8ff", emission_strength=4.8, mobile_mat_type=3,
    )
    m_crack_glow = make_pbr_mat(
        "ThanosPlinthCrackGlow", "#d8b4fe", metallic=0.0, roughness=0.12,
        emission_hex="#a855f7", emission_strength=3.8, mobile_mat_type=3,
    )

    # ALL 6 DISTINCT GLOWING EMISSIVE INFINITY STONE MATERIALS (`mobile_mat_type=3`)!
    stone_mats = {
        "power_purple": make_pbr_mat(
            "InfinityStone_Power", "#d88aff", metallic=0.0, roughness=0.08, coat=0.85,
            emission_hex="#b026ff", emission_strength=5.8, mobile_mat_type=3,
        ),
        "space_blue": make_pbr_mat(
            "InfinityStone_Space", "#7dd3fc", metallic=0.0, roughness=0.08, coat=0.85,
            emission_hex="#0ea5e9", emission_strength=5.8, mobile_mat_type=3,
        ),
        "reality_red": make_pbr_mat(
            "InfinityStone_Reality", "#ff7070", metallic=0.0, roughness=0.08, coat=0.85,
            emission_hex="#ef233c", emission_strength=5.8, mobile_mat_type=3,
        ),
        "soul_orange": make_pbr_mat(
            "InfinityStone_Soul", "#ffb347", metallic=0.0, roughness=0.08, coat=0.85,
            emission_hex="#ff7b00", emission_strength=5.8, mobile_mat_type=3,
        ),
        "time_green": make_pbr_mat(
            "InfinityStone_Time", "#6ee794", metallic=0.0, roughness=0.08, coat=0.85,
            emission_hex="#16e05a", emission_strength=5.8, mobile_mat_type=3,
        ),
        "mind_yellow": make_pbr_mat(
            "InfinityStone_Mind", "#fff799", metallic=0.0, roughness=0.08, coat=0.85,
            emission_hex="#facc15", emission_strength=6.2, mobile_mat_type=3,
        ),
    }

    # Translucent Violet-Gold Cosmic Power Stone Energy Aura (`mobile_mat_type=4`, `alpha=0.55`)!
    m_aura_violet = make_pbr_mat(
        "ThanosCosmicAuraViolet", "#c084fc", metallic=0.0, roughness=0.14, coat=0.55,
        emission_hex="#a855f7", emission_strength=2.8, alpha=0.55, mobile_mat_type=4,
    )
    m_aura_gold = make_pbr_mat(
        "ThanosCosmicAuraGold", "#fde047", metallic=0.0, roughness=0.14, coat=0.55,
        emission_hex="#f59e0b", emission_strength=2.5, alpha=0.55, mobile_mat_type=4,
    )

    # 1) Seamless Colossal Muscular Voxel-Remeshed Mad Titan Statue
    body_obj = build_anatomical_statue(
        "ThanosBody",
        skel,
        cfg={
            "musculature": 1.36,
            "lean": 1.08,
            "include_head": True,
            "include_boots": True,
            "voxel_size": 0.0078,
            "smooth_iters": 5,
            "decimate_ratio": 0.30,
            "hands": {"L": "fist", "R": "fist"},
        },
        mat=m_body,
    )
    all_objs.append(body_obj)

    # Gently tuck left-hand statue vertices cleanly inside the oversized sculpted metallic gold Infinity Gauntlet
    # so zero purple flesh can ever poke between the splayed articulated golden fingers!
    hand_L = skel.b("hand_L")
    palm_anchor = hand_L.point(0.34, 0.0, 0.0)
    for v in body_obj.data.vertices:
        bname, _, _ = skel.closest_bone(v.co)
        if bname == "hand_L":
            th_l, _, _ = hand_L.world_to_local(v.co)
            if th_l > 0.38:
                v.co = palm_anchor.lerp(v.co, 0.42)
    body_obj.data.update()

    # 2) Hero-Tabletop Cavity-Wash Vertex Paint: Sculpted Purple Titan Skin + Royal-Blue Undersuit + Gold Boot/Gauntlet Undercoat!
    c_skin = hex_to_srgb("#7c4e9e")
    c_skin_deep = hex_to_srgb("#502b6e")
    c_skin_hi = hex_to_srgb("#9466b8")
    c_navy = hex_to_srgb("#142966")
    c_navy_hi = hex_to_srgb("#22429c")
    c_gold_v = hex_to_srgb("#e5ae19")
    c_sole = hex_to_srgb("#181e30")
    c_eye_sock = hex_to_srgb("#351a4f")

    chest_b = skel.b("chest")
    head_b = skel.b("head")

    def paint_thanos(wpos, wnorm):
        bname, bt, _ = skel.closest_bone(wpos)

        if bname == "head":
            th, rxh, fyh = head_b.world_to_local(wpos)
            if th > 0.64 or fyh < -0.005 * s:
                return c_gold_v  # Inside helmet dome
            if fyh > 0.042 * s and 0.42 < th < 0.52 and 0.012 * s < abs(rxh) < 0.042 * s:
                return c_eye_sock
            if th < 0.25 and fyh > 0.044 * s and abs(rxh) < 0.044 * s:
                u_c = rxh / (0.054 * s)
                groove = 0.5 - 0.5 * math.cos(u_c * math.pi * 5.0)
                return lerp_rgb(c_skin, c_skin_deep, 0.70 * groove)
            return c_skin

        if bname == "neck":
            return c_skin if bt > 0.28 else c_gold_v

        if bname in ("chest", "abdomen", "pelvis"):
            t_c, rx_c, _ = chest_b.world_to_local(wpos)
            if bname == "chest" and t_c > 0.80:
                return c_gold_v
            panel = 0.5 + 0.5 * math.sin(t_c * 20.0)
            return lerp_rgb(c_navy, c_navy_hi, panel * 0.34)

        if bname.startswith("uarm"):
            t_c, rx_c, _ = chest_b.world_to_local(wpos)
            if abs(rx_c) < 0.205 * b * s and bt < 0.22:
                return c_navy
            # Massive bare muscular purple Titan upper arms!
            return lerp_rgb(c_skin, c_skin_hi, max(0.0, wnorm.z) * 0.28)

        if bname == "farm_L" or bname == "hand_L":
            # Gleaming gold base beneath the Infinity Gauntlet
            return c_gold_v if (bname == "hand_L" or bt > 0.14) else c_skin

        if bname == "farm_R":
            # Bare muscular purple upper forearm -> gold armored wrist bracer
            return c_gold_v if bt > 0.45 else lerp_rgb(c_skin, c_skin_hi, max(0.0, wnorm.z) * 0.25)

        if bname == "hand_R":
            # Massive bare clenched purple Titan fist!
            return lerp_rgb(c_skin, c_skin_deep, 0.18 if bt > 0.65 else 0.0)

        if bname.startswith("thigh"):
            return lerp_rgb(c_navy, c_navy_hi, max(0.0, wnorm.z) * 0.30)

        if bname.startswith("shin"):
            return c_navy if bt < 0.20 else c_gold_v

        if bname.startswith("foot"):
            return c_sole if wnorm.z < -0.45 else c_gold_v

        return c_navy

    paint_statue_vertex_colors(body_obj, paint_thanos, cavity_strength=0.58)

    # 3) Iconic Ribbed Titan Chin, Scowling Face, Glowing Cosmic Eyes & Golden Crested Titan Helmet!
    all_objs.extend(_build_thanos_head_and_helmet(
        head_b, s, m_titan_skin, m_gold, m_navy_armor, m_eye_glow,
    ))

    # 4) Classic Royal-Blue & Gleaming Gold Titan Armor (Flared Ribbed Pauldrons, Chest Harness, Abs, Tassets & Boots!)
    all_objs.extend(_build_thanos_armor(skel, s, b, m_gold, m_navy_armor))

    # 5) THE INFINITY GAUNTLET with ALL 6 GLOWING EMISSIVE INFINITY STONES on Raised Left Forearm/Hand!
    gauntlet_objs, gauntlet_center, wrist_w, elbow_w = _build_infinity_gauntlet(
        skel, s, b, m_gauntlet_gold, m_gauntlet_trim, stone_mats,
    )
    all_objs.extend(gauntlet_objs)

    # 6) Shattered Cosmic Obsidian & Gold Temple Ruin Plinth (Z = 0.0, footprint radius <= 0.35!)
    plinth_objs, dais_top = _build_thanos_cosmic_plinth(
        skel.b("foot_L"), skel.b("foot_R"), s, m_obsidian, m_gold, m_crack_glow,
    )
    all_objs.extend(plinth_objs)

    # 7) Translucent Violet-Gold Cosmic Power Stone Energy Aura Swirl (`alpha=0.55`) around Gauntlet & Base!
    all_objs.extend(_build_thanos_cosmic_aura(
        gauntlet_center, wrist_w, elbow_w, dais_top, s, m_aura_violet, m_aura_gold,
    ))

    bpy.context.view_layer.update()
    ground_scene_objects(all_objs, target_min_z=0.0)
    export_hero_dual("villain_thanos", all_objs, models_dir, mobile_dir, mobile_target_tris=3600)
