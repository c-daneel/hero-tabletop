"""
HERO-TABLETOP — Mythic Superhero Miniature Sculptors (Blender 5.2.1)

Museum-grade WizKids Hero-Tabletop sculptors using the 8-head comic-book anatomical
Voxel-Remesh statue engine (`sculpt_core.py`):
  - build_hero_thor(models_dir, mobile_dir)    -> exports `hero_thor`
  - build_villain_doom(models_dir, mobile_dir) -> exports `villain_doom`
"""

import math
import bpy
import bmesh
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

from sculpt_core import (
    BoneFrame,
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


# ---------------------------------------------------------------------------
# Shared Geometric & Sculpting Helpers
# ---------------------------------------------------------------------------

def _basis_from_z(z_dir, ref=None):
    """Build a proper right-handed 3x3 rotation matrix whose +Z column aligns with z_dir."""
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


def _make_bmesh_obj(name, bm, mat, parent=None, smooth=True, solidify=0.0, bevel=0.0, subsurf=0):
    """Finalize a BMesh into a scene object with optional Solidify/Bevel/Subsurf applied."""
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

    apply_modifiers(obj)
    if smooth:
        set_smooth(obj)
    return obj


def _paint_solid_cavity(obj, base_hex, cavity_strength=0.52, rim_hex=None):
    """Apply Hero-Tabletop crevice-wash vertex shading to a single-color cloth or stone sculpt."""
    base_rgb = hex_to_srgb(base_hex)
    rim_rgb = hex_to_srgb(rim_hex) if rim_hex else None

    def _fn(wpos, wnorm):
        if rim_rgb is not None:
            up_f = max(0.0, min(1.0, wnorm.z * 0.5 + 0.5))
            return lerp_rgb(base_rgb, rim_rgb, up_f * 0.42)
        return base_rgb

    paint_statue_vertex_colors(obj, _fn, cavity_strength=cavity_strength)


def _ensure_outward_normals_from_point(obj, ref_center):
    """Ensure open-shell face normals point away from ref_center before outward Solidify."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.normal_update()
    mw = obj.matrix_world
    rot3 = mw.to_3x3()
    c = Vector(ref_center)
    inward = 0
    for f in bm.faces:
        wc = mw @ f.calc_center_median()
        wn = rot3 @ f.normal
        if (wc - c).dot(wn) < 0.0:
            inward += 1
    if inward > len(bm.faces) // 2:
        bmesh.ops.reverse_faces(bm, faces=bm.faces)
        bm.normal_update()
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()


def _ensure_outward_normals_along_dir(obj, outward_dir):
    """Ensure open-sheet face normals align with outward_dir before Solidify(offset=1.0)."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.normal_update()
    rot3 = obj.matrix_world.to_3x3()
    od = Vector(outward_dir).normalized()
    inward = 0
    for f in bm.faces:
        if (rot3 @ f.normal).dot(od) < 0.0:
            inward += 1
    if inward > len(bm.faces) // 2:
        bmesh.ops.reverse_faces(bm, faces=bm.faces)
        bm.normal_update()
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()


def _build_bvh_list(objs):
    """Build world-space BVH raycast query tuples for one or more mesh objects."""
    bpy.context.view_layer.update()
    depsgraph = bpy.context.evaluated_depsgraph_get()
    res = []
    for obj in objs:
        if obj is None or obj.type != 'MESH' or len(obj.data.polygons) == 0:
            continue
        mw = obj.matrix_world.copy()
        inv_mw = mw.inverted_safe()
        rot3 = mw.to_3x3().inverted_safe().transposed()
        tree = BVHTree.FromObject(obj, depsgraph)
        res.append((tree, mw, inv_mw, rot3))
    return res


def _snap_to_surface(bvh_list, target_inner, out_dir, probe_dist=0.24, fallback_pt=None):
    """Cast a ray inward from outside along -out_dir to locate the exact outer mesh surface."""
    od = Vector(out_dir).normalized()
    inner = Vector(target_inner)
    orig = inner + od * probe_dist
    best_hit = None
    best_norm = od
    best_dist = 1e9
    for tree, mw, inv_mw, rot3 in bvh_list:
        lo = inv_mw @ orig
        ld = (inv_mw.to_3x3() @ (-od)).normalized()
        loc, norm, _idx, _d = tree.ray_cast(lo, ld, probe_dist * 1.45)
        if loc is not None:
            wloc = mw @ loc
            d_orig = (wloc - orig).length
            if d_orig < best_dist:
                best_dist = d_orig
                best_hit = wloc
                wn = (rot3 @ norm).normalized()
                best_norm = wn if wn.dot(od) > 0.0 else -wn
    if best_hit is not None:
        return best_hit, best_norm
    return (Vector(fallback_pt) if fallback_pt is not None else inner + od * 0.10), od


def _add_fitted_limb_ring(
    name,
    statue_obj,
    bone,
    t0,
    t1,
    mat,
    max_search_r=0.125,
    margin=0.004,
    thickness=0.009,
    segs=20,
    fallback_r=0.050,
    flare_t0=1.0,
    flare_t1=1.0,
):
    """
    Measure the exact smoothed cross-section centroid, ellipticity, and outer radius of
    `statue_obj` around bone slice [t0, t1], then build a custom-fitted concentric 3D collar
    via `add_fitted_bone_collar` that wraps cleanly outside the limb with ZERO clipping!
    """
    mw = statue_obj.matrix_world
    pts_0 = []
    pts_1 = []
    t_mid = 0.5 * (t0 + t1)
    for v in statue_obj.data.vertices:
        wp = mw @ v.co
        t, rx, fy = bone.world_to_local(wp)
        if t0 - 0.035 <= t <= t1 + 0.035:
            if math.hypot(rx, fy) <= max_search_r:
                if t <= t_mid:
                    pts_0.append((rx, fy))
                else:
                    pts_1.append((rx, fy))

    all_pts = pts_0 + pts_1
    if len(all_pts) < 6:
        return add_fitted_bone_collar(
            name, bone, t0, t1, fallback_r * flare_t0, fallback_r * flare_t1,
            mat, segs=segs, thickness=thickness,
        )

    cx = sum(p[0] for p in all_pts) / len(all_pts)
    cy = sum(p[1] for p in all_pts) / len(all_pts)
    max_x = max(abs(p[0] - cx) for p in all_pts)
    max_y = max(abs(p[1] - cy) for p in all_pts)
    rx_ratio = max(0.76, min(1.32, max_x / max(1e-4, max_y)))

    def _ellip_r(pts):
        use = pts if len(pts) >= 5 else all_pts
        return max(math.hypot((p[0] - cx) / rx_ratio, p[1] - cy) for p in use) + margin

    r0 = _ellip_r(pts_0) * flare_t0
    r1 = _ellip_r(pts_1) * flare_t1

    right = bone.basis @ Vector((1, 0, 0))
    fwd = bone.basis @ Vector((0, -1, 0))
    shift = right * cx + fwd * cy
    fitted_bone = BoneFrame(f"{bone.name}_fit", bone.start + shift, bone.end + shift, bone.basis)
    return add_fitted_bone_collar(
        name, fitted_bone, t0, t1, r0, r1, mat, segs=segs, rx_ratio=rx_ratio, thickness=thickness,
    )


def _add_curved_belt(
    name, bone, t_along, rx_rad, fy_rad, height, thickness, mat,
    segs=28, blocker_objs=None, min_gap=0.008,
):
    """Wrap a thick sculpted elliptical war-belt ring cleanly outside a torso/waist BoneFrame."""
    bm = bmesh.new()
    v_rows = 5
    rings = []
    for rv in range(v_rows):
        zf = (rv / (v_rows - 1)) - 0.5
        z_off = zf * height
        ring = []
        for i in range(segs):
            a = 2.0 * math.pi * i / segs
            rx = math.sin(a) * rx_rad
            fy = math.cos(a) * fy_rad
            # Slight heroic dip at front buckle
            dip = -height * 0.16 * max(0.0, math.cos(a)) ** 2
            p = bone.point(t_along, rx, fy, z_off + dip)
            ring.append(bm.verts.new(p))
        rings.append(ring)

    for rv in range(v_rows - 1):
        ra, rb = rings[rv], rings[rv + 1]
        for i in range(segs):
            ni = (i + 1) % segs
            bm.faces.new((ra[i], ra[ni], rb[ni], rb[i]))

    obj = _make_bmesh_obj(name, bm, mat, smooth=True)
    if blocker_objs:
        enforce_body_clearance(obj, blocker_objs, min_gap=min_gap, smooth_iters=3)
    _ensure_outward_normals_from_point(obj, bone.point(t_along, 0.0, 0.0))

    sol = obj.modifiers.new("BeltSolid", 'SOLIDIFY')
    sol.thickness = thickness
    sol.offset = 1.0  # solidify strictly outward away from waist!
    bv = obj.modifiers.new("BeltBevel", 'BEVEL')
    bv.width = thickness * 0.22
    bv.segments = 2
    bv.limit_method = 'ANGLE'
    bv.angle_limit = math.radians(38)
    apply_modifiers(obj)
    set_smooth(obj)
    return obj


def _add_curved_plate_shell(
    name, center, basis, rx_r, ry_r, rz_r, arc_span, mat,
    u_segs=10, v_segs=8, thickness=0.012, blocker_objs=None, min_gap=0.012,
):
    """Curved beveled hard-surface armor shell (pauldrons, shoulder guards) cleared outside body."""
    bm = bmesh.new()
    grid = []
    for iv in range(v_segs):
        v = (iv / (v_segs - 1)) * 2.0 - 1.0
        row = []
        for iu in range(u_segs):
            u = ((iu / (u_segs - 1)) - 0.5) * arc_span
            # Spherical curved plate facing local -Y (forward)
            px = math.sin(u) * rx_r * math.cos(v * 0.65)
            py = -math.cos(u) * ry_r * math.cos(v * 0.65)
            pz = math.sin(v * 0.82) * rz_r
            row.append(bm.verts.new(center + basis @ Vector((px, py, pz))))
        grid.append(row)

    for iv in range(v_segs - 1):
        for iu in range(u_segs - 1):
            bm.faces.new((grid[iv][iu], grid[iv][iu + 1], grid[iv + 1][iu + 1], grid[iv + 1][iu]))

    obj = _make_bmesh_obj(name, bm, mat, smooth=True)
    if blocker_objs:
        enforce_body_clearance(obj, blocker_objs, min_gap=min_gap, smooth_iters=2)
    _ensure_outward_normals_from_point(obj, center)

    sol = obj.modifiers.new("PlateSolid", 'SOLIDIFY')
    sol.thickness = thickness
    sol.offset = 1.0  # thicken strictly outward away from arm/deltoid!
    apply_modifiers(obj)
    set_smooth(obj)
    return obj


def _add_jagged_lightning(name, p_start, p_end, r_start, r_end, zig_amp, n_segs, seed, mat, avoid_spheres=None):
    """Crackling jagged multi-segment 3D lightning bolt guaranteed clear of face/helmet/torso."""
    v0 = Vector(p_start)
    v1 = Vector(p_end)
    dv = v1 - v0
    d_dir = dv.normalized() if dv.length > 1e-5 else Vector((0.0, 0.0, 1.0))
    ref = Vector((0.0, 1.0, 0.0)) if abs(d_dir.y) < 0.85 else Vector((1.0, 0.0, 0.0))
    u_ax = d_dir.cross(ref).normalized()
    v_ax = d_dir.cross(u_ax).normalized()

    pts = []
    rads = []
    for i in range(n_segs + 1):
        t = i / n_segs
        base = v0.lerp(v1, t)
        # Sharp electric kinks peaking in mid-span, locked tight at ends
        env = math.sin(t * math.pi)
        ang = seed * 3.7 + i * 2.35
        kink_u = (1.0 if math.sin(ang) >= 0 else -1.0) * (0.45 + 0.55 * abs(math.cos(ang * 1.7)))
        kink_v = math.sin(ang * 2.1 + seed) * 0.85
        pt = base + (u_ax * kink_u + v_ax * kink_v) * (zig_amp * env)
        # Push intermediate lightning vertices safely outside face/helmet/torso exclusion spheres
        if avoid_spheres and 0 < i < n_segs:
            for sc, sr in avoid_spheres:
                off = pt - sc
                dist = off.length
                if dist < sr:
                    push = off.normalized() if dist > 1e-5 else Vector((0.0, -1.0, 0.4)).normalized()
                    pt = sc + push * sr
        pts.append(pt)
        rads.append(r_start * (1.0 - t) + r_end * t)

    return add_tapered_curve_mesh(name, pts, rads, mat, segs=6, cap_ends=True)


def _add_hex_basalt_column(name, center_xy, z_bottom, z_top, radius, tilt_deg, mat, seed=1):
    """Craggy angled hexagonal Asgardian basalt pillar with flat bottom at z_bottom."""
    bm = bmesh.new()
    segs = 6
    rot_m = rot_deg(tilt_deg[0], tilt_deg[1], tilt_deg[2])
    top_center = Vector((center_xy[0], center_xy[1], z_top))
    bot_center = Vector((center_xy[0], center_xy[1], z_bottom))

    bot_ring = []
    top_ring = []
    for i in range(segs):
        a = 2.0 * math.pi * i / segs + seed * 0.35
        jit = 0.88 + 0.22 * math.sin(i * 2.7 + seed * 1.9)
        r = radius * jit
        local_xy = Vector((math.cos(a) * r, math.sin(a) * r, 0.0))
        pb = bot_center + Vector((local_xy.x * 1.12, local_xy.y * 1.12, 0.0))
        # Angled cleaved basalt fracture cap on top
        pt_off = rot_m @ Vector((local_xy.x * 0.92, local_xy.y * 0.92, 0.0))
        pt = top_center + Vector((pt_off.x, pt_off.y, pt_off.z * 0.45))
        bot_ring.append(bm.verts.new(pb))
        top_ring.append(bm.verts.new(pt))

    for i in range(segs):
        ni = (i + 1) % segs
        bm.faces.new((bot_ring[i], bot_ring[ni], top_ring[ni], top_ring[i]))
    bm.faces.new(list(reversed(bot_ring)))
    bm.faces.new(top_ring)

    return _make_bmesh_obj(name, bm, mat, smooth=False, bevel=0.008)


# ---------------------------------------------------------------------------
# THOR (GOD OF THUNDER) — Sculpted Components
# ---------------------------------------------------------------------------

def _build_thor_wing_feather(name, head, sign, root_pt, tip_pt, bow_out, width, mat):
    """Sculpted beveled airfoil metallic feather blade for Thor's winged battle helm."""
    bm = bmesh.new()
    v0 = Vector(root_pt)
    v1 = Vector(tip_pt)
    span = v1 - v0
    up_dir = head.basis @ Vector((0.0, 0.0, 1.0))
    out_dir = (head.basis @ Vector((sign, 0.15, 0.0))).normalized()
    edge_dir = span.normalized().cross(out_dir).normalized()
    if edge_dir.dot(up_dir) < 0.0:
        edge_dir = -edge_dir

    # 5 lengthwise stations with diamond airfoil cross-section
    stations = [
        (0.00, 0.55, 0.007),
        (0.25, 0.96, 0.009),
        (0.58, 1.00, 0.008),
        (0.84, 0.68, 0.005),
        (1.00, 0.12, 0.002),
    ]
    rings = []
    for t, w_mult, thick in stations:
        curve_bow = math.sin(t * math.pi) * bow_out
        center = v0.lerp(v1, t) + out_dir * curve_bow + up_dir * (math.sin(t * math.pi) * 0.014)
        hw = width * 0.5 * w_mult
        ring = [
            bm.verts.new(center + edge_dir * hw),
            bm.verts.new(center + out_dir * thick),
            bm.verts.new(center - edge_dir * hw),
            bm.verts.new(center - out_dir * thick),
        ]
        rings.append(ring)

    for ri in range(len(rings) - 1):
        ra, rb = rings[ri], rings[ri + 1]
        for k in range(4):
            nk = (k + 1) % 4
            bm.faces.new((ra[k], ra[nk], rb[nk], rb[k]))
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])

    return _make_bmesh_obj(name, bm, mat, smooth=False, bevel=0.002)


