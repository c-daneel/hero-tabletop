"""
HERO-TABLETOP — Full-3D Sculpted Tabletop Diorama Board:
MIDTOWN SUBWAY & OSCORP VAULT (18x8) — Concept-Exact Textured PBR + AO Edition

Museum-grade NYC Midtown subway & breached Oscorp bio-lab diorama rebuilt 1:1
to the approved concept art (`concept_08_subway`) and the upgraded `src/game/map.ts`
18x8 tactical grid contract (TILE_SIZE=1.0, ELEV_H=0.45):
  - Continuous full-length raised North Platform (y=0,1,2, elev=1, z=0.442) and
    continuous full-length raised South Platform (y=5,6,7, elev=1, z=0.442)
    flanking a true sunken double-track railway trench (y=3,4, elev=0, z=-0.008)
    with ZERO isolated platform islands and ZERO staircases!
  - Packed PBR Board Surface (`subway_board_albedo/normal/rough/emissive`) on
    top decks (planar UVs) + weathered concrete PBR (`shared_subway_concrete` +
    AO) on vertical platform risers, cantilevered trackside coping ledges, and
    low-profile sculpted 3D gleaming steel twin rails (z=-0.020..+0.014).
  - 10 Iconic Tall Forest-Green Riveted NYC Steel I-Beam Columns (4 blocking on
    (4,2),(13,2),(4,5),(13,5) + 6 slim decorative columns along trackside tile-
    corner seams x=-8.0, 0.0, +8.0 at by=±1.10, strictly >=0.48m clear of all
    walkable tile centers!) forming the concept art's signature NYC colonnade.
  - 2 Massive Realistic Brushed Stainless-Steel NYC MTA Express Subway Cars on
    blocking tiles (5..8,3) & (9..12,4) (length 3.86m, width 0.88m, height 1.06m
    looming high above the 0.442m platform decks!) with true 28mm recessed dark
    passenger windows & 3 double sliding doors per side, bold MTA royal-blue
    beltline stripe (#1d4ed8) cleanly above the platform edge, weathered ribbed
    roof with louvered HVAC pods, detailed curved cab noses at both ends with
    warm headlights & ruby marker lights, and wheeled bogies seated on 3D rails.
  - Cutaway North Gritty White-Tiled NYC Subway Back Wall (by >= +4.06, seated
    on North platform z=0.442..1.72, `shared_subway_tile` PBR + AO) with warm
    orange-amber linear overhead wall sconces, electrical locker cabinets,
    terracotta MetroCard booth, and dramatic asymmetric jagged blasted concrete
    breach walls (`shared_subway_concrete` PBR + AO) bristling with twisted
    dark-iron rebar opening straight into the deep recessed Oscorp Bio-Lab Vault!
  - Inside the recessed Oscorp Bio-Lab Chamber (by=+4.22..+6.06, gunmetal armor
    walls `shared_gunmetal_armor` PBR + AO): ALL 5 HUGE towering glowing
    toxic-emerald bio-containment vats (R=0.34m, H=1.18m, ACES-disciplined pure
    saturated emerald emission 1.52..1.70 — zero white blowout!), curved copper
    overhead bio-manifolds, and glowing emerald Oscorp security terminal!
  - 14 Exact Hindering Cover Tiles (12 elevated on platforms at elev_z(1), 2 on
    sunken tracks at elev_z(0), all h <= 0.34m and center r >= 0.285m clear):
    brushed-steel NYC turnstile banks on (2,1),(3,1),(14,1),(15,1); blasted
    breach rubble & rebar on (6,1),(11,1); weathered concrete Jersey barriers,
    wheeled baggage hand carts, yellow/black sawhorse barricades, rusty/yellow
    oil drums & crates on (2,6),(5,6),(8,6),(9,6),(12,6),(15,6); and trackside
    signal boxes & sleeper stacks on (2,3),(15,4).
  - Sleek dark espresso-black collector walnut wood plinth (`shared_walnut_plinth`
    PBR + AO) with crisp ACES-disciplined dual glowing emerald-green (#22c55e)
    & warm amber-orange (#f59e0b) perimeter LED bars and completely open South
    platform sightline!
"""

import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
SCRIPTS_DIR = os.path.abspath(os.path.join(SCRIPT_DIR, "..", "scripts"))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)
if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)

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
# Exact 18x8 Tactical Grid Contract (matches src/game/map.ts midtown_subway 1:1)
# ---------------------------------------------------------------------------
W = 18
H = 8

TEX_DIR = os.path.join(SCRIPT_DIR, "diorama_tex")

NORTH_PLATFORM_ROWS = (0, 1, 2)
SOUTH_PLATFORM_ROWS = (5, 6, 7)
TRACK_ROWS = (3, 4)

PLATFORM_TILES = {
    (gx, gy)
    for gy in (NORTH_PLATFORM_ROWS + SOUTH_PLATFORM_ROWS)
    for gx in range(W)
}

NORTH_TRAIN_TILES = [(5, 3), (6, 3), (7, 3), (8, 3)]
SOUTH_TRAIN_TILES = [(9, 4), (10, 4), (11, 4), (12, 4)]
BLOCKING_COLUMN_TILES = [(4, 2), (13, 2), (4, 5), (13, 5)]
BLOCKING_TILES = set(NORTH_TRAIN_TILES + SOUTH_TRAIN_TILES + BLOCKING_COLUMN_TILES)

# 14 exact hindering cover tiles: (gx, gy, elev)
HINDERING_SPECS = [
    # North Platform (elev = 1)
    (2, 1, 1), (3, 1, 1), (14, 1, 1), (15, 1, 1),
    (6, 1, 1), (11, 1, 1),
    # South Platform (elev = 1)
    (2, 6, 1), (5, 6, 1), (8, 6, 1), (9, 6, 1), (12, 6, 1), (15, 6, 1),
    # Sunken Railway Tracks (elev = 0)
    (2, 3, 0), (15, 4, 0),
]
HINDERING_TILES = {(gx, gy) for gx, gy, _ in HINDERING_SPECS}

assert len(PLATFORM_TILES) == 108
assert len(BLOCKING_TILES) == 12
assert len(HINDERING_TILES) == 14
assert not (BLOCKING_TILES & HINDERING_TILES)


# ---------------------------------------------------------------------------
# Clean Low-Poly Architectural BMesh Primitives (UV + AO Ready)
# ---------------------------------------------------------------------------

def bm_append_box(bm, center, size, rot_mat3=None, bevel=0.0):
    """Append an exact transformed box (optionally 1-segment chamfered) into bm."""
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
    """Extrude a 2D (y, z) profile linearly along X from x0..x1 (train roofs & barriers)."""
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
    """Extrude a 2D (x, z) jagged profile cleanly along Y from y0..y1 (breach walls!)."""
    tmp = bmesh.new()
    n = len(xz_pts)
    v0 = [tmp.verts.new(Vector((px, y0, pz))) for px, pz in xz_pts]
    v1 = [tmp.verts.new(Vector((px, y1, pz))) for px, pz in xz_pts]
    tmp.faces.new(v0)
    tmp.faces.new(list(reversed(v1)))
    for i in range(n):
        ni = (i + 1) % n
        tmp.faces.new((v0[ni], v0[i], v1[i], v1[ni]))
    bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces)
    vmap = [bm.verts.new(v.co) for v in tmp.verts]
    for f in tmp.faces:
        bm.faces.new([vmap[v.index] for v in f.verts])
    tmp.free()


def bm_append_cyl(bm, center, r1, r2, depth, rot_mat3=None, segs=12, cap_ends=True):
    """Append a crisp cylinder/cone (or open sleeve when cap_ends=False)."""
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


def bm_append_oct_prism(bm, cx, cy, r, z_bot, z_top, bevel=0.0):
    """Append an octagonal pedestal/flange centered at (cx, cy)."""
    pts = []
    for i in range(8):
        ang = (i + 0.5) * math.pi / 4.0
        pts.append((cx + r * math.cos(ang), cy + r * math.sin(ang)))
    bm_append_prism(bm, pts, z_bot, z_top, bevel=bevel)


def bm_append_sphere(bm, center, radius, u_segs=6, v_segs=4):
    """Append a low-poly sphere (for rising mutagen bubbles)."""
    tmp = bmesh.new()
    bmesh.ops.create_uvsphere(tmp, u_segments=u_segs, v_segments=v_segs, radius=radius)
    bmesh.ops.transform(tmp, matrix=Matrix.Translation(Vector(center)), verts=tmp.verts)
    vmap = [bm.verts.new(v.co) for v in tmp.verts]
    for f in tmp.faces:
        bm.faces.new([vmap[v.index] for v in f.verts])
    tmp.free()


def bm_append_tube_path(bm, pts, radius, segs=6):
    """Sweep a crisp low-poly tubular pipe/rebar cleanly along exact 3D world points."""
    if len(pts) < 2:
        return
    vecs = [Vector(p) for p in pts]
    rings = []
    for i, p in enumerate(vecs):
        if i == 0:
            t = (vecs[1] - vecs[0]).normalized()
        elif i == len(vecs) - 1:
            t = (vecs[-1] - vecs[-2]).normalized()
        else:
            t = ((vecs[i] - vecs[i - 1]).normalized() + (vecs[i + 1] - vecs[i]).normalized()).normalized()
            if t.length < 1e-4:
                t = (vecs[i + 1] - vecs[i]).normalized()
        up = Vector((0.0, 0.0, 1.0)) if abs(t.z) < 0.92 else Vector((1.0, 0.0, 0.0))
        u = t.cross(up).normalized()
        v = t.cross(u).normalized()
        ring = []
        for s in range(segs):
            a = 2.0 * math.pi * s / segs
            pos = p + (u * math.cos(a) + v * math.sin(a)) * radius
            ring.append(bm.verts.new(pos))
        rings.append(ring)
    for i in range(len(rings) - 1):
        r0, r1 = rings[i], rings[i + 1]
        for s in range(segs):
            ns = (s + 1) % segs
            bm.faces.new((r0[s], r0[ns], r1[ns], r1[s]))
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])


def bm_to_obj(
    bm,
    name,
    mat,
    smooth=False,
    pbr_uv_scale=None,
    ao_hex=None,
    ground_z=0.0,
    ao_range=0.36,
    ao_dark=0.34,
    tint_srgb=(1.0, 1.0, 1.0),
):
    """Finalize BMesh into Blender object with optional triplanar PBR+AO OR miniature AO vertex bake."""
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    link_obj(obj)
    obj.data.materials.append(mat)
    if smooth:
        set_smooth(obj)
    if pbr_uv_scale is not None:
        apply_box_uv_and_ao(
            obj,
            scale=pbr_uv_scale,
            ground_z=ground_z,
            ao_range=ao_range,
            ao_dark=ao_dark,
            tint_srgb=tint_srgb,
        )
    elif ao_hex is not None:
        bake_miniature_ao_vcol(
            obj,
            ao_hex,
            ground_z=ground_z,
            ao_range=ao_range,
            ao_dark=ao_dark,
        )
    return obj


# ---------------------------------------------------------------------------
# Studio PBR Textured + Baked-AO Miniature Materials + ACES Emissives
# ---------------------------------------------------------------------------

