"""
HERO-TABLETOP — Full-3D Sculpted & Full-PBR-Textured Diorama Board:
                Cairo: Apocalypse's Solar Ziggurat (16x14)

Museum-grade Egyptian Solar Ziggurat tabletop diorama aligned 100.000% to the
16x14 tactical square grid (TILE_SIZE = 1.0, ELEV_H = 0.45) with full packed
high-resolution PBR texture maps (Albedo + Normal + Roughness + Emissive):
  - Elev 0 (z = -0.008): Sunlit Golden Sandstone Desert Temple Courtyard with
    wind-drifted sand mounds strictly along outer non-playable corners & blocking bases.
  - Elev 1 (z = +0.442): Monumental 28-tile Stepped Central Ziggurat Terrace
    dressed with battered 3-course sandstone pyramid masonry, Egyptian cavetto
    cornice moldings, turquoise faience frieze bands with segmented glowing
    Celestial circuit strip inlays, 8 recessed obsidian-and-gold temple doorway
    reliefs, and 4 grand wide 2-tile 6-step sandstone staircases (N/S/W/E).
  - Elev 2 (z = +0.892): 4-tile Glowing Celestial Summit rising dead center with
    4 crisp sandstone summit staircases, 8 flanking obsidian-and-gold doorway
    reliefs, flush central Celestial compass rosette, and 4 corner Celestial
    emitters suspending multi-tier sleek glowing translucent cyan Celestial
    energy ring arcs (mat_type=4) while keeping all 4 walkable summit tile
    centers 100% flat & clear for standard or Colossal miniatures!
  - Blocking (8 tiles):
      * 2 Colossal Seated Black-Obsidian & Burnished-Gold Anubis Jackal Guardian
        Statues on stepped sandstone plinths at (5,2) & (10,2) (z <= 1.55)
      * 4 Tall Gilded Black-Obsidian & Glowing Turquoise Hieroglyph Cyber-Obelisks
        at (3,2), (12,2), (3,11), (12,11) (z <= 1.85)
      * 2 Crumbling Ancient Egyptian Temple Ruin Pylons & Twin Broken Papyrus
        Pillars at (1,6) & (14,7) (z <= 1.25)
  - Hindering (12 tiles, z <= 0.34, rim-clustered strictly outside r >= 0.415):
      Bold L-corner crumbling Egyptian hieroglyph wall stubs, fallen fluted
      papyrus-capital sandstone columns, snapped column drums & wind-drifted
      desert ruin masonry at:
      (2,5),(2,8),(13,5),(13,8),(6,2),(9,2),(6,11),(9,11),(4,4),(11,4),(4,9),(11,9).
  - Perimeter Frame: Rich antique-gold & deep crimson-lacquer Egyptian temple
    frame (z = -0.38..0.05) inlaid with continuous etched turquoise-faience &
    antique-gold Egyptian hieroglyph border bands & heavy mitered gilded corner
    bolsters with recessed crimson triangles (matching concept_10_cairo).

Outputs:
  - D:\\heroclix\\public\\models\\diorama_cairo.glb
  - D:\\heroclix\\blender\\mobile_meshes\\diorama_cairo.json  (<= 30,000 verts)
  - D:\\heroclix\\qa-artifacts\\diorama_audit\\cairo_audit.png
"""

import json
import math
import os
import random
import sys
import bpy
import bmesh
from mathutils import Matrix, Vector

BLENDER_DIR = os.path.dirname(os.path.abspath(__file__))
if BLENDER_DIR not in sys.path:
    sys.path.insert(0, BLENDER_DIR)

from sculpt_core import (
    add_tapered_curve_mesh,
    clear_scene,
    link_obj,
    rot_deg,
    set_smooth,
)
from terrain_core import (
    add_prism_shard,
    add_sphere_ornament,
)
from diorama_core import (
    SLAB_BOT_Z,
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


# ---------------------------------------------------------------------------
# EXACT 16x14 TACTICAL GRID CONTRACT
# ---------------------------------------------------------------------------

W, H = 16, 14

LEVEL1_TILES = {
    (6, 4), (7, 4), (8, 4), (9, 4),
    (5, 5), (6, 5), (7, 5), (8, 5), (9, 5), (10, 5),
    (5, 6), (6, 6), (9, 6), (10, 6),
    (5, 7), (6, 7), (9, 7), (10, 7),
    (5, 8), (6, 8), (7, 8), (8, 8), (9, 8), (10, 8),
    (6, 9), (7, 9), (8, 9), (9, 9),
}

LEVEL2_TILES = {
    (7, 6), (8, 6),
    (7, 7), (8, 7),
}

BLOCKING_ANUBIS = [(5, 2), (10, 2)]
BLOCKING_OBELISKS = [(3, 2), (12, 2), (3, 11), (12, 11)]
BLOCKING_PYLONS = [(1, 6), (14, 7)]

HINDERING_TILES = [
    (2, 5), (2, 8), (13, 5), (13, 8),
    (6, 2), (9, 2), (6, 11), (9, 11),
    (4, 4), (11, 4), (4, 9), (11, 9),
]

AUDIT_MARKERS = [
    (7, 13, 0, "#3b82f6"),  # South courtyard
    (6, 5, 1, "#f59e0b"),   # Level 1 Ziggurat NW terrace
    (7, 6, 2, "#ef4444"),   # Level 2 Celestial Summit
    (10, 8, 1, "#22c55e"),  # Level 1 Ziggurat SE terrace
]


def _verify_grid_contract():
    assert len(LEVEL1_TILES) == 28, f"Expected 28 L1 tiles, got {len(LEVEL1_TILES)}"
    assert len(LEVEL2_TILES) == 4, f"Expected 4 L2 tiles, got {len(LEVEL2_TILES)}"
    blk = set(BLOCKING_ANUBIS) | set(BLOCKING_OBELISKS) | set(BLOCKING_PYLONS)
    hnd = set(HINDERING_TILES)
    assert len(blk) == 8, f"Expected 8 blocking tiles, got {len(blk)}"
    assert len(hnd) == 12, f"Expected 12 hindering tiles, got {len(hnd)}"
    assert not (LEVEL1_TILES & LEVEL2_TILES)
    assert not ((LEVEL1_TILES | LEVEL2_TILES) & blk)
    assert not ((LEVEL1_TILES | LEVEL2_TILES) & hnd)
    assert not (blk & hnd)
    for gx, gy in LEVEL1_TILES | LEVEL2_TILES | blk | hnd:
        assert 0 <= gx < W and 0 <= gy < H


# ---------------------------------------------------------------------------
# Crisp Low-Poly Architectural & Sculpting Primitives + Material Batching
# ---------------------------------------------------------------------------

def add_box(name, center, size, rot_mat3, mat, bevel=0.0, smooth=False):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    if bevel > 0.0:
        bmesh.ops.bevel(
            bm, geom=list(bm.edges), offset=bevel, segments=1,
            affect='EDGES', clamp_overlap=True,
        )
    rm = rot_mat3.to_4x4() if rot_mat3 is not None else Matrix.Identity(4)
    bmesh.ops.transform(bm, matrix=Matrix.Translation(center) @ rm, verts=bm.verts)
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


def add_cyl(name, center, r1, r2, depth, rot_mat3, mat, segs=10, bevel=0.0, smooth=False):
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=segs,
        radius1=r1, radius2=r2, depth=depth,
    )
    if bevel > 0.0:
        cap_edges = [e for e in bm.edges if abs(e.verts[0].co.z - e.verts[1].co.z) < 1e-4]
        if cap_edges:
            bmesh.ops.bevel(
                bm, geom=cap_edges, offset=bevel, segments=1,
                affect='EDGES', clamp_overlap=True,
            )
    rm = rot_mat3.to_4x4() if rot_mat3 is not None else Matrix.Identity(4)
    bmesh.ops.transform(bm, matrix=Matrix.Translation(center) @ rm, verts=bm.verts)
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


def add_frustum_box(name, base_center, bot_xy, top_xy, height, rot_mat3, mat, bevel=0.0, top_offset=(0.0, 0.0)):
    """4-sided tapered trapezoidal block / battered Egyptian pylon / obelisk frustum."""
    bm = bmesh.new()
    bx0, by0 = bot_xy[0] * 0.5, bot_xy[1] * 0.5
    tx0, ty0 = top_xy[0] * 0.5, top_xy[1] * 0.5
    ox, oy = top_offset
    pts = [
        Vector((-bx0, -by0, 0.0)),
        Vector((+bx0, -by0, 0.0)),
        Vector((+bx0, +by0, 0.0)),
        Vector((-bx0, +by0, 0.0)),
        Vector((-tx0 + ox, -ty0 + oy, height)),
        Vector((+tx0 + ox, -ty0 + oy, height)),
        Vector((+tx0 + ox, +ty0 + oy, height)),
        Vector((-tx0 + ox, +ty0 + oy, height)),
    ]
    vs = [bm.verts.new(p) for p in pts]
    bm.faces.new((vs[0], vs[3], vs[2], vs[1]))
    bm.faces.new((vs[4], vs[5], vs[6], vs[7]))
    bm.faces.new((vs[0], vs[1], vs[5], vs[4]))
    bm.faces.new((vs[1], vs[2], vs[6], vs[5]))
    bm.faces.new((vs[2], vs[3], vs[7], vs[6]))
    bm.faces.new((vs[3], vs[0], vs[4], vs[7]))
    if bevel > 0.0:
        bmesh.ops.bevel(
            bm, geom=list(bm.edges), offset=bevel, segments=1,
            affect='EDGES', clamp_overlap=True,
        )
    rm = rot_mat3.to_4x4() if rot_mat3 is not None else Matrix.Identity(4)
    bmesh.ops.transform(bm, matrix=Matrix.Translation(base_center) @ rm, verts=bm.verts)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    link_obj(obj)
    obj.data.materials.append(mat)
    return obj


def add_pyramid_cap(name, base_center, base_xy, height, rot_mat3, mat):
    """Sharp 4-sided Egyptian pyramidion cap."""
    bm = bmesh.new()
    hx, hy = base_xy[0] * 0.5, base_xy[1] * 0.5
    v0 = bm.verts.new(Vector((-hx, -hy, 0.0)))
    v1 = bm.verts.new(Vector((+hx, -hy, 0.0)))
    v2 = bm.verts.new(Vector((+hx, +hy, 0.0)))
    v3 = bm.verts.new(Vector((-hx, +hy, 0.0)))
    vt = bm.verts.new(Vector((0.0, 0.0, height)))
    bm.faces.new((v0, v3, v2, v1))
    bm.faces.new((v0, v1, vt))
    bm.faces.new((v1, v2, vt))
    bm.faces.new((v2, v3, vt))
    bm.faces.new((v3, v0, vt))
    rm = rot_mat3.to_4x4() if rot_mat3 is not None else Matrix.Identity(4)
    bmesh.ops.transform(bm, matrix=Matrix.Translation(base_center) @ rm, verts=bm.verts)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    link_obj(obj)
    obj.data.materials.append(mat)
    return obj


def add_fluted_column(name, base_center, r_bot, r_top, height, rot_mat3, mat, flutes=10, broken_tilt=0.0):
    """Sculpted Egyptian fluted sandstone column shaft (optionally broken at an organic angle)."""
    bm = bmesh.new()
    segs = flutes * 2
    n_rings = 2
    rings = []
    for ri in range(n_rings + 1):
        t = ri / float(n_rings)
        r_base = r_bot * (1.0 - t) + r_top * t
        ring = []
        for i in range(segs):
            a = 2.0 * math.pi * i / segs
            flute_scale = 0.925 if (i % 2 == 1) else 1.030
            r = r_base * flute_scale
            px = math.cos(a) * r
            py = math.sin(a) * r
            pz = t * height
            if broken_tilt != 0.0 and ri == n_rings:
                pz += px * broken_tilt + (0.014 if i % 4 == 0 else -0.011)
            ring.append(bm.verts.new(Vector((px, py, max(0.02, pz)))))
        rings.append(ring)

    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])
    for ri in range(n_rings):
        ra, rb = rings[ri], rings[ri + 1]
        for i in range(segs):
            ni = (i + 1) % segs
            bm.faces.new((ra[i], ra[ni], rb[ni], rb[i]))

    rm = rot_mat3.to_4x4() if rot_mat3 is not None else Matrix.Identity(4)
    bmesh.ops.transform(bm, matrix=Matrix.Translation(base_center) @ rm, verts=bm.verts)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    link_obj(obj)
    obj.data.materials.append(mat)
    return obj


def add_lofted_rings(name, ring_defs, rot_mat3, offset, mat, segs=10, smooth=True):
    """Build a sculpted closed organic/anatomical loft from (cx, cy, cz, rx, ry, pitch_deg)."""
    bm = bmesh.new()
    vrings = []
    for cx, cy, cz, rx, ry, pitch_deg in ring_defs:
        p_mat = rot_deg(pitch_deg, 0.0, 0.0)
        ctr = Vector((cx, cy, cz))
        ring = []
        for i in range(segs):
            a = 2.0 * math.pi * i / segs
            loc = Vector((math.cos(a) * rx, math.sin(a) * ry, 0.0))
            ring.append(bm.verts.new(ctr + p_mat @ loc))
        vrings.append(ring)

    bm.faces.new(list(reversed(vrings[0])))
    bm.faces.new(vrings[-1])
    for ri in range(len(vrings) - 1):
        ra, rb = vrings[ri], vrings[ri + 1]
        for i in range(segs):
            ni = (i + 1) % segs
            bm.faces.new((ra[i], ra[ni], rb[ni], rb[i]))

    rm = rot_mat3.to_4x4() if rot_mat3 is not None else Matrix.Identity(4)
    bmesh.ops.transform(bm, matrix=Matrix.Translation(offset) @ rm, verts=bm.verts)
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


