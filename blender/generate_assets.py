"""
HERO-TABLETOP — Procedural 3D Miniature & Tabletop Terrain Sculpting Pipeline
Runs headless in Blender 5.2.1 to sculpt, shade, articulate, and export .glb assets.
All models are authored facing Blender -Y so glTF Y-up export faces Three.js +Z.
"""

import math
import os
import sys
import bpy
import bmesh
from mathutils import Matrix, Vector


# ---------------------------------------------------------------------------
# Scene & Material Utilities (Blender 5.2.1 Principled BSDF Compatible)
# ---------------------------------------------------------------------------

def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = 'METRIC'
    scene.unit_settings.scale_length = 1.0


def srgb_to_linear(c):
    if c <= 0.04045:
        return c / 12.92
    return ((c + 0.055) / 1.055) ** 2.4


def hex_to_rgba(hex_str, alpha=1.0):
    h = hex_str.lstrip('#')
    r = srgb_to_linear(int(h[0:2], 16) / 255.0)
    g = srgb_to_linear(int(h[2:4], 16) / 255.0)
    b = srgb_to_linear(int(h[4:6], 16) / 255.0)
    return (r, g, b, alpha)


def make_material(
    name,
    color_hex,
    metallic=0.08,
    roughness=0.36,
    coat=0.28,
    coat_roughness=0.20,
    emission_hex=None,
    emission_strength=0.0,
    sheen=0.0,
    alpha=1.0,
):
    mat = bpy.data.materials.new(name=name)
    if not mat.node_tree:
        mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    if bsdf is None:
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = hex_to_rgba(color_hex)
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = coat
    if "Coat Roughness" in bsdf.inputs:
        bsdf.inputs["Coat Roughness"].default_value = coat_roughness
    if "Sheen Weight" in bsdf.inputs:
        bsdf.inputs["Sheen Weight"].default_value = sheen
    if emission_hex and emission_strength > 0.0:
        bsdf.inputs["Emission Color"].default_value = hex_to_rgba(emission_hex)
        bsdf.inputs["Emission Strength"].default_value = emission_strength
    if alpha < 0.999:
        if "Alpha" in bsdf.inputs:
            bsdf.inputs["Alpha"].default_value = alpha
        if hasattr(mat, "blend_method"):
            try:
                mat.blend_method = 'BLEND'
            except Exception:
                pass
        if hasattr(mat, "surface_render_method"):
            try:
                mat.surface_render_method = 'BLENDED'
            except Exception:
                pass
    return mat


def link_obj(obj, parent=None, location=(0.0, 0.0, 0.0), rotation=(0.0, 0.0, 0.0)):
    bpy.context.scene.collection.objects.link(obj)
    if parent is not None:
        obj.parent = parent
    obj.location = location
    obj.rotation_euler = rotation
    return obj


def make_empty(name, parent=None, location=(0.0, 0.0, 0.0), rotation=(0.0, 0.0, 0.0)):
    empty = bpy.data.objects.new(name, None)
    empty.empty_display_size = 0.05
    return link_obj(empty, parent=parent, location=location, rotation=rotation)


def finalize_mesh(
    bm,
    name,
    mat,
    parent=None,
    location=(0.0, 0.0, 0.0),
    rotation=(0.0, 0.0, 0.0),
    subsurf=0,
    bevel=0.0,
    solidify=0.0,
    smooth=True,
):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    link_obj(obj, parent=parent, location=location, rotation=rotation)
    if mat is not None:
        obj.data.materials.append(mat)

    if solidify != 0.0:
        mod_sol = obj.modifiers.new("Solidify", 'SOLIDIFY')
        mod_sol.thickness = abs(solidify)
        mod_sol.offset = 0.0 if solidify > 0 else 1.0

    if bevel > 0.0:
        mod_b = obj.modifiers.new("Bevel", 'BEVEL')
        mod_b.width = bevel
        mod_b.segments = 2
        mod_b.limit_method = 'ANGLE'
        mod_b.angle_limit = math.radians(32)
        mod_b.use_clamp_overlap = True

    if subsurf > 0:
        mod_s = obj.modifiers.new("Subsurf", 'SUBSURF')
        mod_s.levels = subsurf
        mod_s.render_levels = subsurf

    if obj.modifiers:
        bpy.context.view_layer.objects.active = obj
        obj.select_set(True)
        for mod in list(obj.modifiers):
            bpy.ops.object.modifier_apply(modifier=mod.name)
        obj.select_set(False)

    if smooth:
        for poly in obj.data.polygons:
            poly.use_smooth = True
    return obj


# ---------------------------------------------------------------------------
# Sculpting Primitives — Comic-Book Anatomy, Curves, Shells & Capes
# ---------------------------------------------------------------------------

def add_loft(
    name,
    rings,
    mat,
    parent=None,
    segments=18,
    cap_ends=True,
    subsurf=1,
    location=(0.0, 0.0, 0.0),
    rotation=(0.0, 0.0, 0.0),
    smooth=True,
):
    """Build a smooth organic loft along Z. Each ring is (z, rx, ry) or (z, rx, ry, ox, oy)."""
    bm = bmesh.new()
    vert_rings = []
    for ring in rings:
        if len(ring) == 3:
            z, rx, ry = ring
            ox, oy = 0.0, 0.0
        else:
            z, rx, ry, ox, oy = ring
        rx = max(rx, 0.0015)
        ry = max(ry, 0.0015)
        ring_verts = []
        for i in range(segments):
            ang = (2.0 * math.pi * i) / segments
            vx = ox + math.cos(ang) * rx
            vy = oy + math.sin(ang) * ry
            ring_verts.append(bm.verts.new((vx, vy, z)))
        vert_rings.append(ring_verts)

    for r_idx in range(len(vert_rings) - 1):
        r0 = vert_rings[r_idx]
        r1 = vert_rings[r_idx + 1]
        for i in range(segments):
            ni = (i + 1) % segments
            bm.faces.new((r0[i], r0[ni], r1[ni], r1[i]))

    if cap_ends and len(vert_rings) >= 2:
        bm.faces.new(list(reversed(vert_rings[0])))
        bm.faces.new(vert_rings[-1])

    return finalize_mesh(
        bm, name, mat, parent=parent, location=location, rotation=rotation,
        subsurf=subsurf, smooth=smooth,
    )


def _eval_ring_point(ring, ang):
    """Evaluate exact (x, y) on an anatomical sculpted ring for angle ang (-pi/2 = front -Y)."""
    rx = max(ring["rx"], 0.0015)
    ry = max(ring["ry"], 0.0015)
    ox = ring.get("ox", 0.0)
    oy = ring.get("oy", 0.0)
    pec = ring.get("pec", 0.0)
    ab = ring.get("ab", 0.0)
    lat = ring.get("lat", 0.0)
    trap = ring.get("trap", 0.0)
    quad = ring.get("quad", 0.0)
    calf = ring.get("calf", 0.0)
    bicep = ring.get("bicep", 0.0)
    jaw = ring.get("jaw", 0.0)
    brow = ring.get("brow", 0.0)
    cheek = ring.get("cheek", 0.0)
    snout = ring.get("snout", 0.0)
    armor_facet = ring.get("armor_facet", 0.0)

    ca = math.cos(ang)
    sa = math.sin(ang)
    front = max(0.0, -sa)
    back = max(0.0, sa)
    abs_ca = abs(ca)
    sgn_x = 1.0 if ca >= 0.0 else -1.0

    vx = ox + ca * rx
    vy = oy + sa * ry

    if pec != 0.0 and front > 0.0:
        pec_lobe = (front ** 1.25) * (math.sin(min(1.0, abs_ca * 1.15) * math.pi) ** 1.4)
        sternum_dip = -0.30 * (front ** 3.5) * math.exp(-((ca / 0.20) ** 2))
        vy -= pec * (pec_lobe + sternum_dip)

    if ab != 0.0 and front > 0.0:
        ab_lobe = (front ** 1.5) * (
            math.exp(-(((abs_ca - 0.25) / 0.16) ** 2))
            - 0.32 * math.exp(-((ca / 0.10) ** 2))
        )
        vy -= ab * ab_lobe

    if lat != 0.0 and back > 0.0:
        lat_wing = (back ** 1.15) * math.exp(-(((abs_ca - 0.60) / 0.30) ** 2))
        spine_dip = -0.35 * (back ** 3.0) * math.exp(-((ca / 0.18) ** 2))
        vy += lat * (lat_wing + spine_dip)
        vx += sgn_x * lat * 0.42 * lat_wing

    if trap != 0.0 and back > 0.0:
        trap_mound = (back ** 1.4) * math.exp(-(((abs_ca - 0.32) / 0.34) ** 2))
        vy += trap * trap_mound

    if quad != 0.0:
        if front > 0.0:
            q_lobe = (front ** 1.35) * (0.75 + 0.35 * math.exp(-(((abs_ca - 0.45) / 0.32) ** 2)))
            vy -= quad * q_lobe
        if back > 0.0:
            vy += quad * 0.35 * (back ** 1.6)

    if calf != 0.0:
        if back > 0.0:
            c_lobe = (back ** 1.35) * (0.8 + 0.25 * math.exp(-(((abs_ca - 0.38) / 0.28) ** 2)))
            vy += calf * c_lobe
        if front > 0.0:
            shin_crest = (front ** 3.0) * math.exp(-((ca / 0.25) ** 2))
            vy -= calf * 0.22 * shin_crest

    if bicep != 0.0:
        if front > 0.0:
            vy -= bicep * (front ** 1.6)
        if back > 0.0:
            vy += bicep * 0.72 * (back ** 1.5)

    if jaw != 0.0:
        jaw_corner = math.exp(-(((abs_ca - 0.66) / 0.22) ** 2)) * max(0.0, 0.35 - sa)
        chin_front = math.exp(-((ca / 0.24) ** 2)) * (front ** 2.2)
        vx += sgn_x * jaw * 0.011 * jaw_corner
        vy -= jaw * (0.011 * chin_front + 0.005 * jaw_corner)

    if brow > 0.0 and front > 0.0:
        brow_bar = (front ** 2.0) * math.exp(-((ca / 0.62) ** 2))
        vy -= brow * 0.012 * brow_bar
    elif brow < 0.0 and front > 0.0:
        eye_hollow = (front ** 2.2) * math.exp(-(((abs_ca - 0.38) / 0.19) ** 2))
        vy += (-brow) * 0.012 * eye_hollow

    if cheek != 0.0 and front > 0.0:
        zygoma = (front ** 1.4) * math.exp(-(((abs_ca - 0.58) / 0.20) ** 2))
        vx += sgn_x * cheek * 0.008 * zygoma
        vy -= cheek * 0.006 * zygoma

    if snout != 0.0 and front > 0.0:
        snout_push = (front ** 1.8) * math.exp(-((ca / 0.58) ** 2))
        vy -= snout * snout_push

    if armor_facet != 0.0:
        k = 1.0 + armor_facet * math.cos(4.0 * ang)
        vx = ox + (vx - ox) * k
        vy = oy + (vy - oy) * k

    return vx, vy


def eval_loft_surface_y(rings, x, z, front=True, push=0.0):
    """
    Evaluate exact Y coordinate on a sculpted loft surface at (x, z) so emblems,
    web lines, armor discs, and chains hug muscular anatomy with millimeter precision.
    """
    if z <= rings[0]["z"]:
        r_interp = rings[0]
    elif z >= rings[-1]["z"]:
        r_interp = rings[-1]
    else:
        r_interp = rings[-1]
        for i in range(len(rings) - 1):
            z0 = rings[i]["z"]
            z1 = rings[i + 1]["z"]
            if z0 <= z <= z1:
                t = (z - z0) / max(z1 - z0, 1e-6)
                r0, r1 = rings[i], rings[i + 1]
                keys = set(r0.keys()) | set(r1.keys())
                r_interp = {}
                for k in keys:
                    r_interp[k] = r0.get(k, 0.0) * (1.0 - t) + r1.get(k, 0.0) * t
                break

    rx = max(r_interp["rx"], 0.002)
    ox = r_interp.get("ox", 0.0)
    ca = max(-0.96, min(0.96, (x - ox) / rx))
    ang = -math.acos(ca) if front else math.acos(ca)
    _, vy = _eval_ring_point(r_interp, ang)
    return (vy - push) if front else (vy + push)


def add_sculpted_loft(
    name,
    rings,
    mat,
    parent=None,
    segments=28,
    cap_ends=True,
    subsurf=1,
    location=(0.0, 0.0, 0.0),
    rotation=(0.0, 0.0, 0.0),
    smooth=True,
):
    """Build a high-definition comic-book anatomical loft along Z from sculpted ring specs."""
    bm = bmesh.new()
    vert_rings = []
    for ring in rings:
        z = ring["z"]
        ring_verts = []
        for i in range(segments):
            ang = (2.0 * math.pi * i) / segments
            vx, vy = _eval_ring_point(ring, ang)
            ring_verts.append(bm.verts.new((vx, vy, z)))
        vert_rings.append(ring_verts)

    for r_idx in range(len(vert_rings) - 1):
        r0 = vert_rings[r_idx]
        r1 = vert_rings[r_idx + 1]
        for i in range(segments):
            ni = (i + 1) % segments
            bm.faces.new((r0[i], r0[ni], r1[ni], r1[i]))

    if cap_ends and len(vert_rings) >= 2:
        bm.faces.new(list(reversed(vert_rings[0])))
        bm.faces.new(vert_rings[-1])

    return finalize_mesh(
        bm, name, mat, parent=parent, location=location, rotation=rotation,
        subsurf=subsurf, smooth=smooth,
    )


def add_tube_along_curve(
    name,
    points,
    mat,
    parent=None,
    segments=10,
    cap_ends=True,
    subsurf=0,
    location=(0.0, 0.0, 0.0),
    rotation=(0.0, 0.0, 0.0),
    smooth=True,
):
    """
    Sweep a circular or elliptical cross-section smoothly along a 3D curve
    using twist-free parallel transport framing.
    Each entry in points is (x, y, z, r) or (x, y, z, rx, ry).
    """
    if len(points) < 2:
        return None
    pts = []
    radii = []
    for p in points:
        v = Vector((p[0], p[1], p[2]))
        if pts and (v - pts[-1]).length < 1e-5:
            continue
        pts.append(v)
        if len(p) >= 5:
            radii.append((max(p[3], 0.0012), max(p[4], 0.0012)))
        else:
            r = max(p[3], 0.0012)
            radii.append((r, r))
    if len(pts) < 2:
        return None

    n_pts = len(pts)
    tangents = []
    for i in range(n_pts):
        if i == 0:
            t = pts[1] - pts[0]
        elif i == n_pts - 1:
            t = pts[-1] - pts[-2]
        else:
            t = (pts[i + 1] - pts[i]).normalized() + (pts[i] - pts[i - 1]).normalized()
            if t.length < 1e-5:
                t = pts[i + 1] - pts[i]
        tangents.append(t.normalized())

    t0 = tangents[0]
    ref = Vector((0.0, 0.0, 1.0)) if abs(t0.z) < 0.92 else Vector((1.0, 0.0, 0.0))
    cur_n = t0.cross(ref).normalized()
    cur_b = t0.cross(cur_n).normalized()
    frames = [(cur_n, cur_b)]
    cur_t = t0

    for i in range(1, n_pts):
        nxt_t = tangents[i]
        axis = cur_t.cross(nxt_t)
        dot_val = max(-1.0, min(1.0, cur_t.dot(nxt_t)))
        if axis.length > 1e-5:
            ang = math.acos(dot_val)
            rot_m = Matrix.Rotation(ang, 3, axis.normalized())
            cur_n = (rot_m @ cur_n).normalized()
        cur_n = cur_n - nxt_t * cur_n.dot(nxt_t)
        if cur_n.length < 1e-5:
            ref = Vector((0.0, 0.0, 1.0)) if abs(nxt_t.z) < 0.92 else Vector((1.0, 0.0, 0.0))
            cur_n = nxt_t.cross(ref).normalized()
        else:
            cur_n.normalize()
        cur_b = nxt_t.cross(cur_n).normalized()
        frames.append((cur_n, cur_b))
        cur_t = nxt_t

    bm = bmesh.new()
    vert_rings = []
    for i in range(n_pts):
        p = pts[i]
        rx, ry = radii[i]
        n_vec, b_vec = frames[i]
        ring = []
        for s in range(segments):
            ang = (2.0 * math.pi * s) / segments
            off = n_vec * (math.cos(ang) * rx) + b_vec * (math.sin(ang) * ry)
            ring.append(bm.verts.new(p + off))
        vert_rings.append(ring)

    for r_idx in range(len(vert_rings) - 1):
        r0 = vert_rings[r_idx]
        r1 = vert_rings[r_idx + 1]
        for s in range(segments):
            ns = (s + 1) % segments
            bm.faces.new((r0[s], r0[ns], r1[ns], r1[s]))

    if cap_ends:
        bm.faces.new(list(reversed(vert_rings[0])))
        bm.faces.new(vert_rings[-1])

    return finalize_mesh(
        bm, name, mat, parent=parent, location=location, rotation=rotation,
        subsurf=subsurf, smooth=smooth,
    )


def add_surface_grid(
    name,
    grid_pts,
    mat,
    parent=None,
    thickness=0.008,
    subsurf=1,
    location=(0.0, 0.0, 0.0),
    rotation=(0.0, 0.0, 0.0),
    smooth=True,
):
    """Build a sculpted thickened curved shell from a 2D grid of (x, y, z) points."""
    bm = bmesh.new()
    rows = len(grid_pts)
    cols = len(grid_pts[0])
    vgrid = []
    for r in range(rows):
        vrow = []
        for c in range(cols):
            vrow.append(bm.verts.new(grid_pts[r][c]))
        vgrid.append(vrow)

    for r in range(rows - 1):
        for c in range(cols - 1):
            bm.faces.new((vgrid[r][c], vgrid[r][c + 1], vgrid[r + 1][c + 1], vgrid[r + 1][c]))

    return finalize_mesh(
        bm, name, mat, parent=parent, location=location, rotation=rotation,
        solidify=thickness, subsurf=subsurf, smooth=smooth,
    )


def add_box(
    name,
    size,
    mat,
    parent=None,
    location=(0.0, 0.0, 0.0),
    rotation=(0.0, 0.0, 0.0),
    bevel=0.01,
    subsurf=0,
    smooth=True,
):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    sx, sy, sz = size
    bmesh.ops.scale(bm, vec=(sx, sy, sz), verts=bm.verts)
    return finalize_mesh(
        bm, name, mat, parent=parent, location=location, rotation=rotation,
        bevel=bevel, subsurf=subsurf, smooth=smooth,
    )


def add_cylinder(
    name,
    radius1,
    radius2,
    depth,
    mat,
    parent=None,
    segments=20,
    location=(0.0, 0.0, 0.0),
    rotation=(0.0, 0.0, 0.0),
    bevel=0.0,
    subsurf=0,
    smooth=True,
):
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=segments,
        radius1=max(radius1, 0.001),
        radius2=max(radius2, 0.001),
        depth=depth,
    )
    return finalize_mesh(
        bm, name, mat, parent=parent, location=location, rotation=rotation,
        bevel=bevel, subsurf=subsurf, smooth=smooth,
    )


def add_sphere(
    name,
    radius,
    mat,
    parent=None,
    scale=(1.0, 1.0, 1.0),
    location=(0.0, 0.0, 0.0),
    rotation=(0.0, 0.0, 0.0),
    segments=18,
    rings=12,
):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=segments, v_segments=rings, radius=radius)
    if scale != (1.0, 1.0, 1.0):
        bmesh.ops.scale(bm, vec=scale, verts=bm.verts)
    return finalize_mesh(bm, name, mat, parent=parent, location=location, rotation=rotation, smooth=True)


def add_torus(
    name,
    major_r,
    minor_r,
    mat,
    parent=None,
    major_seg=26,
    minor_seg=10,
    location=(0.0, 0.0, 0.0),
    rotation=(0.0, 0.0, 0.0),
):
    bm = bmesh.new()
    rings = []
    for i in range(major_seg):
        theta = 2.0 * math.pi * i / major_seg
        ct, st = math.cos(theta), math.sin(theta)
        ring = []
        for j in range(minor_seg):
            phi = 2.0 * math.pi * j / minor_seg
            cp, sp = math.cos(phi), math.sin(phi)
            r = major_r + minor_r * cp
            ring.append(bm.verts.new((r * ct, r * st, minor_r * sp)))
        rings.append(ring)

    for i in range(major_seg):
        ni = (i + 1) % major_seg
        for j in range(minor_seg):
            nj = (j + 1) % minor_seg
            bm.faces.new((rings[i][j], rings[ni][j], rings[ni][nj], rings[i][nj]))

    return finalize_mesh(bm, name, mat, parent=parent, location=location, rotation=rotation, smooth=True)


def add_cape(
    name,
    mat,
    parent,
    top_width=0.28,
    bottom_width=0.52,
    length=0.68,
    flare_back=0.25,
    wave_amp=0.026,
    thickness=0.014,
    shoulder_wrap_amt=0.085,
    collar_lift=0.0,
    jagged=False,
    location=(0.0, 0.0, 0.0),
    rotation=(0.0, 0.0, 0.0),
):
    """Build a pleated, billowing comic-book hero cape attached cleanly at CapePivot (0, 0, 0)."""
    bm = bmesh.new()
    rows = 10
    cols = 13
    grid = []
    for r in range(rows):
        t = r / (rows - 1)
        w = top_width + (bottom_width - top_width) * (t ** 0.85)
        y_back = flare_back * (t ** 1.25) + 0.032 * math.sin(t * math.pi)
        z = -length * t
        row_verts = []
        for c in range(cols):
            u = (c / (cols - 1)) * 2.0 - 1.0
            x = u * (w * 0.5)
            s_wrap = -shoulder_wrap_amt * ((1.0 - t) ** 1.45) * (u * u)
            pleat = wave_amp * (t ** 0.80) * math.cos(u * math.pi * 2.5)
            arch_billow = 0.024 * t * (1.0 - u * u)
            z_off = -0.026 * (1.0 - t) * (u * u)
            if collar_lift > 0.0 and r == 0:
                z_off += collar_lift * (1.0 - 0.65 * (u * u))
            if jagged and r == rows - 1:
                z_off += -0.055 if (c % 2 == 0) else 0.022
            row_verts.append(bm.verts.new((x, y_back + s_wrap + pleat + arch_billow, z + z_off)))
        grid.append(row_verts)

    for r in range(rows - 1):
        for c in range(cols - 1):
            bm.faces.new((grid[r][c], grid[r][c + 1], grid[r + 1][c + 1], grid[r + 1][c]))

    return finalize_mesh(
        bm, name, mat, parent=parent, location=location, rotation=rotation,
        solidify=thickness, subsurf=1, smooth=True,
    )


