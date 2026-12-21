"""
HERO-TABLETOP — Full-3D Sculpted Tabletop Diorama Board:
GRAND SANCTUM NEXUS (14x10) — Photoreal PBR + Baked AO Concept-Matched Edition

Museum-grade Doctor Strange Sanctum Sanctorum multiverse diorama sculpted strictly
to the diorama_core.py 14x10 tactical square grid contract (TILE_SIZE=1.0, ELEV_H=0.45)
and closely matching the approved concept art:
  1. Ornate Carved Mahogany & Veined Black-Marble Collector Plinth Frame:
     - `shared_walnut_plinth` & `shared_mahogany_wood` base moldings + `shared_black_marble`
       veined obsidian-gold top coping + raised sculpted antique-brass scrollwork filigree
       frieze panels, central Seal medallion, and 4 embossed brass corner bolsters
       (South rim kept strictly low z <= 0.125m for unobstructed tabletop viewing!).
     - Full recessed dark-mahogany arched library alcoves wrapping North, West, and East
       perimeters (strictly outside the 14x10 playable board!) packed with dense multi-tiered
       rows of hand-painted antique leather spellbooks AND glowing warm golden 5-branch
       candlelit brass candelabras (#fbbf24, emission=1.55)!
  2. North Showstopper Centerpiece — Monumental Seal of Vishanti Rose Window Bay:
     - Elevated dark-walnut & veined black-marble architectural sanctuary bay flanked by
       twin fluted veined black-marble Corinthian columns, stepped curved mahogany threshold
       apron, and twin glowing amethyst-violet gothic arched lancet stained-glass windows.
     - Monumental circular antique-gold arch pediment framing the luminous radial jewel-glass
       Seal of Vishanti Rose Window (warm golden-amber core transitioning to royal amethyst
       and deep sapphire-violet outer panes, ACES-calibrated emission 1.25..1.48) overlain
       cleanly (+22mm proud front & back, zero Z-fighting!) with sculpted dark antique-brass
       Vishanti curved blades & gothic rose tracery!
  3. Twin Elevated Grand Mahogany Balconies ((2,3..5) & (11,4..6)) with SWEEPING CURVED
     MAHOGANY STAIRCASES & Towering Rear Gallery Bookshelves:
     - Skinned in `shared_mahogany_wood` & `shared_walnut_plinth` with baked crevice AO!
     - Towering carved mahogany rear gallery bookcases packed with colorful spellbooks along
       both outer balcony edges (r >= 0.425m clear of all walkable tile centers!).
     - Signature graceful 72-degree sweeping curved mahogany staircases descending smoothly
       onto (2,6) and (11,7) with fanned wedge treads, curved brass nosings, helical stringers,
       sweeping curved handrails, turned wooden balusters, and brass-finial newel posts!
  4. Central Twin Stepped Veined-Marble Arcane Daises ((6,4) & (7,5)):
     - Skinned in `shared_limestone_artdeco` + baked AO with stepped classical marble plinth
       casings, wide 4-step veined-marble staircases descending onto (6,3) & (7,6), and
       antique-brass step inlays framing the glowing golden floor Seal of Vishanti!
  5. Hero Blocking Landmarks (6 tiles, strictly <= 0.48m half-extent):
     - 3 Blazing Golden Sling-Ring Multiverse Portals ((4,2), (9,7), (6,6)): thick molten-gold
       & fiery orange-gold spinning spark rings (#fbbf24 em=1.70, #f97316 em=1.55) with 20
       spiraling golden spark arcs mounted on ornate circular antique-brass pedestal cradles.
     - 3 Floating Faceted Violet Astral Crystals ((4,7), (9,2), (7,3)): multi-faceted glowing
       amethyst-violet crystal obelisks & orbiting shards (#a855f7 / #9333ea em=1.45..1.60)
       with translucent violet aura & tilted gold halo rings hovering above veined black-marble
       & crimson-velvet arcane plinths!
  6. 12 Hindering Cover Tiles (z <= 0.34m, center r >= 0.285m clear):
     - Carved mahogany bookcases, golden brass armillary orreries, glowing cyan & amethyst
       crystal balls on crimson-velvet draped tables, banded relic chests, and grimoire lecterns!
"""

import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
SCRIPTS_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, "..", "scripts"))
for _p in (SCRIPT_DIR, SCRIPTS_ROOT):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from sculpt_core import (
    clear_scene,
    link_obj,
    rot_deg,
    set_smooth,
)
from diorama_core import (
    ELEV_H,
    SLAB_BOT_Z,
    apply_box_uv_and_ao,
    bake_miniature_ao_vcol,
    build_carved_board_surface,
    elev_z,
    export_diorama_dual,
    hex_vary,
    load_shared_pbr_mat,
    make_diorama_mat,
    make_textured_pbr_mat,
    make_vcol_mat,
    render_diorama_audit_sheet,
    tile_xy,
)
from optimize_glbs import optimize_one

# ---------------------------------------------------------------------------
# Exact 14x10 Tactical Grid Contract (from src/game/map.ts)
# ---------------------------------------------------------------------------
W = 14
H = 10

TEX_DIR = os.path.join(SCRIPT_DIR, "diorama_tex")

WEST_BALCONY_TILES = [(2, 3), (2, 4), (2, 5)]
EAST_BALCONY_TILES = [(11, 4), (11, 5), (11, 6)]
DAIS_TILES = [(6, 4), (7, 5)]
ELEV_TILES = set(WEST_BALCONY_TILES + EAST_BALCONY_TILES + DAIS_TILES)

PORTAL_TILES = [(4, 2), (9, 7), (6, 6)]
CRYSTAL_TILES = [(4, 7), (9, 2), (7, 3)]
BLOCKING_TILES = set(PORTAL_TILES + CRYSTAL_TILES)

HINDERING_TILES = [
    (1, 5), (12, 4), (5, 4), (8, 5),
    (3, 6), (10, 3), (6, 2), (7, 7),
    (5, 7), (8, 2), (1, 2), (12, 7),
]

assert len(ELEV_TILES) == 8
assert len(BLOCKING_TILES) == 6
assert len(set(HINDERING_TILES)) == 12
assert not (ELEV_TILES & BLOCKING_TILES)
assert not (ELEV_TILES & set(HINDERING_TILES))
assert not (BLOCKING_TILES & set(HINDERING_TILES))


# ---------------------------------------------------------------------------
# Lean, Clean BMesh Architectural Primitives (Uint16-Safe & Zero Z-Fighting)
# ---------------------------------------------------------------------------

def bm_append_box(bm, center, size, rot_mat3=None, bevel=0.0):
    """Append an exact transformed box (optional 1-segment bevel) into bm."""
    tmp = bmesh.new()
    bmesh.ops.create_cube(tmp, size=1.0)
    bmesh.ops.scale(tmp, vec=Vector(size), verts=tmp.verts)
    if bevel > 0.0:
        bmesh.ops.bevel(
            tmp, geom=list(tmp.edges), offset=bevel, segments=1,
            affect='EDGES', clamp_overlap=True,
        )
    rm = rot_mat3.to_4x4() if rot_mat3 is not None else Matrix.Identity(4)
    bmesh.ops.transform(tmp, matrix=Matrix.Translation(Vector(center)) @ rm, verts=tmp.verts)
    bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces)
    vmap = [bm.verts.new(v.co) for v in tmp.verts]
    for f in tmp.faces:
        bm.faces.new([vmap[v.index] for v in f.verts])
    tmp.free()


def bm_append_prism(bm, pts_2d, z_bot, z_top, rot_mat3=None, offset=(0.0, 0.0, 0.0), bevel=0.0):
    """Extrude a CCW 2D polygon [(x,y), ...] from z_bot..z_top with optional bevel."""
    tmp = bmesh.new()
    bv = [tmp.verts.new(Vector((px, py, z_bot))) for px, py in pts_2d]
    tv = [tmp.verts.new(Vector((px, py, z_top))) for px, py in pts_2d]
    n = len(pts_2d)
    tmp.faces.new(list(reversed(bv)))
    tmp.faces.new(tv)
    for i in range(n):
        ni = (i + 1) % n
        tmp.faces.new((bv[i], bv[ni], tv[ni], tv[i]))
    bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces)
    if bevel > 0.0:
        bmesh.ops.bevel(
            tmp, geom=list(tmp.edges), offset=bevel, segments=1,
            affect='EDGES', clamp_overlap=True,
        )
    rm = rot_mat3.to_4x4() if rot_mat3 is not None else Matrix.Identity(4)
    bmesh.ops.transform(tmp, matrix=Matrix.Translation(Vector(offset)) @ rm, verts=tmp.verts)
    bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces)
    vmap = [bm.verts.new(v.co) for v in tmp.verts]
    for f in tmp.faces:
        bm.faces.new([vmap[v.index] for v in f.verts])
    tmp.free()


def bm_append_extrude_y(bm, xz_pts, y0, y1):
    """Extrude a closed 2D (x, z) polygon linearly along Y from y0..y1 (for stained-glass panes)."""
    tmp = bmesh.new()
    n = len(xz_pts)
    v0 = [tmp.verts.new(Vector((px, y0, pz))) for px, pz in xz_pts]
    v1 = [tmp.verts.new(Vector((px, y1, pz))) for px, pz in xz_pts]
    tmp.faces.new(v0)
    tmp.faces.new(list(reversed(v1)))
    for i in range(n):
        ni = (i + 1) % n
        tmp.faces.new((v0[i], v1[i], v1[ni], v0[ni]))
    bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces)
    vmap = [bm.verts.new(v.co) for v in tmp.verts]
    for f in tmp.faces:
        bm.faces.new([vmap[v.index] for v in f.verts])
    tmp.free()


def bm_append_cyl(bm, center, r1, r2, depth, rot_mat3=None, segs=10, cap_ends=True):
    """Append a crisp cylinder/frustum/cone into bm."""
    tmp = bmesh.new()
    bmesh.ops.create_cone(
        tmp, cap_ends=cap_ends, cap_tris=False, segments=segs,
        radius1=r1, radius2=r2, depth=depth,
    )
    rm = rot_mat3.to_4x4() if rot_mat3 is not None else Matrix.Identity(4)
    bmesh.ops.transform(tmp, matrix=Matrix.Translation(Vector(center)) @ rm, verts=tmp.verts)
    bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces)
    vmap = [bm.verts.new(v.co) for v in tmp.verts]
    for f in tmp.faces:
        bm.faces.new([vmap[v.index] for v in f.verts])
    tmp.free()


def bm_append_fluted_column(bm, center, r_bot, r_top, depth, flutes=10, flute_depth=0.011):
    """Append a classical fluted column shaft (alternating ridge/flute rings) into bm."""
    cx, cy, cz = center
    z0 = cz - depth * 0.5
    z1 = cz + depth * 0.5
    n = flutes * 2
    bv = []
    tv = []
    for i in range(n):
        a = 2.0 * math.pi * i / n
        inset = flute_depth if (i % 2 == 1) else 0.0
        rb = max(0.01, r_bot - inset)
        rt = max(0.01, r_top - inset)
        bv.append(bm.verts.new(Vector((cx + rb * math.cos(a), cy + rb * math.sin(a), z0))))
        tv.append(bm.verts.new(Vector((cx + rt * math.cos(a), cy + rt * math.sin(a), z1))))
    for i in range(n):
        ni = (i + 1) % n
        bm.faces.new((bv[i], bv[ni], tv[ni], tv[i]))
    bm.faces.new(list(reversed(bv)))
    bm.faces.new(tv)


def bm_append_sphere(bm, center, radius, u_segs=8, v_segs=6, scale=(1.0, 1.0, 1.0)):
    """Append a lean UV sphere (optionally ellipsoidal) into bm."""
    tmp = bmesh.new()
    bmesh.ops.create_uvsphere(tmp, u_segments=u_segs, v_segments=v_segs, radius=radius)
    if scale != (1.0, 1.0, 1.0):
        bmesh.ops.scale(tmp, vec=Vector(scale), verts=tmp.verts)
    bmesh.ops.transform(tmp, matrix=Matrix.Translation(Vector(center)), verts=tmp.verts)
    bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces)
    vmap = [bm.verts.new(v.co) for v in tmp.verts]
    for f in tmp.faces:
        bm.faces.new([vmap[v.index] for v in f.verts])
    tmp.free()


def bm_append_tube_path(bm, pts, radii, segs=5, closed=False, cap_ends=True):
    """Sweep a lean tubular bar/ring/spark/handrail along exact 3D points."""
    if len(pts) < 2:
        return
    vecs = [Vector(p) for p in pts]
    n = len(vecs)
    is_list = isinstance(radii, (list, tuple))

    tans = []
    for i in range(n):
        if closed:
            t = vecs[(i + 1) % n] - vecs[(i - 1) % n]
        elif i == 0:
            t = vecs[1] - vecs[0]
        elif i == n - 1:
            t = vecs[-1] - vecs[-2]
        else:
            t = (vecs[i] - vecs[i - 1]).normalized() + (vecs[i + 1] - vecs[i]).normalized()
        t = t.normalized() if t.length > 1e-6 else Vector((0.0, 0.0, 1.0))
        tans.append(t)

    ref = Vector((0.0, 0.0, 1.0)) if abs(tans[0].z) < 0.90 else Vector((1.0, 0.0, 0.0))
    u = tans[0].cross(ref).normalized()
    v = tans[0].cross(u).normalized()

    rings = []
    for i, p in enumerate(vecs):
        if i > 0:
            q = tans[i - 1].rotation_difference(tans[i])
            u = (q @ u).normalized()
            v = tans[i].cross(u).normalized()
        rad = radii[i] if is_list else radii
        ring = []
        for s in range(segs):
            a = 2.0 * math.pi * s / segs
            ring.append(bm.verts.new(p + (u * math.cos(a) + v * math.sin(a)) * rad))
        rings.append(ring)

    seg_count = n if closed else (n - 1)
    for i in range(seg_count):
        r0 = rings[i]
        r1 = rings[(i + 1) % n]
        for s in range(segs):
            ns = (s + 1) % segs
            bm.faces.new((r0[s], r0[ns], r1[ns], r1[s]))

    if (not closed) and cap_ends:
        bm.faces.new(list(reversed(rings[0])))
        bm.faces.new(rings[-1])


def bm_append_ring(bm, center, major_r, minor_r, rot_mat3=None, major_segs=20, minor_segs=5, aspect_z=1.0):
    """Append a clean closed torus/halo ring lying in local XY plane (transformed by rot_mat3)."""
    rm = rot_mat3 if rot_mat3 is not None else Matrix.Identity(3)
    c = Vector(center)
    rings = []
    for i in range(major_segs):
        theta = 2.0 * math.pi * i / major_segs
        ct, st = math.cos(theta), math.sin(theta)
        ring = []
        for j in range(minor_segs):
            phi = 2.0 * math.pi * j / minor_segs
            cp, sp = math.cos(phi), math.sin(phi)
            r = major_r + minor_r * cp
            lp = Vector((r * ct, r * st, minor_r * sp * aspect_z))
            ring.append(bm.verts.new(c + rm @ lp))
        rings.append(ring)
    for i in range(major_segs):
        r0 = rings[i]
        r1 = rings[(i + 1) % major_segs]
        for j in range(minor_segs):
            nj = (j + 1) % minor_segs
            bm.faces.new((r0[j], r1[j], r1[nj], r0[nj]))


def bm_append_rect_ribbon_xz(bm, pts_xz, y_center, half_w, half_y):
    """Extrude a crisp rectangular-section brass/wood molding along a 2D (x, z) polyline at y_center."""
    if len(pts_xz) < 2:
        return
    n = len(pts_xz)
    rings = []
    for i, (px, pz) in enumerate(pts_xz):
        if i == 0:
            dx, dz = pts_xz[1][0] - px, pts_xz[1][1] - pz
        elif i == n - 1:
            dx, dz = px - pts_xz[i - 1][0], pz - pts_xz[i - 1][1]
        else:
            dx1, dz1 = px - pts_xz[i - 1][0], pz - pts_xz[i - 1][1]
            dx2, dz2 = pts_xz[i + 1][0] - px, pts_xz[i + 1][1] - pz
            l1 = max(1e-6, math.hypot(dx1, dz1))
            l2 = max(1e-6, math.hypot(dx2, dz2))
            dx, dz = dx1 / l1 + dx2 / l2, dz1 / l1 + dz2 / l2
        ln = max(1e-6, math.hypot(dx, dz))
        nx, nz = -dz / ln, dx / ln
        v0 = bm.verts.new(Vector((px - nx * half_w, y_center - half_y, pz - nz * half_w)))
        v1 = bm.verts.new(Vector((px + nx * half_w, y_center - half_y, pz + nz * half_w)))
        v2 = bm.verts.new(Vector((px + nx * half_w, y_center + half_y, pz + nz * half_w)))
        v3 = bm.verts.new(Vector((px - nx * half_w, y_center + half_y, pz - nz * half_w)))
        rings.append((v0, v1, v2, v3))

    for i in range(n - 1):
        a, b = rings[i], rings[i + 1]
        for k in range(4):
            nk = (k + 1) % 4
            bm.faces.new((a[k], a[nk], b[nk], b[k]))
    bm.faces.new((rings[0][3], rings[0][2], rings[0][1], rings[0][0]))
    bm.faces.new(rings[-1])


