"""
HERO-TABLETOP — Tech & Agile Hero-Tabletop Sculptors (Blender 5.2.1)

Museum-grade WizKids Hero-Tabletop procedural miniature sculptors built on sculpt_core.py:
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
    add_sculpted_rock_mound,
    add_tapered_curve_mesh,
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
# Precision Surface Projection, Bezier & Mesh Batching Helpers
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


def _project_to_statue(statue_obj, ray_origin_w, ray_dir_w, normal_offset=0.004, max_dist=0.26):
    """
    Raycast onto the voxel-remeshed statue surface in world space, with clean
    closest_point_on_mesh fallback so emblems, lenses, and reactors conform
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


def _bm_add_extruded_surface_polygon(bm, statue_obj, ray_origins, ray_dirs, front_off, back_off, smooth=True):
    """
    Project a closed 2D silhouette loop onto statue_obj and build a solid
    conforming 3D relief shell with front cap, back cap, and clean side wall.
    Accepts either a single direction Vector or a per-vertex list of ray directions.
    """
    n = len(ray_origins)
    if n < 3:
        return
    dirs = ray_dirs if isinstance(ray_dirs, list) else [ray_dirs] * n
    front_pts = []
    back_pts = []
    for ro, rd in zip(ray_origins, dirs):
        p_surf, n_surf = _project_to_statue(statue_obj, ro, rd, normal_offset=0.0)
        front_pts.append(p_surf + n_surf * front_off)
        back_pts.append(p_surf - n_surf * back_off)

    # Compute center vertex projected onto statue for convex dome loft
    center_ro = sum((Vector(p) for p in ray_origins), Vector((0.0, 0.0, 0.0))) / float(n)
    center_rd = sum((Vector(d).normalized() for d in dirs), Vector((0.0, 0.0, 0.0)))
    center_rd = center_rd.normalized() if center_rd.length > 1e-6 else Vector(dirs[0]).normalized()
    c_surf, c_norm = _project_to_statue(statue_obj, center_ro, center_rd, normal_offset=0.0)
    v_fc = bm.verts.new(c_surf + c_norm * (front_off + 0.0022))
    v_bc = bm.verts.new(c_surf - c_norm * back_off)

    f_ring = [bm.verts.new(p) for p in front_pts]
    b_ring = [bm.verts.new(p) for p in back_pts]

    for i in range(n):
        ni = (i + 1) % n
        # Front fan
        f1 = bm.faces.new((v_fc, f_ring[i], f_ring[ni]))
        f1.smooth = smooth
        # Back fan
        f2 = bm.faces.new((v_bc, b_ring[ni], b_ring[i]))
        f2.smooth = False
        # Outer wall
        f3 = bm.faces.new((f_ring[i], b_ring[i], b_ring[ni], f_ring[ni]))
        f3.smooth = smooth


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


# ---------------------------------------------------------------------------
# HERO 1: SPIDER-MAN (Dynamic Asymmetric Hero-Tabletop Rooftop Spider-Perch)
# ---------------------------------------------------------------------------