def _build_thor_helmet_and_wings(head, s, mat_silver, mat_gold):
    """Contoured silver Asgardian battle helmet with brow noseguard, crest & multi-feathered wings."""
    objs = []

    # 1. Contoured open-face silver helmet dome hugging cranium, brow & temples
    bm = bmesh.new()
    u_segs = 24
    v_rings = 9
    grid = []
    for iv in range(v_rings):
        vf = iv / (v_rings - 1)  # 0 = lower rim, 1 = near crown apex
        ring = []
        for iu in range(u_segs):
            # theta = 0 is dead front (+fy), +-pi is back (-fy)
            theta = (iu / u_segs) * 2.0 * math.pi
            c_th = math.cos(theta)
            s_th = math.sin(theta)
            abs_th = abs(theta if theta <= math.pi else theta - 2.0 * math.pi)

            # Sculpted Nordic lower rim profile: fierce V-dip at nosebridge, arch over eyes,
            # protective cheek/temple sweep, clean nape curve over flowing golden hair
            if abs_th < 0.55:
                # Nosebridge V-peak to eyebrow arch
                t_rim = 0.51 + 0.075 * (abs_th / 0.55) ** 1.3
            elif abs_th < 1.38:
                # Sweeping temple/cheek guard dipping over cheekbones
                u_ch = (abs_th - 0.55) / (1.38 - 0.55)
                t_rim = 0.585 - 0.21 * math.sin(u_ch * math.pi)
            else:
                # Back skull rim cleanly above flowing hair
                u_bk = (abs_th - 1.38) / (math.pi - 1.38)
                t_rim = 0.56 - 0.11 * u_bk

            t_val = t_rim + (1.03 - t_rim) * (vf ** 0.86)
            # Dome profile tapering smoothly to crown apex
            dome_r = math.cos(vf * math.pi * 0.48)
            rx_rad = (0.0735 * s) * (0.14 + 0.86 * dome_r)
            fy_rad = (0.0865 * s) * (0.14 + 0.86 * dome_r)
            # Subtle brow flare right along rim
            rim_flare = 1.0 + 0.055 * ((1.0 - vf) ** 2.2) * max(0.0, c_th)

            rx = s_th * rx_rad * rim_flare
            fy = (c_th * fy_rad * rim_flare) + 0.002 * s
            p = head.point(t_val, rx, fy)
            ring.append(bm.verts.new(p))
        grid.append(ring)

    # Crown cap apex vertex
    apex = bm.verts.new(head.point(1.065, 0.0, 0.002 * s))
    for iv in range(v_rings - 1):
        ra, rb = grid[iv], grid[iv + 1]
        for iu in range(u_segs):
            niu = (iu + 1) % u_segs
            bm.faces.new((ra[iu], ra[niu], rb[niu], rb[iu]))
    top_ring = grid[-1]
    for iu in range(u_segs):
        niu = (iu + 1) % u_segs
        bm.faces.new((top_ring[iu], top_ring[niu], apex))

    objs.append(_make_bmesh_obj("ThorHelmetDome", bm, mat_silver, smooth=True, solidify=0.011 * s, subsurf=1))

    # 2. Raised metallic crown crest ridge running front-to-back
    crest_pts = []
    crest_rads = []
    for i in range(9):
        f = i / 8.0
        ang = -0.35 + f * (math.pi + 0.45)
        t_c = 0.56 + 0.515 * math.sin(max(0.0, min(math.pi, ang)))
        fy_c = 0.088 * s * math.cos(ang)
        crest_pts.append(head.point(t_c, 0.0, fy_c))
        crest_rads.append((0.009 + 0.007 * math.sin(f * math.pi)) * s)
    objs.append(add_tapered_curve_mesh("ThorHelmetCrest", crest_pts, crest_rads, mat_silver, segs=6))

    # 3. Embossed gold Nordic brow filigree trim band
    brow_pts = []
    brow_rads = []
    for i in range(11):
        ang = ((i / 10.0) - 0.5) * 1.95
        t_b = 0.535 + 0.065 * abs(math.sin(ang))
        brow_pts.append(head.point(t_b, math.sin(ang) * 0.078 * s, math.cos(ang) * 0.091 * s))
        brow_rads.append((0.0065 if abs(ang) < 0.25 else 0.0052) * s)
    objs.append(add_tapered_curve_mesh("ThorHelmetBrowTrim", brow_pts, brow_rads, mat_gold, segs=6))

    # 4. Twin Sweeping Multi-Feathered Silver Wings flaring dramatically backward!
    for side, sign in [("L", -1.0), ("R", 1.0)]:
        boss_pos = head.point(0.66, sign * 0.075 * s, 0.008 * s)
        boss_basis = _basis_from_z(head.basis @ Vector((sign, 0.08, 0.08)), head.basis @ Vector((0, 0, 1)))
        objs.append(add_faceted_cylinder(
            f"ThorWingBoss_{side}", boss_pos, 0.025 * s, 0.020 * s, 0.018 * s,
            boss_basis, mat_silver, segs=12, bevel=0.003, smooth=True,
        ))
        # 6 sculpted sweeping layered feather blades per wing
        feather_specs = [
            # (t_root, fy_root, rx_tip, fy_tip, t_tip, bow, width)
            (0.73,  0.010, 0.205, -0.155, 1.38, 0.026, 0.036),
            (0.69,  0.002, 0.222, -0.185, 1.24, 0.028, 0.036),
            (0.65, -0.006, 0.214, -0.195, 1.07, 0.024, 0.034),
            (0.61, -0.012, 0.194, -0.188, 0.90, 0.020, 0.031),
            (0.57, -0.016, 0.168, -0.172, 0.74, 0.016, 0.028),
            (0.53, -0.020, 0.138, -0.148, 0.60, 0.012, 0.024),
        ]
        for fi, (tr, fyr, rxt, fyt, tt, bow, fw) in enumerate(feather_specs):
            r_pt = head.point(tr, sign * 0.074 * s, fyr * s)
            t_pt = head.point(tt, sign * rxt * s, fyt * s)
            objs.append(_build_thor_wing_feather(
                f"ThorWingFeather_{side}_{fi}", head, sign, r_pt, t_pt, bow * s, fw * s, mat_silver,
            ))

    return objs


def _build_thor_beard_and_eyes(head, s, mat_hair, mat_dark_gold, mat_eye_blue):
    """Sculpted golden Norse warrior beard, sweeping mustache, fierce brows & piercing blue eyes."""
    objs = []

    # 1. Piercing electric-blue eyes + dark-gold fierce brows
    for side, sign in [("L", -1.0), ("R", 1.0)]:
        eye_p = head.point(0.468, sign * 0.0255 * s, 0.0685 * s)
        eye_basis = _basis_from_z(head.basis @ Vector((sign * 0.18, -1.0, 0.0)), head.basis @ Vector((0, 0, 1)))
        objs.append(add_faceted_cylinder(
            f"ThorEye_{side}", eye_p, 0.0085 * s, 0.0065 * s, 0.006 * s,
            eye_basis, mat_eye_blue, segs=10, bevel=0.0, smooth=True,
        ))
        # Fierce furrowed dark-gold eyebrow ridge
        brow_p0 = head.point(0.515, sign * 0.008 * s, 0.076 * s)
        brow_p1 = head.point(0.545, sign * 0.039 * s, 0.069 * s)
        objs.append(add_tapered_curve_mesh(
            f"ThorEyebrow_{side}", [brow_p0, brow_p1], [0.0068 * s, 0.0052 * s], mat_dark_gold, segs=6,
        ))

    # 2. Cohesive Sculpted Golden Norse Beard (full contoured warrior beard hugging jawline & chin)
    beard_locks = [
        # Center chin wedge locks
        ( 0.000, 0.21, 0.058,  0.000, -0.09, 0.056, 0.023, 0.008),
        (-0.019, 0.23, 0.056, -0.015, -0.06, 0.052, 0.020, 0.007),
        ( 0.019, 0.23, 0.056,  0.015, -0.06, 0.052, 0.020, 0.007),
        # Jawline cheek-beard sweeping down into chin point
        (-0.042, 0.35, 0.045, -0.026,  0.00, 0.048, 0.018, 0.008),
        ( 0.042, 0.35, 0.045,  0.026,  0.00, 0.048, 0.018, 0.008),
        (-0.056, 0.43, 0.025, -0.040,  0.08, 0.040, 0.016, 0.008),
        ( 0.056, 0.43, 0.025,  0.040,  0.08, 0.040, 0.016, 0.008),
    ]
    for bi, (rx0, t0, fy0, rx1, t1, fy1, r0, r1) in enumerate(beard_locks):
        p0 = head.point(t0, rx0 * s, fy0 * s)
        pm = head.point((t0 + t1) * 0.5, (rx0 + rx1) * 0.52 * s, (fy0 + fy1) * 0.52 * s + 0.006 * s)
        p1 = head.point(t1, rx1 * s, fy1 * s)
        objs.append(add_tapered_curve_mesh(
            f"ThorBeardLock_{bi}", [p0, pm, p1], [r0 * s, (r0 * 0.74 + r1 * 0.26) * s, r1 * s], mat_hair, segs=8,
        ))

    # Sweeping Viking Mustache (left & right curving downward past corners of mouth)
    for side, sign in [("L", -1.0), ("R", 1.0)]:
        m_pts = [
            head.point(0.285, sign * 0.004 * s, 0.075 * s),
            head.point(0.275, sign * 0.022 * s, 0.074 * s),
            head.point(0.230, sign * 0.038 * s, 0.065 * s),
            head.point(0.155, sign * 0.042 * s, 0.056 * s),
        ]
        m_rads = [0.0102 * s, 0.0115 * s, 0.0096 * s, 0.0056 * s]
        objs.append(add_tapered_curve_mesh(f"ThorMustache_{side}", m_pts, m_rads, mat_hair, segs=8))

    return objs


def _build_mjolnir(hand_R, s, mat_uru, mat_uru_dark, mat_leather, mat_silver):
    """Iconic Forged Uru-Steel Mjolnir with chamfered head, embossed trim, wrapped handle & pommel strap."""
    objs = []
    grip_pt = hand_R.point(0.50, 0.0, 0.012 * s)

    # Hammer handle runs upward & slightly outward-forward from Thor's raised right fist
    # so the massive Uru hammerhead crowns the top-right apex of the silhouette!
    h_up = (hand_R.vec.normalized() * 0.55 + Vector((0.22, -0.26, 0.85))).normalized()
    strike_hint = Vector((-0.24, -0.92, -0.28)).normalized()
    h_side = h_up.cross(strike_hint).normalized()
    h_long = h_side.cross(h_up).normalized()
    # Orthonormal basis: X = h_side, Y = h_long (striking faces), Z = h_up (handle axis)
    h_basis = Matrix((h_side, h_long, h_up)).transposed()

    # 1. Wrapped dark-leather handle extending below fist to pommel & up through head
    shaft_center = grip_pt + h_up * (0.055 * s)
    objs.append(add_faceted_cylinder(
        "MjolnirShaft", shaft_center, 0.019 * s, 0.022 * s, 0.37 * s,
        h_basis, mat_leather, segs=12, bevel=0.002, smooth=True,
    ))
    # Raised leather grip rings
    for gi, g_off in enumerate([-0.085, -0.042, 0.0, 0.042, 0.085, 0.125]):
        objs.append(add_faceted_cylinder(
            f"MjolnirGripRing_{gi}", grip_pt + h_up * (g_off * s),
            0.0235 * s, 0.0235 * s, 0.014 * s,
            h_basis, mat_uru_dark if gi in (0, 5) else mat_leather,
            segs=12, bevel=0.002, smooth=True,
        ))

    # 2. Beveled metallic silver pommel cap & dynamic whipping leather wrist-loop strap
    pommel_pt = grip_pt - h_up * (0.135 * s)
    objs.append(add_faceted_cylinder(
        "MjolnirPommel", pommel_pt, 0.024 * s, 0.028 * s, 0.032 * s,
        h_basis, mat_silver, segs=12, bevel=0.004, smooth=True,
    ))
    strap_pts = [
        pommel_pt - h_up * (0.012 * s),
        pommel_pt - h_up * (0.065 * s) + Vector((-0.025, 0.025, -0.02)) * s,
        pommel_pt - h_up * (0.115 * s) + Vector((-0.058, 0.048, -0.04)) * s,
        pommel_pt - h_up * (0.105 * s) + Vector((-0.035, 0.055, -0.01)) * s,
        pommel_pt - h_up * (0.045 * s) + Vector((-0.010, 0.028, -0.005)) * s,
        pommel_pt - h_up * (0.012 * s),
    ]
    objs.append(add_tapered_curve_mesh("MjolnirStrap", strap_pts, 0.0072 * s, mat_leather, segs=6))

    # 3. Massive Forged Uru-Steel Hammerhead (chamfered octagonal-beveled Mjolnir block!)
    head_center = grip_pt + h_up * (0.245 * s)
    head_size = (0.140 * s, 0.255 * s, 0.140 * s)  # X=width, Y=length(striking), Z=height
    objs.append(add_faceted_box(
        "MjolnirHead", head_center, head_size, h_basis, mat_uru, bevel=0.022 * s, smooth=False,
    ))

    # Embossed dark-steel trim bands framing both striking faces + recessed end plates
    for sgn, tag in [(-1.0, "Front"), (1.0, "Back")]:
        band_pos = head_center + h_long * (sgn * 0.092 * s)
        objs.append(add_faceted_box(
            f"MjolnirTrimBand_{tag}", band_pos, (0.146 * s, 0.022 * s, 0.146 * s),
            h_basis, mat_uru_dark, bevel=0.004 * s, smooth=False,
        ))
        face_pos = head_center + h_long * (sgn * 0.129 * s)
        objs.append(add_faceted_box(
            f"MjolnirStrikePlate_{tag}", face_pos, (0.096 * s, 0.010 * s, 0.096 * s),
            h_basis, mat_silver, bevel=0.003 * s, smooth=False,
        ))

    # Raised crown shaft cap boss & lower socket collar
    objs.append(add_faceted_cylinder(
        "MjolnirCrownBoss", head_center + h_up * (0.074 * s),
        0.032 * s, 0.024 * s, 0.018 * s, h_basis, mat_silver, segs=8, bevel=0.003, smooth=False,
    ))
    objs.append(add_faceted_cylinder(
        "MjolnirSocketCollar", head_center - h_up * (0.076 * s),
        0.028 * s, 0.036 * s, 0.026 * s, h_basis, mat_uru_dark, segs=8, bevel=0.003, smooth=False,
    ))

    return objs, head_center, h_long, h_up