def add_sculpted_pauldron(name, mat, parent, sign=1.0, scale_xyz=(1.0, 1.0, 1.0), location=(0.0, 0.0, 0.0), style="ironman"):
    """Build sleek comic armor shoulder shells (Mark armor or Latverian riveted steel)."""
    sx, sy, sz = scale_xyz
    if style == "ironman":
        add_loft(
            f"{name}_Shell",
            [
                (-0.044 * sz, 0.056 * sx, 0.058 * sy, sign * 0.015 * sx, 0.0),
                (0.002 * sz, 0.068 * sx, 0.070 * sy, sign * 0.012 * sx, 0.0),
                (0.038 * sz, 0.058 * sx, 0.060 * sy, sign * 0.002 * sx, 0.0),
                (0.054 * sz, 0.026 * sx, 0.030 * sy, sign * -0.012 * sx, 0.0),
            ],
            mat,
            parent=parent,
            segments=20,
            location=location,
            subsurf=1,
        )
    elif style == "doom":
        add_loft(
            f"{name}_Upper",
            [
                (-0.022 * sz, 0.068 * sx, 0.072 * sy, sign * 0.020 * sx, 0.0),
                (0.018 * sz, 0.076 * sx, 0.078 * sy, sign * 0.014 * sx, 0.0),
                (0.052 * sz, 0.056 * sx, 0.058 * sy, sign * 0.000 * sx, 0.0),
                (0.066 * sz, 0.022 * sx, 0.026 * sy, sign * -0.014 * sx, 0.0),
            ],
            mat,
            parent=parent,
            segments=18,
            location=location,
            subsurf=1,
        )
        add_loft(
            f"{name}_Lower",
            [
                (-0.064 * sz, 0.056 * sx, 0.060 * sy, sign * 0.026 * sx, 0.0),
                (-0.030 * sz, 0.064 * sx, 0.068 * sy, sign * 0.022 * sx, 0.0),
                (-0.005 * sz, 0.058 * sx, 0.060 * sy, sign * 0.016 * sx, 0.0),
            ],
            mat,
            parent=parent,
            segments=18,
            location=location,
            subsurf=1,
        )


def add_sculpted_hand(
    name,
    mat,
    parent,
    sign=1.0,
    scale=1.0,
    bulk=1.0,
    location=(0.0, 0.0, 0.0),
    style="fist",
    accent_mat=None,
    glow_mat=None,
):
    """
    Build real sculpted heroic superhero hands:
      - 'fist': muscular clenched superhero fist with knuckle ridge & wrapped thumb
      - 'open_repulsor': open palm pitched forward (-Y) with sculpted fingers & optional glowing repulsor
      - 'thwip': classic Spider-Man web-shooting hand (index & pinky extended, middle/ring curled!)
      - 'venom_claw': massive clawed symbiote monster hand with iconic white dorsal patch & 4 sharp claws!
    """
    g = make_empty(name, parent=parent, location=location)
    s = scale
    b = bulk

    if style == "fist":
        add_loft(
            f"{name}_Palm",
            [
                (0.014 * s, 0.032 * b, 0.026 * b),
                (-0.024 * s, 0.038 * b, 0.034 * b, 0.0, -0.004 * s),
                (-0.058 * s, 0.034 * b, 0.034 * b, 0.0, -0.006 * s),
                (-0.072 * s, 0.022 * b, 0.022 * b, 0.0, -0.003 * s),
            ],
            mat,
            parent=g,
            segments=16,
            subsurf=1,
        )
        for idx, fx in enumerate([-0.021, -0.007, 0.007, 0.021]):
            add_sphere(
                f"{name}_Knuckle_{idx}",
                0.013 * b,
                mat,
                parent=g,
                scale=(0.85, 1.05, 1.25),
                location=(fx * b, -0.028 * b, -0.044 * s),
                segments=10,
                rings=8,
            )
        add_tube_along_curve(
            f"{name}_Thumb",
            [
                (-sign * 0.024 * b, -0.008 * b, -0.008 * s, 0.015 * b),
                (-sign * 0.036 * b, -0.026 * b, -0.026 * s, 0.013 * b),
                (-sign * 0.016 * b, -0.038 * b, -0.040 * s, 0.011 * b),
            ],
            mat,
            parent=g,
            segments=10,
            subsurf=1,
        )

    elif style == "open_repulsor":
        # Wrist tilted +28 deg inside forward-angled forearm so palm (-Y) & repulsor face STRAIGHT FORWARD!
        palm_pivot = make_empty(
            f"{name}_PalmPivot",
            parent=g,
            location=(0.0, -0.004 * s, -0.010 * s),
            rotation=(math.radians(28), 0.0, sign * math.radians(-10)),
        )
        add_box(
            f"{name}_Palm",
            (0.068 * b, 0.026 * b, 0.068 * s),
            mat,
            parent=palm_pivot,
            location=(0.0, 0.0, -0.028 * s),
            bevel=0.009 * b,
            subsurf=1,
        )
        if accent_mat is not None:
            add_box(
                f"{name}_BackPlate",
                (0.056 * b, 0.012 * b, 0.052 * s),
                accent_mat,
                parent=palm_pivot,
                location=(0.0, 0.012 * b, -0.026 * s),
                bevel=0.004 * b,
            )
        if glow_mat is not None:
            add_cylinder(
                f"{name}_Repulsor",
                0.021 * b,
                0.019 * b,
                0.012 * b,
                glow_mat,
                parent=palm_pivot,
                segments=16,
                location=(0.0, -0.014 * b, -0.030 * s),
                rotation=(math.radians(90), 0.0, 0.0),
            )
        finger_specs = [
            (-0.024, 0.046, -0.14),
            (-0.008, 0.054, -0.04),
            (0.008, 0.052, 0.04),
            (0.024, 0.042, 0.14),
        ]
        for idx, (fx, flen, splay) in enumerate(finger_specs):
            add_tube_along_curve(
                f"{name}_Finger_{idx}",
                [
                    (fx * b, 0.0, -0.056 * s, 0.0085 * b),
                    ((fx + splay * 0.025) * b, -0.005 * b, (-0.056 - flen * 0.55) * s, 0.0075 * b),
                    ((fx + splay * 0.045) * b, -0.014 * b, (-0.056 - flen) * s, 0.0058 * b),
                ],
                mat,
                parent=palm_pivot,
                segments=8,
            )
        add_tube_along_curve(
            f"{name}_Thumb",
            [
                (-sign * 0.028 * b, -0.004 * b, -0.018 * s, 0.010 * b),
                (-sign * 0.046 * b, -0.012 * b, -0.038 * s, 0.009 * b),
                (-sign * 0.054 * b, -0.018 * b, -0.058 * s, 0.007 * b),
            ],
            mat,
            parent=palm_pivot,
            segments=8,
        )

    elif style == "thwip":
        # Classic Spider-Man "THWIP" web-shooting hand aimed cleanly forward!
        palm_pivot = make_empty(
            f"{name}_PalmPivot",
            parent=g,
            location=(0.0, -0.004 * s, -0.010 * s),
            rotation=(math.radians(-16), 0.0, sign * math.radians(-10)),
        )
        add_box(
            f"{name}_Palm",
            (0.062 * b, 0.024 * b, 0.062 * s),
            mat,
            parent=palm_pivot,
            location=(0.0, 0.0, -0.026 * s),
            bevel=0.008 * b,
            subsurf=1,
        )
        for idx, (fx, flen, splay) in enumerate([(-0.022, 0.052, -0.22), (0.022, 0.046, 0.24)]):
            add_tube_along_curve(
                f"{name}_ExtFinger_{idx}",
                [
                    (fx * b, 0.0, -0.050 * s, 0.0078 * b),
                    ((fx + splay * 0.024) * b, -0.002 * b, (-0.050 - flen * 0.55) * s, 0.0068 * b),
                    ((fx + splay * 0.048) * b, -0.004 * b, (-0.050 - flen) * s, 0.0052 * b),
                ],
                mat,
                parent=palm_pivot,
                segments=8,
            )
        for idx, fx in enumerate([-0.007, 0.007]):
            add_tube_along_curve(
                f"{name}_CurledFinger_{idx}",
                [
                    (fx * b, -0.002 * b, -0.050 * s, 0.0078 * b),
                    (fx * b, -0.024 * b, -0.056 * s, 0.0072 * b),
                    (fx * b, -0.018 * b, -0.036 * s, 0.0062 * b),
                ],
                mat,
                parent=palm_pivot,
                segments=8,
            )
        add_tube_along_curve(
            f"{name}_Thumb",
            [
                (-sign * 0.024 * b, -0.004 * b, -0.018 * s, 0.0095 * b),
                (-sign * 0.046 * b, -0.008 * b, -0.036 * s, 0.0082 * b),
                (-sign * 0.058 * b, -0.010 * b, -0.054 * s, 0.0065 * b),
            ],
            mat,
            parent=palm_pivot,
            segments=8,
        )

    elif style == "venom_claw":
        # Massive predatory clawed symbiote hand with iconic white dorsal square patch & 4 claws!
        add_loft(
            f"{name}_Palm",
            [
                (0.016 * s, 0.044 * b, 0.032 * b),
                (-0.026 * s, 0.054 * b, 0.036 * b, 0.0, -0.004 * s),
                (-0.068 * s, 0.052 * b, 0.034 * b, 0.0, -0.008 * s),
            ],
            mat,
            parent=g,
            segments=16,
            subsurf=1,
        )
        if accent_mat is not None:
            add_box(
                f"{name}_WhitePatch",
                (0.048 * b, 0.016 * b, 0.046 * s),
                accent_mat,
                parent=g,
                location=(sign * 0.014 * b, 0.028 * b, -0.028 * s),
                rotation=(0.0, 0.0, sign * math.radians(-16)),
                bevel=0.004 * b,
            )
        claw_xs = [-0.034, -0.012, 0.012, 0.034]
        claw_lens = [0.068, 0.078, 0.076, 0.064]
        for idx, (cx, clen) in enumerate(zip(claw_xs, claw_lens)):
            splay = (idx - 1.5) * 0.012
            add_tube_along_curve(
                f"{name}_Claw_{idx}",
                [
                    (cx * b, -0.004 * b, -0.060 * s, 0.012 * b),
                    ((cx + splay) * b, -0.026 * b, (-0.060 - clen * 0.55) * s, 0.009 * b),
                    ((cx + splay * 1.4) * b, -0.052 * b, (-0.060 - clen) * s, 0.0022 * b),
                ],
                mat,
                parent=g,
                segments=8,
            )
        add_tube_along_curve(
            f"{name}_ThumbClaw",
            [
                (-sign * 0.040 * b, -0.012 * b, -0.024 * s, 0.014 * b),
                (-sign * 0.062 * b, -0.036 * b, -0.056 * s, 0.010 * b),
                (-sign * 0.052 * b, -0.062 * b, -0.088 * s, 0.0025 * b),
            ],
            mat,
            parent=g,
            segments=8,
        )

    return g


def build_human_head_sculpt(
    parent,
    skin_mat,
    eye_mat,
    brow_mat=None,
    beard_mat=None,
    head_scale=1.0,
    with_ears=True,
    with_face_features=True,
    with_beard=False,
    glowing_eyes=False,
    smooth_mask=False,
):
    """
    Sculpt a chiseled heroic comic-book human head with real facial anatomy:
    brow ridge, recessed eye sockets, nose bridge/tip, cheekbones, strong square jaw.
    Returns the cranium ring table so tight masks/web lines can conform precisely!
    """
    hs = head_scale
    if smooth_mask:
        cranium_rings = [
            {"z": -0.006 * hs, "rx": 0.036 * hs, "ry": 0.044 * hs, "oy": -0.014 * hs},
            {"z": 0.022 * hs, "rx": 0.056 * hs, "ry": 0.068 * hs, "oy": -0.012 * hs, "jaw": 0.55 * hs},
            {"z": 0.054 * hs, "rx": 0.068 * hs, "ry": 0.078 * hs, "oy": -0.008 * hs, "cheek": 0.35 * hs},
            {"z": 0.088 * hs, "rx": 0.075 * hs, "ry": 0.085 * hs, "oy": -0.005 * hs},
            {"z": 0.122 * hs, "rx": 0.076 * hs, "ry": 0.087 * hs, "oy": 0.000 * hs},
            {"z": 0.154 * hs, "rx": 0.062 * hs, "ry": 0.074 * hs, "oy": 0.006 * hs},
            {"z": 0.178 * hs, "rx": 0.024 * hs, "ry": 0.030 * hs, "oy": 0.008 * hs},
        ]
    else:
        cranium_rings = [
            {"z": -0.008 * hs, "rx": 0.036 * hs, "ry": 0.046 * hs, "oy": -0.016 * hs},
            {"z": 0.020 * hs, "rx": 0.058 * hs, "ry": 0.072 * hs, "oy": -0.015 * hs, "jaw": 1.0 * hs},
            {"z": 0.050 * hs, "rx": 0.069 * hs, "ry": 0.080 * hs, "oy": -0.010 * hs, "jaw": 0.45 * hs, "cheek": 0.65 * hs},
            {"z": 0.080 * hs, "rx": 0.074 * hs, "ry": 0.082 * hs, "oy": -0.004 * hs, "brow": -0.75 * hs, "cheek": 0.85 * hs},
            {"z": 0.104 * hs, "rx": 0.077 * hs, "ry": 0.088 * hs, "oy": -0.007 * hs, "brow": 1.00 * hs},
            {"z": 0.136 * hs, "rx": 0.076 * hs, "ry": 0.090 * hs, "oy": 0.004 * hs},
            {"z": 0.166 * hs, "rx": 0.054 * hs, "ry": 0.066 * hs, "oy": 0.008 * hs},
            {"z": 0.180 * hs, "rx": 0.020 * hs, "ry": 0.026 * hs, "oy": 0.008 * hs},
        ]

    add_sculpted_loft(
        "HeadCranium",
        cranium_rings,
        skin_mat,
        parent=parent,
        segments=28,
        subsurf=1,
    )

    if with_face_features:
        add_loft(
            "NoseBridge",
            [
                (0.056 * hs, 0.013 * hs, 0.014 * hs, 0.0, -0.082 * hs),
                (0.066 * hs, 0.011 * hs, 0.017 * hs, 0.0, -0.088 * hs),
                (0.084 * hs, 0.009 * hs, 0.012 * hs, 0.0, -0.082 * hs),
                (0.102 * hs, 0.011 * hs, 0.010 * hs, 0.0, -0.078 * hs),
            ],
            skin_mat,
            parent=parent,
            segments=12,
            subsurf=1,
        )
        add_sphere(
            "ChinProminence",
            0.020 * hs,
            skin_mat,
            parent=parent,
            scale=(1.25, 0.85, 0.85),
            location=(0.0, -0.075 * hs, 0.018 * hs),
        )
        if brow_mat is not None:
            for sign in (-1.0, 1.0):
                add_tube_along_curve(
                    f"Eyebrow_{sign}",
                    [
                        (sign * 0.010 * hs, -0.083 * hs, 0.093 * hs, 0.0052 * hs, 0.0038 * hs),
                        (sign * 0.028 * hs, -0.081 * hs, 0.098 * hs, 0.0056 * hs, 0.0040 * hs),
                        (sign * 0.046 * hs, -0.072 * hs, 0.095 * hs, 0.0038 * hs, 0.0030 * hs),
                    ],
                    brow_mat,
                    parent=parent,
                    segments=8,
                )
        for sign in (-1.0, 1.0):
            if glowing_eyes:
                add_sphere(
                    f"HeroEye_{sign}",
                    0.013 * hs,
                    eye_mat,
                    parent=parent,
                    scale=(1.45, 0.55, 0.62),
                    location=(sign * 0.027 * hs, -0.076 * hs, 0.082 * hs),
                    rotation=(0.0, sign * math.radians(-12), sign * math.radians(-14)),
                )
            else:
                add_sphere(
                    f"HeroEye_{sign}",
                    0.011 * hs,
                    eye_mat,
                    parent=parent,
                    scale=(1.35, 0.65, 0.72),
                    location=(sign * 0.026 * hs, -0.076 * hs, 0.082 * hs),
                )

    if with_ears:
        for sign in (-1.0, 1.0):
            add_sphere(
                f"Ear_{sign}",
                0.017 * hs,
                skin_mat,
                parent=parent,
                scale=(0.45, 0.85, 1.35),
                location=(sign * 0.074 * hs, 0.002 * hs, 0.076 * hs),
                rotation=(0.0, 0.0, sign * math.radians(-14)),
            )

    if with_beard and beard_mat is not None:
        add_sculpted_loft(
            "BeardJaw",
            [
                {"z": -0.012 * hs, "rx": 0.036 * hs, "ry": 0.044 * hs, "oy": -0.024 * hs, "jaw": 0.8 * hs},
                {"z": 0.012 * hs, "rx": 0.062 * hs, "ry": 0.072 * hs, "oy": -0.020 * hs, "jaw": 1.1 * hs},
                {"z": 0.038 * hs, "rx": 0.070 * hs, "ry": 0.074 * hs, "oy": -0.014 * hs, "jaw": 0.6 * hs},
                {"z": 0.058 * hs, "rx": 0.072 * hs, "ry": 0.062 * hs, "oy": 0.002 * hs},
            ],
            beard_mat,
            parent=parent,
            segments=22,
            subsurf=1,
        )
        add_loft(
            "BeardChin",
            [
                (-0.022 * hs, 0.018 * hs, 0.018 * hs, 0.0, -0.072 * hs),
                (0.006 * hs, 0.038 * hs, 0.030 * hs, 0.0, -0.076 * hs),
                (0.034 * hs, 0.044 * hs, 0.026 * hs, 0.0, -0.074 * hs),
            ],
            beard_mat,
            parent=parent,
            segments=16,
            subsurf=1,
        )
        for sign in (-1.0, 1.0):
            add_tube_along_curve(
                f"Mustache_{sign}",
                [
                    (0.0, -0.085 * hs, 0.049 * hs, 0.0075 * hs),
                    (sign * 0.018 * hs, -0.082 * hs, 0.047 * hs, 0.0082 * hs),
                    (sign * 0.036 * hs, -0.070 * hs, 0.038 * hs, 0.0068 * hs),
                ],
                beard_mat,
                parent=parent,
                segments=8,
            )

    return cranium_rings


def add_feathered_wing(name, mat, parent, sign=1.0, location=(0.0, 0.0, 0.0), scale=1.0):
    """Build an iconic multi-feather swept Asgardian helmet wing (5 layered sculpted silver feather blades)."""
    wing_root = make_empty(name, parent=parent, location=location)
    add_cylinder(
        f"{name}_Boss",
        0.020 * scale,
        0.016 * scale,
        0.012 * scale,
        mat,
        parent=wing_root,
        segments=14,
        rotation=(0.0, math.radians(90), 0.0),
        bevel=0.002,
    )
    feather_specs = [
        (0.160, 0.025, 48.0, 16.0, 0.012),
        (0.144, 0.023, 36.0, 14.0, 0.004),
        (0.125, 0.020, 24.0, 12.0, -0.004),
        (0.102, 0.018, 12.0, 10.0, -0.012),
        (0.078, 0.015, 0.0, 8.0, -0.018),
    ]
    for idx, (flen, fw, elev_deg, flare_deg, z_off) in enumerate(feather_specs):
        el = math.radians(elev_deg)
        fl = math.radians(flare_deg)
        pts = []
        for k in range(5):
            t = k / 4.0
            dist = flen * t * scale
            cx = sign * (0.008 * scale + math.sin(fl) * dist + 0.018 * scale * (t ** 1.8))
            cy = math.cos(el) * dist
            cz = z_off * scale + math.sin(el) * dist + 0.014 * scale * (t ** 2)
            w_t = fw * scale * (0.65 + 0.55 * math.sin(t * math.pi * 0.85)) * (1.0 - 0.72 * (t ** 2.2))
            th_t = 0.0045 * scale * (1.0 - 0.55 * t)
            pts.append((cx, cy, cz, th_t, max(w_t, 0.0022)))
        add_tube_along_curve(
            f"{name}_Feather_{idx}",
            pts,
            mat,
            parent=wing_root,
            segments=8,
            subsurf=1,
        )
    return wing_root


# ---------------------------------------------------------------------------
# Articulated Comic-Book Heroic Figure Builder
# ---------------------------------------------------------------------------