def bm_append_rect_ribbon_yz(bm, pts_yz, x_center, half_w, half_x):
    """Extrude a crisp rectangular-section molding along a 2D (y, z) polyline at x_center (for West/East arches!)."""
    if len(pts_yz) < 2:
        return
    n = len(pts_yz)
    rings = []
    for i, (py, pz) in enumerate(pts_yz):
        if i == 0:
            dy, dz = pts_yz[1][0] - py, pts_yz[1][1] - pz
        elif i == n - 1:
            dy, dz = py - pts_yz[i - 1][0], pz - pts_yz[i - 1][1]
        else:
            dy1, dz1 = py - pts_yz[i - 1][0], pz - pts_yz[i - 1][1]
            dy2, dz2 = pts_yz[i + 1][0] - py, pts_yz[i + 1][1] - pz
            l1 = max(1e-6, math.hypot(dy1, dz1))
            l2 = max(1e-6, math.hypot(dy2, dz2))
            dy, dz = dy1 / l1 + dy2 / l2, dz1 / l1 + dz2 / l2
        ln = max(1e-6, math.hypot(dy, dz))
        ny, nz = -dz / ln, dy / ln
        v0 = bm.verts.new(Vector((x_center - half_x, py - ny * half_w, pz - nz * half_w)))
        v1 = bm.verts.new(Vector((x_center - half_x, py + ny * half_w, pz + nz * half_w)))
        v2 = bm.verts.new(Vector((x_center + half_x, py + ny * half_w, pz + nz * half_w)))
        v3 = bm.verts.new(Vector((x_center + half_x, py - ny * half_w, pz - nz * half_w)))
        rings.append((v0, v1, v2, v3))

    for i in range(n - 1):
        a, b = rings[i], rings[i + 1]
        for k in range(4):
            nk = (k + 1) % 4
            bm.faces.new((a[k], a[nk], b[nk], b[k]))
    bm.faces.new((rings[0][3], rings[0][2], rings[0][1], rings[0][0]))
    bm.faces.new(rings[-1])


def bm_append_arched_frame_xz(bm, cx, y_c, z_bot, z_spring, half_w, arch_r, frame_w, depth_y, segs=8):
    """Build a sculpted arched library/window surround on the XZ plane."""
    bm_append_box(bm, (cx - half_w - frame_w * 0.5, y_c, (z_bot + z_spring) * 0.5), (frame_w, depth_y, z_spring - z_bot))
    bm_append_box(bm, (cx + half_w + frame_w * 0.5, y_c, (z_bot + z_spring) * 0.5), (frame_w, depth_y, z_spring - z_bot))
    pts = []
    for i in range(segs + 1):
        a = math.pi * i / segs
        pts.append((cx - (half_w + frame_w * 0.5) * math.cos(a), z_spring + arch_r * math.sin(a)))
    bm_append_rect_ribbon_xz(bm, pts, y_c, frame_w * 0.52, depth_y * 0.5)


def bm_append_arched_frame_yz(bm, x_c, cy, z_bot, z_spring, half_w, arch_r, frame_w, depth_x, segs=7):
    """Build a sculpted arched library alcove surround on the YZ plane (West/East walls!)."""
    bm_append_box(bm, (x_c, cy - half_w - frame_w * 0.5, (z_bot + z_spring) * 0.5), (depth_x, frame_w, z_spring - z_bot))
    bm_append_box(bm, (x_c, cy + half_w + frame_w * 0.5, (z_bot + z_spring) * 0.5), (depth_x, frame_w, z_spring - z_bot))
    pts = []
    for i in range(segs + 1):
        a = math.pi * i / segs
        pts.append((cy - (half_w + frame_w * 0.5) * math.cos(a), z_spring + arch_r * math.sin(a)))
    bm_append_rect_ribbon_yz(bm, pts, x_c, frame_w * 0.52, depth_x * 0.5)


def bm_to_obj(bm, name, mat, smooth=False):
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


def bm_to_obj_pbr(
    bm, name, mat, scale=1.5, ground_z=0.0, ao_range=0.38, ao_dark=0.30,
    underside_dark=0.26, top_lift=0.09, tint_srgb=(1.0, 1.0, 1.0), smooth=False,
):
    """Finalize BMesh with triplanar PBR UVs + baked ground-contact & crevice AO."""
    obj = bm_to_obj(bm, name, mat, smooth=smooth)
    apply_box_uv_and_ao(
        obj,
        scale=scale,
        ground_z=ground_z,
        ao_range=ao_range,
        ao_dark=ao_dark,
        underside_dark=underside_dark,
        top_lift=top_lift,
        tint_srgb=tint_srgb,
    )
    return obj


def bm_to_obj_vcol(
    bm, name, mat, base_hex, ground_z=0.0, ao_range=0.30, ao_dark=0.28,
    top_lift=0.11, underside_dark=0.24, smooth=False,
):
    """Finalize BMesh with hand-painted miniature crevice AO, ground grime & sunlit highlights."""
    obj = bm_to_obj(bm, name, mat, smooth=smooth)
    bake_miniature_ao_vcol(
        obj,
        base_hex=base_hex,
        ground_z=ground_z,
        ao_range=ao_range,
        ao_dark=ao_dark,
        top_lift=top_lift,
        underside_dark=underside_dark,
    )
    return obj


# ---------------------------------------------------------------------------
# Photoreal PBR + Baked AO + ACES-Calibrated Sanctum Sanctorum Materials
# ---------------------------------------------------------------------------

def build_materials():
    mats = {}

    # 1. Packed PBR Board Floor Surface (mahogany parquet, veined cream/black marble, golden Vishanti Seal)
    mats["board"] = make_textured_pbr_mat(
        "Nexus_BoardPBR",
        albedo_path=os.path.join(TEX_DIR, "nexus_board_albedo.jpg"),
        normal_path=os.path.join(TEX_DIR, "nexus_board_normal.png"),
        rough_path=os.path.join(TEX_DIR, "nexus_board_rough.jpg"),
        emissive_path=os.path.join(TEX_DIR, "nexus_board_emissive.jpg"),
        metallic=0.04,
        roughness=0.48,
        normal_strength=0.95,
        emission_strength=1.18,
        mobile_mat_type=5,
        mobile_hex="#6e472c",
    )

    # 2. Shared Weathered 512px PBR Material Suites with Baked VCol AO!
    mats["mahogany"] = load_shared_pbr_mat(
        "Nexus_Mahogany",
        "shared_mahogany_wood",
        metallic=0.02,
        roughness=0.46,
        normal_strength=0.95,
        mobile_mat_type=7,
        mobile_hex="#472816",
        use_vcol_ao=True,
    )
    mats["walnut_plinth"] = load_shared_pbr_mat(
        "Nexus_WalnutPlinth",
        "shared_walnut_plinth",
        metallic=0.02,
        roughness=0.44,
        normal_strength=0.92,
        mobile_mat_type=7,
        mobile_hex="#382012",
        use_vcol_ao=True,
    )
    mats["marble_black"] = load_shared_pbr_mat(
        "Nexus_BlackMarble",
        "shared_black_marble",
        metallic=0.04,
        roughness=0.34,
        normal_strength=0.88,
        mobile_mat_type=7,
        mobile_hex="#1c2028",
        use_vcol_ao=True,
    )
    mats["marble_dais"] = load_shared_pbr_mat(
        "Nexus_MarbleDais",
        "shared_limestone_artdeco",
        metallic=0.02,
        roughness=0.38,
        normal_strength=0.85,
        mobile_mat_type=7,
        mobile_hex="#dcd2c0",
        use_vcol_ao=True,
    )

    # Dark sealed mortar sub-slab
    mats["mortar"] = make_diorama_mat("Nexus_Mortar", "#21130b", roughness=0.88, mobile_mat_type=0)

    # 3. Hand-Painted Miniature VCol + AO Materials (zero flat plastic!)
    mats["gold_vcol"] = make_vcol_mat("Nexus_AntiqueGold", roughness=0.29, metallic=0.82, mobile_mat_type=1)
    mats["gold_bright_vcol"] = make_vcol_mat("Nexus_BrightGold", roughness=0.24, metallic=0.86, mobile_mat_type=1)
    mats["bronze_vcol"] = make_vcol_mat("Nexus_AgedBronze", roughness=0.38, metallic=0.72, mobile_mat_type=1)
    mats["velvet_vcol"] = make_vcol_mat("Nexus_CrimsonVelvet", roughness=0.82, metallic=0.0, mobile_mat_type=0)
    mats["parchment_vcol"] = make_vcol_mat("Nexus_Parchment", roughness=0.76, metallic=0.0, mobile_mat_type=0)
    mats["books_vcol"] = make_vcol_mat("Nexus_BooksLeather", roughness=0.68, metallic=0.04, mobile_mat_type=0)

    # 4. ACES-Filmic Calibrated Pure-Hue Jewel Stained Glass (strictly emission 1.22..1.48!)
    mats["glass_gold_core"] = make_diorama_mat(
        "Nexus_GlassGoldCore", "#fbbf24", roughness=0.20,
        emission_hex="#f59e0b", emission_strength=1.46, mobile_mat_type=3,
    )
    mats["glass_amber_mid"] = make_diorama_mat(
        "Nexus_GlassAmberMid", "#f59e0b", roughness=0.20,
        emission_hex="#ea580c", emission_strength=1.34, mobile_mat_type=3,
    )
    mats["glass_amethyst"] = make_diorama_mat(
        "Nexus_GlassAmethyst", "#8b5cf6", roughness=0.20,
        emission_hex="#7c3aed", emission_strength=1.34, mobile_mat_type=3,
    )
    mats["glass_sapphire"] = make_diorama_mat(
        "Nexus_GlassSapphire", "#4338ca", roughness=0.20,
        emission_hex="#3730a3", emission_strength=1.22, mobile_mat_type=3,
    )
    mats["glass_lancet_rose"] = make_diorama_mat(
        "Nexus_GlassLancetRose", "#c084fc", roughness=0.20,
        emission_hex="#a855f7", emission_strength=1.36, mobile_mat_type=3,
    )

    # 5. ACES-Filmic Calibrated Arcane Emissives (strictly 1.15..1.72, 100% pure saturated hue!)
    mats["portal_core"] = make_diorama_mat(
        "Nexus_PortalCore", "#fbbf24", roughness=0.18,
        emission_hex="#fbbf24", emission_strength=1.70, mobile_mat_type=3,
    )
    mats["portal_spark"] = make_diorama_mat(
        "Nexus_PortalSpark", "#f97316", roughness=0.20,
        emission_hex="#f97316", emission_strength=1.56, mobile_mat_type=3,
    )
    mats["crystal_violet"] = make_diorama_mat(
        "Nexus_CrystalViolet", "#7c3aed", roughness=0.18,
        emission_hex="#9333ea", emission_strength=1.42, mobile_mat_type=3,
    )
    mats["crystal_core"] = make_diorama_mat(
        "Nexus_CrystalCore", "#c084fc", roughness=0.16,
        emission_hex="#a855f7", emission_strength=1.58, mobile_mat_type=3,
    )
    mats["orb_cyan"] = make_diorama_mat(
        "Nexus_OrbCyan", "#06b6d4", roughness=0.16,
        emission_hex="#22d3ee", emission_strength=1.48, mobile_mat_type=3,
    )
    mats["orb_violet"] = make_diorama_mat(
        "Nexus_OrbViolet", "#9333ea", roughness=0.16,
        emission_hex="#a855f7", emission_strength=1.42, mobile_mat_type=3,
    )
    mats["candle_flame"] = make_diorama_mat(
        "Nexus_CandleFlame", "#fbbf24", roughness=0.18,
        emission_hex="#fbbf24", emission_strength=1.62, mobile_mat_type=3,
    )

    # 6. Sheer Translucent Shimmering Auras (mobile_mat_type=4, double-sided!)
    mats["portal_swirl"] = make_diorama_mat(
        "Nexus_PortalSwirl", "#f97316", roughness=0.16,
        emission_hex="#f59e0b", emission_strength=1.28, alpha=0.22, mobile_mat_type=4,
    )
    mats["portal_swirl"].use_backface_culling = False

    mats["crystal_aura"] = make_diorama_mat(
        "Nexus_CrystalAura", "#9333ea", roughness=0.16,
        emission_hex="#7c3aed", emission_strength=1.20, alpha=0.22, mobile_mat_type=4,
    )
    mats["crystal_aura"].use_backface_culling = False

    return mats


# ---------------------------------------------------------------------------
# 1. Carved 14x10 Sanctum Board Surface (Mahogany Parquet, Checker Marble, Vishanti Seal)
# ---------------------------------------------------------------------------

def build_nexus_board(mats):
    rng = random.Random(409)
    tile_specs = {}

    for gy in range(H):
        for gx in range(W):
            is_balc = (gx, gy) in set(WEST_BALCONY_TILES + EAST_BALCONY_TILES)
            is_dais = (gx, gy) in set(DAIS_TILES)
            is_border = (gx < 3) or (gx >= W - 3) or (gy < 2) or (gy >= H - 2)

            if is_dais:
                top_srgb = hex_vary("#eae2d4", delta=rng.uniform(-0.010, 0.010))
                side_srgb = hex_vary("#cfc4b2", delta=rng.uniform(-0.01, 0.01))
                zt = elev_z(1)
                zb = -0.025
            elif is_balc:
                top_srgb = hex_vary("#6b3c20", delta=rng.uniform(-0.014, 0.014), warm_shift=0.01)
                side_srgb = hex_vary("#482614", delta=0.0)
                zt = elev_z(1)
                zb = -0.025
            elif is_border:
                checker = ((gx + gy) % 2 == 0)
                base_hex = "#dcd2be" if checker else "#1f232c"
                top_srgb = hex_vary(base_hex, delta=rng.uniform(-0.014, 0.014))
                side_srgb = hex_vary("#47301e", delta=0.0)
                zt = elev_z(0)
                zb = -0.06
            else:
                top_srgb = hex_vary("#5d351d", delta=rng.uniform(-0.014, 0.014), warm_shift=0.008)
                side_srgb = hex_vary("#3d2112", delta=0.0)
                zt = elev_z(0)
                zb = -0.06

            tile_specs[(gx, gy)] = {
                "z_top": zt,
                "z_bot": zb,
                "top_srgb": top_srgb,
                "side_srgb": side_srgb,
                "bevel_xy": 0.022,
                "bevel_z": 0.014,
                "shrink": 0.006,
            }

    objs = []
    floor_obj = build_carved_board_surface(
        "Floor_NexusGrid",
        W,
        H,
        tile_specs,
        mat=mats["board"],
        wall_mat=mats["mahogany"],
        wall_uv_scale=1.5,
    )
    objs.append(floor_obj)

    # Sealed dark mahogany sub-slab underneath seam grooves (top at -0.024: 16mm below floor!)
    bm_m = bmesh.new()
    bm_append_box(bm_m, (0.0, 0.0, -0.054), (W + 0.08, H + 0.08, 0.06))
    objs.append(bm_to_obj(bm_m, "Floor_MortarBack", mats["mortar"]))
    return objs


# ---------------------------------------------------------------------------
# 2. Ornate Carved Mahogany, Veined Black-Marble & Antique-Brass Collector Rim
# ---------------------------------------------------------------------------

def _append_scrollwork_frieze_x(bm_gold, bm_brz, x0, x1, y_face, z_c, normal_y=-1.0):
    """Sculpt an ornate raised antique-brass baroque scrollwork filigree panel along X (lean Uint16-safe!)."""
    xc = (x0 + x1) * 0.5
    sw = abs(x1 - x0)
    ny = normal_y
    bm_append_box(bm_brz, (xc, y_face + ny * 0.004, z_c), (sw, 0.022, 0.148))
    bm_append_box(bm_gold, (xc, y_face + ny * 0.016, z_c + 0.068), (sw + 0.04, 0.024, 0.020))
    bm_append_box(bm_gold, (xc, y_face + ny * 0.016, z_c - 0.068), (sw + 0.04, 0.024, 0.020))
    n_waves = max(2, int(round(sw / 0.62)))
    pts_top = []
    pts_bot = []
    n_pts = n_waves * 3 + 1
    for i in range(n_pts):
        t = i / float(n_pts - 1)
        px = min(x0, x1) + 0.08 + t * (sw - 0.16)
        ang = t * n_waves * 2.0 * math.pi
        pts_top.append((px, y_face + ny * 0.024, z_c + 0.036 * math.sin(ang)))
        pts_bot.append((px, y_face + ny * 0.024, z_c - 0.036 * math.sin(ang)))
    bm_append_tube_path(bm_gold, pts_top, 0.011, segs=4)
    bm_append_tube_path(bm_gold, pts_bot, 0.011, segs=4)
    for k in range(n_waves + 1):
        rx = min(x0, x1) + 0.08 + (k / float(n_waves)) * (sw - 0.16)
        bm_append_box(bm_gold, (rx, y_face + ny * 0.026, z_c), (0.038, 0.020, 0.038), rot_deg(roll=45.0))