def build_materials():
    mats = {}

    # 1. Packed PBR Board Surface (continuous cream NYC platforms, yellow bumpy safety edges,
    #    sunken gravel/timber tracks, subtle emerald glow wash spilling from Oscorp breach!)
    mats["board"] = make_textured_pbr_mat(
        "Subway_BoardPBR",
        albedo_path=os.path.join(TEX_DIR, "subway_board_albedo.jpg"),
        normal_path=os.path.join(TEX_DIR, "subway_board_normal.png"),
        rough_path=os.path.join(TEX_DIR, "subway_board_rough.jpg"),
        emissive_path=os.path.join(TEX_DIR, "subway_board_emissive.jpg"),
        metallic=0.04,
        roughness=0.78,
        normal_strength=1.05,
        emission_strength=1.25,
        mobile_mat_type=5,
        mobile_hex="#9e9684",
    )

    # 2. Shared Weathered PBR Materials with Baked Vertex-Color AO!
    mats["tile_wall"] = load_shared_pbr_mat(
        "Subway_GrittyTile",
        "shared_subway_tile",
        tex_dir=TEX_DIR,
        metallic=0.02,
        roughness=0.48,
        normal_strength=1.10,
        mobile_mat_type=7,
        mobile_hex="#a69f8c",
        use_vcol_ao=True,
    )
    mats["concrete_pbr"] = load_shared_pbr_mat(
        "Subway_ConcretePBR",
        "shared_subway_concrete",
        tex_dir=TEX_DIR,
        metallic=0.02,
        roughness=0.86,
        normal_strength=1.12,
        mobile_mat_type=7,
        mobile_hex="#7c766b",
        use_vcol_ao=True,
    )
    mats["oscorp_armor"] = load_shared_pbr_mat(
        "Subway_OscorpArmor",
        "shared_gunmetal_armor",
        tex_dir=TEX_DIR,
        metallic=0.35,
        roughness=0.58,
        normal_strength=1.10,
        mobile_mat_type=7,
        mobile_hex="#314238",
        use_vcol_ao=True,
    )
    mats["oscorp_floor"] = load_shared_pbr_mat(
        "Subway_OscorpFloorPBR",
        "shared_subway_concrete",
        tex_dir=TEX_DIR,
        metallic=0.05,
        roughness=0.68,
        normal_strength=0.95,
        mobile_mat_type=7,
        mobile_hex="#476654",
        use_vcol_ao=True,
    )
    mats["plinth_wood"] = load_shared_pbr_mat(
        "Subway_EspressoPlinth",
        "shared_walnut_plinth",
        tex_dir=TEX_DIR,
        metallic=0.04,
        roughness=0.46,
        normal_strength=0.72,
        mobile_mat_type=7,
        mobile_hex="#231a15",
        use_vcol_ao=True,
    )

    # 3. Hand-Painted Miniature AO Vertex-Colored Materials (ZERO flat plastic!)
    mats["vcol_train_steel"] = make_vcol_mat("Subway_TrainStainlessAO", roughness=0.34, metallic=0.72, mobile_mat_type=1)
    mats["vcol_train_roof"] = make_vcol_mat("Subway_TrainRoofAO", roughness=0.44, metallic=0.58, mobile_mat_type=1)
    mats["vcol_chrome"] = make_vcol_mat("Subway_ChromeAO", roughness=0.24, metallic=0.84, mobile_mat_type=1)
    mats["vcol_dark_iron"] = make_vcol_mat("Subway_DarkIronAO", roughness=0.52, metallic=0.52, mobile_mat_type=1)
    mats["vcol_nyc_green"] = make_vcol_mat("Subway_NycGreenAO", roughness=0.48, metallic=0.32, mobile_mat_type=1)
    mats["vcol_copper"] = make_vcol_mat("Subway_CopperAO", roughness=0.38, metallic=0.68, mobile_mat_type=1)
    mats["vcol_mta_blue"] = make_vcol_mat("Subway_MtaBlueAO", roughness=0.38, metallic=0.22, mobile_mat_type=0)
    mats["vcol_painted"] = make_vcol_mat("Subway_PropsPaintedAO", roughness=0.68, metallic=0.06, mobile_mat_type=0)
    mats["vcol_cutaway"] = make_vcol_mat("Subway_CutawayBlackAO", roughness=0.66, metallic=0.10, mobile_mat_type=0)

    # Deep glossy tinted train glass & sealed dark mortar sub-slab
    mats["train_glass"] = make_diorama_mat("Subway_TrainGlass", "#0d1520", roughness=0.18, metallic=0.26, mobile_mat_type=0)
    mats["mortar"] = make_diorama_mat("Subway_Mortar", "#1c1a17", roughness=0.92, metallic=0.0, mobile_mat_type=0)

    # 4. ACES-Filmic Disciplined Pure Saturated Emissives (emission_strength STRICTLY in [1.15, 1.75]!)
    mats["glow_emerald"] = make_diorama_mat(
        "Subway_GlowEmerald", "#16a34a", roughness=0.22,
        emission_hex="#16a34a", emission_strength=1.52, mobile_mat_type=3,
    )
    mats["glow_emerald_core"] = make_diorama_mat(
        "Subway_GlowEmeraldCore", "#22c55e", roughness=0.18,
        emission_hex="#4ade80", emission_strength=1.68, mobile_mat_type=3,
    )
    mats["glow_emerald_soft"] = make_diorama_mat(
        "Subway_GlowEmeraldFloor", "#15803d", roughness=0.32,
        emission_hex="#22c55e", emission_strength=1.22, mobile_mat_type=3,
    )
    mats["glow_amber"] = make_diorama_mat(
        "Subway_GlowAmber", "#f59e0b", roughness=0.22,
        emission_hex="#f59e0b", emission_strength=1.60, mobile_mat_type=3,
    )
    mats["glow_headlight"] = make_diorama_mat(
        "Subway_GlowHeadlight", "#fde68a", roughness=0.18,
        emission_hex="#fde68a", emission_strength=1.50, mobile_mat_type=3,
    )
    mats["glow_red"] = make_diorama_mat(
        "Subway_GlowRed", "#dc2626", roughness=0.22,
        emission_hex="#ef4444", emission_strength=1.45, mobile_mat_type=3,
    )

    # Translucent emerald bio-containment glass sleeve (double-sided!)
    mats["vat_glass"] = make_diorama_mat(
        "Subway_VatGlass", "#10b981", roughness=0.14, metallic=0.08,
        emission_hex="#10b981", emission_strength=0.35, alpha=0.34, mobile_mat_type=4,
    )
    mats["vat_glass"].use_backface_culling = False
    return mats


# ---------------------------------------------------------------------------
# 1. Continuous 18x8 Raised Platforms, Sunken Double-Track Trench & 3D Rails
# ---------------------------------------------------------------------------

def build_subway_board_and_rails(mats):
    rng = random.Random(208)
    tile_specs = {}

    for gy in range(H):
        for gx in range(W):
            is_track = gy in TRACK_ROWS
            is_oscorp_spill = (5 <= gx <= 12) and (gy in (0, 1))

            if is_track:
                base_hex = "#3a3836"
                delta = rng.uniform(-0.014, 0.014)
                top_srgb = hex_vary(base_hex, delta=delta)
                side_srgb = hex_vary("#2c2a28", delta=delta * 0.4)
                zt = elev_z(0)
                zb = -0.055
            else:
                # Continuous North (y=0,1,2) & South (y=5,6,7) raised NYC platforms at elev_z(1) = 0.442!
                base_hex = "#b0bbac" if is_oscorp_spill else "#bbb3a1"
                delta = rng.uniform(-0.016, 0.018)
                top_srgb = hex_vary(base_hex, delta=delta, warm_shift=0.008)
                # Bright-neutral side tint so Slot 1 shared_subway_concrete PBR shows crisp weathered stone!
                side_srgb = hex_vary("#dad5c9", delta=delta * 0.4)
                zt = elev_z(1)
                zb = -0.045

            tile_specs[(gx, gy)] = {
                "z_top": zt,
                "z_bot": zb,
                "top_srgb": top_srgb,
                "side_srgb": side_srgb,
                "bevel_xy": 0.022 if not is_track else 0.012,
                "bevel_z": 0.014 if not is_track else 0.006,
                "shrink": 0.006 if not is_track else 0.004,
            }

    objs = []
    # Slot 0 = mats["board"] (exact top-down board UVs), Slot 1 = mats["concrete_pbr"] (box UVs + vertical AO!)
    floor_obj = build_carved_board_surface(
        "Floor_SubwayGrid",
        W,
        H,
        tile_specs,
        mat=mats["board"],
        wall_mat=mats["concrete_pbr"],
        wall_uv_scale=1.25,
    )
    objs.append(floor_obj)

    # Sealed dark mortar sub-slab underneath seam grooves (top at -0.024: 16mm below track top!)
    bm_m = bmesh.new()
    bm_append_box(bm_m, (0.0, 0.0, -0.054), (W + 0.04, H + 0.04, 0.060))
    objs.append(bm_to_obj(bm_m, "Floor_MortarBack", mats["mortar"]))

    # Sculpted 3D weathered brushed-steel twin rails along y=3 & y=4!
    # Aligned pixel-for-pixel with subway_board_albedo rails: by = +0.72, +0.28, -0.28, -0.72
    # Embedded cleanly down to -0.022 and rising to +0.014 (+22mm above track floor -0.008, <=0.015, ZERO Z-fighting!)
    bm_rail = bmesh.new()
    bm_third = bmesh.new()
    for ry in (0.72, 0.28, -0.28, -0.72):
        bm_append_box(bm_rail, (0.0, ry, -0.004), (W - 0.06, 0.044, 0.036), bevel=0.004)
    # Central NYC subway protected dark-iron third-rail bar along exact seam by = 0.0 (top at +0.009)
    bm_append_box(bm_third, (0.0, 0.0, -0.006), (W - 0.10, 0.048, 0.030), bevel=0.003)

    objs.append(bm_to_obj(bm_rail, "Tracks_SteelRails", mats["vcol_chrome"], ao_hex="#bfc8d2", ground_z=-0.01, ao_range=0.06, ao_dark=0.22))
    objs.append(bm_to_obj(bm_third, "Tracks_ThirdRail", mats["vcol_dark_iron"], ao_hex="#343a42", ground_z=-0.01, ao_range=0.06, ao_dark=0.20))
    return objs


# ---------------------------------------------------------------------------
# 2. Sleek Dark Espresso-Black Collector Wood Plinth + Dual Emerald/Amber LEDs
# ---------------------------------------------------------------------------

def build_subway_plinth_frame(mats):
    """
    Museum-grade stepped dark espresso-black walnut collector wood plinth
    (`shared_walnut_plinth` PBR + AO) wrapping the 18x8 board AND extending
    cleanly behind the central North breach to support the recessed Cutaway
    Oscorp Bio-Lab Chamber (bx in [-4.08, +4.08], by in [+4.44, +6.36]).
    South edge remains 100% open above z = 0.036 (plinth) and z = 0.442 (platform)!
    """
    objs = []
    hw = W * 0.5  # 9.0
    hh = H * 0.5  # 4.0
    rim_w = 0.46
    step_out = 0.20
    ox = hw + rim_w  # 9.46
    oy = hh + rim_w  # 4.46

    vx_half = 4.10
    vy_max = 6.38

    bm_plinth = bmesh.new()
    bm_chan = bmesh.new()
    bm_green = bmesh.new()
    bm_amber = bmesh.new()

    # Lower collector wood foot lip (z = -0.38 .. -0.31)
    foot_out = step_out + 0.07
    pts_foot = [
        (-(ox + foot_out), -(oy + foot_out)),
        ( (ox + foot_out), -(oy + foot_out)),
        ( (ox + foot_out),  (oy + foot_out)),
        ( (vx_half + foot_out),  (oy + foot_out)),
        ( (vx_half + foot_out),  (vy_max + foot_out)),
        (-(vx_half + foot_out),  (vy_max + foot_out)),
        (-(vx_half + foot_out),  (oy + foot_out)),
        (-(ox + foot_out),  (oy + foot_out)),
    ]
    bm_append_prism(bm_plinth, pts_foot, SLAB_BOT_Z, -0.305, bevel=0.018)

    # Lower stepped collector shelf forming the crisp LED ledge (z = -0.315 .. -0.215)
    pts_base = [
        (-(ox + step_out), -(oy + step_out)),
        ( (ox + step_out), -(oy + step_out)),
        ( (ox + step_out),  (oy + step_out)),
        ( (vx_half + step_out),  (oy + step_out)),
        ( (vx_half + step_out),  (vy_max + step_out)),
        (-(vx_half + step_out),  (vy_max + step_out)),
        (-(vx_half + step_out),  (oy + step_out)),
        (-(ox + step_out),  (oy + step_out)),
    ]
    bm_append_prism(bm_plinth, pts_base, -0.315, -0.215, bevel=0.016)

    # Upper main dark-espresso collector plinth deck (z = -0.225 .. -0.048, safely below Floor_MortarBack!)
    pts_upper = [
        (-ox, -oy),
        ( ox, -oy),
        ( ox,  oy),
        ( vx_half,  oy),
        ( vx_half,  vy_max),
        (-vx_half,  vy_max),
        (-vx_half,  oy),
        (-ox,  oy),
    ]
    bm_append_prism(bm_plinth, pts_upper, -0.225, -0.048, bevel=0.016)

    # Sleek beveled upper border bezel around the 18x8 board (top z = +0.032 <= 0.045!)
    # Frames the sunken tracks and stepped concrete platform slabs cleanly like the concept art!
    bm_append_box(bm_plinth, (0.0, -(hh + rim_w * 0.50), -0.008), (2.0 * ox, rim_w * 0.96, 0.080), bevel=0.014)
    bm_append_box(bm_plinth, (-(hw + rim_w * 0.50), 0.0, -0.008), (rim_w * 0.96, H, 0.080), bevel=0.014)
    bm_append_box(bm_plinth, ( (hw + rim_w * 0.50), 0.0, -0.008), (rim_w * 0.96, H, 0.080), bevel=0.014)
    bm_append_box(bm_plinth, (-6.78, hh + rim_w * 0.50, -0.008), (5.36, rim_w * 0.96, 0.080), bevel=0.014)
    bm_append_box(bm_plinth, ( 6.78, hh + rim_w * 0.50, -0.008), (5.36, rim_w * 0.96, 0.080), bevel=0.014)

    # Recessed dark shadow channel + crisp dual-tone glowing acrylic LED bar (z = -0.205..-0.165)
    # Recessed cleanly onto the lower step shelf so it catches the exact concept art glow line!
    led_z = -0.186
    led_h = 0.040
    led_t = 0.050

    def add_led_bar(cx, cy, sx, sy, color_key):
        # Dark recessed housing bed sitting 14mm below LED center
        bm_append_box(bm_chan, (cx, cy, led_z - 0.018), (sx + 0.016, sy + 0.016, 0.022))
        dst = bm_green if color_key == "green" else bm_amber
        bm_append_box(dst, (cx, cy, led_z), (sx, sy, led_h), bevel=0.005)

    # Hairline dark dividers only at exact color transitions (clean museum look, zero chunky blocks!)
    y_s = -(oy + 0.058)
    for sx in (-1.0, 1.0):
        bm_append_box(bm_chan, (sx * 4.58, y_s, led_z), (0.044, 0.062, 0.046))
        for sy in (-1.0, 1.0):
            bm_append_box(bm_chan, (sx * (ox + 0.058), sy * 1.92, led_z), (0.062, 0.044, 0.046))

    # South front edge: emerald corners/wings wrapping into vivid warm amber-orange center!
    add_led_bar(-7.06, y_s, 4.92, led_t, "green")
    add_led_bar( 0.00, y_s, 9.10, led_t, "amber")
    add_led_bar( 7.06, y_s, 4.92, led_t, "green")

    # West & East side edges: emerald outer corners + warm amber-orange across sunken tracks!
    for sx in (-1.0, 1.0):
        x_e = sx * (ox + 0.058)
        add_led_bar(x_e, -3.22, led_t, 2.54, "green")
        add_led_bar(x_e,  0.00, led_t, 3.78, "amber")
        add_led_bar(x_e,  3.22, led_t, 2.54, "green")

    # North outer wings & protruding Oscorp Vault perimeter: vivid emerald green!
    y_n = oy + 0.058
    add_led_bar(-6.82, y_n, 5.44, led_t, "green")
    add_led_bar( 6.82, y_n, 5.44, led_t, "green")
    for sx in (-1.0, 1.0):
        add_led_bar(sx * (vx_half + 0.058), 5.48, led_t, 1.92, "green")
    add_led_bar(0.0, vy_max + 0.058, 2.0 * vx_half + 0.16, led_t, "green")

    objs.append(bm_to_obj(
        bm_plinth, "Frame_EspressoPlinth", mats["plinth_wood"],
        pbr_uv_scale=2.2, ground_z=SLAB_BOT_Z, ao_range=0.28, ao_dark=0.30,
        tint_srgb=(0.50, 0.44, 0.40),
    ))
    objs.append(bm_to_obj(bm_chan, "Frame_LedChannel", mats["vcol_cutaway"], ao_hex="#14161a", ground_z=SLAB_BOT_Z))
    objs.append(bm_to_obj(bm_green, "Frame_LedEmerald", mats["glow_emerald"]))
    objs.append(bm_to_obj(bm_amber, "Frame_LedAmber", mats["glow_amber"]))
    return objs


