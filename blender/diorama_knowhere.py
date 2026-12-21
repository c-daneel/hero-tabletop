"""
HERO-TABLETOP — Full-3D Sculpted & Full-PBR-Textured Diorama Board:
  `diorama_knowhere` — "Knowhere: Celestial Mining Docks" (16x12)

Museum-grade cosmic industrial mining diorama built strictly to the
diorama_core.py 16x12 tactical square grid contract (TILE_SIZE=1.0, ELEV_H=0.45)
with full packed high-resolution PBR texture maps (Albedo + Normal + Roughness + Emissive):
  - Carved Celestial skull-slate & perforated steel grating floor (`knowhere_board_*`)
    and elevated vertical risers (`knowhere_metal_*`, triplanar box UVs).
  - Recessed Deep-Space Starfield Nebula Chasm (20 void tiles omitted from floor,
    planar-UV starfield floor at z=-0.26 with verified upward normals, lined by craggy
    cosmic obsidian cavern ledges & 4 descending industrial steel ladders).
  - 3 Dramatic Walkable Bridges (elev=0, flat deck z=-0.008, clear r < 0.42):
      * West Rusted Steel Grate Bridge [(3,5),(4,5),(3,6),(4,6)] with open truss
        under-structure & slim low outer railings (inner face >= 0.44m from tile center).
      * Center [(7,5),(8,5),(7,6),(8,6)] & East [(11,5),(12,5),(11,6),(12,6)] Translucent
        Crystalline Bridges with glowing frosted-crystal faceted side curbs & crystal arch ribs.
  - 2 Elevated Bone-Grate Extraction Decks (elev=1, flat walkable top z=+0.442):
      * NW Deck [(1,2),(2,2),(1,3),(2,3)] with steel stairs South (1..2,4) & East (3,3).
      * SE Deck [(13,8),(14,8),(13,9),(14,9)] with steel stairs North (13..14,7) & West (12,8).
  - 10 Heroic Blocking Landmarks (seated squarely inside tile footprints):
      * 2 Yellow Industrial Space Mining Tugs at (6,1) & (9,10).
      * 2 Glowing Golden Neural-Fluid Extractor Vats at (3,2) & (12,9).
      * 6 Colossal Arching Celestial Bone Rib Pillars erupting from rocky craters at
        [(0,3),(1,9),(14,2),(15,8),(10,2),(5,9)].
  - Grand Non-Playable Overarching Celestial Spine & Ribcage Arch perched strictly
    outside the playable North/NE rim (by > +6.05) atop an integrated skull-rock plinth!
  - 12 Hindering Cover Tiles (z <= 0.34, rim/corner-clustered so tile centers stay clear):
      [(4,3),(7,3),(11,3),(4,8),(8,8),(11,8),(2,7),(13,4),(6,4),(9,7),(1,1),(14,10)].
  - 4 Paired Glowing Teleporter Warp Pads [(0,2)<->(15,9) amber, (0,9)<->(15,2) violet]
    with sleek ultra-low beveled bronze outer ring bezels (z <= 0.025, r=0.44..0.49) &
    armored backdrop blast walls strictly outside the West/East board rim (|bx| > 8.05).
  - Heavy beveled dark-gunmetal space-foundry perimeter frame (z=-0.38..+0.04) with dual
    alternating glowing warm-amber (#f59e0b) & cosmic-violet (#a855f7) recessed LED bars!

Outputs:
  - D:\\heroclix\\public\\models\\diorama_knowhere.glb
  - D:\\heroclix\\blender\\mobile_meshes\\diorama_knowhere.json  (<= 30,000 verts)
  - D:\\heroclix\\qa-artifacts\\diorama_audit\\knowhere_audit.png
"""

import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