def _append_scrollwork_frieze_y(bm_gold, bm_brz, y0, y1, x_face, z_c, normal_x=1.0):
    """Sculpt an ornate raised antique-brass baroque scrollwork filigree panel along Y (lean Uint16-safe!)."""
    yc = (y0 + y1) * 0.5
    sw = abs(y1 - y0)
    nx = normal_x
    bm_append_box(bm_brz, (x_face + nx * 0.004, yc, z_c), (0.022, sw, 0.148))
    bm_append_box(bm_gold, (x_face + nx * 0.016, yc, z_c + 0.068), (0.024, sw + 0.04, 0.020))
    bm_append_box(bm_gold, (x_face + nx * 0.016, yc, z_c - 0.068), (0.024, sw + 0.04, 0.020))
    n_waves = max(2, int(round(sw / 0.68)))
    pts_top = []
    pts_bot = []
    n_pts = n_waves * 3 + 1
    for i in range(n_pts):
        t = i / float(n_pts - 1)
        py = min(y0, y1) + 0.08 + t * (sw - 0.16)
        ang = t * n_waves * 2.0 * math.pi
        pts_top.append((x_face + nx * 0.024, py, z_c + 0.036 * math.sin(ang)))
        pts_bot.append((x_face + nx * 0.024, py, z_c - 0.036 * math.sin(ang)))
    bm_append_tube_path(bm_gold, pts_top, 0.011, segs=4)
    bm_append_tube_path(bm_gold, pts_bot, 0.011, segs=4)
    for k in range(n_waves + 1):
        ry = min(y0, y1) + 0.08 + (k / float(n_waves)) * (sw - 0.16)
        bm_append_box(bm_gold, (x_face + nx * 0.026, ry, z_c), (0.020, 0.038, 0.038), rot_deg(pitch=45.0))


def build_sanctum_plinth_and_frame(mats):
    """
    Signature Sanctum Sanctorum ornate gilded-brass, mahogany & veined black-marble collector frame:
      - Stepped dark walnut/mahogany base molding resting cleanly at z = -0.380.
      - Rich veined black-and-gold marble top coping (`shared_black_marble` + AO!) framing the
        low South rim (z <= 0.122m!) and all 4 corner bolsters!
      - Raised baroque antique-brass scrollwork filigree bands on ALL 4 outer sides +
        embossed circular Vishanti center medallion + 4 brass corner medallions!
    """
    objs = []
    hw = W * 0.5  # 7.0
    hh = H * 0.5  # 5.0

    rim_s = 0.58
    rim_side = 0.74
    rim_n = 0.78
    ox = hw + rim_side    # 7.74
    oy_s = hh + rim_s     # 5.58
    oy_n = hh + rim_n     # 5.78
    win_hx = 2.68
    win_yn = 6.12

    bm_walnut = bmesh.new()
    bm_mah = bmesh.new()
    bm_mblk = bmesh.new()
    bm_gold = bmesh.new()
    bm_brz = bmesh.new()

    def _plinth_poly(pad):
        return [
            (-(ox + pad), -(oy_s + pad)),
            ( (ox + pad), -(oy_s + pad)),
            ( (ox + pad),  (oy_n + pad)),
            ( (win_hx + pad),  (oy_n + pad)),
            ( (win_hx + pad),  (win_yn + pad)),
            (-(win_hx + pad),  (win_yn + pad)),
            (-(win_hx + pad),  (oy_n + pad)),
            (-(ox + pad),  (oy_n + pad)),
        ]

    # Stepped collector plinth tiers (`z = -0.380 .. -0.048`, 24mm safely below Floor_MortarBack!)
    bm_append_prism(bm_walnut, _plinth_poly(0.17), SLAB_BOT_Z, -0.304, bevel=0.014)
    bm_append_prism(bm_gold, _plinth_poly(0.122), -0.310, -0.268, bevel=0.008)
    bm_append_prism(bm_walnut, _plinth_poly(0.064), -0.276, -0.048, bevel=0.012)
    bm_append_prism(bm_gold, _plinth_poly(0.092), -0.104, -0.068, bevel=0.006)

    # Low beveled South front veined black-marble capped border rail (max z = 0.078m <= 0.125m!)
    south_yc = -(hh + rim_s * 0.50)
    bm_append_box(bm_mah, (0.0, south_yc, 0.004), (2.0 * ox - 0.14, rim_s - 0.04, 0.108))
    bm_append_box(bm_mblk, (0.0, south_yc, 0.066), (2.0 * ox - 0.54, rim_s - 0.10, 0.024))
    bm_append_box(bm_gold, (0.0, -(hh + 0.046), 0.066), (2.0 * hw + 0.10, 0.048, 0.048))
    bm_append_box(bm_gold, (0.0, -(oy_s - 0.036), 0.066), (2.0 * ox - 0.42, 0.048, 0.048))

    # Inner antique-brass border curb framing West, East, and North edges of playable board
    bm_append_box(bm_gold, (-(hw + 0.046), 0.0, 0.020), (0.046, H + 0.10, 0.068))
    bm_append_box(bm_gold, ( (hw + 0.046), 0.0, 0.020), (0.046, H + 0.10, 0.068))
    bm_append_box(bm_gold, (0.0,  (hh + 0.046), 0.020), (W + 0.10, 0.046, 0.068))

    # 4 Square Ornate Corner Pedestal Bolsters capped with prominent embossed antique-brass medallions!
    corner_specs = [
        (-(ox - 0.28), -(oy_s - 0.28), 0.080, True),
        ( (ox - 0.28), -(oy_s - 0.28), 0.080, True),
        (-(ox - 0.35),  (oy_n - 0.35), 1.560, False),
        ( (ox - 0.35),  (oy_n - 0.35), 1.560, False),
    ]
    for cx, cy, z_cap, is_south in corner_specs:
        bw = 0.66 if is_south else 0.74
        bm_append_box(bm_walnut, (cx, cy, (z_cap - 0.31) * 0.5), (bw, bw, z_cap + 0.31))
        bm_append_box(bm_gold, (cx, cy, z_cap - 0.028), (bw + 0.060, bw + 0.060, 0.036))
        bm_append_box(bm_mblk, (cx, cy, z_cap + 0.002), (bw - 0.02, bw - 0.02, 0.024))
        # Prominent gilded-brass square corner plaque & embossed medallion (South max Z = 0.122 <= 0.140!)
        bm_append_box(bm_gold, (cx, cy, z_cap + 0.018), (bw - 0.10, bw - 0.10, 0.016))
        bm_append_cyl(bm_brz, (cx, cy, z_cap + 0.028), 0.19, 0.17, 0.014, segs=10)
        bm_append_ring(bm_gold, (cx, cy, z_cap + 0.034), 0.135, 0.013, None, major_segs=10, minor_segs=4)
        bm_append_cyl(bm_gold, (cx, cy, z_cap + 0.036), 0.072, 0.052, 0.012, segs=8)

    # Ornate Raised Antique-Brass Scrollwork Filigree Friezes along ALL 4 Outer Plinth Sides!
    z_fil = -0.188
    y_sf = -(oy_s + 0.066)
    # South Center Medallion Cartouche
    bm_append_box(bm_mah, (0.0, y_sf + 0.004, z_fil), (1.28, 0.036, 0.184))
    bm_append_box(bm_gold, (0.0, y_sf - 0.018, z_fil + 0.078), (1.34, 0.026, 0.022))
    bm_append_box(bm_gold, (0.0, y_sf - 0.018, z_fil - 0.078), (1.34, 0.026, 0.022))
    bm_append_cyl(bm_gold, (0.0, y_sf - 0.022, z_fil), 0.098, 0.098, 0.026, rot_deg(pitch=90.0), segs=14)
    bm_append_cyl(bm_brz, (0.0, y_sf - 0.036, z_fil), 0.070, 0.070, 0.014, rot_deg(pitch=90.0), segs=12)
    bm_append_cyl(bm_gold, (0.0, y_sf - 0.046, z_fil), 0.036, 0.026, 0.014, rot_deg(pitch=90.0), segs=8)

    for side_s in (-1.0, 1.0):
        # South scrollwork bays (2 per side)
        for x0, x1 in [(0.82, 3.68), (4.06, 7.06)]:
            _append_scrollwork_frieze_x(bm_gold, bm_brz, side_s * x0, side_s * x1, y_sf, z_fil, normal_y=-1.0)
        bm_append_box(bm_gold, (side_s * 3.87, y_sf - 0.012, z_fil), (0.14, 0.048, 0.194))
        # North rear scrollwork bays
        y_nf = oy_n + 0.066
        _append_scrollwork_frieze_x(bm_gold, bm_brz, side_s * 2.95, side_s * 7.05, y_nf, z_fil, normal_y=1.0)

    # North center bay rear scrollwork
    _append_scrollwork_frieze_x(bm_gold, bm_brz, -2.42, 2.42, win_yn + 0.066, z_fil, normal_y=1.0)

    # West & East scrollwork bays (2 per side)
    for sx in (-1.0, 1.0):
        x_f = sx * (ox + 0.066)
        for y0, y1 in [(-4.85, -0.35), (0.35, 4.98)]:
            _append_scrollwork_frieze_y(bm_gold, bm_brz, y0, y1, x_f, z_fil, normal_x=sx)
        bm_append_box(bm_gold, (x_f + sx * 0.012, 0.0, z_fil), (0.048, 0.24, 0.194))

    objs.append(bm_to_obj_pbr(
        bm_walnut, "Frame_PlinthWalnut", mats["walnut_plinth"],
        scale=1.6, ground_z=SLAB_BOT_Z, ao_range=0.22, ao_dark=0.28, tint_srgb=(1.05, 0.98, 0.92),
    ))
    objs.append(bm_to_obj_pbr(
        bm_mah, "Frame_PlinthMahogany", mats["mahogany"],
        scale=1.4, ground_z=-0.05, ao_range=0.24, ao_dark=0.26, tint_srgb=(1.12, 1.04, 0.96),
    ))
    objs.append(bm_to_obj_pbr(
        bm_mblk, "Frame_BlackMarbleCoping", mats["marble_black"],
        scale=1.35, ground_z=0.0, ao_range=0.18, ao_dark=0.22, top_lift=0.10, tint_srgb=(1.06, 1.04, 1.02),
    ))
    objs.append(bm_to_obj_vcol(
        bm_gold, "Frame_AntiqueBrassFiligree", mats["gold_vcol"],
        base_hex="#cfa247", ground_z=SLAB_BOT_Z, ao_range=0.22, ao_dark=0.28, top_lift=0.12,
    ))
    objs.append(bm_to_obj_vcol(
        bm_brz, "Frame_AgedBronzeFrieze", mats["bronze_vcol"],
        base_hex="#5c3e1d", ground_z=SLAB_BOT_Z, ao_range=0.22, ao_dark=0.30,
    ))
    return objs


# ---------------------------------------------------------------------------
# 3. North Showstopper Seal of Vishanti Rose Window Bay & Full Library Alcoves
# ---------------------------------------------------------------------------

def _append_vishanti_stained_glass_mosaic(glass_bms, cx, yc, cz, radius, thick):
    """
    Build the iconic radial jewel-glass Seal of Vishanti Rose Window disc:
      - Generous luminous warm golden-amber sunlit core & upper-left aura transitioning
        smoothly through warm honey-amber into royal amethyst-violet and deep cathedral
        sapphire-violet outer crescents matching the approved concept art!
    """
    r_rings = 5
    a_segs = 20
    y0 = yc - thick * 0.5
    y1 = yc + thick * 0.5

    def pick_bm(ux, uz, ri, ai):
        r = math.hypot(ux, uz)
        # Broad warm golden-amber heart with sunlit upper-left bias transitioning to royal amethyst & sapphire rim!
        sun_bias = -0.24 * ux + 0.24 * uz
        rad_eff = r - sun_bias
        rad_eff += 0.040 if ((ri + ai) % 2 == 0) else -0.035
        if rad_eff < 0.44:
            return glass_bms["gold_core"]
        if rad_eff < 0.65:
            return glass_bms["amber_mid"]
        if rad_eff < 0.85:
            return glass_bms["amethyst"]
        return glass_bms["sapphire"]

    for ri in range(r_rings):
        r_in = radius * (ri / float(r_rings))
        r_out = radius * ((ri + 1) / float(r_rings))
        for ai in range(a_segs):
            a0 = 2.0 * math.pi * ai / a_segs
            a1 = 2.0 * math.pi * (ai + 1) / a_segs
            am = 0.5 * (a0 + a1)
            rm = 0.5 * (r_in + r_out)
            ux = (rm / radius) * math.cos(am)
            uz = (rm / radius) * math.sin(am)
            dst = pick_bm(ux, uz, ri, ai)
            if ri == 0:
                pts = [
                    (cx, cz),
                    (cx + r_out * math.cos(a0), cz + r_out * math.sin(a0)),
                    (cx + r_out * math.cos(a1), cz + r_out * math.sin(a1)),
                ]
            else:
                pts = [
                    (cx + r_in * math.cos(a0), cz + r_in * math.sin(a0)),
                    (cx + r_out * math.cos(a0), cz + r_out * math.sin(a0)),
                    (cx + r_out * math.cos(a1), cz + r_out * math.sin(a1)),
                    (cx + r_in * math.cos(a1), cz + r_in * math.sin(a1)),
                ]
            bm_append_extrude_y(dst, pts, y0, y1)


def _append_lancet_stained_glass_mosaic(glass_bms, cx, yc, z_bot, z_spring, half_w, arch_h, thick):
    """Glowing violet gothic arched lancet stained glass (deep sapphire -> amethyst -> luminous lavender-rose peak!)."""
    y0 = yc - thick * 0.5
    y1 = yc + thick * 0.5
    z1 = z_bot + (z_spring - z_bot) * 0.36
    z2 = z_bot + (z_spring - z_bot) * 0.72

    for zb, zt, key in ((z_bot, z1, "sapphire"), (z1, z2, "amethyst"), (z2, z_spring, "lancet_rose")):
        pts = [(cx - half_w, zb), (cx + half_w, zb), (cx + half_w, zt), (cx - half_w, zt)]
        bm_append_extrude_y(glass_bms[key], pts, y0, y1)

    arch_pts = [(cx - half_w, z_spring), (cx + half_w, z_spring)]
    segs = 7
    for i in range(1, segs):
        ang = math.pi * i / segs
        px = cx + half_w * math.cos(ang)
        pz = z_spring + arch_h * (math.sin(ang) ** 0.78)
        arch_pts.append((px, pz))
    bm_append_extrude_y(glass_bms["lancet_rose"], arch_pts, y0, y1)


def _populate_book_row(
    book_bms, rng, x0, x1, y_shelf, z_shelf, axis='X', depth=0.14,
    max_h=0.20, min_h=0.13, min_w=0.078, max_w=0.132,
):
    """Pack a crisp, colorful row of chunky antique leather-bound spellbooks (lean Mobile-safe verts!)."""
    span = abs(x1 - x0)
    pos = 0.018
    while pos < span - 0.062:
        bw = rng.uniform(min_w, max_w)
        if pos + bw > span - 0.015:
            bw = span - 0.015 - pos
            if bw < 0.044:
                break
        bh = rng.uniform(min_h, max_h)
        bd = depth * rng.uniform(0.84, 1.0)
        b_idx = rng.randrange(len(book_bms))
        c_along = min(x0, x1) + pos + bw * 0.5
        tilt = 0.0
        if pos > span - 0.16 and rng.random() < 0.30:
            tilt = rng.uniform(-7.0, 7.0)
        if axis == 'X':
            rm = rot_deg(roll=tilt) if abs(tilt) > 0.1 else None
            bm_append_box(book_bms[b_idx], (c_along, y_shelf, z_shelf + bh * 0.5), (bw - 0.005, bd, bh), rm)
        else:
            rm = rot_deg(pitch=tilt) if abs(tilt) > 0.1 else None
            bm_append_box(book_bms[b_idx], (y_shelf, c_along, z_shelf + bh * 0.5), (bd, bw - 0.005, bh), rm)
        pos += bw + rng.uniform(0.004, 0.010)


def _add_candelabra(bm_gold, bm_parch, bm_flame, cx, cy, z_base, scale=1.0, yaw_deg=0.0):
    """Sculpt a crisp ornate 5-branch antique-brass candelabra with tall glowing golden flames (zero blob halo!)."""
    s = scale
    rm = rot_deg(yaw=yaw_deg)
    bm_append_cyl(bm_gold, (cx, cy, z_base + 0.022 * s), 0.120 * s, 0.072 * s, 0.044 * s, segs=7)
    bm_append_cyl(bm_gold, (cx, cy, z_base + 0.185 * s), 0.025 * s, 0.018 * s, 0.30 * s, segs=6)

    candle_pts = [
        (Vector((0.0, 0.0, 0.34 * s)), 0.145 * s),
        (Vector((-0.140 * s, 0.0, 0.29 * s)), 0.120 * s),
        (Vector(( 0.140 * s, 0.0, 0.29 * s)), 0.120 * s),
        (Vector((-0.074 * s, -0.056 * s, 0.310 * s)), 0.125 * s),
        (Vector(( 0.074 * s, -0.056 * s, 0.310 * s)), 0.125 * s),
    ]
    hub = Vector((cx, cy, z_base + 0.26 * s))
    for loc_p, ch in candle_pts:
        wp = Vector((cx, cy, z_base)) + rm @ loc_p
        if loc_p.xy.length > 0.01:
            mid = hub.lerp(wp, 0.5) - Vector((0.0, 0.0, 0.036 * s))
            bm_append_tube_path(bm_gold, [hub, mid, wp], 0.012 * s, segs=4)
        bm_append_cyl(bm_gold, wp + Vector((0, 0, 0.010 * s)), 0.018 * s, 0.032 * s, 0.020 * s, segs=6)
        bm_append_cyl(bm_parch, wp + Vector((0, 0, 0.020 * s + ch * 0.5)), 0.017 * s, 0.015 * s, ch, segs=5)
        bm_append_sphere(
            bm_flame, wp + Vector((0, 0, 0.028 * s + ch + 0.036 * s)),
            0.026 * s, u_segs=5, v_segs=4, scale=(0.82, 0.82, 2.05),
        )


