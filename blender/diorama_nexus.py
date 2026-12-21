"""
HERO-TABLETOP — Full-3D Sculpted Tabletop Diorama Board:
GRAND SANCTUM NEXUS (14x10) — High-Resolution PBR Textured Edition

Museum-grade Doctor Strange Sanctum Sanctorum multiverse diorama built strictly
to the diorama_core.py 14x10 tactical square grid contract (TILE_SIZE=1.0, ELEV_H=0.45)
and matching the approved concept art closely:
  - Carved 14x10 floor surface (`nexus_board_albedo/normal/rough/emissive`,
    mobile_mat_type=5, emission_strength=0.78) featuring cream & obsidian
    checkerboard marble perimeter walkways, warm mahogany parquet central chamber,
    twin elevated mahogany sky-balconies, twin white-marble astral daises, and
    the luminous inlaid golden Seal of the Vishanti!
  - Iconic Circular Stained-Glass Seal of the Vishanti Window centered on the
    North cutaway rim (`bx=0, by > +5.06`, ~2.32m outer gold architrave) with
    4-tone jewel-mosaic warm-gold-to-amethyst glowing stained glass (100% faithful
    in BOTH Desktop GLB AND Mobile WebGL2!), bold proud 3D sculpted 4-crescent
    Vishanti brass mullions on BOTH sides (zero Z-fighting!), twin fluted
    black-marble Corinthian columns, stepped curved mahogany sanctuary apron,
    and two flanking arched stained-glass lancet windows!
  - Ornate carved mahogany, veined black-marble & antique-gold filigree collector
    plinth frame with 4 gold-medallion corner bolsters, exterior gold-framed
    mahogany wainscoting panels, cutaway arched library bookcases packed with
    colorful leather-bound tomes, flickering multi-branch brass candelabras, and
    NW/NE corner celestial alcoves (keeping South rim low z <= 0.12m!).
  - Twin Elevated Mahogany Library Sky-Balconies at (2,3..5) and (11,4..6) with
    turned support columns, warm mahogany & gold-finial balustrades (`>= 0.44m`
    from tile centers), and graceful flared sculpted mahogany staircases
    descending onto (2,6) & (11,3).
  - Twin Staggered Carrara White-Marble Central Astral Daises at (6,4) and (7,5)
    with bright sunlit Carrara marble stepped plinth wraps, antique-gold fillet
    bands, and broad sculpted 4-step white-marble staircases with flanking
    cheek curbs descending smoothly onto clear tiles (6,3) & (7,6).
  - 6 Blocking Landmarks (`<= 0.48m` half-extent per tile):
      * 3 Spinning Golden Multiverse Sling-Ring Portals at (4,2), (9,7), (6,6)
        (ornate bronze/gold circular cradles, hollow blazing golden-orange spark
        rings, dynamic flying tangential spark trails & sheer inner vortex glow!)
      * 3 Floating Violet-Amethyst & Gold Astral Crystal Spires at (4,7), (9,2), (7,3)
        (dark-marble & gold plinths, rich jewel faceted amethyst crystal spires,
        floating shards & twin tilted burnished-gold mystic halo rings!)
  - 12 Rim-Clustered Hindering Cover Tiles (`z <= 0.34m`, center clear `r >= 0.30m`):
      miniature mahogany bookcases packed with colorful tomes, brass armillary
      sphere astrolabes, glowing cyan/violet orbs on crimson-draped tables,
      open grimoire lecterns, and brass-bound Sanctum artifact chests!
"""

import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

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
    WALK_EPS,
    apply_box_uv,
    build_carved_board_surface,
    build_sculpted_staircase,
    elev_z,
    export_diorama_dual,
    hex_vary,
    make_diorama_mat,
    make_textured_pbr_mat,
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
# Clean, Lean BMesh Architectural Primitives (Uint16-Safe & Zero Bloat)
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
    """Extrude a closed 2D (x, z) polygon linearly along Y from y0..y1 (for crisp stained-glass panes!)."""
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
    """Sweep a lean tubular bar/ring/spark along exact 3D points (supports scalar or list radii)."""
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
    """Extrude a crisp rectangular-section brass mullion along a 2D (x, z) polyline centered at y_center."""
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


def bm_append_arched_frame_xz(bm, cx, y_c, z_bot, z_spring, half_w, arch_r, frame_w, depth_y, segs=8):
    """Build a sculpted arched door/bookcase/window molding surround on the XZ plane."""
    bm_append_box(bm, (cx - half_w - frame_w * 0.5, y_c, (z_bot + z_spring) * 0.5), (frame_w, depth_y, z_spring - z_bot))
    bm_append_box(bm, (cx + half_w + frame_w * 0.5, y_c, (z_bot + z_spring) * 0.5), (frame_w, depth_y, z_spring - z_bot))
    pts = []
    for i in range(segs + 1):
        a = math.pi * i / segs
        pts.append((cx - (half_w + frame_w * 0.5) * math.cos(a), z_spring + arch_r * math.sin(a)))
    bm_append_rect_ribbon_xz(bm, pts, y_c, frame_w * 0.52, depth_y * 0.5)


def bm_to_obj(bm, name, mat, smooth=False, box_uv_scale=None):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    link_obj(obj)
    obj.data.materials.append(mat)
    if smooth:
        set_smooth(obj)
    if box_uv_scale is not None:
        apply_box_uv(obj, scale=box_uv_scale)
    return obj


# ---------------------------------------------------------------------------
# Museum-Grade Sanctum Sanctorum PBR Materials
# ---------------------------------------------------------------------------

def build_materials():
    mats = {}

    # 1. Packed PBR Board Floor Surface (mahogany parquet, cream/black marble, golden Vishanti Seal)
    mats["board"] = make_textured_pbr_mat(
        "Nexus_BoardPBR",
        albedo_path=os.path.join(TEX_DIR, "nexus_board_albedo.jpg"),
        normal_path=os.path.join(TEX_DIR, "nexus_board_normal.png"),
        rough_path=os.path.join(TEX_DIR, "nexus_board_rough.jpg"),
        emissive_path=os.path.join(TEX_DIR, "nexus_board_emissive.jpg"),
        metallic=0.04,
        roughness=0.54,
        normal_strength=0.95,
        emission_strength=0.78,
        mobile_mat_type=5,
        mobile_hex="#6e472c",
    )

    # 2. Packed PBR Sanctum Mahogany & Brass Panel Wall Suite (triplanar box UV scale=1.5!)
    mats["wall"] = make_textured_pbr_mat(
        "Nexus_WallPBR",
        albedo_path=os.path.join(TEX_DIR, "nexus_wall_albedo.jpg"),
        normal_path=os.path.join(TEX_DIR, "nexus_wall_normal.png"),
        rough_path=os.path.join(TEX_DIR, "nexus_wall_rough.jpg"),
        metallic=0.05,
        roughness=0.58,
        normal_strength=0.90,
        emission_strength=0.0,
        mobile_mat_type=7,
        mobile_hex="#55321e",
    )

    # Rich antique mahogany woods, dark veined marble & warm sunlit Carrara white marble
    mats["mortar"] = make_diorama_mat("Nexus_Mortar", "#26180f", roughness=0.88, mobile_mat_type=0)
    mats["mahogany_dark"] = make_diorama_mat("Nexus_MahoganyDark", "#2f180e", roughness=0.64, mobile_mat_type=0)
    mats["mahogany"] = make_diorama_mat("Nexus_Mahogany", "#5e331c", roughness=0.58, mobile_mat_type=0)
    mats["mahogany_warm"] = make_diorama_mat("Nexus_MahoganyWarm", "#824b2a", roughness=0.58, mobile_mat_type=0)
    mats["marble_black"] = make_diorama_mat("Nexus_MarbleBlack", "#1c202a", roughness=0.58, mobile_mat_type=0)
    mats["marble_white"] = make_diorama_mat("Nexus_MarbleWhite", "#f2ece0", roughness=0.58, mobile_mat_type=0)
    mats["marble_white_shade"] = make_diorama_mat("Nexus_MarbleWhiteShade", "#d6cec0", roughness=0.62, mobile_mat_type=0)
    mats["crimson"] = make_diorama_mat("Nexus_CrimsonVelvet", "#9e1c2b", roughness=0.82, mobile_mat_type=0)
    mats["parchment"] = make_diorama_mat("Nexus_Parchment", "#efe3c8", roughness=0.76, mobile_mat_type=0)

    # 5 Hand-painted leather book spine tones (matching concept art bookcases!)
    mats["book_crimson"] = make_diorama_mat("Nexus_BookCrimson", "#99242b", roughness=0.72, mobile_mat_type=0)
    mats["book_navy"] = make_diorama_mat("Nexus_BookNavy", "#24426e", roughness=0.72, mobile_mat_type=0)
    mats["book_emerald"] = make_diorama_mat("Nexus_BookEmerald", "#1f5e42", roughness=0.72, mobile_mat_type=0)
    mats["book_ochre"] = make_diorama_mat("Nexus_BookOchre", "#c28832", roughness=0.70, mobile_mat_type=0)
    mats["book_umber"] = make_diorama_mat("Nexus_BookUmber", "#57311e", roughness=0.76, mobile_mat_type=0)

    # Antique Sanctum gold, burnished brass & aged bronze (metallic=1)
    mats["gold"] = make_diorama_mat("Nexus_AntiqueGold", "#cfa349", roughness=0.30, metallic=0.80, mobile_mat_type=1)
    mats["gold_bright"] = make_diorama_mat("Nexus_BrightGold", "#e8c064", roughness=0.26, metallic=0.84, mobile_mat_type=1)
    mats["bronze"] = make_diorama_mat("Nexus_AgedBronze", "#755226", roughness=0.38, metallic=0.72, mobile_mat_type=1)

    # 4-Tone Jewel Stained-Glass Mosaic Emissives (exports 100% faithfully in BOTH GLB & Mobile WebGL2!)
    # Calibrated emission strength (0.95..1.45) so Standard view transform preserves rich jewel saturation!
    mats["glass_solar"] = make_diorama_mat(
        "Nexus_GlassSolar", "#fde68a", roughness=0.22,
        emission_hex="#f5b83d", emission_strength=1.40, mobile_mat_type=3,
    )
    mats["glass_amber"] = make_diorama_mat(
        "Nexus_GlassAmber", "#f59e0b", roughness=0.22,
        emission_hex="#d97706", emission_strength=1.18, mobile_mat_type=3,
    )
    mats["glass_amethyst"] = make_diorama_mat(
        "Nexus_GlassAmethyst", "#9333ea", roughness=0.22,
        emission_hex="#7e22ce", emission_strength=1.22, mobile_mat_type=3,
    )
    mats["glass_sapphire"] = make_diorama_mat(
        "Nexus_GlassSapphire", "#4f46e5", roughness=0.22,
        emission_hex="#3730a3", emission_strength=1.08, mobile_mat_type=3,
    )

    # Vivid arcane emissives (calibrated saturation so colors glow richly without clipping white!)
    mats["portal_core"] = make_diorama_mat(
        "Nexus_PortalCore", "#fef08a", roughness=0.18,
        emission_hex="#fde047", emission_strength=3.8, mobile_mat_type=3,
    )
    mats["portal_spark"] = make_diorama_mat(
        "Nexus_PortalSpark", "#f97316", roughness=0.20,
        emission_hex="#ea580c", emission_strength=3.2, mobile_mat_type=3,
    )
    mats["crystal_violet"] = make_diorama_mat(
        "Nexus_CrystalViolet", "#7c3aed", roughness=0.22,
        emission_hex="#6d28d9", emission_strength=1.35, mobile_mat_type=3,
    )
    mats["crystal_core"] = make_diorama_mat(
        "Nexus_CrystalCore", "#d8b4fe", roughness=0.18,
        emission_hex="#a855f7", emission_strength=2.4, mobile_mat_type=3,
    )
    mats["orb_cyan"] = make_diorama_mat(
        "Nexus_OrbCyan", "#38bdf8", roughness=0.18,
        emission_hex="#0284c7", emission_strength=2.2, mobile_mat_type=3,
    )
    mats["orb_violet"] = make_diorama_mat(
        "Nexus_OrbViolet", "#a855f7", roughness=0.18,
        emission_hex="#7e22ce", emission_strength=2.2, mobile_mat_type=3,
    )
    mats["candle_flame"] = make_diorama_mat(
        "Nexus_CandleFlame", "#fef08a", roughness=0.18,
        emission_hex="#f59e0b", emission_strength=4.2, mobile_mat_type=3,
    )

    # Sheer translucent shimmering effects (mobile_mat_type=4, double-sided!)
    mats["portal_swirl"] = make_diorama_mat(
        "Nexus_PortalSwirl", "#f59e0b", roughness=0.16,
        emission_hex="#ea580c", emission_strength=1.15, alpha=0.18, mobile_mat_type=4,
    )
    mats["portal_swirl"].use_backface_culling = False

    mats["crystal_aura"] = make_diorama_mat(
        "Nexus_CrystalAura", "#9333ea", roughness=0.18,
        emission_hex="#7c3aed", emission_strength=1.05, alpha=0.26, mobile_mat_type=4,
    )
    mats["crystal_aura"].use_backface_culling = False
    return mats