def _build_asgardian_basalt_base(foot_L, foot_R, s, mat_basalt, mat_lightning_core):
    """Cracked dark Asgardian basalt rock outcrop supporting BOTH lunging boots cleanly."""
    objs = []
    # Compute exact boot sole coordinates so both boots plant solidly into the rock crags!
    sole_L = foot_L.mid + Vector((0.0, 0.0, -0.030 * s))
    sole_R = foot_R.mid + Vector((0.0, 0.0, -0.030 * s))
    z_floor = min(sole_L.z, sole_R.z) - 0.135 * s

    # Broad stepped central crag base
    cx = (sole_L.x + sole_R.x) * 0.5
    cy = (sole_L.y + sole_R.y) * 0.5
    main_h = max(sole_L.z, sole_R.z) - z_floor + 0.012 * s
    rock_main = add_sculpted_rock_mound(
        "ThorBasaltMain", (cx, cy, z_floor), (0.39 * s, 0.48 * s, main_h * 0.92), mat_basalt, seed=7,
    )
    objs.append(rock_main)

    # Front craggy basalt peak directly beneath planted left boot
    peak_L_h = (sole_L.z - z_floor) + 0.024 * s
    rock_L = add_sculpted_rock_mound(
        "ThorBasaltPeakL", (sole_L.x - 0.01 * s, sole_L.y - 0.03 * s, z_floor),
        (0.24 * s, 0.25 * s, peak_L_h), mat_basalt, seed=13,
    )
    objs.append(rock_L)

    # Rear braced basalt shelf directly beneath planted right boot
    peak_R_h = (sole_R.z - z_floor) + 0.024 * s
    rock_R = add_sculpted_rock_mound(
        "ThorBasaltShelfR", (sole_R.x + 0.02 * s, sole_R.y + 0.02 * s, z_floor),
        (0.22 * s, 0.23 * s, peak_R_h), mat_basalt, seed=21,
    )
    objs.append(rock_R)

    # 5 Angular Fractured Hexagonal Asgardian Basalt Columns flanking the outcrop
    col_specs = [
        ((sole_L.x - 0.22 * s, sole_L.y - 0.10 * s), peak_L_h * 0.95, 0.095 * s, (12, -16, 15), 3),
        ((sole_L.x + 0.21 * s, sole_L.y - 0.14 * s), peak_L_h * 0.88, 0.090 * s, (10, 18, -22), 5),
        ((cx - 0.27 * s, cy + 0.14 * s), main_h * 0.86, 0.105 * s, (-8, -14, 30), 8),
        ((sole_R.x + 0.18 * s, sole_R.y - 0.08 * s), peak_R_h * 0.92, 0.092 * s, (8, 16, 12), 11),
        ((sole_R.x - 0.12 * s, sole_R.y + 0.18 * s), peak_R_h * 0.82, 0.088 * s, (-14, -8, -18), 14),
    ]
    for ci, (cxy, ch, cr, tilt, sd) in enumerate(col_specs):
        col = _add_hex_basalt_column(
            f"ThorBasaltCol_{ci}", cxy, z_floor, z_floor + ch, cr, tilt, mat_basalt, seed=sd,
        )
        objs.append(col)

    # Apply dark volcanic basalt cavity-wash vertex paint to all stone chunks
    for ro in objs:
        _paint_solid_cavity(ro, "#252b35", cavity_strength=0.60, rim_hex="#4e5868")

    # Glowing electric-blue lightning crack fissures along front basalt face
    fissure_a = Vector((sole_L.x + 0.08 * s, sole_L.y - 0.17 * s, sole_L.z + 0.015 * s))
    fissure_b = Vector((sole_L.x + 0.24 * s, sole_L.y - 0.23 * s, z_floor + 0.035 * s))
    fissure_c = Vector((sole_L.x - 0.18 * s, sole_L.y - 0.21 * s, z_floor + 0.040 * s))
    objs.append(_add_jagged_lightning("ThorRockCrack_0", fissure_a, fissure_b, 0.009 * s, 0.004 * s, 0.022 * s, 5, 31, mat_lightning_core))
    objs.append(_add_jagged_lightning("ThorRockCrack_1", fissure_a, fissure_c, 0.008 * s, 0.003 * s, 0.020 * s, 5, 47, mat_lightning_core))

    return objs, z_floor, fissure_a