def build_vishanti_window_and_library_walls(mats):
    """
    Build the monumental North Seal of the Vishanti Rose Window architectural bay
    (`bx in [-2.68, +2.68], by >= +5.08`) + flanking violet gothic lancets +
    full perimeter recessed arched dark-mahogany library alcoves packed with colorful
    leather-bound spellbooks and candlelit brass candelabras along North, West, and East!
    """
    rng = random.Random(707)
    objs = []

    bm_walnut = bmesh.new()
    bm_mah_dk = bmesh.new()
    bm_mah = bmesh.new()
    bm_mah_w = bmesh.new()
    bm_mblk = bmesh.new()
    bm_gold = bmesh.new()
    bm_gold_b = bmesh.new()
    bm_brz = bmesh.new()
    bm_parch = bmesh.new()
    bm_flame = bmesh.new()

    glass_keys = ("gold_core", "amber_mid", "amethyst", "sapphire", "lancet_rose")
    glass_bms = {k: bmesh.new() for k in glass_keys}

    # 5 antique leather book spine hues (crimson, forest-green, navy, ochre, burgundy)
    book_palette = [
        ("crimson",  "#8f1f26"),
        ("forest",   "#1d543a"),
        ("navy",     "#1e3a63"),
        ("ochre",    "#b87d28"),
        ("burgundy", "#5c1a2e"),
    ]
    book_bms = [bmesh.new() for _ in book_palette]

    # =========================================================================
    # A. NORTH SHOWSTOPPER: MONUMENTAL SEAL OF THE VISHANTI ROSE WINDOW BAY
    # =========================================================================
    wy = 5.48
    wz = 1.40
    win_r = 0.96  # ~1.92m luminous stained-glass disc, ~2.38m outer antique-gold arch pediment!

    # Graceful 2-step curved semicircular dark-walnut sanctuary apron (strictly by >= 5.08!)
    apron_pts = []
    for i in range(15):
        a = math.pi * i / 14.0
        apron_pts.append((-1.46 * math.cos(a), 5.44 - 0.34 * math.sin(a)))
    apron_pts.extend([(1.46, 5.68), (-1.46, 5.68)])
    bm_append_prism(bm_walnut, apron_pts, -0.02, 0.088, bevel=0.008)
    apron_pts2 = []
    for i in range(15):
        a = math.pi * i / 14.0
        apron_pts2.append((-1.22 * math.cos(a), 5.48 - 0.24 * math.sin(a)))
    apron_pts2.extend([(1.22, 5.70), (-1.22, 5.70)])
    bm_append_prism(bm_mah_w, apron_pts2, 0.080, 0.156, bevel=0.008)
    apron_gold_pts = [Vector((-1.40 * math.cos(math.pi * i / 12.0), 5.44 - 0.32 * math.sin(math.pi * i / 12.0), 0.094)) for i in range(13)]
    bm_append_tube_path(bm_gold, apron_gold_pts, 0.015, segs=4)

    # Lower dado masonry plinth directly below the rose window (z = 0.0 .. 0.44)
    bm_append_box(bm_walnut, (0.0, 5.58, 0.22), (2.52, 0.48, 0.44))
    bm_append_box(bm_gold, (0.0, 5.32, 0.42), (2.42, 0.048, 0.038))
    bm_append_box(bm_mah_w, (0.0, 5.36, 0.22), (1.92, 0.044, 0.28))
    bm_append_box(bm_gold, (0.0, 5.32, 0.22), (1.78, 0.026, 0.18))
    bm_append_box(bm_gold, (0.0, 5.83, 0.22), (2.14, 0.024, 0.24))

    # Flanking Elevated Temple Bay Wings (`bx in [-2.60..-1.14]` & `[+1.14..+2.60]`, height z = 0..1.98)
    for sx in (-1.0, 1.0):
        wx_wing = sx * 1.88
        bm_append_box(bm_walnut, (sx * 1.34, 5.60, 0.99), (0.42, 0.68, 1.98))
        bm_append_box(bm_walnut, (sx * 2.40, 5.60, 0.99), (0.44, 0.68, 1.98))
        bm_append_box(bm_walnut, (wx_wing, 5.60, 0.24), (0.72, 0.68, 0.48))
        bm_append_box(bm_walnut, (wx_wing, 5.60, 1.80), (0.72, 0.68, 0.36))
        # Carved corner brass pilasters
        bm_append_box(bm_gold, (sx * 2.57, 5.27, 0.99), (0.088, 0.095, 1.92))
        bm_append_box(bm_gold, (sx * 2.57, 5.93, 0.99), (0.088, 0.088, 1.92))
        bm_append_box(bm_gold, (wx_wing, 5.60, 1.96), (1.54, 0.76, 0.058))
        # Rich Veined Black-Marble Roof Coping Slab crowning each bay wing!
        bm_append_box(bm_mblk, (wx_wing, 5.60, 2.035), (1.46, 0.70, 0.090))
        bm_append_box(bm_gold, (wx_wing, 5.24, 2.070), (1.48, 0.038, 0.030))
        bm_append_box(bm_gold, (wx_wing, 5.96, 2.070), (1.48, 0.038, 0.030))

        # Twin Fluted Veined Black-Marble Sanctuary Columns flanking the Rose Window (`bx = ±1.22, by = 5.22`)
        col_x = sx * 1.22
        col_y = 5.22
        bm_append_box(bm_gold, (col_x, col_y, 0.14), (0.32, 0.32, 0.14))
        bm_append_cyl(bm_gold, (col_x, col_y, 0.245), 0.152, 0.130, 0.08, segs=12)
        bm_append_fluted_column(bm_mblk, (col_x, col_y, 1.08), r_bot=0.128, r_top=0.114, depth=1.60, flutes=8, flute_depth=0.011)
        bm_append_cyl(bm_gold, (col_x, col_y, 1.88), 0.122, 0.166, 0.11, segs=12)
        bm_append_box(bm_gold, (col_x, col_y, 1.965), (0.33, 0.33, 0.072))

        # Flanking Glowing Violet Gothic Arched Lancet Stained-Glass Window (`bx = ±1.88, by = 5.52`)
        _append_lancet_stained_glass_mosaic(
            glass_bms, wx_wing, 5.52, z_bot=0.50, z_spring=1.26, half_w=0.28, arch_h=0.35, thick=0.016,
        )
        bm_append_arched_frame_xz(bm_mah_w, wx_wing, 5.48, 0.48, 1.26, 0.285, 0.36, 0.068, 0.18, segs=8)
        bm_append_arched_frame_xz(bm_gold, wx_wing, 5.52, 0.48, 1.26, 0.275, 0.345, 0.038, 0.14, segs=8)
        # Proud gothic diamond-lattice dark antique-brass mullions on BOTH sides (+20mm proud!)
        bm_append_rect_ribbon_xz(bm_brz, [(wx_wing, 0.49), (wx_wing, 1.60)], 5.52, 0.012, 0.028)
        for hz in (0.76, 1.04, 1.30):
            bm_append_rect_ribbon_xz(bm_brz, [(wx_wing - 0.27, hz), (wx_wing + 0.27, hz)], 5.52, 0.010, 0.028)
        for z0_d, z1_d in ((0.52, 1.02), (0.78, 1.28), (1.02, 1.46)):
            bm_append_rect_ribbon_xz(bm_brz, [(wx_wing - 0.25, z0_d), (wx_wing + 0.25, z1_d)], 5.52, 0.009, 0.026)
            bm_append_rect_ribbon_xz(bm_brz, [(wx_wing + 0.25, z0_d), (wx_wing - 0.25, z1_d)], 5.52, 0.009, 0.026)

    # Grand Circular Ornate Antique-Gold Arch Pediment Surround crowning the Vishanti Rose Window!
    rot_xz = rot_deg(pitch=90.0)
    bm_append_ring(bm_walnut, (0.0, wy, wz), major_r=1.15, minor_r=0.095, rot_mat3=rot_xz, major_segs=28, minor_segs=6, aspect_z=2.4)
    bm_append_ring(bm_gold, (0.0, wy, wz), major_r=1.10, minor_r=0.112, rot_mat3=rot_xz, major_segs=28, minor_segs=7, aspect_z=2.2)
    bm_append_ring(bm_brz, (0.0, wy, wz), major_r=0.985, minor_r=0.048, rot_mat3=rot_xz, major_segs=28, minor_segs=5, aspect_z=2.6)
    # Sculpted curved pediment crest & antique-gold relief medallions along the towering arch!
    for i in range(13):
        a = math.radians(10.0 + i * (160.0 / 12.0))
        bx_b = 1.18 * math.cos(a)
        bz_b = wz + 1.18 * math.sin(a)
        rad_b = 0.044 if i == 6 else 0.032
        bm_append_sphere(bm_gold_b, (bx_b, wy - 0.145, bz_b), rad_b, u_segs=6, v_segs=4)
        bm_append_sphere(bm_gold_b, (bx_b, wy + 0.145, bz_b), rad_b, u_segs=6, v_segs=4)

    # Radial Luminous Jewel-Mosaic Stained-Glass Disc (`thick = 0.016`, centered at `by = wy = 5.48`)
    _append_vishanti_stained_glass_mosaic(glass_bms, 0.0, wy, wz, radius=win_r, thick=0.016)

    # UNMISTAKABLE SEAL OF THE VISHANTI DARK ANTIQUE-BRASS TRACERY (+22mm proud front & back, zero Z-fighting!)
    mull_hy = 0.032  # extends wy - 0.032 .. wy + 0.032 vs glass wy - 0.008 .. wy + 0.008 (+24mm proud!)
    R = win_r - 0.008

    # Outer rim, inner mystic ring & center circular eye ring
    for rr, hw_m in ((R, 0.026), (0.60 * R, 0.019), (0.17 * R, 0.019)):
        pts_c = [(rr * math.cos(2.0 * math.pi * i / 32), wz + rr * math.sin(2.0 * math.pi * i / 32)) for i in range(33)]
        bm_append_rect_ribbon_xz(bm_brz, pts_c, wy, hw_m, mull_hy)

    # 4 Bold Sweeping Concave Seal of Vishanti Curved Blades (iconic Doctor Strange Sanctum symbol!)
    for sx in (-1.0, 1.0):
        for sz in (-1.0, 1.0):
            acx = sx * 0.72 * R
            acz = sz * 0.72 * R
            arc_r = 0.77 * R
            base_ang = math.atan2(-acz, -acx)
            pts_arc = []
            for k in range(21):
                t = (k / 20.0) * 2.0 - 1.0
                ang = base_ang + t * 1.18
                px = acx + arc_r * math.cos(ang)
                pz = acz + arc_r * math.sin(ang)
                if math.hypot(px, pz) <= R + 0.014:
                    pts_arc.append((px, wz + pz))
            if len(pts_arc) >= 2:
                bm_append_rect_ribbon_xz(bm_brz, pts_arc, wy, 0.030, mull_hy + 0.006)
                # Crisp bright antique-gold raised spine along both front & back of the 4 Vishanti blades!
                bm_append_rect_ribbon_xz(bm_gold_b, pts_arc, wy - mull_hy - 0.008, 0.011, 0.007)
                bm_append_rect_ribbon_xz(bm_gold_b, pts_arc, wy + mull_hy + 0.008, 0.011, 0.007)

            # Secondary nested outer gothic crescent arch in each diagonal quadrant
            acx2 = sx * 0.94 * R
            acz2 = sz * 0.94 * R
            arc_r2 = 0.60 * R
            pts_arc2 = []
            for k in range(15):
                t = (k / 14.0) * 2.0 - 1.0
                ang = base_ang + t * 1.02
                px = acx2 + arc_r2 * math.cos(ang)
                pz = acz2 + arc_r2 * math.sin(ang)
                if math.hypot(px, pz) <= R + 0.012:
                    pts_arc2.append((px, wz + pz))
            if len(pts_arc2) >= 2:
                bm_append_rect_ribbon_xz(bm_brz, pts_arc2, wy, 0.016, mull_hy)

    # 4 Subtle Cardinal Tracery Spokes (N, E, S, W) anchoring the inner ring cleanly
    for k in range(4):
        ang = k * math.pi * 0.5
        pts_sp = [
            (0.17 * R * math.cos(ang), wz + 0.17 * R * math.sin(ang)),
            (R * math.cos(ang), wz + R * math.sin(ang)),
        ]
        bm_append_rect_ribbon_xz(bm_brz, pts_sp, wy, 0.015, mull_hy - 0.002)

    # =========================================================================
    # B. FULL PERIMETER RECESSED ARCHED MAHOGANY LIBRARY ALCOVES (N, W, E)
    # =========================================================================
    wall_h = 1.46

    def add_north_bookcase_alcove(xc, bay_w, has_candelabra=False):
        y_back = 5.68
        y_front = 5.14
        y_mid = (y_back + y_front) * 0.5
        bm_append_box(bm_mah_dk, (xc, y_back, wall_h * 0.5), (bay_w + 0.04, 0.14, wall_h))
        # Exterior carved mahogany & brass wainscoting panel on rear North wall
        bm_append_box(bm_mah, (xc, y_back + 0.084, wall_h * 0.50), (bay_w - 0.18, 0.024, wall_h - 0.32))
        bm_append_box(bm_gold, (xc, y_back + 0.100, wall_h * 0.50 + (wall_h - 0.32) * 0.48), (bay_w - 0.16, 0.016, 0.024))
        bm_append_box(bm_gold, (xc, y_back + 0.100, wall_h * 0.50 - (wall_h - 0.32) * 0.48), (bay_w - 0.16, 0.016, 0.024))

        # Fluted mahogany divider pilasters
        bm_append_box(bm_mah, (xc - bay_w * 0.5, y_mid, wall_h * 0.5), (0.13, 0.54, wall_h))
        bm_append_box(bm_mah, (xc + bay_w * 0.5, y_mid, wall_h * 0.5), (0.13, 0.54, wall_h))
        bm_append_box(bm_gold, (xc - bay_w * 0.5, y_front - 0.008, 0.24), (0.15, 0.030, 0.030))
        bm_append_box(bm_gold, (xc - bay_w * 0.5, y_front - 0.008, wall_h - 0.14), (0.15, 0.030, 0.030))
        # Dado cabinet base
        bm_append_box(bm_mah, (xc, y_mid + 0.02, 0.11), (bay_w, 0.50, 0.22))
        bm_append_box(bm_gold, (xc, y_front - 0.010, 0.22), (bay_w - 0.06, 0.026, 0.024))
        # Recessed arched mahogany alcove surround!
        bm_append_arched_frame_xz(bm_mah_w, xc, y_front + 0.03, 0.22, 1.10, bay_w * 0.45, 0.24, 0.070, 0.09, segs=8)
        bm_append_box(bm_mah_dk, (xc, y_mid, wall_h - 0.07), (bay_w + 0.04, 0.54, 0.14))
        bm_append_box(bm_gold, (xc, y_front - 0.010, wall_h - 0.02), (bay_w + 0.04, 0.045, 0.036))

        if has_candelabra:
            bm_append_box(bm_mah_w, (xc, y_mid + 0.04, 0.34), (bay_w - 0.16, 0.40, 0.046))
            _add_candelabra(bm_gold_b, bm_parch, bm_flame, xc, y_mid - 0.02, 0.365, scale=1.22, yaw_deg=0.0)
            bm_append_box(bm_mah_w, (xc, y_mid + 0.04, 1.05), (bay_w - 0.14, 0.38, 0.038))
            _populate_book_row(book_bms, rng, xc - bay_w * 0.40, xc + bay_w * 0.40, y_mid + 0.06, 1.07, axis='X', depth=0.19, max_h=0.19, min_h=0.13)
        else:
            for sz in (0.24, 0.51, 0.78, 1.05):
                bm_append_box(bm_mah_w, (xc, y_mid + 0.04, sz), (bay_w - 0.14, 0.40, 0.036))
                _populate_book_row(book_bms, rng, xc - bay_w * 0.42, xc + bay_w * 0.42, y_mid + 0.05, sz + 0.018, axis='X', depth=0.20, max_h=0.21, min_h=0.15)

    for sx in (-1.0, 1.0):
        add_north_bookcase_alcove(sx * 3.30, 1.38, has_candelabra=False)
        add_north_bookcase_alcove(sx * 4.68, 1.24, has_candelabra=True)
        add_north_bookcase_alcove(sx * 6.02, 1.32, has_candelabra=False)
        # Continuous veined black-marble top coping + raised antique-brass edges!
        bm_append_box(bm_mblk, (sx * 4.82, 5.45, wall_h + 0.045), (4.66, 0.64, 0.088))
        bm_append_box(bm_gold, (sx * 4.82, 5.12, wall_h + 0.084), (4.68, 0.042, 0.026))
        bm_append_box(bm_gold, (sx * 4.82, 5.77, wall_h + 0.084), (4.68, 0.042, 0.026))

        # NW & NE Corner Celestial Showcase Alcoves holding antique-brass armillary spheres!
        cor_x = sx * 7.08
        cor_y = 5.36
        bm_append_cyl(bm_mah_w, (cor_x, cor_y, 0.36), 0.24, 0.22, 0.72, segs=8)
        bm_append_cyl(bm_gold, (cor_x, cor_y, 0.73), 0.24, 0.24, 0.028, segs=8)
        bm_append_cyl(bm_gold, (cor_x, cor_y, 0.80), 0.08, 0.04, 0.12, segs=7)
        bm_append_ring(bm_gold_b, (cor_x, cor_y, 0.98), 0.145, 0.014, rot_deg(pitch=75.0, yaw=sx * 45.0), major_segs=14, minor_segs=4)
        bm_append_ring(bm_gold, (cor_x, cor_y, 0.98), 0.122, 0.012, rot_deg(pitch=25.0, roll=60.0), major_segs=14, minor_segs=4)
        bm_append_sphere(bm_brz, (cor_x, cor_y, 0.98), 0.055, u_segs=6, v_segs=5)

    def add_side_bookcase_alcove(side_x, yc, bay_len, h_wall, n_shelves=4, has_candelabra=False, arched=True):
        x_back = side_x * 7.64
        x_front = side_x * 7.12
        x_mid = (x_back + x_front) * 0.5
        inward = -side_x

        bm_append_box(bm_mah_dk, (x_back, yc, h_wall * 0.5), (0.14, bay_len + 0.04, h_wall))
        # Exterior framed mahogany & gold wainscoting panel
        if h_wall >= 0.45:
            bm_append_box(bm_mah, (x_back + side_x * 0.084, yc, h_wall * 0.50), (0.024, bay_len - 0.22, h_wall - 0.24))
            bm_append_box(bm_gold, (x_back + side_x * 0.100, yc, h_wall - 0.12), (0.016, bay_len - 0.18, 0.024))
            bm_append_box(bm_gold, (x_back + side_x * 0.100, yc, 0.12), (0.016, bay_len - 0.18, 0.024))

        bm_append_box(bm_mah, (x_mid, yc - bay_len * 0.5, h_wall * 0.5), (0.52, 0.13, h_wall))
        bm_append_box(bm_mah, (x_mid, yc + bay_len * 0.5, h_wall * 0.5), (0.52, 0.13, h_wall))
        bm_append_box(bm_mah, (x_mid + side_x * 0.02, yc, 0.10), (0.48, bay_len, 0.20))
        bm_append_box(bm_gold, (x_front + inward * 0.008, yc, 0.20), (0.024, bay_len - 0.08, 0.022))

        if arched and h_wall >= 1.15:
            bm_append_arched_frame_yz(bm_mah_w, x_front + side_x * 0.03, yc, 0.20, h_wall - 0.34, bay_len * 0.44, 0.22, 0.068, 0.09, segs=7)

        bm_append_box(bm_mah_dk, (x_mid, yc, h_wall - 0.06), (0.52, bay_len + 0.04, 0.12))
        # Veined black-marble top coping + crisp brass molding fillets!
        bm_append_box(bm_mblk, (x_mid + side_x * 0.02, yc, h_wall + 0.044), (0.58, bay_len + 0.08, 0.086))
        bm_append_box(bm_gold, (x_front + inward * 0.010, yc, h_wall + 0.078), (0.042, bay_len + 0.08, 0.026))
        bm_append_box(bm_gold, (x_back + side_x * 0.062, yc, h_wall + 0.078), (0.042, bay_len + 0.08, 0.026))

        if has_candelabra:
            bm_append_box(bm_mah_w, (x_mid, yc, 0.34), (0.38, bay_len - 0.16, 0.044))
            _add_candelabra(bm_gold_b, bm_parch, bm_flame, x_mid + inward * 0.04, yc, 0.365, scale=1.15, yaw_deg=90.0 * side_x)
            if h_wall > 1.2:
                bm_append_box(bm_mah_w, (x_mid, yc, 1.04), (0.36, bay_len - 0.14, 0.036))
                _populate_book_row(book_bms, rng, yc - bay_len * 0.40, yc + bay_len * 0.40, x_mid + side_x * 0.04, 1.06, axis='Y', depth=0.18, max_h=0.19, min_h=0.13)
        else:
            z_span = h_wall - 0.34
            for si in range(n_shelves):
                sz = 0.21 + si * (z_span / max(1, n_shelves))
                bm_append_box(bm_mah_w, (x_mid, yc, sz), (0.38, bay_len - 0.14, 0.034))
                _populate_book_row(
                    book_bms, rng, yc - bay_len * 0.41, yc + bay_len * 0.41,
                    x_mid + side_x * 0.04, sz + 0.017, axis='Y', depth=0.18,
                    max_h=min(0.20, (z_span / max(1, n_shelves)) * 0.78),
                    min_h=min(0.14, (z_span / max(1, n_shelves)) * 0.56),
                )

    # WEST PERIMETER RECESSED ARCHED LIBRARY WALLS (stepped cutaway N -> S, clean transition to low SW bolster!)
    add_side_bookcase_alcove(-1.0,  3.75, 2.38, wall_h, n_shelves=4, has_candelabra=True, arched=True)
    add_side_bookcase_alcove(-1.0,  1.45, 2.08, 1.46, n_shelves=4, has_candelabra=False, arched=True)
    add_side_bookcase_alcove(-1.0, -0.65, 1.98, 1.08, n_shelves=3, has_candelabra=False, arched=False)
    add_side_bookcase_alcove(-1.0, -2.75, 2.10, 0.58, n_shelves=2, has_candelabra=False, arched=False)
    # Low SW transition coping linking down cleanly to SW corner bolster (strictly y >= -4.98!)
    bm_append_box(bm_mah_dk, (-7.38, -4.38, 0.02), (0.54, 1.18, 0.16))
    bm_append_box(bm_mblk, (-7.38, -4.38, 0.105), (0.58, 1.20, 0.042))
    bm_append_box(bm_gold, (-7.11, -4.38, 0.122), (0.042, 1.20, 0.024))

    # EAST PERIMETER RECESSED ARCHED LIBRARY WALLS (matches concept art's rich East bookshelves!)
    add_side_bookcase_alcove( 1.0,  3.75, 2.38, wall_h, n_shelves=4, has_candelabra=True, arched=True)
    add_side_bookcase_alcove( 1.0,  1.45, 2.08, 1.46, n_shelves=4, has_candelabra=False, arched=True)
    add_side_bookcase_alcove( 1.0, -0.65, 1.98, 1.24, n_shelves=3, has_candelabra=False, arched=True)
    add_side_bookcase_alcove( 1.0, -3.10, 2.75, 0.56, n_shelves=2, has_candelabra=False, arched=False)
    # Low SE transition coping linking down cleanly to SE corner bolster (strictly y >= -4.98!)
    bm_append_box(bm_mah_dk, ( 7.38, -4.74, 0.02), (0.54, 0.46, 0.16))
    bm_append_box(bm_mblk, ( 7.38, -4.74, 0.105), (0.58, 0.48, 0.042))
    bm_append_box(bm_gold, ( 7.11, -4.74, 0.122), (0.042, 0.48, 0.024))

    # Finalize textured PBR+AO architectural meshes
    objs.append(bm_to_obj_pbr(
        bm_walnut, "Backdrop_BayWalnut", mats["walnut_plinth"],
        scale=1.5, ground_z=0.0, ao_range=0.42, ao_dark=0.30, tint_srgb=(1.04, 0.98, 0.92),
    ))
    objs.append(bm_to_obj_pbr(
        bm_mah_dk, "Backdrop_WallMahoganyDark", mats["mahogany"],
        scale=1.45, ground_z=0.0, ao_range=0.40, ao_dark=0.34, tint_srgb=(0.76, 0.68, 0.62),
    ))
    objs.append(bm_to_obj_pbr(
        bm_mah, "Backdrop_WallMahogany", mats["mahogany"],
        scale=1.45, ground_z=0.0, ao_range=0.38, ao_dark=0.28, tint_srgb=(1.08, 1.00, 0.94),
    ))
    objs.append(bm_to_obj_pbr(
        bm_mah_w, "Backdrop_WallMahoganyWarm", mats["mahogany"],
        scale=1.35, ground_z=0.0, ao_range=0.32, ao_dark=0.22, top_lift=0.12, tint_srgb=(1.22, 1.12, 1.02),
    ))
    objs.append(bm_to_obj_pbr(
        bm_mblk, "Backdrop_BlackMarbleColumnsCoping", mats["marble_black"],
        scale=1.35, ground_z=0.0, ao_range=0.35, ao_dark=0.24, top_lift=0.10, tint_srgb=(1.06, 1.04, 1.02),
    ))
    objs.append(bm_to_obj_vcol(
        bm_gold, "Backdrop_WindowAndWallBrass", mats["gold_vcol"],
        base_hex="#cfa247", ground_z=0.0, ao_range=0.35, ao_dark=0.28, top_lift=0.12,
    ))
    objs.append(bm_to_obj_vcol(
        bm_gold_b, "Backdrop_VishantiGoldBeads", mats["gold_bright_vcol"],
        base_hex="#e6be60", ground_z=0.0, ao_range=0.25, ao_dark=0.20, top_lift=0.14,
    ))
    objs.append(bm_to_obj_vcol(
        bm_brz, "Backdrop_VishantiTracery", mats["bronze_vcol"],
        base_hex="#3f2812", ground_z=0.0, ao_range=0.30, ao_dark=0.26,
    ))
    objs.append(bm_to_obj_vcol(
        bm_parch, "Backdrop_Candles", mats["parchment_vcol"],
        base_hex="#efe2c6", ground_z=0.36, ao_range=0.14, ao_dark=0.20,
    ))
    objs.append(bm_to_obj(bm_flame, "Backdrop_CandleFlames", mats["candle_flame"], smooth=True))

    for gkey in glass_keys:
        objs.append(bm_to_obj(glass_bms[gkey], f"Backdrop_Glass_{gkey}", mats[f"glass_{gkey}"]))

    for (bname, bhex), b_bm in zip(book_palette, book_bms):
        objs.append(bm_to_obj_vcol(
            b_bm, f"Backdrop_Books_{bname}", mats["books_vcol"],
            base_hex=bhex, ground_z=0.20, ao_range=0.18, ao_dark=0.28, top_lift=0.10,
        ))
    return objs


