"""
HERO-TABLETOP — Full-3D Sculpted & Full-PBR-Textured Diorama Board:
                The Quantum Realm: Subatomic Nexus (14x14)

Museum-grade levitating cosmic-quantum tabletop diorama aligned 100.000% to the
14x14 tactical square grid (TILE_SIZE = 1.0, ELEV_H = 0.45) with full packed
high-resolution PBR texture maps (Albedo + Normal + Roughness + Emissive):
  - Elev 0 (z = -0.008): Deep starry subatomic cosmic nebula floor with delicate
    glowing cyan/magenta/gold holographic tile grid continuing seamlessly beneath
    the 4 floating islands and 4 suspended plasma light-bridges!
  - Elev 1 (z = +0.442, 48 walkable tiles):
      * 4 Floating Iridescent Crystal Islands (NW/NE/SW/SE 3x3 blocks, 32 walkable
        ring tiles) with dramatic chunky tapered faceted crystalline rock undersides
        hovering above the starry void, iridescent underside crystal veins, sleek
        antique-gold architectural collars, and 4 sculpted antique-gold & crystal
        staircases descending cleanly inward toward the central cosmic floor.
      * 4 Suspended Glowing Plasma Energy Light-Bridges (16 walkable tiles) as thin
        levitating energy beams (z = 0.365..0.442) with wide-open cosmic nebula
        visible underneath, flanked by unbroken cyan->violet->magenta translucent
        plasma energy side rails and heavy antique-gold emitter clasp housings!
  - Heroic Blocking Landmarks (8 tiles):
      * 2 Floating Golden Pym-Particle Armillary Gyroscope Rings on NW (3,3) &
        SE (10,10) rising cleanly from tiered antique-gold pedestals (z = 0.442..1.545).
      * 2 Giant Iridescent Faceted Quartz Polyhedra on NE (10,3) & SW (3,10)
        rising from 6-prong golden crystal pedestals (z = 0.442..1.445) with
        layered opalescent + dual-tone cyan/magenta inner crystal refractions!
      * 4 Tall Translucent Cyan & Hot-Magenta Quantum Crystal Starburst Clusters
        on the lower cosmic floor at (1,6), (12,7), (6,1), (7,12) (z <= 1.24).
  - Hindering Cover (8 tiles, z <= 0.34, rim-clustered with clear tile centers!):
      (5,5), (8,5), (5,8), (8,8), (6,6), (7,7), (1,3), (12,10) — glowing translucent
      turquoise cellular bubble clusters & faceted pink/cyan subatomic shards.
  - 4 Paired Corner Quantum Warp Rings (walkable elevated island corners):
      (2,2) <-> (11,11) (electric cyan) & (11,2) <-> (2,11) (hot magenta), framed
      strictly along the outer corner rim (r > 0.48) with twin iconic vertical
      antique-gold & glowing neon portal ring arches integrated into the island corner!
  - Perimeter Frame: Museum-grade beveled obsidian-and-antique-gold octagonal-
    cornered frame (z = -0.38..0.082) with inlaid gold geometric filigree & subtle
    glowing cosmic-teal recessed trim (South center kept low and wide open!).

Outputs:
  - D:\\heroclix\\public\\models\\diorama_quantum.glb
  - D:\\heroclix\\blender\\mobile_meshes\\diorama_quantum.json  (<= 30,000 verts)
  - D:\\heroclix\\qa-artifacts\\diorama_audit\\quantum_audit.png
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
    clear_scene,
    link_obj,
    rot_deg,
    set_smooth,
)
from terrain_core import (
    add_arch_curve,
    add_extruded_poly,
    add_prism_shard,
    add_sphere_ornament,
    add_torus_ring,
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
    srgb_to_lin_rgb,
    tile_xy,
)


# ---------------------------------------------------------------------------
# EXACT 14x14 TACTICAL GRID CONTRACT
# ---------------------------------------------------------------------------

W, H = 14, 14

ISLAND_NW = {(x, y) for x in (2, 3, 4) for y in (2, 3, 4)}
ISLAND_NE = {(x, y) for x in (9, 10, 11) for y in (2, 3, 4)}
ISLAND_SW = {(x, y) for x in (2, 3, 4) for y in (9, 10, 11)}
ISLAND_SE = {(x, y) for x in (9, 10, 11) for y in (9, 10, 11)}
ALL_ISLAND_TILES = ISLAND_NW | ISLAND_NE | ISLAND_SW | ISLAND_SE

BRIDGE_N = {(x, 3) for x in (5, 6, 7, 8)}
BRIDGE_S = {(x, 10) for x in (5, 6, 7, 8)}
BRIDGE_W = {(3, y) for y in (5, 6, 7, 8)}
BRIDGE_E = {(10, y) for y in (5, 6, 7, 8)}
ALL_BRIDGE_TILES = BRIDGE_N | BRIDGE_S | BRIDGE_W | BRIDGE_E

BLOCKING_ARMILLARY = [(3, 3), (10, 10)]
BLOCKING_POLYHEDRA = [(10, 3), (3, 10)]
ISLAND_CENTERS = set(BLOCKING_ARMILLARY) | set(BLOCKING_POLYHEDRA)

BLOCKING_FLOOR_CRYSTALS = [(1, 6), (12, 7), (6, 1), (7, 12)]

HINDERING_TILES = [
    (5, 5), (8, 5), (5, 8), (8, 8),
    (6, 6), (7, 7), (1, 3), (12, 10),
]

WARP_RINGS = [
    # (gx, gy, sx, sy, color_key, tag)
    (2, 2, -1.0, +1.0, "cyan", "NW"),
    (11, 11, +1.0, -1.0, "cyan", "SE"),
    (11, 2, +1.0, +1.0, "magenta", "NE"),
    (2, 11, -1.0, -1.0, "magenta", "SW"),
]

AUDIT_MARKERS = [
    (6, 13, 0, "#3b82f6"),  # South lower cosmic floor
    (6, 3, 1, "#22c55e"),   # North floating plasma light-bridge
    (2, 2, 1, "#f59e0b"),   # NW floating island Cyan Warp Ring
    (11, 11, 1, "#ef4444"), # SE floating island Cyan Warp Ring
]


def _verify_grid_contract():
    walkable_islands = ALL_ISLAND_TILES - ISLAND_CENTERS
    assert len(walkable_islands) == 32
    assert len(ALL_BRIDGE_TILES) == 16
    assert len(walkable_islands | ALL_BRIDGE_TILES) == 48
    assert not (ALL_ISLAND_TILES & ALL_BRIDGE_TILES)
    blk_floor = set(BLOCKING_FLOOR_CRYSTALS)
    hnd = set(HINDERING_TILES)
    assert len(blk_floor) == 4
    assert len(hnd) == 8
    elev_all = ALL_ISLAND_TILES | ALL_BRIDGE_TILES
    assert not (elev_all & blk_floor)
    assert not (elev_all & hnd)
    assert not (blk_floor & hnd)
    for gx, gy, _, _, _, _ in WARP_RINGS:
        assert (gx, gy) in walkable_islands
    for gx, gy, ev, _ in AUDIT_MARKERS:
        if ev == 1:
            assert (gx, gy) in (walkable_islands | ALL_BRIDGE_TILES)
        else:
            assert (gx, gy) not in elev_all
            assert (gx, gy) not in blk_floor
            assert (gx, gy) not in hnd


# ---------------------------------------------------------------------------
# Crisp Low-Poly Architectural & Crystalline Primitives + Material Batching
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


def add_cyl(name, center, r1, r2, depth, rot_mat3, mat, segs=8, bevel=0.0, smooth=False):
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


def add_faceted_polyhedron(name, center, radius, mat, subdivisions=1, rot_mat3=None, scale_vec=(1.0, 1.0, 1.0)):
    """Razor-sharp flat-shaded faceted icosahedron / quantum crystal polyhedron."""
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=subdivisions, radius=radius)
    bmesh.ops.scale(bm, vec=scale_vec, verts=bm.verts)
    rm = rot_mat3.to_4x4() if rot_mat3 is not None else Matrix.Identity(4)
    bmesh.ops.transform(bm, matrix=Matrix.Translation(center) @ rm, verts=bm.verts)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    link_obj(obj)
    obj.data.materials.append(mat)
    return obj


def add_octahedron(name, center, radius, mat, rot_mat3=None, z_stretch=1.0):
    """Crisp 8-face faceted diamond octahedron for inner quartz refractions."""
    bm = bmesh.new()
    top = bm.verts.new(Vector((0.0, 0.0, radius * z_stretch)))
    bot = bm.verts.new(Vector((0.0, 0.0, -radius * z_stretch)))
    ring = [
        bm.verts.new(Vector((radius, 0.0, 0.0))),
        bm.verts.new(Vector((0.0, radius, 0.0))),
        bm.verts.new(Vector((-radius, 0.0, 0.0))),
        bm.verts.new(Vector((0.0, -radius, 0.0))),
    ]
    for i in range(4):
        ni = (i + 1) % 4
        bm.faces.new((ring[i], ring[ni], top))
        bm.faces.new((ring[ni], ring[i], bot))
    rm = rot_mat3.to_4x4() if rot_mat3 is not None else Matrix.Identity(4)
    bmesh.ops.transform(bm, matrix=Matrix.Translation(center) @ rm, verts=bm.verts)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    link_obj(obj)
    obj.data.materials.append(mat)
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
# Full High-Resolution PBR Material Suite (Packed Albedo/Normal/Rough/Emissive)
# ---------------------------------------------------------------------------

def create_quantum_materials():
    tex_dir = os.path.join(BLENDER_DIR, "diorama_tex")
    p = lambda fn: os.path.join(tex_dir, fn)

    mat_board = make_textured_pbr_mat(
        "QuantumBoardPBR",
        albedo_path=p("quantum_board_albedo.jpg"),
        normal_path=p("quantum_board_normal.png"),
        rough_path=p("quantum_board_rough.jpg"),
        emissive_path=p("quantum_board_emissive.jpg"),
        metallic=0.0,
        roughness=0.50,
        normal_strength=0.95,
        emission_strength=1.15,
        mobile_mat_type=5,
        mobile_hex="#2d1b54",
    )

    mat_crystal = make_textured_pbr_mat(
        "QuantumCrystalPBR",
        albedo_path=p("quantum_crystal_albedo.jpg"),
        normal_path=p("quantum_crystal_normal.png"),
        rough_path=p("quantum_crystal_rough.jpg"),
        emissive_path=p("quantum_crystal_albedo.jpg"),
        metallic=0.08,
        roughness=0.35,
        normal_strength=1.15,
        emission_strength=0.42,
        mobile_mat_type=7,
        mobile_hex="#432874",
    )

    return {
        # High-resolution packed PBR textures
        "board": mat_board,
        "crystal": mat_crystal,

        # Matte Obsidian & Deep Cosmic Architectural Slate (zero shiny plastic!)
        "obsidian_frame": make_diorama_mat("QuantumObsidianFrame", "#151622", roughness=0.76, metallic=0.12, mobile_mat_type=0),
        "obsidian_slate": make_diorama_mat("QuantumObsidianSlate", "#232138", roughness=0.80, metallic=0.08, mobile_mat_type=0),

        # Crisp Metallic Antique Gold & Deep Recessed Bronze
        "antique_gold": make_diorama_mat("QuantumAntiqueGold", "#cca152", roughness=0.32, metallic=0.82, mobile_mat_type=1),
        "bright_gold": make_diorama_mat("QuantumBrightGold", "#e2be72", roughness=0.28, metallic=0.86, mobile_mat_type=1),
        "aged_bronze": make_diorama_mat("QuantumAgedBronze", "#7b5c2a", roughness=0.40, metallic=0.72, mobile_mat_type=1),

        # Vivid Emissive Energy Cores, Portal Neon Tubes & Subtle Recessed Trim (mobile_mat_type=3)
        "gold_glow": make_diorama_mat(
            "QuantumGoldGlow", "#fef08a", roughness=0.22, metallic=0.10,
            emission_hex="#f59e0b", emission_strength=3.6, mobile_mat_type=3,
        ),
        "cyan_glow": make_diorama_mat(
            "QuantumCyanGlow", "#67e8f9", roughness=0.20, metallic=0.0,
            emission_hex="#06b6d4", emission_strength=3.4, mobile_mat_type=3,
        ),
        "magenta_glow": make_diorama_mat(
            "QuantumMagentaGlow", "#f0abfc", roughness=0.20, metallic=0.0,
            emission_hex="#d946ef", emission_strength=3.4, mobile_mat_type=3,
        ),
        "violet_glow": make_diorama_mat(
            "QuantumVioletGlow", "#c4b5fd", roughness=0.20, metallic=0.0,
            emission_hex="#8b5cf6", emission_strength=2.8, mobile_mat_type=3,
        ),
        "teal_trim": make_diorama_mat(
            "QuantumTealTrim", "#1f9d99", roughness=0.30, metallic=0.0,
            emission_hex="#0d9488", emission_strength=0.95, mobile_mat_type=3,
        ),

        # Translucent Iridescent Crystals, Energy Rails & Cellular Bubbles (mobile_mat_type=4)
        "crys_cyan": make_diorama_mat(
            "QuantumCrysCyanGlass", "#67e8f9", roughness=0.18, metallic=0.05,
            emission_hex="#0ea5e9", emission_strength=1.30, alpha=0.58, mobile_mat_type=4,
        ),
        "crys_magenta": make_diorama_mat(
            "QuantumCrysMagentaGlass", "#f0abfc", roughness=0.18, metallic=0.05,
            emission_hex="#c026d3", emission_strength=1.30, alpha=0.58, mobile_mat_type=4,
        ),
        "crys_irid": make_diorama_mat(
            "QuantumCrysIridGlass", "#ddd6fe", roughness=0.16, metallic=0.08,
            emission_hex="#8b5cf6", emission_strength=0.82, alpha=0.44, mobile_mat_type=4,
        ),
        "crys_violet": make_diorama_mat(
            "QuantumCrysVioletGlass", "#a78bfa", roughness=0.18, metallic=0.05,
            emission_hex="#7c3aed", emission_strength=1.15, alpha=0.56, mobile_mat_type=4,
        ),
        "bubble_glass": make_diorama_mat(
            "QuantumBubbleGlass", "#5eead4", roughness=0.14, metallic=0.02,
            emission_hex="#22d3ee", emission_strength=0.95, alpha=0.56, mobile_mat_type=4,
        ),
    }


# ---------------------------------------------------------------------------
# 1. Carved 14x14 Cosmic Nebula Board Surface + Under-Void Starry Floor
# ---------------------------------------------------------------------------

def _build_under_void_starry_floor(mats):
    """
    Build seamless starry cosmic nebula floor tiles at z = elev_z(0) (-0.008) strictly
    underneath the 4 floating islands & 4 suspended light-bridges (ZERO overlap with
    ground tiles -> zero Z-fighting!). Uses exact tile-aligned shifted planar UVs into
    pure starry nebula regions of quantum_board_albedo.jpg so the glowing galactic grid
    continues unbroken right under every floating plasma bridge and floating island!
    """
    bm = bmesh.new()
    col_layer = bm.loops.layers.color.new("Col")
    uv_layer = bm.loops.layers.uv.new("UVMap")
    z0 = elev_z(0)
    rng = random.Random(1699)

    def _uv_shift(gx, gy):
        if (gx, gy) in BRIDGE_N:
            return (0, +2)
        if (gx, gy) in BRIDGE_S:
            return (0, -2)
        if (gx, gy) in BRIDGE_W:
            return (+2, 0)
        if (gx, gy) in BRIDGE_E:
            return (-2, 0)
        if (gx, gy) in ISLAND_NW:
            return (+3, +3)
        if (gx, gy) in ISLAND_NE:
            return (-3, +3)
        if (gx, gy) in ISLAND_SW:
            return (+3, -3)
        return (-3, -3)  # ISLAND_SE

    hw = W * 0.5
    hh = H * 0.5
    elev_all = sorted(ALL_ISLAND_TILES | ALL_BRIDGE_TILES)
    for gx, gy in elev_all:
        bx, by = tile_xy(gx, gy, W, H)
        dgx, dgy = _uv_shift(gx, gy)
        u_off = dgx / float(W)
        v_off = -dgy / float(H)
        h = 0.498
        pts = [
            (bx - h, by - h, z0),
            (bx + h, by - h, z0),
            (bx + h, by + h, z0),
            (bx - h, by + h, z0),
        ]
        vs = [bm.verts.new(Vector(p)) for p in pts]
        f = bm.faces.new(vs)
        c_srgb = hex_vary("#171133", rng.uniform(-0.015, 0.018), rng.uniform(-0.01, 0.01))
        lin_c = (*srgb_to_lin_rgb(*c_srgb), 1.0)
        for loop in f.loops:
            p = loop.vert.co
            u = (p.x + hw) / float(W) + u_off
            v = (p.y + hh) / float(H) + v_off
            loop[uv_layer].uv = (u, v)
            loop[col_layer] = lin_c

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new("Board_UnderVoidFloor")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new("Board_UnderVoidFloor", mesh)
    link_obj(obj)
    obj.data.materials.append(mats["board"])
    return obj


def build_quantum_board_surface(mats):
    objs = []
    rng = random.Random(202609)
    tile_specs = {}
    z0 = elev_z(0)
    z1 = elev_z(1)

    for gy in range(H):
        for gx in range(W):
            d_var = rng.uniform(-0.018, 0.018)
            w_var = rng.uniform(-0.012, 0.012)
            if (gx, gy) in ALL_ISLAND_TILES:
                # Sleek floating island deck slab (z = 0.365..0.442) leaving generous crystal rock underside below!
                tile_specs[(gx, gy)] = {
                    "z_top": z1,
                    "z_bot": 0.365,
                    "top_srgb": hex_vary("#362b63", d_var, w_var),
                    "side_srgb": hex_vary("#432874", d_var * 0.7, 0.0),
                    "bevel_xy": 0.024,
                    "bevel_z": 0.014,
                    "shrink": 0.008,
                }
            elif (gx, gy) in ALL_BRIDGE_TILES:
                # Suspended thin glowing plasma light-bridge slab (z = 0.368..0.442) — open cosmic void underneath!
                is_horiz = (gy in (3, 10))
                t_pos = ((gx - 5) / 3.0) if is_horiz else ((gy - 5) / 3.0)
                br_hex = "#1ea7c8" if t_pos < 0.34 else ("#7c4fd4" if t_pos < 0.67 else "#c038cf")
                tile_specs[(gx, gy)] = {
                    "z_top": z1,
                    "z_bot": 0.368,
                    "top_srgb": hex_vary(br_hex, d_var * 0.5, 0.0),
                    "side_srgb": hex_vary("#4a2d7c", d_var * 0.5, 0.0),
                    "bevel_xy": 0.018,
                    "bevel_z": 0.010,
                    "shrink": 0.006,
                }
            else:
                # Lower Starry Subatomic Cosmic Nebula Floor (elev = 0, z = -0.008)
                bx, by = tile_xy(gx, gy, W, H)
                dist = math.hypot(bx, by)
                base_hex = "#241446" if dist < 3.0 else ("#141538" if (gx + gy) % 2 == 0 else "#1c1238")
                tile_specs[(gx, gy)] = {
                    "z_top": z0,
                    "z_bot": SLAB_BOT_Z,
                    "top_srgb": hex_vary(base_hex, d_var, w_var),
                    "side_srgb": hex_vary("#110d24", d_var * 0.4, 0.0),
                    "bevel_xy": 0.014,
                    "bevel_z": 0.007,
                    "shrink": 0.003,
                }

    board_obj = build_carved_board_surface(
        "Board_QuantumGrid",
        W, H,
        tile_specs,
        mat=mats["board"],
        slab_bot_z=SLAB_BOT_Z,
        wall_mat=mats["crystal"],
        wall_uv_scale=1.5,
    )
    objs.append(board_obj)

    # Seamless starry nebula floor directly beneath the 4 islands & 4 floating light-bridges!
    objs.append(_build_under_void_starry_floor(mats))

    # Solid dark obsidian under-slab backing right beneath the ground seam level (z = -0.052)
    objs.append(add_box(
        "Board_CosmicBacking",
        Vector((0.0, 0.0, -0.052)),
        (W + 0.04, H + 0.04, 0.042),
        None, mats["obsidian_frame"],
    ))

    return objs


# ---------------------------------------------------------------------------
# 2. 4 Floating Iridescent Crystal Islands: Bold Faceted Undersides & Collars
# ---------------------------------------------------------------------------

def _build_island_crystal_underside(name, cx, cy, seed, mats):
    """
    Sculpted dramatic, chunky tapered faceted crystalline rock keel hovering beneath
    each 3x3 floating island (z = 0.055..0.372), clearly levitating above the starry
    nebula floor (z = -0.008) with bold angular crystal flanks catching light from all
    3/4 and low tabletop angles! Textured with QuantumCrystalPBR (box UV scale 1.5)
    plus glowing iridescent translucent crystal facet ledges!
    """
    rng = random.Random(seed)
    objs = []

    bm = bmesh.new()
    # 16 perimeter segments for crisp, bold chiseled crystalline facets hugging the 3x3 silhouette!
    n_seg = 16
    angles = [2.0 * math.pi * i / n_seg + math.pi / n_seg for i in range(n_seg)]

    def _sq_rad(ang, half_sz, chamfer=0.88):
        ca, sa = abs(math.cos(ang)), abs(math.sin(ang))
        r_sq = half_sz / max(ca, sa, 1e-4)
        r_oct = half_sz * 1.4142 * chamfer / max(ca + sa, 1e-4)
        return min(r_sq, r_oct)

    ring_top = []
    ring_hi = []
    ring_lo = []
    for i, a in enumerate(angles):
        # Bold steep chiseled crystal rock walls right beneath the antique-gold collar
        # tapering sharply into hovering faceted amethyst-teal crystal keels!
        jit_h = 0.96 + 0.08 * ((i * 3 + seed) % 3) * 0.5
        jit_l = 0.86 + 0.20 * ((i * 5 + seed + 1) % 3) * 0.5
        rt = _sq_rad(a, 1.49, chamfer=0.96)
        rh = _sq_rad(a + 0.03 * (1 if i % 2 == 0 else -1), 1.48, chamfer=0.92) * jit_h
        rl = _sq_rad(a - 0.07 * (1 if i % 2 == 0 else -1), 1.12, chamfer=0.84) * jit_l
        zt = 0.372
        zh = 0.238 + (0.036 if i % 2 == 0 else -0.024)
        zl = 0.118 + (0.026 if i % 3 == 0 else -0.018)
        ring_top.append(bm.verts.new(Vector((cx + math.cos(a) * rt, cy + math.sin(a) * rt, zt))))
        ring_hi.append(bm.verts.new(Vector((cx + math.cos(a) * rh, cy + math.sin(a) * rh, zh))))
        ring_lo.append(bm.verts.new(Vector((cx + math.cos(a) * rl, cy + math.sin(a) * rl, zl))))

    apex = bm.verts.new(Vector((cx + rng.uniform(-0.06, 0.06), cy + rng.uniform(-0.06, 0.06), 0.050)))

    bm.faces.new(ring_top)
    for i in range(n_seg):
        ni = (i + 1) % n_seg
        if i % 2 == 0:
            bm.faces.new((ring_top[ni], ring_top[i], ring_hi[i]))
            bm.faces.new((ring_top[ni], ring_hi[i], ring_hi[ni]))
            bm.faces.new((ring_hi[ni], ring_hi[i], ring_lo[ni]))
            bm.faces.new((ring_hi[i], ring_lo[i], ring_lo[ni]))
        else:
            bm.faces.new((ring_top[ni], ring_top[i], ring_hi[ni]))
            bm.faces.new((ring_top[i], ring_hi[i], ring_hi[ni]))
            bm.faces.new((ring_hi[ni], ring_hi[i], ring_lo[i]))
            bm.faces.new((ring_hi[ni], ring_lo[i], ring_lo[ni]))
        bm.faces.new((ring_lo[ni], ring_lo[i], apex))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(f"{name}_CrystalKeel")
    bm.to_mesh(mesh)
    bm.free()
    keel_obj = bpy.data.objects.new(f"{name}_CrystalKeel", mesh)
    link_obj(keel_obj)
    keel_obj.data.materials.append(mats["crystal"])
    objs.append(keel_obj)

    # 8 Prominent Chiseled Iridescent Crystal Rock Spurs & Translucent Flank Facets!
    for k in range(8):
        ang = math.radians(k * 45.0 + 18.0)
        ca, sa = math.cos(ang), math.sin(ang)
        r_edge = _sq_rad(ang, 1.36, chamfer=0.91)
        px = cx + ca * r_edge
        py = cy + sa * r_edge
        if k % 2 == 0:
            rm_sp = rot_deg(152.0, 0.0, math.degrees(ang) + 90.0)
            objs.append(add_prism_shard(
                f"{name}_RockSpur_{k}", Vector((px, py, 0.335)),
                0.26, 0.27, rm_sp, mats["crystal"], sides=5, tip_ratio=0.52,
            ))
        gem_mat = mats["crys_magenta"] if (k + seed) % 3 == 0 else (mats["crys_cyan"] if (k + seed) % 3 == 1 else mats["crys_violet"])
        rm_gem = rot_deg(132.0, 0.0, math.degrees(ang) + 90.0)
        objs.append(add_prism_shard(
            f"{name}_FacetGem_{k}",
            Vector((cx + ca * (r_edge + 0.07), cy + sa * (r_edge + 0.07), 0.325)),
            0.165, 0.24, rm_gem, gem_mat, sides=5, tip_ratio=0.46,
        ))

    # Glowing iridescent underside levitation facet ring
    objs.append(add_cyl(
        f"{name}_KeelGlow", Vector((cx, cy, 0.145)),
        0.66, 0.30, 0.026, None, mats["teal_trim"], segs=8,
    ))

    return objs


def _build_island_gold_collar(name, cx, cy, bridge_sides, stair_side, mats):
    """
    Sleek stepped antique-gold & dark obsidian architectural trim collar wrapping
    the upper perimeter of each 3x3 floating island (z = 0.365..0.440, strictly <= 0.440
    so walkable top at z = 0.442 stays 100% flat while leaving the dramatic crystal
    rock underside richly visible from z = 0.05..0.37!).
    """
    objs = []
    side_defs = [
        ("N", 0.0, +1.0, True),
        ("S", 0.0, -1.0, True),
        ("E", +1.0, 0.0, False),
        ("W", -1.0, 0.0, False),
    ]
    for stag, nx, ny, along_x in side_defs:
        gaps = []
        if stag in bridge_sides:
            gaps.append((-0.54, +0.54))
        if stair_side and stair_side[0] == stag:
            gaps.append((stair_side[1], stair_side[2]))

        # Trim collar segments to (-1.46, +1.46) so N/S and E/W collars never
        # overlap at island corners while tucking cleanly into CornerClasp!
        segs = [(-1.46, +1.46)]
        for g0, g1 in gaps:
            nxt = []
            for s0, s1 in segs:
                if g1 <= s0 or g0 >= s1:
                    nxt.append((s0, s1))
                else:
                    if s0 < g0 - 0.04:
                        nxt.append((s0, g0))
                    if s1 > g1 + 0.04:
                        nxt.append((g1, s1))
            segs = nxt

        for si, (t0, t1) in enumerate(segs):
            tm = (t0 + t1) * 0.5
            tl = (t1 - t0)
            # Cleanly stepped radial & Z spans (>=14mm separation between all layers,
            # Board_QuantumGrid walls at 1.496, and CrystalKeel top at 0.372):
            #   CollarGoldBot: radial 1.450..1.542 (c=1.496, w=0.092), z=0.340..0.358
            #   CollarSlate:   radial 1.464..1.524 (c=1.494, w=0.060), z=0.358..0.412
            #   CollarGoldTop: radial 1.482..1.556 (c=1.519, w=0.074), z=0.412..0.438
            if along_x:
                px_sl, py_sl = cx + tm, cy + ny * 1.494
                px_gd, py_gd = cx + tm, cy + ny * 1.519
                px_bt, py_bt = cx + tm, cy + ny * 1.496
                sz_sl = (tl, 0.060, 0.054)
                sz_top = (tl, 0.074, 0.026)
                sz_bot = (tl, 0.092, 0.018)
            else:
                px_sl, py_sl = cx + nx * 1.494, cy + tm
                px_gd, py_gd = cx + nx * 1.519, cy + tm
                px_bt, py_bt = cx + nx * 1.496, cy + tm
                sz_sl = (0.060, tl, 0.054)
                sz_top = (0.074, tl, 0.026)
                sz_bot = (0.092, tl, 0.018)

            objs.append(add_box(f"{name}_CollarSlate_{stag}_{si}", Vector((px_sl, py_sl, 0.385)), sz_sl, None, mats["obsidian_slate"]))
            objs.append(add_box(f"{name}_CollarGoldTop_{stag}_{si}", Vector((px_gd, py_gd, 0.425)), sz_top, None, mats["antique_gold"], bevel=0.004))
            objs.append(add_box(f"{name}_CollarGoldBot_{stag}_{si}", Vector((px_bt, py_bt, 0.349)), sz_bot, None, mats["aged_bronze"]))

    # 4 Heavy Sculpted Antique-Gold & Bronze Corner Clasps anchoring the 3x3 island corners!
    # CornerClasp top = 0.424 (18mm below walkable z1=0.442, 14mm below CollarGoldTop=0.438, 12mm above CollarSlate=0.412)
    # CornerClaspLow top = 0.344 (14mm below CollarGoldBot=0.358, 28mm below CrystalKeel=0.372)
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            ctag = f"{'E' if sx > 0 else 'W'}{'N' if sy > 0 else 'S'}"
            kx = cx + sx * 1.495
            ky = cy + sy * 1.495
            objs.append(add_box(
                f"{name}_CornerClasp_{ctag}",
                Vector((kx, ky, 0.383)),
                (0.20, 0.20, 0.082), rot_deg(0, 0, 45), mats["antique_gold"], bevel=0.008,
            ))
            objs.append(add_box(
                f"{name}_CornerClaspLow_{ctag}",
                Vector((kx, ky, 0.317)),
                (0.14, 0.14, 0.054), rot_deg(0, 0, 45), mats["aged_bronze"],
            ))

    return objs


def build_floating_islands(mats):
    objs = []
    island_defs = [
        ("Island_NW", -3.5, +3.5, ("E", "S"), ("E", -1.42, -0.58), 101),
        ("Island_NE", +3.5, +3.5, ("W", "S"), ("W", -1.42, -0.58), 202),
        ("Island_SW", -3.5, -3.5, ("E", "N"), ("E", +0.58, +1.42), 303),
        ("Island_SE", +3.5, -3.5, ("W", "N"), ("W", +0.58, +1.42), 404),
    ]
    for tag, cx, cy, br_sides, st_gap, seed in island_defs:
        objs.extend(_build_island_crystal_underside(tag, cx, cy, seed, mats))
        objs.extend(_build_island_gold_collar(tag, cx, cy, br_sides, st_gap, mats))
    return objs


# ---------------------------------------------------------------------------
# 3. 4 Suspended Glowing Plasma Energy Light-Bridges (Open Void Underneath!)
# ---------------------------------------------------------------------------

def _build_single_light_bridge(name, cx, cy, horiz, mats):
    """
    Build a sleek floating plasma energy light-bridge (span=4.0, width=1.0, z=0.368..0.442)
    with wide-open starry cosmic void visible underneath!
    Smooth 3-band Cyan -> Violet -> Magenta translucent energy transition matching
    quantum_board_albedo.jpg + heavy architectural antique-gold projector emitter clasps
    docked into both floating island rims!
    Strictly keeps walkable deck center (|perp| <= 0.435) 100% flat at z = 0.442!
    """
    objs = []
    rm = Matrix.Identity(3) if horiz else rot_deg(0, 0, -90)
    orig = Vector((cx, cy, 0.0))

    def wp(u, v, z):
        return orig + rm @ Vector((u, v, z))

    # 1. Smooth 3-Band Glowing Underside Energy Core Plate (Cyan -> Violet -> Magenta!)
    #    Under top=0.368, Spine top=0.354 (14mm below Under), Rib top=0.342 (12mm below Spine),
    #    AnchorSlate top=0.340 (28mm below Under, 14mm below Spine!)
    seg_specs = [
        ("Cyan",   -1.32, 1.32, mats["crys_cyan"],    mats["cyan_glow"]),
        ("Violet",  0.00, 1.32, mats["crys_violet"],  mats["violet_glow"]),
        ("Mag",    +1.32, 1.32, mats["crys_magenta"], mats["magenta_glow"]),
    ]
    for stag, uc, ulen, g_mat, e_mat in seg_specs:
        objs.append(add_box(f"{name}_Under_{stag}", wp(uc, 0.0, 0.360), (ulen, 0.88, 0.016), rm, g_mat))
        objs.append(add_box(f"{name}_Spine_{stag}", wp(uc, 0.0, 0.348), (ulen - 0.02, 0.28, 0.012), rm, e_mat))

    # 2. Unbroken Sleek Translucent Plasma Energy Side Rails (strictly outside walkable deck!)
    #    Slab side=0.497, Rail=0.479..0.511 (14mm proud of slab), Beam=0.511..0.527 (16mm proud of Rail!)
    for sv, vtag in [(-1.0, "L"), (+1.0, "R")]:
        vy = sv * 0.495
        for stag, uc, ulen, g_mat, e_mat in seg_specs:
            objs.append(add_box(f"{name}_Rail_{stag}_{vtag}", wp(uc, vy, 0.418), (ulen, 0.032, 0.098), rm, g_mat))
            objs.append(add_box(f"{name}_Beam_{stag}_{vtag}", wp(uc, sv * 0.519, 0.414), (ulen - 0.01, 0.016, 0.024), rm, e_mat))

    # 3. Subtle Underside Energy Stabilizer Ribs at tile junctions (strictly below Spine top 0.354!)
    for u_rib, rtag, rmat in [(-1.0, "C", mats["cyan_glow"]), (0.0, "V", mats["violet_glow"]), (+1.0, "M", mats["magenta_glow"])]:
        objs.append(add_box(f"{name}_Rib_{rtag}", wp(u_rib, 0.0, 0.335), (0.048, 0.94, 0.014), rm, rmat))

    # 4. Heavy Architectural Antique-Gold & Obsidian Plasma Projector Emitter Clasps at BOTH ends!
    for su, etag, glow_mat in [(-1.0, "CyanEnd", mats["cyan_glow"]), (+1.0, "MagEnd", mats["magenta_glow"])]:
        u_end = su * 1.98
        # Sculpted underside emitter cradle sweeping smoothly into island rock flank (top=0.340, 28mm below Under!)
        objs.append(add_box(f"{name}_AnchorSlate_{etag}", wp(su * 1.90, 0.0, 0.312), (0.28, 1.12, 0.056), rm, mats["obsidian_slate"], bevel=0.006))
        objs.append(add_box(f"{name}_AnchorGold_{etag}", wp(su * 1.94, 0.0, 0.274), (0.20, 1.02, 0.036), rm, mats["antique_gold"], bevel=0.004))
        # Twin stepped antique-gold emitter pylons hugging the island rim (strictly at |v| = 0.545, zero deck intrusion!)
        for sv, vtag in [(-1.0, "L"), (+1.0, "R")]:
            vy = sv * 0.545
            objs.append(add_box(f"{name}_PylonObs_{etag}_{vtag}", wp(u_end, vy, 0.375), (0.22, 0.16, 0.28), rm, mats["obsidian_frame"], bevel=0.008))
            objs.append(add_box(f"{name}_PylonGold_{etag}_{vtag}", wp(u_end, vy, 0.485), (0.19, 0.192, 0.125), rm, mats["antique_gold"], bevel=0.006))
            objs.append(add_box(f"{name}_PylonFinial_{etag}_{vtag}", wp(u_end - su * 0.025, vy, 0.562), (0.13, 0.115, 0.046), rm, mats["bright_gold"], bevel=0.005))
            # Glowing emitter projector slit firing the plasma beam (v=0.495..0.561: >=16mm clear of Rail/Beam/PylonObs!)
            objs.append(add_box(f"{name}_Lens_{etag}_{vtag}", wp(u_end - su * 0.105, sv * 0.528, 0.435), (0.042, 0.066, 0.118), rm, glow_mat))

    return objs


def build_light_bridges(mats):
    objs = []
    objs.extend(_build_single_light_bridge("LightBridge_N", 0.0, +3.5, True, mats))
    objs.extend(_build_single_light_bridge("LightBridge_S", 0.0, -3.5, True, mats))
    objs.extend(_build_single_light_bridge("LightBridge_W", -3.5, 0.0, False, mats))
    objs.extend(_build_single_light_bridge("LightBridge_E", +3.5, 0.0, False, mats))
    return objs


# ---------------------------------------------------------------------------
# 4. 4 Sculpted Antique-Gold & Crystal Quantum Staircases
# ---------------------------------------------------------------------------

def _build_quantum_stair(name, bx_edge, by_edge, direction, mats):
    """
    Crisp sculpted antique-gold & crystal staircase descending from an island corner
    inward onto the central cosmic floor (z0 = -0.008 -> z1 = +0.442).
    """
    z0, z1 = elev_z(0), elev_z(1)
    run = 0.32
    width = 0.72
    steps = 5
    half = run * 0.5
    if direction == "-X":
        cx, cy = bx_edge + half, by_edge
        sx_sign = +1.0
    else:  # "+X"
        cx, cy = bx_edge - half, by_edge
        sx_sign = -1.0

    # Build stepped crystal core with side_curbs=False so step 0 never overlaps curb front face;
    # construct clean antique-gold side curbs directly with >=14mm separation from steps & cheeks!
    objs = build_sculpted_staircase(
        name, cx, cy, z0, z1, direction, width, mats["crystal"],
        steps=steps, run=run, side_curbs=False,
    )

    hw = width * 0.5
    cw = 0.065
    for sy_c in (-1.0, 1.0):
        bm_c = bmesh.new()
        v0 = cy + sy_c * (hw + cw * 0.5)
        x_front = cx + sx_sign * (half + 0.016)   # 16mm in front of step 0 riser (tucked into NewelBot)
        x_back = cx - sx_sign * (half + 0.036)    # 36mm into island (clear of Cheek & NewelTop)
        pts_c = [
            Vector((x_front, v0 - cw * 0.5, z0 - 0.02)),
            Vector((x_back,  v0 - cw * 0.5, z0 - 0.02)),
            Vector((x_back,  v0 + cw * 0.5, z0 - 0.02)),
            Vector((x_front, v0 + cw * 0.5, z0 - 0.02)),
            Vector((x_front, v0 - cw * 0.5, z0 + 0.09)),
            Vector((x_back,  v0 - cw * 0.5, z1 + 0.05)),
            Vector((x_back,  v0 + cw * 0.5, z1 + 0.05)),
            Vector((x_front, v0 + cw * 0.5, z0 + 0.09)),
        ]
        vs = [bm_c.verts.new(p) for p in pts_c]
        bm_c.faces.new((vs[4], vs[5], vs[6], vs[7]))
        bm_c.faces.new((vs[0], vs[3], vs[7], vs[4]))
        bm_c.faces.new((vs[0], vs[1], vs[5], vs[4]))
        bm_c.faces.new((vs[2], vs[3], vs[7], vs[6]))
        bm_c.faces.new((vs[1], vs[2], vs[6], vs[5]))
        bmesh.ops.recalc_face_normals(bm_c, faces=bm_c.faces)
        m_c = bpy.data.meshes.new(f"{name}_Curb_{'N' if sy_c > 0 else 'S'}")
        bm_c.to_mesh(m_c)
        bm_c.free()
        o_c = bpy.data.objects.new(m_c.name, m_c)
        link_obj(o_c)
        o_c.data.materials.append(mats["antique_gold"])
        objs.append(o_c)

    # Crisp antique-gold bullnose tread edge strips protruding strictly in front of step risers
    # (ZERO horizontal overlap with crystal step treads!) + glowing subtle riser accents
    step_d = run / steps
    step_h = (z1 - z0) / steps
    for i in range(steps):
        u_front = -half + i * step_d
        wx = (cx - u_front) if direction == "-X" else (cx + u_front)
        z_step = min(z0 + (i + 1) * step_h, z1 - 0.008) if i == steps - 1 else (z0 + (i + 1) * step_h)
        objs.append(add_box(
            f"{name}_GoldLip_{i}",
            Vector((wx + sx_sign * 0.011, cy, z_step - 0.008)),
            (0.022, width - 0.008, 0.016), None, mats["bright_gold"],
        ))
        objs.append(add_box(
            f"{name}_RiserGlow_{i}",
            Vector((wx + sx_sign * 0.007, cy, z_step - 0.036)),
            (0.014, width - 0.08, 0.014), None, mats["teal_trim"],
        ))

    # Top & bottom sculpted obsidian-and-antique-gold newel finials + side fascia skirts
    # Clean >=14mm clearances: Curb=0.360..0.425, Cheek=0.421..0.441 (16mm proud of Curb),
    # NewelBot=0.374..0.456 (14mm clear of Curb inner & 15mm proud of Cheek outer!)
    for sy in (-1.0, 1.0):
        vy_bot = cy + sy * 0.415
        vy_top = cy + sy * 0.398
        objs.append(add_box(f"{name}_NewelTop_{'N' if sy > 0 else 'S'}", Vector((bx_edge - sx_sign * 0.02, vy_top, z1 + 0.048)), (0.082, 0.092, 0.088), None, mats["antique_gold"], bevel=0.006))
        objs.append(add_box(f"{name}_NewelBot_{'N' if sy > 0 else 'S'}", Vector((bx_edge + sx_sign * (run + 0.015), vy_bot, z0 + 0.072)), (0.084, 0.082, 0.144), None, mats["obsidian_frame"], bevel=0.006))
        objs.append(add_box(f"{name}_NewelCap_{'N' if sy > 0 else 'S'}", Vector((bx_edge + sx_sign * (run + 0.015), vy_bot, z0 + 0.156)), (0.094, 0.092, 0.024), None, mats["bright_gold"]))
        # Solid outer obsidian-bronze cheek skirt unifying stair curb to island flank
        objs.append(add_box(f"{name}_Cheek_{'N' if sy > 0 else 'S'}", Vector((cx + sx_sign * 0.005, cy + sy * 0.431, (z0 + z1) * 0.5 - 0.04)), (run - 0.02, 0.020, (z1 - z0) * 0.72), None, mats["obsidian_slate"]))

    return objs


def build_quantum_staircases(mats):
    objs = []
    _, by_n = tile_xy(4, 4, W, H)  # +2.5
    _, by_s = tile_xy(4, 9, W, H)  # -2.5
    objs.extend(_build_quantum_stair("Stair_NW", -2.0, by_n, "-X", mats))
    objs.extend(_build_quantum_stair("Stair_NE", +2.0, by_n, "+X", mats))
    objs.extend(_build_quantum_stair("Stair_SW", -2.0, by_s, "-X", mats))
    objs.extend(_build_quantum_stair("Stair_SE", +2.0, by_s, "+X", mats))
    return objs


# ---------------------------------------------------------------------------
# 5. Heroic Blocking Landmarks (8 Tiles)
# ---------------------------------------------------------------------------

def build_armillary_gyroscope(name, cx, cy, z_base, yaw_deg, mats):
    """
    Heroic Floating Golden Pym-Particle Armillary Gyroscope Ring monument on NW (3,3)
    & SE (10,10), rising cleanly from tiered antique-gold pedestal (z = 0.442..1.545).
    """
    objs = []
    rm = rot_deg(0, 0, yaw_deg)
    orig = Vector((cx, cy, z_base))

    def wp(lx, ly, lz):
        return orig + rm @ Vector((lx, ly, lz))

    # Tiered Octagonal Obsidian & Antique-Gold Quantum Pedestal (h = 0.00..0.28)
    objs.append(add_cyl(f"{name}_BaseObs", wp(0, 0, 0.042), 0.43, 0.40, 0.084, rm, mats["obsidian_frame"], segs=8, bevel=0.008))
    objs.append(add_cyl(f"{name}_BaseGoldRim", wp(0, 0, 0.094), 0.39, 0.35, 0.034, rm, mats["antique_gold"], segs=8, bevel=0.005))
    objs.append(add_cyl(f"{name}_PedWaist", wp(0, 0, 0.156), 0.29, 0.21, 0.098, rm, mats["aged_bronze"], segs=8, bevel=0.005))
    objs.append(add_cyl(f"{name}_PedCollar", wp(0, 0, 0.220), 0.26, 0.24, 0.038, rm, mats["bright_gold"], segs=8))
    objs.append(add_cyl(f"{name}_PedStem", wp(0, 0, 0.278), 0.115, 0.155, 0.086, rm, mats["antique_gold"], segs=8))
    for k in range(4):
        ang = k * 90.0 + 45.0
        a = math.radians(ang)
        objs.append(add_box(
            f"{name}_BaseRune_{k}",
            wp(math.cos(a) * 0.40, math.sin(a) * 0.40, 0.044),
            (0.032, 0.11, 0.036), rm @ rot_deg(0, 0, ang), mats["teal_trim"],
        ))

    # Smooth Sweeping Semi-Circular Antique-Gold Cradle Yoke Arc holding the outer gimbal!
    gyro_z = 0.675  # world z = 1.117 -> outer ring top = 1.540 <= 1.55!
    gyro_center = wp(0.0, 0.0, gyro_z)
    objs.append(add_arch_curve(
        f"{name}_CradleYoke", gyro_center, 0.428, 0.428, 0.028, mats["aged_bronze"],
        start_deg=-178.0, end_deg=-2.0, segs=14, rot_mat3=rm, cross_segs=7,
    ))
    # Twin horizontal pivot pins locking outer gimbal ring into cradle tips
    for sx, stag in [(-1.0, "L"), (+1.0, "R")]:
        objs.append(add_cyl(f"{name}_Pivot_{stag}", wp(sx * 0.415, 0.0, gyro_z), 0.038, 0.038, 0.082, rm @ rot_deg(0, 90, 0), mats["bright_gold"], segs=8))

    # 3 Bold Concentric Tilted Antique-Gold Armillary Gimbal Rings
    ring_specs = [
        ("Outer", 0.388, 0.033, (18.0, -22.0, 12.0), mats["antique_gold"], 24, 8),
        ("Mid",   0.304, 0.026, (-44.0, 34.0, -25.0), mats["bright_gold"], 22, 7),
        ("Inner", 0.222, 0.020, (62.0, 28.0, 58.0), mats["antique_gold"], 18, 6),
    ]
    for rtag, maj_r, min_r, (rx, ry, rz), rmat, mseg, nseg in ring_specs:
        r_mat = rm @ rot_deg(rx, ry, rz)
        objs.append(add_torus_ring(
            f"{name}_Ring_{rtag}", gyro_center, maj_r, min_r, r_mat, rmat,
            major_seg=mseg, minor_seg=nseg,
        ))
        for ki in range(4):
            a = math.radians(ki * 90.0)
            stud_p = gyro_center + r_mat @ Vector((math.cos(a) * maj_r, math.sin(a) * maj_r, 0.0))
            objs.append(add_box(f"{name}_Stud_{rtag}_{ki}", stud_p, (0.048, 0.048, 0.048), r_mat @ rot_deg(0, 0, ki * 90), mats["aged_bronze"]))

    # Radiant Hovering Pym-Particle Golden Quantum Core Sphere + Golden Equatorial Band + Satellites
    objs.append(add_torus_ring(
        f"{name}_OrbHalo", gyro_center, 0.262, 0.010, rm @ rot_deg(32, 48, -18), mats["gold_glow"],
        major_seg=18, minor_seg=5,
    ))
    objs.append(add_sphere_ornament(
        f"{name}_CoreSphere", gyro_center, 0.120, None, mats["gold_glow"], u_segs=14, v_segs=10, smooth=True,
    ))
    objs.append(add_torus_ring(
        f"{name}_CoreBand", gyro_center, 0.126, 0.012, rm @ rot_deg(25, -15, 0), mats["bright_gold"],
        major_seg=16, minor_seg=5,
    ))
    for ei, (ex, ey, ez) in enumerate([(0.19, 0.11, 0.14), (-0.18, -0.14, 0.10), (0.06, -0.20, -0.15)]):
        objs.append(add_sphere_ornament(
            f"{name}_Electron_{ei}", wp(ex, ey, gyro_z + ez), 0.034, None, mats["bright_gold"], u_segs=8, v_segs=6, smooth=True,
        ))

    return objs


def build_giant_quartz_polyhedron(name, cx, cy, z_base, yaw_deg, core_a, core_b, mid_a, mid_b, mats):
    """
    Giant Iridescent Faceted Quartz Polyhedron on NE (10,3) & SW (3,10), rising cleanly
    from a crystal-and-gold 6-prong containment pedestal at z = 0.442 up to z = 1.445!
    Pure crisp 20-face translucent opalescent quartz icosahedron enclosing dual-tone
    cyan + magenta glowing internal refracting prisms matching concept_09!
    """
    objs = []
    rm = rot_deg(0, 0, yaw_deg)
    orig = Vector((cx, cy, z_base))

    def wp(lx, ly, lz):
        return orig + rm @ Vector((lx, ly, lz))

    # Sculpted Hexagonal Crystal & Antique-Gold Containment Pedestal (z_rel = 0.00..0.18)
    objs.append(add_cyl(f"{name}_BaseRock", wp(0, 0, 0.046), 0.42, 0.37, 0.092, rm, mats["crystal"], segs=6, bevel=0.008))
    objs.append(add_cyl(f"{name}_BaseCollar", wp(0, 0, 0.108), 0.36, 0.31, 0.044, rm, mats["antique_gold"], segs=6, bevel=0.005))
    objs.append(add_cyl(f"{name}_EmitterPlate", wp(0, 0, 0.140), 0.25, 0.22, 0.024, rm, core_a, segs=6))

    # 6 Upward-angled antique-gold containment prongs + crystal base cluster cradling the icosahedron!
    for k in range(6):
        ang = k * 60.0
        a = math.radians(ang)
        pr_m = rm @ rot_deg(0, 0, ang) @ rot_deg(0, 24, 0)
        objs.append(add_box(
            f"{name}_Prong_{k}",
            wp(math.cos(a) * 0.32, math.sin(a) * 0.32, 0.225),
            (0.038, 0.058, 0.23), pr_m, mats["antique_gold"], bevel=0.004,
        ))
        if k % 2 == 0:
            sh_m = rm @ rot_deg(0, 0, ang + 30.0) @ rot_deg(26, 0, 0)
            objs.append(add_prism_shard(
                f"{name}_BaseShard_{k}",
                wp(math.cos(a + 0.52) * 0.33, math.sin(a + 0.52) * 0.33, 0.055),
                0.062, 0.25, sh_m, mid_a if k == 0 else mid_b, sides=5, tip_ratio=0.45,
            ))

    # Pure Crisp Giant Iridescent Faceted Quartz Icosahedron (world z = 1.015, top = 1.445 <= 1.45!)
    poly_c = wp(0.0, 0.0, 0.575)
    # Outer translucent opalescent quartz 20-face icosahedron (razor-sharp flat facets!)
    objs.append(add_faceted_polyhedron(
        f"{name}_OuterIco", poly_c, 0.428, mats["crys_irid"],
        subdivisions=1, rot_mat3=rm @ rot_deg(20, 32, 14),
    ))
    # Dual-tone tilted translucent inner cyan & magenta crystal refractions inside the quartz shell!
    objs.append(add_octahedron(
        f"{name}_MidPrismA", poly_c + rm @ Vector((+0.035, +0.02, +0.03)), 0.315, mid_a,
        rot_mat3=rm @ rot_deg(-32, 24, 42), z_stretch=1.12,
    ))
    objs.append(add_octahedron(
        f"{name}_MidPrismB", poly_c + rm @ Vector((-0.035, -0.02, -0.03)), 0.295, mid_b,
        rot_mat3=rm @ rot_deg(44, -28, -18), z_stretch=1.08,
    ))
    # Dual-color vivid glowing inner diamond hearts radiating rainbow cyan-magenta prism light!
    objs.append(add_octahedron(
        f"{name}_CoreA", poly_c + rm @ Vector((+0.025, 0.0, +0.04)), 0.175, core_a,
        rot_mat3=rm @ rot_deg(12, -16, 22), z_stretch=1.22,
    ))
    objs.append(add_octahedron(
        f"{name}_CoreB", poly_c + rm @ Vector((-0.025, 0.0, -0.04)), 0.155, core_b,
        rot_mat3=rm @ rot_deg(-28, 34, -12), z_stretch=1.15,
    ))

    return objs


def build_floor_crystal_cluster(name, cx, cy, z_base, primary_cyan, seed, mats):
    """
    Broad, Dramatic Starburst Translucent Cyan or Hot-Magenta Quantum Crystal Cluster
    on lower cosmic floor at (1,6), (12,7), (6,1), (7,12) — max height z <= 1.24,
    strictly contained inside tile footprint (|x|,|y| <= 0.45)!
    Erupts organically from jagged faceted dark crystal rock with glowing crystal hearts!
    """
    rng = random.Random(seed)
    objs = []
    orig = Vector((cx, cy, z_base))

    outer_mat = mats["crys_cyan"] if primary_cyan else mats["crys_magenta"]
    inner_mat = mats["cyan_glow"] if primary_cyan else mats["magenta_glow"]
    accent_mat = mats["crys_magenta"] if primary_cyan else mats["crys_cyan"]

    # Organic jagged dark faceted crystal mineral outcrop base (no artificial flat ring!)
    rot_base = rot_deg(0, 0, rng.uniform(0.0, 360.0))
    objs.append(add_cyl(f"{name}_BaseRockA", orig + Vector((0, 0, 0.058)), 0.41, 0.30, 0.116, rot_base, mats["crystal"], segs=7, bevel=0.008))
    for rk in range(4):
        ra = math.radians(rk * 90.0 + 25.0)
        rpos = orig + rot_base @ Vector((math.cos(ra) * 0.25, math.sin(ra) * 0.25, 0.02))
        objs.append(add_prism_shard(
            f"{name}_BaseSpur_{rk}", rpos, 0.14, 0.22,
            rot_base @ rot_deg(0, 0, rk * 90.0 + 25.0) @ rot_deg(44.0, 0, 0),
            mats["crystal"], sides=5, tip_ratio=0.50,
        ))

    # Dramatic 9-Spire Starburst Fan of Faceted Hexagonal Crystal Spears!
    # (dx, dy, radius, height, pitch, yaw, mat_outer, has_inner_core)
    spire_defs = [
        (0.00,  0.00, 0.148, 1.18,   5.0,   12.0, outer_mat, True),
        (0.11,  0.09, 0.116, 0.94,  22.0,  -48.0, outer_mat, True),
        (-0.12, 0.08, 0.112, 0.88,  24.0,   54.0, outer_mat, True),
        (0.04, -0.13, 0.106, 0.78,  28.0,  166.0, outer_mat, True),
        (-0.15,-0.10, 0.096, 0.64,  34.0,  122.0, outer_mat, False),
        (0.18, -0.06, 0.092, 0.58,  36.0, -108.0, accent_mat, False),
        (-0.04, 0.18, 0.088, 0.54,  35.0,    6.0, outer_mat, False),
        (0.16,  0.15, 0.076, 0.44,  42.0,  -42.0, accent_mat, False),
        (-0.18, 0.13, 0.074, 0.42,  40.0,   58.0, outer_mat, False),
    ]
    for i, (dx, dy, rad, h, pitch, yaw, omat, has_core) in enumerate(spire_defs):
        pos = orig + rot_base @ Vector((dx, dy, 0.045))
        rm_s = rot_base @ rot_deg(0, 0, yaw) @ rot_deg(pitch, 0, 0)
        objs.append(add_prism_shard(
            f"{name}_Spire_{i}", pos, rad, h, rm_s, omat, sides=6, tip_ratio=0.30,
        ))
        if has_core:
            objs.append(add_prism_shard(
                f"{name}_Core_{i}", pos + Vector((0, 0, 0.02)), rad * 0.54, h * 0.85, rm_s, inner_mat, sides=5, tip_ratio=0.32,
            ))

    return objs


def build_blocking_landmarks(mats):
    objs = []
    z0, z1 = elev_z(0), elev_z(1)

    # 2 Floating Golden Pym-Particle Armillary Gyroscopes on NW (3,3) & SE (10,10)
    for idx, (gx, gy) in enumerate(BLOCKING_ARMILLARY):
        bx, by = tile_xy(gx, gy, W, H)
        objs.extend(build_armillary_gyroscope(f"Armillary_{idx}", bx, by, z1, [35.0, -145.0][idx], mats))

    # 2 Giant Iridescent Faceted Quartz Polyhedra on NE (10,3) & SW (3,10)
    poly_cfg = [
        (mats["cyan_glow"], mats["magenta_glow"], mats["crys_cyan"], mats["crys_magenta"], 22.0),
        (mats["magenta_glow"], mats["cyan_glow"], mats["crys_magenta"], mats["crys_cyan"], -158.0),
    ]
    for idx, (gx, gy) in enumerate(BLOCKING_POLYHEDRA):
        bx, by = tile_xy(gx, gy, W, H)
        ca, cb, ma, mb, yaw = poly_cfg[idx]
        objs.extend(build_giant_quartz_polyhedron(f"Polyhedron_{idx}", bx, by, z1, yaw, ca, cb, ma, mb, mats))

    # 4 Tall Translucent Cyan & Hot-Magenta Quantum Crystal Clusters on lower cosmic floor
    for idx, (gx, gy) in enumerate(BLOCKING_FLOOR_CRYSTALS):
        bx, by = tile_xy(gx, gy, W, H)
        is_cyan = (idx in (0, 3))  # (1,6) & (7,12) cyan; (12,7) & (6,1) magenta
        objs.extend(build_floor_crystal_cluster(f"FloorCrystal_{idx}", bx, by, z0, is_cyan, 500 + idx * 37, mats))

    return objs


# ---------------------------------------------------------------------------
# 6. 8 Hindering Cover Tiles (z <= 0.34, Rim-Clustered, Clear Tile Centers!)
# ---------------------------------------------------------------------------

def build_hindering_quantum_cover(name, gx, gy, z_base, style_bubbles, seed, mats):
    """
    Low-profile sculpted Quantum Realm hindering cover (strictly z <= 0.33 above z_base,
    clustered along tile rim/corners r = 0.28..0.43 so tile centers stay open for miniature bases!).
      - style_bubbles=True: Cohesive translucent turquoise cellular bubble clusters with glowing nuclei!
      - style_bubbles=False: Faceted pink & cyan subatomic crystal shard clusters with glowing cores!
    """
    rng = random.Random(seed)
    bx, by = tile_xy(gx, gy, W, H)
    orig = Vector((bx, by, z_base))
    objs = []

    yaw = ((gx * 53 + gy * 97) % 4) * 90.0 + rng.uniform(-12.0, 12.0)
    rm = rot_deg(0, 0, yaw)

    def wp(lx, ly, lz):
        return orig + rm @ Vector((lx, ly, lz))

    if style_bubbles:
        # Tightly clustered translucent turquoise cellular quantum foam bubble pods along rim corners!
        bubble_specs = [
            # Primary corner molecular cluster (r = 0.29..0.42, max top <= 0.325!)
            (0.32,  0.30, 0.122, 0.122, True),
            (0.39,  0.16, 0.094, 0.094, True),
            (0.17,  0.39, 0.094, 0.094, True),
            (0.28,  0.27, 0.242, 0.084, True),   # top = 0.326 <= 0.34!
            (0.38,  0.34, 0.214, 0.072, False),
            (0.22,  0.35, 0.195, 0.068, False),
            # Paired smaller cluster on opposing rim corner
            (-0.34,-0.32, 0.100, 0.100, True),
            (-0.39,-0.20, 0.076, 0.076, False),
            (-0.22,-0.39, 0.078, 0.078, False),
        ]
        objs.append(add_cyl(f"{name}_PadA", wp(0.31, 0.29, 0.014), 0.19, 0.16, 0.028, rm, mats["obsidian_slate"], segs=7))
        objs.append(add_cyl(f"{name}_PadB", wp(-0.33, -0.31, 0.012), 0.14, 0.12, 0.024, rm, mats["obsidian_slate"], segs=7))
        for bi, (lx, ly, lz, rad, has_nuc) in enumerate(bubble_specs):
            objs.append(add_sphere_ornament(
                f"{name}_Bubble_{bi}", wp(lx, ly, lz), rad, None, mats["bubble_glass"], u_segs=9, v_segs=6, smooth=True,
            ))
            if has_nuc:
                objs.append(add_sphere_ornament(
                    f"{name}_Nucleus_{bi}", wp(lx, ly, lz), rad * 0.36, None, mats["cyan_glow"], u_segs=6, v_segs=4, smooth=True,
                ))
    else:
        # Rim-clustered low faceted pink/cyan subatomic crystal shards with glowing hearts (z <= 0.32!)
        objs.append(add_cyl(f"{name}_RockA", wp(0.33, 0.31, 0.026), 0.16, 0.11, 0.052, rm, mats["crystal"], segs=6))
        objs.append(add_cyl(f"{name}_RockB", wp(-0.33, -0.31, 0.024), 0.15, 0.10, 0.048, rm, mats["crystal"], segs=6))
        shard_specs = [
            (0.34,  0.32, 0.072, 0.30, 14.0,  20.0, mats["crys_magenta"], mats["magenta_glow"]),
            (0.39,  0.18, 0.058, 0.23, 24.0, -55.0, mats["crys_cyan"],    None),
            (0.19,  0.39, 0.056, 0.22, 22.0,  65.0, mats["crys_magenta"], None),
            (-0.34,-0.32, 0.070, 0.29, 16.0, 200.0, mats["crys_cyan"],    mats["cyan_glow"]),
            (-0.39,-0.19, 0.054, 0.21, 26.0, 130.0, mats["crys_magenta"], None),
            (-0.20,-0.39, 0.052, 0.20, 25.0, 245.0, mats["crys_cyan"],    None),
        ]
        for si, (lx, ly, rad, h, pitch, syaw, smat, core_m) in enumerate(shard_specs):
            s_rot = rm @ rot_deg(0, 0, syaw) @ rot_deg(pitch, 0, 0)
            objs.append(add_prism_shard(f"{name}_Shard_{si}", wp(lx, ly, 0.022), rad, h, s_rot, smat, sides=5, tip_ratio=0.36))
            if core_m is not None:
                objs.append(add_prism_shard(f"{name}_ShardCore_{si}", wp(lx, ly, 0.032), rad * 0.48, h * 0.78, s_rot, core_m, sides=4, tip_ratio=0.38))
        objs.append(add_sphere_ornament(f"{name}_MiniBub", wp(0.27, 0.36, 0.068), 0.065, None, mats["bubble_glass"], u_segs=8, v_segs=5, smooth=True))

    return objs


def build_all_hindering_cover(mats):
    objs = []
    z0 = elev_z(0)
    bubble_tiles = {(5, 5), (8, 8), (6, 6), (1, 3)}
    for idx, (gx, gy) in enumerate(HINDERING_TILES):
        is_bub = (gx, gy) in bubble_tiles
        objs.extend(build_hindering_quantum_cover(f"Hind_{idx}_{gx}_{gy}", gx, gy, z0, is_bub, 800 + idx * 19, mats))
    return objs


# ---------------------------------------------------------------------------
# 7. 4 Paired Corner Quantum Warp Ring Portal Arches (Strictly Outside r > 0.46!)
# ---------------------------------------------------------------------------

def build_corner_warp_portals(mats):
    """
    Frame the outer corner edge of each of the 4 elevated Warp Ring tiles:
      (2,2) <-> (11,11) (Electric Cyan) & (11,2) <-> (2,11) (Hot Magenta)
    with twin iconic vertical antique-gold & glowing neon portal ring arches
    integrated cleanly into the outer corner of each floating island!
    Guaranteed clearance: closest face sits at radial distance d >= 0.485 from tile
    center (miniature bases occupy r <= 0.41) so Markers #3 and #4 stand cleanly on
    the glowing warp pads directly in front of the twin portal arches!
    """
    objs = []
    z1 = elev_z(1)

    for gx, gy, sx, sy, ckey, tag in WARP_RINGS:
        bx, by = tile_xy(gx, gy, W, H)
        inv_s2 = 1.0 / math.sqrt(2.0)
        u_out = Vector((sx * inv_s2, sy * inv_s2, 0.0))
        yaw_deg = math.degrees(math.atan2(u_out.y, u_out.x))
        rm = rot_deg(0, 0, yaw_deg)
        orig = Vector((bx, by, z1))

        def wp(lx, ly, lz):
            return orig + rm @ Vector((lx, ly, lz))

        glow_mat = mats["cyan_glow"] if ckey == "cyan" else mats["magenta_glow"]
        glass_mat = mats["crys_cyan"] if ckey == "cyan" else mats["crys_magenta"]

        # Forged Obsidian & Antique-Gold Swept Corner Saddle Anchor unified with island corner!
        objs.append(add_box(f"Warp_{tag}_PlinthObs", wp(0.59, 0.0, -0.025), (0.28, 0.58, 0.115), rm, mats["obsidian_frame"], bevel=0.008))
        objs.append(add_box(f"Warp_{tag}_PlinthGold", wp(0.59, 0.0, 0.038), (0.30, 0.62, 0.036), rm, mats["antique_gold"], bevel=0.006))
        # Tapered underside bronze anchor gusset tying saddle cleanly into the island crystal underside
        objs.append(add_box(f"Warp_{tag}_UnderBrace", wp(0.56, 0.0, -0.105), (0.22, 0.44, 0.065), rm @ rot_deg(0, 18, 0), mats["aged_bronze"], bevel=0.005))

        # Twin Iconic Vertical Parallel Portal Rings at lx = 0.525 (inner) & lx = 0.660 (outer)
        ring_rot = rm @ rot_deg(0, 90, 0)
        ring_z = 0.430
        for lx_r, rtag in [(0.525, "In"), (0.660, "Out")]:
            rc = wp(lx_r, 0.0, ring_z)
            # Bold sculpted antique-gold outer metallic housing ring
            objs.append(add_torus_ring(
                f"Warp_{tag}_GoldRing_{rtag}", rc, 0.382, 0.036, ring_rot, mats["antique_gold"],
                major_seg=24, minor_seg=7,
            ))
            # Vivid glowing electric-cyan / hot-magenta neon plasma inner tube!
            objs.append(add_torus_ring(
                f"Warp_{tag}_NeonRing_{rtag}", rc, 0.328, 0.024, ring_rot, glow_mat,
                major_seg=24, minor_seg=6,
            ))
            # Shimmering translucent inner portal aperture halo
            objs.append(add_torus_ring(
                f"Warp_{tag}_HaloRing_{rtag}", rc, 0.292, 0.011, ring_rot, glass_mat,
                major_seg=18, minor_seg=5,
            ))
            # Bold stepped bronze-and-gold mounting stanchions clamping the bottom of each ring
            for sv, vtag in [(-1.0, "L"), (+1.0, "R")]:
                objs.append(add_box(
                    f"Warp_{tag}_Socket_{rtag}_{vtag}",
                    wp(lx_r, sv * 0.225, 0.125),
                    (0.095, 0.092, 0.185), rm @ rot_deg(sv * 24.0, 0, 0), mats["aged_bronze"], bevel=0.005,
                ))
                objs.append(add_box(
                    f"Warp_{tag}_SocketCap_{rtag}_{vtag}",
                    wp(lx_r, sv * 0.255, 0.200),
                    (0.105, 0.068, 0.042), rm @ rot_deg(sv * 24.0, 0, 0), mats["bright_gold"],
                ))

        # 3 Antique-Gold Axial Connector Struts linking Ring 1 & Ring 2 (top, left, right)
        for ctag, ly_c, lz_c in [("Top", 0.0, ring_z + 0.382), ("L", -0.382, ring_z), ("R", +0.382, ring_z)]:
            objs.append(add_box(
                f"Warp_{tag}_Link_{ctag}",
                wp(0.592, ly_c, lz_c),
                (0.150, 0.060, 0.060), rm, mats["bright_gold"], bevel=0.005,
            ))

    return objs


# ---------------------------------------------------------------------------
# 8. Museum-Grade Beveled Obsidian & Antique-Gold Octagonal-Cornered Frame
# ---------------------------------------------------------------------------

def _build_octagonal_hollow_ring(name, inner_half, outer_half, corner_cut, z_bot, z_top, mat, bevel=0.0):
    """
    Museum-grade hollow picture-frame molding with a square inner opening (+/-inner_half
    hugging the 14x14 grid) and an octagonal 45-degree chamfered outer perimeter!
    """
    ih = inner_half
    oh = outer_half
    oc = outer_half - corner_cut

    outer_2d = [
        (-oc, +oh), (+oc, +oh),
        (+oh, +oc), (+oh, -oc),
        (+oc, -oh), (-oc, -oh),
        (-oh, -oc), (-oh, +oc),
    ]
    ic_pts = [(-ih, +ih), (+ih, +ih), (+ih, -ih), (-ih, -ih)]

    bm = bmesh.new()
    ob = [bm.verts.new(Vector((x, y, z_bot))) for x, y in outer_2d]
    ot = [bm.verts.new(Vector((x, y, z_top))) for x, y in outer_2d]
    ib = [bm.verts.new(Vector((x, y, z_bot))) for x, y in ic_pts]
    it = [bm.verts.new(Vector((x, y, z_top))) for x, y in ic_pts]

    side_quads = [
        (0, 1, 1, 0),  # North
        (2, 3, 2, 1),  # East
        (4, 5, 3, 2),  # South
        (6, 7, 0, 3),  # West
    ]
    for o0, o1, i1, i0 in side_quads:
        bm.faces.new((ot[o0], it[i0], it[i1], ot[o1]))
        bm.faces.new((ob[o0], ob[o1], ib[i1], ib[i0]))

    corner_tris = [(7, 0, 0), (1, 2, 1), (3, 4, 2), (5, 6, 3)]
    for o0, o1, ic in corner_tris:
        bm.faces.new((ot[o0], it[ic], ot[o1]))
        bm.faces.new((ob[o0], ob[o1], ib[ic]))

    for k in range(8):
        nk = (k + 1) % 8
        bm.faces.new((ob[k], ot[k], ot[nk], ob[nk]))
    for k in range(4):
        nk = (k + 1) % 4
        bm.faces.new((ib[k], ib[nk], it[nk], it[k]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if bevel > 0.0:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel, segments=1, affect='EDGES', clamp_overlap=True)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    link_obj(obj)
    obj.data.materials.append(mat)
    return obj


def _build_octagonal_outer_band(name, outer_half, corner_cut, width, z_bot, z_top, mat, bevel=0.0):
    """Crisp closed octagonal molding rail strip around the outer perimeter."""
    oh = outer_half
    oc = outer_half - corner_cut
    ih = outer_half - width
    ic = ih - corner_cut * (ih / oh)

    outer_2d = [
        (-oc, +oh), (+oc, +oh),
        (+oh, +oc), (+oh, -oc),
        (+oc, -oh), (-oc, -oh),
        (-oh, -oc), (-oh, +oc),
    ]
    inner_2d = [
        (-ic, +ih), (+ic, +ih),
        (+ih, +ic), (+ih, -ic),
        (+ic, -ih), (-ic, -ih),
        (-ih, -ic), (-ih, +ic),
    ]
    bm = bmesh.new()
    ob = [bm.verts.new(Vector((x, y, z_bot))) for x, y in outer_2d]
    ot = [bm.verts.new(Vector((x, y, z_top))) for x, y in outer_2d]
    ib = [bm.verts.new(Vector((x, y, z_bot))) for x, y in inner_2d]
    it = [bm.verts.new(Vector((x, y, z_top))) for x, y in inner_2d]
    for k in range(8):
        nk = (k + 1) % 8
        bm.faces.new((ot[k], it[k], it[nk], ot[nk]))
        bm.faces.new((ob[k], ob[nk], ib[nk], ib[k]))
        bm.faces.new((ob[k], ot[k], ot[nk], ob[nk]))
        bm.faces.new((ib[k], ib[nk], it[nk], it[k]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if bevel > 0.0:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel, segments=1, affect='EDGES', clamp_overlap=True)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    link_obj(obj)
    obj.data.materials.append(mat)
    return obj


def build_perimeter_octagonal_frame(mats):
    """
    Museum-grade beveled obsidian-and-antique-gold octagonal-cornered perimeter frame
    (z = -0.38..0.084) strictly outside the 14x14 grid (|bx|, |by| >= 7.008), with
    rich inlaid antique-gold geometric Art-Deco filigree, stepped gold corner clasps,
    and subtle glowing cosmic-teal recessed trim! South center stays low & clear!
    """
    objs = []
    ih = W * 0.5 + 0.008   # 7.008
    oh = W * 0.5 + 0.720   # 7.720
    ccut = 0.62            # Bold 45-deg octagonal corner chamfer!

    # 1. Solid Octagonal Dark Obsidian Under-Tray (z = -0.38..-0.30)
    oc = oh - ccut - 0.04
    oh_u = oh - 0.04
    tray_pts = [
        (-oc, +oh_u), (+oc, +oh_u), (+oh_u, +oc), (+oh_u, -oc),
        (+oc, -oh_u), (-oc, -oh_u), (-oh_u, -oc), (-oh_u, +oc),
    ]
    objs.append(add_extruded_poly("Frame_UnderTray", tray_pts, SLAB_BOT_Z, SLAB_BOT_Z + 0.08, mats["obsidian_frame"], bevel=0.012))

    # 2. Main Heavy Beveled Obsidian Octagonal Frame Body (z = -0.38..0.046)
    objs.append(_build_octagonal_hollow_ring(
        "Frame_ObsidianBody", ih, oh, ccut, SLAB_BOT_Z, 0.046, mats["obsidian_frame"], bevel=0.022,
    ))

    # 3. Inner Square Antique-Gold Rim Molding hugging the 14x14 cosmic gallery edge (z = 0.042..0.080)
    #    Frame_InTeal inner face at 6.993 (15mm proud of Frame_ObsidianBody inner wall 7.008, top=0.031 -> 15mm below 0.046!)
    rail_in = ih + 0.068
    for sy, tag in [(+1.0, "N"), (-1.0, "S")]:
        objs.append(add_box(f"Frame_InGold_{tag}", Vector((0.0, sy * rail_in, 0.061)), (W + 0.27, 0.120, 0.038), None, mats["antique_gold"], bevel=0.006))
        objs.append(add_box(f"Frame_InTeal_{tag}", Vector((0.0, sy * 7.0085, 0.024)), (14.014, 0.031, 0.014), None, mats["teal_trim"]))
    for sx, tag in [(+1.0, "E"), (-1.0, "W")]:
        objs.append(add_box(f"Frame_InGold_{tag}", Vector((sx * rail_in, 0.0, 0.061)), (0.120, 14.028, 0.038), None, mats["antique_gold"], bevel=0.006))
        objs.append(add_box(f"Frame_InTeal_{tag}", Vector((sx * 7.0085, 0.0, 0.024)), (0.031, 13.980, 0.014), None, mats["teal_trim"]))

    # 4. Outer Octagonal Beveled Antique-Gold Crown Rail (z = 0.042..0.084) + Lower Bronze Foot Trim!
    objs.append(_build_octagonal_outer_band(
        "Frame_OuterGoldCrown", oh - 0.015, ccut, 0.140, 0.042, 0.084, mats["antique_gold"], bevel=0.008,
    ))
    objs.append(_build_octagonal_outer_band(
        "Frame_OuterBronzeFoot", oh + 0.010, ccut, 0.065, SLAB_BOT_Z + 0.01, SLAB_BOT_Z + 0.065, mats["aged_bronze"], bevel=0.006,
    ))

    # 5. Subtle Glowing Cosmic-Teal Recessed Outer Perimeter Trim Strip (z = -0.175..-0.148)
    objs.append(_build_octagonal_outer_band(
        "Frame_OuterTealTrim", oh + 0.012, ccut, 0.020, -0.175, -0.148, mats["teal_trim"], bevel=0.0,
    ))

    # 6. Rich Inlaid Antique-Gold Geometric Art-Deco Filigree & Subtle Recessed Teal Hairline
    mid_r = (rail_in + (oh - 0.155)) * 0.5  # ~7.32
    filigree_xs = (-5.6, -3.5, -1.4, +1.4, +3.5, +5.6)
    for sy, tag in [(+1.0, "N"), (-1.0, "S")]:
        # Ultra-sleek recessed cosmic-teal hairline channel (top=0.058 -> 12mm above ObsidianBody 0.046, 12mm below FilBar 0.070!)
        objs.append(add_box(f"Frame_ChannelTeal_{tag}", Vector((0.0, sy * mid_r, 0.052)), (13.2, 0.018, 0.012), None, mats["teal_trim"]))
        for fx in filigree_xs:
            objs.append(add_box(f"Frame_FilBar_{tag}_{fx:+.1f}", Vector((fx, sy * mid_r, 0.058)), (1.36, 0.22, 0.024), None, mats["aged_bronze"], bevel=0.004))
            objs.append(add_box(f"Frame_FilGold_{tag}_{fx:+.1f}", Vector((fx, sy * mid_r, 0.069)), (1.14, 0.105, 0.018), None, mats["antique_gold"], bevel=0.003))
            objs.append(add_box(f"Frame_FilDia_{tag}_{fx:+.1f}", Vector((fx, sy * mid_r, 0.082)), (0.16, 0.16, 0.018), rot_deg(0, 0, 45), mats["bright_gold"]))
        # Cross-bridge gold clasps between filigree bars
        for bx_c in (-4.55, -2.45, +2.45, +4.55):
            objs.append(add_box(f"Frame_ClaspBar_{tag}_{bx_c:+.2f}", Vector((bx_c, sy * mid_r, 0.066)), (0.14, 0.36, 0.024), None, mats["antique_gold"], bevel=0.004))
        # Low sleek center clasp medallion (top=0.081, CenterGem top=0.095 -> 14mm clearance!)
        objs.append(add_box(f"Frame_CenterClasp_{tag}", Vector((0.0, sy * mid_r, 0.066)), (1.06, 0.32, 0.030), None, mats["antique_gold"], bevel=0.006))
        objs.append(add_box(f"Frame_CenterGem_{tag}", Vector((0.0, sy * mid_r, 0.086)), (0.22, 0.10, 0.018), None, mats["teal_trim"]))

    for sx, tag in [(+1.0, "E"), (-1.0, "W")]:
        objs.append(add_box(f"Frame_ChannelTeal_{tag}", Vector((sx * mid_r, 0.0, 0.052)), (0.018, 13.2, 0.012), None, mats["teal_trim"]))
        for fy in filigree_xs:
            objs.append(add_box(f"Frame_FilBar_{tag}_{fy:+.1f}", Vector((sx * mid_r, fy, 0.058)), (0.22, 1.36, 0.024), None, mats["aged_bronze"], bevel=0.004))
            objs.append(add_box(f"Frame_FilGold_{tag}_{fy:+.1f}", Vector((sx * mid_r, fy, 0.069)), (0.105, 1.14, 0.018), None, mats["antique_gold"], bevel=0.003))
            objs.append(add_box(f"Frame_FilDia_{tag}_{fy:+.1f}", Vector((sx * mid_r, fy, 0.082)), (0.16, 0.16, 0.018), rot_deg(0, 0, 45), mats["bright_gold"]))
        for by_c in (-4.55, -2.45, +2.45, +4.55):
            objs.append(add_box(f"Frame_ClaspBar_{tag}_{by_c:+.2f}", Vector((sx * mid_r, by_c, 0.066)), (0.36, 0.14, 0.024), None, mats["antique_gold"], bevel=0.004))
        objs.append(add_box(f"Frame_CenterClasp_{tag}", Vector((sx * mid_r, 0.0, 0.066)), (0.32, 1.06, 0.030), None, mats["antique_gold"], bevel=0.006))
        objs.append(add_box(f"Frame_CenterGem_{tag}", Vector((sx * mid_r, 0.0, 0.086)), (0.10, 0.22, 0.018), None, mats["teal_trim"]))

    # 7. 4 Ornate Beveled Octagonal Corner Clasp Plates crowning the 45-deg corners!
    #    Plate top=0.086, Crown top=0.098 (+12mm), Gem top=0.112 (+14mm!)
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            ctag = f"{'E' if sx > 0 else 'W'}{'N' if sy > 0 else 'S'}"
            cx_c, cy_c = sx * 7.26, sy * 7.26
            c_rot = rot_deg(0, 0, 45.0 if sx * sy > 0 else -45.0)
            objs.append(add_box(f"Frame_CornerPlate_{ctag}", Vector((cx_c, cy_c, 0.068)), (0.36, 0.78, 0.036), c_rot, mats["antique_gold"], bevel=0.006))
            objs.append(add_box(f"Frame_CornerCrown_{ctag}", Vector((cx_c, cy_c, 0.088)), (0.18, 0.44, 0.020), c_rot, mats["bright_gold"], bevel=0.004))
            objs.append(add_box(f"Frame_CornerGem_{ctag}", Vector((cx_c, cy_c, 0.103)), (0.09, 0.20, 0.018), c_rot, mats["teal_trim"]))

    return objs


# ---------------------------------------------------------------------------
# Main Diorama Assembly, World-Space Box UVs, Dual Export & 4-Panel Audit
# ---------------------------------------------------------------------------

def build_diorama_quantum():
    _verify_grid_contract()
    clear_scene()
    mats = create_quantum_materials()

    sections = {}
    sections["board"] = build_quantum_board_surface(mats)
    sections["islands"] = build_floating_islands(mats)
    sections["light_bridges"] = build_light_bridges(mats)
    sections["staircases"] = build_quantum_staircases(mats)
    sections["blocking"] = build_blocking_landmarks(mats)
    sections["hindering"] = build_all_hindering_cover(mats)
    sections["warp_portals"] = build_corner_warp_portals(mats)
    sections["perimeter"] = build_perimeter_octagonal_frame(mats)

    all_raw = []
    for sec_name, sec_objs in sections.items():
        nv = sum(len(o.data.vertices) for o in sec_objs if o and o.type == 'MESH')
        print(f"  [BUDGET] {sec_name:15s}: {nv:6d} verts ({len(sec_objs):4d} raw parts)")
        all_raw.extend(sec_objs)

    objs = batch_meshes_by_material(all_raw, keep_separate_prefixes=("Board_",))

    # Apply crisp seamless world-space triplanar box UVs (scale=1.5) to batched QuantumCrystalPBR!
    bpy.context.view_layer.update()
    for o in objs:
        if o is None or o.type != 'MESH' or not o.data.materials:
            continue
        mname = o.data.materials[0].name
        if mname == "QuantumCrystalPBR":
            apply_box_uv(o, scale=1.5)

    root_dir = os.path.dirname(BLENDER_DIR)
    models_dir = os.path.join(root_dir, "public", "models")
    mobile_dir = os.path.join(BLENDER_DIR, "mobile_meshes")
    audit_png = os.path.join(root_dir, "qa-artifacts", "diorama_audit", "quantum_audit.png")

    keep_exact = ("Board_", "Batch_")
    export_diorama_dual(
        "diorama_quantum",
        objs,
        models_dir,
        mobile_dir,
        mobile_keep_exact_prefixes=keep_exact,
        mobile_max_verts=30000,
    )

    mob_json = os.path.join(mobile_dir, "diorama_quantum.json")
    if os.path.exists(mob_json):
        with open(mob_json, "r", encoding="utf-8") as f:
            mj = json.load(f)
        mt_counts = {}
        col_arr = mj["col"]
        for i in range(3, len(col_arr), 4):
            mt = col_arr[i]
            mt_counts[mt] = mt_counts.get(mt, 0) + 1
        print(f"[MOBILE STATS] vCount={mj['vCount']}, tCount={mj['tCount']}, mat_type_verts={dict(sorted(mt_counts.items()))}")

    glb_path = os.path.join(models_dir, "diorama_quantum.glb")
    render_diorama_audit_sheet(
        glb_path,
        audit_png,
        W,
        H,
        sample_markers=AUDIT_MARKERS,
        models_dir=models_dir,
    )


if __name__ == "__main__":
    build_diorama_quantum()