def build_hero_thor(models_dir, mobile_dir):
    """Build museum-grade WizKids Hero-Tabletop THOR (God of Thunder) and dual-export."""
    clear_scene()
    all_objs = []

    # 8.3-head towering muscular Asgardian physique in commanding battle-charge power lunge!
    s = 1.10
    b = 1.22
    pose = {
        "pelvis_offset": (0.0, 0.02, -0.09),
        "pelvis_rot": (6, -5, 16),
        "spine_rot": (5, 3, -10),
        "chest_rot": (2, 4, -10),
        "head_rot": (-6, -3, 10),
        # Aggressive forward lunge planting left boot on basalt peak; right leg braced back
        "hip_L": (-60, 14, 10),
        "knee_L": 68,
        "ankle_L": (-14, 0, 0),
        "hip_R": (20, -14, -12),
        "knee_R": 14,
        "ankle_R": (-36, 0, 0),
        # Right arm swung HIGH overhead & back wielding Mjolnir; Left arm braced wide-forward
        "shoulder_R": (-196, 24, -16),
        "elbow_R": 28,
        "elbow_twist_R": -10,
        "shoulder_L": (-36, 28, 10),
        "elbow_L": 48,
        "elbow_twist_L": 18,
    }
    skel = HeroSkeleton(scale=s, bulk=b, pose=pose)

    # Materials (calibrated for bright tabletop directional + hemisphere lighting!)
    mat_body = make_pbr_mat(
        "ThorStatueBody", color_hex="#182034", metallic=0.08, roughness=0.42,
        coat=0.14, coat_roughness=0.26, use_vertex_color=True, mobile_mat_type=0,
    )
    mat_tunic_trim = make_pbr_mat(
        "ThorTunicTrim", color_hex="#1f2940", metallic=0.20, roughness=0.42,
        coat=0.20, coat_roughness=0.24, mobile_mat_type=0,
    )
    mat_silver = make_pbr_mat(
        "ThorAsgardSilver", color_hex="#d8e3f0", metallic=0.66, roughness=0.24,
        coat=0.35, coat_roughness=0.14, mobile_mat_type=1,
    )
    mat_uru = make_pbr_mat(
        "ThorUruSteel", color_hex="#aab8ca", metallic=0.64, roughness=0.26,
        coat=0.32, coat_roughness=0.16, mobile_mat_type=1,
    )
    mat_uru_dark = make_pbr_mat(
        "ThorUruDark", color_hex="#56657c", metallic=0.58, roughness=0.32,
        coat=0.26, coat_roughness=0.20, mobile_mat_type=1,
    )
    mat_gold = make_pbr_mat(
        "ThorBronzeGold", color_hex="#f2bc49", metallic=0.64, roughness=0.26,
        coat=0.34, coat_roughness=0.16, mobile_mat_type=1,
    )
    mat_hair = make_pbr_mat(
        "ThorGoldenHair", color_hex="#e6b645", metallic=0.05, roughness=0.44,
        sheen=0.32, coat=0.10, mobile_mat_type=0,
    )
    mat_hair_mane = make_pbr_mat(
        "ThorGoldenMane", color_hex="#e4b342", metallic=0.05, roughness=0.44,
        sheen=0.34, coat=0.10, use_vertex_color=True, mobile_mat_type=0,
    )
    mat_dark_gold = make_pbr_mat(
        "ThorDarkGoldBrow", color_hex="#9c6e1e", metallic=0.04, roughness=0.52, mobile_mat_type=0,
    )
    mat_leather = make_pbr_mat(
        "ThorOiledLeather", color_hex="#5c381f", metallic=0.04, roughness=0.62, mobile_mat_type=0,
    )
    mat_cape = make_pbr_mat(
        "ThorCrimsonCape", color_hex="#b0151f", metallic=0.02, roughness=0.56,
        sheen=0.50, coat=0.05, use_vertex_color=True, mobile_mat_type=0,
    )
    mat_basalt = make_pbr_mat(
        "ThorBasaltRock", color_hex="#2d3542", metallic=0.06, roughness=0.84,
        use_vertex_color=True, mobile_mat_type=0,
    )
    mat_eye_blue = make_pbr_mat(
        "ThorThunderEye", color_hex="#68dcff", metallic=0.0, roughness=0.12,
        emission_hex="#38b8ff", emission_strength=3.6, mobile_mat_type=3,
    )
    mat_lightning_core = make_pbr_mat(
        "ThorLightningCore", color_hex="#d6f8ff", metallic=0.0, roughness=0.10,
        emission_hex="#68e4ff", emission_strength=5.8, mobile_mat_type=3,
    )
    mat_lightning_aura = make_pbr_mat(
        "ThorLightningAura", color_hex="#3ebeff", metallic=0.0, roughness=0.14,
        emission_hex="#24a4ff", emission_strength=3.4, alpha=0.74, mobile_mat_type=4,
    )

    # 1. Seamless Striated Muscular Voxel-Remeshed Statue
    statue = build_anatomical_statue(
        "ThorBodySculpt",
        skel,
        cfg={
            "musculature": 1.22,
            "lean": 1.02,
            "include_head": True,
            "include_boots": True,
            "voxel_size": 0.0066 * s,
            "smooth_iters": 14,
            "decimate_ratio": 0.38,
            "hands": {"L": "fist", "R": "fist"},
        },
        mat=mat_body,
    )
    all_objs.append(statue)

    # Cavity-wash Hero-Tabletop comic-book vertex paint on Thor's muscular statue
    # (Solid clean blue/slate boots & clean sleeveless seams; fine straps/trim are crisp 3D meshes!)
    SKIN = hex_to_srgb("#e2a980")
    SKIN_WARM = hex_to_srgb("#d2966c")
    TUNIC = hex_to_srgb("#182034")
    TUNIC_HI = hex_to_srgb("#253250")
    BOOT_SLATE = hex_to_srgb("#385074")
    BOOT_SLATE_HI = hex_to_srgb("#4a6894")
    BOOT_SOLE = hex_to_srgb("#1e2738")
    STEEL_BRACER = hex_to_srgb("#55647c")
    GOLD_BEARD = hex_to_srgb("#e0aa3a")
    DARK_GOLD = hex_to_srgb("#8c611a")
    EYE_WHITE = hex_to_srgb("#eef7ff")
    EYE_BLUE = hex_to_srgb("#34b8ff")

    chest = skel.b("chest")
    abd = skel.b("abdomen")
    pelv = skel.b("pelvis")
    head = skel.b("head")
    neck = skel.b("neck")

    def thor_paint_fn(wpos, wnorm):
        bname, bt, _ = skel.closest_bone(wpos)
        t_c, rx_c, fy_c = chest.world_to_local(wpos)
        t_a, rx_a, fy_a = abd.world_to_local(wpos)
        t_h, rx_h, fy_h = head.world_to_local(wpos)

        # Head & bearded heroic human face
        if bname == "head" or (bname == "neck" and t_h > -0.06 and fy_h > 0.015 * s):
            if t_h > 0.62 or fy_h < 0.005 * s:
                return GOLD_BEARD
            # Piercing electric-blue eyes + white sclera
            if fy_h > 0.044 * s and 0.42 < t_h < 0.51 and 0.015 * s < abs(rx_h) < 0.036 * s:
                if 0.020 * s < abs(rx_h) < 0.030 * s and 0.44 < t_h < 0.495:
                    return EYE_BLUE
                return EYE_WHITE
            # Fierce furrowed dark-gold eyebrows
            if fy_h > 0.048 * s and 0.515 < t_h < 0.585 and 0.007 * s < abs(rx_h) < 0.043 * s:
                return DARK_GOLD
            # Golden Viking beard & mustache zone across lower jaw/chin
            if t_h < 0.28 and fy_h > 0.008 * s:
                return GOLD_BEARD
            if t_h < 0.36 and abs(rx_h) > 0.038 * s:
                return GOLD_BEARD
            if 0.25 < t_h < 0.315 and abs(rx_h) < 0.034 * s and fy_h > 0.042 * s:
                return GOLD_BEARD
            return SKIN

        # Muscular neck transitioning cleanly under the 3D sculpted collar trim
        if bname == "neck":
            if bt < 0.16:
                return TUNIC
            return SKIN

        # Clean sleeveless armhole seam (physical 3D black-and-silver armhole collar wraps bt ~0.04..0.15!)
        if bname.startswith("uarm"):
            if bt < 0.09 and abs(rx_c) < 0.185 * b * s:
                return TUNIC
            return SKIN

        # Bare muscular forearms + clean dark steel underlayer beneath 3D wrist bracers
        if bname.startswith("farm"):
            if bt > 0.58:
                return STEEL_BRACER
            return SKIN

        if bname.startswith("hand"):
            return SKIN_WARM if bt < 0.10 else SKIN

        # Deep navy-black Asgardian warrior tunic on torso/abdomen/pelvis (3D golden war belt sits outside!)
        if bname in ("abdomen", "pelvis"):
            rib = 0.5 + 0.5 * math.sin(t_a * 16.0)
            return lerp_rgb(TUNIC, TUNIC_HI, rib * 0.20)

        if bname == "chest":
            panel = 0.5 + 0.5 * math.sin(t_c * 14.0 + abs(rx_c) * 20.0)
            return lerp_rgb(TUNIC, TUNIC_HI, panel * 0.22)

        # Deep navy armored thighs
        if bname.startswith("thigh"):
            return TUNIC

        # Clean SOLID slate-blue Asgardian boots (NO blotchy painted stripes — crisp 3D gold rings wrap outside!)
        if bname.startswith("shin"):
            sh_b = skel.b(bname)
            ts, _rxs, _fys = sh_b.world_to_local(wpos)
            if ts < 0.15:
                return TUNIC
            return lerp_rgb(BOOT_SLATE, BOOT_SLATE_HI, max(0.0, wnorm.z * 0.5 + 0.5) * 0.45)

        # Clean solid slate-blue boot feet with dark sole
        if bname.startswith("foot"):
            return BOOT_SOLE if wnorm.z < -0.45 else BOOT_SLATE

        return TUNIC

    paint_statue_vertex_colors(statue, thor_paint_fn, cavity_strength=0.46)
    statue_bvh = _build_bvh_list([statue])

    # 2. 6 Raised 3D Gleaming Silver Chest Medallions (BVH-snapped flush & proud onto torso!)
    disc_specs = [
        # (bone, t, rx_mag, rad)
        (chest, 0.74, 0.088 * b, 0.036),
        (chest, 0.42, 0.076 * b, 0.033),
        (abd,   0.78, 0.062 * b, 0.030),
    ]
    for row_i, (bn, tv, rxm, rad) in enumerate(disc_specs):
        for side, sign in [("L", -1.0), ("R", 1.0)]:
            out_dir = (bn.basis @ Vector((sign * 0.26, -1.0, 0.0))).normalized()
            inner_pt = bn.point(tv, sign * rxm * s, 0.0)
            hit_pt, hit_norm = _snap_to_surface(
                statue_bvh, inner_pt, out_dir, probe_dist=0.26 * s,
                fallback_pt=bn.point(tv, sign * rxm * s, 0.135 * s),
            )
            disc_dir = (out_dir * 0.65 + hit_norm * 0.35).normalized()
            d_basis = _basis_from_z(disc_dir, bn.basis @ Vector((0, 0, 1)))
            disc_center = hit_pt + disc_dir * (0.005 * s)
            all_objs.append(add_faceted_cylinder(
                f"ThorChestDisc_{row_i}_{side}", disc_center, rad * s, rad * 0.86 * s, 0.020 * s,
                d_basis, mat_silver, segs=18, bevel=0.003 * s, smooth=True,
            ))
            # Subtle raised inner Asgardian medallion boss ring
            all_objs.append(add_faceted_cylinder(
                f"ThorChestDiscBoss_{row_i}_{side}", disc_center + disc_dir * (0.009 * s),
                rad * 0.56 * s, rad * 0.46 * s, 0.008 * s,
                d_basis, mat_silver, segs=14, bevel=0.002 * s, smooth=True,
            ))

    # Twin Gleaming GOLDEN Cloak Clasps snapped cleanly to upper shoulders + crimson cape shoulder straps
    clasp_positions = {}
    clasp_dirs = {}
    for side, sign in [("L", -1.0), ("R", 1.0)]:
        out_dir = (chest.basis @ Vector((sign * 0.30, -0.88, 0.34))).normalized()
        inner_pt = chest.point(0.88, sign * 0.138 * b * s, 0.0)
        hit_pt, hit_norm = _snap_to_surface(
            statue_bvh, inner_pt, out_dir, probe_dist=0.22 * s,
            fallback_pt=chest.point(0.90, sign * 0.148 * b * s, 0.072 * s),
        )
        c_dir = (out_dir * 0.60 + hit_norm * 0.40).normalized()
        c_basis = _basis_from_z(c_dir, chest.basis @ Vector((0, 0, 1)))
        clasp_pos = hit_pt + c_dir * (0.010 * s)
        clasp_positions[side] = clasp_pos
        clasp_dirs[side] = c_dir
        all_objs.append(add_faceted_cylinder(
            f"ThorGoldClasp_{side}", clasp_pos, 0.044 * s, 0.036 * s, 0.022 * s,
            c_basis, mat_gold, segs=18, bevel=0.004 * s, smooth=True,
        ))
        all_objs.append(add_faceted_cylinder(
            f"ThorGoldClaspBoss_{side}", clasp_pos + c_dir * (0.011 * s),
            0.022 * s, 0.015 * s, 0.010 * s,
            c_basis, mat_gold, segs=12, bevel=0.002 * s, smooth=True,
        ))

    # 3. Sculpted 3D Golden Asgardian War Belt (BVH-cleared cleanly outside waist!) + Embossed Buckle
    war_belt = _add_curved_belt(
        "ThorWarBelt", abd, 0.04, 0.140 * b * s, 0.135 * b * s, 0.072 * s, 0.017 * s,
        mat_gold, segs=28, blocker_objs=[statue], min_gap=0.009,
    )
    all_objs.append(war_belt)

    belt_bvh = _build_bvh_list([statue, war_belt])
    b_out = (abd.basis @ Vector((0.0, -1.0, 0.0))).normalized()
    b_hit, b_norm = _snap_to_surface(
        belt_bvh, abd.point(0.02, 0.0, 0.0), b_out, probe_dist=0.26 * s,
        fallback_pt=abd.point(0.02, 0.0, 0.145 * s),
    )
    b_dir = (b_out * 0.70 + b_norm * 0.30).normalized()
    b_basis = _basis_from_z(abd.basis @ Vector((0, 0, 1)), -b_dir)
    buckle_pos = b_hit + b_dir * (0.010 * s)
    all_objs.append(add_faceted_box(
        "ThorBeltBuckle", buckle_pos, (0.098 * s, 0.032 * s, 0.090 * s),
        b_basis, mat_gold, bevel=0.007 * s, smooth=False,
    ))
    all_objs.append(add_faceted_box(
        "ThorBeltBuckleInset", buckle_pos + b_dir * (0.014 * s), (0.056 * s, 0.014 * s, 0.052 * s),
        b_basis, mat_uru_dark, bevel=0.004 * s, smooth=False,
    ))

    # 4. Crisp 3D Sculpted Black-and-Silver Shoulder/Armhole Trim Collars, Neck Collar, Wrist Bracers & 3D Golden Boot Straps!
    # Tunic neck collar trim
    all_objs.append(_add_fitted_limb_ring(
        "ThorNeckCollar", statue, neck, 0.00, 0.24, mat_tunic_trim,
        max_search_r=0.10 * b * s, margin=0.004 * s, thickness=0.009 * s, segs=20, fallback_r=0.068 * s,
    ))
    all_objs.append(_add_fitted_limb_ring(
        "ThorNeckSilverTrim", statue, neck, 0.16, 0.27, mat_silver,
        max_search_r=0.10 * b * s, margin=0.006 * s, thickness=0.008 * s, segs=20, fallback_r=0.068 * s,
    ))

    for side in ("L", "R"):
        # Crisp 3D black-and-silver sleeveless armhole collar hiding the torso-to-deltoid transition cleanly!
        ua = skel.b(f"uarm_{side}")
        all_objs.append(_add_fitted_limb_ring(
            f"ThorArmholeCollar_{side}", statue, ua, 0.04, 0.14, mat_tunic_trim,
            max_search_r=0.095 * b * s, margin=0.004 * s, thickness=0.010 * s, segs=20, fallback_r=0.072 * s,
        ))
        all_objs.append(_add_fitted_limb_ring(
            f"ThorArmholeSilverRim_{side}", statue, ua, 0.11, 0.17, mat_silver,
            max_search_r=0.095 * b * s, margin=0.006 * s, thickness=0.009 * s, segs=20, fallback_r=0.070 * s,
        ))

        # Fitted 3D Asgardian steel/gold wrist bracers cleanly outside forearms
        fa = skel.b(f"farm_{side}")
        all_objs.append(_add_fitted_limb_ring(
            f"ThorWristBracer_{side}", statue, fa, 0.58, 0.90, mat_uru_dark,
            max_search_r=0.085 * b * s, margin=0.004 * s, thickness=0.009 * s, segs=18, fallback_r=0.044 * s,
        ))
        all_objs.append(_add_fitted_limb_ring(
            f"ThorBracerGoldTop_{side}", statue, fa, 0.55, 0.63, mat_gold,
            max_search_r=0.085 * b * s, margin=0.007 * s, thickness=0.008 * s, segs=18, fallback_r=0.046 * s,
        ))
        all_objs.append(_add_fitted_limb_ring(
            f"ThorBracerGoldBot_{side}", statue, fa, 0.85, 0.92, mat_gold,
            max_search_r=0.085 * b * s, margin=0.007 * s, thickness=0.008 * s, segs=18, fallback_r=0.038 * s,
        ))

        # Crisp 3D physical golden upper boot cuff + 3 golden strap rings cleanly wrapping the solid slate-blue boots!
        sh = skel.b(f"shin_{side}")
        all_objs.append(_add_fitted_limb_ring(
            f"ThorBootTopCuff_{side}", statue, sh, 0.13, 0.24, mat_gold,
            max_search_r=0.105 * b * s, margin=0.005 * s, thickness=0.011 * s, segs=20,
            fallback_r=0.058 * s, flare_t0=1.04, flare_t1=1.00,
        ))
        for ri, (st0, st1) in enumerate([(0.36, 0.44), (0.57, 0.65), (0.77, 0.85)]):
            all_objs.append(_add_fitted_limb_ring(
                f"ThorBootGoldStrap_{side}_{ri}", statue, sh, st0, st1, mat_gold,
                max_search_r=0.105 * b * s, margin=0.005 * s, thickness=0.0095 * s, segs=20, fallback_r=0.052 * s,
            ))

    # 5. Contoured Silver Asgardian Battle Helmet + Sweeping Multi-Feathered Wings
    all_objs.extend(_build_thor_helmet_and_wings(head, s, mat_silver, mat_gold))

    # 6. Sculpted Golden Viking Beard, Mustache & Piercing Blue Eyes
    all_objs.extend(_build_thor_beard_and_eyes(head, s, mat_hair, mat_dark_gold, mat_eye_blue))

    # 7. Sculpted Cracked Dark Asgardian Basalt Rock Outcrop (built before cape so we clamp hem cleanly)
    foot_L = skel.b("foot_L")
    foot_R = skel.b("foot_R")
    rock_objs, z_floor, rock_crack_pt = _build_asgardian_basalt_base(foot_L, foot_R, s, mat_basalt, mat_lightning_core)
    all_objs.extend(rock_objs)

    # 8. Sweeping Pleated Royal Crimson Cape with FULL BVH Body Clearance (ZERO clipping!)
    cape_sh_L = chest.point(0.90, -0.165 * b * s, -0.042 * s)
    cape_sh_R = chest.point(0.90,  0.165 * b * s, -0.042 * s)
    cape_top_z = (cape_sh_L.z + cape_sh_R.z) * 0.5
    cape_len = min(0.92, max(0.74, cape_top_z - (z_floor + 0.08)))
    cape_obj = add_draped_cape(
        "ThorCrimsonCape",
        cape_sh_L,
        cape_sh_R,
        mat_cape,
        length=cape_len,
        bottom_width_mult=2.35,
        wind_x=-0.30,
        flare_back=0.40,
        folds=4.5,
        fold_depth=0.044,
        thickness=0.015,
        collar_lift=0.028,
        body_objs=[statue, war_belt],
    )
    # Sweep lowest hem gently up & back above basalt floor without pinching or piercing rocks
    for v in cape_obj.data.vertices:
        if v.co.z < z_floor + 0.055:
            overshoot = (z_floor + 0.055) - v.co.z
            v.co.z = z_floor + 0.055
            v.co.y += overshoot * 0.55
    cape_obj.data.update()
    _paint_solid_cavity(cape_obj, "#b0151f", cavity_strength=0.58, rim_hex="#dc2a34")
    all_objs.append(cape_obj)

    # Sculpted crimson cloth shoulder cape-straps tucking cleanly BEHIND golden clasps & arching into cape!
    cape_strap_objs = []
    for side, sign, cape_anchor in [("L", -1.0, cape_sh_L), ("R", 1.0, cape_sh_R)]:
        p_clasp = clasp_positions[side] - clasp_dirs[side] * (0.006 * s) + (chest.basis @ Vector((0.0, 0.0, 0.010 * s)))
        p_apex = chest.point(1.03, sign * 0.155 * b * s, 0.008 * s)
        p_back = cape_anchor + Vector((0.0, 0.068, 0.012))
        bm_st = bmesh.new()
        st_rows = 7
        st_cols = 5
        st_grid = []
        side_ax = (chest.basis @ Vector((1.0, 0.0, 0.0))).normalized()
        for ir in range(st_rows):
            t = ir / (st_rows - 1)
            # Quadratic Bezier over the trapezius
            c_pt = ((1.0 - t) ** 2) * p_clasp + 2.0 * (1.0 - t) * t * p_apex + (t ** 2) * p_back
            w_half = (0.028 + 0.018 * t) * s
            row = []
            for ic in range(st_cols):
                u = (ic / (st_cols - 1)) * 2.0 - 1.0
                arch = Vector((0.0, 0.0, 0.005 * (1.0 - u * u) * s))
                row.append(bm_st.verts.new(c_pt + side_ax * (u * w_half) + arch))
            st_grid.append(row)
        for ir in range(st_rows - 1):
            for ic in range(st_cols - 1):
                bm_st.faces.new((st_grid[ir][ic], st_grid[ir][ic + 1], st_grid[ir + 1][ic + 1], st_grid[ir + 1][ic]))
        strap_obj = _make_bmesh_obj(f"ThorCapeShoulderStrap_{side}", bm_st, mat_cape, smooth=True)
        enforce_body_clearance(strap_obj, [statue], min_gap=0.006, push_bias=Vector((0.0, 0.25, 1.0)), smooth_iters=2)
        _ensure_outward_normals_along_dir(strap_obj, Vector((0.0, 0.15, 1.0)))
        sol = strap_obj.modifiers.new("StrapSolid", 'SOLIDIFY')
        sol.thickness = 0.009 * s
        sol.offset = 1.0
        apply_modifiers(strap_obj)
        set_smooth(strap_obj)
        _paint_solid_cavity(strap_obj, "#b0151f", cavity_strength=0.52, rim_hex="#dc2a34")
        cape_strap_objs.append(strap_obj)
        all_objs.append(strap_obj)

    # 9. Lush Cohesive Sculpted Norse Golden Hair Mane flowing smoothly OVER his red cape!
    # Lowered hair anchor bone sits snugly inside the lower helmet dome so hair emerges cleanly from the nape
    # without poking through the silver helmet crown, and automatically clears [statue, cape_obj]!
    hair_bone = BoneFrame(
        "ThorHairAnchor",
        head.point(-0.10, 0.0, 0.006 * s),
        head.point(0.72, 0.0, 0.006 * s),
        head.basis,
    )
    hair_mane = add_sculpted_hair_mane(
        "ThorGoldenMane",
        hair_bone,
        mat_hair_mane,
        length=0.38 * s,
        width=0.20 * s,
        sweep_x=-0.12 * s,
        sweep_back=0.15 * s,
        layers=8,
        body_objs=[statue, cape_obj] + cape_strap_objs,
    )
    _paint_solid_cavity(hair_mane, "#dfa938", cavity_strength=0.46, rim_hex="#fae08c")
    all_objs.append(hair_mane)

    # 10. Iconic Forged Uru-Steel Mjolnir gripped in raised right fist
    hand_R = skel.b("hand_R")
    mjolnir_objs, mj_center, mj_long, mj_up = _build_mjolnir(
        hand_R, s, mat_uru, mat_uru_dark, mat_leather, mat_silver,
    )
    all_objs.extend(mjolnir_objs)

    # 11. 5 Jagged Glowing Electric-Blue Lightning Bolts arcing cleanly clear of face, helmet & torso!
    sh_R_outer = chest.point(0.90, 0.225 * b * s, 0.02 * s)
    hand_L_pt = skel.b("hand_L").point(0.55, 0.0, 0.02 * s)
    farm_R_outer = skel.b("farm_R").point(0.45) + Vector((0.065, -0.025, 0.0)) * s
    mj_front = mj_center + mj_long * (0.125 * s)
    mj_back = mj_center - mj_long * (0.125 * s)
    mj_top = mj_center + mj_up * (0.08 * s)

    # Exclusion spheres guaranteeing NO lightning kink ever stabs Thor's face, winged helmet, or torso!
    avoid_body = [
        (head.point(0.55, 0.0, 0.0), 0.22 * s),
        (chest.point(0.58, 0.0, 0.0), 0.24 * s),
    ]

    bolt_specs = [
        # 1. Arcing from Mjolnir's striking face cleanly down outside Thor's right shoulder
        (mj_front, sh_R_outer, 0.0085 * s, 0.0045 * s, 0.042 * s, 7, 11, True),
        # 2. Sky-fork surging fiercely upward from Mjolnir's crown into the storm
        (mj_top, mj_top + Vector((0.08, -0.05, 0.24)) * s, 0.009 * s, 0.0025 * s, 0.048 * s, 6, 23, True),
        # 3. High storm-crown bolt leaping outward-back from Mjolnir well above helmet wings!
        (mj_back, mj_back + Vector((-0.24, 0.09, 0.18)) * s, 0.008 * s, 0.003 * s, 0.046 * s, 7, 37, False),
        # 4. Tight crackling coil wrapping Mjolnir down outside his right forearm
        (mj_front + Vector((0.03, 0.0, -0.02)) * s, farm_R_outer, 0.007 * s, 0.0035 * s, 0.036 * s, 6, 53, True),
        # 5. Grounding thunderbolt blasting from left fist down into the cracked basalt rock!
        (hand_L_pt, rock_crack_pt, 0.009 * s, 0.0055 * s, 0.054 * s, 8, 71, True),
    ]
    for bi, (p0, p1, r0, r1, amp, segs, sd, add_aura) in enumerate(bolt_specs):
        all_objs.append(_add_jagged_lightning(
            f"ThorLightningCore_{bi}", p0, p1, r0, r1, amp, segs, sd, mat_lightning_core, avoid_spheres=avoid_body,
        ))
        if add_aura:
            all_objs.append(_add_jagged_lightning(
                f"ThorLightningAura_{bi}", p0, p1, r0 * 1.85, r1 * 1.75, amp * 1.06, segs, sd + 2,
                mat_lightning_aura, avoid_spheres=avoid_body,
            ))

    # Ground cleanly on z=0.0 and dual-export!
    ground_scene_objects(all_objs, target_min_z=0.0)
    export_hero_dual("hero_thor", all_objs, models_dir, mobile_dir, mobile_target_tris=2100)