def _build_spiderman_eyes(statue_obj, head_bone, s, rim_mat, lens_mat):
    """
    Sculpt Spider-Man's large expressive angled almond pure-white lenses framed by
    thick sharp matte-black rims, radially projected onto the curved remeshed mask!
    """
    # Classic McFarlane/Bagley expressive wide angled eyes in (u=outward_x, v=up_t)
    eye_outline_uv = [
        (0.010, 0.415),  # sharp inner tear-duct near nose bridge
        (0.021, 0.495),  # rising inner-upper brow arc
        (0.036, 0.576),  # high swept outer brow peak
        (0.052, 0.614),  # dramatic sharp outer temple tip
        (0.054, 0.538),  # upper-outer cheek wrap
        (0.047, 0.446),  # sweeping outer-lower arc
        (0.034, 0.376),  # lower cheek sweep
        (0.020, 0.372),  # lower inner curve back to nose
    ]
    # Inner white lens inset cleanly inside the thick black rim
    lens_outline_uv = [
        (0.017, 0.426),
        (0.025, 0.486),
        (0.036, 0.546),
        (0.046, 0.572),
        (0.047, 0.520),
        (0.041, 0.450),
        (0.031, 0.402),
        (0.022, 0.398),
    ]

    bm_rim = bmesh.new()
    bm_lens = bmesh.new()

    def _radial_rays(uv_list, sign):
        origins = []
        dirs = []
        for u_val, t_val in uv_list:
            # Radial probe slightly outside skull curvature aimed cleanly at skull centerline
            ro = head_bone.point(t_val, sign * u_val * 1.48 * s, 0.140 * s)
            target = head_bone.point(t_val, 0.0, -0.008 * s)
            origins.append(ro)
            dirs.append((target - ro).normalized())
        if sign < 0.0:
            origins.reverse()
            dirs.reverse()
        return origins, dirs

    for sign in (-1.0, 1.0):
        rim_origins, rim_dirs = _radial_rays(eye_outline_uv, sign)
        lens_origins, lens_dirs = _radial_rays(lens_outline_uv, sign)

        _bm_add_extruded_surface_polygon(
            bm_rim, statue_obj, rim_origins, rim_dirs,
            front_off=0.0055 * s, back_off=0.005 * s, smooth=True,
        )
        _bm_add_extruded_surface_polygon(
            bm_lens, statue_obj, lens_origins, lens_dirs,
            front_off=0.0082 * s, back_off=0.002 * s, smooth=True,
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
    Sculpt Spider-Man's iconic chest spider (sleek matte-black pointed abdomen +
    cephalothorax + 8 fine sharply angled legs hugging the pecs) OR classic bold
    crimson back spider hugging the sculpted upper back.
    """
    bm = bmesh.new()
    if not is_back:
        fy_probe = 0.20 * s
        ray_dir = chest_bone.basis @ Vector((0.0, 1.0, 0.0))  # front -> back
        c_t = 0.60
        # Sleek pointed diamond abdomen + compact cephalothorax
        abd_uv = [
            (0.000, c_t + 0.032),
            (0.015, c_t - 0.025),
            (0.011, c_t - 0.095),
            (0.000, c_t - 0.142),
            (-0.011, c_t - 0.095),
            (-0.015, c_t - 0.025),
        ]
        head_uv = [
            (0.000, c_t + 0.088),
            (0.012, c_t + 0.056),
            (0.008, c_t + 0.018),
            (-0.008, c_t + 0.018),
            (-0.012, c_t + 0.056),
        ]
        leg_defs = [
            # Upper-most pair angling sharply up toward clavicles
            [(0.009, c_t + 0.058), (0.044, c_t + 0.118), (0.068, c_t + 0.205)],
            # Upper-mid pair sweeping wide across upper pectorals
            [(0.011, c_t + 0.036), (0.058, c_t + 0.072), (0.090, c_t + 0.135)],
            # Lower-mid pair angling sharply downward across lower pecs
            [(0.011, c_t + 0.012), (0.062, c_t - 0.022), (0.084, c_t - 0.112)],
            # Lowest pair sweeping down beside abdomen toward ribs
            [(0.010, c_t - 0.015), (0.048, c_t - 0.078), (0.058, c_t - 0.185)],
        ]
        r_leg_start, r_leg_mid, r_leg_tip = 0.0046 * s, 0.0038 * s, 0.0022 * s
        relief = 0.0048 * s
    else:
        fy_probe = -0.20 * s
        ray_dir = chest_bone.basis @ Vector((0.0, -1.0, 0.0))  # back -> front
        c_t = 0.56
        # Classic bold rounded-oval Romita/Hero-Tabletop back spider!
        abd_uv = [
            (0.000, c_t + 0.035),
            (0.028, c_t + 0.002),
            (0.030, c_t - 0.072),
            (0.016, c_t - 0.132),
            (0.000, c_t - 0.155),
            (-0.016, c_t - 0.132),
            (-0.030, c_t - 0.072),
            (-0.028, c_t + 0.002),
        ]
        head_uv = [
            (0.000, c_t + 0.105),
            (0.019, c_t + 0.076),
            (0.014, c_t + 0.022),
            (-0.014, c_t + 0.022),
            (-0.019, c_t + 0.076),
        ]
        leg_defs = [
            [(0.016, c_t + 0.062), (0.055, c_t + 0.128), (0.074, c_t + 0.215)],
            [(0.022, c_t + 0.030), (0.072, c_t + 0.068), (0.098, c_t + 0.135)],
            [(0.024, c_t - 0.015), (0.074, c_t - 0.052), (0.092, c_t - 0.142)],
            [(0.020, c_t - 0.055), (0.058, c_t - 0.118), (0.066, c_t - 0.210)],
        ]
        r_leg_start, r_leg_mid, r_leg_tip = 0.0068 * s, 0.0058 * s, 0.0036 * s
        relief = 0.0056 * s

    abd_origins = [chest_bone.point(tv, rx * s, fy_probe) for (rx, tv) in abd_uv]
    head_origins = [chest_bone.point(tv, rx * s, fy_probe) for (rx, tv) in head_uv]
    if is_back:
        abd_origins = list(reversed(abd_origins))
        head_origins = list(reversed(head_origins))

    _bm_add_extruded_surface_polygon(
        bm, statue_obj, abd_origins, ray_dir,
        front_off=relief, back_off=0.004 * s, smooth=True,
    )
    _bm_add_extruded_surface_polygon(
        bm, statue_obj, head_origins, ray_dir,
        front_off=relief * 0.95, back_off=0.004 * s, smooth=True,
    )

    # 8 angled spider legs conforming tightly to torso muscles
    for sign in (-1.0, 1.0):
        for seg_uv in leg_defs:
            # Subdivide each leg bend into 5 surface-projected points for seamless wrap
            p_a, p_b, p_c = seg_uv
            sampled_uv = [
                p_a,
                ((p_a[0] + p_b[0]) * 0.5, (p_a[1] + p_b[1]) * 0.5),
                p_b,
                ((p_b[0] + p_c[0]) * 0.5, (p_b[1] + p_c[1]) * 0.5),
                p_c,
            ]
            pts3 = []
            for rx, tv in sampled_uv:
                ro = chest_bone.point(tv, sign * rx * 1.18 * s, fy_probe)
                tgt = chest_bone.point(tv, sign * rx * 0.35 * s, 0.0)
                rdir = (tgt - ro).normalized()
                ps, _ = _project_to_statue(statue_obj, ro, rdir, normal_offset=relief * 0.65)
                pts3.append(ps)
            rads = [r_leg_start, r_leg_start * 0.92, r_leg_mid, r_leg_mid * 0.80, r_leg_tip]
            _bm_add_tube(bm, pts3, rads, segs=5, cap_ends=True, smooth=True)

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
    Sculpt a sweeping translucent white comic web-line shooting from Spider-Man's
    right wrist out into a crisp radial spider-web burst flare!
    """
    start = Vector(nozzle_pos)
    fwd = Vector(shoot_dir).normalized()
    basis = _basis_from_z(fwd)
    right = basis @ Vector((1.0, 0.0, 0.0))
    up = basis @ Vector((0.0, 1.0, 0.0))

    # Sweeping high-energy S-curved main web-line (compact enough for Hero-Tabletop dial silhouette)
    length = 0.44
    p0 = start
    p1 = start + fwd * (length * 0.30) + right * 0.036 + up * 0.022
    p2 = start + fwd * (length * 0.68) - right * 0.024 + up * 0.048
    p3 = start + fwd * length + right * 0.028 + up * 0.056

    main_pts = _cubic_bezier(p0, p1, p2, p3, steps=14)
    main_rads = []
    for i in range(len(main_pts)):
        t = i / float(len(main_pts) - 1)
        # Fine exit from wrist nozzle -> taut dynamic mid-strand -> crisp impact swell
        r = 0.0055 + 0.0058 * (t ** 0.75) + 0.0022 * math.sin(t * math.pi * 3.0)
        main_rads.append(max(0.0045, r))

    bm = bmesh.new()
    _bm_add_tube(bm, main_pts, main_rads, segs=8, cap_ends=True, smooth=True)

    # Secondary helical silk filament twisting dynamically around main web-line
    helix_pts = []
    helix_rads = []
    for i, mp in enumerate(main_pts):
        t = i / float(len(main_pts) - 1)
        ang = t * math.pi * 4.2
        orb_r = 0.008 + 0.011 * math.sin(t * math.pi)
        helix_pts.append(mp + (right * math.cos(ang) + up * math.sin(ang)) * orb_r)
        helix_rads.append(0.0032 + 0.0018 * t)
    _bm_add_tube(bm, helix_pts, helix_rads, segs=5, cap_ends=True, smooth=True)

    # Crisp radial spider-web flare centered at impact tip p3!
    tip_dir = (main_pts[-1] - main_pts[-2]).normalized()
    f_basis = _basis_from_z(tip_dir)
    f_right = f_basis @ Vector((1.0, 0.0, 0.0))
    f_up = f_basis @ Vector((0.0, 1.0, 0.0))

    n_spokes = 8
    spoke_tips = []
    ring1_pts = []
    ring2_pts = []
    for k in range(n_spokes):
        ang = 2.0 * math.pi * k / n_spokes + 0.22
        radial = f_right * math.cos(ang) + f_up * math.sin(ang)
        # Slightly asymmetric spoke lengths for organic comic-art dynamic burst
        sp_len = 0.118 + 0.026 * math.sin(k * 2.3 + 0.6)
        q0 = p3 - tip_dir * 0.012
        q1 = p3 + radial * (sp_len * 0.52) + tip_dir * 0.012
        q2 = p3 + radial * sp_len + tip_dir * 0.032
        _bm_add_tube(bm, [q0, q1, q2], [0.0060, 0.0044, 0.0022], segs=5, cap_ends=True, smooth=True)
        spoke_tips.append(q2)
        ring1_pts.append(p3 + radial * (sp_len * 0.44) + tip_dir * 0.009)
        ring2_pts.append(p3 + radial * (sp_len * 0.80) + tip_dir * 0.024)

    # Two concentric scalloped silk rings connecting the radial spokes!
    for ring_pts, r_silk, sag in [(ring1_pts, 0.0032, 0.86), (ring2_pts, 0.0028, 0.88)]:
        for k in range(n_spokes):
            pa = ring_pts[k]
            pb = ring_pts[(k + 1) % n_spokes]
            # Pull midpoint subtly inward toward web center for classic spider-web scallop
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