# ---------------------------------------------------------------------------
# 4. Twin Elevated Mahogany Balconies + Sweeping Curved Stairs & Marble Daises
# ---------------------------------------------------------------------------

def build_elevated_balconies_and_daises(mats):
    """
    1. Twin Elevated Grand Mahogany Balconies ((2,3..5) & (11,4..6)):
       - Skinned in `shared_mahogany_wood` & `shared_walnut_plinth` + baked AO!
       - Turned mahogany support columns, carved deck fascia, brass inlays, and
         dense turned wooden balustrades (`r >= 0.425m` from tile centers!).
       - Towering carved mahogany rear gallery bookshelves along both outer balcony edges
         packed with colorful antique spellbooks & a central mystic shield relic!
       - SIGNATURE CONCEPT DETAIL: Graceful 72-degree SWEEPING CURVED MAHOGANY STAIRCASES
         with fanned wedge steps, curved brass nosings, helical stringers, sweeping curved
         mahogany handrails, turned balusters, and brass-finial newel posts descending smoothly
         onto (2,6) and (11,7)!
    2. Central Twin Stepped Veined-Marble Arcane Daises ((6,4) & (7,5)):
       - Skinned in `shared_limestone_artdeco` + baked AO!
       - Monumental 3-tier classical stepped marble plinth wraps + broad 4-step sculpted
         veined-marble staircases descending onto (6,3) & (7,6) with antique-brass inlays!
    """
    rng = random.Random(515)
    objs = []
    z_gnd = elev_z(0)   # -0.008
    z_elev = elev_z(1)  #  0.442

    bm_walnut = bmesh.new()
    bm_mah_dk = bmesh.new()
    bm_mah = bmesh.new()
    bm_mah_w = bmesh.new()
    bm_gold = bmesh.new()
    bm_gold_b = bmesh.new()
    bm_mblk = bmesh.new()
    bm_dais = bmesh.new()
    bm_parch = bmesh.new()

    book_palette = [
        ("crimson",  "#8f1f26"),
        ("forest",   "#1d543a"),
        ("navy",     "#1e3a63"),
        ("ochre",    "#b87d28"),
        ("burgundy", "#5c1a2e"),
    ]
    book_bms = [bmesh.new() for _ in book_palette]

    def add_balustrade_run(p0, p1, z_deck, rail_h=0.25, n_spindles=6):
        v0, v1 = Vector((p0[0], p0[1], z_deck)), Vector((p1[0], p1[1], z_deck))
        d = v1 - v0
        ln = d.length
        if ln < 0.05:
            return
        mid = (v0 + v1) * 0.5
        ang = math.atan2(d.y, d.x)
        rm = rot_deg(yaw=math.degrees(ang))
        bm_append_box(bm_mah_dk, mid + Vector((0, 0, 0.022)), (ln, 0.042, 0.036), rm)
        bm_append_box(bm_mah_w, mid + Vector((0, 0, rail_h)), (ln + 0.02, 0.054, 0.042), rm)
        for i in range(1, n_spindles + 1):
            t = i / float(n_spindles + 1)
            sp = v0.lerp(v1, t)
            bm_append_cyl(bm_mah_w, sp + Vector((0, 0, rail_h * 0.5)), 0.015, 0.012, rail_h - 0.03, segs=5)

    def add_newel_post(px, py, z_deck, h=0.28):
        bm_append_box(bm_walnut, (px, py, z_deck + h * 0.5), (0.070, 0.070, h))
        bm_append_box(bm_mah_w, (px, py, z_deck + h + 0.012), (0.084, 0.084, 0.024))
        bm_append_sphere(bm_gold_b, (px, py, z_deck + h + 0.042), 0.026, u_segs=6, v_segs=4)

    def add_curved_mahogany_staircase(px_c, py_c, r_in, r_out, ang0_deg, ang1_deg, z_top, z_bot):
        """
        Sculpt a signature 74-degree sweeping curved Sanctum mahogany staircase with:
          - 7 fanned wedge mahogany steps flush with the balcony deck down to floor
          - Curved antique-brass tread nosing bars on every step
          - Sweeping curved helical inner & outer walnut stringer beams
          - Continuous curved walnut/mahogany handrails joining seamlessly to balcony rails
          - Turned vertical wooden balusters + brass-finial bottom newel posts!
        """
        n_steps = 7
        a0 = math.radians(ang0_deg)
        a1 = math.radians(ang1_deg)
        dz = (z_top - z_bot) / (n_steps + 0.35)

        # 1. 7 Fanned Wedge-Shaped Curved Mahogany Steps descending seamlessly from balcony deck!
        for i in range(n_steps):
            t0 = i / float(n_steps)
            t1 = (i + 1) / float(n_steps)
            ta_ov = a0 + (a1 - a0) * max(0.0, t0 - 0.024)
            tb = a0 + (a1 - a0) * t1
            z_cur_top = z_top - 0.012 - i * dz
            z_cur_top = max(z_bot + 0.048, min(z_top - 0.012, z_cur_top))
            p_in_a = (px_c + r_in * math.cos(ta_ov), py_c + r_in * math.sin(ta_ov))
            p_out_a = (px_c + r_out * math.cos(ta_ov), py_c + r_out * math.sin(ta_ov))
            p_out_b = (px_c + r_out * math.cos(tb), py_c + r_out * math.sin(tb))
            p_in_b = (px_c + r_in * math.cos(tb), py_c + r_in * math.sin(tb))
            poly = [p_in_a, p_out_a, p_out_b, p_in_b] if (a1 > a0) else [p_in_b, p_out_b, p_out_a, p_in_a]
            bm_append_prism(bm_mah, poly, z_bot - 0.016, z_cur_top)

            # Antique-brass tread nosing bar along the front lip (angle tb) of each fanned step!
            p_nose_in = Vector((px_c + (r_in + 0.025) * math.cos(tb), py_c + (r_in + 0.025) * math.sin(tb), z_cur_top - 0.002))
            p_nose_out = Vector((px_c + (r_out - 0.025) * math.cos(tb), py_c + (r_out - 0.025) * math.sin(tb), z_cur_top - 0.002))
            bm_append_tube_path(bm_gold, [p_nose_in, p_nose_out], 0.009, segs=4)

        # Bottom curved flared landing step tread!
        ta_f = a1
        tb_f = a1 + (0.09 if a1 > a0 else -0.09)
        r_out_f = r_out + 0.042
        p_f = [
            (px_c + r_in * math.cos(ta_f), py_c + r_in * math.sin(ta_f)),
            (px_c + r_out_f * math.cos(ta_f), py_c + r_out_f * math.sin(ta_f)),
            (px_c + r_out_f * math.cos(tb_f), py_c + r_out_f * math.sin(tb_f)),
            (px_c + r_in * math.cos(tb_f), py_c + r_in * math.sin(tb_f)),
        ]
        if a1 < a0:
            p_f.reverse()
        bm_append_prism(bm_mah_w, p_f, z_bot - 0.014, z_bot + 0.036)

        # 2. Sweeping Curved Helical Stringers, Handrails & Turned Wooden Balusters (Outer & Inner Curves!)
        rail_h = 0.255
        n_curve = 9
        for r_rail, is_outer in ((r_out + 0.024, True), (r_in + 0.008, False)):
            stringer_pts = []
            handrail_pts = []
            for k in range(n_curve):
                t = k / float(n_curve - 1)
                ang = a0 + (a1 - a0) * t
                r_cur = r_rail + (0.028 * (t ** 3) if is_outer else 0.0)
                z_base_k = z_top - (z_top - z_bot) * t
                stringer_pts.append(Vector((px_c + r_cur * math.cos(ang), py_c + r_cur * math.sin(ang), max(z_bot + 0.03, z_base_k + 0.012))))
                handrail_pts.append(Vector((px_c + r_cur * math.cos(ang), py_c + r_cur * math.sin(ang), z_base_k + rail_h)))
            bm_append_tube_path(bm_walnut, stringer_pts, 0.030 if is_outer else 0.024, segs=4)
            bm_append_tube_path(bm_mah_w, handrail_pts, 0.024 if is_outer else 0.020, segs=5)

            n_bal = 8 if is_outer else 5
            for bi in range(1, n_bal):
                t = bi / float(n_bal)
                ang = a0 + (a1 - a0) * t
                r_cur = r_rail + (0.028 * (t ** 3) if is_outer else 0.0)
                bx_s = px_c + r_cur * math.cos(ang)
                by_s = py_c + r_cur * math.sin(ang)
                z_base_k = z_top - (z_top - z_bot) * t
                bm_append_cyl(bm_mah_w, (bx_s, by_s, z_base_k + rail_h * 0.50), 0.014, 0.011, rail_h - 0.015, segs=5)

            # Anchor top post seamlessly to balcony deck & bottom newel post at landing!
            p_end = handrail_pts[-1]
            add_newel_post(p_end.x, p_end.y, z_bot, h=rail_h + 0.015)

    def add_balcony_gallery_bookcase(bcx, y0, y1, outer_sx):
        """
        Towering carved mahogany gallery bookcase mounted along the outer edge of each balcony
        (`r >= 0.425m` clear of both balcony and adjacent floor tile centers!), packed with
        3 tiers of colorful leather spellbooks, carved pilasters & cornice crown!
        """
        x_in_face = bcx + outer_sx * 0.432
        x_out_face = bcx + outer_sx * 0.548
        x_mid = (x_in_face + x_out_face) * 0.5
        depth = abs(x_out_face - x_in_face)  # 0.116m slim museum gallery cabinet!
        inward = -outer_sx
        z_b0 = z_elev
        cab_h = 0.88
        y_mid = (y0 + y1) * 0.5
        cab_len = abs(y1 - y0) - 0.04  # 2.96m spanning all 3 balcony tiles!

        # Solid walnut rear panel (richly paneled when viewed from outward side!)
        bm_append_box(bm_walnut, (x_out_face - outer_sx * 0.015, y_mid, z_b0 + cab_h * 0.5), (0.030, cab_len, cab_h))
        # Outward decorative raised wood panels + antique-brass accent trim
        for bay_i in range(3):
            by_c = y0 + 0.50 + bay_i * 1.00
            bm_append_box(bm_mah, (x_out_face + outer_sx * 0.010, by_c, z_b0 + cab_h * 0.48), (0.016, 0.78, cab_h - 0.22))
            bm_append_box(bm_gold, (x_out_face + outer_sx * 0.020, by_c, z_b0 + cab_h - 0.11), (0.012, 0.80, 0.018))
            bm_append_box(bm_gold, (x_out_face + outer_sx * 0.020, by_c, z_b0 + 0.12), (0.012, 0.80, 0.018))

        # 4 carved vertical bay pilasters dividing the gallery cabinet into 3 book alcoves
        for py in (y0 + 0.04, y0 + 1.00, y0 + 2.00, y1 - 0.04):
            bm_append_box(bm_mah, (x_mid, py, z_b0 + cab_h * 0.5), (depth, 0.072, cab_h))
            bm_append_box(bm_gold, (x_in_face + inward * 0.006, py, z_b0 + cab_h - 0.075), (0.014, 0.082, 0.022))

        # Base plinth + stepped crowning mahogany cornice + brass cornice bead!
        bm_append_box(bm_mah_dk, (x_mid, y_mid, z_b0 + 0.042), (depth + 0.010, cab_len, 0.084))
        bm_append_box(bm_walnut, (x_mid + inward * 0.008, y_mid, z_b0 + cab_h - 0.032), (depth + 0.034, cab_len + 0.04, 0.064))
        bm_append_box(bm_mah_w, (x_mid + inward * 0.014, y_mid, z_b0 + cab_h + 0.016), (depth + 0.056, cab_len + 0.08, 0.036))
        bm_append_box(bm_gold, (x_in_face + inward * 0.028, y_mid, z_b0 + cab_h - 0.042), (0.018, cab_len + 0.05, 0.018))

        # 3 Tiers of Mahogany Shelves packed with colorful antique spellbooks (+ center mystic shield emblem!)
        for bay_i in range(3):
            by_c = y0 + 0.50 + bay_i * 1.00
            for si, sz in enumerate((z_b0 + 0.095, z_b0 + 0.345, z_b0 + 0.595)):
                bm_append_box(bm_mah_w, (x_mid, by_c, sz), (depth - 0.018, 0.88, 0.024))
                if bay_i == 1 and si == 1:
                    # Iconic heraldic antique-brass & obsidian shield emblem inside center balcony alcove!
                    bm_append_box(bm_gold, (x_mid + inward * 0.010, by_c, sz + 0.125), (0.024, 0.22, 0.21))
                    bm_append_box(bm_mblk, (x_mid + inward * 0.026, by_c, sz + 0.125), (0.016, 0.15, 0.15))
                    bm_append_box(bm_gold_b, (x_mid + inward * 0.038, by_c, sz + 0.125), (0.012, 0.07, 0.09))
                else:
                    _populate_book_row(
                        book_bms, rng, by_c - 0.40, by_c + 0.40,
                        x_mid + inward * 0.008, sz + 0.012, axis='Y',
                        depth=0.072, max_h=0.195, min_h=0.135, min_w=0.072, max_w=0.118,
                    )

    # Build BOTH Elevated Grand Mahogany Balconies!
    # West Balcony: (2,3..5) -> bx=-4.5, y in [-1.0, +2.0], curved stair descends South into (2,6)
    # East Balcony: (11,4..6) -> bx=+4.5, y in [-2.0, +1.0], curved stair descends South into (11,7)
    balc_defs = [
        ("West", -4.5, -1.0, 2.0,  1.0, -3.94, -1.00, 180.0, 254.0),
        ("East",  4.5, -2.0, 1.0, -1.0,  3.94, -2.00,   0.0, -74.0),
    ]
    for tag, bcx, y0, y1, inner_sx, piv_x, piv_y, ang0, ang1 in balc_defs:
        outer_sx = -inner_sx
        y_mid = (y0 + y1) * 0.5
        y_closed = y1  # North end closed with balustrade; South end opens onto sweeping curved stair!

        # Carved mahogany balcony deck fascia beams + gleaming antique-brass waist inlay
        bm_append_box(bm_walnut, (bcx + inner_sx * 0.495, y_mid, z_elev - 0.052), (0.044, 3.04, 0.080))
        bm_append_box(bm_walnut, (bcx + outer_sx * 0.495, y_mid, z_elev - 0.052), (0.044, 3.04, 0.080))
        bm_append_box(bm_walnut, (bcx, y_closed + 0.012, z_elev - 0.052), (1.02, 0.044, 0.080))
        bm_append_box(bm_gold, (bcx + inner_sx * 0.516, y_mid, z_elev - 0.050), (0.016, 3.06, 0.022))
        bm_append_box(bm_gold, (bcx + outer_sx * 0.516, y_mid, z_elev - 0.050), (0.016, 3.06, 0.022))

        # Turned mahogany support columns under balcony deck
        for sy_col in (y0 + 0.06, y0 + 1.00, y0 + 2.00, y1 - 0.06):
            for sx_col in (-0.455, 0.455):
                px = bcx + sx_col
                bm_append_box(bm_walnut, (px, sy_col, z_gnd + 0.045), (0.115, 0.115, 0.09))
                bm_append_cyl(bm_mah_w, (px, sy_col, (z_gnd + z_elev) * 0.5), 0.045, 0.039, z_elev - z_gnd - 0.12, segs=7)
                bm_append_box(bm_gold, (px, sy_col, z_elev - 0.095), (0.120, 0.120, 0.032))

        # Inner balcony edge balustrade (turned wooden balusters + newel posts + brass finials!)
        x_in = bcx + inner_sx * 0.470
        for seg_y in (y0, y0 + 1.0, y0 + 2.0):
            add_balustrade_run((x_in, seg_y + 0.04), (x_in, seg_y + 0.96), z_elev, rail_h=0.255, n_spindles=5)
        for np_y in (y0 + 0.03, y0 + 1.0, y0 + 2.0, y1 - 0.03):
            add_newel_post(x_in, np_y, z_elev, h=0.275)

        # North closed-end balustrade linking inner railing cleanly to the towering rear gallery bookcase
        x_out_rail = bcx + outer_sx * 0.440
        add_balustrade_run((x_out_rail, y_closed - 0.032), (x_in, y_closed - 0.032), z_elev, rail_h=0.255, n_spindles=4)

        # Towering Carved Mahogany Rear Gallery Bookcase along outer edge!
        add_balcony_gallery_bookcase(bcx, y0, y1, outer_sx)

        # Sweeping 74-Degree Curved Mahogany Staircase joining seamlessly to gallery & balustrade!
        add_curved_mahogany_staircase(piv_x, piv_y, r_in=0.11, r_out=0.88, ang0_deg=ang0, ang1_deg=ang1, z_top=z_elev, z_bot=z_gnd)

    # =========================================================================
    # TWIN STEPPED VEINED-MARBLE CENTRAL ARCANE DAISES ((6,4) & (7,5))
    # =========================================================================
    dais_defs = [
        ("NW", -0.5,  0.5,  1.0),  # broad 4-step marble stairs descend +Y onto (6,3)
        ("SE",  0.5, -0.5, -1.0),  # broad 4-step marble stairs descend -Y onto (7,6)
    ]
    for tag, dcx, dcy, out_sy in dais_defs:
        h_fasc = z_elev - z_gnd - 0.014
        z_fmid = z_gnd + h_fasc * 0.5
        # Textured veined-marble main altar plinth casing (+16mm proud of Floor_NexusGrid — zero Z-fighting!)
        bm_append_box(bm_dais, (dcx, dcy, z_fmid), (1.032, 1.032, h_fasc))
        # Monumental 3-tier classical stepped marble base socle (protrudes <= 62mm -> 438mm clear to adjacent centers!)
        bm_append_box(bm_dais, (dcx, dcy, z_gnd + 0.045), (1.124, 1.124, 0.090))
        bm_append_box(bm_dais, (dcx, dcy, z_gnd + 0.125), (1.084, 1.084, 0.072))
        bm_append_box(bm_dais, (dcx, dcy, z_gnd + 0.190), (1.056, 1.056, 0.060))
        # Classical veined-marble upper cornice molding + subtle antique-brass waist inlay!
        bm_append_box(bm_dais, (dcx, dcy, z_elev - 0.042), (1.082, 1.082, 0.056))
        bm_append_box(bm_gold, (dcx, dcy, z_elev - 0.088), (1.064, 1.064, 0.022))
        bm_append_box(bm_gold, (dcx, dcy, z_gnd + 0.092), (1.106, 1.106, 0.016))

        # Sculpted Broad 4-Step Veined-Marble Staircase descending cleanly onto (6,3) / (7,6)!
        steps = 4
        run_m = 0.44
        width_m = 0.90
        step_d = run_m / steps
        step_h = (z_elev - z_gnd) / steps
        for i in range(steps):
            # Step i=0 is lowest (outermost), i=3 is highest (flush under top deck)
            y_near = dcy + out_sy * (0.50 + (steps - 1 - i) * step_d)
            y_far = dcy + out_sy * (0.50 + (steps - i) * step_d)
            yc_s = 0.5 * (y_near + y_far)
            zs = z_gnd + (i + 1) * step_h
            if i == steps - 1:
                zs = min(zs, z_elev - 0.010)
            # Slight progressive flare on lower marble steps like concept art!
            w_cur = width_m + (steps - 1 - i) * 0.036
            bm_append_box(bm_dais, (dcx, yc_s, (z_gnd - 0.016 + zs) * 0.5), (w_cur, step_d + 0.012, zs - (z_gnd - 0.016)))
            # Crisp subtle antique-brass step edge trim on each tread lip!
            bm_append_box(bm_gold, (dcx, y_far - out_sy * 0.008, zs - 0.003), (w_cur - 0.02, 0.016, 0.012))

        # Stepped veined-marble flanking cheek curbs hugging both sides of the broad marble stairs
        for sx in (-1.0, 1.0):
            for ci, (z_c_top, y_c0, y_c1) in enumerate([
                (z_gnd + 0.14, 0.50 + run_m * 0.50, 0.50 + run_m + 0.02),
                (z_gnd + 0.28, 0.50 + run_m * 0.16, 0.50 + run_m * 0.54),
                (z_elev - 0.01, 0.49, 0.50 + run_m * 0.20),
            ]):
                yc_b = dcy + out_sy * 0.5 * (y_c0 + y_c1)
                len_b = abs(y_c1 - y_c0)
                x_cb = dcx + sx * (width_m * 0.5 + 0.048)
                bm_append_box(bm_dais, (x_cb, yc_b, (z_gnd - 0.014 + z_c_top) * 0.5), (0.078, len_b, z_c_top - (z_gnd - 0.014)))
                bm_append_box(bm_gold, (x_cb, yc_b, z_c_top + 0.006), (0.084, len_b + 0.006, 0.012))

    # Finalize textured PBR+AO meshes!
    objs.append(bm_to_obj_pbr(
        bm_walnut, "Balconies_WalnutCurvedStairs", mats["walnut_plinth"],
        scale=1.45, ground_z=z_gnd, ao_range=0.35, ao_dark=0.28, tint_srgb=(1.08, 1.00, 0.94),
    ))
    objs.append(bm_to_obj_pbr(
        bm_mah_dk, "Balconies_MahoganyDark", mats["mahogany"],
        scale=1.40, ground_z=z_gnd, ao_range=0.32, ao_dark=0.30, tint_srgb=(0.82, 0.74, 0.68),
    ))
    objs.append(bm_to_obj_pbr(
        bm_mah, "Balconies_MahoganyStairsGallery", mats["mahogany"],
        scale=1.35, ground_z=z_gnd, ao_range=0.32, ao_dark=0.26, tint_srgb=(1.10, 1.02, 0.96),
    ))
    objs.append(bm_to_obj_pbr(
        bm_mah_w, "Balconies_MahoganyWarmStairs", mats["mahogany"],
        scale=1.25, ground_z=z_gnd, ao_range=0.28, ao_dark=0.22, top_lift=0.12, tint_srgb=(1.22, 1.12, 1.02),
    ))
    objs.append(bm_to_obj_pbr(
        bm_mblk, "Balconies_GalleryShieldMarble", mats["marble_black"],
        scale=1.2, ground_z=z_elev, ao_range=0.20, ao_dark=0.22,
    ))
    objs.append(bm_to_obj_vcol(
        bm_gold, "Balconies_AntiqueBrassTrim", mats["gold_vcol"],
        base_hex="#cfa247", ground_z=z_gnd, ao_range=0.25, ao_dark=0.24, top_lift=0.12,
    ))
    objs.append(bm_to_obj_vcol(
        bm_gold_b, "Balconies_GoldFinials", mats["gold_bright_vcol"],
        base_hex="#e6be60", ground_z=z_gnd, ao_range=0.22, ao_dark=0.18, top_lift=0.14,
    ))
    objs.append(bm_to_obj_pbr(
        bm_dais, "Daises_VeinedMarbleStairs", mats["marble_dais"],
        scale=1.35, ground_z=z_gnd, ao_range=0.26, ao_dark=0.16, underside_dark=0.20,
        top_lift=0.18, tint_srgb=(1.32, 1.28, 1.22),
    ))
    for (bname, bhex), b_bm in zip(book_palette, book_bms):
        objs.append(bm_to_obj_vcol(
            b_bm, f"Balconies_GalleryBooks_{bname}", mats["books_vcol"],
            base_hex=bhex, ground_z=z_elev, ao_range=0.16, ao_dark=0.26, top_lift=0.10,
        ))
    return objs