# ---------------------------------------------------------------------------
# DOCTOR DOOM (MONARCH OF LATVERIA) — Sculpted Components
# ---------------------------------------------------------------------------

def _build_doom_mask(head, s, mat_steel_bright, mat_steel_rivet, mat_dark_cavity, mat_doom_eyes):
    """
    Sharp Faceted Metallic Steel Doctor Doom Death-Mask:
      - Recessed dark inner cranium & eye/mouth cavities
      - Riveted scowling brow ridge & forehead plate
      - Chiseled gleaming brushed-steel cheekbones & angular bridge noseplate
      - Intense glaring golden-white eyes recessed in dark sockets
      - Angled riveted steel jawplate & crisp 5-bar recessed steel mouth grille
    """
    objs = []

    # 1. Dark recessed inner skull/socket cavity (creates deep shadow inside eye slits & mouth grille)
    bm_cav = bmesh.new()
    ret = bmesh.ops.create_uvsphere(bm_cav, u_segments=14, v_segments=10, radius=1.0)
    xf_cav = (
        Matrix.Translation(head.point(0.46, 0.0, 0.006 * s))
        @ head.basis.to_4x4()
        @ Matrix.Diagonal((0.056 * s, 0.068 * s, 0.072 * s, 1.0))
    )
    bmesh.ops.transform(bm_cav, matrix=xf_cav, verts=ret["verts"])
    objs.append(_make_bmesh_obj("DoomMaskCavity", bm_cav, mat_dark_cavity, smooth=True))

    # 2. Faceted Scowling Metallic Steel Brow & Forehead Plate
    bm_brow = bmesh.new()
    # Build crisp angular faceted brow visor: 5 columns (far-L, mid-L, center-scowl, mid-R, far-R) x 3 rows
    brow_rows = [
        # (t_center, t_mid, t_side, rx_mid, rx_side, fy_center, fy_mid, fy_side)
        (0.525, 0.555, 0.580, 0.036, 0.066, 0.082, 0.079, 0.044),  # lower scowling brow rim
        (0.650, 0.665, 0.675, 0.042, 0.068, 0.086, 0.080, 0.038),  # proud faceted brow ridge
        (0.840, 0.825, 0.785, 0.038, 0.064, 0.072, 0.066, 0.024),  # upper forehead sloping into hood
    ]
    brow_grid = []
    for tc, tm, ts, rxm, rxs, fyc, fym, fys in brow_rows:
        row_pts = [
            head.point(ts, -rxs * s, fys * s),
            head.point(tm, -rxm * s, fym * s),
            head.point(tc,  0.0,     fyc * s),
            head.point(tm,  rxm * s, fym * s),
            head.point(ts,  rxs * s, fys * s),
        ]
        brow_grid.append([bm_brow.verts.new(p) for p in row_pts])
    for r in range(len(brow_grid) - 1):
        for c in range(4):
            bm_brow.faces.new((brow_grid[r][c], brow_grid[r][c + 1], brow_grid[r + 1][c + 1], brow_grid[r + 1][c]))
    objs.append(_make_bmesh_obj("DoomMaskBrow", bm_brow, mat_steel_bright, smooth=False, solidify=0.010 * s, bevel=0.002 * s))

    # 3. Sharp Faceted Bridge Noseplate descending cleanly from scowling brow
    bm_nose = bmesh.new()
    n_top_L = bm_nose.verts.new(head.point(0.56, -0.011 * s, 0.081 * s))
    n_top_R = bm_nose.verts.new(head.point(0.56,  0.011 * s, 0.081 * s))
    n_mid_L = bm_nose.verts.new(head.point(0.43, -0.013 * s, 0.086 * s))
    n_mid_R = bm_nose.verts.new(head.point(0.43,  0.013 * s, 0.086 * s))
    n_tip_L = bm_nose.verts.new(head.point(0.34, -0.016 * s, 0.094 * s))
    n_tip_R = bm_nose.verts.new(head.point(0.34,  0.016 * s, 0.094 * s))
    n_und_L = bm_nose.verts.new(head.point(0.31, -0.015 * s, 0.074 * s))
    n_und_R = bm_nose.verts.new(head.point(0.31,  0.015 * s, 0.074 * s))
    n_bk_L = bm_nose.verts.new(head.point(0.46, -0.015 * s, 0.068 * s))
    n_bk_R = bm_nose.verts.new(head.point(0.46,  0.015 * s, 0.068 * s))
    bm_nose.faces.new((n_top_L, n_top_R, n_mid_R, n_mid_L))
    bm_nose.faces.new((n_mid_L, n_mid_R, n_tip_R, n_tip_L))
    bm_nose.faces.new((n_tip_L, n_tip_R, n_und_R, n_und_L))
    bm_nose.faces.new((n_top_L, n_mid_L, n_tip_L, n_und_L, n_bk_L))
    bm_nose.faces.new((n_top_R, n_bk_R, n_und_R, n_tip_R, n_mid_R))
    bm_nose.faces.new((n_top_L, n_bk_L, n_bk_R, n_top_R))
    bm_nose.faces.new((n_bk_L, n_und_L, n_und_R, n_bk_R))
    objs.append(_make_bmesh_obj("DoomMaskNose", bm_nose, mat_steel_bright, smooth=False, bevel=0.0018 * s))

    # 4. Chiseled Angular Brushed-Steel Cheekbone Plates (Left & Right)
    for side, sign in [("L", -1.0), ("R", 1.0)]:
        bm_ck = bmesh.new()
        # Sharp triangular/trapezoidal cheekbone armor slab beneath each eye socket
        c_in_top = bm_ck.verts.new(head.point(0.445, sign * 0.015 * s, 0.077 * s))
        c_mid_top = bm_ck.verts.new(head.point(0.435, sign * 0.044 * s, 0.078 * s))
        c_out_top = bm_ck.verts.new(head.point(0.530, sign * 0.067 * s, 0.044 * s))
        c_in_bot = bm_ck.verts.new(head.point(0.310, sign * 0.028 * s, 0.080 * s))
        c_mid_bot = bm_ck.verts.new(head.point(0.285, sign * 0.056 * s, 0.069 * s))
        c_out_bot = bm_ck.verts.new(head.point(0.280, sign * 0.066 * s, 0.028 * s))

        bm_ck.faces.new((c_in_top, c_mid_top, c_mid_bot, c_in_bot))
        bm_ck.faces.new((c_mid_top, c_out_top, c_out_bot, c_mid_bot))
        objs.append(_make_bmesh_obj(
            f"DoomMaskCheek_{side}", bm_ck, mat_steel_bright, smooth=False, solidify=0.010 * s, bevel=0.002 * s,
        ))

    # 5. Intense Glaring Golden-White Eyes recessed inside dark eye-slits
    for side, sign in [("L", -1.0), ("R", 1.0)]:
        eye_pos = head.point(0.495, sign * 0.0265 * s, 0.0715 * s)
        # Angled contemptuously inward & forward
        eye_rot = head.basis @ rot_deg(0.0, sign * 12.0, -sign * 18.0)
        objs.append(add_faceted_box(
            f"DoomEyeGlare_{side}", eye_pos, (0.020 * s, 0.009 * s, 0.0095 * s),
            eye_rot, mat_doom_eyes, bevel=0.002 * s, smooth=True,
        ))

    # 6. Heavy Angled Riveted Steel Jawplate, Upper Lip Rim & Chin Guard
    bm_jaw = bmesh.new()
    # Lower jaw & chin arc wrapping from temple-jaw hinges to sharp metallic chin
    jaw_rows = [
        # (t_c, t_m, t_s, rx_m, rx_s, fy_c, fy_m, fy_s)
        (0.045, 0.085, 0.175, 0.030, 0.060, 0.072, 0.066, 0.026),  # sharp chin bottom
        (0.148, 0.165, 0.255, 0.038, 0.064, 0.083, 0.074, 0.032),  # lower mouth grille rim
    ]
    j_grid = []
    for tc, tm, ts, rxm, rxs, fyc, fym, fys in jaw_rows:
        pts = [
            head.point(ts, -rxs * s, fys * s),
            head.point(tm, -rxm * s, fym * s),
            head.point(tc,  0.0,     fyc * s),
            head.point(tm,  rxm * s, fym * s),
            head.point(ts,  rxs * s, fys * s),
        ]
        j_grid.append([bm_jaw.verts.new(p) for p in pts])
    for c in range(4):
        bm_jaw.faces.new((j_grid[0][c], j_grid[0][c + 1], j_grid[1][c + 1], j_grid[1][c]))
    objs.append(_make_bmesh_obj("DoomMaskJaw", bm_jaw, mat_steel_bright, smooth=False, solidify=0.011 * s, bevel=0.002 * s))

    # Upper mouth grille bezel bar beneath nose
    objs.append(add_faceted_box(
        "DoomMouthUpperRim", head.point(0.295, 0.0, 0.081 * s), (0.068 * s, 0.016 * s, 0.014 * s),
        head.basis, mat_steel_bright, bevel=0.002 * s, smooth=False,
    ))
    # Dark recessed backing plate directly behind the 5 grille bars
    objs.append(add_faceted_box(
        "DoomMouthGrilleBack", head.point(0.222, 0.0, 0.072 * s), (0.064 * s, 0.010 * s, 0.056 * s),
        head.basis, mat_dark_cavity, bevel=0.0, smooth=False,
    ))

    # 7. Crisp 5-Bar Recessed Steel Mouth Grille!
    for bi, rx_bar in enumerate([-0.024, -0.012, 0.0, 0.012, 0.024]):
        bar_fy = (0.0815 - abs(rx_bar) * 0.14) * s
        bar_pos = head.point(0.222, rx_bar * s, bar_fy)
        bar_rot = head.basis @ rot_deg(4.0, 0.0, -rx_bar * 260.0)
        objs.append(add_faceted_box(
            f"DoomMouthBar_{bi}", bar_pos, (0.0068 * s, 0.011 * s, 0.054 * s),
            bar_rot, mat_steel_bright, bevel=0.0012 * s, smooth=False,
        ))

    # 8. Crisp Gleaming Steel Rivets along brow temples & jaw hinges
    rivet_specs = [
        (0.68, 0.056, 0.062),
        (0.59, 0.064, 0.052),
        (0.26, 0.059, 0.052),
        (0.17, 0.051, 0.056),
    ]
    for ri, (rt, rrx, rfy) in enumerate(rivet_specs):
        for side, sign in [("L", -1.0), ("R", 1.0)]:
            r_pos = head.point(rt, sign * rrx * s, rfy * s)
            r_basis = _basis_from_z(head.basis @ Vector((sign * 0.72, -0.68, 0.0)), head.basis @ Vector((0, 0, 1)))
            objs.append(add_faceted_cylinder(
                f"DoomMaskRivet_{ri}_{side}", r_pos, 0.0052 * s, 0.0042 * s, 0.006 * s,
                r_basis, mat_steel_rivet, segs=8, bevel=0.0, smooth=True,
            ))

    return objs


