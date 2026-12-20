"""
HERO-TABLETOP — Studio Heroes Group 5: X-Men Core Leaders (Blender 5.2.1):
  1. hero_professor_x (Charles Xavier — Athletic, Seated in Golden X-Men Hoverchair w/ Psychic Aura)
  2. hero_cyclops     (Scott Summers — Heroic, 90s Jim Lee Harness, Ruby-Quartz Visor, Danger-Room Base)
  3. hero_jean_grey   (Jean Grey / Phoenix — Native Studio Female, Emerald Suit, Gold Sash, Flame Vortex)
"""

import math
import os
import sys
import bpy
import bmesh
import numpy as np
from mathutils import Euler, Matrix, Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(_THIS_DIR)
if _THIS_DIR not in sys.path:
    sys.path.insert(0, _THIS_DIR)

from sculpt_core import (
    add_faceted_box,
    add_faceted_cylinder,
    apply_modifiers,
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
    FS_FACE_ONLY,
    FS_HAND_L_ALL,
    FS_HAND_R_ALL,
    FS_HEAD_ALL,
    FS_JAW,
    FS_LIPS,
    FS_NOSE,
    StudioHero,
    add_sphere_part,
    build_sculpted_hair_shell,
    hex_rgb01,
    render_hero_verification_sheet,
)


# ---------------------------------------------------------------------------
# Shared Clean Sculpting, Surface Projection & Skin-Transfer Helpers
# ---------------------------------------------------------------------------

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


def _bezier3(p0, p1, p2, p3, t):
    u = 1.0 - t
    return (
        p0 * (u * u * u)
        + p1 * (3.0 * u * u * t)
        + p2 * (3.0 * u * t * t)
        + p3 * (t * t * t)
    )


def _loft_tube(bm, pts, rads, segs=10, aspect_x=1.0, aspect_y=1.0, cap_start=True, cap_end=True, up_hint=None):
    """Loft a smooth parallel-transport tubular mesh along a 3D polyline (zero twist kinks)."""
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
        tangents.append(t.normalized() if t.length > 1e-6 else Vector((0.0, 0.0, 1.0)))

    ref = up_hint.normalized() if (up_hint is not None and up_hint.length > 1e-5) else Vector((0.0, 1.0, 0.0))
    if abs(tangents[0].dot(ref)) > 0.92:
        ref = Vector((1.0, 0.0, 0.0)) if abs(tangents[0].x) < 0.85 else Vector((0.0, 0.0, 1.0))
    ax = (ref - tangents[0] * ref.dot(tangents[0])).normalized()
    ay = tangents[0].cross(ax).normalized()

    rings = []
    for i, (pt, rad, td) in enumerate(zip(pts, rads, tangents)):
        if i > 0:
            q = tangents[i - 1].rotation_difference(td)
            ax = q @ ax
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


def _transfer_body_weights_and_rig(hero, obj, k_neighbors=6, filter_fs=None):
    """Transfer exact Bone-Heat armature weights from hero.body to any sculpted strap/lapel/collar
    mesh via KDTree inverse-distance weighting so crisp CAD straps deform 100% seamlessly!"""
    src_me = hero.body.data
    valid_vis = [
        vi for vi in range(len(src_me.vertices))
        if (filter_fs is None) or bool(hero.vert_fs[vi] & filter_fs)
    ]
    kd = KDTree(len(valid_vis))
    for vi in valid_vis:
        kd.insert(src_me.vertices[vi].co, vi)
    kd.balance()

    src_groups = {vg.index: vg.name for vg in hero.body.vertex_groups}
    dst_groups = {}

    for d_vi, dv in enumerate(obj.data.vertices):
        accum = {}
        tot_w = 0.0
        for _, s_vi, dist in kd.find_n(dv.co, k_neighbors):
            inv_d = 1.0 / max(1e-4, dist)
            tot_w += inv_d
            for g in src_me.vertices[s_vi].groups:
                gname = src_groups.get(g.group)
                if gname:
                    accum[gname] = accum.get(gname, 0.0) + g.weight * inv_d
        if tot_w > 0.0 and accum:
            norm = sum(accum.values())
            if norm > 1e-6:
                for gname, w in accum.items():
                    vg = dst_groups.get(gname)
                    if vg is None:
                        vg = obj.vertex_groups.get(gname) or obj.vertex_groups.new(name=gname)
                        dst_groups[gname] = vg
                    vg.add([d_vi], w / norm, 'REPLACE')

    mod = obj.modifiers.new("Armature", 'ARMATURE')
    mod.object = hero.arm
    mod.use_deform_preserve_volume = True
    hero.extra_objs.append(obj)
    return obj


def _build_body_conformed_strap(name, hero, center_pts, strap_width, strap_thick, offset, mat, closed=False, filter_fs=None):
    """Project a clean 3D centerline onto hero.body surface via BVH and loft a crisp,
    smooth, beveled rectangular leather/cloth strap band (ZERO stair-stepped quad edges!)."""
    bm_src = bmesh.new()
    bm_src.from_mesh(hero.body.data)
    if filter_fs is not None:
        bm_src.faces.ensure_lookup_table()
        del_f = [f for i, f in enumerate(bm_src.faces) if hero.poly_fs[i] not in filter_fs]
        if del_f:
            bmesh.ops.delete(bm_src, geom=del_f, context='FACES')
    bm_src.normal_update()
    bvh = BVHTree.FromBMesh(bm_src)

    # Project each centerline point onto closest body surface & collect smooth outward normals
    surf_pts = []
    surf_norms = []
    for p in center_pts:
        loc, nrm, _, _ = bvh.find_nearest(Vector(p))
        if loc is None:
            loc = Vector(p)
            nrm = Vector((0.0, -1.0, 0.0))
        else:
            nrm = nrm.normalized()
        surf_pts.append(loc)
        surf_norms.append(nrm)

    # Smooth projected points & normals gently along the strap polyline
    n = len(surf_pts)
    for _ in range(3):
        new_p = list(surf_pts)
        new_n = list(surf_norms)
        for i in range(n):
            if not closed and (i == 0 or i == n - 1):
                continue
            p_prev = surf_pts[(i - 1) % n]
            p_next = surf_pts[(i + 1) % n]
            n_prev = surf_norms[(i - 1) % n]
            n_next = surf_norms[(i + 1) % n]
            new_p[i] = surf_pts[i].lerp((p_prev + p_next) * 0.5, 0.35)
            new_n[i] = (surf_norms[i] * 0.5 + (n_prev + n_next) * 0.25).normalized()
        # Re-snap gently back onto body surface so zero air gap occurs!
        for i in range(n):
            loc, nrm, _, _ = bvh.find_nearest(new_p[i])
            if loc is not None:
                surf_pts[i] = loc
                surf_norms[i] = (new_n[i] * 0.5 + nrm.normalized() * 0.5).normalized()

    bm_src.free()

    # Loft beveled 6-point strap cross-section along projected body curve!
    bm = bmesh.new()
    rings = []
    hw = strap_width * 0.5
    for i in range(n):
        if closed:
            t_dir = (surf_pts[(i + 1) % n] - surf_pts[(i - 1) % n]).normalized()
        elif i == 0:
            t_dir = (surf_pts[1] - surf_pts[0]).normalized()
        elif i == n - 1:
            t_dir = (surf_pts[-1] - surf_pts[-2]).normalized()
        else:
            t_dir = (surf_pts[i + 1] - surf_pts[i - 1]).normalized()
        nrm = surf_norms[i]
        # Sideways across-strap vector strictly tangent to body surface!
        side = t_dir.cross(nrm)
        if side.length < 1e-4:
            side = Vector((1.0, 0.0, 0.0))
        side.normalize()
        nrm = side.cross(t_dir).normalized()

        base_p = surf_pts[i] + nrm * offset
        # Slight inward tuck on back face so zero floating light gap leaks underneath
        p0 = base_p - side * hw - nrm * (offset * 0.45)
        p1 = base_p + side * hw - nrm * (offset * 0.45)
        p2 = base_p + side * (hw * 0.96) + nrm * (strap_thick * 0.72)
        p3 = base_p + side * (hw * 0.80) + nrm * strap_thick
        p4 = base_p - side * (hw * 0.80) + nrm * strap_thick
        p5 = base_p - side * (hw * 0.96) + nrm * (strap_thick * 0.72)
        rings.append([bm.verts.new(p) for p in (p0, p1, p2, p3, p4, p5)])

    limit = n if closed else n - 1
    for i in range(limit):
        a = rings[i]
        b = rings[(i + 1) % n]
        for k in range(6):
            nk = (k + 1) % 6
            bm.faces.new((a[k], a[nk], b[nk], b[k]))
    if not closed:
        bm.faces.new(list(reversed(rings[0])))
        bm.faces.new(rings[-1])

    obj = _make_bmesh_obj(name, bm, mat, smooth=True)
    _transfer_body_weights_and_rig(hero, obj, filter_fs=filter_fs)
    return obj


def _build_torus_ribbon(name, center, radius, band_w, band_t, rot_mat, mat, segs=36, arc_frac=1.0, wave_amp=0.0):
    """Sleek translucent glowing energy ring or partial arc ribbon."""
    bm = bmesh.new()
    closed = arc_frac >= 0.995
    n_steps = segs if closed else max(8, int(segs * arc_frac))
    rings = []
    for i in range(n_steps + (0 if closed else 1)):
        t = i / float(segs)
        ang = t * 2.0 * math.pi
        ca, sa = math.cos(ang), math.sin(ang)
        z_w = wave_amp * math.sin(ang * 3.0)
        r_in = max(0.004, radius - band_w * 0.5)
        r_out = radius + band_w * 0.5
        ht = band_t * 0.5
        p_pts = [
            Vector((ca * r_in,  sa * r_in,  z_w - ht)),
            Vector((ca * r_out, sa * r_out, z_w - ht)),
            Vector((ca * r_out, sa * r_out, z_w + ht)),
            Vector((ca * r_in,  sa * r_in,  z_w + ht)),
        ]
        rings.append([bm.verts.new(Vector(center) + (rot_mat @ p)) for p in p_pts])

    n_r = len(rings)
    limit = n_r if closed else n_r - 1
    for i in range(limit):
        a = rings[i]
        b = rings[(i + 1) % n_r]
        for k in range(4):
            nk = (k + 1) % 4
            bm.faces.new((a[k], a[nk], b[nk], b[k]))
    if not closed:
        bm.faces.new(list(reversed(rings[0])))
        bm.faces.new(rings[-1])
    return _make_bmesh_obj(name, bm, mat, smooth=True)


def _build_x_emblem_badge(name, center, normal_dir, up_hint, radius, thickness, mat_ring, mat_back, mat_x):
    """Build a crisp embossed circular X-Men emblem (outer ring + dark disc + raised beveled X)."""
    z_ax = Vector(normal_dir).normalized()
    uh = Vector(up_hint).normalized()
    if abs(z_ax.dot(uh)) > 0.95:
        uh = Vector((1.0, 0.0, 0.0))
    x_ax = uh.cross(z_ax).normalized()
    y_ax = z_ax.cross(x_ax).normalized()
    rot3 = Matrix((x_ax, y_ax, z_ax)).transposed()
    rot4 = rot3.to_4x4()
    c_vec = Vector(center)
    objs = []

    # 1. Dark recessed backing disc
    bm_d = bmesh.new()
    ret = bmesh.ops.create_cone(
        bm_d, cap_ends=True, cap_tris=False, segments=24,
        radius1=radius * 0.96, radius2=radius * 0.94, depth=thickness * 0.72,
    )
    bmesh.ops.transform(bm_d, matrix=Matrix.Translation(c_vec + z_ax * (thickness * 0.20)) @ rot4, verts=ret["verts"])
    objs.append(_make_bmesh_obj(f"{name}_Disc", bm_d, mat_back, smooth=True))

    # 2. Raised beveled outer border ring
    bm_r = bmesh.new()
    segs = 28
    r_in = radius * 0.78
    r_out = radius * 1.00
    z0, z1 = -thickness * 0.15, thickness * 0.88
    rings_r = []
    for k in range(segs):
        a = 2.0 * math.pi * k / segs
        ca, sa = math.cos(a), math.sin(a)
        v0 = bm_r.verts.new(c_vec + rot3 @ Vector((ca * r_in,  sa * r_in,  z0)))
        v1 = bm_r.verts.new(c_vec + rot3 @ Vector((ca * r_out, sa * r_out, z0)))
        v2 = bm_r.verts.new(c_vec + rot3 @ Vector((ca * r_out * 0.97, sa * r_out * 0.97, z1)))
        v3 = bm_r.verts.new(c_vec + rot3 @ Vector((ca * r_in * 1.03,  sa * r_in * 1.03,  z1)))
        rings_r.append((v0, v1, v2, v3))
    for k in range(segs):
        a = rings_r[k]
        b = rings_r[(k + 1) % segs]
        for j in range(4):
            nj = (j + 1) % 4
            bm_r.faces.new((a[j], a[nj], b[nj], b[j]))
    objs.append(_make_bmesh_obj(f"{name}_Ring", bm_r, mat_ring, smooth=True))

    # 3. Bold raised crossed X bars seated proudly inside the circle!
    bm_x = bmesh.new()
    bar_len = radius * 1.62
    bar_w = radius * 0.28
    bar_t = thickness * 0.62
    for ang_deg in (45.0, -45.0):
        ret_b = bmesh.ops.create_cube(bm_x, size=1.0)
        xf = (
            Matrix.Translation(c_vec + z_ax * (thickness * 0.68))
            @ rot4
            @ Matrix.Rotation(math.radians(ang_deg), 4, 'Z')
            @ Matrix.Diagonal((bar_len, bar_w, bar_t, 1.0))
        )
        bmesh.ops.transform(bm_x, matrix=xf, verts=ret_b["verts"])
    objs.append(_make_bmesh_obj(f"{name}_Cross", bm_x, mat_x, smooth=False))
    return objs


def _paint_natural_face_details(
    rgb, X, Y, Z, NY, FS, skin_col, lip_col, brow_col, front_mask,
    dz=0.0, brow_base_z=1.596, brow_arch=0.007, brow_half_h=0.0042,
    lash_strength=0.35, blush_strength=0.22, lip_strength=0.72,
):
    """Paint crisp comic-realistic brows, subtle upper-lash eyeliner, cheek warmth, and natural lips.
    `dz = hero.z_shift_head` (`-0.0435` for native female base, `0.0` for male base)."""
    Zf = Z - dz
    ax = np.abs(X)
    brow_curve = (
        brow_base_z
        + brow_arch * np.sin(np.clip((ax - 0.011) / 0.045, 0.0, 1.0) * math.pi)
        - 0.004 * np.clip(1.0 - ax / 0.025, 0.0, 1.0)
    )
    brow = front_mask & (ax > 0.011) & (ax < 0.055) & (np.abs(Zf - brow_curve) < brow_half_h) & (Y < -0.095)
    rgb[brow] = rgb[brow] * 0.14 + brow_col * 0.86

    lips = (FS == 8) & (Y < -0.095)
    rgb[lips] = rgb[lips] * (1.0 - lip_strength) + lip_col * lip_strength

    cheek = front_mask & (ax > 0.022) & (ax < 0.062) & (Zf > 1.522) & (Zf < 1.568) & (Y < -0.085)
    cheek_warm = np.clip(skin_col * np.array([1.00, 0.82, 0.76], dtype=np.float32), 0.0, 1.0)
    rgb[cheek] = rgb[cheek] * (1.0 - blush_strength) + cheek_warm * blush_strength

    lash = np.isin(FS, list(FS_EYELIDS)) & (Y < -0.095) & (Zf > brow_base_z - 0.024) & (Zf < brow_base_z - 0.006)
    rgb[lash] = rgb[lash] * (1.0 - lash_strength) + (brow_col * 0.55) * lash_strength