# ---------------------------------------------------------------------------
# 1. Carved 14x10 Sanctum Board Surface (Mahogany, Checker Marble, Vishanti Seal)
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
                top_srgb = hex_vary("#f0eae0", delta=rng.uniform(-0.010, 0.010))
                side_srgb = hex_vary("#d8d0c2", delta=rng.uniform(-0.01, 0.01))
                zt = elev_z(1)
                zb = -0.025
            elif is_balc:
                top_srgb = hex_vary("#704225", delta=rng.uniform(-0.014, 0.014), warm_shift=0.01)
                side_srgb = hex_vary("#502c18", delta=rng.uniform(-0.01, 0.01))
                zt = elev_z(1)
                zb = -0.025
            elif is_border:
                checker = ((gx + gy) % 2 == 0)
                base_hex = "#e0d7c4" if checker else "#222630"
                top_srgb = hex_vary(base_hex, delta=rng.uniform(-0.014, 0.014))
                side_srgb = hex_vary("#4f3823", delta=0.0)
                zt = elev_z(0)
                zb = -0.06
            else:
                top_srgb = hex_vary("#613a22", delta=rng.uniform(-0.014, 0.014), warm_shift=0.008)
                side_srgb = hex_vary("#422515", delta=0.0)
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
        wall_mat=mats["wall"],
        wall_uv_scale=1.5,
    )
    objs.append(floor_obj)

    # Sealed dark mahogany sub-slab underneath seam grooves (top at -0.024: 16mm below floor, 24mm above plinth!)
    bm_m = bmesh.new()
    bm_append_box(bm_m, (0.0, 0.0, -0.054), (W + 0.08, H + 0.08, 0.06))
    objs.append(bm_to_obj(bm_m, "Floor_MortarBack", mats["mortar"]))
    return objs


# ---------------------------------------------------------------------------
# 2. Ornate Carved Mahogany, Veined Black-Marble & Antique-Gold Plinth Frame
# ---------------------------------------------------------------------------

def build_sanctum_plinth_and_frame(mats):
    """
    Museum-grade Sanctum Sanctorum collector plinth framing the 14x10 board:
      - Stepped dark mahogany & antique-gold molded plinth base resting at z = -0.380.
      - North/West/East rim extension supporting cutaway mahogany bookcases &
        central Seal of the Vishanti Window sanctuary bay!
      - South front rim strictly low (z <= 0.118m max at corner medallions, main top z = 0.072m)
        with black-marble coping, crisp antique-gold moldings, and carved gold
        filigree fascia + central Vishanti medallion!
    """
    objs = []
    hw = W * 0.5  # 7.0
    hh = H * 0.5  # 5.0

    rim_s = 0.56
    rim_side = 0.72
    rim_n = 0.76
    ox = hw + rim_side    # 7.72
    oy_s = hh + rim_s     # 5.56
    oy_n = hh + rim_n     # 5.76
    win_hx = 2.66
    win_yn = 6.08

    bm_mah_dk = bmesh.new()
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

    # Stepped collector plinth tiers (z = -0.380 .. -0.048: 24mm safely below Floor_MortarBack top!)
    bm_append_prism(bm_mah_dk, _plinth_poly(0.16), SLAB_BOT_Z, -0.305, bevel=0.014)
    bm_append_prism(bm_gold, _plinth_poly(0.115), -0.312, -0.270, bevel=0.008)
    bm_append_prism(bm_mah_dk, _plinth_poly(0.06), -0.278, -0.048, bevel=0.014)
    bm_append_prism(bm_gold, _plinth_poly(0.088), -0.105, -0.068, bevel=0.006)

    # Low beveled South front marble-capped border rail (z = -0.052 .. +0.072, strictly <= 0.12m!)
    south_yc = -(hh + rim_s * 0.50)
    bm_append_box(bm_mah, (0.0, south_yc, 0.002), (2.0 * ox - 0.16, rim_s - 0.04, 0.108))
    bm_append_box(bm_mblk, (0.0, south_yc, 0.062), (2.0 * ox - 0.56, rim_s - 0.12, 0.022))
    bm_append_box(bm_gold, (0.0, -(hh + 0.048), 0.064), (2.0 * hw + 0.10, 0.046, 0.048))
    bm_append_box(bm_gold, (0.0, -(oy_s - 0.036), 0.064), (2.0 * ox - 0.42, 0.048, 0.048))

    # Matching inner antique-gold border curb framing West, East, and North edges of playable board
    bm_append_box(bm_gold, (-(hw + 0.048), 0.0, 0.020), (0.046, H + 0.10, 0.068))
    bm_append_box(bm_gold, ( (hw + 0.048), 0.0, 0.020), (0.046, H + 0.10, 0.068))
    bm_append_box(bm_gold, (0.0,  (hh + 0.048), 0.020), (W + 0.10, 0.046, 0.068))

    # 4 Square Corner Pedestal Bolsters capped with sculpted antique-gold embossed medallions!
    corner_specs = [
        (-1.0, -1.0, -(ox - 0.28), -(oy_s - 0.28), 0.078, True),
        ( 1.0, -1.0,  (ox - 0.28), -(oy_s - 0.28), 0.078, True),
        (-1.0,  1.0, -(ox - 0.34),  (oy_n - 0.34), 1.560, False),
        ( 1.0,  1.0,  (ox - 0.34),  (oy_n - 0.34), 1.560, False),
    ]
    for sx, sy, cx, cy, z_cap, is_south in corner_specs:
        bw = 0.64 if is_south else 0.72
        bm_append_box(bm_mah_dk, (cx, cy, (z_cap - 0.31) * 0.5), (bw, bw, z_cap + 0.31))
        bm_append_box(bm_gold, (cx, cy, z_cap - 0.028), (bw + 0.055, bw + 0.055, 0.036))
        bm_append_box(bm_mblk, (cx, cy, z_cap + 0.002), (bw - 0.02, bw - 0.02, 0.024))
        bm_append_box(bm_gold, (cx, cy, z_cap + 0.018), (bw - 0.16, bw - 0.16, 0.014))
        bm_append_cyl(bm_brz, (cx, cy, z_cap + 0.026), 0.15, 0.13, 0.014, segs=10)
        bm_append_cyl(bm_gold, (cx, cy, z_cap + 0.034), 0.085, 0.065, 0.012, segs=8)

    # Carved Antique-Gold Filigree Side Fascia along South front plinth (`by = -(oy_s + 0.072)`, proud +18mm!)
    y_sf = -(oy_s + 0.072)
    z_fil = -0.188
    bm_append_box(bm_mah, (0.0, y_sf + 0.008, z_fil), (1.18, 0.044, 0.175))
    bm_append_box(bm_gold, (0.0, y_sf - 0.012, z_fil + 0.075), (1.22, 0.032, 0.024))
    bm_append_box(bm_gold, (0.0, y_sf - 0.012, z_fil - 0.075), (1.22, 0.032, 0.024))
    bm_append_cyl(bm_gold, (0.0, y_sf - 0.018, z_fil), 0.092, 0.092, 0.028, rot_deg(pitch=90.0), segs=12)
    bm_append_cyl(bm_brz, (0.0, y_sf - 0.032, z_fil), 0.066, 0.066, 0.016, rot_deg(pitch=90.0), segs=10)
    bm_append_cyl(bm_gold, (0.0, y_sf - 0.044, z_fil), 0.032, 0.024, 0.014, rot_deg(pitch=90.0), segs=8)

    for side_s in (-1.0, 1.0):
        for x0, x1 in [(0.78, 3.65), (4.02, 7.05)]:
            xc = side_s * (x0 + x1) * 0.5
            seg_w = x1 - x0
            bm_append_box(bm_brz, (xc, y_sf + 0.006, z_fil), (seg_w, 0.026, 0.135))
            bm_append_box(bm_gold, (xc, y_sf - 0.012, z_fil + 0.062), (seg_w + 0.04, 0.026, 0.022))
            bm_append_box(bm_gold, (xc, y_sf - 0.012, z_fil - 0.062), (seg_w + 0.04, 0.026, 0.022))
            n_scroll = 4
            for k in range(n_scroll):
                kx = side_s * (x0 + (k + 0.5) * seg_w / n_scroll)
                bm_append_box(bm_gold, (kx, y_sf - 0.016, z_fil), (0.072, 0.024, 0.072), rot_deg(roll=45.0))
        bm_append_box(bm_gold, (side_s * 3.84, y_sf - 0.006, z_fil), (0.14, 0.052, 0.19))

    for sx in (-1.0, 1.0):
        x_f = sx * (ox + 0.072)
        for y0, y1 in [(-4.85, -0.45), (0.45, 4.95)]:
            yc = (y0 + y1) * 0.5
            sw = y1 - y0
            bm_append_box(bm_brz, (x_f - sx * 0.006, yc, z_fil), (0.026, sw, 0.135))
            bm_append_box(bm_gold, (x_f + sx * 0.012, yc, z_fil + 0.062), (0.026, sw + 0.04, 0.022))
            bm_append_box(bm_gold, (x_f + sx * 0.012, yc, z_fil - 0.062), (0.026, sw + 0.04, 0.022))
            for k in range(5):
                ky = y0 + (k + 0.5) * sw / 5.0
                bm_append_box(bm_gold, (x_f + sx * 0.016, ky, z_fil), (0.024, 0.072, 0.072), rot_deg(pitch=45.0))
        bm_append_box(bm_gold, (x_f + sx * 0.006, 0.0, z_fil), (0.052, 0.22, 0.19))

    objs.append(bm_to_obj(bm_mah_dk, "Frame_PlinthDarkMahogany", mats["mahogany_dark"]))
    objs.append(bm_to_obj(bm_mah, "Frame_PlinthMahogany", mats["mahogany"]))
    objs.append(bm_to_obj(bm_mblk, "Frame_MarbleCoping", mats["marble_black"]))
    objs.append(bm_to_obj(bm_gold, "Frame_GoldFiligree", mats["gold"]))
    objs.append(bm_to_obj(bm_brz, "Frame_BronzeAccents", mats["bronze"]))
    return objs


