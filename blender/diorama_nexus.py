"""
HERO-TABLETOP — Full-3D Sculpted Tabletop Diorama Board:
GRAND SANCTUM NEXUS (14x10) — Concept-Art-Faithful PBR + Baked AO Master Edition

Museum-grade Doctor Strange Sanctum Sanctorum multiverse diorama sculpted strictly
to the diorama_core.py 14x10 tactical square grid contract (TILE_SIZE=1.0, ELEV_H=0.45)
and piece-for-piece matched to the approved concept art:
  1. Ornate Carved Mahogany & Veined Black-Marble Collector Plinth Frame:
     - `shared_walnut_plinth` & `shared_mahogany_wood` base moldings + `shared_black_marble`
       veined obsidian-gold top coping + raised sculpted antique-brass scrollwork filigree
       frieze panels, central Seal medallion, and 4 embossed brass corner bolsters
       (South rim strictly low z <= 0.135m for unobstructed tabletop sightlines!).
     - Full recessed dark-mahogany arched library alcoves along North, North-West, North-East,
       and low South-East foreground wall packed with colorful antique leather spellbooks AND
       warm glowing 5-branch candlelit brass candelabras (#fbbf24, em=1.55)!
  2. North Showstopper Centerpiece — Monumental Seal of Vishanti Rose Window Bay:
     - Elevated dark-walnut & veined black-marble architectural sanctuary bay flanked by
       twin fluted veined black-marble Corinthian columns, stepped semicircular mahogany
       threshold dais, and twin glowing amethyst-lavender gothic arched lancet windows.
     - Monumental circular antique-gold arch pediment framing the sunlit warm-gold to
       royal-amethyst radial stained-glass Seal of Vishanti Rose Window (+24mm proud
       sculpted dark antique-brass Vishanti curved blades, zero Z-fighting!).
  3. Wall-Flush Twin Grand Carved Oak Library Balconies ((0..1, 3..5) & (12..13, 3..5)):
     - Seated 100% FLUSH against the West (bx=-7.0) and East (bx=+7.0) perimeter walls with
       ZERO floating gap!
     - Cantilevered warm honey-oak gallery decks (elev_z(1)=0.442) with coffered underside,
       turned oak colonnade columns & knee-brackets, carved oak balustrades with turned
       balusters & brass-finial newel posts hugging outer/inner edges (all 12 walkable balcony
       tiles r >= 0.44m clear!).
     - Backed flush on East by the iconic towering 3-bay arched carved mahogany bookshelf
       wall (packed with spellbooks, central mystic relic & recessed open-book reading lectern)
       and on West by the tall carved paneled mahogany gallery backing wall!
     - Signature 82-degree SWEEPING CURVED OAK STAIRCASES descending smoothly from the South
       end of both balconies (y=5 -> y=6, landing onto (1,6) West and (12,6) East while keeping
       both (1,6) and (12,6) 100% walkable!) with fanned wedge treads, brass nosings, helical
       stringers, sweeping curved handrails, and turned oak balusters!
  4. Twin Wide Classical Stepped Veined White-Marble Daises ((6,2),(7,2) & (6,7),(7,7)):
     - Monumental wide veined ivory-white marble platforms (shared_limestone_artdeco + AO)
       framing the 100% open & unobstructed central glowing golden mandala (5..8, 3..6)!
     - 4 crisp stepped wrap-around veined-marble risers cascading on West, East, and faces
       PLUS signature central protruding 4-step classical marble stair flights flanked by
       sculpted diagonal marble cheek-walls!
  5. 7 Hero Blocking Landmarks (strictly <= 0.480m half-extent):
     - 3 Blazing Golden Sling-Ring Fire Portals: (3,2), (9,1), (10,6)
     - 4 Glowing Faceted Violet Astral Crystal Spire Pedestals: (4,3), (4,7), (9,3), (9,6)
  6. 12 Rim-Clustered Hindering Cover Tiles (z <= 0.340m, center r >= 0.285m clear):
     - 2 Glowing Orbs on Crimson-Velvet Tables: (4,5) cyan-blue, (8,2) soft blue-violet
     - 4 Freestanding Dark-Mahogany Mini-Bookcases: (3,4), (3,6), (10,3), (10,5)
     - 3 Ornate Brass Armillary Spheres: (2,2), (5,8), (11,7)
     - 2 Banded Mahogany-and-Gold Relic Chests: (4,1), (10,7)
     - 1 Open Grimoire Reading Lectern: (8,1)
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
# Exact 14x10 Tactical Grid Contract (synced with src/game/map.ts & textures)
# ---------------------------------------------------------------------------
W = 14
H = 10

TEX_DIR = os.path.join(SCRIPT_DIR, "diorama_tex")

WEST_BALCONY_TILES = [(0, 3), (0, 4), (0, 5), (1, 3), (1, 4), (1, 5)]
EAST_BALCONY_TILES = [(12, 3), (12, 4), (12, 5), (13, 3), (13, 4), (13, 5)]
NORTH_DAIS_TILES = [(6, 2), (7, 2)]
SOUTH_DAIS_TILES = [(6, 7), (7, 7)]
DAIS_TILES = NORTH_DAIS_TILES + SOUTH_DAIS_TILES
ELEV_TILES = set(WEST_BALCONY_TILES + EAST_BALCONY_TILES + DAIS_TILES)

PORTAL_TILES = [(3, 2), (9, 1), (10, 6)]
CRYSTAL_TILES = [(4, 3), (4, 7), (9, 3), (9, 6)]
BLOCKING_TILES = set(PORTAL_TILES + CRYSTAL_TILES)

HINDERING_TILES = [
    (4, 5), (8, 2),                    # 2 Glowing Crystal Orbs on Crimson-Velvet Tables
    (3, 4), (3, 6), (10, 3), (10, 5),  # 4 Freestanding Dark-Mahogany Mini-Bookcases
    (2, 2), (5, 8), (11, 7),           # 3 Ornate Brass Armillary Spheres
    (4, 1), (10, 7),                   # 2 Banded Mahogany-and-Gold Relic Chests
    (8, 1),                            # 1 Open Grimoire Reading Lectern
]

assert len(ELEV_TILES) == 16
assert len(BLOCKING_TILES) == 7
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


def bm_append_extrude_x(bm, yz_pts, x0, x1):
    """Extrude a closed 2D (y, z) polygon linearly along X from x0..x1 (for sloped marble cheek walls!)."""
    tmp = bmesh.new()
    n = len(yz_pts)
    v0 = [tmp.verts.new(Vector((x0, py, pz))) for py, pz in yz_pts]
    v1 = [tmp.verts.new(Vector((x1, py, pz))) for py, pz in yz_pts]
    tmp.faces.new(list(reversed(v0)))
    tmp.faces.new(v1)
    for i in range(n):
        ni = (i + 1) % n
        tmp.faces.new((v0[i], v0[ni], v1[ni], v1[i]))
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

    # 1. Packed PBR Board Floor Surface (mahogany parquet, veined cream/black marble, golden mandala)
    mats["board"] = make_textured_pbr_mat(
        "Nexus_BoardPBR",
        albedo_path=os.path.join(TEX_DIR, "nexus_board_albedo.jpg"),
        normal_path=os.path.join(TEX_DIR, "nexus_board_normal.png"),
        rough_path=os.path.join(TEX_DIR, "nexus_board_rough.jpg"),
        emissive_path=os.path.join(TEX_DIR, "nexus_board_emissive.jpg"),
        metallic=0.04,
        roughness=0.46,
        normal_strength=0.95,
        emission_strength=1.24,
        mobile_mat_type=5,
        mobile_hex="#6e472c",
    )

    # 2. Shared Weathered 512px PBR Material Suites with Baked VCol AO!
    mats["mahogany"] = load_shared_pbr_mat(
        "Nexus_Mahogany",
        "shared_mahogany_wood",
        metallic=0.02,
        roughness=0.44,
        normal_strength=0.92,
        mobile_mat_type=7,
        mobile_hex="#5c361c",
        use_vcol_ao=True,
    )
    mats["walnut_plinth"] = load_shared_pbr_mat(
        "Nexus_WalnutPlinth",
        "shared_walnut_plinth",
        metallic=0.02,
        roughness=0.44,
        normal_strength=0.92,
        mobile_mat_type=7,
        mobile_hex="#3d2314",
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
        roughness=0.34,
        normal_strength=0.82,
        mobile_mat_type=7,
        mobile_hex="#e6dfd1",
        use_vcol_ao=True,
    )

    # Dark sealed mortar sub-slab
    mats["mortar"] = make_diorama_mat("Nexus_Mortar", "#21130b", roughness=0.88, mobile_mat_type=0)

    # 3. Hand-Painted Miniature VCol + AO Materials
    mats["gold_vcol"] = make_vcol_mat("Nexus_AntiqueGold", roughness=0.28, metallic=0.82, mobile_mat_type=1)
    mats["gold_bright_vcol"] = make_vcol_mat("Nexus_BrightGold", roughness=0.23, metallic=0.86, mobile_mat_type=1)
    mats["bronze_vcol"] = make_vcol_mat("Nexus_AgedBronze", roughness=0.36, metallic=0.72, mobile_mat_type=1)
    mats["velvet_vcol"] = make_vcol_mat("Nexus_CrimsonVelvet", roughness=0.82, metallic=0.0, mobile_mat_type=0)
    mats["parchment_vcol"] = make_vcol_mat("Nexus_Parchment", roughness=0.76, metallic=0.0, mobile_mat_type=0)
    mats["books_vcol"] = make_vcol_mat("Nexus_BooksLeather", roughness=0.68, metallic=0.04, mobile_mat_type=0)

    # 4. ACES-Filmic Calibrated Jewel Stained Glass (strictly emission 1.22..1.48!)
    mats["glass_gold_core"] = make_diorama_mat(
        "Nexus_GlassGoldCore", "#fde68a", roughness=0.18,
        emission_hex="#fbbf24", emission_strength=1.46, mobile_mat_type=3,
    )
    mats["glass_amber_mid"] = make_diorama_mat(
        "Nexus_GlassAmberMid", "#f59e0b", roughness=0.20,
        emission_hex="#f59e0b", emission_strength=1.34, mobile_mat_type=3,
    )
    mats["glass_amethyst"] = make_diorama_mat(
        "Nexus_GlassAmethyst", "#a78bfa", roughness=0.20,
        emission_hex="#8b5cf6", emission_strength=1.36, mobile_mat_type=3,
    )
    mats["glass_sapphire"] = make_diorama_mat(
        "Nexus_GlassSapphire", "#6366f1", roughness=0.20,
        emission_hex="#4f46e5", emission_strength=1.24, mobile_mat_type=3,
    )
    mats["glass_lancet_rose"] = make_diorama_mat(
        "Nexus_GlassLancetRose", "#c4b5fd", roughness=0.20,
        emission_hex="#a855f7", emission_strength=1.36, mobile_mat_type=3,
    )

    # 5. ACES-Filmic Calibrated Arcane Emissives (strictly 1.20..1.65, pure saturated hues!)
    mats["portal_core"] = make_diorama_mat(
        "Nexus_PortalCore", "#fbbf24", roughness=0.18,
        emission_hex="#fbbf24", emission_strength=1.65, mobile_mat_type=3,
    )
    mats["portal_spark"] = make_diorama_mat(
        "Nexus_PortalSpark", "#f97316", roughness=0.20,
        emission_hex="#f97316", emission_strength=1.50, mobile_mat_type=3,
    )
    mats["crystal_violet"] = make_diorama_mat(
        "Nexus_CrystalViolet", "#8b5cf6", roughness=0.16,
        emission_hex="#a855f7", emission_strength=1.52, mobile_mat_type=3,
    )
    mats["crystal_core"] = make_diorama_mat(
        "Nexus_CrystalCore", "#d8b4fe", roughness=0.14,
        emission_hex="#c084fc", emission_strength=1.58, mobile_mat_type=3,
    )
    mats["orb_cyan"] = make_diorama_mat(
        "Nexus_OrbCyan", "#22d3ee", roughness=0.15,
        emission_hex="#06b6d4", emission_strength=1.52, mobile_mat_type=3,
    )
    mats["orb_violet"] = make_diorama_mat(
        "Nexus_OrbViolet", "#818cf8", roughness=0.15,
        emission_hex="#8b5cf6", emission_strength=1.46, mobile_mat_type=3,
    )
    mats["candle_flame"] = make_diorama_mat(
        "Nexus_CandleFlame", "#fbbf24", roughness=0.18,
        emission_hex="#fbbf24", emission_strength=1.55, mobile_mat_type=3,
    )

    # 6. Sheer Translucent Shimmering Auras (mobile_mat_type=4, double-sided!)
    mats["portal_swirl"] = make_diorama_mat(
        "Nexus_PortalSwirl", "#f97316", roughness=0.16,
        emission_hex="#f59e0b", emission_strength=1.26, alpha=0.22, mobile_mat_type=4,
    )
    mats["portal_swirl"].use_backface_culling = False

    mats["crystal_aura"] = make_diorama_mat(
        "Nexus_CrystalAura", "#a855f7", roughness=0.16,
        emission_hex="#9333ea", emission_strength=1.24, alpha=0.22, mobile_mat_type=4,
    )
    mats["crystal_aura"].use_backface_culling = False

    return mats


# ---------------------------------------------------------------------------
# 1. Carved 14x10 Sanctum Board Surface (Synced to nexus_board_albedo.jpg!)
# ---------------------------------------------------------------------------

def build_nexus_board(mats):
    rng = random.Random(409)
    tile_specs = {}
    balc_set = set(WEST_BALCONY_TILES + EAST_BALCONY_TILES)
    dais_set = set(DAIS_TILES)

    for gy in range(H):
        for gx in range(W):
            is_balc = (gx, gy) in balc_set
            is_dais = (gx, gy) in dais_set
            is_wood_outer = (gx <= 1) or (gx >= W - 2) or (gy == 0) or (gy == H - 1)
            is_wood_center = (5 <= gx <= 8) and (3 <= gy <= 6)

            if is_dais:
                top_srgb = hex_vary("#ede6d8", delta=rng.uniform(-0.008, 0.008))
                side_srgb = hex_vary("#d4cab8", delta=rng.uniform(-0.008, 0.008))
                zt = elev_z(1)
                zb = -0.025
                bxy, bz, sh = 0.014, 0.010, 0.004
            elif is_balc:
                # Thin cantilevered 8.8cm oak gallery deck so real open colonnade shows underneath!
                top_srgb = hex_vary("#7d4c2a", delta=rng.uniform(-0.012, 0.012), warm_shift=0.012)
                side_srgb = hex_vary("#543018", delta=0.0)
                zt = elev_z(1)
                zb = elev_z(1) - 0.088
                bxy, bz, sh = 0.014, 0.010, 0.004
            elif is_wood_outer or is_wood_center:
                top_srgb = hex_vary("#6b4023", delta=rng.uniform(-0.012, 0.012), warm_shift=0.010)
                side_srgb = hex_vary("#452714", delta=0.0)
                zt = elev_z(0)
                zb = -0.06
                bxy, bz, sh = 0.020, 0.012, 0.005
            else:
                # Veined cream & black-gold marble checkerboard matching nexus_board_albedo.jpg!
                is_cream = ((gx + gy) % 2 == 1)
                base_hex = "#e0d7c5" if is_cream else "#1e222b"
                top_srgb = hex_vary(base_hex, delta=rng.uniform(-0.012, 0.012))
                side_srgb = hex_vary("#47301e", delta=0.0)
                zt = elev_z(0)
                zb = -0.06
                bxy, bz, sh = 0.020, 0.012, 0.005

            tile_specs[(gx, gy)] = {
                "z_top": zt,
                "z_bot": zb,
                "top_srgb": top_srgb,
                "side_srgb": side_srgb,
                "bevel_xy": bxy,
                "bevel_z": bz,
                "shrink": sh,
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

    # Continuous mahogany parquet sub-floor directly beneath BOTH cantilevered balconies (z = elev_z(0))
    bm_sub = bmesh.new()
    for sx in (-1.0, 1.0):
        bm_append_box(bm_sub, (sx * 6.00, 0.50, elev_z(0) - 0.014), (2.02, 3.02, 0.028))
    objs.append(bm_to_obj_pbr(
        bm_sub, "Floor_UnderBalconyParquet", mats["mahogany"],
        scale=1.35, ground_z=elev_z(0), ao_range=0.14, ao_dark=0.22, tint_srgb=(0.86, 0.76, 0.68),
    ))

    # Sealed dark mahogany sub-slab underneath seam grooves (top at -0.024: 16mm below floor!)
    bm_m = bmesh.new()
    bm_append_box(bm_m, (0.0, 0.0, -0.054), (W + 0.08, H + 0.08, 0.06))
    objs.append(bm_to_obj(bm_m, "Floor_MortarBack", mats["mortar"]))
    return objs


# ---------------------------------------------------------------------------
# 2. Ornate Carved Mahogany, Veined Black-Marble & Antique-Brass Collector Rim
# ---------------------------------------------------------------------------

def _append_scrollwork_frieze_x(bm_gold, bm_brz, x0, x1, y_face, z_c, normal_y=-1.0):
    """Sculpt an ornate raised antique-brass baroque scrollwork filigree panel along X."""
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
    """Sculpt an ornate raised antique-brass baroque scrollwork filigree panel along Y."""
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
      - Rich veined black-and-gold marble top coping framing the low South rim (z <= 0.125m!)
        and all 4 embossed antique-brass corner pedestal bolsters!
      - Raised baroque antique-brass scrollwork filigree bands on ALL 4 outer sides +
        embossed circular Vishanti center medallion on the front South frieze!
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

    # Stepped collector plinth tiers (`z = -0.380 .. -0.048`, safely below Floor_MortarBack!)
    bm_append_prism(bm_walnut, _plinth_poly(0.17), SLAB_BOT_Z, -0.304, bevel=0.014)
    bm_append_prism(bm_gold, _plinth_poly(0.122), -0.310, -0.268, bevel=0.008)
    bm_append_prism(bm_walnut, _plinth_poly(0.064), -0.276, -0.048, bevel=0.012)
    bm_append_prism(bm_gold, _plinth_poly(0.092), -0.104, -0.068, bevel=0.006)

    # Low beveled South front veined black-marble capped border rail (max z = 0.088m <= 0.140m!)
    south_yc = -(hh + rim_s * 0.50)
    bm_append_box(bm_mah, (0.0, south_yc, 0.004), (2.0 * ox - 0.14, rim_s - 0.04, 0.108))
    bm_append_box(bm_mblk, (0.0, south_yc, 0.066), (2.0 * ox - 0.54, rim_s - 0.10, 0.024))
    bm_append_box(bm_gold, (0.0, -(hh + 0.046), 0.066), (2.0 * hw + 0.10, 0.048, 0.048))
    bm_append_box(bm_gold, (0.0, -(oy_s - 0.036), 0.066), (2.0 * ox - 0.42, 0.048, 0.048))

    # Inner antique-brass border curb framing West, East, and North edges of playable board
    bm_append_box(bm_gold, (-(hw + 0.038), 0.0, 0.016), (0.040, H + 0.10, 0.058))
    bm_append_box(bm_gold, ( (hw + 0.038), 0.0, 0.016), (0.040, H + 0.10, 0.058))
    bm_append_box(bm_gold, (0.0,  (hh + 0.038), 0.016), (W + 0.10, 0.040, 0.058))

    # 4 Square Ornate Corner Pedestal Bolsters capped with prominent embossed antique-brass medallions!
    corner_specs = [
        (-(ox - 0.28), -(oy_s - 0.28), 0.082, True),
        ( (ox - 0.28), -(oy_s - 0.28), 0.082, True),
        (-(ox - 0.35),  (oy_n - 0.35), 1.560, False),
        ( (ox - 0.35),  (oy_n - 0.35), 1.560, False),
    ]
    for cx, cy, z_cap, is_south in corner_specs:
        bw = 0.66 if is_south else 0.74
        bm_append_box(bm_walnut, (cx, cy, (z_cap - 0.31) * 0.5), (bw, bw, z_cap + 0.31))
        bm_append_box(bm_gold, (cx, cy, z_cap - 0.028), (bw + 0.060, bw + 0.060, 0.036))
        bm_append_box(bm_mblk, (cx, cy, z_cap + 0.002), (bw - 0.02, bw - 0.02, 0.024))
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
        for x0, x1 in [(0.82, 3.68), (4.06, 7.06)]:
            _append_scrollwork_frieze_x(bm_gold, bm_brz, side_s * x0, side_s * x1, y_sf, z_fil, normal_y=-1.0)
        bm_append_box(bm_gold, (side_s * 3.87, y_sf - 0.012, z_fil), (0.14, 0.048, 0.194))
        y_nf = oy_n + 0.066
        _append_scrollwork_frieze_x(bm_gold, bm_brz, side_s * 2.95, side_s * 7.05, y_nf, z_fil, normal_y=1.0)

    _append_scrollwork_frieze_x(bm_gold, bm_brz, -2.42, 2.42, win_yn + 0.066, z_fil, normal_y=1.0)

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
        scale=1.35, ground_z=0.0, ao_range=0.18, ao_dark=0.22, top_lift=0.10, tint_srgb=(1.08, 1.06, 1.04),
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
# 3. North Showstopper Seal of Vishanti Rose Window Bay & Full Library Walls
# ---------------------------------------------------------------------------

def _append_vishanti_stained_glass_mosaic(glass_bms, cx, yc, cz, radius, thick):
    """
    Build the iconic radial jewel-glass Seal of Vishanti Rose Window disc:
      - Sunlit warm ivory-gold heart & upper-left glow transitioning gracefully through
        honey-amber into luminous pale lavender-amethyst and deep sapphire-violet lower-right!
    """
    r_rings = 5
    a_segs = 20
    y0 = yc - thick * 0.5
    y1 = yc + thick * 0.5

    def pick_bm(ux, uz, ri, ai):
        r = math.hypot(ux, uz)
        sun_bias = -0.32 * ux + 0.28 * uz
        rad_eff = r - sun_bias
        rad_eff += 0.036 if ((ri + ai) % 2 == 0) else -0.032
        if rad_eff < 0.42:
            return glass_bms["gold_core"]
        if rad_eff < 0.60:
            return glass_bms["amber_mid"]
        if rad_eff < 0.84:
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
    """Glowing violet gothic arched lancet stained glass (sapphire -> amethyst -> luminous lavender peak!)."""
    y0 = yc - thick * 0.5
    y1 = yc + thick * 0.5
    z1 = z_bot + (z_spring - z_bot) * 0.34
    z2 = z_bot + (z_spring - z_bot) * 0.68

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
    """Pack a crisp, colorful row of chunky antique leather-bound spellbooks."""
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
    """Sculpt a crisp ornate 5-branch antique-brass candelabra with tall glowing golden flames."""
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
    (`bx in [-2.68, +2.68], by >= +5.04`) + flanking violet gothic lancets +
    perimeter recessed arched dark-mahogany library alcoves packed with colorful
    leather-bound spellbooks and candlelit brass candelabras along North, NW, NE,
    and low SE walls (leaving the balcony zones `by in [-1.0, +2.0]` cleanly handed off
    to the flush balcony gallery walls, and keeping the SW outer rim strictly low!).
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
    win_r = 0.96

    # Graceful 2-step semicircular polished mahogany sanctuary threshold dais (strictly by >= 5.04!)
    apron_pts = []
    for i in range(15):
        a = math.pi * i / 14.0
        apron_pts.append((-1.52 * math.cos(a), 5.44 - 0.39 * math.sin(a)))
    apron_pts.extend([(1.52, 5.68), (-1.52, 5.68)])
    bm_append_prism(bm_walnut, apron_pts, -0.02, 0.088, bevel=0.008)
    apron_pts2 = []
    for i in range(15):
        a = math.pi * i / 14.0
        apron_pts2.append((-1.26 * math.cos(a), 5.48 - 0.28 * math.sin(a)))
    apron_pts2.extend([(1.26, 5.70), (-1.26, 5.70)])
    bm_append_prism(bm_mah_w, apron_pts2, 0.080, 0.162, bevel=0.008)
    apron_gold_pts = [Vector((-1.46 * math.cos(math.pi * i / 12.0), 5.44 - 0.36 * math.sin(math.pi * i / 12.0), 0.094)) for i in range(13)]
    bm_append_tube_path(bm_gold, apron_gold_pts, 0.014, segs=4)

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
        bm_append_box(bm_gold, (sx * 2.57, 5.27, 0.99), (0.088, 0.095, 1.92))
        bm_append_box(bm_gold, (sx * 2.57, 5.93, 0.99), (0.088, 0.088, 1.92))
        bm_append_box(bm_gold, (wx_wing, 5.60, 1.96), (1.54, 0.76, 0.058))
        bm_append_box(bm_mblk, (wx_wing, 5.60, 2.035), (1.46, 0.70, 0.090))
        bm_append_box(bm_gold, (wx_wing, 5.24, 2.070), (1.48, 0.038, 0.030))
        bm_append_box(bm_gold, (wx_wing, 5.96, 2.070), (1.48, 0.038, 0.030))

        # Twin Fluted Veined Black-Marble Sanctuary Columns flanking the Rose Window
        col_x = sx * 1.22
        col_y = 5.22
        bm_append_box(bm_gold, (col_x, col_y, 0.14), (0.32, 0.32, 0.14))
        bm_append_cyl(bm_gold, (col_x, col_y, 0.245), 0.152, 0.130, 0.08, segs=12)
        bm_append_fluted_column(bm_mblk, (col_x, col_y, 1.08), r_bot=0.128, r_top=0.114, depth=1.60, flutes=8, flute_depth=0.011)
        bm_append_cyl(bm_gold, (col_x, col_y, 1.88), 0.122, 0.166, 0.11, segs=12)
        bm_append_box(bm_gold, (col_x, col_y, 1.965), (0.33, 0.33, 0.072))

        # Flanking Glowing Violet Gothic Arched Lancet Stained-Glass Window
        _append_lancet_stained_glass_mosaic(
            glass_bms, wx_wing, 5.52, z_bot=0.50, z_spring=1.26, half_w=0.28, arch_h=0.35, thick=0.016,
        )
        bm_append_arched_frame_xz(bm_mah_w, wx_wing, 5.48, 0.48, 1.26, 0.285, 0.36, 0.068, 0.18, segs=8)
        bm_append_arched_frame_xz(bm_gold, wx_wing, 5.52, 0.48, 1.26, 0.275, 0.345, 0.038, 0.14, segs=8)
        bm_append_rect_ribbon_xz(bm_brz, [(wx_wing, 0.49), (wx_wing, 1.60)], 5.52, 0.011, 0.028)
        for hz in (0.76, 1.04, 1.30):
            bm_append_rect_ribbon_xz(bm_brz, [(wx_wing - 0.27, hz), (wx_wing + 0.27, hz)], 5.52, 0.010, 0.028)
        for z0_d, z1_d in ((0.52, 1.02), (0.78, 1.28), (1.02, 1.46)):
            bm_append_rect_ribbon_xz(bm_brz, [(wx_wing - 0.25, z0_d), (wx_wing + 0.25, z1_d)], 5.52, 0.008, 0.026)
            bm_append_rect_ribbon_xz(bm_brz, [(wx_wing + 0.25, z0_d), (wx_wing - 0.25, z1_d)], 5.52, 0.008, 0.026)

    # Grand Circular Ornate Antique-Gold Arch Pediment Surround crowning the Vishanti Rose Window
    rot_xz = rot_deg(pitch=90.0)
    bm_append_ring(bm_walnut, (0.0, wy, wz), major_r=1.16, minor_r=0.096, rot_mat3=rot_xz, major_segs=28, minor_segs=6, aspect_z=2.4)
    bm_append_ring(bm_gold, (0.0, wy, wz), major_r=1.10, minor_r=0.112, rot_mat3=rot_xz, major_segs=28, minor_segs=7, aspect_z=2.2)
    bm_append_ring(bm_brz, (0.0, wy, wz), major_r=0.985, minor_r=0.048, rot_mat3=rot_xz, major_segs=28, minor_segs=5, aspect_z=2.6)
    for i in range(13):
        a = math.radians(10.0 + i * (160.0 / 12.0))
        bx_b = 1.18 * math.cos(a)
        bz_b = wz + 1.18 * math.sin(a)
        rad_b = 0.042 if i == 6 else 0.030
        bm_append_sphere(bm_gold_b, (bx_b, wy - 0.145, bz_b), rad_b, u_segs=6, v_segs=4)
        bm_append_sphere(bm_gold_b, (bx_b, wy + 0.145, bz_b), rad_b, u_segs=6, v_segs=4)

    # Radial Luminous Jewel-Mosaic Stained-Glass Disc (`thick = 0.016`, centered at `by = wy = 5.48`)
    _append_vishanti_stained_glass_mosaic(glass_bms, 0.0, wy, wz, radius=win_r, thick=0.016)

    # UNMISTAKABLE SEAL OF THE VISHANTI DARK ANTIQUE-BRASS TRACERY (+24mm proud front & back!)
    mull_hy = 0.032
    R = win_r - 0.008

    for rr, hw_m in ((R, 0.025), (0.64 * R, 0.018), (0.16 * R, 0.018)):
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
                bm_append_rect_ribbon_xz(bm_brz, pts_arc, wy, 0.028, mull_hy + 0.006)
                bm_append_rect_ribbon_xz(bm_gold_b, pts_arc, wy - mull_hy - 0.008, 0.010, 0.007)
                bm_append_rect_ribbon_xz(bm_gold_b, pts_arc, wy + mull_hy + 0.008, 0.010, 0.007)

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
                bm_append_rect_ribbon_xz(bm_brz, pts_arc2, wy, 0.015, mull_hy)

    for k in range(4):
        ang = k * math.pi * 0.5
        pts_sp = [
            (0.16 * R * math.cos(ang), wz + 0.16 * R * math.sin(ang)),
            (R * math.cos(ang), wz + R * math.sin(ang)),
        ]
        bm_append_rect_ribbon_xz(bm_brz, pts_sp, wy, 0.014, mull_hy - 0.002)

    # =========================================================================
    # B. PERIMETER RECESSED ARCHED MAHOGANY LIBRARY ALCOVES (N, NW, NE, LOW SE)
    # =========================================================================
    wall_h = 1.46

    def add_north_bookcase_alcove(xc, bay_w, has_candelabra=False):
        y_back = 5.68
        y_front = 5.10
        y_mid = (y_back + y_front) * 0.5
        bm_append_box(bm_mah_dk, (xc, y_back, wall_h * 0.5), (bay_w + 0.04, 0.14, wall_h))
        bm_append_box(bm_mah, (xc, y_back + 0.084, wall_h * 0.50), (bay_w - 0.18, 0.024, wall_h - 0.32))
        bm_append_box(bm_gold, (xc, y_back + 0.100, wall_h * 0.50 + (wall_h - 0.32) * 0.48), (bay_w - 0.16, 0.016, 0.024))
        bm_append_box(bm_gold, (xc, y_back + 0.100, wall_h * 0.50 - (wall_h - 0.32) * 0.48), (bay_w - 0.16, 0.016, 0.024))

        bm_append_box(bm_mah, (xc - bay_w * 0.5, y_mid, wall_h * 0.5), (0.13, 0.58, wall_h))
        bm_append_box(bm_mah, (xc + bay_w * 0.5, y_mid, wall_h * 0.5), (0.13, 0.58, wall_h))
        bm_append_box(bm_gold, (xc - bay_w * 0.5, y_front - 0.008, 0.24), (0.15, 0.030, 0.030))
        bm_append_box(bm_gold, (xc - bay_w * 0.5, y_front - 0.008, wall_h - 0.14), (0.15, 0.030, 0.030))
        bm_append_box(bm_mah, (xc, y_mid + 0.02, 0.11), (bay_w, 0.52, 0.22))
        bm_append_box(bm_gold, (xc, y_front - 0.010, 0.22), (bay_w - 0.06, 0.026, 0.024))
        bm_append_arched_frame_xz(bm_mah_w, xc, y_front + 0.03, 0.22, 1.10, bay_w * 0.45, 0.24, 0.070, 0.09, segs=8)
        bm_append_box(bm_mah_dk, (xc, y_mid, wall_h - 0.07), (bay_w + 0.04, 0.58, 0.14))
        bm_append_box(bm_gold, (xc, y_front - 0.010, wall_h - 0.02), (bay_w + 0.04, 0.045, 0.036))

        if has_candelabra:
            bm_append_box(bm_mah_w, (xc, y_mid + 0.04, 0.34), (bay_w - 0.16, 0.42, 0.046))
            _add_candelabra(bm_gold_b, bm_parch, bm_flame, xc, y_mid - 0.02, 0.365, scale=1.22, yaw_deg=0.0)
            bm_append_box(bm_mah_w, (xc, y_mid + 0.04, 1.05), (bay_w - 0.14, 0.40, 0.038))
            _populate_book_row(book_bms, rng, xc - bay_w * 0.40, xc + bay_w * 0.40, y_mid + 0.06, 1.07, axis='X', depth=0.19, max_h=0.19, min_h=0.13)
        else:
            for sz in (0.24, 0.51, 0.78, 1.05):
                bm_append_box(bm_mah_w, (xc, y_mid + 0.04, sz), (bay_w - 0.14, 0.42, 0.036))
                _populate_book_row(book_bms, rng, xc - bay_w * 0.42, xc + bay_w * 0.42, y_mid + 0.05, sz + 0.018, axis='X', depth=0.20, max_h=0.21, min_h=0.15)

    for sx in (-1.0, 1.0):
        add_north_bookcase_alcove(sx * 3.30, 1.38, has_candelabra=False)
        add_north_bookcase_alcove(sx * 4.68, 1.24, has_candelabra=True)
        add_north_bookcase_alcove(sx * 6.02, 1.32, has_candelabra=False)
        bm_append_box(bm_mblk, (sx * 4.82, 5.42, wall_h + 0.045), (4.66, 0.68, 0.088))
        bm_append_box(bm_gold, (sx * 4.82, 5.08, wall_h + 0.084), (4.68, 0.042, 0.026))
        bm_append_box(bm_gold, (sx * 4.82, 5.76, wall_h + 0.084), (4.68, 0.042, 0.026))

        # NW & NE Corner Celestial Showcase Alcoves holding brass armillary spheres (strictly outside 14x10!)
        cor_x = sx * 7.25
        cor_y = 5.30
        bm_append_cyl(bm_mah_w, (cor_x, cor_y, 0.36), 0.24, 0.22, 0.72, segs=8)
        bm_append_cyl(bm_gold, (cor_x, cor_y, 0.73), 0.24, 0.24, 0.028, segs=8)
        bm_append_cyl(bm_gold, (cor_x, cor_y, 0.80), 0.08, 0.04, 0.12, segs=7)
        bm_append_ring(bm_gold_b, (cor_x, cor_y, 0.98), 0.145, 0.014, rot_deg(pitch=75.0, yaw=sx * 45.0), major_segs=14, minor_segs=4)
        bm_append_ring(bm_gold, (cor_x, cor_y, 0.98), 0.122, 0.012, rot_deg(pitch=25.0, roll=60.0), major_segs=14, minor_segs=4)
        bm_append_sphere(bm_brz, (cor_x, cor_y, 0.98), 0.055, u_segs=6, v_segs=5)

    def add_side_bookcase_alcove(side_x, yc, bay_len, h_wall, n_shelves=4, has_candelabra=False, arched=True):
        x_back = side_x * 7.64
        x_front = side_x * 7.06
        x_mid = (x_back + x_front) * 0.5
        inward = -side_x
        depth_w = abs(x_back - x_front)

        bm_append_box(bm_mah_dk, (x_back, yc, h_wall * 0.5), (0.14, bay_len + 0.04, h_wall))
        if h_wall >= 0.45:
            bm_append_box(bm_mah, (x_back + side_x * 0.084, yc, h_wall * 0.50), (0.024, bay_len - 0.22, h_wall - 0.24))
            bm_append_box(bm_gold, (x_back + side_x * 0.100, yc, h_wall - 0.12), (0.016, bay_len - 0.18, 0.024))
            bm_append_box(bm_gold, (x_back + side_x * 0.100, yc, 0.12), (0.016, bay_len - 0.18, 0.024))

        bm_append_box(bm_mah, (x_mid, yc - bay_len * 0.5, h_wall * 0.5), (depth_w, 0.13, h_wall))
        bm_append_box(bm_mah, (x_mid, yc + bay_len * 0.5, h_wall * 0.5), (depth_w, 0.13, h_wall))
        bm_append_box(bm_mah, (x_mid + side_x * 0.02, yc, 0.10), (depth_w - 0.04, bay_len, 0.20))
        bm_append_box(bm_gold, (x_front + inward * 0.008, yc, 0.20), (0.024, bay_len - 0.08, 0.022))

        if arched and h_wall >= 1.15:
            bm_append_arched_frame_yz(bm_mah_w, x_front + side_x * 0.03, yc, 0.20, h_wall - 0.34, bay_len * 0.44, 0.22, 0.068, 0.09, segs=7)

        bm_append_box(bm_mah_dk, (x_mid, yc, h_wall - 0.06), (depth_w, bay_len + 0.04, 0.12))
        bm_append_box(bm_mblk, (x_mid + side_x * 0.02, yc, h_wall + 0.044), (depth_w + 0.08, bay_len + 0.08, 0.086))
        bm_append_box(bm_gold, (x_front + inward * 0.010, yc, h_wall + 0.078), (0.042, bay_len + 0.08, 0.026))
        bm_append_box(bm_gold, (x_back + side_x * 0.062, yc, h_wall + 0.078), (0.042, bay_len + 0.08, 0.026))

        if has_candelabra:
            bm_append_box(bm_mah_w, (x_mid, yc, 0.34), (depth_w - 0.14, bay_len - 0.16, 0.044))
            _add_candelabra(bm_gold_b, bm_parch, bm_flame, x_mid + inward * 0.04, yc, 0.365, scale=1.15, yaw_deg=90.0 * side_x)
            if h_wall > 1.2:
                bm_append_box(bm_mah_w, (x_mid, yc, 1.04), (depth_w - 0.16, bay_len - 0.14, 0.036))
                _populate_book_row(book_bms, rng, yc - bay_len * 0.40, yc + bay_len * 0.40, x_mid + side_x * 0.04, 1.06, axis='Y', depth=0.18, max_h=0.19, min_h=0.13)
        else:
            z_span = h_wall - 0.34
            for si in range(n_shelves):
                sz = 0.21 + si * (z_span / max(1, n_shelves))
                bm_append_box(bm_mah_w, (x_mid, yc, sz), (depth_w - 0.14, bay_len - 0.14, 0.034))
                _populate_book_row(
                    book_bms, rng, yc - bay_len * 0.41, yc + bay_len * 0.41,
                    x_mid + side_x * 0.04, sz + 0.017, axis='Y', depth=0.18,
                    max_h=min(0.20, (z_span / max(1, n_shelves)) * 0.78),
                    min_h=min(0.14, (z_span / max(1, n_shelves)) * 0.56),
                )

    # WEST WALL (North of West balcony: `by in [+2.00, +5.00]`; South of West balcony: low black-marble rail matching concept art!)
    add_side_bookcase_alcove(-1.0, 3.55, 2.86, wall_h, n_shelves=4, has_candelabra=False, arched=True)
    # Low sleek veined black-marble & brass West foreground rail South of West balcony (`by in [-4.95, -1.04]`)
    bm_append_box(bm_mah_dk, (-7.38, -2.98, 0.008), (0.60, 3.92, 0.112))
    bm_append_box(bm_mblk, (-7.38, -2.98, 0.070), (0.56, 3.92, 0.028))
    bm_append_box(bm_gold, (-7.08, -2.98, 0.076), (0.044, 3.94, 0.044))
    bm_append_box(bm_gold, (-7.67, -2.98, 0.076), (0.044, 3.94, 0.044))

    # EAST WALL (North of East balcony: candlelit arched alcove; South of East balcony: low 2-shelf mahogany bookcase!)
    add_side_bookcase_alcove(1.0, 3.55, 2.86, wall_h, n_shelves=4, has_candelabra=True, arched=True)
    # Low 2-shelf recessed East foreground bookcase wall (`by in [-4.60, -1.04]`) — EXACT concept art detail!
    add_side_bookcase_alcove(1.0, -2.02, 1.88, 0.62, n_shelves=2, has_candelabra=False, arched=False)
    add_side_bookcase_alcove(1.0, -3.76, 1.56, 0.54, n_shelves=2, has_candelabra=False, arched=False)
    # Smooth SE transition coping down to SE corner bolster (`by in [-4.95, -4.55]`)
    bm_append_box(bm_mah_dk, (7.38, -4.75, 0.02), (0.58, 0.44, 0.14))
    bm_append_box(bm_mblk, (7.38, -4.75, 0.095), (0.60, 0.46, 0.036))
    bm_append_box(bm_gold, (7.09, -4.75, 0.110), (0.042, 0.46, 0.024))

    # Finalize textured PBR+AO architectural meshes
    objs.append(bm_to_obj_pbr(
        bm_walnut, "Backdrop_BayWalnut", mats["walnut_plinth"],
        scale=1.5, ground_z=0.0, ao_range=0.42, ao_dark=0.30, tint_srgb=(1.04, 0.98, 0.92),
    ))
    objs.append(bm_to_obj_pbr(
        bm_mah_dk, "Backdrop_WallMahoganyDark", mats["mahogany"],
        scale=1.45, ground_z=0.0, ao_range=0.40, ao_dark=0.34, tint_srgb=(0.78, 0.70, 0.64),
    ))
    objs.append(bm_to_obj_pbr(
        bm_mah, "Backdrop_WallMahogany", mats["mahogany"],
        scale=1.45, ground_z=0.0, ao_range=0.38, ao_dark=0.28, tint_srgb=(1.10, 1.02, 0.94),
    ))
    objs.append(bm_to_obj_pbr(
        bm_mah_w, "Backdrop_WallMahoganyWarm", mats["mahogany"],
        scale=1.35, ground_z=0.0, ao_range=0.32, ao_dark=0.22, top_lift=0.12, tint_srgb=(1.24, 1.14, 1.02),
    ))
    objs.append(bm_to_obj_pbr(
        bm_mblk, "Backdrop_BlackMarbleColumnsCoping", mats["marble_black"],
        scale=1.35, ground_z=0.0, ao_range=0.35, ao_dark=0.24, top_lift=0.10, tint_srgb=(1.08, 1.06, 1.04),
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
# 4. Wall-Flush Grand Oak Balconies + Sweeping Curved Stairs & Stepped Marble Daises
# ---------------------------------------------------------------------------

def build_elevated_balconies_and_daises(mats):
    """
    1. WALL-FLUSH TWIN GRAND CARVED OAK LIBRARY BALCONIES ((0..1, 3..5) & (12..13, 3..5)):
       - Seated 100% FLUSH against West (bx=-7.0) and East (bx=+7.0) walls — ZERO gap!
       - Open colonnade underneath supported by turned oak columns, arched knee-brackets,
         coffered ceiling beams & paneled rear wainscoting.
       - Carved oak balustrades with turned balusters, molded top handrails & brass-finial
         newel posts along inner (`bx=∓5.00`), North (`by=+1.99`), and partial South edges
         (strictly r >= 0.45m clear of ALL 12 walkable balcony tile centers!).
       - Flush towering gallery walls along outer rims (`bx <= -6.99` West, `bx >= +6.99` East):
           * East Balcony: iconic towering 3-bay arched carved mahogany bookcase wall
             rising to z=1.92m with colorful spellbooks, central glowing amethyst relic &
             recessed oak reading lectern with open parchment spellbook!
           * West Balcony: handsome tall carved paneled mahogany gallery backing wall
             (recessed wainscoting exterior matching concept art + shallow recessed bookshelves
             facing inward!).
       - SIGNATURE 82-DEGREE SWEEPING CURVED OAK STAIRCASES descending from South end
         (`by=-1.00`) smoothly down & inward toward `(1,6)` West & `(12,6)` East (keeping
         both `(1,6)` and `(12,6)` 100% walkable!) with fanned wedge treads, curved brass
         step nosings, sculpted curved stringers, sweeping curved handrails & turned balusters!
    2. TWIN WIDE CLASSICAL STEPPED VEINED WHITE-MARBLE DAISES ((6,2),(7,2) & (6,7),(7,7)):
       - North Dais (`bx in [-1, +1], by in [+2, +3]`) & South Dais (`bx in [-1, +1], by in [-3, -2]`)
         framing the 100% open & unobstructed central golden mandala!
       - 4 crisp stepped wrap-around veined white-marble risers cascading on West, East,
         and faces PLUS signature central protruding 4-step classical stair flights flanked
         by low sculpted diagonal white-marble cheek-walls!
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
    bm_dais = bmesh.new()
    bm_parch = bmesh.new()
    bm_crim = bmesh.new()
    bm_relic_vio = bmesh.new()

    book_palette = [
        ("crimson",  "#8f1f26"),
        ("forest",   "#1d543a"),
        ("navy",     "#1e3a63"),
        ("ochre",    "#b87d28"),
        ("burgundy", "#5c1a2e"),
    ]
    book_bms = [bmesh.new() for _ in book_palette]

    def add_balustrade_run(p0, p1, z_deck, rail_h=0.27, n_spindles=6):
        v0, v1 = Vector((p0[0], p0[1], z_deck)), Vector((p1[0], p1[1], z_deck))
        d = v1 - v0
        ln = d.length
        if ln < 0.05:
            return
        mid = (v0 + v1) * 0.5
        ang = math.atan2(d.y, d.x)
        rm = rot_deg(yaw=math.degrees(ang))
        # Bottom shoe rail + molded warm-oak top handrail
        bm_append_box(bm_mah_dk, mid + Vector((0, 0, 0.022)), (ln, 0.044, 0.036), rm)
        bm_append_box(bm_mah_w, mid + Vector((0, 0, rail_h)), (ln + 0.02, 0.056, 0.044), rm)
        for i in range(1, n_spindles + 1):
            t = i / float(n_spindles + 1)
            sp = v0.lerp(v1, t)
            # Turned baluster profile (base block + tapered shaft + upper collar)
            bm_append_cyl(bm_mah_w, sp + Vector((0, 0, rail_h * 0.50)), 0.016, 0.012, rail_h - 0.03, segs=6)
            bm_append_sphere(bm_mah_w, sp + Vector((0, 0, rail_h * 0.36)), 0.020, u_segs=5, v_segs=4, scale=(1.0, 1.0, 1.35))

    def add_newel_post(px, py, z_deck, h=0.295):
        bm_append_box(bm_walnut, (px, py, z_deck + h * 0.5), (0.072, 0.072, h))
        bm_append_box(bm_mah_w, (px, py, z_deck + h + 0.014), (0.088, 0.088, 0.026))
        bm_append_sphere(bm_gold_b, (px, py, z_deck + h + 0.044), 0.026, u_segs=6, v_segs=4)

    def add_curved_oak_staircase(px_c, py_c, r_in, r_out, ang0_deg, ang1_deg, z_top, z_bot):
        """
        Sculpt a signature 82-degree sweeping curved Sanctum oak staircase with:
          - 8 fanned wedge oak steps descending seamlessly from balcony deck down to floor
          - Curved antique-brass tread nosing bars along every step edge
          - Sweeping curved helical inner & outer walnut stringer beams
          - Continuous sculpted curved oak handrails joining cleanly to balcony rails
          - Turned oak balusters + brass-finial bottom newel posts!
        """
        n_steps = 8
        a0 = math.radians(ang0_deg)
        a1 = math.radians(ang1_deg)
        dz = (z_top - z_bot) / (n_steps + 0.25)

        for i in range(n_steps):
            t0 = i / float(n_steps)
            t1 = (i + 1) / float(n_steps)
            ta_ov = a0 + (a1 - a0) * max(0.0, t0 - 0.022)
            tb = a0 + (a1 - a0) * t1
            z_cur_top = z_top - 0.012 - i * dz
            z_cur_top = max(z_bot + 0.046, min(z_top - 0.012, z_cur_top))
            p_in_a = (px_c + r_in * math.cos(ta_ov), py_c + r_in * math.sin(ta_ov))
            p_out_a = (px_c + r_out * math.cos(ta_ov), py_c + r_out * math.sin(ta_ov))
            p_out_b = (px_c + r_out * math.cos(tb), py_c + r_out * math.sin(tb))
            p_in_b = (px_c + r_in * math.cos(tb), py_c + r_in * math.sin(tb))
            poly = [p_in_a, p_out_a, p_out_b, p_in_b] if (a1 > a0) else [p_in_b, p_out_b, p_out_a, p_in_a]
            bm_append_prism(bm_mah_w, poly, z_bot - 0.016, z_cur_top)

            # Antique-brass tread nosing along the front lip of each fanned step
            p_nose_in = Vector((px_c + (r_in + 0.025) * math.cos(tb), py_c + (r_in + 0.025) * math.sin(tb), z_cur_top - 0.002))
            p_nose_out = Vector((px_c + (r_out - 0.025) * math.cos(tb), py_c + (r_out - 0.025) * math.sin(tb), z_cur_top - 0.002))
            bm_append_tube_path(bm_gold, [p_nose_in, p_nose_out], 0.009, segs=4)

        # Bottom flared landing step tread
        ta_f = a1
        tb_f = a1 + (0.08 if a1 > a0 else -0.08)
        r_out_f = r_out + 0.044
        p_f = [
            (px_c + r_in * math.cos(ta_f), py_c + r_in * math.sin(ta_f)),
            (px_c + r_out_f * math.cos(ta_f), py_c + r_out_f * math.sin(ta_f)),
            (px_c + r_out_f * math.cos(tb_f), py_c + r_out_f * math.sin(tb_f)),
            (px_c + r_in * math.cos(tb_f), py_c + r_in * math.sin(tb_f)),
        ]
        if a1 < a0:
            p_f.reverse()
        bm_append_prism(bm_mah_w, p_f, z_bot - 0.014, z_bot + 0.036)

        # Sweeping Helical Stringers, Carved Curved Handrails & Turned Oak Balusters
        rail_h = 0.270
        n_curve = 10
        for r_rail, is_outer in ((r_out + 0.024, True), (r_in + 0.008, False)):
            stringer_pts = []
            handrail_pts = []
            for k in range(n_curve):
                t = k / float(n_curve - 1)
                ang = a0 + (a1 - a0) * t
                r_cur = r_rail + (0.026 * (t ** 3) if is_outer else 0.0)
                z_base_k = z_top - (z_top - z_bot) * t
                stringer_pts.append(Vector((px_c + r_cur * math.cos(ang), py_c + r_cur * math.sin(ang), max(z_bot + 0.030, z_base_k + 0.014))))
                handrail_pts.append(Vector((px_c + r_cur * math.cos(ang), py_c + r_cur * math.sin(ang), z_base_k + rail_h)))
            bm_append_tube_path(bm_walnut, stringer_pts, 0.032 if is_outer else 0.024, segs=4)
            bm_append_tube_path(bm_mah_w, handrail_pts, 0.026 if is_outer else 0.020, segs=5)

            n_bal = 9 if is_outer else 5
            for bi in range(1, n_bal):
                t = bi / float(n_bal)
                ang = a0 + (a1 - a0) * t
                r_cur = r_rail + (0.026 * (t ** 3) if is_outer else 0.0)
                bx_s = px_c + r_cur * math.cos(ang)
                by_s = py_c + r_cur * math.sin(ang)
                z_base_k = z_top - (z_top - z_bot) * t
                bm_append_cyl(bm_mah_w, (bx_s, by_s, z_base_k + rail_h * 0.50), 0.014, 0.011, rail_h - 0.015, segs=5)

            # Bottom newel post at landing
            p_end = handrail_pts[-1]
            add_newel_post(p_end.x, p_end.y, z_bot, h=rail_h + 0.015)

    def add_east_towering_gallery_bookcase(y0, y1):
        """
        ICONIC EAST BALCONY TOWERING 3-BAY ARCHED CARVED MAHOGANY BOOKSHELF WALL:
        Flush at `x = +6.99 .. +7.66` (`r >= 0.49m` from `(13,3..5)` centers!), rising
        majestically to z = 1.92m above ground with 3 arched book alcoves, central glowing
        mystic amethyst relic, overhanging crown cornice, and recessed open-book reading lectern!
        """
        x_in = 6.995
        x_out = 7.660
        x_mid = (x_in + x_out) * 0.5
        depth = x_out - x_in  # 0.665m full architectural library wall!
        y_mid = (y0 + y1) * 0.5
        cab_len = abs(y1 - y0) + 0.08  # 3.08m sealing seamlessly to North & South East walls!
        z_top = 1.90

        # Solid lower support wall & dark recessed wainscoting beneath balcony deck (z = 0..z_elev)
        bm_append_box(bm_walnut, (x_mid, y_mid, z_elev * 0.5), (depth, cab_len, z_elev))
        # Solid rear mahogany backing wall (z = z_elev .. z_top)
        bm_append_box(bm_mah_dk, (x_out - 0.075, y_mid, (z_elev + z_top) * 0.5), (0.15, cab_len, z_top - z_elev))
        # Exterior framed mahogany wainscoting panels on East outside face
        for bay_i in range(3):
            by_c = y0 + 0.50 + bay_i * 1.00
            bm_append_box(bm_mah, (x_out + 0.014, by_c, z_top * 0.50), (0.024, 0.80, z_top - 0.28))
            bm_append_box(bm_gold, (x_out + 0.028, by_c, z_top - 0.14), (0.014, 0.82, 0.020))
            bm_append_box(bm_gold, (x_out + 0.028, by_c, 0.16), (0.014, 0.82, 0.020))

        # 4 Heavy Carved Pilaster Dividers creating 3 grand arched bookshelf bays
        for py in (y0 - 0.02, y0 + 1.00, y0 + 2.00, y1 + 0.02):
            bm_append_box(bm_mah, (x_mid, py, (z_elev + z_top) * 0.5), (depth, 0.115, z_top - z_elev))
            bm_append_box(bm_gold, (x_in - 0.008, py, z_top - 0.14), (0.024, 0.128, 0.028))
            bm_append_box(bm_gold, (x_in - 0.008, py, z_elev + 0.16), (0.024, 0.128, 0.024))

        # Sculpted Recessed Arched Surround on each of the 3 bays
        for bay_i in range(3):
            by_c = y0 + 0.50 + bay_i * 1.00
            bm_append_arched_frame_yz(bm_mah_w, x_in + 0.05, by_c, z_elev + 0.08, z_top - 0.36, 0.42, 0.22, 0.068, 0.11, segs=7)

        # Base dado + Thick Overhanging Stepped Mahogany Crown Cornice + Brass Cornice Fillet!
        bm_append_box(bm_mah_dk, (x_mid, y_mid, z_elev + 0.055), (depth, cab_len, 0.110))
        bm_append_box(bm_walnut, (x_mid + 0.010, y_mid, z_top - 0.055), (depth + 0.04, cab_len + 0.06, 0.110))
        bm_append_box(bm_mah_w, (x_mid + 0.015, y_mid, z_top + 0.032), (depth + 0.06, cab_len + 0.12, 0.072))
        bm_append_box(bm_gold, (x_in - 0.012, y_mid, z_top - 0.068), (0.022, cab_len + 0.08, 0.022))

        # 4 Tiers of Shelves packed with colorful leather spellbooks + Center Mystic Amethyst Relic!
        for bay_i in range(3):
            by_c = y0 + 0.50 + bay_i * 1.00
            for si, sz in enumerate((z_elev + 0.12, z_elev + 0.42, z_elev + 0.72, z_elev + 1.02)):
                bm_append_box(bm_mah_w, (x_mid + 0.04, by_c, sz), (depth - 0.18, 0.88, 0.032))
                if bay_i == 1 and si == 1:
                    # Iconic glowing mystic amethyst crystal medallion inside center arched bay!
                    bm_append_box(bm_gold, (x_mid + 0.02, by_c, sz + 0.155), (0.04, 0.24, 0.24))
                    bm_append_cyl(bm_relic_vio, (x_mid - 0.02, by_c, sz + 0.155), 0.075, 0.018, 0.21, None, segs=6)
                elif bay_i == 1 and si == 0:
                    # Leave lower center bay clean for the recessed open-book oak reading lectern!
                    pass
                else:
                    _populate_book_row(
                        book_bms, rng, by_c - 0.40, by_c + 0.40,
                        x_mid + 0.02, sz + 0.016, axis='Y',
                        depth=0.20, max_h=0.22, min_h=0.145, min_w=0.074, max_w=0.122,
                    )

        # Signature Carved Oak Reading Lectern with Open White-Paged Spellbook tucked cleanly at center bay!
        # Center at `x = +7.09, y = +0.50` -> inner edge at `x = +6.98` (`r = 0.48m` from `(13,4)` center `(+6.5,+0.5)`!)
        lx, ly = 7.09, 0.50
        bm_append_box(bm_walnut, (lx, ly, z_elev + 0.028), (0.20, 0.24, 0.056))
        bm_append_box(bm_mah_w, (lx, ly, z_elev + 0.18), (0.10, 0.14, 0.28))
        rm_lect = rot_deg(roll=-24.0)
        bm_append_box(bm_mah_w, (lx - 0.02, ly, z_elev + 0.34), (0.20, 0.30, 0.026), rm_lect)
        bm_append_box(bm_crim, (lx - 0.028, ly, z_elev + 0.356), (0.16, 0.25, 0.014), rm_lect)
        bm_append_box(bm_parch, (lx - 0.036, ly - 0.055, z_elev + 0.372), (0.135, 0.105, 0.020), rm_lect @ rot_deg(pitch=10.0))
        bm_append_box(bm_parch, (lx - 0.036, ly + 0.055, z_elev + 0.372), (0.135, 0.105, 0.020), rm_lect @ rot_deg(pitch=-10.0))

    def add_west_paneled_gallery_wall(y0, y1):
        """
        CONCEPT-MATCHED WEST BALCONY TALL CARVED PANELED MAHOGANY BACKING WALL:
        Flush at `x = -6.995 .. -7.56` (`r >= 0.49m` from `(0,3..5)` centers!), rising to z=1.42m.
        Outer West face features the exact crisp beveled mahogany wainscoting & cornice seen in
        the concept art; inner East face features 3 recessed arched mahogany shelf bays with books!
        """
        x_in = -6.995
        x_out = -7.560
        x_mid = (x_in + x_out) * 0.5
        depth = abs(x_out - x_in)  # 0.565m
        y_mid = (y0 + y1) * 0.5
        cab_len = abs(y1 - y0) + 0.08
        z_top = 1.42

        # Solid lower base wall (z = 0..z_elev)
        bm_append_box(bm_walnut, (x_mid, y_mid, z_elev * 0.5), (depth, cab_len, z_elev))
        # Tall main paneled mahogany backing cabinet (z = z_elev .. z_top)
        bm_append_box(bm_mah_dk, (x_out + 0.12, y_mid, (z_elev + z_top) * 0.5), (0.24, cab_len, z_top - z_elev))
        # Clean stepped mahogany crown cornice along top (matching concept art's crisp West cabinet top!)
        bm_append_box(bm_walnut, (x_mid, y_mid, z_top - 0.045), (depth + 0.04, cab_len + 0.05, 0.090))
        bm_append_box(bm_mah_w, (x_mid, y_mid, z_top + 0.025), (depth + 0.08, cab_len + 0.09, 0.054))
        bm_append_box(bm_gold, (x_out - 0.026, y_mid, z_top - 0.052), (0.018, cab_len + 0.05, 0.020))

        # Outer West wainscoting relief panels (seen directly in the Hero 3/4 view!)
        for bay_i in range(3):
            by_c = y0 + 0.50 + bay_i * 1.00
            bm_append_box(bm_mah, (x_out - 0.016, by_c, (0.14 + z_top - 0.14) * 0.5), (0.026, 0.80, z_top - 0.30))
            bm_append_box(bm_mah_w, (x_out - 0.026, by_c, (0.20 + z_top - 0.20) * 0.5), (0.014, 0.68, z_top - 0.44))
            bm_append_box(bm_gold, (x_out - 0.032, by_c, z_top - 0.16), (0.012, 0.80, 0.018))
            bm_append_box(bm_gold, (x_out - 0.032, by_c, 0.16), (0.012, 0.80, 0.018))

        # Inner East recessed arched bookshelves facing onto the West balcony (visible in opposite view!)
        for py in (y0 - 0.02, y0 + 1.00, y0 + 2.00, y1 + 0.02):
            bm_append_box(bm_mah, (x_mid, py, (z_elev + z_top) * 0.5), (depth, 0.105, z_top - z_elev))
        bm_append_box(bm_mah_dk, (x_mid, y_mid, z_elev + 0.048), (depth, cab_len, 0.096))
        for bay_i in range(3):
            by_c = y0 + 0.50 + bay_i * 1.00
            bm_append_arched_frame_yz(bm_mah_w, x_in - 0.04, by_c, z_elev + 0.08, z_top - 0.28, 0.42, 0.18, 0.060, 0.09, segs=7)
            for sz in (z_elev + 0.11, z_elev + 0.39, z_elev + 0.67):
                bm_append_box(bm_mah_w, (x_mid - 0.02, by_c, sz), (depth - 0.22, 0.88, 0.028))
                _populate_book_row(
                    book_bms, rng, by_c - 0.39, by_c + 0.39,
                    x_mid + 0.04, sz + 0.014, axis='Y',
                    depth=0.16, max_h=0.20, min_h=0.135, min_w=0.074, max_w=0.118,
                )

    # =========================================================================
    # A. BUILD BOTH WALL-FLUSH GRAND OAK BALCONIES + SWEEPING CURVED STAIRS
    # =========================================================================
    # West Balcony: (0..1, 3..5) -> bx in [-7.0, -5.0], by in [-1.0, +2.0]
    #   Staircase descends from South-West corner (`bx in [-6.86, -6.08], by=-1.00`), curving
    #   82 degrees South & Eastward toward `(1,6)` (`bx=-5.5, by=-1.5` stays 100% open!)
    # East Balcony: (12..13, 3..5) -> bx in [+5.0, +7.0], by in [-1.0, +2.0]
    #   Staircase descends from South-East corner (`bx in [+6.08, +6.86], by=-1.00`), curving
    #   82 degrees South & Westward toward `(12,6)` (`bx=+5.5, by=-1.5` stays 100% open!)
    balc_defs = [
        ("West", -6.00, -1.00, 2.00,  1.0, -5.84, -1.00, 180.0, 262.0),
        ("East",  6.00, -1.00, 2.00, -1.0,  5.84, -1.00,   0.0, -82.0),
    ]
    for tag, bcx, y0, y1, inner_sx, piv_x, piv_y, ang0, ang1 in balc_defs:
        outer_sx = -inner_sx
        y_mid = (y0 + y1) * 0.5
        x_inner_edge = bcx + inner_sx * 1.00  # -5.00 on West, +5.00 on East
        x_outer_edge = bcx + outer_sx * 1.00  # -7.00 on West, +7.00 on East

        # 1. Coffered Oak Underside Soffit + Carved Deck Fascia Beams + Antique-Brass Waist Molding!
        bm_append_box(bm_walnut, (bcx, y_mid, z_elev - 0.088), (2.00, 3.00, 0.022))
        # Cross soffit ribs
        for ry in (y0 + 0.06, y0 + 1.00, y0 + 2.00, y1 - 0.06):
            bm_append_box(bm_mah_dk, (bcx, ry, z_elev - 0.112), (1.96, 0.080, 0.044))
        # Exposed inner, North, and South fascia beams
        bm_append_box(bm_walnut, (x_inner_edge - inner_sx * 0.012, y_mid, z_elev - 0.056), (0.064, 3.04, 0.098))
        bm_append_box(bm_walnut, (bcx, y1 + 0.012, z_elev - 0.056), (2.02, 0.064, 0.098))
        bm_append_box(bm_walnut, (bcx, y0 - 0.012, z_elev - 0.056), (2.02, 0.064, 0.098))
        bm_append_box(bm_gold, (x_inner_edge + inner_sx * 0.022, y_mid, z_elev - 0.056), (0.016, 3.06, 0.022))
        bm_append_box(bm_gold, (bcx, y1 + 0.046, z_elev - 0.056), (2.04, 0.016, 0.022))
        bm_append_box(bm_gold, (bcx, y0 - 0.046, z_elev - 0.056), (2.04, 0.016, 0.022))

        # 2. Turned Carved Oak Support Colonnade & Arched Knee-Brackets underneath Balcony Deck!
        col_x_in = x_inner_edge - inner_sx * 0.10
        col_x_mid = bcx
        for sy_col in (y0 + 0.08, y0 + 1.00, y0 + 2.00, y1 - 0.08):
            for px_c in (col_x_in, col_x_mid):
                bm_append_box(bm_walnut, (px_c, sy_col, z_gnd + 0.046), (0.125, 0.125, 0.092))
                bm_append_cyl(bm_mah_w, (px_c, sy_col, (z_gnd + z_elev) * 0.5 - 0.02), 0.048, 0.040, z_elev - z_gnd - 0.16, segs=8)
                bm_append_box(bm_gold, (px_c, sy_col, z_elev - 0.118), (0.128, 0.128, 0.028))
                bm_append_box(bm_walnut, (px_c, sy_col, z_elev - 0.095), (0.145, 0.145, 0.026))
        # Subtle carved under-balcony paneled arch spandrels between inner colonnade posts!
        for bay_y in (y0 + 0.54, y0 + 1.50, y0 + 2.46):
            bm_append_arched_frame_yz(bm_mah_dk, col_x_in, bay_y, z_gnd + 0.24, z_elev - 0.18, 0.39, 0.08, 0.048, 0.068, segs=6)

        # 3. Inner Balcony Edge Balustrade (`bx = ∓4.99` -> r = 0.49m clear of all walkable tile centers!)
        x_rail = x_inner_edge + inner_sx * 0.005
        for seg_y in (y0, y0 + 1.0, y0 + 2.0):
            add_balustrade_run((x_rail, seg_y + 0.04), (x_rail, seg_y + 0.96), z_elev, rail_h=0.270, n_spindles=5)
        for np_y in (y0 + 0.02, y0 + 1.00, y0 + 2.00, y1 - 0.02):
            add_newel_post(x_rail, np_y, z_elev, h=0.295)

        # 4. North Closed-End Balustrade (`by = +1.99` -> r = 0.47m clear of `(0,3),(1,3)` & `(12,3),(13,3)`!)
        x_out_rail = x_outer_edge - outer_sx * 0.04
        add_balustrade_run((x_out_rail, y1 - 0.015), (x_rail, y1 - 0.015), z_elev, rail_h=0.270, n_spindles=9)
        add_newel_post(bcx, y1 - 0.015, z_elev, h=0.295)
        add_newel_post(x_out_rail, y1 - 0.015, z_elev, h=0.295)

        # 5. Partial South-End Balustrade from Inner Corner to Staircase Top Opening!
        x_stair_inner = piv_x + outer_sx * 0.248  # -6.088 on West, +6.088 on East
        add_balustrade_run((x_rail, y0 + 0.015), (x_stair_inner, y0 + 0.015), z_elev, rail_h=0.270, n_spindles=5)
        add_newel_post(x_stair_inner, y0 + 0.015, z_elev, h=0.295)
        # Top outer newel post anchoring outer curved stair handrail flush to balcony deck!
        x_stair_outer = piv_x + outer_sx * 1.044  # -6.884 on West, +6.884 on East
        add_newel_post(x_stair_outer, y0 + 0.015, z_elev, h=0.295)

        # 6. Sweeping 82-Degree Curved Oak Staircase descending South & Inward!
        add_curved_oak_staircase(
            piv_x, piv_y, r_in=0.24, r_out=1.02,
            ang0_deg=ang0, ang1_deg=ang1, z_top=z_elev, z_bot=z_gnd,
        )

    # Flush Gallery Backing Walls (`bx <= -6.995` West, `bx >= +6.995` East)
    add_west_paneled_gallery_wall(-1.00, 2.00)
    add_east_towering_gallery_bookcase(-1.00, 2.00)

    # =========================================================================
    # B. TWIN WIDE STEPPED VEINED WHITE-MARBLE DAISES ((6,2),(7,2) & (6,7),(7,7))
    # =========================================================================
    # Exact concept silhouette:
    #   - Wide 2.00m x 1.00m veined ivory-white marble top platform (elev_z(1) = 0.442)
    #   - 4 crisp graduated wrap-around marble step tiers cascading outward on West, East,
    #     and front/back sides (West/East total flare 0.34m -> base width 2.68m!)
    #   - Signature central protruding 4-step classical white-marble stair flight (width 0.80m)
    #     flanked by twin sculpted diagonal white-marble cheek-walls descending South (-Y)!
    #   - Pure classical veined white marble with crisp beveled treads & shadow joints!
    dais_centers = [
        ("North", 0.0,  2.50),  # (6,2)+(7,2): stair apron points South (-Y) kissing golden mandala!
        ("South", 0.0, -2.50),  # (6,7)+(7,7): stair apron points South (-Y) toward front rim!
    ]
    for tag, dcx, dcy in dais_centers:
        h_tot = z_elev - z_gnd
        n_tiers = 4
        # Upper platform plinth core & crisp classical cornice lip directly beneath top walkable slab
        bm_append_box(bm_dais, (dcx, dcy, z_gnd + (h_tot - 0.008) * 0.5), (2.016, 1.016, h_tot - 0.008))
        # Subtle classical top cornice rim (pure veined marble, sitting 6mm below walkable z_elev!)
        bm_append_box(bm_dais, (dcx, dcy, z_elev - 0.024), (2.056, 1.056, 0.036), bevel=0.006)
        # Subtle recessed decorative carved stone molding band on the upper perimeter
        bm_append_box(bm_dais, (dcx, dcy, z_elev - 0.056), (2.028, 1.028, 0.026))

        # 4 Wide Crisp Graduated Wrap-Around White-Marble Step Risers!
        # Step i=0 is lowest/widest (protrudes +0.34m on W/E, +0.20m on S, +0.18m on N)
        # Step i=3 is highest (protrudes +0.085m on W/E, +0.050m on S, +0.045m on N)
        step_h = h_tot / float(n_tiers)
        for i in range(n_tiers):
            k_out = (n_tiers - i) / float(n_tiers)  # 1.00, 0.75, 0.50, 0.25
            z_step_top = z_gnd + (i + 1) * step_h
            if i == n_tiers - 1:
                z_step_top = z_elev - 0.042
            z_step_bot = z_gnd - 0.016
            sx_tier = 2.00 + 2.0 * (0.34 * k_out)
            y_south_ext = 0.50 + 0.20 * k_out
            y_north_ext = 0.50 + 0.18 * k_out
            sy_tier = y_south_ext + y_north_ext
            yc_tier = dcy + 0.5 * (y_north_ext - y_south_ext)
            bm_append_box(
                bm_dais,
                (dcx, yc_tier, 0.5 * (z_step_bot + z_step_top)),
                (sx_tier, sy_tier, z_step_top - z_step_bot),
                bevel=0.006,
            )

        # Signature Central Protruding 4-Step Classical Marble Stair Flight descending South (-Y)!
        stair_w = 0.68
        run_s = 0.34
        step_d = run_s / float(n_tiers)
        for i in range(n_tiers):
            # i=0 lowest outermost step, i=3 highest flush under top cornice
            y_far = dcy - (0.50 + (n_tiers - i) * step_d)
            y_near = dcy - (0.50 + (n_tiers - 1 - i) * step_d) + 0.04
            z_st = z_gnd + (i + 1) * step_h
            if i == n_tiers - 1:
                z_st = z_elev - 0.012
            bm_append_box(
                bm_dais,
                (dcx, 0.5 * (y_far + y_near), 0.5 * (z_gnd - 0.016 + z_st)),
                (stair_w, abs(y_near - y_far), z_st - (z_gnd - 0.016)),
                bevel=0.006,
            )

        # Twin Crisp Sculpted Diagonal White-Marble Cheek-Walls (Stringer Curbs) flanking central stairs!
        cheek_w = 0.082
        y_top_c = dcy - 0.46
        y_bot_c = dcy - (0.50 + run_s + 0.02)
        yz_cheek = [
            (y_top_c, z_gnd - 0.016),
            (y_bot_c, z_gnd - 0.016),
            (y_bot_c, z_gnd + 0.115),
            (y_bot_c + 0.06, z_gnd + 0.132),
            (y_top_c - 0.06, z_elev - 0.008),
            (y_top_c, z_elev - 0.008),
        ]
        for sx in (-1.0, 1.0):
            x_c_in = dcx + sx * (stair_w * 0.5)
            x_c_out = dcx + sx * (stair_w * 0.5 + cheek_w)
            x0_c, x1_c = (x_c_in, x_c_out) if sx > 0 else (x_c_out, x_c_in)
            bm_append_extrude_x(bm_dais, yz_cheek, x0_c, x1_c)

    # Finalize textured PBR+AO meshes!
    objs.append(bm_to_obj_pbr(
        bm_walnut, "Balconies_WalnutCurvedStairs", mats["walnut_plinth"],
        scale=1.45, ground_z=z_gnd, ao_range=0.35, ao_dark=0.28, tint_srgb=(1.10, 1.00, 0.92),
    ))
    objs.append(bm_to_obj_pbr(
        bm_mah_dk, "Balconies_MahoganyDark", mats["mahogany"],
        scale=1.40, ground_z=z_gnd, ao_range=0.32, ao_dark=0.30, tint_srgb=(0.86, 0.76, 0.68),
    ))
    objs.append(bm_to_obj_pbr(
        bm_mah, "Balconies_MahoganyStairsGallery", mats["mahogany"],
        scale=1.35, ground_z=z_gnd, ao_range=0.32, ao_dark=0.24, tint_srgb=(1.16, 1.05, 0.94),
    ))
    objs.append(bm_to_obj_pbr(
        bm_mah_w, "Balconies_MahoganyWarmStairs", mats["mahogany"],
        scale=1.25, ground_z=z_gnd, ao_range=0.26, ao_dark=0.20, top_lift=0.14, tint_srgb=(1.30, 1.18, 1.04),
    ))
    objs.append(bm_to_obj_vcol(
        bm_gold, "Balconies_AntiqueBrassTrim", mats["gold_vcol"],
        base_hex="#cfa247", ground_z=z_gnd, ao_range=0.25, ao_dark=0.24, top_lift=0.12,
    ))
    objs.append(bm_to_obj_vcol(
        bm_gold_b, "Balconies_GoldFinials", mats["gold_bright_vcol"],
        base_hex="#e6be60", ground_z=z_gnd, ao_range=0.22, ao_dark=0.18, top_lift=0.14,
    ))
    objs.append(bm_to_obj_vcol(
        bm_crim, "Balconies_LecternVelvet", mats["velvet_vcol"],
        base_hex="#921827", ground_z=z_elev, ao_range=0.10, ao_dark=0.22,
    ))
    objs.append(bm_to_obj_vcol(
        bm_parch, "Balconies_LecternPages", mats["parchment_vcol"],
        base_hex="#f2e6cc", ground_z=z_elev + 0.30, ao_range=0.08, ao_dark=0.14,
    ))
    objs.append(bm_to_obj(bm_relic_vio, "Balconies_GalleryMysticRelic", mats["crystal_violet"]))
    objs.append(bm_to_obj_pbr(
        bm_dais, "Daises_VeinedMarbleStairs", mats["marble_dais"],
        scale=1.30, ground_z=z_gnd, ao_range=0.22, ao_dark=0.18, underside_dark=0.22,
        top_lift=0.18, tint_srgb=(1.38, 1.35, 1.30),
    ))
    for (bname, bhex), b_bm in zip(book_palette, book_bms):
        objs.append(bm_to_obj_vcol(
            b_bm, f"Balconies_GalleryBooks_{bname}", mats["books_vcol"],
            base_hex=bhex, ground_z=z_elev, ao_range=0.16, ao_dark=0.26, top_lift=0.10,
        ))
    return objs