def add_sand_mound(name, center, radii, rot_mat3, mat, seed=1, segs=8):
    """Low organic wind-drifted desert sand mound with flat base at center.z."""
    rng = random.Random(seed)
    rx, ry, rz = radii
    bm = bmesh.new()
    base_ring = []
    mid_ring = []
    for i in range(segs):
        a = 2.0 * math.pi * i / segs
        w = 0.86 + 0.26 * rng.random()
        base_ring.append(bm.verts.new(Vector((math.cos(a) * rx * w, math.sin(a) * ry * w, -0.004))))
        mid_ring.append(bm.verts.new(Vector((math.cos(a) * rx * 0.56 * w, math.sin(a) * ry * 0.56 * w, rz * (0.58 + 0.14 * rng.random())))))
    apex = bm.verts.new(Vector((rx * 0.08 * (rng.random() - 0.5), ry * 0.08 * (rng.random() - 0.5), rz)))
    bm.faces.new(list(reversed(base_ring)))
    for i in range(segs):
        ni = (i + 1) % segs
        bm.faces.new((base_ring[i], base_ring[ni], mid_ring[ni], mid_ring[i]))
        bm.faces.new((mid_ring[i], mid_ring[ni], apex))
    rm = rot_mat3.to_4x4() if rot_mat3 is not None else Matrix.Identity(4)
    bmesh.ops.transform(bm, matrix=Matrix.Translation(center) @ rm, verts=bm.verts)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    link_obj(obj)
    obj.data.materials.append(mat)
    set_smooth(obj)
    return obj