# ---------------------------------------------------------------------------
# 3. Iconic Stained-Glass Seal of the Vishanti Window & Cutaway Library Walls
# ---------------------------------------------------------------------------

def _append_vishanti_stained_glass_mosaic(glass_bms, cx, yc, cz, radius, thick):
    """
    Build a 4-tone jewel-mosaic stained-glass circular disc (Solar Gold -> Honey Amber ->
    Royal Amethyst -> Cathedral Sapphire) matching the concept art's sunlit stained-glass glow!
    Uses 4 true solid emissive materials so BOTH Desktop GLB AND Mobile WebGL2 render vivid color!
    """
    r_rings = 5
    a_segs = 20
    y0 = yc - thick * 0.5
    y1 = yc + thick * 0.5

    def pick_bm(ux, uz, ri, ai):
        r = math.hypot(ux, uz)
        # Warm golden sunbeam streaming from upper-left (-0.45, +0.45) + bright golden Vishanti eye center!
        warm = 0.55 - 0.44 * ux + 0.42 * uz - 0.16 * r + 0.36 * math.exp(-(r * r) / 0.16)
        # Subtle cathedral stained-glass mosaic pane variation
        warm += 0.065 if ((ri + ai) % 2 == 0) else -0.055
        if warm >= 0.72:
            return glass_bms["solar"]
        if warm >= 0.48:
            return glass_bms["amber"]
        if warm >= 0.25:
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
    """4-tier gothic lancet stained glass (sapphire bottom -> amethyst -> amber -> golden peak!)."""
    y0 = yc - thick * 0.5
    y1 = yc + thick * 0.5
    z1 = z_bot + (z_spring - z_bot) * 0.34
    z2 = z_bot + (z_spring - z_bot) * 0.68

    # Lower 3 rectangular mosaic tiers
    for zb, zt, key in ((z_bot, z1, "sapphire"), (z1, z2, "amethyst"), (z2, z_spring, "amber")):
        pts = [(cx - half_w, zb), (cx + half_w, zb), (cx + half_w, zt), (cx - half_w, zt)]
        bm_append_extrude_y(glass_bms[key], pts, y0, y1)

    # Pointed gothic arch peak in glowing solar gold!
    arch_pts = [(cx - half_w, z_spring), (cx + half_w, z_spring)]
    segs = 8
    for i in range(1, segs):
        ang = math.pi * i / segs
        px = cx + half_w * math.cos(ang)
        pz = z_spring + arch_h * (math.sin(ang) ** 0.78)
        arch_pts.append((px, pz))
    bm_append_extrude_y(glass_bms["solar"], arch_pts, y0, y1)


def _populate_book_row(book_bms, rng, x0, x1, y_shelf, z_shelf, axis='X', depth=0.14, max_h=0.20, min_h=0.13, min_w=0.064, max_w=0.102):
    """Pack a crisp, chunky row of colorful miniature leather-bound books along a library shelf!"""
    span = abs(x1 - x0)
    pos = 0.02
    while pos < span - 0.055:
        bw = rng.uniform(min_w, max_w)
        if pos + bw > span - 0.015:
            bw = span - 0.015 - pos
            if bw < 0.036:
                break
        bh = rng.uniform(min_h, max_h)
        bd = depth * rng.uniform(0.84, 1.0)
        b_idx = rng.randrange(len(book_bms))
        c_along = min(x0, x1) + pos + bw * 0.5
        if axis == 'X':
            bm_append_box(book_bms[b_idx], (c_along, y_shelf, z_shelf + bh * 0.5), (bw - 0.005, bd, bh))
        else:
            bm_append_box(book_bms[b_idx], (y_shelf, c_along, z_shelf + bh * 0.5), (bd, bw - 0.005, bh))
        pos += bw + rng.uniform(0.003, 0.010)


def _add_candelabra(bm_gold, bm_parch, bm_flame, cx, cy, z_base, scale=1.0, yaw_deg=0.0):
    """Sculpt an ornate 5-branch Sanctum antique-brass candelabra with wax candles & warm flames!"""
    s = scale
    rm = rot_deg(yaw=yaw_deg)
    bm_append_cyl(bm_gold, (cx, cy, z_base + 0.018 * s), 0.105 * s, 0.065 * s, 0.036 * s, segs=7)
    bm_append_cyl(bm_gold, (cx, cy, z_base + 0.165 * s), 0.022 * s, 0.016 * s, 0.27 * s, segs=6)

    candle_pts = [
        (Vector((0.0, 0.0, 0.31 * s)), 0.125 * s),
        (Vector((-0.115 * s, 0.0, 0.27 * s)), 0.105 * s),
        (Vector(( 0.115 * s, 0.0, 0.27 * s)), 0.105 * s),
        (Vector((-0.060 * s, -0.055 * s, 0.285 * s)), 0.108 * s),
        (Vector(( 0.060 * s, -0.055 * s, 0.285 * s)), 0.108 * s),
    ]
    hub = Vector((cx, cy, z_base + 0.24 * s))
    for loc_p, ch in candle_pts:
        wp = Vector((cx, cy, z_base)) + rm @ loc_p
        if loc_p.xy.length > 0.01:
            mid = hub.lerp(wp, 0.5) - Vector((0.0, 0.0, 0.032 * s))
            bm_append_tube_path(bm_gold, [hub, mid, wp], 0.010 * s, segs=4)
        bm_append_cyl(bm_gold, wp + Vector((0, 0, 0.008 * s)), 0.016 * s, 0.028 * s, 0.018 * s, segs=6)
        bm_append_cyl(bm_parch, wp + Vector((0, 0, 0.016 * s + ch * 0.5)), 0.015 * s, 0.014 * s, ch, segs=5)
        bm_append_sphere(
            bm_flame, wp + Vector((0, 0, 0.024 * s + ch + 0.026 * s)),
            0.019 * s, u_segs=5, v_segs=4, scale=(0.85, 0.85, 1.75),
        )