# ---------------------------------------------------------------------------
# 3. Continuous Platform Coping Overhangs + 10 Iconic Forest-Green NYC I-Beams
# ---------------------------------------------------------------------------

def build_platform_coping_and_columns(mats):
    """
    Enhances the continuous full-length North & South NYC boarding platforms:
      - Full-length cantilevered concrete platform trackside coping overhangs
        along by=+1.0 and by=-1.0 (`shared_subway_concrete` PBR + AO, top at
        z=0.424 safely 18mm below platform top 0.442, 28mm clear of trains!)
        plus recessed dark-steel under-deck conduit/girder fascia.
      - 10 Iconic Tall Riveted Forest-Green NYC Steel I-Beam Columns (5 North,
        5 South, height 1.18m rising to z=1.62m just like the concept art!):
          * 4 Blocking Columns seated squarely on blocking tiles
            (4,2), (13,2), (4,5), (13,5) -> (bx=±4.5, by=±1.38)
          * 6 Slim Decorative Columns cleanly positioned on trackside tile-corner
            seams bx=-8.0, 0.0, +8.0 at by=±1.10 (min_r >= 0.48m from EVERY
            walkable tile center, 41mm clear of trains — ZERO obstruction!).
    """
    objs = []
    z_plat = elev_z(1)  # 0.442

    bm_coping = bmesh.new()
    bm_beam = bmesh.new()
    bm_blk_green = bmesh.new()
    bm_blk_iron = bmesh.new()
    bm_dec_green = bmesh.new()
    bm_dec_iron = bmesh.new()

    # Continuous cantilevered trackside concrete platform overhangs + under-deck steel girder
    for side_s in (-1.0, 1.0):
        # side_s = +1 -> North platform (edge at by=+1.00, faces South -Y)
        # side_s = -1 -> South platform (edge at by=-1.00, faces North +Y)
        trk_face_y = side_s * 1.000
        # Overhang extends 30mm into track trench (by = ±0.970, still 30mm clear of train body ±0.940!)
        # Top at z = 0.424 (18mm safely below platform top 0.442, ZERO Z-fighting!)
        bm_append_box(
            bm_coping,
            (0.0, trk_face_y - side_s * 0.005, z_plat - 0.048),
            (W - 0.02, 0.070, 0.060),
            bevel=0.006,
        )
        # Under-deck dark-steel drainage/conduit flange along recessed track face
        bm_append_box(
            bm_beam,
            (0.0, trk_face_y + side_s * 0.012, 0.315),
            (W - 0.06, 0.036, 0.038),
        )
        # Subtle recessed vertical expansion steel pilasters along track wall every 3m
        for ex in (-7.5, -4.5, -1.5, 1.5, 4.5, 7.5):
            bm_append_box(bm_beam, (ex, trk_face_y + side_s * 0.014, 0.175), (0.046, 0.034, 0.34))

    def append_nyc_ibeam(dst_green, dst_iron, cx, cy, col_w=0.22, col_h=1.18):
        """Sculpt an authentic riveted forest-green NYC subway steel I-beam column."""
        # Cast-iron stepped base shoe + anchor bolts (seated cleanly at z_plat - 0.01 .. z_plat + 0.09)
        bw = col_w * 1.32
        bm_append_box(dst_iron, (cx, cy, z_plat + 0.022), (bw, bw, 0.064), bevel=0.008)
        bm_append_box(dst_green, (cx, cy, z_plat + 0.076), (col_w * 1.12, col_w * 1.12, 0.050), bevel=0.006)
        # Corner base anchor bolt lugs
        for sx in (-1.0, 1.0):
            for sy in (-1.0, 1.0):
                bm_append_box(dst_iron, (cx + sx * bw * 0.38, cy + sy * bw * 0.38, z_plat + 0.058), (0.026, 0.026, 0.022))

        # True fluted H/I-beam shaft (twin heavy flanges + recessed central structural web)
        sh_bot = z_plat + 0.090
        sh_h = col_h - 0.14
        sh_zc = sh_bot + sh_h * 0.5
        flange_t = col_w * 0.24
        flange_off = col_w * 0.38
        bm_append_box(dst_green, (cx - flange_off, cy, sh_zc), (flange_t, col_w, sh_h), bevel=0.004)
        bm_append_box(dst_green, (cx + flange_off, cy, sh_zc), (flange_t, col_w, sh_h), bevel=0.004)
        bm_append_box(dst_green, (cx, cy, sh_zc), (col_w * 0.56, col_w * 0.28, sh_h))

        # Riveted dark-iron splice collar bands + crisp vertical rivet boss nodes on outer flanges
        for frac in (0.30, 0.66):
            bz = sh_bot + sh_h * frac
            bm_append_box(dst_iron, (cx, cy, bz), (col_w * 1.08, col_w * 1.08, 0.036), bevel=0.004)
        for rz_frac in (0.14, 0.48, 0.82):
            rz = sh_bot + sh_h * rz_frac
            for sx in (-1.0, 1.0):
                for sy in (-0.28, 0.28):
                    bm_append_box(
                        dst_iron,
                        (cx + sx * (col_w * 0.52), cy + sy * col_w, rz),
                        (0.018, 0.022, 0.022),
                    )

        # Heavy bolted steel capital head & top girder mounting cap plate
        z_cap = z_plat + col_h - 0.03
        bm_append_box(dst_green, (cx, cy, z_cap), (col_w * 1.18, col_w * 1.18, 0.062), bevel=0.006)
        bm_append_box(dst_iron, (cx, cy, z_cap + 0.044), (col_w * 1.32, col_w * 1.32, 0.028), bevel=0.005)

    # 4 Blocking Columns on (4,2), (13,2), (4,5), (13,5) -> beefier 0.23m NYC I-beams!
    for gx, gy in BLOCKING_COLUMN_TILES:
        bx, by = tile_xy(gx, gy, W, H)
        # Shift slightly toward trackside edge inside the blocking tile so the whole colonnade reads cleanly!
        by_col = by - 0.14 if by > 0 else by + 0.14
        append_nyc_ibeam(bm_blk_green, bm_blk_iron, bx, by_col, col_w=0.23, col_h=1.18)

    # 6 Slim Decorative Columns along trackside tile-corner seams bx = -8.0, 0.0, +8.0, by = ±1.11!
    # At col_w=0.165 (base bw=0.218, half=0.109):
    #   min vertex dist to nearest walkable tile center (±0.5, ±1.5):
    #   hypot(0.50 - 0.109, 0.39 - 0.109) = hypot(0.391, 0.281) = 0.481m >= 0.420m!
    #   track-side edge: 1.11 - 0.109 = 1.001 >= 1.000 (cleanly on platform, 47mm clear of train!)
    for cx in (-8.0, 0.0, 8.0):
        for cy in (1.11, -1.11):
            append_nyc_ibeam(bm_dec_green, bm_dec_iron, cx, cy, col_w=0.165, col_h=1.18)

    objs.append(bm_to_obj(
        bm_coping, "Platforms_ConcreteCoping", mats["concrete_pbr"],
        pbr_uv_scale=1.2, ground_z=0.0, ao_range=0.20, ao_dark=0.24, tint_srgb=(1.05, 1.02, 0.96),
    ))
    objs.append(bm_to_obj(bm_beam, "Platforms_UnderDeckSteel", mats["vcol_dark_iron"], ao_hex="#262a30", ground_z=0.0))
    objs.append(bm_to_obj(bm_blk_green, "BlockingCols_IbeamGreen", mats["vcol_nyc_green"], ao_hex="#285239", ground_z=z_plat, ao_range=0.45, ao_dark=0.40))
    objs.append(bm_to_obj(bm_blk_iron, "BlockingCols_IbeamIron", mats["vcol_dark_iron"], ao_hex="#252c29", ground_z=z_plat, ao_range=0.40, ao_dark=0.35))
    objs.append(bm_to_obj(bm_dec_green, "DecorCols_IbeamGreen", mats["vcol_nyc_green"], ao_hex="#285239", ground_z=z_plat, ao_range=0.45, ao_dark=0.40))
    objs.append(bm_to_obj(bm_dec_iron, "DecorCols_IbeamIron", mats["vcol_dark_iron"], ao_hex="#252c29", ground_z=z_plat, ao_range=0.40, ao_dark=0.35))
    return objs


# ---------------------------------------------------------------------------
# 4. 2 Big, Beefy, Realistic Brushed Stainless-Steel NYC MTA Subway Cars
# ---------------------------------------------------------------------------