# ---------------------------------------------------------------------------
# 5. Blocking Landmarks: 3 Blazing Sling-Ring Portals & 3 Floating Amethyst Crystals
# ---------------------------------------------------------------------------

def build_blocking_landmarks(mats):
    """
    All 6 Blocking Landmarks stay strictly inside their assigned 1x1 tile (`<= 0.48m` half-extent!):
      - (4,2), (9,7), (6,6): 3 Blazing Golden Sling-Ring Multiverse Portals
        (ornate circular antique-brass stands + thick fiery spinning molten-gold & orange-gold
         rings + 20 spiraling tangential golden spark arcs + sheer inner fiery vortex ring!)
      - (4,7), (9,2), (7,3): 3 Floating Faceted Violet Astral Crystals
        (veined black-marble & crimson-velvet arcane plinths + sharp multi-faceted glowing
         amethyst crystal obelisks & orbiting shards + translucent violet aura + gold rings!)
    """
    objs = []
    z_gnd = elev_z(0)

    bm_brz = bmesh.new()
    bm_gold = bmesh.new()
    bm_gold_b = bmesh.new()
    bm_mblk = bmesh.new()
    bm_velv = bmesh.new()
    bm_pcore = bmesh.new()
    bm_pspark = bmesh.new()
    bm_pswirl = bmesh.new()
    bm_cvio = bmesh.new()
    bm_ccore = bmesh.new()
    bm_caura = bmesh.new()

    # =========================================================================
    # A. 3 BLAZING GOLDEN SLING-RING MULTIVERSE PORTALS: (4,2), (9,7), (6,6)
    # =========================================================================
    portal_yaws = {
        (4, 2): -28.0,
        (9, 7):  30.0,
        (6, 6): -16.0,
    }
    for gx, gy in PORTAL_TILES:
        cx, cy = tile_xy(gx, gy, W, H)
        yaw = portal_yaws[(gx, gy)]
        rm_yaw = rot_deg(yaw=yaw)
        rm_ring = rm_yaw @ rot_deg(pitch=90.0)
        z_ring = z_gnd + 0.62
        r_ring = 0.375

        # 1. Ornate Circular Antique-Brass & Aged-Bronze Portal Stand (`r <= 0.36m`)
        bm_append_cyl(bm_brz, (cx, cy, z_gnd + 0.032), 0.362, 0.320, 0.064, segs=14)
        bm_append_cyl(bm_gold, (cx, cy, z_gnd + 0.078), 0.304, 0.252, 0.038, segs=14)
        bm_append_cyl(bm_brz, (cx, cy, z_gnd + 0.125), 0.242, 0.205, 0.062, segs=12)
        bm_append_ring(bm_gold_b, (cx, cy, z_gnd + 0.150), 0.232, 0.018, None, major_segs=14, minor_segs=4)
        for k in range(4):
            a = math.radians(yaw + 45.0 + k * 90.0)
            bm_append_box(
                bm_gold,
                (cx + 0.326 * math.cos(a), cy + 0.326 * math.sin(a), z_gnd + 0.044),
                (0.082, 0.068, 0.070),
                rot_deg(yaw=math.degrees(a)),
            )
        # Sculpted curved cradle arms gripping the fiery sling-ring base!
        for side_s in (-1.0, 1.0):
            arm_pts = []
            for k in range(5):
                ang = math.radians(-90.0 + side_s * (14.0 + k * 12.0))
                lp = Vector(((r_ring + 0.038) * math.cos(ang), 0.0, (r_ring + 0.038) * math.sin(ang)))
                arm_pts.append(Vector((cx, cy, z_ring)) + rm_yaw @ lp)
            bm_append_tube_path(bm_gold, arm_pts, [0.030, 0.026, 0.022, 0.018, 0.014], segs=5)

        # 2. Dramatic Thick Fiery Spinning Orange-Gold & Molten-Gold Sling-Ring!
        bm_append_ring(bm_pcore, (cx, cy, z_ring), r_ring - 0.014, 0.031, rm_ring, major_segs=18, minor_segs=5)
        bm_append_ring(bm_pspark, (cx, cy, z_ring), r_ring + 0.016, 0.045, rm_ring, major_segs=18, minor_segs=5)

        # 3. 16 Bold Spiraling Golden & Fiery-Orange Tangential Spark Arcs (clamped strictly <= 0.465m!)
        n_sparks = 16
        for si in range(n_sparks):
            ang = 2.0 * math.pi * si / n_sparks
            ca, sa = math.cos(ang), math.sin(ang)
            tx, tz = -sa, ca
            is_inner = (si % 2 == 0)
            y_jit = (0.036 if is_inner else 0.056) * math.sin(si * 2.3)
            r0 = r_ring + (0.004 if is_inner else 0.024)
            len1 = 0.072 if is_inner else 0.088
            len2 = 0.140 if is_inner else 0.178
            dr1 = 0.034 if is_inner else 0.060
            dr2 = 0.062 if is_inner else 0.098
            p0 = Vector((r0 * ca, y_jit * 0.35, r0 * sa))
            p1 = Vector(((r0 + dr1) * ca + tx * len1, y_jit, (r0 + dr1) * sa + tz * len1))
            p2 = Vector(((r0 + dr2) * ca + tx * len2, y_jit * 1.35, (r0 + dr2) * sa + tz * len2))
            pts_w = []
            for lp in (p0, p1, p2):
                wp = Vector((cx, cy, z_ring)) + rm_yaw @ lp
                dx_c = max(-0.465, min(0.465, wp.x - cx))
                dy_c = max(-0.465, min(0.465, wp.y - cy))
                pts_w.append(Vector((cx + dx_c, cy + dy_c, max(z_gnd + 0.15, wp.z))))
            dst = bm_pcore if (si % 3 == 0) else bm_pspark
            bm_append_tube_path(dst, pts_w, [0.020, 0.012, 0.004], segs=4)

        # 4. Translucent Shimmering Fiery Inner Vortex Ring (dramatically hollow center!)
        bm_append_ring(bm_pswirl, (cx, cy, z_ring), r_ring - 0.072, 0.058, rm_ring, major_segs=16, minor_segs=4, aspect_z=0.18)

    # =========================================================================
    # B. 3 FLOATING FACETED VIOLET ASTRAL CRYSTALS: (4,7), (9,2), (7,3)
    # =========================================================================
    for idx, (gx, gy) in enumerate(CRYSTAL_TILES):
        cx, cy = tile_xy(gx, gy, W, H)

        # 1. Carved Veined Black-Marble, Antique-Brass & Crimson-Velvet Arcane Plinth (`width <= 0.62m`)
        bm_append_box(bm_mblk, (cx, cy, z_gnd + 0.040), (0.62, 0.62, 0.080))
        bm_append_box(bm_gold, (cx, cy, z_gnd + 0.090), (0.56, 0.56, 0.028))
        bm_append_box(bm_mblk, (cx, cy, z_gnd + 0.210), (0.46, 0.46, 0.218))
        for sx in (-1.0, 1.0):
            for sy in (-1.0, 1.0):
                bm_append_box(bm_gold, (cx + sx * 0.228, cy + sy * 0.228, z_gnd + 0.210), (0.056, 0.056, 0.220))
        for side_s in (-1.0, 1.0):
            bm_append_box(bm_gold, (cx + side_s * 0.244, cy, z_gnd + 0.210), (0.020, 0.145, 0.145), rot_deg(pitch=45.0))
            bm_append_box(bm_gold, (cx, cy + side_s * 0.244, z_gnd + 0.210), (0.145, 0.020, 0.145), rot_deg(roll=45.0))
        # Upper cornice + Crimson-Velvet Altar Cushion Pad trimmed in gold!
        bm_append_box(bm_gold, (cx, cy, z_gnd + 0.332), (0.54, 0.54, 0.036))
        bm_append_box(bm_velv, (cx, cy, z_gnd + 0.362), (0.46, 0.46, 0.032))
        bm_append_box(bm_gold_b, (cx, cy, z_gnd + 0.352), (0.48, 0.48, 0.012))
        bm_append_box(bm_ccore, (cx, cy, z_gnd + 0.386), (0.30, 0.30, 0.018))

        # 2. Hovering Multi-Faceted Glowing Amethyst-Violet Crystal Obelisk (`z = 0.45 .. 1.24`)!
        z_c_bot = z_gnd + 0.45
        z_c_mid = z_gnd + 0.80
        z_c_top = z_gnd + 1.24
        rot_c = rot_deg(yaw=18.0 + idx * 26.0)

        # Primary 6-faceted double-terminated crystal obelisk
        bm_append_cyl(bm_cvio, (cx, cy, (z_c_bot + z_c_mid) * 0.5), 0.016, 0.180, z_c_mid - z_c_bot, rot_c, segs=6)
        bm_append_cyl(bm_cvio, (cx, cy, (z_c_mid + z_c_top) * 0.5), 0.180, 0.008, z_c_top - z_c_mid, rot_c, segs=6)
        # Sculptural asymmetrical side crystal facets fusing at mid-obelisk for authentic mineral silhouette!
        for k_sub, (ang_s, tilt_p, h_sub, r_sub) in enumerate([(35.0, 14.0, 0.46, 0.072), (210.0, -16.0, 0.40, 0.064)]):
            rad_a = math.radians(ang_s + idx * 30.0)
            ox_s = cx + 0.095 * math.cos(rad_a)
            oy_s = cy + 0.095 * math.sin(rad_a)
            rm_sub = rot_deg(pitch=tilt_p, roll=-tilt_p * 0.6, yaw=ang_s + idx * 30.0)
            bm_append_cyl(bm_cvio, (ox_s, oy_s, z_c_mid - 0.10), 0.012, r_sub, h_sub * 0.45, rm_sub, segs=5)
            bm_append_cyl(bm_cvio, (ox_s, oy_s, z_c_mid + 0.12), r_sub, 0.005, h_sub * 0.55, rm_sub, segs=5)

        # Radiant orchid-violet inner crystal core facet
        bm_append_cyl(bm_ccore, (cx, cy, z_c_mid + 0.04), 0.078, 0.006, 0.34, rot_deg(yaw=48.0 + idx * 24.0), segs=4)

        # 4 Orbiting Faceted Amethyst Satellite Crystal Shards!
        for k in range(4):
            a = math.radians(32.0 + k * 90.0 + idx * 20.0)
            sr = 0.228
            sx_p = cx + sr * math.cos(a)
            sy_p = cy + sr * math.sin(a)
            sz_p = z_gnd + 0.64 + 0.09 * (k % 2)
            tilt_rm = rot_deg(pitch=15.0 * math.sin(a), roll=-15.0 * math.cos(a), yaw=math.degrees(a))
            bm_append_cyl(bm_cvio, (sx_p, sy_p, sz_p - 0.065), 0.006, 0.046, 0.13, tilt_rm, segs=5)
            bm_append_cyl(bm_cvio, (sx_p, sy_p, sz_p + 0.065), 0.046, 0.004, 0.13, tilt_rm, segs=5)

        # Translucent Violet Levitation Energy Cone + Horizontal Shimmer Aura Ring!
        bm_append_cyl(bm_caura, (cx, cy, z_gnd + 0.53), 0.155, 0.055, 0.26, None, segs=10, cap_ends=False)
        bm_append_ring(bm_caura, (cx, cy, z_c_mid - 0.04), 0.255, 0.022, rot_deg(pitch=8.0, roll=-6.0), major_segs=16, minor_segs=4, aspect_z=0.35)

        # 3. Twin Tilted Floating Burnished-Gold Mystic Halo Rings!
        bm_append_ring(bm_gold_b, (cx, cy, z_c_mid), 0.302, 0.016, rot_deg(pitch=28.0, roll=22.0, yaw=idx * 40.0), major_segs=18, minor_segs=4)
        bm_append_ring(bm_gold, (cx, cy, z_c_mid + 0.02), 0.250, 0.013, rot_deg(pitch=-32.0, roll=-18.0, yaw=30.0 + idx * 40.0), major_segs=18, minor_segs=4)
        rm_o = rot_deg(pitch=28.0, roll=22.0, yaw=idx * 40.0)
        for k in range(4):
            a = k * math.pi * 0.5
            rp = Vector((cx, cy, z_c_mid)) + rm_o @ Vector((0.302 * math.cos(a), 0.302 * math.sin(a), 0.0))
            bm_append_sphere(bm_gold_b, rp, 0.024, u_segs=5, v_segs=4)

    objs.append(bm_to_obj_vcol(
        bm_brz, "Landmarks_BronzeCradles", mats["bronze_vcol"],
        base_hex="#684720", ground_z=z_gnd, ao_range=0.22, ao_dark=0.30,
    ))
    objs.append(bm_to_obj_vcol(
        bm_gold, "Landmarks_GoldTrim", mats["gold_vcol"],
        base_hex="#cfa247", ground_z=z_gnd, ao_range=0.24, ao_dark=0.26, top_lift=0.12,
    ))
    objs.append(bm_to_obj_vcol(
        bm_gold_b, "Landmarks_GoldBright", mats["gold_bright_vcol"],
        base_hex="#e8c164", ground_z=z_gnd, ao_range=0.22, ao_dark=0.20, top_lift=0.14,
    ))
    objs.append(bm_to_obj_pbr(
        bm_mblk, "Landmarks_BlackMarblePlinths", mats["marble_black"],
        scale=1.15, ground_z=z_gnd, ao_range=0.26, ao_dark=0.26, top_lift=0.10, tint_srgb=(1.08, 1.05, 1.02),
    ))
    objs.append(bm_to_obj_vcol(
        bm_velv, "Landmarks_CrimsonVelvetPads", mats["velvet_vcol"],
        base_hex="#921827", ground_z=z_gnd + 0.33, ao_range=0.10, ao_dark=0.26,
    ))
    objs.append(bm_to_obj(bm_pcore, "Landmarks_PortalCore", mats["portal_core"], smooth=True))
    objs.append(bm_to_obj(bm_pspark, "Landmarks_PortalSparks", mats["portal_spark"], smooth=True))
    objs.append(bm_to_obj(bm_pswirl, "Landmarks_PortalSwirl", mats["portal_swirl"], smooth=True))
    objs.append(bm_to_obj(bm_cvio, "Landmarks_AmethystSpires", mats["crystal_violet"]))
    objs.append(bm_to_obj(bm_ccore, "Landmarks_AmethystCores", mats["crystal_core"]))
    objs.append(bm_to_obj(bm_caura, "Landmarks_AmethystAura", mats["crystal_aura"], smooth=True))
    return objs