def build_vishanti_window_and_library_walls(mats):
    """
    Build the signature North Seal of the Vishanti Stained-Glass Window shrine
    (bx=0, by > +5.06) + twin arched stained-glass lancet windows + cutaway
    mahogany library wall bookcases packed with colorful tomes, exterior carved
    gold-trimmed paneling & candelabras along North, West, and East rims!
    """
    rng = random.Random(707)
    objs = []

    bm_mah_dk = bmesh.new()
    bm_mah = bmesh.new()
    bm_mah_w = bmesh.new()
    bm_mblk = bmesh.new()
    bm_gold = bmesh.new()
    bm_gold_b = bmesh.new()
    bm_brz = bmesh.new()
    bm_parch = bmesh.new()
    bm_flame = bmesh.new()
    glass_bms = {k: bmesh.new() for k in ("solar", "amber", "amethyst", "sapphire")}
    book_keys = ["book_crimson", "book_navy", "book_emerald", "book_ochre", "book_umber"]
    book_bms = [bmesh.new() for _ in book_keys]

    # =========================================================================
    # A. ICONIC CIRCULAR STAINED-GLASS SEAL OF THE VISHANTI WINDOW (bx=0, by>5.06)
    # =========================================================================
    wy = 5.48
    wz = 1.38
    win_r = 0.94  # ~1.88m stained-glass aperture, ~2.34m outer gold architrave!

    # Semi-circular stepped warm-mahogany sanctuary threshold apron (strictly by >= 5.08!)
    apron_pts = []
    for i in range(13):
        a = math.pi * i / 12.0
        apron_pts.append((-1.42 * math.cos(a), 5.44 - 0.34 * math.sin(a)))
    apron_pts.extend([(1.42, 5.66), (-1.42, 5.66)])
    bm_append_prism(bm_mah_w, apron_pts, -0.02, 0.088, bevel=0.008)
    apron_pts2 = []
    for i in range(13):
        a = math.pi * i / 12.0
        apron_pts2.append((-1.20 * math.cos(a), 5.48 - 0.24 * math.sin(a)))
    apron_pts2.extend([(1.20, 5.68), (-1.20, 5.68)])
    bm_append_prism(bm_mah, apron_pts2, 0.080, 0.150, bevel=0.008)
    # Curved antique-gold trim bar tracing the front edge of the sanctuary threshold step!
    apron_gold_pts = [Vector((-1.36 * math.cos(math.pi * i / 10.0), 5.44 - 0.32 * math.sin(math.pi * i / 10.0), 0.094)) for i in range(11)]
    bm_append_tube_path(bm_gold, apron_gold_pts, 0.014, segs=4)

    # Lower dado masonry plinth directly under the great circular window (z = 0.0 .. 0.44)
    bm_append_box(bm_mah_dk, (0.0, 5.56, 0.22), (2.48, 0.44, 0.44))
    bm_append_box(bm_gold, (0.0, 5.33, 0.415), (2.38, 0.048, 0.038))
    bm_append_box(bm_mah_w, (0.0, 5.36, 0.22), (1.88, 0.044, 0.28))
    bm_append_box(bm_gold, (0.0, 5.33, 0.22), (1.76, 0.026, 0.18))
    # Ornate rear exterior gold panel on North back of dado plinth
    bm_append_box(bm_gold, (0.0, 5.79, 0.22), (2.10, 0.024, 0.24))

    # Flanking lancet sanctuary wings (`bx in [-2.56..-1.14]` and `[+1.14..+2.56]`, height z = 0..1.92)
    for sx in (-1.0, 1.0):
        wx_wing = sx * 1.86
        bm_append_box(bm_mah_dk, (sx * 1.34, 5.58, 0.96), (0.40, 0.64, 1.92))
        bm_append_box(bm_mah_dk, (sx * 2.38, 5.58, 0.96), (0.42, 0.64, 1.92))
        bm_append_box(bm_mah_dk, (wx_wing, 5.58, 0.24), (0.68, 0.64, 0.48))
        bm_append_box(bm_mah_dk, (wx_wing, 5.58, 1.76), (0.68, 0.64, 0.34))
        bm_append_box(bm_gold, (sx * 2.54, 5.28, 0.96), (0.085, 0.095, 1.88))
        bm_append_box(bm_gold, (sx * 2.54, 5.88, 0.96), (0.085, 0.085, 1.88))
        bm_append_box(bm_gold, (wx_wing, 5.58, 1.91), (1.48, 0.72, 0.055))
        # Dark veined marble top coping slab capping each wing pier
        bm_append_box(bm_mblk, (wx_wing, 5.58, 1.98), (1.42, 0.66, 0.085))
        bm_append_box(bm_gold, (wx_wing, 5.24, 2.01), (1.44, 0.036, 0.028))
        bm_append_box(bm_gold, (wx_wing, 5.92, 2.01), (1.44, 0.036, 0.028))

        # Twin Fluted Black-Marble Sanctuary Columns flanking the great Vishanti circle (`bx = ±1.22, by = 5.24`)
        col_x = sx * 1.22
        col_y = 5.24
        bm_append_box(bm_gold, (col_x, col_y, 0.14), (0.30, 0.30, 0.14))
        bm_append_cyl(bm_gold, (col_x, col_y, 0.24), 0.145, 0.125, 0.08, segs=10)
        bm_append_cyl(bm_mblk, (col_x, col_y, 1.06), 0.118, 0.106, 1.56, segs=10)
        bm_append_cyl(bm_gold, (col_x, col_y, 1.84), 0.116, 0.156, 0.10, segs=10)
        bm_append_box(bm_gold, (col_x, col_y, 1.92), (0.31, 0.31, 0.07))

        # Flanking Arched 4-Tone Stained-Glass Lancet Window (`bx = ±1.86, by = 5.52`)
        _append_lancet_stained_glass_mosaic(
            glass_bms, wx_wing, 5.52, z_bot=0.50, z_spring=1.24, half_w=0.28, arch_h=0.34, thick=0.018,
        )
        bm_append_arched_frame_xz(bm_gold, wx_wing, 5.52, 0.48, 1.24, 0.275, 0.345, 0.048, 0.14, segs=8)
        # Proud gothic diamond-lattice brass mullions on BOTH sides of lancet glass (+20mm proud!)
        bm_append_rect_ribbon_xz(bm_brz, [(wx_wing, 0.49), (wx_wing, 1.57)], 5.52, 0.012, 0.028)
        for hz in (0.76, 1.04, 1.28):
            bm_append_rect_ribbon_xz(bm_brz, [(wx_wing - 0.27, hz), (wx_wing + 0.27, hz)], 5.52, 0.010, 0.028)
        for z0_d, z1_d in ((0.52, 1.02), (0.78, 1.28), (1.02, 1.44)):
            bm_append_rect_ribbon_xz(bm_brz, [(wx_wing - 0.25, z0_d), (wx_wing + 0.25, z1_d)], 5.52, 0.009, 0.026)
            bm_append_rect_ribbon_xz(bm_brz, [(wx_wing + 0.25, z0_d), (wx_wing - 0.25, z1_d)], 5.52, 0.009, 0.026)

    # Grand Circular Antique-Gold & Bronze Architrave Surround framing the Vishanti Window!
    rot_xz = rot_deg(pitch=90.0)
    bm_append_ring(bm_gold, (0.0, wy, wz), major_r=1.08, minor_r=0.118, rot_mat3=rot_xz, major_segs=28, minor_segs=7, aspect_z=2.1)
    bm_append_ring(bm_brz, (0.0, wy, wz), major_r=0.962, minor_r=0.046, rot_mat3=rot_xz, major_segs=28, minor_segs=5, aspect_z=2.6)
    for i in range(11):
        a = math.radians(15.0 + i * 15.0)
        bx_b = 1.15 * math.cos(a)
        bz_b = wz + 1.15 * math.sin(a)
        bm_append_sphere(bm_gold_b, (bx_b, wy - 0.145, bz_b), 0.032, u_segs=5, v_segs=4)
        bm_append_sphere(bm_gold_b, (bx_b, wy + 0.145, bz_b), 0.032, u_segs=5, v_segs=4)

    # 4-Tone Luminous Jewel-Mosaic Stained-Glass Disc (`thick = 0.018`, centered at `by = wy = 5.48`)
    _append_vishanti_stained_glass_mosaic(glass_bms, 0.0, wy, wz, radius=win_r, thick=0.018)

    # EXACT GEOMETRIC 4-CRESCENT SEAL OF THE VISHANTI BRASS MULLIONS (Proud +27mm on BOTH sides! Zero Z-fighting!)
    mull_hy = 0.036
    R = win_r - 0.01

    for rr, hw_m in ((R, 0.025), (0.58 * R, 0.017), (0.18 * R, 0.018)):
        pts_c = [(rr * math.cos(2.0 * math.pi * i / 28), wz + rr * math.sin(2.0 * math.pi * i / 28)) for i in range(29)]
        bm_append_rect_ribbon_xz(bm_brz, pts_c, wy, hw_m, mull_hy)

    # The 4 Bold Iconic Sweeping Concave Vishanti Crescents connecting N-E, E-S, S-W, W-N!
    for sx in (-1.0, 1.0):
        for sz in (-1.0, 1.0):
            acx = sx * 0.74 * R
            acz = sz * 0.74 * R
            arc_r = 0.785 * R
            base_ang = math.atan2(-acz, -acx)
            pts_arc = []
            for k in range(19):
                t = (k / 18.0) * 2.0 - 1.0
                ang = base_ang + t * 1.15
                px = acx + arc_r * math.cos(ang)
                pz = acz + arc_r * math.sin(ang)
                if math.hypot(px, pz) <= R + 0.015:
                    pts_arc.append((px, wz + pz))
            if len(pts_arc) >= 2:
                bm_append_rect_ribbon_xz(bm_brz, pts_arc, wy, 0.027, mull_hy + 0.005)
                bm_append_rect_ribbon_xz(bm_gold_b, pts_arc, wy - mull_hy - 0.004, 0.011, 0.008)
                bm_append_rect_ribbon_xz(bm_gold_b, pts_arc, wy + mull_hy + 0.004, 0.011, 0.008)

            # Secondary nested outer crescent scallop in each diagonal quadrant!
            acx2 = sx * 0.94 * R
            acz2 = sz * 0.94 * R
            arc_r2 = 0.62 * R
            pts_arc2 = []
            for k in range(15):
                t = (k / 14.0) * 2.0 - 1.0
                ang = base_ang + t * 1.05
                px = acx2 + arc_r2 * math.cos(ang)
                pz = acz2 + arc_r2 * math.sin(ang)
                if math.hypot(px, pz) <= R + 0.012:
                    pts_arc2.append((px, wz + pz))
            if len(pts_arc2) >= 2:
                bm_append_rect_ribbon_xz(bm_brz, pts_arc2, wy, 0.016, mull_hy)

    # 4 Cardinal + 4 Diagonal Brass Spokes completing the Sanctum Window Rose!
    for k in range(8):
        ang = k * math.pi / 4.0
        r_start = 0.17 * R if (k % 2 == 0) else 0.25 * R
        pts_sp = [
            (r_start * math.cos(ang), wz + r_start * math.sin(ang)),
            (R * math.cos(ang), wz + R * math.sin(ang)),
        ]
        bm_append_rect_ribbon_xz(bm_brz, pts_sp, wy, 0.014, mull_hy - 0.002)

    # =========================================================================
    # B. CUTAWAY MAHOGANY LIBRARY WALL BOOKCASES & CANDELABRAS (North, West, East)
    # =========================================================================
    wall_h = 1.44

    def add_north_bookcase_bay(xc, bay_w, has_candelabra=False):
        y_back = 5.66
        y_front = 5.14
        y_mid = (y_back + y_front) * 0.5
        bm_append_box(bm_mah_dk, (xc, y_back, wall_h * 0.5), (bay_w + 0.04, 0.14, wall_h))
        # Ornate exterior back-wall framed mahogany & antique-gold wainscoting panel (looks luxury from Back 3/4 view!)
        bm_append_box(bm_mah, (xc, y_back + 0.082, wall_h * 0.50), (bay_w - 0.18, 0.024, wall_h - 0.34))
        bm_append_box(bm_gold, (xc, y_back + 0.098, wall_h * 0.50 + (wall_h - 0.34) * 0.48), (bay_w - 0.16, 0.016, 0.024))
        bm_append_box(bm_gold, (xc, y_back + 0.098, wall_h * 0.50 - (wall_h - 0.34) * 0.48), (bay_w - 0.16, 0.016, 0.024))

        bm_append_box(bm_mah, (xc - bay_w * 0.5, y_mid, wall_h * 0.5), (0.12, 0.52, wall_h))
        bm_append_box(bm_mah, (xc + bay_w * 0.5, y_mid, wall_h * 0.5), (0.12, 0.52, wall_h))
        bm_append_box(bm_mah, (xc, y_mid + 0.02, 0.11), (bay_w, 0.48, 0.22))
        bm_append_box(bm_gold, (xc, y_front - 0.01, 0.22), (bay_w - 0.06, 0.026, 0.024))
        bm_append_arched_frame_xz(bm_mah_w, xc, y_front + 0.03, 0.22, 1.12, bay_w * 0.46, 0.22, 0.065, 0.08, segs=8)
        bm_append_box(bm_mah_dk, (xc, y_mid, wall_h - 0.07), (bay_w + 0.04, 0.52, 0.14))
        bm_append_box(bm_gold, (xc, y_front - 0.01, wall_h - 0.02), (bay_w + 0.04, 0.045, 0.036))

        if has_candelabra:
            bm_append_box(bm_mah_w, (xc, y_mid + 0.04, 0.34), (bay_w - 0.16, 0.38, 0.045))
            _add_candelabra(bm_gold_b, bm_parch, bm_flame, xc, y_mid - 0.02, 0.365, scale=1.18, yaw_deg=0.0)
            bm_append_box(bm_mah_w, (xc, y_mid + 0.04, 1.04), (bay_w - 0.14, 0.36, 0.038))
            _populate_book_row(book_bms, rng, xc - bay_w * 0.40, xc + bay_w * 0.40, y_mid + 0.06, 1.06, axis='X', depth=0.18, max_h=0.19, min_h=0.13)
        else:
            for sz in (0.24, 0.52, 0.80, 1.08):
                bm_append_box(bm_mah_w, (xc, y_mid + 0.04, sz), (bay_w - 0.14, 0.38, 0.036))
                _populate_book_row(book_bms, rng, xc - bay_w * 0.42, xc + bay_w * 0.42, y_mid + 0.05, sz + 0.018, axis='X', depth=0.20, max_h=0.22, min_h=0.15)

    for sx in (-1.0, 1.0):
        add_north_bookcase_bay(sx * 3.30, 1.38, has_candelabra=False)
        add_north_bookcase_bay(sx * 4.68, 1.24, has_candelabra=True)
        add_north_bookcase_bay(sx * 6.02, 1.32, has_candelabra=False)
        bm_append_box(bm_mblk, (sx * 4.82, 5.44, wall_h + 0.045), (4.64, 0.62, 0.088))
        bm_append_box(bm_gold, (sx * 4.82, 5.12, wall_h + 0.082), (4.66, 0.042, 0.026))
        bm_append_box(bm_gold, (sx * 4.82, 5.75, wall_h + 0.082), (4.66, 0.042, 0.026))

        # NW & NE Corner Celestial Showcase Alcoves (strictly outside |bx|>7.06 or by>5.06!)
        cor_x = sx * 7.06
        cor_y = 5.34
        bm_append_cyl(bm_mah_w, (cor_x, cor_y, 0.36), 0.24, 0.22, 0.72, segs=8)
        bm_append_cyl(bm_gold, (cor_x, cor_y, 0.73), 0.24, 0.24, 0.028, segs=8)
        bm_append_cyl(bm_gold, (cor_x, cor_y, 0.80), 0.08, 0.04, 0.12, segs=7)
        bm_append_ring(bm_gold_b, (cor_x, cor_y, 0.98), 0.14, 0.014, rot_deg(pitch=75.0, yaw=sx * 45.0), major_segs=12, minor_segs=4)
        bm_append_ring(bm_gold, (cor_x, cor_y, 0.98), 0.12, 0.012, rot_deg(pitch=25.0, roll=60.0), major_segs=12, minor_segs=4)
        bm_append_sphere(bm_brz, (cor_x, cor_y, 0.98), 0.055, u_segs=6, v_segs=5)

    def add_side_bookcase_bay(side_x, yc, bay_len, h_wall, n_shelves=4, has_candelabra=False, has_relic_shield=False):
        x_back = side_x * 7.62
        x_front = side_x * 7.12
        x_mid = (x_back + x_front) * 0.5
        inward = -side_x

        bm_append_box(bm_mah_dk, (x_back, yc, h_wall * 0.5), (0.14, bay_len + 0.04, h_wall))
        # Exterior ornate mahogany & antique-gold framed wainscoting panel facing outward!
        if h_wall >= 0.45:
            bm_append_box(bm_mah, (x_back + side_x * 0.082, yc, h_wall * 0.50), (0.024, bay_len - 0.22, h_wall - 0.24))
            bm_append_box(bm_gold, (x_back + side_x * 0.098, yc, h_wall - 0.12), (0.016, bay_len - 0.18, 0.024))
            bm_append_box(bm_gold, (x_back + side_x * 0.098, yc, 0.12), (0.016, bay_len - 0.18, 0.024))

        bm_append_box(bm_mah, (x_mid, yc - bay_len * 0.5, h_wall * 0.5), (0.50, 0.12, h_wall))
        bm_append_box(bm_mah, (x_mid, yc + bay_len * 0.5, h_wall * 0.5), (0.50, 0.12, h_wall))
        bm_append_box(bm_mah, (x_mid + side_x * 0.02, yc, 0.10), (0.46, bay_len, 0.20))
        bm_append_box(bm_mah_dk, (x_mid, yc, h_wall - 0.06), (0.50, bay_len + 0.04, 0.12))
        bm_append_box(bm_mblk, (x_mid + side_x * 0.02, yc, h_wall + 0.042), (0.56, bay_len + 0.08, 0.084))
        bm_append_box(bm_gold, (x_front + inward * 0.01, yc, h_wall + 0.076), (0.042, bay_len + 0.08, 0.026))
        bm_append_box(bm_gold, (x_back + side_x * 0.06, yc, h_wall + 0.076), (0.042, bay_len + 0.08, 0.026))

        if has_candelabra:
            bm_append_box(bm_mah_w, (x_mid, yc, 0.34), (0.36, bay_len - 0.16, 0.04))
            _add_candelabra(bm_gold_b, bm_parch, bm_flame, x_mid + inward * 0.04, yc, 0.36, scale=1.08, yaw_deg=90.0 * side_x)
            if h_wall > 1.2:
                bm_append_box(bm_mah_w, (x_mid, yc, 1.02), (0.34, bay_len - 0.14, 0.036))
                _populate_book_row(book_bms, rng, yc - bay_len * 0.40, yc + bay_len * 0.40, x_mid + side_x * 0.04, 1.04, axis='Y', depth=0.18, max_h=0.19, min_h=0.13)
        else:
            z_span = h_wall - 0.36
            for si in range(n_shelves):
                sz = 0.21 + si * (z_span / max(1, n_shelves))
                bm_append_box(bm_mah_w, (x_mid, yc, sz), (0.36, bay_len - 0.14, 0.034))
                if has_relic_shield and si == n_shelves - 2:
                    bm_append_box(bm_gold, (x_mid + inward * 0.02, yc, sz + 0.16), (0.04, 0.24, 0.28))
                    bm_append_box(bm_mblk, (x_mid + inward * 0.045, yc, sz + 0.16), (0.025, 0.17, 0.21))
                    bm_append_box(bm_gold_b, (x_mid + inward * 0.062, yc, sz + 0.16), (0.018, 0.08, 0.12))
                else:
                    _populate_book_row(
                        book_bms, rng, yc - bay_len * 0.41, yc + bay_len * 0.41,
                        x_mid + side_x * 0.04, sz + 0.017, axis='Y', depth=0.18,
                        max_h=min(0.20, (z_span / max(1, n_shelves)) * 0.78),
                        min_h=min(0.14, (z_span / max(1, n_shelves)) * 0.56),
                    )

    # WEST CUTAWAY WALL (matching concept art's graceful N->S step-down!)
    add_side_bookcase_bay(-1.0,  3.75, 2.38, wall_h, n_shelves=4, has_candelabra=True)
    add_side_bookcase_bay(-1.0,  0.50, 3.30, 1.62, n_shelves=4, has_candelabra=False)
    add_side_bookcase_bay(-1.0, -2.50, 2.50, 0.58, n_shelves=2, has_candelabra=False)
    bm_append_box(bm_mah_dk, (-7.38, -4.36, 0.02), (0.52, 1.24, 0.18))
    bm_append_box(bm_mblk, (-7.38, -4.36, 0.115), (0.56, 1.26, 0.045))
    bm_append_box(bm_gold, (-7.11, -4.36, 0.132), (0.042, 1.26, 0.024))

    # EAST CUTAWAY WALL (tall bookcase backing behind East balcony + low SE bookcase!)
    add_side_bookcase_bay( 1.0,  3.25, 3.35, wall_h, n_shelves=4, has_candelabra=True)
    add_side_bookcase_bay( 1.0, -0.40, 3.40, 1.62, n_shelves=4, has_candelabra=False, has_relic_shield=True)
    add_side_bookcase_bay( 1.0, -3.55, 2.65, 0.50, n_shelves=2, has_candelabra=False)

    objs.append(bm_to_obj(bm_mah_dk, "Backdrop_WallMahoganyDark", mats["mahogany_dark"]))
    objs.append(bm_to_obj(bm_mah, "Backdrop_WallMahogany", mats["mahogany"]))
    objs.append(bm_to_obj(bm_mah_w, "Backdrop_WallMahoganyWarm", mats["mahogany_warm"]))
    objs.append(bm_to_obj(bm_mblk, "Backdrop_WallMarbleBlack", mats["marble_black"]))
    objs.append(bm_to_obj(bm_gold, "Backdrop_WindowAndWallGold", mats["gold"]))
    objs.append(bm_to_obj(bm_gold_b, "Backdrop_VishantiGoldBeads", mats["gold_bright"]))
    objs.append(bm_to_obj(bm_brz, "Backdrop_VishantiMullions", mats["bronze"]))
    objs.append(bm_to_obj(bm_parch, "Backdrop_Candles", mats["parchment"]))
    objs.append(bm_to_obj(bm_flame, "Backdrop_CandleFlames", mats["candle_flame"]))
    for gkey, gmat_k in (("solar", "glass_solar"), ("amber", "glass_amber"), ("amethyst", "glass_amethyst"), ("sapphire", "glass_sapphire")):
        objs.append(bm_to_obj(glass_bms[gkey], f"Backdrop_Glass_{gkey}", mats[gmat_k]))
    for key, b_bm in zip(book_keys, book_bms):
        objs.append(bm_to_obj(b_bm, f"Backdrop_Books_{key}", mats[key]))
    return objs