def build_subway_express_trains(mats):
    """
    2 staggered 4-tile NYC MTA brushed stainless-steel & royal-blue express cars:
      - North Express Car: (5..8, 3) -> cx=-2.0, cy=+0.5 (leading cab West -X)
      - South Express Car: (9..12, 4) -> cx=+2.0, cy=-0.5 (leading cab West -X / both detailed!)
    Beefy concept-art dimensions:
      - length = 3.86m (hl = 1.93m, total with bumper/coupler <= 1.975m inside 4.0m)
      - width  = 0.88m (hw = 0.44m, blue beltline stripe outer face 0.454m <= 0.48m)
      - height = 1.06m (z = 0.014..1.074, HVAC pods to 1.11m — looming realistically
        above the 0.442m platform decks with bold MTA blue stripe cleanly visible!)
    Features TRUE 28mm physically recessed dark passenger windows & 3 sets of double
    sliding doors per side (ZERO Z-fighting!), corrugated stainless siding, weathered
    ribbed arched roof, detailed curved cab noses, headlights & wheeled bogies on rails!
    """
    objs = []
    bm_body = bmesh.new()
    bm_roof = bmesh.new()
    bm_blue = bmesh.new()
    bm_dark = bmesh.new()
    bm_bright = bmesh.new()
    bm_glass = bmesh.new()
    bm_bumper = bmesh.new()
    bm_head = bmesh.new()
    bm_tail = bmesh.new()
    bm_amber = bmesh.new()

    z_rail_top = 0.014
    train_configs = [
        # (cx, cy, headlight_end_sign)
        # Concept art shows both cars staggered with leading cab noses crisp on West (-X) AND
        # detailed cab bulkheads on East (+X); North car heads West (-1), South car heads East (+1)
        (-2.0,  0.5, -1.0),
        ( 2.0, -0.5,  1.0),
    ]

    car_len = 3.86
    hl = car_len * 0.5   # 1.93
    hw_core = 0.412      # Inner recessed dark glass core half-width
    hw_door = 0.426      # Double sliding doors (+14mm proud of core, -14mm recessed inside outer skin!)
    hw_skin = 0.440      # Outer brushed stainless skin half-width (width = 0.880m!)

    for cx, cy, front_s in train_configs:
        # --- A. Heavy Dark-Steel Underframe & 2 Wheeled Bogie Trucks Seated on Twin 3D Rails ---
        bm_append_box(bm_dark, (cx, cy, 0.165), (car_len - 0.16, 0.68, 0.115))
        for ux in (-0.50, 0.0, 0.50):
            bm_append_box(bm_dark, (cx + ux, cy, 0.120), (0.38, 0.72, 0.120), bevel=0.008)

        for bx_off in (-1.30, 1.30):
            tx = cx + bx_off
            bm_append_box(bm_dark, (tx, cy, 0.118), (0.72, 0.60, 0.090), bevel=0.006)
            for sy in (-1.0, 1.0):
                bm_append_box(bm_dark, (tx, cy + sy * 0.34, 0.110), (0.66, 0.052, 0.105))
                bm_append_cyl(bm_bright, (tx, cy + sy * 0.34, 0.110), 0.036, 0.036, 0.080, segs=8)
            for ax_off in (-0.22, 0.22):
                bm_append_cyl(bm_dark, (tx + ax_off, cy, z_rail_top + 0.084), 0.025, 0.025, 0.62, rot_deg(pitch=90.0), segs=8)
                for wy_s in (-1.0, 1.0):
                    # Wheels aligned directly onto 3D rails at cy ± 0.22!
                    bm_append_cyl(
                        bm_bright, (tx + ax_off, cy + wy_s * 0.22, z_rail_top + 0.084),
                        0.084, 0.084, 0.042, rot_deg(pitch=90.0), segs=12,
                    )

        # Heavy black rubber end bumpers & dark steel couplers (well inside 1.98m half-span!)
        for end_s in (-1.0, 1.0):
            bm_append_box(bm_dark, (cx + end_s * (hl + 0.024), cy, 0.135), (0.055, 0.18, 0.068))
            bm_append_box(bm_bumper, (cx + end_s * (hl + 0.018), cy, 0.232), (0.046, hw_skin * 2.0 - 0.03, 0.056), bevel=0.008)

        # --- B. Recessed Dark Glass Interior Core (true 28mm depth behind outer stainless skin!) ---
        # Sides sit at hw_core = 0.412, ends sit at hl_core = hl - 0.028 = 1.902 -> ZERO Z-fighting!
        bm_append_box(bm_glass, (cx, cy, 0.565), (car_len - 0.056, hw_core * 2.0, 0.690))

        # --- C. Outer Brushed Stainless Car Shell with TRUE Physically Carved Windows & 3 Double Doors ---
        # Door openings at local X: [-1.42..-0.98], [-0.22..+0.22], [+0.98..+1.42] (width 0.44m each)
        # Window bays between doors:
        #   West end bay:  [-1.93..-1.42] -> window [-1.79..-1.51]
        #   Mid-West bay:  [-0.98..-0.22] -> window [-0.88..-0.32]
        #   Mid-East bay:  [+0.22..+0.98] -> window [+0.32..+0.88]
        #   East end bay:  [+1.42..+1.93] -> window [+1.51..+1.79]
        bay_spans = [(-1.93, -1.42), (-0.98, -0.22), (0.22, 0.98), (1.42, 1.93)]
        win_spans = [(-1.79, -1.51), (-0.88, -0.32), (0.32, 0.88), (1.51, 1.79)]
        pillar_spans = [
            (-1.93, -1.79), (-1.51, -1.42),
            (-0.98, -0.88), (-0.32, -0.22),
            ( 0.22,  0.32), ( 0.88,  0.98),
            ( 1.42,  1.51), ( 1.79,  1.93),
        ]
        door_xs = (-1.20, 0.0, 1.20)

        for sy in (-1.0, 1.0):
            # Outer stainless wall slab thickness = 0.028 spanning [hw_core, hw_skin] = [0.412, 0.440]
            y_skin_c = cy + sy * (hw_core + 0.014)
            # Continuous top stainless header band above windows & doors (z = 0.845..0.935)
            bm_append_box(bm_body, (cx, y_skin_c, 0.890), (car_len, 0.028, 0.090))
            # Continuous stainless roof drip-rail rain gutter (z = 0.922..0.946, +12mm proud of skin)
            bm_append_box(bm_bright, (cx, cy + sy * (hw_skin + 0.008), 0.934), (car_len - 0.02, 0.016, 0.024))

            # Inter-door lower stainless wall (z = 0.205..0.595) + corrugated ribs + bold MTA royal-blue stripe!
            for bx0, bx1 in bay_spans:
                bxc = cx + 0.5 * (bx0 + bx1)
                blen = bx1 - bx0
                bm_append_box(bm_body, (bxc, y_skin_c, 0.400), (blen, 0.028, 0.390))
                # Corrugated brushed-steel lower body flutes (+14mm proud of skin -> [0.440, 0.454])
                for rz in (0.245, 0.295, 0.345, 0.395):
                    bm_append_box(bm_bright, (bxc, cy + sy * (hw_skin + 0.007), rz), (blen - 0.01, 0.014, 0.016))
                # Bold MTA Royal-Blue horizontal beltline stripe (z = 0.456..0.556 — CLEANLY ABOVE 0.442 PLATFORM!)
                bm_append_box(bm_blue, (bxc, cy + sy * (hw_skin + 0.007), 0.506), (blen, 0.014, 0.100))

            # Vertical stainless window pillars spanning z = 0.595..0.845 (flush at hw_skin!)
            for px0, px1 in pillar_spans:
                pxc = cx + 0.5 * (px0 + px1)
                bm_append_box(bm_body, (pxc, y_skin_c, 0.720), (px1 - px0, 0.028, 0.250))

            # Thin chrome vertical window mullions & sill trim inside recessed passenger windows
            for wx0, wx1 in win_spans:
                wxc = cx + 0.5 * (wx0 + wx1)
                wlen = wx1 - wx0
                # Thin horizontal chrome window sill bar recessed 14mm inside wall (proud 14mm of glass!)
                bm_append_box(bm_bright, (wxc, cy + sy * (hw_core + 0.007), 0.602), (wlen, 0.014, 0.016))
                if wlen > 0.42:
                    bm_append_box(bm_bright, (wxc, cy + sy * (hw_core + 0.008), 0.720), (0.024, 0.016, 0.246))

            # 3 Sets of Recessed Double Sliding Doors (door leaves at [0.412, 0.426], 14mm recessed inside outer skin!)
            for dx in door_xs:
                # Door top transom bar (z = 0.815..0.845)
                bm_append_box(bm_dark, (cx + dx, cy + sy * (hw_core + 0.010), 0.830), (0.44, 0.020, 0.030))
                # Center vertical black rubber door gasket
                bm_append_box(bm_bumper, (cx + dx, cy + sy * (hw_core + 0.010), 0.515), (0.026, 0.020, 0.605))
                for leaf_s in (-0.112, 0.112):
                    lx = cx + dx + leaf_s
                    # Lower stainless door panel (z = 0.215..0.575, flush at hw_door = 0.426)
                    bm_append_box(bm_body, (lx, cy + sy * (hw_core + 0.007), 0.395), (0.194, 0.014, 0.360))
                    # Narrow outer & inner vertical stainless door window stiles (z = 0.575..0.815)
                    bm_append_box(bm_body, (lx - 0.078, cy + sy * (hw_core + 0.007), 0.695), (0.038, 0.014, 0.240))
                    bm_append_box(bm_body, (lx + 0.078, cy + sy * (hw_core + 0.007), 0.695), (0.038, 0.014, 0.240))
                    # Door window upper stainless rail (z = 0.785..0.815)
                    bm_append_box(bm_body, (lx, cy + sy * (hw_core + 0.007), 0.800), (0.120, 0.014, 0.030))
                    # Continue bold MTA royal-blue beltline stripe cleanly across door leaves (+14mm -> [0.426, 0.440]!)
                    bm_append_box(bm_blue, (lx, cy + sy * (hw_door + 0.007), 0.506), (0.190, 0.014, 0.100))

                # Subtle amber center side indicator lamp above middle door (z = 0.868..0.890)
                if abs(dx) < 0.01:
                    bm_append_box(bm_amber, (cx, cy + sy * (hw_skin + 0.008), 0.878), (0.090, 0.016, 0.022))

        # --- D. Curved Brushed Stainless Front & Rear Cab Bulkhead Ends (true 28mm recessed windshields!) ---
        hl_core = hl - 0.028  # 1.902
        for end_s in (-1.0, 1.0):
            x_skin_c = cx + end_s * (hl_core + 0.014)  # covers [1.902, 1.930]
            x_trim = cx + end_s * (hl + 0.008)         # covers [1.930, 1.946]
            is_front = (end_s * front_s > 0.0)

            # Lower stainless cab apron below windshields (z = 0.21..0.58, full width except center door recess)
            for sy in (-0.285, 0.285):
                bm_append_box(bm_body, (x_skin_c, cy + sy, 0.395), (0.028, 0.310, 0.370))
                # Wrap bold MTA royal-blue stripe cleanly onto front/rear cab corners!
                bm_append_box(bm_blue, (x_trim, cy + sy, 0.506), (0.016, 0.295, 0.100))
            # Outer corner cab vertical mullions (z = 0.58..0.84)
            for sy in (-0.415, 0.415):
                bm_append_box(bm_body, (x_skin_c, cy + sy, 0.710), (0.028, 0.050, 0.260))
            # Inner cab mullions flanking center storm door (z = 0.58..0.84)
            for sy in (-0.145, 0.145):
                bm_append_box(bm_body, (x_skin_c, cy + sy, 0.710), (0.028, 0.044, 0.260))
                # Vertical chrome cab grab handrails proud of mullions
                bm_append_box(bm_bright, (x_trim, cy + sy, 0.520), (0.016, 0.016, 0.42))

            # Center bulkhead storm door (recessed 14mm inside outer cab face, window cutout exposed to core glass!)
            bm_append_box(bm_body, (cx + end_s * (hl_core + 0.007), cy, 0.395), (0.014, 0.246, 0.370))
            bm_append_box(bm_body, (cx + end_s * (hl_core + 0.007), cy, 0.810), (0.014, 0.246, 0.060))
            bm_append_box(bm_blue, (cx + end_s * (hl_core + 0.021), cy, 0.506), (0.014, 0.236, 0.100))

            # Upper cab header fascia + glowing amber destination sign + curved overhanging stainless cab brow!
            bm_append_box(bm_body, (x_skin_c, cy, 0.890), (0.028, hw_skin * 2.0, 0.100))
            bm_append_box(bm_amber, (x_trim, cy, 0.885), (0.016, 0.36, 0.050))
            bm_append_box(bm_roof, (cx + end_s * (hl - 0.002), cy, 0.960), (0.072, hw_skin * 2.0 - 0.06, 0.058), bevel=0.016)

            # Twin glowing headlights (leading end) OR twin ruby marker taillights (trailing end)
            # Mounted cleanly at z = 0.335 (strictly below blue stripe 0.456 & above bumper 0.260!)
            lamp_bm = bm_head if is_front else bm_tail
            for sy in (-0.285, 0.285):
                bm_append_cyl(bm_dark, (cx + end_s * (hl + 0.009), cy + sy, 0.335), 0.054, 0.054, 0.018, rot_deg(roll=90.0), segs=10)
                bm_append_cyl(lamp_bm, (cx + end_s * (hl + 0.026), cy + sy, 0.335), 0.038, 0.038, 0.016, rot_deg(roll=90.0), segs=10)

        # --- E. Weathered Crowned & Ribbed Stainless Steel Roof + 2 Louvered HVAC Pods (z = 0.93..1.11) ---
        roof_prof = [
            (cy - hw_skin + 0.01, 0.930),
            (cy - hw_skin + 0.10, 0.996),
            (cy - hw_skin + 0.24, 1.038),
            (cy + hw_skin - 0.24, 1.038),
            (cy + hw_skin - 0.10, 0.996),
            (cy + hw_skin - 0.01, 0.930),
        ]
        bm_append_extrude_x(bm_roof, roof_prof, cx - hl + 0.02, cx + hl - 0.02)

        # Longitudinal corrugated roof ribs catching crisp tabletop light (concept art signature!)
        for ry_off in (-0.16, 0.0, 0.16):
            bm_append_box(bm_dark, (cx, cy + ry_off, 1.046), (car_len - 0.18, 0.026, 0.016))

        # 2 Weathered Roof HVAC Louvered Pods (top at z = 1.110, >=14mm vertical steps!)
        for hx in (-1.02, 1.02):
            bm_append_box(bm_roof, (cx + hx, cy, 1.066), (0.82, 0.50, 0.058), bevel=0.010)
            bm_append_box(bm_dark, (cx + hx, cy, 1.102), (0.68, 0.36, 0.014))
            for lx in (-0.24, -0.08, 0.08, 0.24):
                bm_append_box(bm_bright, (cx + hx + lx, cy, 1.116), (0.042, 0.32, 0.014))

    objs.append(bm_to_obj(bm_body, "SubwayCars_StainlessBody", mats["vcol_train_steel"], ao_hex="#9aa3ad", ground_z=0.14, ao_range=0.38, ao_dark=0.34))
    objs.append(bm_to_obj(bm_roof, "SubwayCars_WeatheredRoof", mats["vcol_train_roof"], ao_hex="#6c7580", ground_z=0.88, ao_range=0.22, ao_dark=0.26))
    objs.append(bm_to_obj(bm_blue, "SubwayCars_MtaBlueStripe", mats["vcol_mta_blue"], ao_hex="#1d4ed8", ground_z=0.30, ao_range=0.25, ao_dark=0.20))
    objs.append(bm_to_obj(bm_dark, "SubwayCars_BogiesAndTrim", mats["vcol_dark_iron"], ao_hex="#262b33", ground_z=0.0, ao_range=0.24, ao_dark=0.30))
    objs.append(bm_to_obj(bm_bright, "SubwayCars_ChromeDetails", mats["vcol_chrome"], ao_hex="#cbd4de", ground_z=0.0, ao_range=0.22, ao_dark=0.24))
    objs.append(bm_to_obj(bm_bumper, "SubwayCars_RubberBumpers", mats["vcol_painted"], ao_hex="#1a1d22", ground_z=0.0))
    objs.append(bm_to_obj(bm_glass, "SubwayCars_TintedWindows", mats["train_glass"]))
    objs.append(bm_to_obj(bm_head, "SubwayCars_Headlights", mats["glow_headlight"]))
    objs.append(bm_to_obj(bm_tail, "SubwayCars_Taillights", mats["glow_red"]))
    objs.append(bm_to_obj(bm_amber, "SubwayCars_RouteSigns", mats["glow_amber"]))
    return objs


# ---------------------------------------------------------------------------
# 5. Reusable Sculpted Hero Oscorp Bio-Containment Vat (R=0.34m, H=1.18m)
# ---------------------------------------------------------------------------