def _shift_all_xy(objs, dx, dy):
    """Shift finalized unparented meshes smoothly in XY so diorama base centers at (0, 0)."""
    for o in objs:
        if o.type == 'MESH' and o.parent is None:
            for v in o.data.vertices:
                v.co.x += dx
                v.co.y += dy
            o.data.update()


def _report_mesh_stats(hero_id, objs):
    tot_v = sum(len(o.data.vertices) for o in objs if o.type == 'MESH')
    tot_t = sum(sum(max(1, len(p.vertices) - 2) for p in o.data.polygons) for o in objs if o.type == 'MESH')
    print(f"[DESKTOP MESH] {hero_id}: {tot_v} verts, {tot_t} tris across {len(objs)} objects")


# ===========================================================================
# 1. PROFESSOR X — Charles Xavier in Golden X-Men Hoverchair
# ===========================================================================
def build_hero_professor_x(models_dir, mobile_dir, audit_dir=None):
    hero = StudioHero(
        archetype="athletic",
        height_mult=0.98,
        hand_styles={"L": "open", "R": "point"},
        expression={"brow": 0.45},
    )
    hs = hero.total_scale

    # 1. Crisp 1024x1024 UV-Painted Tailored Charcoal-Navy Suit, White Shirt V, Emerald Tie & Dignified Bald Face
    c_suit    = hex_rgb01("#1e283a")
    c_suit_d  = hex_rgb01("#131a28")
    c_suit_hi = hex_rgb01("#27344a")
    c_shirt   = hex_rgb01("#f2f5fa")
    c_shirt_s = hex_rgb01("#d4dce8")
    c_tie     = hex_rgb01("#158250")
    c_tie_d   = hex_rgb01("#0b5634")
    c_tie_bar = hex_rgb01("#e4b636")
    c_skin    = hex_rgb01("#e3b392")
    c_skin_s  = hex_rgb01("#c68e6b")
    c_brow    = hex_rgb01("#38281e")
    c_lip     = hex_rgb01("#b26d60")
    c_shoe    = hex_rgb01("#161920")

    def paint_profx(X, Y, Z, NY, FS):
        rgb = np.empty(X.shape + (3,), dtype=np.float32)
        rgb[:] = c_suit

        ax = np.abs(X)
        is_head = np.isin(FS, list(FS_HEAD_ALL))
        is_hands = np.isin(FS, list(FS_HAND_L_ALL | FS_HAND_R_ALL))

        # Crisp tailored trousers & jacket button placket seam
        trouser_crease = (Z > 0.16) & (Z < 0.86) & (Y < -0.02) & (np.abs(ax - 0.115) < 0.008)
        rgb[trouser_crease] = c_suit_hi
        jacket_placket = (Z > 0.85) & (Z < 1.15) & (Y < -0.04) & (ax < 0.005)
        rgb[jacket_placket] = c_suit_d
        # Two crisp subtle suit buttons below the V-opening
        for bz in (1.085, 1.005):
            btn = (Y < -0.05) & ((X ** 2 + (Z - bz) ** 2) < 0.0085 ** 2)
            rgb[btn] = c_suit_d * 0.6

        # Dark sock/shoe underpaint near ankle
        rgb[Z < 0.145] = c_shoe

        # Crisp white dress-shirt cuffs peeking neatly at wrists
        is_cuff = np.isin(FS, [11, 12]) & (Z < 0.922)
        rgb[is_cuff] = c_shirt

        # Clean exposed skin on hands, neck above dress-shirt collar, and smooth bald skull!
        shirt_collar_z = 1.402 - 0.028 * np.clip((-Y - 0.01) / 0.12, 0.0, 1.0)
        is_neck_skin = (~is_head) & (Z > shirt_collar_z) & (ax < 0.095)
        rgb[is_head | is_neck_skin | is_hands] = c_skin

        # Crisp white dress-shirt V-opening on upper front chest + neat white shirt collar!
        front_chest = (~is_head) & (Y < -0.02) & (NY < -0.08) & (Z >= 1.140) & (Z <= 1.410)
        t_v = np.clip((Z - 1.140) / (1.395 - 1.140), 0.0, 1.0)
        v_half_w = 0.006 + 0.068 * (t_v ** 0.92)
        shirt_v = front_chest & (ax < v_half_w)
        rgb[shirt_v] = c_shirt

        collar_ring = (~is_head) & (Z > shirt_collar_z - 0.026) & (Z <= shirt_collar_z + 0.004) & (ax < 0.084)
        rgb[collar_ring] = c_shirt_s
        rgb[collar_ring & (Y < -0.02)] = c_shirt

        # Sharp dark shadow seam outlining the white shirt collar & lapel V
        lapel_shadow = front_chest & (ax >= v_half_w) & (ax < v_half_w + 0.012)
        rgb[lapel_shadow] = c_suit_d

        # Classic emerald-green necktie knotted right at the shirt collar & tapering cleanly down the V!
        tie_knot = (
            front_chest
            & (Z >= 1.340) & (Z <= 1.380)
            & (ax < 0.011 + 0.009 * np.clip((Z - 1.340) / 0.036, 0.0, 1.0))
        )
        tie_t = np.clip((1.342 - Z) / (1.342 - 1.148), 0.0, 1.0)
        tie_hw = 0.009 + 0.012 * np.sin(np.minimum(1.0, tie_t * 1.15) * math.pi * 0.5) * np.where(tie_t > 0.88, (1.0 - tie_t) / 0.12, 1.0)
        tie_blade = shirt_v & (Z >= 1.146) & (Z <= 1.344) & (ax < tie_hw)
        rgb[tie_blade] = c_tie
        tie_stripe = tie_blade & (np.sin(Z * 250.0 + X * 175.0) > 0.72)
        rgb[tie_stripe] = c_tie_d
        rgb[tie_knot] = c_tie_d * 0.45 + c_tie * 0.55
        tie_clip = shirt_v & (Z > 1.226) & (Z < 1.236) & (ax < 0.019)
        rgb[tie_clip] = c_tie_bar

        # Dignified bald Charles Xavier facial features
        front_h = is_head & (Y < -0.048)
        _paint_natural_face_details(
            rgb, X, Y, Z, NY, FS, c_skin, c_lip, c_brow, front_h,
            dz=0.0, brow_base_z=1.596, brow_arch=0.005, brow_half_h=0.0042,
            lash_strength=0.25, blush_strength=0.16, lip_strength=0.68,
        )
        jaw_sh = front_h & (Z > 1.440) & (Z < 1.500 - 0.16 * ax) & (ax > 0.036) & (Y < -0.055)
        rgb[jaw_sh] = rgb[jaw_sh] * 0.88 + c_skin_s * 0.12
        neck_sh = is_neck_skin & (Z > 1.425) & (Y < -0.030)
        rgb[neck_sh] = rgb[neck_sh] * 0.88 + c_skin_s * 0.12

        return rgb

    hero.paint_body_uv_texture("hero_professor_x", paint_profx, res=1024, roughness=0.78, metallic=0.0, coat=0.0, mobile_mat_type=0)
    hero.paint_eyeballs(sclera_hex="#f4f7fb", iris_hex="#2563eb", pupil_hex="#090c14")

    # 2. Calibrated Materials (CRISP matte charcoal-navy suit cloth with sheen=0.0 — ZERO fuzzy grey halo!)
    mat_suit       = make_pbr_mat("ProfXSuitJacket", "#1e283a", metallic=0.01, roughness=0.78, coat=0.0, sheen=0.0, specular=0.20, mobile_mat_type=0)
    mat_suit_lapel = make_pbr_mat("ProfXSuitLapel",  "#172030", metallic=0.01, roughness=0.74, coat=0.0, sheen=0.0, specular=0.22, mobile_mat_type=0)
    mat_shoe       = make_pbr_mat("ProfXDressShoe",  "#161920", metallic=0.04, roughness=0.58, coat=0.0, sheen=0.0, specular=0.26, mobile_mat_type=0)
    mat_shoe_sole  = make_pbr_mat("ProfXShoeSole",   "#0d0f14", metallic=0.02, roughness=0.82, coat=0.0, sheen=0.0, specular=0.18, mobile_mat_type=0)
    mat_shirt_cuff = make_pbr_mat("ProfXShirtCuff",  "#f2f5fa", metallic=0.0,  roughness=0.76, coat=0.0, sheen=0.0, specular=0.20, mobile_mat_type=0)

    # Hoverchair & Psychic Materials
    mat_chair_gold   = make_pbr_mat("HoverChairGold",   "#e5b32a", metallic=0.86, roughness=0.24, coat=0.24, mobile_mat_type=1)
    mat_chair_gold_d = make_pbr_mat("HoverChairGoldD",  "#b58518", metallic=0.84, roughness=0.30, coat=0.18, mobile_mat_type=1)
    mat_cushion      = make_pbr_mat("HoverChairPad",    "#182234", metallic=0.02, roughness=0.72, coat=0.0,  specular=0.22, mobile_mat_type=0)
    mat_console      = make_pbr_mat("HoverChairPanel",  "#1a212e", metallic=0.18, roughness=0.56, coat=0.0,  specular=0.28, mobile_mat_type=0)
    mat_chrome       = make_pbr_mat("HoverChairChrome", "#dce4ee", metallic=0.92, roughness=0.20, coat=0.28, mobile_mat_type=1)
    mat_x_black      = make_pbr_mat("HoverXBlack",      "#141820", metallic=0.55, roughness=0.34, coat=0.12, mobile_mat_type=1)
    mat_x_red        = make_pbr_mat("HoverXRed",        "#cc1d28", metallic=0.35, roughness=0.32, coat=0.18, mobile_mat_type=1)
    mat_led_cyan     = make_pbr_mat("HoverLED",         "#2be2ff", metallic=0.0,  roughness=0.16, emission_hex="#22dcff", emission_strength=2.6, mobile_mat_type=3)
    mat_repulsor     = make_pbr_mat("HoverRepulsor",    "#1ecbe8", metallic=0.0,  roughness=0.18, emission_hex="#1ac4e6", emission_strength=1.7, alpha=0.46, mobile_mat_type=4)
    mat_psi_cyan     = make_pbr_mat("ProfXPsiCyan",     "#3be3ff", metallic=0.0,  roughness=0.16, emission_hex="#34dcff", emission_strength=2.0, alpha=0.48, mobile_mat_type=4)
    mat_psi_gold     = make_pbr_mat("ProfXPsiGold",     "#fbcf33", metallic=0.0,  roughness=0.16, emission_hex="#f5be18", emission_strength=1.9, alpha=0.46, mobile_mat_type=4)
    mat_plinth       = make_pbr_mat("ProfXPlinth",      "#202736", metallic=0.22, roughness=0.68, coat=0.0,  mobile_mat_type=0)

    # 3. Low Dress Shoes (`top_z=0.14`!), Crisp Tailored Suit Jacket & CAD-Smooth Sculpted Suit Lapels/Collar!
    hero.build_fitted_boots(
        "ProfXShoes",
        mat_shoe,
        top_z=0.14,
        cuff_flare=0.002,
        sole_mat=mat_shoe_sole,
    )

    # Clean tailored suit jacket cuffs & shoulder-sleeve structure (zero ragged V-cutout edge!)
    def _jacket_pred(rx, ry, rz, fs):
        if fs in FS_HEAD_ALL or fs in FS_HAND_L_ALL or fs in FS_HAND_R_ALL:
            return False
        if fs in (20, 21) and rz >= 0.928:
            return True
        if fs in (11, 12) and rz >= 0.928:
            return True
        if fs in (1, 19, 18) and 0.855 <= rz <= 1.385:
            # Leave clean wide chest V clear underneath the smooth CAD-tailored lapels!
            if ry < -0.020 and rz > 1.135:
                t_v = max(0.0, min(1.0, (rz - 1.135) / (1.385 - 1.135)))
                v_hw = 0.022 + 0.075 * (t_v ** 0.92)
                if abs(rx) < v_hw:
                    return False
            if rz > 1.368 and abs(rx) < 0.095:
                return False
            return True
        return False

    hero.extract_shell(
        "ProfXSuitJacket",
        _jacket_pred,
        mat_suit,
        offset=0.0042,
        thickness=0.0055,
        smooth_iters=3,
    )

    # Crisp CAD-smooth tailored suit lapels + wrap-around blazer collar projected directly onto chest surface!
    lapel_pts = []
    n_arm = 7
    for i in range(n_arm):
        t = i / float(n_arm - 1)
        z = (1.148 + t * (1.384 - 1.148)) * hs
        x = -(0.020 + 0.066 * (t ** 0.90)) * hs
        lapel_pts.append(Vector((x, -0.18 * hs, z)))
    for k in range(1, 6):
        a = math.radians(-70.0 + k * (140.0 / 6.0))
        x = math.sin(a) * 0.092 * hs
        y = math.cos(a) * 0.092 * hs
        lapel_pts.append(Vector((x, y, 1.392 * hs)))
    for i in range(n_arm - 1, -1, -1):
        t = i / float(n_arm - 1)
        z = (1.148 + t * (1.384 - 1.148)) * hs
        x = (0.020 + 0.066 * (t ** 0.90)) * hs
        lapel_pts.append(Vector((x, -0.18 * hs, z)))

    _build_body_conformed_strap(
        "ProfXSuitLapels",
        hero,
        lapel_pts,
        strap_width=0.044 * hs,
        strap_thick=0.0075 * hs,
        offset=0.0062 * hs,
        mat=mat_suit_lapel,
        closed=False,
        filter_fs={1},
    )

    # Subtle crisp white shirt cuff peeking at each wrist
    hero.extract_shell(
        "ProfXShirtCuffs",
        lambda rx, ry, rz, fs: (fs in (11, 12)) and (0.892 <= rz <= 0.928),
        mat_shirt_cuff,
        offset=0.0032,
        thickness=0.0038,
        smooth_iters=2,
    )

    # 4. SEATED TELEPATHIC FOCUS POSE (Upright in Hoverchair, Left Hand on Console, Right Fingers Lifted to Right Temple!)
    pose_angles = {
        "pelvis": ( 0, -4,  0),
        "spine":  (-2, -2,  0),
        "chest":  (-2, -2,  0),
        "neck":   ( 2,  4,  0),
        "head":   ( 1,  6,  0),
    }
    ik_targets = {
        "leg.L": {
            "target": ( 0.118 * hs, -0.375 * hs, 0.435 * hs),
            "pole":   ( 0.145 * hs, -0.960 * hs, 0.795 * hs),
        },
        "leg.R": {
            "target": (-0.118 * hs, -0.375 * hs, 0.435 * hs),
            "pole":   (-0.145 * hs, -0.960 * hs, 0.795 * hs),
        },
        "arm.L": {
            "target": ( 0.275 * hs, -0.255 * hs, 0.985 * hs),
            "pole":   ( 0.365 * hs,  0.220 * hs, 0.975 * hs),
            "hand_euler": (8, 0, -10),
        },
        # Raised right wrist higher & slightly closer to temple so his pointing fingers sit RIGHT at temple height!
        "arm.R": {
            "target": (-0.205 * hs, -0.145 * hs, 1.525 * hs),
            "pole":   (-0.460 * hs, -0.045 * hs, 1.210 * hs),
            "hand_euler": (12, 0, -16),
        },
    }
    bones = hero.pose_and_finalize(
        pose_angles=pose_angles,
        target_scale=0.86,
        floor_z=0.34,
        ik_targets=ik_targets,
        level_feet={"L": -4.0, "R": -4.0},
        hand_twists={"L": 44.0, "R": -18.0},
    )

    # 5. MEASURE EXACT POSED SEATED ANATOMY SO GOLDEN HOVERCHAIR HUGS HIM WITH ZERO CLIPPING / ZERO GAPS!
    pel_h = bones["pelvis"]["head"]
    chest_t = bones["chest"]["tail"]
    head_h = bones["head"]["head"]
    knee_L = bones["shin.L"]["head"]
    knee_R = bones["shin.R"]["head"]
    wr_L = bones["hand.L"]["head"]
    hd_L = bones["hand.L"]["tail"]

    body_pts = [v.co for v in hero.body.data.vertices]
    seat_pts = [p for p in body_pts if (pel_h.z - 0.14 < p.z < pel_h.z + 0.08) and (knee_L.y - 0.02 < p.y < pel_h.y + 0.15) and (abs(p.x) < 0.24)]
    back_pts = [p for p in body_pts if (pel_h.z < p.z < chest_t.z) and (abs(p.x) < 0.20) and (p.y > pel_h.y)]
    shoe_bounds = hero.get_posed_mesh_bounds(lambda n: "profxs" in n.lower() or "sole" in n.lower() or "bootfoot" in n.lower())
    hand_L_pts = [v.co for vi, v in enumerate(hero.body.data.vertices) if (hero.vert_fs[vi] & FS_HAND_L_ALL)]
    farm_L_pts = [v.co for vi, v in enumerate(hero.body.data.vertices) if (12 in hero.vert_fs[vi])]

    seat_top_z = (min(p.z for p in seat_pts) + 0.006) if seat_pts else (pel_h.z - 0.085)
    back_front_y = (max(p.y for p in back_pts) + 0.008) if back_pts else (pel_h.y + 0.115)
    chair_cx = (pel_h.x + (knee_L.x + knee_R.x) * 0.5) * 0.5
    # Slight clearance behind calves/knees so golden front hull lip never grazes trousers
    chair_front_y = min(knee_L.y, knee_R.y) + 0.062
    chair_rear_y = back_front_y + 0.085
    foot_min_z = shoe_bounds["min"].z
    foot_front_y = shoe_bounds["min"].y
    foot_back_y = shoe_bounds["max"].y

    arm_L_all = hand_L_pts + farm_L_pts
    armrest_top_z = (min(p.z for p in arm_L_all) + 0.002) if arm_L_all else (wr_L.z - 0.032)
    armrest_top_z = max(seat_top_z + 0.145, min(seat_top_z + 0.235, armrest_top_z))

    # 6. SCULPT SLEEK RETRO-FUTURISTIC GOLDEN X-MEN HOVERCHAIR!
    chair_objs = []
    half_inner_w = 0.205

    # 6a. Contoured Padded Dark-Navy Seat Cushion
    bm_sc = bmesh.new()
    s_y0 = chair_front_y - 0.010
    s_y1 = back_front_y + 0.030
    s_z0 = seat_top_z - 0.058
    s_z1 = seat_top_z + 0.002
    n_sy = 8
    sc_rings = []
    for i in range(n_sy + 1):
        t = i / float(n_sy)
        yy = s_y0 + (s_y1 - s_y0) * t
        tuft = 0.006 * abs(math.sin(t * math.pi * 3.0))
        hw = half_inner_w * (0.94 + 0.06 * math.sin(t * math.pi))
        z_hi = s_z1 + tuft - 0.010 * (1.0 - t) ** 2
        sc_rings.append([
            bm_sc.verts.new(Vector((chair_cx - hw,        yy, s_z0))),
            bm_sc.verts.new(Vector((chair_cx + hw,        yy, s_z0))),
            bm_sc.verts.new(Vector((chair_cx + hw * 0.96, yy, z_hi))),
            bm_sc.verts.new(Vector((chair_cx,             yy, z_hi + 0.005))),
            bm_sc.verts.new(Vector((chair_cx - hw * 0.96, yy, z_hi))),
        ])
    for i in range(n_sy):
        a, b = sc_rings[i], sc_rings[i + 1]
        for k in range(5):
            nk = (k + 1) % 5
            bm_sc.faces.new((a[k], a[nk], b[nk], b[k]))
    bm_sc.faces.new(list(reversed(sc_rings[0])))
    bm_sc.faces.new(sc_rings[-1])
    chair_objs.append(_make_bmesh_obj("HoverChair_SeatCushion", bm_sc, mat_cushion, smooth=True))

    # 6b. Contoured Padded Dark-Navy Backrest Cushion
    bm_bc = bmesh.new()
    bk_z0 = seat_top_z - 0.010
    bk_z1 = chest_t.z + 0.055
    n_bz = 9
    bc_rings = []
    for i in range(n_bz + 1):
        t = i / float(n_bz)
        zz = bk_z0 + (bk_z1 - bk_z0) * t
        hw = half_inner_w * (0.96 - 0.14 * (t ** 1.4))
        y_f = back_front_y + 0.018 * (t ** 1.3) - 0.008 * math.sin(t * math.pi) - 0.005 * abs(math.sin(t * math.pi * 4.0))
        y_b = y_f + 0.048
        bc_rings.append([
            bm_bc.verts.new(Vector((chair_cx - hw,        y_b, zz))),
            bm_bc.verts.new(Vector((chair_cx + hw,        y_b, zz))),
            bm_bc.verts.new(Vector((chair_cx + hw * 0.94, y_f - 0.014, zz))),
            bm_bc.verts.new(Vector((chair_cx,             y_f, zz))),
            bm_bc.verts.new(Vector((chair_cx - hw * 0.94, y_f - 0.014, zz))),
        ])
    for i in range(n_bz):
        a, b = bc_rings[i], bc_rings[i + 1]
        for k in range(5):
            nk = (k + 1) % 5
            bm_bc.faces.new((a[k], a[nk], b[nk], b[k]))
    bm_bc.faces.new(list(reversed(bc_rings[0])))
    bm_bc.faces.new(bc_rings[-1])
    chair_objs.append(_make_bmesh_obj("HoverChair_BackCushion", bm_bc, mat_cushion, smooth=True))

    # 6c. Iconic Curved Metallic-Gold Under-Hull & Aerodynamic Cradle Shell
    bm_hull = bmesh.new()
    hull_z_bot = seat_top_z - 0.175
    hull_y_f = chair_front_y - 0.032
    hull_y_b = chair_rear_y + 0.040
    y_stations = [
        (0.00, 0.195, 0.135, 0.055, seat_top_z - 0.020),
        (0.14, 0.258, 0.185, 0.018, seat_top_z + 0.032),
        (0.35, 0.278, 0.215, 0.000, armrest_top_z - 0.018),
        (0.62, 0.284, 0.215, 0.000, armrest_top_z - 0.012),
        (0.84, 0.268, 0.188, 0.018, armrest_top_z + 0.012),
        (1.00, 0.210, 0.132, 0.055, seat_top_z + 0.080),
    ]
    h_rings = []
    for ty, hwt, hwb, zbo, ztp in y_stations:
        yy = hull_y_f + (hull_y_b - hull_y_f) * ty
        zb = hull_z_bot + zbo
        zm = (zb + ztp) * 0.52
        hwm = max(hwt, hwb) * 1.04
        pts_sec = [
            Vector((chair_cx - hwb * 0.65, yy, zb)),
            Vector((chair_cx + hwb * 0.65, yy, zb)),
            Vector((chair_cx + hwm,        yy, zm)),
            Vector((chair_cx + hwt,        yy, ztp)),
            Vector((chair_cx + hwt * 0.72, yy, seat_top_z - 0.034)),
            Vector((chair_cx - hwt * 0.72, yy, seat_top_z - 0.034)),
            Vector((chair_cx - hwt,        yy, ztp)),
            Vector((chair_cx - hwm,        yy, zm)),
        ]
        h_rings.append([bm_hull.verts.new(p) for p in pts_sec])
    for i in range(len(h_rings) - 1):
        a, b = h_rings[i], h_rings[i + 1]
        for k in range(8):
            nk = (k + 1) % 8
            bm_hull.faces.new((a[k], a[nk], b[nk], b[k]))
    bm_hull.faces.new(list(reversed(h_rings[0])))
    bm_hull.faces.new(h_rings[-1])
    chair_objs.append(_make_bmesh_obj("HoverChair_GoldHull", bm_hull, mat_chair_gold, smooth=True))

    # 6d. High Contoured Curved Metallic-Gold Backrest Shell + Bold Embossed Black-and-Red 'X' Crest
    bm_bk = bmesh.new()
    bk_shell_z0 = seat_top_z - 0.075
    bk_shell_z1 = chest_t.z + 0.105
    u_s, v_s = 14, 10
    grid_bk = []
    for iv in range(v_s + 1):
        tv = iv / float(v_s)
        zz = bk_shell_z0 + (bk_shell_z1 - bk_shell_z0) * tv
        hw_bk = 0.258 * (1.0 + 0.07 * math.sin(tv * math.pi * 0.85) - 0.28 * (tv ** 2.4))
        y_center = back_front_y + 0.056 + 0.036 * (tv ** 1.25) - 0.015 * math.sin(tv * math.pi)
        row = []
        for iu in range(u_s + 1):
            tu = (iu / float(u_s)) * 2.0 - 1.0
            x_p = chair_cx + tu * hw_bk
            y_wrap = y_center - 0.072 * (tu * tu) * (1.0 - 0.40 * tv)
            z_crown = zz - 0.028 * (tu * tu) * (tv ** 2.0)
            row.append(bm_bk.verts.new(Vector((x_p, y_wrap, z_crown))))
        grid_bk.append(row)
    for iv in range(v_s):
        for iu in range(u_s):
            bm_bk.faces.new((grid_bk[iv][iu], grid_bk[iv][iu + 1], grid_bk[iv + 1][iu + 1], grid_bk[iv + 1][iu]))
    o_bk_shell = _make_bmesh_obj("HoverChair_GoldBackrest", bm_bk, mat_chair_gold, smooth=True)
    sol_bk = o_bk_shell.modifiers.new("Solidify", 'SOLIDIFY')
    sol_bk.thickness = 0.038
    sol_bk.offset = 1.0
    sol_bk.use_rim = True
    sol_bk.use_even_offset = False
    apply_modifiers(o_bk_shell)
    set_smooth(o_bk_shell)
    chair_objs.append(o_bk_shell)

    crest_z = bk_shell_z0 + (bk_shell_z1 - bk_shell_z0) * 0.56
    crest_y = back_front_y + 0.056 + 0.036 * (0.56 ** 1.25) - 0.015 * math.sin(0.56 * math.pi) + 0.042
    chair_objs.extend(_build_x_emblem_badge(
        "HoverChair_BackXCrest",
        Vector((chair_cx, crest_y, crest_z)),
        Vector((0.0, 1.0, 0.08)),
        Vector((0.0, 0.0, 1.0)),
        radius=0.118,
        thickness=0.022,
        mat_ring=mat_x_red,
        mat_back=mat_x_black,
        mat_x=mat_x_red,
    ))

    side_y_mid = (hull_y_f + hull_y_b) * 0.48
    side_z_mid = (hull_z_bot + armrest_top_z) * 0.50
    for sgn, s_lbl in ((1.0, "L"), (-1.0, "R")):
        chair_objs.extend(_build_x_emblem_badge(
            f"HoverChair_SideX_{s_lbl}",
            Vector((chair_cx + sgn * 0.292, side_y_mid, side_z_mid)),
            Vector((sgn, 0.0, 0.0)),
            Vector((0.0, 0.0, 1.0)),
            radius=0.072,
            thickness=0.018,
            mat_ring=mat_x_red,
            mat_back=mat_x_black,
            mat_x=mat_x_red,
        ))

    # 6e. Twin Sculpted Golden Armrest Consoles + Glowing Cyan Control LEDs
    arm_y_front = min(hd_L.y, wr_L.y) - 0.045
    arm_y_back = back_front_y + 0.055
    arm_len = arm_y_back - arm_y_front
    arm_y_mid = (arm_y_front + arm_y_back) * 0.5
    for sgn, s_lbl in ((1.0, "L"), (-1.0, "R")):
        ax_c = chair_cx + sgn * 0.258
        chair_objs.append(add_faceted_box(
            f"HoverChair_Armrest_{s_lbl}",
            Vector((ax_c, arm_y_mid, armrest_top_z - 0.024)),
            (0.096, arm_len, 0.048),
            None,
            mat_chair_gold,
            bevel=0.014,
            smooth=True,
        ))
        chair_objs.append(add_sphere_part(
            f"HoverChair_ArmNose_{s_lbl}",
            Vector((ax_c, arm_y_front + 0.008, armrest_top_z - 0.024)),
            0.046,
            mat_chair_gold,
            segs=14,
            rings=10,
            scale_vec=(1.02, 0.85, 0.52),
        ))
        panel_y = arm_y_front + 0.088
        chair_objs.append(add_faceted_box(
            f"HoverChair_Console_{s_lbl}",
            Vector((ax_c, panel_y, armrest_top_z + 0.001)),
            (0.064, 0.118, 0.010),
            None,
            mat_console,
            bevel=0.003,
            smooth=False,
        ))
        for bi, (bx_off, by_off, bsx, bsy) in enumerate([
            (-0.016, -0.032, 0.018, 0.010),
            ( 0.014, -0.032, 0.018, 0.010),
            ( 0.000, -0.006, 0.046, 0.014),
            (-0.014,  0.022, 0.014, 0.014),
            ( 0.014,  0.022, 0.014, 0.014),
        ]):
            chair_objs.append(add_faceted_box(
                f"HoverChair_LED_{s_lbl}_{bi}",
                Vector((ax_c + bx_off, panel_y + by_off, armrest_top_z + 0.0065)),
                (bsx, bsy, 0.005),
                None,
                mat_led_cyan,
                bevel=0.001,
                smooth=False,
            ))

    # 6f. Sleek Curved Front Leg-Rest Struts & Footrest Tray directly beneath Dress Shoes
    tray_z = foot_min_z - 0.016
    tray_y_mid = (foot_front_y + foot_back_y) * 0.50
    tray_depth = max(0.165, (foot_back_y - foot_front_y) + 0.045)
    chair_objs.append(add_faceted_box(
        "HoverChair_FootTrayGold",
        Vector((chair_cx, tray_y_mid, tray_z)),
        (0.320, tray_depth, 0.026),
        rot_deg(-4.0, 0.0, 0.0),
        mat_chair_gold,
        bevel=0.008,
        smooth=True,
    ))
    chair_objs.append(add_faceted_box(
        "HoverChair_FootTrayPad",
        Vector((chair_cx, tray_y_mid, tray_z + 0.011)),
        (0.282, tray_depth * 0.84, 0.008),
        rot_deg(-4.0, 0.0, 0.0),
        mat_console,
        bevel=0.002,
        smooth=False,
    ))
    bm_st = bmesh.new()
    for sgn in (-1.0, 1.0):
        p0 = Vector((chair_cx + sgn * 0.215, chair_front_y + 0.035, seat_top_z - 0.085))
        p1 = Vector((chair_cx + sgn * 0.205, chair_front_y - 0.020, (seat_top_z + tray_z) * 0.54))
        p2 = Vector((chair_cx + sgn * 0.175, tray_y_mid + tray_depth * 0.34, tray_z + 0.085))
        p3 = Vector((chair_cx + sgn * 0.148, tray_y_mid + tray_depth * 0.18, tray_z + 0.004))
        pts_s = [_bezier3(p0, p1, p2, p3, k / 10.0) for k in range(11)]
        rads_s = [0.026 - 0.008 * (k / 10.0) for k in range(11)]
        _loft_tube(bm_st, pts_s, rads_s, segs=10, aspect_x=0.72, aspect_y=1.25)
    p_a0 = Vector((chair_cx, chair_front_y + 0.055, seat_top_z - 0.095))
    p_a1 = Vector((chair_cx, chair_front_y + 0.015, (seat_top_z + tray_z) * 0.50))
    p_a2 = Vector((chair_cx, tray_y_mid + tray_depth * 0.42, tray_z + 0.006))
    _loft_tube(bm_st, [p_a0, p_a1, p_a2], [0.145, 0.125, 0.115], segs=10, aspect_x=0.28, aspect_y=1.0)
    chair_objs.append(_make_bmesh_obj("HoverChair_LegStruts", bm_st, mat_chair_gold_d, smooth=True))

    # 6g. Gleaming Chrome Anti-Grav Turbine Ring + Glowing Cyan Repulsor Cone + Sleek Tech Plinth
    turb_cx = chair_cx
    turb_cy = hull_y_f * 0.45 + hull_y_b * 0.55
    turb_z = hull_z_bot - 0.028

    chair_objs.append(add_faceted_cylinder(
        "HoverChair_TurbineOuter",
        Vector((turb_cx, turb_cy, turb_z)),
        0.195, 0.228, 0.068, None, mat_chrome, segs=28, bevel=0.008, smooth=True,
    ))
    chair_objs.append(add_faceted_cylinder(
        "HoverChair_TurbineGoldRim",
        Vector((turb_cx, turb_cy, turb_z + 0.026)),
        0.236, 0.242, 0.022, None, mat_chair_gold, segs=28, bevel=0.004, smooth=True,
    ))
    chair_objs.append(add_faceted_cylinder(
        "HoverChair_TurbineGlowCore",
        Vector((turb_cx, turb_cy, turb_z - 0.032)),
        0.158, 0.172, 0.024, None, mat_led_cyan, segs=24, bevel=0.003, smooth=True,
    ))
    for fi in range(12):
        ang = fi * (2.0 * math.pi / 12.0)
        fx = turb_cx + math.cos(ang) * 0.212
        fy = turb_cy + math.sin(ang) * 0.212
        chair_objs.append(add_faceted_box(
            f"HoverChair_TurbineFin_{fi}",
            Vector((fx, fy, turb_z)),
            (0.032, 0.012, 0.056),
            rot_deg(0.0, 0.0, math.degrees(ang)),
            mat_chrome,
            bevel=0.002,
            smooth=False,
        ))

    plinth_h = 0.048
    chair_objs.append(add_faceted_cylinder(
        "ProfX_TechPlinth",
        Vector((turb_cx, turb_cy, plinth_h * 0.5)),
        0.392, 0.376, plinth_h, None, mat_plinth, segs=28, bevel=0.008, smooth=False,
    ))
    chair_objs.append(add_faceted_cylinder(
        "ProfX_TechPlinthGoldTrim",
        Vector((turb_cx, turb_cy, plinth_h - 0.006)),
        0.382, 0.378, 0.012, None, mat_chair_gold_d, segs=28, bevel=0.002, smooth=True,
    ))
    chair_objs.append(add_faceted_cylinder(
        "ProfX_TechPlinthGlowPad",
        Vector((turb_cx, turb_cy, plinth_h + 0.003)),
        0.240, 0.228, 0.008, None, mat_led_cyan, segs=24, bevel=0.002, smooth=True,
    ))

    cone_z0 = plinth_h + 0.002
    cone_z1 = turb_z - 0.022
    cone_h = max(0.08, cone_z1 - cone_z0)
    chair_objs.append(add_faceted_cylinder(
        "HoverChair_RepulsorCone",
        Vector((turb_cx, turb_cy, (cone_z0 + cone_z1) * 0.5)),
        0.232, 0.148, cone_h, None, mat_repulsor, segs=28, bevel=0.0, smooth=True,
    ))
    for ri, (rf, r_rad) in enumerate([(0.30, 0.245), (0.68, 0.205)]):
        rz_p = cone_z0 + cone_h * rf
        chair_objs.append(_build_torus_ribbon(
            f"HoverChair_RepulsorRing_{ri}",
            Vector((turb_cx, turb_cy, rz_p)),
            r_rad, 0.012, 0.006, rot_deg(0.0, 0.0, 0.0), mat_psi_cyan, segs=32, wave_amp=0.004,
        ))

    # 7. DELICATE CONCENTRIC TELEPATHIC PSYCHIC AURA RINGS RADIATING NEAR HIS RIGHT TEMPLE!
    head_r_pts = [
        v.co for vi, v in enumerate(hero.body.data.vertices)
        if (hero.vert_fs[vi] & FS_HEAD_ALL) and v.co.x < head_h.x - 0.045
    ]
    eye_r_c = sum((v.co for v in hero.eye_r.data.vertices), Vector()) / max(1, len(hero.eye_r.data.vertices))
    temple_x = min((p.x for p in head_r_pts), default=head_h.x - 0.075)
    temple_pos = Vector((temple_x - 0.032, eye_r_c.y + 0.006, eye_r_c.z + 0.012))

    psi_rot = rot_deg(12.0, 74.0, -24.0)
    for ri, (rad, bw, bt, d_out, mat_p, arc_f) in enumerate([
        (0.048, 0.0055, 0.0032, 0.000, mat_psi_gold, 1.00),
        (0.082, 0.0062, 0.0032, 0.026, mat_psi_cyan, 0.92),
        (0.118, 0.0055, 0.0030, 0.054, mat_psi_gold, 0.84),
    ]):
        rc = temple_pos + Vector((-d_out, -d_out * 0.30, d_out * 0.14))
        chair_objs.append(_build_torus_ribbon(
            f"ProfX_PsychicRing_{ri}",
            rc, rad, bw, bt, psi_rot @ rot_deg(0.0, 0.0, ri * 38.0),
            mat_p, segs=32, arc_frac=arc_f, wave_amp=0.0025,
        ))

    for obj in chair_objs:
        hero.add_post_prop(obj)

    _shift_all_xy(hero.all_objs, -turb_cx, -turb_cy)
    ground_scene_objects(hero.all_objs, 0.0)

    hr_tail = bones["hand.R"]["tail"] - Vector((turb_cx, turb_cy, 0.0))
    print(f"[PROF X CHECK] Right hand tail={hr_tail}, temple_local={(temple_pos - Vector((turb_cx, turb_cy, 0.0)))}")

    _report_mesh_stats("hero_professor_x", hero.all_objs)
    export_hero_dual("hero_professor_x", hero.all_objs, models_dir, mobile_dir, mobile_target_tris=1850)
    if audit_dir:
        render_hero_verification_sheet(
            "hero_professor_x",
            os.path.join(models_dir, "hero_professor_x.glb"),
            os.path.join(audit_dir, "hero_professor_x_sheet.png"),
            base_glb_path=os.path.join(models_dir, "clix_base.glb"),
        )


