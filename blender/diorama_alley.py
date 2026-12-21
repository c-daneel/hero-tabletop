"""
HERO-TABLETOP — Full-3D Sculpted Tabletop Diorama Board:
ALLEYWAY AMBUSH (8x6) — Cozy Hell's Kitchen PBR Textured Edition (v2 Polished)

Museum-grade NYC Hell's Kitchen alley diorama sculpted closely to the approved
concept art and aligned 100% to the diorama_core.py 8x6 tactical square grid
contract (TILE_SIZE=1.0, ELEV_H=0.45):
  - Walkable 8x6 damp brick-cobblestone alleyway, dashed yellow curbs, warm
    amber & magenta-pink puddle reflections, concrete sidewalks, and twin
    elevated brick loading docks (0,2..3) & (7,2..3) textured via packed PBR
    `alley_board_albedo/normal/rough/emissive` (exact planar board UVs) +
    `alley_wall_albedo/normal/rough` on brick risers (seamless box UVs).
  - Stepped warm walnut collector wood plinth base (`SLAB_BOT_Z = -0.38` up to
    `z = -0.02`) framing the diorama with classic beveled picture-frame moldings
    while keeping North & South sightlines 100% open and low (`z <= -0.01`).
  - Twin Brick-and-Iron Elevated Fire-Escape Loading Docks at (0,2..3) & (7,2..3)
    with cantilevered stone coping ledges, ornate black wrought-iron picket
    railings along outer edges (`>= 0.44m` from tile centers), and cast-iron
    stoop staircases (`build_sculpted_staircase`) descending cleanly South.
  - Blocking Tile (3,2): Weathered Forest-Green Industrial Steel Dumpster
    (angled -8 deg inside tile, tapered ribbed steel bin, heavy rolled collar,
    side forklift pockets, safety stencil, twin sloped hinged dark-charcoal lids
    with ribs, handles & subtle yellow lip trim).
  - Blocking Tile (4,3): Classic Red-Brick Steam-Vent Chimney Column seated on a
    2-tier beveled concrete pedestal, textured brick shaft with corbelled band,
    deeply recessed dark-soot flue crown, and a prominent cozy glowing warm-amber
    vintage brass wall lantern mounted on its South face.
  - 6 Hindering Cover Tiles [(2,3), (5,2), (1,4), (6,1), (2,1), (5,4)]:
    cohesive L-shaped rim-clustered street cover piles (`height <= 0.32m`, center
    radius `>= 0.285m` clear) with chunky slatted wooden delivery crates, bright
    orange-and-white safety traffic cones, and plump slumped glossy charcoal
    tied trash bags.
  - Cutaway Stepped Red-Brick Tenement Facades framing BOTH West (`bx <= -4.26`)
    and East (`bx >= +4.26`) outer rims: segmented weathered stone coping caps,
    recessed warm-lit amber & dark evening apartment windows (ZERO Z-fighting
    offsets >= 14mm), ornate black wrought-iron mini fire-escape balconies on
    outer & inner walls, miniature glowing brass wall sconces above the docks,
    3 tall vintage black cast-iron NYC streetlamps with glowing warm-amber glass
    lanterns rising above the brick roofline, and the East-rim cozy Bodega / Pizza
    Storefront with 11-stripe crimson-and-cream angled fabric awning, glowing
    warm-pink neon window, neon sign tube & corrugated roll-down shutter!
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
# Exact 8x6 Tactical Grid Contract (from src/game/map.ts)
# ---------------------------------------------------------------------------
W = 8
H = 6

TEX_DIR = os.path.join(SCRIPT_DIR, "diorama_tex")

ELEV_TILES = {(0, 2), (0, 3), (7, 2), (7, 3)}
DUMPSTER_TILE = (3, 2)
CHIMNEY_TILE = (4, 3)
BLOCKING_TILES = {DUMPSTER_TILE, CHIMNEY_TILE}
HINDERING_TILES = [(2, 3), (5, 2), (1, 4), (6, 1), (2, 1), (5, 4)]

assert len(ELEV_TILES) == 4
assert len(BLOCKING_TILES) == 2
assert len(set(HINDERING_TILES)) == 6
assert not (ELEV_TILES & BLOCKING_TILES)
assert not (ELEV_TILES & set(HINDERING_TILES))
assert not (BLOCKING_TILES & set(HINDERING_TILES))


# ---------------------------------------------------------------------------
# Clean Low-Poly Architectural BMesh Helpers (Closed Manifolds, Zero Bloat)
# ---------------------------------------------------------------------------

def bm_append_box(bm, center, size, rot_mat3=None, bevel=0.0):
    """Append an exact transformed solid box (optionally 1-seg beveled) into bm."""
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


def bm_append_tapered_box(bm, center_xy, z_bot, z_top, sx_bot, sy_bot, sx_top, sy_top, rot_mat3=None, pivot=None):
    """Append a closed tapered rectangular frustum (for dumpster bin & lantern hoods)."""
    hx0, hy0 = sx_bot * 0.5, sy_bot * 0.5
    hx1, hy1 = sx_top * 0.5, sy_top * 0.5
    cx, cy = center_xy
    tmp = bmesh.new()
    b0 = tmp.verts.new(Vector((cx - hx0, cy - hy0, z_bot)))
    b1 = tmp.verts.new(Vector((cx + hx0, cy - hy0, z_bot)))
    b2 = tmp.verts.new(Vector((cx + hx0, cy + hy0, z_bot)))
    b3 = tmp.verts.new(Vector((cx - hx0, cy + hy0, z_bot)))
    t0 = tmp.verts.new(Vector((cx - hx1, cy - hy1, z_top)))
    t1 = tmp.verts.new(Vector((cx + hx1, cy - hy1, z_top)))
    t2 = tmp.verts.new(Vector((cx + hx1, cy + hy1, z_top)))
    t3 = tmp.verts.new(Vector((cx - hx1, cy + hy1, z_top)))
    tmp.faces.new((b3, b2, b1, b0))
    tmp.faces.new((t0, t1, t2, t3))
    tmp.faces.new((b0, b1, t1, t0))
    tmp.faces.new((b1, b2, t2, t1))
    tmp.faces.new((b2, b3, t3, t2))
    tmp.faces.new((b3, b0, t0, t3))
    if rot_mat3 is not None:
        pv = Vector(pivot) if pivot is not None else Vector((cx, cy, (z_bot + z_top) * 0.5))
        mat = Matrix.Translation(pv) @ rot_mat3.to_4x4() @ Matrix.Translation(-pv)
        bmesh.ops.transform(tmp, matrix=mat, verts=tmp.verts)
    bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces)
    vmap = [bm.verts.new(v.co) for v in tmp.verts]
    for f in tmp.faces:
        bm.faces.new([vmap[v.index] for v in f.verts])
    tmp.free()


def bm_append_cyl(bm, center, r1, r2, depth, rot_mat3=None, segs=10, cap_ends=True):
    """Append a crisp low-poly cylinder or tapered cone."""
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


def bm_append_extrude_y(bm, xz_pts, y0, y1):
    """Extrude a closed 2D (x, z) profile along Y from y0..y1 (ideal for sloped awnings!)."""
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


def bm_append_tube_path(bm, pts, radius, segs=6):
    """Sweep a crisp closed low-poly tube cleanly along exact 3D world points."""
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
    tmp_faces = []
    for i in range(len(rings) - 1):
        r0, r1 = rings[i], rings[i + 1]
        for s in range(segs):
            ns = (s + 1) % segs
            tmp_faces.append(bm.faces.new((r0[s], r0[ns], r1[ns], r1[s])))
    tmp_faces.append(bm.faces.new(list(reversed(rings[0]))))
    tmp_faces.append(bm.faces.new(rings[-1]))
    bmesh.ops.recalc_face_normals(bm, faces=tmp_faces)


def bm_to_obj(bm, name, mat, smooth=False, box_uv_scale=None):
    """Finalize a BMesh into a linked Blender object with clean outward normals."""
    if len(bm.faces) == 0:
        bm.free()
        return None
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
# 1. Material Palette (Packed PBR Textures + Rich Hell's Kitchen Materials)
# ---------------------------------------------------------------------------

def build_materials():
    mats = {}

    # Packed PBR Board Surface (Alley cobblestones, sidewalks, puddles, golden/pink bounces!)
    mats["board"] = make_textured_pbr_mat(
        "Mat_AlleyBoard",
        os.path.join(TEX_DIR, "alley_board_albedo.jpg"),
        normal_path=os.path.join(TEX_DIR, "alley_board_normal.png"),
        rough_path=os.path.join(TEX_DIR, "alley_board_rough.jpg"),
        emissive_path=os.path.join(TEX_DIR, "alley_board_emissive.jpg"),
        metallic=0.0,
        roughness=0.76,
        normal_strength=0.95,
        emission_strength=0.65,
        mobile_mat_type=5,
        mobile_hex="#685b55",
    )

    # Packed PBR Red-Brick Tenement & Chimney Masonry
    mats["brick_wall"] = make_textured_pbr_mat(
        "Mat_AlleyWall",
        os.path.join(TEX_DIR, "alley_wall_albedo.jpg"),
        normal_path=os.path.join(TEX_DIR, "alley_wall_normal.png"),
        rough_path=os.path.join(TEX_DIR, "alley_wall_rough.jpg"),
        metallic=0.0,
        roughness=0.84,
        normal_strength=1.00,
        mobile_mat_type=7,
        mobile_hex="#8f4030",
    )

    # Stepped Collector Walnut Plinth (rich warm mahogany-walnut satin luster!)
    mats["walnut_dark"] = make_diorama_mat("Mat_WalnutDark", "#442614", roughness=0.30, metallic=0.0, mobile_mat_type=0)
    mats["walnut_mid"] = make_diorama_mat("Mat_WalnutMid", "#603920", roughness=0.28, metallic=0.0, mobile_mat_type=0)
    mats["walnut_deep"] = make_diorama_mat("Mat_WalnutDeep", "#2a160b", roughness=0.34, metallic=0.0, mobile_mat_type=0)

    # Architectural Concrete, Coping, Sills & Light-Matched Outer Sidewalk Aprons
    mats["concrete_light"] = make_diorama_mat("Mat_ConcreteLight", "#8c887f", roughness=0.84, mobile_mat_type=0)
    mats["concrete_mid"] = make_diorama_mat("Mat_ConcreteMid", "#726e66", roughness=0.86, mobile_mat_type=0)
    mats["concrete_dark"] = make_diorama_mat("Mat_ConcreteDark", "#4d4a45", roughness=0.88, mobile_mat_type=0)
    mats["sidewalk_amber"] = make_diorama_mat("Mat_SidewalkAmber", "#b5a07f", roughness=0.84, mobile_mat_type=0)
    mats["sidewalk_warm"] = make_diorama_mat("Mat_SidewalkWarm", "#998f7f", roughness=0.84, mobile_mat_type=0)
    mats["sidewalk_pink"] = make_diorama_mat("Mat_SidewalkPink", "#9c8292", roughness=0.84, mobile_mat_type=0)
    mats["sidewalk_cool"] = make_diorama_mat("Mat_SidewalkCool", "#807e79", roughness=0.84, mobile_mat_type=0)
    mats["mortar_dark"] = make_diorama_mat("Mat_MortarDark", "#1d1a19", roughness=0.94, mobile_mat_type=0)

    # Wrought-Iron, Cast-Iron & Aged Brass
    mats["iron_black"] = make_diorama_mat("Mat_IronBlack", "#1c2026", roughness=0.38, metallic=0.72, mobile_mat_type=1)
    mats["iron_dark"] = make_diorama_mat("Mat_IronDark", "#343b45", roughness=0.44, metallic=0.66, mobile_mat_type=1)
    mats["brass_aged"] = make_diorama_mat("Mat_BrassAged", "#b8893c", roughness=0.28, metallic=0.84, mobile_mat_type=1)

    # Weathered Forest-Green Industrial Steel Dumpster (rich contrast against dark alley!)
    mats["dumpster_green"] = make_diorama_mat("Mat_DumpsterGreen", "#3a6b41", roughness=0.56, metallic=0.20, mobile_mat_type=0)
    mats["dumpster_green_dk"] = make_diorama_mat("Mat_DumpsterGreenDk", "#26492b", roughness=0.64, metallic=0.24, mobile_mat_type=0)
    mats["dumpster_rust"] = make_diorama_mat("Mat_DumpsterRust", "#4b382a", roughness=0.78, metallic=0.18, mobile_mat_type=0)
    mats["dumpster_lid"] = make_diorama_mat("Mat_DumpsterLid", "#1a1e23", roughness=0.44, metallic=0.14, mobile_mat_type=0)
    mats["dumpster_yellow"] = make_diorama_mat("Mat_DumpsterYellow", "#eab132", roughness=0.46, metallic=0.05, mobile_mat_type=0)

    # Cozy Street Cover (Wooden Crates, Safety Traffic Cones, Glossy Tied Trash Bags)
    mats["crate_wood"] = make_diorama_mat("Mat_CrateWood", "#a57446", roughness=0.78, mobile_mat_type=0)
    mats["crate_wood_in"] = make_diorama_mat("Mat_CrateWoodIn", "#7c522f", roughness=0.84, mobile_mat_type=0)
    mats["cone_orange"] = make_diorama_mat("Mat_ConeOrange", "#f5671a", roughness=0.44, mobile_mat_type=0)
    mats["cone_white"] = make_diorama_mat("Mat_ConeWhite", "#f1f5f9", roughness=0.34, mobile_mat_type=0)
    mats["trash_bag"] = make_diorama_mat("Mat_TrashBag", "#151920", roughness=0.22, metallic=0.04, mobile_mat_type=0)

    # East Bodega Storefront, Awning & Tenement Wood/Glass
    mats["awning_red"] = make_diorama_mat("Mat_AwningRed", "#c22c28", roughness=0.72, mobile_mat_type=0)
    mats["awning_cream"] = make_diorama_mat("Mat_AwningCream", "#f2eadc", roughness=0.72, mobile_mat_type=0)
    mats["store_green"] = make_diorama_mat("Mat_StoreGreen", "#1d382c", roughness=0.60, mobile_mat_type=0)
    mats["door_wood"] = make_diorama_mat("Mat_DoorWood", "#5d3b27", roughness=0.74, mobile_mat_type=0)
    mats["window_frame"] = make_diorama_mat("Mat_WindowFrame", "#292220", roughness=0.64, mobile_mat_type=0)
    mats["window_dark"] = make_diorama_mat("Mat_WindowDark", "#1c2635", roughness=0.22, metallic=0.16, mobile_mat_type=0)

    # Cozy Hell's Kitchen Emissive Accents (Warm Amber + Bodega Pink Neon!)
    mats["glow_lantern"] = make_diorama_mat(
        "Mat_GlowLantern", "#ffd685", roughness=0.18,
        emission_hex="#ffad3d", emission_strength=4.4, mobile_mat_type=3,
    )
    mats["glow_window"] = make_diorama_mat(
        "Mat_GlowWindow", "#ffca75", roughness=0.26,
        emission_hex="#f79f3b", emission_strength=2.2, mobile_mat_type=3,
    )
    mats["glow_pink"] = make_diorama_mat(
        "Mat_GlowPink", "#ff80d0", roughness=0.22,
        emission_hex="#f23da5", emission_strength=2.9, mobile_mat_type=3,
    )
    mats["glow_pink_tube"] = make_diorama_mat(
        "Mat_GlowPinkTube", "#ffc4ee", roughness=0.16,
        emission_hex="#ff3eb5", emission_strength=5.0, mobile_mat_type=3,
    )

    return mats


# ---------------------------------------------------------------------------
# 2. Carved 8x6 Board Surface + Light-Matched Outer Sidewalk Aprons & Docks
# ---------------------------------------------------------------------------

def build_alley_board(mats):
    objs = []
    rng = random.Random(108)
    z_gnd = elev_z(0)   # -0.008
    z_elev = elev_z(1)  #  0.442
    slab_z0 = -0.155

    tile_specs = {}
    for gy in range(H):
        for gx in range(W):
            jitter = rng.uniform(-0.025, 0.025)
            if (gx, gy) in ELEV_TILES:
                warm = 0.04 if gx == 0 else 0.0
                tile_specs[(gx, gy)] = {
                    "z_top": z_elev,
                    "z_bot": slab_z0,
                    "top_srgb": hex_vary("#b55c42", jitter, warm_shift=warm),
                    "side_srgb": hex_vary("#8b3e2f", jitter),
                    "shrink": 0.006,
                    "bevel_xy": 0.024,
                    "bevel_z": 0.016,
                }
            elif gx in (0, W - 1):
                if gx == 0:
                    base_hex = "#b8a789" if gy in (0, 1) else "#a39988"
                else:
                    base_hex = "#a98ca0" if gy in (0, 1) else "#8d8a84"
                tile_specs[(gx, gy)] = {
                    "z_top": z_gnd,
                    "z_bot": slab_z0,
                    "top_srgb": hex_vary(base_hex, jitter * 0.8),
                    "side_srgb": hex_vary("#65615b", jitter * 0.5),
                    "shrink": 0.006,
                    "bevel_xy": 0.020,
                    "bevel_z": 0.014,
                }
            else:
                warm = 0.05 if gx <= 2 else (-0.01 if gx >= 5 else 0.02)
                base_hex = "#5a4d45" if gx in (1, 2) else ("#594652" if (gx >= 5 and gy <= 2) else "#4b413d")
                tile_specs[(gx, gy)] = {
                    "z_top": z_gnd,
                    "z_bot": slab_z0,
                    "top_srgb": hex_vary(base_hex, jitter, warm_shift=warm),
                    "side_srgb": hex_vary("#36302e", jitter * 0.5),
                    "shrink": 0.008,
                    "bevel_xy": 0.022,
                    "bevel_z": 0.014,
                }

    board_obj = build_carved_board_surface(
        "Floor_AlleyBoard",
        W,
        H,
        tile_specs,
        mats["board"],
        slab_bot_z=slab_z0,
        wall_mat=mats["brick_wall"],
        wall_uv_scale=1.15,
    )
    objs.append(board_obj)

    # Solid dark mortar under-backing strictly 16mm below elev_z(0) so zero hairline gaps ever show
    bm_mortar = bmesh.new()
    bm_append_box(bm_mortar, (0.0, 0.0, -0.090), (W + 0.02, H + 0.02, 0.132))
    objs.append(bm_to_obj(bm_mortar, "Floor_MortarBack", mats["mortar_dark"]))

    # Light-matched outer sidewalk concrete aprons (|bx| in [4.006, 4.28]) seamlessly blending board glow!
    bm_ap_amb = bmesh.new()
    bm_ap_wrm = bmesh.new()
    bm_ap_pnk = bmesh.new()
    bm_ap_col = bmesh.new()
    bm_dock_ext = bmesh.new()

    for sx in (-1.0, 1.0):
        ax = sx * 4.145
        for gy in (0, 1, 4, 5):
            _, by = tile_xy(0, gy, W, H)
            if sx < 0:
                dst = bm_ap_amb if gy in (0, 1) else bm_ap_wrm
            else:
                dst = bm_ap_pnk if gy in (0, 1) else bm_ap_col
            bm_append_box(
                dst,
                (ax, by, (slab_z0 + z_gnd) * 0.5),
                (0.278, 0.992, z_gnd - slab_z0),
                bevel=0.012,
            )
        # Flush elevated brick dock wall-join extension for gy in (2, 3), meeting tenement brick wall cleanly!
        bm_append_box(
            bm_dock_ext,
            (ax, 0.0, (slab_z0 + z_elev) * 0.5),
            (0.278, 1.990, z_elev - slab_z0),
            bevel=0.012,
        )

    objs.append(bm_to_obj(bm_ap_amb, "Floor_ApronWestN", mats["sidewalk_amber"]))
    objs.append(bm_to_obj(bm_ap_wrm, "Floor_ApronWestS", mats["sidewalk_warm"]))
    objs.append(bm_to_obj(bm_ap_pnk, "Floor_ApronEastN", mats["sidewalk_pink"]))
    objs.append(bm_to_obj(bm_ap_col, "Floor_ApronEastS", mats["sidewalk_cool"]))
    objs.append(bm_to_obj(bm_dock_ext, "Floor_DockWallJoin", mats["brick_wall"], box_uv_scale=1.15))
    return objs


# ---------------------------------------------------------------------------
# 3. Stepped Warm Walnut Collector Wood Plinth Base (Open North & South!)
# ---------------------------------------------------------------------------

def build_walnut_plinth(mats):
    """
    Museum-grade 3-stepped beveled collector walnut plinth (`SLAB_BOT_Z = -0.38`
    up to `z = -0.022`), matching the exact carved picture-frame display base
    in the concept art. North & South edges stay completely open & low (`z <= -0.010`)!
    """
    objs = []
    bm_dark = bmesh.new()
    bm_mid = bmesh.new()
    bm_deep = bmesh.new()
    bm_curb = bmesh.new()

    # Tier 1: Wide bottom beveled foot molding (z = -0.380 .. -0.266)
    bm_append_box(bm_dark, (0.0, 0.0, -0.323), (10.28, 7.20, 0.114), bevel=0.024)

    # Tier 2: Crisp recessed shadow-groove step (z = -0.266 .. -0.224)
    bm_append_box(bm_deep, (0.0, 0.0, -0.245), (9.90, 6.82, 0.042), bevel=0.008)

    # Tier 3: Rich satin mid-walnut chamfered molding (z = -0.224 .. -0.128)
    bm_append_box(bm_mid, (0.0, 0.0, -0.176), (9.78, 6.70, 0.096), bevel=0.022)

    # Tier 4: Upper walnut collector plinth collar framing the concrete slab (z = -0.128 .. -0.024)
    bm_append_box(bm_dark, (0.0, 0.0, -0.076), (9.42, 6.36, 0.104), bevel=0.016)

    # Clean dark-concrete diorama slab skirt framing the exposed North & South edges (z = -0.148 .. -0.010)
    for sy in (-1.0, 1.0):
        bm_append_box(bm_curb, (0.0, sy * 3.040, -0.079), (8.56, 0.068, 0.138), bevel=0.010)

    objs.append(bm_to_obj(bm_dark, "Frame_WalnutDark", mats["walnut_dark"]))
    objs.append(bm_to_obj(bm_mid, "Frame_WalnutMid", mats["walnut_mid"]))
    objs.append(bm_to_obj(bm_deep, "Frame_WalnutDeep", mats["walnut_deep"]))
    objs.append(bm_to_obj(bm_curb, "Frame_SlabCurb", mats["concrete_dark"]))
    return objs


# ---------------------------------------------------------------------------
# 4. Twin Brick-and-Iron Elevated Fire-Escape Loading Docks & Stoop Stairs
# ---------------------------------------------------------------------------

def build_elevated_docks_and_stairs(mats):
    objs = []
    z_gnd = elev_z(0)   # -0.008
    z_plat = elev_z(1)  #  0.442

    bm_coping = bmesh.new()
    bm_iron_blk = bmesh.new()
    bm_iron_dk = bmesh.new()

    rail_bot_z = z_plat + 0.036   # 0.478
    rail_mid_z = z_plat + 0.228   # 0.670
    rail_top_z = z_plat + 0.288   # 0.730
    post_top_z = z_plat + 0.312   # 0.754

    def add_newel_post(px, py, z0=z_plat - 0.01, z1=post_top_z):
        bm_append_box(bm_iron_blk, (px, py, (z0 + z1) * 0.5), (0.044, 0.044, z1 - z0), bevel=0.004)
        bm_append_box(bm_iron_blk, (px, py, z1 + 0.010), (0.056, 0.056, 0.018), bevel=0.003)
        bm_append_tapered_box(bm_iron_blk, (px, py), z1 + 0.019, z1 + 0.046, 0.038, 0.038, 0.006, 0.006)

    def add_railing_run(p0, p1, n_pickets):
        v0 = Vector((p0[0], p0[1], 0.0))
        v1 = Vector((p1[0], p1[1], 0.0))
        delta = v1 - v0
        length = delta.length
        if length < 0.05:
            return
        mid = (v0 + v1) * 0.5
        ang = math.atan2(delta.y, delta.x)
        rm = rot_deg(0.0, 0.0, math.degrees(ang))

        bm_append_box(bm_iron_blk, (mid.x, mid.y, rail_top_z), (length, 0.028, 0.022), rm, bevel=0.003)
        bm_append_box(bm_iron_blk, (mid.x, mid.y, rail_mid_z), (length, 0.018, 0.014), rm)
        bm_append_box(bm_iron_blk, (mid.x, mid.y, rail_bot_z), (length, 0.022, 0.016), rm)

        for i in range(1, n_pickets):
            t = i / float(n_pickets)
            p = v0.lerp(v1, t)
            bm_append_box(
                bm_iron_blk,
                (p.x, p.y, (rail_bot_z + rail_top_z) * 0.5),
                (0.013, 0.013, rail_top_z - rail_bot_z),
                rm,
            )
            pm = v0.lerp(v1, (i - 0.5) / float(n_pickets))
            bm_append_box(
                bm_iron_dk,
                (pm.x, pm.y, (rail_mid_z + rail_top_z) * 0.5),
                (0.024, 0.014, 0.024),
                rot_deg(0.0, 45.0, math.degrees(ang)),
            )

    for tag, sx in (("W", -1.0), ("E", 1.0)):
        inner_x = sx * 3.00
        rail_x = sx * 3.042
        rail_ny = 0.958
        rail_sy = -0.958
        wall_join_x = sx * 4.25

        # Concrete coping trim ledge tucked 16mm below top surface (z = 0.376 .. 0.426)
        bm_append_box(bm_coping, (inner_x - sx * 0.014, 0.0, z_plat - 0.041), (0.056, 2.02, 0.050), bevel=0.006)
        bm_append_box(bm_coping, (sx * 3.63,  1.012, z_plat - 0.041), (1.28, 0.052, 0.050), bevel=0.006)
        bm_append_box(bm_coping, (sx * 3.63, -1.012, z_plat - 0.041), (1.28, 0.052, 0.050), bevel=0.006)

        # Concrete bottom foundation curb along alley-facing brick riser
        bm_append_box(bm_coping, (inner_x - sx * 0.010, 0.0, z_gnd + 0.032), (0.042, 2.01, 0.064), bevel=0.006)
        bm_append_box(bm_coping, (sx * 3.63,  1.008, z_gnd + 0.032), (1.27, 0.040, 0.064), bevel=0.006)

        # Ornate wrought-iron railings along inner alley edge & North end (South end open for stairs!)
        add_newel_post(rail_x, rail_sy)
        add_newel_post(rail_x, 0.0)
        add_newel_post(rail_x, rail_ny)
        add_newel_post(sx * 3.64, rail_ny)
        stair_cx = sx * 3.50
        stair_half_w = 0.34
        out_post_x = sx * 3.92
        add_newel_post(out_post_x, rail_sy)

        add_railing_run((rail_x, rail_sy), (rail_x, 0.0), 9)
        add_railing_run((rail_x, 0.0), (rail_x, rail_ny), 9)
        add_railing_run((rail_x, rail_ny), (sx * 3.64, rail_ny), 6)
        add_railing_run((sx * 3.64, rail_ny), (wall_join_x, rail_ny), 6)
        add_railing_run((out_post_x, rail_sy), (wall_join_x, rail_sy), 3)

        # Black cast-iron stoop staircase descending South onto (0,4) / (7,4)
        stair_run = 0.35
        stair_cy = -1.165
        steps = 5
        objs.extend(build_sculpted_staircase(
            f"Docks_{tag}_Stair",
            stair_cx,
            stair_cy,
            z_gnd,
            z_plat,
            "+Y",
            width=stair_half_w * 2.0,
            mat=mats["iron_dark"],
            steps=steps,
            run=stair_run,
            side_curbs=True,
            curb_mat=mats["iron_black"],
        ))

        step_d = stair_run / steps
        step_h = (z_plat - z_gnd) / steps
        for i in range(steps):
            y_lip = stair_cy - stair_run * 0.5 + i * step_d + 0.012
            zs = z_gnd + (i + 1) * step_h - 0.002
            bm_append_box(bm_iron_blk, (stair_cx, y_lip, zs), (stair_half_w * 2.0 - 0.02, 0.022, 0.016))

        for rx in (rail_x, out_post_x):
            y_bot = stair_cy - stair_run * 0.5 + 0.018
            y_top = rail_sy
            z_b0 = z_gnd - 0.004
            z_b1 = z_gnd + 0.300
            z_t1 = rail_top_z
            bm_append_box(bm_iron_blk, (rx, y_bot, (z_b0 + z_b1) * 0.5), (0.036, 0.036, z_b1 - z_b0), bevel=0.004)
            bm_append_box(bm_iron_blk, (rx, y_bot, z_b1 + 0.010), (0.046, 0.046, 0.016), bevel=0.003)
            bm_append_tube_path(bm_iron_blk, [(rx, y_bot, z_b1 - 0.01), (rx, y_top, z_t1)], radius=0.014, segs=6)
            bm_append_tube_path(bm_iron_blk, [(rx, y_bot, z_b1 - 0.11), (rx, y_top, z_t1 - 0.11)], radius=0.009, segs=5)
            for t in (0.34, 0.67):
                ym = y_bot + (y_top - y_bot) * t
                zm_bot = z_gnd + (z_plat - z_gnd) * t + 0.02
                zm_top = (z_b1 - 0.01) + (z_t1 - (z_b1 - 0.01)) * t
                bm_append_box(bm_iron_blk, (rx, ym, (zm_bot + zm_top) * 0.5), (0.012, 0.012, zm_top - zm_bot))

    objs.append(bm_to_obj(bm_coping, "Docks_StoneCoping", mats["concrete_mid"]))
    objs.append(bm_to_obj(bm_iron_blk, "Docks_IronRailings", mats["iron_black"]))
    objs.append(bm_to_obj(bm_iron_dk, "Docks_IronAccents", mats["iron_dark"]))
    return objs


# ---------------------------------------------------------------------------
# 5. Blocking Tile (3,2): Weathered Forest-Green Industrial Steel Dumpster
# ---------------------------------------------------------------------------

def build_blocking_dumpster(mats):
    """
    Sculpts the centerpiece weathered forest-green industrial steel dumpster at
    blocking tile (3,2) (`bx = -0.5, by = +0.5`), angled -8 deg inside the tile
    matching the concept art's bold hero stance, with strict <= 0.48m half-extent!
    """
    cx, cy = tile_xy(*DUMPSTER_TILE, W, H)
    z0 = elev_z(0)
    yaw_deg = -8.0
    rm = rot_deg(0.0, 0.0, yaw_deg)
    pivot = Vector((cx, cy, z0))

    def to_w(lx, ly, lz):
        return pivot + (rm @ Vector((lx, ly, lz)))

    bm_green = bmesh.new()
    bm_green_dk = bmesh.new()
    bm_rust = bmesh.new()
    bm_lid = bmesh.new()
    bm_yellow = bmesh.new()
    bm_dark = bmesh.new()

    # 1. Heavy cast-steel corner skids & bottom pan
    for sx in (-0.29, 0.29):
        for sy in (-0.19, 0.19):
            bm_append_box(bm_dark, to_w(sx, sy, 0.024), (0.098, 0.078, 0.048), rm, bevel=0.005)
    bm_append_box(bm_dark, to_w(0.0, 0.0, 0.038), (0.66, 0.44, 0.026), rm)

    # 2. Tapered forest-green steel main bin body (chunky hero silhouette, z = 0.044 .. 0.545)
    bm_append_tapered_box(
        bm_green,
        (cx, cy),
        z0 + 0.044,
        z0 + 0.545,
        0.70,
        0.46,
        0.78,
        0.54,
        rot_mat3=rm,
        pivot=pivot,
    )

    # Subtle weathered lower rust/grime skirt band along base edge
    for sy_dir in (-1.0, 1.0):
        bm_append_box(bm_rust, to_w(0.0, sy_dir * 0.240, 0.088), (0.71, 0.018, 0.056), rm)
    for sx_dir in (-1.0, 1.0):
        bm_append_box(bm_rust, to_w(sx_dir * 0.360, 0.0, 0.088), (0.018, 0.47, 0.056), rm)

    # 3. Heavy rolled top perimeter rim collar (z = 0.525 .. 0.572)
    bm_append_box(bm_green_dk, to_w(0.0, 0.0, 0.548), (0.82, 0.58, 0.046), rm, bevel=0.008)

    # 4. Welded structural vertical & horizontal reinforcement ribs
    for rx in (-0.25, 0.0, 0.25):
        for sy_dir in (-1.0, 1.0):
            tilt = rot_deg(sy_dir * -4.6, 0.0, 0.0)
            bm_append_box(bm_green_dk, to_w(rx, sy_dir * 0.256, 0.295), (0.036, 0.026, 0.44), rm @ tilt, bevel=0.004)
    for sy_dir in (-1.0, 1.0):
        bm_append_box(bm_green_dk, to_w(0.0, sy_dir * 0.248, 0.165), (0.74, 0.024, 0.038), rm, bevel=0.004)
        bm_append_box(bm_green_dk, to_w(0.0, sy_dir * 0.270, 0.425), (0.78, 0.024, 0.034), rm, bevel=0.004)

    # Corner angle-iron bumpers
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            bm_append_box(bm_green_dk, to_w(sx * 0.372, sy * 0.252, 0.295), (0.046, 0.046, 0.46), rm, bevel=0.005)

    # 5. Protruding Side Forklift Lift-Pocket Channels (BOTH -X and +X ends!)
    for sx in (-1.0, 1.0):
        bm_append_box(bm_green_dk, to_w(sx * 0.394, 0.0, 0.330), (0.062, 0.44, 0.094), rm, bevel=0.005)
        for sy in (-1.0, 1.0):
            bm_append_box(bm_dark, to_w(sx * 0.398, sy * 0.224, 0.330), (0.038, 0.016, 0.062), rm)
        bm_append_cyl(
            bm_dark,
            to_w(sx * 0.415, 0.16, 0.490),
            0.018,
            0.018,
            0.056,
            rot_mat3=rm @ rot_deg(0.0, 90.0, 0.0),
            segs=8,
        )

    # 6. Weathered yellow industrial safety stencil & corner safety bars (proud +14mm!)
    bm_append_box(bm_yellow, to_w(-0.11, -0.280, 0.475), (0.155, 0.014, 0.038), rm, bevel=0.002)
    bm_append_box(bm_yellow, to_w( 0.15, -0.280, 0.475), (0.092, 0.014, 0.026), rm, bevel=0.002)
    for sx in (-0.34, 0.34):
        bm_append_box(bm_yellow, to_w(sx, -0.280, 0.482), (0.028, 0.014, 0.072), rm)

    # 7. Twin Hinged Sloped Dark-Charcoal Lids with crisp longitudinal ribs & yellow handles!
    lid_tilt = rot_deg(7.5, 0.0, 0.0)
    rm_lid = rm @ lid_tilt
    bm_append_box(bm_green_dk, to_w(0.0, 0.255, 0.594), (0.78, 0.044, 0.070), rm, bevel=0.004)
    for sx in (-0.375, 0.375):
        bm_append_box(bm_green_dk, to_w(sx, 0.03, 0.578), (0.036, 0.48, 0.044), rm_lid, bevel=0.004)

    for side_x in (-0.198, 0.198):
        bm_append_box(bm_lid, to_w(side_x, 0.0, 0.614), (0.378, 0.565, 0.034), rm_lid, bevel=0.006)
        for rx_off in (-0.132, -0.045, 0.045, 0.132):
            bm_append_box(bm_lid, to_w(side_x + rx_off, 0.005, 0.635), (0.028, 0.475, 0.022), rm_lid, bevel=0.003)
        # Front lip overhang & subtle yellow pull handle trim
        bm_append_box(bm_lid, to_w(side_x, -0.288, 0.568), (0.370, 0.026, 0.046), rm, bevel=0.004)
        bm_append_box(bm_yellow, to_w(side_x, -0.302, 0.572), (0.148, 0.016, 0.018), rm, bevel=0.002)
        for hx_off in (-0.115, 0.115):
            bm_append_cyl(
                bm_dark,
                to_w(side_x + hx_off, 0.282, 0.642),
                0.018,
                0.018,
                0.066,
                rot_mat3=rm @ rot_deg(0.0, 90.0, 0.0),
                segs=8,
            )

    objs = [
        bm_to_obj(bm_green, "Dumpster_BodyGreen", mats["dumpster_green"]),
        bm_to_obj(bm_green_dk, "Dumpster_RibsTrim", mats["dumpster_green_dk"]),
        bm_to_obj(bm_rust, "Dumpster_RustWear", mats["dumpster_rust"]),
        bm_to_obj(bm_lid, "Dumpster_Lids", mats["dumpster_lid"]),
        bm_to_obj(bm_yellow, "Dumpster_YellowTrim", mats["dumpster_yellow"]),
        bm_to_obj(bm_dark, "Dumpster_Hardware", mats["iron_black"]),
    ]
    return [o for o in objs if o is not None]


# ---------------------------------------------------------------------------
# 6. Blocking Tile (4,3): Red-Brick Steam-Vent Chimney Column + Brass Lantern
# ---------------------------------------------------------------------------

def build_blocking_chimney(mats):
    """
    Sculpts the iconic red-brick steam-vent chimney column at blocking tile (4,3)
    (`bx = +0.5, by = -0.5`):
      - 2-tier beveled concrete pedestal base (`0.84 x 0.84m` -> `0.60 x 0.60m`)
      - Fine-coursed red-brick masonry shaft (`box_uv_scale=0.72`) with brick corbel band
      - Heavy stepped concrete chimney crown with REAL deeply recessed dark-soot flue
      - Prominent cozy glowing warm-amber vintage brass wall lantern on South face (`-Y`)!
    """
    cx, cy = tile_xy(*CHIMNEY_TILE, W, H)
    z0 = elev_z(0)

    bm_conc_lt = bmesh.new()
    bm_conc_md = bmesh.new()
    bm_brick = bmesh.new()
    bm_soot = bmesh.new()
    bm_brass = bmesh.new()
    bm_iron = bmesh.new()
    bm_glow = bmesh.new()

    # 1. Two-tier beveled concrete pedestal base (half-extent 0.42m <= 0.48m!)
    bm_append_box(bm_conc_lt, (cx, cy, z0 + 0.040), (0.84, 0.84, 0.080), bevel=0.016)
    bm_append_box(bm_conc_md, (cx, cy, z0 + 0.120), (0.60, 0.60, 0.088), bevel=0.014)

    # 2. Tall red-brick masonry shaft + plinth collar + corbelled belt band
    bm_append_box(bm_brick, (cx, cy, z0 + 0.640), (0.46, 0.46, 0.960), bevel=0.008)
    bm_append_box(bm_brick, (cx, cy, z0 + 0.995), (0.51, 0.51, 0.072), bevel=0.008)
    bm_append_box(bm_brick, (cx, cy, z0 + 0.195), (0.50, 0.50, 0.068), bevel=0.006)

    # 3. Heavy stepped concrete chimney crown with REAL deeply recessed hollow square flue!
    bm_append_box(bm_conc_md, (cx, cy, z0 + 1.115), (0.53, 0.53, 0.044), bevel=0.008)
    cw_h = 0.160
    cw_zc = z0 + 1.135 + cw_h * 0.5
    wall_t = 0.160
    bm_append_box(bm_conc_lt, (cx, cy + 0.210, cw_zc), (0.58, wall_t, cw_h), bevel=0.010)
    bm_append_box(bm_conc_lt, (cx, cy - 0.210, cw_zc), (0.58, wall_t, cw_h), bevel=0.010)
    bm_append_box(bm_conc_lt, (cx - 0.210, cy, cw_zc), (wall_t, 0.265, cw_h), bevel=0.010)
    bm_append_box(bm_conc_lt, (cx + 0.210, cy, cw_zc), (wall_t, 0.265, cw_h), bevel=0.010)

    # Recessed dark-soot interior flue shaft & floor plug
    bm_append_box(bm_soot, (cx, cy, z0 + 1.132), (0.262, 0.262, 0.032))
    for sy in (-1.0, 1.0):
        bm_append_box(bm_soot, (cx, cy + sy * 0.126, z0 + 1.205), (0.254, 0.014, 0.130))
    for sx in (-1.0, 1.0):
        bm_append_box(bm_soot, (cx + sx * 0.126, cy, z0 + 1.205), (0.014, 0.240, 0.130))

    # 4. Cast-iron soot cleanout access door on North face (+Y)
    bm_append_box(bm_iron, (cx, cy + 0.242, z0 + 0.34), (0.16, 0.024, 0.20), bevel=0.004)
    bm_append_box(bm_brass, (cx + 0.055, cy + 0.258, z0 + 0.34), (0.020, 0.016, 0.044))

    # 5. Prominent Cozy Glowing Warm-Amber Vintage Brass Wall Lantern on South face (-Y)!
    wy = cy - 0.230
    lz = z0 + 0.785
    ly = wy - 0.145  # Lantern center Y (-0.875, max extent 0.455m <= 0.48m!)

    bm_append_box(bm_iron, (cx, wy - 0.014, lz + 0.052), (0.125, 0.026, 0.195), bevel=0.004)
    bm_append_box(bm_brass, (cx, wy - 0.026, lz + 0.052), (0.088, 0.018, 0.150), bevel=0.003)

    # Graceful swan-neck curved brass bracket arm + decorative underside scroll strut
    bm_append_tube_path(
        bm_brass,
        [
            (cx, wy - 0.018, lz + 0.115),
            (cx, wy - 0.068, lz + 0.150),
            (cx, wy - 0.122, lz + 0.155),
            (cx, ly, lz + 0.122),
        ],
        radius=0.013,
        segs=6,
    )
    bm_append_tube_path(
        bm_iron,
        [
            (cx, wy - 0.018, lz - 0.010),
            (cx, wy - 0.078, lz + 0.062),
            (cx, wy - 0.125, lz + 0.122),
        ],
        radius=0.008,
        segs=5,
    )

    # Large tapered warm-amber glowing glass lantern body!
    bm_append_tapered_box(bm_glow, (cx, ly), lz - 0.084, lz + 0.056, 0.084, 0.084, 0.126, 0.126)

    # Aged brass base cup, bottom finial, hipped pagoda roof hood, top spire & 4 dark cage muntins
    bm_append_tapered_box(bm_brass, (cx, ly), lz - 0.108, lz - 0.082, 0.044, 0.044, 0.094, 0.094)
    bm_append_cyl(bm_brass, (cx, ly, lz - 0.126), 0.006, 0.018, 0.034, segs=6)
    bm_append_tapered_box(bm_brass, (cx, ly), lz + 0.056, lz + 0.122, 0.160, 0.160, 0.044, 0.044)
    bm_append_cyl(bm_brass, (cx, ly, lz + 0.142), 0.022, 0.005, 0.038, segs=6)
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            bm_append_tube_path(
                bm_iron,
                [
                    (cx + sx * 0.044, ly + sy * 0.044, lz - 0.084),
                    (cx + sx * 0.065, ly + sy * 0.065, lz + 0.058),
                ],
                radius=0.0065,
                segs=4,
            )

    objs = [
        bm_to_obj(bm_conc_lt, "Chimney_PedestalLight", mats["concrete_light"]),
        bm_to_obj(bm_conc_md, "Chimney_PedestalTrim", mats["concrete_mid"]),
        bm_to_obj(bm_brick, "Chimney_BrickShaft", mats["brick_wall"], box_uv_scale=0.72),
        bm_to_obj(bm_soot, "Chimney_FlueSoot", mats["mortar_dark"]),
        bm_to_obj(bm_brass, "Chimney_LanternBrass", mats["brass_aged"]),
        bm_to_obj(bm_iron, "Chimney_LanternIron", mats["iron_black"]),
        bm_to_obj(bm_glow, "Chimney_LanternGlow", mats["glow_lantern"]),
    ]
    return [o for o in objs if o is not None]


# ---------------------------------------------------------------------------
# 7. 6 Hindering Cover Tiles (Cohesive Rim-Clustered Crates, Cones & Trash Bags)
# ---------------------------------------------------------------------------

def build_hindering_cover(mats):
    """
    Populates all 6 hindering cover tiles [(2,3), (5,2), (1,4), (6,1), (2,1), (5,4)]
    with cohesive, cozy L-shaped nestled street cover piles matching the concept art:
      - Chunky slatted wooden delivery crates (recessed slats, perimeter frame rails,
        diagonal braces, plus occasional tiny top parcel box <= 0.32m total height!)
      - Bright orange-and-white safety traffic cones
      - Plump, slumped, lumpy glossy dark-charcoal tied trash bags with cinched top
        knots and splayed plastic rabbit-ear ties!
    STRICT TACTICAL COMPLIANCE:
      - Height <= 0.33m above elev_z(0) (contract <= 0.34m)
      - Every prop rim-clustered so tile center radius >= 0.285m is 100% clear!
      - Every prop stays strictly inside its tile (<= 0.482m half-extent).
    """
    z0 = elev_z(0)
    bm_crate_out = bmesh.new()
    bm_crate_in = bmesh.new()
    bm_cone_org = bmesh.new()
    bm_cone_wht = bmesh.new()
    bm_cone_base = bmesh.new()
    bm_bag = bmesh.new()

    def add_slatted_crate(cx, cy, sz, yaw_deg, z_base=0.0):
        """Chunky miniature wooden delivery crate with recessed slats & perimeter timber frame."""
        rm = rot_deg(0.0, 0.0, yaw_deg)
        pv = Vector((cx, cy, z0 + z_base))

        def wpt(lx, ly, lz):
            return pv + (rm @ Vector((lx, ly, lz)))

        inner = sz - 0.026
        bm_append_box(bm_crate_in, wpt(0.0, 0.0, sz * 0.5), (inner, inner, inner), rm)

        t = 0.028
        h = sz * 0.5
        e = h - t * 0.5
        for sx in (-e, e):
            for sy in (-e, e):
                bm_append_box(bm_crate_out, wpt(sx, sy, h), (t, t, sz), rm, bevel=0.002)
        for sy in (-e, e):
            for tz in (t * 0.5, sz - t * 0.5):
                bm_append_box(bm_crate_out, wpt(0.0, sy, tz), (sz, t, t), rm, bevel=0.002)
        for sx in (-e, e):
            for tz in (t * 0.5, sz - t * 0.5):
                bm_append_box(bm_crate_out, wpt(sx, 0.0, tz), (t, sz - 2.0 * t + 0.004, t), rm, bevel=0.002)
        diag_len = inner * 1.15
        for sy_s in (-1.0, 1.0):
            bm_append_box(bm_crate_out, wpt(0.0, sy_s * (e + 0.001), h), (diag_len, 0.014, 0.024), rm @ rot_deg(0.0, 45.0, 0.0))
        bm_append_box(bm_crate_out, wpt(0.0, 0.0, sz - t * 0.45), (sz - 0.01, 0.024, 0.016), rm)

    def add_traffic_cone(cx, cy, height, yaw_deg):
        """Bright safety-orange traffic cone with dark rubber base & reflective white band."""
        rm = rot_deg(0.0, 0.0, yaw_deg)
        bm_append_box(bm_cone_base, (cx, cy, z0 + 0.010), (0.128, 0.128, 0.020), rm, bevel=0.004)
        cone_h = height - 0.018
        bm_append_cyl(bm_cone_org, (cx, cy, z0 + 0.018 + cone_h * 0.5), 0.052, 0.012, cone_h, segs=10)
        band_z0 = 0.018 + cone_h * 0.44
        band_z1 = 0.018 + cone_h * 0.72
        r0 = (0.052 * 0.56 + 0.012 * 0.44) + 0.004
        r1 = (0.052 * 0.28 + 0.012 * 0.72) + 0.004
        bm_append_cyl(bm_cone_wht, (cx, cy, z0 + (band_z0 + band_z1) * 0.5), r0, r1, band_z1 - band_z0, segs=10)

    def add_trash_bag(cx, cy, rx, ry, height, yaw_deg, seed):
        """Plump slumped glossy dark-charcoal NYC garbage sack with organic bulges & tied top ears."""
        rng = random.Random(seed)
        rm = rot_deg(0.0, 0.0, yaw_deg)
        tmp = bmesh.new()
        bmesh.ops.create_uvsphere(tmp, u_segments=12, v_segments=8, radius=1.0)
        for v in tmp.verts:
            u = (v.co.z + 1.0) * 0.5
            ang = math.atan2(v.co.y, v.co.x)
            # Heavy slumped bulbous belly (wide full sack, NOT a pointy droplet!)
            if u < 0.14:
                scale_r = 0.72 + 0.28 * (u / 0.14)
                nz = u * 0.24
            elif u < 0.72:
                t = (u - 0.14) / 0.58
                # Full rounded belly peaking at t=0.35 then curving smoothly inward at shoulder!
                scale_r = 0.96 + 0.14 * math.sin(t * math.pi) - 0.24 * (t ** 2.2)
                nz = 0.034 + t * 0.72
            elif u < 0.85:
                t = (u - 0.72) / 0.13
                # Sharp cinched tie waist!
                scale_r = 0.72 * (1.0 - t) + 0.20 * t
                nz = 0.754 + t * 0.096
            else:
                t = (u - 0.85) / 0.15
                # Flared floppy tied rabbit-ear plastic top!
                ear = 0.75 + 0.75 * abs(math.cos(ang)) * t
                scale_r = (0.20 + 0.34 * t) * ear
                nz = 0.850 + t * 0.150
            # Natural lumpy trash contents & vertical bag crinkle folds
            lump = 1.0 + 0.08 * math.sin(ang * 3.0 + seed) + 0.05 * math.cos(ang * 5.0 - u * 3.5)
            lump += rng.uniform(-0.025, 0.025)
            v.co.x *= rx * scale_r * lump
            v.co.y *= ry * scale_r * lump
            v.co.z = max(0.0, nz * height)
        bmesh.ops.transform(tmp, matrix=Matrix.Translation(Vector((cx, cy, z0))) @ rm.to_4x4(), verts=tmp.verts)
        bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces)
        vmap = [bm_bag.verts.new(v.co) for v in tmp.verts]
        for f in tmp.faces:
            bm_bag.faces.new([vmap[v.index] for v in f.verts])
        tmp.free()

    # Cohesive L-shaped nestled rim-clusters on ALL 6 hindering tiles!
    # Every cluster hugs 1 corner + 2 adjacent edges (reading as ONE lush cozy pile just like
    # the concept art!) while leaving a generous circular center pocket (r >= 0.29m) 100% open!
    # Format: (kind, dx, dy, ...)
    def build_l_cluster(tx, ty, corner_sx, corner_sy, variant):
        """Place a cohesive nestled crate + plump trash bags + cone cluster around one tile corner."""
        sx, sy = corner_sx, corner_sy
        if variant == 0:
            # Chunky crate in corner + mini parcel + plump trash bags nestled along edge + cone!
            add_slatted_crate(tx + sx * 0.345, ty + sy * 0.345, 0.235, sx * sy * 7.0)
            add_slatted_crate(tx + sx * 0.348, ty + sy * 0.348, 0.095, -sx * sy * 16.0, z_base=0.224)
            add_trash_bag(tx + sx * 0.055, ty + sy * 0.382, 0.092, 0.076, 0.200, 14.0, 11 + int(tx * 10 + ty))
            add_trash_bag(tx - sx * 0.145, ty + sy * 0.380, 0.088, 0.076, 0.185, -24.0, 29 + int(tx * 10))
            add_slatted_crate(tx - sx * 0.352, ty + sy * 0.352, 0.215, -sx * 10.0)
            add_traffic_cone(tx + sx * 0.388, ty + sy * 0.065, 0.248, 12.0)
        elif variant == 1:
            # Cozy trash-bag & crate barricade with cone perched right next to the crates!
            add_slatted_crate(tx + sx * 0.345, ty + sy * 0.345, 0.238, -sx * 6.0)
            add_trash_bag(tx + sx * 0.384, ty + sy * 0.075, 0.074, 0.094, 0.205, 8.0, 41 + int(ty * 10))
            add_trash_bag(tx + sx * 0.384, ty - sy * 0.125, 0.074, 0.090, 0.188, -10.0, 57 + int(tx * 10))
            add_traffic_cone(tx + sx * 0.080, ty + sy * 0.390, 0.250, -14.0)
            add_slatted_crate(tx - sx * 0.350, ty + sy * 0.350, 0.220, sx * 9.0)
        else:
            # Double wooden delivery crate corner + plump trash sack huddle + safety cone!
            add_slatted_crate(tx + sx * 0.345, ty + sy * 0.345, 0.235, sx * 8.0)
            add_slatted_crate(tx + sx * 0.345, ty + sy * 0.345, 0.090, sx * 22.0, z_base=0.222)
            add_traffic_cone(tx + sx * 0.085, ty + sy * 0.390, 0.245, 22.0)
            add_trash_bag(tx - sx * 0.120, ty + sy * 0.384, 0.092, 0.074, 0.202, -8.0, 73 + int(tx * 10))
            add_trash_bag(tx - sx * 0.350, ty + sy * 0.355, 0.094, 0.090, 0.210, 26.0, 89 + int(ty * 10))
            add_trash_bag(tx + sx * 0.384, ty + sy * 0.075, 0.074, 0.094, 0.192, 10.0, 97 + int(tx * 10))

    tile_cluster_defs = [
        ((2, 3), -1.0, -1.0, 0),  # SW of dumpster: chunky crates + bags + cone on SW corner!
        ((5, 2),  1.0,  1.0, 1),  # NE of chimney: crates + plump bags + cone on NE corner!
        ((1, 4), -1.0,  1.0, 2),  # SW near West stairs: stacked crates + bag huddle + cone!
        ((6, 1),  1.0, -1.0, 1),  # NE outside pink Bodega: delivery crates + bags + cone!
        ((2, 1), -1.0,  1.0, 2),  # NW behind dumpster: concept-art crate + glossy bag pile + cone!
        ((5, 4),  1.0, -1.0, 0),  # SE foreground: concept-art crate + glossy bags + cone!
    ]

    for (gx, gy), csx, csy, var in tile_cluster_defs:
        tx, ty = tile_xy(gx, gy, W, H)
        build_l_cluster(tx, ty, csx, csy, var)

    objs = [
        bm_to_obj(bm_crate_out, "Cover_CrateFrames", mats["crate_wood"]),
        bm_to_obj(bm_crate_in, "Cover_CrateSlats", mats["crate_wood_in"]),
        bm_to_obj(bm_cone_org, "Cover_TrafficCones", mats["cone_orange"], smooth=True),
        bm_to_obj(bm_cone_wht, "Cover_ConeStripes", mats["cone_white"], smooth=True),
        bm_to_obj(bm_cone_base, "Cover_ConeBases", mats["iron_black"]),
        bm_to_obj(bm_bag, "Cover_TrashBags", mats["trash_bag"], smooth=True),
    ]
    return [o for o in objs if o is not None]


# ---------------------------------------------------------------------------
# 8. Cutaway Stepped Red-Brick Tenement Facades, Bodega Storefront & Streetlamps
# ---------------------------------------------------------------------------

def build_tenement_facades_and_lamps(mats):
    z0 = elev_z(0)
    z_plat = elev_z(1)

    bm_brick = bmesh.new()
    bm_conc_lt = bmesh.new()
    bm_conc_md = bmesh.new()
    bm_frame = bmesh.new()
    bm_glass_dk = bmesh.new()
    bm_glow_win = bmesh.new()
    bm_glow_lan = bmesh.new()
    bm_glow_pnk = bmesh.new()
    bm_glow_tub = bmesh.new()
    bm_iron_blk = bmesh.new()
    bm_iron_dk = bmesh.new()
    bm_awn_red = bmesh.new()
    bm_awn_crm = bmesh.new()
    bm_store_gn = bmesh.new()
    bm_door_wd = bmesh.new()
    bm_brass = bmesh.new()

    def add_segmented_coping(xc, y0_b, y1_b, z_top, width_x):
        """Sleek individually-jointed weathered stone coping blocks along top of cutaway wall."""
        span = y1_b - y0_b
        n_seg = max(2, int(round(span / 0.96)))
        seg_l = span / n_seg
        # Thin shadow drip bed underneath coping
        bm_append_box(bm_conc_md, (xc, (y0_b + y1_b) * 0.5, z_top + 0.008), (width_x - 0.024, span + 0.01, 0.018))
        for i in range(n_seg):
            yc = y0_b + (i + 0.5) * seg_l
            bm_append_box(bm_conc_lt, (xc, yc, z_top + 0.036), (width_x, seg_l - 0.014, 0.050), bevel=0.008)

    def add_window(wall_face_x, outward_dir, wy, z_bot, w_y, h_z, lit_amber=True, with_sill=True):
        """Crisp NYC apartment window strictly proud of `wall_face_x` with >= 14mm anti-Z-fight spacing."""
        zc = z_bot + h_z * 0.5
        d = outward_dir
        bm_append_box(bm_conc_lt, (wall_face_x + d * 0.024, wy, z_bot + h_z + 0.034), (0.048, w_y + 0.11, 0.060), bevel=0.006)
        if with_sill:
            bm_append_box(bm_conc_lt, (wall_face_x + d * 0.028, wy, z_bot - 0.024), (0.056, w_y + 0.12, 0.044), bevel=0.006)

        glass_dst = bm_glow_win if lit_amber else bm_glass_dk
        bm_append_box(glass_dst, (wall_face_x + d * 0.015, wy, zc), (0.014, w_y - 0.036, h_z - 0.036))

        ft = 0.030
        fx = wall_face_x + d * 0.024
        bm_append_box(bm_frame, (fx, wy, z_bot + h_z - ft * 0.5), (0.032, w_y, ft))
        bm_append_box(bm_frame, (fx, wy, z_bot + ft * 0.5), (0.032, w_y, ft))
        bm_append_box(bm_frame, (fx, wy - (w_y - ft) * 0.5, zc), (0.032, ft, h_z - 2.0 * ft + 0.004))
        bm_append_box(bm_frame, (fx, wy + (w_y - ft) * 0.5, zc), (0.032, ft, h_z - 2.0 * ft + 0.004))

        mx = wall_face_x + d * 0.029
        bm_append_box(bm_frame, (mx, wy, zc + 0.02), (0.016, w_y - 0.03, 0.022))
        bm_append_box(bm_frame, (mx, wy, zc), (0.014, 0.018, h_z - 0.03))

    def add_wall_sconce(wall_face_x, outward_dir, wy, wz):
        """Miniature cozy glowing warm-amber brass wall sconce flanking a tenement doorway/dock."""
        d = outward_dir
        bm_append_box(bm_iron_blk, (wall_face_x + d * 0.012, wy, wz + 0.01), (0.018, 0.068, 0.105), bevel=0.003)
        bm_append_tube_path(
            bm_brass,
            [(wall_face_x + d * 0.018, wy, wz + 0.036), (wall_face_x + d * 0.072, wy, wz + 0.044)],
            radius=0.008, segs=5,
        )
        lx = wall_face_x + d * 0.076
        bm_append_tapered_box(bm_glow_lan, (lx, wy), wz - 0.040, wz + 0.026, 0.042, 0.042, 0.064, 0.064)
        bm_append_tapered_box(bm_brass, (lx, wy), wz + 0.026, wz + 0.060, 0.084, 0.084, 0.022, 0.022)
        bm_append_tapered_box(bm_brass, (lx, wy), wz - 0.056, wz - 0.040, 0.020, 0.020, 0.048, 0.048)

    def add_fire_escape_balcony(wall_x, outward_dir, wy, z_deck, width_y, depth_x=0.30):
        """Ornate miniature black wrought-iron fire-escape balcony hanging cleanly along `outward_dir`."""
        d = outward_dir
        x_in = wall_x
        x_out = wall_x + d * depth_x
        xc = (x_in + x_out) * 0.5
        y0 = wy - width_y * 0.5
        y1 = wy + width_y * 0.5
        rail_h = 0.25

        bm_append_box(bm_iron_blk, (xc, wy, z_deck), (depth_x, width_y, 0.022), bevel=0.003)
        for i in range(4):
            gx = x_in + d * (0.045 + i * ((depth_x - 0.07) / 3.0))
            bm_append_box(bm_iron_dk, (gx, wy, z_deck + 0.012), (0.014, width_y - 0.03, 0.012))

        for by_s in (y0 + 0.08, y1 - 0.08):
            bm_append_tube_path(
                bm_iron_blk,
                [(x_in - d * 0.01, by_s, z_deck - 0.20), (x_out - d * 0.04, by_s, z_deck - 0.005)],
                radius=0.011,
                segs=5,
            )

        x_bar = x_out - d * 0.015
        for cy_p in (y0 + 0.015, y1 - 0.015):
            bm_append_box(bm_iron_blk, (x_bar, cy_p, z_deck + rail_h * 0.5), (0.022, 0.022, rail_h))
            bm_append_box(bm_iron_blk, (xc, cy_p, z_deck + rail_h), (depth_x, 0.018, 0.018))
            bm_append_box(bm_iron_blk, (xc, cy_p, z_deck + 0.05), (depth_x, 0.014, 0.014))
        bm_append_box(bm_iron_blk, (x_bar, wy, z_deck + rail_h), (0.020, width_y, 0.020))
        bm_append_box(bm_iron_blk, (x_bar, wy, z_deck + 0.05), (0.016, width_y, 0.014))

        n_front = max(6, int(round(width_y / 0.09)))
        for i in range(1, n_front):
            py = y0 + (y1 - y0) * (i / float(n_front))
            bm_append_box(bm_iron_blk, (x_bar, py, z_deck + rail_h * 0.5), (0.010, 0.010, rail_h))
        for cy_p in (y0 + 0.015, y1 - 0.015):
            for t in (0.35, 0.68):
                px = x_in + d * (depth_x * t)
                bm_append_box(bm_iron_blk, (px, cy_p, z_deck + rail_h * 0.5), (0.010, 0.010, rail_h))

    def add_streetlamp(lx, ly):
        """Tall vintage black cast-iron NYC streetlamp rising proudly above cutaway walls!"""
        # Stepped octagonal pedestal base (r <= 0.058m -> strictly clear of playable tiles!)
        bm_append_cyl(bm_iron_blk, (lx, ly, z0 + 0.034), 0.058, 0.052, 0.068, segs=8)
        bm_append_cyl(bm_iron_blk, (lx, ly, z0 + 0.145), 0.048, 0.034, 0.156, segs=8)
        bm_append_cyl(bm_iron_dk,  (lx, ly, z0 + 0.238), 0.044, 0.038, 0.030, segs=8)

        # Tall tapered cast-iron post rising to z = 1.38 so lantern gleams ABOVE the wall coping!
        bm_append_cyl(bm_iron_blk, (lx, ly, z0 + 0.805), 0.028, 0.018, 1.110, segs=8)
        bm_append_cyl(bm_iron_dk,  (lx, ly, z0 + 0.640), 0.030, 0.030, 0.026, segs=8)
        bm_append_cyl(bm_iron_dk,  (lx, ly, z0 + 1.320), 0.028, 0.034, 0.036, segs=8)
        # Signature NYC cast-iron ladder-rest crossbar
        bm_append_box(bm_iron_blk, (lx, ly, z0 + 1.225), (0.018, 0.148, 0.016))

        # Flared cast-iron lantern cup
        bm_append_cyl(bm_iron_blk, (lx, ly, z0 + 1.380), 0.024, 0.060, 0.064, segs=6)

        # Generous blazing warm-amber hexagonal glass lantern (z = 1.41 .. 1.62)!
        bm_append_cyl(bm_glow_lan, (lx, ly, z0 + 1.515), 0.046, 0.066, 0.210, segs=6)

        # 4 delicate dark-iron lantern corner cage ribs
        for k in range(4):
            ang = (k + 0.5) * math.pi * 0.5
            c, s = math.cos(ang), math.sin(ang)
            bm_append_tube_path(
                bm_iron_blk,
                [
                    (lx + c * 0.048, ly + s * 0.048, z0 + 1.410),
                    (lx + c * 0.068, ly + s * 0.068, z0 + 1.622),
                ],
                radius=0.006,
                segs=4,
            )

        # Stepped pagoda cast-iron lantern roof hood & spire finial (max radius 0.076m!)
        bm_append_cyl(bm_iron_blk, (lx, ly, z0 + 1.656), 0.076, 0.024, 0.068, segs=6)
        bm_append_cyl(bm_iron_blk, (lx, ly, z0 + 1.714), 0.018, 0.004, 0.052, segs=6)

    # =========================================================================
    # A. WEST CUTAWAY RED-BRICK TENEMENT FACADE (bx in [-4.62, -4.26])
    # =========================================================================
    wx_in = -4.26
    wx_out = -4.62
    wx_c = -4.44
    w_thick = 0.36

    west_bays = [
        (+0.98, +3.02, 1.24),
        (-1.02, +0.98, 1.18),
        (-3.02, -1.02, 1.04),
    ]
    for y0_b, y1_b, zt_b in west_bays:
        yc_b = (y0_b + y1_b) * 0.5
        yl_b = y1_b - y0_b
        bm_append_box(bm_brick, (wx_c, yc_b, (-0.14 + zt_b) * 0.5), (w_thick, yl_b, zt_b + 0.14))
        bm_append_box(bm_conc_md, (wx_c, yc_b, z0 + 0.065), (w_thick + 0.036, yl_b + 0.01, 0.140), bevel=0.006)
        add_segmented_coping(wx_c, y0_b, y1_b, zt_b, w_thick + 0.068)

    for py, zt_p in ((+2.95, 1.24), (+0.98, 1.24), (-1.02, 1.18), (-2.95, 1.04)):
        bm_append_box(bm_brick, (wx_c, py, (-0.02 + zt_p) * 0.5), (w_thick + 0.044, 0.14, zt_p + 0.02), bevel=0.005)

    # Recessed warm-lit golden amber & evening apartment windows on BOTH alley & exterior West faces
    west_windows = [
        (+2.24, 0.44, 0.52, 0.54, True),
        (+1.42, 0.44, 0.46, 0.54, False),
        (+0.40, 0.54, 0.46, 0.46, True),
        (-0.46, 0.54, 0.46, 0.46, True),
        (-2.06, 0.34, 0.52, 0.50, True),
    ]
    for wy, zb, ww, wh, is_lit in west_windows:
        add_window(wx_in, +1.0, wy, zb, ww, wh, lit_amber=is_lit)
        add_window(wx_out, -1.0, wy, zb, ww, wh, lit_amber=is_lit)

    # Twin black wrought-iron mini fire-escape balconies on OUTER West face (exact concept art!)
    add_fire_escape_balcony(wx_out, -1.0, +2.24, 0.38, 0.86, depth_x=0.30)
    add_fire_escape_balcony(wx_out, -1.0, -2.06, 0.28, 0.86, depth_x=0.30)

    # Sleek black wrought-iron Juliet window balconies on INNER West alley face (strictly bx <= -4.08 > 4.04!)
    add_fire_escape_balcony(wx_in, +1.0, +1.42, 0.40, 0.64, depth_x=0.17)
    add_fire_escape_balcony(wx_in, +1.0, -2.06, 0.30, 0.68, depth_x=0.17)

    # Cozy brass wall sconce right between the two West elevated-dock windows!
    add_wall_sconce(wx_in, +1.0, -0.03, 0.86)

    # Cast-iron rain downspout & electric conduit box tucked at North-West & South-West wall edges
    bm_append_cyl(bm_iron_dk, (wx_in + 0.030, +2.86, 0.60), 0.020, 0.020, 1.22, segs=6)
    bm_append_box(bm_iron_dk, (wx_in + 0.032, -1.16, 0.42), (0.056, 0.14, 0.20), bevel=0.004)

    # 2 Tall Vintage Cast-Iron NYC Streetlamps standing proudly along the West outer sidewalk rim!
    # (`bx = -4.12`, max lantern radius 0.076 -> inner X = -4.044 <= -4.040!)
    add_streetlamp(-4.12, +2.42)
    add_streetlamp(-4.12, +1.28)

    # =========================================================================
    # B. EAST CUTAWAY RED-BRICK TENEMENT FACADE + BODEGA STOREFRONT (bx in [+4.26, +4.62])
    # =========================================================================
    ex_in = +4.26
    ex_out = +4.62
    ex_c = +4.44

    east_bays = [
        (+0.98, +3.02, 1.42),
        (-1.02, +0.98, 1.22),
        (-3.02, -1.02, 1.06),
    ]
    for y0_b, y1_b, zt_b in east_bays:
        yc_b = (y0_b + y1_b) * 0.5
        yl_b = y1_b - y0_b
        bm_append_box(bm_brick, (ex_c, yc_b, (-0.14 + zt_b) * 0.5), (w_thick, yl_b, zt_b + 0.14))
        bm_append_box(bm_conc_md, (ex_c, yc_b, z0 + 0.065), (w_thick + 0.036, yl_b + 0.01, 0.140), bevel=0.006)
        add_segmented_coping(ex_c, y0_b, y1_b, zt_b, w_thick + 0.068)

    for py, zt_p in ((+2.95, 1.42), (+0.98, 1.42), (-1.02, 1.22), (-2.95, 1.06)):
        bm_append_box(bm_brick, (ex_c, py, (-0.02 + zt_p) * 0.5), (w_thick + 0.044, 0.14, zt_p + 0.02), bevel=0.005)

    # --- Cozy East Bodega / Pizza Storefront (`by in [+1.04, +2.38]`) ---
    bm_append_box(bm_store_gn, (ex_in - 0.022, +1.71, 0.085), (0.044, 1.34, 0.185), bevel=0.004)
    bm_append_box(bm_store_gn, (ex_in - 0.026, +1.71, 0.855), (0.052, 1.36, 0.115), bevel=0.004)
    for py_pil in (+1.06, +1.99, +2.36):
        bm_append_box(bm_store_gn, (ex_in - 0.024, py_pil, 0.46), (0.048, 0.064, 0.88), bevel=0.004)

    # Glowing Warm-Pink Neon Storefront Display Window + Blazing Pink Neon Tubes!
    bm_append_box(bm_glow_pnk, (ex_in - 0.016, +1.525, 0.485), (0.014, 0.83, 0.59))
    bm_append_box(bm_glow_tub, (ex_in - 0.028, +1.525, 0.640), (0.016, 0.64, 0.046), bevel=0.004)
    bm_append_box(bm_glow_tub, (ex_in - 0.028, +1.525, 0.555), (0.014, 0.44, 0.028), bevel=0.003)
    bm_append_box(bm_frame, (ex_in - 0.032, +1.525, 0.45), (0.014, 0.84, 0.020))
    bm_append_box(bm_frame, (ex_in - 0.032, +1.525, 0.485), (0.014, 0.020, 0.60))

    # Cozy glazed Bodega entry door with warm pink interior light
    bm_append_box(bm_door_wd, (ex_in - 0.016, +2.175, 0.39), (0.022, 0.28, 0.78))
    bm_append_box(bm_glow_pnk, (ex_in - 0.028, +2.175, 0.55), (0.012, 0.18, 0.34))
    bm_append_box(bm_brass, (ex_in - 0.034, +2.075, 0.37), (0.016, 0.016, 0.065))

    # North-East corner painted dark-green tenement doorway
    bm_append_box(bm_store_gn, (ex_in - 0.024, +2.69, 0.82), (0.056, 0.40, 0.085), bevel=0.005)
    bm_append_box(bm_door_wd, (ex_in - 0.014, +2.69, 0.39), (0.022, 0.30, 0.78))
    bm_append_box(bm_glass_dk, (ex_in - 0.024, +2.69, 0.60), (0.012, 0.18, 0.22))

    # SIGNATURE 11-STRIPE RED-AND-WHITE ANGLED FABRIC AWNING (`bx in [+4.055, +4.26]`)!
    awn_y0 = 1.04
    awn_y1 = 2.36
    n_stripes = 11
    stripe_w = (awn_y1 - awn_y0) / n_stripes
    x_back = ex_in
    x_front = 4.055
    z_back_top = 0.965
    z_front_top = 0.780
    z_val_bot = 0.715
    awn_thick = 0.022

    awn_xz = [
        (x_back, z_back_top),
        (x_front, z_front_top),
        (x_front, z_val_bot),
        (x_front + awn_thick, z_val_bot),
        (x_front + awn_thick, z_front_top - awn_thick * 0.7),
        (x_back, z_back_top - awn_thick * 1.1),
    ]
    for si in range(n_stripes):
        sy0 = awn_y0 + si * stripe_w
        sy1 = sy0 + stripe_w
        dst = bm_awn_red if (si % 2 == 0) else bm_awn_crm
        bm_append_extrude_y(dst, awn_xz, sy0, sy1)

    gusset_xz = [
        (x_back, z_back_top - 0.01),
        (x_front + 0.005, z_front_top - 0.01),
        (x_back, z_front_top - 0.01),
    ]
    bm_append_extrude_y(bm_awn_red, gusset_xz, awn_y0, awn_y0 + 0.022)
    bm_append_extrude_y(bm_awn_red, gusset_xz, awn_y1 - 0.022, awn_y1)
    for ay in (awn_y0 + 0.03, awn_y1 - 0.03):
        bm_append_tube_path(
            bm_iron_blk,
            [(x_back - 0.01, ay, 0.65), (x_front + 0.02, ay, z_front_top - 0.015)],
            radius=0.008,
            segs=5,
        )

    # 2 Second-story upper windows right above Bodega awning
    add_window(ex_in, -1.0, +2.06, 1.02, 0.42, 0.33, lit_amber=True)
    add_window(ex_in, -1.0, +1.34, 1.02, 0.42, 0.33, lit_amber=False)

    # Middle-East Corrugated Security Shutter + Pink Side Sign + Elevated Dock Apartment Door
    bm_append_box(bm_iron_blk, (ex_in - 0.024, +0.57, 0.72), (0.048, 0.64, 0.092), bevel=0.004)
    bm_append_box(bm_iron_dk,  (ex_in - 0.015, +0.57, 0.34), (0.018, 0.56, 0.68))
    for iz in range(7):
        bm_append_box(bm_iron_blk, (ex_in - 0.026, +0.57, 0.08 + iz * 0.088), (0.012, 0.54, 0.022))
    bm_append_box(bm_glow_pnk, (ex_in - 0.032, +0.57, 0.72), (0.012, 0.34, 0.042))
    add_window(ex_in, -1.0, +0.57, 0.86, 0.40, 0.27, lit_amber=False)

    # Paneled wood tenement door opening directly onto East elevated brick dock + cozy brass sconce!
    bm_append_box(bm_conc_lt, (ex_in - 0.024, -0.32, z_plat + 0.65), (0.050, 0.56, 0.060), bevel=0.006)
    bm_append_box(bm_frame,   (ex_in - 0.020, -0.32, z_plat + 0.31), (0.036, 0.46, 0.62))
    bm_append_box(bm_door_wd, (ex_in - 0.024, -0.32, z_plat + 0.31), (0.016, 0.38, 0.56))
    bm_append_box(bm_frame,   (ex_in - 0.034, -0.32, z_plat + 0.44), (0.010, 0.26, 0.18))
    bm_append_box(bm_frame,   (ex_in - 0.034, -0.32, z_plat + 0.18), (0.010, 0.26, 0.18))
    bm_append_box(bm_brass,   (ex_in - 0.036, -0.17, z_plat + 0.29), (0.016, 0.016, 0.050))
    add_wall_sconce(ex_in, -1.0, -0.76, z_plat + 0.52)

    # South-East Bay: 2 Classic Recessed Tenement Windows
    add_window(ex_in, -1.0, -1.48, 0.36, 0.48, 0.50, lit_amber=False)
    add_window(ex_in, -1.0, -2.38, 0.36, 0.48, 0.50, lit_amber=True)

    # Exterior East-facing back windows + wrought-iron fire-escape balcony (museum-grade 360 views!)
    for wy, zb, ww, wh, is_lit in (
        (+2.06, 0.50, 0.50, 0.60, True),
        (+1.26, 0.50, 0.46, 0.60, False),
        (+0.18, 0.48, 0.48, 0.50, True),
        (-0.68, 0.48, 0.48, 0.50, False),
        (-2.06, 0.36, 0.50, 0.50, True),
    ):
        add_window(ex_out, +1.0, wy, zb, ww, wh, lit_amber=is_lit)
    add_fire_escape_balcony(ex_out, +1.0, -2.06, 0.30, 0.84, depth_x=0.30)
    add_fire_escape_balcony(ex_out, +1.0, +2.06, 0.44, 0.84, depth_x=0.30)

    # 1 Tall Vintage Cast-Iron NYC Streetlamp on the East outer sidewalk rim just North of Bodega awning!
    add_streetlamp(+4.12, +2.48)

    objs = [
        bm_to_obj(bm_brick, "Backdrop_BrickWalls", mats["brick_wall"], box_uv_scale=1.12),
        bm_to_obj(bm_conc_lt, "Backdrop_StoneCopingSills", mats["concrete_light"]),
        bm_to_obj(bm_conc_md, "Backdrop_WallFoundations", mats["concrete_mid"]),
        bm_to_obj(bm_frame, "Backdrop_WindowFrames", mats["window_frame"]),
        bm_to_obj(bm_glass_dk, "Backdrop_DarkWindows", mats["window_dark"]),
        bm_to_obj(bm_glow_win, "Backdrop_WarmWindows", mats["glow_window"]),
        bm_to_obj(bm_glow_lan, "Backdrop_LampLanterns", mats["glow_lantern"]),
        bm_to_obj(bm_glow_pnk, "Backdrop_BodegaPinkWindow", mats["glow_pink"]),
        bm_to_obj(bm_glow_tub, "Backdrop_BodegaNeonTube", mats["glow_pink_tube"]),
        bm_to_obj(bm_iron_blk, "Backdrop_IronLampsBalconies", mats["iron_black"]),
        bm_to_obj(bm_iron_dk, "Backdrop_IronAccents", mats["iron_dark"]),
        bm_to_obj(bm_awn_red, "Backdrop_AwningRed", mats["awning_red"]),
        bm_to_obj(bm_awn_crm, "Backdrop_AwningCream", mats["awning_cream"]),
        bm_to_obj(bm_store_gn, "Backdrop_StorefrontTrim", mats["store_green"]),
        bm_to_obj(bm_door_wd, "Backdrop_TenementDoors", mats["door_wood"]),
        bm_to_obj(bm_brass, "Backdrop_BrassHardware", mats["brass_aged"]),
    ]
    return [o for o in objs if o is not None]


# ---------------------------------------------------------------------------
# 9. Automated Tactical Grid & Geometry Contract Verification
# ---------------------------------------------------------------------------

def verify_tactical_grid(objs):
    """Mathematically verify EVERY spatial contract before export."""
    z_gnd = elev_z(0)
    z_elev = elev_z(1)

    backdrop_min_abs_x = 99.0
    south_edge_max_z = -99.0
    north_edge_max_z = -99.0
    dumpster_max_off = 0.0
    chimney_max_off = 0.0
    hind_max_z = -99.0
    hind_min_r = 99.0
    hind_max_off = 0.0
    rail_min_r = 99.0

    dcx, dcy = tile_xy(*DUMPSTER_TILE, W, H)
    ccx, ccy = tile_xy(*CHIMNEY_TILE, W, H)

    for o in objs:
        if o is None or o.type != "MESH":
            continue
        mw = o.matrix_world
        # Check face centers along open South/North rim so wide plinth slabs are measured accurately!
        for p in o.data.polygons:
            fc = mw @ p.center
            if fc.y < -3.02 and abs(fc.x) < 4.00:
                south_edge_max_z = max(south_edge_max_z, fc.z)
            if fc.y > 3.02 and abs(fc.x) < 4.00:
                north_edge_max_z = max(north_edge_max_z, fc.z)
        for v in o.data.vertices:
            wp = mw @ v.co
            if o.name.startswith("Backdrop_"):
                backdrop_min_abs_x = min(backdrop_min_abs_x, abs(wp.x))
            if o.name.startswith("Dumpster_"):
                dumpster_max_off = max(dumpster_max_off, abs(wp.x - dcx), abs(wp.y - dcy))
            if o.name.startswith("Chimney_"):
                chimney_max_off = max(chimney_max_off, abs(wp.x - ccx), abs(wp.y - ccy))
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
            if o.name in ("Docks_IronRailings", "Docks_IronAccents") and wp.z > z_elev + 0.02 and abs(wp.y) <= 1.00:
                best_r = min(
                    math.hypot(wp.x - tile_xy(gx, gy, W, H)[0], wp.y - tile_xy(gx, gy, W, H)[1])
                    for gx, gy in ELEV_TILES
                )
                rail_min_r = min(rail_min_r, best_r)

    print(f"[QA CHECK] West/East Backdrop min |bx| = {backdrop_min_abs_x:.3f} (contract >= 4.040)")
    print(f"[QA CHECK] South Open Rim max Z = {south_edge_max_z:.3f} (contract <= 0.040)")
    print(f"[QA CHECK] North Open Rim max Z = {north_edge_max_z:.3f} (contract <= 0.040)")
    print(f"[QA CHECK] Dumpster (3,2) max tile half-extent = {dumpster_max_off:.3f} (<= 0.480)")
    print(f"[QA CHECK] Chimney (4,3) max tile half-extent = {chimney_max_off:.3f} (<= 0.480)")
    print(
        f"[QA CHECK] Hindering Cover max H = {hind_max_z - z_gnd:.3f} (<= 0.340), "
        f"min center radius = {hind_min_r:.3f} (>= 0.280), max half-extent = {hind_max_off:.3f} (<= 0.485)"
    )
    print(f"[QA CHECK] Elevated Dock Railings min tile-center radius = {rail_min_r:.3f} (>= 0.435)")

    assert backdrop_min_abs_x >= 4.040, f"Backdrop intrudes into playable board! min |bx| = {backdrop_min_abs_x:.3f}"
    assert south_edge_max_z <= 0.040, f"South rim too high! max Z = {south_edge_max_z:.3f}"
    assert north_edge_max_z <= 0.040, f"North rim too high! max Z = {north_edge_max_z:.3f}"
    assert dumpster_max_off <= 0.480, f"Dumpster exceeds tile (3,2)! {dumpster_max_off:.3f}"
    assert chimney_max_off <= 0.480, f"Chimney exceeds tile (4,3)! {chimney_max_off:.3f}"
    assert (hind_max_z - z_gnd) <= 0.340, f"Hindering cover too tall! {hind_max_z - z_gnd:.3f}"
    assert hind_min_r >= 0.280, f"Hindering cover encroaches on center! {hind_min_r:.3f}"
    assert hind_max_off <= 0.485, f"Hindering cover spills outside tile! {hind_max_off:.3f}"
    assert rail_min_r >= 0.435, f"Dock railings encroach on elevated tile center! {rail_min_r:.3f}"


# ---------------------------------------------------------------------------
# Main Build + Dual Export + Draco Optimization + 4-Panel Studio Audit Render
# ---------------------------------------------------------------------------

def main():
    clear_scene()
    mats = build_materials()

    objs = []
    objs.extend(build_alley_board(mats))
    objs.extend(build_walnut_plinth(mats))
    objs.extend(build_elevated_docks_and_stairs(mats))
    objs.extend(build_blocking_dumpster(mats))
    objs.extend(build_blocking_chimney(mats))
    objs.extend(build_hindering_cover(mats))
    objs.extend(build_tenement_facades_and_lamps(mats))

    verify_tactical_grid(objs)

    mt_counts = {}
    for o in objs:
        if o.type == "MESH" and o.data.materials:
            for m in o.data.materials:
                mt = int(m.get("mobile_mat_type", 0))
                mt_counts[mt] = mt_counts.get(mt, 0) + 1
    print(f"[QA MAT_TYPES] {sorted(mt_counts.items())}")

    models_dir = r"D:\heroclix\public\models"
    mobile_dir = r"D:\heroclix\blender\mobile_meshes"
    audit_png = r"D:\heroclix\qa-artifacts\diorama_audit\alley_audit.png"

    export_diorama_dual(
        "diorama_alley",
        objs,
        models_dir,
        mobile_dir,
        mobile_keep_exact_prefixes=(
            "Floor_",
            "Frame_",
            "Docks_",
            "Dumpster_",
            "Chimney_",
            "Backdrop_",
            "Cover_",
        ),
        mobile_max_verts=26000,
    )

    glb_path = os.path.join(models_dir, "diorama_alley.glb")
    p0, p1, b0, b1 = optimize_one(glb_path)
    print(
        f"[OPT] diorama_alley.glb prims: {p0} -> {p1} | "
        f"size: {b0 / 1024:.1f}KB -> {b1 / 1024:.1f}KB"
    )

    sample_markers = [
        (3, 5, 0, "#3b82f6"),  # Hero spawn South-center
        (0, 2, 1, "#f59e0b"),  # West elevated brick dock
        (7, 3, 1, "#ef4444"),  # East elevated brick dock
        (2, 3, 0, "#22c55e"),  # Hindering cover tile center clearance test!
    ]
    render_diorama_audit_sheet(glb_path, audit_png, W, H, sample_markers=sample_markers)


if __name__ == "__main__":
    main()