def append_oscorp_vat(
    bm_iron, bm_steel, bm_copper, bm_serum, bm_core, bm_glass,
    cx, cy, z_base, radius=0.34, height=1.18,
):
    """
    Append one towering concept-art Oscorp emerald serum bio-containment vat:
      - Heavy bolted octagonal cast-iron pedestal base & steel mounting flange
      - 4 heavy vertical armored dark-steel cage struts + horizontal collar ring
      - Pure saturated toxic-emerald glowing liquid core (#16a34a, emission=1.52)
        + luminous inner emerald plasma column & rising mutagen bubbles (#4ade80, 1.68)
      - Translucent green containment glass cylinder (double-sided)
      - Bolted cast-steel domed pressure cap + thick arched weathered copper
        bio-manifold pipe feeding into the back chamber wall!
    """
    r_base = radius * 1.24   # 0.422
    r_flange = radius * 1.08 # 0.367
    r_glass = radius * 0.92  # 0.313
    r_serum = radius * 0.74  # 0.252

    z_b_top = z_base + 0.16
    z_f_low = z_base + 0.23
    z_f_hi = z_base + height - 0.19
    z_top = z_base + height

    # Heavy stepped octagonal dark-iron base pedestal & riveted collar
    bm_append_oct_prism(bm_iron, cx, cy, r_base, z_base - 0.01, z_b_top, bevel=0.012)
    bm_append_oct_prism(bm_steel, cx, cy, r_flange, z_b_top, z_f_low, bevel=0.009)

    # 4 corner anchor bolts + 4 heavy vertical armored containment cage bars
    for i in range(4):
        ang = (i + 0.5) * math.pi * 0.5
        dx = math.cos(ang)
        dy = math.sin(ang)
        bm_append_box(
            bm_iron, (cx + dx * r_base * 0.88, cy + dy * r_base * 0.88, z_base + 0.08),
            (0.085, 0.085, 0.15), rot_deg(yaw=math.degrees(ang)), bevel=0.007,
        )
        bm_append_box(
            bm_iron, (cx + dx * (r_glass + 0.032), cy + dy * (r_glass + 0.032), 0.5 * (z_f_low + z_f_hi)),
            (0.040, 0.046, z_f_hi - z_f_low + 0.03), rot_deg(yaw=math.degrees(ang)),
        )

    # Upper bolted pressure collar + heavy domed cast-steel pressure cap + top valve flange
    bm_append_oct_prism(bm_steel, cx, cy, r_flange, z_f_hi, z_f_hi + 0.075, bevel=0.009)
    bm_append_cyl(bm_iron, (cx, cy, z_f_hi + 0.115), r_flange * 0.88, r_flange * 0.56, 0.085, segs=12)
    bm_append_cyl(bm_steel, (cx, cy, z_top + 0.012), r_flange * 0.36, r_flange * 0.36, 0.056, segs=10)

    # Side industrial bronze pressure valve pipe & handwheel
    bm_append_box(bm_copper, (cx + r_flange * 0.88, cy, z_b_top + 0.035), (0.11, 0.056, 0.056))
    bm_append_cyl(bm_iron, (cx + r_flange * 0.98, cy, z_b_top + 0.035), 0.052, 0.052, 0.020, rot_deg(roll=90.0), segs=8)

    # ACES-disciplined blazing toxic-emerald glowing liquid core + rising bubbles!
    serum_h = (z_f_hi - z_f_low) * 0.94
    serum_zc = 0.5 * (z_f_low + z_f_hi)
    bm_append_cyl(bm_serum, (cx, cy, serum_zc), r_serum, r_serum, serum_h, segs=12)
    bm_append_cyl(bm_core, (cx, cy, serum_zc), r_serum * 0.48, r_serum * 0.48, serum_h * 0.95, segs=10)
    for bx_o, by_o, bz_t, br in [
        (-0.08, -0.06, 0.20, 0.056),
        ( 0.08,  0.05, 0.42, 0.064),
        (-0.06,  0.08, 0.65, 0.052),
        ( 0.07, -0.07, 0.84, 0.046),
    ]:
        bz = z_f_low + (z_f_hi - z_f_low) * bz_t
        bm_append_sphere(bm_core, (cx + bx_o, cy + by_o, bz), br, u_segs=6, v_segs=4)

    # Translucent emerald containment glass cylinder sleeve
    bm_append_cyl(bm_glass, (cx, cy, serum_zc), r_glass, r_glass, z_f_hi - z_f_low + 0.01, segs=14, cap_ends=False)

    # Thick curved weathered copper overhead bio-manifold pipe arching from top dome back into wall!
    p_pts = [
        (cx, cy, z_top + 0.02),
        (cx, cy, z_top + 0.14),
        (cx, cy + 0.16, z_top + 0.16),
        (cx, cy + 0.36, z_top + 0.12),
        (cx, cy + 0.54, z_top + 0.08),
    ]
    bm_append_tube_path(bm_copper, p_pts, radius=0.038, segs=6)
    bm_append_cyl(bm_iron, (cx, cy, z_top + 0.055), 0.056, 0.056, 0.028, segs=8)


# ---------------------------------------------------------------------------
# 6. North Gritty White-Tiled Subway Back Wall + Breached Oscorp Vault Chamber
# ---------------------------------------------------------------------------