def _build_doom_hood_and_mantle(head, neck, chest, statue, s, b, mat_emerald_cloth, mat_steel_bright):
    """
    Organic rounded medieval Latverian emerald cowl hugging Doom's armored skull naturally
    (NO protruding traffic-cone tip!), softly folding into a draped neck cowl and shoulder mantle.
    """
    objs = []
    bm = bmesh.new()

    # 1. Organic Rounded Medieval Cowl hugging cranium & curving naturally down around the occiput!
    u_segs = 24
    ring_defs = [
        # (fy_top, fy_side, fy_bot, rx_w, t_top, t_bot, fold_amp)
        ( 0.106,  0.076,  0.034, 0.084, 0.94, -0.06, 0.005),  # shadowed front cowl framing steel mask
        ( 0.062,  0.044,  0.014, 0.094, 1.00, -0.10, 0.009),  # sculpted temple/cheek drape
        ( 0.002, -0.006, -0.022, 0.096, 1.02, -0.12, 0.010),  # rounded mid-cranium dome
        (-0.052, -0.056, -0.058, 0.088, 0.95, -0.12, 0.008),  # smooth rear parietal curve
        (-0.088, -0.090, -0.086, 0.068, 0.78, -0.06, 0.005),  # rounded occiput curving smoothly down
        (-0.104, -0.102, -0.096, 0.036, 0.56,  0.14, 0.002),  # soft gathered back-of-head crown close
    ]
    rings = []
    for ri, (fyt, fys, fyb, rxw, tt, tb, famp) in enumerate(ring_defs):
        ring = []
        t_mid = (tt + tb) * 0.5
        t_half = (tt - tb) * 0.5
        for iu in range(u_segs):
            # a = 0 is top crown, a = pi is lower throat/neck opening
            a = (iu / u_segs) * 2.0 * math.pi
            ca = math.cos(a)
            sa = math.sin(a)

            # Subtle regal medieval arch at top front brow (rounded, never a stiff protruding shark-fin!)
            peak_lift = 0.032 * (max(0.0, ca) ** 3.0) * (1.0 - ri * 0.18)
            # Soft organic cloth ripples along sides of hood
            fold = math.sin(a * 4.0 + ri * 0.85) * famp * (1.0 - 0.55 * abs(ca))

            t_val = t_mid + ca * t_half + peak_lift
            rx = sa * (rxw + fold) * s
            if ca >= 0.0:
                fy = (fys * (1.0 - ca) + fyt * ca + fold * 0.45) * s
            else:
                fy = (fys * (1.0 + ca) + fyb * (-ca)) * s

            # Gently flare lower throat/nape rim to blend organically into collar fold & shoulder mantle
            if ca < -0.50 and ri < 5:
                flare = (-ca - 0.50) / 0.50
                rx *= (1.0 + 0.28 * flare)
                fy += (0.012 if ri < 2 else -0.012) * flare * s

            ring.append(bm.verts.new(head.point(t_val, rx, fy)))
        rings.append(ring)

    for ri in range(len(rings) - 1):
        ra, rb = rings[ri], rings[ri + 1]
        for iu in range(u_segs):
            niu = (iu + 1) % u_segs
            bm.faces.new((ra[iu], ra[niu], rb[niu], rb[iu]))

    # Close back of rounded cowl cleanly at mid-occiput (curves down into nape, zero traffic cone!)
    tip_pt = head.point(0.36, 0.0, -0.108 * s)
    tip_v = bm.verts.new(tip_pt)
    last_ring = rings[-1]
    for iu in range(u_segs):
        niu = (iu + 1) % u_segs
        bm.faces.new((last_ring[iu], last_ring[niu], tip_v))

    hood_obj = _make_bmesh_obj(
        "DoomMedievalHood", bm, mat_emerald_cloth, smooth=True, solidify=0.013 * s, subsurf=1,
    )
    _paint_solid_cavity(hood_obj, "#167a3a", cavity_strength=0.58, rim_hex="#24a050")
    objs.append(hood_obj)

    # 2. Natural Gathered Cowl Collar Drape Fold bridging back/sides of hood into cloak collar
    # (dips gently in front to reveal the gleaming steel neck gorget cleanly beneath Doom's jaw!)
    bm_n = bmesh.new()
    n_segs = 22
    n_rows = [
        # (back_pt_fn, front_pt_fn, rx_r, fy_front, fy_back, fold_amp)
        (0.26, 0.16, 0.092, 0.068, 0.106, 0.006),  # rises into back of hood, dips below gorget in front
        (0.70, 0.10, 0.102, 0.078, 0.118, 0.010),  # soft bunched cowl fold at back of neck
        (0.24, 0.04, 0.122, 0.088, 0.124, 0.012),  # resting over upper trapezius
        (0.94, 0.90, 0.150 * b, 0.098, 0.126, 0.010),  # merging seamlessly into emerald mantle & cloak
    ]
    n_grid = []
    for ri, (t_bk, t_fr, nrx, nfy_f, nfy_b, nfa) in enumerate(n_rows):
        row = []
        for iu in range(n_segs):
            a = (iu / n_segs) * 2.0 * math.pi
            ca = math.cos(a)
            sa = math.sin(a)
            fy_r = nfy_f if ca >= 0.0 else nfy_b
            bunch = (0.5 + 0.5 * math.sin(ri * 2.4 + a * 3.0)) * nfa * (0.35 + 0.65 * max(0.0, -ca))
            # Smoothly blend height from back (high cowl nape) to front (dipped collar opening)
            f_front = max(0.0, ca) ** 1.4
            if ri == 0:
                p_bk = head.point(t_bk, sa * (nrx + bunch) * s, ca * (fy_r + bunch) * s)
                p_fr = neck.point(t_fr, sa * (nrx + bunch) * s, ca * (fy_r + bunch) * s)
                p = p_bk.lerp(p_fr, f_front)
            elif ri < 3:
                p = neck.point(t_bk * (1.0 - f_front) + t_fr * f_front, sa * (nrx + bunch) * s, ca * (fy_r + bunch) * s)
            else:
                p = chest.point(t_bk * (1.0 - f_front) + t_fr * f_front, sa * (nrx + bunch) * s, ca * (fy_r + bunch) * s)
            row.append(bm_n.verts.new(p))
        n_grid.append(row)
    for ri in range(len(n_grid) - 1):
        ra, rb = n_grid[ri], n_grid[ri + 1]
        for iu in range(n_segs):
            niu = (iu + 1) % n_segs
            bm_n.faces.new((ra[iu], ra[niu], rb[niu], rb[iu]))

    nape_obj = _make_bmesh_obj("DoomHoodNapeFold", bm_n, mat_emerald_cloth, smooth=True, subsurf=1)
    enforce_body_clearance(nape_obj, [statue], min_gap=0.015, push_bias=Vector((0.0, 0.70, 0.35)), smooth_iters=3)
    _ensure_outward_normals_from_point(nape_obj, neck.point(0.45, 0.0, 0.0))
    sol_n = nape_obj.modifiers.new("NapeSolid", 'SOLIDIFY')
    sol_n.thickness = 0.011 * s
    sol_n.offset = 1.0
    apply_modifiers(nape_obj)
    set_smooth(nape_obj)
    _paint_solid_cavity(nape_obj, "#157638", cavity_strength=0.60, rim_hex="#239c4d")
    objs.append(nape_obj)

    # 3. Draped Emerald Cloth Shoulder Mantle bridging cowl cleanly into cape & gold clasps (BVH-cleared!)
    bm_m = bmesh.new()
    m_segs = 26
    m_rows = [
        # (bone, t_along, rx_r, fy_r, fold_amp)
        (neck,  0.22, 0.098 * b, 0.088, 0.004),  # tucked cleanly below gorget & inside cowl collar
        (chest, 0.96, 0.145 * b, 0.116, 0.007),  # sweeping over clavicles
        (chest, 0.90, 0.185 * b, 0.132, 0.010),  # mid-shoulder drape
        (chest, 0.82, 0.214 * b, 0.142, 0.013),  # outer royal emerald shoulder mantle hem
    ]
    m_grid = []
    for ri, (m_bn, tc, rxr, fyr, fa) in enumerate(m_rows):
        row = []
        frac = ri / (len(m_rows) - 1)
        for iu in range(m_segs):
            a = (iu / m_segs) * 2.0 * math.pi
            front_v = -0.052 * (max(0.0, math.cos(a)) ** 2.0) * frac if m_bn is chest else 0.0
            pleat = (0.5 + 0.5 * math.cos(a * 5.0 + ri * 0.7)) * fa
            p = m_bn.point(tc + front_v, math.sin(a) * (rxr + pleat) * s, math.cos(a) * (fyr + pleat) * s)
            row.append(bm_m.verts.new(p))
        m_grid.append(row)
    for ri in range(len(m_grid) - 1):
        ra, rb = m_grid[ri], m_grid[ri + 1]
        for iu in range(m_segs):
            niu = (iu + 1) % m_segs
            bm_m.faces.new((ra[iu], ra[niu], rb[niu], rb[iu]))

    mantle_obj = _make_bmesh_obj("DoomEmeraldMantle", bm_m, mat_emerald_cloth, smooth=True, subsurf=1)
    enforce_body_clearance(mantle_obj, [statue], min_gap=0.016, push_bias=Vector((0.0, 0.15, 0.65)), smooth_iters=3)
    _ensure_outward_normals_from_point(mantle_obj, chest.point(0.84, 0.0, 0.0))
    sol_m = mantle_obj.modifiers.new("MantleSolid", 'SOLIDIFY')
    sol_m.thickness = 0.013 * s
    sol_m.offset = 1.0
    apply_modifiers(mantle_obj)
    set_smooth(mantle_obj)
    _paint_solid_cavity(mantle_obj, "#167a3a", cavity_strength=0.58, rim_hex="#24a050")
    objs.append(mantle_obj)

    # 4. Sleek Riveted Latverian Steel Neck Gorget Ring gleaming cleanly beneath Doom's steel jaw
    objs.append(_add_fitted_limb_ring(
        "DoomNeckGorget", statue, neck, 0.24, 0.80, mat_steel_bright,
        max_search_r=0.095 * b * s, margin=0.005 * s, thickness=0.009 * s, segs=18, fallback_r=0.056 * s,
    ))

    return objs, mantle_obj


def _build_doom_tabard_skirt(pelv, statue, s, b, mat_emerald_cloth, mat_gold):
    """
    Sculpted split front & back draped Latverian emerald tunic tabards flaring smoothly CLEAR
    of Doom's armored thighs and knees via BVH body clearance, with top tucked neatly beneath
    his leather belt and gold hem border extracted directly from the cleared front tabard hem!
    """
    objs = []
    back_tabard_obj = None
    belt_pin_z = pelv.point(0.45, 0.0, 0.0, -0.004 * s).z

    for side_tag, fy_sign, length, top_w, bot_w, flare_out in [
        ("Front",  1.0, 0.39 * s, 0.205 * b * s, 0.295 * b * s, 0.115 * s),
        ("Back",  -1.0, 0.43 * s, 0.215 * b * s, 0.310 * b * s, 0.125 * s),
    ]:
        bm = bmesh.new()
        rows = 14
        cols = 15
        grid = []
        for r in range(rows):
            v = r / (rows - 1)
            w = top_w * (1.0 - v) + bot_w * v
            row_vs = []
            for c in range(cols):
                u = (c / (cols - 1)) * 2.0 - 1.0  # -1..+1
                # Outward-only organic vertical cloth folds so troughs NEVER dig into thighs!
                pleat = (0.5 + 0.5 * math.cos(u * math.pi * 2.5 + v * 0.8)) * 0.016 * s * (0.12 + 0.88 * v)
                wrap_curve = -0.016 * s * (u * u) * (1.0 - 0.55 * v)
                # Wind sweep toward +X matching cloak wind_x=0.26
                wind = 0.044 * s * (v ** 1.35)
                # Gentle natural lift over advancing left thigh
                thigh_clear = 0.030 * s * v * max(0.0, -u) if fy_sign > 0 else 0.0
                # Royal tapered point hem on front tabard
                hem_point = -0.036 * s * (v ** 1.5) * (1.0 - u * u) if fy_sign > 0 else 0.0

                rx = u * w * 0.5 + wind
                # Start tucked cleanly under leather belt (fy=0.095*s) then flare smoothly outward
                fy = fy_sign * (0.095 * s + flare_out * (v ** 0.92) + wrap_curve + pleat + thigh_clear)
                uz = 0.010 * s - length * v + hem_point
                row_vs.append(bm.verts.new(pelv.point(0.45, rx, fy, uz)))
            grid.append(row_vs)

        for r in range(rows - 1):
            for c in range(cols - 1):
                bm.faces.new((grid[r][c], grid[r][c + 1], grid[r + 1][c + 1], grid[r + 1][c]))

        tab_obj = _make_bmesh_obj(f"DoomTabard_{side_tag}", bm, mat_emerald_cloth, smooth=True)
        out_vec = (pelv.basis @ Vector((0.0, -fy_sign, 0.06))).normalized()

        # Run BVH body clearance BEFORE outward Solidify (pinning top waist edge cleanly under belt!)
        enforce_body_clearance(
            tab_obj, [statue], min_gap=0.024, push_bias=out_vec, smooth_iters=4, pin_top_z=belt_pin_z,
        )
        _ensure_outward_normals_along_dir(tab_obj, out_vec)

        # Extract exact cleared bottom hem vertices for the front tabard's gold border trim!
        hem_pts = None
        if side_tag == "Front":
            mw = tab_obj.matrix_world
            hem_start = (rows - 1) * cols
            hem_pts = [
                (mw @ tab_obj.data.vertices[hem_start + c].co) + out_vec * (0.014 * s)
                for c in range(cols)
            ]

        sol = tab_obj.modifiers.new("TabardSolid", 'SOLIDIFY')
        sol.thickness = 0.013 * s
        sol.offset = 1.0  # thicken strictly outward away from thighs!
        apply_modifiers(tab_obj)
        set_smooth(tab_obj)
        _paint_solid_cavity(tab_obj, "#167a3a", cavity_strength=0.58, rim_hex="#24a050")
        objs.append(tab_obj)

        if side_tag == "Back":
            back_tabard_obj = tab_obj
        elif hem_pts is not None:
            objs.append(add_tapered_curve_mesh("DoomTabardGoldTrim", hem_pts, 0.0070 * s, mat_gold, segs=6))

    return objs, back_tabard_obj