def build_articulated_humanoid(spec):
    """
    Build a sculpted, anatomically heroic superhero/supervillain miniature with ALL
    standardized articulated joint Empty nodes intact:
      MiniatureRoot, Pelvis, Torso, Head, CapePivot,
      ShoulderL/R, ArmL/R, ForearmL/R, HipL/R, ThighL/R, ShinL/R.
    Character faces Blender -Y (glTF +Z).
    Grounded characters have flat boot soles positioned precisely at world Z = 0.0.
    Flying characters hover cleanly at world Z = hover_z and return exact boot sole coordinates.
    """
    root = make_empty("MiniatureRoot")

    scale = spec.get("scale", 1.0)
    bulk = spec.get("bulk", 1.0)
    slim = spec.get("slim", 1.0)
    hunch = spec.get("hunch", 0.0)
    hover_z = spec.get("hover_z", 0.0)

    thigh_len = 0.245 * scale
    shin_len = 0.245 * scale
    torso_len = 0.325 * scale
    hip_x = spec.get("hip_x", 0.096) * bulk
    shoulder_x = spec.get("shoulder_x", 0.188) * bulk
    upper_arm_len = 0.178 * scale
    forearm_len = 0.174 * scale

    mats = spec["materials"]
    m_torso = mats.get("torso", mats["primary"])
    m_pelvis = mats.get("pelvis", mats["secondary"])
    m_belt = mats.get("belt", mats["accent"])
    m_neck = mats.get("neck", m_torso)
    m_uarm = mats.get("upper_arm", mats["primary"])
    m_farm = mats.get("forearm", mats["secondary"])
    m_hand = mats.get("hand", m_farm)
    m_thigh = mats.get("thigh", mats["primary"])
    m_boot = mats.get("boot", mats["secondary"])
    m_knee = mats.get("knee", m_boot)
    m_accent = mats["accent"]

    torso_pitch = math.radians(spec.get("torso_pitch", 2.0))
    torso_yaw = math.radians(spec.get("torso_yaw", 0.0))
    head_pitch = math.radians(spec.get("head_pitch", -2.0))
    head_yaw = math.radians(spec.get("head_yaw", 0.0))

    hip_pitch_l = math.radians(spec.get("hip_pitch_l", spec.get("hip_pitch", -6.0)))
    hip_pitch_r = math.radians(spec.get("hip_pitch_r", spec.get("hip_pitch", -6.0)))
    knee_bend_l = math.radians(spec.get("knee_bend_l", spec.get("knee_bend", 10.0)))
    knee_bend_r = math.radians(spec.get("knee_bend_r", spec.get("knee_bend", 10.0)))
    hip_splay = math.radians(spec.get("hip_splay", 9.0))
    foot_yaw_deg = spec.get("foot_yaw", 10.0)

    sh_out_l = math.radians(spec.get("shoulder_out_l", spec.get("shoulder_out", 15.0)))
    sh_out_r = math.radians(spec.get("shoulder_out_r", spec.get("shoulder_out", 15.0)))
    sh_pitch_l = math.radians(spec.get("shoulder_pitch_l", -6.0))
    sh_pitch_r = math.radians(spec.get("shoulder_pitch_r", -6.0))
    forearm_bend_l = math.radians(spec.get("forearm_bend_l", -20.0))
    forearm_bend_r = math.radians(spec.get("forearm_bend_r", -20.0))
    forearm_yaw_l = math.radians(spec.get("forearm_yaw_l", 0.0))
    forearm_yaw_r = math.radians(spec.get("forearm_yaw_r", 0.0))

    armor_facet = spec.get("armor_facet", 0.0)
    pec_strength = spec.get("pec_strength", 0.022) * slim
    ab_strength = spec.get("ab_strength", 0.012) * slim
    lat_strength = spec.get("lat_strength", 0.020) * slim
    trap_strength = spec.get("trap_strength", 0.016) * slim

    pelvis = make_empty("Pelvis", parent=root, location=(0.0, 0.0, thigh_len + shin_len))

    # --- PELVIS / HEROIC HIPS & TRUNKS ---
    add_sculpted_loft(
        "PelvisMesh",
        [
            {"z": -0.072 * scale, "rx": 0.078 * bulk, "ry": 0.068 * slim},
            {"z": -0.022 * scale, "rx": 0.122 * bulk, "ry": 0.088 * slim, "oy": 0.004 * slim},
            {"z": 0.026 * scale, "rx": 0.118 * bulk, "ry": 0.086 * slim},
            {"z": 0.064 * scale, "rx": 0.104 * bulk, "ry": 0.078 * slim},
        ],
        m_pelvis,
        parent=pelvis,
        segments=24,
        subsurf=1,
    )

    if spec.get("has_belt", True):
        belt_h = spec.get("belt_height", 0.036) * scale
        add_loft(
            "BeltMesh",
            [
                (0.024 * scale, 0.123 * bulk, 0.091 * slim),
                (0.024 * scale + belt_h, 0.124 * bulk, 0.092 * slim),
            ],
            m_belt,
            parent=pelvis,
            segments=24,
            subsurf=1,
        )
        if spec.get("has_belt_buckle", True):
            b_mat = mats.get("buckle", m_accent)
            add_box(
                "BeltBuckle",
                (0.056 * bulk, 0.028 * slim, belt_h * 1.15),
                b_mat,
                parent=pelvis,
                location=(0.0, -0.091 * slim, 0.024 * scale + belt_h * 0.5),
                bevel=0.006,
            )

    # --- TORSO (Heroic V-Taper + Sculpted Pectorals, Six-Pack Abs, Lats & Trapezius!) ---
    torso = make_empty(
        "Torso",
        parent=pelvis,
        location=(0.0, 0.0, 0.044 * scale),
        rotation=(torso_pitch, 0.0, torso_yaw),
    )

    torso_rings = [
        {"z": -0.014 * scale, "rx": 0.100 * bulk, "ry": 0.074 * slim, "armor_facet": armor_facet},
        {"z": 0.042 * scale, "rx": 0.108 * bulk, "ry": 0.079 * slim, "oy": -0.003 * slim, "ab": ab_strength * 0.85, "lat": lat_strength * 0.3, "armor_facet": armor_facet},
        {"z": 0.088 * scale, "rx": 0.118 * bulk, "ry": 0.084 * slim, "oy": -0.006 * slim, "ab": ab_strength * 1.15, "lat": lat_strength * 0.65, "armor_facet": armor_facet},
        {"z": 0.132 * scale, "rx": 0.136 * bulk, "ry": 0.094 * slim, "oy": -0.010 * slim, "ab": ab_strength * 0.65, "lat": lat_strength * 1.0, "armor_facet": armor_facet},
        {"z": 0.184 * scale, "rx": 0.168 * bulk, "ry": 0.108 * slim, "oy": -0.014 * slim - hunch * 0.012, "pec": pec_strength * 1.15, "lat": lat_strength * 1.25, "armor_facet": armor_facet},
        {"z": 0.236 * scale, "rx": 0.186 * bulk, "ry": 0.114 * slim, "oy": -0.015 * slim - hunch * 0.018, "pec": pec_strength * 1.0, "lat": lat_strength * 1.1, "trap": trap_strength * 0.75, "armor_facet": armor_facet},
        {"z": 0.284 * scale, "rx": 0.168 * bulk, "ry": 0.102 * slim, "oy": -0.006 * slim - hunch * 0.022, "pec": pec_strength * 0.35, "trap": trap_strength * (1.25 + hunch * 2.2), "armor_facet": armor_facet},
        {"z": 0.322 * scale, "rx": 0.094 * bulk, "ry": 0.074 * slim, "oy": 0.004 * slim - hunch * 0.014, "trap": trap_strength * (1.0 + hunch * 2.4)},
    ]

    add_sculpted_loft(
        "TorsoMesh",
        torso_rings,
        m_torso,
        parent=torso,
        segments=30,
        subsurf=1,
    )

    neck_y = -0.006 * slim - hunch * 0.032
    add_loft(
        "Neck",
        [
            (torso_len - 0.022 * scale, 0.062 * bulk, 0.056 * slim, 0.0, neck_y + 0.004),
            (torso_len + 0.012 * scale, 0.048 * bulk, 0.046 * slim, 0.0, neck_y),
            (torso_len + 0.046 * scale, 0.044 * bulk, 0.044 * slim, 0.0, neck_y - 0.004),
        ],
        m_neck,
        parent=torso,
        segments=18,
        subsurf=1,
    )

    # --- HEAD PIVOT ---
    head = make_empty(
        "Head",
        parent=torso,
        location=(0.0, neck_y - 0.004, torso_len + 0.032 * scale - hunch * 0.020),
        rotation=(head_pitch, 0.0, head_yaw),
    )

    # --- CAPE / MANTLE PIVOT (Anchored right at upper-back shoulder line!) ---
    cape_pivot = make_empty(
        "CapePivot",
        parent=torso,
        location=(0.0, 0.088 * slim, 0.282 * scale),
    )

    # --- ARMS (L = -X, R = +X — Matching Three.js MiniatureRig.ts!) ---
    arm_joints = {}
    pauldron_style = spec.get("pauldron_style", None)
    hand_style_l = spec.get("hand_style_l", spec.get("hand_style", "fist"))
    hand_style_r = spec.get("hand_style_r", spec.get("hand_style", "fist"))
    gauntlet_bulk = spec.get("gauntlet_bulk", 1.0)
    bicep_str = spec.get("bicep_strength", 0.012) * bulk

    for side_name, sign, sh_out, sh_pitch, fbend, fyaw, h_style in [
        ("L", -1.0, sh_out_l, sh_pitch_l, forearm_bend_l, forearm_yaw_l, hand_style_l),
        ("R", 1.0, sh_out_r, sh_pitch_r, forearm_bend_r, forearm_yaw_r, hand_style_r),
    ]:
        shoulder = make_empty(
            f"Shoulder{side_name}",
            parent=torso,
            location=(sign * shoulder_x, -hunch * 0.018, 0.258 * scale),
            rotation=(sh_pitch, -sign * sh_out, 0.0),
        )
        m_delt = mats.get("deltoid", m_uarm)
        add_loft(
            f"DeltoidMuscle{side_name}",
            [
                (-0.058 * scale, 0.044 * bulk, 0.046 * slim, sign * 0.008 * bulk, 0.0),
                (-0.012 * scale, 0.062 * bulk, 0.060 * slim, sign * 0.010 * bulk, 0.0),
                (0.026 * scale, 0.056 * bulk, 0.055 * slim, sign * 0.002 * bulk, 0.0),
                (0.048 * scale, 0.032 * bulk, 0.036 * slim, sign * -0.012 * bulk, 0.0),
            ],
            m_delt,
            parent=shoulder,
            segments=20,
            subsurf=1,
        )
        if pauldron_style:
            p_s = spec.get("pauldron_scale", 1.0)
            m_paul = mats.get("pauldron", m_accent)
            add_sculpted_pauldron(
                f"Pauldron{side_name}",
                m_paul,
                parent=shoulder,
                sign=sign,
                scale_xyz=(bulk * p_s, slim * p_s, scale * p_s),
                location=(sign * 0.006 * bulk, 0.0, 0.014 * scale),
                style=pauldron_style,
            )

        arm = make_empty(
            f"Arm{side_name}",
            parent=shoulder,
            location=(sign * 0.008 * bulk, 0.0, -0.010 * scale),
        )
        add_sculpted_loft(
            f"UpperArmMesh{side_name}",
            [
                {"z": 0.024 * scale, "rx": 0.048 * bulk, "ry": 0.048 * slim},
                {"z": -0.048 * scale, "rx": 0.053 * bulk, "ry": 0.052 * slim, "bicep": bicep_str * 0.85, "armor_facet": armor_facet},
                {"z": -0.104 * scale, "rx": 0.052 * bulk, "ry": 0.052 * slim, "bicep": bicep_str * 1.10, "armor_facet": armor_facet},
                {"z": -upper_arm_len - 0.014 * scale, "rx": 0.040 * bulk, "ry": 0.041 * slim},
            ],
            m_uarm,
            parent=arm,
            segments=20,
            subsurf=1,
        )

        forearm = make_empty(
            f"Forearm{side_name}",
            parent=arm,
            location=(0.0, 0.0, -upper_arm_len),
            rotation=(fbend, 0.0, fyaw),
        )
        m_elbow = mats.get("elbow", m_uarm)
        add_sphere(
            f"Elbow{side_name}",
            0.038 * bulk,
            m_elbow,
            parent=forearm,
            location=(0.0, 0.004, 0.004),
            segments=14,
            rings=10,
        )
        cuff_flare = spec.get("gauntlet_cuff_flare", 1.0)
        add_sculpted_loft(
            f"ForearmMesh{side_name}",
            [
                {"z": 0.014 * scale, "rx": 0.041 * bulk * cuff_flare, "ry": 0.042 * slim * cuff_flare},
                {"z": -0.048 * scale, "rx": 0.051 * bulk * gauntlet_bulk, "ry": 0.050 * slim * gauntlet_bulk, "bicep": bicep_str * 0.55, "armor_facet": armor_facet},
                {"z": -0.118 * scale, "rx": 0.041 * bulk * gauntlet_bulk, "ry": 0.040 * slim * gauntlet_bulk, "armor_facet": armor_facet},
                {"z": -forearm_len + 0.012 * scale, "rx": 0.034 * bulk * gauntlet_bulk, "ry": 0.032 * slim * gauntlet_bulk},
            ],
            m_farm,
            parent=forearm,
            segments=20,
            subsurf=1,
        )

        hand_accent = mats.get("hand_accent", None)
        hand_glow = mats.get("hand_glow", None)
        add_sculpted_hand(
            f"Hand{side_name}",
            m_hand,
            parent=forearm,
            sign=sign,
            scale=scale * max(0.95, gauntlet_bulk * 0.96),
            bulk=bulk * max(0.95, gauntlet_bulk * 0.96),
            location=(0.0, -0.004, -forearm_len + 0.006 * scale),
            style=h_style,
            accent_mat=hand_accent,
            glow_mat=hand_glow,
        )
        arm_joints[side_name] = (shoulder, arm, forearm)

    # --- LEGS (L & R) — Sculpted Quads, Calves & Planted/Hovering Hero Boots ---
    foot_objs = []
    boot_objs_by_side = {}
    leg_joints = {}
    quad_str = spec.get("quad_strength", 0.016) * slim
    calf_str = spec.get("calf_strength", 0.015) * slim
    boot_cuff_flare = spec.get("boot_cuff_flare", 1.0)
    clawed_feet = spec.get("clawed_feet", False)

    for side_name, sign, hp, kb in [
        ("L", -1.0, hip_pitch_l, knee_bend_l),
        ("R", 1.0, hip_pitch_r, knee_bend_r),
    ]:
        hip = make_empty(
            f"Hip{side_name}",
            parent=pelvis,
            location=(sign * hip_x, 0.0, -0.016 * scale),
            rotation=(hp, -sign * hip_splay, 0.0),
        )
        add_sphere(
            f"HipSocket{side_name}",
            0.064 * bulk,
            m_thigh,
            parent=hip,
            location=(0.0, 0.0, 0.012 * scale),
            segments=16,
            rings=10,
        )
        thigh = make_empty(f"Thigh{side_name}", parent=hip, location=(0.0, 0.0, 0.0))
        add_sculpted_loft(
            f"ThighMesh{side_name}",
            [
                {"z": 0.028 * scale, "rx": 0.066 * bulk, "ry": 0.068 * slim},
                {"z": -0.085 * scale, "rx": 0.072 * bulk, "ry": 0.072 * slim, "quad": quad_str, "armor_facet": armor_facet},
                {"z": -0.175 * scale, "rx": 0.060 * bulk, "ry": 0.062 * slim, "quad": quad_str * 0.65, "armor_facet": armor_facet},
                {"z": -thigh_len - 0.008 * scale, "rx": 0.048 * bulk, "ry": 0.050 * slim},
            ],
            m_thigh,
            parent=thigh,
            segments=22,
            subsurf=1,
        )
        if spec.get("has_kneepads", False):
            add_box(
                f"KneePad{side_name}",
                (0.058 * bulk, 0.036 * slim, 0.068 * scale),
                m_knee,
                parent=thigh,
                location=(0.0, -0.050 * slim, -thigh_len + 0.014 * scale),
                bevel=0.013,
            )
        else:
            add_sphere(
                f"KneeCap{side_name}",
                0.044 * bulk,
                m_knee,
                parent=thigh,
                scale=(0.95, 0.92, 1.05),
                location=(0.0, -0.008 * slim, -thigh_len + 0.006 * scale),
                segments=14,
                rings=10,
            )

        shin = make_empty(
            f"Shin{side_name}",
            parent=thigh,
            location=(0.0, 0.0, -thigh_len + 0.010 * scale),
            rotation=(kb, sign * hip_splay, 0.0),
        )
        add_sculpted_loft(
            f"BootShin{side_name}",
            [
                {"z": 0.022 * scale, "rx": 0.052 * bulk * boot_cuff_flare, "ry": 0.054 * slim * boot_cuff_flare},
                {"z": -0.068 * scale, "rx": 0.056 * bulk, "ry": 0.058 * slim, "calf": calf_str, "armor_facet": armor_facet},
                {"z": -0.155 * scale, "rx": 0.044 * bulk, "ry": 0.046 * slim, "calf": calf_str * 0.35, "armor_facet": armor_facet},
                {"z": -shin_len + 0.046 * scale, "rx": 0.038 * bulk, "ry": 0.042 * slim},
            ],
            m_boot,
            parent=shin,
            segments=22,
            subsurf=1,
        )

        # Compute exact local rotation so grounded boot soles sit 100% FLAT HORIZONTAL in world space!
        bpy.context.view_layer.update()
        shin_rot_world = shin.matrix_world.to_3x3().normalized()
        foot_yaw_rad = -sign * math.radians(foot_yaw_deg)
        if hover_z > 0.0:
            foot_target_world = (
                Matrix.Rotation(foot_yaw_rad, 3, 'Z')
                @ Matrix.Rotation(math.radians(spec.get("hover_foot_pitch", 20.0)), 3, 'X')
            )
        else:
            foot_target_world = Matrix.Rotation(foot_yaw_rad, 3, 'Z')
        foot_local_rot = (shin_rot_world.inverted() @ foot_target_world).to_euler('XYZ')

        ankle_z = -(shin_len - 0.050 * scale)
        boot_foot = add_loft(
            f"BootFoot{side_name}",
            [
                (-0.054 * scale, 0.052 * bulk, 0.096 * slim, 0.0, -0.034 * slim),
                (-0.022 * scale, 0.055 * bulk, 0.100 * slim, 0.0, -0.036 * slim),
                (0.012 * scale, 0.046 * bulk, 0.068 * slim, 0.0, -0.012 * slim),
                (0.032 * scale, 0.040 * bulk, 0.046 * slim, 0.0, 0.0),
            ],
            m_boot,
            parent=shin,
            segments=20,
            location=(0.0, 0.0, ankle_z),
            rotation=foot_local_rot,
            subsurf=1,
        )
        if clawed_feet:
            for c_idx, cx in enumerate([-0.028, 0.0, 0.028]):
                add_tube_along_curve(
                    f"FootClaw{side_name}_{c_idx}",
                    [
                        (cx * bulk, -0.118 * slim, -0.036 * scale, 0.011 * bulk),
                        (cx * 1.15 * bulk, -0.146 * slim, -0.044 * scale, 0.007 * bulk),
                        (cx * 1.25 * bulk, -0.168 * slim, -0.052 * scale, 0.002 * bulk),
                    ],
                    m_boot,
                    parent=boot_foot,
                    segments=8,
                )

        foot_objs.append(boot_foot)
        boot_objs_by_side[side_name] = boot_foot
        leg_joints[side_name] = (hip, thigh, shin)

    # --- EXACT WORLD-SPACE BOOT GROUNDING / HOVER CALIBRATION ---
    bpy.context.view_layer.update()
    min_z = min(
        (obj.matrix_world @ v.co).z
        for obj in foot_objs
        for v in obj.data.vertices
    )
    pelvis.location.z += (hover_z - min_z)
    bpy.context.view_layer.update()

    boot_sole_centers = {}
    for side_name, b_obj in boot_objs_by_side.items():
        wverts = [b_obj.matrix_world @ v.co for v in b_obj.data.vertices]
        b_min_z = min(v.z for v in wverts)
        sole_vs = [v for v in wverts if v.z <= b_min_z + 0.025]
        cx = sum(v.x for v in sole_vs) / len(sole_vs)
        cy = sum(v.y for v in sole_vs) / len(sole_vs)
        boot_sole_centers[side_name] = Vector((cx, cy, b_min_z))

    return {
        "root": root,
        "pelvis": pelvis,
        "torso": torso,
        "head": head,
        "cape": cape_pivot,
        "shoulderL": arm_joints["L"][0],
        "armL": arm_joints["L"][1],
        "forearmL": arm_joints["L"][2],
        "shoulderR": arm_joints["R"][0],
        "armR": arm_joints["R"][1],
        "forearmR": arm_joints["R"][2],
        "hipL": leg_joints["L"][0],
        "thighL": leg_joints["L"][1],
        "shinL": leg_joints["L"][2],
        "hipR": leg_joints["R"][0],
        "thighR": leg_joints["R"][1],
        "shinR": leg_joints["R"][2],
        "torso_rings": torso_rings,
        "boot_soles": boot_sole_centers,
        "scale": scale,
        "bulk": bulk,
        "slim": slim,
        "forearm_len": forearm_len,
    }


def export_glb(filepath):
    os.makedirs(os.path.dirname(filepath), exist_ok=True)
    bpy.ops.export_scene.gltf(
        filepath=filepath,
        export_format='GLB',
        export_yup=True,
        export_materials='EXPORT',
        export_normals=True,
        export_apply=False,
    )
    print(f"[EXPORTED] {filepath}")


# ---------------------------------------------------------------------------
# 1. SPIDER-MAN (hero_spiderman.glb)
# ---------------------------------------------------------------------------

def _add_spidey_eye_lens(name, mat, parent, head_rings, sign=1.0, hs=0.96, scale_mult=1.0, push=0.0045):
    """Build Spider-Man's iconic HUGE angled almond-shaped comic-book eye lens conforming strictly to mask surface."""
    bm = bmesh.new()
    rings = 5
    segs = 20
    cx = sign * 0.036 * hs
    cz = 0.088 * hs
    tilt = sign * math.radians(29.0)
    ct, st = math.cos(tilt), math.sin(tilt)
    half_len = 0.031 * hs * scale_mult
    half_h = 0.022 * hs * scale_mult

    cy_c = eval_loft_surface_y(head_rings, cx, cz, front=True, push=push + 0.0025 * scale_mult)
    c_vert = bm.verts.new((cx, cy_c, cz))

    ring_verts = []
    for r_i in range(1, rings + 1):
        rad = r_i / rings
        rv = []
        for s_i in range(segs):
            ang = (2.0 * math.pi * s_i) / segs
            u = math.cos(ang) * half_len * rad
            pinch = 1.0 - 0.72 * (math.cos(ang) ** 2)
            v = math.sin(ang) * half_h * rad * (1.16 if math.sin(ang) > 0 else 0.78) * (0.45 + 0.75 * pinch)
            px = cx + (u * ct - v * st)
            pz = cz + (u * st + v * ct)
            py = eval_loft_surface_y(head_rings, px, pz, front=True, push=push + 0.0022 * (1.0 - rad * 0.55))
            rv.append(bm.verts.new((px, py, pz)))
        ring_verts.append(rv)

    for s_i in range(segs):
        ns = (s_i + 1) % segs
        bm.faces.new((c_vert, ring_verts[0][s_i], ring_verts[0][ns]))
    for r_i in range(rings - 1):
        r0 = ring_verts[r_i]
        r1 = ring_verts[r_i + 1]
        for s_i in range(segs):
            ns = (s_i + 1) % segs
            bm.faces.new((r0[s_i], r1[s_i], r1[ns], r0[ns]))

    return finalize_mesh(bm, name, mat, parent=parent, solidify=0.0042, subsurf=1, smooth=True)