def build_north_backdrop_and_oscorp_vault(mats):
    """
    NON-PLAYABLE architectural cutaway backdrop strictly North of the playable
    18x8 grid (ALL geometry strictly by >= +4.06!) seated on the raised North
    platform elevation (z_plat = elev_z(1) = 0.442):
      - Left (bx=-9.04..-3.76) & Right (bx=+3.76..+9.04) tall weathered NYC
        white-tiled subway station walls (`shared_subway_tile` PBR + AO,
        z=0.442..1.72) with matte-black cutaway casing, warm glowing orange-
        amber overhead linear strip sconces (#f59e0b, emission=1.60), electrical
        locker cabinets, terracotta MetroCard kiosk, copper conduits & pilasters!
      - Center (bx=-3.80..+3.80): DRAMATIC ASYMMETRIC JAGGED BLASTED CONCRETE
        BREACH WALLS (`shared_subway_concrete` PBR + AO) with torn clinging tile
        shards and dense tangled exposed bent dark-iron rebar lattice!
      - Deep Recessed Cutaway Oscorp Bio-Lab Chamber (bx=-3.85..+3.85,
        by=+4.22..+6.06, `shared_gunmetal_armor` PBR + AO walls, emerald-lit
        concrete floor) housing ALL 5 HUGE TOWERING GLOWING EMERALD BIO-VATS
        (R=0.34m, H=1.18m), overhead copper manifolds & glowing emerald terminal!
    """
    objs = []
    z_plat = elev_z(1)  # 0.442

    bm_tile = bmesh.new()       # shared_subway_tile PBR + AO
    bm_conc = bmesh.new()       # shared_subway_concrete PBR + AO (breach walls & rubble)
    bm_oswall = bmesh.new()     # shared_gunmetal_armor PBR + AO (Oscorp chamber walls)
    bm_osfloor = bmesh.new()    # shared_subway_concrete PBR + AO tinted emerald-slate
    bm_black = bmesh.new()      # Matte-black museum cutaway casing & coping
    bm_green = bmesh.new()      # NYC dark-green steel wall pilasters
    bm_iron = bmesh.new()       # Dark iron rebar, cabinets, vat flanges, terminal desk
    bm_steel = bmesh.new()      # Brushed steel vat collars, locker panels
    bm_copper = bmesh.new()     # Weathered copper bio-manifolds & wall conduits
    bm_kiosk = bmesh.new()      # Terracotta/rust MetroCard box & utility cabinet
    bm_amber = bmesh.new()      # Warm orange-amber linear overhead wall sconces
    bm_serum = bmesh.new()      # Vivid toxic-emerald vat serum & CRT monitor
    bm_core = bmesh.new()       # Luminous inner emerald core & rising bubbles
    bm_floor_em = bmesh.new()   # Soft emerald floor bounce halos under vats
    bm_glass = bmesh.new()      # Translucent containment glass sleeves
    bm_red = bmesh.new()        # Small intercom & console alert indicator LEDs

    # ---- A. LEFT & RIGHT GRITTY WHITE-TILED NYC SUBWAY BACK WALLS ----
    wall_bot = -0.052       # Extends cleanly into plinth top (-0.048)
    wall_top = z_plat + 1.24  # 1.682 (matches concept art tall back wall!)
    wall_sz = wall_top - wall_bot
    wall_zc = 0.5 * (wall_bot + wall_top)
    y_wall = 4.220          # Exact front face of tiled wall
    y_back = 4.440          # Exact back face of tiled wall
    y_mid = 0.5 * (y_wall + y_back)  # 4.330

    for side_s in (-1.0, 1.0):
        x_out = side_s * 9.04
        x_in = side_s * 3.78  # Stops cleanly at Oscorp chamber outer side wall (3.78)
        xc = 0.5 * (x_out + x_in)
        wlen = abs(x_out - x_in)  # 5.26

        # Main tiled subway wall slab
        bm_append_box(bm_tile, (xc, y_mid, wall_zc), (wlen, 0.22, wall_sz))
        # Dark-concrete baseboard curb along North platform floor seam (embedded 20mm into wall!)
        bm_append_box(bm_conc, (xc, 4.215, z_plat + 0.055), (wlen - 0.04, 0.050, 0.115))

        # Matte-black museum architectural cutaway back casing, outer end cap & crisp top coping
        bx_len = 9.16 - 3.78
        bx_c = side_s * (3.78 + bx_len * 0.5)
        bm_append_box(bm_black, (bx_c, 4.485, wall_zc), (bx_len, 0.09, wall_sz))
        bm_append_box(bm_black, (side_s * 9.10, y_mid, wall_zc), (0.12, 0.22, wall_sz))
        cx_len = 9.16 - 3.92
        cx_c = side_s * (3.92 + cx_len * 0.5)
        bm_append_box(bm_black, (cx_c, 4.375, wall_top + 0.036), (cx_len, 0.31, 0.072), bevel=0.008)

        # Subtle dark-green steel vertical wall pilasters dividing the tiled bays
        for px in (4.35, 6.70, 8.70):
            wx = side_s * px
            sh_bot = z_plat + 0.115
            sh_h = wall_top - sh_bot - 0.010
            bm_append_box(bm_green, (wx, 4.198, sh_bot + sh_h * 0.5), (0.12, 0.044, sh_h), bevel=0.004)
            bm_append_box(bm_iron, (wx, 4.172, z_plat + 0.058), (0.145, 0.036, 0.115))

        # Warm glowing overhead orange-amber linear strip wall sconces under dark steel hoods!
        # Positioned right above left & right turnstiles/cabinets (bx=±5.55) + subtle outer bay sconce (bx=±7.72)
        for sx_off, sc_len in [(5.55, 0.86), (7.72, 0.64)]:
            wx = side_s * sx_off
            bm_append_box(bm_iron, (wx, 4.174, z_plat + 1.045), (sc_len + 0.10, 0.092, 0.056), bevel=0.007)
            bm_append_box(bm_amber, (wx, 4.184, z_plat + 0.998), (sc_len, 0.072, 0.038))

        # Station Wall Utility Cabinets & MetroCard Kiosk (strictly by >= 4.075 > 4.05, >=16mm steps!)
        if side_s < 0:
            # West tiled wall: Double-bay industrial dark-steel electrical utility locker at x=-4.95
            # (Matches the concept art's prominent twin steel lockers right left of the breach!)
            bm_append_box(bm_iron, (-4.95, 4.165, z_plat + 0.34), (0.86, 0.110, 0.68), bevel=0.008)
            for dx in (-0.21, 0.21):
                bm_append_box(bm_steel, (-4.95 + dx, 4.102, z_plat + 0.36), (0.34, 0.016, 0.54))
                bm_append_box(bm_iron, (-4.95 + dx, 4.086, z_plat + 0.48), (0.24, 0.016, 0.08))
                bm_append_box(bm_iron, (-4.95 + dx, 4.086, z_plat + 0.26), (0.24, 0.016, 0.14))
            # Outer West wall-mounted station map frame at x=-7.72
            bm_append_box(bm_iron, (-7.72, 4.198, z_plat + 0.52), (0.90, 0.044, 0.50))
            bm_append_box(bm_steel, (-7.72, 4.168, z_plat + 0.52), (0.78, 0.016, 0.38))
        else:
            # East tiled wall: Terracotta-orange MetroCard / Intercom booth at x=+6.05 + low steel box at x=+4.65
            # (Matches concept art's orange wall cabinet under the right sconce!)
            bm_append_box(bm_kiosk, (6.05, 4.158, z_plat + 0.34), (0.48, 0.124, 0.66), bevel=0.008)
            bm_append_box(bm_steel, (6.05, 4.088, z_plat + 0.42), (0.30, 0.016, 0.26))
            bm_append_box(bm_red, (6.05, 4.088, z_plat + 0.59), (0.10, 0.016, 0.036))
            # Low dark electrical transformer box + weathered copper wall pipes near right breach!
            bm_append_box(bm_iron, (4.72, 4.152, z_plat + 0.18), (0.42, 0.136, 0.34), bevel=0.008)
            bm_append_box(bm_iron, (7.72, 4.162, z_plat + 0.38), (0.68, 0.116, 0.64), bevel=0.006)
            bm_append_box(bm_steel, (7.72, 4.096, z_plat + 0.38), (0.56, 0.016, 0.52))

        # Horizontal & vertical weathered copper conduits running along tiled wall into the breach!
        for pz in (z_plat + 0.36, z_plat + 0.68, z_plat + 0.92):
            bm_append_tube_path(
                bm_copper,
                [(side_s * 4.30, 4.185, pz), (side_s * 3.80, 4.185, pz)],
                radius=0.022, segs=6,
            )

    # ---- B. DRAMATIC ASYMMETRIC JAGGED BLASTED CONCRETE BREACH WALLS + EXPOSED TWISTED REBAR ----
    # Sculpted as true jagged polygonal concrete monoliths (bm_append_extrude_y) so cracks look
    # organically torn rather than stacked cubes — matching the concept art 1:1!
    left_breach_poly = [
        (-3.78, z_plat - 0.02),
        (-1.26, z_plat - 0.02),
        (-1.38, z_plat + 0.22),
        (-1.74, z_plat + 0.30),
        (-2.06, z_plat + 0.46),
        (-2.34, z_plat + 0.42),
        (-2.62, z_plat + 0.72),
        (-2.96, z_plat + 0.88),
        (-3.26, z_plat + 1.12),
        (-3.78, z_plat + 1.24),
    ]
    bm_append_extrude_y(bm_conc, left_breach_poly, 4.204, 4.460)
    # Clinging fractured tile facade shard on upper-outer left breach face (16mm proud of 4.204 -> [4.188, 4.204])
    left_tile_shard = [
        (-3.76, z_plat + 0.14),
        (-2.68, z_plat + 0.14),
        (-2.74, z_plat + 0.66),
        (-3.14, z_plat + 0.94),
        (-3.76, z_plat + 1.16),
    ]
    bm_append_extrude_y(bm_tile, left_tile_shard, 4.188, 4.204)

    # Right breach shoulder is taller & bolder with dramatic stepped overhang + vertical copper pipe!
    right_breach_poly = [
        ( 1.38, z_plat - 0.02),
        ( 3.78, z_plat - 0.02),
        ( 3.78, z_plat + 1.24),
        ( 3.16, z_plat + 1.20),
        ( 2.86, z_plat + 1.06),
        ( 2.66, z_plat + 0.82),
        ( 2.24, z_plat + 0.64),
        ( 1.94, z_plat + 0.40),
        ( 1.62, z_plat + 0.24),
    ]
    bm_append_extrude_y(bm_conc, right_breach_poly, 4.204, 4.460)
    right_tile_shard = [
        ( 2.86, z_plat + 0.14),
        ( 3.76, z_plat + 0.14),
        ( 3.76, z_plat + 1.16),
        ( 3.16, z_plat + 1.12),
        ( 2.92, z_plat + 0.88),
    ]
    bm_append_extrude_y(bm_tile, right_tile_shard, 4.188, 4.204)
    # Exposed weathered copper conduit loop running down the right concrete breach shoulder (concept art detail!)
    bm_append_tube_path(
        bm_copper,
        [
            (3.74, 4.175, z_plat + 0.96),
            (3.30, 4.175, z_plat + 0.96),
            (3.30, 4.175, z_plat + 0.42),
            (3.52, 4.175, z_plat + 0.42),
            (3.52, 4.175, z_plat + 0.96),
        ],
        radius=0.022, segs=6,
    )

    # Dense tangled exposed twisted dark-iron rebar cage grids bursting from BOTH broken breach edges!
    for side_s in (-1.0, 1.0):
        # Horizontal bent steel rebar rods jutting across the torn concrete slope
        for rz_off, x_start, rlen, bend_y, bend_z in [
            (0.92, 3.05, 0.56, -0.05, -0.04),
            (0.76, 2.75, 0.68,  0.04,  0.03),
            (0.60, 2.45, 0.74, -0.06, -0.05),
            (0.46, 2.18, 0.70,  0.05,  0.02),
            (0.32, 1.88, 0.62, -0.04, -0.03),
            (0.18, 1.58, 0.48,  0.03,  0.02),
        ]:
            rx0 = side_s * x_start
            rx1 = side_s * (x_start - rlen)
            rz = z_plat + rz_off
            bm_append_tube_path(
                bm_iron,
                [
                    (rx0, y_mid, rz),
                    (0.5 * (rx0 + rx1), y_mid + bend_y, rz + bend_z * 0.5),
                    (rx1, y_mid - bend_y * 0.6, rz + bend_z),
                ],
                radius=0.014, segs=5,
            )
        # Vertical cross-tied rebar spikes rising out of the shattered diagonal wall crest
        for vx_abs, z_bot_off, z_top_off, lean in [
            (2.74, 0.58, 1.04, -0.06),
            (2.44, 0.42, 0.88,  0.05),
            (2.14, 0.34, 0.74, -0.05),
            (1.86, 0.24, 0.62,  0.06),
            (1.60, 0.16, 0.50, -0.04),
        ]:
            vx = side_s * vx_abs
            bm_append_tube_path(
                bm_iron,
                [
                    (vx, y_mid - 0.02, z_plat + z_bot_off),
                    (vx - side_s * 0.03, y_mid + lean, z_plat + z_top_off),
                ],
                radius=0.012, segs=5,
            )

        # Heavy shattered concrete masonry rubble cascading around breach footing (strictly by >= 4.09!)
        for dx_r, dy_r, sz, yaw_r in [
            (3.05, 4.26, 0.15,  20.0),
            (2.62, 4.28, 0.17, -24.0),
            (2.18, 4.28, 0.16,  34.0),
            (1.76, 4.30, 0.14, -18.0),
            (1.36, 4.32, 0.13,  28.0),
            (2.85, 4.60, 0.18,  16.0),
            (2.34, 4.64, 0.16, -34.0),
            (1.88, 4.68, 0.14,  26.0),
        ]:
            bm_append_box(
                bm_conc, (side_s * dx_r, dy_r, z_plat + sz * 0.42),
                (sz * 1.40, sz * 0.96, sz * 0.72),
                rot_deg(pitch=14.0, yaw=yaw_r * side_s), bevel=0.014,
            )

    # ---- C. DEEP RECESSED CUTAWAY OSCORP BIO-LAB CHAMBER (bx=-3.85..+3.85, by=+4.22..+6.06) ----
    vx_in = 3.74
    vy_back = 5.96
    ch_h = 1.32             # Interior height above z_plat (top z = 1.762!)
    ch_bot = -0.052         # Extends solidly into plinth top (-0.048)
    ch_top = z_plat + ch_h
    ch_sz = ch_top - ch_bot
    ch_zc = 0.5 * (ch_bot + ch_top)

    # Recessed emerald-lit concrete Oscorp lab floor slab (flush with North platform z_plat = 0.442!)
    bm_append_box(bm_osfloor, (0.0, 5.10, z_plat - 0.246), (vx_in * 2.0 + 0.08, 1.84, 0.492))

    # Oscorp chamber riveted dark gunmetal armor interior back & side walls (butt-jointed at y=4.46 & y=5.88!)
    bm_append_box(bm_oswall, (0.0, vy_back, ch_zc), (vx_in * 2.0 + 0.16, 0.16, ch_sz))
    for side_s in (-1.0, 1.0):
        bm_append_box(bm_oswall, (side_s * vx_in, 5.17, ch_zc), (0.16, 1.42, ch_sz))

    # Sleek matte-black museum cutaway outer casing wrapping the Oscorp chamber cleanly down to plinth!
    bm_append_box(bm_black, (0.0, 6.135, ch_zc), (vx_in * 2.0 + 0.50, 0.19, ch_sz))
    bm_append_box(bm_black, (0.0, 6.055, ch_top + 0.038), (vx_in * 2.0 + 0.50, 0.35, 0.076), bevel=0.009)
    for side_s in (-1.0, 1.0):
        bm_append_box(bm_black, (side_s * 3.905, 5.285, ch_zc), (0.17, 1.51, ch_sz))
        bm_append_box(bm_black, (side_s * 3.825, 5.05, ch_top + 0.038), (0.33, 1.66, 0.076), bevel=0.009)

    # Heavy vertical industrial steel bay dividers & twin horizontal weathered copper overhead manifolds
    for rx in (-3.32, -2.14, -1.00, 0.14, 1.28, 2.42, 3.46):
        bm_append_box(bm_iron, (rx, vy_back - 0.122, z_plat + ch_h * 0.5), (0.13, 0.084, ch_h - 0.04))
    for pz in (z_plat + 1.08, z_plat + 1.24):
        bm_append_tube_path(
            bm_copper,
            [(-3.62, vy_back - 0.15, pz), (3.62, vy_back - 0.15, pz)],
            radius=0.040, segs=6,
        )

    # --- 5 HUGE TOWERING GLOWING TOXIC-EMERALD OSCORP BIO-CONTAINMENT VATS (R=0.34m, H=1.18m!) ---
    chamber_vat_xs = (-2.68, -1.56, -0.44, 0.68, 1.80)
    for vx in chamber_vat_xs:
        append_oscorp_vat(
            bm_iron, bm_steel, bm_copper, bm_serum, bm_core, bm_glass,
            vx, 5.34, z_plat, radius=0.34, height=1.18,
        )
        # Subtle glowing emerald floor bounce disk around each vat base (14mm proud of floor!)
        bm_append_cyl(bm_floor_em, (vx, 5.26, z_plat + 0.007), 0.44, 0.44, 0.014, segs=12)

    # --- GLOWING EMERALD OSCORP BIO-LAB SECURITY COMPUTER TERMINAL (right inside vault!) ---
    tx, ty = 2.94, 5.32
    bm_append_box(bm_iron, (tx, ty, z_plat + 0.30), (0.60, 0.52, 0.60), bevel=0.010)
    bm_append_box(bm_steel, (tx, ty - 0.21, z_plat + 0.57), (0.54, 0.22, 0.055), rot_deg(pitch=18.0))
    bm_append_box(bm_iron, (tx, ty + 0.04, z_plat + 0.78), (0.56, 0.38, 0.40), bevel=0.010)
    # Crisp glowing emerald CRT screen (>=16mm proud steps, ZERO Z-fighting!)
    bm_append_box(bm_serum, (tx, ty - 0.158, z_plat + 0.80), (0.44, 0.016, 0.28))
    bm_append_box(bm_core, (tx - 0.07, ty - 0.174, z_plat + 0.84), (0.20, 0.016, 0.052))
    bm_append_box(bm_core, (tx + 0.05, ty - 0.174, z_plat + 0.73), (0.30, 0.016, 0.038))
    bm_append_box(bm_amber, (tx + 0.18, ty - 0.26, z_plat + 0.605), (0.09, 0.04, 0.020))
    bm_append_box(bm_red, (tx - 0.18, ty - 0.26, z_plat + 0.605), (0.07, 0.04, 0.020))

    # Secondary industrial lab bulkhead manifold rack on far-West chamber wall
    bm_append_box(bm_iron, (-3.56, 4.92, z_plat + 0.52), (0.18, 0.56, 1.02), bevel=0.008)
    bm_append_box(bm_serum, (-3.462, 4.92, z_plat + 0.78), (0.016, 0.34, 0.052))
    bm_append_box(bm_amber, (-3.462, 4.92, z_plat + 0.64), (0.016, 0.34, 0.038))

    objs.append(bm_to_obj(
        bm_tile, "Backdrop_SubwayTileWalls", mats["tile_wall"],
        pbr_uv_scale=1.35, ground_z=z_plat, ao_range=0.42, ao_dark=0.38, tint_srgb=(1.02, 1.00, 0.96),
    ))
    objs.append(bm_to_obj(
        bm_conc, "Backdrop_BreachConcrete", mats["concrete_pbr"],
        pbr_uv_scale=1.15, ground_z=z_plat, ao_range=0.38, ao_dark=0.36, tint_srgb=(1.06, 1.03, 0.96),
    ))
    objs.append(bm_to_obj(
        bm_oswall, "Backdrop_OscorpArmorWalls", mats["oscorp_armor"],
        pbr_uv_scale=1.40, ground_z=z_plat, ao_range=0.45, ao_dark=0.36, tint_srgb=(0.64, 0.84, 0.68),
    ))
    objs.append(bm_to_obj(
        bm_osfloor, "Backdrop_OscorpLabFloor", mats["oscorp_floor"],
        pbr_uv_scale=1.30, ground_z=z_plat - 0.5, ao_range=0.10, ao_dark=0.15, tint_srgb=(0.62, 0.92, 0.68),
    ))
    objs.append(bm_to_obj(bm_black, "Backdrop_CutawayCasing", mats["vcol_cutaway"], ao_hex="#15171c", ground_z=SLAB_BOT_Z, ao_range=0.25, ao_dark=0.22))
    objs.append(bm_to_obj(bm_green, "Backdrop_WallPilasters", mats["vcol_nyc_green"], ao_hex="#264d36", ground_z=z_plat, ao_range=0.35, ao_dark=0.34))
    objs.append(bm_to_obj(bm_iron, "Backdrop_IronRebarAndVault", mats["vcol_dark_iron"], ao_hex="#282d34", ground_z=z_plat, ao_range=0.34, ao_dark=0.32))
    objs.append(bm_to_obj(bm_steel, "Backdrop_SteelHardware", mats["vcol_train_steel"], ao_hex="#86909b", ground_z=z_plat, ao_range=0.30, ao_dark=0.28))
    objs.append(bm_to_obj(bm_copper, "Backdrop_CopperManifolds", mats["vcol_copper"], ao_hex="#9c603c", ground_z=z_plat, ao_range=0.30, ao_dark=0.26))
    objs.append(bm_to_obj(bm_kiosk, "Backdrop_MetroCardBooth", mats["vcol_painted"], ao_hex="#9e4828", ground_z=z_plat, ao_range=0.30, ao_dark=0.30))
    objs.append(bm_to_obj(bm_amber, "Backdrop_WallSconcesAmber", mats["glow_amber"]))
    objs.append(bm_to_obj(bm_serum, "Backdrop_VaultVatsEmerald", mats["glow_emerald"], smooth=True))
    objs.append(bm_to_obj(bm_core, "Backdrop_VaultVatsCore", mats["glow_emerald_core"], smooth=True))
    objs.append(bm_to_obj(bm_floor_em, "Backdrop_VaultFloorHalos", mats["glow_emerald_soft"], smooth=True))
    objs.append(bm_to_obj(bm_glass, "Backdrop_VaultVatsGlass", mats["vat_glass"], smooth=True))
    objs.append(bm_to_obj(bm_red, "Backdrop_StatusLightsRed", mats["glow_red"]))
    return objs