# ---------------------------------------------------------------------------
# 6. 12 Rim-Clustered Sanctum Hindering Cover Tiles (z <= 0.34, center r >= 0.285!)
# ---------------------------------------------------------------------------

def build_hindering_cover(mats):
    """
    All 12 Hindering Cover tiles stay strictly:
      - Height <= 0.335m above elev_z(0) (contract <= 0.340m)
      - Tile center radius >= 0.290m completely clear (contract >= 0.280m)
      - Outer footprint <= 0.475m half-extent inside tile
    Rich PBR mahogany bookcases, veined black-marble & brass armillary orreries, glowing
    cyan & violet crystal balls on crimson-velvet draped tables, banded wooden relic chests,
    and open spellbook lecterns!
    """
    rng = random.Random(919)
    objs = []
    z0 = elev_z(0)

    bm_mah_dk = bmesh.new()
    bm_mah = bmesh.new()
    bm_mah_w = bmesh.new()
    bm_mblk = bmesh.new()
    bm_gold = bmesh.new()
    bm_gold_b = bmesh.new()
    bm_crim = bmesh.new()
    bm_parch = bmesh.new()
    bm_cyan = bmesh.new()
    bm_vio = bmesh.new()

    book_palette = [
        ("crimson",  "#8f1f26"),
        ("forest",   "#1d543a"),
        ("navy",     "#1e3a63"),
        ("ochre",    "#b87d28"),
        ("burgundy", "#5c1a2e"),
    ]
    book_bms = [bmesh.new() for _ in book_palette]

    def add_mini_bookcase(cx, cy, edge_dir):
        bh = 0.326
        bw = 0.58
        bd = 0.145
        off = 0.398

        if edge_dir == 'W':
            px, py, is_x, in_dx, in_dy = cx - off, cy, False, 0.015, 0.0
        elif edge_dir == 'E':
            px, py, is_x, in_dx, in_dy = cx + off, cy, False, -0.015, 0.0
        elif edge_dir == 'N':
            px, py, is_x, in_dx, in_dy = cx, cy + off, True, 0.0, -0.015
        else:
            px, py, is_x, in_dx, in_dy = cx, cy - off, True, 0.0, 0.015

        if is_x:
            bm_append_box(bm_mah_dk, (px, py - in_dy * 3.0, z0 + bh * 0.5), (bw, 0.026, bh))
            bm_append_box(bm_mah_w, (px - bw * 0.47, py, z0 + bh * 0.5), (0.036, bd, bh))
            bm_append_box(bm_mah_w, (px + bw * 0.47, py, z0 + bh * 0.5), (0.036, bd, bh))
            bm_append_box(bm_mah, (px, py, z0 + 0.024), (bw, bd, 0.048))
            bm_append_box(bm_mah_w, (px, py, z0 + 0.165), (bw - 0.04, bd - 0.01, 0.022))
            bm_append_box(bm_mah_w, (px, py, z0 + bh - 0.016), (bw + 0.02, bd + 0.012, 0.032))
            bm_append_box(bm_gold_b, (px, py + in_dy * 4.6, z0 + bh - 0.016), (bw, 0.014, 0.016))
            for sz in (z0 + 0.048, z0 + 0.176):
                _populate_book_row(book_bms, rng, px - bw * 0.42, px + bw * 0.42, py + in_dy * 0.8, sz, axis='X', depth=0.095, max_h=0.108, min_h=0.078, min_w=0.054, max_w=0.088)
        else:
            bm_append_box(bm_mah_dk, (px - in_dx * 3.0, py, z0 + bh * 0.5), (0.026, bw, bh))
            bm_append_box(bm_mah_w, (px, py - bw * 0.47, z0 + bh * 0.5), (bd, 0.036, bh))
            bm_append_box(bm_mah_w, (px, py + bw * 0.47, z0 + bh * 0.5), (bd, 0.036, bh))
            bm_append_box(bm_mah, (px, py, z0 + 0.024), (bd, bw, 0.048))
            bm_append_box(bm_mah_w, (px, py, z0 + 0.165), (bd - 0.01, bw - 0.04, 0.022))
            bm_append_box(bm_mah_w, (px, py, z0 + bh - 0.016), (bd + 0.012, bw + 0.02, 0.032))
            bm_append_box(bm_gold_b, (px + in_dx * 4.6, py, z0 + bh - 0.016), (0.014, bw, 0.016))
            for sz in (z0 + 0.048, z0 + 0.176):
                _populate_book_row(book_bms, rng, py - bw * 0.42, py + bw * 0.42, px + in_dx * 0.8, sz, axis='Y', depth=0.095, max_h=0.108, min_h=0.078, min_w=0.054, max_w=0.088)

    def add_orb_table(cx, cy, corner_sx, corner_sy, orb_color="cyan"):
        px = cx + corner_sx * 0.356
        py = cy + corner_sy * 0.356
        bm_append_box(bm_mah_dk, (px, py, z0 + 0.016), (0.195, 0.195, 0.032))
        bm_append_box(bm_mah, (px, py, z0 + 0.105), (0.15, 0.15, 0.165))
        # Rich crimson-velvet table drape with antique-gold tassel fringe!
        bm_append_box(bm_crim, (px, py, z0 + 0.145), (0.212, 0.212, 0.112))
        bm_append_box(bm_gold_b, (px, py, z0 + 0.092), (0.222, 0.222, 0.018))
        bm_append_ring(bm_gold_b, (px, py, z0 + 0.210), 0.050, 0.010, None, major_segs=10, minor_segs=4)
        dst_orb = bm_cyan if orb_color == "cyan" else bm_vio
        bm_append_sphere(dst_orb, (px, py, z0 + 0.268), 0.064, u_segs=9, v_segs=6)

    def add_armillary_orrery(cx, cy, corner_sx, corner_sy):
        px = cx + corner_sx * 0.358
        py = cy + corner_sy * 0.358
        bm_append_cyl(bm_mblk, (px, py, z0 + 0.022), 0.100, 0.082, 0.044, segs=8)
        bm_append_cyl(bm_gold, (px, py, z0 + 0.088), 0.024, 0.017, 0.092, segs=6)
        bm_append_cyl(bm_gold, (px, py, z0 + 0.136), 0.046, 0.022, 0.024, segs=6)
        z_sp = z0 + 0.230
        bm_append_ring(bm_gold_b, (px, py, z_sp), 0.098, 0.010, rot_deg(pitch=90.0, yaw=20.0), major_segs=14, minor_segs=4)
        bm_append_ring(bm_gold, (px, py, z_sp), 0.088, 0.009, rot_deg(pitch=90.0, yaw=110.0), major_segs=14, minor_segs=4)
        bm_append_ring(bm_gold_b, (px, py, z_sp), 0.078, 0.009, rot_deg(pitch=24.0, roll=16.0), major_segs=14, minor_segs=4)
        bm_append_cyl(bm_gold, (px, py, z_sp), 0.006, 0.006, 0.195, rot_deg(pitch=22.0, roll=-14.0), segs=4)
        bm_append_sphere(bm_gold_b, (px, py, z_sp), 0.030, u_segs=6, v_segs=4)

    def add_grimoire_lectern(cx, cy, corner_sx, corner_sy, yaw_deg=0.0):
        px = cx + corner_sx * 0.355
        py = cy + corner_sy * 0.355
        rm = rot_deg(yaw=yaw_deg)
        bm_append_box(bm_mah_dk, (px, py, z0 + 0.020), (0.165, 0.165, 0.040), rm)
        bm_append_box(bm_mah_w, (px, py, z0 + 0.135), (0.068, 0.068, 0.20), rm)
        bm_append_box(bm_gold, (px, py, z0 + 0.232), (0.092, 0.092, 0.022), rm)
        rm_tilt = rm @ rot_deg(pitch=-24.0)
        bm_append_box(bm_mah_w, (px, py, z0 + 0.262), (0.195, 0.148, 0.022), rm_tilt)
        bm_append_box(bm_crim, (px, py, z0 + 0.276), (0.168, 0.128, 0.014), rm_tilt)
        bm_append_box(bm_parch, Vector((px, py, z0 + 0.290)) + rm @ Vector((-0.044, 0.0, 0.0)), (0.080, 0.114, 0.018), rm_tilt @ rot_deg(roll=12.0))
        bm_append_box(bm_parch, Vector((px, py, z0 + 0.290)) + rm @ Vector(( 0.044, 0.0, 0.0)), (0.080, 0.114, 0.018), rm_tilt @ rot_deg(roll=-12.0))

    def add_relic_chest(cx, cy, edge_dir):
        off = 0.392
        cw, cd, ch = 0.31, 0.148, 0.148
        if edge_dir in ('N', 'S'):
            s = 1.0 if edge_dir == 'N' else -1.0
            px, py, rm = cx, cy + s * off, Matrix.Identity(3)
        else:
            s = 1.0 if edge_dir == 'E' else -1.0
            px, py, rm = cx + s * off, cy, rot_deg(yaw=90.0)

        bm_append_box(bm_mah, (px, py, z0 + ch * 0.5), (cw, cd, ch), rm)
        bm_append_cyl(bm_mah_w, (px, py, z0 + ch), cd * 0.49, cd * 0.49, cw - 0.01, rm @ rot_deg(roll=90.0), segs=8)
        for lx in (-0.118, 0.0, 0.118):
            bm_append_box(bm_gold, Vector((px, py, z0 + ch * 0.5)) + rm @ Vector((lx, 0.0, 0.0)), (0.024, cd + 0.016, ch + 0.012), rm)
            bm_append_cyl(bm_gold, Vector((px, py, z0 + ch)) + rm @ Vector((lx, 0.0, 0.0)), cd * 0.54, cd * 0.54, 0.024, rm @ rot_deg(roll=90.0), segs=8)
        bm_append_box(bm_gold_b, Vector((px, py, z0 + ch - 0.015)) + rm @ Vector((0.0, -cd * 0.55, 0.0)), (0.048, 0.018, 0.056), rm)

    def add_book_stack(cx, cy, corner_sx, corner_sy, off_x=0.365, off_y=0.365):
        px = cx + corner_sx * off_x
        py = cy + corner_sy * off_y
        z_cur = z0
        for i, (bw, bd, bh, yaw_b) in enumerate([(0.155, 0.125, 0.042, 12.0), (0.135, 0.110, 0.038, -18.0), (0.120, 0.095, 0.034, 8.0)]):
            bm_append_box(book_bms[(i + 1) % len(book_bms)], (px, py, z_cur + bh * 0.5), (bw, bd, bh), rot_deg(yaw=yaw_b))
            z_cur += bh

    # (1,5) — West gallery neighbor is at x=-5.06, so keep East book stack nicely inset at off_x=0.32!
    c1x, c1y = tile_xy(1, 5, W, H)
    add_mini_bookcase(c1x, c1y, 'W')
    add_book_stack(c1x, c1y, 1.0, -1.0, off_x=0.315, off_y=0.365)

    # (12,4) — East gallery neighbor is at x=+5.06, so keep West book stack nicely inset at off_x=0.32!
    c2x, c2y = tile_xy(12, 4, W, H)
    add_mini_bookcase(c2x, c2y, 'E')
    add_book_stack(c2x, c2y, -1.0, 1.0, off_x=0.315, off_y=0.365)

    c3x, c3y = tile_xy(5, 4, W, H)
    add_orb_table(c3x, c3y, -1.0, -1.0, orb_color="cyan")
    add_book_stack(c3x, c3y, -1.0, 1.0)

    c4x, c4y = tile_xy(8, 5, W, H)
    add_orb_table(c4x, c4y, 1.0, 1.0, orb_color="violet")
    add_book_stack(c4x, c4y, 1.0, -1.0)

    c5x, c5y = tile_xy(3, 6, W, H)
    add_mini_bookcase(c5x, c5y, 'S')
    add_book_stack(c5x, c5y, 1.0, 1.0)

    c6x, c6y = tile_xy(10, 3, W, H)
    add_mini_bookcase(c6x, c6y, 'N')
    add_book_stack(c6x, c6y, -1.0, -1.0)

    c7x, c7y = tile_xy(6, 2, W, H)
    add_grimoire_lectern(c7x, c7y, -1.0, 1.0, yaw_deg=-20.0)
    add_relic_chest(c7x, c7y, 'N')

    c8x, c8y = tile_xy(7, 7, W, H)
    add_armillary_orrery(c8x, c8y, -1.0, -1.0)
    add_relic_chest(c8x, c8y, 'S')

    c9x, c9y = tile_xy(5, 7, W, H)
    add_orb_table(c9x, c9y, -1.0, -1.0, orb_color="violet")
    add_grimoire_lectern(c9x, c9y, 1.0, -1.0, yaw_deg=15.0)

    c10x, c10y = tile_xy(8, 2, W, H)
    add_orb_table(c10x, c10y, 1.0, 1.0, orb_color="cyan")
    add_grimoire_lectern(c10x, c10y, -1.0, 1.0, yaw_deg=-15.0)

    c11x, c11y = tile_xy(1, 2, W, H)
    add_armillary_orrery(c11x, c11y, -1.0, 1.0)
    add_relic_chest(c11x, c11y, 'N')

    c12x, c12y = tile_xy(12, 7, W, H)
    add_armillary_orrery(c12x, c12y, 1.0, -1.0)
    add_relic_chest(c12x, c12y, 'S')

    objs.append(bm_to_obj_pbr(
        bm_mah_dk, "Cover_MahoganyDark", mats["mahogany"],
        scale=1.15, ground_z=z0, ao_range=0.18, ao_dark=0.30, tint_srgb=(0.80, 0.72, 0.66),
    ))
    objs.append(bm_to_obj_pbr(
        bm_mah, "Cover_Mahogany", mats["mahogany"],
        scale=1.15, ground_z=z0, ao_range=0.18, ao_dark=0.26, tint_srgb=(1.08, 1.00, 0.94),
    ))
    objs.append(bm_to_obj_pbr(
        bm_mah_w, "Cover_MahoganyWarm", mats["mahogany"],
        scale=1.10, ground_z=z0, ao_range=0.16, ao_dark=0.22, top_lift=0.12, tint_srgb=(1.22, 1.12, 1.02),
    ))
    objs.append(bm_to_obj_pbr(
        bm_mblk, "Cover_BlackMarblePedestals", mats["marble_black"],
        scale=1.0, ground_z=z0, ao_range=0.14, ao_dark=0.24,
    ))
    objs.append(bm_to_obj_vcol(
        bm_gold, "Cover_AntiqueBrass", mats["gold_vcol"],
        base_hex="#cfa247", ground_z=z0, ao_range=0.18, ao_dark=0.24, top_lift=0.12,
    ))
    objs.append(bm_to_obj_vcol(
        bm_gold_b, "Cover_BrightGold", mats["gold_bright_vcol"],
        base_hex="#e6be60", ground_z=z0, ao_range=0.16, ao_dark=0.20, top_lift=0.14,
    ))
    objs.append(bm_to_obj_vcol(
        bm_crim, "Cover_CrimsonVelvet", mats["velvet_vcol"],
        base_hex="#941827", ground_z=z0, ao_range=0.18, ao_dark=0.28,
    ))
    objs.append(bm_to_obj_vcol(
        bm_parch, "Cover_GrimoirePages", mats["parchment_vcol"],
        base_hex="#efe3c8", ground_z=z0 + 0.24, ao_range=0.08, ao_dark=0.16,
    ))
    objs.append(bm_to_obj(bm_cyan, "Cover_OrbsCyan", mats["orb_cyan"], smooth=True))
    objs.append(bm_to_obj(bm_vio, "Cover_OrbsViolet", mats["orb_violet"], smooth=True))
    for (bname, bhex), b_bm in zip(book_palette, book_bms):
        objs.append(bm_to_obj_vcol(
            b_bm, f"Cover_Books_{bname}", mats["books_vcol"],
            base_hex=bhex, ground_z=z0, ao_range=0.14, ao_dark=0.26, top_lift=0.10,
        ))
    return objs