def build_hero_spiderman(out_dir):
    """Spider-Man — Lean athletic acrobatic combat stance, crimson/cobalt suit, raised spider emblems, web lines & huge comic lenses."""
    clear_scene()
    m_red = make_material("SpideyCrimson", "#dc2626", metallic=0.04, roughness=0.34, coat=0.22, sheen=0.28)
    m_blue = make_material("SpideyCobalt", "#1d4ed8", metallic=0.05, roughness=0.36, coat=0.20, sheen=0.26)
    m_black = make_material("SpideyWebBlack", "#0b0d12", metallic=0.06, roughness=0.38, coat=0.18)
    m_lens = make_material(
        "SpideyEyeWhite", "#ffffff", metallic=0.0, roughness=0.14, coat=0.72,
        emission_hex="#ffffff", emission_strength=0.32,
    )
    m_silver = make_material("SpideyNozzleSilver", "#cbd5e1", metallic=0.88, roughness=0.22)

    mats = {
        "primary": m_red,
        "secondary": m_blue,
        "accent": m_black,
        "torso": m_red,
        "pelvis": m_blue,
        "neck": m_red,
        "deltoid": m_blue,
        "upper_arm": m_blue,
        "elbow": m_blue,
        "forearm": m_red,
        "hand": m_red,
        "thigh": m_blue,
        "knee": m_blue,
        "boot": m_red,
        "belt": m_red,
    }

    scale, bulk, slim = 0.96, 0.90, 0.88
    # Symmetric vertical drop (cos(26)+cos(12) == cos(12)+cos(26)) gives dynamic forward/back
    # crouched combat lunge with BOTH flat boot soles touching z = 0.0000 simultaneously!
    rig = build_articulated_humanoid({
        "scale": scale,
        "bulk": bulk,
        "slim": slim,
        "hip_x": 0.098,
        "shoulder_x": 0.178,
        "torso_pitch": 14.0,
        "torso_yaw": -6.0,
        "head_pitch": -12.0,
        "head_yaw": 6.0,
        "hip_pitch_l": -26.0,
        "knee_bend_l": 38.0,
        "hip_pitch_r": -12.0,
        "knee_bend_r": 38.0,
        "hip_splay": 13.0,
        "foot_yaw": 14.0,
        "shoulder_out_l": 20.0,
        "shoulder_pitch_l": -26.0,
        "forearm_bend_l": -38.0,
        "shoulder_out_r": 18.0,
        "shoulder_pitch_r": -14.0,
        "forearm_bend_r": -42.0,
        "hand_style_l": "thwip",
        "hand_style_r": "fist",
        "has_belt": False,
        "has_kneepads": False,
        "pec_strength": 0.020,
        "ab_strength": 0.014,
        "lat_strength": 0.018,
        "materials": mats,
    })

    t_rings = rig["torso_rings"]

    # --- ICONIC CRIMSON/COBALT SUIT COLOR-BLOCKING ---
    for sign in (-1.0, 1.0):
        grid = []
        for r in range(7):
            tz = r / 6.0
            z = (0.015 + 0.225 * tz) * scale
            rx_t = (0.104 + 0.074 * math.sin(tz * math.pi * 0.75)) * bulk
            ry_t = (0.078 + 0.036 * math.sin(tz * math.pi * 0.75)) * slim
            oy_t = -0.012 * slim * math.sin(tz * math.pi * 0.8)
            row = []
            for c in range(7):
                u = c / 6.0
                ang = (math.radians(-40) + u * math.radians(92)) if sign > 0 else (math.radians(220) - u * math.radians(92))
                px = math.cos(ang) * (rx_t + 0.0055)
                py = oy_t + math.sin(ang) * (ry_t + 0.0055)
                row.append((px, py, z))
            grid.append(row)
        add_surface_grid(f"SpideyBlueFlank_{sign}", grid, m_blue, parent=rig["torso"], thickness=0.006, subsurf=1)

    # Iconic crimson V-belt waist peak wrapping cleanly over blue pelvis!
    add_loft(
        "SpideyRedBeltFront",
        [
            (-0.018 * scale, 0.034 * bulk, 0.016 * slim, 0.0, -0.088 * slim),
            (0.022 * scale, 0.118 * bulk, 0.089 * slim, 0.0, -0.004 * slim),
            (0.052 * scale, 0.122 * bulk, 0.091 * slim, 0.0, -0.002 * slim),
        ],
        m_red,
        parent=rig["pelvis"],
        segments=24,
        subsurf=1,
    )
    # Iconic crimson outer shoulder stripes over cobalt deltoids
    for side, sh, sign in [("L", rig["shoulderL"], -1.0), ("R", rig["shoulderR"], 1.0)]:
        add_tube_along_curve(
            f"SpideyShoulderRedStripe_{side}",
            [
                (-sign * 0.015 * bulk, 0.0, 0.044 * scale, 0.026 * bulk, 0.026 * slim),
                (sign * 0.024 * bulk, 0.0, 0.020 * scale, 0.028 * bulk, 0.026 * slim),
                (sign * 0.044 * bulk, 0.0, -0.028 * scale, 0.022 * bulk, 0.022 * slim),
            ],
            m_red,
            parent=sh,
            segments=12,
            subsurf=1,
        )

    # --- SCULPTED RAISED MATTE-BLACK CHEST SPIDER EMBLEM (Body + 8 Crisp Angled Legs!) ---
    sp_z = 0.205 * scale
    sp_y_h = eval_loft_surface_y(t_rings, 0.0, sp_z + 0.014 * scale, front=True, push=0.0055)
    sp_y_a = eval_loft_surface_y(t_rings, 0.0, sp_z - 0.015 * scale, front=True, push=0.0055)
    add_sphere("SpideyChestHead", 0.013 * bulk, m_black, parent=rig["torso"], scale=(0.85, 0.55, 1.05), location=(0.0, sp_y_h, sp_z + 0.014 * scale))
    add_sphere("SpideyChestAbdomen", 0.017 * bulk, m_black, parent=rig["torso"], scale=(0.82, 0.55, 1.38), location=(0.0, sp_y_a, sp_z - 0.015 * scale))

    chest_leg_specs = [
        (0.036, 0.032, 0.056, 0.068),
        (0.050, 0.016, 0.078, 0.034),
        (0.052, -0.014, 0.074, -0.042),
        (0.034, -0.034, 0.048, -0.072),
    ]
    for sign in (-1.0, 1.0):
        for idx, (ex, ez, tx, tz) in enumerate(chest_leg_specs):
            x0, z0 = sign * 0.007 * bulk, sp_z + ez * 0.22 * scale
            x1, z1 = sign * ex * bulk, sp_z + ez * scale
            x2, z2 = sign * tx * bulk, sp_z + tz * scale
            p0 = (x0, eval_loft_surface_y(t_rings, x0, z0, front=True, push=0.0050), z0, 0.0044 * bulk)
            p1 = (x1, eval_loft_surface_y(t_rings, x1, z1, front=True, push=0.0052), z1, 0.0038 * bulk)
            p2 = (x2, eval_loft_surface_y(t_rings, x2, z2, front=True, push=0.0046), z2, 0.0022 * bulk)
            add_tube_along_curve(f"ChestSpiderLeg_{sign}_{idx}", [p0, p1, p2], m_black, parent=rig["torso"], segments=6)

    # --- ICONIC CRIMSON BACK SPIDER EMBLEM (Mounted cleanly over deep blue back inset!) ---
    back_z = 0.205 * scale
    by_c = eval_loft_surface_y(t_rings, 0.0, back_z, front=False, push=0.003)
    add_sphere("SpideyBackInset", 0.082 * bulk, m_blue, parent=rig["torso"], scale=(1.05, 0.16, 1.15), location=(0.0, by_c, back_z))
    by_sp = by_c + 0.014
    add_sphere("SpideyBackSpiderBody", 0.025 * bulk, m_red, parent=rig["torso"], scale=(1.0, 0.45, 1.25), location=(0.0, by_sp, back_z - 0.008 * scale))
    add_sphere("SpideyBackSpiderHead", 0.015 * bulk, m_red, parent=rig["torso"], scale=(0.95, 0.45, 1.0), location=(0.0, by_sp, back_z + 0.024 * scale))
    back_legs = [
        (0.036, 0.032, 0.056, 0.058),
        (0.054, 0.014, 0.072, 0.024),
        (0.054, -0.016, 0.070, -0.034),
        (0.036, -0.036, 0.048, -0.062),
    ]
    for sign in (-1.0, 1.0):
        for idx, (ex, ez, tx, tz) in enumerate(back_legs):
            x0, z0 = sign * 0.014 * bulk, back_z + ez * 0.2 * scale
            x1, z1 = sign * ex * bulk, back_z + ez * scale
            x2, z2 = sign * tx * bulk, back_z + tz * scale
            add_tube_along_curve(
                f"BackSpiderLeg_{sign}_{idx}",
                [
                    (x0, by_sp, z0, 0.0068 * bulk),
                    (x1, eval_loft_surface_y(t_rings, x1, z1, front=False, push=0.012), z1, 0.0060 * bulk),
                    (x2, eval_loft_surface_y(t_rings, x2, z2, front=False, push=0.008), z2, 0.0040 * bulk),
                ],
                m_red,
                parent=rig["torso"],
                segments=6,
            )

    # --- CRISP RAISED MATTE-BLACK CHEST WEB-LINE RIDGE BANDS ---
    for w_idx, wz_rel in enumerate([0.115, 0.175, 0.248]):
        wz = wz_rel * scale
        w_span = 0.088 if w_idx == 0 else (0.122 if w_idx == 1 else 0.130)
        pts = []
        for k in range(11):
            u = (k / 10.0) * 2.0 - 1.0
            wx = u * w_span * bulk
            zz = wz + 0.006 * scale * (u * u)
            wy = eval_loft_surface_y(t_rings, wx, zz, front=True, push=0.0034)
            pts.append((wx, wy, zz, 0.0024 * bulk))
        add_tube_along_curve(f"ChestWebHoriz_{w_idx}", pts, m_black, parent=rig["torso"], segments=6)

    for v_idx, ang_deg in enumerate([-26, 0, 26]):
        pts = []
        rad_a = math.radians(ang_deg)
        for k in range(8):
            t = k / 7.0
            wz = (0.065 + 0.215 * t) * scale
            wx = math.sin(rad_a) * (0.020 + 0.128 * t) * bulk
            wy = eval_loft_surface_y(t_rings, wx, wz, front=True, push=0.0034)
            pts.append((wx, wy, wz, 0.0023 * bulk))
        add_tube_along_curve(f"ChestWebVert_{v_idx}", pts, m_black, parent=rig["torso"], segments=6)

    # --- MASKED SPIDER-MAN HEAD: ANATOMICAL SKULL + HUGE WHITE COMIC LENSES + WEB LINES ---
    hs = 0.96
    head_rings = build_human_head_sculpt(
        rig["head"],
        skin_mat=m_red,
        eye_mat=m_lens,
        head_scale=hs,
        with_ears=False,
        with_face_features=False,
        smooth_mask=True,
    )
    add_loft(
        "SpideyMaskNose",
        [
            (0.056 * hs, 0.011 * hs, 0.010 * hs, 0.0, -0.079 * hs),
            (0.068 * hs, 0.009 * hs, 0.012 * hs, 0.0, -0.084 * hs),
            (0.084 * hs, 0.008 * hs, 0.009 * hs, 0.0, -0.080 * hs),
        ],
        m_red,
        parent=rig["head"],
        segments=10,
        subsurf=1,
    )

    for sign in (-1.0, 1.0):
        _add_spidey_eye_lens(f"SpideyEyeRim_{sign}", m_black, rig["head"], head_rings, sign=sign, hs=hs, scale_mult=1.24, push=0.0038)
        _add_spidey_eye_lens(f"SpideyEyeLens_{sign}", m_lens, rig["head"], head_rings, sign=sign, hs=hs, scale_mult=0.92, push=0.0068)

    web_center_z = 0.084 * hs
    for r_idx, ray_deg in enumerate([-150, -115, -75, -35, 0, 35, 75, 115, 150, 180]):
        ra = math.radians(ray_deg)
        pts = []
        for k in range(7):
            t = k / 6.0
            dist = 0.008 * hs + 0.072 * hs * t
            px = math.sin(ra) * dist
            pz = max(0.004 * hs, min(0.168 * hs, web_center_z + math.cos(ra) * dist * 1.05))
            py = eval_loft_surface_y(head_rings, px, pz, front=True, push=0.0025)
            pts.append((px, py, pz, 0.0020 * hs))
        add_tube_along_curve(f"HeadWebRay_{r_idx}", pts, m_black, parent=rig["head"], segments=6)

    for c_idx, ring_r in enumerate([0.036, 0.060]):
        pts = []
        for k in range(17):
            ang = (2.0 * math.pi * k) / 16.0
            px = math.sin(ang) * ring_r * hs
            pz = max(0.008 * hs, min(0.165 * hs, web_center_z + math.cos(ang) * ring_r * hs * 1.04))
            py = eval_loft_surface_y(head_rings, px, pz, front=True, push=0.0024)
            pts.append((px, py, pz, 0.0019 * hs))
        add_tube_along_curve(f"HeadWebRing_{c_idx}", pts, m_black, parent=rig["head"], segments=6)

    # --- SLEEK WEB-SHOOTER WRIST CUFFS WITH TINY SILVER NOZZLES ---
    for side, fore in [("L", rig["forearmL"]), ("R", rig["forearmR"])]:
        wz = -rig["forearm_len"] + 0.022 * scale
        add_torus(f"WebShooterCuff_{side}", 0.037 * bulk, 0.007 * bulk, m_black, parent=fore, location=(0.0, 0.0, wz))
        add_cylinder(
            f"WebNozzle_{side}",
            0.0075 * bulk,
            0.0055 * bulk,
            0.022 * scale,
            m_silver,
            parent=fore,
            segments=10,
            location=(0.0, -0.038 * slim, wz - 0.008 * scale),
            rotation=(math.radians(-16), 0.0, 0.0),
        )
        for cap_sign in (-1.0, 1.0):
            add_cylinder(
                f"WebCartridge_{side}_{cap_sign}",
                0.005 * bulk,
                0.005 * bulk,
                0.016 * scale,
                m_silver,
                parent=fore,
                segments=8,
                location=(cap_sign * 0.034 * bulk, -0.012 * slim, wz),
            )

    export_glb(os.path.join(out_dir, "hero_spiderman.glb"))


# ---------------------------------------------------------------------------
# 2. IRON MAN (hero_ironman.glb) — Mark-Series Armor + Heroic Flight Stand!
# ---------------------------------------------------------------------------

def _add_ironman_faceplate(parent, mat_gold, mat_dark, mat_cyan, hs=1.0):
    """Sculpt Iron Man's unmistakable angular burnished-gold Mark faceplate with glowing cyan eye slits & chin vent."""
    bm = bmesh.new()
    levels = [
        (0.008, 0.030, -0.082, 0.012),
        (0.032, 0.048, -0.088, 0.016),
        (0.062, 0.064, -0.090, 0.022),
        (0.086, 0.066, -0.088, 0.024),
        (0.114, 0.060, -0.091, 0.020),
        (0.146, 0.044, -0.080, 0.018),
    ]
    grid = []
    for r_idx, (z, hw, yc, yrec) in enumerate(levels):
        row = []
        for c_idx in range(7):
            u = (c_idx / 6.0) * 2.0 - 1.0
            x = u * hw * hs
            z_mod = z * hs
            if r_idx == 5 and abs(u) < 0.35:
                z_mod -= 0.010 * hs * (1.0 - abs(u) / 0.35)
            ridge = -0.005 * hs * (1.0 - abs(u)) if r_idx in (2, 3, 4) else 0.0
            y = (yc + yrec * (u * u)) * hs + ridge
            row.append(bm.verts.new((x, y, z_mod)))
        grid.append(row)

    for r in range(len(grid) - 1):
        for c in range(len(grid[0]) - 1):
            bm.faces.new((grid[r][c], grid[r][c + 1], grid[r + 1][c + 1], grid[r + 1][c]))

    finalize_mesh(bm, "IronManFaceplate", mat_gold, parent=parent, solidify=0.008, bevel=0.0025, subsurf=0, smooth=False)

    for sign in (-1.0, 1.0):
        add_box(
            f"IronEyeSocket_{sign}",
            (0.036 * hs, 0.014 * hs, 0.015 * hs),
            mat_dark,
            parent=parent,
            location=(sign * 0.027 * hs, -0.087 * hs, 0.088 * hs),
            rotation=(0.0, sign * math.radians(-10), sign * math.radians(-14)),
            bevel=0.002,
            smooth=False,
        )
        add_box(
            f"IronEyeGlow_{sign}",
            (0.032 * hs, 0.012 * hs, 0.009 * hs),
            mat_cyan,
            parent=parent,
            location=(sign * 0.027 * hs, -0.091 * hs, 0.088 * hs),
            rotation=(0.0, sign * math.radians(-10), sign * math.radians(-14)),
            bevel=0.0015,
            smooth=False,
        )

    add_box(
        "IronMouthSlit",
        (0.044 * hs, 0.012 * hs, 0.007 * hs),
        mat_dark,
        parent=parent,
        location=(0.0, -0.091 * hs, 0.032 * hs),
        bevel=0.001,
        smooth=False,
    )