# ===========================================================================
# 2. CYCLOPS — Scott Summers (90s Jim Lee X-Men Field Leader)
# ===========================================================================
def build_hero_cyclops(models_dir, mobile_dir, audit_dir=None):
    hero = StudioHero(
        archetype="heroic",
        height_mult=1.01,
        hand_styles={"L": "fist", "R": "point"},
        expression={"brow": 0.6},
    )
    hs = hero.total_scale

    # 1. Crisp 1024x1024 UV-Painted 90s Jim Lee Royal-Blue Bodysuit, Yellow Trunks, Open-Top Cowl & Lower Face
    c_blue    = hex_rgb01("#164096")
    c_blue_d  = hex_rgb01("#0d2a68")
    c_blue_hi = hex_rgb01("#2052b4")
    c_yellow  = hex_rgb01("#ebb924")
    c_yell_s  = hex_rgb01("#c99714")
    c_skin    = hex_rgb01("#e3b492")
    c_skin_s  = hex_rgb01("#c68e6e")
    c_lip     = hex_rgb01("#b26d5e")
    c_hair    = hex_rgb01("#5a361e")

    def paint_cyclops(X, Y, Z, NY, FS):
        rgb = np.empty(X.shape + (3,), dtype=np.float32)
        rgb[:] = c_blue
        ax = np.abs(X)

        side_seam = (Z > 0.96) & (Z < 1.32) & (ax > 0.135) & (np.abs(Y) < 0.045)
        rgb[side_seam] = c_blue_d
        chest_hi = (Z > 1.18) & (Z < 1.33) & (Y < -0.05) & (NY < -0.25) & (ax < 0.13)
        rgb[chest_hi] = c_blue * 0.65 + c_blue_hi * 0.35

        # Classic 90s Jim Lee bright yellow trunks with heroic V-cut leg lines
        is_pelvis_zone = (Z >= 0.72) & (Z <= 0.965) & (ax < 0.22)
        v_cut_z = np.where(Y < 0.01, 0.760 + 0.62 * np.clip(ax - 0.045, 0.0, 0.22), 0.750 + 0.42 * np.clip(ax - 0.065, 0.0, 0.20))
        trunks = is_pelvis_zone & (Z >= v_cut_z)
        rgb[trunks] = c_yellow
        trunk_border = is_pelvis_zone & (np.abs(Z - v_cut_z) < 0.008)
        rgb[trunk_border] = c_yell_s

        # Bright yellow underpaint for boots & gloves
        rgb[Z < 0.365] = c_yellow
        is_gloves = np.isin(FS, list(FS_HAND_L_ALL | FS_HAND_R_ALL)) | (np.isin(FS, [11, 12]) & (Z < 0.995))
        rgb[is_gloves] = c_yellow

        # Open-crown cowl head: royal-blue cowl on sides/jaw/neck/back, warm brown crown under hair,
        # razor-clean fair-skin lower face & chin cutout!
        is_head = np.isin(FS, list(FS_HEAD_ALL))
        open_crown = is_head & (Z > 1.600) & (Y > -0.132)
        rgb[open_crown] = c_hair

        front_face = is_head & (Y < -0.050)
        lower_face = front_face & (Z < 1.564 - 0.20 * ax) & (Z > 1.440) & (ax < 0.062)
        eye_band = front_face & (Z >= 1.552) & (Z <= 1.592) & (ax < 0.056)
        rgb[lower_face | eye_band] = c_skin

        jaw_sh = lower_face & (Z < 1.476) & (ax > 0.022)
        rgb[jaw_sh] = rgb[jaw_sh] * 0.85 + c_skin_s * 0.15
        lips = (FS == 8) & (Y < -0.104)
        rgb[lips] = c_skin * 0.36 + c_lip * 0.64

        cowl_edge = front_face & (Z > 1.440) & (Z < 1.565) & (ax >= 0.060) & (ax < 0.070)
        rgb[cowl_edge] = c_blue_d

        return rgb

    hero.paint_body_uv_texture("hero_cyclops", paint_cyclops, res=1024, roughness=0.72, metallic=0.0, coat=0.0, mobile_mat_type=0)
    hero.paint_eyeballs(glow_hex="#c80814", glow_strength=1.2)

    # 2. PBR Materials (Rich saturated ruby-crimson lens under AgX, matte comic cloth/leather/hair!)
    mat_yellow_lth = make_pbr_mat("CyclopsYellow",     "#ebb924", metallic=0.02, roughness=0.62, coat=0.0,  specular=0.25, mobile_mat_type=0)
    mat_yellow_str = make_pbr_mat("CyclopsStrap",      "#e2ab1c", metallic=0.02, roughness=0.64, coat=0.0,  specular=0.24, mobile_mat_type=0)
    mat_dark_sole  = make_pbr_mat("CyclopsSole",       "#151922", metallic=0.04, roughness=0.82, coat=0.0,  specular=0.20, mobile_mat_type=0)
    mat_brown_hair = make_pbr_mat("CyclopsHair",       "#5a361e", metallic=0.0,  roughness=0.76, coat=0.0,  specular=0.20, mobile_mat_type=0)
    mat_visor_gold = make_pbr_mat("CyclopsVisorGold",  "#e8b732", metallic=0.90, roughness=0.20, coat=0.26, mobile_mat_type=1)
    # Rich saturated glowing ruby-crimson under AgX (NOT washed-out salmon pink!)
    mat_ruby_lens  = make_pbr_mat("CyclopsRubyLens",   "#d90818", metallic=0.0,  roughness=0.14, emission_hex="#e80816", emission_strength=1.85, mobile_mat_type=3)
    mat_x_red      = make_pbr_mat("CyclopsXRed",       "#d01e2b", metallic=0.38, roughness=0.30, coat=0.18, mobile_mat_type=1)
    mat_x_black    = make_pbr_mat("CyclopsXBlack",     "#131720", metallic=0.60, roughness=0.32, coat=0.14, mobile_mat_type=1)

    # 3. Bright Yellow Fitted Superhero Boots & Flared Gauntlet Gloves
    hero.build_fitted_boots(
        "CyclopsBoots",
        mat_yellow_lth,
        top_z=0.375,
        cuff_flare=0.018,
        sole_mat=mat_dark_sole,
    )
    hero.extract_shell(
        "CyclopsGloves",
        lambda rx, ry, rz, fs: (fs in FS_HAND_L_ALL) or (fs in FS_HAND_R_ALL) or ((fs in (11, 12)) and rz < 1.005),
        mat_yellow_lth,
        offset=0.0045,
        thickness=0.0075,
        cuff_z_band=(0.955, 1.005),
        cuff_flare=0.016,
        smooth_iters=2,
    )

    # 4. CRISP CAD-SMOOTH 90s JIM LEE YELLOW LEATHER CHEST HARNESS, WAIST BELT, POUCHES & THIGH STRAP!
    # 4a. Utility Waist Belt (clean smooth horizontal band)
    hero.extract_shell(
        "CyclopsBelt",
        lambda rx, ry, rz, fs: (0.938 <= rz <= 0.996) and (abs(rx) < 0.21) and (fs in (1, 18, 19)),
        mat_yellow_str,
        offset=0.0085,
        thickness=0.012,
        smooth_iters=3,
    )

    # 4b. Razor-Sharp Horizontal Chest Harness Strap projected 360° smoothly onto torso (strictly BELOW armpit so ZERO crease!)
    horiz_pts = []
    n_h = 36
    for k in range(n_h):
        ang = 2.0 * math.pi * k / n_h
        horiz_pts.append(Vector((math.sin(ang) * 0.28 * hs, -math.cos(ang) * 0.22 * hs, 1.206 * hs)))
    _build_body_conformed_strap(
        "CyclopsChestStrap_Horiz",
        hero,
        horiz_pts,
        strap_width=0.044 * hs,
        strap_thick=0.011 * hs,
        offset=0.006 * hs,
        mat=mat_yellow_str,
        closed=True,
        filter_fs={1, 19},
    )

    # 4c. Razor-Sharp Diagonal Bandolier Harness Strap wrapping from Left Shoulder (+X) across Chest -> Right Hip (-X) & Back!
    diag_pts = []
    # Front leg: right hip belt (-0.11, -0.18, 0.97) -> left collarbone/shoulder (+0.11, -0.18, 1.38)
    for k in range(14):
        t = k / 13.0
        x = (-0.115 + 0.230 * t) * hs
        z = (0.972 + 0.415 * t) * hs
        diag_pts.append(Vector((x, -0.24 * hs, z)))
    # Over top of left trapezius/shoulder
    for k in range(1, 5):
        t = k / 5.0
        ang = math.radians(-80.0 + 160.0 * t)
        y = math.sin(ang) * 0.14 * hs
        z = (1.392 + 0.032 * math.cos(ang)) * hs
        diag_pts.append(Vector((0.115 * hs, y, z)))
    # Back leg: left shoulder blade (+0.11, +0.20, 1.38) -> right rear hip belt (-0.11, +0.20, 0.97)
    for k in range(14):
        t = k / 13.0
        x = (0.115 - 0.230 * t) * hs
        z = (1.385 - 0.413 * t) * hs
        diag_pts.append(Vector((x, 0.24 * hs, z)))
    # Wrap cleanly around right waist hip side to close the diagonal loop!
    for k in range(1, 5):
        t = k / 5.0
        ang = math.radians(15.0 + 150.0 * t)
        x = (-0.115 - 0.095 * math.sin(ang)) * hs
        y = (0.16 * math.cos(ang)) * hs
        diag_pts.append(Vector((x, y, 0.972 * hs)))

    _build_body_conformed_strap(
        "CyclopsChestStrap_Diag",
        hero,
        diag_pts,
        strap_width=0.048 * hs,
        strap_thick=0.012 * hs,
        offset=0.007 * hs,
        mat=mat_yellow_str,
        closed=True,
        filter_fs={1, 19, 18},
    )

    # 4d. Razor-Sharp Continuous 360° Yellow Thigh Strap on Right Thigh + Flush Tactical Pouch!
    thigh_r_pts = [
        v.co for vi, v in enumerate(hero.body.data.vertices)
        if (23 in hero.vert_fs[vi]) and (0.58 * hs < v.co.z < 0.66 * hs)
    ]
    tr_cx = sum(p.x for p in thigh_r_pts) / max(1, len(thigh_r_pts))
    tr_cy = sum(p.y for p in thigh_r_pts) / max(1, len(thigh_r_pts))
    thigh_ring = [
        Vector((tr_cx + math.cos(2.0 * math.pi * k / 24.0) * 0.16 * hs, tr_cy + math.sin(2.0 * math.pi * k / 24.0) * 0.16 * hs, 0.620 * hs))
        for k in range(24)
    ]
    _build_body_conformed_strap(
        "CyclopsThighStrap",
        hero,
        thigh_ring,
        strap_width=0.044 * hs,
        strap_thick=0.010 * hs,
        offset=0.005 * hs,
        mat=mat_yellow_str,
        closed=True,
        filter_fs={23},
    )
    if thigh_r_pts:
        tr_min_x = min(p.x for p in thigh_r_pts)
        tr_pouch = add_faceted_box(
            "CyclopsThighPouch",
            Vector((tr_min_x - 0.014 * hs, tr_cy - 0.005 * hs, 0.620 * hs)),
            (0.028 * hs, 0.048 * hs, 0.062 * hs),
            None,
            mat_yellow_lth,
            bevel=0.006 * hs,
        )
        hero.attach_rigid_to_bone(tr_pouch, "thigh.R")

    # 4e. Belt Utility Pouches around hips
    belt_z = 0.968 * hs
    for ang_deg in (-62, -34, 34, 62, 152, -152):
        a = math.radians(ang_deg)
        px = math.sin(a) * 0.168 * hs
        py = -math.cos(a) * 0.130 * hs
        pouch = add_faceted_box(
            f"CyclopsBeltPouch_{ang_deg}",
            Vector((px, py, belt_z - 0.004 * hs)),
            (0.044 * hs, 0.032 * hs, 0.056 * hs),
            rot_deg(0, 0, -ang_deg),
            mat_yellow_lth,
            bevel=0.005 * hs,
        )
        hero.attach_rigid_to_bone(pouch, "pelvis")

    # 4f. Sculpted Metallic Red-and-Black Circular 'X' Buckles locked cleanly at Harness Intersection & Belt Center!
    # At z=1.206, diagonal strap is at x = -0.115 + 0.230 * ((1.206-0.972)/0.415) = +0.015*hs!
    chest_ix_x = 0.015 * hs
    chest_front_pts = [
        v.co for vi, v in enumerate(hero.body.data.vertices)
        if (1 in hero.vert_fs[vi]) and (1.17 * hs < v.co.z < 1.25 * hs) and (abs(v.co.x - chest_ix_x) < 0.04 * hs) and (v.co.y < -0.05 * hs)
    ]
    ch_y = (min(p.y for p in chest_front_pts) - 0.022 * hs) if chest_front_pts else (-0.162 * hs)
    for o_b in _build_x_emblem_badge(
        "CyclopsChestX",
        Vector((chest_ix_x, ch_y, 1.206 * hs)),
        Vector((0.05, -0.99, 0.04)),
        Vector((0.0, 0.0, 1.0)),
        radius=0.042 * hs,
        thickness=0.014 * hs,
        mat_ring=mat_x_red,
        mat_back=mat_x_black,
        mat_x=mat_x_red,
    ):
        hero.attach_rigid_to_bone(o_b, "chest")

    belt_front_pts = [
        v.co for vi, v in enumerate(hero.body.data.vertices)
        if (abs(v.co.z - belt_z) < 0.03 * hs) and (abs(v.co.x) < 0.04 * hs) and (v.co.y < -0.05 * hs)
    ]
    blt_y = (min(p.y for p in belt_front_pts) - 0.022 * hs) if belt_front_pts else (-0.142 * hs)
    for o_b in _build_x_emblem_badge(
        "CyclopsBeltX",
        Vector((0.0, blt_y, belt_z)),
        Vector((0.0, -1.0, 0.0)),
        Vector((0.0, 0.0, 1.0)),
        radius=0.044 * hs,
        thickness=0.016 * hs,
        mat_ring=mat_x_red,
        mat_back=mat_x_black,
        mat_x=mat_x_red,
    ):
        hero.attach_rigid_to_bone(o_b, "pelvis")

    # 5. Open-Crown Tousled Warm-Brown Comic Hair (sleek side-swept 90s Jim Lee locks — ZERO vertical sticks!)
    raw_hair_obj = build_sculpted_hair_shell(hero, "male_tousled_short", mat_brown_hair)
    # Trim HairCap_Short neatly above blue cowl rim (`rz > 1.596`) so blue cowl cleanly hugs sides & lower back!
    hair_cap_obj = bpy.data.objects.get("HairCap_Short")
    if hair_cap_obj is not None:
        bm_hc = bmesh.new()
        bm_hc.from_mesh(hair_cap_obj.data)
        del_f = [f for f in bm_hc.faces if (sum(v.co.z for v in f.verts) / len(f.verts)) < 1.596 * hs]
        if del_f:
            bmesh.ops.delete(bm_hc, geom=del_f, context='FACES')
            loose = [v for v in bm_hc.verts if not v.link_faces]
            if loose:
                bmesh.ops.delete(bm_hc, geom=loose, context='VERTS')
            bm_hc.normal_update()
            bm_hc.to_mesh(hair_cap_obj.data)
        bm_hc.free()
        hair_cap_obj.data.update()

    # Replace the vertical comb tufts on raw_hair_obj with cohesive low-profile side-swept Jim Lee tousled comic locks!
    hb = hero.get_head_bounds()
    hc = hb["center"]
    hw = hb["width"] * 0.5
    hd = hb["depth"] * 0.5
    hh = hb["height"]
    crown_z = hb["max_z"]
    brow_z = hb["eye_z"] + hh * 0.14
    front_y = hb["min_y"]

    if raw_hair_obj is not None:
        bm_sh = bmesh.new()
        # Cohesive swept-side comic hair layers hugging the open cowl crown smoothly!
        sweep_specs = [
            # (start_pt, mid_pt, end_pt, rads) — sweeping smoothly from right side-part (-X) across crown to left (+X) & back!
            (Vector((-hw * 0.62, front_y + hd * 0.34, brow_z + hh * 0.11)),
             Vector((-hw * 0.15, front_y + hd * 0.12, crown_z - hh * 0.01)),
             Vector(( hw * 0.58, front_y + hd * 0.36, brow_z + hh * 0.14)),
             [hw * 0.18, hw * 0.32, hw * 0.16]),
            (Vector((-hw * 0.52, hc.y - hd * 0.08, crown_z + hh * 0.01)),
             Vector(( hw * 0.05, front_y + hd * 0.28, crown_z + hh * 0.05)),
             Vector(( hw * 0.72, hc.y - hd * 0.02, crown_z - hh * 0.07)),
             [hw * 0.24, hw * 0.34, hw * 0.18]),
            (Vector((-hw * 0.68, hc.y + hd * 0.16, crown_z - hh * 0.03)),
             Vector(( hw * 0.00, hc.y + hd * 0.12, crown_z + hh * 0.05)),
             Vector(( hw * 0.76, hc.y + hd * 0.24, crown_z - hh * 0.08)),
             [hw * 0.22, hw * 0.34, hw * 0.18]),
            (Vector((-hw * 0.56, hc.y + hd * 0.44, crown_z - hh * 0.05)),
             Vector(( hw * 0.06, hc.y + hd * 0.52, crown_z + hh * 0.01)),
             Vector(( hw * 0.66, hc.y + hd * 0.50, crown_z - hh * 0.12)),
             [hw * 0.20, hw * 0.30, hw * 0.15]),
            # Iconic subtle heroic forward-swept brow wave swoop above visor!
            (Vector((-hw * 0.36, front_y + hd * 0.26, crown_z - hh * 0.03)),
             Vector(( hw * 0.12, front_y + hd * 0.04, brow_z + hh * 0.13)),
             Vector(( hw * 0.48, front_y + hd * 0.20, brow_z + hh * 0.06)),
             [hw * 0.16, hw * 0.24, hw * 0.08]),
            # Side-part counterbalance lock on right temple
            (Vector((-hw * 0.34, front_y + hd * 0.30, crown_z - hh * 0.02)),
             Vector((-hw * 0.72, front_y + hd * 0.42, brow_z + hh * 0.12)),
             Vector((-hw * 0.84, hc.y + hd * 0.20, crown_z - hh * 0.12)),
             [hw * 0.16, hw * 0.24, hw * 0.11]),
        ]
        for p0, p1, p2, rads in sweep_specs:
            pts_l = [_bezier3(p0, p0.lerp(p1, 0.75), p1.lerp(p2, 0.25), p2, k / 6.0) for k in range(7)]
            r_l = [
                rads[0] + (rads[1] - rads[0]) * (t * 2.0) if t < 0.5 else rads[1] + (rads[2] - rads[1]) * ((t - 0.5) * 2.0)
                for t in (k / 6.0 for k in range(7))
            ]
            _loft_tube(bm_sh, pts_l, r_l, segs=8, aspect_x=1.40, aspect_y=0.62, up_hint=Vector((0.0, 0.0, 1.0)))
        bmesh.ops.recalc_face_normals(bm_sh, faces=bm_sh.faces)
        bm_sh.to_mesh(raw_hair_obj.data)
        bm_sh.free()
        raw_hair_obj.data.update()
        # Re-skin all new vertices 100% to 'head'
        vg_h = raw_hair_obj.vertex_groups.get("head") or raw_hair_obj.vertex_groups.new(name="head")
        vg_h.add(list(range(len(raw_hair_obj.data.vertices))), 1.0, 'REPLACE')
        set_smooth(raw_hair_obj)

    # 5b. SLEEK SCULPTED WRAP-AROUND METALLIC-GOLD RUBY-QUARTZ VISOR (ZERO NOSE/EYE CLIPPING!)
    eye_z = hb["eye_z"]
    nose_pts = [
        v.co for vi, v in enumerate(hero.body.data.vertices)
        if (hero.vert_fs[vi] & FS_HEAD_ALL)
        and abs(v.co.x) < 0.024 * hs
        and (eye_z - 0.020 * hs < v.co.z < eye_z + 0.022 * hs)
        and v.co.y < hc.y - 0.04 * hs
    ]
    temple_pts = [
        v.co for vi, v in enumerate(hero.body.data.vertices)
        if (hero.vert_fs[vi] & FS_HEAD_ALL)
        and (eye_z - 0.020 * hs < v.co.z < eye_z + 0.025 * hs)
    ]
    nose_min_y = min((p.y for p in nose_pts), default=hb["min_y"])
    temple_hw = max((abs(p.x) for p in temple_pts), default=hb["width"] * 0.5)

    v_cy = hc.y + 0.008 * hs
    rx_in = temple_hw + 0.005 * hs
    ry_in = (v_cy - nose_min_y) + 0.010 * hs
    rx_out = rx_in + 0.016 * hs
    ry_out = ry_in + 0.020 * hs

    bm_vis = bmesh.new()
    n_arc = 26
    ang_span = math.radians(92.0)
    vis_rings = []
    for i in range(n_arc + 1):
        u = (i / float(n_arc)) * 2.0 - 1.0
        ang = u * ang_span
        sa, ca = math.sin(ang), math.cos(ang)
        brow_lift = 0.005 * hs * (1.0 - abs(u)) + 0.002 * hs * math.cos(u * math.pi)
        nose_notch = 0.0070 * hs * math.exp(-((u / 0.16) ** 2))
        half_h_out = (0.0255 - 0.0045 * (u * u)) * hs
        half_h_in = half_h_out * 0.88
        z_top_o = eye_z + half_h_out + brow_lift
        z_bot_o = eye_z - half_h_out + nose_notch
        z_top_i = eye_z + half_h_in + brow_lift * 0.85
        z_bot_i = eye_z - half_h_in + nose_notch

        p_in_b  = Vector((sa * rx_in,  v_cy - ca * ry_in,  z_bot_i))
        p_in_t  = Vector((sa * rx_in,  v_cy - ca * ry_in,  z_top_i))
        p_out_t = Vector((sa * rx_out, v_cy - ca * ry_out, z_top_o))
        p_brow  = Vector((sa * (rx_out + 0.004 * hs), v_cy - ca * (ry_out + 0.006 * hs), z_top_o - 0.005 * hs))
        p_out_b = Vector((sa * rx_out, v_cy - ca * ry_out, z_bot_o))
        vis_rings.append([bm_vis.verts.new(p) for p in (p_in_b, p_in_t, p_out_t, p_brow, p_out_b)])

    for i in range(n_arc):
        a, b = vis_rings[i], vis_rings[i + 1]
        for k in range(5):
            nk = (k + 1) % 5
            bm_vis.faces.new((a[k], a[nk], b[nk], b[k]))
    bm_vis.faces.new(list(reversed(vis_rings[0])))
    bm_vis.faces.new(vis_rings[-1])
    hero.attach_rigid_to_bone(_make_bmesh_obj("CyclopsVisorBody", bm_vis, mat_visor_gold, smooth=True), "head")

    # Bold Glowing Deep-Ruby Emissive Slit Lens
    bm_lens = bmesh.new()
    n_la = 22
    l_span = math.radians(74.0)
    lens_rings = []
    for i in range(n_la + 1):
        u = (i / float(n_la)) * 2.0 - 1.0
        ang = u * l_span
        sa, ca = math.sin(ang), math.cos(ang)
        slit_hh = (0.0086 - 0.0018 * (u * u)) * hs
        z_c = eye_z + 0.0012 * hs + 0.002 * hs * math.exp(-((u / 0.18) ** 2))
        r_lx_in = rx_out - 0.003 * hs
        r_ly_in = ry_out - 0.003 * hs
        r_lx_out = rx_out + 0.0045 * hs
        r_ly_out = ry_out + 0.0065 * hs
        lens_rings.append([
            bm_lens.verts.new(Vector((sa * r_lx_in,  v_cy - ca * r_ly_in,  z_c - slit_hh))),
            bm_lens.verts.new(Vector((sa * r_lx_out, v_cy - ca * r_ly_out, z_c - slit_hh * 0.85))),
            bm_lens.verts.new(Vector((sa * r_lx_out, v_cy - ca * r_ly_out, z_c + slit_hh * 0.85))),
            bm_lens.verts.new(Vector((sa * r_lx_in,  v_cy - ca * r_ly_in,  z_c + slit_hh))),
        ])
    for i in range(n_la):
        a, b = lens_rings[i], lens_rings[i + 1]
        for k in range(4):
            nk = (k + 1) % 4
            bm_lens.faces.new((a[k], a[nk], b[nk], b[k]))
    bm_lens.faces.new(list(reversed(lens_rings[0])))
    bm_lens.faces.new(lens_rings[-1])
    hero.attach_rigid_to_bone(_make_bmesh_obj("CyclopsRubyLens", bm_lens, mat_ruby_lens, smooth=True), "head")

    for sgn, s_lbl in ((1.0, "L"), (-1.0, "R")):
        clasp_c = Vector((sgn * (rx_out + 0.002 * hs), v_cy - 0.002 * hs, eye_z + 0.001 * hs))
        hero.attach_rigid_to_bone(add_faceted_cylinder(
            f"CyclopsVisorClasp_{s_lbl}",
            clasp_c, 0.019 * hs, 0.017 * hs, 0.018 * hs,
            rot_deg(0.0, 90.0, 0.0), mat_visor_gold, segs=16, bevel=0.003 * hs, smooth=True,
        ), "head")
        hero.attach_rigid_to_bone(add_faceted_cylinder(
            f"CyclopsVisorButton_{s_lbl}",
            clasp_c + Vector((sgn * 0.010 * hs, 0.0, 0.0)),
            0.007 * hs, 0.006 * hs, 0.006 * hs,
            rot_deg(0.0, 90.0, 0.0), mat_ruby_lens, segs=12, bevel=0.001 * hs, smooth=True,
        ), "head")

    # 6. ICONIC CYCLOPS FIRING STANCE (Wide Athletic Lunge, Left Braced Fist, Right Hand Hovering RIGHT beside Right Visor Clasp!)
    pose_angles = {
        "pelvis": (-7, -14,  0),
        "spine":  (-6, -10,  0),
        "chest":  (-5,  -8,  0),
        "neck":   ( 6,  12,  0),
        "head":   (10,  20,  0),
    }
    # Verified from Pass 1 diagnostic: Clasp_R sits at scaled (-0.160, -0.195, 1.436) -> morphed (-0.175*hs, -0.21*hs, 1.50*hs)!
    # Placing right wrist at (-0.285*hs, -0.220*hs, 1.455*hs) lifts pointing fingertips RIGHT next to the right visor temple clasp!
    ik_targets = {
        "leg.L": {
            "target": ( 0.22 * hs, -0.25 * hs, 0.08 * hs),
            "pole":   ( 0.36 * hs, -0.78 * hs, 0.48 * hs),
        },
        "leg.R": {
            "target": (-0.23 * hs,  0.22 * hs, 0.08 * hs),
            "pole":   (-0.46 * hs, -0.34 * hs, 0.45 * hs),
        },
        "arm.L": {
            "target": ( 0.40 * hs,  0.14 * hs, 0.90 * hs),
            "pole":   ( 0.64 * hs,  0.42 * hs, 0.96 * hs),
            "hand_euler": (-10, 0, 12),
        },
        "arm.R": {
            "target": (-0.305 * hs, -0.125 * hs, 1.385 * hs),
            "pole":   (-0.580 * hs, -0.060 * hs, 1.120 * hs),
            "hand_euler": (6, 0, -14),
        },
    }
    bones = hero.pose_and_finalize(
        pose_angles=pose_angles,
        target_scale=0.88,
        floor_z=0.056,
        pelvis_offset=(0.0, 0.0, -0.15 * hs),
        ik_targets=ik_targets,
        level_feet=("L", "R"),
        hand_twists={"L": 14.0, "R": -12.0},
    )

    clasp_r_obj = bpy.data.objects.get("CyclopsVisorClasp_R")
    if clasp_r_obj is not None:
        cr_c = sum((v.co for v in clasp_r_obj.data.vertices), Vector()) / max(1, len(clasp_r_obj.data.vertices))
        hr_t = bones["hand.R"]["tail"]
        print(f"[CYCLOPS CHECK] Clasp_R={cr_c}, Hand_R_tail={hr_t}, dist={(hr_t - cr_c).length:.4f}")

    # 7. FRACTURED DANGER-ROOM STEEL / CONCRETE PLINTH (`radius <= 0.42`)
    fb = hero.get_posed_mesh_bounds(lambda n: "bootfoot" in n.lower() or "sole" in n.lower())
    px, py = fb["center"].x, fb["center"].y

    mat_dr_steel  = make_pbr_mat("DangerRoomSteel",  "#2c3544", metallic=0.42, roughness=0.52, coat=0.0,  mobile_mat_type=0)
    mat_dr_rim    = make_pbr_mat("DangerRoomRim",    "#59667a", metallic=0.78, roughness=0.32, coat=0.14, mobile_mat_type=1)
    mat_dr_conc   = make_pbr_mat("DangerRoomConc",   "#4a5260", metallic=0.0,  roughness=0.86, coat=0.0,  mobile_mat_type=0)
    mat_dr_hazard = make_pbr_mat("DangerRoomHazard", "#d69e18", metallic=0.05, roughness=0.68, coat=0.0,  mobile_mat_type=0)

    base_h = 0.056
    hero.add_post_prop(add_faceted_cylinder(
        "CyclopsBase_SteelDeck", Vector((px, py, base_h * 0.5)),
        0.408, 0.394, base_h, None, mat_dr_steel, segs=24, bevel=0.008, smooth=False,
    ))
    hero.add_post_prop(add_faceted_cylinder(
        "CyclopsBase_MetalRim", Vector((px, py, 0.016)),
        0.415, 0.412, 0.016, None, mat_dr_rim, segs=24, bevel=0.003, smooth=False,
    ))
    for ti, (ox, oy, sx, sy, sz, yaw, mat_t) in enumerate([
        (-0.15, -0.16, 0.16, 0.13, 0.014,  14, mat_dr_conc),
        ( 0.14,  0.14, 0.17, 0.14, 0.014, -22, mat_dr_conc),
        (-0.18,  0.16, 0.12, 0.10, 0.022,  35, mat_dr_conc),
        ( 0.20, -0.14, 0.11, 0.09, 0.018, -40, mat_dr_conc),
        ( 0.00, -0.29, 0.16, 0.036, 0.008,  0, mat_dr_hazard),
        ( 0.00,  0.29, 0.16, 0.036, 0.008,  0, mat_dr_hazard),
    ]):
        hero.add_post_prop(add_faceted_box(
            f"CyclopsBase_Slab_{ti}",
            Vector((px + ox, py + oy, base_h + sz * 0.35)),
            (sx, sy, sz), rot_deg(0.0, 0.0, yaw), mat_t, bevel=0.003, smooth=False,
        ))

    _shift_all_xy(hero.all_objs, -px, -py)
    ground_scene_objects(hero.all_objs, 0.0)

    _report_mesh_stats("hero_cyclops", hero.all_objs)
    export_hero_dual("hero_cyclops", hero.all_objs, models_dir, mobile_dir, mobile_target_tris=1850)
    if audit_dir:
        render_hero_verification_sheet(
            "hero_cyclops",
            os.path.join(models_dir, "hero_cyclops.glb"),
            os.path.join(audit_dir, "hero_cyclops_sheet.png"),
            base_glb_path=os.path.join(models_dir, "clix_base.glb"),
        )