# ---------------------------------------------------------------------------
# 5. Blocking Landmarks: 3 Blazing Sling-Ring Portals & 4 Violet Crystal Spires
# ---------------------------------------------------------------------------

def build_blocking_landmarks(mats):
    """
    All 7 Blocking Landmarks stay strictly inside their assigned 1x1 tile (`<= 0.480m` half-extent!):
      - (3,2), (9,1), (10,6): 3 Blazing Golden Sling-Ring Fire Portals
        (sculpted circular dark-brass pedestal cradles + thick molten-gold & fiery-orange
         spinning spark rings + 16 tangential fiery spark arcs + sheer inner halo swirl!)
      - (4,3), (4,7), (9,3), (9,6): 4 Glowing Faceted Violet Astral Crystal Spire Pedestals
        (classical square cream-marble & antique-brass arcane pedestals crowned by tall,
         crisp multi-faceted glowing amethyst crystal spires & translucent violet aura!)
    """
    objs = []
    z_gnd = elev_z(0)

    bm_brz = bmesh.new()
    bm_gold = bmesh.new()
    bm_gold_b = bmesh.new()
    bm_ped_marble = bmesh.new()
    bm_pcore = bmesh.new()
    bm_pspark = bmesh.new()
    bm_pswirl = bmesh.new()
    bm_cvio = bmesh.new()
    bm_ccore = bmesh.new()
    bm_caura = bmesh.new()

    # =========================================================================
    # A. 3 BLAZING GOLDEN SLING-RING MULTIVERSE PORTALS: (3,2), (9,1), (10,6)
    # =========================================================================
    portal_yaws = {
        (3, 2):  -24.0,
        (9, 1):   18.0,
        (10, 6):  26.0,
    }
    for gx, gy in PORTAL_TILES:
        cx, cy = tile_xy(gx, gy, W, H)
        yaw = portal_yaws[(gx, gy)]
        rm_yaw = rot_deg(yaw=yaw)
        rm_ring = rm_yaw @ rot_deg(pitch=90.0)
        z_ring = z_gnd + 0.62
        r_ring = 0.375

        # 1. Sculpted Circular Dark-Brass & Antique-Gold Portal Pedestal Cradle (`r <= 0.36m`)
        bm_append_cyl(bm_brz, (cx, cy, z_gnd + 0.032), 0.360, 0.318, 0.064, segs=14)
        bm_append_cyl(bm_gold, (cx, cy, z_gnd + 0.078), 0.300, 0.248, 0.038, segs=14)
        bm_append_cyl(bm_brz, (cx, cy, z_gnd + 0.125), 0.240, 0.202, 0.062, segs=12)
        bm_append_ring(bm_gold_b, (cx, cy, z_gnd + 0.150), 0.230, 0.018, None, major_segs=14, minor_segs=4)
        for k in range(4):
            a = math.radians(yaw + 45.0 + k * 90.0)
            bm_append_box(
                bm_gold,
                (cx + 0.324 * math.cos(a), cy + 0.324 * math.sin(a), z_gnd + 0.044),
                (0.080, 0.066, 0.068),
                rot_deg(yaw=math.degrees(a)),
            )
        for side_s in (-1.0, 1.0):
            arm_pts = []
            for k in range(5):
                ang = math.radians(-90.0 + side_s * (14.0 + k * 12.0))
                lp = Vector(((r_ring + 0.038) * math.cos(ang), 0.0, (r_ring + 0.038) * math.sin(ang)))
                arm_pts.append(Vector((cx, cy, z_ring)) + rm_yaw @ lp)
            bm_append_tube_path(bm_gold, arm_pts, [0.030, 0.026, 0.022, 0.018, 0.014], segs=5)

        # 2. Thick Luminous Molten-Gold & Fiery-Orange Spinning Spark Rings
        bm_append_ring(bm_pcore, (cx, cy, z_ring), r_ring - 0.014, 0.032, rm_ring, major_segs=18, minor_segs=5)
        bm_append_ring(bm_pspark, (cx, cy, z_ring), r_ring + 0.016, 0.046, rm_ring, major_segs=18, minor_segs=5)

        # 3. 16 Bold Spiraling Tangential Spark Arcs (strictly clamped <= 0.465m!)
        n_sparks = 16
        for si in range(n_sparks):
            ang = 2.0 * math.pi * si / n_sparks
            ca, sa = math.cos(ang), math.sin(ang)
            tx, tz = -sa, ca
            is_inner = (si % 2 == 0)
            y_jit = (0.034 if is_inner else 0.054) * math.sin(si * 2.3)
            r0 = r_ring + (0.004 if is_inner else 0.024)
            len1 = 0.072 if is_inner else 0.088
            len2 = 0.138 if is_inner else 0.175
            dr1 = 0.034 if is_inner else 0.058
            dr2 = 0.062 if is_inner else 0.096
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

        # 4. Sheer Translucent Fiery Inner Vortex Halo Ring
        bm_append_ring(bm_pswirl, (cx, cy, z_ring), r_ring - 0.070, 0.056, rm_ring, major_segs=16, minor_segs=4, aspect_z=0.18)

    # =========================================================================
    # B. 4 GLOWING FACETED VIOLET ASTRAL CRYSTAL SPIRES: (4,3), (4,7), (9,3), (9,6)
    # =========================================================================
    for idx, (gx, gy) in enumerate(CRYSTAL_TILES):
        cx, cy = tile_xy(gx, gy, W, H)

        # 1. Classic Square Cream-Marble & Gilded-Brass Arcane Pedestal (`width <= 0.62m`, matching concept art!)
        bm_append_box(bm_ped_marble, (cx, cy, z_gnd + 0.042), (0.62, 0.62, 0.084), bevel=0.008)
        bm_append_box(bm_brz, (cx, cy, z_gnd + 0.094), (0.55, 0.55, 0.024))
        bm_append_box(bm_ped_marble, (cx, cy, z_gnd + 0.220), (0.46, 0.46, 0.232))
        # Gilded-brass corner pilasters & recessed arcane diamond medallions
        for sx in (-1.0, 1.0):
            for sy in (-1.0, 1.0):
                bm_append_box(bm_gold, (cx + sx * 0.226, cy + sy * 0.226, z_gnd + 0.220), (0.054, 0.054, 0.236))
        for side_s in (-1.0, 1.0):
            bm_append_box(bm_gold, (cx + side_s * 0.238, cy, z_gnd + 0.220), (0.020, 0.140, 0.140), rot_deg(pitch=45.0))
            bm_append_box(bm_gold, (cx, cy + side_s * 0.238, z_gnd + 0.220), (0.140, 0.020, 0.140), rot_deg(roll=45.0))
        # Stepped classical cream-marble & gilded-brass capital cap + glowing lavender altar bed
        bm_append_box(bm_gold, (cx, cy, z_gnd + 0.344), (0.52, 0.52, 0.026))
        bm_append_box(bm_ped_marble, (cx, cy, z_gnd + 0.372), (0.56, 0.56, 0.036), bevel=0.006)
        bm_append_box(bm_ccore, (cx, cy, z_gnd + 0.398), (0.38, 0.38, 0.018))

        # 2. Tall Crisp Multi-Faceted Glowing Amethyst Crystal Spire (`z = 0.41 .. 1.24`, clean mineral silhouette!)
        z_c_bot = z_gnd + 0.41
        z_c_mid = z_gnd + 0.78
        z_c_top = z_gnd + 1.24
        rot_c = rot_deg(yaw=20.0 + idx * 28.0)

        # Primary 6-faceted double-terminated amethyst spire
        bm_append_cyl(bm_cvio, (cx, cy, (z_c_bot + z_c_mid) * 0.5), 0.068, 0.185, z_c_mid - z_c_bot, rot_c, segs=6)
        bm_append_cyl(bm_cvio, (cx, cy, (z_c_mid + z_c_top) * 0.5), 0.185, 0.008, z_c_top - z_c_mid, rot_c, segs=6)

        # 3 Asymmetric Secondary Clustered Crystal Spires framing the central obelisk!
        for k_sub, (ang_s, tilt_p, h_sub, r_sub) in enumerate([
            (32.0, 15.0, 0.52, 0.078),
            (158.0, -14.0, 0.46, 0.070),
            (275.0, 12.0, 0.40, 0.064),
        ]):
            rad_a = math.radians(ang_s + idx * 35.0)
            ox_s = cx + 0.105 * math.cos(rad_a)
            oy_s = cy + 0.105 * math.sin(rad_a)
            rm_sub = rot_deg(pitch=tilt_p, roll=-tilt_p * 0.55, yaw=ang_s + idx * 35.0)
            bm_append_cyl(bm_cvio, (ox_s, oy_s, z_c_bot + h_sub * 0.24), 0.030, r_sub, h_sub * 0.48, rm_sub, segs=5)
            bm_append_cyl(bm_cvio, (ox_s, oy_s, z_c_bot + h_sub * 0.74), r_sub, 0.006, h_sub * 0.52, rm_sub, segs=5)

        # Luminous bright orchid-lavender crystal core facets
        bm_append_cyl(bm_ccore, (cx, cy, z_c_mid + 0.06), 0.088, 0.006, 0.36, rot_deg(yaw=50.0 + idx * 24.0), segs=4)

        # Translucent Violet Halo Ring & Levitation Energy Shimmer around spire base!
        bm_append_ring(bm_caura, (cx, cy, z_c_bot + 0.14), 0.245, 0.026, rot_deg(pitch=6.0, roll=-5.0), major_segs=16, minor_segs=4, aspect_z=0.35)
        bm_append_cyl(bm_caura, (cx, cy, z_c_bot + 0.16), 0.180, 0.075, 0.30, None, segs=10, cap_ends=False)
        # Crisp delicate antique-brass arcane collar ring hugging pedestal crown
        bm_append_ring(bm_gold_b, (cx, cy, z_c_bot + 0.02), 0.205, 0.012, None, major_segs=16, minor_segs=4)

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
        bm_ped_marble, "Landmarks_CreamMarblePedestals", mats["marble_dais"],
        scale=1.10, ground_z=z_gnd, ao_range=0.24, ao_dark=0.22, top_lift=0.14, tint_srgb=(1.24, 1.18, 1.10),
    ))
    objs.append(bm_to_obj(bm_pcore, "Landmarks_PortalCore", mats["portal_core"], smooth=True))
    objs.append(bm_to_obj(bm_pspark, "Landmarks_PortalSparks", mats["portal_spark"], smooth=True))
    objs.append(bm_to_obj(bm_pswirl, "Landmarks_PortalSwirl", mats["portal_swirl"], smooth=True))
    objs.append(bm_to_obj(bm_cvio, "Landmarks_AmethystSpires", mats["crystal_violet"]))
    objs.append(bm_to_obj(bm_ccore, "Landmarks_AmethystCores", mats["crystal_core"]))
    objs.append(bm_to_obj(bm_caura, "Landmarks_AmethystAura", mats["crystal_aura"], smooth=True))
    return objs