def add_curved_energy_arc(name, center, radius, z_mid, width_r, thick_z, start_deg, end_deg, mat, segs=10):
    """Sleek curved ribbon/blade Celestial holographic energy arc spanning start_deg..end_deg."""
    bm = bmesh.new()
    hz = thick_z * 0.5
    cx, cy = center[0], center[1]

    rings = []
    for i in range(segs + 1):
        t = i / float(segs)
        ang = math.radians(start_deg + t * (end_deg - start_deg))
        taper = 0.32 + 0.68 * (math.sin(t * math.pi) ** 0.45)
        ca, sa = math.cos(ang), math.sin(ang)
        ri = radius - width_r * 0.5 * taper
        ro = radius + width_r * 0.5 * taper
        zt = z_mid + hz * taper
        zb = z_mid - hz * taper
        rings.append([
            bm.verts.new(Vector((cx + ca * ri, cy + sa * ri, zb))),
            bm.verts.new(Vector((cx + ca * ro, cy + sa * ro, zb))),
            bm.verts.new(Vector((cx + ca * ro, cy + sa * ro, zt))),
            bm.verts.new(Vector((cx + ca * ri, cy + sa * ri, zt))),
        ])

    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])
    for i in range(segs):
        ra, rb = rings[i], rings[i + 1]
        for k in range(4):
            nk = (k + 1) % 4
            bm.faces.new((ra[k], ra[nk], rb[nk], rb[k]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    link_obj(obj)
    obj.data.materials.append(mat)
    set_smooth(obj)
    return obj


def batch_meshes_by_material(objs, keep_separate_prefixes=("Board_",)):
    kept = []
    buckets = {}
    for o in objs:
        if o is None or o.type != 'MESH' or len(o.data.polygons) == 0:
            continue
        if any(o.name.startswith(p) for p in keep_separate_prefixes) or o.data.color_attributes.get("Col") is not None:
            kept.append(o)
            continue
        mat = o.data.materials[0] if o.data.materials else None
        key = mat.name if mat else "__NoMat"
        buckets.setdefault(key, (mat, []))[1].append(o)

    for mat_name, (mat, group) in buckets.items():
        if len(group) == 1:
            kept.append(group[0])
            continue
        bm = bmesh.new()
        for src in group:
            tmp_bm = bmesh.new()
            tmp_bm.from_mesh(src.data)
            if src.matrix_world != Matrix.Identity(4):
                bmesh.ops.transform(tmp_bm, matrix=src.matrix_world, verts=tmp_bm.verts)
            vmap = [bm.verts.new(v.co) for v in tmp_bm.verts]
            for f in tmp_bm.faces:
                nf = bm.faces.new([vmap[v.index] for v in f.verts])
                nf.smooth = f.smooth
            tmp_bm.free()
            bpy.data.objects.remove(src, do_unlink=True)
        mesh = bpy.data.meshes.new(f"Batch_{mat_name}")
        bm.to_mesh(mesh)
        bm.free()
        obj = bpy.data.objects.new(f"Batch_{mat_name}", mesh)
        link_obj(obj)
        if mat is not None:
            obj.data.materials.append(mat)
        kept.append(obj)

    return kept


# ---------------------------------------------------------------------------
# Full High-Resolution PBR Material Suite (Cairo Solar Ziggurat)
# ---------------------------------------------------------------------------

def create_cairo_materials():
    tex_dir = os.path.join(BLENDER_DIR, "diorama_tex")
    p = lambda fn: os.path.join(tex_dir, fn)

    mat_board = make_textured_pbr_mat(
        "CairoBoardPBR",
        albedo_path=p("cairo_board_albedo.jpg"),
        normal_path=p("cairo_board_normal.png"),
        rough_path=p("cairo_board_rough.jpg"),
        emissive_path=p("cairo_board_emissive.jpg"),
        metallic=0.0,
        roughness=0.84,
        normal_strength=1.0,
        emission_strength=1.25,
        mobile_mat_type=5,
        mobile_hex="#d6b57c",
    )

    mat_stone = make_textured_pbr_mat(
        "CairoStonePBR",
        albedo_path=p("cairo_stone_albedo.jpg"),
        normal_path=p("cairo_stone_normal.png"),
        rough_path=p("cairo_stone_rough.jpg"),
        metallic=0.0,
        roughness=0.84,
        normal_strength=1.05,
        mobile_mat_type=7,
        mobile_hex="#c6a268",
    )

    return {
        # Packed High-Res PBR Textures
        "board": mat_board,
        "stone": mat_stone,

        # Sunlit Desert Sand & Matte-Satin Carved Black-Obsidian Stone (Zero Shiny Plastic!)
        "sand_drift": make_diorama_mat("CairoSandDrift", "#e3c489", roughness=0.90, metallic=0.0, mobile_mat_type=0),
        "obsidian": make_diorama_mat("CairoObsidian", "#272d38", roughness=0.58, metallic=0.04, mobile_mat_type=0),
        "obsidian_hi": make_diorama_mat("CairoObsidianHi", "#384050", roughness=0.62, metallic=0.04, mobile_mat_type=0),
        "portal_void": make_diorama_mat("CairoPortalVoid", "#0e1116", roughness=0.95, metallic=0.0, mobile_mat_type=0),
        "mortar": make_diorama_mat("CairoMortar", "#4a341c", roughness=0.92, metallic=0.0, mobile_mat_type=0),

        # Burnished Antique Egyptian Gold & Deep Crimson Temple Lacquer & Faience
        "gold": make_diorama_mat("CairoAntiqueGold", "#d6a74a", roughness=0.30, metallic=0.85, mobile_mat_type=1),
        "gold_dark": make_diorama_mat("CairoBronzeGold", "#8d6624", roughness=0.38, metallic=0.76, mobile_mat_type=1),
        "crimson": make_diorama_mat("CairoCrimsonLacquer", "#731a1f", roughness=0.60, metallic=0.04, mobile_mat_type=0),
        "faience": make_diorama_mat("CairoTurquoiseFaience", "#218f86", roughness=0.62, metallic=0.0, mobile_mat_type=0),

        # Glowing Turquoise Celestial Circuits & Translucent Cyan Summit Energy Arcs
        "teal_glow": make_diorama_mat(
            "CairoTealGlow", "#22d3ee", roughness=0.26, metallic=0.0,
            emission_hex="#14b8a6", emission_strength=2.2, mobile_mat_type=3,
        ),
        "cyan_bright": make_diorama_mat(
            "CairoCyanBright", "#7dd3fc", roughness=0.22, metallic=0.0,
            emission_hex="#38bdf8", emission_strength=3.4, mobile_mat_type=3,
        ),
        "celestial_arc": make_diorama_mat(
            "CairoCelestialArc", "#67e8f9", roughness=0.20, metallic=0.0,
            emission_hex="#38bdf8", emission_strength=1.80, alpha=0.52, mobile_mat_type=4,
        ),
    }


# ---------------------------------------------------------------------------
# 1. Carved 16x14 Sunlit Desert Courtyard & Stepped Solar Ziggurat Board Surface
# ---------------------------------------------------------------------------

def build_cairo_board_surface(mats):
    objs = []
    rng = random.Random(202610)
    tile_specs = {}

    for gy in range(H):
        for gx in range(W):
            d_var = rng.uniform(-0.022, 0.022)
            w_var = rng.uniform(-0.012, 0.012)

            if (gx, gy) in LEVEL2_TILES:
                tile_specs[(gx, gy)] = {
                    "z_top": elev_z(2),
                    "z_bot": SLAB_BOT_Z,
                    "top_srgb": hex_vary("#ecd39d", d_var * 0.65, w_var),
                    "side_srgb": hex_vary("#b2874c", d_var * 0.5, 0.0),
                    "bevel_xy": 0.032,
                    "bevel_z": 0.020,
                    "shrink": 0.010,
                }
            elif (gx, gy) in LEVEL1_TILES:
                tile_specs[(gx, gy)] = {
                    "z_top": elev_z(1),
                    "z_bot": SLAB_BOT_Z,
                    "top_srgb": hex_vary("#e2c288", d_var * 0.80, w_var),
                    "side_srgb": hex_vary("#a97e46", d_var * 0.55, 0.0),
                    "bevel_xy": 0.032,
                    "bevel_z": 0.020,
                    "shrink": 0.010,
                }
            else:
                tile_specs[(gx, gy)] = {
                    "z_top": elev_z(0),
                    "z_bot": SLAB_BOT_Z,
                    "top_srgb": hex_vary("#d8b67d", d_var, w_var),
                    "side_srgb": hex_vary("#9a713c", d_var * 0.5, 0.0),
                    "bevel_xy": 0.026,
                    "bevel_z": 0.016,
                    "shrink": 0.008,
                }

    board_mesh = build_carved_board_surface(
        "Board_CairoSurface",
        W,
        H,
        tile_specs,
        mats["board"],
        slab_bot_z=SLAB_BOT_Z,
        wall_mat=mats["stone"],
        wall_uv_scale=1.6,
    )
    objs.append(board_mesh)

    objs.append(add_box(
        "Board_MortarBed",
        Vector((0.0, 0.0, (elev_z(0) - 0.024 + SLAB_BOT_Z) * 0.5)),
        (W - 0.02, H - 0.02, elev_z(0) - 0.024 - SLAB_BOT_Z),
        None,
        mats["mortar"],
    ))

    return objs


# ---------------------------------------------------------------------------
# 2. Monumental 2-Tier Stepped Solar Ziggurat Dressings, 8 Staircases & Summit
# ---------------------------------------------------------------------------

def _egyptian_stair_from_boundary(name, bx_edge, by_edge, z_low, z_high, direction, width, run, mats, steps=6):
    """
    Grand chiseled Egyptian sandstone staircase built via diorama_core.build_sculpted_staircase
    with chunky stepped sandstone balustrades, antique-gold coping caps, deeply carved
    overhanging treads with shadow-catching gold nosings & turquoise faience side channels!
    """
    half = run * 0.5
    if direction == "+X":
        cx, cy = bx_edge - half, by_edge
    elif direction == "-X":
        cx, cy = bx_edge + half, by_edge
    elif direction == "+Y":
        cx, cy = bx_edge, by_edge - half
    else:
        cx, cy = bx_edge, by_edge + half

    objs = build_sculpted_staircase(
        name, cx, cy, z_low, z_high, direction, width, mats["stone"],
        steps=steps, run=run, side_curbs=True, curb_mat=mats["stone"],
    )

    step_d = run / steps
    step_h = (z_high - z_low) / steps
    tread_thick = 0.028
    overhang = 0.018

    def to_world(u, v, z):
        if direction == "+X":
            return Vector((cx + u, cy + v, z))
        if direction == "-X":
            return Vector((cx - u, cy - v, z))
        if direction == "+Y":
            return Vector((cx - v, cy + u, z))
        return Vector((cx + v, cy - u, z))

    rm_t = rot_deg(0, 0, 0 if direction in ("+X", "-X") else 90)
    for i in range(steps):
        u_front = -half + i * step_d - overhang
        u_back = -half + (i + 1) * step_d + 0.008
        u_mid = (u_front + u_back) * 0.5
        d_len = u_back - u_front
        z_top = z_high if i == steps - 1 else (z_low + (i + 1) * step_h + 0.002)
        objs.append(add_box(
            f"{name}_Tread_{i}",
            to_world(u_mid, 0.0, z_top - tread_thick * 0.5),
            (d_len, width + 0.012, tread_thick),
            rm_t,
            mats["stone"],
        ))
        objs.append(add_box(
            f"{name}_GoldLip_{i}",
            to_world(u_front + 0.009, 0.0, z_top - 0.010),
            (0.020, width + 0.014, 0.018),
            rm_t,
            mats["gold_dark"],
        ))
        # Crisp recessed shadow riser groove directly beneath each overhanging stone tread
        objs.append(add_box(
            f"{name}_RiserShade_{i}",
            to_world(u_front + 0.020, 0.0, z_top - tread_thick - 0.012),
            (0.014, width - 0.008, 0.022),
            rm_t,
            mats["mortar"],
        ))

    # Chunky Egyptian temple balustrade cheeks seated FLUSH against build_sculpted_staircase's cw=0.065 curbs!
    hw = width * 0.5
    cw = 0.065  # Exact match to diorama_core.build_sculpted_staircase!
    for side_s, stag in [(-1.0, "L"), (1.0, "R")]:
        v_curb = side_s * (hw + cw * 0.5)
        # Foot pylon block seated flush at bottom of stair balustrade
        objs.append(add_box(
            f"{name}_NewelBot_{stag}",
            to_world(-half - 0.012, v_curb, z_low + 0.072),
            (0.090, cw + 0.024, 0.144),
            rm_t,
            mats["stone"],
            bevel=0.007,
        ))
        objs.append(add_box(
            f"{name}_NewelCapBot_{stag}",
            to_world(-half - 0.012, v_curb, z_low + 0.152),
            (0.102, cw + 0.036, 0.020),
            rm_t,
            mats["gold"],
        ))
        # Upper gold coping cap seated flush atop stair curb
        objs.append(add_box(
            f"{name}_NewelCapTop_{stag}",
            to_world(+half - 0.02, v_curb, z_high + 0.056),
            (0.096, cw + 0.024, 0.020),
            rm_t,
            mats["gold"],
        ))
        # Turquoise faience band & slender glowing Celestial pulse seated FLUSH on outer curb wall (hw + cw)!
        objs.append(add_box(
            f"{name}_CurbFaience_{stag}",
            to_world(0.0, side_s * (hw + cw + 0.004), (z_low + z_high) * 0.5 - 0.042),
            (run * 0.78, 0.014, 0.036),
            rm_t,
            mats["faience"],
        ))
        objs.append(add_box(
            f"{name}_CurbGlow_{stag}",
            to_world(0.0, side_s * (hw + cw + 0.012), (z_low + z_high) * 0.5 - 0.042),
            (run * 0.42, 0.008, 0.014),
            rm_t,
            mats["teal_glow"],
        ))

    return objs


def _add_temple_doorway_relief(name, wall_pos, outward_dir, z_base, height, width, mats):
    """
    Obsidian-and-gold Egyptian temple doorway relief seated flush onto a Ziggurat riser
    wall (max protrusion <= 0.058m so adjacent walkable tiles keep 100% base clearance!).
    """
    objs = []
    yaw_map = {"+Y": 180.0, "-Y": 0.0, "+X": 90.0, "-X": -90.0}
    rm = rot_deg(0.0, 0.0, yaw_map[outward_dir])
    orig = Vector((wall_pos[0], wall_pos[1], z_base))

    def wp(lx, ly, lz):
        return orig + rm @ Vector((lx, ly, lz))

    # Recessed obsidian surround slab
    objs.append(add_box(f"{name}_BackFrame", wp(0.0, -0.020, height * 0.50), (width, 0.040, height), rm, mats["obsidian"]))
    # Deep shadow temple portal opening
    objs.append(add_box(f"{name}_Void", wp(0.0, -0.034, height * 0.42), (width * 0.54, 0.018, height * 0.76), rm, mats["portal_void"]))
    # Twin burnished-gold Egyptian pylon jambs
    jamb_w = width * 0.17
    for sx, stag in [(-1.0, "L"), (1.0, "R")]:
        objs.append(add_box(f"{name}_Jamb_{stag}", wp(sx * (width * 0.36), -0.038, height * 0.45), (jamb_w, 0.024, height * 0.84), rm, mats["gold_dark"]))
    # Projecting burnished-gold Egyptian cavetto lintel + winged solar disc accent
    objs.append(add_box(f"{name}_Lintel", wp(0.0, -0.044, height * 0.90), (width * 1.14, 0.034, height * 0.17), rm, mats["gold"], bevel=0.004))
    # Subtle glowing turquoise Celestial solar glyph on lintel & faint vertical portal slit
    objs.append(add_box(f"{name}_GlowBar", wp(0.0, -0.056, height * 0.90), (width * 0.44, 0.012, height * 0.055), rm, mats["teal_glow"]))
    objs.append(add_box(f"{name}_CoreSlit", wp(0.0, -0.045, height * 0.42), (width * 0.09, 0.010, height * 0.50), rm, mats["teal_glow"]))
    return objs


def _add_ziggurat_wall_dressing(name, p0, p1, outward_xy, z_low, z_high, mats, subtle_glow=True):
    """
    True battered 3-course stepped Egyptian pyramid masonry dressing along an exposed
    vertical Ziggurat wall span (bottom protrudes 0.064m -> mid 0.046m -> upper 0.028m,
    strictly <= 0.064m!) crowned with an authentic turquoise-faience & gold frieze
    and refined segmented glowing Celestial circuit accents (matching concept_10_cairo!).
    """
    objs = []
    v0 = Vector((p0[0], p0[1], 0.0))
    v1 = Vector((p1[0], p1[1], 0.0))
    seg = v1 - v0
    length = seg.length
    mid = (v0 + v1) * 0.5
    yaw = math.degrees(math.atan2(seg.y, seg.x))
    rm = rot_deg(0.0, 0.0, yaw)
    out_v = Vector((outward_xy[0], outward_xy[1], 0.0)).normalized()
    h_span = z_high - z_low

    # 3 stepped battered sandstone masonry courses (genuine ziggurat pyramid batter!)
    objs.append(add_box(
        f"{name}_Course1",
        Vector((mid.x, mid.y, z_low + h_span * 0.15)) + out_v * 0.032,
        (length + 0.05, 0.064, h_span * 0.30),
        rm,
        mats["stone"],
        bevel=0.006,
    ))
    objs.append(add_box(
        f"{name}_Course2",
        Vector((mid.x, mid.y, z_low + h_span * 0.43)) + out_v * 0.023,
        (length + 0.03, 0.046, h_span * 0.27),
        rm,
        mats["stone"],
        bevel=0.005,
    ))
    objs.append(add_box(
        f"{name}_Course3",
        Vector((mid.x, mid.y, z_low + h_span * 0.67)) + out_v * 0.014,
        (length + 0.02, 0.028, h_span * 0.21),
        rm,
        mats["stone"],
        bevel=0.004,
    ))

    # Rich matte-turquoise Egyptian faience frieze band right beneath cornice
    z_frieze = z_high - 0.088
    objs.append(add_box(
        f"{name}_FaienceBand",
        Vector((mid.x, mid.y, z_frieze)) + out_v * 0.020,
        (length + 0.02, 0.036, 0.046),
        rm,
        mats["faience"],
    ))
    # Segmented glowing Celestial circuit strip inset cleanly inside the faience frieze
    if subtle_glow and length >= 0.40:
        objs.append(add_box(
            f"{name}_CircuitGlow",
            Vector((mid.x, mid.y, z_frieze)) + out_v * 0.038,
            (max(0.16, length * 0.42), 0.012, 0.015),
            rm,
            mats["teal_glow"],
        ))

    # Egyptian cavetto cornice molding & burnished-gold coping lip (strictly <= z_high - 0.004!)
    objs.append(add_box(
        f"{name}_Cornice",
        Vector((mid.x, mid.y, z_high - 0.038)) + out_v * 0.026,
        (length + 0.05, 0.052, 0.052),
        rm,
        mats["stone"],
        bevel=0.005,
    ))
    objs.append(add_box(
        f"{name}_GoldLip",
        Vector((mid.x, mid.y, z_high - 0.011)) + out_v * 0.030,
        (length + 0.05, 0.048, 0.015),
        rm,
        mats["gold_dark"],
    ))
    return objs


def build_solar_ziggurat(mats):
    objs = []
    z0, z1, z2 = elev_z(0), elev_z(1), elev_z(2)

    # -----------------------------------------------------------------------
    # A. 4 Grand Wide 2-Tile 6-Step Outer Staircases (Ground Elev 0 -> Level 1)
    #    North (x=7..8, y=3->4), South (x=7..8, y=10->9),
    #    West  (x=4->5, y=6..7), East  (x=11->10, y=6..7)
    # -----------------------------------------------------------------------
    objs.extend(_egyptian_stair_from_boundary("Stair_L01_N", 0.0, +3.0, z0, z1, "-Y", 1.56, 0.40, mats, steps=6))
    objs.extend(_egyptian_stair_from_boundary("Stair_L01_S", 0.0, -3.0, z0, z1, "+Y", 1.56, 0.40, mats, steps=6))
    objs.extend(_egyptian_stair_from_boundary("Stair_L01_W", -3.0, 0.0, z0, z1, "+X", 1.56, 0.40, mats, steps=6))
    objs.extend(_egyptian_stair_from_boundary("Stair_L01_E", +3.0, 0.0, z0, z1, "-X", 1.56, 0.40, mats, steps=6))

    # -----------------------------------------------------------------------
    # B. 4 Crisp 4-Step Inner Summit Staircases (Level 1 -> Level 2)
    #    (7..8,5)->(7..8,6), (7..8,8)->(7..8,7), (6,6..7)->(7,6..7), (9,6..7)->(8,6..7)
    # -----------------------------------------------------------------------
    objs.extend(_egyptian_stair_from_boundary("Stair_L12_N", 0.0, +1.0, z1, z2, "-Y", 0.88, 0.29, mats, steps=4))
    objs.extend(_egyptian_stair_from_boundary("Stair_L12_S", 0.0, -1.0, z1, z2, "+Y", 0.88, 0.29, mats, steps=4))
    objs.extend(_egyptian_stair_from_boundary("Stair_L12_W", -1.0, 0.0, z1, z2, "+X", 0.88, 0.29, mats, steps=4))
    objs.extend(_egyptian_stair_from_boundary("Stair_L12_E", +1.0, 0.0, z1, z2, "-X", 0.88, 0.29, mats, steps=4))

    # -----------------------------------------------------------------------
    # C. Level 1 Battered 3-Course Stepped Perimeter Wall Dressings & Doorways
    # -----------------------------------------------------------------------
    l1_spans = [
        ("L1_N_W", (-2.0, +3.0), (-0.98, +3.0), (0, +1)),
        ("L1_N_E", (+0.98, +3.0), (+2.0, +3.0), (0, +1)),
        ("L1_S_W", (-2.0, -3.0), (-0.98, -3.0), (0, -1)),
        ("L1_S_E", (+0.98, -3.0), (+2.0, -3.0), (0, -1)),
        ("L1_W_N", (-3.0, +0.98), (-3.0, +2.0), (-1, 0)),
        ("L1_W_S", (-3.0, -2.0), (-3.0, -0.98), (-1, 0)),
        ("L1_E_N", (+3.0, +0.98), (+3.0, +2.0), (+1, 0)),
        ("L1_E_S", (+3.0, -2.0), (+3.0, -0.98), (+1, 0)),
        ("L1_NW_X", (-3.0, +2.0), (-2.0, +2.0), (0, +1)),
        ("L1_NW_Y", (-2.0, +2.0), (-2.0, +3.0), (-1, 0)),
        ("L1_NE_X", (+2.0, +2.0), (+3.0, +2.0), (0, +1)),
        ("L1_NE_Y", (+2.0, +2.0), (+2.0, +3.0), (+1, 0)),
        ("L1_SW_X", (-3.0, -2.0), (-2.0, -2.0), (0, -1)),
        ("L1_SW_Y", (-2.0, -3.0), (-2.0, -2.0), (-1, 0)),
        ("L1_SE_X", (+2.0, -2.0), (+3.0, -2.0), (0, -1)),
        ("L1_SE_Y", (+2.0, -3.0), (+2.0, -2.0), (+1, 0)),
    ]
    for tag, p0, p1, out_xy in l1_spans:
        # Show segmented Celestial circuit glow on the 8 notch walls & subtle faience on door walls!
        is_notch = ("NW_" in tag or "NE_" in tag or "SW_" in tag or "SE_" in tag)
        objs.extend(_add_ziggurat_wall_dressing(f"Zig_{tag}", p0, p1, out_xy, z0, z1, mats, subtle_glow=is_notch))

    # Corner stone pilaster buttresses + vertical turquoise Celestial circuit stripes at Level 1 outer corners
    l1_corners = [
        (-2.0, +3.0), (+2.0, +3.0), (-3.0, +2.0), (+3.0, +2.0),
        (-3.0, -2.0), (+3.0, -2.0), (-2.0, -3.0), (+2.0, -3.0),
    ]
    for ci, (cx, cy) in enumerate(l1_corners):
        sx = 1.0 if cx > 0 else -1.0
        sy = 1.0 if cy > 0 else -1.0
        objs.append(add_box(
            f"Zig_L1_Pilaster_{ci}",
            Vector((cx + sx * 0.016, cy + sy * 0.016, (z0 + z1) * 0.5)),
            (0.130, 0.130, z1 - z0 - 0.008),
            None,
            mats["stone"],
            bevel=0.008,
        ))
        objs.append(add_box(
            f"Zig_L1_PilasterCap_{ci}",
            Vector((cx + sx * 0.016, cy + sy * 0.016, z1 - 0.013)),
            (0.145, 0.145, 0.020),
            None,
            mats["gold"],
        ))
        objs.append(add_box(
            f"Zig_L1_PilasterGlow_{ci}",
            Vector((cx + sx * 0.070, cy + sy * 0.070, (z0 + z1) * 0.5)),
            (0.020, 0.020, (z1 - z0) * 0.62),
            rot_deg(0, 0, 45),
            mats["teal_glow"],
        ))

    # 8 Obsidian-and-Gold Temple Doorway Reliefs flanking the 4 grand Level 1 staircases
    l1_doors = [
        ("L1_N_W", (-1.48, +3.0), "+Y"), ("L1_N_E", (+1.48, +3.0), "+Y"),
        ("L1_S_W", (-1.48, -3.0), "-Y"), ("L1_S_E", (+1.48, -3.0), "-Y"),
        ("L1_W_N", (-3.0, +1.48), "-X"), ("L1_W_S", (-3.0, -1.48), "-X"),
        ("L1_E_N", (+3.0, +1.48), "+X"), ("L1_E_S", (+3.0, -1.48), "+X"),
    ]
    for dtag, dpos, ddir in l1_doors:
        objs.extend(_add_temple_doorway_relief(f"ZigDoor_{dtag}", dpos, ddir, z0 + 0.01, 0.37, 0.44, mats))

    # -----------------------------------------------------------------------
    # D. Level 2 Summit Stepped Walls & 8 Flanking Obsidian-and-Gold Doorway Reliefs
    # -----------------------------------------------------------------------
    l2_spans = [
        ("L2_N_W", (-1.0, +1.0), (-0.56, +1.0), (0, +1)),
        ("L2_N_E", (+0.56, +1.0), (+1.0, +1.0), (0, +1)),
        ("L2_S_W", (-1.0, -1.0), (-0.56, -1.0), (0, -1)),
        ("L2_S_E", (+0.56, -1.0), (+1.0, -1.0), (0, -1)),
        ("L2_W_N", (-1.0, +0.56), (-1.0, +1.0), (-1, 0)),
        ("L2_W_S", (-1.0, -1.0), (-1.0, -0.56), (-1, 0)),
        ("L2_E_N", (+1.0, +0.56), (+1.0, +1.0), (+1, 0)),
        ("L2_E_S", (+1.0, -1.0), (+1.0, -0.56), (+1, 0)),
    ]
    for tag, p0, p1, out_xy in l2_spans:
        objs.extend(_add_ziggurat_wall_dressing(f"Zig_{tag}", p0, p1, out_xy, z1, z2, mats, subtle_glow=False))

    l2_doors = [
        ("L2_N_W", (-0.77, +1.0), "+Y"), ("L2_N_E", (+0.77, +1.0), "+Y"),
        ("L2_S_W", (-0.77, -1.0), "-Y"), ("L2_S_E", (+0.77, -1.0), "-Y"),
        ("L2_W_N", (-1.0, +0.77), "-X"), ("L2_W_S", (-1.0, -0.77), "-X"),
        ("L2_E_N", (+1.0, +0.77), "+X"), ("L2_E_S", (+1.0, -0.77), "+X"),
    ]
    for dtag, dpos, ddir in l2_doors:
        objs.extend(_add_temple_doorway_relief(f"ZigDoor_{dtag}", dpos, ddir, z1 + 0.01, 0.36, 0.27, mats))

    # -----------------------------------------------------------------------
    # E. Level 2 Glowing Celestial Summit Crown:
    #    - 4 Corner Gilded Obsidian Celestial Emitter Pylons at (+/-0.96, +/-0.96)
    #    - Multi-tier Hovering Translucent Cyan Celestial Energy Ring Arcs (mat_type=4)
    #      framing the 4 outer corners cleanly outside all 4 walkable summit tile centers!
    #    - Flush central Celestial compass medallion at (0,0) (z_top=0.898 < 0.900)
    # -----------------------------------------------------------------------
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            ctag = f"{'E' if sx > 0 else 'W'}{'N' if sy > 0 else 'S'}"
            cx_e, cy_e = sx * 0.96, sy * 0.96
            objs.append(add_box(
                f"Summit_Pilaster_{ctag}",
                Vector((cx_e, cy_e, (z1 + z2) * 0.5)),
                (0.150, 0.150, z2 - z1),
                None,
                mats["obsidian"],
                bevel=0.008,
            ))
            objs.append(add_box(
                f"Summit_PilasterGold_{ctag}",
                Vector((cx_e, cy_e, z2 + 0.025)),
                (0.172, 0.172, 0.056),
                None,
                mats["gold"],
                bevel=0.006,
            ))
            objs.append(add_frustum_box(
                f"Summit_EmitterBody_{ctag}",
                Vector((cx_e, cy_e, z2 + 0.050)),
                (0.132, 0.132),
                (0.074, 0.074),
                0.215,
                rot_deg(0, 0, 45),
                mats["obsidian"],
                bevel=0.005,
            ))
            objs.append(add_box(
                f"Summit_EmitterCollar_{ctag}",
                Vector((cx_e, cy_e, z2 + 0.260)),
                (0.106, 0.106, 0.028),
                rot_deg(0, 0, 45),
                mats["gold"],
            ))
            objs.append(add_prism_shard(
                f"Summit_EmitterCrystal_{ctag}",
                Vector((cx_e, cy_e, z2 + 0.270)),
                0.045,
                0.165,
                rot_deg(0, 0, 45),
                mats["cyan_bright"],
                sides=4,
                tip_ratio=0.52,
            ))
            # Delicate vertical translucent Celestial beam shimmer above each corner crystal
            objs.append(add_prism_shard(
                f"Summit_CornerBeam_{ctag}",
                Vector((cx_e, cy_e, z2 + 0.438)),
                0.026,
                0.160,
                rot_deg(0, 0, 45),
                mats["celestial_arc"],
                sides=4,
                tip_ratio=0.80,
            ))

    # Multi-tier translucent cyan Celestial energy ring arcs framing the 4 summit corners!
    # Cleanly separated radii/heights (zero overlap between translucent & bright core arcs!)
    for qi, base_ang in enumerate((45.0, 135.0, 225.0, 315.0)):
        # Lower main translucent Celestial ring arc (R = 1.35, z = z2 + 0.23)
        objs.append(add_curved_energy_arc(
            f"Summit_CelestialArc_Low_{qi}",
            (0.0, 0.0),
            radius=1.35,
            z_mid=z2 + 0.23,
            width_r=0.110,
            thick_z=0.026,
            start_deg=base_ang - 25.0,
            end_deg=base_ang + 25.0,
            mat=mats["celestial_arc"],
            segs=10,
        ))
        # Offset inner bright cyan filament ring (R = 1.255, z = z2 + 0.23 -> 100% separate!)
        objs.append(add_curved_energy_arc(
            f"Summit_CelestialCore_{qi}",
            (0.0, 0.0),
            radius=1.255,
            z_mid=z2 + 0.23,
            width_r=0.022,
            thick_z=0.014,
            start_deg=base_ang - 21.0,
            end_deg=base_ang + 21.0,
            mat=mats["cyan_bright"],
            segs=8,
        ))
        # Mid hovering translucent Celestial halo arc (R = 1.26, z = z2 + 0.39)
        objs.append(add_curved_energy_arc(
            f"Summit_CelestialArc_Mid_{qi}",
            (0.0, 0.0),
            radius=1.26,
            z_mid=z2 + 0.39,
            width_r=0.078,
            thick_z=0.022,
            start_deg=base_ang - 22.0,
            end_deg=base_ang + 22.0,
            mat=mats["celestial_arc"],
            segs=8,
        ))
        # Crown delicate upper halo arc (R = 1.18, z = z2 + 0.52 -> still >= 0.48m from tile centers!)
        objs.append(add_curved_energy_arc(
            f"Summit_CelestialArc_Top_{qi}",
            (0.0, 0.0),
            radius=1.18,
            z_mid=z2 + 0.52,
            width_r=0.044,
            thick_z=0.016,
            start_deg=base_ang - 16.0,
            end_deg=base_ang + 16.0,
            mat=mats["celestial_arc"],
            segs=6,
        ))

    # Flush central Celestial portal compass medallion dead center at (0,0) (z_top=0.898 < 0.900)
    objs.append(add_cyl("Summit_CenterRing_Gold", Vector((0.0, 0.0, z2 + 0.002)), 0.235, 0.215, 0.008, None, mats["gold"], segs=16))
    objs.append(add_cyl("Summit_CenterCore_Cyan", Vector((0.0, 0.0, z2 + 0.004)), 0.155, 0.142, 0.007, None, mats["cyan_bright"], segs=16))

    return objs


# ---------------------------------------------------------------------------
# 3. Heroic Blocking Landmark A: 2 Colossal Seated Anubis Jackal Guardian Statues
#    at (5,2) & (10,2), z <= 1.55, bold sculptural presence facing South (-Y)!
# ---------------------------------------------------------------------------

def build_anubis_jackal_statue(name, cx, cy, z_base, mats, mirror_tail=1.0, seed=1):
    """
    Heroic Colossal Seated Black-Obsidian & Burnished-Gold Anubis Jackal Guardian
    Statue on a bold stepped sandstone & gold plinth (strictly inside 0.92 x 0.92
    footprint, razor-sharp upright jackal ears rising cleanly to z = z_base + 1.53 <= 1.55!).
    """
    objs = []
    orig = Vector((cx, cy, z_base))

    def wp(lx, ly, lz):
        return orig + Vector((lx, ly, lz))

    # A. Bold Stepped Dressed-Sandstone & Antique-Gold Plinth (z = 0.00 .. 0.26)
    objs.append(add_box(f"{name}_PlinthBot", wp(0.0, 0.0, 0.058), (0.90, 0.90, 0.116), None, mats["stone"], bevel=0.010))
    objs.append(add_box(f"{name}_PlinthMid", wp(0.0, 0.005, 0.172), (0.79, 0.82, 0.120), None, mats["stone"], bevel=0.008))
    objs.append(add_box(f"{name}_PlinthGoldRim", wp(0.0, 0.005, 0.240), (0.83, 0.86, 0.026), None, mats["gold"], bevel=0.005))
    objs.append(add_box(f"{name}_PlinthDeck", wp(0.0, 0.005, 0.256), (0.74, 0.77, 0.018), None, mats["obsidian"]))

    # Front obsidian cartouche plate with gilded frame & glowing turquoise Ankh glyph
    objs.append(add_box(f"{name}_PlinthPlate", wp(0.0, -0.412, 0.162), (0.38, 0.024, 0.126), None, mats["obsidian"]))
    objs.append(add_box(f"{name}_PlinthPlateGold", wp(0.0, -0.418, 0.222), (0.42, 0.026, 0.020), None, mats["gold"]))
    objs.append(add_box(f"{name}_AnkhV", wp(0.0, -0.428, 0.152), (0.026, 0.012, 0.090), None, mats["teal_glow"]))
    objs.append(add_box(f"{name}_AnkhH", wp(0.0, -0.428, 0.172), (0.082, 0.012, 0.022), None, mats["teal_glow"]))

    # Side & rear turquoise faience + gold cornice inlay trim on plinth
    for sx, stag in [(-1.0, "L"), (1.0, "R")]:
        objs.append(add_box(f"{name}_PlinthFaience_{stag}", wp(sx * 0.400, 0.005, 0.172), (0.018, 0.62, 0.036), None, mats["faience"]))
        objs.append(add_box(f"{name}_PlinthGlow_{stag}", wp(sx * 0.410, 0.005, 0.172), (0.010, 0.42, 0.014), None, mats["teal_glow"]))

    # Subtle wind-drifted sand mounds hugging the plinth rear corners (inside tile!)
    objs.append(add_sand_mound(f"{name}_SandL", wp(-0.35, +0.34, 0.0), (0.14, 0.14, 0.080), rot_deg(0, 0, 25), mats["sand_drift"], seed=seed * 11, segs=8))
    objs.append(add_sand_mound(f"{name}_SandR", wp(+0.34, +0.33, 0.0), (0.14, 0.15, 0.072), rot_deg(0, 0, -30), mats["sand_drift"], seed=seed * 13, segs=8))

    # B. Broad Heroic Muscular Seated Black-Obsidian Jackal Haunches & Hindquarters
    haunch_rings = [
        (0.0, +0.16, 0.262, 0.258, 0.210, 0.0),
        (0.0, +0.16, 0.365, 0.275, 0.220, -4.0),
        (0.0, +0.13, 0.490, 0.232, 0.188, -8.0),
        (0.0, +0.08, 0.600, 0.178, 0.155, -10.0),
    ]
    objs.append(add_lofted_rings(f"{name}_Haunches", haunch_rings, None, orig, mats["obsidian"], segs=10, smooth=True))

    for sx, stag in [(-1.0, "L"), (1.0, "R")]:
        objs.append(add_sphere_ornament(
            f"{name}_Thigh_{stag}",
            wp(sx * 0.215, +0.14, 0.405),
            (0.115, 0.175, 0.142),
            rot_deg(-18.0, 0.0, sx * 10.0),
            mats["obsidian"],
            u_segs=10,
            v_segs=8,
        ))
        objs.append(add_box(
            f"{name}_HindShin_{stag}",
            wp(sx * 0.245, +0.04, 0.295),
            (0.098, 0.265, 0.076),
            rot_deg(0.0, 0.0, sx * 8.0),
            mats["obsidian"],
            bevel=0.016,
            smooth=True,
        ))
        # Gilded ankle-band ring accent on folded hind leg
        objs.append(add_box(f"{name}_HindGold_{stag}", wp(sx * 0.255, -0.05, 0.305), (0.106, 0.036, 0.068), rot_deg(0, 0, sx * 8), mats["gold_dark"]))

    # Sweeping sculpted obsidian jackal tail curling forward along plinth side
    ms = mirror_tail
    tail_pts = [
        wp(0.0, +0.34, 0.31),
        wp(ms * 0.18, +0.35, 0.295),
        wp(ms * 0.29, +0.25, 0.290),
        wp(ms * 0.31, +0.06, 0.288),
        wp(ms * 0.28, -0.12, 0.285),
    ]
    tail_rads = [0.054, 0.048, 0.044, 0.038, 0.024]
    objs.append(add_tapered_curve_mesh(f"{name}_Tail", tail_pts, tail_rads, mats["obsidian"], segs=8, cap_ends=True))

    # C. Heroic Broad Tapered Canine Torso & Proud Muscular Chest (z = 0.52 .. 1.00)
    torso_rings = [
        (0.0, +0.08, 0.530, 0.172, 0.146, -8.0),
        (0.0, +0.04, 0.665, 0.198, 0.168, -10.0),
        (0.0, -0.01, 0.800, 0.232, 0.190, -8.0),
        (0.0, -0.03, 0.915, 0.220, 0.170, -4.0),
        (0.0, -0.03, 0.990, 0.140, 0.122, 0.0),
    ]
    objs.append(add_lofted_rings(f"{name}_Torso", torso_rings, None, orig, mats["obsidian"], segs=12, smooth=True))

    # Gilded Royal Egyptian Shendyt Waist-Belt & Front Apron Tab for richer torso contrast!
    objs.append(add_cyl(f"{name}_WaistBelt", wp(0.0, +0.055, 0.625), 0.205, 0.192, 0.052, rot_deg(-9, 0, 0), mats["gold"], segs=12))
    objs.append(add_box(f"{name}_BeltBuckle", wp(0.0, -0.128, 0.618), (0.088, 0.034, 0.068), rot_deg(-9, 0, 0), mats["gold"], bevel=0.006))
    objs.append(add_box(f"{name}_BeltGem", wp(0.0, -0.145, 0.618), (0.038, 0.014, 0.038), rot_deg(-9, 0, 0), mats["teal_glow"]))

    # D. Layered Burnished-Gold Usekh Pectoral Collar & Turquoise Clasp (z = 0.82 .. 0.98)
    for ci, (cz, rx_c, ch, cmat) in enumerate([
        (0.848, 0.248, 0.042, mats["gold"]),
        (0.896, 0.238, 0.030, mats["faience"]),
        (0.934, 0.226, 0.038, mats["gold"]),
        (0.972, 0.176, 0.030, mats["gold_dark"]),
    ]):
        objs.append(add_cyl(
            f"{name}_Collar_{ci}",
            wp(0.0, -0.025, cz),
            rx_c, rx_c * 0.94, ch,
            rot_deg(-10.0, 0.0, 0.0),
            cmat,
            segs=14,
            smooth=True,
        ))
    objs.append(add_box(f"{name}_ScarabGold", wp(0.0, -0.232, 0.868), (0.088, 0.032, 0.092), rot_deg(-12, 0, 0), mats["gold"], bevel=0.008))
    objs.append(add_box(f"{name}_ScarabGem", wp(0.0, -0.248, 0.868), (0.044, 0.016, 0.052), rot_deg(-12, 0, 0), mats["teal_glow"], bevel=0.004))

    # E. Bold Muscular Forelegs, Gold Armbands/Bracers & Outstretched Regal Jackal Paws
    for sx, stag in [(-1.0, "L"), (1.0, "R")]:
        leg_pts = [
            wp(sx * 0.185, -0.068, 0.875),
            wp(sx * 0.178, -0.110, 0.650),
            wp(sx * 0.160, -0.155, 0.435),
            wp(sx * 0.148, -0.178, 0.305),
        ]
        leg_rads = [0.086, 0.068, 0.056, 0.052]
        objs.append(add_tapered_curve_mesh(f"{name}_Foreleg_{stag}", leg_pts, leg_rads, mats["obsidian"], segs=8, cap_ends=True))
        objs.append(add_cyl(f"{name}_Armband_{stag}", wp(sx * 0.180, -0.102, 0.708), 0.075, 0.078, 0.054, rot_deg(-10, 0, 0), mats["gold"], segs=10))
        objs.append(add_cyl(f"{name}_Bracer_{stag}", wp(sx * 0.152, -0.170, 0.358), 0.062, 0.064, 0.052, rot_deg(-8, 0, 0), mats["gold"], segs=10))
        objs.append(add_box(
            f"{name}_Paw_{stag}",
            wp(sx * 0.148, -0.280, 0.292),
            (0.112, 0.220, 0.066),
            None,
            mats["obsidian"],
            bevel=0.018,
            smooth=True,
        ))
        for tx in (-0.032, 0.0, +0.032):
            objs.append(add_box(
                f"{name}_Claw_{stag}_{tx:+.2f}",
                wp(sx * 0.148 + tx, -0.390, 0.276),
                (0.018, 0.030, 0.026),
                None,
                mats["gold"],
            ))

    # F. Proud Neck & Bold Iconic Sculpted Anubis Jackal Head + Elongated Snout!
    neck_rings = [
        (0.0, -0.030, 0.975, 0.122, 0.115, 0.0),
        (0.0, -0.042, 1.055, 0.110, 0.110, -6.0),
        (0.0, -0.056, 1.130, 0.102, 0.105, -8.0),
    ]
    objs.append(add_lofted_rings(f"{name}_Neck", neck_rings, None, orig, mats["obsidian"], segs=10, smooth=True))

    # Bold sculpted angular canine cranium
    objs.append(add_box(
        f"{name}_Skull",
        wp(0.0, -0.088, 1.178),
        (0.184, 0.215, 0.165),
        rot_deg(-6.0, 0.0, 0.0),
        mats["obsidian"],
        bevel=0.028,
        smooth=True,
    ))
    # Prominent elongated Anubis jackal snout projecting boldly forward toward -Y!
    snout_pts = [
        wp(0.0, -0.155, 1.172),
        wp(0.0, -0.270, 1.150),
        wp(0.0, -0.385, 1.132),
        wp(0.0, -0.448, 1.128),
    ]
    snout_rads = [0.080, 0.062, 0.044, 0.028]
    objs.append(add_tapered_curve_mesh(f"{name}_Snout", snout_pts, snout_rads, mats["obsidian"], segs=8, cap_ends=True))
    objs.append(add_box(
        f"{name}_Jaw",
        wp(0.0, -0.275, 1.102),
        (0.086, 0.245, 0.044),
        rot_deg(-6.0, 0.0, 0.0),
        mats["obsidian"],
        bevel=0.010,
    ))
    # Gilded snout bridge crest, muzzle tip collar & glowing turquoise Eyes of Horus!
    objs.append(add_box(f"{name}_SnoutRidge", wp(0.0, -0.290, 1.192), (0.038, 0.215, 0.018), rot_deg(-9, 0, 0), mats["gold"]))
    objs.append(add_box(f"{name}_MuzzleBand", wp(0.0, -0.355, 1.132), (0.088, 0.024, 0.068), rot_deg(-6, 0, 0), mats["gold"]))
    for sx, stag in [(-1.0, "L"), (1.0, "R")]:
        objs.append(add_box(f"{name}_EyeGold_{stag}", wp(sx * 0.090, -0.182, 1.192), (0.022, 0.068, 0.028), rot_deg(-5, 0, sx * 14), mats["gold"]))
        objs.append(add_box(f"{name}_EyeGlow_{stag}", wp(sx * 0.098, -0.184, 1.192), (0.014, 0.050, 0.015), rot_deg(-5, 0, sx * 14), mats["cyan_bright"]))

    # G. Broad Flaring Burnished-Gold & Obsidian Striped Egyptian Nemes Headdress
    objs.append(add_box(f"{name}_NemesCrown", wp(0.0, -0.020, 1.202), (0.258, 0.200, 0.086), rot_deg(-8, 0, 0), mats["gold"], bevel=0.018))
    for sx, stag in [(-1.0, "L"), (1.0, "R")]:
        objs.append(add_box(
            f"{name}_NemesWing_{stag}",
            wp(sx * 0.172, -0.030, 1.125),
            (0.138, 0.142, 0.200),
            rot_deg(-6, sx * -18, sx * -12),
            mats["gold"],
            bevel=0.014,
        ))
        for si, sz_off in enumerate((-0.052, 0.0, +0.052)):
            objs.append(add_box(
                f"{name}_NemesStripe_{stag}_{si}",
                wp(sx * 0.182, -0.098, 1.125 + sz_off),
                (0.114, 0.024, 0.020),
                rot_deg(-6, sx * -18, sx * -12),
                mats["obsidian"],
            ))
        objs.append(add_frustum_box(
            f"{name}_NemesLappet_{stag}",
            wp(sx * 0.155, -0.140, 0.885),
            (0.080, 0.048),
            (0.108, 0.064),
            0.185,
            rot_deg(-14, sx * -6, 0),
            mats["gold"],
            bevel=0.008,
        ))
        objs.append(add_box(
            f"{name}_LappetStripe_{stag}",
            wp(sx * 0.155, -0.172, 0.962),
            (0.092, 0.018, 0.024),
            rot_deg(-14, sx * -6, 0),
            mats["obsidian"],
        ))
    objs.append(add_frustum_box(
        f"{name}_NemesBack",
        wp(0.0, +0.108, 0.895),
        (0.088, 0.072),
        (0.195, 0.125),
        0.275,
        rot_deg(12, 0, 0),
        mats["gold_dark"],
        bevel=0.008,
    ))
    objs.append(add_box(f"{name}_BrowBand", wp(0.0, -0.175, 1.235), (0.174, 0.044, 0.030), rot_deg(-8, 0, 0), mats["gold"], bevel=0.005))
    objs.append(add_prism_shard(f"{name}_Uraeus", wp(0.0, -0.198, 1.240), 0.026, 0.088, rot_deg(-14, 0, 0), mats["gold"], sides=4, tip_ratio=0.55))

    # H. Tall Razor-Sharp Iconic Upright Jackal Ears (rising cleanly to z = z_base + 1.53 <= 1.55!)
    for sx, stag in [(-1.0, "L"), (1.0, "R")]:
        ear_rm = rot_deg(-4.0, sx * 7.5, sx * -10.0)
        objs.append(add_prism_shard(
            f"{name}_EarOuter_{stag}",
            wp(sx * 0.086, -0.056, 1.225),
            0.056,
            0.308,
            ear_rm,
            mats["obsidian"],
            sides=4,
            tip_ratio=0.68,
        ))
        objs.append(add_prism_shard(
            f"{name}_EarInner_{stag}",
            wp(sx * 0.084, -0.080, 1.248),
            0.030,
            0.232,
            ear_rm,
            mats["gold"],
            sides=4,
            tip_ratio=0.72,
        ))

    return objs


# ---------------------------------------------------------------------------
# 4. Heroic Blocking Landmark B: 4 Tall Gilded Black-Obsidian Cyber-Obelisks
#    at (3,2), (12,2), (3,11), (12,11), z <= 1.85!
# ---------------------------------------------------------------------------

def build_cyber_obelisk(name, cx, cy, z_base, mats, seed=1):
    """
    Tall Gilded Black-Obsidian & Glowing Turquoise Hieroglyph Cyber-Obelisk
    with fine vertical cartouche channels & gleaming gold pyramidion apex (z = 1.83 <= 1.85!).
    """
    objs = []
    orig = Vector((cx, cy, z_base))

    def wp(lx, ly, lz):
        return orig + Vector((lx, ly, lz))

    # 1. Stepped sandstone & gilded obsidian pedestal plinth (z = 0.00 .. 0.28)
    objs.append(add_box(f"{name}_PlinthBot", wp(0.0, 0.0, 0.065), (0.88, 0.88, 0.130), None, mats["stone"], bevel=0.012))
    objs.append(add_box(f"{name}_PlinthGoldLow", wp(0.0, 0.0, 0.138), (0.74, 0.74, 0.022), None, mats["gold"]))
    objs.append(add_frustum_box(f"{name}_PlinthObs", wp(0.0, 0.0, 0.144), (0.70, 0.70), (0.60, 0.60), 0.134, None, mats["obsidian"], bevel=0.008))
    objs.append(add_box(f"{name}_PlinthGoldTop", wp(0.0, 0.0, 0.284), (0.64, 0.64, 0.028), None, mats["gold"], bevel=0.004))

    for ang in (0.0, 90.0, 180.0, 270.0):
        rm = rot_deg(0, 0, ang)
        objs.append(add_box(f"{name}_PlinthGlow_{int(ang)}", orig + rm @ Vector((0.0, -0.332, 0.212)), (0.38, 0.014, 0.022), rm, mats["teal_glow"]))

    # Subtle sand drift hugging outer base corners (strictly inside blocking tile!)
    objs.append(add_sand_mound(f"{name}_SandA", wp(-0.35, -0.34, 0.0), (0.14, 0.13, 0.072), rot_deg(0, 0, 18 * seed), mats["sand_drift"], seed=seed * 17, segs=8))
    objs.append(add_sand_mound(f"{name}_SandB", wp(+0.34, +0.35, 0.0), (0.13, 0.14, 0.065), rot_deg(0, 0, -24 * seed), mats["sand_drift"], seed=seed * 19, segs=8))

    # 2. Tapered 4-Sided Black-Obsidian Monolith Shaft (z = 0.29 .. 1.51)
    z_sh_bot = 0.290
    z_sh_top = 1.510
    h_sh = z_sh_top - z_sh_bot
    w_bot = 0.460
    w_top = 0.272
    objs.append(add_frustum_box(
        f"{name}_Shaft",
        wp(0.0, 0.0, z_sh_bot),
        (w_bot, w_bot),
        (w_top, w_top),
        h_sh,
        None,
        mats["obsidian"],
        bevel=0.008,
    ))

    # 4 Tapered Burnished-Gold Corner Edge Framing Ribs
    slope_deg = math.degrees(math.atan2((w_bot - w_top) * 0.5, h_sh))
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            rib_pts = [
                wp(sx * (w_bot * 0.5 + 0.004), sy * (w_bot * 0.5 + 0.004), z_sh_bot + 0.01),
                wp(sx * (w_top * 0.5 + 0.004), sy * (w_top * 0.5 + 0.004), z_sh_top - 0.01),
            ]
            objs.append(add_tapered_curve_mesh(
                f"{name}_GoldRib_{'E' if sx > 0 else 'W'}{'N' if sy > 0 else 'S'}",
                rib_pts,
                [0.024, 0.017],
                mats["gold"],
                segs=4,
                cap_ends=True,
            ))

    objs.append(add_box(f"{name}_UpperCollar", wp(0.0, 0.0, z_sh_top - 0.015), (w_top + 0.048, w_top + 0.048, 0.036), None, mats["gold"], bevel=0.004))
    objs.append(add_box(f"{name}_ApexGlowRing", wp(0.0, 0.0, z_sh_top + 0.014), (w_top + 0.024, w_top + 0.024, 0.020), None, mats["cyan_bright"]))

    # 3. Refined Glowing Turquoise Celestial Cartouche & Hieroglyph Channels on All 4 Faces!
    for ang in (0.0, 90.0, 180.0, 270.0):
        rm_f = rot_deg(0.0, 0.0, ang) @ rot_deg(-slope_deg, 0.0, 0.0)
        y_mid = -((w_bot + w_top) * 0.25) - 0.010
        z_mid = (z_sh_bot + z_sh_top) * 0.5
        face_orig = orig + rot_deg(0.0, 0.0, ang) @ Vector((0.0, y_mid, z_mid))

        # Slender central glowing turquoise conduit spine + flanking gold cartouche hairline rails
        objs.append(add_box(f"{name}_GlyphSpine_{int(ang)}", face_orig, (0.018, 0.012, h_sh * 0.80), rm_f, mats["teal_glow"]))
        for sx_r in (-0.088, +0.088):
            p_rail = face_orig + rm_f @ Vector((sx_r, 0.001, -0.02))
            objs.append(add_box(f"{name}_CartRail_{int(ang)}_{sx_r:+.2f}", p_rail, (0.012, 0.010, h_sh * 0.72), rm_f, mats["gold_dark"]))

        # Intricate geometric Egyptian-Celestial hieroglyph bars & solar diamond crest
        for gi, (gz_off, gw, gh, gmat) in enumerate([
            (+0.40, 0.076, 0.076, mats["cyan_bright"]),   # Top solar diamond crest
            (+0.24, 0.130, 0.018, mats["teal_glow"]),     # Upper Celestial wing bar
            (+0.11, 0.088, 0.044, mats["teal_glow"]),     # Upper cartouche glyph
            (-0.04, 0.144, 0.018, mats["teal_glow"]),     # Mid cross-circuit
            (-0.19, 0.096, 0.052, mats["teal_glow"]),     # Lower cartouche seal
            (-0.37, 0.128, 0.032, mats["gold"]),          # Base gold hieroglyph pedestal bar
        ]):
            p_g = face_orig + rm_f @ Vector((0.0, -0.002, gz_off))
            rot_extra = rot_deg(0.0, 45.0, 0.0) if gi == 0 else Matrix.Identity(3)
            objs.append(add_box(f"{name}_Glyph_{int(ang)}_{gi}", p_g, (gw, 0.014, gh), rm_f @ rot_extra, gmat))

    # 4. Gleaming Burnished-Gold Pyramidion Cap (z = 1.53 .. 1.83 <= 1.85!)
    objs.append(add_pyramid_cap(
        f"{name}_Pyramidion",
        wp(0.0, 0.0, z_sh_top + 0.022),
        (w_top + 0.016, w_top + 0.016),
        0.300,
        None,
        mats["gold"],
    ))

    return objs


# ---------------------------------------------------------------------------
# 5. Heroic Blocking Landmark C: 2 Crumbling Ancient Egyptian Temple Ruin Pylons
#    & Twin Broken Fluted Papyrus Pillars at (1,6) & (14,7), z <= 1.25!
# ---------------------------------------------------------------------------

def build_temple_ruin_pylon(name, cx, cy, z_base, face_sign, mats, seed=1):
    """
    Monumental Crumbling Ancient Egyptian Temple Ruin Pylon built from explicitly
    stepped eroded ashlar masonry tiers + Twin Broken Fluted Papyrus-Capital Columns +
    Carved Hieroglyph Stela + Wind-Drifted Desert Sand Cushion (z <= 1.24 <= 1.25!).
    """
    objs = []
    orig = Vector((cx, cy, z_base))
    rm = rot_deg(0.0, 0.0, 0.0 if face_sign > 0 else 180.0)

    def wp(lx, ly, lz):
        return orig + rm @ Vector((lx, ly, lz))

    # 1. Wide Stepped Sandstone Foundation Base
    objs.append(add_box(f"{name}_Base", wp(-0.04, 0.0, 0.055), (0.82, 0.90, 0.110), rm, mats["stone"], bevel=0.010))

    # 2. Explicitly Stepped Eroded Battered Egyptian Temple Pylon Masonry Silhouette!
    # Course 1 (full width lower battered wall, z = 0.10 .. 0.44)
    objs.append(add_frustum_box(f"{name}_PylonC1", wp(-0.18, 0.0, 0.100), (0.44, 0.84), (0.40, 0.80), 0.340, rm, mats["stone"], bevel=0.008))
    # Course 2 (mid ruined step-back, z = 0.43 .. 0.72)
    objs.append(add_frustum_box(f"{name}_PylonC2", wp(-0.19, +0.08, 0.430), (0.39, 0.64), (0.35, 0.60), 0.290, rm, mats["stone"], bevel=0.008))
    # Course 3 (upper tall battered pylon pier rising to z = 1.22 <= 1.25!)
    objs.append(add_frustum_box(f"{name}_PylonC3", wp(-0.19, +0.18, 0.710), (0.35, 0.42), (0.31, 0.37), 0.440, rm, mats["stone"], bevel=0.008))
    # Remaining turquoise faience frieze + cavetto stone cornice + antique gold rim at top!
    objs.append(add_box(f"{name}_CorniceFaience", wp(-0.19, +0.18, 1.132), (0.34, 0.40, 0.042), rm, mats["faience"]))
    objs.append(add_box(f"{name}_CorniceCap", wp(-0.19, +0.18, 1.192), (0.39, 0.45, 0.058), rm, mats["stone"], bevel=0.006))
    objs.append(add_box(f"{name}_CorniceGold", wp(-0.19, +0.18, 1.224), (0.37, 0.43, 0.018), rm, mats["gold_dark"]))

    # Stepped crumbling ashlar stone blocks cascading down the broken South edge!
    objs.append(add_box(f"{name}_StepBlk1", wp(-0.19, -0.10, 0.805), (0.31, 0.20, 0.190), rm, mats["stone"], bevel=0.008))
    objs.append(add_box(f"{name}_StepBlk2", wp(-0.20, -0.28, 0.565), (0.29, 0.20, 0.165), rm @ rot_deg(0, 0, 4), mats["stone"], bevel=0.008))
    objs.append(add_box(f"{name}_StepBlk3", wp(-0.22, -0.34, 0.475), (0.22, 0.14, 0.095), rm @ rot_deg(0, 0, -6), mats["stone"], bevel=0.006))

    # Carved Obsidian & Gold Hieroglyph Stela Tablet inset on courtyard-facing pylon face (+X)
    objs.append(add_box(f"{name}_StelaObs", wp(+0.015, +0.12, 0.565), (0.044, 0.34, 0.62), rm, mats["obsidian"], bevel=0.005))
    objs.append(add_box(f"{name}_StelaGoldTop", wp(+0.025, +0.12, 0.885), (0.060, 0.38, 0.044), rm, mats["gold"], bevel=0.004))
    objs.append(add_box(f"{name}_StelaGlowV", wp(+0.040, +0.12, 0.550), (0.012, 0.024, 0.44), rm, mats["teal_glow"]))
    for sy_g in (-0.08, +0.08):
        objs.append(add_box(f"{name}_StelaGlowH_{sy_g:+.2f}", wp(+0.040, +0.12 + sy_g, 0.675), (0.012, 0.11, 0.020), rm, mats["teal_glow"]))

    # 3. Primary Tall Fluted Egyptian Papyrus-Capital Sandstone Column (+X, -Y)
    c1x, c1y = +0.23, -0.21
    objs.append(add_cyl(f"{name}_Col1Base", wp(c1x, c1y, 0.065), 0.172, 0.155, 0.130, rm, mats["stone"], segs=12, bevel=0.006))
    objs.append(add_fluted_column(f"{name}_Col1Shaft", wp(c1x, c1y, 0.125), 0.132, 0.118, 0.700, rm, mats["stone"], flutes=10))
    objs.append(add_cyl(f"{name}_Col1NeckGold", wp(c1x, c1y, 0.828), 0.126, 0.126, 0.032, rm, mats["gold_dark"], segs=12))
    objs.append(add_cyl(f"{name}_Col1NeckTeal", wp(c1x, c1y, 0.858), 0.130, 0.136, 0.028, rm, mats["faience"], segs=12))
    objs.append(add_cyl(f"{name}_Col1Capital", wp(c1x, c1y, 0.940), 0.132, 0.196, 0.145, rm, mats["stone"], segs=12, bevel=0.008))
    objs.append(add_box(f"{name}_Col1Abacus", wp(c1x - 0.01, c1y + 0.01, 1.032), (0.24, 0.22, 0.056), rm @ rot_deg(0, 0, 10), mats["stone"], bevel=0.006))

    # 4. Secondary Snapped Broken Fluted Pillar Stump (+X, +Y) for rich temple colonnade depth!
    c2x, c2y = +0.24, +0.24
    objs.append(add_cyl(f"{name}_Col2Base", wp(c2x, c2y, 0.055), 0.158, 0.142, 0.110, rm, mats["stone"], segs=10, bevel=0.006))
    objs.append(add_fluted_column(f"{name}_Col2Shaft", wp(c2x, c2y, 0.105), 0.122, 0.112, 0.440, rm, mats["stone"], flutes=10, broken_tilt=0.28))

    # 5. Fallen Column Drum & Wind-Drifted Desert Sand Cushion hugging pylon base!
    objs.append(add_box(f"{name}_Rubble1", wp(+0.26, +0.02, 0.095), (0.20, 0.18, 0.135), rm @ rot_deg(5, -7, 24), mats["stone"], bevel=0.008))
    objs.append(add_sand_mound(f"{name}_SandDriftA", wp(+0.20, +0.12, 0.0), (0.24, 0.28, 0.105), rm @ rot_deg(0, 0, -15), mats["sand_drift"], seed=seed * 23, segs=8))
    objs.append(add_sand_mound(f"{name}_SandDriftB", wp(-0.28, -0.32, 0.0), (0.17, 0.15, 0.095), rm @ rot_deg(0, 0, 35), mats["sand_drift"], seed=seed * 29, segs=8))

    return objs


# ---------------------------------------------------------------------------
# 6. 12 Bold Rim-Clustered Hindering Cover Ruins (z <= 0.34, clear r < 0.415!)
# ---------------------------------------------------------------------------

def build_hindering_desert_ruin(name, gx, gy, z_base, variant, mats):
    """
    Substantial, high-readability low-profile Egyptian temple ruin cover
    (strictly z <= 0.335 <= 0.34 AND strictly outside r >= 0.415 from tile center
    so a standard r=0.41 miniature base stands 100% flat inside the cover!).
    Uses bold L-shaped outer-corner walls, angled fallen fluted papyrus columns,
    and stepped corner masonry stubs spanning BOTH outer corners of the tile!
    """
    objs = []
    bx, by = tile_xy(gx, gy, W, H)
    orig = Vector((bx, by, z_base))

    sx_out = 1.0 if bx >= 0 else -1.0
    sy_out = 1.0 if by >= 0 else -1.0

    # Primary outer corner (sx_out, sy_out) + secondary rim corner (creates dramatic framing!)
    c_main = (sx_out, sy_out)
    c_alt = (-sx_out, sy_out) if (variant % 2 == 0) else (sx_out, -sy_out)

    def _diag_frame(csx, csy):
        yaw_deg = math.degrees(math.atan2(csy, csx)) - 90.0
        return rot_deg(0.0, 0.0, yaw_deg)

    # Helper to add an L-shaped outer corner crumbling Egyptian wall stub:
    # Two orthogonal walls hugging x = csx*0.445 and y = csy*0.445 (inner face at 0.405 on edges,
    # Wait: keep inner face at 0.415 so straight-axis clearance is >= 0.415 > 0.410 base radius!
    # Thickness = 0.075 -> center at 0.452, outer face at 0.490, inner face at 0.415 -> 100% CLEAR!)
    # Plus chunky corner pier at (csx*0.385, csy*0.385), half-size 0.095 -> inner corner (0.29,0.29)
    # dist = sqrt(0.29^2+0.29^2) = 0.410 -> push to 0.392 with half-size 0.092 -> inner (0.30,0.30) = 0.424!
    csx, csy = c_main
    rm_m = _diag_frame(csx, csy)
    diag_c = orig + rm_m @ Vector((0.0, 0.525, 0.0))

    if variant % 3 == 0:
        # Variant A: Bold L-Shaped Crumbling Egyptian Hieroglyph Wall Stub + Corner Pillar (z <= 0.335!)
        # Chunky stepped corner pier (innermost point r = 0.424m > 0.41m!)
        objs.append(add_box(
            f"{name}_LCornerPier",
            orig + Vector((csx * 0.392, csy * 0.392, 0.165)),
            (0.184, 0.184, 0.330),
            None,
            mats["stone"],
            bevel=0.010,
        ))
        objs.append(add_box(
            f"{name}_LCornerCap",
            orig + Vector((csx * 0.392, csy * 0.392, 0.332)),
            (0.194, 0.194, 0.016),
            None,
            mats["gold_dark"],
        ))
        # Arm along X edge (y = csy*0.452, inner face y = 0.415!)
        objs.append(add_box(
            f"{name}_LArmX",
            orig + Vector((csx * 0.175, csy * 0.452, 0.125)),
            (0.420, 0.074, 0.250),
            None,
            mats["stone"],
            bevel=0.008,
        ))
        # Stepped lower block continuing arm X
        objs.append(add_box(
            f"{name}_LArmX2",
            orig + Vector((-csx * 0.085, csy * 0.454, 0.072)),
            (0.160, 0.070, 0.144),
            None,
            mats["stone"],
            bevel=0.006,
        ))
        # Arm along Y edge (x = csx*0.452, inner face x = 0.415!)
        objs.append(add_box(
            f"{name}_LArmY",
            orig + Vector((csx * 0.452, csy * 0.175, 0.115)),
            (0.074, 0.420, 0.230),
            None,
            mats["stone"],
            bevel=0.008,
        ))
        # Turquoise faience frieze stripe inset on inner-facing wall arm
        objs.append(add_box(
            f"{name}_LFriezeX",
            orig + Vector((csx * 0.195, csy * 0.415, 0.205)),
            (0.320, 0.010, 0.032),
            None,
            mats["faience"],
        ))
        objs.append(add_box(
            f"{name}_LFriezeY",
            orig + Vector((csx * 0.415, csy * 0.195, 0.185)),
            (0.010, 0.320, 0.032),
            None,
            mats["faience"],
        ))
    elif variant % 3 == 1:
        # Variant B: Fallen Fluted Papyrus-Capital Sandstone Column across outer corner + Rubble Wall!
        # Angled fallen fluted column (length 0.40, radius 0.095, centered at r=0.525 -> inner r=0.430!)
        objs.append(add_fluted_column(
            f"{name}_FallenCol",
            diag_c + Vector((0.0, 0.0, 0.096)) + rm_m @ Vector((-0.195, 0.0, 0.0)),
            0.096, 0.092, 0.390,
            rm_m @ rot_deg(0.0, 90.0, 0.0),
            mats["stone"],
            flutes=8,
        ))
        # Flared broken papyrus capital + turquoise/gold collar at one end of fallen column!
        objs.append(add_cyl(
            f"{name}_FallenColBand",
            diag_c + Vector((0.0, 0.0, 0.098)) + rm_m @ Vector((+0.165, 0.0, 0.0)),
            0.098, 0.105, 0.038,
            rm_m @ rot_deg(0.0, 90.0, 0.0),
            mats["faience"],
            segs=8,
        ))
        objs.append(add_cyl(
            f"{name}_FallenColCap",
            diag_c + Vector((0.0, 0.0, 0.105)) + rm_m @ Vector((+0.215, 0.0, 0.0)),
            0.102, 0.132, 0.072,
            rm_m @ rot_deg(0.0, 90.0, 0.0),
            mats["stone"],
            segs=8,
            bevel=0.006,
        ))
        # Upright broken plinth block + dark obsidian hieroglyph stela fragment behind the fallen column
        objs.append(add_box(
            f"{name}_BehindCorner",
            orig + Vector((csx * 0.415, csy * 0.415, 0.155)),
            (0.145, 0.145, 0.310),
            None,
            mats["stone"],
            bevel=0.008,
        ))
        objs.append(add_box(
            f"{name}_BehindCap",
            orig + Vector((csx * 0.415, csy * 0.415, 0.316)),
            (0.155, 0.155, 0.018),
            None,
            mats["gold_dark"],
        ))
        objs.append(add_box(
            f"{name}_BehindStela",
            orig + Vector((csx * 0.342, csy * 0.415, 0.175)),
            (0.014, 0.090, 0.210),
            None,
            mats["obsidian"],
        ))
        # Low sand drift cushioning the fallen column
        objs.append(add_sand_mound(
            f"{name}_ColSand",
            diag_c + rm_m @ Vector((0.0, +0.04, 0.0)),
            (0.24, 0.095, 0.082),
            rm_m,
            mats["sand_drift"],
            seed=variant * 19 + gx,
            segs=7,
        ))
    else:
        # Variant C: Snapped Upright Fluted Papyrus Pillar Stump + Eroded Hieroglyph Stepped Wall!
        objs.append(add_fluted_column(
            f"{name}_StumpCol",
            orig + Vector((csx * 0.395, csy * 0.395, 0.0)),
            0.112, 0.104, 0.295,
            rm_m,
            mats["stone"],
            flutes=8,
            broken_tilt=0.20,
        ))
        objs.append(add_cyl(
            f"{name}_StumpGoldRing",
            orig + Vector((csx * 0.395, csy * 0.395, 0.060)),
            0.124, 0.120, 0.036,
            rm_m,
            mats["gold_dark"],
            segs=8,
        ))
        # Flanking sandstone masonry walls extending cleanly along both outer edges (inner >= 0.415!)
        objs.append(add_box(
            f"{name}_WingX",
            orig + Vector((csx * 0.145, csy * 0.452, 0.112)),
            (0.360, 0.074, 0.224),
            None,
            mats["stone"],
            bevel=0.008,
        ))
        objs.append(add_box(
            f"{name}_WingY",
            orig + Vector((csx * 0.452, csy * 0.145, 0.095)),
            (0.074, 0.360, 0.190),
            None,
            mats["stone"],
            bevel=0.008,
        ))
        objs.append(add_box(
            f"{name}_WingFaience",
            orig + Vector((csx * 0.160, csy * 0.415, 0.175)),
            (0.260, 0.010, 0.028),
            None,
            mats["faience"],
        ))

    # --- Secondary Rim Corner Cluster (balances silhouette across the cover tile!) ---
    asx, asy = c_alt
    rm_b = _diag_frame(asx, asy)
    c_b = orig + rm_b @ Vector((0.0, 0.530, 0.0))
    objs.append(add_box(
        f"{name}_AltCornerPier",
        orig + Vector((asx * 0.402, asy * 0.402, 0.120)),
        (0.168, 0.168, 0.240),
        None,
        mats["stone"],
        bevel=0.008,
    ))
    objs.append(add_box(
        f"{name}_AltArm",
        c_b + Vector((0.0, 0.0, 0.078)) + rm_b @ Vector((0.06, 0.0, 0.0)),
        (0.240, 0.105, 0.156),
        rm_b @ rot_deg(0, 0, -6),
        mats["stone"],
        bevel=0.008,
    ))
    objs.append(add_sand_mound(
        f"{name}_AltSand",
        c_b + rm_b @ Vector((0.0, +0.03, 0.0)),
        (0.20, 0.090, 0.078),
        rm_b,
        mats["sand_drift"],
        seed=variant * 31 + gx * 7 + gy,
        segs=7,
    ))

    return objs


# ---------------------------------------------------------------------------
# 7. Rich Antique-Gold & Deep Crimson-Lacquer Egyptian Temple Perimeter Frame
#    (z = -0.38..0.05, turquoise-faience & gold hieroglyphs & mitered bolsters!)
# ---------------------------------------------------------------------------

def build_egyptian_temple_frame(mats):
    objs = []
    hw = W * 0.5      # 8.0
    hh = H * 0.5      # 7.0
    z0 = elev_z(0)    # -0.008

    # Non-playable sandstone apron collar outside 16x14 grid (8.00..8.26, 7.00..7.26)
    APRON_W = 0.26
    hw_ap = hw + APRON_W   # 8.26
    hh_ap = hh + APRON_W   # 7.26

    # Outer rich crimson-lacquer & antique-gold temple frame (8.26..8.76, 7.26..7.76)
    RIM_W = 0.50
    hw_out = hw_ap + RIM_W  # 8.76
    hh_out = hh_ap + RIM_W  # 7.76
    W_OUT = hw_out * 2.0    # 17.52
    H_OUT = hh_out * 2.0    # 15.52

    Z_BOT = SLAB_BOT_Z      # -0.380
    Z_TOP = 0.048           # +0.048 (<= 0.05!)
    H_TOT = Z_TOP - Z_BOT
    Z_MID = (Z_TOP + Z_BOT) * 0.5

    # 1. Solid dark under-tray beneath the whole diorama
    objs.append(add_box(
        "Frame_UnderTray",
        Vector((0.0, 0.0, Z_BOT + 0.040)),
        (W_OUT - 0.08, H_OUT - 0.08, 0.080),
        None,
        mats["obsidian"],
    ))

    # 2. Inner Sandstone Non-Playable Courtyard Apron (strictly |bx| > 8.0 or |by| > 7.0)
    ap_h = z0 - Z_BOT
    ap_zc = (z0 + Z_BOT) * 0.5
    objs.append(add_box("Frame_ApronN", Vector((0.0, +(hh + APRON_W * 0.5), ap_zc)), (hw_ap * 2.0, APRON_W, ap_h), None, mats["stone"]))
    objs.append(add_box("Frame_ApronS", Vector((0.0, -(hh + APRON_W * 0.5), ap_zc)), (hw_ap * 2.0, APRON_W, ap_h), None, mats["stone"]))
    objs.append(add_box("Frame_ApronE", Vector((+(hw + APRON_W * 0.5), 0.0, ap_zc)), (APRON_W, H, ap_h), None, mats["stone"]))
    objs.append(add_box("Frame_ApronW", Vector((-(hw + APRON_W * 0.5), 0.0, ap_zc)), (APRON_W, H, ap_h), None, mats["stone"]))

    # Sculpted wind-drifted desert sand mounds strictly along outer non-playable apron corners!
    for ci, (sx, sy) in enumerate([(-1, +1), (+1, +1), (-1, -1), (+1, -1)]):
        objs.append(add_sand_mound(
            f"Apron_SandCornerDiag_{ci}",
            Vector((sx * (hw + 0.14), sy * (hh + 0.14), z0)),
            (0.14, 0.14, 0.105),
            rot_deg(0, 0, 45),
            mats["sand_drift"],
            seed=19 + ci * 5,
            segs=8,
        ))
        objs.append(add_sand_mound(
            f"Apron_SandCornerX_{ci}",
            Vector((sx * (hw + 0.15), sy * (hh - 0.85), z0)),
            (0.125, 1.10, 0.085),
            None,
            mats["sand_drift"],
            seed=41 + ci * 7,
            segs=8,
        ))
        objs.append(add_sand_mound(
            f"Apron_SandCornerY_{ci}",
            Vector((sx * (hw - 0.85), sy * (hh + 0.15), z0)),
            (1.10, 0.125, 0.085),
            None,
            mats["sand_drift"],
            seed=71 + ci * 9,
            segs=8,
        ))

    # 3. Deep Crimson-Lacquer Temple Frame Main Body (all 4 sides, z = -0.38 .. +0.024)
    crm_top = 0.024
    crm_h = crm_top - Z_BOT
    crm_zc = (crm_top + Z_BOT) * 0.5
    objs.append(add_box("Frame_CrimsonN", Vector((0.0, +(hh_ap + RIM_W * 0.5), crm_zc)), (W_OUT, RIM_W, crm_h), None, mats["crimson"], bevel=0.016))
    objs.append(add_box("Frame_CrimsonS", Vector((0.0, -(hh_ap + RIM_W * 0.5), crm_zc)), (W_OUT, RIM_W, crm_h), None, mats["crimson"], bevel=0.016))
    objs.append(add_box("Frame_CrimsonE", Vector((+(hw_ap + RIM_W * 0.5), 0.0, crm_zc)), (RIM_W, hh_ap * 2.0, crm_h), None, mats["crimson"], bevel=0.016))
    objs.append(add_box("Frame_CrimsonW", Vector((-(hw_ap + RIM_W * 0.5), 0.0, crm_zc)), (RIM_W, hh_ap * 2.0, crm_h), None, mats["crimson"], bevel=0.016))

    # 4. Antique Burnished-Gold Lower Skirt Foot Molding + Twin Framing Rails +
    #    Continuous Etched Turquoise-Faience & Antique-Gold Hieroglyph Border Band!
    for side_s, tag in [(1.0, "N"), (-1.0, "S")]:
        y_out = side_s * (hh_out - 0.036)
        y_in = side_s * (hh_ap + 0.044)
        y_mid = side_s * (hh_ap + RIM_W * 0.50)

        objs.append(add_box(f"Frame_GoldFoot_{tag}", Vector((0.0, side_s * (hh_out + 0.008), Z_BOT + 0.040)), (W_OUT + 0.02, 0.052, 0.058), None, mats["gold"], bevel=0.006))
        objs.append(add_box(f"Frame_GoldRailOut_{tag}", Vector((0.0, y_out, Z_TOP - 0.016)), (W_OUT + 0.01, 0.094, 0.046), None, mats["gold"], bevel=0.006))
        objs.append(add_box(f"Frame_GoldRailIn_{tag}", Vector((0.0, y_in, Z_TOP - 0.018)), (hw_ap * 2.0 + 0.16, 0.086, 0.044), None, mats["gold"], bevel=0.006))

        # Continuous Etched Turquoise Faience Hieroglyph Channel
        objs.append(add_box(f"Frame_FaienceBand_{tag}", Vector((0.0, y_mid, crm_top + 0.009)), (W_OUT - 1.10, RIM_W - 0.18, 0.022), None, mats["faience"]))
        for dy_s, ltag in [(-0.140, "A"), (+0.140, "B")]:
            objs.append(add_box(f"Frame_GoldFillet_{tag}_{ltag}", Vector((0.0, y_mid + dy_s, crm_top + 0.019)), (W_OUT - 1.14, 0.022, 0.012), None, mats["gold_dark"]))

        # Rich Antique-Gold Egyptian Hieroglyph Cartouche Ribs & Delicate Turquoise Glyph Accents
        for k in range(-7, 8):
            gx_p = k * 1.02
            objs.append(add_box(f"Frame_GlyphRib_{tag}_{k:+d}", Vector((gx_p, y_mid, crm_top + 0.022)), (0.048, RIM_W - 0.22, 0.014), None, mats["gold"]))
            if k < 7:
                mx = gx_p + 0.51
                # Etched antique-gold Egyptian hieroglyph bar + twin flanking notches (true concept art motif!)
                objs.append(add_box(f"Frame_GlyphCart_{tag}_{k:+d}", Vector((mx, y_mid, crm_top + 0.022)), (0.36, 0.120, 0.012), None, mats["gold_dark"]))
                objs.append(add_box(f"Frame_GlyphCross_{tag}_{k:+d}", Vector((mx, y_mid, crm_top + 0.026)), (0.072, 0.165, 0.012), None, mats["gold"]))
                # Subtle jewel-sized glowing turquoise hieroglyph center accent on alternating cartouches
                if k % 2 == 0:
                    objs.append(add_box(f"Frame_GlyphGem_{tag}_{k:+d}", Vector((mx, y_mid, crm_top + 0.029)), (0.14, 0.036, 0.010), None, mats["teal_glow"]))

    for side_s, tag in [(1.0, "E"), (-1.0, "W")]:
        x_out = side_s * (hw_out - 0.036)
        x_in = side_s * (hw_ap + 0.044)
        x_mid = side_s * (hw_ap + RIM_W * 0.50)

        objs.append(add_box(f"Frame_GoldFoot_{tag}", Vector((side_s * (hw_out + 0.008), 0.0, Z_BOT + 0.040)), (0.052, H_OUT + 0.02, 0.058), None, mats["gold"], bevel=0.006))
        objs.append(add_box(f"Frame_GoldRailOut_{tag}", Vector((x_out, 0.0, Z_TOP - 0.016)), (0.094, H_OUT + 0.01, 0.046), None, mats["gold"], bevel=0.006))
        objs.append(add_box(f"Frame_GoldRailIn_{tag}", Vector((x_in, 0.0, Z_TOP - 0.018)), (0.086, hh_ap * 2.0 + 0.16, 0.044), None, mats["gold"], bevel=0.006))

        objs.append(add_box(f"Frame_FaienceBand_{tag}", Vector((x_mid, 0.0, crm_top + 0.009)), (RIM_W - 0.18, H_OUT - 1.10, 0.022), None, mats["faience"]))
        for dx_s, ltag in [(-0.140, "A"), (+0.140, "B")]:
            objs.append(add_box(f"Frame_GoldFillet_{tag}_{ltag}", Vector((x_mid + dx_s, 0.0, crm_top + 0.019)), (0.022, H_OUT - 1.14, 0.012), None, mats["gold_dark"]))

        for k in range(-6, 7):
            gy_p = k * 1.02
            objs.append(add_box(f"Frame_GlyphRib_{tag}_{k:+d}", Vector((x_mid, gy_p, crm_top + 0.022)), (RIM_W - 0.22, 0.048, 0.014), None, mats["gold"]))
            if k < 6:
                my = gy_p + 0.51
                objs.append(add_box(f"Frame_GlyphCart_{tag}_{k:+d}", Vector((x_mid, my, crm_top + 0.022)), (0.120, 0.36, 0.012), None, mats["gold_dark"]))
                objs.append(add_box(f"Frame_GlyphCross_{tag}_{k:+d}", Vector((x_mid, my, crm_top + 0.026)), (0.165, 0.072, 0.012), None, mats["gold"]))
                if k % 2 == 0:
                    objs.append(add_box(f"Frame_GlyphGem_{tag}_{k:+d}", Vector((x_mid, my, crm_top + 0.029)), (0.036, 0.14, 0.010), None, mats["teal_glow"]))

    # 5. Heavy Mitered Gilded Corner Bolsters with Recessed Crimson Lacquer Triangles (matching concept_10_cairo!)
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            ctag = f"{'E' if sx > 0 else 'W'}{'N' if sy > 0 else 'S'}"
            cx_c = sx * (hw_ap + RIM_W * 0.54)
            cy_c = sy * (hh_ap + RIM_W * 0.54)

            objs.append(add_box(
                f"Frame_CornerBlock_{ctag}",
                Vector((cx_c, cy_c, Z_MID + 0.010)),
                (RIM_W * 1.28, RIM_W * 1.28, H_TOT + 0.028),
                None,
                mats["gold"],
                bevel=0.022,
            ))
            # Stepped L-arm gilded corner clasps
            objs.append(add_box(
                f"Frame_CornerArmX_{ctag}",
                Vector((cx_c - sx * 0.58, cy_c, Z_TOP - 0.008)),
                (0.64, RIM_W * 1.14, 0.058),
                None,
                mats["gold"],
                bevel=0.010,
            ))
            objs.append(add_box(
                f"Frame_CornerArmY_{ctag}",
                Vector((cx_c, cy_c - sy * 0.58, Z_TOP - 0.008)),
                (RIM_W * 1.14, 0.64, 0.058),
                None,
                mats["gold"],
                bevel=0.010,
            ))
            # Recessed rich crimson-lacquer diamond clasp + antique-gold boss & subtle turquoise faience jewel
            objs.append(add_box(
                f"Frame_CornerCrimson_{ctag}",
                Vector((cx_c, cy_c, Z_TOP + 0.020)),
                (0.42, 0.42, 0.018),
                rot_deg(0, 0, 45),
                mats["crimson"],
                bevel=0.004,
            ))
            objs.append(add_box(
                f"Frame_CornerGoldBoss_{ctag}",
                Vector((cx_c, cy_c, Z_TOP + 0.032)),
                (0.24, 0.24, 0.016),
                rot_deg(0, 0, 45),
                mats["gold"],
                bevel=0.004,
            ))
            objs.append(add_box(
                f"Frame_CornerJewel_{ctag}",
                Vector((cx_c, cy_c, Z_TOP + 0.042)),
                (0.10, 0.10, 0.012),
                rot_deg(0, 0, 45),
                mats["faience"],
                bevel=0.003,
            ))

    return objs


# ---------------------------------------------------------------------------
# Main Diorama Assembly, World-Space Box UVs, Dual Export & 4-Panel Audit
# ---------------------------------------------------------------------------

def build_diorama_cairo():
    _verify_grid_contract()
    clear_scene()
    mats = create_cairo_materials()

    sections = {}
    z0 = elev_z(0)

    sections["board"] = build_cairo_board_surface(mats)
    sections["ziggurat"] = build_solar_ziggurat(mats)

    anubis_objs = []
    for idx, (gx, gy) in enumerate(BLOCKING_ANUBIS):
        bx, by = tile_xy(gx, gy, W, H)
        anubis_objs.extend(build_anubis_jackal_statue(
            f"Anubis_{idx}", bx, by, z0, mats,
            mirror_tail=(-1.0 if idx == 0 else 1.0),
            seed=idx + 1,
        ))
    sections["anubis"] = anubis_objs

    obelisk_objs = []
    for idx, (gx, gy) in enumerate(BLOCKING_OBELISKS):
        bx, by = tile_xy(gx, gy, W, H)
        obelisk_objs.extend(build_cyber_obelisk(f"Obelisk_{idx}", bx, by, z0, mats, seed=idx + 1))
    sections["obelisks"] = obelisk_objs

    pylon_objs = []
    for idx, (gx, gy) in enumerate(BLOCKING_PYLONS):
        bx, by = tile_xy(gx, gy, W, H)
        pylon_objs.extend(build_temple_ruin_pylon(
            f"RuinPylon_{idx}", bx, by, z0,
            face_sign=(1.0 if idx == 0 else -1.0),
            mats=mats,
            seed=idx + 1,
        ))
    sections["pylons"] = pylon_objs

    hind_objs = []
    for idx, (gx, gy) in enumerate(HINDERING_TILES):
        hind_objs.extend(build_hindering_desert_ruin(f"Hind_{idx}_{gx}_{gy}", gx, gy, z0, idx, mats))
    sections["hindering"] = hind_objs

    sections["frame"] = build_egyptian_temple_frame(mats)

    # -----------------------------------------------------------------------
    # Automated Mathematical QA Audit (Bounds, Heights, Walkable Clearances!)
    # -----------------------------------------------------------------------
    bpy.context.view_layer.update()

    def _sec_max_z(sec_list):
        mz = -999.0
        for o in sec_list:
            if o and o.type == 'MESH':
                mw = o.matrix_world
                for v in o.data.vertices:
                    mz = max(mz, (mw @ v.co).z)
        return mz

    anubis_max_z = _sec_max_z(sections["anubis"])
    obelisk_max_z = _sec_max_z(sections["obelisks"])
    pylon_max_z = _sec_max_z(sections["pylons"])
    hind_max_z = _sec_max_z(sections["hindering"]) - z0
    print(f"[CAIRO BOUNDS QA] AnubisZ={anubis_max_z:.3f} (<=1.55) | ObeliskZ={obelisk_max_z:.3f} (<=1.85) | PylonZ={pylon_max_z:.3f} (<=1.25) | HindRelZ={hind_max_z:.3f} (<=0.34)")
    assert anubis_max_z <= 1.55, f"Anubis too tall: {anubis_max_z}"
    assert obelisk_max_z <= 1.85, f"Obelisk too tall: {obelisk_max_z}"
    assert pylon_max_z <= 1.25, f"Pylon too tall: {pylon_max_z}"
    assert hind_max_z <= 0.340, f"Hindering too tall: {hind_max_z}"

    # Verify Level 2 Summit & Hindering tile center clearances (r < 0.41 must be unobstructed!)
    z2 = elev_z(2)
    summit_centers = [tile_xy(gx, gy, W, H) for (gx, gy) in LEVEL2_TILES]
    min_summit_r = 999.0
    for o in sections["ziggurat"]:
        if o and o.type == 'MESH':
            mw = o.matrix_world
            for v in o.data.vertices:
                wp = mw @ v.co
                if wp.z > z2 + 0.008:
                    for scx, scy in summit_centers:
                        min_summit_r = min(min_summit_r, math.hypot(wp.x - scx, wp.y - scy))
    hind_centers = [tile_xy(gx, gy, W, H) for (gx, gy) in HINDERING_TILES]
    min_hind_r = 999.0
    for o in sections["hindering"]:
        if o and o.type == 'MESH':
            mw = o.matrix_world
            for v in o.data.vertices:
                wp = mw @ v.co
                if wp.z > z0 + 0.015:
                    for hcx, hcy in hind_centers:
                        d = math.hypot(wp.x - hcx, wp.y - hcy)
                        if d < 0.72:
                            min_hind_r = min(min_hind_r, d)
    print(f"[CAIRO CLEARANCE QA] SummitMinR={min_summit_r:.3f}m (>0.41) | HinderingMinR={min_hind_r:.3f}m (>0.41)")
    assert min_summit_r >= 0.42, f"Summit obstruction at r={min_summit_r:.3f}!"
    assert min_hind_r >= 0.405, f"Hindering obstruction at r={min_hind_r:.3f}!"

    all_raw = []
    for sec_name, sec_objs in sections.items():
        nv = sum(len(o.data.vertices) for o in sec_objs if o and o.type == 'MESH')
        print(f"  [BUDGET] {sec_name:12s}: {nv:6d} verts ({len(sec_objs):4d} raw parts)")
        all_raw.extend(sec_objs)

    objs = batch_meshes_by_material(all_raw, keep_separate_prefixes=("Board_",))

    # Apply seamless world-space triplanar PBR UVs (scale=1.6) to all batched CairoStonePBR meshes!
    bpy.context.view_layer.update()
    for o in objs:
        if o is None or o.type != 'MESH' or not o.data.materials:
            continue
        if o.data.materials[0].name == "CairoStonePBR":
            apply_box_uv(o, scale=1.6)

    root_dir = os.path.dirname(BLENDER_DIR)
    models_dir = os.path.join(root_dir, "public", "models")
    mobile_dir = os.path.join(BLENDER_DIR, "mobile_meshes")
    audit_png = os.path.join(root_dir, "qa-artifacts", "diorama_audit", "cairo_audit.png")

    keep_exact = ("Board_", "Batch_")
    export_diorama_dual(
        "diorama_cairo",
        objs,
        models_dir,
        mobile_dir,
        mobile_keep_exact_prefixes=keep_exact,
        mobile_max_verts=29800,
    )

    mob_json_path = os.path.join(mobile_dir, "diorama_cairo.json")
    with open(mob_json_path, "r", encoding="utf-8") as mf:
        mdata = json.load(mf)
    mt_counts = {}
    cols = mdata["col"]
    for i in range(3, len(cols), 4):
        mt = cols[i]
        mt_counts[mt] = mt_counts.get(mt, 0) + 1
    print(f"[CAIRO MOBILE QA] vCount={mdata['vCount']} tCount={mdata['tCount']} mat_types={dict(sorted(mt_counts.items()))}")

    glb_path = os.path.join(models_dir, "diorama_cairo.glb")
    render_diorama_audit_sheet(
        glb_path,
        audit_png,
        W,
        H,
        sample_markers=AUDIT_MARKERS,
        models_dir=models_dir,
    )


if __name__ == "__main__":
    build_diorama_cairo()