def build_hero_ironman(out_dir):
    """Iron Man — Glossy hot-rod metallic crimson & burnished gold Mark armor, Arc Reactor, repulsors & twin cyan flight plumes."""
    clear_scene()
    m_red = make_material("IronCrimson", "#b91c1c", metallic=0.86, roughness=0.20, coat=0.62, coat_roughness=0.10)
    m_gold = make_material("IronGold", "#f59e0b", metallic=0.93, roughness=0.18, coat=0.38, coat_roughness=0.12)
    m_dark = make_material("IronGunmetal", "#1e293b", metallic=0.80, roughness=0.32)
    m_cyan = make_material(
        "IronArcCyan", "#e0f2fe", metallic=0.05, roughness=0.10,
        emission_hex="#38bdf8", emission_strength=5.6,
    )
    m_plume_core = make_material(
        "IronJetCore", "#f0f9ff", metallic=0.0, roughness=0.10,
        emission_hex="#38bdf8", emission_strength=4.8, alpha=0.86,
    )
    m_plume_outer = make_material(
        "IronJetPlume", "#38bdf8", metallic=0.0, roughness=0.15, coat=0.40,
        emission_hex="#0284c7", emission_strength=2.4, alpha=0.42,
    )

    mats = {
        "primary": m_red,
        "secondary": m_gold,
        "accent": m_gold,
        "torso": m_red,
        "pelvis": m_red,
        "belt": m_gold,
        "buckle": m_red,
        "neck": m_gold,
        "deltoid": m_red,
        "pauldron": m_red,
        "upper_arm": m_gold,
        "elbow": m_red,
        "forearm": m_red,
        "hand": m_red,
        "hand_accent": m_gold,
        "hand_glow": m_cyan,
        "thigh": m_gold,
        "knee": m_red,
        "boot": m_red,
    }

    scale, bulk, slim = 1.02, 1.06, 0.98
    rig = build_articulated_humanoid({
        "scale": scale,
        "bulk": bulk,
        "slim": slim,
        "hover_z": 0.24,
        "torso_pitch": -4.0,
        "head_pitch": 4.0,
        "hip_pitch_l": -18.0,
        "knee_bend_l": 28.0,
        "hip_pitch_r": 6.0,
        "knee_bend_r": 8.0,
        "hip_splay": 10.0,
        "hover_foot_pitch": 18.0,
        "shoulder_out_l": 24.0,
        "shoulder_out_r": 24.0,
        "shoulder_pitch_l": -18.0,
        "shoulder_pitch_r": -18.0,
        "forearm_bend_l": -22.0,
        "forearm_bend_r": -22.0,
        "hand_style": "open_repulsor",
        "pauldron_style": "ironman",
        "pauldron_scale": 1.02,
        "gauntlet_bulk": 1.08,
        "has_belt": True,
        "belt_height": 0.034,
        "has_kneepads": True,
        "armor_facet": 0.032,
        "pec_strength": 0.022,
        "ab_strength": 0.010,
        "materials": mats,
    })

    t_rings = rig["torso_rings"]

    # --- ICONIC MARK-SERIES HELMET & ANGULAR GOLD FACEPLATE ---
    hs = 1.01
    add_sculpted_loft(
        "IronHelmDome",
        [
            {"z": 0.000 * hs, "rx": 0.048 * hs, "ry": 0.056 * hs, "oy": -0.004 * hs, "armor_facet": 0.03},
            {"z": 0.038 * hs, "rx": 0.072 * hs, "ry": 0.080 * hs, "oy": 0.000 * hs, "jaw": 0.75 * hs, "armor_facet": 0.03},
            {"z": 0.088 * hs, "rx": 0.078 * hs, "ry": 0.086 * hs, "oy": 0.005 * hs, "armor_facet": 0.03},
            {"z": 0.138 * hs, "rx": 0.076 * hs, "ry": 0.088 * hs, "oy": 0.010 * hs, "armor_facet": 0.03},
            {"z": 0.172 * hs, "rx": 0.052 * hs, "ry": 0.066 * hs, "oy": 0.014 * hs},
            {"z": 0.186 * hs, "rx": 0.020 * hs, "ry": 0.028 * hs, "oy": 0.014 * hs},
        ],
        m_red,
        parent=rig["head"],
        segments=24,
        subsurf=1,
    )
    add_box("IronCrownRidge", (0.024 * hs, 0.135 * hs, 0.026 * hs), m_red, parent=rig["head"], location=(0.0, 0.018 * hs, 0.176 * hs), rotation=(math.radians(-10), 0.0, 0.0), bevel=0.005, smooth=False)
    for sign in (-1.0, 1.0):
        add_cylinder(
            f"IronEarDisc_{sign}",
            0.022 * hs, 0.018 * hs, 0.014 * hs,
            m_gold,
            parent=rig["head"],
            segments=16,
            location=(sign * 0.076 * hs, 0.004 * hs, 0.084 * hs),
            rotation=(0.0, math.radians(90), 0.0),
            bevel=0.002,
        )
    _add_ironman_faceplate(rig["head"], m_gold, m_dark, m_cyan, hs=hs)

    # --- BEVELED LAYERED CHEST ARMOR + RECESSED GLOWING CYAN ARC REACTOR ---
    for sign in (-1.0, 1.0):
        pec_y = eval_loft_surface_y(t_rings, sign * 0.062 * bulk, 0.215 * scale, front=True, push=-0.004)
        add_box(
            f"IronChestPlate_{sign}",
            (0.088 * bulk, 0.034 * slim, 0.105 * scale),
            m_red,
            parent=rig["torso"],
            location=(sign * 0.062 * bulk, pec_y, 0.215 * scale),
            rotation=(math.radians(-10), 0.0, sign * math.radians(18)),
            bevel=0.012,
            smooth=False,
        )
        add_box(
            f"IronCollarGold_{sign}",
            (0.062 * bulk, 0.042 * slim, 0.024 * scale),
            m_gold,
            parent=rig["torso"],
            location=(sign * 0.090 * bulk, -0.060 * slim, 0.292 * scale),
            rotation=(math.radians(16), sign * math.radians(-18), 0.0),
            bevel=0.005,
            smooth=False,
        )
        add_box(
            f"IronRibGold_{sign}",
            (0.038 * bulk, 0.046 * slim, 0.078 * scale),
            m_gold,
            parent=rig["torso"],
            location=(sign * 0.116 * bulk, -0.048 * slim, 0.108 * scale),
            rotation=(0.0, 0.0, sign * math.radians(24)),
            bevel=0.006,
            smooth=False,
        )
        add_box(
            f"IronBackFlap_{sign}",
            (0.058 * bulk, 0.022 * slim, 0.125 * scale),
            m_red,
            parent=rig["torso"],
            location=(sign * 0.068 * bulk, 0.112 * slim, 0.225 * scale),
            rotation=(math.radians(16), 0.0, -sign * math.radians(16)),
            bevel=0.006,
            smooth=False,
        )

    arc_y = eval_loft_surface_y(t_rings, 0.0, 0.216 * scale, front=True, push=0.006)
    arc_rot = (math.radians(80), 0.0, 0.0)
    add_cylinder("ArcHousing", 0.044 * bulk, 0.046 * bulk, 0.022, m_dark, parent=rig["torso"], segments=24, location=(0.0, arc_y, 0.216 * scale), rotation=arc_rot)
    add_torus("ArcGoldBezel", 0.042 * bulk, 0.008 * bulk, m_gold, parent=rig["torso"], major_seg=28, location=(0.0, arc_y - 0.009, 0.218 * scale), rotation=arc_rot)
    add_cylinder("ArcCoreGlow", 0.034 * bulk, 0.032 * bulk, 0.012, m_cyan, parent=rig["torso"], segments=24, location=(0.0, arc_y - 0.008, 0.218 * scale), rotation=arc_rot)

    for side, fore, shin, sign in [
        ("L", rig["forearmL"], rig["shinL"], -1.0),
        ("R", rig["forearmR"], rig["shinR"], 1.0),
    ]:
        add_box(
            f"IronGauntletGold_{side}",
            (0.040 * bulk, 0.024 * slim, 0.115 * scale),
            m_gold,
            parent=fore,
            location=(sign * 0.034 * bulk, -0.006, -0.088 * scale),
            rotation=(0.0, sign * math.radians(-8), 0.0),
            bevel=0.006,
            smooth=False,
        )
        add_box(
            f"IronShinGoldPlate_{side}",
            (0.066 * bulk, 0.032 * slim, 0.155 * scale),
            m_gold,
            parent=shin,
            location=(0.0, -0.044 * slim, -0.105 * scale),
            rotation=(math.radians(5), 0.0, 0.0),
            bevel=0.009,
            smooth=False,
        )
        add_box(
            f"IronHipPod_{side}",
            (0.028 * bulk, 0.068 * slim, 0.064 * scale),
            m_gold,
            parent=rig["pelvis"],
            location=(sign * 0.124 * bulk, 0.0, 0.012 * scale),
            rotation=(0.0, sign * math.radians(10), 0.0),
            bevel=0.008,
            smooth=False,
        )

    # --- HEROIC TRANSLUCENT JET-THRUST FLIGHT STAND (Anchored cleanly at z = 0.0!) ---
    stand_root = make_empty("FlightStandRoot", parent=rig["root"])
    for side in ("L", "R"):
        sole = rig["boot_soles"][side]
        top_pt = Vector((sole.x, sole.y + 0.012, sole.z + 0.024))
        bot_pt = Vector((sole.x * 1.08, sole.y + 0.025, 0.0))
        add_cylinder(
            f"BootThruster_{side}",
            0.028 * bulk, 0.022 * bulk, 0.016,
            m_cyan,
            parent=stand_root,
            segments=16,
            location=(top_pt.x, top_pt.y, top_pt.z - 0.006),
        )
        core_pts = []
        outer_pts = []
        steps = 10
        for i in range(steps):
            t = i / (steps - 1)
            p = top_pt.lerp(bot_pt, t)
            ripple = 1.0 + 0.12 * math.sin(t * math.pi * 5.0)
            r_core = (0.020 + 0.024 * (t ** 1.15)) * ripple
            r_outer = (0.036 + 0.056 * (t ** 1.10)) * ripple
            core_pts.append((p.x, p.y, p.z, r_core))
            outer_pts.append((p.x, p.y, p.z, r_outer))

        add_tube_along_curve(f"JetCore_{side}", core_pts, m_plume_core, parent=stand_root, segments=14, subsurf=1)
        add_tube_along_curve(f"JetPlume_{side}", outer_pts, m_plume_outer, parent=stand_root, segments=18, subsurf=1)

        for r_idx, frac in enumerate([0.28, 0.62]):
            rp = top_pt.lerp(bot_pt, frac)
            add_torus(
                f"ShockRing_{side}_{r_idx}",
                0.044 + 0.030 * frac,
                0.007,
                m_cyan,
                parent=stand_root,
                major_seg=22,
                location=(rp.x, rp.y, rp.z),
            )
        add_loft(
            f"ThrustBaseCloud_{side}",
            [
                (0.000, 0.118, 0.118),
                (0.018, 0.112, 0.112),
                (0.042, 0.072, 0.072),
            ],
            m_plume_outer,
            parent=stand_root,
            segments=20,
            location=(bot_pt.x, bot_pt.y, 0.0),
            subsurf=1,
        )

    add_loft(
        "ThrustPlinthBridge",
        [
            (0.000, 0.215, 0.125),
            (0.016, 0.195, 0.110),
            (0.030, 0.135, 0.075),
        ],
        m_plume_outer,
        parent=stand_root,
        segments=24,
        location=(0.0, 0.012, 0.0),
        subsurf=1,
    )

    export_glb(os.path.join(out_dir, "hero_ironman.glb"))


# ---------------------------------------------------------------------------
# 3. THOR (hero_thor.glb) — Winged Silver Helm, Golden Hair, 6 Chest Discs, Mjolnir!
# ---------------------------------------------------------------------------

def build_hero_thor(out_dir):
    """Thor — Towering heavily muscled Asgardian powerhouse with bare arms, winged silver helm, golden hair, 6 chest discs, crimson cape & lightning Mjolnir."""
    clear_scene()
    m_navy = make_material("ThorNavyTunic", "#111827", metallic=0.14, roughness=0.42, coat=0.22, sheen=0.25)
    m_silver = make_material("ThorAsgardSilver", "#cbd5e1", metallic=0.92, roughness=0.18, coat=0.28)
    m_uru = make_material("ThorUruSteel", "#94a3b8", metallic=0.92, roughness=0.20, coat=0.25)
    m_skin = make_material("ThorSkin", "#e6b08a", metallic=0.0, roughness=0.44, coat=0.08)
    m_hair = make_material("ThorGoldHair", "#eab308", metallic=0.12, roughness=0.38, sheen=0.42)
    m_beard = make_material("ThorGoldBeard", "#ca8a04", metallic=0.08, roughness=0.46, sheen=0.32)
    m_cape = make_material("ThorCrimsonCape", "#b91c1c", metallic=0.0, roughness=0.58, sheen=0.45)
    m_leather = make_material("ThorLeather", "#5c2d16", metallic=0.05, roughness=0.58)
    m_gold = make_material("ThorGoldTrim", "#d97706", metallic=0.86, roughness=0.24)
    m_eye = make_material(
        "ThorBattleEye", "#e0f2fe", metallic=0.0, roughness=0.10,
        emission_hex="#38bdf8", emission_strength=2.8,
    )
    m_lightning = make_material(
        "ThorLightning", "#e0f2fe", metallic=0.0, roughness=0.10,
        emission_hex="#38bdf8", emission_strength=6.2,
    )

    mats = {
        "primary": m_navy,
        "secondary": m_silver,
        "accent": m_silver,
        "torso": m_navy,
        "pelvis": m_navy,
        "belt": m_leather,
        "buckle": m_gold,
        "neck": m_skin,
        "deltoid": m_skin,
        "upper_arm": m_skin,
        "elbow": m_skin,
        "forearm": m_skin,
        "hand": m_skin,
        "thigh": m_navy,
        "knee": m_silver,
        "boot": m_leather,
    }

    scale, bulk, slim = 1.12, 1.26, 1.10
    rig = build_articulated_humanoid({
        "scale": scale,
        "bulk": bulk,
        "slim": slim,
        "hip_x": 0.098,
        "shoulder_x": 0.194,
        "torso_pitch": 3.0,
        "torso_yaw": -4.0,
        "head_pitch": -3.0,
        "head_yaw": 4.0,
        "hip_pitch": -8.0,
        "knee_bend": 12.0,
        "hip_splay": 11.0,
        "shoulder_out_l": 18.0,
        "shoulder_out_r": 22.0,
        "shoulder_pitch_l": -10.0,
        "shoulder_pitch_r": -22.0,
        "forearm_bend_l": -22.0,
        "forearm_bend_r": -34.0,
        "hand_style": "fist",
        "pauldron_style": None,
        "gauntlet_bulk": 1.04,
        "has_belt": True,
        "belt_height": 0.044,
        "has_kneepads": True,
        "pec_strength": 0.028,
        "ab_strength": 0.015,
        "lat_strength": 0.026,
        "trap_strength": 0.022,
        "bicep_strength": 0.017,
        "quad_strength": 0.020,
        "materials": mats,
    })

    t_rings = rig["torso_rings"]

    # --- 6 GLEAMING METALLIC SILVER CIRCULAR CHEST ARMOR DISCS (2 Columns x 3!) ---
    disc_rows = [
        (0.244 * scale, 0.072 * bulk, -12.0),
        (0.172 * scale, 0.064 * bulk, -2.0),
        (0.102 * scale, 0.056 * bulk, 6.0),
    ]
    for r_idx, (dz, dx, tilt_deg) in enumerate(disc_rows):
        for sign in (-1.0, 1.0):
            dy = eval_loft_surface_y(t_rings, sign * dx, dz, front=True, push=0.0055)
            add_cylinder(
                f"ThorChestDisc_{r_idx}_{sign}",
                0.032 * bulk, 0.029 * bulk, 0.015,
                m_silver,
                parent=rig["torso"],
                segments=22,
                location=(sign * dx, dy, dz),
                rotation=(math.radians(90 + tilt_deg), 0.0, sign * math.radians(18)),
                bevel=0.003,
            )

    add_loft(
        "ThorTunicSkirt",
        [
            (-0.095 * scale, 0.145 * bulk, 0.112 * slim),
            (-0.025 * scale, 0.132 * bulk, 0.098 * slim),
            (0.030 * scale, 0.122 * bulk, 0.092 * slim),
        ],
        m_navy,
        parent=rig["pelvis"],
        segments=24,
        subsurf=1,
    )

    for side, fore, shin in [
        ("L", rig["forearmL"], rig["shinL"]),
        ("R", rig["forearmR"], rig["shinR"]),
    ]:
        add_loft(
            f"ThorWristBracer_{side}",
            [
                (-0.092 * scale, 0.049 * bulk, 0.048 * slim),
                (-0.132 * scale, 0.044 * bulk, 0.043 * slim),
                (-0.165 * scale, 0.041 * bulk, 0.040 * slim),
            ],
            m_silver,
            parent=fore,
            segments=18,
            subsurf=1,
        )
        add_torus(f"ThorBracerBand_{side}", 0.046 * bulk, 0.006 * bulk, m_gold, parent=fore, location=(0.0, 0.0, -0.105 * scale))
        add_torus(f"ThorBootCuff_{side}", 0.058 * bulk, 0.010 * bulk, m_silver, parent=shin, location=(0.0, 0.0, 0.014 * scale))
        for b_idx, bz in enumerate([-0.055, -0.115, -0.165]):
            add_torus(f"ThorBootStrap_{side}_{b_idx}", 0.052 * bulk, 0.007 * bulk, m_gold, parent=shin, location=(0.0, 0.0, bz * scale))

    # --- CHISELED HUMAN SUPERHERO FACE + GOLDEN BEARD + WINGED SILVER HELM + GOLDEN HAIR! ---
    hs = 1.06
    build_human_head_sculpt(
        rig["head"],
        skin_mat=m_skin,
        eye_mat=m_eye,
        brow_mat=m_beard,
        beard_mat=m_beard,
        head_scale=hs,
        with_ears=False,
        with_face_features=True,
        with_beard=True,
        glowing_eyes=True,
    )

    # Generous sculpted Silver Asgardian Helmet enveloping brow cleanly with ZERO skin bleed!
    add_loft(
        "ThorHelmDome",
        [
            (0.098 * hs, 0.088 * hs, 0.104 * hs, 0.0, -0.005 * hs),
            (0.134 * hs, 0.088 * hs, 0.104 * hs, 0.0, -0.002 * hs),
            (0.170 * hs, 0.070 * hs, 0.084 * hs, 0.0, 0.004 * hs),
            (0.194 * hs, 0.032 * hs, 0.042 * hs, 0.0, 0.006 * hs),
        ],
        m_silver,
        parent=rig["head"],
        segments=26,
        subsurf=1,
    )
    add_torus("ThorHelmBrowRim", 0.094 * hs, 0.010 * hs, m_silver, parent=rig["head"], location=(0.0, -0.005 * hs, 0.105 * hs), rotation=(math.radians(5), 0.0, 0.0))
    add_box("ThorHelmCrest", (0.022 * hs, 0.148 * hs, 0.034 * hs), m_silver, parent=rig["head"], location=(0.0, 0.008 * hs, 0.186 * hs), rotation=(math.radians(-8), 0.0, 0.0), bevel=0.005)
    for sign in (-1.0, 1.0):
        add_feathered_wing(
            f"ThorHelmWing_{sign}",
            m_silver,
            parent=rig["head"],
            sign=sign,
            location=(sign * 0.088 * hs, 0.002 * hs, 0.124 * hs),
            scale=hs * 1.18,
        )

    # Flowing sculpted GOLDEN HAIR LOCKS cascading from under helmet down over neck & shoulders!
    hair_angles = [-112, -88, -64, -40, -18, 0, 18, 40, 64, 88, 112]
    for h_idx, h_deg in enumerate(hair_angles):
        ha = math.radians(h_deg)
        sx = math.sin(ha) * 0.084 * hs
        sy = math.cos(ha) * 0.092 * hs
        wave_sign = 1.0 if (h_idx % 2 == 0) else -1.0
        is_side = abs(h_deg) > 75
        lock_len = (0.205 if not is_side else 0.172) * hs
        pts = [
            (sx * 0.94, sy * 0.94, 0.102 * hs, 0.017 * hs, 0.014 * hs),
            (sx * 1.12, sy * 1.08 + 0.014 * hs, 0.045 * hs, 0.019 * hs, 0.015 * hs),
            (sx * 1.28 + wave_sign * 0.012 * hs, sy * 1.18 + (0.026 if not is_side else -0.018) * hs, -0.018 * hs, 0.017 * hs, 0.013 * hs),
            (sx * 1.38 + wave_sign * 0.018 * hs, sy * 1.12 + (0.044 if not is_side else -0.032) * hs, 0.102 * hs - lock_len, 0.005 * hs, 0.004 * hs),
        ]
        add_tube_along_curve(f"ThorHairLock_{h_idx}", pts, m_hair, parent=rig["head"], segments=8, subsurf=1)

    # --- DRAMATIC BROAD ROYAL CRIMSON CAPE WITH SILVER SHOULDER CLASPS ---
    for sign in (-1.0, 1.0):
        cy_clasp = eval_loft_surface_y(t_rings, sign * 0.122 * bulk, 0.282 * scale, front=True, push=0.006)
        add_cylinder(
            f"ThorCapeClasp_{sign}",
            0.030 * bulk, 0.026 * bulk, 0.015,
            m_silver,
            parent=rig["torso"],
            segments=18,
            location=(sign * 0.122 * bulk, cy_clasp, 0.282 * scale),
            rotation=(math.radians(72), sign * math.radians(-18), 0.0),
            bevel=0.003,
        )
    add_cape(
        "ThorCrimsonCapeMesh",
        m_cape,
        rig["cape"],
        top_width=0.38 * bulk,
        bottom_width=0.64 * bulk,
        length=0.76 * scale,
        flare_back=0.28 * scale,
        wave_amp=0.030,
        thickness=0.016,
        shoulder_wrap_amt=0.115 * slim,
    )

    # --- ICONIC MJOLNIR GRIPPED IN RIGHT FIST + CRACKLING ELECTRIC-BLUE LIGHTNING! ---
    # ForearmR is pitched -56 deg forward; +18 deg local holds Mjolnir proudly +38 deg forward-upward!
    mj_pivot = make_empty(
        "MjolnirPivot",
        parent=rig["forearmR"],
        location=(0.008 * bulk, -0.026 * slim, -rig["forearm_len"] - 0.026 * scale),
        rotation=(math.radians(18), math.radians(-10), math.radians(-8)),
    )
    add_cylinder("MjolnirHandle", 0.017 * scale, 0.016 * scale, 0.27 * scale, m_leather, parent=mj_pivot, segments=14, location=(0.0, -0.055 * scale, 0.0), rotation=(math.radians(90), 0.0, 0.0))
    for w_idx in range(6):
        wy = 0.060 * scale - w_idx * 0.036 * scale
        add_torus(f"MjolnirWrap_{w_idx}", 0.018 * scale, 0.004 * scale, m_leather, parent=mj_pivot, major_seg=14, location=(0.0, wy, 0.0), rotation=(math.radians(90), 0.0, 0.0))
    add_cylinder("MjolnirPommel", 0.024 * scale, 0.020 * scale, 0.026 * scale, m_silver, parent=mj_pivot, segments=14, location=(0.0, 0.088 * scale, 0.0), rotation=(math.radians(90), 0.0, 0.0), bevel=0.003)
    add_tube_along_curve(
        "MjolnirLeatherLoop",
        [
            (0.0, 0.095 * scale, 0.0, 0.005 * scale),
            (0.018 * scale, 0.135 * scale, -0.028 * scale, 0.005 * scale),
            (0.006 * scale, 0.165 * scale, -0.052 * scale, 0.005 * scale),
            (-0.018 * scale, 0.135 * scale, -0.030 * scale, 0.005 * scale),
            (0.0, 0.095 * scale, 0.0, 0.005 * scale),
        ],
        m_leather,
        parent=mj_pivot,
        segments=8,
    )
    head_y = -0.225 * scale
    add_box(
        "MjolnirHead",
        (0.132 * scale, 0.215 * scale, 0.128 * scale),
        m_uru,
        parent=mj_pivot,
        location=(0.0, head_y, 0.0),
        bevel=0.018 * scale,
        smooth=False,
    )
    for e_sign in (-1.0, 1.0):
        add_box(
            f"MjolnirTrim_{e_sign}",
            (0.138 * scale, 0.022 * scale, 0.134 * scale),
            m_silver,
            parent=mj_pivot,
            location=(0.0, head_y + e_sign * 0.072 * scale, 0.0),
            bevel=0.004 * scale,
            smooth=False,
        )
        add_box(
            f"MjolnirFaceCap_{e_sign}",
            (0.092 * scale, 0.012 * scale, 0.088 * scale),
            m_silver,
            parent=mj_pivot,
            location=(0.0, head_y + e_sign * 0.108 * scale, 0.0),
            bevel=0.004 * scale,
            smooth=False,
        )
    add_cylinder("MjolnirTopNut", 0.026 * scale, 0.020 * scale, 0.022 * scale, m_silver, parent=mj_pivot, segments=6, location=(0.0, head_y, 0.068 * scale), bevel=0.003)

    lightning_arcs = [
        [
            (-0.072, head_y + 0.08, 0.048, 0.0060),
            (-0.105, head_y + 0.02, 0.082, 0.0052),
            (-0.075, head_y - 0.04, 0.062, 0.0048),
            (-0.118, head_y - 0.10, 0.095, 0.0038),
            (-0.068, head_y - 0.14, 0.035, 0.0022),
        ],
        [
            (0.072, head_y + 0.07, -0.042, 0.0060),
            (0.112, head_y + 0.01, -0.078, 0.0052),
            (0.082, head_y - 0.05, -0.045, 0.0046),
            (0.122, head_y - 0.11, -0.085, 0.0036),
            (0.064, head_y - 0.13, -0.020, 0.0022),
        ],
        [
            (0.025, head_y - 0.11, 0.058, 0.0058),
            (-0.028, head_y - 0.15, 0.098, 0.0048),
            (0.042, head_y - 0.17, 0.028, 0.0042),
            (-0.018, head_y - 0.14, -0.062, 0.0025),
        ],
        [
            (-0.055, head_y + 0.09, -0.025, 0.0052),
            (-0.088, head_y + 0.14, 0.018, 0.0044),
            (-0.035, head_y + 0.18, -0.032, 0.0036),
            (0.022, head_y + 0.22, 0.010, 0.0020),
        ],
    ]
    for a_idx, pts in enumerate(lightning_arcs):
        scaled_pts = [(p[0] * scale, p[1], p[2] * scale, p[3] * scale) for p in pts]
        add_tube_along_curve(f"MjolnirLightning_{a_idx}", scaled_pts, m_lightning, parent=mj_pivot, segments=6, smooth=False)

    export_glb(os.path.join(out_dir, "hero_thor.glb"))


