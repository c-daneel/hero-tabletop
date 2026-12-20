"""
HERO-TABLETOP — Tech & Agile Collector Miniature Sculptors (Blender 5.2.1)

Museum-grade procedural superhero miniature sculptors built on sculpt_core.py:
  - build_hero_spiderman(models_dir, mobile_dir) -> hero_spiderman (.glb + WebGL2 mobile JSON)
  - build_hero_ironman(models_dir, mobile_dir)   -> hero_ironman   (.glb + WebGL2 mobile JSON)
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
# Precision Surface Projection, Conformal Armor & Mesh Batching Helpers
# ---------------------------------------------------------------------------

def _basis_from_z(z_dir, up_hint=Vector((0.0, 0.0, 1.0))):
    """Right-handed 3x3 basis whose local +Z aligns with z_dir."""
    z_ax = Vector(z_dir)
    if z_ax.length < 1e-6:
        z_ax = Vector((0.0, 0.0, 1.0))
    else:
        z_ax.normalize()
    hint = Vector(up_hint)
    if abs(z_ax.dot(hint.normalized())) > 0.94:
        hint = Vector((1.0, 0.0, 0.0)) if abs(z_ax.x) < 0.85 else Vector((0.0, 1.0, 0.0))
    x_ax = hint.cross(z_ax).normalized()
    y_ax = z_ax.cross(x_ax).normalized()
    return Matrix((x_ax, y_ax, z_ax)).transposed()


def _cubic_bezier(p0, p1, p2, p3, steps=14):
    """Sample a smooth cubic Bezier 3D curve from p0 to p3."""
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


def _project_to_statue(statue_obj, ray_origin_w, ray_dir_w, normal_offset=0.004, max_dist=0.30):
    """
    Raycast onto the voxel-remeshed statue surface in world space, with clean
    closest_point_on_mesh fallback so emblems, lenses, and armor plates conform
    millimeter-tight to sculpted anatomy.
    """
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
        n_fb = (-Vector(ray_dir_w)).normalized()
        return Vector(ray_origin_w), n_fb

    wloc = mw @ loc
    wnorm = (rot_norm @ norm).normalized()
    return wloc + wnorm * normal_offset, wnorm


def _join_meshes(name, src_objs, mat, smooth=None):
    """
    Headless-safe bmesh batch merger: combines temporary helper meshes into one
    clean world-space object with a single material, preserving sharp/smooth flags
    and cleaning up temporary Blender data blocks.
    """
    valid = [o for o in src_objs if o is not None and o.type == 'MESH' and o.data]
    bm = bmesh.new()

    for o in valid:
        mw = o.matrix_world
        mesh_data = o.data
        v_map = [bm.verts.new(mw @ v.co) for v in mesh_data.vertices]
        for poly in mesh_data.polygons:
            try:
                f = bm.faces.new([v_map[vi] for vi in poly.vertices])
                f.smooth = poly.use_smooth if smooth is None else smooth
            except ValueError:
                pass
        bpy.data.objects.remove(o, do_unlink=True)
        if mesh_data.users == 0:
            bpy.data.meshes.remove(mesh_data)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    out_mesh = bpy.data.meshes.new(name)
    bm.to_mesh(out_mesh)
    bm.free()

    obj = bpy.data.objects.new(name, out_mesh)
    link_obj(obj)
    if mat is not None:
        obj.data.materials.append(mat)
    if smooth is True:
        set_smooth(obj)
    return obj


def _bm_add_projected_shell(
    bm,
    statue_obj,
    outer_uv,
    ray_fn,
    base_gap=0.002,
    thickness=0.006,
    dome=0.002,
    inner_scale=0.68,
    chamfer_frac=0.48,
    smooth=True,
):
    """
    Project a closed 2D UV outline loop onto statue_obj with dual concentric rings
    (outer chamfered rim + inner bevel shoulder + domed center) to create a watertight,
    compound-curved 3D sculpted relief or armor plate hugging the anatomy with zero
    clipping, zero Z-fighting, and crisp chamfered hard-surface highlights.
    """
    n = len(outer_uv)
    if n < 3:
        return

    uc = sum(p[0] for p in outer_uv) / float(n)
    vc = sum(p[1] for p in outer_uv) / float(n)
    inner_uv = [(uc + (u - uc) * inner_scale, vc + (v - vc) * inner_scale) for (u, v) in outer_uv]

    def _proj(u, v):
        ro, rd = ray_fn(u, v)
        return _project_to_statue(statue_obj, ro, rd, normal_offset=0.0)

    outer_s = [_proj(u, v) for (u, v) in outer_uv]
    inner_s = [_proj(u, v) for (u, v) in inner_uv]
    c_surf, c_norm = _proj(uc, vc)

    fo = [bm.verts.new(p + nm * (base_gap + thickness * chamfer_frac)) for (p, nm) in outer_s]
    fi = [bm.verts.new(p + nm * (base_gap + thickness)) for (p, nm) in inner_s]
    bo = [bm.verts.new(p + nm * base_gap) for (p, nm) in outer_s]
    bi = [bm.verts.new(p + nm * base_gap) for (p, nm) in inner_s]
    fc = bm.verts.new(c_surf + c_norm * (base_gap + thickness + dome))
    bc = bm.verts.new(c_surf + c_norm * base_gap)

    created = []
    for i in range(n):
        ni = (i + 1) % n
        # Outer rim wall
        f_wall = bm.faces.new((fo[i], bo[i], bo[ni], fo[ni]))
        f_wall.smooth = smooth
        created.append(f_wall)
        # Beveled front chamfer strip
        f_cham = bm.faces.new((fo[i], fo[ni], fi[ni], fi[i]))
        f_cham.smooth = smooth
        created.append(f_cham)
        # Domed front center fan
        f_top = bm.faces.new((fc, fi[i], fi[ni]))
        f_top.smooth = smooth
        created.append(f_top)
        # Back outer strip & center cap
        f_bot1 = bm.faces.new((bo[i], bi[i], bi[ni], bo[ni]))
        f_bot1.smooth = False
        created.append(f_bot1)
        f_bot2 = bm.faces.new((bc, bi[ni], bi[i]))
        f_bot2.smooth = False
        created.append(f_bot2)

    bmesh.ops.recalc_face_normals(bm, faces=created)


def _bm_add_tube(bm, points, radii, segs=6, cap_ends=True, smooth=True):
    """Append a lightweight parallel-transport tapered 3D tube directly into bm."""
    pts = [Vector(p) for p in points]
    if len(pts) < 2:
        return
    tans = []
    for i in range(len(pts)):
        if i == 0:
            t = pts[1] - pts[0]
        elif i == len(pts) - 1:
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
        ring = []
        for k in range(segs):
            a = 2.0 * math.pi * k / segs
            ring.append(bm.verts.new(p + (n_vec * math.cos(a) + b_vec * math.sin(a)) * r))
        rings.append(ring)

    for i in range(len(rings) - 1):
        ra, rb = rings[i], rings[i + 1]
        for k in range(segs):
            nk = (k + 1) % segs
            f = bm.faces.new((ra[k], ra[nk], rb[nk], rb[k]))
            f.smooth = smooth
    if cap_ends:
        f0 = bm.faces.new(list(reversed(rings[0])))
        f0.smooth = smooth
        f1 = bm.faces.new(rings[-1])
        f1.smooth = smooth


def _bm_add_billow_lobe(bm, center, radii, seed=1.0, flat_bottom_z=None, subdiv=2):
    """Organic swirling exhaust smoke puff with optional flat floor anchoring."""
    ret = bmesh.ops.create_icosphere(bm, subdivisions=subdiv, radius=1.0)
    c = Vector(center)
    rx, ry, rz = radii
    for v in ret["verts"]:
        co = v.co
        n = (
            math.sin(co.x * 4.7 + seed * 1.9) * math.cos(co.y * 4.3 - seed) * 0.14
            + math.sin(co.z * 5.3 + co.x * 3.1 + seed) * 0.09
        )
        f = 1.0 + n
        p = Vector((c.x + co.x * rx * f, c.y + co.y * ry * f, c.z + co.z * rz * f))
        if flat_bottom_z is not None and p.z < flat_bottom_z:
            p.z = flat_bottom_z
        v.co = p


def _add_conformal_limb_armor(
    name,
    bone,
    t0,
    t1,
    r0,
    r1,
    mat,
    body_obj,
    segs=18,
    steps=6,
    rx_ratio=1.0,
    front_ridge=0.0,
    mid_bulge=0.003,
    min_gap=0.0055,
    thickness=0.0095,
    bevel_width=0.0024,
):
    """
    Build a sleek hard-surface Mark VII armor sleeve around any limb or torso BoneFrame:
      1. Constructs a smooth tapered open shell with optional sculpted front crest ridge.
      2. Guarantees strictly outward normals relative to bone axis.
      3. Runs enforce_body_clearance() BEFORE solidifying outward so the sleeve hugs
         muscles (biceps, calves, quads, waist) cleanly with ZERO clipping from all 360 deg!
      4. Solidifies strictly outward and adds crisp angle-limited rim chamfers.
    """
    bm = bmesh.new()
    right = bone.basis @ Vector((1.0, 0.0, 0.0))
    fwd = bone.basis @ Vector((0.0, -1.0, 0.0))

    vrings = []
    ring_centers = []
    for si in range(steps):
        frac = si / float(steps - 1)
        t = t0 + (t1 - t0) * frac
        r_base = r0 + (r1 - r0) * frac + mid_bulge * math.sin(frac * math.pi)
        c_pt = bone.point(t, 0.0, 0.0)
        ring_centers.append(c_pt)
        ring = []
        for k in range(segs):
            a = 2.0 * math.pi * k / segs
            ca = math.cos(a)
            sa = math.sin(a)
            ridge = front_ridge * (max(0.0, sa) ** 4) * (0.45 + 0.55 * math.sin(frac * math.pi))
            pt = c_pt + right * (ca * r_base * rx_ratio) + fwd * (sa * (r_base + ridge))
            ring.append(bm.verts.new(pt))
        vrings.append(ring)

    face_axes = []
    for ri in range(steps - 1):
        ra, rb = vrings[ri], vrings[ri + 1]
        c_mid = (ring_centers[ri] + ring_centers[ri + 1]) * 0.5
        for k in range(segs):
            nk = (k + 1) % segs
            f = bm.faces.new((ra[k], ra[nk], rb[nk], rb[k]))
            f.smooth = True
            face_axes.append((f, c_mid))

    bm.normal_update()
    for f, c_mid in face_axes:
        if f.normal.dot(f.calc_center_median() - c_mid) < 0.0:
            f.normal_flip()

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    link_obj(obj)
    obj.data.materials.append(mat)

    if body_obj is not None:
        enforce_body_clearance(obj, [body_obj], min_gap=min_gap, smooth_iters=3)

    sol = obj.modifiers.new("ArmorSolid", 'SOLIDIFY')
    sol.thickness = thickness
    sol.offset = 1.0  # strictly outward away from body!
    sol.use_rim = True

    if bevel_width > 0.0:
        bv = obj.modifiers.new("RimBevel", 'BEVEL')
        bv.width = bevel_width
        bv.segments = 1
        bv.limit_method = 'ANGLE'
        bv.angle_limit = math.radians(52.0)

    apply_modifiers(obj)
    set_smooth(obj)
    return obj


def _add_sculpted_pauldron(name, ua_bone, side_sign, s, b, mat_main, mat_trim, body_obj):
    """
    Build a smooth, double-curved rounded Mark VII crimson shoulder pauldron hugging
    the deltoid contour cleanly (cleared via BVH before solidify), paired with a sleek
    flush gold lower accent trim arc!
    """
    deltoid_c = ua_bone.point(0.11, 0.0, 0.0)
    right_out = (ua_bone.basis @ Vector((side_sign, 0.0, 0.0))).normalized()
    fwd_dir = (ua_bone.basis @ Vector((0.0, -1.0, 0.0))).normalized()
    up_dir = (ua_bone.basis @ Vector((0.0, 0.0, 1.0))).normalized()

    def _build_dome_shell(shell_name, lat_deg_hi, lat_deg_lo, n_lat, n_lon, r_scale, mat, blockers, min_gap, thick):
        bm = bmesh.new()
        grid = []
        r_out = 0.068 * b * s * r_scale
        r_fb = 0.066 * b * s * r_scale
        r_ud = 0.084 * s * r_scale
        for il in range(n_lat):
            v = il / float(n_lat - 1)
            lat = math.radians(lat_deg_hi + (lat_deg_lo - lat_deg_hi) * v)
            clat = math.cos(lat)
            slat = math.sin(lat)
            # Sleek ergonomic oval taper near upper shoulder cap
            lon_span = math.radians(74.0 * (0.72 + 0.28 * max(0.0, clat)))
            row = []
            for ik in range(n_lon):
                u = (ik / float(n_lon - 1)) * 2.0 - 1.0
                lon = u * lon_span
                pt = (
                    deltoid_c
                    + right_out * (clat * math.cos(lon) * r_out)
                    + fwd_dir * (clat * math.sin(lon) * r_fb)
                    + up_dir * (slat * r_ud)
                )
                row.append(bm.verts.new(pt))
            grid.append(row)

        faces = []
        for il in range(n_lat - 1):
            for ik in range(n_lon - 1):
                f = bm.faces.new((grid[il][ik], grid[il][ik + 1], grid[il + 1][ik + 1], grid[il + 1][ik]))
                f.smooth = True
                faces.append(f)

        bm.normal_update()
        for f in faces:
            if f.normal.dot(f.calc_center_median() - deltoid_c) < 0.0:
                f.normal_flip()

        mesh = bpy.data.meshes.new(shell_name)
        bm.to_mesh(mesh)
        bm.free()
        obj = bpy.data.objects.new(shell_name, mesh)
        link_obj(obj)
        obj.data.materials.append(mat)

        if blockers:
            enforce_body_clearance(
                obj, blockers, min_gap=min_gap,
                push_bias=(right_out * 0.72 + up_dir * 0.28).normalized(),
                smooth_iters=3,
            )

        sol = obj.modifiers.new("PauldronSolid", 'SOLIDIFY')
        sol.thickness = thick
        sol.offset = 1.0
        sol.use_rim = True

        bv = obj.modifiers.new("PauldronBevel", 'BEVEL')
        bv.width = min(0.0022, thick * 0.28)
        bv.segments = 1
        bv.limit_method = 'ANGLE'
        bv.angle_limit = math.radians(52.0)

        apply_modifiers(obj)
        set_smooth(obj)
        return obj

    main_obj = _build_dome_shell(
        f"{name}_main", 60.0, -44.0, 7, 11, 1.0,
        mat_main, [body_obj], min_gap=0.007 * s, thick=0.0095 * s,
    )
    trim_obj = _build_dome_shell(
        f"{name}_trim", -22.0, -43.0, 3, 11, 1.03,
        mat_trim, [body_obj, main_obj], min_gap=0.0018 * s, thick=0.0048 * s,
    )
    return main_obj, trim_obj


def _measure_statue_contact_z(statue_obj, ref_pos, xy_radius):
    """Find the exact lowest world-Z vertex of statue_obj within xy_radius of ref_pos."""
    mw = statue_obj.matrix_world
    rx, ry = ref_pos.x, ref_pos.y
    r2 = xy_radius * xy_radius
    best_z = None
    for v in statue_obj.data.vertices:
        wp = mw @ v.co
        dx = wp.x - rx
        dy = wp.y - ry
        if dx * dx + dy * dy <= r2:
            if best_z is None or wp.z < best_z:
                best_z = wp.z
    return best_z


# ---------------------------------------------------------------------------
# HERO 1: SPIDER-MAN (Sleek Acrobatic Rooftop Perch + Razor-Crisp 3D Spiders)
# ---------------------------------------------------------------------------

def _build_spiderman_eyes(statue_obj, head_bone, s, rim_mat, lens_mat):
    """
    Sculpt Spider-Man's iconic expressive curved 3D pure-white eye lenses framed by
    thick sharp matte-black rims, dual-ring projected millimeter-flush onto his curved mask!
    """
    # Classic expressive wide-swept McFarlane/Bagley almond curves (14 smooth contour points!)
    eye_outline_uv = [
        (0.009, 0.412),  # crisp inner tear-duct near nose bridge
        (0.015, 0.460),  # rising inner brow curve
        (0.023, 0.512),  # mid-inner upper brow sweep
        (0.032, 0.562),  # high swept upper brow arc
        (0.043, 0.598),  # rising temple peak approach
        (0.054, 0.616),  # sharp expressive outer temple tip
        (0.056, 0.568),  # upper outer temple wrap
        (0.054, 0.506),  # mid outer cheek wrap
        (0.048, 0.448),  # sweeping lower outer arc
        (0.041, 0.402),  # lower cheek sweep
        (0.033, 0.376),  # lower rim trough
        (0.025, 0.372),  # inner lower curve
        (0.017, 0.382),  # inner cheek rise
        (0.012, 0.396),  # return to tear duct
    ]
    # Crisp white lens inset cleanly inside the thick matte-black rim
    lens_outline_uv = [
        (0.016, 0.422),
        (0.020, 0.460),
        (0.026, 0.498),
        (0.033, 0.536),
        (0.041, 0.562),
        (0.047, 0.574),
        (0.048, 0.538),
        (0.046, 0.490),
        (0.042, 0.448),
        (0.036, 0.418),
        (0.030, 0.402),
        (0.025, 0.398),
        (0.020, 0.404),
        (0.017, 0.412),
    ]

    bm_rim = bmesh.new()
    bm_lens = bmesh.new()

    for sign in (-1.0, 1.0):
        def _ray_fn(u_val, t_val, sg=sign):
            ro = head_bone.point(t_val, sg * u_val * 1.48 * s, 0.145 * s)
            tgt = head_bone.point(t_val, 0.0, -0.008 * s)
            return ro, (tgt - ro).normalized()

        rim_uv = list(eye_outline_uv) if sign > 0 else list(reversed(eye_outline_uv))
        lens_uv = list(lens_outline_uv) if sign > 0 else list(reversed(lens_outline_uv))

        _bm_add_projected_shell(
            bm_rim, statue_obj, rim_uv, _ray_fn,
            base_gap=-0.0022 * s, thickness=0.0086 * s, dome=0.0014 * s,
            inner_scale=0.68, chamfer_frac=0.55, smooth=True,
        )
        _bm_add_projected_shell(
            bm_lens, statue_obj, lens_uv, _ray_fn,
            base_gap=0.0026 * s, thickness=0.0076 * s, dome=0.0032 * s,
            inner_scale=0.64, chamfer_frac=0.58, smooth=True,
        )

    bmesh.ops.recalc_face_normals(bm_rim, faces=bm_rim.faces)
    mesh_rim = bpy.data.meshes.new("SM_EyeRims")
    bm_rim.to_mesh(mesh_rim)
    bm_rim.free()
    rim_obj = bpy.data.objects.new("SM_EyeRims", mesh_rim)
    link_obj(rim_obj)
    rim_obj.data.materials.append(rim_mat)
    set_smooth(rim_obj)

    bmesh.ops.recalc_face_normals(bm_lens, faces=bm_lens.faces)
    mesh_lens = bpy.data.meshes.new("SM_EyeLenses")
    bm_lens.to_mesh(mesh_lens)
    bm_lens.free()
    lens_obj = bpy.data.objects.new("SM_EyeLenses", mesh_lens)
    link_obj(lens_obj)
    lens_obj.data.materials.append(lens_mat)
    set_smooth(lens_obj)

    return rim_obj, lens_obj


def _build_spiderman_emblem(name, statue_obj, chest_bone, s, mat, is_back=False):
    """
    Sculpt Spider-Man's razor-sharp 3D raised emblems hugging the chest & back cleanly:
      - Front: sleek matte-black pointed diamond abdomen + cephalothorax + 8 crisp angled legs
      - Back:  bold vibrant crimson classic Romita rounded-oval back spider centered cleanly
               inside the solid cobalt-blue back panel!
    Every leg is finely subdivided (9 surface-projected points) and offset proud of the suit
    so zero segments ever sink into the torso or Z-fight!
    """
    bm = bmesh.new()
    if not is_back:
        fy_probe = 0.22 * s
        c_t = 0.56
        # Sleek pointed diamond abdomen (10 smooth contour points)
        abd_uv = [
            (0.000, c_t + 0.030),
            (0.011, c_t + 0.006),
            (0.016, c_t - 0.032),
            (0.014, c_t - 0.082),
            (0.008, c_t - 0.122),
            (0.000, c_t - 0.150),
            (-0.008, c_t - 0.122),
            (-0.014, c_t - 0.082),
            (-0.016, c_t - 0.032),
            (-0.011, c_t + 0.006),
        ]
        # Compact crisp cephalothorax
        head_uv = [
            (0.000, c_t + 0.090),
            (0.011, c_t + 0.072),
            (0.013, c_t + 0.044),
            (0.009, c_t + 0.016),
            (0.000, c_t + 0.010),
            (-0.009, c_t + 0.016),
            (-0.013, c_t + 0.044),
            (-0.011, c_t + 0.072),
        ]
        leg_defs = [
            # Upper-most pair angling crisply up toward clavicles
            [(0.009, c_t + 0.056), (0.042, c_t + 0.112), (0.064, c_t + 0.192)],
            # Upper-mid pair sweeping wide across upper pectorals
            [(0.011, c_t + 0.036), (0.054, c_t + 0.070), (0.084, c_t + 0.128)],
            # Lower-mid pair angling sharply down across lower pecs
            [(0.011, c_t + 0.012), (0.058, c_t - 0.024), (0.078, c_t - 0.110)],
            # Lowest pair sweeping down beside abdomen
            [(0.010, c_t - 0.014), (0.044, c_t - 0.080), (0.054, c_t - 0.180)],
        ]
        r_leg = (0.0052 * s, 0.0044 * s, 0.0026 * s)
        base_gap = -0.0014 * s
        thick = 0.0080 * s
        dome = 0.0024 * s
    else:
        fy_probe = -0.22 * s
        c_t = 0.45  # Centered squarely inside the cobalt-blue back panel!
        # Classic bold rounded-oval Romita crimson back spider (12 contour points)
        abd_uv = [
            (0.000, c_t + 0.032),
            (0.020, c_t + 0.018),
            (0.032, c_t - 0.018),
            (0.033, c_t - 0.072),
            (0.025, c_t - 0.122),
            (0.012, c_t - 0.152),
            (0.000, c_t - 0.162),
            (-0.012, c_t - 0.152),
            (-0.025, c_t - 0.122),
            (-0.033, c_t - 0.072),
            (-0.032, c_t - 0.018),
            (-0.020, c_t + 0.018),
        ]
        head_uv = [
            (0.000, c_t + 0.104),
            (0.016, c_t + 0.088),
            (0.020, c_t + 0.054),
            (0.015, c_t + 0.020),
            (0.000, c_t + 0.012),
            (-0.015, c_t + 0.020),
            (-0.020, c_t + 0.054),
            (-0.016, c_t + 0.088),
        ]
        leg_defs = [
            [(0.016, c_t + 0.060), (0.054, c_t + 0.122), (0.072, c_t + 0.205)],
            [(0.022, c_t + 0.028), (0.070, c_t + 0.064), (0.094, c_t + 0.130)],
            [(0.024, c_t - 0.016), (0.072, c_t - 0.056), (0.088, c_t - 0.145)],
            [(0.020, c_t - 0.058), (0.056, c_t - 0.124), (0.064, c_t - 0.212)],
        ]
        r_leg = (0.0076 * s, 0.0064 * s, 0.0040 * s)
        base_gap = -0.0014 * s
        thick = 0.0094 * s
        dome = 0.0028 * s

    def _torso_ray(rx_u, tv):
        ro = chest_bone.point(tv, rx_u * 1.15 * s, fy_probe)
        tgt = chest_bone.point(tv, rx_u * 0.30 * s, 0.0)
        return ro, (tgt - ro).normalized()

    _bm_add_projected_shell(
        bm, statue_obj, abd_uv, _torso_ray,
        base_gap=base_gap, thickness=thick, dome=dome,
        inner_scale=0.66, chamfer_frac=0.52, smooth=True,
    )
    _bm_add_projected_shell(
        bm, statue_obj, head_uv, _torso_ray,
        base_gap=base_gap, thickness=thick * 0.94, dome=dome * 0.90,
        inner_scale=0.64, chamfer_frac=0.52, smooth=True,
    )

    # 8 sharply articulated spider legs finely sampled (9 pts/leg) strictly proud of the suit
    r0, r_mid, r_tip = r_leg
    for sign in (-1.0, 1.0):
        for p_a, p_b, p_c in leg_defs:
            pts3 = []
            rads = []
            # 4 sub-segments from p_a -> p_b, then 4 sub-segments from p_b -> p_c (9 samples)
            uv_samples = []
            for k in range(5):
                f = k / 4.0
                uv_samples.append((p_a[0] + (p_b[0] - p_a[0]) * f, p_a[1] + (p_b[1] - p_a[1]) * f, r0 + (r_mid - r0) * f))
            for k in range(1, 5):
                f = k / 4.0
                uv_samples.append((p_b[0] + (p_c[0] - p_b[0]) * f, p_b[1] + (p_c[1] - p_b[1]) * f, r_mid + (r_tip - r_mid) * f))

            for rx_u, tv, rad in uv_samples:
                ro, rdir = _torso_ray(sign * rx_u, tv)
                # Root lower edge flush into suit while upper half protrudes cleanly proud
                ps, _ = _project_to_statue(statue_obj, ro, rdir, normal_offset=rad * 0.56 + 0.0014 * s)
                pts3.append(ps)
                rads.append(rad)

            _bm_add_tube(bm, pts3, rads, segs=6, cap_ends=True, smooth=True)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    link_obj(obj)
    obj.data.materials.append(mat)
    set_smooth(obj)
    return obj


def _build_spiderman_web_blast(nozzle_pos, shoot_dir, mat_web):
    """
    Sculpt a taut, high-velocity translucent white comic web-line shooting cleanly
    from Spider-Man's right THWIP wrist out into a crisp radial spider-web flare!
    """
    start = Vector(nozzle_pos)
    fwd = Vector(shoot_dir).normalized()
    basis = _basis_from_z(fwd)
    right = basis @ Vector((1.0, 0.0, 0.0))
    up = basis @ Vector((0.0, 1.0, 0.0))

    # Taut high-tension web-line with subtle athletic whip
    length = 0.44
    p0 = start
    p1 = start + fwd * (length * 0.32) + right * 0.016 + up * 0.012
    p2 = start + fwd * (length * 0.68) - right * 0.012 + up * 0.026
    p3 = start + fwd * length + right * 0.014 + up * 0.034

    main_pts = _cubic_bezier(p0, p1, p2, p3, steps=14)
    main_rads = []
    for i in range(len(main_pts)):
        t = i / float(len(main_pts) - 1)
        r = 0.0052 + 0.0050 * (t ** 0.78) + 0.0014 * math.sin(t * math.pi * 3.0)
        main_rads.append(max(0.0044, r))

    bm = bmesh.new()
    _bm_add_tube(bm, main_pts, main_rads, segs=8, cap_ends=True, smooth=True)

    # Fine helical silk filament spiraling tautly around main web strand
    helix_pts = []
    helix_rads = []
    for i, mp in enumerate(main_pts):
        t = i / float(len(main_pts) - 1)
        ang = t * math.pi * 4.4
        orb_r = 0.0065 + 0.0085 * math.sin(t * math.pi)
        helix_pts.append(mp + (right * math.cos(ang) + up * math.sin(ang)) * orb_r)
        helix_rads.append(0.0028 + 0.0015 * t)
    _bm_add_tube(bm, helix_pts, helix_rads, segs=5, cap_ends=True, smooth=True)

    # Crisp radial spider-web impact flare centered at tip p3
    tip_dir = (main_pts[-1] - main_pts[-2]).normalized()
    f_basis = _basis_from_z(tip_dir)
    f_right = f_basis @ Vector((1.0, 0.0, 0.0))
    f_up = f_basis @ Vector((0.0, 1.0, 0.0))

    n_spokes = 8
    ring1_pts = []
    ring2_pts = []
    for k in range(n_spokes):
        ang = 2.0 * math.pi * k / n_spokes + 0.22
        radial = f_right * math.cos(ang) + f_up * math.sin(ang)
        sp_len = 0.114 + 0.022 * math.sin(k * 2.3 + 0.6)
        q0 = p3 - tip_dir * 0.010
        q1 = p3 + radial * (sp_len * 0.52) + tip_dir * 0.012
        q2 = p3 + radial * sp_len + tip_dir * 0.030
        _bm_add_tube(bm, [q0, q1, q2], [0.0056, 0.0042, 0.0020], segs=5, cap_ends=True, smooth=True)
        ring1_pts.append(p3 + radial * (sp_len * 0.44) + tip_dir * 0.009)
        ring2_pts.append(p3 + radial * (sp_len * 0.80) + tip_dir * 0.022)

    for ring_pts, r_silk, sag in [(ring1_pts, 0.0030, 0.86), (ring2_pts, 0.0026, 0.88)]:
        for k in range(n_spokes):
            pa = ring_pts[k]
            pb = ring_pts[(k + 1) % n_spokes]
            mid_raw = (pa + pb) * 0.5
            mid_scallop = p3 + (mid_raw - p3) * sag
            _bm_add_tube(bm, [pa, mid_scallop, pb], [r_silk, r_silk * 0.82, r_silk], segs=5, cap_ends=False, smooth=True)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new("SM_WebBlast")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new("SM_WebBlast", mesh)
    link_obj(obj)
    obj.data.materials.append(mat_web)
    set_smooth(obj)
    return obj


def _build_spiderman_rooftop_base(statue_obj, skel, s):
    """
    Sculpt a tiered cracked NYC brick & weathered concrete rooftop corner ledge
    measured directly from the remeshed statue vertices so ALL 3 contact points
    (right boot, high left boot, and bracing left fingertips) rest solidly on stone!
    """
    foot_L = skel.b("foot_L")
    foot_R = skel.b("foot_R")
    hand_L = skel.b("hand_L")

    l_hand_ref = hand_L.point(0.92, 0.0, 0.0)
    r_boot_low = _measure_statue_contact_z(statue_obj, foot_R.mid, 0.14 * s)
    if r_boot_low is None:
        r_boot_low = min(foot_R.start.z, foot_R.end.z) - 0.030 * s
    l_boot_low = _measure_statue_contact_z(statue_obj, foot_L.mid, 0.14 * s)
    if l_boot_low is None:
        l_boot_low = min(foot_L.start.z, foot_L.end.z) - 0.028 * s
    l_hand_low = _measure_statue_contact_z(statue_obj, l_hand_ref, 0.10 * s)
    if l_hand_low is None:
        l_hand_low = l_hand_ref.z - 0.012 * s

    floor_z = r_boot_low - 0.075
    asphalt_top_z = r_boot_low + 0.004
    ledge_top_z = l_boot_low + 0.004
    parapet_top_z = l_hand_low + 0.003

    concrete_parts = []
    brick_parts = []

    mat_concrete = make_pbr_mat(
        "SM_RooftopConcrete", color_hex="#5d636e",
        metallic=0.02, roughness=0.84, coat=0.04,
        use_vertex_color=True, mobile_mat_type=0,
    )
    mat_brick = make_pbr_mat(
        "SM_RooftopBrick", color_hex="#943e2d",
        metallic=0.02, roughness=0.78, coat=0.06,
        use_vertex_color=True, mobile_mat_type=0,
    )

    # 1. Lower cracked rooftop asphalt/concrete foundation slab spanning both feet
    slab_h = max(0.058, asphalt_top_z - floor_z)
    slab_cz = floor_z + slab_h * 0.5
    concrete_parts.append(add_faceted_box(
        "_tmp_slab_main",
        (0.03, 0.03, slab_cz),
        (0.76, 0.62, slab_h),
        rot_deg(0, 0, -8),
        mat_concrete, bevel=0.012, smooth=False,
    ))
    concrete_parts.append(add_faceted_box(
        "_tmp_slab_r",
        (foot_R.mid.x + 0.01, foot_R.mid.y + 0.01, slab_cz + 0.003),
        (0.28, 0.26, slab_h + 0.004),
        rot_deg(1.5, -1, 14),
        mat_concrete, bevel=0.010, smooth=False,
    ))
    for idx, (cx, cy, rx, ry, rz) in enumerate([
        (-0.34, 0.24, 0.14, 0.13, 0.11),
        (0.36, -0.18, 0.13, 0.12, 0.09),
        (0.06, -0.24, 0.16, 0.11, 0.08),
        (0.32, 0.28, 0.15, 0.14, 0.10),
        (-0.08, 0.27, 0.14, 0.12, 0.10),
    ]):
        concrete_parts.append(add_sculpted_rock_mound(
            f"_tmp_rock_{idx}", (cx, cy, floor_z), (rx, ry, rz),
            mat_concrete, seed=11 + idx * 7,
        ))

    # 2. Mid Brick Corner Ledge (directly supporting Spider-Man's high perched left boot!)
    l_cx = (foot_L.start.x + foot_L.end.x) * 0.5 - 0.025
    l_cy = (foot_L.start.y + foot_L.end.y) * 0.5 + 0.01
    ledge_rot = rot_deg(0, 0, -6)
    ledge_core_h = max(0.04, (ledge_top_z - 0.024) - floor_z)

    def _ledge_pt(cx, cy, dx, dy, z):
        off = ledge_rot @ Vector((dx, dy, 0.0))
        return (cx + off.x, cy + off.y, z)

    concrete_parts.append(add_faceted_box(
        "_tmp_mortar_mid",
        (l_cx, l_cy, floor_z + ledge_core_h * 0.5),
        (0.28, 0.28, ledge_core_h),
        ledge_rot,
        mat_concrete, bevel=0.006, smooth=False,
    ))
    n_courses = 3
    course_h = max(0.020, (ledge_top_z - 0.022 - asphalt_top_z + 0.025) / n_courses)
    for row in range(n_courses):
        bz = asphalt_top_z - 0.018 + (row + 0.5) * course_h
        stagger = 0.024 if (row % 2 == 1) else -0.016
        for bi in range(3):
            dx = -0.095 + bi * 0.092 + stagger * 0.5
            brick_parts.append(add_faceted_box(
                f"_tmp_brk_f_{row}_{bi}",
                _ledge_pt(l_cx, l_cy, dx, -0.135, bz),
                (0.084, 0.044, course_h * 0.86),
                ledge_rot @ rot_deg(0, (bi - 1) * 0.8, 0),
                mat_brick, bevel=0.004, smooth=False,
            ))
        for bi in range(3):
            dy = -0.092 + bi * 0.092 - stagger * 0.4
            brick_parts.append(add_faceted_box(
                f"_tmp_brk_r_{row}_{bi}",
                _ledge_pt(l_cx, l_cy, 0.132, dy, bz),
                (0.044, 0.084, course_h * 0.86),
                ledge_rot @ rot_deg((bi - 1) * 0.7, 0, 0),
                mat_brick, bevel=0.004, smooth=False,
            ))

    concrete_parts.append(add_faceted_box(
        "_tmp_coping_mid",
        _ledge_pt(l_cx, l_cy, 0.01, 0.0, ledge_top_z - 0.014),
        (0.31, 0.31, 0.028),
        ledge_rot @ rot_deg(1.0, -0.8, 0),
        mat_concrete, bevel=0.006, smooth=False,
    ))

    # 3. Outer Raised Corner Parapet Pier directly supporting bracing left fingertips!
    pier_cx = min(l_hand_ref.x - 0.018, foot_L.end.x - 0.140)
    pier_cy = l_hand_ref.y - 0.006
    pier_base_z = ledge_top_z - 0.010
    pier_h = max(0.068, (parapet_top_z - 0.024) - pier_base_z)

    concrete_parts.append(add_faceted_box(
        "_tmp_mortar_pier",
        (pier_cx, pier_cy, pier_base_z + pier_h * 0.5),
        (0.145, 0.180, pier_h),
        ledge_rot,
        mat_concrete, bevel=0.005, smooth=False,
    ))
    p_courses = 3
    p_ch = pier_h / p_courses
    for row in range(p_courses):
        bz = pier_base_z + (row + 0.5) * p_ch
        off = 0.018 if (row % 2 == 1) else -0.014
        for bi in range(2):
            dx = -0.036 + bi * 0.074 + off * 0.4
            brick_parts.append(add_faceted_box(
                f"_tmp_pbrk_f_{row}_{bi}",
                _ledge_pt(pier_cx, pier_cy, dx, -0.084, bz),
                (0.068, 0.040, p_ch * 0.85),
                ledge_rot,
                mat_brick, bevel=0.0035, smooth=False,
            ))
            dy = -0.044 + bi * 0.086 - off * 0.4
            brick_parts.append(add_faceted_box(
                f"_tmp_pbrk_s_{row}_{bi}",
                _ledge_pt(pier_cx, pier_cy, 0.068, dy, bz),
                (0.038, 0.078, p_ch * 0.85),
                ledge_rot,
                mat_brick, bevel=0.0035, smooth=False,
            ))

    # Ensure limestone cap stone spans right under bracing left fingertips
    cap_w = max(0.170, abs(l_hand_ref.x - pier_cx) * 2.0 + 0.075)
    concrete_parts.append(add_faceted_box(
        "_tmp_coping_pier",
        _ledge_pt(pier_cx, pier_cy, 0.010, 0.0, parapet_top_z - 0.014),
        (cap_w, 0.205, 0.028),
        ledge_rot @ rot_deg(1.5, -1.8, 0),
        mat_concrete, bevel=0.006, smooth=False,
    ))

    # Loose fallen fractured bricks near base edge
    brick_parts.append(add_faceted_box(
        "_tmp_loose_brk1",
        (0.18, -0.22, asphalt_top_z + 0.014),
        (0.082, 0.044, 0.030),
        rot_deg(4, 8, 34),
        mat_brick, bevel=0.004, smooth=False,
    ))
    brick_parts.append(add_faceted_box(
        "_tmp_loose_brk2",
        (-0.22, 0.22, asphalt_top_z + 0.015),
        (0.076, 0.042, 0.028),
        rot_deg(-5, 6, -42),
        mat_brick, bevel=0.004, smooth=False,
    ))

    concrete_obj = _join_meshes("SM_RooftopBase", concrete_parts, mat_concrete, smooth=False)
    brick_obj = _join_meshes("SM_BrickLedge", brick_parts, mat_brick, smooth=False)

    for o in (concrete_obj, brick_obj):
        for v in o.data.vertices:
            if v.co.z < floor_z:
                v.co.z = floor_z
        o.data.update()

    c_asphalt = hex_to_srgb("#3e434d")
    c_stone = hex_to_srgb("#848990")
    c_mortar = hex_to_srgb("#4f5259")

    def paint_concrete(wpos, wnorm):
        n = math.sin(wpos.x * 22.0 + wpos.y * 17.0) * math.cos(wpos.z * 26.0 - wpos.x * 13.0)
        if wpos.z > ledge_top_z - 0.036:
            base = lerp_rgb(c_stone, hex_to_srgb("#9a9d9b"), 0.5 + 0.4 * n)
        elif wpos.z > asphalt_top_z + 0.012:
            base = c_mortar
        else:
            base = lerp_rgb(c_asphalt, c_stone, 0.24 + 0.22 * max(0.0, wnorm.z) + 0.14 * n)
        crack = abs(math.sin(wpos.x * 19.0 + math.sin(wpos.y * 11.0) * 1.4))
        if crack < 0.08:
            base = lerp_rgb(base, hex_to_srgb("#1e2026"), 0.52)
        return base

    c_brick_a = hex_to_srgb("#a3422e")
    c_brick_b = hex_to_srgb("#782f22")
    c_brick_soot = hex_to_srgb("#50251e")

    def paint_brick(wpos, wnorm):
        cell = math.sin(math.floor(wpos.x * 13.0) * 3.7 + math.floor(wpos.z * 28.0) * 5.1)
        col = lerp_rgb(c_brick_b, c_brick_a, 0.5 + 0.5 * cell)
        grit = math.sin(wpos.x * 34.0) * math.cos(wpos.y * 31.0 + wpos.z * 29.0)
        col = lerp_rgb(col, c_brick_soot, max(0.0, -grit) * 0.32)
        return col

    paint_statue_vertex_colors(concrete_obj, paint_concrete, cavity_strength=0.48)
    paint_statue_vertex_colors(brick_obj, paint_brick, cavity_strength=0.44)
    return [concrete_obj, brick_obj]


def build_hero_spiderman(models_dir, mobile_dir):
    """
    Build & dual-export SPIDER-MAN:
    Silky-smooth lean acrobatic crouch perched solidly on cracked NYC brick/concrete
    rooftop rubble, with crisp red (#dc2626) & deep cobalt-blue (#1d4ed8) suit panels,
    razor-sharp 3D raised black chest & crimson back spider emblems, expressive curved
    3D white eye lenses with thick black rims, and a taut sculpted THWIP web-line!
    """
    clear_scene()

    s = 0.98
    b = 0.92
    pose = {
        "pelvis_offset": (0.0, 0.02, -0.22),
        "pelvis_rot": (8, -4, 10),
        "spine_rot": (24, 0, -16),
        "chest_rot": (18, -6, -12),
        "neck_rot": (-12, 2, 6),
        "head_rot": (-36, 5, 16),
        # Asymmetric agile legs: L tucked high on brick ledge, R braced wide & low
        "hip_L": (-70, 16, -20),
        "knee_L": 108,
        "ankle_L": (-32, 0, 0),
        "hip_R": (-22, -24, 16),
        "knee_R": 62,
        "ankle_R": (-36, 0, 0),
        # Asymmetric arms: L reaching down to brace parapet, R thrust forward THWIP!
        "shoulder_L": (-34, 22, 10),
        "elbow_L": 26,
        "wrist_L": (42, -14, 18),
        "shoulder_R": (-88, -14, 18),
        "elbow_R": 16,
        "wrist_R": (44, 0, 0),
    }

    skel = HeroSkeleton(scale=s, bulk=b, pose=pose)

    # Calibrated vibrant PBR materials (bright & crisp under directional + hemi lighting!)
    mat_suit = make_pbr_mat(
        "SM_ComicSuit", color_hex="#dc2626",
        metallic=0.04, roughness=0.38, coat=0.26, coat_roughness=0.24,
        sheen=0.24, use_vertex_color=True, mobile_mat_type=0,
    )
    mat_black = make_pbr_mat(
        "SM_MatteBlack", color_hex="#0e1017",
        metallic=0.05, roughness=0.28, coat=0.34,
        mobile_mat_type=2,
    )
    mat_white_lens = make_pbr_mat(
        "SM_WhiteLens", color_hex="#ffffff",
        metallic=0.0, roughness=0.14, coat=0.70,
        emission_hex="#f0f8ff", emission_strength=0.38,
        mobile_mat_type=3,
    )
    mat_back_spider = make_pbr_mat(
        "SM_BackSpiderRed", color_hex="#eb1e28",
        metallic=0.04, roughness=0.30, coat=0.34,
        mobile_mat_type=0,
    )
    mat_silver = make_pbr_mat(
        "SM_WebShooterSilver", color_hex="#cbd5e1",
        metallic=0.62, roughness=0.26, coat=0.38,
        mobile_mat_type=1,
    )
    mat_web = make_pbr_mat(
        "SM_TranslucentWeb", color_hex="#f8fbff",
        metallic=0.0, roughness=0.16, coat=0.60,
        emission_hex="#e6f2ff", emission_strength=0.30,
        alpha=0.80, mobile_mat_type=4,
    )

    # 1. Silky-smooth lean acrobatic statue (eliminates blobby anatomy & lumps!)
    statue = build_anatomical_statue(
        "SM_Statue",
        skel,
        cfg={
            "musculature": 0.95,
            "lean": 0.92,
            "voxel_size": 0.0058,
            "smooth_iters": 16,
            "decimate_ratio": 0.45,
            "hands": {"L": "open", "R": "thwip"},
        },
        mat=mat_suit,
    )
    bpy.context.view_layer.update()

    # 2. Razor-clean vibrant red (#dc2626) & deep cobalt-blue (#1d4ed8) costume panels!
    #    Mathematically matched panel widths across every bone junction + zero muddy
    #    aliased vertex-paint noise so borders read ultra-clean from all 360 degrees!
    c_red = hex_to_srgb("#dc2626")
    c_blue = hex_to_srgb("#1d4ed8")

    head_b = skel.b("head")
    chest_b = skel.b("chest")

    def paint_spiderman(wpos, wnorm):
        bname, _, _ = skel.closest_bone(wpos)
        bone = skel.b(bname)
        t, rx, fy = bone.world_to_local(wpos)

        is_red = False
        if bname in ("head", "neck", "hand_L", "hand_R", "foot_L", "foot_R"):
            is_red = True
        elif bname == "chest":
            if t >= 0.74:
                # Crisp crimson shoulder & trapezius yoke merging seamlessly into sleeves
                is_red = abs(rx) < 0.195 * s
            elif fy >= -0.015 * s:
                # Sleek athletic V-tapered crimson front chest panel (matches abdomen at t=0!)
                lim = (0.076 + 0.068 * max(0.0, min(1.0, t / 0.74))) * s
                is_red = abs(rx) < lim
            else:
                # Solid deep cobalt-blue back so the raised crimson 3D back spider pops!
                is_red = False
        elif bname == "abdomen":
            # Crisp crimson waist belt wrapping smoothly around front, sides & back
            belt_h = 0.24 if fy >= -0.015 * s else 0.20
            if t < belt_h:
                is_red = True
            elif fy >= -0.015 * s:
                # Continuous front crimson panel matching chest (0.076) down to belt (0.060)
                frac = max(0.0, min(1.0, (t - belt_h) / (1.0 - belt_h)))
                lim = (0.060 + 0.016 * frac) * s
                is_red = abs(rx) < lim
            else:
                is_red = False
        elif bname == "pelvis":
            # Crisp crimson front V-belt tip dipping cleanly onto front pelvis center
            v_tip = 0.84 - 0.56 * max(0.0, 1.0 - abs(rx) / (0.076 * s))
            is_red = (fy > 0.014 * s) and (t > v_tip)
        elif bname in ("uarm_L", "uarm_R"):
            side_sign = -1.0 if bname.endswith("_L") else 1.0
            outer_rx = side_sign * rx
            if t < 0.22 and outer_rx > -0.020 * s:
                is_red = True
            else:
                stripe_w = (0.030 + 0.008 * (1.0 - max(0.0, min(1.0, t)))) * s
                is_red = (outer_rx > 0.006 * s) and (abs(fy) < stripe_w)
        elif bname in ("farm_L", "farm_R"):
            side_sign = -1.0 if bname.endswith("_L") else 1.0
            outer_rx = side_sign * rx
            # Seamless sleeve stripe transitioning into crisp crimson forearm gloves!
            cuff_t = 0.26 - 0.05 * max(0.0, outer_rx / (0.042 * s))
            if t >= cuff_t:
                is_red = True
            elif outer_rx > 0.006 * s and abs(fy) < 0.028 * s:
                is_red = True
        elif bname in ("thigh_L", "thigh_R"):
            is_red = False
        elif bname in ("shin_L", "shin_R"):
            # Iconic mid-calf crimson boots with crisp athletic front V-peak!
            boot_t = 0.34 - 0.08 * max(0.0, fy / (0.048 * s))
            is_red = t >= boot_t

        return c_red if is_red else c_blue

    paint_statue_vertex_colors(statue, paint_spiderman, cavity_strength=0.34)

    # 3. Expressive curved 3D white eye lenses + thick black rims + razor-sharp 3D chest & back spiders
    eye_rims, eye_lenses = _build_spiderman_eyes(statue, head_b, s, mat_black, mat_white_lens)
    chest_spider = _build_spiderman_emblem("SM_ChestSpider", statue, chest_b, s, mat_black, is_back=False)
    back_spider = _build_spiderman_emblem("SM_BackSpider", statue, chest_b, s, mat_back_spider, is_back=True)

    # 4. Sleek bright-silver mechanical web-shooter wrist collars & nozzles on both wrists
    shooter_parts = []
    nozzle_tip_R = None
    shoot_dir_R = None
    for side in ("L", "R"):
        fa = skel.b(f"farm_{side}")
        ha = skel.b(f"hand_{side}")
        # Fitted concentric wrist collar cleanly clearing the sculpted wrist
        shooter_parts.append(add_fitted_bone_collar(
            f"_tmp_cuff_{side}", fa, 0.85, 0.95,
            0.032 * b * s, 0.031 * b * s,
            mat_silver, segs=16, thickness=0.0045 * s,
        ))
        barrel_dir = (ha.basis @ Vector((0.0, -0.78, -0.62))).normalized()
        nozzle_base = fa.point(0.92, 0.0, 0.032 * s)
        nozzle_rot = _basis_from_z(barrel_dir)
        shooter_parts.append(add_faceted_box(
            f"_tmp_noz_box_{side}",
            nozzle_base,
            (0.020 * s, 0.013 * s, 0.028 * s),
            nozzle_rot, mat_silver, bevel=0.002, smooth=False,
        ))
        shooter_parts.append(add_faceted_cylinder(
            f"_tmp_noz_tip_{side}",
            nozzle_base + barrel_dir * (0.017 * s),
            0.0064 * s, 0.0048 * s, 0.016 * s,
            nozzle_rot, mat_silver, segs=10, bevel=0.001, smooth=True,
        ))
        if side == "R":
            palm_out = (ha.basis @ Vector((0.0, -1.0, 0.0))).normalized()
            nozzle_tip_R = nozzle_base + barrel_dir * (0.025 * s) + palm_out * (0.005 * s)
            shoot_dir_R = (
                palm_out * 0.52
                + Vector((0.18, -0.96, 0.16)).normalized() * 0.48
            ).normalized()

    web_shooters = _join_meshes("SM_WebShooters", shooter_parts, mat_silver)

    # 5. Taut sculpted translucent white web-line & radial spider-web flare
    web_blast = _build_spiderman_web_blast(nozzle_tip_R, shoot_dir_R, mat_web)

    # 6. Cracked NYC brick & concrete rooftop corner ledge matched precisely to statue feet/hand
    rooftop_objs = _build_spiderman_rooftop_base(statue, skel, s)

    all_objs = [
        statue,
        eye_rims,
        eye_lenses,
        chest_spider,
        back_spider,
        web_shooters,
        web_blast,
    ] + rooftop_objs

    bpy.context.view_layer.update()
    ground_scene_objects(all_objs, target_min_z=0.0)
    export_hero_dual("hero_spiderman", all_objs, models_dir, mobile_dir, mobile_target_tris=2050)


# ---------------------------------------------------------------------------
# HERO 2: IRON MAN (Sleek Mark VII Hard-Surface Armor + Vibrant Red & Gold)
# ---------------------------------------------------------------------------

def _build_ironman_overlays(statue_obj, skel, s, b, mats):
    """
    Layer sleek, tightly-fitted, contoured Mark VII hard-surface armor shells over
    the smooth athletic armor body (ZERO floating spiky bricks, ZERO clipping!):
      - Cohesive curved gold Mark VII faceplate (with brow V-notch & angular jaw) + cyan eyes
      - Contoured crimson pectoral chestplate + gold collarbone yokes + glowing circular Arc Reactor
      - Contoured dorsal spine carapace + subtle aerodynamic Mark VII back flight flaps
      - Articulated armored abdomen & hip-belt sleeves (conformal BVH-cleared shells)
      - Double-curved rounded Mark VII shoulder pauldrons with flush gold trim bands
      - Radiant gold bicep armor sleeves + tapered crimson forearm repulsor gauntlets + gold cuffs
      - Gold thigh armor plates + curved crimson knee guards + sleek crimson calf greaves
      - Palm repulsor emitters + blazing right-hand repulsor blast + twin boot thruster nozzles
    """
    crimson_parts = []
    gold_parts = []
    gunmetal_parts = []
    silver_parts = []
    cyan_parts = []
    flare_parts = []

    mat_red = mats["red"]
    mat_gold = mats["gold"]
    mat_gun = mats["gun"]
    mat_silver = mats["silver"]
    mat_cyan = mats["cyan"]
    mat_flare = mats["flare"]

    head = skel.b("head")
    chest = skel.b("chest")
    abd = skel.b("abdomen")
    pelv = skel.b("pelvis")
    neck = skel.b("neck")

    # --- A. COHESIVE MARK VII HELMET FACEPLATE, GLOWING CYAN EYES & EAR DISCS ---
    def _head_front_ray(rx_u, tv):
        ro = head.point(tv, rx_u * 1.35 * s, 0.165 * s)
        tgt = head.point(tv, 0.0, -0.010 * s)
        return ro, (tgt - ro).normalized()

    # Iconic Mark VII sculpted gold faceplate (16 smooth contour points with forehead V-notch!)
    faceplate_uv = [
        (0.000, 0.605),  # iconic central forehead V-notch dip
        (0.016, 0.680),  # right forehead crest rise
        (0.036, 0.710),  # upper-outer forehead temple peak
        (0.050, 0.640),  # outer temple corner
        (0.053, 0.520),  # outer brow/cheek facet
        (0.050, 0.390),  # upper cheekbone curve
        (0.044, 0.270),  # tapered outer jawline
        (0.030, 0.160),  # angular lower jaw
        (0.014, 0.095),  # sculpted chin side
        (0.000, 0.082),  # chin center
        (-0.014, 0.095),
        (-0.030, 0.160),
        (-0.044, 0.270),
        (-0.050, 0.390),
        (-0.053, 0.520),
        (-0.050, 0.640),
        (-0.036, 0.710),
        (-0.016, 0.680),
    ]
    bm_fp = bmesh.new()
    _bm_add_projected_shell(
        bm_fp, statue_obj, faceplate_uv, _head_front_ray,
        base_gap=-0.0015 * s, thickness=0.0068 * s, dome=0.0032 * s,
        inner_scale=0.78, chamfer_frac=0.52, smooth=True,
    )
    # Sculpted lower jaw/chin armor reinforcement hugging cleanly over chin
    chin_uv = [
        (0.000, 0.210),
        (0.024, 0.200),
        (0.028, 0.140),
        (0.015, 0.092),
        (0.000, 0.082),
        (-0.015, 0.092),
        (-0.028, 0.140),
        (-0.024, 0.200),
    ]
    _bm_add_projected_shell(
        bm_fp, statue_obj, chin_uv, _head_front_ray,
        base_gap=0.0030 * s, thickness=0.0046 * s, dome=0.0018 * s,
        inner_scale=0.68, chamfer_frac=0.45, smooth=True,
    )
    bmesh.ops.recalc_face_normals(bm_fp, faces=bm_fp.faces)
    m_fp = bpy.data.meshes.new("_im_faceplate")
    bm_fp.to_mesh(m_fp)
    bm_fp.free()
    o_fp = bpy.data.objects.new("_im_faceplate", m_fp)
    link_obj(o_fp)
    o_fp.data.materials.append(mat_gold)
    set_smooth(o_fp)
    gold_parts.append(o_fp)

    # Recessed titanium eye bezels, blazing glowing cyan eye slits & mouth slit
    for sign in (-1.0, 1.0):
        ro_e, rd_e = _head_front_ray(sign * 0.025, 0.485)
        sock_p, sock_n = _project_to_statue(statue_obj, ro_e, rd_e, normal_offset=0.0072 * s)
        # Negative roll on +X / positive roll on -X lifts outer corners into fierce Mark VII eyes!
        eye_rot = head.basis @ rot_deg(-4, -sign * 9, sign * 16)
        gunmetal_parts.append(add_faceted_box(
            f"_im_eyesock_{sign}",
            sock_p,
            (0.029 * s, 0.008 * s, 0.012 * s),
            eye_rot, mat_gun, bevel=0.0012, smooth=False,
        ))
        cyan_parts.append(add_faceted_box(
            f"_im_eyeslit_{sign}",
            sock_p + sock_n * (0.0032 * s),
            (0.024 * s, 0.006 * s, 0.0072 * s),
            eye_rot, mat_cyan, bevel=0.0008, smooth=False,
        ))
        # Sleek chamfered gold ear-actuator discs flush on helmet temples
        ear_dir = (head.basis @ Vector((sign, 0.0, 0.0))).normalized()
        ear_ro = head.point(0.45, sign * 0.12 * s, -0.004 * s)
        ear_p, ear_n = _project_to_statue(statue_obj, ear_ro, -ear_dir, normal_offset=0.004 * s)
        ear_rot = _basis_from_z(ear_n)
        gold_parts.append(add_faceted_cylinder(
            f"_im_ear_{sign}",
            ear_p, 0.019 * s, 0.015 * s, 0.011 * s,
            ear_rot, mat_gold, segs=14, bevel=0.002, smooth=True,
        ))
        silver_parts.append(add_faceted_cylinder(
            f"_im_earpin_{sign}",
            ear_p + ear_n * (0.005 * s), 0.008 * s, 0.007 * s, 0.004 * s,
            ear_rot, mat_silver, segs=12, bevel=0.001, smooth=True,
        ))

    ro_m, rd_m = _head_front_ray(0.0, 0.225)
    mouth_p, mouth_n = _project_to_statue(statue_obj, ro_m, rd_m, normal_offset=0.0075 * s)
    gunmetal_parts.append(add_faceted_box(
        "_im_mouthvent",
        mouth_p,
        (0.036 * s, 0.007 * s, 0.0060 * s),
        head.basis @ rot_deg(8, 0, 0),
        mat_gun, bevel=0.0008, smooth=False,
    ))

    # Sleek crimson helmet crown ridge hugging top skull curvature cleanly
    def _head_top_ray(rx_u, fy_v):
        ro = head.point(1.18, rx_u * s, fy_v * s)
        tgt = head.point(0.55, 0.0, -0.005 * s)
        return ro, (tgt - ro).normalized()

    crown_uv = [
        (0.000, 0.050),
        (0.014, 0.038),
        (0.016, -0.010),
        (0.013, -0.056),
        (0.000, -0.068),
        (-0.013, -0.056),
        (-0.016, -0.010),
        (-0.014, 0.038),
    ]
    bm_cr = bmesh.new()
    _bm_add_projected_shell(
        bm_cr, statue_obj, crown_uv, _head_top_ray,
        base_gap=-0.0015 * s, thickness=0.0085 * s, dome=0.0025 * s,
        inner_scale=0.62, chamfer_frac=0.50, smooth=True,
    )
    m_cr = bpy.data.meshes.new("_im_crown")
    bm_cr.to_mesh(m_cr)
    bm_cr.free()
    o_cr = bpy.data.objects.new("_im_crown", m_cr)
    link_obj(o_cr)
    o_cr.data.materials.append(mat_red)
    set_smooth(o_cr)
    crimson_parts.append(o_cr)

    # Gold neck collar bezel cleanly framing the titanium mechanical neck seal
    gold_parts.append(add_fitted_bone_collar(
        "_im_neck_collar", neck, 0.04, 0.24,
        0.061 * b * s, 0.057 * b * s,
        mat_gold, segs=18, rx_ratio=1.06, thickness=0.0075 * s,
    ))

    # --- B. CONTOURED MARK VII CHESTPLATE CARAPACE, COLLAR YOKES & ARC REACTOR ---
    def _chest_front_ray(rx_u, tv):
        ro = chest.point(tv, rx_u * 1.18 * b * s, 0.24 * s)
        tgt = chest.point(tv, rx_u * 0.22 * b * s, -0.015 * s)
        return ro, (tgt - ro).normalized()

    # Cohesive sculpted crimson Mark VII breastplate wrapping across both pecs
    chestplate_uv = [
        (0.000, 0.85),
        (0.052, 0.86),
        (0.118, 0.84),
        (0.156, 0.74),
        (0.148, 0.52),
        (0.120, 0.34),
        (0.078, 0.26),
        (0.000, 0.22),
        (-0.078, 0.26),
        (-0.120, 0.34),
        (-0.148, 0.52),
        (-0.156, 0.74),
        (-0.118, 0.84),
        (-0.052, 0.86),
    ]
    bm_ch = bmesh.new()
    _bm_add_projected_shell(
        bm_ch, statue_obj, chestplate_uv, _chest_front_ray,
        base_gap=0.0015 * s, thickness=0.0115 * s, dome=0.0040 * s,
        inner_scale=0.76, chamfer_frac=0.48, smooth=True,
    )
    m_ch = bpy.data.meshes.new("_im_chestplate")
    bm_ch.to_mesh(m_ch)
    bm_ch.free()
    o_ch = bpy.data.objects.new("_im_chestplate", m_ch)
    link_obj(o_ch)
    o_ch.data.materials.append(mat_red)
    set_smooth(o_ch)
    crimson_parts.append(o_ch)

    # Radiant gold collarbone/trapezius armor yokes + subtle lower-chest gold side accents
    bm_col = bmesh.new()
    for sign in (-1.0, 1.0):
        col_uv = [
            (sign * 0.042, 0.94),
            (sign * 0.132, 0.92),
            (sign * 0.154, 0.84),
            (sign * 0.130, 0.79),
            (sign * 0.048, 0.82),
            (sign * 0.032, 0.88),
        ]
        if sign < 0:
            col_uv.reverse()
        _bm_add_projected_shell(
            bm_col, statue_obj, col_uv, _chest_front_ray,
            base_gap=0.0080 * s, thickness=0.0090 * s, dome=0.0024 * s,
            inner_scale=0.66, chamfer_frac=0.50, smooth=True,
        )
        # Sleek gold rib/oblique trim plates framing lower chest
        rib_uv = [
            (sign * 0.072, 0.34),
            (sign * 0.128, 0.40),
            (sign * 0.132, 0.24),
            (sign * 0.106, 0.14),
            (sign * 0.068, 0.20),
        ]
        if sign < 0:
            rib_uv.reverse()
        _bm_add_projected_shell(
            bm_col, statue_obj, rib_uv, _chest_front_ray,
            base_gap=0.0085 * s, thickness=0.0075 * s, dome=0.0020 * s,
            inner_scale=0.66, chamfer_frac=0.48, smooth=True,
        )
    m_col = bpy.data.meshes.new("_im_collar_yokes")
    bm_col.to_mesh(m_col)
    bm_col.free()
    o_col = bpy.data.objects.new("_im_collar_yokes", m_col)
    link_obj(o_col)
    o_col.data.materials.append(mat_gold)
    set_smooth(o_col)
    gold_parts.append(o_col)

    # Iconic glowing circular Mark VII ARC REACTOR centered cleanly on chestplate!
    ro_arc, rd_arc = _chest_front_ray(0.0, 0.62)
    arc_pos, arc_norm = _project_to_statue(statue_obj, ro_arc, rd_arc, normal_offset=0.0155 * s)
    arc_rot = _basis_from_z(arc_norm, chest.basis @ Vector((0.0, 0.0, 1.0)))

    # Bright silver chamfered outer Mark VII reactor housing bezel
    silver_parts.append(add_faceted_cylinder(
        "_im_arc_bezel",
        arc_pos, 0.046 * s, 0.041 * s, 0.014 * s,
        arc_rot, mat_silver, segs=18, bevel=0.0022, smooth=True,
    ))
    # Brushed titanium inner turbine frame ring
    gunmetal_parts.append(add_faceted_cylinder(
        "_im_arc_ring",
        arc_pos + arc_norm * (0.0040 * s), 0.036 * s, 0.034 * s, 0.011 * s,
        arc_rot, mat_gun, segs=18, bevel=0.0014, smooth=True,
    ))
    # Blazing glowing cyan Arc Reactor circular plasma core!
    cyan_parts.append(add_faceted_cylinder(
        "_im_arc_core",
        arc_pos + arc_norm * (0.0072 * s), 0.030 * s, 0.028 * s, 0.008 * s,
        arc_rot, mat_cyan, segs=18, bevel=0.0012, smooth=True,
    ))
    # Sleek center silver hub ring for crisp Mark VII reactor read
    silver_parts.append(add_faceted_cylinder(
        "_im_arc_hub",
        arc_pos + arc_norm * (0.0102 * s), 0.011 * s, 0.009 * s, 0.004 * s,
        arc_rot, mat_silver, segs=12, bevel=0.0008, smooth=True,
    ))

    # --- C. SLEEK MARK VII DORSAL BACK-PACK CARAPACE & FLIGHT STABILIZER FLAPS ---
    def _chest_back_ray(rx_u, tv):
        ro = chest.point(tv, rx_u * 1.15 * b * s, -0.24 * s)
        tgt = chest.point(tv, rx_u * 0.25 * b * s, 0.015 * s)
        return ro, (tgt - ro).normalized()

    # Smooth contoured crimson dorsal backplate hugging upper/mid back
    backplate_uv = [
        (0.000, 0.88),
        (0.088, 0.85),
        (0.134, 0.72),
        (0.122, 0.46),
        (0.086, 0.26),
        (0.000, 0.18),
        (-0.086, 0.26),
        (-0.122, 0.46),
        (-0.134, 0.72),
        (-0.088, 0.85),
    ]
    bm_bk = bmesh.new()
    _bm_add_projected_shell(
        bm_bk, statue_obj, backplate_uv, _chest_back_ray,
        base_gap=0.0018 * s, thickness=0.0110 * s, dome=0.0042 * s,
        inner_scale=0.72, chamfer_frac=0.46, smooth=True,
    )
    m_bk = bpy.data.meshes.new("_im_backplate")
    bm_bk.to_mesh(m_bk)
    bm_bk.free()
    o_bk = bpy.data.objects.new("_im_backplate", m_bk)
    link_obj(o_bk)
    o_bk.data.materials.append(mat_red)
    set_smooth(o_bk)
    crimson_parts.append(o_bk)

    # Articulated radiant gold vertebral spine armor segments along dorsal center
    bm_sp = bmesh.new()
    for t_seg in (0.76, 0.58, 0.40):
        seg_uv = [
            (0.000, t_seg + 0.072),
            (0.028, t_seg + 0.052),
            (0.024, t_seg - 0.052),
            (0.000, t_seg - 0.068),
            (-0.024, t_seg - 0.052),
            (-0.028, t_seg + 0.052),
        ]
        _bm_add_projected_shell(
            bm_sp, statue_obj, seg_uv, _chest_back_ray,
            base_gap=0.0130 * s, thickness=0.0075 * s, dome=0.0026 * s,
            inner_scale=0.60, chamfer_frac=0.48, smooth=True,
        )
    m_sp = bpy.data.meshes.new("_im_spine_gold")
    bm_sp.to_mesh(m_sp)
    bm_sp.free()
    o_sp = bpy.data.objects.new("_im_spine_gold", m_sp)
    link_obj(o_sp)
    o_sp.data.materials.append(mat_gold)
    set_smooth(o_sp)
    gold_parts.append(o_sp)

    # Twin sleek, low-profile aerodynamic back-pack flight stabilizer flaps (angled gently ~11 deg,
    # anchored flush onto the backplate hinge so zero spiky jutting wings or floating gaps!)
    for sign in (-1.0, 1.0):
        ro_fl, rd_fl = _chest_back_ray(sign * 0.078, 0.64)
        fl_p, fl_n = _project_to_statue(statue_obj, ro_fl, rd_fl, normal_offset=0.0185 * s)
        fl_rot = chest.basis @ rot_deg(-11, sign * 8, -sign * 13)
        crimson_parts.append(add_faceted_box(
            f"_im_backflap_{sign}",
            fl_p,
            (0.064 * b * s, 0.012 * s, 0.112 * s),
            fl_rot, mat_red, bevel=0.0032, smooth=False,
        ))
        # Brushed silver/titanium micro-thruster vent recessed neatly under flap
        silver_parts.append(add_faceted_box(
            f"_im_flap_vent_{sign}",
            fl_p - fl_n * (0.0065 * s),
            (0.044 * b * s, 0.009 * s, 0.084 * s),
            fl_rot, mat_silver, bevel=0.0018, smooth=False,
        ))

    # --- D. ARTICULATED ABDOMEN & ARMORED HIP-BELT SLEEVES ---
    # Two sleek articulated conformal torso armor bands eliminate any skinny waist silhouette!
    crimson_parts.append(_add_conformal_limb_armor(
        "_im_ab_upper", abd, 0.52, 0.95,
        0.106 * b * s, 0.114 * b * s,
        mat_red, statue_obj, segs=20, steps=5, rx_ratio=1.18,
        front_ridge=0.005 * s, min_gap=0.0045 * s, thickness=0.0088 * s,
    ))
    crimson_parts.append(_add_conformal_limb_armor(
        "_im_ab_lower", abd, 0.08, 0.49,
        0.112 * b * s, 0.106 * b * s,
        mat_red, statue_obj, segs=20, steps=5, rx_ratio=1.18,
        front_ridge=0.005 * s, min_gap=0.0045 * s, thickness=0.0085 * s,
    ))
    crimson_parts.append(_add_conformal_limb_armor(
        "_im_hip_belt", pelv, 0.34, 0.94,
        0.118 * b * s, 0.114 * b * s,
        mat_red, statue_obj, segs=20, steps=5, rx_ratio=1.20,
        front_ridge=0.008 * s, min_gap=0.0048 * s, thickness=0.0092 * s,
    ))
    # Radiant gold side hip-plate accents hugging both flanks of the armored belt
    def _pelv_side_ray(side_sg, fy_u, tv):
        ro = pelv.point(tv, side_sg * 0.24 * b * s, fy_u * s)
        tgt = pelv.point(tv, 0.0, 0.0)
        return ro, (tgt - ro).normalized()

    bm_hp = bmesh.new()
    for sign in (-1.0, 1.0):
        hp_uv = [
            (0.036, 0.84),
            (0.044, 0.56),
            (0.028, 0.32),
            (-0.028, 0.32),
            (-0.044, 0.56),
            (-0.036, 0.84),
        ]
        _bm_add_projected_shell(
            bm_hp, statue_obj, hp_uv,
            lambda fy_u, tv, sg=sign: _pelv_side_ray(sg, fy_u, tv),
            base_gap=0.0110 * s, thickness=0.0068 * s, dome=0.0022 * s,
            inner_scale=0.64, chamfer_frac=0.48, smooth=True,
        )
    m_hp = bpy.data.meshes.new("_im_hip_gold")
    bm_hp.to_mesh(m_hp)
    bm_hp.free()
    o_hp = bpy.data.objects.new("_im_hip_gold", m_hp)
    link_obj(o_hp)
    o_hp.data.materials.append(mat_gold)
    set_smooth(o_hp)
    gold_parts.append(o_hp)

    # --- E. ROUNDED MARK VII PAULDRONS, GOLD BICEPS, FOREARM GAUNTLETS & LEG ARMOR ---
    for side, sign in [("L", -1.0), ("R", 1.0)]:
        ua = skel.b(f"uarm_{side}")
        fa = skel.b(f"farm_{side}")
        th = skel.b(f"thigh_{side}")
        sh = skel.b(f"shin_{side}")

        # 1. Double-curved rounded Mark VII crimson shoulder pauldron + flush gold trim band
        p_main, p_trim = _add_sculpted_pauldron(
            f"_im_pauldron_{side}", ua, sign, s, b, mat_red, mat_gold, statue_obj,
        )
        crimson_parts.append(p_main)
        gold_parts.append(p_trim)

        # 2. Radiant gold sculpted bicep/tricep armor sleeve (BVH-cleared conformal shell)
        gold_parts.append(_add_conformal_limb_armor(
            f"_im_bicep_{side}", ua, 0.30, 0.80,
            0.052 * b * s, 0.044 * b * s,
            mat_gold, statue_obj, segs=18, steps=6, rx_ratio=1.02,
            front_ridge=0.004 * s, min_gap=0.0052 * s, thickness=0.0092 * s,
        ))

        # 3. Tapered crimson forearm repulsor gauntlet + bright gold wrist cuff collar!
        crimson_parts.append(_add_conformal_limb_armor(
            f"_im_gauntlet_{side}", fa, 0.14, 0.80,
            0.049 * b * s, 0.036 * b * s,
            mat_red, statue_obj, segs=18, steps=6, rx_ratio=1.04,
            front_ridge=0.0055 * s, min_gap=0.0052 * s, thickness=0.0095 * s,
        ))
        gold_parts.append(add_fitted_bone_collar(
            f"_im_wrist_cuff_{side}", fa, 0.81, 0.94,
            0.039 * b * s, 0.036 * b * s,
            mat_gold, segs=16, thickness=0.0072 * s,
        ))

        # 4. Radiant gold armored thigh plate sleeve + sleek projected crimson outer trim!
        gold_parts.append(_add_conformal_limb_armor(
            f"_im_thigh_{side}", th, 0.15, 0.80,
            0.068 * b * s, 0.052 * b * s,
            mat_gold, statue_obj, segs=20, steps=6, rx_ratio=1.02,
            front_ridge=0.006 * s, min_gap=0.0055 * s, thickness=0.0102 * s,
        ))
        bm_tt = bmesh.new()
        tt_uv = [
            (0.024, 0.24),
            (0.028, 0.48),
            (0.020, 0.72),
            (-0.020, 0.72),
            (-0.028, 0.48),
            (-0.024, 0.24),
        ]
        _bm_add_projected_shell(
            bm_tt, statue_obj, tt_uv,
            lambda fy_u, tv, t_b=th, sg=sign: (
                t_b.point(tv, sg * 0.18 * b * s, fy_u * s),
                (t_b.point(tv, 0.0, 0.0) - t_b.point(tv, sg * 0.18 * b * s, fy_u * s)).normalized(),
            ),
            base_gap=0.0125 * s, thickness=0.0056 * s, dome=0.0018 * s,
            inner_scale=0.62, chamfer_frac=0.48, smooth=True,
        )
        m_tt = bpy.data.meshes.new(f"_im_thigh_trim_{side}")
        bm_tt.to_mesh(m_tt)
        bm_tt.free()
        o_tt = bpy.data.objects.new(f"_im_thigh_trim_{side}", m_tt)
        link_obj(o_tt)
        o_tt.data.materials.append(mat_red)
        set_smooth(o_tt)
        crimson_parts.append(o_tt)

        # 5. Curved contoured crimson knee-guard shield hugging patella cleanly
        bm_kn = bmesh.new()
        kn_uv = [
            (0.000, -0.02),
            (0.028, 0.02),
            (0.032, 0.10),
            (0.024, 0.17),
            (0.000, 0.20),
            (-0.024, 0.17),
            (-0.032, 0.10),
            (-0.028, 0.02),
        ]
        _bm_add_projected_shell(
            bm_kn, statue_obj, kn_uv,
            lambda rx_u, tv, s_b=sh: (
                s_b.point(tv, rx_u * 1.15 * b * s, 0.15 * s),
                (s_b.point(tv, rx_u * 0.25 * b * s, -0.02 * s) - s_b.point(tv, rx_u * 1.15 * b * s, 0.15 * s)).normalized(),
            ),
            base_gap=0.0045 * s, thickness=0.0095 * s, dome=0.0032 * s,
            inner_scale=0.64, chamfer_frac=0.46, smooth=True,
        )
        m_kn = bpy.data.meshes.new(f"_im_knee_{side}")
        bm_kn.to_mesh(m_kn)
        bm_kn.free()
        o_kn = bpy.data.objects.new(f"_im_knee_{side}", m_kn)
        link_obj(o_kn)
        o_kn.data.materials.append(mat_red)
        set_smooth(o_kn)
        crimson_parts.append(o_kn)

        # 6. Sleek tapered crimson calf greave + radiant gold upper-shin & ankle trim collars!
        crimson_parts.append(_add_conformal_limb_armor(
            f"_im_greave_{side}", sh, 0.21, 0.86,
            0.053 * b * s, 0.039 * b * s,
            mat_red, statue_obj, segs=20, steps=7, rx_ratio=0.98,
            front_ridge=0.0085 * s, min_gap=0.0055 * s, thickness=0.0102 * s,
        ))
        gold_parts.append(_add_conformal_limb_armor(
            f"_im_shin_top_{side}", sh, 0.12, 0.20,
            0.052 * b * s, 0.053 * b * s,
            mat_gold, statue_obj, segs=18, steps=4, rx_ratio=1.00,
            front_ridge=0.004 * s, min_gap=0.0052 * s, thickness=0.0075 * s,
        ))
        gold_parts.append(_add_conformal_limb_armor(
            f"_im_ankle_cuff_{side}", sh, 0.87, 0.96,
            0.040 * b * s, 0.039 * b * s,
            mat_gold, statue_obj, segs=16, steps=4, rx_ratio=1.02,
            front_ridge=0.003 * s, min_gap=0.0052 * s, thickness=0.0075 * s,
        ))

    # --- F. PALM REPULSOR EMITTERS + RIGHT BLAST FLARE + LEFT STABILIZER THRUSTER ---
    for side in ("L", "R"):
        ha = skel.b(f"hand_{side}")
        palm_n = (ha.basis @ Vector((0.0, -1.0, 0.0))).normalized()
        palm_ro = ha.point(0.38, 0.0, 0.095 * s)
        palm_p, _ = _project_to_statue(statue_obj, palm_ro, -palm_n, normal_offset=0.0035 * s)
        p_rot = _basis_from_z(palm_n)

        silver_parts.append(add_faceted_cylinder(
            f"_im_palm_ring_{side}",
            palm_p, 0.021 * s, 0.018 * s, 0.008 * s,
            p_rot, mat_silver, segs=12, bevel=0.0015, smooth=True,
        ))
        cyan_parts.append(add_faceted_cylinder(
            f"_im_palm_core_{side}",
            palm_p + palm_n * (0.005 * s), 0.014 * s, 0.012 * s, 0.007 * s,
            p_rot, mat_cyan, segs=12, bevel=0.001, smooth=True,
        ))

        if side == "R":
            # HEROIC RIGHT-HAND PALM REPULSOR BLAST FLARE!
            cyan_parts.append(add_faceted_cylinder(
                "_im_rep_hotcore",
                palm_p + palm_n * (0.028 * s), 0.016 * s, 0.027 * s, 0.044 * s,
                p_rot, mat_cyan, segs=12, bevel=0.004, smooth=True,
            ))
            flare_parts.append(add_tapered_curve_mesh(
                "_im_rep_cone",
                [
                    palm_p + palm_n * 0.008,
                    palm_p + palm_n * 0.065,
                    palm_p + palm_n * 0.145,
                    palm_p + palm_n * 0.225,
                ],
                [0.018, 0.045, 0.070, 0.015],
                mat_flare, segs=12, cap_ends=True,
            ))
            ring_c = palm_p + palm_n * 0.068
            r_x = p_rot @ Vector((1.0, 0.0, 0.0))
            r_y = p_rot @ Vector((0.0, 1.0, 0.0))
            shock_pts = [
                ring_c + (r_x * math.cos(2.0 * math.pi * k / 14) + r_y * math.sin(2.0 * math.pi * k / 14)) * 0.066
                for k in range(15)
            ]
            flare_parts.append(add_tapered_curve_mesh(
                "_im_rep_shock", shock_pts, 0.0065, mat_flare, segs=6, cap_ends=False,
            ))
            for k in range(3):
                ang = 2.0 * math.pi * k / 3.0 + 0.4
                rad_v = r_x * math.cos(ang) + r_y * math.sin(ang)
                flare_parts.append(add_tapered_curve_mesh(
                    f"_im_rep_lance_{k}",
                    [
                        palm_p + palm_n * 0.030 + rad_v * 0.018,
                        palm_p + palm_n * 0.130 + rad_v * 0.054,
                        palm_p + palm_n * 0.232 + rad_v * 0.086,
                    ],
                    [0.0062, 0.0045, 0.0018],
                    mat_flare, segs=5, cap_ends=True,
                ))
        else:
            flare_parts.append(add_tapered_curve_mesh(
                "_im_stab_jet",
                [
                    palm_p + palm_n * 0.006,
                    palm_p + palm_n * 0.052,
                    palm_p + palm_n * 0.115,
                    palm_p + palm_n * 0.162,
                ],
                [0.014, 0.027, 0.020, 0.004],
                mat_flare, segs=10, cap_ends=True,
            ))

    # --- G. TWIN BOOT JET THRUSTER NOZZLES + HOT INNER PLASMA CORES ---
    boot_anchors = {}
    for side in ("L", "R"):
        ft = skel.b(f"foot_{side}")
        sole_dir = (ft.basis @ Vector((0.0, 0.0, -1.0))).normalized()
        sole_ro = ft.point(0.42, 0.0, 0.0) + sole_dir * (0.11 * s)
        nozzle_p, _ = _project_to_statue(statue_obj, sole_ro, -sole_dir, normal_offset=0.006 * s)
        n_rot = _basis_from_z(sole_dir)

        gunmetal_parts.append(add_faceted_cylinder(
            f"_im_boot_noz_{side}",
            nozzle_p, 0.033 * s, 0.026 * s, 0.018 * s,
            n_rot, mat_gun, segs=14, bevel=0.002, smooth=True,
        ))
        cyan_parts.append(add_tapered_curve_mesh(
            f"_im_boot_core_{side}",
            [
                nozzle_p + sole_dir * 0.005,
                nozzle_p + sole_dir * 0.068,
                nozzle_p + sole_dir * 0.140,
            ],
            [0.022 * s, 0.018 * s, 0.005 * s],
            mat_cyan, segs=10, cap_ends=True,
        ))
        boot_anchors[side] = (nozzle_p + sole_dir * (0.008 * s), sole_dir)

    objs = [
        _join_meshes("IM_CrimsonArmorPlates", crimson_parts, mat_red),
        _join_meshes("IM_GoldArmorPlates", gold_parts, mat_gold),
        _join_meshes("IM_TitaniumHardware", gunmetal_parts, mat_gun),
        _join_meshes("IM_SilverAccents", silver_parts, mat_silver),
        _join_meshes("IM_GlowingCyan", cyan_parts, mat_cyan, smooth=True),
        _join_meshes("IM_RepulsorFlare", flare_parts, mat_flare, smooth=True),
    ]
    return objs, boot_anchors


def _build_ironman_flight_stand(boot_anchors, mat_exhaust):
    """
    Build a sleek billowing translucent cyan-white & amber-core jet-exhaust flight plume
    connecting cleanly from BOTH boot thruster nozzles down into a swirling exhaust cloud
    anchored flat at the base!
    """
    pL, dirL = boot_anchors["L"]
    pR, dirR = boot_anchors["R"]

    base_z = min(pL.z, pR.z) - 0.34
    cx = (pL.x + pR.x) * 0.45
    cy = (pL.y + pR.y) * 0.50 + 0.09
    cloud_c = Vector((cx, cy, base_z + 0.056))

    # Left boot sweeping S-curve jet contrail exiting straight along sole_dir
    l_pts = _cubic_bezier(
        pL,
        pL + dirL * 0.15 + Vector((-0.03, 0.04, -0.04)),
        Vector((cx - 0.11, cy + 0.08, base_z + 0.15)),
        cloud_c + Vector((-0.05, 0.01, 0.01)),
        steps=16,
    )
    l_rads = [
        0.026 + 0.040 * (i / 16.0) ** 0.85 + 0.009 * math.sin(i * 1.1)
        for i in range(len(l_pts))
    ]

    # Right boot long dramatic banking S-curve jet contrail exiting straight along sole_dir
    r_pts = _cubic_bezier(
        pR,
        pR + dirR * 0.18 + Vector((0.05, 0.05, -0.06)),
        Vector((cx + 0.18, cy + 0.12, base_z + 0.16)),
        cloud_c + Vector((0.06, 0.02, 0.01)),
        steps=18,
    )
    r_rads = [
        0.026 + 0.044 * (i / 18.0) ** 0.85 + 0.010 * math.sin(i * 0.95 + 0.8)
        for i in range(len(r_pts))
    ]

    bm = bmesh.new()
    _bm_add_tube(bm, l_pts, l_rads, segs=12, cap_ends=True, smooth=True)
    _bm_add_tube(bm, r_pts, r_rads, segs=12, cap_ends=True, smooth=True)

    # Secondary swirling vapor ribbon spiraling gracefully around the right contrail
    spiral_pts = []
    spiral_rads = []
    for i, mp in enumerate(r_pts):
        t = i / float(len(r_pts) - 1)
        ang = t * math.pi * 3.4
        orb = 0.020 + 0.034 * t
        spiral_pts.append(mp + Vector((math.cos(ang) * orb, math.sin(ang) * orb * 0.75, 0.01 * math.sin(ang))))
        spiral_rads.append(0.011 + 0.018 * t)
    _bm_add_tube(bm, spiral_pts, spiral_rads, segs=7, cap_ends=True, smooth=True)

    # Swirling translucent exhaust billow cloud anchored cleanly flat at base_z
    billow_defs = [
        ((cx, cy, base_z + 0.068), (0.175, 0.165, 0.085), 1.3),
        ((cx - 0.15, cy - 0.02, base_z + 0.056), (0.140, 0.135, 0.072), 2.7),
        ((cx + 0.15, cy + 0.05, base_z + 0.062), (0.150, 0.140, 0.076), 4.1),
        ((cx - 0.05, cy - 0.13, base_z + 0.052), (0.145, 0.125, 0.066), 5.6),
        ((cx + 0.06, cy + 0.14, base_z + 0.058), (0.140, 0.135, 0.072), 7.2),
        ((cx - 0.20, cy + 0.09, base_z + 0.048), (0.115, 0.110, 0.058), 8.9),
        ((cx + 0.20, cy - 0.07, base_z + 0.046), (0.115, 0.110, 0.056), 10.4),
    ]
    for bc, br, seed in billow_defs:
        _bm_add_billow_lobe(bm, bc, br, seed=seed, flat_bottom_z=base_z, subdiv=2)

    for v in bm.verts:
        if v.co.z < base_z:
            v.co.z = base_z

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new("IM_FlightExhaust")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("IM_FlightExhaust", mesh)
    link_obj(obj)
    obj.data.materials.append(mat_exhaust)
    set_smooth(obj)

    c_hot_white = hex_to_srgb("#fff9e2")
    c_amber = hex_to_srgb("#ffb84d")
    c_cyan_mid = hex_to_srgb("#78ecff")
    c_smoke_base = hex_to_srgb("#dcf6ff")

    def paint_exhaust(wpos, wnorm):
        dL = (wpos - pL).length
        dR = (wpos - pR).length
        d_boot = min(dL, dR)
        if d_boot < 0.080:
            return lerp_rgb(c_hot_white, c_amber, d_boot / 0.080)
        elif d_boot < 0.205:
            t = (d_boot - 0.080) / 0.125
            return lerp_rgb(c_amber, c_cyan_mid, t)
        else:
            t_cloud = max(0.0, min(1.0, (base_z + 0.24 - wpos.z) / 0.24))
            swirl = 0.5 + 0.5 * math.sin(wpos.x * 16.0 + wpos.y * 14.0 - wpos.z * 18.0)
            return lerp_rgb(c_cyan_mid, c_smoke_base, 0.38 + 0.48 * t_cloud * swirl)

    paint_statue_vertex_colors(obj, paint_exhaust, cavity_strength=0.18)
    return obj


def build_hero_ironman(models_dir, mobile_dir):
    """
    Build & dual-export IRON MAN (Mark VII):
    Dynamic mid-flight banking pose in vibrant, gleaming hot-rod crimson (#dc2626) &
    radiant bright Mark VII gold (#f59e0b) hard-surface armor with calibrated Three.js PBR,
    glowing cyan Arc Reactor & eyes, right-palm repulsor blast, and twin boot thruster plumes!
    """
    clear_scene()

    s = 1.03
    b = 1.02
    pose = {
        "pelvis_offset": (0.0, 0.0, 0.28),
        "pelvis_rot": (14, -8, -12),
        "spine_rot": (6, 4, -6),
        "chest_rot": (-8, 5, 10),
        "neck_rot": (-4, 0, 2),
        "head_rot": (-8, 3, 10),
        # Asymmetric dynamic banking flight legs
        "hip_L": (-36, 10, 6),
        "knee_L": 56,
        "ankle_L": (32, 0, 0),
        "hip_R": (16, -8, -6),
        "knee_R": 16,
        "ankle_R": (42, 0, 0),
        # Asymmetric repulsor blast (R forward) & stabilizer thruster (L banked)
        "shoulder_L": (26, 22, 10),
        "elbow_L": 24,
        "wrist_L": (38, 0, 0),
        "shoulder_R": (-92, -20, -12),
        "elbow_R": 10,
        "elbow_twist_R": 176,
        "wrist_R": (82, 0, 0),
    }

    skel = HeroSkeleton(scale=s, bulk=b, pose=pose)

    # Calibrated radiant Mark VII PBR materials (gleams brightly red-and-gold in Three.js
    # under directional + hemisphere lights without ever crushing to dark/black!)
    mat_armor_statue = make_pbr_mat(
        "IM_ArmorStatue", color_hex="#dc2626",
        metallic=0.56, roughness=0.26, coat=0.55, coat_roughness=0.16,
        use_vertex_color=True, mobile_mat_type=1,
    )
    mat_red = make_pbr_mat(
        "IM_HotRodCrimson", color_hex="#dc2626",
        metallic=0.56, roughness=0.26, coat=0.55, coat_roughness=0.16,
        mobile_mat_type=1,
    )
    mat_gold = make_pbr_mat(
        "IM_MarkVIIGold", color_hex="#f59e0b",
        metallic=0.62, roughness=0.24, coat=0.50, coat_roughness=0.16,
        mobile_mat_type=1,
    )
    mat_gun = make_pbr_mat(
        "IM_TitaniumJoints", color_hex="#64748b",
        metallic=0.60, roughness=0.34, coat=0.28,
        mobile_mat_type=1,
    )
    mat_silver = make_pbr_mat(
        "IM_SilverBezel", color_hex="#cbd5e1",
        metallic=0.62, roughness=0.22, coat=0.45,
        mobile_mat_type=1,
    )
    mat_cyan = make_pbr_mat(
        "IM_ArcCyanGlow", color_hex="#94faff",
        metallic=0.04, roughness=0.10, coat=0.70,
        emission_hex="#4eeeff", emission_strength=6.5,
        mobile_mat_type=3,
    )
    mat_flare = make_pbr_mat(
        "IM_RepulsorFlareMat", color_hex="#82f5ff",
        metallic=0.0, roughness=0.12, coat=0.45,
        emission_hex="#4ae8ff", emission_strength=3.0,
        alpha=0.64, mobile_mat_type=4,
    )
    mat_exhaust = make_pbr_mat(
        "IM_ExhaustPlumeMat", color_hex="#b4f4ff",
        metallic=0.0, roughness=0.22, coat=0.38,
        emission_hex="#7ce8ff", emission_strength=1.10,
        alpha=0.72, use_vertex_color=True, mobile_mat_type=4,
    )

    # 1. Smoothly sculpted heroic athletic Mark VII base armor body
    statue = build_anatomical_statue(
        "IM_ArmorStatue",
        skel,
        cfg={
            "musculature": 1.0,
            "lean": 1.0,
            "voxel_size": 0.0060,
            "smooth_iters": 14,
            "decimate_ratio": 0.42,
            "hands": {"L": "open", "R": "open"},
        },
        mat=mat_armor_statue,
    )
    bpy.context.view_layer.update()

    # 2. Vibrant Mark VII Hot-Rod Crimson, Radiant Gold & Brushed Titanium Under-Suit Paint
    c_red = hex_to_srgb("#e02828")
    c_gold = hex_to_srgb("#fbbf24")
    c_gun = hex_to_srgb("#64748b")

    def paint_ironman(wpos, wnorm):
        bname, _, _ = skel.closest_bone(wpos)
        bone = skel.b(bname)
        t, rx, fy = bone.world_to_local(wpos)

        if bname == "head":
            brow_top = 0.72 - 0.12 * max(0.0, 1.0 - abs(rx) / (0.028 * s))
            if (fy > 0.022 * s) and (0.06 < t < brow_top) and (abs(rx) < 0.052 * s):
                return c_gold
            return c_red
        elif bname == "neck":
            return c_gold if t < 0.22 else c_gun
        elif bname == "chest":
            if t > 0.84 and abs(rx) < 0.145 * s and fy > -0.02 * s:
                return c_gold
            if abs(rx) > 0.132 * s and t < 0.60:
                return c_gun
            return c_red
        elif bname == "abdomen":
            if t < 0.12:
                return c_gun
            if abs(rx) > 0.072 * s:
                return c_gold if fy > -0.02 * s else c_gun
            return c_red
        elif bname == "pelvis":
            if abs(rx) > 0.092 * s and t < 0.52:
                return c_gun
            if 0.46 < t < 0.86 and 0.054 * s < abs(rx) < 0.106 * s:
                return c_gold
            return c_red
        elif bname in ("uarm_L", "uarm_R"):
            if t < 0.28:
                return c_red
            elif t < 0.82:
                return c_gold
            return c_gun
        elif bname in ("farm_L", "farm_R"):
            if t < 0.14:
                return c_gun
            if t > 0.80:
                return c_gold
            return c_red
        elif bname in ("hand_L", "hand_R"):
            if 0.44 < t < 0.74 and fy < 0.0:
                return c_gold
            return c_red
        elif bname in ("thigh_L", "thigh_R"):
            if t < 0.12 or t > 0.82:
                return c_gun
            return c_gold
        elif bname in ("shin_L", "shin_R"):
            if t < 0.13:
                return c_gun
            if t < 0.22 or t > 0.84:
                return c_gold
            return c_red
        elif bname in ("foot_L", "foot_R"):
            if fy < -0.02 * s and t < 0.22:
                return c_gun
            return c_red
        return c_red

    paint_statue_vertex_colors(statue, paint_ironman, cavity_strength=0.26)

    # 3. Sleek contoured Mark VII hard-surface armor shells, Arc Reactor, eyes & repulsor blast
    overlay_objs, boot_anchors = _build_ironman_overlays(
        statue, skel, s, b,
        {
            "red": mat_red,
            "gold": mat_gold,
            "gun": mat_gun,
            "silver": mat_silver,
            "cyan": mat_cyan,
            "flare": mat_flare,
        },
    )

    # 4. Sweeping billowing dual jet-exhaust thruster plume anchored cleanly from BOTH boots!
    flight_stand = _build_ironman_flight_stand(boot_anchors, mat_exhaust)

    all_objs = [statue] + overlay_objs + [flight_stand]

    bpy.context.view_layer.update()
    ground_scene_objects(all_objs, target_min_z=0.0)
    export_hero_dual("hero_ironman", all_objs, models_dir, mobile_dir, mobile_target_tris=2100)