def _build_doom_clasps_and_chain(chest, statue, mantle_obj, s, b, mat_gold):
    """Twin ornate circular gold shoulder clasps snapped cleanly onto emerald mantle + draped catenary gold chain!"""
    objs = []
    mantle_bvh = _build_bvh_list([statue, mantle_obj])

    clasp_pts = {}
    for side, sign in [("L", -1.0), ("R", 1.0)]:
        out_dir = (chest.basis @ Vector((sign * 0.28, -0.92, 0.24))).normalized()
        inner_pt = chest.point(0.86, sign * 0.145 * b * s, 0.0)
        hit_pt, hit_norm = _snap_to_surface(
            mantle_bvh, inner_pt, out_dir, probe_dist=0.26 * s,
            fallback_pt=chest.point(0.86, sign * 0.148 * b * s, 0.115 * s),
        )
        c_dir = (out_dir * 0.62 + hit_norm * 0.38).normalized()
        c_basis = _basis_from_z(c_dir, chest.basis @ Vector((0, 0, 1)))
        c_pos = hit_pt + c_dir * (0.008 * s)
        clasp_pts[side] = c_pos

        objs.append(add_faceted_cylinder(
            f"DoomGoldClasp_{side}", c_pos, 0.044 * s, 0.036 * s, 0.022 * s,
            c_basis, mat_gold, segs=18, bevel=0.004 * s, smooth=True,
        ))
        objs.append(add_faceted_cylinder(
            f"DoomGoldClaspBoss_{side}", c_pos + c_dir * (0.012 * s),
            0.021 * s, 0.015 * s, 0.012 * s, c_basis, mat_gold, segs=12, bevel=0.002 * s, smooth=True,
        ))

    p_L = clasp_pts["L"]
    p_R = clasp_pts["R"]

    # Real Draped Catenary Gold Chain spanning left clasp -> right clasp proudly clear of chest & mantle!
    fwd = (chest.basis @ Vector((0.0, -1.0, 0.0))).normalized()
    up = (chest.basis @ Vector((0.0, 0.0, 1.0))).normalized()
    chain_pts = []
    n_pts = 15
    for i in range(n_pts):
        u = i / (n_pts - 1)
        x_norm = u * 2.0 - 1.0  # -1..+1
        sag = (math.cosh(x_norm * 1.15) - math.cosh(1.15)) / (1.0 - math.cosh(1.15))  # 0 at ends, 1 at center
        pt = p_L.lerp(p_R, u) - up * (0.074 * s * sag) + fwd * (0.032 * s * sag + 0.012 * s)
        # Guarantee every intermediate chain point stays cleanly proud in front of chest/mantle!
        if 0 < i < n_pts - 1:
            surf_pt, _ = _snap_to_surface(
                mantle_bvh, pt - fwd * (0.14 * s), fwd, probe_dist=0.24 * s, fallback_pt=pt - fwd * (0.04 * s),
            )
            min_fwd_pt = surf_pt + fwd * (0.016 * s)
            if (pt - min_fwd_pt).dot(fwd) < 0.0:
                pt = min_fwd_pt
        chain_pts.append(pt)

    objs.append(add_tapered_curve_mesh("DoomGoldChainCore", chain_pts, 0.0068 * s, mat_gold, segs=8))

    # 11 Symmetric alternating tilted sculptural gold chain links threaded along the catenary arc!
    for li in range(2, n_pts - 2):
        c_pt = chain_pts[li]
        tan = (chain_pts[li + 1] - chain_pts[li - 1]).normalized()
        l_basis = _basis_from_z(tan, fwd)
        twist = rot_deg(0.0, 0.0, 55.0 if (li % 2 == 0) else -35.0)
        objs.append(add_faceted_box(
            f"DoomChainLink_{li}", c_pt, (0.014 * s, 0.022 * s, 0.024 * s),
            l_basis @ twist, mat_gold, bevel=0.004 * s, smooth=True,
        ))

    return objs


def _build_doom_armor_overlays(skel, statue, statue_bvh, s, b, mat_steel_bright, mat_steel_mid, mat_leather, mat_gold):
    """
    Sculpted BVH-cleared leather belt, gold buckle, hip holster, riveted steel pauldrons,
    articulated arm bands, flared gauntlets, knee poleyns & gleaming steel shin greaves!
    """
    objs = []
    abd = skel.b("abdomen")

    # 1. Narrow-waist dark brown leather belt cleanly outside torso via BVH clearance!
    belt_obj = _add_curved_belt(
        "DoomLeatherBelt", abd, 0.02, 0.132 * b * s, 0.122 * b * s, 0.064 * s, 0.016 * s,
        mat_leather, segs=28, blocker_objs=[statue], min_gap=0.010,
    )
    objs.append(belt_obj)

    belt_bvh = _build_bvh_list([statue, belt_obj])
    b_out = (abd.basis @ Vector((0.0, -1.0, 0.0))).normalized()
    b_hit, b_norm = _snap_to_surface(
        belt_bvh, abd.point(0.01, 0.0, 0.0), b_out, probe_dist=0.25 * s,
        fallback_pt=abd.point(0.01, 0.0, 0.125 * s),
    )
    b_dir = (b_out * 0.72 + b_norm * 0.28).normalized()
    b_basis = _basis_from_z(abd.basis @ Vector((0, 0, 1)), -b_dir)
    buckle_pos = b_hit + b_dir * (0.010 * s)
    objs.append(add_faceted_box(
        "DoomGoldBuckle", buckle_pos, (0.084 * s, 0.028 * s, 0.078 * s),
        b_basis, mat_gold, bevel=0.006 * s, smooth=False,
    ))
    objs.append(add_faceted_box(
        "DoomGoldBucklePlate", buckle_pos + b_dir * (0.012 * s), (0.048 * s, 0.012 * s, 0.044 * s),
        b_basis, mat_steel_mid, bevel=0.003 * s, smooth=False,
    ))

    # Side leather holster snapped cleanly outside right hip belt surface
    h_out = (abd.basis @ Vector((1.0, -0.14, 0.0))).normalized()
    h_hit, _ = _snap_to_surface(
        belt_bvh, abd.point(-0.08, 0.0, 0.0), h_out, probe_dist=0.26 * s,
        fallback_pt=abd.point(-0.08, 0.148 * b * s, 0.012 * s),
    )
    objs.append(add_faceted_box(
        "DoomHipHolster", h_hit + h_out * (0.022 * s), (0.044 * s, 0.068 * s, 0.118 * s),
        abd.basis @ rot_deg(12.0, -8.0, 0.0), mat_leather, bevel=0.008 * s, smooth=True,
    ))

    # 2. Articulated Latverian Steel Pauldrons, Bicep Bands, Gauntlet Cuffs, Knee Poleyns & Greaves
    for side, sign in [("L", -1.0), ("R", 1.0)]:
        ua = skel.b(f"uarm_{side}")
        # Sculpted steel shoulder pauldron cap cleared cleanly outside outer deltoid
        pauld_basis = _basis_from_z(ua.vec, ua.basis @ Vector((sign, -0.25, 0.0)))
        objs.append(_add_curved_plate_shell(
            f"DoomPauldron_{side}", ua.point(0.11, sign * 0.014 * s, 0.0),
            pauld_basis @ rot_deg(0.0, 0.0, 180.0),
            0.074 * b * s, 0.072 * b * s, 0.080 * s, 2.35, mat_steel_bright,
            thickness=0.012 * s, blocker_objs=[statue], min_gap=0.012,
        ))
        # Articulated steel bicep armor ring
        objs.append(_add_fitted_limb_ring(
            f"DoomBicepBand_{side}", statue, ua, 0.44, 0.56, mat_steel_mid,
            max_search_r=0.090 * b * s, margin=0.004 * s, thickness=0.008 * s, segs=18, fallback_r=0.052 * s,
        ))

        # Fitted flared gleaming steel gauntlet cuff + beveled elbow rim wrapping forearm cleanly
        fa = skel.b(f"farm_{side}")
        objs.append(_add_fitted_limb_ring(
            f"DoomGauntletCuff_{side}", statue, fa, 0.42, 0.88, mat_steel_bright,
            max_search_r=0.085 * b * s, margin=0.004 * s, thickness=0.010 * s, segs=18,
            fallback_r=0.045 * s, flare_t0=1.08, flare_t1=1.00,
        ))
        objs.append(_add_fitted_limb_ring(
            f"DoomGauntletRim_{side}", statue, fa, 0.37, 0.46, mat_steel_mid,
            max_search_r=0.085 * b * s, margin=0.007 * s, thickness=0.009 * s, segs=18,
            fallback_r=0.048 * s, flare_t0=1.06, flare_t1=1.02,
        ))

        # Faceted medieval-futuristic knee poleyn armor plate snapped flush onto sculpted kneecap
        th = skel.b(f"thigh_{side}")
        k_out = (th.basis @ Vector((sign * 0.10, -1.0, 0.0))).normalized()
        k_hit, k_norm = _snap_to_surface(
            statue_bvh, th.end, k_out, probe_dist=0.18 * s,
            fallback_pt=th.end + k_out * (0.048 * s),
        )
        k_dir = (k_out * 0.70 + k_norm * 0.30).normalized()
        k_basis = _basis_from_z(-th.vec, -k_dir)
        objs.append(add_faceted_box(
            f"DoomKneePlate_{side}", k_hit + k_dir * (0.010 * s), (0.070 * b * s, 0.032 * s, 0.078 * s),
            k_basis, mat_steel_bright, bevel=0.009 * s, smooth=False,
        ))

        # Articulated gleaming Latverian steel shin greave + upper/ankle beveled cuffs
        sh = skel.b(f"shin_{side}")
        objs.append(_add_fitted_limb_ring(
            f"DoomGreave_{side}", statue, sh, 0.22, 0.84, mat_steel_bright,
            max_search_r=0.095 * b * s, margin=0.004 * s, thickness=0.010 * s, segs=18, fallback_r=0.048 * s,
        ))
        objs.append(_add_fitted_limb_ring(
            f"DoomGreaveTrimTop_{side}", statue, sh, 0.18, 0.26, mat_steel_mid,
            max_search_r=0.095 * b * s, margin=0.007 * s, thickness=0.008 * s, segs=18, fallback_r=0.050 * s,
        ))
        objs.append(_add_fitted_limb_ring(
            f"DoomGreaveTrimBot_{side}", statue, sh, 0.80, 0.88, mat_steel_mid,
            max_search_r=0.095 * b * s, margin=0.007 * s, thickness=0.008 * s, segs=18, fallback_r=0.040 * s,
        ))

    return objs, belt_obj


def _build_doom_mystic_fx(hand_R, farm_R, foot_L, foot_R, dais_top, s, mat_mystic_core, mat_mystic_flame):
    """Translucent glowing emerald Latverian mystic flame, arcane sigil rings & rising ground wisps."""
    objs = []
    palm_core = hand_R.point(0.72, 0.0, 0.062 * s)

    # 1. Incandescent glowing emerald mystic core orb hovered over outstretched armored claw hand
    bm_orb = bmesh.new()
    ret = bmesh.ops.create_icosphere(bm_orb, subdivisions=2, radius=0.036 * s)
    bmesh.ops.transform(bm_orb, matrix=Matrix.Translation(palm_core), verts=ret["verts"])
    objs.append(_make_bmesh_obj("DoomMysticOrb", bm_orb, mat_mystic_core, smooth=True))

    # 2. 6 Swirling Translucent Glowing Emerald Mystic Flame Tongues licking up from his hand
    for fi in range(6):
        ang = (fi / 6.0) * 2.0 * math.pi + 0.3
        rad_base = (0.034 + 0.012 * (fi % 2)) * s
        h_flame = (0.21 + 0.07 * math.sin(fi * 1.9)) * s
        pts = []
        rads = []
        for k in range(7):
            f = k / 6.0
            swirl = ang + f * 2.25
            r_cur = rad_base * (1.0 - 0.35 * f) + 0.022 * s * math.sin(f * math.pi)
            p = palm_core + Vector((
                math.cos(swirl) * r_cur,
                math.sin(swirl) * r_cur - 0.025 * f * s,
                h_flame * (f ** 0.92) - 0.015 * s,
            ))
            pts.append(p)
            rads.append((0.0165 * (1.0 - 0.84 * (f ** 1.15))) * s)
        objs.append(add_tapered_curve_mesh(f"DoomMysticFlame_{fi}", pts, rads, mat_mystic_flame, segs=6))

    # 3. 2 Concentric Tilted Glowing Emerald Arcane Sigil Rings orbiting his raised right hand!
    ring_axis = (hand_R.vec.normalized() * 0.85 + Vector((0.0, -0.35, 0.35))).normalized()
    r_basis = _basis_from_z(ring_axis, Vector((0.0, 0.0, 1.0)))
    for ri, (ring_r, tube_r, off_z, segs, r_mat) in enumerate([
        (0.118 * s, 0.0075 * s, -0.020 * s, 16, mat_mystic_flame),
        (0.082 * s, 0.0055 * s,  0.018 * s, 8,  mat_mystic_core),  # crisp octagonal inner arcane sigil!
    ]):
        ring_center = palm_core + ring_axis * off_z
        ring_pts = []
        for k in range(segs + 1):
            a = (k / segs) * 2.0 * math.pi
            ring_pts.append(ring_center + r_basis @ Vector((math.cos(a) * ring_r, math.sin(a) * ring_r, 0.0)))
        objs.append(add_tapered_curve_mesh(f"DoomArcaneRing_{ri}", ring_pts, tube_r, r_mat, segs=6, cap_ends=False))

    # 4 Tiny glowing mystic glyph diamond shards orbiting the outer arcane sigil ring
    for gi in range(4):
        a = gi * (math.pi * 0.5) + 0.4
        g_pos = palm_core + r_basis @ Vector((math.cos(a) * 0.145 * s, math.sin(a) * 0.145 * s, 0.0))
        objs.append(add_faceted_box(
            f"DoomArcaneGlyph_{gi}", g_pos, (0.016 * s, 0.016 * s, 0.024 * s),
            r_basis @ rot_deg(45.0, 35.0, math.degrees(a)), mat_mystic_core, bevel=0.002 * s, smooth=False,
        ))

    # 4. 2 Subtle Swirling Emerald Mystic Energy Wisps curling across the Latverian stone dais!
    for wi, (anchor, w_sign) in enumerate([(foot_L.mid, -1.0), (foot_R.mid, 1.0)]):
        w_pts = []
        w_rads = []
        for k in range(8):
            f = k / 7.0
            a = w_sign * (0.4 + f * 3.1)
            r_c = (0.14 + 0.09 * (1.0 - f)) * s
            w_pts.append(Vector((
                anchor.x + math.cos(a) * r_c * 0.75,
                anchor.y + math.sin(a) * r_c * 0.75 - 0.04 * s,
                dais_top + (0.015 + 0.22 * (f ** 1.35)) * s,
            )))
            w_rads.append((0.0125 * math.sin(f * math.pi) + 0.0035) * s)
        objs.append(add_tapered_curve_mesh(f"DoomDaisWisp_{wi}", w_pts, w_rads, mat_mystic_flame, segs=6))

    return objs