# ---------------------------------------------------------------------------
# 6. 12 Concept-Matched Hindering Cover Tiles (z <= 0.340, center r >= 0.285!)
# ---------------------------------------------------------------------------

def build_hindering_cover(mats):
    """
    Exact 12 Hindering Cover tiles matching concept art piece-for-piece while obeying:
      - Height <= 0.335m above elev_z(0) (contract <= 0.340m)
      - Tile center radius >= 0.290m completely clear (contract >= 0.280m)
      - Outer footprint <= 0.475m half-extent inside tile
    Exact assignments:
      * (4,5): Glowing cyan-blue crystal orb on crimson-velvet draped table
      * (8,2): Glowing soft blue-violet crystal orb on crimson-velvet draped table
      * (3,4), (3,6), (10,3), (10,5): 4 Freestanding dark-mahogany mini-bookcases
      * (2,2), (5,8), (11,7): 3 Ornate brass armillary spheres on turned pedestals
      * (4,1), (10,7): 2 Banded mahogany-and-gold domed relic chests
      * (8,1): 1 Open-book grimoire reading lectern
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
        bh = 0.328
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
        px = cx + corner_sx * 0.354
        py = cy + corner_sy * 0.354
        bm_append_box(bm_mah_dk, (px, py, z0 + 0.016), (0.200, 0.200, 0.032))
        bm_append_box(bm_mah, (px, py, z0 + 0.100), (0.155, 0.155, 0.160))
        # Rich crimson-velvet draped cloth + antique-gold fringe trim
        bm_append_box(bm_crim, (px, py, z0 + 0.142), (0.220, 0.220, 0.116))
        bm_append_box(bm_gold_b, (px, py, z0 + 0.086), (0.228, 0.228, 0.018))
        bm_append_ring(bm_gold_b, (px, py, z0 + 0.208), 0.054, 0.010, None, major_segs=10, minor_segs=4)
        dst_orb = bm_cyan if orb_color == "cyan" else bm_vio
        bm_append_sphere(dst_orb, (px, py, z0 + 0.268), 0.066, u_segs=9, v_segs=6)

    def add_armillary_orrery(cx, cy, corner_sx, corner_sy):
        px = cx + corner_sx * 0.356
        py = cy + corner_sy * 0.356
        bm_append_cyl(bm_mblk, (px, py, z0 + 0.022), 0.102, 0.084, 0.044, segs=8)
        bm_append_cyl(bm_gold, (px, py, z0 + 0.084), 0.026, 0.018, 0.086, segs=6)
        bm_append_cyl(bm_gold, (px, py, z0 + 0.130), 0.048, 0.024, 0.024, segs=6)
        z_sp = z0 + 0.224
        bm_append_ring(bm_gold_b, (px, py, z_sp), 0.098, 0.010, rot_deg(pitch=90.0, yaw=20.0), major_segs=14, minor_segs=4)
        bm_append_ring(bm_gold, (px, py, z_sp), 0.088, 0.009, rot_deg(pitch=90.0, yaw=110.0), major_segs=14, minor_segs=4)
        bm_append_ring(bm_gold_b, (px, py, z_sp), 0.078, 0.009, rot_deg(pitch=24.0, roll=16.0), major_segs=14, minor_segs=4)
        bm_append_cyl(bm_gold, (px, py, z_sp), 0.006, 0.006, 0.194, rot_deg(pitch=22.0, roll=-14.0), segs=4)
        bm_append_sphere(bm_gold_b, (px, py, z_sp), 0.030, u_segs=6, v_segs=4)

    def add_grimoire_lectern(cx, cy, corner_sx, corner_sy, yaw_deg=0.0):
        px = cx + corner_sx * 0.348
        py = cy + corner_sy * 0.348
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
        off = 0.388
        cw, cd, ch = 0.34, 0.156, 0.156
        if edge_dir in ('N', 'S'):
            s = 1.0 if edge_dir == 'N' else -1.0
            px, py, rm = cx, cy + s * off, Matrix.Identity(3)
        else:
            s = 1.0 if edge_dir == 'E' else -1.0
            px, py, rm = cx + s * off, cy, rot_deg(yaw=90.0)

        bm_append_box(bm_mah, (px, py, z0 + ch * 0.5), (cw, cd, ch), rm)
        bm_append_cyl(bm_mah_w, (px, py, z0 + ch), cd * 0.49, cd * 0.49, cw - 0.01, rm @ rot_deg(roll=90.0), segs=8)
        for lx in (-0.128, 0.0, 0.128):
            bm_append_box(bm_gold, Vector((px, py, z0 + ch * 0.5)) + rm @ Vector((lx, 0.0, 0.0)), (0.024, cd + 0.016, ch + 0.012), rm)
            bm_append_cyl(bm_gold, Vector((px, py, z0 + ch)) + rm @ Vector((lx, 0.0, 0.0)), cd * 0.54, cd * 0.54, 0.024, rm @ rot_deg(roll=90.0), segs=8)
        bm_append_box(bm_gold_b, Vector((px, py, z0 + ch - 0.015)) + rm @ Vector((0.0, -cd * 0.55, 0.0)), (0.050, 0.018, 0.058), rm)

    def add_book_stack(cx, cy, corner_sx, corner_sy, off_x=0.365, off_y=0.365):
        px = cx + corner_sx * off_x
        py = cy + corner_sy * off_y
        z_cur = z0
        for i, (bw, bd, bh, yaw_b) in enumerate([(0.155, 0.125, 0.042, 12.0), (0.135, 0.110, 0.038, -18.0), (0.120, 0.095, 0.034, 8.0)]):
            bm_append_box(book_bms[(i + 1) % len(book_bms)], (px, py, z_cur + bh * 0.5), (bw, bd, bh), rot_deg(yaw=yaw_b))
            z_cur += bh

    # 1. Glowing Crystal Orbs on Crimson-Velvet Draped Tables: (4,5) cyan-blue, (8,2) soft blue-violet
    x45, y45 = tile_xy(4, 5, W, H)
    add_orb_table(x45, y45, -1.0, -1.0, orb_color="cyan")
    add_book_stack(x45, y45, -1.0, 1.0)

    x82, y82 = tile_xy(8, 2, W, H)
    add_orb_table(x82, y82, 1.0, 1.0, orb_color="violet")  # East corner stays clear of North Dais East steps!
    add_book_stack(x82, y82, 1.0, -1.0)

    # 2. 4 Freestanding Dark-Mahogany Mini-Bookcases: (3,4), (3,6), (10,3), (10,5)
    x34, y34 = tile_xy(3, 4, W, H)
    add_mini_bookcase(x34, y34, 'W')
    add_book_stack(x34, y34, 1.0, -1.0)

    x36, y36 = tile_xy(3, 6, W, H)
    add_mini_bookcase(x36, y36, 'W')
    add_book_stack(x36, y36, 1.0, 1.0)

    x103, y103 = tile_xy(10, 3, W, H)
    add_mini_bookcase(x103, y103, 'E')
    add_book_stack(x103, y103, -1.0, -1.0)

    x105, y105 = tile_xy(10, 5, W, H)
    add_mini_bookcase(x105, y105, 'E')
    add_book_stack(x105, y105, -1.0, 1.0)

    # 3. 3 Ornate Brass Armillary Spheres on Turned Pedestals: (2,2), (5,8), (11,7)
    x22, y22 = tile_xy(2, 2, W, H)
    add_armillary_orrery(x22, y22, -1.0, 1.0)

    x58, y58 = tile_xy(5, 8, W, H)
    add_armillary_orrery(x58, y58, -1.0, -1.0)

    x117, y117 = tile_xy(11, 7, W, H)
    add_armillary_orrery(x117, y117, 1.0, -1.0)

    # 4. 2 Banded Mahogany-and-Gold Relic Chests: (4,1), (10,7)
    x41, y41 = tile_xy(4, 1, W, H)
    add_relic_chest(x41, y41, 'N')
    add_book_stack(x41, y41, -1.0, 1.0)

    x107, y107 = tile_xy(10, 7, W, H)
    add_relic_chest(x107, y107, 'S')
    add_book_stack(x107, y107, 1.0, -1.0)

    # 5. 1 Open Grimoire Reading Lectern: (8,1)
    x81, y81 = tile_xy(8, 1, W, H)
    add_grimoire_lectern(x81, y81, -1.0, 1.0, yaw_deg=-22.0)
    add_book_stack(x81, y81, 1.0, 1.0)

    objs.append(bm_to_obj_pbr(
        bm_mah_dk, "Cover_MahoganyDark", mats["mahogany"],
        scale=1.15, ground_z=z0, ao_range=0.18, ao_dark=0.30, tint_srgb=(0.82, 0.74, 0.66),
    ))
    objs.append(bm_to_obj_pbr(
        bm_mah, "Cover_Mahogany", mats["mahogany"],
        scale=1.15, ground_z=z0, ao_range=0.18, ao_dark=0.26, tint_srgb=(1.10, 1.02, 0.94),
    ))
    objs.append(bm_to_obj_pbr(
        bm_mah_w, "Cover_MahoganyWarm", mats["mahogany"],
        scale=1.10, ground_z=z0, ao_range=0.16, ao_dark=0.22, top_lift=0.12, tint_srgb=(1.24, 1.14, 1.02),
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
    stair_landing_min_r = 99.0

    landing_tiles = [(1, 6), (12, 6)]

    for o in objs:
        if o.type != 'MESH':
            continue
        mw = o.matrix_world
        for v in o.data.vertices:
            wp = mw @ v.co
            if wp.y < -H * 0.5 - 0.02:
                south_max_z = max(south_max_z, wp.z)
            if o.name.startswith("Backdrop_"):
                if abs(wp.x) < W * 0.5 + 0.01 and abs(wp.y) < H * 0.5 + 0.01:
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
            if o.name.startswith("Balconies_") and wp.z > z_elev + 0.02:
                for gx, gy in WEST_BALCONY_TILES + EAST_BALCONY_TILES:
                    tx, ty = tile_xy(gx, gy, W, H)
                    if abs(wp.x - tx) < 0.52 and abs(wp.y - ty) < 0.52:
                        balc_rail_min_r = min(balc_rail_min_r, math.hypot(wp.x - tx, wp.y - ty))
            if o.name.startswith("Balconies_") and wp.z > z_gnd + 0.02:
                for gx, gy in landing_tiles:
                    tx, ty = tile_xy(gx, gy, W, H)
                    if abs(wp.x - tx) < 0.52 and abs(wp.y - ty) < 0.52:
                        stair_landing_min_r = min(stair_landing_min_r, math.hypot(wp.x - tx, wp.y - ty))

    print(f"[QA CHECK] South rim max Z = {south_max_z:.3f} (contract <= 0.140)")
    print(f"[QA CHECK] Backdrop intrudes into playable board? {backdrop_intrusion} (contract False)")
    print(f"[QA CHECK] Blocking landmarks max tile half-extent = {block_max_off:.3f} (contract <= 0.485)")
    print(f"[QA CHECK] Hindering cover max height above floor = {hind_max_z - z_gnd:.3f} (contract <= 0.340)")
    print(f"[QA CHECK] Hindering cover min center radius = {hind_min_r:.3f} (contract >= 0.280), max tile half-extent = {hind_max_off:.3f}")
    print(f"[QA CHECK] Balcony rail/gallery min tile-center radius = {balc_rail_min_r:.3f} (contract >= 0.420)")
    print(f"[QA CHECK] Curved stair landing tiles (1,6)/(12,6) min center radius = {stair_landing_min_r:.3f} (contract >= 0.360)")

    assert south_max_z <= 0.140, f"South rim too tall! {south_max_z:.3f}"
    assert not backdrop_intrusion, "Backdrop wall/window intrudes into playable 14x10 board!"
    assert block_max_off <= 0.485, f"Blocking landmark spills outside tile! {block_max_off:.3f}"
    assert (hind_max_z - z_gnd) <= 0.340, f"Hindering cover too tall! {hind_max_z - z_gnd:.3f}"
    assert hind_min_r >= 0.280, f"Hindering cover encroaches on tile center! {hind_min_r:.3f}"
    assert hind_max_off <= 0.485, f"Hindering cover spills outside tile! {hind_max_off:.3f}"
    assert balc_rail_min_r >= 0.420, f"Balcony railing/gallery encroaches on walkable center! {balc_rail_min_r:.3f}"
    assert stair_landing_min_r >= 0.360, f"Curved staircase blocks landing tile center! {stair_landing_min_r:.3f}"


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
        (5, 5, 0, "#3b82f6"),   # Open central golden mandala floor
        (1, 4, 1, "#f59e0b"),   # West wall-flush grand oak balcony
        (12, 4, 1, "#ef4444"),  # East wall-flush grand oak balcony
        (6, 2, 1, "#22c55e"),   # North stepped veined white-marble dais
        (7, 7, 1, "#a855f7"),   # South stepped veined white-marble dais
    ]
    render_diorama_audit_sheet(glb_path, audit_png, W, H, sample_markers=sample_markers)


if __name__ == "__main__":
    build_nexus_diorama()