# ---------------------------------------------------------------------------
# 4. DOCTOR DOOM (villain_doom.glb) — Hooded Cloak, Iron Mask, Gold Chain & Mystic Rings!
# ---------------------------------------------------------------------------

def build_villain_doom(out_dir):
    """Doctor Doom — Regal Latverian monarch in riveted brushed-steel armor, emerald tunic/tabard, pointed hood, iron mask, twin gold clasps/chain & mystic emerald rings."""
    clear_scene()
    m_steel = make_material("DoomBrushedSteel", "#94a3b8", metallic=0.90, roughness=0.23, coat=0.26)
    m_steel_dark = make_material("DoomDarkSteel", "#334155", metallic=0.84, roughness=0.34)
    m_tunic = make_material("DoomEmeraldTunic", "#15803d", metallic=0.04, roughness=0.52, sheen=0.42)
    m_cloak = make_material("DoomEmeraldCloak", "#166534", metallic=0.04, roughness=0.58, sheen=0.48)
    m_gold = make_material("DoomOrnateGold", "#f59e0b", metallic=0.92, roughness=0.20, coat=0.25)
    m_leather = make_material("DoomLeatherBelt", "#451a03", metallic=0.06, roughness=0.56)
    m_shadow = make_material("DoomHoodShadow", "#070908", metallic=0.0, roughness=0.92)
    m_eye = make_material(
        "DoomGlareEyes", "#fef08a", metallic=0.0, roughness=0.10,
        emission_hex="#facc15", emission_strength=5.2,
    )
    m_mystic = make_material(
        "DoomEmeraldMystic", "#4ade80", metallic=0.0, roughness=0.12,
        emission_hex="#22c55e", emission_strength=5.0,
    )
    m_mystic_ribbon = make_material(
        "DoomMysticRibbon", "#22c55e", metallic=0.0, roughness=0.15,
        emission_hex="#16a34a", emission_strength=3.6, alpha=0.62,
    )

    mats = {
        "primary": m_steel,
        "secondary": m_tunic,
        "accent": m_gold,
        "torso": m_tunic,
        "pelvis": m_steel,
        "belt": m_leather,
        "buckle": m_gold,
        "neck": m_steel_dark,
        "deltoid": m_steel,
        "pauldron": m_steel,
        "upper_arm": m_steel,
        "elbow": m_steel_dark,
        "forearm": m_steel,
        "hand": m_steel,
        "thigh": m_steel,
        "knee": m_steel,
        "boot": m_steel,
    }

    scale, bulk, slim = 1.06, 1.12, 1.02
    rig = build_articulated_humanoid({
        "scale": scale,
        "bulk": bulk,
        "slim": slim,
        "torso_pitch": 0.0,
        "head_pitch": 2.0,
        "hip_pitch": -4.0,
        "knee_bend": 6.0,
        "hip_splay": 8.5,
        "shoulder_out_l": 18.0,
        "shoulder_pitch_l": -34.0,
        "forearm_bend_l": -36.0,
        "shoulder_out_r": 14.0,
        "shoulder_pitch_r": -6.0,
        "forearm_bend_r": -18.0,
        "hand_style_l": "open_repulsor",
        "hand_style_r": "fist",
        "pauldron_style": "doom",
        "pauldron_scale": 1.08,
        "gauntlet_bulk": 1.14,
        "gauntlet_cuff_flare": 1.12,
        "has_belt": True,
        "belt_height": 0.046,
        "has_kneepads": True,
        "armor_facet": 0.022,
        "pec_strength": 0.018,
        "ab_strength": 0.008,
        "materials": mats,
    })

    t_rings = rig["torso_rings"]

    # --- RIVETED STEEL GORGET + EMERALD DRAPED ARMORED TABARD SKIRT ---
    add_loft(
        "DoomSteelGorget",
        [
            (0.262 * scale, 0.142 * bulk, 0.098 * slim),
            (0.302 * scale, 0.106 * bulk, 0.082 * slim),
            (0.326 * scale, 0.072 * bulk, 0.068 * slim),
        ],
        m_steel,
        parent=rig["torso"],
        segments=22,
        subsurf=1,
    )
    for label, y_sign in [("Front", -1.0), ("Back", 1.0)]:
        grid = []
        for r in range(7):
            t = r / 6.0
            z = (0.025 - 0.295 * t) * scale
            half_w = (0.105 + 0.042 * t) * bulk
            y_out = y_sign * ((0.094 + 0.036 * (t ** 1.1)) * slim)
            row = []
            for c in range(7):
                u = (c / 6.0) * 2.0 - 1.0
                px = u * half_w
                wrap = -y_sign * 0.024 * (u * u) * slim
                pleat = y_sign * 0.007 * t * math.cos(u * math.pi * 2.0)
                row.append((px, y_out + wrap + pleat, z))
            grid.append(row)
        add_surface_grid(f"DoomTabard{label}", grid, m_tunic, parent=rig["pelvis"], thickness=0.012, subsurf=1)

    for p_idx, px in enumerate([-0.088, -0.046, 0.056]):
        add_box(
            f"DoomBeltPouch_{p_idx}",
            (0.036 * bulk, 0.030 * slim, 0.048 * scale),
            m_leather,
            parent=rig["pelvis"],
            location=(px * bulk, -0.098 * slim, 0.032 * scale),
            bevel=0.006,
        )
    add_box(
        "DoomHolster",
        (0.044 * bulk, 0.064 * slim, 0.115 * scale),
        m_leather,
        parent=rig["pelvis"],
        location=(0.142 * bulk, -0.018 * slim, -0.016 * scale),
        rotation=(math.radians(8), math.radians(-10), 0.0),
        bevel=0.010,
    )
    add_box(
        "DoomPistolGrip",
        (0.026 * bulk, 0.044 * slim, 0.044 * scale),
        m_steel_dark,
        parent=rig["pelvis"],
        location=(0.146 * bulk, -0.002 * slim, 0.048 * scale),
        rotation=(math.radians(-28), 0.0, 0.0),
        bevel=0.005,
    )

    for side, fore, shin in [
        ("L", rig["forearmL"], rig["shinL"]),
        ("R", rig["forearmR"], rig["shinR"]),
    ]:
        add_torus(f"DoomGauntletRim_{side}", 0.052 * bulk, 0.009 * bulk, m_steel, parent=fore, location=(0.0, 0.0, 0.002))
        add_torus(f"DoomBootRim_{side}", 0.058 * bulk, 0.009 * bulk, m_steel, parent=shin, location=(0.0, 0.0, 0.012 * scale))
        for r_idx, rz in enumerate([-0.045, -0.105, -0.165]):
            add_sphere(f"DoomShinRivet_{side}_{r_idx}", 0.007 * bulk, m_steel_dark, parent=shin, location=(0.0, -0.054 * slim, rz * scale), segments=8, rings=6)

    # --- TWIN ORNATE CIRCULAR GOLD CHEST CLASPS + DRAPED GOLD CHAIN ACROSS STERNUM! ---
    clasp_x = 0.098 * bulk
    clasp_z = 0.264 * scale
    clasp_y = eval_loft_surface_y(t_rings, clasp_x, clasp_z, front=True, push=0.009)
    for sign in (-1.0, 1.0):
        add_cylinder(
            f"DoomGoldClasp_{sign}",
            0.036 * bulk, 0.032 * bulk, 0.016,
            m_gold,
            parent=rig["torso"],
            segments=22,
            location=(sign * clasp_x, clasp_y, clasp_z),
            rotation=(math.radians(78), sign * math.radians(-14), 0.0),
            bevel=0.004,
        )
        add_sphere(
            f"DoomClaspGem_{sign}",
            0.014 * bulk,
            m_gold,
            parent=rig["torso"],
            location=(sign * clasp_x, clasp_y - 0.009, clasp_z + 0.002),
            segments=12,
            rings=8,
        )
    chain_pts = []
    for k in range(11):
        u = (k / 10.0) * 2.0 - 1.0
        cx = u * clasp_x * 0.92
        cz = clasp_z - (1.0 - u * u) * 0.048 * scale
        cy = eval_loft_surface_y(t_rings, cx, cz, front=True, push=0.011)
        chain_pts.append((cx, cy, cz, 0.0065 * bulk))
    add_tube_along_curve("DoomGoldChainCord", chain_pts, m_gold, parent=rig["torso"], segments=8)
    for k in range(1, 10):
        u = (k / 10.0) * 2.0 - 1.0
        cx = u * clasp_x * 0.92
        cz = clasp_z - (1.0 - u * u) * 0.048 * scale
        cy = eval_loft_surface_y(t_rings, cx, cz, front=True, push=0.012)
        rot_x = math.radians(90) if (k % 2 == 0) else math.radians(18)
        add_torus(
            f"DoomChainLink_{k}",
            0.011 * bulk, 0.0038 * bulk,
            m_gold,
            parent=rig["torso"],
            major_seg=12,
            minor_seg=6,
            location=(cx, cy, cz),
            rotation=(rot_x, math.radians(u * 24), 0.0),
        )

    # --- ICONIC HOODED EMERALD CLOAK + RIVETED METALLIC IRON DOOM MASK! ---
    hs = 1.04
    add_loft(
        "DoomHeadShadow",
        [
            (0.000 * hs, 0.062 * hs, 0.072 * hs, 0.0, 0.002 * hs),
            (0.075 * hs, 0.074 * hs, 0.084 * hs, 0.0, 0.004 * hs),
            (0.145 * hs, 0.066 * hs, 0.076 * hs, 0.0, 0.008 * hs),
        ],
        m_shadow,
        parent=rig["head"],
        segments=18,
        subsurf=1,
    )

    add_sculpted_loft(
        "DoomIronMaskBase",
        [
            {"z": 0.012 * hs, "rx": 0.048 * hs, "ry": 0.056 * hs, "oy": -0.016 * hs, "jaw": 1.05 * hs, "armor_facet": 0.04},
            {"z": 0.044 * hs, "rx": 0.062 * hs, "ry": 0.064 * hs, "oy": -0.014 * hs, "jaw": 0.75 * hs, "armor_facet": 0.04},
            {"z": 0.082 * hs, "rx": 0.066 * hs, "ry": 0.064 * hs, "oy": -0.012 * hs, "brow": -0.85 * hs, "cheek": 1.0 * hs},
            {"z": 0.110 * hs, "rx": 0.066 * hs, "ry": 0.068 * hs, "oy": -0.014 * hs, "brow": 0.65 * hs, "armor_facet": 0.04},
            {"z": 0.136 * hs, "rx": 0.056 * hs, "ry": 0.058 * hs, "oy": -0.008 * hs},
        ],
        m_steel,
        parent=rig["head"],
        segments=24,
        subsurf=1,
    )
    add_box("DoomMaskNose", (0.018 * hs, 0.026 * hs, 0.040 * hs), m_steel, parent=rig["head"], location=(0.0, -0.082 * hs, 0.078 * hs), rotation=(math.radians(-10), 0.0, 0.0), bevel=0.004, smooth=False)
    for sign in (-1.0, 1.0):
        add_box(
            f"DoomBrowBar_{sign}",
            (0.040 * hs, 0.022 * hs, 0.016 * hs),
            m_steel,
            parent=rig["head"],
            location=(sign * 0.026 * hs, -0.084 * hs, 0.104 * hs),
            rotation=(0.0, sign * math.radians(-14), sign * math.radians(-10)),
            bevel=0.003,
            smooth=False,
        )
        add_box(
            f"DoomEyeSocket_{sign}",
            (0.030 * hs, 0.016 * hs, 0.016 * hs),
            m_shadow,
            parent=rig["head"],
            location=(sign * 0.026 * hs, -0.078 * hs, 0.086 * hs),
            rotation=(0.0, sign * math.radians(-12), sign * math.radians(-12)),
            bevel=0.002,
        )
        add_sphere(
            f"DoomEyeGlow_{sign}",
            0.0088 * hs,
            m_eye,
            parent=rig["head"],
            scale=(1.45, 0.65, 0.65),
            location=(sign * 0.026 * hs, -0.082 * hs, 0.086 * hs),
        )
        for r_idx, rz in enumerate([0.036, 0.062, 0.088]):
            add_sphere(
                f"DoomMaskRivet_{sign}_{r_idx}",
                0.0048 * hs,
                m_steel_dark,
                parent=rig["head"],
                location=(sign * 0.056 * hs, -0.058 * hs, rz * hs),
                segments=8,
                rings=6,
            )
    add_box("DoomMouthRecess", (0.062 * hs, 0.018 * hs, 0.024 * hs), m_shadow, parent=rig["head"], location=(0.0, -0.078 * hs, 0.036 * hs), bevel=0.002, smooth=False)
    for g_idx, gx in enumerate([-0.022, -0.011, 0.0, 0.011, 0.022]):
        add_box(
            f"DoomMouthBar_{g_idx}",
            (0.0052 * hs, 0.012 * hs, 0.026 * hs),
            m_steel,
            parent=rig["head"],
            location=(gx * hs, -0.085 * hs, 0.036 * hs),
            bevel=0.001,
            smooth=False,
        )

    # Deeply Sculpted Pointed Emerald-Green Hood wrapping smoothly down to collar!
    hood_grid = []
    for r in range(8):
        t = r / 7.0
        rx_h = (0.106 * (1.0 - 0.84 * (t ** 1.45)) + 0.010) * hs
        rz_h = (0.106 * (1.0 - 0.80 * (t ** 1.45)) + 0.012) * hs
        y_h = (-0.072 + 0.225 * (t ** 1.05)) * hs
        zc_h = (0.092 + 0.055 * math.sin(t * math.pi * 0.72) + 0.022 * (t ** 1.6)) * hs
        row = []
        for c in range(13):
            u = (c / 12.0) * 2.0 - 1.0
            ang = u * math.radians(138)
            px = math.sin(ang) * rx_h
            peak_lift = 0.018 * hs * ((1.0 - abs(u)) ** 2.2) * (1.0 - 0.4 * t)
            pz = zc_h + math.cos(ang) * rz_h + peak_lift
            brow_overhang = -0.026 * hs * ((1.0 - t) ** 1.5) * max(0.0, math.cos(ang))
            row.append((px, y_h + brow_overhang, pz))
        hood_grid.append(row)
    add_surface_grid("DoomEmeraldHood", hood_grid, m_cloak, parent=rig["head"], thickness=0.016, subsurf=1)

    add_cape(
        "DoomEmeraldCloakMesh",
        m_cloak,
        rig["cape"],
        top_width=0.38 * bulk,
        bottom_width=0.62 * bulk,
        length=0.78 * scale,
        flare_back=0.26 * scale,
        wave_amp=0.028,
        thickness=0.016,
        shoulder_wrap_amt=0.125 * slim,
    )

    # --- SWIRLING GLOWING EMERALD-GREEN MYSTIC ENERGY RINGS AROUND LEFT GAUNTLET! ---
    l_fore = rig["forearmL"]
    fz = -rig["forearm_len"] - 0.010 * scale
    add_torus("DoomMysticRing1", 0.088 * scale, 0.009 * scale, m_mystic, parent=l_fore, major_seg=28, location=(0.0, -0.022 * scale, fz), rotation=(math.radians(22), math.radians(18), 0.0))
    add_torus("DoomMysticRing2", 0.112 * scale, 0.007 * scale, m_mystic, parent=l_fore, major_seg=28, location=(0.0, -0.032 * scale, fz + 0.028 * scale), rotation=(math.radians(-26), math.radians(-22), 0.0))
    add_torus("DoomMysticRing3", 0.068 * scale, 0.006 * scale, m_mystic, parent=l_fore, major_seg=24, location=(0.0, -0.042 * scale, fz - 0.026 * scale), rotation=(math.radians(65), math.radians(-12), 0.0))
    spiral_pts = []
    for k in range(15):
        t = k / 14.0
        ang = t * math.pi * 3.2
        rad = (0.056 + 0.044 * math.sin(t * math.pi)) * scale
        spiral_pts.append((
            math.cos(ang) * rad,
            math.sin(ang) * rad - 0.015 * scale,
            fz - 0.045 * scale + 0.155 * scale * t,
            0.009 * scale * (1.0 - 0.45 * abs(t - 0.5)),
        ))
    add_tube_along_curve("DoomMysticSpiral", spiral_pts, m_mystic_ribbon, parent=l_fore, segments=8, subsurf=1)

    export_glb(os.path.join(out_dir, "villain_doom.glb"))


# ---------------------------------------------------------------------------
# 5. MAGNETO (villain_magneto.glb) — Swept Helmet, Purple Harness & Floating Magnetic Vortex!
# ---------------------------------------------------------------------------