# ---------------------------------------------------------------------------
# 4. Twin Elevated Mahogany Sky-Balconies & Twin White-Marble Astral Daises
# ---------------------------------------------------------------------------

def build_elevated_balconies_and_daises(mats):
    """
    1. Twin Elevated Mahogany Library Sky-Balconies at (2,3..5) and (11,4..6):
       - Carved turned mahogany support columns, fascia moldings & antique-gold trim.
       - Warm mahogany balustrades along outer edges (`>= 0.44m` from tile centers!)
         with turned spindle balusters, newel posts, brass finials & top handrails.
       - Graceful flared mahogany staircases descending onto (2,6) and (11,3).
    2. Twin Staggered Sunlit Carrara White-Marble Central Astral Daises at (6,4) & (7,5):
       - Bright ivory Carrara marble stepped plinth wraps (+14mm proud, zero Z-fighting!)
         with crisp stepped classical base moldings & gold waist fillets.
       - Clean 4-step broad Carrara white-marble staircases with flanking stepped cheek
         curbs & gold tread trims descending smoothly onto clear tiles (6,3) & (7,6)!
    """
    objs = []
    z_gnd = elev_z(0)   # -0.008
    z_elev = elev_z(1)  #  0.442

    bm_mah_dk = bmesh.new()
    bm_mah = bmesh.new()
    bm_mah_w = bmesh.new()
    bm_gold = bmesh.new()
    bm_mwhite = bmesh.new()
    bm_mshade = bmesh.new()

    def add_balustrade_run(p0, p1, z_deck, rail_h=0.25, n_spindles=5):
        v0, v1 = Vector((p0[0], p0[1], z_deck)), Vector((p1[0], p1[1], z_deck))
        d = v1 - v0
        ln = d.length
        if ln < 0.05:
            return
        mid = (v0 + v1) * 0.5
        ang = math.atan2(d.y, d.x)
        rm = rot_deg(yaw=math.degrees(ang))
        bm_append_box(bm_mah_dk, mid + Vector((0, 0, 0.022)), (ln, 0.042, 0.036), rm)
        bm_append_box(bm_mah_w, mid + Vector((0, 0, rail_h)), (ln + 0.02, 0.052, 0.040), rm)
        for i in range(1, n_spindles + 1):
            t = i / float(n_spindles + 1)
            sp = v0.lerp(v1, t)
            bm_append_cyl(bm_mah_w, sp + Vector((0, 0, rail_h * 0.5)), 0.015, 0.012, rail_h - 0.03, segs=5)

    def add_newel_post(px, py, z_deck, h=0.28):
        bm_append_box(bm_mah_dk, (px, py, z_deck + h * 0.5), (0.068, 0.068, h))
        bm_append_box(bm_mah_w, (px, py, z_deck + h + 0.012), (0.082, 0.082, 0.024))
        bm_append_sphere(bm_gold, (px, py, z_deck + h + 0.042), 0.026, u_segs=6, v_segs=4)

    def add_balcony_stair_assembly(tag, bx, by_edge, stair_dir, z_low, z_high):
        sign_out = -1.0 if stair_dir == '+Y' else 1.0
        run = 0.42
        steps = 5
        width = 0.78
        yc = by_edge + sign_out * (run * 0.5)

        objs.extend(build_sculpted_staircase(
            f"Balconies_{tag}_Stairs", bx, yc, z_low, z_high, stair_dir,
            width=width, mat=mats["mahogany"], steps=steps, run=run,
            side_curbs=True, curb_mat=mats["mahogany_dark"],
        ))

        step_d = run / steps
        step_h = (z_high - z_low) / steps
        for i in range(steps):
            y_lip = by_edge + sign_out * (run - i * step_d)
            zs = z_low + (i + 1) * step_h
            bm_append_box(bm_gold, (bx, y_lip - sign_out * 0.008, zs - 0.002), (width - 0.01, 0.022, 0.016))

        y_foot = by_edge + sign_out * (run + 0.045)
        bm_append_box(bm_mah_w, (bx, y_foot, z_low + 0.032), (width + 0.14, 0.09, 0.064))

        for sx in (-1.0, 1.0):
            rx = bx + sx * (width * 0.5 + 0.042)
            p_top = Vector((rx, by_edge, z_high + 0.25))
            p_mid = Vector((rx + sx * 0.018, by_edge + sign_out * (run * 0.55), (z_low + z_high) * 0.5 + 0.24))
            p_bot = Vector((rx + sx * 0.055, by_edge + sign_out * (run + 0.03), z_low + 0.26))
            bm_append_tube_path(bm_mah_w, [p_top, p_mid, p_bot], 0.022, segs=5)
            add_newel_post(p_bot.x, p_bot.y, z_low, h=0.26)
            for k in (1, 2, 3):
                t = k / 4.0
                sp_x = rx + sx * (0.04 * t)
                sp_y = by_edge + sign_out * (run * t)
                z_st = z_high - (z_high - z_low) * t
                bm_append_cyl(bm_mah_w, (sp_x, sp_y, z_st + 0.125), 0.013, 0.011, 0.25, segs=5)

    balc_defs = [
        ("West", -4.5, -1.0, 2.0,  1.0, -1.0, "+Y"),
        ("East",  4.5, -2.0, 1.0, -1.0,  1.0, "-Y"),
    ]
    for tag, bcx, y0, y1, inner_sx, stair_y_sign, stair_dir in balc_defs:
        y_mid = (y0 + y1) * 0.5
        y_stair = y0 if stair_y_sign < 0 else y1
        y_closed = y1 if stair_y_sign < 0 else y0

        bm_append_box(bm_mah_dk, (bcx + inner_sx * 0.495, y_mid, z_elev - 0.048), (0.042, 3.04, 0.072))
        bm_append_box(bm_mah_dk, (bcx - inner_sx * 0.495, y_mid, z_elev - 0.048), (0.042, 3.04, 0.072))
        bm_append_box(bm_gold, (bcx + inner_sx * 0.514, y_mid, z_elev - 0.048), (0.016, 3.06, 0.022))
        bm_append_box(bm_gold, (bcx - inner_sx * 0.514, y_mid, z_elev - 0.048), (0.016, 3.06, 0.022))

        for sy_col in (y0 + 0.06, y0 + 1.00, y0 + 2.00, y1 - 0.06):
            for sx_col in (-0.455, 0.455):
                px = bcx + sx_col
                bm_append_box(bm_mah_dk, (px, sy_col, z_gnd + 0.045), (0.11, 0.11, 0.09))
                bm_append_cyl(bm_mah_w, (px, sy_col, (z_gnd + z_elev) * 0.5), 0.044, 0.038, z_elev - z_gnd - 0.12, segs=7)
                bm_append_box(bm_gold, (px, sy_col, z_elev - 0.095), (0.115, 0.115, 0.032))

        x_in = bcx + inner_sx * 0.468
        x_out = bcx - inner_sx * 0.468
        for x_rail in (x_in, x_out):
            for seg_y in (y0, y0 + 1.0, y0 + 2.0):
                add_balustrade_run((x_rail, seg_y + 0.04), (x_rail, seg_y + 0.96), z_elev, rail_h=0.25, n_spindles=5)
            for np_y in (y0 + 0.03, y0 + 1.0, y0 + 2.0, y1 - 0.03):
                add_newel_post(x_rail, np_y, z_elev, h=0.27)

        y_end = y_closed - (0.032 if y_closed > y_mid else -0.032)
        add_balustrade_run((x_out, y_end), (x_in, y_end), z_elev, rail_h=0.25, n_spindles=4)

        add_balcony_stair_assembly(tag, bcx, y_stair, stair_dir, z_gnd, z_elev)

    # =========================================================================
    # TWIN STAGGERED CARRARA WHITE-MARBLE CENTRAL ASTRAL DAISES ((6,4) & (7,5))
    # =========================================================================
    dais_defs = [
        ("NW", -0.5,  0.5,  1.0, "-Y"),  # stairs descend +Y onto (6,3)
        ("SE",  0.5, -0.5, -1.0, "+Y"),  # stairs descend -Y onto (7,6)
    ]
    for tag, dcx, dcy, out_sy, climb_dir in dais_defs:
        # Bright warm Carrara white-marble plinth casing (+14mm proud, zero Z-fighting!)
        h_fasc = z_elev - z_gnd - 0.014
        z_fmid = z_gnd + h_fasc * 0.5
        bm_append_box(bm_mwhite, (dcx, dcy, z_fmid), (1.028, 1.028, h_fasc))
        # Classical 2-tier stepped marble base socle (protrudes <= 52mm -> 448mm clear to adjacent tile center!)
        bm_append_box(bm_mshade, (dcx, dcy, z_gnd + 0.046), (1.104, 1.104, 0.092))
        bm_append_box(bm_mwhite, (dcx, dcy, z_gnd + 0.124), (1.068, 1.068, 0.068))
        # Classical marble upper cornice band + recessed antique-gold fillet inlay
        bm_append_box(bm_mwhite, (dcx, dcy, z_elev - 0.042), (1.072, 1.072, 0.052))
        bm_append_box(bm_gold, (dcx, dcy, z_elev - 0.086), (1.054, 1.054, 0.022))

        # Broad 4-step Carrara white-marble staircase descending cleanly onto (6,3) / (7,6)!
        run_m = 0.44
        stair_yc = dcy + out_sy * (0.50 + run_m * 0.5)
        objs.extend(build_sculpted_staircase(
            f"Daises_{tag}_MarbleStairs", dcx, stair_yc, z_gnd, z_elev, climb_dir,
            width=0.86, mat=mats["marble_white"], steps=4, run=run_m,
            side_curbs=True, curb_mat=mats["marble_white_shade"],
        ))
        # Crisp antique-gold stair nosing fillets & stepped marble flank trims (NEVER blocking center treads!)
        step_d = run_m / 4.0
        step_h = (z_elev - z_gnd) / 4.0
        for i in range(4):
            y_lip = dcy + out_sy * (0.50 + run_m - i * step_d)
            zs = z_gnd + (i + 1) * step_h
            bm_append_box(bm_gold, (dcx, y_lip - out_sy * 0.008, zs - 0.004), (0.84, 0.016, 0.012))
        for sx in (-1.0, 1.0):
            bm_append_box(bm_gold, (dcx + sx * 0.465, stair_yc, z_gnd + 0.028), (0.022, run_m + 0.04, 0.022))

    objs.append(bm_to_obj(bm_mah_dk, "Balconies_MahoganyDark", mats["mahogany_dark"]))
    objs.append(bm_to_obj(bm_mah, "Balconies_Mahogany", mats["mahogany"]))
    objs.append(bm_to_obj(bm_mah_w, "Balconies_MahoganyWarm", mats["mahogany_warm"]))
    objs.append(bm_to_obj(bm_gold, "Balconies_GoldTrim", mats["gold"]))
    objs.append(bm_to_obj(bm_mwhite, "Daises_CarraraMarble", mats["marble_white"]))
    objs.append(bm_to_obj(bm_mshade, "Daises_CarraraShade", mats["marble_white_shade"]))
    return objs