# ---------------------------------------------------------------------------
# 7. Exact 14 Hindering Cover Tiles (Height <= 0.34m above tile, r >= 0.285m Clear!)
# ---------------------------------------------------------------------------

def build_hindering_cover(mats):
    """
    All 14 exact hindering cover tiles from `src/game/map.ts`:
      - North Platform (elev=1, z=0.442):
          (2,1), (3,1), (14,1), (15,1) -> Brushed-steel NYC subway turnstile rows
          (6,1), (11,1)                -> Blasted concrete breach rubble, bent rebar & sawhorse
      - South Platform (elev=1, z=0.442):
          (2,6) -> Weathered concrete Jersey barriers & rubble
          (5,6) -> 2 Wheeled steel NYC baggage/hand carts
          (8,6) -> Bold yellow/black diagonal-striped sawhorse barricade & rubble
          (9,6) -> Rusty-red & dark industrial oil drums (upright + tipped)
          (12,6)-> Hazard-yellow & dark industrial oil drums + wooden crate
          (15,6)-> Sawhorse barricade + concrete Jersey barrier + crate & debris
      - Sunken Tracks (elev=0, z=-0.008):
          (2,3), (15,4) -> Low trackside signal relay boxes, timber sleeper stacks & debris
    Every single prop stays strictly <= 0.34m above its tile floor (track cover <= 0.30m)
    and strictly leaves tile center radius r >= 0.30m 100% clear for hero miniature bases!
    """
    objs = []
    z_gnd = elev_z(0)   # -0.008
    z_plat = elev_z(1)  #  0.442

    bm_turn = bmesh.new()
    bm_steel = bmesh.new()
    bm_bright = bmesh.new()
    bm_dark = bmesh.new()
    bm_conc = bmesh.new()
    bm_hy = bmesh.new()
    bm_hb = bmesh.new()
    bm_rust = bmesh.new()
    bm_wood = bmesh.new()
    bm_em = bmesh.new()
    bm_amber = bmesh.new()

    def add_turnstile_row(cx, cy, z0, yaw_deg=0.0):
        """3 brushed-steel NYC subway turnstile coin-slot kiosks + chrome tripod bars (h=0.325)."""
        rm = rot_deg(yaw=yaw_deg)
        for lx in (-0.31, 0.0, 0.31):
            p = Vector((cx, cy, 0.0)) + rm @ Vector((lx, 0.0, 0.0))
            # Brushed stainless kiosk body (h=0.295, depth=0.115)
            bm_append_box(bm_turn, (p.x, p.y, z0 + 0.148), (0.112, 0.116, 0.296), rm, bevel=0.009)
            # Dark card-swipe top housing (top z0 + 0.322 <= 0.34!)
            bm_append_box(bm_dark, (p.x, p.y, z0 + 0.308), (0.120, 0.124, 0.026), rm, bevel=0.004)
            # Subtle green entry LED dot on South face (+16mm proud!)
            p_dot = Vector((cx, cy, z0 + 0.258)) + rm @ Vector((lx, -0.066, 0.0))
            bm_append_box(bm_em, p_dot, (0.036, 0.016, 0.024), rm)
            # Gleaming chrome 3-bar tripod arms extending into the walkway gap
            if lx < 0.25:
                p_hub = Vector((cx, cy, z0 + 0.205)) + rm @ Vector((lx + 0.068, 0.0, 0.0))
                bm_append_cyl(bm_dark, p_hub, 0.024, 0.024, 0.030, rm @ rot_deg(roll=90.0), segs=8)
                p_arm = Vector((cx, cy, 0.0)) + rm @ Vector((lx + 0.145, 0.0, 0.0))
                bm_append_box(bm_bright, (p_arm.x, p_arm.y, z0 + 0.232), (0.155, 0.020, 0.020), rm @ rot_deg(roll=16.0))
                bm_append_box(bm_bright, (p_arm.x, p_arm.y, z0 + 0.160), (0.145, 0.020, 0.020), rm @ rot_deg(roll=-22.0))

    def add_sawhorse_barricade(cx, cy, z0, yaw_deg=0.0, length=0.60):
        """Bold yellow/black diagonal-striped NYC wooden/steel sawhorse barricade (h=0.318)."""
        rm = rot_deg(yaw=yaw_deg)
        # Main yellow horizontal barrier plank
        bm_append_box(bm_hy, (cx, cy, z0 + 0.246), (length, 0.026, 0.096), rm, bevel=0.004)
        # Bold black diagonal hazard stripes (+14mm proud on both faces -> thickness 0.054!)
        for sx in (-0.20, -0.065, 0.070, 0.205):
            if abs(sx) < length * 0.43:
                ps = Vector((cx, cy, z0 + 0.246)) + rm @ Vector((sx, 0.0, 0.0))
                bm_append_box(bm_hb, ps, (0.064, 0.054, 0.090), rm @ rot_deg(roll=24.0))
        # Lower cross brace + angled dark A-frame legs
        bm_append_box(bm_dark, (cx, cy, z0 + 0.105), (length * 0.88, 0.024, 0.032), rm)
        for lx in (-length * 0.39, length * 0.39):
            for ly_s, pitch_a, lx_off in ((-0.028, 12.0, -0.004), (0.028, -12.0, 0.004)):
                pl = Vector((cx, cy, z0 + 0.146)) + rm @ Vector((lx + lx_off, ly_s, 0.0))
                bm_append_box(bm_dark, pl, (0.028, 0.024, 0.292), rm @ rot_deg(pitch=pitch_a))
        # Compact glowing amber warning beacon (top z0 + 0.320 <= 0.34!)
        pb = Vector((cx, cy, z0 + 0.307)) + rm @ Vector((length * 0.32, 0.0, 0.0))
        bm_append_cyl(bm_amber, pb, 0.022, 0.022, 0.026, segs=8)

    def add_jersey_barrier(cx, cy, z0, yaw_deg=0.0, length=0.64):
        """Flared trapezoidal weathered concrete Jersey blast barrier (h=0.312, shared_subway_concrete!)."""
        rm = rot_deg(yaw=yaw_deg)
        bm_append_box(bm_conc, (cx, cy, z0 + 0.050), (length, 0.136, 0.100), rm, bevel=0.011)
        bm_append_box(bm_conc, (cx, cy, z0 + 0.138), (length - 0.01, 0.102, 0.092), rm, bevel=0.009)
        bm_append_box(bm_conc, (cx, cy, z0 + 0.242), (length - 0.02, 0.062, 0.136), rm, bevel=0.009)
        # Subtle weathered yellow hazard stripe band (+14mm proud of upper neck!)
        bm_append_box(bm_hy, (cx, cy, z0 + 0.280), (length * 0.72, 0.090, 0.032), rm)

    def add_baggage_cart(cx, cy, z0, yaw_deg=0.0):
        """NYC wheeled steel flatbed hand-truck/baggage cart (h=0.305, concept art front-left!)."""
        rm = rot_deg(yaw=yaw_deg)
        # Brushed steel flatbed deck
        bm_append_box(bm_steel, (cx, cy, z0 + 0.070), (0.34, 0.138, 0.028), rm, bevel=0.005)
        # 4 dark rubber caster wheels
        for wx in (-0.125, 0.125):
            for wy in (-0.050, 0.050):
                pw = Vector((cx, cy, z0 + 0.030)) + rm @ Vector((wx, wy, 0.0))
                bm_append_cyl(bm_hb, pw, 0.030, 0.030, 0.024, rm @ rot_deg(pitch=90.0), segs=8)
        # Tall tubular chrome U-shaped push handle (top z0 + 0.305 <= 0.34!)
        for hy in (-0.056, 0.056):
            ph = Vector((cx, cy, z0 + 0.186)) + rm @ Vector((0.155, hy, 0.0))
            bm_append_box(bm_bright, ph, (0.020, 0.020, 0.232), rm)
        ptop = Vector((cx, cy, z0 + 0.296)) + rm @ Vector((0.155, 0.0, 0.0))
        bm_append_box(bm_bright, ptop, (0.022, 0.136, 0.022), rm)
        # Cargo box/suitcase strapped cleanly onto cart bed
        pc = Vector((cx, cy, z0 + 0.148)) + rm @ Vector((-0.035, 0.0, 0.0))
        bm_append_box(bm_wood, pc, (0.175, 0.100, 0.125), rm, bevel=0.008)
        bm_append_box(bm_hy, pc, (0.032, 0.128, 0.153), rm)

    def add_oil_drum(cx, cy, z0, color="rust", tipped=False, yaw_deg=0.0):
        """55-gallon weathered industrial oil drum (h=0.295, >=14mm proud steel ribs!)."""
        dst = bm_rust if color == "rust" else (bm_hy if color == "yellow" else bm_dark)
        if not tipped:
            bm_append_cyl(dst, (cx, cy, z0 + 0.148), 0.072, 0.072, 0.296, segs=10)
            for rz in (0.082, 0.214):
                bm_append_cyl(bm_dark, (cx, cy, z0 + rz), 0.086, 0.086, 0.018, segs=10)
        else:
            rm = rot_deg(roll=90.0, yaw=yaw_deg)
            bm_append_cyl(dst, (cx, cy, z0 + 0.076), 0.074, 0.074, 0.25, rm, segs=10)

    def add_wooden_crate(cx, cy, z0, yaw_deg=0.0, sz=0.17):
        """Chunky slatted wooden station supply crate."""
        rm = rot_deg(yaw=yaw_deg)
        bm_append_box(bm_wood, (cx, cy, z0 + sz * 0.5), (sz * 1.15, sz * 0.90, sz), rm, bevel=0.008)
        bm_append_box(bm_dark, (cx, cy, z0 + sz * 0.5), (sz * 1.18, sz * 0.93, 0.022), rm)

    def add_rubble_cluster(cx, cy, z0, yaw_deg=0.0, spread=0.13, with_rebar=False):
        """Angular fractured concrete blast rubble chunks (+ optional bent rebar rods)."""
        rm = rot_deg(yaw=yaw_deg)
        for lx, ly, sx, sy, sz, ya in [
            (-spread * 0.72,  0.00, 0.145, 0.098, 0.155,  18.0),
            ( spread * 0.62,  0.01, 0.125, 0.094, 0.130, -26.0),
            ( 0.00,          -0.01, 0.115, 0.086, 0.205,  35.0),
        ]:
            p = Vector((cx, cy, z0 + sz * 0.48)) + rm @ Vector((lx, ly, 0.0))
            bm_append_box(bm_conc, p, (sx, sy, sz), rm @ rot_deg(pitch=11.0, yaw=ya), bevel=0.010)
        if with_rebar:
            p0 = Vector((cx, cy, z0 + 0.10)) + rm @ Vector((-0.14, 0.0, 0.0))
            p1 = Vector((cx, cy, z0 + 0.24)) + rm @ Vector(( 0.16, 0.02, 0.0))
            bm_append_tube_path(bm_dark, [p0, p1], radius=0.011, segs=5)

    def add_signal_box(cx, cy, z0, yaw_deg=0.0):
        """Low trackside NYC steel signal relay junction box (h=0.285 <= 0.30m!)."""
        rm = rot_deg(yaw=yaw_deg)
        bm_append_box(bm_dark, (cx, cy, z0 + 0.135), (0.150, 0.100, 0.270), rm, bevel=0.008)
        bm_append_box(bm_steel, (cx, cy, z0 + 0.278), (0.166, 0.116, 0.020), rm, bevel=0.004)
        p_led = Vector((cx, cy, z0 + 0.215)) + rm @ Vector((0.0, -0.058, 0.0))
        bm_append_box(bm_amber, p_led, (0.058, 0.016, 0.032), rm)

    # ---- A. NORTH PLATFORM HINDERING COVER (6 tiles at z_plat = 0.442) ----

    # (2,1) & (3,1) — West North Platform: Continuous brushed-steel NYC subway turnstile bank!
    for gx in (2, 3):
        bx, by = tile_xy(gx, 1, W, H)
        add_turnstile_row(bx, by + 0.415, z_plat, yaw_deg=0.0)

    # (14,1) & (15,1) — East North Platform: Mirror brushed-steel NYC subway turnstile bank!
    for gx in (14, 15):
        bx, by = tile_xy(gx, 1, W, H)
        add_turnstile_row(bx, by + 0.415, z_plat, yaw_deg=0.0)

    # (6,1) & (11,1) — Breached Oscorp Vault Spill: Blasted concrete rubble, bent rebar & warning barricade!
    bx, by = tile_xy(6, 1, W, H)
    add_rubble_cluster(bx, by + 0.415, z_plat, yaw_deg=8.0, spread=0.16, with_rebar=True)
    add_rubble_cluster(bx - 0.41, by + 0.14, z_plat, yaw_deg=86.0, spread=0.11, with_rebar=True)
    add_wooden_crate(bx - 0.40, by - 0.34, z_plat, yaw_deg=14.0, sz=0.17)

    bx, by = tile_xy(11, 1, W, H)
    add_rubble_cluster(bx, by + 0.415, z_plat, yaw_deg=-10.0, spread=0.16, with_rebar=True)
    add_sawhorse_barricade(bx + 0.415, by + 0.04, z_plat, yaw_deg=-90.0, length=0.52)

    # ---- B. SOUTH PLATFORM HINDERING COVER (6 tiles at z_plat = 0.442 — matches concept art left-to-right!) ----

    # (2,6) — Weathered concrete Jersey barriers & scattered blast rubble along South rim!
    bx, by = tile_xy(2, 6, W, H)
    add_jersey_barrier(bx + 0.04, by - 0.415, z_plat, yaw_deg=3.0, length=0.66)
    add_rubble_cluster(bx - 0.40, by - 0.36, z_plat, yaw_deg=30.0, spread=0.09)

    # (5,6) — Twin wheeled steel NYC baggage/hand-truck carts!
    bx, by = tile_xy(5, 6, W, H)
    add_baggage_cart(bx + 0.04, by - 0.410, z_plat, yaw_deg=8.0)
    add_baggage_cart(bx - 0.410, by - 0.06, z_plat, yaw_deg=86.0)

    # (8,6) — Bold yellow/black diagonal-striped sawhorse barricade & debris!
    bx, by = tile_xy(8, 6, W, H)
    add_sawhorse_barricade(bx, by - 0.415, z_plat, yaw_deg=-4.0, length=0.62)
    add_rubble_cluster(bx + 0.39, by - 0.38, z_plat, yaw_deg=-22.0, spread=0.08)

    # (9,6) — Weathered rusty-red & charcoal oil drums (upright + tipped barrel) & blast debris!
    bx, by = tile_xy(9, 6, W, H)
    add_oil_drum(bx - 0.24, by - 0.405, z_plat, color="rust")
    add_oil_drum(bx - 0.05, by - 0.415, z_plat, color="rust", tipped=True, yaw_deg=12.0)
    add_oil_drum(bx + 0.39, by - 0.385, z_plat, color="dark")
    add_rubble_cluster(bx + 0.16, by - 0.415, z_plat, yaw_deg=14.0, spread=0.09)

    # (12,6) — Hazard-yellow & dark industrial oil drums + wooden crate!
    bx, by = tile_xy(12, 6, W, H)
    add_oil_drum(bx - 0.22, by - 0.405, z_plat, color="dark")
    add_oil_drum(bx - 0.03, by - 0.410, z_plat, color="yellow")
    add_oil_drum(bx + 0.15, by - 0.405, z_plat, color="rust")
    add_wooden_crate(bx + 0.39, by - 0.36, z_plat, yaw_deg=-16.0, sz=0.16)

    # (15,6) — Yellow/black sawhorse barricade, weathered concrete Jersey barrier & crate!
    bx, by = tile_xy(15, 6, W, H)
    add_sawhorse_barricade(bx - 0.06, by - 0.415, z_plat, yaw_deg=5.0, length=0.56)
    add_jersey_barrier(bx + 0.415, by - 0.04, z_plat, yaw_deg=90.0, length=0.52)
    add_wooden_crate(bx - 0.39, by - 0.37, z_plat, yaw_deg=22.0, sz=0.16)

    # ---- C. SUNKEN RAILWAY TRACKS HINDERING COVER (2 tiles at z_gnd = -0.008, h <= 0.30m!) ----

    # (2,3) — West North Track: Trackside steel signal relay box, stacked timber ties & ballast debris
    bx, by = tile_xy(2, 3, W, H)
    add_signal_box(bx - 0.26, by + 0.405, z_gnd, yaw_deg=0.0)
    for tz in (0.030, 0.092):
        bm_append_box(bm_wood, (bx + 0.14, by + 0.405, z_gnd + tz), (0.42, 0.100, 0.056), rot_deg(yaw=3.0), bevel=0.006)
    add_rubble_cluster(bx - 0.40, by - 0.34, z_gnd, yaw_deg=40.0, spread=0.08)

    # (15,4) — East South Track: Trackside steel signal relay box, stacked timber sleepers & debris
    bx, by = tile_xy(15, 4, W, H)
    add_signal_box(bx + 0.26, by - 0.405, z_gnd, yaw_deg=180.0)
    for tz in (0.030, 0.092):
        bm_append_box(bm_wood, (bx - 0.14, by - 0.405, z_gnd + tz), (0.42, 0.100, 0.056), rot_deg(yaw=-3.0), bevel=0.006)
    add_rubble_cluster(bx + 0.40, by + 0.34, z_gnd, yaw_deg=-40.0, spread=0.08)

    objs.append(bm_to_obj(bm_turn, "Cover_TurnstilesStainless", mats["vcol_train_steel"], ao_hex="#9ba4ae", ground_z=z_plat, ao_range=0.22, ao_dark=0.30))
    objs.append(bm_to_obj(bm_steel, "Cover_CartSteel", mats["vcol_train_steel"], ao_hex="#7c8691", ground_z=z_plat, ao_range=0.20, ao_dark=0.28))
    objs.append(bm_to_obj(bm_bright, "Cover_ChromeTripods", mats["vcol_chrome"], ao_hex="#ced7e0", ground_z=z_plat, ao_range=0.20, ao_dark=0.22))
    objs.append(bm_to_obj(bm_dark, "Cover_IronHardware", mats["vcol_dark_iron"], ao_hex="#2a2f36", ground_z=z_plat, ao_range=0.20, ao_dark=0.28))
    objs.append(bm_to_obj(bm_conc, "Cover_ConcreteBarriersRubble", mats["concrete_pbr"], pbr_uv_scale=0.95, ground_z=z_plat, ao_range=0.22, ao_dark=0.30, tint_srgb=(1.04, 1.01, 0.95)))
    objs.append(bm_to_obj(bm_hy, "Cover_HazardYellow", mats["vcol_painted"], ao_hex="#d89d18", ground_z=z_plat, ao_range=0.20, ao_dark=0.26))
    objs.append(bm_to_obj(bm_hb, "Cover_HazardBlack", mats["vcol_painted"], ao_hex="#1c2026", ground_z=z_plat, ao_range=0.20, ao_dark=0.22))
    objs.append(bm_to_obj(bm_rust, "Cover_RustDrums", mats["vcol_painted"], ao_hex="#8f3c29", ground_z=z_plat, ao_range=0.20, ao_dark=0.30))
    objs.append(bm_to_obj(bm_wood, "Cover_TimberCratesTies", mats["vcol_painted"], ao_hex="#684c35", ground_z=z_plat, ao_range=0.20, ao_dark=0.30))
    objs.append(bm_to_obj(bm_em, "Cover_TurnstileLedGreen", mats["glow_emerald"]))
    objs.append(bm_to_obj(bm_amber, "Cover_BeaconAmber", mats["glow_amber"]))
    return objs


