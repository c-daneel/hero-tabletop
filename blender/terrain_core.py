"""
HERO-TABLETOP — Shared Bespoke Map Terrain Sculpting & Visual Audit Engine (Blender 5.2.1)

Provides crisp hard-surface, architectural, organic rock, crystal, vehicle, and mystic
primitive builders plus automated bounds validation and studio audit contact-sheet rendering.

Strict Tabletop Geometry Contract (Blender Z-up -> glTF Y-up):
  - Tile size: 1.0 x 1.0 centered at (0, 0)
  - Elevated platforms ('elev'): z = 0.000 .. EXACT walkable flat top deck at z = 0.440
    (|x|, |y| <= 0.492; central r < 0.44 MUST stay <= 0.444 so miniature bases sit flat!)
  - Blocking obstacles ('block_a' / 'block_b'): z = 0.000 .. 0.62..1.42 (|x|, |y| <= 0.465)
  - Hindering cover ('hind'): z = 0.000 .. 0.14..0.34 (|x|, |y| <= 0.46, low perimeter/cluster)
"""

import math
import os
import random
import bpy
import bmesh
from mathutils import Euler, Matrix, Vector

from sculpt_core import (
    add_faceted_box,
    add_faceted_cylinder,
    add_sculpted_rock_mound,
    add_tapered_curve_mesh,
    clear_scene,
    export_hero_dual,
    hex_to_lin_rgba,
    link_obj,
    make_pbr_mat,
    rot_deg,
    set_smooth,
)

ELEV_TOP_Z = 0.440