# ===========================================================================
# 3. JEAN GREY / PHOENIX — Native Studio Female (`female_heroic`)
# ===========================================================================
def build_hero_jean_grey(models_dir, mobile_dir, audit_dir=None):
    hero = StudioHero(
        archetype="female_heroic",
        height_mult=1.00,
        hand_styles={"L": "open", "R": "open"},
        expression={"brow": 0.35},
    )
    hs = hero.total_scale
    dz = hero.z_shift_head  # -0.0435 for native Studio female!

    # Exact verified GEO-body_female_realistic rest_coords landmarks (dz = -0.0435):
    #   Eyelids (FS 2/3): Z = 1.5197..1.5476 (eye center Z=1.5337 -> Zf=1.5772)
    #   Brow ridge:       Z = 1.551..1.558   (Zf = 1.595..1.601)
    #   Visible lips:     Z = 1.454..1.476   (upper lip FS 17, lower lip FS 22, Y < -0.132)

    # 1. Crisp 1024x1024 UV-Painted Emerald-Green Phoenix Bodysuit, Golden Firebird Emblem & Natural Female Face!
    c_green   = hex_rgb01("#0d6b38")
    c_green_d = hex_rgb01("#074624")
    c_green_h = hex_rgb01("#148649")
    c_gold    = hex_rgb01("#f2c230")
    c_gold_d  = hex_rgb01("#c99416")
    # Warm sun-kissed superheroine skin + rich dark-auburn brows + soft rose Cupid's-bow lips!
    c_skin    = hex_rgb01("#e4af8d")
    c_skin_s  = hex_rgb01("#c48664")
    c_brow    = hex_rgb01("#70220c")
    c_liner   = hex_rgb01("#23110a")
    c_lip     = hex_rgb01("#c44e5a")
    c_lip_mid = hex_rgb01("#8c2d38")
    c_hair_bg = hex_rgb01("#b4280e")

    def paint_phoenix(X, Y, Z, NY, FS):
        rgb = np.empty(X.shape + (3,), dtype=np.float32)
        rgb[:] = c_green
        ax = np.abs(X)

        waist_sh = (Z > 0.85) & (Z < 1.24) & (ax > 0.112) & (np.abs(Y) < 0.055)
        rgb[waist_sh] = c_green_d
        upper_hi = (Z > 1.12) & (Z < 1.32) & (Y < -0.04) & (NY < -0.25) & (ax < 0.12)
        rgb[upper_hi] = c_green * 0.72 + c_green_h * 0.28

        # Seamless gold underpaint inside boots & opera gloves
        rgb[Z < 0.535] = c_gold
        is_gloves = (
            np.isin(FS, list(FS_HAND_L_ALL | FS_HAND_R_ALL))
            | np.isin(FS, [11, 12])
            | (np.isin(FS, [20, 21]) & (Z < 1.135))
        )
        rgb[is_gloves] = c_gold

        # CRISP ICONIC GOLDEN PHOENIX FIREBIRD EMBLEM ACROSS CHEST & SHOULDERS!
        front_torso = (Y < -0.025) & (NY < -0.06) & (Z > 0.96) & (Z < 1.365) & (ax < 0.175)

        # (a) Sleek tapered avian torso sweeping cleanly down sternum to golden waist sash
        body_t = np.clip((Z - 0.995) / (1.258 - 0.995), 0.0, 1.0)
        body_hw = 0.005 + 0.020 * (np.sin(body_t * math.pi) ** 0.72)
        bird_body = front_torso & (Z >= 0.995) & (Z <= 1.258) & (ax < body_hw)

        # (b) Flared lower tri-feather tail plume above waist sash
        tail_t = np.clip((1.032 - Z) / 0.068, 0.0, 1.0)
        tail_center = front_torso & (Z >= 0.960) & (Z <= 1.032) & (ax < 0.009 * (1.0 - 0.55 * tail_t))
        tail_side = front_torso & (Z >= 0.968) & (Z <= 1.034) & (np.abs(ax - (0.011 + 0.018 * tail_t)) < 0.007 * (1.0 - 0.45 * tail_t))

        # (c) Sharp stylized Phoenix bird head & swept crest at upper sternum
        bird_head = front_torso & (((X / 0.014) ** 2 + ((Z - 1.276) / 0.020) ** 2) < 1.0)
        bird_crest = front_torso & (Z > 1.280) & (Z < 1.310) & (X < 0.004) & (X > -0.028 + 0.65 * (Z - 1.280)) & (Z < 1.298 - 0.35 * X)
        bird_beak = front_torso & (Z > 1.275) & (Z < 1.290) & (X > 0.002) & (X < 0.024 - 0.9 * np.abs(Z - 1.282))

        # (d) Sweeping symmetrical Phoenix wings fanning boldly across chest & shoulders with 4 crisp feathered wingtips!
        wt = np.clip((ax - 0.010) / 0.148, 0.0, 1.0)
        wing_top = 1.236 + 0.108 * (wt ** 0.76) - 0.014 * (wt ** 2.2)
        feather_scallop = 0.016 * np.abs(np.sin(wt * math.pi * 4.0)) * np.clip((wt - 0.18) / 0.60, 0.0, 1.0)
        wing_bot = 1.158 + 0.110 * (wt ** 1.05) + feather_scallop
        slot1 = (wt > 0.62) & (wt < 0.94) & (np.abs(Z - (wing_bot + 0.020)) < 0.0045)
        slot2 = (wt > 0.72) & (wt < 0.99) & (np.abs(Z - (wing_bot + 0.044)) < 0.0042)
        bird_wings = front_torso & (ax >= 0.010) & (ax <= 0.160) & (Z >= wing_bot) & (Z <= wing_top) & (~slot1) & (~slot2)

        phoenix_mask = bird_body | tail_center | tail_side | bird_head | bird_crest | bird_beak | bird_wings
        rgb[phoenix_mask] = c_gold
        bird_core = bird_body & (ax < 0.005) & (Z > 1.08) & (Z < 1.23)
        rgb[bird_core] = c_gold * 0.58 + c_gold_d * 0.42

        # Crisp golden collar trim band at base of neck
        is_head = np.isin(FS, list(FS_HEAD_ALL))
        neck_cut_z = 1.356 + 0.022 * np.clip(ax / 0.08, 0.0, 1.0)
        is_neck_skin = (~is_head) & (Z > neck_cut_z) & (ax < 0.095)
        collar_trim = (~is_head) & (Z > neck_cut_z - 0.013) & (Z <= neck_cut_z + 0.002) & (ax < 0.098)
        rgb[collar_trim] = c_gold

        # Exposed warm fair skin on neck & face + flame-red scalp underpaint
        rgb[is_head | is_neck_skin] = c_skin
        Zf = Z - dz
        scalp_hair = is_head & (((Zf > 1.595) & (Y > -0.118)) | ((Zf > 1.530) & (Y > -0.042)) | ((Zf > 1.482) & (Y > 0.006)))
        rgb[scalp_hair] = c_hair_bg

        # Natural comic superheroine face (EXACT female rest_coords shifted by dz = -0.0435!)
        front_h = is_head & (Y < -0.042) & (~scalp_hair)
        # (a) Gracefully arched dark-auburn eyebrows right on the female brow ridge (Zf ~ 1.594..1.601!)
        brow_curve = (
            1.594
            + 0.0085 * np.sin(np.clip((ax - 0.011) / 0.044, 0.0, 1.0) * math.pi)
            - 0.003 * np.clip(1.0 - ax / 0.024, 0.0, 1.0)
        )
        brow = front_h & (ax > 0.011) & (ax < 0.052) & (np.abs(Zf - brow_curve) < 0.0038) & (Y < -0.105)
        rgb[brow] = rgb[brow] * 0.14 + c_brow * 0.86

        # (b) Subtle dark upper-lash eyeliner strictly along upper eyelid rim (FS 2/3, Zf > 1.5795!)
        eyelid_mask = np.isin(FS, list(FS_EYELIDS)) & (Y < -0.110)
        upper_lash = eyelid_mask & (Zf >= 1.579) & (Zf <= 1.588)
        rgb[upper_lash] = rgb[upper_lash] * 0.28 + c_liner * 0.72

        # (c) Soft warm peach-rose cheek blush
        cheek = front_h & (ax > 0.022) & (ax < 0.060) & (Zf > 1.535) & (Zf < 1.572) & (Y < -0.095)
        cheek_warm = np.clip(c_skin * np.array([1.00, 0.80, 0.74], dtype=np.float32), 0.0, 1.0)
        rgb[cheek] = rgb[cheek] * 0.74 + cheek_warm * 0.26

        # (d) Sculpted natural soft-rose Cupid's-bow lips directly on female outer mouth vermilion (Zf = 1.498..1.519)!
        u_lip = np.clip(ax / 0.0245, 0.0, 1.2)
        lip_top = 1.5180 - 0.0022 * np.exp(-((ax / 0.0045) ** 2)) - 0.0095 * (u_lip ** 1.8)
        lip_bot = 1.4985 + 0.0095 * (u_lip ** 1.7)
        lip_mask = front_h & (Y < -0.130) & (ax < 0.0245) & (Zf >= lip_bot) & (Zf <= lip_top)
        rgb[lip_mask] = rgb[lip_mask] * 0.18 + c_lip * 0.82
        lip_line = lip_mask & (np.abs(Zf - 1.5092) < 0.0016)
        rgb[lip_line] = rgb[lip_line] * 0.35 + c_lip_mid * 0.65

        # Subtle chin & under-jaw shading
        chin_sh = front_h & (Zf > 1.455) & (Zf < 1.490) & (ax > 0.024)
        rgb[chin_sh] = rgb[chin_sh] * 0.88 + c_skin_s * 0.12

        return rgb

    hero.paint_body_uv_texture("hero_jean_grey", paint_phoenix, res=1024, roughness=0.72, metallic=0.0, coat=0.0, mobile_mat_type=0)
    hero.paint_eyeballs(sclera_hex="#f7f9fc", iris_hex="#15a852", pupil_hex="#07130c")

    # 2. PBR Materials (Rich saturated blazing fiery Phoenix gold-orange calibrated for AgX — ZERO washed-out peach!)
    mat_gold       = make_pbr_mat("PhoenixGold",      "#e5b432", metallic=0.88, roughness=0.24, coat=0.26, mobile_mat_type=1)
    mat_gold_sash  = make_pbr_mat("PhoenixGoldSash",  "#e8b836", metallic=0.82, roughness=0.28, coat=0.20, mobile_mat_type=1)
    mat_gold_sole  = make_pbr_mat("PhoenixBootSole",  "#4e3a12", metallic=0.30, roughness=0.62, coat=0.0,  mobile_mat_type=0)
    mat_red_hair   = make_pbr_mat("PhoenixRedHair",   "#c42d10", metallic=0.0,  roughness=0.70, coat=0.0,  specular=0.22, mobile_mat_type=0)
    mat_fire_core  = make_pbr_mat("PhoenixFireCore",  "#ffcf24", metallic=0.0,  roughness=0.16, emission_hex="#ffbe10", emission_strength=2.2, mobile_mat_type=3)
    mat_fire_gold  = make_pbr_mat("PhoenixFireGold",  "#f5960a", metallic=0.0,  roughness=0.20, emission_hex="#f28c06", emission_strength=1.55, alpha=0.62, mobile_mat_type=4)
    mat_fire_org   = make_pbr_mat("PhoenixFireOrg",   "#e04206", metallic=0.0,  roughness=0.22, emission_hex="#dc3804", emission_strength=1.40, alpha=0.56, mobile_mat_type=4)
    mat_obsidian   = make_pbr_mat("PhoenixObsidian",  "#1b1c24", metallic=0.08, roughness=0.78, coat=0.0,  mobile_mat_type=0)
    mat_ember      = make_pbr_mat("PhoenixEmber",     "#e64206", metallic=0.0,  roughness=0.22, emission_hex="#e63e04", emission_strength=2.2, mobile_mat_type=3)

    # 3. Seamless Sleek Gleaming Metallic-Gold Thigh-High Fitted Boots (`top_z=0.44` + unified seamless thigh-high sleeve!)
    hero.build_fitted_boots(
        "PhoenixBoots",
        mat_gold,
        top_z=0.44,
        cuff_flare=0.002,
        sole_mat=mat_gold_sole,
    )
    # Replace the separate shin cuff with ONE continuous silky-smooth thigh-high gold boot shell (ZERO knee seam!)
    old_cuff = bpy.data.objects.get("PhoenixBoots_Cuff")
    if old_cuff is not None:
        if old_cuff in hero.extra_objs:
            hero.extra_objs.remove(old_cuff)
        bpy.data.objects.remove(old_cuff, do_unlink=True)
    hero.extract_shell(
        "PhoenixBoots_ThighHigh",
        lambda rx, ry, rz, fs: (fs in (13, 14, 15, 16, 23, 24)) and (0.070 <= rz <= (0.548 if ry < -0.005 else 0.515)),
        mat_gold,
        offset=0.0055,
        thickness=0.008,
        cuff_z_band=(0.505, 0.548),
        cuff_flare=0.005,
        smooth_iters=3,
    )

    # 4. Long Gleaming Metallic-Gold Opera Gloves
    hero.extract_shell(
        "PhoenixOperaGloves",
        lambda rx, ry, rz, fs: (
            (fs in FS_HAND_L_ALL)
            or (fs in FS_HAND_R_ALL)
            or (fs in (11, 12))
            or ((fs in (20, 21)) and rz < 1.132)
        ),
        mat_gold,
        offset=0.0042,
        thickness=0.0065,
        cuff_z_band=(1.095, 1.132),
        cuff_flare=0.007,
        smooth_iters=3,
    )

    # 5. Wrapped Metallic-Gold Waist Sash Belt (slightly slung diagonally across hips for heroic comic flair!)
    sash_pts = []
    for k in range(32):
        ang = 2.0 * math.pi * k / 32.0
        # Dips slightly toward left hip (+X) where the sculpted sash knot ties!
        z_dip = (0.935 - 0.022 * math.sin(ang)) * hs
        sash_pts.append(Vector((math.sin(ang) * 0.22 * hs, -math.cos(ang) * 0.18 * hs, z_dip)))
    sash_obj = _build_body_conformed_strap(
        "PhoenixWaistSash",
        hero,
        sash_pts,
        strap_width=0.056 * hs,
        strap_thick=0.012 * hs,
        offset=0.006 * hs,
        mat=mat_gold_sash,
        closed=True,
        filter_fs={1, 18, 19},
    )

    # 6. LUSH FLOWING FLAME-RED SCULPTED HAIR (rounded organic crown + silky wavy curtain + delicate framing bangs!)
    hair_obj = build_sculpted_hair_shell(hero, "female_long_flowing", mat_red_hair)
    if hair_obj is not None:
        hb = hero.get_head_bounds()
        hc = hb["center"]
        hw = hb["width"] * 0.5
        hd = hb["depth"] * 0.5
        hh = hb["height"]
        crown_z = hb["max_z"]
        brow_z = hb["eye_z"] + hh * 0.10
        front_y = hb["min_y"]
        back_y = hb["max_y"]

        # 6a. Replace hair_obj with ONLY the open flowing S-curved back hair curtain (Solidified cleanly once!)
        bm_fh = bmesh.new()
        u_s, v_s = 22, 16
        hgrid = []
        for iv in range(v_s + 1):
            tv = iv / float(v_s)
            row = []
            # Taper top corners smoothly INTO rounded skull crown so ZERO square top-edge corners protrude!
            crown_blend = min(1.0, tv / 0.24)
            z_h = (crown_z - hh * 0.04) - (hh * 1.94) * (tv ** 0.96)
            y_curve = (hc.y + hd * 0.34) + hd * (0.62 * tv + 0.66 * (tv ** 1.45)) + hd * 0.16 * math.sin(tv * math.pi * 1.6)
            x_wind = hw * 0.38 * (tv ** 1.35)
            arc_span = 0.85 + 0.42 * crown_blend + 0.28 * tv
            rad_x = hw * (0.72 + 0.32 * (crown_blend ** 0.7) + 0.56 * (tv ** 0.90))
            for iu in range(u_s + 1):
                tu = (iu / float(u_s)) * 2.0 - 1.0
                ang = tu * arc_span
                wave = 0.010 * hw * 8.0 * math.sin(tu * math.pi * 5.0 + tv * 3.0) * (0.14 + 0.86 * tv)
                # Smoothly round the upper outer shoulders of the hair curtain into the skull + V-taper hem!
                taper_z = -hh * 0.22 * (1.0 - tu * tu) * (tv ** 1.45) - hh * 0.24 * (tu * tu) * ((1.0 - tv) ** 1.6)
                px = math.sin(ang) * rad_x + x_wind
                py = hc.y + math.cos(ang) * hd * (0.58 + 0.42 * tv) + (y_curve - (hc.y + hd * 0.64)) + wave
                row.append(bm_fh.verts.new(Vector((px, py, z_h + taper_z))))
            hgrid.append(row)
        for iv in range(v_s):
            for iu in range(u_s):
                bm_fh.faces.new((hgrid[iv][iu], hgrid[iv][iu + 1], hgrid[iv + 1][iu + 1], hgrid[iv + 1][iu]))
        bmesh.ops.recalc_face_normals(bm_fh, faces=bm_fh.faces)
        bm_fh.to_mesh(hair_obj.data)
        bm_fh.free()
        hair_obj.data.update()
        sol_h = hair_obj.modifiers.new("HairSolid", 'SOLIDIFY')
        sol_h.thickness = 0.014 * hs
        sol_h.offset = 0.0
        sol_h.use_even_offset = False
        bpy.context.view_layer.objects.active = hair_obj
        hair_obj.select_set(True)
        bpy.ops.object.modifier_move_to_index(modifier="HairSolid", index=0)
        hair_obj.select_set(False)
        vg_h = hair_obj.vertex_groups.get("head") or hair_obj.vertex_groups.new(name="head")
        vg_h.add(list(range(len(hair_obj.data.vertices))), 1.0, 'REPLACE')
        set_smooth(hair_obj)

        # 6b. SEPARATE smooth sculpted forehead bangs & sleek S-curved cheek/temple locks (NO double Solidify!)
        bm_fr = bmesh.new()
        framing_curves = [
            # Soft off-center part sweeping gracefully over left forehead -> tucked smoothly behind left temple/ear!
            (
                Vector((-hw * 0.16, front_y + hd * 0.34, crown_z + hh * 0.01)),
                Vector(( hw * 0.42, front_y + hd * 0.16, crown_z - hh * 0.06)),
                Vector(( hw * 1.04, hc.y - hd * 0.10,    hb["eye_z"] - hh * 0.04)),
                Vector(( hw * 1.18, back_y + hd * 0.25,  hb["min_z"] - hh * 0.55)),
                [hw * 0.12, hw * 0.22, hw * 0.20, hw * 0.07],
            ),
            # Soft right forehead wave curving delicately over right brow -> hugging right cheekbone & sweeping back!
            (
                Vector((-hw * 0.16, front_y + hd * 0.34, crown_z + hh * 0.01)),
                Vector((-hw * 0.62, front_y + hd * 0.16, crown_z - hh * 0.07)),
                Vector((-hw * 1.06, hc.y - hd * 0.08,    hb["eye_z"] - hh * 0.05)),
                Vector((-hw * 1.16, back_y + hd * 0.22,  hb["min_z"] - hh * 0.50)),
                [hw * 0.12, hw * 0.21, hw * 0.19, hw * 0.07],
            ),
            # Delicate lower temple wisp left
            (
                Vector(( hw * 0.66, front_y + hd * 0.44, brow_z + hh * 0.08)),
                Vector(( hw * 1.04, hc.y + hd * 0.08,    hc.z - hh * 0.12)),
                Vector(( hw * 1.14, hc.y + hd * 0.36,    hb["min_z"] - hh * 0.26)),
                Vector(( hw * 1.32, back_y + hd * 0.52,  hb["min_z"] - hh * 0.72)),
                [hw * 0.11, hw * 0.16, hw * 0.14, hw * 0.05],
            ),
            # Delicate lower temple wisp right
            (
                Vector((-hw * 0.66, front_y + hd * 0.44, brow_z + hh * 0.08)),
                Vector((-hw * 1.04, hc.y + hd * 0.08,    hc.z - hh * 0.12)),
                Vector((-hw * 1.12, hc.y + hd * 0.34,    hb["min_z"] - hh * 0.24)),
                Vector((-hw * 1.24, back_y + hd * 0.48,  hb["min_z"] - hh * 0.66)),
                [hw * 0.11, hw * 0.16, hw * 0.14, hw * 0.05],
            ),
            # Soft rounded crown-top volume dome blending part cleanly into HairCap
            (
                Vector((-hw * 0.22, front_y + hd * 0.46, crown_z + hh * 0.01)),
                Vector(( hw * 0.18, hc.y + hd * 0.12,    crown_z + hh * 0.03)),
                Vector(( hw * 0.55, hc.y + hd * 0.55,    crown_z - hh * 0.05)),
                Vector(( hw * 0.75, back_y + hd * 0.22,  hc.z - hh * 0.28)),
                [hw * 0.16, hw * 0.28, hw * 0.24, hw * 0.10],
            ),
        ]
        for p0, p1, p2, p3, r4 in framing_curves:
            pts_c = [_bezier3(p0, p1, p2, p3, k / 12.0) for k in range(13)]
            r_c = []
            for k in range(13):
                t = k / 12.0
                if t < 0.35:
                    u = t / 0.35
                    r_c.append(r4[0] * (1.0 - u) + r4[1] * u)
                elif t < 0.75:
                    u = (t - 0.35) / 0.40
                    r_c.append(r4[1] * (1.0 - u) + r4[2] * u)
                else:
                    u = (t - 0.75) / 0.25
                    r_c.append(r4[2] * (1.0 - u) + r4[3] * u)
            _loft_tube(bm_fr, pts_c, r_c, segs=8, aspect_x=1.28, aspect_y=0.48, up_hint=Vector((0.0, 1.0, 0.0)))
        hero.attach_rigid_to_bone(_make_bmesh_obj("PhoenixHairFraming", bm_fr, mat_red_hair, smooth=True), "head")

    # 7. GRACEFUL HOVERING PSYCHIC LEVITATION POSE
    pose_angles = {
        "pelvis": ( 6,  -8,  2),
        "spine":  ( 6,  -5,  0),
        "chest":  ( 7,  -4,  0),
        "neck":   (-4,   6,  0),
        "head":   (-7,  10,  0),
        "foot.L": (-30,  0,  0),
        "foot.R": (-32,  0,  0),
    }
    ik_targets = {
        "leg.L": {
            "target": ( 0.145 * hs, -0.055 * hs, 0.285 * hs),
            "pole":   ( 0.220 * hs, -0.680 * hs, 0.620 * hs),
        },
        "leg.R": {
            "target": (-0.130 * hs,  0.125 * hs, 0.075 * hs),
            "pole":   (-0.185 * hs, -0.460 * hs, 0.450 * hs),
        },
        "arm.L": {
            "target": ( 0.420 * hs, -0.320 * hs, 1.210 * hs),
            "pole":   ( 0.620 * hs,  0.160 * hs, 0.990 * hs),
            "hand_euler": (-24, 0, 14),
        },
        "arm.R": {
            "target": (-0.405 * hs, -0.355 * hs, 1.265 * hs),
            "pole":   (-0.620 * hs,  0.140 * hs, 1.030 * hs),
            "hand_euler": (-24, 0, -14),
        },
    }
    plinth_h = 0.058
    bones = hero.pose_and_finalize(
        pose_angles=pose_angles,
        target_scale=0.87,
        floor_z=plinth_h + 0.24,
        ik_targets=ik_targets,
        hand_twists={"L": -26.0, "R": 26.0},
    )

    # 8. GRACEFUL S-CURVED BILLOWING METALLIC-GOLD WAIST SASH KNOT & FLOWING SILK RIBBON TAILS!
    if sash_obj is not None and len(sash_obj.data.vertices) > 0:
        hip_l_pts = sorted(
            [v.co for v in sash_obj.data.vertices],
            key=lambda p: p.x - 0.35 * p.y,
            reverse=True,
        )[:12]
        knot_c = sum(hip_l_pts, Vector()) / len(hip_l_pts) + Vector((0.010, -0.008, -0.004))
    else:
        knot_c = bones["pelvis"]["head"] + Vector((0.155, -0.020, 0.060))

    hero.add_post_prop(add_sphere_part(
        "PhoenixSashKnot", knot_c, 0.028, mat_gold_sash, segs=12, rings=10,
        scale_vec=(0.82, 1.15, 1.05),
    ))

    # Graceful S-curved billowing ribbon mesh (flowing naturally in the psychic updraft, NOT stiff knives!)
    def _build_billowing_sash_ribbon(r_name, p0, p1, p2, p3, w0, w_mid, w1, wave_amp):
        bm_r = bmesh.new()
        n_v = 16
        n_u = 4
        grid = []
        for iv in range(n_v + 1):
            t = iv / float(n_v)
            c_pt = _bezier3(p0, p1, p2, p3, t)
            # Natural wind ripple perpendicular to ribbon
            ripple = wave_amp * math.sin(t * math.pi * 2.4) * (t ** 0.85)
            c_pt = c_pt + Vector((ripple * 0.7, ripple, 0.0))
            w = (w0 * (1.0 - t * 1.4) + w_mid * (t * 1.4)) if t < 0.7 else (w_mid * (1.0 - (t - 0.7) / 0.3) + w1 * ((t - 0.7) / 0.3))
            # Ribbon width oriented gently along Y/X breeze plane with soft twist!
            tw = t * 0.65
            w_dir = Vector((-math.sin(tw) * 0.45, math.cos(tw), 0.15 * t)).normalized()
            row = []
            for iu in range(n_u + 1):
                u = (iu / float(n_u)) * 2.0 - 1.0
                cup = 0.008 * (1.0 - u * u) * math.sin(t * math.pi)
                pt = c_pt + w_dir * (u * w * 0.5) + Vector((cup, 0.0, 0.0))
                row.append(bm_r.verts.new(pt))
            grid.append(row)
        for iv in range(n_v):
            for iu in range(n_u):
                bm_r.faces.new((grid[iv][iu], grid[iv][iu + 1], grid[iv + 1][iu + 1], grid[iv + 1][iu]))
        obj_r = _make_bmesh_obj(r_name, bm_r, mat_gold_sash, smooth=True)
        sol = obj_r.modifiers.new("Solidify", 'SOLIDIFY')
        sol.thickness = 0.007
        sol.offset = 0.0
        sol.use_even_offset = False
        apply_modifiers(obj_r)
        set_smooth(obj_r)
        return obj_r

    hero.add_post_prop(_build_billowing_sash_ribbon(
        "PhoenixSashTail_Front",
        knot_c + Vector((0.000, -0.004, -0.005)),
        knot_c + Vector((0.088, -0.025, -0.140)),
        knot_c + Vector((0.115,  0.075, -0.295)),
        knot_c + Vector((0.205,  0.165, -0.430)),
        0.040, 0.072, 0.026, 0.026,
    ))
    hero.add_post_prop(_build_billowing_sash_ribbon(
        "PhoenixSashTail_Back",
        knot_c + Vector((0.004,  0.012, -0.008)),
        knot_c + Vector((0.095,  0.072, -0.135)),
        knot_c + Vector((0.140,  0.175, -0.270)),
        knot_c + Vector((0.235,  0.265, -0.375)),
        0.036, 0.064, 0.022, -0.022,
    ))

    # 9. BLAZING GOLDEN-ORANGE PSIONIC FIREBALLS CONJURED IN BOTH OPEN PALMS!
    for side, sgn in (("L", 1.0), ("R", -1.0)):
        hb_p = bones[f"hand.{side}"]
        h_dir = (hb_p["tail"] - hb_p["head"]).normalized()
        fb_c = hb_p["tail"] + h_dir * 0.028 + Vector((0.0, -0.022, 0.040))
        hero.add_post_prop(add_sphere_part(
            f"PhoenixPalmCore_{side}", fb_c, 0.032, mat_fire_core, segs=12, rings=10,
            scale_vec=(0.90, 0.90, 1.25),
        ))
        bm_pf = bmesh.new()
        for fi in range(5):
            a0 = fi * (2.0 * math.pi / 5.0)
            f_pts, f_rads = [], []
            for k in range(9):
                t = k / 8.0
                ang = a0 + sgn * t * 2.55
                rad_o = 0.044 * (1.0 - 0.74 * t) + 0.012 * math.sin(t * math.pi)
                z_o = -0.016 + t * (0.165 + 0.028 * (fi % 2))
                f_pts.append(fb_c + Vector((math.cos(ang) * rad_o, math.sin(ang) * rad_o, z_o)))
                f_rads.append(0.011 * (1.0 - 0.88 * (t ** 1.1)))
            _loft_tube(bm_pf, f_pts, f_rads, segs=6, aspect_x=0.58, aspect_y=1.35)
        hero.add_post_prop(_make_bmesh_obj(f"PhoenixPalmFlame_{side}", bm_pf, mat_fire_org if side == "L" else mat_fire_gold, smooth=True))

    # 10. BLAZING SCULPTURAL SWIRLING TRANSLUCENT PHOENIX FLAME VORTEX & CHARRED OBSIDIAN PLINTH (`radius <= 0.42`)
    boot_b = hero.get_posed_mesh_bounds(lambda n: "bootfoot" in n.lower() or "sole" in n.lower() or "cuff" in n.lower())
    vx = boot_b["center"].x
    vy = boot_b["center"].y
    ank_R_pos = bones["foot.R"]["head"]
    ank_L_pos = bones["foot.L"]["head"]

    hero.add_post_prop(add_faceted_cylinder(
        "PhoenixBase_Obsidian", Vector((vx, vy, plinth_h * 0.5)),
        0.398, 0.376, plinth_h, None, mat_obsidian, segs=18, bevel=0.010, smooth=False,
    ))
    hero.add_post_prop(add_faceted_cylinder(
        "PhoenixBase_EmberCore", Vector((vx, vy, plinth_h + 0.002)),
        0.215, 0.190, 0.008, None, mat_ember, segs=16, bevel=0.002, smooth=True,
    ))
    for ri in range(7):
        ang = ri * (2.0 * math.pi / 7.0) + 0.25
        rr = 0.295 + 0.025 * (ri % 2)
        rx = vx + math.cos(ang) * rr
        ry = vy + math.sin(ang) * rr
        sz = 0.042 + 0.026 * (ri % 3)
        hero.add_post_prop(add_faceted_box(
            f"PhoenixBase_Basalt_{ri}",
            Vector((rx, ry, plinth_h + sz * 0.34)),
            (0.088, 0.068, sz),
            rot_deg(10 * (ri % 2), -8, math.degrees(ang) + 20),
            mat_obsidian, bevel=0.008, smooth=False,
        ))

    # Inner blazing yellow-gold flame vortex column spiraling directly from obsidian ember pool around her calves!
    bm_vcore = bmesh.new()
    for tgt_p, top_h, phase in [
        (ank_R_pos, 0.66, 0.0),
        (ank_L_pos, 0.74, 2.2),
        (Vector((vx, vy, 0.45)), 0.56, 4.3),
    ]:
        pts_v, rads_v = [], []
        n_steps = 14
        for k in range(n_steps + 1):
            t = k / float(n_steps)
            zz = plinth_h * 0.8 + (top_h - plinth_h * 0.8) * t
            cx_t = vx * (1.0 - t) + tgt_p.x * t
            cy_t = vy * (1.0 - t) + tgt_p.y * t
            orb = 0.078 * (1.0 - t) ** 0.7 + 0.038 * math.sin(t * math.pi)
            ang = phase + t * 4.0
            pts_v.append(Vector((cx_t + math.cos(ang) * orb, cy_t + math.sin(ang) * orb, zz)))
            rads_v.append(0.052 * (1.0 - 0.72 * (t ** 1.10)))
        _loft_tube(bm_vcore, pts_v, rads_v, segs=10, aspect_x=0.70, aspect_y=1.22)
    hero.add_post_prop(_make_bmesh_obj("PhoenixFlameVortex_Core", bm_vcore, mat_fire_gold, smooth=True))

    # 8 Sweeping Blazing Fiery-Orange & Molten-Gold Phoenix Flame Plumes flaring cleanly around her calves!
    bm_vgold = bmesh.new()
    bm_vorg = bmesh.new()
    for fi in range(8):
        a0 = fi * (2.0 * math.pi / 8.0)
        h_top = 0.58 + 0.25 * ((fi * 3) % 4) / 3.0
        pts_f, rads_f = [], []
        n_s = 16
        for k in range(n_s + 1):
            t = k / float(n_s)
            ang = a0 + t * (2.95 + 0.35 * (fi % 2))
            rad_orb = 0.135 + 0.145 * math.sin(t * math.pi * 0.85) + 0.048 * (t ** 1.8)
            zz = plinth_h * 0.85 + (h_top - plinth_h * 0.85) * (t ** 0.92)
            pts_f.append(Vector((vx + math.cos(ang) * rad_orb, vy + math.sin(ang) * rad_orb, zz)))
            rads_f.append(0.036 * math.sin(max(0.08, t) * math.pi * 0.85) * (1.0 - 0.75 * (t ** 1.4)) + 0.004 * (1.0 - t))
        target_bm = bm_vgold if (fi % 2 == 0) else bm_vorg
        _loft_tube(target_bm, pts_f, rads_f, segs=7, aspect_x=0.40, aspect_y=1.42)

    hero.add_post_prop(_make_bmesh_obj("PhoenixFlameVortex_Gold", bm_vgold, mat_fire_gold, smooth=True))
    hero.add_post_prop(_make_bmesh_obj("PhoenixFlameVortex_Orange", bm_vorg, mat_fire_org, smooth=True))

    hero.add_post_prop(_build_torus_ribbon(
        "PhoenixVortexGlowRing",
        Vector((vx, vy, plinth_h + 0.10)),
        0.190, 0.018, 0.007, rot_deg(12.0, -10.0, 20.0), mat_fire_core, segs=32, arc_frac=0.88, wave_amp=0.012,
    ))

    _shift_all_xy(hero.all_objs, -vx, -vy)
    ground_scene_objects(hero.all_objs, 0.0)

    _report_mesh_stats("hero_jean_grey", hero.all_objs)
    export_hero_dual("hero_jean_grey", hero.all_objs, models_dir, mobile_dir, mobile_target_tris=1850)
    if audit_dir:
        render_hero_verification_sheet(
            "hero_jean_grey",
            os.path.join(models_dir, "hero_jean_grey.glb"),
            os.path.join(audit_dir, "hero_jean_grey_sheet.png"),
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
        ("hero_professor_x", build_hero_professor_x),
        ("hero_cyclops",     build_hero_cyclops),
        ("hero_jean_grey",   build_hero_jean_grey),
    ]
    for hid, fn in tasks:
        if only is None or hid in only:
            print(f"[GROUP 5] Building {hid}...")
            fn(models_dir, mobile_dir, audit_dir)
    print("[GROUP 5] DONE!")


if __name__ == "__main__":
    main()