def _build_spiderman_rooftop_base(skel, s):
    """
    Sculpt a tiered cracked NYC brick & weathered concrete rooftop corner ledge
    physically supporting Spider-Man's:
      - Braced right boot (lower cracked asphalt/concrete slab)
      - Tucked high left boot (mid weathered red-brick corner ledge + stone coping)
      - Bracing open left fingertips (raised outer corner brick parapet cap stone)
    """
    foot_L = skel.b("foot_L")
    foot_R = skel.b("foot_R")
    hand_L = skel.b("hand_L")

    # Derive exact physical contact heights from posed skeleton!
    r_boot_low = min(foot_R.start.z, foot_R.end.z) - 0.032 * s
    l_boot_low = min(foot_L.start.z, foot_L.end.z) - 0.030 * s
    l_hand_tip = hand_L.point(1.18, 0.0, 0.0)

    floor_z = r_boot_low - 0.072  # flat diorama underside
    asphalt_top_z = r_boot_low + 0.004
    ledge_top_z = l_boot_low + 0.004
    parapet_top_z = l_hand_tip.z - 0.004

    concrete_parts = []
    brick_parts = []

    mat_concrete = make_pbr_mat(
        "SM_RooftopConcrete", color_hex="#585d66",
        metallic=0.02, roughness=0.84, coat=0.04,
        use_vertex_color=True, mobile_mat_type=0,
    )
    mat_brick = make_pbr_mat(
        "SM_RooftopBrick", color_hex="#8c3b2b",
        metallic=0.02, roughness=0.78, coat=0.06,
        use_vertex_color=True, mobile_mat_type=0,
    )

    # 1. Lower cracked rooftop asphalt/concrete foundation slab spanning both feet
    slab_h = max(0.055, asphalt_top_z - floor_z)
    slab_cz = floor_z + slab_h * 0.5
    concrete_parts.append(add_faceted_box(
        "_tmp_slab_main",
        (0.04, 0.03, slab_cz),
        (0.76, 0.62, slab_h),
        rot_deg(0, 0, -8),
        mat_concrete, bevel=0.012, smooth=False,
    ))
    # Secondary overlapping fractured concrete corner plate under right boot
    concrete_parts.append(add_faceted_box(
        "_tmp_slab_r",
        (foot_R.mid.x + 0.01, foot_R.mid.y + 0.01, slab_cz + 0.005),
        (0.28, 0.26, slab_h + 0.006),
        rot_deg(2, -1, 14),
        mat_concrete, bevel=0.010, smooth=False,
    ))
    # Craggy concrete rubble mounds flanking base rim for authentic Hero-Tabletop silhouette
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

    # 2. Mid Brick Corner Ledge (under Spider-Man's perched left boot!)
    l_cx = (foot_L.start.x + foot_L.end.x) * 0.5 - 0.03
    l_cy = (foot_L.start.y + foot_L.end.y) * 0.5 + 0.01
    ledge_rot = rot_deg(0, 0, -6)
    ledge_core_h = max(0.04, (ledge_top_z - 0.024) - floor_z)

    def _ledge_pt(cx, cy, dx, dy, z):
        off = ledge_rot @ Vector((dx, dy, 0.0))
        return (cx + off.x, cy + off.y, z)

    # Recessed dark mortar masonry core
    concrete_parts.append(add_faceted_box(
        "_tmp_mortar_mid",
        (l_cx, l_cy, floor_z + ledge_core_h * 0.5),
        (0.28, 0.28, ledge_core_h),
        ledge_rot,
        mat_concrete, bevel=0.006, smooth=False,
    ))
    # Staggered weathered red brick courses wrapping the mid ledge
    n_courses = 3
    course_h = max(0.020, (ledge_top_z - 0.022 - asphalt_top_z + 0.025) / n_courses)
    for row in range(n_courses):
        bz = asphalt_top_z - 0.018 + (row + 0.5) * course_h
        stagger = 0.024 if (row % 2 == 1) else -0.016
        # Front brick face (-Y)
        for bi in range(3):
            dx = -0.095 + bi * 0.092 + stagger * 0.5
            brick_parts.append(add_faceted_box(
                f"_tmp_brk_f_{row}_{bi}",
                _ledge_pt(l_cx, l_cy, dx, -0.135, bz),
                (0.084, 0.044, course_h * 0.86),
                ledge_rot @ rot_deg(0, (bi - 1) * 0.8, 0),
                mat_brick, bevel=0.004, smooth=False,
            ))
        # Right inner brick face (+X toward lower roof)
        for bi in range(3):
            dy = -0.092 + bi * 0.092 - stagger * 0.4
            brick_parts.append(add_faceted_box(
                f"_tmp_brk_r_{row}_{bi}",
                _ledge_pt(l_cx, l_cy, 0.132, dy, bz),
                (0.044, 0.084, course_h * 0.86),
                ledge_rot @ rot_deg((bi - 1) * 0.7, 0, 0),
                mat_brick, bevel=0.004, smooth=False,
            ))

    # Cracked weathered limestone coping slab topping the mid brick ledge (left boot perch!)
    concrete_parts.append(add_faceted_box(
        "_tmp_coping_mid",
        _ledge_pt(l_cx, l_cy, 0.01, 0.0, ledge_top_z - 0.014),
        (0.31, 0.31, 0.028),
        ledge_rot @ rot_deg(1.2, -0.8, 0),
        mat_concrete, bevel=0.006, smooth=False,
    ))

    # 3. Outer Raised Corner Parapet Pier (supports Spider-Man's bracing left fingertips!)
    # Positioned cleanly outside left boot while directly underneath hand_L fingertips
    pier_cx = min(l_hand_tip.x - 0.032, foot_L.end.x - 0.138)
    pier_cy = l_hand_tip.y - 0.008
    pier_base_z = ledge_top_z - 0.010
    pier_h = max(0.075, (parapet_top_z - 0.024) - pier_base_z)

    concrete_parts.append(add_faceted_box(
        "_tmp_mortar_pier",
        (pier_cx, pier_cy, pier_base_z + pier_h * 0.5),
        (0.130, 0.175, pier_h),
        ledge_rot,
        mat_concrete, bevel=0.005, smooth=False,
    ))
    # 3 staggered courses of weathered NYC brick on the raised corner pier
    p_courses = 3
    p_ch = pier_h / p_courses
    for row in range(p_courses):
        bz = pier_base_z + (row + 0.5) * p_ch
        off = 0.018 if (row % 2 == 1) else -0.014
        for bi in range(2):
            dx = -0.034 + bi * 0.070 + off * 0.4
            brick_parts.append(add_faceted_box(
                f"_tmp_pbrk_f_{row}_{bi}",
                _ledge_pt(pier_cx, pier_cy, dx, -0.082, bz),
                (0.064, 0.040, p_ch * 0.85),
                ledge_rot,
                mat_brick, bevel=0.0035, smooth=False,
            ))
            dy = -0.044 + bi * 0.084 - off * 0.4
            brick_parts.append(add_faceted_box(
                f"_tmp_pbrk_s_{row}_{bi}",
                _ledge_pt(pier_cx, pier_cy, 0.060, dy, bz),
                (0.038, 0.076, p_ch * 0.85),
                ledge_rot,
                mat_brick, bevel=0.0035, smooth=False,
            ))
    # Chipped limestone parapet corner cap stone directly under left fingertips
    concrete_parts.append(add_faceted_box(
        "_tmp_coping_pier",
        _ledge_pt(pier_cx, pier_cy, 0.006, 0.0, parapet_top_z - 0.014),
        (0.155, 0.200, 0.028),
        ledge_rot @ rot_deg(2.0, -2.5, 0),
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

    # Clamp any stray lower vertices cleanly to flat diorama underside floor_z
    for o in (concrete_obj, brick_obj):
        for v in o.data.vertices:
            if v.co.z < floor_z:
                v.co.z = floor_z
        o.data.update()

    # Vertex-paint weathered urban concrete/asphalt & terracotta brick variation
    c_asphalt = hex_to_srgb("#3b3f47")
    c_stone = hex_to_srgb("#7c8086")
    c_mortar = hex_to_srgb("#4a4c52")

    def paint_concrete(wpos, wnorm):
        n = math.sin(wpos.x * 22.0 + wpos.y * 17.0) * math.cos(wpos.z * 26.0 - wpos.x * 13.0)
        if wpos.z > ledge_top_z - 0.036:
            # Pale weathered limestone coping ledges
            base = lerp_rgb(c_stone, hex_to_srgb("#949694"), 0.5 + 0.4 * n)
        elif wpos.z > asphalt_top_z + 0.012:
            base = c_mortar
        else:
            # Dark weathered rooftop tar/asphalt & cracked concrete edge
            base = lerp_rgb(c_asphalt, c_stone, 0.22 + 0.20 * max(0.0, wnorm.z) + 0.14 * n)
        # Subtle dark crack veins
        crack = abs(math.sin(wpos.x * 19.0 + math.sin(wpos.y * 11.0) * 1.4))
        if crack < 0.08:
            base = lerp_rgb(base, hex_to_srgb("#1d1f24"), 0.55)
        return base

    c_brick_a = hex_to_srgb("#993e2b")
    c_brick_b = hex_to_srgb("#732c20")
    c_brick_soot = hex_to_srgb("#4c231c")

    def paint_brick(wpos, wnorm):
        cell = math.sin(math.floor(wpos.x * 13.0) * 3.7 + math.floor(wpos.z * 28.0) * 5.1)
        col = lerp_rgb(c_brick_b, c_brick_a, 0.5 + 0.5 * cell)
        grit = math.sin(wpos.x * 34.0) * math.cos(wpos.y * 31.0 + wpos.z * 29.0)
        col = lerp_rgb(col, c_brick_soot, max(0.0, -grit) * 0.35)
        return col

    paint_statue_vertex_colors(concrete_obj, paint_concrete, cavity_strength=0.52)
    paint_statue_vertex_colors(brick_obj, paint_brick, cavity_strength=0.48)
    return [concrete_obj, brick_obj]


def build_hero_spiderman(models_dir, mobile_dir):
    """
    Build & dual-export WizKids Hero-Tabletop SPIDER-MAN:
    Dynamic low-crouched asymmetric Spider-Perch atop a cracked brick/concrete NYC
    rooftop corner ledge, shooting a sweeping translucent sculpted web-line!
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

    # Materials
    mat_suit = make_pbr_mat(
        "SM_ComicSuit", color_hex="#d91c24",
        metallic=0.04, roughness=0.40, coat=0.22, coat_roughness=0.26,
        sheen=0.22, use_vertex_color=True, mobile_mat_type=0,
    )
    mat_black = make_pbr_mat(
        "SM_MatteBlack", color_hex="#0d0e13",
        metallic=0.06, roughness=0.32, coat=0.28,
        mobile_mat_type=2,
    )
    mat_white_lens = make_pbr_mat(
        "SM_WhiteLens", color_hex="#f7fbff",
        metallic=0.02, roughness=0.14, coat=0.65,
        emission_hex="#eef6ff", emission_strength=0.42,
        mobile_mat_type=3,
    )
    mat_back_spider = make_pbr_mat(
        "SM_BackSpiderRed", color_hex="#e81d25",
        metallic=0.05, roughness=0.34, coat=0.30,
        mobile_mat_type=0,
    )
    mat_silver = make_pbr_mat(
        "SM_WebShooterSilver", color_hex="#b8c0cc",
        metallic=0.86, roughness=0.24, coat=0.35,
        mobile_mat_type=1,
    )
    mat_web = make_pbr_mat(
        "SM_TranslucentWeb", color_hex="#f2f7ff",
        metallic=0.0, roughness=0.18, coat=0.55,
        emission_hex="#e6f2ff", emission_strength=0.26,
        alpha=0.76, mobile_mat_type=4,
    )

    # 1. Seamless voxel-remeshed lean agile comic statue
    statue = build_anatomical_statue(
        "SM_Statue",
        skel,
        cfg={
            "musculature": 1.08,
            "lean": 0.90,
            "voxel_size": 0.0068,
            "smooth_iters": 6,
            "decimate_ratio": 0.34,
            "hands": {"L": "open", "R": "thwip"},
        },
        mat=mat_suit,
    )
    bpy.context.view_layer.update()

    # 2. High-contrast classic crimson & deep royal-blue suit + subtle charcoal web-grid!
    c_red = hex_to_srgb("#d91c24")
    c_blue = hex_to_srgb("#1442a8")
    c_navy_patch = hex_to_srgb("#0d286e")
    c_web_ink = hex_to_srgb("#220709")
    c_seam_ink = hex_to_srgb("#11131a")

    head_b = skel.b("head")

    def _web_line_factor(u_val, v_val, freq_u=28.0, freq_v=26.0, arch=0.22):
        """Crisp narrow comic web-grid intensity in [0, 1] for crimson suit panels."""
        gu = abs(math.sin(u_val * freq_u))
        gv = abs(math.sin(v_val * freq_v + arch * math.cos(u_val * freq_u)))
        line_u = max(0.0, 1.0 - gu / 0.14)
        line_v = max(0.0, 1.0 - gv / 0.13)
        return max(line_u, line_v)

    def paint_spiderman(wpos, wnorm):
        bname, _, _ = skel.closest_bone(wpos)
        bone = skel.b(bname)
        t, rx, fy = bone.world_to_local(wpos)

        is_red = False
        seam_dist = 1.0
        web_k = 0.0

        if bname == "head":
            is_red = True
            # Radial + concentric web lines emanating from nose bridge!
            ht, hrx, hfy = head_b.world_to_local(wpos)
            dy_h = (ht - 0.42) * head_b.length
            ang = math.atan2(dy_h, hrx)
            rad_dist = math.sqrt(hrx * hrx + dy_h * dy_h + max(0.0, 0.08 * s - hfy) ** 2)
            spoke = max(0.0, 1.0 - abs(math.sin(ang * 6.0)) / 0.13)
            ring = max(0.0, 1.0 - abs(math.sin(rad_dist * 105.0)) / 0.14)
            web_k = max(spoke, ring) * 0.56
        elif bname == "neck":
            is_red = True
            web_k = _web_line_factor(rx / s, t * 0.12, 48.0, 52.0, 0.15) * 0.44
        elif bname == "chest":
            if t > 0.72:
                # Crimson yoke across shoulders & trapezius connecting seamlessly to sleeves
                lim = 0.172 * s
                seam_dist = abs(abs(rx) - lim)
                is_red = abs(rx) < lim
            elif fy >= -0.020 * s:
                # Front crimson chest panel tapering dynamically with heroic V-taper
                lim = (0.088 + 0.072 * max(0.0, min(1.0, t))) * s
                seam_dist = abs(abs(rx) - lim)
                is_red = abs(rx) < lim
            else:
                # Back crimson upper yoke framing a classic deep royal-blue back torso panel
                # so the sculpted crimson back spider pops with comic-book contrast!
                if 0.26 < t < 0.80 and abs(rx) < 0.108 * s:
                    return c_navy_patch
                lim = (0.095 + 0.060 * max(0.0, min(1.0, t))) * s
                seam_dist = abs(abs(rx) - lim)
                is_red = abs(rx) < lim
            if is_red:
                web_k = _web_line_factor(rx / s, t * 0.26, 46.0, 48.0, 0.25) * 0.48
        elif bname == "abdomen":
            # Tapered crimson front/back strip meeting sharp crimson V-belt at waist!
            v_belt_top = 0.24 - 0.16 * min(1.0, abs(rx) / (0.115 * s))
            if t < v_belt_top:
                is_red = True
                seam_dist = abs(t - v_belt_top) * 0.14
            elif fy >= -0.015 * s:
                lim = (0.056 + 0.036 * max(0.0, min(1.0, t))) * s
                seam_dist = abs(abs(rx) - lim)
                is_red = abs(rx) < lim
            else:
                lim = (0.068 + 0.028 * max(0.0, min(1.0, t))) * s
                seam_dist = abs(abs(rx) - lim)
                is_red = abs(rx) < lim
            if is_red:
                web_k = _web_line_factor(rx / s, t * 0.16, 48.0, 50.0, 0.22) * 0.48
        elif bname == "pelvis":
            # Sharp crimson V-belt tip dipping cleanly onto front pelvis center
            v_tip = 0.62 - 0.44 * max(0.0, 1.0 - abs(rx) / (0.072 * s))
            if fy > 0.012 * s and t > v_tip:
                is_red = True
                seam_dist = abs(t - v_tip) * 0.09
                web_k = _web_line_factor(rx / s, t * 0.10, 46.0, 48.0, 0.2) * 0.42
            else:
                is_red = False
        elif bname in ("uarm_L", "uarm_R"):
            side_sign = -1.0 if bname.endswith("_L") else 1.0
            outer_rx = side_sign * rx
            # Crimson top deltoid cap flowing down the outer shoulder-to-bicep stripe
            if t < 0.22 and outer_rx > -0.018 * s:
                is_red = True
                seam_dist = abs(outer_rx + 0.018 * s)
            else:
                stripe_w = (0.030 + 0.012 * (1.0 - max(0.0, min(1.0, t)))) * s
                is_red = (outer_rx > 0.004 * s) and (abs(fy) < stripe_w)
                seam_dist = min(abs(outer_rx - 0.004 * s), abs(abs(fy) - stripe_w))
            if is_red:
                web_k = _web_line_factor(fy / s, t * 0.24, 52.0, 46.0, 0.18) * 0.44
        elif bname in ("farm_L", "farm_R"):
            side_sign = -1.0 if bname.endswith("_L") else 1.0
            outer_rx = side_sign * rx
            # Seamless transition from upper-arm stripe into full crimson forearm gauntlet glove
            cuff_t = 0.26 - 0.06 * max(0.0, outer_rx / (0.042 * s))
            if t >= cuff_t:
                is_red = True
                seam_dist = abs(t - cuff_t) * 0.20
            elif outer_rx > 0.006 * s and abs(fy) < 0.026 * s:
                is_red = True
                seam_dist = abs(abs(fy) - 0.026 * s)
            if is_red:
                web_k = _web_line_factor(rx / s, t * 0.22, 54.0, 50.0, 0.18) * 0.45
        elif bname in ("hand_L", "hand_R"):
            is_red = True
            web_k = _web_line_factor(rx / s, t * 0.12, 56.0, 56.0, 0.15) * 0.36
        elif bname in ("thigh_L", "thigh_R"):
            is_red = False
        elif bname in ("shin_L", "shin_R"):
            # Iconic mid-calf crimson boots with sleek athletic front V-dip!
            boot_t = 0.36 - 0.09 * max(0.0, fy / (0.050 * s))
            is_red = t >= boot_t
            seam_dist = abs(t - boot_t) * 0.26
            if is_red:
                web_k = _web_line_factor(rx / s, t * 0.28, 52.0, 46.0, 0.20) * 0.46
        elif bname in ("foot_L", "foot_R"):
            is_red = True
            web_k = _web_line_factor(rx / s, t * 0.16, 54.0, 52.0, 0.15) * 0.38

        col = lerp_rgb(c_red, c_web_ink, web_k) if is_red else c_blue
        if seam_dist < 0.007 * s:
            col = lerp_rgb(col, c_seam_ink, 0.62)
        return col

    paint_statue_vertex_colors(statue, paint_spiderman, cavity_strength=0.44)

    # 3. Conforming expressive white eyes + thick black rims + chest & back spiders
    eye_rims, eye_lenses = _build_spiderman_eyes(statue, head_b, s, mat_black, mat_white_lens)
    chest_b = skel.b("chest")
    chest_spider = _build_spiderman_emblem("SM_ChestSpider", statue, chest_b, s, mat_black, is_back=False)
    back_spider = _build_spiderman_emblem("SM_BackSpider", statue, chest_b, s, mat_back_spider, is_back=True)

    # 4. Sleek mechanical silver web-shooter wrist nozzles on both wrists
    shooter_parts = []
    nozzle_tip_R = None
    shoot_dir_R = None
    for side in ("L", "R"):
        fa = skel.b(f"farm_{side}")
        ha = skel.b(f"hand_{side}")
        # Low-profile wrist cuff collar
        cuff_rot = _basis_from_z(fa.vec.normalized())
        shooter_parts.append(add_faceted_cylinder(
            f"_tmp_cuff_{side}",
            fa.point(0.90, 0.0, 0.0),
            0.032 * s, 0.031 * s, 0.022 * s,
            cuff_rot, mat_silver, segs=12, bevel=0.0025, smooth=True,
        ))
        # Inner-wrist precision web-shooter housing + nozzle barrel
        barrel_dir = (ha.basis @ Vector((0.0, -0.78, -0.62))).normalized()
        nozzle_base = fa.point(0.93, 0.0, 0.028 * s)
        nozzle_rot = _basis_from_z(barrel_dir)
        shooter_parts.append(add_faceted_box(
            f"_tmp_noz_box_{side}",
            nozzle_base,
            (0.022 * s, 0.015 * s, 0.030 * s),
            nozzle_rot, mat_silver, bevel=0.002, smooth=False,
        ))
        shooter_parts.append(add_faceted_cylinder(
            f"_tmp_noz_tip_{side}",
            nozzle_base + barrel_dir * (0.018 * s),
            0.0068 * s, 0.0052 * s, 0.018 * s,
            nozzle_rot, mat_silver, segs=10, bevel=0.001, smooth=True,
        ))
        if side == "R":
            nozzle_tip_R = nozzle_base + barrel_dir * (0.026 * s)
            # Aim web-line crisply forward-and-slightly-upward from right THWIP wrist
            shoot_dir_R = (
                (ha.basis @ Vector((0.0, -1.0, 0.0))) * 0.55
                + Vector((0.18, -0.96, 0.18)).normalized() * 0.45
            ).normalized()

    web_shooters = _join_meshes("SM_WebShooters", shooter_parts, mat_silver)

    # 5. Sweeping translucent sculpted white web-line & radial spider-web flare
    web_blast = _build_spiderman_web_blast(nozzle_tip_R, shoot_dir_R, mat_web)

    # 6. Sculpted cracked NYC brick & concrete rooftop corner ledge diorama base
    rooftop_objs = _build_spiderman_rooftop_base(skel, s)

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
# HERO 2: IRON MAN (Dynamic Asymmetric Mid-Flight Banking Mark-85)
# ---------------------------------------------------------------------------

def _build_ironman_overlays(statue_obj, skel, s, b, mats):
    """
    Layer crisp faceted beveled hard-surface Mark-85 armor overlays tightly over
    the sculpted metallic armor statue:
      - Sculpted gold faceplate planes (brow, cheeks, chin) + recessed cyan eyes + chin vent
      - Layered crimson pectoral plates + gold collar struts + open dorsal flight aero-flaps
      - Recessed glowing cyan circular Arc Reactor inside a silver/gold chest bezel
      - Angular crimson/gold shoulder pauldrons, gauntlet ridges, knee shields
      - Right palm glowing cyan repulsor blast flare + left palm stabilizer thruster
      - Twin beveled boot jet thruster nozzle housings
    """
    crimson_parts = []
    gold_parts = []
    gunmetal_parts = []
    cyan_parts = []
    flare_parts = []

    mat_red = mats["red"]
    mat_gold = mats["gold"]
    mat_gun = mats["gun"]
    mat_cyan = mats["cyan"]
    mat_flare = mats["flare"]

    head = skel.b("head")
    chest = skel.b("chest")
    head_in = head.basis @ Vector((0.0, 1.0, 0.0))
    chest_in = chest.basis @ Vector((0.0, 1.0, 0.0))

    # --- A. MARK-85 HELMET FACEPLATE, RECESSED CYAN EYE SLITS & EAR-PODS ---
    # Forehead angular gold brow plate with iconic top V-notch feel
    brow_p, _ = _project_to_statue(statue_obj, head.point(0.60, 0.0, 0.14 * s), head_in, normal_offset=0.003 * s)
    gold_parts.append(add_faceted_box(
        "_im_brow",
        brow_p,
        (0.094 * s, 0.020 * s, 0.026 * s),
        head.basis @ rot_deg(-12, 0, 0),
        mat_gold, bevel=0.0035, smooth=False,
    ))
    # Sculpted cheek armor planes & fierce angled jawline
    for sign in (-1.0, 1.0):
        ck_p, _ = _project_to_statue(statue_obj, head.point(0.36, sign * 0.036 * s, 0.14 * s), head_in, normal_offset=0.002 * s)
        gold_parts.append(add_faceted_box(
            f"_im_cheek_{sign}",
            ck_p,
            (0.036 * s, 0.018 * s, 0.044 * s),
            head.basis @ rot_deg(6, sign * 8, sign * 26),
            mat_gold, bevel=0.003, smooth=False,
        ))
        # Dark recessed eye-socket bezel under angled brow
        sock_p, _ = _project_to_statue(statue_obj, head.point(0.49, sign * 0.026 * s, 0.14 * s), head_in, normal_offset=0.0025 * s)
        eye_rot = head.basis @ rot_deg(-4, sign * 10, sign * 14)
        gunmetal_parts.append(add_faceted_box(
            f"_im_eyesock_{sign}",
            sock_p,
            (0.032 * s, 0.012 * s, 0.013 * s),
            eye_rot, mat_gun, bevel=0.0015, smooth=False,
        ))
        # Blazing narrow glowing cyan eye slit inset cleanly inside socket
        cyan_parts.append(add_faceted_box(
            f"_im_eyeslit_{sign}",
            sock_p + (head.basis @ Vector((0.0, -0.0055 * s, 0.0))),
            (0.026 * s, 0.008 * s, 0.0072 * s),
            eye_rot, mat_cyan, bevel=0.001, smooth=False,
        ))
        # Sleek metallic helmet ear-actuator pods
        ear_rot = _basis_from_z(head.basis @ Vector((sign, 0.0, 0.0)))
        ear_p = head.point(0.45, sign * 0.068 * s, -0.004 * s)
        gold_parts.append(add_faceted_cylinder(
            f"_im_ear_{sign}",
            ear_p, 0.019 * s, 0.015 * s, 0.012 * s,
            ear_rot, mat_gold, segs=12, bevel=0.002, smooth=True,
        ))

    # Faceted gold jaw/chin guard + dark horizontal mouth/chin vent slit
    chin_p, _ = _project_to_statue(statue_obj, head.point(0.14, 0.0, 0.14 * s), head_in, normal_offset=0.003 * s)
    gold_parts.append(add_faceted_box(
        "_im_chin",
        chin_p,
        (0.056 * s, 0.022 * s, 0.030 * s),
        head.basis @ rot_deg(16, 0, 0),
        mat_gold, bevel=0.0035, smooth=False,
    ))
    mouth_p, _ = _project_to_statue(statue_obj, head.point(0.24, 0.0, 0.14 * s), head_in, normal_offset=0.0045 * s)
    gunmetal_parts.append(add_faceted_box(
        "_im_mouthvent",
        mouth_p,
        (0.042 * s, 0.009 * s, 0.0075 * s),
        head.basis @ rot_deg(8, 0, 0),
        mat_gun, bevel=0.001, smooth=False,
    ))
    # Subtle crimson helmet crown crest ridge
    crimson_parts.append(add_faceted_box(
        "_im_crown_crest",
        head.point(0.92, 0.0, 0.006 * s),
        (0.030 * s, 0.095 * s, 0.018 * s),
        head.basis @ rot_deg(-6, 0, 0),
        mat_red, bevel=0.0035, smooth=False,
    ))

    # --- B. CHEST CARAPACE, COLLARBONE STRUTS, DORSAL FLIGHT FLAPS & ARC REACTOR ---
    for sign in (-1.0, 1.0):
        # Angular beveled crimson pectoral armor slabs framing the Arc Reactor
        pec_p, _ = _project_to_statue(statue_obj, chest.point(0.68, sign * 0.088 * b * s, 0.22 * s), chest_in, normal_offset=0.003 * s)
        crimson_parts.append(add_faceted_box(
            f"_im_pec_{sign}",
            pec_p,
            (0.092 * b * s, 0.024 * s, 0.082 * s),
            chest.basis @ rot_deg(-10, sign * 6, sign * 20),
            mat_red, bevel=0.0045, smooth=False,
        ))
        # Burnished gold collarbone/trapezius armor struts
        col_p, _ = _project_to_statue(statue_obj, chest.point(0.92, sign * 0.082 * b * s, 0.14 * s), chest_in, normal_offset=0.004 * s)
        gold_parts.append(add_faceted_box(
            f"_im_collar_{sign}",
            col_p,
            (0.082 * b * s, 0.032 * s, 0.022 * s),
            chest.basis @ rot_deg(18, -sign * 16, sign * 12),
            mat_gold, bevel=0.0035, smooth=False,
        ))
        # Sleek open dorsal aerodynamic flight stabilizer back-flaps!
        flap_p = chest.point(0.70, sign * 0.072 * b * s, -0.102 * s)
        crimson_parts.append(add_faceted_box(
            f"_im_backflap_{sign}",
            flap_p,
            (0.078 * b * s, 0.014 * s, 0.135 * s),
            chest.basis @ rot_deg(-24, sign * 12, -sign * 16),
            mat_red, bevel=0.003, smooth=False,
        ))
        gunmetal_parts.append(add_faceted_box(
            f"_im_flap_vent_{sign}",
            flap_p + (chest.basis @ Vector((-sign * 0.008 * s, -0.012 * s, 0.0))),
            (0.056 * b * s, 0.012 * s, 0.102 * s),
            chest.basis @ rot_deg(-24, sign * 12, -sign * 16),
            mat_gun, bevel=0.002, smooth=False,
        ))

    # Iconic glowing circular ARC REACTOR snapped millimeter-clean onto sternum!
    arc_pos, arc_norm = _project_to_statue(
        statue_obj, chest.point(0.64, 0.0, 0.22 * s), chest_in, normal_offset=0.005 * s,
    )
    arc_rot = _basis_from_z(arc_norm, chest.basis @ Vector((0.0, 0.0, 1.0)))
    # Gleaming gold/titanium outer chamfered chest bezel
    gold_parts.append(add_faceted_cylinder(
        "_im_arc_bezel",
        arc_pos, 0.044 * s, 0.039 * s, 0.015 * s,
        arc_rot, mat_gold, segs=16, bevel=0.0025, smooth=True,
    ))
    # Dark gunmetal recessed turbine housing ring
    gunmetal_parts.append(add_faceted_cylinder(
        "_im_arc_ring",
        arc_pos + arc_norm * (0.004 * s), 0.034 * s, 0.032 * s, 0.012 * s,
        arc_rot, mat_gun, segs=16, bevel=0.0015, smooth=True,
    ))
    # Blazing glowing cyan circular Arc Reactor core!
    cyan_parts.append(add_faceted_cylinder(
        "_im_arc_core",
        arc_pos + arc_norm * (0.0075 * s), 0.027 * s, 0.025 * s, 0.008 * s,
        arc_rot, mat_cyan, segs=16, bevel=0.0015, smooth=True,
    ))
    # Crisp inner silver/gold center micro-ring for authentic Mark-85 reactor detail
    gold_parts.append(add_faceted_cylinder(
        "_im_arc_hub",
        arc_pos + arc_norm * (0.0105 * s), 0.011 * s, 0.009 * s, 0.004 * s,
        arc_rot, mat_gold, segs=12, bevel=0.001, smooth=True,
    ))

    # --- C. ANGULAR SHOULDER PAULDRONS, GAUNTLET RIDGES & KNEE ARMOR ---
    for side, sign in [("L", -1.0), ("R", 1.0)]:
        ua = skel.b(f"uarm_{side}")
        fa = skel.b(f"farm_{side}")
        sh = skel.b(f"shin_{side}")
        th = skel.b(f"thigh_{side}")

        # Layered angular shoulder pauldron capping the deltoid
        pauldron_p = ua.point(0.14, sign * 0.034 * b * s, 0.004 * s)
        crimson_parts.append(add_faceted_box(
            f"_im_pauldron_{side}",
            pauldron_p,
            (0.068 * b * s, 0.088 * b * s, 0.105 * s),
            ua.basis @ rot_deg(0, -sign * 18, 0),
            mat_red, bevel=0.006, smooth=False,
        ))
        gold_parts.append(add_faceted_box(
            f"_im_pauldron_trim_{side}",
            ua.point(0.28, sign * 0.044 * b * s, 0.004 * s),
            (0.034 * b * s, 0.072 * b * s, 0.022 * s),
            ua.basis @ rot_deg(0, -sign * 14, 0),
            mat_gold, bevel=0.003, smooth=False,
        ))
        # Sleek crimson dorsal forearm gauntlet housing
        crimson_parts.append(add_faceted_box(
            f"_im_gaunt_{side}",
            fa.point(0.56, sign * 0.014 * s, -0.024 * s),
            (0.048 * b * s, 0.030 * s, 0.115 * s),
            fa.basis @ rot_deg(4, 0, 0),
            mat_red, bevel=0.004, smooth=False,
        ))
        # Outer gold thigh crest ridge
        gold_parts.append(add_faceted_box(
            f"_im_thigh_crest_{side}",
            th.point(0.44, sign * 0.050 * b * s, 0.010 * s),
            (0.028 * b * s, 0.052 * s, 0.145 * s),
            th.basis @ rot_deg(0, sign * 8, 0),
            mat_gold, bevel=0.004, smooth=False,
        ))
        # Faceted crimson knee-guard cap with gold trim
        crimson_parts.append(add_faceted_box(
            f"_im_knee_{side}",
            th.end + sh.basis @ Vector((0.0, -0.038 * s, 0.012 * s)),
            (0.056 * b * s, 0.026 * s, 0.064 * s),
            sh.basis @ rot_deg(-10, 0, 0),
            mat_red, bevel=0.0045, smooth=False,
        ))

    # --- D. PALM REPULSOR EMITTERS + RIGHT BLAST FLARE + LEFT STABILIZER THRUSTER ---
    for side in ("L", "R"):
        ha = skel.b(f"hand_{side}")
        palm_n = (ha.basis @ Vector((0.0, -1.0, 0.0))).normalized()
        palm_p = ha.point(0.38, 0.0, 0.026 * s)
        p_rot = _basis_from_z(palm_n)

        # Metallic gunmetal/silver palm emitter bezel + blazing cyan core
        gunmetal_parts.append(add_faceted_cylinder(
            f"_im_palm_ring_{side}",
            palm_p, 0.021 * s, 0.018 * s, 0.008 * s,
            p_rot, mat_gun, segs=12, bevel=0.0015, smooth=True,
        ))
        cyan_parts.append(add_faceted_cylinder(
            f"_im_palm_core_{side}",
            palm_p + palm_n * (0.005 * s), 0.014 * s, 0.012 * s, 0.007 * s,
            p_rot, mat_cyan, segs=12, bevel=0.001, smooth=True,
        ))

        if side == "R":
            # HEROIC RIGHT-HAND PALM REPULSOR BLAST FLARE!
            # Blazing bright inner plasma orb right off palm
            cyan_parts.append(add_faceted_cylinder(
                "_im_rep_hotcore",
                palm_p + palm_n * (0.028 * s), 0.016 * s, 0.028 * s, 0.044 * s,
                p_rot, mat_cyan, segs=12, bevel=0.004, smooth=True,
            ))
            # Outer translucent cyan blast cone expanding dramatically forward!
            flare_parts.append(add_tapered_curve_mesh(
                "_im_rep_cone",
                [
                    palm_p + palm_n * 0.008,
                    palm_p + palm_n * 0.065,
                    palm_p + palm_n * 0.145,
                    palm_p + palm_n * 0.225,
                ],
                [0.018, 0.046, 0.072, 0.016],
                mat_flare, segs=12, cap_ends=True,
            ))
            # Crisp concentric plasma shockwave ring around blast collar
            ring_c = palm_p + palm_n * 0.068
            r_x = p_rot @ Vector((1.0, 0.0, 0.0))
            r_y = p_rot @ Vector((0.0, 1.0, 0.0))
            shock_pts = [
                ring_c + (r_x * math.cos(2.0 * math.pi * k / 14) + r_y * math.sin(2.0 * math.pi * k / 14)) * 0.068
                for k in range(15)
            ]
            flare_parts.append(add_tapered_curve_mesh(
                "_im_rep_shock", shock_pts, 0.0068, mat_flare, segs=6, cap_ends=False,
            ))
            # 3 fine angled forward plasma energy lances bursting out of the cone!
            for k in range(3):
                ang = 2.0 * math.pi * k / 3.0 + 0.4
                rad_v = r_x * math.cos(ang) + r_y * math.sin(ang)
                flare_parts.append(add_tapered_curve_mesh(
                    f"_im_rep_lance_{k}",
                    [
                        palm_p + palm_n * 0.030 + rad_v * 0.018,
                        palm_p + palm_n * 0.130 + rad_v * 0.056,
                        palm_p + palm_n * 0.235 + rad_v * 0.088,
                    ],
                    [0.0065, 0.0048, 0.0018],
                    mat_flare, segs=5, cap_ends=True,
                ))
        else:
            # Left flight-stabilizer palm thruster jet!
            flare_parts.append(add_tapered_curve_mesh(
                "_im_stab_jet",
                [
                    palm_p + palm_n * 0.006,
                    palm_p + palm_n * 0.052,
                    palm_p + palm_n * 0.115,
                    palm_p + palm_n * 0.165,
                ],
                [0.014, 0.028, 0.022, 0.004],
                mat_flare, segs=10, cap_ends=True,
            ))

    # --- E. TWIN BOOT JET THRUSTER NOZZLES + HOT INNER PLASMA CORES ---
    boot_anchors = {}
    for side in ("L", "R"):
        ft = skel.b(f"foot_{side}")
        sole_dir = (ft.basis @ Vector((0.0, 0.0, -1.0))).normalized()
        nozzle_p = ft.point(0.42, 0.0, 0.0) + sole_dir * (0.024 * s)
        n_rot = _basis_from_z(sole_dir)

        gunmetal_parts.append(add_faceted_cylinder(
            f"_im_boot_noz_{side}",
            nozzle_p, 0.032 * s, 0.025 * s, 0.018 * s,
            n_rot, mat_gun, segs=12, bevel=0.002, smooth=True,
        ))
        # Glowing cyan-white hot jet throat right inside each boot sole
        cyan_parts.append(add_tapered_curve_mesh(
            f"_im_boot_core_{side}",
            [
                nozzle_p + sole_dir * 0.005,
                nozzle_p + sole_dir * 0.065,
                nozzle_p + sole_dir * 0.135,
            ],
            [0.021 * s, 0.018 * s, 0.005 * s],
            mat_cyan, segs=8, cap_ends=True,
        ))
        boot_anchors[side] = (nozzle_p + sole_dir * (0.008 * s), sole_dir)

    objs = [
        _join_meshes("IM_CrimsonArmorPlates", crimson_parts, mat_red),
        _join_meshes("IM_GoldArmorPlates", gold_parts, mat_gold),
        _join_meshes("IM_GunmetalHardware", gunmetal_parts, mat_gun),
        _join_meshes("IM_GlowingCyan", cyan_parts, mat_cyan, smooth=True),
        _join_meshes("IM_RepulsorFlare", flare_parts, mat_flare, smooth=True),
    ]
    return objs, boot_anchors


def _build_ironman_flight_stand(boot_anchors, mat_exhaust):
    """
    Build an authentic WizKids Hero-Tabletop sweeping S-curved translucent cyan-white &
    amber-core jet-exhaust smoke flight stand curving smoothly from BOTH banked
    boots down into a swirling billow cloud anchored cleanly at z = 0.0!
    """
    pL, dirL = boot_anchors["L"]
    pR, dirR = boot_anchors["R"]

    # Ground confluence cloud center directly beneath Iron Man's mass center for stability
    cloud_c = Vector((0.08, 0.16, 0.055))

    # Left boot sweeping S-curve jet contrail (compact bent leg -> graceful inward S-arc)
    l_pts = _cubic_bezier(
        pL,
        pL + dirL * 0.14 + Vector((-0.05, 0.06, -0.04)),
        Vector((-0.08, 0.28, 0.12)),
        cloud_c + Vector((-0.05, 0.02, 0.01)),
        steps=16,
    )
    l_rads = [
        0.028 + 0.042 * (i / 16.0) ** 0.85 + 0.010 * math.sin(i * 1.1)
        for i in range(len(l_pts))
    ]

    # Right boot long dramatic banking S-curve jet contrail sweeping down & around!
    r_pts = _cubic_bezier(
        pR,
        pR + dirR * 0.20 + Vector((0.06, 0.06, -0.08)),
        Vector((0.36, 0.36, 0.16)),
        cloud_c + Vector((0.06, 0.03, 0.01)),
        steps=18,
    )
    r_rads = [
        0.028 + 0.048 * (i / 18.0) ** 0.85 + 0.011 * math.sin(i * 0.95 + 0.8)
        for i in range(len(r_pts))
    ]

    bm = bmesh.new()
    _bm_add_tube(bm, l_pts, l_rads, segs=12, cap_ends=True, smooth=True)
    _bm_add_tube(bm, r_pts, r_rads, segs=12, cap_ends=True, smooth=True)

    # Secondary swirling vapor ribbon spiraling gracefully around the longer right contrail
    spiral_pts = []
    spiral_rads = []
    for i, mp in enumerate(r_pts):
        t = i / float(len(r_pts) - 1)
        ang = t * math.pi * 3.4
        orb = 0.022 + 0.036 * t
        spiral_pts.append(mp + Vector((math.cos(ang) * orb, math.sin(ang) * orb * 0.75, 0.01 * math.sin(ang))))
        spiral_rads.append(0.012 + 0.020 * t)
    _bm_add_tube(bm, spiral_pts, spiral_rads, segs=7, cap_ends=True, smooth=True)

    # Swirling Hero-Tabletop translucent exhaust billow cloud anchored cleanly at z = 0.0!
    billow_defs = [
        ((0.08, 0.16, 0.068), (0.175, 0.165, 0.085), 1.3),
        ((-0.08, 0.14, 0.056), (0.140, 0.135, 0.072), 2.7),
        ((0.23, 0.22, 0.062), (0.150, 0.140, 0.076), 4.1),
        ((0.02, 0.02, 0.052), (0.145, 0.125, 0.066), 5.6),
        ((0.14, 0.30, 0.058), (0.140, 0.135, 0.072), 7.2),
        ((-0.14, 0.25, 0.048), (0.115, 0.110, 0.058), 8.9),
        ((0.28, 0.10, 0.046), (0.115, 0.110, 0.056), 10.4),
    ]
    for bc, br, seed in billow_defs:
        _bm_add_billow_lobe(bm, bc, br, seed=seed, flat_bottom_z=0.0, subdiv=2)

    # Ensure no lower tube ring pokes below the flat z = 0.0 Hero-Tabletop base footprint
    for v in bm.verts:
        if v.co.z < 0.0:
            v.co.z = 0.0

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new("IM_FlightExhaust")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("IM_FlightExhaust", mesh)
    link_obj(obj)
    obj.data.materials.append(mat_exhaust)
    set_smooth(obj)

    # Vertex-paint blazing amber-white hot exhaust core near boots -> electric cyan-white smoke cloud!
    c_hot_white = hex_to_srgb("#fff7dc")
    c_amber = hex_to_srgb("#ffb042")
    c_cyan_mid = hex_to_srgb("#6ce8ff")
    c_smoke_base = hex_to_srgb("#d4f4ff")

    def paint_exhaust(wpos, wnorm):
        dL = (wpos - pL).length
        dR = (wpos - pR).length
        d_boot = min(dL, dR)
        if d_boot < 0.075:
            return lerp_rgb(c_hot_white, c_amber, d_boot / 0.075)
        elif d_boot < 0.195:
            t = (d_boot - 0.075) / 0.120
            return lerp_rgb(c_amber, c_cyan_mid, t)
        else:
            t_cloud = max(0.0, min(1.0, (0.24 - wpos.z) / 0.24))
            swirl = 0.5 + 0.5 * math.sin(wpos.x * 16.0 + wpos.y * 14.0 - wpos.z * 18.0)
            return lerp_rgb(c_cyan_mid, c_smoke_base, 0.35 + 0.50 * t_cloud * swirl)

    paint_statue_vertex_colors(obj, paint_exhaust, cavity_strength=0.22)
    return obj


def build_hero_ironman(models_dir, mobile_dir):
    """
    Build & dual-export WizKids Hero-Tabletop IRON MAN (Mark-85):
    Dynamic asymmetric mid-flight banking pose elevated above a sweeping S-curved
    translucent cyan-white & amber-core jet-exhaust flight stand, firing a blazing
    right-palm cyan repulsor blast!
    """
    clear_scene()

    s = 1.03
    b = 1.04
    pose = {
        "pelvis_offset": (0.0, 0.0, 0.26),
        "pelvis_rot": (18, -10, -14),
        "spine_rot": (10, 4, -8),
        "chest_rot": (-10, 6, 10),
        "neck_rot": (-4, 0, 2),
        "head_rot": (-12, 4, 12),
        # Asymmetric dynamic flying legs
        "hip_L": (-38, 8, 6),
        "knee_L": 58,
        "ankle_L": (30, 0, 0),
        "hip_R": (20, -10, -6),
        "knee_R": 16,
        "ankle_R": (42, 0, 0),
        # Asymmetric repulsor blast & stabilizer arms
        "shoulder_L": (28, 22, 10),
        "elbow_L": 24,
        "wrist_L": (38, 0, 0),
        "shoulder_R": (-82, -26, -14),
        "elbow_R": 10,
        "wrist_R": (62, 0, 0),
    }

    skel = HeroSkeleton(scale=s, bulk=b, pose=pose)

    # Metallic Mark-85 PBR materials
    mat_armor_statue = make_pbr_mat(
        "IM_ArmorStatue", color_hex="#b5121b",
        metallic=0.88, roughness=0.20, coat=0.55, coat_roughness=0.14,
        use_vertex_color=True, mobile_mat_type=1,
    )
    mat_red = make_pbr_mat(
        "IM_HotRodCrimson", color_hex="#b5121b",
        metallic=0.88, roughness=0.20, coat=0.58, coat_roughness=0.14,
        mobile_mat_type=1,
    )
    mat_gold = make_pbr_mat(
        "IM_BurnishedGold", color_hex="#e5a316",
        metallic=0.92, roughness=0.18, coat=0.52, coat_roughness=0.14,
        mobile_mat_type=1,
    )
    mat_gun = make_pbr_mat(
        "IM_GunmetalJoints", color_hex="#262b34",
        metallic=0.82, roughness=0.34, coat=0.22,
        mobile_mat_type=1,
    )
    mat_cyan = make_pbr_mat(
        "IM_ArcCyanGlow", color_hex="#8cf8ff",
        metallic=0.05, roughness=0.10, coat=0.70,
        emission_hex="#4eeeff", emission_strength=6.2,
        mobile_mat_type=3,
    )
    mat_flare = make_pbr_mat(
        "IM_RepulsorFlareMat", color_hex="#7cf4ff",
        metallic=0.0, roughness=0.12, coat=0.45,
        emission_hex="#4ae8ff", emission_strength=2.8,
        alpha=0.62, mobile_mat_type=4,
    )
    mat_exhaust = make_pbr_mat(
        "IM_ExhaustPlumeMat", color_hex="#a6f0ff",
        metallic=0.0, roughness=0.24, coat=0.35,
        emission_hex="#7ce8ff", emission_strength=0.95,
        alpha=0.68, use_vertex_color=True, mobile_mat_type=4,
    )

    # 1. Seamless anatomical metallic armor statue
    statue = build_anatomical_statue(
        "IM_ArmorStatue",
        skel,
        cfg={
            "musculature": 1.05,
            "lean": 0.98,
            "voxel_size": 0.0068,
            "smooth_iters": 5,
            "decimate_ratio": 0.32,
            "hands": {"L": "open", "R": "open"},
        },
        mat=mat_armor_statue,
    )
    bpy.context.view_layer.update()

    # 2. Mark-85 Hot-Rod Crimson, Burnished Gold & Recessed Dark Gunmetal Vertex Paint
    c_red = hex_to_srgb("#b5121b")
    c_gold = hex_to_srgb("#e5a316")
    c_gun = hex_to_srgb("#252a32")
    c_seam = hex_to_srgb("#14171d")

    def paint_ironman(wpos, wnorm):
        bname, _, _ = skel.closest_bone(wpos)
        bone = skel.b(bname)
        t, rx, fy = bone.world_to_local(wpos)

        if bname == "head":
            # Iconic burnished gold faceplate with brow chevron notch + crimson helmet shell
            brow_top = 0.72 - 0.14 * max(0.0, 1.0 - abs(rx) / (0.028 * s))
            in_face = (fy > 0.026 * s) and (0.06 < t < brow_top) and (abs(rx) < 0.052 * s)
            if in_face:
                # Crisp dark panel border around faceplate perimeter
                if abs(abs(rx) - 0.052 * s) < 0.004 * s or abs(t - brow_top) < 0.022:
                    return c_seam
                return c_gold
            return c_red

        elif bname == "neck":
            # Mechanical ribbed dark gunmetal neck seal with gold collar trim at base
            if t < 0.22:
                return c_gold
            return c_gun

        elif bname == "chest":
            # Hot-rod crimson chest carapace + gold collarbone & side-rib accents + dark seams
            if t > 0.84 and abs(rx) < 0.145 * s and fy > -0.02 * s:
                return c_gold
            # Dark mechanical rib/lat underarm vents
            if abs(rx) > 0.128 * s and t < 0.62:
                return c_gun
            # Subtle central chest gold trim accents flanking Arc Reactor
            if 0.22 < t < 0.42 and 0.048 * s < abs(rx) < 0.098 * s and fy > 0.03 * s:
                return c_gold
            return c_red

        elif bname == "abdomen":
            # Segmented crimson center abs + burnished gold oblique armor + dark gunmetal waist seams!
            if t < 0.14:
                return c_gun
            if abs(t - 0.42) < 0.045 or abs(t - 0.72) < 0.040:
                return c_seam
            if abs(rx) > 0.068 * s:
                return c_gold if fy > -0.02 * s else c_gun
            return c_red

        elif bname == "pelvis":
            # Crimson armored belt/pelvis core + gold hip plates + dark hip flex joints
            if abs(rx) > 0.088 * s and t < 0.55:
                return c_gun
            if 0.50 < t < 0.85 and 0.052 * s < abs(rx) < 0.105 * s:
                return c_gold
            return c_red

        elif bname in ("uarm_L", "uarm_R"):
            # Crimson shoulder cap -> Burnished Gold bicep/tricep sleeves -> Dark gunmetal elbow!
            if t < 0.28:
                return c_red
            elif t < 0.84:
                if abs(t - 0.28) < 0.035:
                    return c_seam
                return c_gold
            return c_gun

        elif bname in ("farm_L", "farm_R"):
            # Dark gunmetal inner elbow -> Hot-Rod Crimson gauntlets + gold wrist cuff trim
            if t < 0.14:
                return c_gun
            if 0.78 < t < 0.88:
                return c_gold
            return c_red

        elif bname in ("hand_L", "hand_R"):
            # Armored crimson repulsor hands with gold knuckle plate accent
            if 0.48 < t < 0.72 and fy < 0.0:
                return c_gold
            return c_red

        elif bname in ("thigh_L", "thigh_R"):
            side_sign = -1.0 if bname.endswith("_L") else 1.0
            outer_rx = side_sign * rx
            # Dark gunmetal hip & knee mechanical hinges + Burnished Gold sculpted thigh plates!
            if t < 0.11 or t > 0.80:
                return c_gun
            # Sleek crimson outer thigh mechanical racing panel
            if outer_rx > 0.034 * s and abs(fy) < 0.032 * s and 0.24 < t < 0.68:
                return c_red
            return c_gold

        elif bname in ("shin_L", "shin_R"):
            # Dark gunmetal knee hinge -> Hot-Rod Crimson greaves + gold calf/shin accent
            if t < 0.13:
                return c_gun
            if 0.13 <= t < 0.25 and fy > 0.015 * s:
                return c_gold
            if 0.76 < t < 0.86:
                return c_gold
            return c_red

        elif bname in ("foot_L", "foot_R"):
            # Crimson jet-thruster boots with dark gunmetal thruster sole rim
            if fy < -0.02 * s and t < 0.25:
                return c_gun
            return c_red

        return c_red

    paint_statue_vertex_colors(statue, paint_ironman, cavity_strength=0.40)

    # 3. Hard-surface faceted Mark-85 overlays, Arc Reactor, eyes, repulsor flares & boot nozzles
    overlay_objs, boot_anchors = _build_ironman_overlays(
        statue, skel, s, b,
        {
            "red": mat_red,
            "gold": mat_gold,
            "gun": mat_gun,
            "cyan": mat_cyan,
            "flare": mat_flare,
        },
    )

    # 4. Sweeping Hero-Tabletop S-curved translucent cyan-white & amber-core jet-exhaust flight stand!
    flight_stand = _build_ironman_flight_stand(boot_anchors, mat_exhaust)

    all_objs = [statue] + overlay_objs + [flight_stand]

    bpy.context.view_layer.update()
    ground_scene_objects(all_objs, target_min_z=0.0)
    export_hero_dual("hero_ironman", all_objs, models_dir, mobile_dir, mobile_target_tris=2050)