def add_torus_ring(name, center, major_r, minor_r, rot_mat3, mat, major_seg=24, minor_seg=10):
    bm = bmesh.new()
    rings = []
    for i in range(major_seg):
        a = 2.0 * math.pi * i / major_seg
        ca, sa = math.cos(a), math.sin(a)
        ring = []
        for j in range(minor_seg):
            b = 2.0 * math.pi * j / minor_seg
            r = major_r + minor_r * math.cos(b)
            pt = Vector((r * ca, r * sa, minor_r * math.sin(b)))
            if rot_mat3 is not None:
                pt = rot_mat3 @ pt
            ring.append(bm.verts.new(pt + Vector(center)))
        rings.append(ring)
    for i in range(major_seg):
        ni = (i + 1) % major_seg
        for j in range(minor_seg):
            nj = (j + 1) % minor_seg
            bm.faces.new((rings[i][j], rings[ni][j], rings[ni][nj], rings[i][nj]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    link_obj(obj)
    obj.data.materials.append(mat)
    set_smooth(obj)
    return obj


def add_sphere_ornament(name, center, radii, rot_mat3, mat, u_segs=14, v_segs=10, smooth=True):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=u_segs, v_segments=v_segs, radius=1.0)
    rx, ry, rz = radii if isinstance(radii, (tuple, list)) else (radii, radii, radii)
    for v in bm.verts:
        p = Vector((v.co.x * rx, v.co.y * ry, v.co.z * rz))
        if rot_mat3 is not None:
            p = rot_mat3 @ p
        v.co = p + Vector(center)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    link_obj(obj)
    obj.data.materials.append(mat)
    if smooth:
        set_smooth(obj)
    return obj


def add_extruded_poly(name, pts_2d, z_bot, z_top, mat, rot_mat3=None, offset=(0, 0, 0), bevel=0.004, smooth=False):
    """Extrude a 2D polygon [(x, y), ...] from z_bot to z_top with crisp chamfered edges."""
    bm = bmesh.new()
    bot_v = [bm.verts.new(Vector((px, py, z_bot))) for px, py in pts_2d]
    top_v = [bm.verts.new(Vector((px, py, z_top))) for px, py in pts_2d]
    n = len(pts_2d)
    bm.faces.new(list(reversed(bot_v)))
    bm.faces.new(top_v)
    for i in range(n):
        ni = (i + 1) % n
        bm.faces.new((bot_v[i], bot_v[ni], top_v[ni], top_v[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if bevel > 0.0:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel, segments=1, affect='EDGES', clamp_overlap=True)
    off_v = Vector(offset)
    if rot_mat3 is not None or off_v.length > 0:
        for v in bm.verts:
            p = rot_mat3 @ v.co if rot_mat3 is not None else v.co
            v.co = p + off_v
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    link_obj(obj)
    obj.data.materials.append(mat)
    if smooth:
        set_smooth(obj)
    return obj


def add_prism_shard(name, base_center, radius, height, rot_mat3, mat, sides=6, tip_ratio=0.22):
    """Faceted crystal / jagged alien stone shard tapering to a sharp chiseled tip."""
    bm = bmesh.new()
    h_shoulder = height * (1.0 - tip_ratio)
    bot_ring = []
    mid_ring = []
    for i in range(sides):
        a = 2.0 * math.pi * i / sides
        r_b = radius * (0.90 + 0.18 * ((i * 3) % 2))
        r_m = radius * (0.76 + 0.14 * ((i + 1) % 2))
        bot_ring.append(bm.verts.new(Vector((math.cos(a) * r_b, math.sin(a) * r_b, 0.0))))
        mid_ring.append(bm.verts.new(Vector((math.cos(a) * r_m, math.sin(a) * r_m, h_shoulder))))
    tip_v = bm.verts.new(Vector((0.0, 0.0, height)))
    bm.faces.new(list(reversed(bot_ring)))
    for i in range(sides):
        ni = (i + 1) % sides
        bm.faces.new((bot_ring[i], bot_ring[ni], mid_ring[ni], mid_ring[i]))
        bm.faces.new((mid_ring[i], mid_ring[ni], tip_v))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bc = Vector(base_center)
    for v in bm.verts:
        p = rot_mat3 @ v.co if rot_mat3 is not None else v.co
        v.co = p + bc
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    link_obj(obj)
    obj.data.materials.append(mat)
    return obj


def add_arch_curve(name, center, radius_x, radius_z, tube_r, mat, start_deg=0.0, end_deg=180.0, segs=14, rot_mat3=None, cross_segs=8):
    """Curved arch / rib / portal span in XZ plane, rotated and placed at center."""
    pts = []
    rads = []
    for i in range(segs + 1):
        t = i / float(segs)
        ang = math.radians(start_deg + t * (end_deg - start_deg))
        p = Vector((math.cos(ang) * radius_x, 0.0, math.sin(ang) * radius_z))
        if rot_mat3 is not None:
            p = rot_mat3 @ p
        pts.append(p + Vector(center))
        rads.append(tube_r if isinstance(tube_r, (int, float)) else tube_r(t))
    return add_tapered_curve_mesh(name, pts, rads, mat, segs=cross_segs, cap_ends=True)


def add_jagged_rock(name, center, radii, mat, seed=1, flat_top_z=None):
    """Chiseled faceted boulder / alien basalt slab with optional flat walkable top."""
    rng = random.Random(seed)
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0)
    rx, ry, rz = radii
    cx, cy, cz = center
    for v in bm.verts:
        n = 0.84 + 0.30 * rng.random()
        px = v.co.x * rx * n + cx
        py = v.co.y * ry * n + cy
        pz = v.co.z * rz * n + cz
        if pz < 0.0:
            pz = 0.0
        if flat_top_z is not None and pz > flat_top_z:
            pz = flat_top_z
        v.co = Vector((px, py, pz))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    link_obj(obj)
    obj.data.materials.append(mat)
    return obj


def _sat_tri_2d_overlap(t1, t2, eps=0.0025):
    for tri in (t1, t2):
        for i in range(3):
            x1, y1 = tri[i]
            x2, y2 = tri[(i + 1) % 3]
            nx, ny = -(y2 - y1), x2 - x1
            nl = math.hypot(nx, ny)
            if nl < 1e-9:
                continue
            nx /= nl
            ny /= nl
            p1 = [u * nx + v * ny for u, v in t1]
            p2 = [u * nx + v * ny for u, v in t2]
            if max(p1) <= min(p2) + eps or max(p2) <= min(p1) + eps:
                return False
    return True


def resolve_coplanar_zfighting(prop_id, objs, kind='block', min_sep=0.0055):
    """
    Mathematically detects and separates any overlapping cross-material coplanar
    or near-coplanar planar face clusters across distinct sub-objects before
    merging/exporting, eliminating Z-fighting on both Desktop Draco GLB and
    Mobile 1mm-quantized meshes.
    """
    mesh_objs = [o for o in objs if o.type == 'MESH' and len(o.data.polygons) > 0]
    if len(mesh_objs) < 2:
        return

    def collect_clusters():
        clusters = []
        for oi, obj in enumerate(mesh_objs):
            mw = obj.matrix_world
            mw_inv_t = mw.inverted_safe().transposed().to_3x3()
            mats = obj.data.materials
            verts_w = [mw @ v.co for v in obj.data.vertices]
            buckets = {}
            for poly in obj.data.polygons:
                if poly.area < 0.00025:
                    continue
                n = (mw_inv_t @ poly.normal)
                if n.length < 1e-8:
                    continue
                n.normalize()
                # Skip hidden ground underside faces
                v_ids = list(poly.vertices)
                pts = [verts_w[vi] for vi in v_ids]
                d = n.dot(pts[0])
                if n.z < -0.7 and max(p.z for p in pts) <= 0.004:
                    continue
                mat_name = mats[poly.material_index].name if poly.material_index < len(mats) and mats[poly.material_index] else f"__none_{oi}"
                key = (round(n.x * 20), round(n.y * 20), round(n.z * 20), round(d * 400), mat_name)
                b = buckets.get(key)
                if b is None:
                    b = {
                        'oi': oi,
                        'obj': obj,
                        'mat': mat_name,
                        'n': n.copy(),
                        'd': d,
                        'area': 0.0,
                        'tris': [],
                        'v_set': set(),
                        'mn': [999.0, 999.0, 999.0],
                        'mx': [-999.0, -999.0, -999.0],
                    }
                    buckets[key] = b
                b['area'] += poly.area
                b['v_set'].update(v_ids)
                for p in pts:
                    for k in range(3):
                        if p[k] < b['mn'][k]:
                            b['mn'][k] = p[k]
                        if p[k] > b['mx'][k]:
                            b['mx'][k] = p[k]
                # Fan-triangulate polygon
                for ti in range(1, len(pts) - 1):
                    b['tris'].append((pts[0], pts[ti], pts[ti + 1]))
            clusters.extend(buckets.values())
        return clusters

    total_fixes = 0
    for _pass in range(4):
        clusters = collect_clusters()
        moved_this_pass = 0
        for a in range(len(clusters)):
            ca = clusters[a]
            na = ca['n']
            ax = 0 if abs(na.x) >= abs(na.y) and abs(na.x) >= abs(na.z) else (1 if abs(na.y) >= abs(na.z) else 2)
            keep = [k for k in range(3) if k != ax]
            for b in range(a + 1, len(clusters)):
                cb = clusters[b]
                if ca['oi'] == cb['oi'] or ca['mat'] == cb['mat']:
                    continue
                if na.dot(cb['n']) < 0.992:
                    continue
                diff = abs(ca['d'] - cb['d'])
                if diff >= min_sep - 0.0002:
                    continue
                # Fast 2D bbox check
                if min(ca['mx'][keep[0]], cb['mx'][keep[0]]) - max(ca['mn'][keep[0]], cb['mn'][keep[0]]) <= 0.004:
                    continue
                if min(ca['mx'][keep[1]], cb['mx'][keep[1]]) - max(ca['mn'][keep[1]], cb['mn'][keep[1]]) <= 0.004:
                    continue
                # Exact 2D SAT triangle-triangle overlap check
                overlaps = False
                for t1 in ca['tris']:
                    t1_2d = [(p[keep[0]], p[keep[1]]) for p in t1]
                    for t2 in cb['tris']:
                        t2_2d = [(p[keep[0]], p[keep[1]]) for p in t2]
                        if _sat_tri_2d_overlap(t1_2d, t2_2d):
                            overlaps = True
                            break
                    if overlaps:
                        break
                if not overlaps:
                    continue

                # Separate detail cluster cleanly from base cluster along outward normal
                if ca['area'] < cb['area'] * 0.85:
                    detail, base = ca, cb
                elif cb['area'] < ca['area'] * 0.85:
                    detail, base = cb, ca
                else:
                    detail, base = (cb, ca) if cb['oi'] > ca['oi'] else (ca, cb)

                shift_n = base['n']
                needed = (base['d'] + min_sep) - detail['d']
                if needed <= 0.0:
                    continue

                # Clamp top of elevated platform strictly below miniature base elevation (0.450)
                if kind == 'elev' and shift_n.z > 0.9 and detail['d'] + needed > 0.4485:
                    recess = (detail['d'] + needed) - 0.4485
                    up_shift = max(0.0, needed - recess)
                    if up_shift > 0.0001:
                        mw_inv = detail['obj'].matrix_world.inverted_safe().to_3x3()
                        local_d = mw_inv @ (shift_n * up_shift)
                        for vi in detail['v_set']:
                            detail['obj'].data.vertices[vi].co += local_d
                        detail['d'] += up_shift
                    if recess > 0.0001:
                        mw_inv_b = base['obj'].matrix_world.inverted_safe().to_3x3()
                        local_b = mw_inv_b @ (-shift_n * recess)
                        for vi in base['v_set']:
                            base['obj'].data.vertices[vi].co += local_b
                        base['d'] -= recess
                else:
                    mw_inv = detail['obj'].matrix_world.inverted_safe().to_3x3()
                    local_d = mw_inv @ (shift_n * needed)
                    for vi in detail['v_set']:
                        detail['obj'].data.vertices[vi].co += local_d
                    detail['d'] += needed

                moved_this_pass += 1
                total_fixes += 1

        if moved_this_pass == 0:
            break
        for o in mesh_objs:
            o.data.update()

    if total_fixes > 0:
        print(f"  [Z-FIGHT RESOLVED] {prop_id}: separated {total_fixes} coplanar cluster pair(s)")


def validate_and_export_terrain(prop_id, objs, models_dir, mobile_dir, kind='block', mobile_target_tris=240):
    """Verify strict tabletop footprint & height bounds, resolve any coplanar Z-fighting, then dual-export GLB + Mobile JSON."""
    bpy.context.view_layer.update()
    resolve_coplanar_zfighting(prop_id, objs, kind=kind, min_sep=0.0055)
    bpy.context.view_layer.update()
    min_x = min_y = min_z = 999.0
    max_x = max_y = max_z = -999.0
    center_max_z = -999.0
    for o in objs:
        if o.type != 'MESH':
            continue
        mw = o.matrix_world
        for v in o.data.vertices:
            p = mw @ v.co
            min_x = min(min_x, p.x)
            max_x = max(max_x, p.x)
            min_y = min(min_y, p.y)
            max_y = max(max_y, p.y)
            min_z = min(min_z, p.z)
            max_z = max(max_z, p.z)
            if math.hypot(p.x, p.y) < 0.39:
                center_max_z = max(center_max_z, p.z)

    # Auto-clamp subtle XY overhang cleanly inside tile bounds if needed
    max_xy = max(abs(min_x), abs(max_x), abs(min_y), abs(max_y))
    lim_xy = 0.495 if kind == 'elev' else 0.470
    if max_xy > lim_xy + 0.005:
        s = lim_xy / max_xy
        for o in objs:
            if o.type != 'MESH':
                continue
            for v in o.data.vertices:
                v.co.x *= s
                v.co.y *= s
        print(f"  [CLAMP XY] {prop_id}: {max_xy:.3f} -> {lim_xy:.3f}")

    if kind == 'elev':
        if abs(center_max_z - ELEV_TOP_Z) > 0.015:
            print(f"  [WARN ELEV Z] {prop_id}: center_max_z={center_max_z:.3f} (target {ELEV_TOP_Z:.3f})")

    print(
        f"[TERRAIN] {prop_id:30s} kind={kind:6s} "
        f"X=[{min_x:+.2f},{max_x:+.2f}] Y=[{min_y:+.2f},{max_y:+.2f}] Z=[{min_z:+.2f},{max_z:+.2f}]"
    )
    export_hero_dual(prop_id, objs, models_dir, mobile_dir, mobile_target_tris=mobile_target_tris)


def render_terrain_audit_sheet(models_dir, map_rows, out_png_path):
    """
    Render a studio tabletop inspection grid of all exported terrain .glb props in this group.
    map_rows: list of (map_name, [elev_id, block_a_id, block_b_id, hind_id])
    """
    clear_scene()
    scene = bpy.context.scene
    scene.render.engine = 'BLENDER_EEVEE'
    if hasattr(scene, 'eevee') and hasattr(scene.eevee, 'taa_render_samples'):
        scene.eevee.taa_render_samples = 24
    scene.view_settings.view_transform = 'Standard'
    scene.view_settings.look = 'None'

    n_rows = len(map_rows)
    n_cols = 4
    scene.render.resolution_x = 1600
    scene.render.resolution_y = max(540, 440 * n_rows)
    scene.render.image_settings.file_format = 'PNG'
    scene.render.filepath = out_png_path

    # Clean dark studio backdrop
    world = bpy.data.worlds.new("TerrainAuditWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.045, 0.06, 0.095, 1.0)
        bg.inputs["Strength"].default_value = 0.9

    # Crisp 3-point lighting
    def _light(name, ltype, energy, color, loc, rot_eul, size=4.0):
        ld = bpy.data.lights.new(name, type=ltype)
        ld.energy = energy
        ld.color = color
        if ltype == 'AREA':
            ld.size = size
        lo = bpy.data.objects.new(name, ld)
        link_obj(lo, loc=loc, rot=rot_eul)

    _light("KeySun", 'SUN', 2.8, (1.0, 0.97, 0.92), (0, 0, 8), (math.radians(46), math.radians(15), math.radians(-30)))
    _light("FillArea", 'AREA', 240.0, (0.78, 0.88, 1.0), (-6.0, -5.0, 5.0), (math.radians(52), 0, math.radians(-35)), size=6.0)
    _light("RimArea", 'AREA', 260.0, (0.65, 0.85, 1.0), (4.0, 6.0, 4.5), (math.radians(-50), 0, math.radians(150)), size=6.0)

    spacing_x = 1.68
    spacing_y = 1.75
    m_tile_a = make_pbr_mat("AuditTileA", "#1e293b", roughness=0.72)
    m_tile_b = make_pbr_mat("AuditTileB", "#263449", roughness=0.72)
    m_trim = make_pbr_mat("AuditTrim", "#f59e0b", metallic=0.6, roughness=0.32)

    cx_mid = (n_cols - 1) * spacing_x * 0.5
    cy_mid = (n_rows - 1) * spacing_y * 0.5

    for r_idx, (map_name, prop_ids) in enumerate(map_rows):
        for c_idx, pid in enumerate(prop_ids):
            gx = c_idx * spacing_x - cx_mid
            gy = (n_rows - 1 - r_idx) * spacing_y - cy_mid

            # Crisp 1.0x1.0 tile plinth marker beneath each prop so footprint & height read instantly!
            add_faceted_box(
                f"Pad_{r_idx}_{c_idx}",
                Vector((gx, gy, -0.025)),
                (1.0, 1.0, 0.05),
                None,
                m_tile_a if (r_idx + c_idx) % 2 == 0 else m_tile_b,
                bevel=0.004,
            )
            add_faceted_box(
                f"PadRim_{r_idx}_{c_idx}",
                Vector((gx, gy, -0.048)),
                (1.04, 1.04, 0.014),
                None,
                m_trim,
                bevel=0.002,
            )

            glb_path = os.path.join(models_dir, f"{pid}.glb")
            if not os.path.exists(glb_path):
                continue
            before = set(bpy.data.objects)
            bpy.ops.import_scene.gltf(filepath=glb_path)
            imported = [o for o in bpy.data.objects if o not in before]
            roots = [o for o in imported if o.parent is None]
            for rt in roots:
                rt.location = Vector((gx, gy, 0.0))

    # Orthographic 3/4 isometric tabletop audit camera framing all rows cleanly!
    cam_d = bpy.data.cameras.new("AuditCam")
    cam_d.type = 'ORTHO'
    cam_d.ortho_scale = max(n_cols * spacing_x * 1.12, n_rows * spacing_y * 1.38)
    cam_o = bpy.data.objects.new("AuditCam", cam_d)
    link_obj(cam_o)
    cam_pos = Vector((0.0, -9.5, 7.6))
    target = Vector((0.0, 0.0, 0.35))
    cam_o.location = cam_pos
    cam_o.rotation_euler = (target - cam_pos).to_track_quat('-Z', 'Y').to_euler()
    scene.camera = cam_o

    os.makedirs(os.path.dirname(out_png_path), exist_ok=True)
    bpy.ops.render.render(write_still=True)
    print(f"[TERRAIN AUDIT SHEET] {out_png_path}")