def build_villain_magneto(out_dir):
    """Magneto — Commanding levitating mutant master in bold crimson & royal purple armor, swept horned helmet, double-tone cape & swirling magenta magnetic vortex stand."""
    clear_scene()
    m_crimson = make_material("MagnetoCrimson", "#dc2626", metallic=0.14, roughness=0.30, coat=0.36, sheen=0.22)
    m_helm_red = make_material("MagnetoHelmCrimson", "#dc2626", metallic=0.42, roughness=0.22, coat=0.55)
    m_purple = make_material("MagnetoPurple", "#7e22ce", metallic=0.38, roughness=0.26, coat=0.40)
    m_cape_purple = make_material("MagnetoCapePurple", "#6b21a8", metallic=0.05, roughness=0.52, sheen=0.48)
    m_cape_red = make_material("MagnetoCapeRed", "#b91c1c", metallic=0.05, roughness=0.54, sheen=0.42)
    m_skin = make_material("MagnetoSkin", "#e2b89a", metallic=0.0, roughness=0.44, coat=0.08)
    m_brow = make_material("MagnetoSilverBrow", "#e2e8f0", metallic=0.12, roughness=0.45)
    m_steel = make_material("MagnetoOrbitSteel", "#cbd5e1", metallic=0.94, roughness=0.16, coat=0.30)
    m_eye = make_material(
        "MagnetoGlowEyes", "#ffffff", metallic=0.0, roughness=0.10,
        emission_hex="#f0abfc", emission_strength=5.2,
    )
    m_mag_bright = make_material(
        "MagnetoMagBright", "#f5d0fe", metallic=0.0, roughness=0.12,
        emission_hex="#d946ef", emission_strength=5.0, alpha=0.84,
    )
    m_mag_vortex = make_material(
        "MagnetoVortexCone", "#a855f7", metallic=0.05, roughness=0.18, coat=0.42,
        emission_hex="#c026d3", emission_strength=2.8, alpha=0.44,
    )

    mats = {
        "primary": m_crimson,
        "secondary": m_purple,
        "accent": m_purple,
        "torso": m_crimson,
        "pelvis": m_purple,
        "belt": m_purple,
        "buckle": m_crimson,
        "neck": m_crimson,
        "deltoid": m_crimson,
        "upper_arm": m_crimson,
        "elbow": m_crimson,
        "forearm": m_purple,
        "hand": m_purple,
        "thigh": m_crimson,
        "knee": m_purple,
        "boot": m_purple,
    }

    scale, bulk, slim = 1.04, 1.05, 0.98
    rig = build_articulated_humanoid({
        "scale": scale,
        "bulk": bulk,
        "slim": slim,
        "hover_z": 0.26,
        "torso_pitch": -4.0,
        "head_pitch": 4.0,
        "hip_pitch_l": -10.0,
        "knee_bend_l": 18.0,
        "hip_pitch_r": 4.0,
        "knee_bend_r": 8.0,
        "hip_splay": 8.0,
        "hover_foot_pitch": 20.0,
        "shoulder_out_l": 26.0,
        "shoulder_out_r": 26.0,
        "shoulder_pitch_l": -30.0,
        "shoulder_pitch_r": -30.0,
        "forearm_bend_l": -24.0,
        "forearm_bend_r": -24.0,
        "hand_style": "open_repulsor",
        "pauldron_style": None,
        "gauntlet_bulk": 1.12,
        "gauntlet_cuff_flare": 1.24,
        "boot_cuff_flare": 1.22,
        "has_belt": True,
        "belt_height": 0.042,
        "has_kneepads": False,
        "pec_strength": 0.023,
        "ab_strength": 0.013,
        "lat_strength": 0.020,
        "materials": mats,
    })

    t_rings = rig["torso_rings"]

    # --- ICONIC ROYAL PURPLE CHEST HARNESS / SHOULDER YOKE + FLARED CUFF RIMS ---
    harness_grid = []
    for r in range(5):
        t = r / 4.0
        z = (0.205 + 0.095 * t) * scale
        rx_h = (0.184 + 0.016 * math.sin(t * math.pi)) * bulk
        ry_h = (0.132 + 0.012 * math.sin(t * math.pi)) * slim
        row = []
        for c in range(13):
            u = (c / 12.0) * 2.0 - 1.0
            ang = -math.pi * 0.5 + u * math.radians(102)
            v_dip = -0.045 * scale * (1.0 - t) * ((1.0 - abs(u)) ** 1.6)
            px = math.cos(ang) * rx_h
            py = -0.016 * slim + math.sin(ang) * ry_h
            row.append((px, py, z + v_dip))
        harness_grid.append(row)
    add_surface_grid("MagnetoPurpleHarness", harness_grid, m_purple, parent=rig["torso"], thickness=0.014, subsurf=1)

    for sign, fore, shin in [(-1.0, rig["forearmL"], rig["shinL"]), (1.0, rig["forearmR"], rig["shinR"])]:
        cy_c = eval_loft_surface_y(t_rings, sign * 0.118 * bulk, 0.278 * scale, front=True, push=0.012)
        add_cylinder(
            f"MagnetoClasp_{sign}",
            0.028 * bulk, 0.024 * bulk, 0.016,
            m_purple,
            parent=rig["torso"],
            segments=18,
            location=(sign * 0.118 * bulk, cy_c, 0.278 * scale),
            rotation=(math.radians(74), sign * math.radians(-18), 0.0),
            bevel=0.004,
        )
        add_torus(f"MagnetoGauntletCuff_{sign}", 0.052 * bulk, 0.010 * bulk, m_purple, parent=fore, location=(0.0, 0.0, 0.008))
        add_torus(f"MagnetoBootCuff_{sign}", 0.062 * bulk, 0.012 * bulk, m_purple, parent=shin, location=(0.0, 0.0, 0.018 * scale))
        fz = -rig["forearm_len"] - 0.022 * scale
        add_torus(
            f"MagnetoHandRing1_{sign}",
            0.082 * scale, 0.008 * scale,
            m_mag_bright,
            parent=fore,
            major_seg=26,
            location=(0.0, -0.032 * scale, fz),
            rotation=(math.radians(24), sign * math.radians(22), 0.0),
        )
        add_torus(
            f"MagnetoHandRing2_{sign}",
            0.104 * scale, 0.006 * scale,
            m_mag_bright,
            parent=fore,
            major_seg=26,
            location=(0.0, -0.044 * scale, fz + 0.024 * scale),
            rotation=(math.radians(-26), sign * math.radians(-18), 0.0),
        )

    # --- SCULPTED MATURE HUMAN FACE + ICONIC SWEPT CRIMSON MAGNETO HELMET! ---
    hs = 1.03
    build_human_head_sculpt(
        rig["head"],
        skin_mat=m_skin,
        eye_mat=m_eye,
        brow_mat=m_brow,
        head_scale=hs,
        with_ears=False,
        with_face_features=True,
        with_beard=False,
        glowing_eyes=True,
    )
    helm_grid = []
    for r in range(8):
        t = r / 7.0
        z = (0.016 + 0.178 * t) * hs
        rx_h = (0.090 + 0.012 * math.sin(t * math.pi)) * (1.0 - 0.72 * (t ** 3.2)) * hs
        ry_h = (0.104 + 0.014 * math.sin(t * math.pi)) * (1.0 - 0.68 * (t ** 3.2)) * hs
        row = []
        for c in range(15):
            u = (c / 14.0) * 2.0 - 1.0
            span_deg = 128.0 if t < 0.50 else (128.0 + 52.0 * min(1.0, (t - 0.50) / 0.16))
            ang = math.pi * 0.5 + u * math.radians(span_deg)
            px = math.cos(ang) * rx_h
            py = -0.004 * hs + math.sin(ang) * ry_h
            if t < 0.52 and abs(u) > 0.78:
                cheek_push = ((abs(u) - 0.78) / 0.22) * (1.0 - t * 0.55)
                py -= 0.032 * hs * cheek_push
                px *= (1.0 - 0.10 * cheek_push)
            row.append((px, py, z))
        helm_grid.append(row)
    add_surface_grid("MagnetoHelmetShell", helm_grid, m_helm_red, parent=rig["head"], thickness=0.012, subsurf=1)

    add_loft(
        "MagnetoBrowPeak",
        [
            (0.084 * hs, 0.007 * hs, 0.010 * hs, 0.0, -0.112 * hs),
            (0.110 * hs, 0.030 * hs, 0.016 * hs, 0.0, -0.114 * hs),
            (0.136 * hs, 0.048 * hs, 0.016 * hs, 0.0, -0.104 * hs),
        ],
        m_helm_red,
        parent=rig["head"],
        segments=12,
        subsurf=1,
    )
    add_box("MagnetoHelmCrest", (0.020 * hs, 0.155 * hs, 0.034 * hs), m_purple, parent=rig["head"], location=(0.0, 0.008 * hs, 0.190 * hs), rotation=(math.radians(-10), 0.0, 0.0), bevel=0.005)
    for sign in (-1.0, 1.0):
        add_tube_along_curve(
            f"MagnetoCheekTrim_{sign}",
            [
                (sign * 0.046 * hs, -0.100 * hs, 0.114 * hs, 0.0068 * hs),
                (sign * 0.078 * hs, -0.082 * hs, 0.082 * hs, 0.0072 * hs),
                (sign * 0.074 * hs, -0.088 * hs, 0.042 * hs, 0.0074 * hs),
                (sign * 0.052 * hs, -0.092 * hs, 0.018 * hs, 0.0058 * hs),
            ],
            m_purple,
            parent=rig["head"],
            segments=8,
        )

    # --- DRAMATIC DOUBLE-TONED PURPLE & CRIMSON SWEEPING CAPE + HIGH COLLAR! ---
    add_cape(
        "MagnetoOuterCape",
        m_cape_purple,
        rig["cape"],
        top_width=0.38 * bulk,
        bottom_width=0.72 * bulk,
        length=0.84 * scale,
        flare_back=0.36 * scale,
        wave_amp=0.036,
        thickness=0.012,
        shoulder_wrap_amt=0.11 * slim,
        collar_lift=0.085 * scale,
    )
    add_cape(
        "MagnetoInnerCape",
        m_cape_red,
        rig["cape"],
        top_width=0.34 * bulk,
        bottom_width=0.66 * bulk,
        length=0.81 * scale,
        flare_back=0.33 * scale,
        wave_amp=0.032,
        thickness=0.008,
        shoulder_wrap_amt=0.10 * slim,
        collar_lift=0.078 * scale,
        location=(0.0, -0.016, -0.004),
    )

    # --- HEROIC FLOATING MAGNETIC ENERGY VORTEX STAND (Anchored cleanly at z = 0.0!) ---
    vortex_root = make_empty("MagneticVortexStand", parent=rig["root"])
    add_loft(
        "MagneticVortexCone",
        [
            (0.000, 0.255, 0.255),
            (0.035, 0.215, 0.215),
            (0.115, 0.125, 0.125, 0.012, 0.006),
            (0.205, 0.145, 0.145, -0.010, -0.008),
            (0.295, 0.198, 0.198),
            (0.355, 0.225, 0.225),
        ],
        m_mag_vortex,
        parent=vortex_root,
        segments=28,
        cap_ends=True,
        subsurf=1,
    )
    add_torus("MagneticBaseRing", 0.242, 0.014, m_mag_bright, parent=vortex_root, major_seg=32, location=(0.0, 0.0, 0.014))

    for s_idx in range(4):
        base_ang = (math.pi * 0.5) * s_idx
        pts = []
        for k in range(16):
            t = k / 15.0
            ang = base_ang + t * math.pi * 2.8
            rad = 0.245 - 0.115 * math.sin(t * math.pi * 0.85) + 0.065 * (t ** 1.6)
            z = 0.012 + 0.375 * t
            r_tube = 0.013 * (1.0 - 0.45 * t)
            pts.append((math.cos(ang) * rad, math.sin(ang) * rad, z, r_tube))
        add_tube_along_curve(f"MagneticRibbon_{s_idx}", pts, m_mag_bright, parent=vortex_root, segments=8, subsurf=1)

    ring_specs = [
        (0.235, 0.010, 0.095, (14.0, -18.0, 0.0)),
        (0.205, 0.009, 0.215, (-22.0, 16.0, 25.0)),
        (0.260, 0.008, 0.320, (18.0, 22.0, -15.0)),
    ]
    for r_idx, (maj_r, min_r, rz, rot_deg) in enumerate(ring_specs):
        add_torus(
            f"OrbitSteelRing_{r_idx}",
            maj_r, min_r,
            m_steel,
            parent=vortex_root,
            major_seg=30,
            location=(0.0, 0.0, rz),
            rotation=tuple(math.radians(a) for a in rot_deg),
        )
    shard_specs = [
        (0.22, -0.14, 0.16, (0.045, 0.022, 0.095), (28, -22, 35)),
        (-0.24, -0.10, 0.26, (0.038, 0.026, 0.082), (-32, 24, -40)),
        (0.18, 0.18, 0.29, (0.042, 0.020, 0.076), (18, 35, 22)),
        (-0.20, 0.15, 0.13, (0.048, 0.024, 0.068), (-20, -28, 45)),
    ]
    for sh_idx, (sx, sy, sz, sz_xyz, rdeg) in enumerate(shard_specs):
        add_box(
            f"LevitatingSteelShard_{sh_idx}",
            sz_xyz,
            m_steel,
            parent=vortex_root,
            location=(sx, sy, sz),
            rotation=tuple(math.radians(a) for a in rdeg),
            bevel=0.004,
            smooth=False,
        )

    export_glb(os.path.join(out_dir, "villain_magneto.glb"))


# ---------------------------------------------------------------------------
# 6. VENOM (villain_venom.glb) — Hulking Wet-Black Symbiote, White Spider, Fanged Jaws & Tendrils!
# ---------------------------------------------------------------------------

def _add_venom_jagged_eye(name, mat, parent, skull_rings, sign=1.0, hs=1.20):
    """Build Venom's iconic HUGE curved jagged pure-white symbiote eyes hugging his brow & temples cleanly!"""
    bm = bmesh.new()
    stations = [
        # (x_rel, z_rel, half_v_top, half_v_bot, side_wrap_y)
        (0.014, 0.088, 0.004, 0.004, None),
        (0.034, 0.100, 0.021, 0.013, None),
        (0.056, 0.114, 0.029, 0.017, None),
        (0.076, 0.128, 0.022, 0.011, -0.068),
        (0.092, 0.144, 0.026, 0.011, -0.040),
        (0.095, 0.162, 0.015, 0.006, -0.010),
        (0.088, 0.178, 0.002, 0.002,  0.022),
    ]
    top_vs = []
    mid_vs = []
    bot_vs = []
    for x_r, z_r, vt, vb, side_y in stations:
        px = sign * x_r * hs
        pz = z_r * hs
        if side_y is None:
            py = eval_loft_surface_y(skull_rings, px, pz, front=True, push=0.0065 * hs)
        else:
            py = side_y * hs
        top_vs.append(bm.verts.new((px, py + 0.004 * hs, pz + vt * hs)))
        mid_vs.append(bm.verts.new((px * 1.03, py - 0.004 * hs, pz)))
        bot_vs.append(bm.verts.new((px, py + 0.003 * hs, pz - vb * hs)))

    for i in range(len(stations) - 1):
        bm.faces.new((top_vs[i], top_vs[i + 1], mid_vs[i + 1], mid_vs[i]))
        bm.faces.new((mid_vs[i], mid_vs[i + 1], bot_vs[i + 1], bot_vs[i]))

    return finalize_mesh(bm, name, mat, parent=parent, solidify=0.0065, subsurf=1, smooth=True)


def build_villain_venom(out_dir):
    """Venom — Massive hunched wet-black symbiote monster with sprawling jagged white spider, snarling fanged jaws, curling red tongue, clawed white-patch hands & tendrils."""
    clear_scene()
    m_symbiote = make_material(
        "VenomWetObsidian", "#0b0d14", metallic=0.06, roughness=0.15,
        coat=0.82, coat_roughness=0.07,
    )
    m_white = make_material(
        "VenomSpiderWhite", "#f8fafc", metallic=0.02, roughness=0.22, coat=0.45,
        emission_hex="#f8fafc", emission_strength=0.18,
    )
    m_eye = make_material(
        "VenomEyeWhite", "#ffffff", metallic=0.0, roughness=0.14, coat=0.55,
        emission_hex="#ffffff", emission_strength=0.38,
    )
    m_fang = make_material("VenomFangs", "#f8fafc", metallic=0.02, roughness=0.16, coat=0.65)
    m_maw = make_material("VenomInnerMaw", "#580a10", metallic=0.0, roughness=0.24, coat=0.75)
    m_tongue = make_material(
        "VenomRedTongue", "#dc2626", metallic=0.02, roughness=0.12,
        coat=0.92, coat_roughness=0.05,
    )

    mats = {
        "primary": m_symbiote,
        "secondary": m_symbiote,
        "accent": m_white,
        "torso": m_symbiote,
        "pelvis": m_symbiote,
        "belt": m_symbiote,
        "neck": m_symbiote,
        "deltoid": m_symbiote,
        "upper_arm": m_symbiote,
        "elbow": m_symbiote,
        "forearm": m_symbiote,
        "hand": m_symbiote,
        "hand_accent": m_white,
        "thigh": m_symbiote,
        "knee": m_symbiote,
        "boot": m_symbiote,
    }

    scale, bulk, slim = 1.14, 1.38, 1.22
    rig = build_articulated_humanoid({
        "scale": scale,
        "bulk": bulk,
        "slim": slim,
        "hunch": 1.0,
        "hip_x": 0.106,
        "shoulder_x": 0.205,
        "torso_pitch": 20.0,
        "head_pitch": -18.0,
        "hip_pitch": -22.0,
        "knee_bend": 34.0,
        "hip_splay": 14.0,
        "foot_yaw": 16.0,
        "shoulder_out_l": 24.0,
        "shoulder_out_r": 24.0,
        "shoulder_pitch_l": -24.0,
        "shoulder_pitch_r": -20.0,
        "forearm_bend_l": -32.0,
        "forearm_bend_r": -36.0,
        "hand_style": "venom_claw",
        "pauldron_style": None,
        "gauntlet_bulk": 1.24,
        "has_belt": False,
        "has_kneepads": False,
        "clawed_feet": True,
        "pec_strength": 0.036,
        "ab_strength": 0.020,
        "lat_strength": 0.034,
        "trap_strength": 0.038,
        "bicep_strength": 0.024,
        "quad_strength": 0.026,
        "calf_strength": 0.022,
        "materials": mats,
    })

    t_rings = rig["torso_rings"]

    add_sphere(
        "VenomTrapHump",
        0.135 * bulk,
        m_symbiote,
        parent=rig["torso"],
        scale=(1.22, 0.88, 0.78),
        location=(0.0, 0.035 * slim, 0.305 * scale),
        segments=20,
        rings=12,
    )

    # --- ICONIC SPRAWLING JAGGED PURE-WHITE SPIDER EMBLEM (Conforming to Chest, Shoulders & Back!) ---
    def vf(x, z, push=0.008):
        return eval_loft_surface_y(t_rings, x, z, front=True, push=push)

    def vb(x, z, push=0.008):
        return eval_loft_surface_y(t_rings, x, z, front=False, push=push)

    add_loft(
        "VenomSpiderHeadFront",
        [
            (0.228 * scale, 0.012 * bulk, 0.014, 0.0, vf(0.0, 0.228 * scale, 0.008)),
            (0.246 * scale, 0.034 * bulk, 0.016, 0.0, vf(0.0, 0.246 * scale, 0.009)),
            (0.264 * scale, 0.016 * bulk, 0.014, 0.0, vf(0.0, 0.264 * scale, 0.008)),
        ],
        m_white,
        parent=rig["torso"],
        segments=8,
        subsurf=0,
        smooth=False,
    )
    add_loft(
        "VenomSpiderBodyFront",
        [
            (0.084 * scale, 0.009 * bulk, 0.013, 0.0, vf(0.0, 0.084 * scale, 0.008)),
            (0.142 * scale, 0.046 * bulk, 0.016, 0.0, vf(0.0, 0.142 * scale, 0.009)),
            (0.195 * scale, 0.050 * bulk, 0.018, 0.0, vf(0.0, 0.195 * scale, 0.010)),
            (0.226 * scale, 0.024 * bulk, 0.015, 0.0, vf(0.0, 0.226 * scale, 0.009)),
        ],
        m_white,
        parent=rig["torso"],
        segments=8,
        subsurf=0,
        smooth=False,
    )
    add_loft(
        "VenomSpiderBodyBack",
        [
            (0.098 * scale, 0.010 * bulk, 0.012, 0.0, vb(0.0, 0.098 * scale, 0.008)),
            (0.168 * scale, 0.048 * bulk, 0.016, 0.0, vb(0.0, 0.168 * scale, 0.009)),
            (0.238 * scale, 0.050 * bulk, 0.016, 0.0, vb(0.0, 0.238 * scale, 0.010)),
            (0.278 * scale, 0.020 * bulk, 0.014, 0.0, vb(0.0, 0.278 * scale, 0.009)),
        ],
        m_white,
        parent=rig["torso"],
        segments=8,
        subsurf=0,
        smooth=False,
    )

    for sign in (-1.0, 1.0):
        # Leg 1: Sweeps UP across pecs, OVER massive shoulders/traps & joins back spider!
        x1a, z1a = sign * 0.026 * bulk, 0.242 * scale
        x1b, z1b = sign * 0.112 * bulk, 0.282 * scale
        x1d, z1d = sign * 0.122 * bulk, 0.288 * scale
        x1e, z1e = sign * 0.036 * bulk, 0.242 * scale
        add_tube_along_curve(
            f"VenomSpiderLeg1_{sign}",
            [
                (x1a, vf(x1a, z1a, 0.009), z1a, 0.013 * bulk, 0.009 * slim),
                (x1b, vf(x1b, z1b, 0.010), z1b, 0.014 * bulk, 0.009 * slim),
                (sign * 0.145 * bulk, -0.018 * slim, 0.326 * scale, 0.014 * bulk, 0.009 * slim),
                (x1d, vb(x1d, z1d, 0.012), z1d, 0.013 * bulk, 0.009 * slim),
                (x1e, vb(x1e, z1e, 0.010), z1e, 0.010 * bulk, 0.008 * slim),
            ],
            m_white,
            parent=rig["torso"],
            segments=6,
            smooth=False,
        )
        # Leg 2: Flares sharply across broad pecs around lats to back!
        x2a, z2a = sign * 0.036 * bulk, 0.215 * scale
        x2b, z2b = sign * 0.138 * bulk, 0.238 * scale
        x2d, z2d = sign * 0.158 * bulk, 0.215 * scale
        x2e, z2e = sign * 0.044 * bulk, 0.205 * scale
        add_tube_along_curve(
            f"VenomSpiderLeg2_{sign}",
            [
                (x2a, vf(x2a, z2a, 0.009), z2a, 0.012 * bulk, 0.009 * slim),
                (x2b, vf(x2b, z2b, 0.010), z2b, 0.013 * bulk, 0.009 * slim),
                (sign * 0.194 * bulk, -0.022 * slim, 0.228 * scale, 0.012 * bulk, 0.009 * slim),
                (x2d, vb(x2d, z2d, 0.010), z2d, 0.010 * bulk, 0.008 * slim),
                (x2e, vb(x2e, z2e, 0.009), z2e, 0.008 * bulk, 0.007 * slim),
            ],
            m_white,
            parent=rig["torso"],
            segments=6,
            smooth=False,
        )
        # Leg 3: Slashes sharply across upper ribs around waist flanks!
        x3a, z3a = sign * 0.038 * bulk, 0.178 * scale
        x3b, z3b = sign * 0.125 * bulk, 0.162 * scale
        x3d, z3d = sign * 0.132 * bulk, 0.145 * scale
        x3e, z3e = sign * 0.042 * bulk, 0.165 * scale
        add_tube_along_curve(
            f"VenomSpiderLeg3_{sign}",
            [
                (x3a, vf(x3a, z3a, 0.009), z3a, 0.012 * bulk, 0.009 * slim),
                (x3b, vf(x3b, z3b, 0.010), z3b, 0.012 * bulk, 0.009 * slim),
                (sign * 0.165 * bulk, -0.014 * slim, 0.135 * scale, 0.011 * bulk, 0.008 * slim),
                (x3d, vb(x3d, z3d, 0.010), z3d, 0.009 * bulk, 0.007 * slim),
                (x3e, vb(x3e, z3e, 0.009), z3e, 0.007 * bulk, 0.006 * slim),
            ],
            m_white,
            parent=rig["torso"],
            segments=6,
            smooth=False,
        )
        # Leg 4: Angles fiercely down across sculpted abs & obliques!
        x4a, z4a = sign * 0.032 * bulk, 0.142 * scale
        x4b, z4b = sign * 0.095 * bulk, 0.098 * scale
        x4c, z4c = sign * 0.114 * bulk, 0.048 * scale
        x4d, z4d = sign * 0.095 * bulk, 0.068 * scale
        add_tube_along_curve(
            f"VenomSpiderLeg4_{sign}",
            [
                (x4a, vf(x4a, z4a, 0.009), z4a, 0.011 * bulk, 0.009 * slim),
                (x4b, vf(x4b, z4b, 0.010), z4b, 0.011 * bulk, 0.009 * slim),
                (x4c, vf(x4c, z4c, 0.009), z4c, 0.008 * bulk, 0.007 * slim),
                (x4d, vb(x4d, z4d, 0.008), z4d, 0.005 * bulk, 0.005 * slim),
            ],
            m_white,
            parent=rig["torso"],
            segments=6,
            smooth=False,
        )

    # --- UNMISTAKABLE VENOM HEAD: HUGE JAGGED WHITE EYES + WIDE OPEN FANGED JAWS + CURLING RED TONGUE! ---
    hs = 1.20
    venom_skull_rings = [
        {"z": 0.056 * hs, "rx": 0.072 * hs, "ry": 0.088 * hs, "oy": -0.022 * hs, "snout": 0.030 * hs},
        {"z": 0.086 * hs, "rx": 0.084 * hs, "ry": 0.094 * hs, "oy": -0.012 * hs, "snout": 0.022 * hs},
        {"z": 0.118 * hs, "rx": 0.088 * hs, "ry": 0.098 * hs, "oy": -0.002 * hs, "brow": 1.35 * hs},
        {"z": 0.156 * hs, "rx": 0.086 * hs, "ry": 0.098 * hs, "oy": 0.012 * hs},
        {"z": 0.190 * hs, "rx": 0.062 * hs, "ry": 0.074 * hs, "oy": 0.018 * hs},
        {"z": 0.208 * hs, "rx": 0.024 * hs, "ry": 0.030 * hs, "oy": 0.018 * hs},
    ]
    add_sculpted_loft(
        "VenomUpperSkull",
        venom_skull_rings,
        m_symbiote,
        parent=rig["head"],
        segments=28,
        subsurf=1,
    )
    # Wide hinged open snarling lower mandible jaw (+34 deg drops forward jaw DOWN wide open!)
    lower_jaw = make_empty(
        "VenomLowerJawPivot",
        parent=rig["head"],
        location=(0.0, 0.010 * hs, 0.056 * hs),
        rotation=(math.radians(34), 0.0, 0.0),
    )
    add_sculpted_loft(
        "VenomMandible",
        [
            {"z": -0.050 * hs, "rx": 0.044 * hs, "ry": 0.058 * hs, "oy": -0.048 * hs, "jaw": 1.2 * hs},
            {"z": -0.024 * hs, "rx": 0.068 * hs, "ry": 0.084 * hs, "oy": -0.042 * hs, "jaw": 1.1 * hs},
            {"z": 0.004 * hs, "rx": 0.072 * hs, "ry": 0.086 * hs, "oy": -0.036 * hs},
        ],
        m_symbiote,
        parent=lower_jaw,
        segments=22,
        subsurf=1,
    )
    add_sphere(
        "VenomInnerMouth",
        0.058 * hs,
        m_maw,
        parent=rig["head"],
        scale=(1.05, 1.18, 0.72),
        location=(0.0, -0.048 * hs, 0.044 * hs),
    )

    # TWO HUGE CURVED JAGGED PURE-WHITE SYMBIOTE EYES wrapping cleanly over skull & temples!
    for sign in (-1.0, 1.0):
        _add_venom_jagged_eye(f"VenomEye_{sign}", m_eye, rig["head"], venom_skull_rings, sign=sign, hs=hs)

    # 14 GLEAMING SHARP WHITE FANGS flashing fiercely along upper & lower gumlines!
    upper_fang_angles = [-68, -48, -28, -10, 10, 28, 48, 68]
    for f_idx, f_deg in enumerate(upper_fang_angles):
        fa = math.radians(f_deg)
        fx = math.sin(fa) * 0.066 * hs
        fy = -0.026 * hs - math.cos(fa) * 0.104 * hs
        flen = (0.038 if abs(f_deg) in (28, 48) else 0.028) * hs
        add_cylinder(
            f"VenomUpperFang_{f_idx}",
            0.0012 * hs, 0.0075 * hs, flen,
            m_fang,
            parent=rig["head"],
            segments=8,
            location=(fx, fy, 0.054 * hs - flen * 0.45),
            rotation=(math.radians(-10), math.radians(f_deg * 0.15), 0.0),
        )

    lower_fang_angles = [-58, -36, -14, 14, 36, 58]
    for f_idx, f_deg in enumerate(lower_fang_angles):
        fa = math.radians(f_deg)
        fx = math.sin(fa) * 0.060 * hs
        fy = -0.038 * hs - math.cos(fa) * 0.078 * hs
        flen = (0.034 if abs(f_deg) == 36 else 0.025) * hs
        add_cylinder(
            f"VenomLowerFang_{f_idx}",
            0.0070 * hs, 0.0012 * hs, flen,
            m_fang,
            parent=lower_jaw,
            segments=8,
            location=(fx, fy, 0.004 * hs + flen * 0.45),
            rotation=(math.radians(8), math.radians(-f_deg * 0.12), 0.0),
        )

    # LONG SINUOUS CURLING GLOSSY CRIMSON TONGUE whipping wildly out of his snarling jaws!
    tongue_pts = [
        (0.000 * hs, -0.042 * hs,  0.032 * hs, 0.020 * hs, 0.011 * hs),
        (0.008 * hs, -0.104 * hs,  0.014 * hs, 0.019 * hs, 0.010 * hs),
        (0.028 * hs, -0.156 * hs, -0.014 * hs, 0.016 * hs, 0.009 * hs),
        (0.058 * hs, -0.194 * hs, -0.034 * hs, 0.013 * hs, 0.007 * hs),
        (0.076 * hs, -0.214 * hs, -0.014 * hs, 0.010 * hs, 0.006 * hs),
        (0.066 * hs, -0.222 * hs,  0.020 * hs, 0.006 * hs, 0.004 * hs),
        (0.048 * hs, -0.230 * hs,  0.044 * hs, 0.0022 * hs, 0.0020 * hs),
    ]
    add_tube_along_curve("VenomCrimsonTongue", tongue_pts, m_tongue, parent=rig["head"], segments=12, subsurf=1)

    # --- 4 SINUOUS WRITHING GLOSSY-BLACK SYMBIOTE TENDRILS BEHIND SHOULDERS & BACK! ---
    for sign in (-1.0, 1.0):
        inner_pts = [
            (sign * 0.085 * bulk, 0.000, -0.015 * scale, 0.022 * bulk),
            (sign * 0.155 * bulk, 0.075 * slim, 0.095 * scale, 0.018 * bulk),
            (sign * 0.240 * bulk, 0.135 * slim, 0.225 * scale, 0.014 * bulk),
            (sign * 0.190 * bulk, 0.085 * slim, 0.345 * scale, 0.010 * bulk),
            (sign * 0.265 * bulk, 0.010 * slim, 0.425 * scale, 0.003 * bulk),
        ]
        add_tube_along_curve(f"VenomTendrilInner_{sign}", inner_pts, m_symbiote, parent=rig["cape"], segments=10, subsurf=1)

        outer_pts = [
            (sign * 0.145 * bulk, 0.078 * slim, 0.215 * scale, 0.020 * bulk),
            (sign * 0.255 * bulk, 0.115 * slim, 0.265 * scale, 0.016 * bulk),
            (sign * 0.335 * bulk, 0.055 * slim, 0.345 * scale, 0.012 * bulk),
            (sign * 0.305 * bulk, -0.045 * slim, 0.415 * scale, 0.008 * bulk),
            (sign * 0.245 * bulk, -0.105 * slim, 0.385 * scale, 0.0025 * bulk),
        ]
        add_tube_along_curve(f"VenomTendrilOuter_{sign}", outer_pts, m_symbiote, parent=rig["torso"], segments=10, subsurf=1)

    export_glb(os.path.join(out_dir, "villain_venom.glb"))