# ---------------------------------------------------------------------------
# 5. Blocking Landmarks: 3 Sling-Ring Portals & 3 Floating Amethyst Spires
# ---------------------------------------------------------------------------

def build_blocking_landmarks(mats):
    """
    All 6 Blocking Landmarks stay strictly inside their assigned 1x1 tile (`<= 0.48m` half-extent!):
      - (4,2), (9,7), (6,6): 3 Spinning Golden Multiverse Sling-Ring Portals
        (ornate bronze/gold circular cradles + hollow blazing white-gold & orange-amber
         spark rings + 14 dynamic flying tangential spark trails + sheer inner vortex ring!)
      - (4,7), (9,2), (7,3): 3 Floating Violet-Amethyst & Gold Astral Crystal Relic Spires
        (dark-marble & antique-gold stepped plinths + radiant violet levitation pads +
         rich jewel-violet faceted double-terminated amethyst crystal spires + satellite
         shards + twin bold tilted burnished-gold mystic halo rings!)
    """
    objs = []
    z_gnd = elev_z(0)

    bm_brz = bmesh.new()
    bm_gold = bmesh.new()
    bm_gold_b = bmesh.new()
    bm_mblk = bmesh.new()
    bm_pcore = bmesh.new()
    bm_pspark = bmesh.new()
    bm_pswirl = bmesh.new()
    bm_cvio = bmesh.new()
    bm_ccore = bmesh.new()
    bm_caura = bmesh.new()

    # =========================================================================
    # A. 3 SPINNING GOLDEN MULTIVERSE SLING-RING PORTALS: (4,2), (9,7), (6,6)
    # =========================================================================
    portal_yaws = {
        (4, 2): -28.0,
        (9, 7):  32.0,
        (6, 6): -18.0,
    }
    for gx, gy in PORTAL_TILES:
        cx, cy = tile_xy(gx, gy, W, H)
        yaw = portal_yaws[(gx, gy)]
        rm_yaw = rot_deg(yaw=yaw)
        rm_ring = rm_yaw @ rot_deg(pitch=90.0)
        z_ring = z_gnd + 0.62
        r_ring = 0.365

        # 1. Ornate Tiered Bronze & Antique-Gold Circular Pedestal Cradle (`r <= 0.36m`)
        bm_append_cyl(bm_brz, (cx, cy, z_gnd + 0.032), 0.360, 0.320, 0.064, segs=14)
        bm_append_cyl(bm_gold, (cx, cy, z_gnd + 0.078), 0.300, 0.250, 0.036, segs=14)
        bm_append_cyl(bm_brz, (cx, cy, z_gnd + 0.125), 0.240, 0.205, 0.062, segs=12)
        bm_append_ring(bm_gold_b, (cx, cy, z_gnd + 0.148), 0.230, 0.017, None, major_segs=14, minor_segs=4)
        for k in range(4):
            a = math.radians(yaw + 45.0 + k * 90.0)
            bm_append_box(
                bm_gold,
                (cx + 0.325 * math.cos(a), cy + 0.325 * math.sin(a), z_gnd + 0.042),
                (0.08, 0.065, 0.068),
                rot_deg(yaw=math.degrees(a)),
            )
        for side_s in (-1.0, 1.0):
            arm_pts = []
            for k in range(5):
                ang = math.radians(-90.0 + side_s * (15.0 + k * 11.5))
                lp = Vector(((r_ring + 0.035) * math.cos(ang), 0.0, (r_ring + 0.035) * math.sin(ang)))
                arm_pts.append(Vector((cx, cy, z_ring)) + rm_yaw @ lp)
            bm_append_tube_path(bm_gold, arm_pts, [0.028, 0.024, 0.020, 0.017, 0.013], segs=5)

        # 2. Hollow Blazing Golden-Orange Sling-Ring Halo (crisp luminous core + fiery outer spark torus!)
        bm_append_ring(bm_pcore, (cx, cy, z_ring), r_ring - 0.014, 0.022, rm_ring, major_segs=22, minor_segs=5)
        bm_append_ring(bm_pspark, (cx, cy, z_ring), r_ring + 0.014, 0.034, rm_ring, major_segs=22, minor_segs=5)

        # 3. 14 Dynamic Curved Tangential Flying Spark Trails spinning off the outer rim!
        n_sparks = 14
        for si in range(n_sparks):
            ang = 2.0 * math.pi * si / n_sparks
            ca, sa = math.cos(ang), math.sin(ang)
            tx, tz = -sa, ca
            y_jit = 0.042 * math.sin(si * 2.5)
            r0 = r_ring + 0.010
            p0 = Vector((r0 * ca, y_jit * 0.35, r0 * sa))
            p1 = Vector(((r0 + 0.052) * ca + tx * 0.072, y_jit, (r0 + 0.052) * sa + tz * 0.072))
            p2 = Vector(((r0 + 0.088) * ca + tx * 0.145, y_jit * 1.4, (r0 + 0.088) * sa + tz * 0.145))
            pts_w = []
            for lp in (p0, p1, p2):
                wp = Vector((cx, cy, z_ring)) + rm_yaw @ lp
                dx_c = max(-0.46, min(0.46, wp.x - cx))
                dy_c = max(-0.46, min(0.46, wp.y - cy))
                pts_w.append(Vector((cx + dx_c, cy + dy_c, max(z_gnd + 0.16, wp.z))))
            dst = bm_pcore if (si % 3 == 0) else bm_pspark
            bm_append_tube_path(dst, pts_w, [0.016, 0.010, 0.003], segs=4)

        # 4. Open Translucent Inner Fiery Halo Ring (keeps center dramatically hollow like Doctor Strange's portal!)
        bm_append_ring(bm_pswirl, (cx, cy, z_ring), r_ring - 0.068, 0.052, rm_ring, major_segs=18, minor_segs=4, aspect_z=0.18)

    # =========================================================================
    # B. 3 FLOATING VIOLET-AMETHYST & GOLD ASTRAL CRYSTAL SPIRES: (4,7), (9,2), (7,3)
    # =========================================================================
    for idx, (gx, gy) in enumerate(CRYSTAL_TILES):
        cx, cy = tile_xy(gx, gy, W, H)

        # 1. Carved Stepped Obsidian-Marble & Antique-Gold Plinth (`z = -0.008 .. 0.35`, width <= 0.62m)
        bm_append_box(bm_mblk, (cx, cy, z_gnd + 0.038), (0.62, 0.62, 0.076))
        bm_append_box(bm_gold, (cx, cy, z_gnd + 0.086), (0.56, 0.56, 0.028))
        bm_append_box(bm_mblk, (cx, cy, z_gnd + 0.205), (0.46, 0.46, 0.215))
        for sx in (-1.0, 1.0):
            for sy in (-1.0, 1.0):
                bm_append_box(bm_gold, (cx + sx * 0.228, cy + sy * 0.228, z_gnd + 0.205), (0.056, 0.056, 0.218))
        for side_s in (-1.0, 1.0):
            bm_append_box(bm_gold, (cx + side_s * 0.244, cy, z_gnd + 0.205), (0.020, 0.14, 0.14), rot_deg(pitch=45.0))
            bm_append_box(bm_gold, (cx, cy + side_s * 0.244, z_gnd + 0.205), (0.14, 0.020, 0.14), rot_deg(roll=45.0))
        bm_append_box(bm_gold, (cx, cy, z_gnd + 0.326), (0.54, 0.54, 0.036))
        bm_append_box(bm_mblk, (cx, cy, z_gnd + 0.354), (0.46, 0.46, 0.022))
        bm_append_box(bm_ccore, (cx, cy, z_gnd + 0.372), (0.34, 0.34, 0.016))

        # 2. Hovering Rich Jewel-Violet Faceted Double-Terminated Amethyst Crystal Spire (`z = 0.44 .. 1.18`)!
        z_c_bot = z_gnd + 0.44
        z_c_mid = z_gnd + 0.78
        z_c_top = z_gnd + 1.18
        rot_c = rot_deg(yaw=15.0 + idx * 24.0)

        bm_append_cyl(bm_cvio, (cx, cy, (z_c_bot + z_c_mid) * 0.5), 0.018, 0.172, z_c_mid - z_c_bot, rot_c, segs=6)
        bm_append_cyl(bm_cvio, (cx, cy, (z_c_mid + z_c_top) * 0.5), 0.172, 0.008, z_c_top - z_c_mid, rot_c, segs=6)
        # Subtle glowing orchid-violet inner heart crystal peek (keeps spire deeply royal amethyst!)
        bm_append_cyl(bm_ccore, (cx, cy, z_c_mid + 0.02), 0.068, 0.006, 0.30, rot_deg(yaw=45.0 + idx * 24.0), segs=3)

        # 4 Smaller Faceted Amethyst Satellite Crystal Shards orbiting around the main spire!
        for k in range(4):
            a = math.radians(30.0 + k * 90.0 + idx * 18.0)
            sr = 0.215
            sx_p = cx + sr * math.cos(a)
            sy_p = cy + sr * math.sin(a)
            sz_p = z_gnd + 0.62 + 0.08 * (k % 2)
            tilt_rm = rot_deg(pitch=14.0 * math.sin(a), roll=-14.0 * math.cos(a), yaw=math.degrees(a))
            bm_append_cyl(bm_cvio, (sx_p, sy_p, sz_p - 0.06), 0.006, 0.044, 0.12, tilt_rm, segs=5)
            bm_append_cyl(bm_cvio, (sx_p, sy_p, sz_p + 0.06), 0.044, 0.004, 0.12, tilt_rm, segs=5)

        # Ethereal translucent violet levitation energy aura linking plinth pad to hovering crystal
        bm_append_cyl(bm_caura, (cx, cy, z_gnd + 0.52), 0.14, 0.055, 0.26, None, segs=8, cap_ends=False)

        # 3. Twin Bold Tilted Concentric Floating Burnished-Gold Mystic Halo Rings!
        bm_append_ring(bm_gold_b, (cx, cy, z_c_mid), 0.295, 0.017, rot_deg(pitch=28.0, roll=22.0, yaw=idx * 40.0), major_segs=18, minor_segs=5)
        bm_append_ring(bm_gold, (cx, cy, z_c_mid + 0.02), 0.245, 0.014, rot_deg(pitch=-32.0, roll=-18.0, yaw=30.0 + idx * 40.0), major_segs=18, minor_segs=5)
        rm_o = rot_deg(pitch=28.0, roll=22.0, yaw=idx * 40.0)
        for k in range(4):
            a = k * math.pi * 0.5
            rp = Vector((cx, cy, z_c_mid)) + rm_o @ Vector((0.295 * math.cos(a), 0.295 * math.sin(a), 0.0))
            bm_append_sphere(bm_gold_b, rp, 0.025, u_segs=5, v_segs=4)

    objs.append(bm_to_obj(bm_brz, "Landmarks_BronzeCradles", mats["bronze"]))
    objs.append(bm_to_obj(bm_gold, "Landmarks_GoldTrim", mats["gold"]))
    objs.append(bm_to_obj(bm_gold_b, "Landmarks_GoldBright", mats["gold_bright"]))
    objs.append(bm_to_obj(bm_mblk, "Landmarks_MarblePlinths", mats["marble_black"]))
    objs.append(bm_to_obj(bm_pcore, "Landmarks_PortalCore", mats["portal_core"], smooth=True))
    objs.append(bm_to_obj(bm_pspark, "Landmarks_PortalSparks", mats["portal_spark"], smooth=True))
    objs.append(bm_to_obj(bm_pswirl, "Landmarks_PortalSwirl", mats["portal_swirl"], smooth=True))
    objs.append(bm_to_obj(bm_cvio, "Landmarks_AmethystSpires", mats["crystal_violet"]))
    objs.append(bm_to_obj(bm_ccore, "Landmarks_AmethystCores", mats["crystal_core"]))
    objs.append(bm_to_obj(bm_caura, "Landmarks_AmethystAura", mats["crystal_aura"], smooth=True))
    return objs