from sculpt_core import (
    clear_scene,
    link_obj,
    rot_deg,
    set_smooth,
)
from diorama_core import (
    CHASM_Z,
    ELEV_H,
    SLAB_BOT_Z,
    WALK_EPS,
    apply_board_planar_uv,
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
# Exact 16x12 Tactical Grid Contract
# ---------------------------------------------------------------------------
W = 16
H = 12

TEX_DIR = os.path.join(SCRIPT_DIR, "diorama_tex")

VOID_TILES = {
    (0, 5), (1, 5), (2, 5), (0, 6), (1, 6), (2, 6),
    (5, 5), (6, 5), (5, 6), (6, 6),
    (9, 5), (10, 5), (9, 6), (10, 6),
    (13, 5), (14, 5), (15, 5), (13, 6), (14, 6), (15, 6),
}

STEEL_BRIDGE_TILES = {(3, 5), (4, 5), (3, 6), (4, 6)}
CRYS_BRIDGE_C_TILES = {(7, 5), (8, 5), (7, 6), (8, 6)}
CRYS_BRIDGE_E_TILES = {(11, 5), (12, 5), (11, 6), (12, 6)}
BRIDGE_TILES = STEEL_BRIDGE_TILES | CRYS_BRIDGE_C_TILES | CRYS_BRIDGE_E_TILES

NW_DECK_TILES = {(1, 2), (2, 2), (1, 3), (2, 3)}
SE_DECK_TILES = {(13, 8), (14, 8), (13, 9), (14, 9)}
ELEV_TILES = NW_DECK_TILES | SE_DECK_TILES

TUG_TILES = [(6, 1), (9, 10)]
VAT_TILES = [(3, 2), (12, 9)]
RIB_TILES = [(0, 3), (1, 9), (14, 2), (15, 8), (10, 2), (5, 9)]
BLOCKING_TILES = set(TUG_TILES + VAT_TILES + RIB_TILES)

HINDERING_TILES = [
    (4, 3), (7, 3), (11, 3), (4, 8), (8, 8), (11, 8),
    (2, 7), (13, 4), (6, 4), (9, 7), (1, 1), (14, 10),
]

WARP_AMBER_TILES = [(0, 2), (15, 9)]
WARP_VIOLET_TILES = [(0, 9), (15, 2)]
WARP_TILES = set(WARP_AMBER_TILES + WARP_VIOLET_TILES)

AUDIT_MARKERS = [
    (7, 11, 0, "#3b82f6"),  # South clear ground
    (7, 5, 0, "#22c55e"),   # Center crystalline bridge deck
    (1, 2, 1, "#f59e0b"),   # NW elevated deck top
    (0, 2, 0, "#ef4444"),   # NW amber teleporter warp pad
]

# Strict Tactical Contract Assertions
assert len(VOID_TILES) == 20
assert len(BRIDGE_TILES) == 12
assert len(ELEV_TILES) == 8
assert len(BLOCKING_TILES) == 10
assert len(set(HINDERING_TILES)) == 12
assert len(WARP_TILES) == 4
assert not (VOID_TILES & BRIDGE_TILES)
assert not (VOID_TILES & (ELEV_TILES | BLOCKING_TILES | set(HINDERING_TILES) | WARP_TILES))
assert not (BRIDGE_TILES & (ELEV_TILES | BLOCKING_TILES | set(HINDERING_TILES) | WARP_TILES))
assert not (ELEV_TILES & (BLOCKING_TILES | set(HINDERING_TILES) | WARP_TILES))
assert not (BLOCKING_TILES & (set(HINDERING_TILES) | WARP_TILES))
assert not (set(HINDERING_TILES) & WARP_TILES)


# ---------------------------------------------------------------------------
# Lean Reusable BMesh Sculpting Primitives (Clean Topology, Zero Bloat)
# ---------------------------------------------------------------------------

def bm_to_obj(bm, name, mat, smooth=False, box_uv_scale=None, recalc=True):
    if recalc:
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


def bm_add_box(bm, center, size, rot_mat3=None, bevel=0.0, top_scale=1.0):
    """Add a crisp box (optional 1-seg bevel or trapezoidal top taper) into bm."""
    if bevel > 0.0:
        tmp = bmesh.new()
        bmesh.ops.create_cube(tmp, size=1.0)
        bmesh.ops.scale(tmp, vec=Vector(size), verts=tmp.verts)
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
        return

    hx, hy, hz = size[0] * 0.5, size[1] * 0.5, size[2] * 0.5
    ts = top_scale
    local = [
        Vector((-hx, -hy, -hz)), Vector((hx, -hy, -hz)),
        Vector((hx, hy, -hz)), Vector((-hx, hy, -hz)),
        Vector((-hx * ts, -hy * ts, hz)), Vector((hx * ts, -hy * ts, hz)),
        Vector((hx * ts, hy * ts, hz)), Vector((-hx * ts, hy * ts, hz)),
    ]
    c = Vector(center)
    vs = [bm.verts.new((rot_mat3 @ p if rot_mat3 is not None else p) + c) for p in local]
    bm.faces.new((vs[3], vs[2], vs[1], vs[0]))
    bm.faces.new((vs[4], vs[5], vs[6], vs[7]))
    bm.faces.new((vs[0], vs[1], vs[5], vs[4]))
    bm.faces.new((vs[1], vs[2], vs[6], vs[5]))
    bm.faces.new((vs[2], vs[3], vs[7], vs[6]))
    bm.faces.new((vs[3], vs[0], vs[4], vs[7]))


def bm_add_prism(bm, pts_2d, z_bot, z_top, rot_mat3=None, offset=(0, 0, 0), bevel=0.0):
    """Extrude a 2D polygon [(x,y), ...] from z_bot..z_top with optional bevel."""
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


def bm_add_cyl(bm, center, r1, r2, depth, rot_mat3=None, segs=12, cap_ends=True):
    """Add a clean cylinder/cone frustum into bm."""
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


def bm_add_ring(bm, center, r_in, r_out, z_bot, z_top, segs=24, bevel_top=0.010):
    """Add a crisp hollow cylindrical ring with optional chamfered top outer/inner rims."""
    cx, cy = center[0], center[1]
    has_bev = bevel_top > 0.001 and (z_top - z_bot) > bevel_top * 1.4 and (r_out - r_in) > bevel_top * 2.4
    rings = []
    if has_bev:
        profile = [
            (r_in, z_bot),
            (r_out, z_bot),
            (r_out, z_top - bevel_top),
            (r_out - bevel_top, z_top),
            (r_in + bevel_top, z_top),
            (r_in, z_top - bevel_top),
        ]
    else:
        profile = [
            (r_in, z_bot),
            (r_out, z_bot),
            (r_out, z_top),
            (r_in, z_top),
        ]
    for r, z in profile:
        ring = []
        for i in range(segs):
            a = 2.0 * math.pi * i / segs
            ring.append(bm.verts.new(Vector((cx + math.cos(a) * r, cy + math.sin(a) * r, z))))
        rings.append(ring)
    np_pts = len(profile)
    for pi in range(np_pts):
        npi = (pi + 1) % np_pts
        ra, rb = rings[pi], rings[npi]
        for i in range(segs):
            ni = (i + 1) % segs
            bm.faces.new((ra[i], ra[ni], rb[ni], rb[i]))


def bm_add_rock(bm, center, radii, seed=1, subdivs=1, z_floor=None, flat_top=None, rot_mat3=None):
    """Add a chiseled faceted obsidian cosmic boulder into bm."""
    rng = random.Random(seed)
    tmp = bmesh.new()
    bmesh.ops.create_icosphere(tmp, subdivisions=subdivs, radius=1.0)
    rx, ry, rz = radii
    c = Vector(center)
    vmap = {}
    for v in tmp.verts:
        n = 0.76 + 0.44 * rng.random()
        p = Vector((v.co.x * rx * n, v.co.y * ry * n, v.co.z * rz * n))
        if rot_mat3 is not None:
            p = rot_mat3 @ p
        p += c
        if z_floor is not None and p.z < z_floor:
            p.z = z_floor
        if flat_top is not None and p.z > flat_top:
            p.z = flat_top
        vmap[v.index] = bm.verts.new(p)
    for f in tmp.faces:
        bm.faces.new([vmap[v.index] for v in f.verts])
    tmp.free()


def bm_add_strut(bm, p0, p1, radius, segs=6):
    """Add a lean structural beam/pipe connecting p0 -> p1."""
    v0 = Vector(p0)
    v1 = Vector(p1)
    d = v1 - v0
    ln = d.length
    if ln < 1e-5:
        return
    mid = (v0 + v1) * 0.5
    q = Vector((0, 0, 1)).rotation_difference(d.normalized())
    bm_add_cyl(bm, mid, radius, radius, ln, rot_mat3=q.to_matrix(), segs=segs)


def bm_add_tube(bm, points, radii, segs=8, cap_ends=True, oval_ratio=1.0, ridge_amp=0.0):
    """
    Parallel-transport swept organic bone/hose tube along 3D spline points.
    Supports flattened anatomical rib oval cross-section (`oval_ratio`) and
    subtle dorsal bone ridge (`ridge_amp`) for museum-grade fossil silhouettes!
    """
    pts = [Vector(p) for p in points]
    if len(pts) < 2:
        return
    tans = []
    for i in range(len(pts)):
        if i == 0:
            t = (pts[1] - pts[0]).normalized()
        elif i == len(pts) - 1:
            t = (pts[-1] - pts[-2]).normalized()
        else:
            t = (pts[i + 1] - pts[i - 1]).normalized()
        tans.append(t if t.length > 1e-5 else Vector((0, 0, 1)))
    ref = Vector((0, 0, 1)) if abs(tans[0].z) < 0.85 else Vector((1, 0, 0))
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
            ca = math.cos(a)
            sa = math.sin(a)
            # Anatomical dorsal crest & slight organic pinch
            ridge = 1.0 + ridge_amp * max(0.0, ca) ** 3
            rx_local = r * ridge
            ry_local = r * oval_ratio
            ring.append(bm.verts.new(p + n_vec * (ca * rx_local) + b_vec * (sa * ry_local)))
        rings.append(ring)
    for i in range(len(rings) - 1):
        ra, rb = rings[i], rings[i + 1]
        for k in range(segs):
            nk = (k + 1) % segs
            bm.faces.new((ra[k], ra[nk], rb[nk], rb[k]))
    if cap_ends:
        bm.faces.new(list(reversed(rings[0])))
        bm.faces.new(rings[-1])


def chamfer_rect_pts(hx, hy, ch):
    return [
        (-hx + ch, -hy), (hx - ch, -hy),
        (hx, -hy + ch), (hx, hy - ch),
        (hx - ch, hy), (-hx + ch, hy),
        (-hx, hy - ch), (-hx, -hy + ch),
    ]


def cubic_bezier(p0, p1, p2, p3, t):
    u = 1.0 - t
    return (
        p0 * (u * u * u)
        + p1 * (3.0 * u * u * t)
        + p2 * (3.0 * u * t * t)
        + p3 * (t * t * t)
    )


# ---------------------------------------------------------------------------
# Studio-Grade PBR Textured Materials + Cosmic Foundry Accent Suite
# ---------------------------------------------------------------------------

def build_materials():
    p = lambda fn: os.path.join(TEX_DIR, fn)
    mats = {}

    # 1. Board Floor PBR (Skull-slate, mining grating, crystal decks & 4 glowing warp pads!)
    mats["board"] = make_textured_pbr_mat(
        "Knowhere_BoardPBR",
        albedo_path=p("knowhere_board_albedo.jpg"),
        normal_path=p("knowhere_board_normal.png"),
        rough_path=p("knowhere_board_rough.jpg"),
        emissive_path=p("knowhere_board_emissive.jpg"),
        metallic=0.14,
        roughness=0.72,
        normal_strength=1.0,
        emission_strength=1.1,
        mobile_mat_type=5,
        mobile_hex="#45404f",
    )

    # 2. Recessed Deep-Space Starfield Nebula Void PBR
    mats["void"] = make_textured_pbr_mat(
        "Knowhere_VoidPBR",
        albedo_path=p("knowhere_void_albedo.jpg"),
        emissive_path=p("knowhere_void_emissive.jpg"),
        metallic=0.0,
        roughness=0.25,
        emission_strength=1.45,
        mobile_mat_type=6,
        mobile_hex="#1f1448",
    )

    # 3. Industrial Mining Metal / Elevated Deck Risers / Bridges / Blast Walls / Frame PBR
    mats["metal"] = make_textured_pbr_mat(
        "Knowhere_MetalPBR",
        albedo_path=p("knowhere_metal_albedo.jpg"),
        normal_path=p("knowhere_metal_normal.png"),
        rough_path=p("knowhere_metal_rough.jpg"),
        metallic=0.45,
        roughness=0.56,
        normal_strength=1.0,
        emission_strength=0.0,
        mobile_mat_type=7,
        mobile_hex="#544b48",
    )

    # 4. Colossal Celestial Bone PBR
    mats["bone"] = make_textured_pbr_mat(
        "Knowhere_BonePBR",
        albedo_path=p("knowhere_bone_albedo.jpg"),
        normal_path=p("knowhere_bone_normal.png"),
        rough_path=p("knowhere_bone_rough.jpg"),
        metallic=0.0,
        roughness=0.78,
        normal_strength=1.05,
        emission_strength=0.0,
        mobile_mat_type=0,
        mobile_hex="#bdb096",
    )

    # Supporting matte rock, industrial metals, Caterpillar machinery & glowing accents
    mats["mortar"] = make_diorama_mat("Knowhere_Mortar", "#14121c", roughness=0.92, metallic=0.0, mobile_mat_type=0)
    mats["obsidian"] = make_diorama_mat("Knowhere_Obsidian", "#262130", roughness=0.88, metallic=0.0, mobile_mat_type=0)
    mats["obsidian_hi"] = make_diorama_mat("Knowhere_ObsidianHi", "#3d354a", roughness=0.84, metallic=0.0, mobile_mat_type=0)

    mats["gunmetal"] = make_diorama_mat("Knowhere_Gunmetal", "#2c2b35", roughness=0.42, metallic=0.68, mobile_mat_type=1)
    mats["steel_rust"] = make_diorama_mat("Knowhere_SteelRust", "#6e5a4b", roughness=0.48, metallic=0.58, mobile_mat_type=1)
    mats["bronze"] = make_diorama_mat("Knowhere_Bronze", "#9e7c48", roughness=0.36, metallic=0.78, mobile_mat_type=1)

    mats["tug_yellow"] = make_diorama_mat("Knowhere_TugYellow", "#e5a620", roughness=0.64, metallic=0.04, mobile_mat_type=0)
    mats["tug_cab_glass"] = make_diorama_mat("Knowhere_TugGlass", "#18273a", roughness=0.28, metallic=0.30, mobile_mat_type=1)
    mats["tread_rubber"] = make_diorama_mat("Knowhere_TreadRubber", "#1f2026", roughness=0.88, metallic=0.0, mobile_mat_type=0)
    mats["crate_olive"] = make_diorama_mat("Knowhere_CrateOlive", "#737a5e", roughness=0.78, metallic=0.04, mobile_mat_type=0)
    mats["crate_slate"] = make_diorama_mat("Knowhere_CrateSlate", "#6d645b", roughness=0.76, metallic=0.05, mobile_mat_type=0)
    mats["bone_dark"] = make_diorama_mat("Knowhere_BoneDark", "#7a6d5f", roughness=0.82, metallic=0.0, mobile_mat_type=0)

    # Vivid Emissives (mobile_mat_type=3)
    mats["glow_amber"] = make_diorama_mat(
        "Knowhere_GlowAmber", "#f59e0b", roughness=0.22,
        emission_hex="#fbbf24", emission_strength=3.6, mobile_mat_type=3,
    )
    mats["glow_gold_core"] = make_diorama_mat(
        "Knowhere_GlowGoldCore", "#fde047", roughness=0.20,
        emission_hex="#f59e0b", emission_strength=4.4, mobile_mat_type=3,
    )
    mats["glow_violet"] = make_diorama_mat(
        "Knowhere_GlowViolet", "#a855f7", roughness=0.22,
        emission_hex="#a855f7", emission_strength=3.6, mobile_mat_type=3,
    )
    mats["glow_cyan"] = make_diorama_mat(
        "Knowhere_GlowCyan", "#bae6fd", roughness=0.18,
        emission_hex="#38bdf8", emission_strength=3.4, mobile_mat_type=3,
    )
    mats["glow_headlight"] = make_diorama_mat(
        "Knowhere_GlowHeadlight", "#fef9c3", roughness=0.18,
        emission_hex="#fde68a", emission_strength=5.2, mobile_mat_type=3,
    )

    # Translucent Crystal Bridges & Amber Neural-Fluid Vat Glass (mobile_mat_type=4)
    mats["crystal_bridge"] = make_diorama_mat(
        "Knowhere_CrystalBridge", "#bae6fd", roughness=0.18, metallic=0.0,
        emission_hex="#7dd3fc", emission_strength=1.10, alpha=0.66, mobile_mat_type=4,
    )
    mats["crystal_bridge"].use_backface_culling = False

    mats["crystal_violet"] = make_diorama_mat(
        "Knowhere_CrystalViolet", "#c4b5fd", roughness=0.20, metallic=0.0,
        emission_hex="#a78bfa", emission_strength=0.95, alpha=0.62, mobile_mat_type=4,
    )
    mats["crystal_violet"].use_backface_culling = False

    mats["vat_glass"] = make_diorama_mat(
        "Knowhere_VatGlass", "#fcd34d", roughness=0.18, metallic=0.0,
        emission_hex="#f59e0b", emission_strength=0.52, alpha=0.46, mobile_mat_type=4,
    )
    mats["vat_glass"].use_backface_culling = False

    return mats


# ---------------------------------------------------------------------------
# 1. Carved 16x12 Board Surface + Dark Mortar Sub-Floor
# ---------------------------------------------------------------------------

def build_knowhere_board_surface(mats):
    rng = random.Random(202611)
    tile_specs = {}

    for gy in range(H):
        for gx in range(W):
            if (gx, gy) in VOID_TILES:
                tile_specs[(gx, gy)] = {"z_top": None}
                continue

            d = rng.uniform(-0.022, 0.022)
            w = rng.uniform(-0.012, 0.012)

            if (gx, gy) in ELEV_TILES:
                tile_specs[(gx, gy)] = {
                    "z_top": elev_z(1),
                    "z_bot": -0.04,
                    "top_srgb": hex_vary("#655a53", d * 0.7, w),
                    "side_srgb": hex_vary("#4a4240", d * 0.5),
                    "bevel_xy": 0.032,
                    "bevel_z": 0.022,
                    "shrink": 0.008,
                }
            elif (gx, gy) in STEEL_BRIDGE_TILES:
                tile_specs[(gx, gy)] = {
                    "z_top": elev_z(0),
                    "z_bot": -0.056,
                    "top_srgb": hex_vary("#66574c", d * 0.7, w),
                    "side_srgb": hex_vary("#493e38", d * 0.5),
                    "bevel_xy": 0.028,
                    "bevel_z": 0.018,
                    "shrink": 0.010,
                }
            elif (gx, gy) in (CRYS_BRIDGE_C_TILES | CRYS_BRIDGE_E_TILES):
                tile_specs[(gx, gy)] = {
                    "z_top": elev_z(0),
                    "z_bot": -0.058,
                    "top_srgb": hex_vary("#5696d8", d * 0.5, 0.0),
                    "side_srgb": hex_vary("#4c6cb5", d * 0.4, 0.0),
                    "bevel_xy": 0.018,
                    "bevel_z": 0.012,
                    "shrink": 0.008,
                }
            elif (gx, gy) in WARP_TILES:
                base_h = "#70563a" if (gx, gy) in WARP_AMBER_TILES else "#5a4270"
                tile_specs[(gx, gy)] = {
                    "z_top": elev_z(0),
                    "z_bot": SLAB_BOT_Z,
                    "top_srgb": hex_vary(base_h, d * 0.4, 0.0),
                    "side_srgb": hex_vary("#383242", d * 0.4),
                    "bevel_xy": 0.016,
                    "bevel_z": 0.012,
                    "shrink": 0.006,
                }
            else:
                tile_specs[(gx, gy)] = {
                    "z_top": elev_z(0),
                    "z_bot": SLAB_BOT_Z,
                    "top_srgb": hex_vary("#484252", d, w),
                    "side_srgb": hex_vary("#322d3a", d * 0.5),
                    "bevel_xy": 0.030,
                    "bevel_z": 0.018,
                    "shrink": 0.008,
                }

    board_obj = build_carved_board_surface(
        "Board_Surface",
        W,
        H,
        tile_specs,
        mats["board"],
        slab_bot_z=SLAB_BOT_Z,
        wall_mat=mats["metal"],
        wall_uv_scale=1.5,
    )

    # Dark mortar backing ONLY under solid North & South docks (never under chasm/bridges!)
    bm_m = bmesh.new()
    bm_add_box(bm_m, (0.0, +3.50, -0.052), (W - 0.02, 4.96, 0.048))
    bm_add_box(bm_m, (0.0, -3.50, -0.052), (W - 0.02, 4.96, 0.048))
    mortar_obj = bm_to_obj(bm_m, "Board_MortarBack", mats["mortar"])

    return [board_obj, mortar_obj]


# ---------------------------------------------------------------------------
# 2. Recessed Space Void Chasm Floor + Obsidian Cavern Walls + Void Ladders
# ---------------------------------------------------------------------------

def build_void_chasm(mats):
    objs = []
    hw = W * 0.5  # 8.0

    # 2A. Recessed Starfield Nebula Void Floor at z = -0.26 (STRICTLY upward normals!)
    bm_void = bmesh.new()
    nx, ny = 16, 4
    x0, x1 = -(hw + 0.02), (hw + 0.02)
    y0, y1 = -1.04, +1.04
    grid = []
    for iy in range(ny + 1):
        py = y0 + (y1 - y0) * (iy / ny)
        row = []
        for ix in range(nx + 1):
            px = x0 + (x1 - x0) * (ix / nx)
            row.append(bm_void.verts.new(Vector((px, py, CHASM_Z))))
        grid.append(row)
    for iy in range(ny):
        for ix in range(nx):
            # Strict CCW winding in XY plane -> normal strictly (0, 0, +1)!
            bm_void.faces.new((grid[iy][ix], grid[iy][ix + 1], grid[iy + 1][ix + 1], grid[iy + 1][ix]))
    bm_void.normal_update()
    for f in bm_void.faces:
        if f.normal.z < 0.0:
            f.normal_flip()
    bm_void.normal_update()
    assert all(f.normal.z > 0.99 for f in bm_void.faces), "Void floor face normal MUST point +Z!"

    # Do NOT call recalc_face_normals on open sheet!
    void_obj = bm_to_obj(bm_void, "Board_VoidFloor", mats["void"], smooth=False, recalc=False)
    apply_board_planar_uv(void_obj, W, H)
    objs.append(void_obj)

    # 2B. Craggy Dark Cosmic Obsidian Chasm Cliff Ledges (inside void pockets, z <= -0.020)
    bm_obs = bmesh.new()
    bm_obs_hi = bmesh.new()
    rng = random.Random(4409)

    void_pockets = [(-8.0, -5.0), (-3.0, -1.0), (1.0, 3.0), (5.0, 8.0)]
    for x_a, x_b in void_pockets:
        span = x_b - x_a
        n_rocks = max(5, int(round(span * 2.6)))
        for side_y, dir_in in ((+1.0, -1.0), (-1.0, +1.0)):
            for i in range(n_rocks):
                t = (i + 0.5) / n_rocks
                px = x_a + 0.14 + (span - 0.28) * t + rng.uniform(-0.07, 0.07)
                # Leave neat clearance right at the 4 ladder positions
                if (side_y < 0 and (abs(px - 6.55) < 0.32 or abs(px - (-2.45)) < 0.32)):
                    continue
                if (side_y > 0 and (abs(px - (-6.50)) < 0.32 or abs(px - 2.45) < 0.32)):
                    continue
                spur = max(0.0, math.sin(px * 1.45 + side_y * 1.1)) * 0.15
                protrude = 0.08 + spur + rng.uniform(0.0, 0.08)
                py = side_y + dir_in * protrude * 0.72
                rx = rng.uniform(0.20, 0.34)
                ry = rng.uniform(0.12, 0.20) + spur * 0.35
                rz = rng.uniform(0.18, 0.25)
                sd = rng.randint(1, 99999)
                tgt = bm_obs if (i % 3 != 0) else bm_obs_hi
                bm_add_rock(
                    tgt, (px, py, -0.175), (rx, ry, rz),
                    seed=sd, subdivs=1, z_floor=-0.32, flat_top=-0.020,
                )
                # Lower stepped rocky abyssal shelf protruding near the starfield edge
                if i % 2 == 0:
                    bm_add_rock(
                        bm_obs, (px + rng.uniform(-0.06, 0.06), side_y + dir_in * (protrude + 0.12), -0.225),
                        (rx * 0.78, ry * 0.68, 0.095),
                        seed=sd + 13, subdivs=1, z_floor=-0.32, flat_top=-0.125,
                    )

    # Outer West (bx=-8.0) & East (bx=+8.0) pocket rock ledges
    for side_x, dir_in in ((-8.0, +1.0), (+8.0, -1.0)):
        for i in range(4):
            py = -0.72 + i * 0.48 + rng.uniform(-0.05, 0.05)
            px = side_x + dir_in * rng.uniform(0.08, 0.16)
            bm_add_rock(
                bm_obs if i % 2 == 0 else bm_obs_hi,
                (px, py, -0.175), (0.16, 0.28, 0.22),
                seed=rng.randint(1, 99999), subdivs=1, z_floor=-0.32, flat_top=-0.022,
            )

    objs.append(bm_to_obj(bm_obs, "Chasm_ObsidianWalls", mats["obsidian"]))
    objs.append(bm_to_obj(bm_obs_hi, "Chasm_ObsidianHi", mats["obsidian_hi"]))

    # 2C. 4 Industrial Bronze-Steel Access Ladders Descending Into the Starfield Void!
    bm_lad = bmesh.new()
    ladder_specs = [
        (+6.55, -0.955, +1.0),  # East pocket South wall (facing North, gleaming like concept_03!)
        (-6.50, +0.955, -1.0),  # West pocket North wall (facing South)
        (-2.45, -0.955, +1.0),  # Center-West pocket South wall
        (+2.45, +0.955, -1.0),  # Center-East pocket North wall
    ]
    for lx, ly, dir_out in ladder_specs:
        for sx in (-0.18, +0.18):
            bm_add_box(bm_lad, (lx + sx, ly, -0.105), (0.034, 0.034, 0.32))
            bm_add_box(bm_lad, (lx + sx, ly - dir_out * 0.028, 0.032), (0.036, 0.070, 0.030))
        for ri in range(6):
            rz = -0.230 + ri * 0.048
            bm_add_box(bm_lad, (lx, ly + dir_out * 0.012, rz), (0.35, 0.026, 0.022))
    objs.append(bm_to_obj(bm_lad, "Chasm_VoidLadders", mats["bronze"]))

    return objs


# ---------------------------------------------------------------------------
# 3. 3 Dramatic Walkable Bridges (West Rusted Steel + 2 Translucent Crystal)
# ---------------------------------------------------------------------------

def build_bridges(mats):
    objs = []

    # --- 3A. West Rusted Steel Grate Bridge (bx in [-5, -3], cx = -4.0) ---
    cx_w = -4.0
    bm_steel = bmesh.new()
    bm_iron = bmesh.new()
    bm_amber = bmesh.new()

    # Under-deck longitudinal I-beam stringers & open arch truss (z = -0.23..-0.056)
    for sx in (-0.935, 0.0, +0.935):
        bm_add_box(bm_steel, (cx_w + sx, 0.0, -0.080), (0.075, 2.04, 0.048))
        if sx != 0.0:
            # Lower flange & angled truss arch chord
            bm_add_strut(bm_steel, (cx_w + sx, -0.98, -0.235), (cx_w + sx, -0.45, -0.175), 0.024, segs=6)
            bm_add_strut(bm_steel, (cx_w + sx, -0.45, -0.175), (cx_w + sx, +0.45, -0.175), 0.024, segs=6)
            bm_add_strut(bm_steel, (cx_w + sx, +0.45, -0.175), (cx_w + sx, +0.98, -0.235), 0.024, segs=6)
            # Vertical truss hangers + diagonal X-braces
            for py in (-0.90, -0.45, 0.0, +0.45, +0.90):
                z_lo = -0.225 if abs(py) > 0.8 else -0.175
                bm_add_strut(bm_iron, (cx_w + sx, py, z_lo), (cx_w + sx, py, -0.070), 0.018, segs=6)
            for ya, yb in ((-0.90, -0.45), (-0.45, 0.0), (0.0, +0.45), (+0.45, +0.90)):
                za = -0.225 if abs(ya) > 0.8 else -0.175
                zb = -0.225 if abs(yb) > 0.8 else -0.175
                bm_add_strut(bm_iron, (cx_w + sx, ya, za), (cx_w + sx, yb, -0.075), 0.014, segs=5)
                bm_add_strut(bm_iron, (cx_w + sx, ya, -0.075), (cx_w + sx, yb, zb), 0.014, segs=5)

    # Transverse floor cross-joists under deck
    for py in (-0.88, -0.44, 0.0, +0.44, +0.88):
        bm_add_box(bm_iron, (cx_w, py, -0.088), (1.92, 0.055, 0.045))

    # Heavy riveted abutment anchor plates at North & South chasm walls
    for sy in (-1.0, +1.0):
        bm_add_box(bm_iron, (cx_w, sy * 1.005, -0.145), (1.96, 0.12, 0.21))

    # Slim low outer rusted-bronze & steel truss railings (inner face >= 0.438m from tile center!)
    bm_wbronze = bmesh.new()
    for side_s in (-1.0, +1.0):
        rx = cx_w + side_s * 0.968
        # Bottom riveted toe-curb (z=-0.007..+0.043), stanchion posts cleanly atop (+0.043..+0.188),
        # recessed mid rail, and top bronze handrail cleanly atop posts (+0.188..+0.222) — zero overlap!
        bm_add_box(bm_steel, (rx, 0.0, 0.018), (0.056, 2.00, 0.050))
        bm_add_box(bm_wbronze, (rx, 0.0, 0.115), (0.022, 1.96, 0.022))
        bm_add_box(bm_wbronze, (rx, 0.0, 0.205), (0.056, 2.00, 0.034))
        # Stanchion posts & slim X-braces
        post_ys = (-0.95, -0.48, 0.0, +0.48, +0.95)
        for py in post_ys:
            is_end = abs(py) > 0.8
            bm_add_box(bm_iron, (rx, py, 0.1155), (0.068 if is_end else 0.048, 0.068 if is_end else 0.040, 0.145))
            if is_end:
                bm_add_box(bm_amber, (rx, py, 0.234), (0.040, 0.040, 0.024))
        for i in range(len(post_ys) - 1):
            ya, yb = post_ys[i], post_ys[i + 1]
            bm_add_strut(bm_wbronze, (rx, ya, 0.050), (rx, yb, 0.180), 0.010, segs=4)
            bm_add_strut(bm_wbronze, (rx, ya, 0.180), (rx, yb, 0.050), 0.010, segs=4)

    objs.append(bm_to_obj(bm_steel, "Bridge_WestSteelTruss", mats["metal"], box_uv_scale=1.5))
    objs.append(bm_to_obj(bm_wbronze, "Bridge_WestBronzeRails", mats["bronze"]))
    objs.append(bm_to_obj(bm_iron, "Bridge_WestSteelIron", mats["gunmetal"]))
    objs.append(bm_to_obj(bm_amber, "Bridge_WestBeacons", mats["glow_amber"]))

    # --- 3B. Center (cx=0.0) & East (cx=+4.0) Translucent Crystalline Bridges ---
    # Dramatic faceted frosted-ice cyan & cosmic-lavender quartz curbs + crystal arch fangs!
    bm_crys = bmesh.new()
    bm_crys_v = bmesh.new()
    bm_cglow = bmesh.new()
    bm_cclamp = bmesh.new()
    rng_c = random.Random(7703)

    for cx_b in (0.0, +4.0):
        # Outer faceted frosted-crystal jagged side curbs (inner face >= 0.451m from tile center,
        # staggered X/tilt between cyan & violet teeth and cleanly proud of Board_Surface wall at +-0.992!)
        seg_ys = (-0.98, -0.72, -0.44, -0.16, +0.16, +0.44, +0.72, +0.98)
        for side_s in (-1.0, +1.0):
            for i in range(len(seg_ys) - 1):
                ya, yb = seg_ys[i], seg_ys[i + 1]
                ym = 0.5 * (ya + yb)
                is_cyan = (i % 2 == 0)
                seg_l = (yb - ya) + 0.014
                rx = cx_b + side_s * (0.984 if is_cyan else 1.006)
                w_tooth = 0.066 if is_cyan else 0.054
                # Dramatic jagged frosted-crystal tooth crest peaking at z=+0.235 near center!
                arch_h = 0.175 + 0.080 * (1.0 - abs(ym)) + (0.035 if not is_cyan else -0.012)
                tilt_x = side_s * (rng_c.uniform(4.0, 7.0) if is_cyan else rng_c.uniform(13.0, 17.0))
                tilt_y = rng_c.uniform(-10.0, 10.0)
                tgt_c = bm_crys if is_cyan else bm_crys_v
                bm_add_box(
                    tgt_c,
                    (rx, ym, -0.065 + arch_h * 0.54),
                    (w_tooth, seg_l, arch_h + 0.070),
                    rot_deg(pitch=tilt_y, roll=tilt_x),
                    top_scale=0.58,
                )
            # Crisp luminous frosted-cyan beveled crystal ridge beam running proudly along outer shoulder
            bm_add_box(bm_cglow, (cx_b + side_s * 1.034, 0.0, -0.008), (0.022, 1.76, 0.040))
            bm_add_box(bm_cglow, (cx_b + side_s * 1.024, 0.0, +0.095), (0.022, 1.76, 0.024))

            # Dramatic faceted translucent crystal arch ribs underneath the bridge deck (z = -0.23..-0.056)
            ax = cx_b + side_s * 0.84
            bm_add_box(bm_crys, (ax, -0.66, -0.145), (0.18, 0.68, 0.15), rot_deg(pitch=16.0), top_scale=0.72)
            bm_add_box(bm_crys, (ax, +0.66, -0.145), (0.18, 0.68, 0.15), rot_deg(pitch=-16.0), top_scale=0.72)
            bm_add_box(bm_crys_v, (ax, 0.0, -0.105), (0.19, 0.82, 0.105), top_scale=0.68)

        # Central faceted crystalline keel ribs & stalactite fangs glowing over the deep space void!
        for ky, kz in ((-0.54, -0.125), (0.0, -0.155), (+0.54, -0.125)):
            bm_add_box(bm_crys_v, (cx_b, ky, kz), (1.64, 0.26, 0.115), top_scale=0.55)
        for fx_off in (-0.52, 0.0, +0.52):
            bm_add_cyl(bm_crys, (cx_b + fx_off, 0.0, -0.175), 0.022, 0.11, 0.12, segs=6)

        # Heavy armored gunmetal & bronze emitter clamps locking crystal span into North/South walls!
        for sy in (-1.0, +1.0):
            bm_add_box(bm_cclamp, (cx_b, sy * 1.00, -0.125), (1.94, 0.14, 0.17))
            for sx in (-0.955, +0.955):
                bm_add_box(bm_cclamp, (cx_b + sx, sy * 0.96, 0.068), (0.094, 0.12, 0.155), bevel=0.012)
                bm_add_box(bm_cglow, (cx_b + sx, sy * 0.896, 0.115), (0.058, 0.028, 0.044))

    objs.append(bm_to_obj(bm_crys, "Bridge_CrystalCurbs", mats["crystal_bridge"]))
    objs.append(bm_to_obj(bm_crys_v, "Bridge_CrystalFacetV", mats["crystal_violet"]))
    objs.append(bm_to_obj(bm_cglow, "Bridge_CrystalGlow", mats["glow_cyan"]))
    objs.append(bm_to_obj(bm_cclamp, "Bridge_CrystalClamps", mats["gunmetal"]))

    return objs


# ---------------------------------------------------------------------------
# 4. Elevated Bone-Grate Extraction Decks & Sculpted Steel Staircases
# ---------------------------------------------------------------------------

def build_elevated_decks(mats):
    objs = []
    top_z = elev_z(1)  # +0.442

    deck_defs = [
        # (tag, cx, cy, stair_specs, closed_curbs)
        # NW Deck: (1,2),(2,2),(1,3),(2,3) -> bx in [-7,-5], by in [2,4], center (-6.0, +3.0)
        (
            "NW", -6.0, +3.0,
            [
                ("South", -6.0, +1.78, "+Y", 1.42),  # descends South into (1..2, 4)
                ("East", -4.78, +2.50, "-X", 0.78),  # descends East into (3, 3) ONLY (clear of (3,2) vat!)
            ],
            [
                # (center_xy, size_xy) strictly on outer 0.052m rim, terminating cleanly into corner bollards!
                ((-6.00, +3.972), (1.84, 0.048)),  # Full North lip
                ((-6.972, +3.00), (0.048, 1.84)),  # Full West lip
                ((-5.028, +3.47), (0.048, 0.90)),  # North-East half lip (next to Vat (3,2))
            ],
        ),
        # SE Deck: (13,8),(14,8),(13,9),(14,9) -> bx in [5,7], by in [-4,-2], center (+6.0, -3.0)
        (
            "SE", +6.0, -3.0,
            [
                ("North", +6.0, -1.78, "-Y", 1.42),  # descends North into (13..14, 7)
                ("West", +4.78, -2.50, "+X", 0.78),  # descends West into (12, 8) ONLY (clear of (12,9) vat!)
            ],
            [
                ((+6.00, -3.972), (1.84, 0.048)),  # Full South lip
                ((+6.972, -3.00), (0.048, 1.84)),  # Full East lip
                ((+5.028, -3.47), (0.048, 0.90)),  # South-West half lip (next to Vat (12,9))
            ],
        ),
    ]

    bm_metal = bmesh.new()
    bm_iron = bmesh.new()
    bm_bronze = bmesh.new()
    bm_amber = bmesh.new()

    for tag, cx, cy, stair_specs, closed_curbs in deck_defs:
        # Heavy industrial girder belly band & base collar wrapping tightly around 2x2 riser wall
        # E/W bars span cleanly BETWEEN N/S bars (span_ew = span - 2*t) for zero corner self-overlap!
        for z_band, h_band, pad, use_brz in (
            (0.035, 0.075, 0.024, False),
            (0.225, 0.055, 0.024, True),
            (top_z - 0.044, 0.050, 0.024, True),
        ):
            tgt_b = bm_bronze if use_brz else bm_iron
            span_ns = 2.0 + pad * 2.0
            t = 0.062
            span_ew = span_ns - 2.0 * t
            bm_add_box(tgt_b, (cx, cy + 1.0 + pad - t * 0.5, z_band), (span_ns, t, h_band))
            bm_add_box(tgt_b, (cx, cy - 1.0 - pad + t * 0.5, z_band), (span_ns, t, h_band))
            bm_add_box(tgt_b, (cx + 1.0 + pad - t * 0.5, cy, z_band), (t, span_ew, h_band))
            bm_add_box(tgt_b, (cx - 1.0 - pad + t * 0.5, cy, z_band), (t, span_ew, h_band))

        # 4 heavy industrial corner vertical I-beam stanchions (proud by +22mm past belly bands!) + bollards
        for sx in (-1.0, +1.0):
            for sy in (-1.0, +1.0):
                px = cx + sx * 0.990
                py = cy + sy * 0.990
                bm_add_box(bm_metal, (px, py, top_z * 0.5), (0.112, 0.112, top_z + 0.015), bevel=0.012)
                bx_c = cx + sx * 0.955
                by_c = cy + sy * 0.955
                bm_add_box(bm_bronze, (bx_c, by_c, top_z + 0.056), (0.108, 0.108, 0.118), bevel=0.010)
                bm_add_box(bm_amber, (bx_c, by_c, top_z + 0.126), (0.058, 0.058, 0.022))

        # Slim low bronze-topped industrial bumper rails ONLY on closed edges (z <= top_z + 0.10)
        for (rx, ry), (sx_l, sy_l) in closed_curbs:
            bm_add_box(bm_metal, (rx, ry, top_z + 0.032), (sx_l, sy_l, 0.068))
            bm_add_box(bm_bronze, (rx, ry, top_z + 0.092), (sx_l * 0.96, sy_l * 0.96, 0.026))

        # Sculpted steel staircases descending cleanly onto ground level!
        for st_name, sbx, sby, sdir, sw in stair_specs:
            st_objs = build_sculpted_staircase(
                f"Stairs_{tag}_{st_name}",
                sbx, sby,
                elev_z(0), top_z,
                sdir, sw,
                mats["metal"],
                steps=5,
                run=0.44,
                side_curbs=True,
                curb_mat=mats["bronze"],
            )
            for so in st_objs:
                if so.data.materials and so.data.materials[0] == mats["metal"]:
                    apply_box_uv(so, scale=1.5)
                objs.append(so)

    objs.append(bm_to_obj(bm_metal, "Deck_SuperMetal", mats["metal"], box_uv_scale=1.5))
    objs.append(bm_to_obj(bm_iron, "Deck_SuperIron", mats["gunmetal"]))
    objs.append(bm_to_obj(bm_bronze, "Deck_BronzeTrim", mats["bronze"]))
    objs.append(bm_to_obj(bm_amber, "Deck_BeaconCaps", mats["glow_amber"]))
    return objs


# ---------------------------------------------------------------------------
# 5. Heroic Blocking Landmarks: 2 Space Mining Tugs + 2 Golden Extractor Vats
# ---------------------------------------------------------------------------

def build_mining_tugs(mats):
    """
    2 Hero-Scale Chunky Caterpillar-Yellow Tracked Industrial Space Mining Tugs at (6,1) & (9,10)
    with armored cabs, tinted glass, floodlights, exhaust stacks, heavy treads & mining arms!
    """
    bm_yel = bmesh.new()
    bm_iron = bmesh.new()
    bm_tread = bmesh.new()
    bm_glass = bmesh.new()
    bm_bronze = bmesh.new()
    bm_light = bmesh.new()
    bm_amber = bmesh.new()

    tug_placements = [
        ((6, 1), -168.0),  # North tug facing WSW toward NW extraction docks (cleanly inside 1x1!)
        ((9, 10), +12.0),  # South tug facing ENE toward SE extraction docks (cleanly inside 1x1!)
    ]

    for (gx, gy), yaw_deg in tug_placements:
        tx, ty = tile_xy(gx, gy, W, H)
        z0 = elev_z(0)
        rm = rot_deg(yaw=yaw_deg)

        def _xf_pt(lx, ly, lz):
            return Vector((tx, ty, z0)) + rm @ Vector((lx, ly, lz))

        def _add_local_box(bm, loc, sz, local_rot=None, bevel=0.0, top_scale=1.0):
            r_tot = rm @ local_rot if local_rot is not None else rm
            bm_add_box(bm, _xf_pt(*loc), sz, rot_mat3=r_tot, bevel=bevel, top_scale=top_scale)

        def _add_local_cyl(bm, loc, r1, r2, depth, local_rot=None, segs=10):
            r_tot = rm @ local_rot if local_rot is not None else rm
            bm_add_cyl(bm, _xf_pt(*loc), r1, r2, depth, rot_mat3=r_tot, segs=segs)

        # 1. Twin Beefy Armored Caterpillar Track Pods (y = ±0.245, length 0.78, height 0.22)
        for sy in (-1.0, +1.0):
            ly = sy * 0.245
            _add_local_box(bm_tread, (0.0, ly, 0.115), (0.76, 0.155, 0.220), bevel=0.034)
            _add_local_box(bm_iron, (0.0, ly + sy * 0.018, 0.112), (0.60, 0.145, 0.135))
            for wx in (-0.28, -0.09, +0.10, +0.28):
                _add_local_cyl(
                    bm_bronze if abs(wx) > 0.2 else bm_iron,
                    (wx, ly + sy * 0.032, 0.105), 0.066, 0.066, 0.145, rot_deg(pitch=90.0), segs=10,
                )
            for rx in (-0.30, -0.18, -0.06, +0.06, +0.18, +0.30):
                _add_local_box(bm_tread, (rx, ly, 0.228), (0.045, 0.160, 0.020))

        # 2. Heavy Gunmetal Lower Chassis Deck (recessed cleanly below tread top & cleats) & Front Bumper
        _add_local_box(bm_iron, (0.0, 0.0, 0.155), (0.78, 0.36, 0.110))
        _add_local_box(bm_iron, (+0.415, 0.0, 0.165), (0.085, 0.56, 0.155), rot_deg(roll=12.0), bevel=0.014)
        for sy in (-0.18, +0.18):
            _add_local_box(bm_bronze, (+0.450, sy, 0.115), (0.080, 0.064, 0.090), rot_deg(roll=22.0))

        # 3. Main Caterpillar-Yellow Armored Hull & Rear Engine Compressor Module
        _add_local_box(bm_yel, (-0.11, 0.0, 0.365), (0.54, 0.54, 0.285), bevel=0.024)
        for sy in (-1.0, +1.0):
            _add_local_box(bm_yel, (0.02, sy * 0.268, 0.265), (0.72, 0.135, 0.056), bevel=0.010)
            _add_local_box(bm_iron, (-0.18, sy * 0.278, 0.375), (0.28, 0.026, 0.150))
            _add_local_box(bm_amber, (-0.18, sy * 0.290, 0.375), (0.18, 0.012, 0.026))
        _add_local_cyl(bm_bronze, (-0.390, 0.0, 0.345), 0.088, 0.088, 0.40, rot_deg(pitch=90.0), segs=10)
        _add_local_box(bm_iron, (-0.400, 0.0, 0.220), (0.065, 0.50, 0.105))

        # 4. Forward Sloped Armored Operator Cab + Tinted Glass + Roof Beacon + Floodlights
        _add_local_box(bm_yel, (+0.20, 0.0, 0.448), (0.33, 0.48, 0.310), bevel=0.022, top_scale=0.86)
        _add_local_box(bm_glass, (+0.348, 0.0, 0.470), (0.036, 0.37, 0.150), rot_deg(roll=-14.0))
        for sy in (-1.0, +1.0):
            _add_local_box(bm_glass, (+0.205, sy * 0.234, 0.472), (0.20, 0.028, 0.135))
        _add_local_box(bm_iron, (+0.19, 0.0, 0.612), (0.26, 0.38, 0.032))
        _add_local_box(bm_amber, (+0.24, 0.0, 0.645), (0.068, 0.22, 0.040), bevel=0.008)
        for sy in (-0.17, +0.17):
            _add_local_box(bm_iron, (+0.385, sy, 0.330), (0.064, 0.085, 0.078))
            _add_local_box(bm_light, (+0.418, sy, 0.330), (0.022, 0.066, 0.056))

        # 5. Twin Upright Dark-Iron Exhaust Stacks with Offset-Octagon Bronze Heat Shields (18mm radial clearance!)
        for sy in (-0.22, +0.22):
            _add_local_cyl(bm_iron, (-0.02, sy, 0.585), 0.028, 0.028, 0.30, segs=8)
            _add_local_cyl(bm_bronze, (-0.02, sy, 0.560), 0.046, 0.046, 0.120, local_rot=rot_deg(yaw=22.5), segs=8)

        # 6. Top-Mounted Folded Articulated Mining Crane / Rock Drill Boom
        _add_local_cyl(bm_iron, (-0.20, 0.0, 0.535), 0.115, 0.100, 0.090, segs=10)
        _add_local_box(bm_yel, (-0.11, 0.0, 0.625), (0.28, 0.095, 0.082), rot_deg(roll=-24.0), bevel=0.010)
        _add_local_box(bm_iron, (-0.27, 0.0, 0.665), (0.24, 0.080, 0.072), rot_deg(roll=+18.0))
        _add_local_cyl(bm_bronze, (-0.37, 0.0, 0.635), 0.048, 0.014, 0.135, rot_deg(roll=72.0), segs=8)

    return [
        bm_to_obj(bm_yel, "Tug_YellowHull", mats["tug_yellow"]),
        bm_to_obj(bm_iron, "Tug_DarkIron", mats["gunmetal"]),
        bm_to_obj(bm_tread, "Tug_Treads", mats["tread_rubber"]),
        bm_to_obj(bm_glass, "Tug_CabGlass", mats["tug_cab_glass"]),
        bm_to_obj(bm_bronze, "Tug_BronzeTrim", mats["bronze"]),
        bm_to_obj(bm_light, "Tug_Headlights", mats["glow_headlight"]),
        bm_to_obj(bm_amber, "Tug_HazardBeacons", mats["glow_amber"]),
    ]


def build_extractor_vats(mats):
    """
    2 Glowing Golden Neural-Fluid Extractor Vats at (3,2) & (12,9) — tall steel-capped
    translucent amber-gold cylinders with glowing golden plasma cores & ribbed floor hoses!
    """
    bm_metal = bmesh.new()
    bm_bronze = bmesh.new()
    bm_iron = bmesh.new()
    bm_core = bmesh.new()
    bm_amber = bmesh.new()
    bm_glass = bmesh.new()

    for idx, (gx, gy) in enumerate(VAT_TILES):
        vx, vy = tile_xy(gx, gy, W, H)
        z0 = elev_z(0)
        s_dir = +1.0 if idx == 0 else -1.0  # Symmetrical hose routing inside tile footprint

        # 1. Heavy Octagonal Riveted Steel & Bronze Base Pedestal (r=0.39, z=0..0.16)
        bm_add_cyl(bm_metal, (vx, vy, z0 + 0.075), 0.395, 0.365, 0.155, segs=12)
        bm_add_cyl(bm_bronze, (vx, vy, z0 + 0.165), 0.345, 0.330, 0.045, segs=16)
        # 4 heavy angled armored clamp feet at 45° diagonals (stepped 16.5mm below pedestal rim!)
        for k in range(4):
            a = math.radians(45.0 + k * 90.0)
            fx = vx + math.cos(a) * 0.355
            fy = vy + math.sin(a) * 0.355
            bm_add_box(bm_iron, (fx, fy, z0 + 0.068), (0.125, 0.095, 0.136), rot_deg(yaw=45.0 + k * 90.0), bevel=0.010)

        # 2. Glowing Golden-Amber Neural-Fluid Plasma Core Cylinder + Internal Energy Rings
        bm_add_cyl(bm_core, (vx, vy, z0 + 0.555), 0.215, 0.215, 0.76, segs=16)
        for rz in (0.32, 0.54, 0.76):
            bm_add_ring(bm_amber, (vx, vy), 0.210, 0.242, z0 + rz - 0.018, z0 + rz + 0.018, segs=16, bevel_top=0.0)

        # 3. Outer Translucent Amber Containment Glass Cylinder (open-ended shell, zero z-fighting)
        bm_add_cyl(bm_glass, (vx, vy, z0 + 0.558), 0.292, 0.292, 0.785, segs=18, cap_ends=False)

        # 4. 4 Vertical Structural Cage Struts + Bolted Mid-Collar & Pressure Manifolds
        for k in range(4):
            a = math.radians(k * 90.0 + 45.0)
            sx = vx + math.cos(a) * 0.308
            sy = vy + math.sin(a) * 0.308
            bm_add_box(bm_bronze, (sx, sy, z0 + 0.555), (0.042, 0.046, 0.79), rot_deg(yaw=k * 90.0 + 45.0))
        bm_add_ring(bm_iron, (vx, vy), 0.304, 0.344, z0 + 0.525, z0 + 0.585, segs=16, bevel_top=0.008)

        # 5. Heavy Domed Steel-and-Bronze Pressure Cap & Proud Top Beacon Ring (z = 0.94..1.18)
        bm_add_cyl(bm_bronze, (vx, vy, z0 + 0.965), 0.345, 0.335, 0.055, segs=16)
        bm_add_cyl(bm_metal, (vx, vy, z0 + 1.040), 0.320, 0.235, 0.115, segs=16)
        bm_add_ring(bm_amber, (vx, vy), 0.195, 0.258, z0 + 1.090, z0 + 1.122, segs=16, bevel_top=0.0)
        bm_add_cyl(bm_bronze, (vx, vy, z0 + 1.135), 0.175, 0.115, 0.085, segs=12)
        bm_add_cyl(bm_iron, (vx, vy, z0 + 1.180), 0.068, 0.068, 0.045, segs=10)

        # 6. Twin Ribbed Industrial Extractor Hoses curving into corner floor manifold plates (within tile!)
        hose_corners = [(s_dir * 0.36, -s_dir * 0.36), (s_dir * 0.37, s_dir * 0.28)]
        for hx_off, hy_off in hose_corners:
            # Bolted dark-iron floor intake plate tucked inside tile corner
            bm_add_box(bm_iron, (vx + hx_off, vy + hy_off, z0 + 0.022), (0.145, 0.145, 0.044), bevel=0.008)
            bm_add_cyl(bm_bronze, (vx + hx_off, vy + hy_off, z0 + 0.052), 0.046, 0.042, 0.036, segs=8)
            ang = math.atan2(hy_off, hx_off)
            p0 = Vector((vx + math.cos(ang) * 0.29, vy + math.sin(ang) * 0.29, z0 + 0.145))
            p1 = Vector((vx + math.cos(ang) * 0.42, vy + math.sin(ang) * 0.42, z0 + 0.155))
            p2 = Vector((vx + hx_off * 1.04, vy + hy_off * 1.04, z0 + 0.110))
            p3 = Vector((vx + hx_off, vy + hy_off, z0 + 0.042))
            pts = [cubic_bezier(p0, p1, p2, p3, t / 8.0) for t in range(9)]
            rads = [0.032 if (i % 2 == 0) else 0.025 for i in range(9)]
            bm_add_tube(bm_iron, pts, rads, segs=7, cap_ends=True)

    return [
        bm_to_obj(bm_metal, "Vat_SteelCaps", mats["metal"], box_uv_scale=1.5),
        bm_to_obj(bm_bronze, "Vat_BronzeCages", mats["bronze"]),
        bm_to_obj(bm_iron, "Vat_HosesAndClamps", mats["gunmetal"]),
        bm_to_obj(bm_core, "Vat_GoldPlasmaCore", mats["glow_gold_core"], smooth=True),
        bm_to_obj(bm_amber, "Vat_AmberRings", mats["glow_amber"], smooth=True),
        bm_to_obj(bm_glass, "Vat_TranslucentGlass", mats["vat_glass"], smooth=True),
    ]


# ---------------------------------------------------------------------------
# 6. Colossal Celestial Bone Rib Pillars + Grand Non-Playable NE Spine Arch
# ---------------------------------------------------------------------------

def _add_sculpted_rib(bm, base_pt, yaw_deg, height, reach, r_base, r_tip, lean_out=0.22, n_seg=14, segs=10):
    """Sculpt a monumental, sweeping scythe-arched giant Celestial fossil bone rib."""
    bp = Vector(base_pt)
    yr = math.radians(yaw_deg)
    fwd = Vector((math.cos(yr), math.sin(yr), 0.0))
    side = Vector((-math.sin(yr), math.cos(yr), 0.0))

    p0 = bp + Vector((0.0, 0.0, -0.02))
    p1 = bp - fwd * (reach * lean_out) + Vector((0.0, 0.0, height * 0.56))
    p2 = bp + fwd * (reach * 0.38) + side * (reach * 0.06) + Vector((0.0, 0.0, height * 1.02))
    # Graceful sweeping fossil bone tip rising cleanly inward (no candy-cane droop!)
    p3 = bp + fwd * reach + side * (reach * 0.03) + Vector((0.0, 0.0, height * 0.98))

    pts = []
    rads = []
    for i in range(n_seg + 1):
        t = i / n_seg
        pt = cubic_bezier(p0, p1, p2, p3, t)
        pts.append(pt)
        root_flare = 0.32 * ((1.0 - min(1.0, t * 4.0)) ** 2)
        taper = r_base * ((1.0 - t) ** 0.55) + r_tip * (t ** 0.55)
        rads.append(taper * (1.0 + root_flare))

    bm_add_tube(bm, pts, rads, segs=segs, cap_ends=True, oval_ratio=0.74, ridge_amp=0.20)


def build_celestial_bones(mats):
    objs = []
    bm_bone = bmesh.new()
    bm_crater = bmesh.new()
    bm_crater_hi = bmesh.new()
    rng = random.Random(8842)

    # 6A. 6 Colossal Arching Celestial Bone Rib Pillars on Blocking Tiles
    # Monumental sweeping scythe-arc fossil ribs curving cleanly above z > 1.35m!
    rib_configs = [
        # ((gx, gy), yaw_deg, height, reach, r_base, r_tip, spur_yaw_off)
        ((0, 3), -24.0, 2.02, 1.04, 0.248, 0.095, +115.0),   # West-NW: sweeps ESE over chasm (away from (0,2)!)
        ((1, 9), +36.0, 1.94, 0.98, 0.240, 0.092, -110.0),   # West-SW: sweeps ENE toward steel bridge
        ((5, 9), +106.0, 2.18, 1.12, 0.260, 0.100, -85.0),   # South-Center: colossal arc NNW over void!
        ((10, 2), -74.0, 2.22, 1.14, 0.264, 0.102, +95.0),   # North-Center: colossal arc SSE over void!
        ((14, 2), -144.0, 1.98, 1.00, 0.242, 0.092, +110.0), # East-NE: sweeps WSW toward east crystal bridge
        ((15, 8), +156.0, 2.06, 1.04, 0.248, 0.095, -115.0), # East-SE: sweeps WNW (away from (15,9)!)
    ]

    z0 = elev_z(0)
    for (gx, gy), yaw_d, ht, reach, rb, rt, sp_off in rib_configs:
        rx, ry = tile_xy(gx, gy, W, H)
        for k in range(8):
            a = (2.0 * math.pi * k / 8.0) + rng.uniform(-0.20, 0.20)
            dist = rng.uniform(0.22, 0.33)
            cx = rx + math.cos(a) * dist
            cy = ry + math.sin(a) * dist
            tgt = bm_crater if (k % 2 == 0) else bm_crater_hi
            bm_add_rock(
                tgt, (cx, cy, z0 + 0.105),
                (rng.uniform(0.13, 0.19), rng.uniform(0.12, 0.18), rng.uniform(0.12, 0.22)),
                seed=rng.randint(1, 99999), subdivs=1, z_floor=z0 - 0.02,
            )

        _add_sculpted_rib(
            bm_bone, (rx, ry, z0 + 0.04),
            yaw_deg=yaw_d, height=ht, reach=reach,
            r_base=rb, r_tip=rt, lean_out=0.22, n_seg=14, segs=10,
        )

        # Companion jagged snapped fossil bone spur erupting inside the same crater (r <= 0.24)
        sp_ang = math.radians(yaw_d + sp_off)
        sx = rx + math.cos(sp_ang) * 0.21
        sy = ry + math.sin(sp_ang) * 0.21
        _add_sculpted_rib(
            bm_bone, (sx, sy, z0 + 0.02),
            yaw_deg=yaw_d + sp_off * 0.42, height=ht * 0.36, reach=0.26,
            r_base=rb * 0.60, r_tip=0.060, lean_out=0.14, n_seg=8, segs=8,
        )

    # 6B. GRAND NON-PLAYABLE OVERARCHING CELESTIAL SPINE & RIBCAGE ARCH (strictly by > +6.05!)
    # Wide semicircular cathedral ribcage tunnel matching concept_03_knowhere:
    # Elevated spinal crest runs cleanly along bx=+1.45..+6.10 at by=+7.38, z=+1.55..+2.18,
    # supported by 5 pairs of WIDE sweeping semicircular curved ribs arching from by=+6.32 to by=+8.38!
    bm_spine = bmesh.new()

    sp_p0 = Vector((+1.35, +7.32, +1.55))
    sp_p1 = Vector((+2.65, +7.36, +2.38))
    sp_p2 = Vector((+4.75, +7.42, +2.32))
    sp_p3 = Vector((+6.15, +7.38, +1.42))

    n_sp = 16
    spine_pts = [cubic_bezier(sp_p0, sp_p1, sp_p2, sp_p3, i / n_sp) for i in range(n_sp + 1)]
    spine_rads = [0.22 + 0.14 * math.sin((i / n_sp) * math.pi) for i in range(n_sp + 1)]
    bm_add_tube(bm_spine, spine_pts, spine_rads, segs=12, cap_ends=True, oval_ratio=0.92, ridge_amp=0.20)

    # Sculpt 6 broad overlapping organic anatomical Celestial Vertebrae along the elevated spinal crest!
    for vi in range(6):
        t = 0.08 + 0.84 * (vi / 5.0)
        vc = cubic_bezier(sp_p0, sp_p1, sp_p2, sp_p3, t)
        vp = cubic_bezier(sp_p0, sp_p1, sp_p2, sp_p3, min(1.0, t + 0.03))
        vm = cubic_bezier(sp_p0, sp_p1, sp_p2, sp_p3, max(0.0, t - 0.03))
        tan = (vp - vm).normalized()
        up_n = Vector((-tan.z, 0.0, tan.x)).normalized()
        if up_n.z < 0.0:
            up_n = -up_n
        side_y = tan.cross(up_n).normalized()
        if side_y.y < 0.0:
            side_y = -side_y

        rot_v = Matrix((
            (tan.x, side_y.x, up_n.x),
            (tan.y, side_y.y, up_n.y),
            (tan.z, side_y.z, up_n.z),
        ))
        # Swept-back cranial-thoracic dorsal crest plates (broad interlocking sculpted fins!)
        sweep_dir = (up_n * 0.84 + tan * 0.54).normalized()
        fwd_s = side_y.cross(sweep_dir).normalized()
        rot_fin = Matrix((
            (fwd_s.x, side_y.x, sweep_dir.x),
            (fwd_s.y, side_y.y, sweep_dir.y),
            (fwd_s.z, side_y.z, sweep_dir.z),
        ))
        sv = 0.86 + 0.28 * math.sin(t * math.pi)
        # Sculpted broad vertebral body + flared rib-socket transverse processes
        bm_add_box(bm_spine, vc, (0.44 * sv, 0.72 * sv, 0.42 * sv), rot_mat3=rot_v, bevel=0.085)
        bm_add_box(
            bm_spine, vc + up_n * (0.18 * sv) + sweep_dir * (0.20 * sv),
            (0.42 * sv, 0.24 * sv, 0.44 * sv),
            rot_mat3=rot_fin, top_scale=0.42,
        )

    # 5 Pairs of COLOSSAL WIDE-CURVING SEMICIRCULAR CATHEDRAL RIBS (true barrel-chest arch!)
    # Front (South) ribs sweep dramatically outward to by=+6.24 & plant solidly at by=+6.34 (> +6.05!),
    # Back (North) ribs sweep symmetrically out to by=+8.46 & plant solidly at by=+8.34!
    rib_ts = (0.04, 0.26, 0.50, 0.74, 0.96)
    for ri, t in enumerate(rib_ts):
        vc = cubic_bezier(sp_p0, sp_p1, sp_p2, sp_p3, t)
        arch_s = 0.72 + 0.28 * math.sin(t * math.pi)
        x_fan = (t - 0.5) * 0.95
        for side_s, y_land, y_bow in ((-1.0, +6.36, +6.24), (+1.0, +8.32, +8.48)):
            p0 = vc + Vector((0.0, side_s * 0.16, +0.02))
            # Wide rounded shoulder bowing dramatically outward before curving down to rock socket!
            p1 = Vector((vc.x + x_fan * 0.28, vc.y + side_s * 0.85, vc.z + 0.16 * arch_s))
            p2 = Vector((vc.x + x_fan * 0.65, y_bow, vc.z * 0.56))
            p3 = Vector((vc.x + x_fan * 0.55, y_land, +0.02))
            r_pts = [cubic_bezier(p0, p1, p2, p3, k / 12.0) for k in range(13)]
            r_rads = [
                (0.175 + 0.045 * arch_s) * (1.0 - 0.14 * (k / 12.0)) + (0.055 if k >= 10 else 0.0)
                for k in range(13)
            ]
            bm_add_tube(bm_spine, r_pts, r_rads, segs=10, cap_ends=True, oval_ratio=0.72, ridge_amp=0.18)
            bm_add_rock(
                bm_crater if (ri % 2 == 0) else bm_crater_hi,
                (p3.x, p3.y, +0.11), (0.34, 0.22, 0.20),
                seed=9100 + ri * 17 + (1 if side_s > 0 else 2), subdivs=1, z_floor=-0.02,
            )

    # Iconic open curving broken rib flanking the East end of the ribcage (just like concept_03!)
    _add_sculpted_rib(bm_spine, (+6.88, +7.25, +0.05), yaw_deg=+155.0, height=1.52, reach=0.58, r_base=0.20, r_tip=0.072, n_seg=11, segs=9)
    _add_sculpted_rib(bm_spine, (+0.68, +7.25, +0.05), yaw_deg=+25.0, height=1.42, reach=0.54, r_base=0.19, r_tip=0.070, n_seg=11, segs=9)

    # Rich rocky skull-crag shelf bed along NE plinth outcrop strictly at by in [+6.32, +8.36]
    for k in range(22):
        bx_r = 0.60 + (k / 21.0) * 6.30 + rng.uniform(-0.16, 0.16)
        by_r = rng.uniform(6.40, 8.26)
        bm_add_rock(
            bm_crater if k % 2 == 0 else bm_crater_hi,
            (bx_r, by_r, 0.08), (rng.uniform(0.38, 0.62), rng.uniform(0.28, 0.46), rng.uniform(0.12, 0.28)),
            seed=9500 + k, subdivs=1, z_floor=-0.04,
        )

    # Hard geometry safety check: ensure EVERY vertex of the non-playable Spine Arch has by > +6.05!
    min_spine_y = min(v.co.y for v in bm_spine.verts)
    assert min_spine_y > 6.05, f"Spine Arch encroached playable board! min_y={min_spine_y:.3f}"

    objs.append(bm_to_obj(bm_bone, "Bone_RibPillars", mats["bone"], smooth=True, box_uv_scale=1.6))
    objs.append(bm_to_obj(bm_spine, "Bone_NorthSpineArch", mats["bone"], smooth=True, box_uv_scale=1.6))
    objs.append(bm_to_obj(bm_crater, "Bone_CraterRocks", mats["obsidian"]))
    objs.append(bm_to_obj(bm_crater_hi, "Bone_CraterRocksHi", mats["obsidian_hi"]))
    return objs


# ---------------------------------------------------------------------------
# 7. 12 Hindering Cover Tiles (z <= 0.33, Rim/Corner-Clustered, Center Clear!)
# ---------------------------------------------------------------------------

def build_hindering_cover(mats):
    """
    12 Hindering Cover tiles with riveted armored steel blast barricades & bolted
    space cargo crates clustered cleanly at tile edges/corners (z <= 0.33, center clear!).
    """
    bm_metal = bmesh.new()
    bm_iron = bmesh.new()
    bm_olive = bmesh.new()
    bm_slate = bmesh.new()
    bm_bronze = bmesh.new()
    bm_amber = bmesh.new()

    z0 = elev_z(0)

    def add_barricade(cx, cy, edge_dir):
        """Low riveted armored blast barricade strictly along one outer tile edge (inner face >= 0.395m!)."""
        # edge_dir: 'N', 'S', 'E', 'W'
        off = 0.435
        if edge_dir == 'S':
            bx, by, yaw = cx, cy - off, 0.0
        elif edge_dir == 'N':
            bx, by, yaw = cx, cy + off, 180.0
        elif edge_dir == 'E':
            bx, by, yaw = cx + off, cy, 90.0
        else:
            bx, by, yaw = cx - off, cy, -90.0
        rm = rot_deg(yaw=yaw)
        # Main armored riveted blast shield plate (width 0.66, thickness 0.070, height 0.305)
        bm_add_box(bm_metal, Vector((bx, by, z0 + 0.152)), (0.66, 0.070, 0.305), rot_mat3=rm, bevel=0.012, top_scale=0.92)
        # Warm weathered-bronze top armored cap & twin vertical reinforcement ribs (crisp silhouette!)
        bm_add_box(bm_bronze, Vector((bx, by, z0 + 0.312)), (0.64, 0.094, 0.032), rot_mat3=rm)
        for rx in (-0.22, +0.22):
            p_rib = Vector((bx, by, z0 + 0.148)) + rm @ Vector((rx, 0.0, 0.0))
            bm_add_box(bm_bronze, p_rib, (0.068, 0.098, 0.292), rot_mat3=rm)
            p_ft = Vector((bx, by, z0 + 0.022)) + rm @ Vector((rx, -0.004, 0.0))
            bm_add_box(bm_iron, p_ft, (0.096, 0.130, 0.044), rot_mat3=rm)
        # Glowing amber tactical chevron light strip cleanly proud on blast face
        p_led = Vector((bx, by, z0 + 0.232)) + rm @ Vector((0.0, -0.040, 0.0))
        bm_add_box(bm_amber, p_led, (0.18, 0.024, 0.026), rot_mat3=rm)

    def add_cargo_crate(px, py, sx, sy, sz, yaw_deg=0.0, use_olive=True):
        """Bolted industrial space cargo crate (height <= 0.29) with proud bronze lid, iron collar & latch straps."""
        rm = rot_deg(yaw=yaw_deg)
        tgt = bm_olive if use_olive else bm_slate
        bm_add_box(tgt, (px, py, z0 + sz * 0.5), (sx, sy, sz), rot_mat3=rm, bevel=0.014)
        # Bronze lid sits proudly +14mm above crate top & +14mm proud on all 4 vertical sides (zero coplanar!)
        bm_add_box(bm_bronze, (px, py, z0 + sz - 0.002), (sx + 0.028, sy + 0.028, 0.032), rot_mat3=rm)
        # Heavy iron base collar sits +13mm proud on all 4 sides, strictly below latch strap
        bm_add_box(bm_iron, (px, py, z0 + 0.019), (sx + 0.026, sy + 0.026, 0.034), rot_mat3=rm)
        # Bronze vertical latch strap spans cleanly between iron collar top & bronze lid bottom
        strap_h = max(0.06, sz - 0.060)
        bm_add_box(bm_bronze, (px, py, z0 + 0.5 * (sz + 0.020)), (sx * 0.28, sy + 0.028, strap_h), rot_mat3=rm)

    # Tactically staged rim/corner cover across all 12 hindering tiles:
    cover_plan = {
        # Chasm-edge tiles: blast barricade facing the chasm + corner crate
        (6, 4): ("barricade", 'S', (+0.34, +0.34)),
        (13, 4): ("barricade", 'S', (-0.34, +0.34)),
        (2, 7): ("barricade", 'N', (+0.34, -0.34)),
        (9, 7): ("barricade", 'N', (-0.34, -0.34)),
        # Mid-lane tactical tiles: alternating blast barricades & bolted crates
        (4, 3): ("barricade", 'S', (-0.34, +0.34)),
        (7, 3): ("barricade", 'S', (+0.34, +0.34)),
        (11, 3): ("crates", [(+0.34, -0.34, 0.26, 0.22, 0.26, 8.0, True), (-0.34, -0.35, 0.22, 0.20, 0.19, -12.0, False)]),
        (4, 8): ("crates", [(-0.34, +0.34, 0.26, 0.22, 0.26, -8.0, True), (+0.34, +0.35, 0.22, 0.20, 0.19, 10.0, False)]),
        (8, 8): ("barricade", 'N', (-0.34, -0.34)),
        (11, 8): ("barricade", 'N', (+0.34, -0.34)),
        # Flank dock tiles near NW/SE Warp Pads: bolted space cargo crate pairs in outer corners!
        (1, 1): ("crates", [(-0.33, +0.34, 0.27, 0.23, 0.27, 6.0, True), (+0.33, +0.35, 0.23, 0.21, 0.21, -8.0, False)]),
        (14, 10): ("crates", [(+0.33, -0.34, 0.27, 0.23, 0.27, -6.0, True), (-0.33, -0.35, 0.23, 0.21, 0.21, 8.0, False)]),
    }

    for tile in HINDERING_TILES:
        cx, cy = tile_xy(tile[0], tile[1], W, H)
        spec = cover_plan[tile]
        if spec[0] == "barricade":
            add_barricade(cx, cy, spec[1])
            ox, oy = spec[2]
            add_cargo_crate(cx + ox, cy + oy, 0.22, 0.20, 0.19, yaw_deg=12.0 if ox > 0 else -12.0, use_olive=(tile[0] % 2 == 0))
        else:
            for ox, oy, sx, sy, sz, yd, olive in spec[1]:
                add_cargo_crate(cx + ox, cy + oy, sx, sy, sz, yaw_deg=yd, use_olive=olive)

    return [
        bm_to_obj(bm_metal, "Cover_Barricades", mats["metal"], box_uv_scale=1.5),
        bm_to_obj(bm_iron, "Cover_IronBraces", mats["gunmetal"]),
        bm_to_obj(bm_olive, "Cover_CratesOlive", mats["crate_olive"]),
        bm_to_obj(bm_slate, "Cover_CratesSlate", mats["crate_slate"]),
        bm_to_obj(bm_bronze, "Cover_CrateLatches", mats["bronze"]),
        bm_to_obj(bm_amber, "Cover_BeaconStrips", mats["glow_amber"]),
    ]


# ---------------------------------------------------------------------------
# 8. 4 Warp Pad Bronze Bezels + 4 Armored Rim Backdrop Blast Walls (|bx| > 8.05)
# ---------------------------------------------------------------------------

def build_warp_pads_and_walls(mats):
    bm_bronze = bmesh.new()
    bm_metal = bmesh.new()
    bm_iron = bmesh.new()
    bm_amber = bmesh.new()
    bm_violet = bmesh.new()
    bm_crate = bmesh.new()

    z0 = elev_z(0)
    warp_defs = [
        ((0, 2), "amber", -1.0),
        ((0, 9), "violet", -1.0),
        ((15, 2), "violet", +1.0),
        ((15, 9), "amber", +1.0),
    ]

    for (gx, gy), kind, side_x in warp_defs:
        wx, wy = tile_xy(gx, gy, W, H)
        bm_glow = bm_amber if kind == "amber" else bm_violet

        # 8A. Sleek Ultra-Low Beveled Antique-Bronze Outer Ring Bezel (r = 0.440..0.488, z <= 0.025!)
        # Leaves entire r < 0.440 warp pad 100% flat & unobstructed for miniature base (r=0.41)!
        bm_add_ring(bm_bronze, (wx, wy), 0.440, 0.488, z0 - 0.004, z0 + 0.018, segs=24, bevel_top=0.006)
        for k in range(8):
            a = k * (math.pi * 0.25)
            lx = wx + math.cos(a) * 0.468
            ly = wy + math.sin(a) * 0.468
            bm_add_box(bm_iron, (lx, ly, z0 + 0.015), (0.044, 0.056, 0.030), rot_deg(yaw=math.degrees(a)))
            if k % 2 == 0:
                bm_add_box(bm_glow, (lx, ly, z0 + 0.034), (0.024, 0.028, 0.008), rot_deg(yaw=math.degrees(a)))

        # 8B. Armored Backdrop Blast Wall strictly outside playable West/East rim (|bx| > 8.14!)
        bx_w = side_x * 8.28  # thickness 0.20 => inner face at |bx| = 8.18 > 8.05!
        bm_add_box(bm_metal, (bx_w, wy, 0.375), (0.20, 1.60, 0.72), bevel=0.018)
        for dy in (-0.78, +0.78):
            bm_add_box(bm_iron, (bx_w, wy + dy, 0.425), (0.29, 0.24, 0.82), bevel=0.020)
            bm_add_box(bm_bronze, (bx_w, wy + dy, 0.850), (0.33, 0.27, 0.062), bevel=0.012)
        bm_add_box(bm_bronze, (bx_w, wy, 0.765), (0.26, 1.48, 0.072), bevel=0.012)
        face_x = bx_w - side_x * 0.105
        # Recessed riveted bronze horizontal rails + prouder vertical center mullion (+16mm front, +12mm back)
        bm_add_box(bm_bronze, (face_x, wy, 0.375), (0.028, 1.28, 0.062))
        bm_add_box(bm_bronze, (face_x - side_x * 0.002, wy, 0.375), (0.056, 0.062, 0.60))
        bm_add_box(bm_bronze, (face_x, wy, 0.635), (0.028, 1.28, 0.052))
        bm_add_box(bm_bronze, (face_x, wy, 0.115), (0.028, 1.28, 0.052))
        # Diagonal X-struts inside left/right bays of blast bulkhead
        for by_bay in (wy - 0.32, wy + 0.32):
            bm_add_strut(bm_bronze, (face_x, by_bay - 0.20, 0.15), (face_x, by_bay + 0.20, 0.59), 0.018, segs=5)
            bm_add_strut(bm_bronze, (face_x, by_bay - 0.20, 0.59), (face_x, by_bay + 0.20, 0.15), 0.018, segs=5)
        for dy in (-0.56, +0.56):
            bm_add_box(bm_glow, (face_x - side_x * 0.016, wy + dy, 0.385), (0.028, 0.044, 0.56))
        crate_y = wy - (1.18 if wy > 0 else -1.18)
        bm_add_box(bm_crate, (side_x * 8.28, crate_y, 0.155), (0.26, 0.28, 0.24), bevel=0.012)
        bm_add_box(bm_bronze, (side_x * 8.28, crate_y, 0.274), (0.286, 0.306, 0.032))
        bm_add_box(bm_bronze, (side_x * 8.28, crate_y, 0.145), (0.286, 0.08, 0.18))

    return [
        bm_to_obj(bm_bronze, "Warp_BronzeBezels", mats["bronze"]),
        bm_to_obj(bm_metal, "Warp_RimBlastWalls", mats["metal"], box_uv_scale=1.5),
        bm_to_obj(bm_iron, "Warp_RimWallArmor", mats["gunmetal"]),
        bm_to_obj(bm_amber, "Warp_AmberTrim", mats["glow_amber"]),
        bm_to_obj(bm_violet, "Warp_VioletTrim", mats["glow_violet"]),
        bm_to_obj(bm_crate, "Warp_RimCrates", mats["crate_olive"]),
    ]


# ---------------------------------------------------------------------------
# 9. Heavy Beveled Dark-Gunmetal Foundry Frame + Alternating Amber/Violet LEDs
# ---------------------------------------------------------------------------

def build_perimeter_frame(mats):
    """
    2-tier beveled dark-gunmetal space-foundry perimeter frame (z = -0.38..+0.04)
    built strictly around the outer perimeter of the 16x12 board (leaving the recessed
    starfield void at z=-0.26 100% unobstructed!) with integrated NE Skull-Plinth Outcrop
    and dual alternating warm-amber (#f59e0b) & cosmic-violet (#a855f7) recessed LED bars!
    """
    bm_metal = bmesh.new()
    bm_iron = bmesh.new()
    bm_amber = bmesh.new()
    bm_violet = bmesh.new()

    hw, hh = W * 0.5, H * 0.5  # 8.0, 6.0
    ox, oy = hw + 0.68, hh + 0.68  # Lower flared outer plinth: 8.68 x 6.68
    tx, ty = hw + 0.50, hh + 0.50  # Upper armored deck rim: 8.50 x 6.50
    ch = 0.28

    # 9A. Solid dark-gunmetal under-tray strictly BELOW the void floor & inset cleanly inside lower plinth
    bm_add_prism(bm_iron, chamfer_rect_pts(ox - 0.18, oy - 0.18, ch), SLAB_BOT_Z, -0.310)

    # 9B. Lower flared beveled plinth rim walls (z = -0.380..-0.200, stepped inner face at +0.04, zero N/S-E/W overlap!)
    rim_lo_w = ox - (hw + 0.04)  # 0.64 (spans 6.04..6.68 / 8.04..8.68)
    bm_add_box(bm_metal, (0.0, +(hh + 0.04 + rim_lo_w * 0.5), -0.290), (ox * 2.0 - 0.16, rim_lo_w, 0.180), bevel=0.022)
    bm_add_box(bm_metal, (0.0, -(hh + 0.04 + rim_lo_w * 0.5), -0.290), (ox * 2.0 - 0.16, rim_lo_w, 0.180), bevel=0.022)
    bm_add_box(bm_metal, (+(hw + 0.04 + rim_lo_w * 0.5), 0.0, -0.290), (rim_lo_w, H + 0.08, 0.180), bevel=0.022)
    bm_add_box(bm_metal, (-(hw + 0.04 + rim_lo_w * 0.5), 0.0, -0.290), (rim_lo_w, H + 0.08, 0.180), bevel=0.022)

    # 9C. Recessed dark-iron perimeter LED channel walls (z = -0.200..-0.104, inner face at +0.06, zero overlap!)
    rim_ch_w = (tx - 0.03) - (hw + 0.06)  # 0.41 (spans 6.06..6.47 / 8.06..8.47)
    bm_add_box(bm_iron, (0.0, +(hh + 0.06 + rim_ch_w * 0.5), -0.152), ((tx - 0.03) * 2.0 - 0.12, rim_ch_w, 0.096))
    bm_add_box(bm_iron, (0.0, -(hh + 0.06 + rim_ch_w * 0.5), -0.152), ((tx - 0.03) * 2.0 - 0.12, rim_ch_w, 0.096))
    bm_add_box(bm_iron, (+(hw + 0.06 + rim_ch_w * 0.5), 0.0, -0.152), (rim_ch_w, H + 0.12, 0.096))
    bm_add_box(bm_iron, (-(hw + 0.06 + rim_ch_w * 0.5), 0.0, -0.152), (rim_ch_w, H + 0.12, 0.096))

    # 9D. Upper beveled perimeter deck aprons (z = -0.104..+0.038, inner face hugging 16x12 at hw/hh, zero N/S-E/W overlap!)
    rim_hi_w = tx - hw  # 0.50 (spans 6.00..6.50 / 8.00..8.50)
    bm_add_box(bm_metal, (0.0, +(hh + rim_hi_w * 0.5), -0.033), (tx * 2.0 - 0.12, rim_hi_w, 0.142), bevel=0.018)
    bm_add_box(bm_metal, (0.0, -(hh + rim_hi_w * 0.5), -0.033), (tx * 2.0 - 0.12, rim_hi_w, 0.142), bevel=0.018)
    bm_add_box(bm_metal, (+(hw + rim_hi_w * 0.5), 0.0, -0.033), (rim_hi_w, H, 0.142), bevel=0.018)
    bm_add_box(bm_metal, (-(hw + rim_hi_w * 0.5), 0.0, -0.033), (rim_hi_w, H, 0.142), bevel=0.018)

    # 4 Heavy armored chamfered corner bolsters (inner faces at +0.02 = 20mm clear of all 3 rim tiers; top cap +28mm proud!)
    for sx in (-1.0, +1.0):
        for sy in (-1.0, +1.0):
            cx_c = sx * (hw + 0.38)
            cy_c = sy * (hh + 0.38)
            bm_add_box(bm_iron, (cx_c, cy_c, -0.161), (0.72, 0.72, 0.438), bevel=0.036)
            bm_add_box(bm_metal, (cx_c, cy_c, +0.068), (0.52, 0.52, 0.036), bevel=0.010)

    # 9E. Chamfered Integrated NE Sculptural Plinth Outcrop (butts cleanly against North rim with zero overlap!)
    ne_pts_lo = [
        (+0.10, +6.68), (+7.45, +6.68), (+7.45, +8.26), (+6.95, +8.74),
        (+0.60, +8.74), (+0.10, +8.26),
    ]
    ne_pts_mid = [
        (+0.24, +6.47), (+7.31, +6.47), (+7.31, +8.14), (+6.85, +8.58),
        (+0.70, +8.58), (+0.24, +8.14),
    ]
    ne_pts_hi = [
        (+0.24, +6.50), (+7.31, +6.50), (+7.31, +8.14), (+6.85, +8.58),
        (+0.70, +8.58), (+0.24, +8.14),
    ]
    bm_add_prism(bm_metal, ne_pts_lo, SLAB_BOT_Z, -0.200, bevel=0.022)
    bm_add_prism(bm_iron, ne_pts_mid, -0.200, -0.104)
    bm_add_prism(bm_metal, ne_pts_hi, -0.104, +0.038, bevel=0.018)
    # Continuous glowing alternating Amber & Violet LED circuit around North, West & East edges of NE outcrop!
    ne_leds = [(+1.65, 1.85, "amber"), (+3.78, 2.05, "violet"), (+5.90, 1.85, "amber")]
    for lx, ln, kind in ne_leds:
        tgt = bm_amber if kind == "amber" else bm_violet
        bm_add_box(tgt, (lx, +8.595, -0.145), (ln, 0.068, 0.056), bevel=0.008)
    for bx_div in (+2.68, +4.88):
        bm_add_box(bm_iron, (bx_div, +8.62, -0.145), (0.22, 0.14, 0.120))
    # Side return LED strips on West (+0.225) & East (+7.325) flanks of the NE outcrop
    bm_add_box(bm_amber, (+0.225, +7.34, -0.145), (0.068, 1.32, 0.056), bevel=0.008)
    bm_add_box(bm_violet, (+7.325, +7.34, -0.145), (0.068, 1.32, 0.056), bevel=0.008)

    # 9F. Dual Alternating Glowing Warm-Amber (#f59e0b) & Cosmic-Violet (#a855f7) Recessed LED Bars!
    # Seated snugly in the exposed mid-plinth step (z = -0.145, proud at 8.53 / 6.53 above the 8.68 flare!)
    ns_segs = [
        (-5.70, 2.95, "amber"),
        (-1.90, 2.95, "violet"),
        (+1.90, 2.95, "amber"),
        (+5.70, 2.95, "violet"),
    ]
    for sy in (-1.0, +1.0):
        for lx, ln, kind in ns_segs:
            if sy > 0 and lx > 0.0:
                continue
            tgt = bm_amber if kind == "amber" else bm_violet
            bm_add_box(tgt, (lx, sy * (hh + 0.515), -0.145), (ln, 0.068, 0.056), bevel=0.008)
        for bx_div in (-3.80, 0.0, +3.80):
            if sy > 0 and bx_div > 0.1:
                continue
            bm_add_box(bm_iron, (bx_div, sy * (hh + 0.56), -0.145), (0.24, 0.14, 0.120))

    ew_segs = [
        (-3.65, 2.65, "violet"),
        (0.00, 2.65, "amber"),
        (+3.65, 2.65, "violet"),
    ]
    for sx in (-1.0, +1.0):
        for ly, ln, kind in ew_segs:
            eff_kind = kind if sx > 0 else ("amber" if kind == "violet" else "violet")
            tgt = bm_amber if eff_kind == "amber" else bm_violet
            bm_add_box(tgt, (sx * (hw + 0.515), ly, -0.145), (0.068, ln, 0.056), bevel=0.008)
        for by_div in (-1.82, +1.82):
            bm_add_box(bm_iron, (sx * (hw + 0.56), by_div, -0.145), (0.14, 0.24, 0.120))

    return [
        bm_to_obj(bm_metal, "Frame_FoundrySteel", mats["metal"], box_uv_scale=1.5),
        bm_to_obj(bm_iron, "Frame_GunmetalTrim", mats["gunmetal"]),
        bm_to_obj(bm_amber, "Frame_LedAmber", mats["glow_amber"]),
        bm_to_obj(bm_violet, "Frame_LedViolet", mats["glow_violet"]),
    ]


# ---------------------------------------------------------------------------
# Main Build + Dual Export + 4-Panel Studio Audit Sheet
# ---------------------------------------------------------------------------

def build_knowhere_diorama():
    clear_scene()
    mats = build_materials()

    all_objs = []
    # 1. Carved 16x12 Board Surface + Dark Mortar Sub-Floor
    all_objs.extend(build_knowhere_board_surface(mats))
    # 2. Recessed Starfield Nebula Void Chasm + Obsidian Walls + 4 Void Ladders
    all_objs.extend(build_void_chasm(mats))
    # 3. 3 Walkable Bridges (West Steel Grate + Center & East Translucent Crystalline)
    all_objs.extend(build_bridges(mats))
    # 4. NW & SE Elevated Bone-Grate Extraction Decks + 4 Sculpted Steel Staircases
    all_objs.extend(build_elevated_decks(mats))
    # 5. 2 Yellow Industrial Space Mining Tugs at (6,1) & (9,10)
    all_objs.extend(build_mining_tugs(mats))
    # 6. 2 Glowing Golden Neural-Fluid Extractor Vats at (3,2) & (12,9)
    all_objs.extend(build_extractor_vats(mats))
    # 7. 6 Colossal Bone Rib Pillars + Grand Non-Playable NE Celestial Spine & Ribcage Arch
    all_objs.extend(build_celestial_bones(mats))
    # 8. 12 Hindering Cover Tiles (Rim/Corner Barricades & Space Cargo Crates)
    all_objs.extend(build_hindering_cover(mats))
    # 9. 4 Warp Pad Bronze Bezels + 4 Armored Rim Backdrop Blast Walls
    all_objs.extend(build_warp_pads_and_walls(mats))
    # 10. Heavy Beveled Dark-Gunmetal Foundry Frame + Alternating Amber & Violet LED Bars
    all_objs.extend(build_perimeter_frame(mats))

    models_dir = os.path.join(SCRIPT_DIR, "..", "public", "models")
    mobile_dir = os.path.join(SCRIPT_DIR, "mobile_meshes")

    export_diorama_dual(
        "diorama_knowhere",
        all_objs,
        models_dir,
        mobile_dir,
        mobile_keep_exact_prefixes=(
            "Board_", "Bridge_", "Deck_", "Stairs_", "Frame_",
            "Warp_", "Tug_", "Vat_", "Cover_", "Chasm_", "Bone_",
        ),
        mobile_max_verts=29500,
    )

    # Print verified mobile JSON material-type vertex distribution
    import json
    from collections import Counter
    mob_json = os.path.join(mobile_dir, "diorama_knowhere.json")
    with open(mob_json, "r", encoding="utf-8") as f:
        mdata = json.load(f)
    mt_counts = Counter(mdata["col"][3::4])
    print(
        f"[KNOWHERE VERIFY] mobile vCount={mdata['vCount']} tCount={mdata['tCount']} "
        f"mat_types={dict(sorted(mt_counts.items()))}"
    )

    glb_path = os.path.join(models_dir, "diorama_knowhere.glb")
    audit_png = os.path.join(SCRIPT_DIR, "..", "qa-artifacts", "diorama_audit", "knowhere_audit.png")
    render_diorama_audit_sheet(glb_path, audit_png, W, H, sample_markers=AUDIT_MARKERS, models_dir=models_dir)


if __name__ == "__main__":
    build_knowhere_diorama()