# ---------------------------------------------------------------------------
# 7. Automated Tactical Grid & Sightline Contract Verification
# ---------------------------------------------------------------------------

def verify_tactical_grid(objs):
    """Mathematically verify every tactical clearance, height, rim, and South sightline rule!"""
    z_gnd = elev_z(0)
    z_elev = elev_z(1)

    south_max_z = -99.0
    backdrop_intrusion = False
    hind_max_z = -99.0
    hind_min_r = 99.0
    hind_max_off = 0.0
    block_max_off = 0.0
    balc_rail_min_r = 99.0

    for o in objs:
        if o.type != 'MESH':
            continue
        mw = o.matrix_world
        for v in o.data.vertices:
            wp = mw @ v.co
            if wp.y < -H * 0.5 - 0.02:
                south_max_z = max(south_max_z, wp.z)
            if o.name.startswith("Backdrop_"):
                if abs(wp.x) < W * 0.5 + 0.02 and abs(wp.y) < H * 0.5 + 0.02:
                    backdrop_intrusion = True
            if o.name.startswith("Cover_"):
                hind_max_z = max(hind_max_z, wp.z)
                best_r = 99.0
                best_off = 99.0
                for gx, gy in HINDERING_TILES:
                    tx, ty = tile_xy(gx, gy, W, H)
                    r = math.hypot(wp.x - tx, wp.y - ty)
                    off = max(abs(wp.x - tx), abs(wp.y - ty))
                    if r < best_r:
                        best_r = r
                        best_off = off
                hind_min_r = min(hind_min_r, best_r)
                hind_max_off = max(hind_max_off, best_off)
            if o.name.startswith("Landmarks_"):
                best_off = min(
                    max(abs(wp.x - tile_xy(gx, gy, W, H)[0]), abs(wp.y - tile_xy(gx, gy, W, H)[1]))
                    for gx, gy in BLOCKING_TILES
                )
                block_max_off = max(block_max_off, best_off)
            if o.name.startswith("Balconies_") and "Stairs" not in o.name and wp.z > z_elev + 0.02:
                for gx, gy in WEST_BALCONY_TILES + EAST_BALCONY_TILES:
                    tx, ty = tile_xy(gx, gy, W, H)
                    if abs(wp.x - tx) < 0.52 and abs(wp.y - ty) < 0.52:
                        balc_rail_min_r = min(balc_rail_min_r, math.hypot(wp.x - tx, wp.y - ty))

    print(f"[QA CHECK] South rim max Z = {south_max_z:.3f} (contract <= 0.140)")
    print(f"[QA CHECK] Backdrop intrudes into playable board? {backdrop_intrusion} (contract False)")
    print(f"[QA CHECK] Blocking landmarks max tile half-extent = {block_max_off:.3f} (contract <= 0.485)")
    print(f"[QA CHECK] Hindering cover max height above floor = {hind_max_z - z_gnd:.3f} (contract <= 0.340)")
    print(f"[QA CHECK] Hindering cover min center radius = {hind_min_r:.3f} (contract >= 0.280), max tile half-extent = {hind_max_off:.3f}")
    print(f"[QA CHECK] Balcony rail/gallery min tile-center radius = {balc_rail_min_r:.3f} (contract >= 0.420)")

    assert south_max_z <= 0.140, f"South rim too tall! {south_max_z:.3f}"
    assert not backdrop_intrusion, "Backdrop wall/window intrudes into playable 14x10 board!"
    assert block_max_off <= 0.485, f"Blocking landmark spills outside tile! {block_max_off:.3f}"
    assert (hind_max_z - z_gnd) <= 0.340, f"Hindering cover too tall! {hind_max_z - z_gnd:.3f}"
    assert hind_min_r >= 0.280, f"Hindering cover encroaches on tile center! {hind_min_r:.3f}"
    assert hind_max_off <= 0.485, f"Hindering cover spills outside tile! {hind_max_off:.3f}"
    assert balc_rail_min_r >= 0.420, f"Balcony railing/gallery encroaches on walkable center! {balc_rail_min_r:.3f}"


# ---------------------------------------------------------------------------
# Main Build + Dual Export + GLB Optimize + 4-Panel Audit Render
# ---------------------------------------------------------------------------

def build_nexus_diorama():
    clear_scene()
    mats = build_materials()

    objs = []
    objs.extend(build_nexus_board(mats))
    objs.extend(build_sanctum_plinth_and_frame(mats))
    objs.extend(build_vishanti_window_and_library_walls(mats))
    objs.extend(build_elevated_balconies_and_daises(mats))
    objs.extend(build_blocking_landmarks(mats))
    objs.extend(build_hindering_cover(mats))

    verify_tactical_grid(objs)

    mt_counts = {}
    for o in objs:
        if o.type == 'MESH' and o.data.materials:
            for m in o.data.materials:
                mt = int(m.get("mobile_mat_type", 0))
                mt_counts[mt] = mt_counts.get(mt, 0) + 1
    print(f"[QA MAT_TYPES] {sorted(mt_counts.items())}")

    models_dir = r"D:\heroclix\public\models"
    mobile_dir = r"D:\heroclix\blender\mobile_meshes"
    audit_png = r"D:\heroclix\qa-artifacts\diorama_audit\nexus_audit.png"

    export_diorama_dual(
        "diorama_nexus",
        objs,
        models_dir,
        mobile_dir,
        mobile_keep_exact_prefixes=(
            "Floor_",
            "Frame_Plinth",
            "Frame_BlackMarble",
            "Backdrop_Glass_",
            "Backdrop_Vishanti",
            "Daises_",
        ),
        mobile_max_verts=15500,
    )

    glb_path = os.path.join(models_dir, "diorama_nexus.glb")
    p0, p1, b0, b1 = optimize_one(glb_path)
    print(
        f"[OPT DIORAMA] diorama_nexus.glb prims: {p0} -> {p1} | "
        f"size: {b0/1024:.1f}KB -> {b1/1024:.1f}KB ({b0/max(1,b1):.1f}x)"
    )

    sample_markers = [
        (5, 5, 0, "#3b82f6"),   # Central Vishanti Seal mahogany floor
        (2, 4, 1, "#f59e0b"),   # West Elevated Mahogany Library Sky-Balcony
        (11, 5, 1, "#ef4444"),  # East Elevated Mahogany Library Sky-Balcony
        (6, 4, 1, "#22c55e"),   # NW Stepped Veined-Marble Central Arcane Dais
    ]
    render_diorama_audit_sheet(glb_path, audit_png, W, H, sample_markers=sample_markers)


if __name__ == "__main__":
    build_nexus_diorama()