# ---------------------------------------------------------------------------
# 6. 12 Rim-Clustered Sanctum Hindering Cover Tiles (z <= 0.34, center r >= 0.30!)
# ---------------------------------------------------------------------------

def build_hindering_cover(mats):
    """
    All 12 Hindering Cover tiles stay strictly:
      - Height <= 0.335m above elev_z(0) (contract <= 0.340m)
      - Tile center radius >= 0.300m completely clear (contract >= 0.280m)
      - Outer footprint <= 0.475m half-extent inside tile
    """
    rng = random.Random(919)
    objs = []
    z0 = elev_z(0)  # -0.008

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
    book_keys = ["book_crimson", "book_navy", "book_emerald", "book_ochre", "book_umber"]
    book_bms = [bmesh.new() for _ in book_keys]

    def add_mini_bookcase(cx, cy, edge_dir):
        bh = 0.325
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
            bm_append_box(bm_mah_w, (px - bw * 0.47, py, z0 + bh * 0.5), (0.034, bd, bh))
            bm_append_box(bm_mah_w, (px + bw * 0.47, py, z0 + bh * 0.5), (0.034, bd, bh))
            bm_append_box(bm_mah, (px, py, z0 + 0.024), (bw, bd, 0.048))
            bm_append_box(bm_mah_w, (px, py, z0 + 0.165), (bw - 0.04, bd - 0.01, 0.022))
            bm_append_box(bm_mah_w, (px, py, z0 + bh - 0.016), (bw + 0.02, bd + 0.012, 0.032))
            bm_append_box(bm_gold_b, (px, py + in_dy * 4.6, z0 + bh - 0.016), (bw, 0.014, 0.016))
            for sz in (z0 + 0.048, z0 + 0.176):
                _populate_book_row(book_bms, rng, px - bw * 0.42, px + bw * 0.42, py + in_dy * 0.8, sz, axis='X', depth=0.095, max_h=0.108, min_h=0.078, min_w=0.054, max_w=0.088)
        else:
            bm_append_box(bm_mah_dk, (px - in_dx * 3.0, py, z0 + bh * 0.5), (0.026, bw, bh))
            bm_append_box(bm_mah_w, (px, py - bw * 0.47, z0 + bh * 0.5), (bd, 0.034, bh))
            bm_append_box(bm_mah_w, (px, py + bw * 0.47, z0 + bh * 0.5), (bd, 0.034, bh))
            bm_append_box(bm_mah, (px, py, z0 + 0.024), (bd, bw, 0.048))
            bm_append_box(bm_mah_w, (px, py, z0 + 0.165), (bd - 0.01, bw - 0.04, 0.022))
            bm_append_box(bm_mah_w, (px, py, z0 + bh - 0.016), (bd + 0.012, bw + 0.02, 0.032))
            bm_append_box(bm_gold_b, (px + in_dx * 4.6, py, z0 + bh - 0.016), (0.014, bw, 0.016))
            for sz in (z0 + 0.048, z0 + 0.176):
                _populate_book_row(book_bms, rng, py - bw * 0.42, py + bw * 0.42, px + in_dx * 0.8, sz, axis='Y', depth=0.095, max_h=0.108, min_h=0.078, min_w=0.054, max_w=0.088)

    def add_orb_table(cx, cy, corner_sx, corner_sy, orb_color="cyan"):
        px = cx + corner_sx * 0.355
        py = cy + corner_sy * 0.355
        bm_append_box(bm_mah_dk, (px, py, z0 + 0.016), (0.19, 0.19, 0.032))
        bm_append_box(bm_mah, (px, py, z0 + 0.105), (0.15, 0.15, 0.165))
        bm_append_box(bm_crim, (px, py, z0 + 0.145), (0.208, 0.208, 0.108))
        bm_append_box(bm_gold_b, (px, py, z0 + 0.094), (0.218, 0.218, 0.018))
        bm_append_ring(bm_gold_b, (px, py, z0 + 0.208), 0.048, 0.010, None, major_segs=10, minor_segs=4)
        dst_orb = bm_cyan if orb_color == "cyan" else bm_vio
        bm_append_sphere(dst_orb, (px, py, z0 + 0.266), 0.062, u_segs=9, v_segs=6)

    def add_armillary_astrolabe(cx, cy, corner_sx, corner_sy):
        px = cx + corner_sx * 0.358
        py = cy + corner_sy * 0.358
        bm_append_cyl(bm_mblk, (px, py, z0 + 0.022), 0.096, 0.078, 0.044, segs=8)
        bm_append_cyl(bm_gold, (px, py, z0 + 0.088), 0.022, 0.016, 0.092, segs=6)
        bm_append_cyl(bm_gold, (px, py, z0 + 0.136), 0.044, 0.020, 0.024, segs=6)
        z_sp = z0 + 0.228
        bm_append_ring(bm_gold_b, (px, py, z_sp), 0.096, 0.010, rot_deg(pitch=90.0, yaw=20.0), major_segs=12, minor_segs=4)
        bm_append_ring(bm_gold, (px, py, z_sp), 0.086, 0.009, rot_deg(pitch=90.0, yaw=110.0), major_segs=12, minor_segs=4)
        bm_append_ring(bm_gold_b, (px, py, z_sp), 0.078, 0.009, rot_deg(pitch=24.0, roll=16.0), major_segs=12, minor_segs=4)
        bm_append_cyl(bm_gold, (px, py, z_sp), 0.006, 0.006, 0.19, rot_deg(pitch=22.0, roll=-14.0), segs=4)
        bm_append_sphere(bm_gold_b, (px, py, z_sp), 0.029, u_segs=6, v_segs=4)

    def add_grimoire_lectern(cx, cy, corner_sx, corner_sy, yaw_deg=0.0):
        px = cx + corner_sx * 0.355
        py = cy + corner_sy * 0.355
        rm = rot_deg(yaw=yaw_deg)
        bm_append_box(bm_mah_dk, (px, py, z0 + 0.020), (0.16, 0.16, 0.040), rm)
        bm_append_box(bm_mah_w, (px, py, z0 + 0.135), (0.068, 0.068, 0.20), rm)
        bm_append_box(bm_gold, (px, py, z0 + 0.232), (0.090, 0.090, 0.022), rm)
        rm_tilt = rm @ rot_deg(pitch=-24.0)
        bm_append_box(bm_mah_w, (px, py, z0 + 0.262), (0.19, 0.145, 0.022), rm_tilt)
        bm_append_box(bm_crim, (px, py, z0 + 0.276), (0.165, 0.125, 0.014), rm_tilt)
        bm_append_box(bm_parch, Vector((px, py, z0 + 0.290)) + rm @ Vector((-0.042, 0.0, 0.0)), (0.078, 0.112, 0.018), rm_tilt @ rot_deg(roll=12.0))
        bm_append_box(bm_parch, Vector((px, py, z0 + 0.290)) + rm @ Vector(( 0.042, 0.0, 0.0)), (0.078, 0.112, 0.018), rm_tilt @ rot_deg(roll=-12.0))

    def add_artifact_chest(cx, cy, edge_dir):
        off = 0.392
        cw, cd, ch = 0.30, 0.145, 0.145
        if edge_dir in ('N', 'S'):
            s = 1.0 if edge_dir == 'N' else -1.0
            px, py, rm = cx, cy + s * off, Matrix.Identity(3)
        else:
            s = 1.0 if edge_dir == 'E' else -1.0
            px, py, rm = cx + s * off, cy, rot_deg(yaw=90.0)

        bm_append_box(bm_mah, (px, py, z0 + ch * 0.5), (cw, cd, ch), rm)
        bm_append_cyl(bm_mah_w, (px, py, z0 + ch), cd * 0.49, cd * 0.49, cw - 0.01, rm @ rot_deg(roll=90.0), segs=8)
        for lx in (-0.115, 0.0, 0.115):
            bm_append_box(bm_gold, Vector((px, py, z0 + ch * 0.5)) + rm @ Vector((lx, 0.0, 0.0)), (0.024, cd + 0.016, ch + 0.012), rm)
            bm_append_cyl(bm_gold, Vector((px, py, z0 + ch)) + rm @ Vector((lx, 0.0, 0.0)), cd * 0.54, cd * 0.54, 0.024, rm @ rot_deg(roll=90.0), segs=8)
        bm_append_box(bm_gold_b, Vector((px, py, z0 + ch - 0.015)) + rm @ Vector((0.0, -cd * 0.55, 0.0)), (0.048, 0.018, 0.056), rm)

    def add_book_stack(cx, cy, corner_sx, corner_sy):
        px = cx + corner_sx * 0.375
        py = cy + corner_sy * 0.375
        z_cur = z0
        for i, (bw, bd, bh, yaw_b) in enumerate([(0.16, 0.13, 0.042, 12.0), (0.14, 0.115, 0.038, -18.0), (0.125, 0.10, 0.034, 8.0)]):
            bm_append_box(book_bms[(i + 1) % len(book_bms)], (px, py, z_cur + bh * 0.5), (bw, bd, bh), rot_deg(yaw=yaw_b))
            z_cur += bh

    c1x, c1y = tile_xy(1, 5, W, H)
    add_mini_bookcase(c1x, c1y, 'W')
    add_book_stack(c1x, c1y, 1.0, 1.0)

    c2x, c2y = tile_xy(12, 4, W, H)
    add_mini_bookcase(c2x, c2y, 'E')
    add_book_stack(c2x, c2y, -1.0, -1.0)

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
    add_artifact_chest(c7x, c7y, 'N')

    c8x, c8y = tile_xy(7, 7, W, H)
    add_armillary_astrolabe(c8x, c8y, -1.0, -1.0)
    add_artifact_chest(c8x, c8y, 'S')

    c9x, c9y = tile_xy(5, 7, W, H)
    add_orb_table(c9x, c9y, -1.0, -1.0, orb_color="violet")
    add_grimoire_lectern(c9x, c9y, 1.0, -1.0, yaw_deg=15.0)

    c10x, c10y = tile_xy(8, 2, W, H)
    add_orb_table(c10x, c10y, 1.0, 1.0, orb_color="cyan")
    add_grimoire_lectern(c10x, c10y, -1.0, 1.0, yaw_deg=-15.0)

    c11x, c11y = tile_xy(1, 2, W, H)
    add_armillary_astrolabe(c11x, c11y, -1.0, 1.0)
    add_artifact_chest(c11x, c11y, 'N')

    c12x, c12y = tile_xy(12, 7, W, H)
    add_armillary_astrolabe(c12x, c12y, 1.0, -1.0)
    add_artifact_chest(c12x, c12y, 'S')

    objs.append(bm_to_obj(bm_mah_dk, "Cover_MahoganyDark", mats["mahogany_dark"]))
    objs.append(bm_to_obj(bm_mah, "Cover_Mahogany", mats["mahogany"]))
    objs.append(bm_to_obj(bm_mah_w, "Cover_MahoganyWarm", mats["mahogany_warm"]))
    objs.append(bm_to_obj(bm_mblk, "Cover_MarbleBase", mats["marble_black"]))
    objs.append(bm_to_obj(bm_gold, "Cover_AntiqueGold", mats["gold"]))
    objs.append(bm_to_obj(bm_gold_b, "Cover_BrightGold", mats["gold_bright"]))
    objs.append(bm_to_obj(bm_crim, "Cover_CrimsonDrapes", mats["crimson"]))
    objs.append(bm_to_obj(bm_parch, "Cover_GrimoirePages", mats["parchment"]))
    objs.append(bm_to_obj(bm_cyan, "Cover_OrbsCyan", mats["orb_cyan"], smooth=True))
    objs.append(bm_to_obj(bm_vio, "Cover_OrbsViolet", mats["orb_violet"], smooth=True))
    for key, b_bm in zip(book_keys, book_bms):
        objs.append(bm_to_obj(b_bm, f"Cover_Books_{key}", mats[key]))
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

    print(f"[QA CHECK] South rim max Z = {south_max_z:.3f} (contract <= 0.125)")
    print(f"[QA CHECK] Backdrop intrudes into playable board? {backdrop_intrusion} (contract False)")
    print(f"[QA CHECK] Blocking landmarks max tile half-extent = {block_max_off:.3f} (contract <= 0.485)")
    print(f"[QA CHECK] Hindering cover max height above floor = {hind_max_z - z_gnd:.3f} (contract <= 0.340)")
    print(f"[QA CHECK] Hindering cover min center radius = {hind_min_r:.3f} (contract >= 0.280), max tile half-extent = {hind_max_off:.3f}")
    print(f"[QA CHECK] Balcony balustrade min tile-center radius = {balc_rail_min_r:.3f} (contract >= 0.420)")

    assert south_max_z <= 0.125, f"South rim too tall! {south_max_z:.3f}"
    assert not backdrop_intrusion, "Backdrop wall/window intrudes into playable 14x10 board!"
    assert block_max_off <= 0.485, f"Blocking landmark spills outside tile! {block_max_off:.3f}"
    assert (hind_max_z - z_gnd) <= 0.340, f"Hindering cover too tall! {hind_max_z - z_gnd:.3f}"
    assert hind_min_r >= 0.280, f"Hindering cover encroaches on tile center! {hind_min_r:.3f}"
    assert hind_max_off <= 0.485, f"Hindering cover spills outside tile! {hind_max_off:.3f}"
    assert balc_rail_min_r >= 0.420, f"Balcony railing encroaches on walkable center! {balc_rail_min_r:.3f}"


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
            "Frame_",
            "Backdrop_",
            "Balconies_",
            "Daises_",
            "Landmarks_",
            "Cover_",
        ),
        mobile_max_verts=26000,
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
        (6, 4, 1, "#22c55e"),   # NW Staggered White-Marble Central Astral Dais
    ]
    render_diorama_audit_sheet(glb_path, audit_png, W, H, sample_markers=sample_markers)


if __name__ == "__main__":
    build_nexus_diorama()