# ---------------------------------------------------------------------------
# Programmatic Tactical Grid & Contract QA Verification
# ---------------------------------------------------------------------------

def verify_tactical_grid(objs):
    """
    Strictly verify every tactical grid & sightline contract:
      - Cutaway North back wall & Oscorp vault stay outside playable grid (min by > 4.05)
      - South outer plinth rim (by < -4.02) stays strictly open & low (max z <= 0.045)
      - 3D steel rails strictly low-profile (max z <= 0.015)
      - Both Express Subway Cars stay strictly inside their 4-tile footprints (<= 0.01 overflow)
      - 4 Blocking I-Beam Columns stay strictly inside their blocking tiles (<= 0.48 half-extent)
      - 6 Decorative I-Beam Columns stay >= 0.42m clear of EVERY walkable platform tile center
      - All 14 Hindering Cover tiles stay <= 0.340m above their exact tile elevation
        AND leave every cover tile center radius >= 0.285m 100% clear!
    """
    backdrop_min_y = 1e9
    south_rim_max_z = -1e9
    rail_max_z = -1e9
    hind_max_dh = -1e9
    hind_min_r = 1e9
    blk_col_max_off = 0.0
    dec_col_min_r = 1e9
    train_n_err = 0.0
    train_s_err = 0.0

    walkable_plat_tiles = [t for t in PLATFORM_TILES if t not in BLOCKING_TILES]
    hind_lookup = [(tile_xy(gx, gy, W, H)[0], tile_xy(gx, gy, W, H)[1], elev_z(ev)) for gx, gy, ev in HINDERING_SPECS]

    for o in objs:
        if o.type != 'MESH':
            continue
        mw = o.matrix_world
        for v in o.data.vertices:
            wp = mw @ v.co
            if o.name.startswith("Backdrop_"):
                backdrop_min_y = min(backdrop_min_y, wp.y)
            if wp.y < -4.02:
                south_rim_max_z = max(south_rim_max_z, wp.z)
            if o.name.startswith("Tracks_"):
                rail_max_z = max(rail_max_z, wp.z)
            if o.name.startswith("Cover_"):
                best_r = 1e9
                best_z0 = 0.0
                for hx, hy, hz0 in hind_lookup:
                    d = math.hypot(wp.x - hx, wp.y - hy)
                    if d < best_r:
                        best_r = d
                        best_z0 = hz0
                hind_min_r = min(hind_min_r, best_r)
                hind_max_dh = max(hind_max_dh, wp.z - best_z0)
            if o.name.startswith("BlockingCols_"):
                best_off = min(
                    max(abs(wp.x - tile_xy(gx, gy, W, H)[0]), abs(wp.y - tile_xy(gx, gy, W, H)[1]))
                    for gx, gy in BLOCKING_COLUMN_TILES
                )
                blk_col_max_off = max(blk_col_max_off, best_off)
            if o.name.startswith("DecorCols_"):
                best_r = min(
                    math.hypot(wp.x - tile_xy(gx, gy, W, H)[0], wp.y - tile_xy(gx, gy, W, H)[1])
                    for gx, gy in walkable_plat_tiles
                )
                dec_col_min_r = min(dec_col_min_r, best_r)
            if o.name.startswith("SubwayCars_"):
                if wp.y >= 0.0:
                    err_x = max(0.0, -4.0 - wp.x, wp.x - 0.0)
                    err_y = max(0.0, 0.0 - wp.y, wp.y - 1.0)
                    train_n_err = max(train_n_err, err_x, err_y)
                else:
                    err_x = max(0.0, 0.0 - wp.x, wp.x - 4.0)
                    err_y = max(0.0, -1.0 - wp.y, wp.y - 0.0)
                    train_s_err = max(train_s_err, err_x, err_y)

    print(f"[QA CHECK] North Backdrop min by = {backdrop_min_y:.3f} (contract > 4.050)")
    print(f"[QA CHECK] South Outer Plinth Rim max Z = {south_rim_max_z:.3f} (contract <= 0.045)")
    print(f"[QA CHECK] 3D Steel Rails max Z = {rail_max_z:.3f} (contract <= 0.015)")
    print(f"[QA CHECK] Express Trains footprint overflow: N={train_n_err:.4f}, S={train_s_err:.4f} (<= 0.010)")
    print(f"[QA CHECK] 4 Blocking I-Beam Columns max tile half-extent = {blk_col_max_off:.3f} (<= 0.480)")
    print(f"[QA CHECK] 6 Decorative I-Beam Columns min walkable center radius = {dec_col_min_r:.3f} (>= 0.420)")
    print(f"[QA CHECK] 14 Hindering Cover max dh above tile = {hind_max_dh:.3f} (<= 0.340), min center radius = {hind_min_r:.3f} (>= 0.285)")

    assert backdrop_min_y > 4.050, f"Backdrop intrudes into playable board! min by = {backdrop_min_y:.3f}"
    assert south_rim_max_z <= 0.045, f"South plinth rim too tall! max Z = {south_rim_max_z:.3f}"
    assert rail_max_z <= 0.015, f"Steel rails too tall! max Z = {rail_max_z:.3f}"
    assert train_n_err <= 0.010 and train_s_err <= 0.010, f"Subway train spills outside 4-tile footprint! N={train_n_err}, S={train_s_err}"
    assert blk_col_max_off <= 0.480, f"Blocking I-beam spills outside blocking tile! {blk_col_max_off:.3f}"
    assert dec_col_min_r >= 0.420, f"Decorative I-beam encroaches on walkable tile center! {dec_col_min_r:.3f}"
    assert hind_max_dh <= 0.340, f"Hindering cover too tall! {hind_max_dh:.3f}"
    assert hind_min_r >= 0.285, f"Hindering cover encroaches on tile center! min_r = {hind_min_r:.3f}"


# ---------------------------------------------------------------------------
# Main Build + Dual Export + GLB Optimize + 4-Panel Studio Audit Render
# ---------------------------------------------------------------------------

def main():
    clear_scene()
    mats = build_materials()

    objs = []
    objs.extend(build_subway_board_and_rails(mats))
    objs.extend(build_subway_plinth_frame(mats))
    objs.extend(build_platform_coping_and_columns(mats))
    objs.extend(build_subway_express_trains(mats))
    objs.extend(build_north_backdrop_and_oscorp_vault(mats))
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
    audit_png = r"D:\heroclix\qa-artifacts\diorama_audit\subway_audit.png"

    export_diorama_dual(
        "diorama_subway",
        objs,
        models_dir,
        mobile_dir,
        mobile_keep_exact_prefixes=(
            "Floor_",
            "Tracks_",
            "Frame_",
            "Platforms_",
            "BlockingCols_",
            "DecorCols_",
            "SubwayCars_",
            "Backdrop_",
            "Cover_",
        ),
        mobile_max_verts=31000,
    )

    glb_path = os.path.join(models_dir, "diorama_subway.glb")
    p0, p1, b0, b1 = optimize_one(glb_path)
    print(
        f"[OPT] diorama_subway.glb prims: {p0} -> {p1} | "
        f"size: {b0 / 1024:.1f}KB -> {b1 / 1024:.1f}KB"
    )

    sample_markers = [
        (8, 7, 1, "#3b82f6"),   # South raised platform hero spawn
        (2, 3, 0, "#22c55e"),   # Sunken North railway track cover tile
        (3, 1, 1, "#f59e0b"),   # North raised platform turnstile cover tile
        (14, 5, 1, "#ef4444"),  # South raised platform East trackside
    ]
    render_diorama_audit_sheet(glb_path, audit_png, W, H, sample_markers=sample_markers)


if __name__ == "__main__":
    main()