# ---------------------------------------------------------------------------
# Hero-Tabletop Base, Action Token & Tabletop Terrain Diorama Props (Preserved)
# ---------------------------------------------------------------------------

def build_clix_base(out_dir):
    """Authentic Hero-Tabletop rotating click-dial pedestal base with machined teeth & stat window."""
    clear_scene()
    root = make_empty("ClixBaseRoot")

    m_plastic = make_material("ClixBlackPlastic", "#14161c", metallic=0.08, roughness=0.26, coat=0.35)
    m_inner = make_material("ClixInnerDeck", "#1e222d", metallic=0.12, roughness=0.45)
    m_ring = make_material("ClixTeamRing", "#3b82f6", metallic=0.35, roughness=0.24, coat=0.40)
    m_window_trim = make_material("ClixWindowTrim", "#cbd5e1", metallic=0.80, roughness=0.25)

    add_loft(
        "BaseHousing",
        [
            (0.0, 0.435, 0.435),
            (0.032, 0.440, 0.440),
            (0.042, 0.425, 0.425),
            (0.128, 0.392, 0.392),
            (0.145, 0.370, 0.370),
        ],
        m_plastic,
        parent=root,
        segments=32,
        subsurf=0,
    )

    for i in range(24):
        ang = (2.0 * math.pi * i) / 24.0
        add_box(
            f"ClickTooth_{i}",
            (0.028, 0.026, 0.036),
            m_plastic,
            parent=root,
            location=(math.cos(ang) * 0.436, math.sin(ang) * 0.436, 0.020),
            rotation=(0.0, 0.0, ang),
            bevel=0.004,
            smooth=False,
        )

    add_torus(
        "TeamRing",
        0.382,
        0.017,
        m_ring,
        parent=root,
        major_seg=36,
        minor_seg=10,
        location=(0.0, 0.0, 0.136),
    )

    add_cylinder(
        "TopPlinth",
        0.355,
        0.345,
        0.018,
        m_inner,
        parent=root,
        segments=28,
        location=(0.0, 0.0, 0.148),
        bevel=0.004,
    )

    add_box(
        "WindowBezel",
        (0.245, 0.052, 0.072),
        m_window_trim,
        parent=root,
        location=(0.0, -0.398, 0.088),
        rotation=(math.radians(-18), 0.0, 0.0),
        bevel=0.008,
    )
    add_box(
        "WindowRecess",
        (0.210, 0.056, 0.052),
        m_plastic,
        parent=root,
        location=(0.0, -0.402, 0.088),
        rotation=(math.radians(-18), 0.0, 0.0),
        bevel=0.003,
    )
    add_cylinder(
        "FrontArrow",
        0.036,
        0.004,
        0.016,
        m_ring,
        parent=root,
        segments=3,
        location=(0.0, -0.340, 0.160),
        rotation=(0.0, 0.0, math.radians(-30)),
    )

    export_glb(os.path.join(out_dir, "clix_base.glb"))


def build_action_token(out_dir):
    clear_scene()
    root = make_empty("ActionTokenRoot")
    m_rim = make_material("TokenRim", "#f59e0b", metallic=0.45, roughness=0.20, coat=0.55, emission_hex="#f59e0b", emission_strength=0.65)
    m_core = make_material("TokenCore", "#fef3c7", metallic=0.1, roughness=0.18, emission_hex="#fbbf24", emission_strength=1.4)

    add_cylinder("TokenDisc", 0.105, 0.098, 0.034, m_rim, parent=root, segments=24, location=(0.0, 0.0, 0.017), bevel=0.007)
    add_cylinder("TokenMedallion", 0.058, 0.052, 0.010, m_core, parent=root, segments=6, location=(0.0, 0.0, 0.036), bevel=0.002)

    export_glb(os.path.join(out_dir, "action_token.glb"))


def build_terrain_elevated(out_dir):
    clear_scene()
    root = make_empty("ElevatedTileRoot")
    m_concrete = make_material("RooftopConcrete", "#64748b", metallic=0.04, roughness=0.78)
    m_trim = make_material("RooftopTrim", "#475569", metallic=0.15, roughness=0.62)
    m_stripe = make_material("HazardAmber", "#d97706", metallic=0.10, roughness=0.50)
    m_metal = make_material("RooftopSteel", "#334155", metallic=0.78, roughness=0.35)

    add_box("MainSlab", (0.94, 0.94, 0.40), m_concrete, parent=root, location=(0.0, 0.0, 0.20), bevel=0.018, smooth=False)
    add_box("RoofDeck", (0.98, 0.98, 0.055), m_trim, parent=root, location=(0.0, 0.0, 0.4125), bevel=0.010, smooth=False)
    for sx in (-1, 1):
        for sy in (-1, 1):
            add_box(f"CornerPilaster_{sx}_{sy}", (0.14, 0.14, 0.42), m_trim, parent=root, location=(sx * 0.42, sy * 0.42, 0.21), bevel=0.012, smooth=False)
    add_box("HazardBar", (0.52, 0.06, 0.012), m_stripe, parent=root, location=(0.0, -0.44, 0.442), bevel=0.003, smooth=False)
    add_box("AccessRung1", (0.28, 0.04, 0.022), m_metal, parent=root, location=(0.0, -0.48, 0.14), bevel=0.004)
    add_box("AccessRung2", (0.28, 0.04, 0.022), m_metal, parent=root, location=(0.0, -0.48, 0.28), bevel=0.004)

    export_glb(os.path.join(out_dir, "terrain_elevated.glb"))


def build_terrain_blocking_pillar(out_dir):
    clear_scene()
    root = make_empty("BlockingPillarRoot")
    m_concrete = make_material("PillarConcrete", "#525866", metallic=0.04, roughness=0.82)
    m_dark = make_material("PillarDark", "#333945", metallic=0.10, roughness=0.75)
    m_rebar = make_material("RustSteel", "#9a3412", metallic=0.72, roughness=0.45)

    add_cylinder("PillarPlinth", 0.42, 0.38, 0.18, m_dark, parent=root, segments=8, location=(0.0, 0.0, 0.09), bevel=0.012, smooth=False)
    add_box("PillarShaft", (0.52, 0.52, 0.84), m_concrete, parent=root, location=(0.0, 0.0, 0.56), bevel=0.022, smooth=False)
    add_box("PillarBreak", (0.44, 0.46, 0.22), m_concrete, parent=root, location=(0.03, -0.02, 0.98), rotation=(math.radians(14), math.radians(-11), math.radians(8)), bevel=0.018, smooth=False)
    add_box("SteelBeam1", (0.07, 0.07, 0.48), m_rebar, parent=root, location=(-0.10, 0.06, 1.12), rotation=(math.radians(8), math.radians(-14), 0.0), bevel=0.006)
    add_box("SteelBeam2", (0.045, 0.045, 0.38), m_rebar, parent=root, location=(0.11, -0.08, 1.08), rotation=(math.radians(-12), math.radians(18), 0.0), bevel=0.004)
    add_box("Rubble1", (0.22, 0.18, 0.14), m_concrete, parent=root, location=(0.31, -0.24, 0.07), rotation=(0.1, 0.2, 0.6), bevel=0.015, smooth=False)
    add_box("Rubble2", (0.18, 0.22, 0.11), m_dark, parent=root, location=(-0.30, 0.26, 0.055), rotation=(-0.15, 0.1, -0.5), bevel=0.012, smooth=False)

    export_glb(os.path.join(out_dir, "terrain_blocking_pillar.glb"))


def build_terrain_blocking_van(out_dir):
    clear_scene()
    root = make_empty("BlockingVanRoot")
    m_body = make_material("VanBody", "#1d4ed8", metallic=0.35, roughness=0.30, coat=0.40)
    m_stripe = make_material("VanStripe", "#f8fafc", metallic=0.15, roughness=0.32)
    m_glass = make_material("VanGlass", "#0f172a", metallic=0.25, roughness=0.10, coat=0.65)
    m_tire = make_material("VanTire", "#111318", metallic=0.05, roughness=0.82)
    m_beacon = make_material("VanBeacon", "#ef4444", metallic=0.1, roughness=0.15, emission_hex="#ef4444", emission_strength=2.4)

    add_box("VanChassis", (0.82, 0.50, 0.24), m_body, parent=root, location=(0.0, 0.0, 0.20), bevel=0.025, smooth=False)
    add_box("VanCargo", (0.58, 0.46, 0.24), m_body, parent=root, location=(-0.10, 0.0, 0.40), bevel=0.025, smooth=False)
    add_box("VanStripeBand", (0.835, 0.515, 0.055), m_stripe, parent=root, location=(0.0, 0.0, 0.24), bevel=0.008, smooth=False)
    add_box("VanWindshield", (0.12, 0.40, 0.16), m_glass, parent=root, location=(0.20, 0.0, 0.39), rotation=(0.0, math.radians(-22), 0.0), bevel=0.008)
    add_box("VanSiren", (0.09, 0.22, 0.055), m_beacon, parent=root, location=(0.06, 0.0, 0.545), bevel=0.008)
    for wx in (-0.24, 0.24):
        for wy in (-0.24, 0.24):
            add_cylinder(
                f"Wheel_{wx}_{wy}",
                0.11, 0.11, 0.08,
                m_tire,
                parent=root,
                segments=16,
                location=(wx, wy, 0.11),
                rotation=(math.radians(90), 0.0, 0.0),
                bevel=0.012,
            )

    export_glb(os.path.join(out_dir, "terrain_blocking_van.glb"))


def build_terrain_hindering_rubble(out_dir):
    clear_scene()
    root = make_empty("HinderingRubbleRoot")
    m_concrete = make_material("RubbleGray", "#6b7280", metallic=0.04, roughness=0.84)
    m_barrier = make_material("BarrierYellow", "#eab308", metallic=0.08, roughness=0.48)
    m_dark = make_material("BarrierStripe", "#1e293b", metallic=0.10, roughness=0.55)
    m_crate = make_material("TacticalCrate", "#4d7c0f", metallic=0.22, roughness=0.50)

    add_box("BarrierBase", (0.58, 0.16, 0.18), m_concrete, parent=root, location=(-0.06, 0.12, 0.09), rotation=(0.0, 0.0, math.radians(18)), bevel=0.016, smooth=False)
    add_box("BarrierTop", (0.56, 0.11, 0.06), m_barrier, parent=root, location=(-0.06, 0.12, 0.19), rotation=(0.0, 0.0, math.radians(18)), bevel=0.008, smooth=False)
    add_box("Crate", (0.24, 0.22, 0.20), m_crate, parent=root, location=(0.24, -0.14, 0.10), rotation=(0.0, 0.0, math.radians(-24)), bevel=0.014, smooth=False)
    add_box("Chunk1", (0.24, 0.20, 0.08), m_dark, parent=root, location=(-0.24, -0.18, 0.04), rotation=(0.08, -0.12, 0.5), bevel=0.012, smooth=False)
    add_box("Chunk2", (0.18, 0.16, 0.10), m_concrete, parent=root, location=(0.02, -0.24, 0.05), rotation=(-0.1, 0.18, -0.4), bevel=0.010, smooth=False)

    export_glb(os.path.join(out_dir, "terrain_hindering_rubble.glb"))


# ---------------------------------------------------------------------------
# Visual Verification Contact Sheet Render (EEVEE) — All 6 Iconic Superheroes + Terrain
# ---------------------------------------------------------------------------

def render_preview_lineup(models_dir, preview_path):
    clear_scene()
    scene = bpy.context.scene
    scene.render.engine = 'BLENDER_EEVEE'
    scene.render.resolution_x = 1600
    scene.render.resolution_y = 800
    scene.render.filepath = preview_path
    scene.render.image_settings.file_format = 'PNG'

    world = bpy.data.worlds.new("StudioWorld")
    scene.world = world
    if not world.node_tree:
        world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = hex_to_rgba("#1b2232")
        bg.inputs["Strength"].default_value = 1.15

    m_floor = make_material("TableFloor", "#232a38", metallic=0.1, roughness=0.50)
    add_box("StudioTable", (20.0, 12.0, 0.2), m_floor, location=(0.0, 0.0, -0.1), bevel=0.0, smooth=False)

    char_files = [
        ("hero_spiderman.glb", -2.90, "#dc2626"),
        ("hero_ironman.glb", -1.74, "#f59e0b"),
        ("hero_thor.glb", -0.58, "#38bdf8"),
        ("villain_doom.glb", 0.58, "#16a34a"),
        ("villain_magneto.glb", 1.74, "#a855f7"),
        ("villain_venom.glb", 2.90, "#64748b"),
    ]

    for fname, x_pos, ring_hex in char_files:
        before = set(bpy.context.scene.objects)
        bpy.ops.import_scene.gltf(filepath=os.path.join(models_dir, "clix_base.glb"))
        base_objs = [o for o in bpy.context.scene.objects if o not in before]
        for o in base_objs:
            if o.parent is None:
                o.location.x += x_pos
                o.location.y += -0.65
            if o.name.startswith("TeamRing") and o.data and o.data.materials:
                o.data.materials[0] = make_material(f"Ring_{fname}", ring_hex, metallic=0.4, roughness=0.22)

        before = set(bpy.context.scene.objects)
        bpy.ops.import_scene.gltf(filepath=os.path.join(models_dir, fname))
        char_objs = [o for o in bpy.context.scene.objects if o not in before]
        for o in char_objs:
            if o.parent is None:
                o.location.x += x_pos
                o.location.y += -0.65
                o.location.z += 0.156

    terrain_files = [
        ("terrain_elevated.glb", -2.35),
        ("terrain_blocking_pillar.glb", -0.78),
        ("terrain_blocking_van.glb", 0.78),
        ("terrain_hindering_rubble.glb", 2.35),
    ]
    for fname, x_pos in terrain_files:
        before = set(bpy.context.scene.objects)
        bpy.ops.import_scene.gltf(filepath=os.path.join(models_dir, fname))
        objs = [o for o in bpy.context.scene.objects if o not in before]
        for o in objs:
            if o.parent is None:
                o.location.x += x_pos
                o.location.y += 1.45

    key_data = bpy.data.lights.new("KeyLight", type='AREA')
    key_data.energy = 360.0
    key_data.size = 5.5
    key_data.color = (1.0, 0.96, 0.90)
    key_obj = bpy.data.objects.new("KeyLight", key_data)
    link_obj(key_obj, location=(-2.4, -6.2, 4.9), rotation=(math.radians(52), 0.0, math.radians(-18)))

    fill_data = bpy.data.lights.new("FillLight", type='AREA')
    fill_data.energy = 190.0
    fill_data.size = 6.5
    fill_data.color = (0.76, 0.88, 1.0)
    fill_obj = bpy.data.objects.new("FillLight", fill_data)
    link_obj(fill_obj, location=(4.2, -5.2, 3.4), rotation=(math.radians(58), 0.0, math.radians(32)))

    rim_data = bpy.data.lights.new("RimLight", type='AREA')
    rim_data.energy = 260.0
    rim_data.size = 7.0
    rim_data.color = (0.72, 0.86, 1.0)
    rim_obj = bpy.data.objects.new("RimLight", rim_data)
    link_obj(rim_obj, location=(0.0, 4.6, 3.9), rotation=(math.radians(-52), 0.0, math.radians(180)))

    cam_data = bpy.data.cameras.new("PreviewCam")
    cam_data.lens = 35.0
    cam_obj = bpy.data.objects.new("PreviewCam", cam_data)
    link_obj(cam_obj, location=(0.0, -6.35, 1.98))
    direction = Vector((0.0, -0.25, 0.78)) - cam_obj.location
    cam_obj.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()
    scene.camera = cam_obj

    os.makedirs(os.path.dirname(preview_path), exist_ok=True)
    bpy.ops.render.render(write_still=True)
    print(f"[PREVIEW RENDERED] {preview_path}")


def main():
    argv = sys.argv
    if "--" in argv:
        args = argv[argv.index("--") + 1:]
    else:
        args = []

    out_dir = args[0] if len(args) > 0 else os.path.abspath("public/models")
    preview_path = args[1] if len(args) > 1 else ""

    print(f"[HERO-TABLETOP] Sculpting 6 Iconic Comic-Book Miniatures + Props -> {out_dir}")
    build_clix_base(out_dir)
    build_action_token(out_dir)
    build_hero_spiderman(out_dir)
    build_hero_ironman(out_dir)
    build_hero_thor(out_dir)
    build_villain_doom(out_dir)
    build_villain_magneto(out_dir)
    build_villain_venom(out_dir)
    build_terrain_elevated(out_dir)
    build_terrain_blocking_pillar(out_dir)
    build_terrain_blocking_van(out_dir)
    build_terrain_hindering_rubble(out_dir)

    if preview_path:
        render_preview_lineup(out_dir, preview_path)

    print("[HERO-TABLETOP] All 12 sculpted superhero .glb assets generated successfully!")


if __name__ == "__main__":
    main()