def _build_latverian_flagstone_dais(foot_L, foot_R, sole_z, s, mat_stone):
    """Sculpted cracked stone Latverian flagstone dais with stepped plinth and beveled slabs."""
    objs = []
    cx = (foot_L.mid.x + foot_R.mid.x) * 0.5
    cy = (foot_L.mid.y + foot_R.mid.y) * 0.5
    dais_top = sole_z + 0.010 * s
    z_floor = sole_z - 0.092 * s
    plinth_h = dais_top - z_floor

    # 1. Heavy octagonal beveled Castle Doom stone plinth resting squarely on z_floor
    plinth_center = Vector((cx, cy + 0.02 * s, z_floor + plinth_h * 0.44))
    objs.append(add_faceted_cylinder(
        "DoomDaisPlinth", plinth_center, 0.43 * s, 0.40 * s, plinth_h * 0.88,
        rot_deg(0.0, 0.0, 22.5), mat_stone, segs=8, bevel=0.012 * s, smooth=False,
    ))

    # 2. 6 Cracked Irregular Carved Latverian Flagstone Slabs tiled across the dais surface!
    slab_specs = [
        # (dx, dy, sx, sy, sz, yaw, tilt_x, tilt_y)
        (-0.18, -0.14, 0.24, 0.22, 0.032,  6.0,  1.2, -0.8),
        ( 0.14, -0.13, 0.25, 0.21, 0.032, -5.0, -0.8,  1.0),
        (-0.19,  0.12, 0.24, 0.23, 0.030, -8.0,  0.6,  1.2),
        ( 0.15,  0.11, 0.26, 0.22, 0.032,  4.0, -1.0, -0.6),
        ( 0.00, -0.26, 0.20, 0.13, 0.028, 12.0,  2.5,  0.5),
        (-0.02,  0.27, 0.22, 0.14, 0.028, -9.0, -2.0,  1.0),
    ]
    for si, (dx, dy, sx, sy, sz, yaw, tx, ty) in enumerate(slab_specs):
        s_pos = Vector((cx + dx * s, cy + dy * s, dais_top - sz * 0.45 * s))
        objs.append(add_faceted_box(
            f"DoomFlagstone_{si}", s_pos, (sx * s, sy * s, sz * s),
            rot_deg(tx, ty, yaw), mat_stone, bevel=0.007 * s, smooth=False,
        ))

    # 3. Low weathered broken Castle Doom parapet corner chunk behind left boot
    rubble_pos = Vector((cx - 0.34 * s, cy + 0.23 * s, dais_top + 0.038 * s))
    parapet_obj = add_faceted_box(
        "DoomDaisParapet", rubble_pos, (0.14 * s, 0.12 * s, 0.095 * s),
        rot_deg(-6.0, 9.0, 28.0), mat_stone, bevel=0.010 * s, smooth=False,
    )
    objs.append(parapet_obj)

    # Hero-Tabletop weathered granite crevice-wash vertex shading across all flagstones
    for so in objs:
        _paint_solid_cavity(so, "#4c5460", cavity_strength=0.60, rim_hex="#7b8696")

    return objs, dais_top, z_floor, parapet_obj


def build_villain_doom(models_dir, mobile_dir):
    """Build museum-grade WizKids Hero-Tabletop DOCTOR DOOM (Monarch of Latveria) and dual-export."""
    clear_scene()
    all_objs = []

    # 8.5-head tall, narrow-waisted, imperious aristocratic monarch silhouette!
    s = 1.08
    b = 1.02
    pose = {
        "pelvis_rot": (0, 5, -14),
        "spine_rot": (-4, -4, 10),
        "chest_rot": (-4, -2, 8),
        "head_rot": (10, 2, -6),
        # Regal contrapposto stance planted flat & level atop Latverian flagstones
        "hip_L": (-16, 6, 8),
        "knee_L": 16,
        "ankle_L": (4, -4, 0),
        "hip_R": (10, -8, -8),
        "knee_R": 8,
        "ankle_R": (-16, 4, 0),
        # Right arm raised forward summoning emerald mystic energy; Left fist imperiously by hip
        "shoulder_R": (-66, -16, -8),
        "elbow_R": 36,
        "wrist_R": (-12, 0, 0),
        "shoulder_L": (14, 18, 12),
        "elbow_L": 68,
        "elbow_twist_L": 16,
    }
    skel = HeroSkeleton(scale=s, bulk=b, pose=pose)

    # Materials (calibrated for gleaming tabletop steel under directional + hemisphere lighting!)
    mat_body_armor = make_pbr_mat(
        "DoomArmorBody", color_hex="#cbd5e1", metallic=0.62, roughness=0.28,
        coat=0.35, coat_roughness=0.14, use_vertex_color=True, mobile_mat_type=1,
    )
    mat_steel_bright = make_pbr_mat(
        "DoomMaskSteel", color_hex="#cbd5e1", metallic=0.62, roughness=0.28,
        coat=0.35, coat_roughness=0.14, mobile_mat_type=1,
    )
    mat_steel_mid = make_pbr_mat(
        "DoomSteelPlateMid", color_hex="#94a3b8", metallic=0.62, roughness=0.30,
        coat=0.32, coat_roughness=0.16, mobile_mat_type=1,
    )
    mat_steel_rivet = make_pbr_mat(
        "DoomSteelRivet", color_hex="#e2e8f0", metallic=0.66, roughness=0.22,
        coat=0.40, coat_roughness=0.10, mobile_mat_type=1,
    )
    mat_dark_cavity = make_pbr_mat(
        "DoomMaskShadow", color_hex="#0c1017", metallic=0.12, roughness=0.92, mobile_mat_type=0,
    )
    mat_emerald_cloth = make_pbr_mat(
        "DoomLatverianEmerald", color_hex="#167a3a", metallic=0.02, roughness=0.58,
        sheen=0.50, coat=0.05, use_vertex_color=True, mobile_mat_type=0,
    )
    mat_gold = make_pbr_mat(
        "DoomMonarchGold", color_hex="#f2bc42", metallic=0.65, roughness=0.24,
        coat=0.35, coat_roughness=0.14, mobile_mat_type=1,
    )
    mat_leather = make_pbr_mat(
        "DoomBeltLeather", color_hex="#56341c", metallic=0.04, roughness=0.62, mobile_mat_type=0,
    )
    mat_stone = make_pbr_mat(
        "DoomLatverianStone", color_hex="#505864", metallic=0.05, roughness=0.86,
        use_vertex_color=True, mobile_mat_type=0,
    )
    mat_doom_eyes = make_pbr_mat(
        "DoomGlaringEyes", color_hex="#fff7cc", metallic=0.0, roughness=0.08,
        emission_hex="#ffe274", emission_strength=6.2, mobile_mat_type=3,
    )
    mat_mystic_core = make_pbr_mat(
        "DoomMysticCore", color_hex="#b6ffd6", metallic=0.0, roughness=0.10,
        emission_hex="#36ff88", emission_strength=6.5, mobile_mat_type=3,
    )
    mat_mystic_flame = make_pbr_mat(
        "DoomMysticFlame", color_hex="#1ef272", metallic=0.0, roughness=0.16,
        emission_hex="#10db5e", emission_strength=3.8, alpha=0.72, mobile_mat_type=4,
    )

    # 1. Seamless Metallic Voxel-Remeshed Armored Body (head built separately as sharp steel mask + hood!)
    statue = build_anatomical_statue(
        "DoomBodySculpt",
        skel,
        cfg={
            "musculature": 1.04,
            "lean": 0.92,
            "include_head": False,
            "include_boots": True,
            "voxel_size": 0.0066 * s,
            "smooth_iters": 14,
            "decimate_ratio": 0.38,
            "hands": {"L": "fist", "R": "claw"},
        },
        mat=mat_body_armor,
    )
    all_objs.append(statue)

    # Brightened gleaming Latverian steel + vibrant royal emerald tunic vertex paint
    STEEL = hex_to_srgb("#a8b6ca")
    STEEL_HI = hex_to_srgb("#d2dce8")
    STEEL_JOINT = hex_to_srgb("#556378")
    EMERALD = hex_to_srgb("#198440")
    EMERALD_DARK = hex_to_srgb("#105b2b")

    chest = skel.b("chest")
    abd = skel.b("abdomen")
    pelv = skel.b("pelvis")
    head = skel.b("head")
    neck = skel.b("neck")

    def doom_paint_fn(wpos, wnorm):
        bname, bt, _ = skel.closest_bone(wpos)
        t_c, rx_c, fy_c = chest.world_to_local(wpos)
        t_a, rx_a, fy_a = abd.world_to_local(wpos)

        if bname == "neck":
            return STEEL_JOINT

        # Clean armhole transition beneath 3D pauldrons: royal emerald tunic vs gleaming brushed steel arms
        if bname.startswith("uarm"):
            if abs(rx_c) < 0.165 * b * s and -0.08 < t_c < 1.00 and bt < 0.18:
                return EMERALD
            if bt > 0.86:
                return STEEL_JOINT
            return lerp_rgb(STEEL, STEEL_HI, max(0.0, wnorm.z * 0.5 + 0.5) * 0.50)

        if bname.startswith("farm"):
            if bt < 0.12 or bt > 0.90:
                return STEEL_JOINT
            return lerp_rgb(STEEL, STEEL_HI, max(0.0, wnorm.z * 0.5 + 0.5) * 0.50)

        if bname.startswith("hand"):
            return STEEL_HI if bt > 0.35 else STEEL

        # Royal Latverian emerald belted tunic (3D leather belt & gold buckle sit cleanly outside!)
        if bname in ("abdomen", "pelvis"):
            fold_var = 0.5 + 0.5 * math.sin(rx_a * 36.0)
            return lerp_rgb(EMERALD_DARK, EMERALD, 0.58 + 0.42 * fold_var)

        if bname == "chest":
            return EMERALD

        # Gleaming brushed titanium-steel legs, articulated joints & armored sabaton boots
        if bname.startswith("thigh"):
            if bt < 0.10:
                return EMERALD_DARK
            if bt > 0.86:
                return STEEL_JOINT
            return lerp_rgb(STEEL, STEEL_HI, max(0.0, wnorm.z * 0.5 + 0.5) * 0.48)

        if bname.startswith("shin"):
            if bt < 0.14 or bt > 0.88:
                return STEEL_JOINT
            return lerp_rgb(STEEL, STEEL_HI, max(0.0, wnorm.z * 0.5 + 0.5) * 0.48)

        if bname.startswith("foot"):
            return STEEL_JOINT if wnorm.z < -0.45 else STEEL_HI

        return STEEL

    paint_statue_vertex_colors(statue, doom_paint_fn, cavity_strength=0.44)
    statue_bvh = _build_bvh_list([statue])

    # 2. Sharp Faceted Gleaming Steel Doctor Doom Death-Mask + Glowing Eyes
    all_objs.extend(_build_doom_mask(
        head, s, mat_steel_bright, mat_steel_rivet, mat_dark_cavity, mat_doom_eyes,
    ))

    # 3. Organic Rounded Medieval Latverian Emerald Hood + Gathered Nape Fold + Draped Shoulder Mantle
    hood_objs, mantle_obj = _build_doom_hood_and_mantle(
        head, neck, chest, statue, s, b, mat_emerald_cloth, mat_steel_bright,
    )
    all_objs.extend(hood_objs)

    # 4. 3D BVH-Cleared Leather Belt, Gold Buckle, Holster, Riveted Pauldrons, Gauntlets, Knees & Greaves
    armor_objs, belt_obj = _build_doom_armor_overlays(
        skel, statue, statue_bvh, s, b, mat_steel_bright, mat_steel_mid, mat_leather, mat_gold,
    )
    all_objs.extend(armor_objs)

    # 5. Sculpted Split Draped Emerald Tunic Tabard Skirt (BVH-cleared cleanly outside thighs & knees!)
    tabard_objs, back_tabard_obj = _build_doom_tabard_skirt(
        pelv, statue, s, b, mat_emerald_cloth, mat_gold,
    )
    all_objs.extend(tabard_objs)

    # 6. Twin Ornate Circular Gold Shoulder Clasps + Draped Braided Catenary Gold Chain
    all_objs.extend(_build_doom_clasps_and_chain(chest, statue, mantle_obj, s, b, mat_gold))

    # 7. Sculpted Cracked Stone Latverian Flagstone Dais
    foot_L = skel.b("foot_L")
    foot_R = skel.b("foot_R")
    sole_z = min(foot_L.end.z, foot_R.end.z) - 0.028 * s
    dais_objs, dais_top, z_floor, parapet_obj = _build_latverian_flagstone_dais(foot_L, foot_R, sole_z, s, mat_stone)
    all_objs.extend(dais_objs)

    # 8. Floor-Length Sweeping Wind-Draped Emerald Cloak with FULL BVH Body/Tabard/Belt/Parapet Clearance!
    cloak_sh_L = chest.point(0.91, -0.172 * b * s, -0.044 * s)
    cloak_sh_R = chest.point(0.91,  0.172 * b * s, -0.044 * s)
    cloak_obj = add_draped_cape(
        "DoomEmeraldCloak",
        cloak_sh_L,
        cloak_sh_R,
        mat_emerald_cloth,
        length=1.00,
        bottom_width_mult=2.55,
        wind_x=0.26,
        flare_back=0.42,
        folds=5.0,
        fold_depth=0.048,
        thickness=0.016,
        collar_lift=0.025,
        body_objs=[statue, back_tabard_obj, belt_obj, parapet_obj],
    )
    # Sweep hem gracefully across the top of the flagstone dais without piercing below z_floor!
    for v in cloak_obj.data.vertices:
        if v.co.z < dais_top + 0.010:
            overshoot = (dais_top + 0.010) - v.co.z
            v.co.z = dais_top + 0.010
            v.co.y += overshoot * 0.55
    cloak_obj.data.update()
    _paint_solid_cavity(cloak_obj, "#157638", cavity_strength=0.60, rim_hex="#24a050")
    all_objs.append(cloak_obj)

    # 9. Translucent Glowing Emerald Mystic Orb, Flames & Swirling Arcane Sigil Rings
    all_objs.extend(_build_doom_mystic_fx(
        skel.b("hand_R"), skel.b("farm_R"), foot_L, foot_R, dais_top, s, mat_mystic_core, mat_mystic_flame,
    ))

    # Ground cleanly on z=0.0 and dual-export!
    ground_scene_objects(all_objs, target_min_z=0.0)
    export_hero_dual("villain_doom", all_objs, models_dir, mobile_dir, mobile_target_tris=2100)
