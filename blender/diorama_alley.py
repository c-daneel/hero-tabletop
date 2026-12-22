"""
HERO-TABLETOP — Full-3D Sculpted Tabletop Diorama Board:
ALLEYWAY AMBUSH (8x6) — Concept-Matched Hell's Kitchen PBR+AO Edition (v3)

Museum-grade NYC Hell's Kitchen alley diorama sculpted closely to the approved
concept art and aligned 100% to the diorama_core.py 8x6 tactical square grid
contract (TILE_SIZE=1.0, ELEV_H=0.45):
  - Wide luxurious multi-stepped Dark Walnut wooden collector display plinth
    (`Alley_WalnutPlinth` PBR `shared_walnut_plinth` + baked crevice AO,
    ~0.55m stepped picture-frame molding on all 4 sides cleanly below z = -0.01,
    sitting solidly at SLAB_BOT_Z = -0.38) cradling a weathered concrete slab.
  - Deep moody wet charcoal-plum cobblestone 8x6 alleyway with crisp golden West
    puddle bounce & vivid East magenta reflection (`alley_board_*` PBR textures,
    `emission_strength=0.68`) + dark weathered red-brown brick elevated dock
    risers (`Alley_DarkBrick` PBR `shared_brick_alley` + baked AO).
  - Cutaway Stepped Dark Red-Brown Brick Tenement Facades (`Alley_DarkBrick` +
    `Alley_WeatheredConcrete` coping caps, lintels, sills & foundation curbs —
    ZERO flat plastic LEGO blocks or bright white coping!):
      * West Wall: recessed warm-amber glowing paned windows (ACES-safe
        `emission=1.45`), dark doorways, 2 hanging black wrought-iron mini
        fire-escape balconies on outer West face, inner Juliet railings,
        wrought-iron fenced brick fire-escape stoop at (0,2..3) with cast-iron
        stairs descending South, and 2 tall vintage black cast-iron NYC
        streetlamps (`emission=1.55`) on the West sidewalk!
      * East Wall: weathered dark brick facade, upper lit windows, crimson-and-
        cream 11-stripe fabric deli/bodega awning overhanging a vivid glowing
        pink-magenta storefront display window (`#ec4899`, `emission=1.55`),
        ground-level corrugated metal shop shutter right beside it (strictly
        North of the dock!), 1 tall vintage black NYC streetlamp on North-East
        sidewalk, and East brick fire-escape stoop at (7,2..3) with iron picket
        railings & cast-iron stairs descending South!
  - Blocking Tile (3,2): Deep weathered dark forest-green (`#224a2d`) ribbed
    industrial steel dumpster with baked miniature AO, side forklift sleeves,
    rolled collar lip, weathered lower rust wear, and twin ribbed charcoal lids.
  - Blocking Tile (4,3): Rich dark-brick chimney column on a 2-tier beveled
    weathered concrete pedestal, recessed black soot flue crown, and prominent
    warm-amber antique-brass hanging wall lantern (`emission=1.55`) on South!
  - 6 Hindering Cover Tiles [(2,3), (5,2), (1,4), (6,1), (2,1), (5,4)]:
    chunky AO-shaded slatted weathered wooden delivery crates with diagonal
    bracing, sculpted lumpy tied glossy charcoal trash bags with pinched tops,
    and crisp zero-Z-fight orange-and-white safety traffic cones (`H <= 0.33m`,
    center `r >= 0.285m` clear, half-extent `<= 0.482m`).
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
    build_sculpted_staircase,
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
    """Append a closed tapered rectangular frustum (for plinth moldings, dumpster bin & lantern hoods)."""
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


def bm_to_obj(
    bm,
    name,
    mat,
    smooth=False,
    box_uv_scale=None,
    ground_z=0.0,
    ao_range=0.38,
    ao_dark=0.34,
    underside_dark=0.28,
    top_lift=0.07,
    tint_srgb=(1.0, 1.0, 1.0),
    vcol_ao_hex=None,
):
    """Finalize a BMesh into a linked Blender object with PBR Box-UV+AO or Miniature VCol AO."""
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
        apply_box_uv_and_ao(
            obj,
            scale=box_uv_scale,
            ground_z=ground_z,
            ao_range=ao_range,
            ao_dark=ao_dark,
            underside_dark=underside_dark,
            top_lift=top_lift,
            tint_srgb=tint_srgb,
        )
    elif vcol_ao_hex is not None:
        bake_miniature_ao_vcol(
            obj,
            vcol_ao_hex,
            ground_z=ground_z,
            ao_range=ao_range,
            ao_dark=ao_dark,
            top_lift=top_lift,
            underside_dark=underside_dark,
        )
    return obj


# ---------------------------------------------------------------------------
# 1. Material Palette (Shared Weathered PBR+AO Suites + Hand-Painted Miniature AO)
# ---------------------------------------------------------------------------

def build_materials():
    mats = {}

    # 1. Refreshed Packed PBR Board Surface (Deep wet charcoal-plum cobblestones, amber puddle & pink deli glow!)
    mats["board"] = make_textured_pbr_mat(
        "Mat_AlleyBoard",
        os.path.join(TEX_DIR, "alley_board_albedo.jpg"),
        normal_path=os.path.join(TEX_DIR, "alley_board_normal.png"),
        rough_path=os.path.join(TEX_DIR, "alley_board_rough.jpg"),
        emissive_path=os.path.join(TEX_DIR, "alley_board_emissive.jpg"),
        metallic=0.0,
        roughness=0.72,
        normal_strength=1.05,
        emission_strength=0.68,
        mobile_mat_type=5,
        mobile_hex="#4a3e40",
    )

    # 2. Rich Beveled Dark Walnut Wooden Collector Plinth (shared_walnut_plinth PBR + baked AO!)
    mats["walnut_plinth"] = load_shared_pbr_mat(
        "Alley_WalnutPlinth",
        "shared_walnut_plinth",
        tex_dir=TEX_DIR,
        metallic=0.0,
        roughness=0.38,
        normal_strength=0.88,
        mobile_mat_type=0,
        mobile_hex="#362013",
        use_vcol_ao=True,
    )

    # 3. Dark Weathered Red-Brown Brick Tenement Walls, Dock Risers & Chimney (shared_brick_alley PBR + AO!)
    mats["brick_wall"] = load_shared_pbr_mat(
        "Alley_DarkBrick",
        "shared_brick_alley",
        tex_dir=TEX_DIR,
        metallic=0.0,
        roughness=0.84,
        normal_strength=1.10,
        mobile_mat_type=7,
        mobile_hex="#683026",
        use_vcol_ao=True,
    )

    # 4. Weathered Dark Concrete Coping, Lintels, Sills, Chimney Pedestal/Cap & Curbs (shared_subway_concrete PBR + AO!)
    mats["concrete"] = load_shared_pbr_mat(
        "Alley_WeatheredConcrete",
        "shared_subway_concrete",
        tex_dir=TEX_DIR,
        metallic=0.0,
        roughness=0.82,
        normal_strength=0.58,
        mobile_mat_type=7,
        mobile_hex="#625e58",
        use_vcol_ao=True,
    )

    # Deep recessed mortar & chimney interior soot (never directly lit flat surface)
    mats["mortar_dark"] = make_diorama_mat("Mat_MortarDark", "#151213", roughness=0.95, mobile_mat_type=0)

    # Hand-Painted Miniature AO Vertex-Colored Materials (ZERO flat plastic!)
    mats["iron_black_ao"] = make_vcol_mat("Mat_IronBlackAO", roughness=0.36, metallic=0.70, mobile_mat_type=1)
    mats["iron_dark_ao"] = make_vcol_mat("Mat_IronDarkAO", roughness=0.42, metallic=0.62, mobile_mat_type=1)
    mats["brass_aged_ao"] = make_vcol_mat("Mat_BrassAgedAO", roughness=0.28, metallic=0.84, mobile_mat_type=1)

    mats["dumpster_green_ao"] = make_vcol_mat("Mat_DumpsterGreenAO", roughness=0.56, metallic=0.12, mobile_mat_type=0)
    mats["dumpster_trim_ao"] = make_vcol_mat("Mat_DumpsterTrimAO", roughness=0.60, metallic=0.15, mobile_mat_type=0)
    mats["dumpster_rust_ao"] = make_vcol_mat("Mat_DumpsterRustAO", roughness=0.80, metallic=0.16, mobile_mat_type=0)
    mats["dumpster_lid_ao"] = make_vcol_mat("Mat_DumpsterLidAO", roughness=0.40, metallic=0.14, mobile_mat_type=0)
    mats["dumpster_yellow_ao"] = make_vcol_mat("Mat_DumpsterYellowAO", roughness=0.50, metallic=0.05, mobile_mat_type=0)

    mats["crate_wood_ao"] = make_vcol_mat("Mat_CrateWoodAO", roughness=0.78, metallic=0.0, mobile_mat_type=0)
    mats["crate_slat_ao"] = make_vcol_mat("Mat_CrateSlatAO", roughness=0.84, metallic=0.0, mobile_mat_type=0)
    mats["cone_orange_ao"] = make_vcol_mat("Mat_ConeOrangeAO", roughness=0.44, metallic=0.0, mobile_mat_type=0)
    mats["cone_white_ao"] = make_vcol_mat("Mat_ConeWhiteAO", roughness=0.34, metallic=0.0, mobile_mat_type=0)
    mats["trash_bag_ao"] = make_vcol_mat("Mat_TrashBagAO", roughness=0.18, metallic=0.06, mobile_mat_type=0)

    mats["awning_red_ao"] = make_vcol_mat("Mat_AwningRedAO", roughness=0.76, metallic=0.0, mobile_mat_type=0)
    mats["awning_cream_ao"] = make_vcol_mat("Mat_AwningCreamAO", roughness=0.76, metallic=0.0, mobile_mat_type=0)
    mats["store_green_ao"] = make_vcol_mat("Mat_StoreGreenAO", roughness=0.60, metallic=0.0, mobile_mat_type=0)
    mats["door_wood_ao"] = make_vcol_mat("Mat_DoorWoodAO", roughness=0.74, metallic=0.0, mobile_mat_type=0)
    mats["window_frame_ao"] = make_vcol_mat("Mat_WindowFrameAO", roughness=0.66, metallic=0.0, mobile_mat_type=0)
    mats["window_dark"] = make_diorama_mat("Mat_WindowDark", "#161f2b", roughness=0.18, metallic=0.20, mobile_mat_type=0)

    # ACES-Filmic-Disciplined Saturated Emissives (1.15 .. 1.75 — ZERO white washout!)
    mats["glow_lantern"] = make_diorama_mat(
        "Mat_GlowLantern", "#ff9e18", roughness=0.20,
        emission_hex="#f59e0b", emission_strength=1.55, mobile_mat_type=3,
    )
    mats["glow_window"] = make_diorama_mat(
        "Mat_GlowWindow", "#ffa524", roughness=0.24,
        emission_hex="#f5930b", emission_strength=1.45, mobile_mat_type=3,
    )
    mats["glow_pink"] = make_diorama_mat(
        "Mat_GlowPink", "#f03896", roughness=0.22,
        emission_hex="#ec4899", emission_strength=1.55, mobile_mat_type=3,
    )
    mats["glow_pink_tube"] = make_diorama_mat(
        "Mat_GlowPinkTube", "#ff3ea5", roughness=0.18,
        emission_hex="#f42ea0", emission_strength=1.70, mobile_mat_type=3,
    )

    return mats


# ---------------------------------------------------------------------------
# 2. Carved 8x6 Board Surface + Weathered Concrete Aprons & Brick Dock Join
# ---------------------------------------------------------------------------

def build_alley_board(mats):
    objs = []
    rng = random.Random(108)
    z_gnd = elev_z(0)   # -0.008
    z_elev = elev_z(1)  #  0.442
    slab_z0 = -0.098    # Rests solidly atop the upper dark walnut plinth step (-0.095)!

    tile_specs = {}
    for gy in range(H):
        for gx in range(W):
            jitter = rng.uniform(-0.022, 0.022)
            # Neutral light AO side_srgb so Alley_DarkBrick (use_vcol_ao=True) renders true dark brick
            # with clean top-to-bottom contact AO instead of double-darkening!
            ao_side = (0.98, 0.96, 0.94)
            if (gx, gy) in ELEV_TILES:
                warm = 0.03 if gx == 0 else 0.0
                tile_specs[(gx, gy)] = {
                    "z_top": z_elev,
                    "z_bot": slab_z0,
                    "top_srgb": hex_vary("#8e4430", jitter, warm_shift=warm),
                    "side_srgb": ao_side,
                    "shrink": 0.006,
                    "bevel_xy": 0.024,
                    "bevel_z": 0.016,
                }
            elif gx in (0, W - 1):
                if gx == 0:
                    base_hex = "#9c8b6d" if gy in (0, 1) else "#7c766e"
                else:
                    base_hex = "#946d86" if gy in (0, 1) else "#74716c"
                tile_specs[(gx, gy)] = {
                    "z_top": z_gnd,
                    "z_bot": slab_z0,
                    "top_srgb": hex_vary(base_hex, jitter * 0.7),
                    "side_srgb": ao_side,
                    "shrink": 0.006,
                    "bevel_xy": 0.020,
                    "bevel_z": 0.014,
                }
            else:
                warm = 0.04 if gx <= 2 else (-0.01 if gx >= 5 else 0.015)
                base_hex = "#4b3e37" if gx in (1, 2) else ("#4a3444" if (gx >= 5 and gy <= 2) else "#3d3435")
                tile_specs[(gx, gy)] = {
                    "z_top": z_gnd,
                    "z_bot": slab_z0,
                    "top_srgb": hex_vary(base_hex, jitter, warm_shift=warm),
                    "side_srgb": ao_side,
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
        wall_uv_scale=1.50,
    )
    objs.append(board_obj)

    # Solid dark mortar under-backing strictly 16mm below elev_z(0) and 10mm inside board perimeter
    bm_mortar = bmesh.new()
    bm_append_box(bm_mortar, (0.0, 0.0, -0.060), (W - 0.02, H - 0.02, 0.072))
    objs.append(bm_to_obj(bm_mortar, "Floor_MortarBack", mats["mortar_dark"]))

    # Textured weathered concrete outer sidewalk aprons (|bx| in [4.000, 4.264]) subtly bounce-tinted!
    bm_ap_wn = bmesh.new()
    bm_ap_ws = bmesh.new()
    bm_ap_en = bmesh.new()
    bm_ap_es = bmesh.new()
    bm_dock_ext = bmesh.new()

    for sx in (-1.0, 1.0):
        ax = sx * 4.132
        for gy in (0, 1, 4, 5):
            _, by = tile_xy(0, gy, W, H)
            if sx < 0:
                dst = bm_ap_wn if gy in (0, 1) else bm_ap_ws
            else:
                dst = bm_ap_en if gy in (0, 1) else bm_ap_es
            bm_append_box(
                dst,
                (ax, by, (slab_z0 + z_gnd) * 0.5),
                (0.264, 0.992, z_gnd - slab_z0),
                bevel=0.010,
            )
        # Flush elevated brick dock wall-join extension for gy in (2, 3), meeting tenement brick wall cleanly!
        bm_append_box(
            bm_dock_ext,
            (ax, 0.0, (slab_z0 + z_elev) * 0.5),
            (0.264, 1.992, z_elev - slab_z0),
            bevel=0.010,
        )

    objs.append(bm_to_obj(
        bm_ap_wn, "Floor_ApronWestN", mats["concrete"],
        box_uv_scale=4.2, ground_z=-0.16, ao_range=0.12, ao_dark=0.10, top_lift=0.14,
        tint_srgb=(1.00, 0.93, 0.78),
    ))
    objs.append(bm_to_obj(
        bm_ap_ws, "Floor_ApronWestS", mats["concrete"],
        box_uv_scale=4.2, ground_z=-0.16, ao_range=0.12, ao_dark=0.12, top_lift=0.14,
        tint_srgb=(1.00, 0.98, 0.94),
    ))
    objs.append(bm_to_obj(
        bm_ap_en, "Floor_ApronEastN", mats["concrete"],
        box_uv_scale=4.2, ground_z=-0.16, ao_range=0.12, ao_dark=0.10, top_lift=0.14,
        tint_srgb=(1.00, 0.82, 0.94),
    ))
    objs.append(bm_to_obj(
        bm_ap_es, "Floor_ApronEastS", mats["concrete"],
        box_uv_scale=4.2, ground_z=-0.16, ao_range=0.12, ao_dark=0.12, top_lift=0.14,
        tint_srgb=(0.98, 0.99, 1.00),
    ))
    objs.append(bm_to_obj(
        bm_dock_ext, "Floor_DockWallJoin", mats["brick_wall"],
        box_uv_scale=1.50, ground_z=0.0, ao_range=0.35, ao_dark=0.32,
    ))
    return objs


# ---------------------------------------------------------------------------
# 3. Wide Luxurious Multi-Stepped Dark Walnut Collector Display Plinth
# ---------------------------------------------------------------------------

def build_walnut_plinth(mats):
    """
    Wide (~0.55m on all 4 sides) museum-grade multi-stepped Dark Walnut wooden
    tabletop display plinth (`SLAB_BOT_Z = -0.38` up to `z = -0.092`), skinned
    with `shared_walnut_plinth` PBR + baked crevice AO, supporting the weathered
    concrete diorama base slab (`z = -0.092 .. -0.010`) exactly like the concept art!
    """
    objs = []
    bm_wood = bmesh.new()
    bm_curb = bmesh.new()

    # Board + tenement outer footprint is 9.28m (X: -4.64..+4.64) x 6.12m (Y: -3.06..+3.06).
    # Wide ~0.58m stepped dark walnut picture-frame molding extends out to 10.52m x 7.32m!

    # Tier 0: Subtle shadow-reveal recessed base pad at tabletop contact (z = -0.380 .. -0.358)
    bm_append_box(bm_wood, (0.0, 0.0, -0.369), (10.36, 7.16, 0.022))

    # Tier 1: Wide bottom beveled plinth foot (z = -0.358 .. -0.296)
    bm_append_box(bm_wood, (0.0, 0.0, -0.327), (10.52, 7.32, 0.062), bevel=0.014)

    # Tier 2: Crisp recessed shadow-groove reveal (z = -0.296 .. -0.262)
    bm_append_box(bm_wood, (0.0, 0.0, -0.279), (10.22, 7.02, 0.034))

    # Tier 3: Signature sloped 45-deg picture-frame walnut ogee bevel (z = -0.262 .. -0.168)
    bm_append_tapered_box(bm_wood, (0.0, 0.0), -0.262, -0.168, 10.16, 6.96, 9.78, 6.58)

    # Tier 4: Second fine molding bead & shadow reveal (z = -0.168 .. -0.134)
    bm_append_box(bm_wood, (0.0, 0.0, -0.151), (9.68, 6.48, 0.034))

    # Tier 5: Upper walnut collector plinth table cradling the concrete slab (z = -0.134 .. -0.090)
    bm_append_box(bm_wood, (0.0, 0.0, -0.112), (9.56, 6.36, 0.044), bevel=0.012)

    # Weathered dark concrete diorama base slab skirt resting cleanly atop Tier 5 (z = -0.090 .. -0.010, zero corner overlap!)
    for sy in (-1.0, 1.0):
        bm_append_box(bm_curb, (0.0, sy * 3.038, -0.050), (9.32, 0.072, 0.080), bevel=0.008)
    for sx in (-1.0, 1.0):
        bm_append_box(bm_curb, (sx * 4.636, 0.0, -0.050), (0.052, 6.000, 0.080), bevel=0.008)

    objs.append(bm_to_obj(
        bm_wood, "Frame_WalnutPlinth", mats["walnut_plinth"],
        box_uv_scale=2.2, ground_z=SLAB_BOT_Z, ao_range=0.22, ao_dark=0.36, top_lift=0.12,
        tint_srgb=(1.00, 0.96, 0.92),
    ))
    objs.append(bm_to_obj(
        bm_curb, "Frame_SlabCurb", mats["concrete"],
        box_uv_scale=4.0, ground_z=-0.10, ao_range=0.10, ao_dark=0.26, top_lift=0.09,
    ))
    return objs


# ---------------------------------------------------------------------------
# 4. Twin Brick-and-Iron Elevated Fire-Escape Stoops & Cast-Iron Stairs
# ---------------------------------------------------------------------------

def build_elevated_docks_and_stairs(mats):
    objs = []
    z_gnd = elev_z(0)   # -0.008
    z_plat = elev_z(1)  #  0.442

    bm_coping = bmesh.new()
    bm_iron_blk = bmesh.new()
    bm_iron_dk = bmesh.new()

    rail_bot_z = z_plat + 0.036   # 0.478
    rail_mid_z = z_plat + 0.232   # 0.674
    rail_top_z = z_plat + 0.292   # 0.734
    post_top_z = z_plat + 0.316   # 0.758

    def add_newel_post(px, py, z0_p=z_plat - 0.01, z1_p=post_top_z):
        bm_append_box(bm_iron_blk, (px, py, (z0_p + z1_p) * 0.5), (0.044, 0.044, z1_p - z0_p))
        bm_append_box(bm_iron_blk, (px, py, z1_p + 0.010), (0.056, 0.056, 0.018))
        bm_append_tapered_box(bm_iron_blk, (px, py), z1_p + 0.019, z1_p + 0.046, 0.038, 0.038, 0.006, 0.006)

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

        bm_append_box(bm_iron_blk, (mid.x, mid.y, rail_top_z), (length, 0.028, 0.022), rm)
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

        # Weathered concrete coping trim ledge tucked 16mm below top surface (zero corner Z-fighting!)
        bm_append_box(bm_coping, (inner_x - sx * 0.016, 0.0, z_plat - 0.041), (0.056, 2.02, 0.050), bevel=0.006)
        bm_append_box(bm_coping, (sx * 3.642,  1.012, z_plat - 0.041), (1.254, 0.052, 0.050), bevel=0.006)
        bm_append_box(bm_coping, (sx * 3.642, -1.012, z_plat - 0.041), (1.254, 0.052, 0.050), bevel=0.006)

        # Weathered concrete bottom foundation curb along alley-facing brick riser (zero corner Z-fighting!)
        bm_append_box(bm_coping, (inner_x - sx * 0.012, 0.0, z_gnd + 0.032), (0.044, 2.01, 0.064), bevel=0.006)
        bm_append_box(bm_coping, (sx * 3.640,  1.008, z_gnd + 0.032), (1.256, 0.042, 0.064), bevel=0.006)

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
        stair_run = 0.36
        stair_cy = -1.170
        steps = 5
        stair_objs = build_sculpted_staircase(
            f"Docks_{tag}_Stair",
            stair_cx,
            stair_cy,
            z_gnd,
            z_plat,
            "+Y",
            width=stair_half_w * 2.0,
            mat=mats["iron_dark_ao"],
            steps=steps,
            run=stair_run,
            side_curbs=True,
            curb_mat=mats["iron_black_ao"],
        )
        for so in stair_objs:
            if "_Curb_" in so.name:
                bake_miniature_ao_vcol(so, "#212730", ground_z=z_gnd, ao_range=0.22, ao_dark=0.30, top_lift=0.14)
            else:
                bake_miniature_ao_vcol(so, "#3e4754", ground_z=z_gnd, ao_range=0.22, ao_dark=0.28, top_lift=0.18)
        objs.extend(stair_objs)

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
            bm_append_box(bm_iron_blk, (rx, y_bot, (z_b0 + z_b1) * 0.5), (0.036, 0.036, z_b1 - z_b0))
            bm_append_box(bm_iron_blk, (rx, y_bot, z_b1 + 0.010), (0.046, 0.046, 0.016))
            bm_append_tube_path(bm_iron_blk, [(rx, y_bot, z_b1 - 0.01), (rx, y_top, z_t1)], radius=0.014, segs=6)
            bm_append_tube_path(bm_iron_blk, [(rx, y_bot, z_b1 - 0.11), (rx, y_top, z_t1 - 0.11)], radius=0.009, segs=5)
            for t in (0.34, 0.67):
                ym = y_bot + (y_top - y_bot) * t
                zm_bot = z_gnd + (z_plat - z_gnd) * t + 0.02
                zm_top = (z_b1 - 0.01) + (z_t1 - (z_b1 - 0.01)) * t
                bm_append_box(bm_iron_blk, (rx, ym, (zm_bot + zm_top) * 0.5), (0.012, 0.012, zm_top - zm_bot))

    objs.append(bm_to_obj(
        bm_coping, "Docks_StoneCoping", mats["concrete"],
        box_uv_scale=4.0, ground_z=z_gnd, ao_range=0.20, ao_dark=0.26, top_lift=0.10,
    ))
    objs.append(bm_to_obj(
        bm_iron_blk, "Docks_IronRailings", mats["iron_black_ao"],
        vcol_ao_hex="#232932", ground_z=z_plat, ao_range=0.22, ao_dark=0.30, top_lift=0.16,
    ))
    objs.append(bm_to_obj(
        bm_iron_dk, "Docks_IronAccents", mats["iron_dark_ao"],
        vcol_ao_hex="#38404b", ground_z=z_plat, ao_range=0.22, ao_dark=0.28, top_lift=0.16,
    ))
    return objs


# ---------------------------------------------------------------------------
# 5. Blocking Tile (3,2): Deep Weathered Dark Forest-Green Steel Dumpster
# ---------------------------------------------------------------------------

def build_blocking_dumpster(mats):
    """
    Centerpiece deep weathered forest-green (`#224a2d`) ribbed industrial steel
    dumpster at blocking tile (3,2) (`bx = -0.5, by = +0.5`), angled -8 deg,
    with hand-painted miniature AO shading, side forklift pockets, rolled collar,
    and twin sloped ribbed charcoal lids — strictly inside <= 0.48m half-extent!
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

    # 2. Tapered deep forest-green steel main bin body (z = 0.044 .. 0.545)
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

    # Subtle weathered lower rust/grime skirt band cleanly embedded back + proud >= 14mm!
    for sy_dir in (-1.0, 1.0):
        bm_append_box(bm_rust, to_w(0.0, sy_dir * 0.242, 0.088), (0.71, 0.022, 0.056), rm)
    for sx_dir in (-1.0, 1.0):
        bm_append_box(bm_rust, to_w(sx_dir * 0.362, 0.0, 0.088), (0.022, 0.47, 0.056), rm)

    # 3. Heavy rolled top perimeter rim collar (z = 0.525 .. 0.572)
    bm_append_box(bm_green_dk, to_w(0.0, 0.0, 0.548), (0.82, 0.58, 0.046), rm, bevel=0.008)

    # 4. Welded structural vertical & horizontal reinforcement ribs
    for rx in (-0.25, 0.0, 0.25):
        for sy_dir in (-1.0, 1.0):
            tilt = rot_deg(sy_dir * -4.6, 0.0, 0.0)
            bm_append_box(bm_green_dk, to_w(rx, sy_dir * 0.256, 0.295), (0.036, 0.028, 0.44), rm @ tilt, bevel=0.004)
    for sy_dir in (-1.0, 1.0):
        bm_append_box(bm_green_dk, to_w(0.0, sy_dir * 0.250, 0.165), (0.74, 0.026, 0.038), rm, bevel=0.004)
        bm_append_box(bm_green_dk, to_w(0.0, sy_dir * 0.272, 0.425), (0.78, 0.026, 0.034), rm, bevel=0.004)

    # Corner angle-iron bumpers
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            bm_append_box(bm_green_dk, to_w(sx * 0.372, sy * 0.252, 0.295), (0.048, 0.048, 0.46), rm, bevel=0.005)

    # 5. Protruding Side Forklift Lift-Pocket Channels (BOTH -X and +X ends!)
    for sx in (-1.0, 1.0):
        bm_append_box(bm_green_dk, to_w(sx * 0.394, 0.0, 0.330), (0.064, 0.44, 0.094), rm, bevel=0.005)
        for sy in (-1.0, 1.0):
            bm_append_box(bm_dark, to_w(sx * 0.398, sy * 0.226, 0.330), (0.040, 0.018, 0.062), rm)
        bm_append_cyl(
            bm_dark,
            to_w(sx * 0.415, 0.16, 0.490),
            0.018,
            0.018,
            0.056,
            rot_mat3=rm @ rot_deg(0.0, 90.0, 0.0),
            segs=8,
        )

    # 6. Weathered ochre industrial safety stencil & corner bars (embedded back, front >= 15mm proud!)
    bm_append_box(bm_yellow, to_w(-0.11, -0.272, 0.475), (0.155, 0.026, 0.036), rm, bevel=0.002)
    bm_append_box(bm_yellow, to_w( 0.15, -0.272, 0.475), (0.092, 0.026, 0.024), rm, bevel=0.002)
    for sx in (-0.34, 0.34):
        bm_append_box(bm_yellow, to_w(sx, -0.272, 0.482), (0.028, 0.026, 0.070), rm)

    # 7. Twin Hinged Sloped Dark-Charcoal Ribbed Lids
    lid_tilt = rot_deg(7.5, 0.0, 0.0)
    rm_lid = rm @ lid_tilt
    bm_append_box(bm_green_dk, to_w(0.0, 0.255, 0.594), (0.78, 0.044, 0.070), rm, bevel=0.004)
    for sx in (-0.375, 0.375):
        bm_append_box(bm_green_dk, to_w(sx, 0.03, 0.578), (0.036, 0.48, 0.044), rm_lid, bevel=0.004)

    for side_x in (-0.198, 0.198):
        bm_append_box(bm_lid, to_w(side_x, 0.0, 0.614), (0.378, 0.565, 0.034), rm_lid, bevel=0.006)
        for rx_off in (-0.132, -0.045, 0.045, 0.132):
            bm_append_box(bm_lid, to_w(side_x + rx_off, 0.005, 0.635), (0.028, 0.475, 0.022), rm_lid, bevel=0.003)
        bm_append_box(bm_lid, to_w(side_x, -0.288, 0.568), (0.370, 0.026, 0.046), rm, bevel=0.004)
        bm_append_box(bm_yellow, to_w(side_x, -0.304, 0.572), (0.140, 0.018, 0.016), rm, bevel=0.002)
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
        bm_to_obj(bm_green, "Dumpster_BodyGreen", mats["dumpster_green_ao"], vcol_ao_hex="#316840", ground_z=z0, ao_range=0.30, ao_dark=0.26, top_lift=0.12),
        bm_to_obj(bm_green_dk, "Dumpster_RibsTrim", mats["dumpster_trim_ao"], vcol_ao_hex="#20482b", ground_z=z0, ao_range=0.30, ao_dark=0.26, top_lift=0.12),
        bm_to_obj(bm_rust, "Dumpster_RustWear", mats["dumpster_rust_ao"], vcol_ao_hex="#4d3425", ground_z=z0, ao_range=0.18, ao_dark=0.28, top_lift=0.06),
        bm_to_obj(bm_lid, "Dumpster_Lids", mats["dumpster_lid_ao"], vcol_ao_hex="#1f242c", ground_z=z0 + 0.45, ao_range=0.20, ao_dark=0.24, top_lift=0.18),
        bm_to_obj(bm_yellow, "Dumpster_YellowTrim", mats["dumpster_yellow_ao"], vcol_ao_hex="#cf9b30", ground_z=z0 + 0.35, ao_range=0.16, ao_dark=0.20, top_lift=0.08),
        bm_to_obj(bm_dark, "Dumpster_Hardware", mats["iron_black_ao"], vcol_ao_hex="#222830", ground_z=z0, ao_range=0.22, ao_dark=0.30, top_lift=0.12),
    ]
    return [o for o in objs if o is not None]


# ---------------------------------------------------------------------------
# 6. Blocking Tile (4,3): Weathered Dark Brick Chimney + Antique Brass Lantern
# ---------------------------------------------------------------------------

def build_blocking_chimney(mats):
    """
    Iconic weathered dark red-brown brick steam-vent chimney column at (4,3):
      - 2-tier beveled weathered dark concrete pedestal (`Alley_WeatheredConcrete`)
      - Dark weathered brick masonry shaft (`Alley_DarkBrick`) + corbelled collar
      - Heavy beveled weathered concrete flue crown with deeply recessed black soot flue
      - Prominent antique-brass & glowing warm-amber (`emission=1.55`) hanging wall
        lantern on its South face (`-Y`), matching the concept art!
    """
    cx, cy = tile_xy(*CHIMNEY_TILE, W, H)
    z0 = elev_z(0)

    bm_conc = bmesh.new()
    bm_brick = bmesh.new()
    bm_soot = bmesh.new()
    bm_brass = bmesh.new()
    bm_iron = bmesh.new()
    bm_glow = bmesh.new()

    # 1. Two-tier beveled weathered concrete pedestal base (half-extent 0.43m <= 0.48m!)
    bm_append_box(bm_conc, (cx, cy, z0 + 0.042), (0.86, 0.86, 0.084), bevel=0.016)
    bm_append_box(bm_conc, (cx, cy, z0 + 0.124), (0.62, 0.62, 0.086), bevel=0.014)

    # 2. Tall weathered dark-brick masonry shaft + lower plinth collar + upper corbelled band
    bm_append_box(bm_brick, (cx, cy, z0 + 0.640), (0.48, 0.48, 0.960), bevel=0.008)
    bm_append_box(bm_brick, (cx, cy, z0 + 0.995), (0.53, 0.53, 0.072), bevel=0.008)
    bm_append_box(bm_brick, (cx, cy, z0 + 0.195), (0.52, 0.52, 0.068), bevel=0.006)

    # 3. Heavy stepped weathered concrete chimney crown with REAL deeply recessed hollow square flue!
    bm_append_box(bm_conc, (cx, cy, z0 + 1.115), (0.55, 0.55, 0.044), bevel=0.008)
    cw_h = 0.162
    cw_zc = z0 + 1.137 + cw_h * 0.5
    wall_t = 0.164
    bm_append_box(bm_conc, (cx, cy + 0.214, cw_zc), (0.60, wall_t, cw_h), bevel=0.010)
    bm_append_box(bm_conc, (cx, cy - 0.214, cw_zc), (0.60, wall_t, cw_h), bevel=0.010)
    bm_append_box(bm_conc, (cx - 0.214, cy, cw_zc), (wall_t, 0.268, cw_h), bevel=0.010)
    bm_append_box(bm_conc, (cx + 0.214, cy, cw_zc), (wall_t, 0.268, cw_h), bevel=0.010)

    # Recessed dark-soot interior flue shaft & floor plug
    bm_append_box(bm_soot, (cx, cy, z0 + 1.134), (0.266, 0.266, 0.032))
    for sy in (-1.0, 1.0):
        bm_append_box(bm_soot, (cx, cy + sy * 0.128, z0 + 1.208), (0.258, 0.014, 0.132))
    for sx in (-1.0, 1.0):
        bm_append_box(bm_soot, (cx + sx * 0.128, cy, z0 + 1.208), (0.014, 0.244, 0.132))

    # 4. Cast-iron soot cleanout access door on North face (+Y)
    bm_append_box(bm_iron, (cx, cy + 0.248, z0 + 0.34), (0.16, 0.028, 0.20), bevel=0.004)
    bm_append_box(bm_brass, (cx + 0.055, cy + 0.268, z0 + 0.34), (0.020, 0.018, 0.044))

    # 5. Prominent Antique-Brass & Warm-Amber Hanging Wall Lantern on South face (-Y)!
    wy = cy - 0.240
    lz = z0 + 0.785
    ly = wy - 0.140  # Lantern center Y (-0.880, max extent 0.460m <= 0.48m!)

    bm_append_box(bm_iron, (cx, wy - 0.014, lz + 0.052), (0.128, 0.028, 0.198), bevel=0.004)
    bm_append_box(bm_brass, (cx, wy - 0.028, lz + 0.052), (0.088, 0.020, 0.150), bevel=0.003)

    # Graceful swan-neck curved antique-brass bracket arm + dark iron scroll strut
    bm_append_tube_path(
        bm_brass,
        [
            (cx, wy - 0.018, lz + 0.115),
            (cx, wy - 0.068, lz + 0.152),
            (cx, wy - 0.120, lz + 0.156),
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
            (cx, wy - 0.122, lz + 0.122),
        ],
        radius=0.008,
        segs=5,
    )

    # Tapered warm-amber glowing glass lantern body (ACES-safe saturated amber!)
    bm_append_tapered_box(bm_glow, (cx, ly), lz - 0.084, lz + 0.056, 0.086, 0.086, 0.128, 0.128)

    # Antique brass base cup, finial, pagoda roof hood, top spire & 4 dark iron corner cage muntins
    bm_append_tapered_box(bm_brass, (cx, ly), lz - 0.108, lz - 0.082, 0.044, 0.044, 0.096, 0.096)
    bm_append_cyl(bm_brass, (cx, ly, lz - 0.126), 0.006, 0.018, 0.034, segs=6)
    bm_append_tapered_box(bm_brass, (cx, ly), lz + 0.056, lz + 0.122, 0.162, 0.162, 0.044, 0.044)
    bm_append_cyl(bm_brass, (cx, ly, lz + 0.142), 0.022, 0.005, 0.038, segs=6)
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            bm_append_tube_path(
                bm_iron,
                [
                    (cx + sx * 0.045, ly + sy * 0.045, lz - 0.084),
                    (cx + sx * 0.066, ly + sy * 0.066, lz + 0.058),
                ],
                radius=0.0065,
                segs=4,
            )

    objs = [
        bm_to_obj(bm_conc, "Chimney_ConcreteBaseCap", mats["concrete"], box_uv_scale=3.4, ground_z=z0, ao_range=0.26, ao_dark=0.30, top_lift=0.11),
        bm_to_obj(bm_brick, "Chimney_BrickShaft", mats["brick_wall"], box_uv_scale=1.25, ground_z=z0, ao_range=0.38, ao_dark=0.34, top_lift=0.06),
        bm_to_obj(bm_soot, "Chimney_FlueSoot", mats["mortar_dark"]),
        bm_to_obj(bm_brass, "Chimney_LanternBrass", mats["brass_aged_ao"], vcol_ao_hex="#b08438", ground_z=z0 + 0.60, ao_range=0.20, ao_dark=0.28, top_lift=0.14),
        bm_to_obj(bm_iron, "Chimney_LanternIron", mats["iron_black_ao"], vcol_ao_hex="#212730", ground_z=z0 + 0.25, ao_range=0.25, ao_dark=0.30, top_lift=0.12),
        bm_to_obj(bm_glow, "Chimney_LanternGlow", mats["glow_lantern"]),
    ]
    return [o for o in objs if o is not None]


# ---------------------------------------------------------------------------
# 7. 6 Hindering Cover Tiles (Weathered Slatted Crates, Sculpted Bags & Cones)
# ---------------------------------------------------------------------------

def build_hindering_cover(mats):
    """
    Populates all 6 hindering cover tiles [(2,3), (5,2), (1,4), (6,1), (2,1), (5,4)]
    with lush, cohesive miniature cover piles matching the concept art:
      - Chunky weathered warm-brown slatted wooden delivery crates with recessed
        plank cores, timber framing & diagonal bracing (baked miniature AO!)
      - Sculpted lumpy glossy dark-charcoal tied trash bags with crinkled fold
        ridges, cinched necks & pinched rabbit-ear tops (NOT smooth balls!)
      - Crisp zero-Z-fight 3-band orange-and-white safety traffic cones!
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
        """Chunky miniature wooden delivery crate with recessed planks, perimeter frame & diagonal braces."""
        rm = rot_deg(0.0, 0.0, yaw_deg)
        pv = Vector((cx, cy, z0 + z_base))

        def wpt(lx, ly, lz):
            return pv + (rm @ Vector((lx, ly, lz)))

        inner = sz - 0.028
        bm_append_box(bm_crate_in, wpt(0.0, 0.0, sz * 0.5), (inner, inner, inner), rm)

        t = 0.030
        h = sz * 0.5
        e = h - t * 0.5
        for sx in (-e, e):
            for sy in (-e, e):
                bm_append_box(bm_crate_out, wpt(sx, sy, h), (t, t, sz), rm)
        for sy in (-e, e):
            for tz in (t * 0.5, sz - t * 0.5):
                bm_append_box(bm_crate_out, wpt(0.0, sy, tz), (sz, t, t), rm)
        for sx in (-e, e):
            for tz in (t * 0.5, sz - t * 0.5):
                bm_append_box(bm_crate_out, wpt(sx, 0.0, tz), (t, sz - 2.0 * t + 0.004, t), rm)
        # Diagonal cross-braces on BOTH X and Y faces (proud 12mm clear of recessed slat core!)
        diag_len = inner * 1.12
        for sy_s in (-1.0, 1.0):
            bm_append_box(bm_crate_out, wpt(0.0, sy_s * e, h), (diag_len, 0.016, 0.026), rm @ rot_deg(0.0, 45.0, 0.0))
        for sx_s in (-1.0, 1.0):
            bm_append_box(bm_crate_out, wpt(sx_s * e, 0.0, h), (0.016, diag_len, 0.026), rm @ rot_deg(45.0, 0.0, 0.0))
        # Center lid timber batten
        bm_append_box(bm_crate_out, wpt(0.0, 0.0, sz - t * 0.45), (sz - 0.01, 0.028, 0.016), rm)

    def add_traffic_cone(cx, cy, height, yaw_deg):
        """Crisp 3-segment orange-and-white safety traffic cone (ZERO overlapping Z-fighting!)."""
        rm = rot_deg(0.0, 0.0, yaw_deg)
        bm_append_box(bm_cone_base, (cx, cy, z0 + 0.010), (0.126, 0.126, 0.020), rm)
        cone_h = height - 0.018
        r_bot = 0.052
        r_top = 0.012
        t1, t2 = 0.43, 0.72
        z_a = z0 + 0.018
        z_b = z_a + cone_h * t1
        z_c = z_a + cone_h * t2
        z_d = z_a + cone_h
        r_b = r_bot * (1.0 - t1) + r_top * t1
        r_c = r_bot * (1.0 - t2) + r_top * t2
        # Stacked non-overlapping frustums: lower orange, middle white reflective collar, upper orange tip!
        bm_append_cyl(bm_cone_org, (cx, cy, (z_a + z_b) * 0.5), r_bot, r_b, z_b - z_a, segs=8)
        bm_append_cyl(bm_cone_wht, (cx, cy, (z_b + z_c) * 0.5), r_b + 0.002, r_c + 0.002, z_c - z_b, segs=8)
        bm_append_cyl(bm_cone_org, (cx, cy, (z_c + z_d) * 0.5), r_c, r_top, z_d - z_c, segs=8)

    def add_trash_bag(cx, cy, rx, ry, height, yaw_deg, seed):
        """Sculpted slumped glossy charcoal NYC garbage sack with crinkled angular folds & prominent pinched tied ears."""
        rng = random.Random(seed)
        rm = rot_deg(0.0, 0.0, yaw_deg)
        tmp = bmesh.new()
        bmesh.ops.create_uvsphere(tmp, u_segments=10, v_segments=7, radius=1.0)
        ph1 = rng.uniform(0.0, math.tau)
        ph2 = rng.uniform(0.0, math.tau)
        lean_x = rng.uniform(-0.14, 0.14)
        lean_y = rng.uniform(-0.14, 0.14)
        for v in tmp.verts:
            u = (v.co.z + 1.0) * 0.5
            ang = math.atan2(v.co.y, v.co.x)
            if u < 0.15:
                # Heavy wide flat-slumped base sitting squat on cobblestones
                scale_r = 0.84 + 0.24 * (u / 0.15)
                nz = u * 0.18
            elif u < 0.66:
                t = (u - 0.15) / 0.51
                # Heavy pear-shaped slumped garbage sack (wide low belly tapering up to pinched shoulders!)
                scale_r = 1.08 - 0.42 * (t ** 1.55) + 0.12 * math.sin(t * math.pi)
                nz = 0.027 + t * 0.64
            elif u < 0.80:
                t = (u - 0.66) / 0.14
                # Sharp dramatic cinched twist-tie waist!
                scale_r = 0.66 * (1.0 - t) + 0.14 * t
                nz = 0.667 + t * 0.115
            else:
                t = (u - 0.80) / 0.20
                # Prominent floppy splayed twin-eared plastic knot top!
                ear = 0.45 + 1.25 * abs(math.cos(ang + 0.25)) * (0.4 + 0.6 * t)
                scale_r = (0.14 + 0.42 * t) * ear
                nz = 0.782 + t * 0.218
            # Expressive crinkled plastic pleats & angular trash lumps inside!
            neck_creases = 0.15 * math.sin(ang * 5.0 + ph1) * max(0.0, min(1.0, (u - 0.35) * 2.2))
            belly_lumps = (
                0.15 * math.sin(ang * 3.0 + ph1 + u * 2.4)
                + 0.09 * math.cos(ang * 4.0 - ph2 - u * 4.2)
            )
            lump = 1.0 + belly_lumps + neck_creases + rng.uniform(-0.025, 0.025)
            v.co.x = v.co.x * rx * scale_r * lump + lean_x * rx * (u ** 1.2)
            v.co.y = v.co.y * ry * scale_r * lump + lean_y * ry * (u ** 1.2)
            v.co.z = max(0.0, nz * height)
        bmesh.ops.transform(tmp, matrix=Matrix.Translation(Vector((cx, cy, z0))) @ rm.to_4x4(), verts=tmp.verts)
        bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces)
        vmap = [bm_bag.verts.new(v.co) for v in tmp.verts]
        for f in tmp.faces:
            bm_bag.faces.new([vmap[v.index] for v in f.verts])
        tmp.free()

    # Cohesive chunky L-shaped rim-clusters on ALL 6 hindering tiles!
    # Every cluster hugs 1 corner + 2 adjacent edges (chunky crates + nestled lumpy bags + safety cone)
    # while preserving a generous circular center pocket (r >= 0.285m) and half-extent <= 0.482m!
    def build_l_cluster(tx, ty, corner_sx, corner_sy, variant):
        sx, sy = corner_sx, corner_sy
        if variant == 0:
            # Chunky corner delivery crate + small top parcel + 2 plump bags + second crate + cone!
            add_slatted_crate(tx + sx * 0.348, ty + sy * 0.348, 0.244, sx * sy * 6.0)
            add_slatted_crate(tx + sx * 0.348, ty + sy * 0.348, 0.092, -sx * sy * 15.0, z_base=0.232)
            add_trash_bag(tx + sx * 0.068, ty + sy * 0.386, 0.094, 0.074, 0.215, 14.0, 11 + int(tx * 10 + ty))
            add_trash_bag(tx - sx * 0.132, ty + sy * 0.386, 0.090, 0.074, 0.198, -24.0, 29 + int(tx * 10))
            add_slatted_crate(tx - sx * 0.352, ty + sy * 0.352, 0.222, -sx * 8.0)
            add_traffic_cone(tx + sx * 0.394, ty + sy * 0.068, 0.252, 12.0)
        elif variant == 1:
            # Double wooden delivery crates + nestled plump trash bag pair + safety cone!
            add_slatted_crate(tx + sx * 0.348, ty + sy * 0.348, 0.246, -sx * 6.0)
            add_trash_bag(tx + sx * 0.386, ty + sy * 0.078, 0.074, 0.094, 0.218, 8.0, 41 + int(ty * 10))
            add_trash_bag(tx + sx * 0.386, ty - sy * 0.122, 0.074, 0.090, 0.200, -10.0, 57 + int(tx * 10))
            add_traffic_cone(tx + sx * 0.084, ty + sy * 0.394, 0.255, -14.0)
            add_slatted_crate(tx - sx * 0.350, ty + sy * 0.350, 0.226, sx * 8.0)
        else:
            # Corner crate stack + plump 3-bag huddle + vivid traffic cone!
            add_slatted_crate(tx + sx * 0.348, ty + sy * 0.348, 0.244, sx * 7.0)
            add_slatted_crate(tx + sx * 0.348, ty + sy * 0.348, 0.090, sx * 21.0, z_base=0.232)
            add_traffic_cone(tx + sx * 0.088, ty + sy * 0.394, 0.250, 22.0)
            add_trash_bag(tx - sx * 0.118, ty + sy * 0.386, 0.092, 0.074, 0.212, -8.0, 73 + int(tx * 10))
            add_trash_bag(tx - sx * 0.352, ty + sy * 0.356, 0.094, 0.088, 0.222, 26.0, 89 + int(ty * 10))
            add_trash_bag(tx + sx * 0.386, ty + sy * 0.078, 0.074, 0.094, 0.202, 10.0, 97 + int(tx * 10))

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
        bm_to_obj(bm_crate_out, "Cover_CrateFrames", mats["crate_wood_ao"], vcol_ao_hex="#94653a", ground_z=z0, ao_range=0.22, ao_dark=0.38, top_lift=0.14),
        bm_to_obj(bm_crate_in, "Cover_CrateSlats", mats["crate_slat_ao"], vcol_ao_hex="#644023", ground_z=z0, ao_range=0.22, ao_dark=0.40, top_lift=0.08),
        bm_to_obj(bm_cone_org, "Cover_TrafficCones", mats["cone_orange_ao"], smooth=True, vcol_ao_hex="#ed5a14", ground_z=z0, ao_range=0.16, ao_dark=0.28, top_lift=0.10),
        bm_to_obj(bm_cone_wht, "Cover_ConeStripes", mats["cone_white_ao"], smooth=True, vcol_ao_hex="#e8eff5", ground_z=z0, ao_range=0.12, ao_dark=0.16, top_lift=0.06),
        bm_to_obj(bm_cone_base, "Cover_ConeBases", mats["iron_black_ao"], vcol_ao_hex="#1c2026", ground_z=z0, ao_range=0.05, ao_dark=0.25, top_lift=0.08),
        bm_to_obj(bm_bag, "Cover_TrashBags", mats["trash_bag_ao"], smooth=True, vcol_ao_hex="#202630", ground_z=z0, ao_range=0.18, ao_dark=0.44, top_lift=0.22),
    ]
    return [o for o in objs if o is not None]


# ---------------------------------------------------------------------------
# 8. Cutaway Stepped Dark-Brick Tenement Facades, Bodega Storefront & Streetlamps
# ---------------------------------------------------------------------------

def build_tenement_facades_and_lamps(mats):
    z0 = elev_z(0)
    z_plat = elev_z(1)

    bm_brick = bmesh.new()
    bm_conc = bmesh.new()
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
        """Individually-jointed weathered dark concrete coping slabs along top of cutaway walls."""
        span = y1_b - y0_b
        n_seg = max(2, int(round(span / 0.96)))
        seg_l = span / n_seg
        # Shadow drip bed cleanly below coping slabs (no coplanar faces!)
        bm_append_box(bm_conc, (xc, (y0_b + y1_b) * 0.5, z_top + 0.011), (width_x - 0.032, span + 0.01, 0.022))
        for i in range(n_seg):
            yc = y0_b + (i + 0.5) * seg_l
            bm_append_box(bm_conc, (xc, yc, z_top + 0.047), (width_x, seg_l - 0.016, 0.050), bevel=0.008)

    def add_window(wall_face_x, outward_dir, wy, z_bot, w_y, h_z, lit_amber=True, with_sill=True):
        """Recessed NYC paned tenement window with strict >= 14mm anti-Z-fighting steps!"""
        zc = z_bot + h_z * 0.5
        d = outward_dir
        # Weathered concrete lintel & sill (front proud +52mm)
        bm_append_box(bm_conc, (wall_face_x + d * 0.022, wy, z_bot + h_z + 0.034), (0.060, w_y + 0.11, 0.060))
        if with_sill:
            bm_append_box(bm_conc, (wall_face_x + d * 0.026, wy, z_bot - 0.024), (0.064, w_y + 0.12, 0.044))

        # Glass/glowing window pane (embedded back -0.006 inside wall, front cleanly proud +16mm!)
        glass_dst = bm_glow_win if lit_amber else bm_glass_dk
        bm_append_box(glass_dst, (wall_face_x + d * 0.005, wy, zc), (0.022, w_y - 0.036, h_z - 0.036))

        # Dark wooden perimeter frame (front cleanly proud +34mm -> +18mm proud of glass!)
        ft = 0.030
        fx = wall_face_x + d * 0.016
        bm_append_box(bm_frame, (fx, wy, z_bot + h_z - ft * 0.5), (0.036, w_y, ft))
        bm_append_box(bm_frame, (fx, wy, z_bot + ft * 0.5), (0.036, w_y, ft))
        bm_append_box(bm_frame, (fx, wy - (w_y - ft) * 0.5, zc), (0.036, ft, h_z - 2.0 * ft + 0.004))
        bm_append_box(bm_frame, (fx, wy + (w_y - ft) * 0.5, zc), (0.036, ft, h_z - 2.0 * ft + 0.004))

        # Crisp dark wood sash muntins (front cleanly proud +32mm -> +16mm proud of glass!)
        mx = wall_face_x + d * 0.022
        bm_append_box(bm_frame, (mx, wy, zc + 0.02), (0.020, w_y - 0.03, 0.022))
        bm_append_box(bm_frame, (mx, wy, zc), (0.020, 0.018, h_z - 0.03))

    def add_wall_sconce(wall_face_x, outward_dir, wy, wz):
        """Cozy glowing warm-amber antique-brass wall sconce flanking a tenement doorway/dock."""
        d = outward_dir
        bm_append_box(bm_iron_blk, (wall_face_x + d * 0.010, wy, wz + 0.01), (0.024, 0.068, 0.105), bevel=0.003)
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
        """Ornate miniature black wrought-iron fire-escape balcony hanging along `outward_dir`."""
        d = outward_dir
        x_in = wall_x
        x_out = wall_x + d * depth_x
        xc = (x_in + x_out) * 0.5
        y0 = wy - width_y * 0.5
        y1 = wy + width_y * 0.5
        rail_h = 0.27

        bm_append_box(bm_iron_blk, (xc, wy, z_deck), (depth_x, width_y, 0.022))
        for i in range(4):
            gx = x_in + d * (0.045 + i * ((depth_x - 0.07) / 3.0))
            bm_append_box(bm_iron_dk, (gx, wy, z_deck + 0.014), (0.014, width_y - 0.03, 0.012))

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
        """Tall vintage black cast-iron NYC streetlamp with saturated warm-amber glass lantern!"""
        # Stepped octagonal pedestal base (r <= 0.058m -> strictly clear of playable board!)
        bm_append_cyl(bm_iron_blk, (lx, ly, z0 + 0.034), 0.058, 0.052, 0.068, segs=8)
        bm_append_cyl(bm_iron_blk, (lx, ly, z0 + 0.145), 0.048, 0.034, 0.156, segs=8)
        bm_append_cyl(bm_iron_dk,  (lx, ly, z0 + 0.238), 0.044, 0.038, 0.030, segs=8)

        # Tall tapered cast-iron post rising to z = 1.38 so lantern glows proudly above brick wall!
        bm_append_cyl(bm_iron_blk, (lx, ly, z0 + 0.805), 0.028, 0.018, 1.110, segs=8)
        bm_append_cyl(bm_iron_dk,  (lx, ly, z0 + 0.640), 0.030, 0.030, 0.026, segs=8)
        bm_append_cyl(bm_iron_dk,  (lx, ly, z0 + 1.320), 0.028, 0.034, 0.036, segs=8)
        # Signature NYC cast-iron ladder-rest crossbar
        bm_append_box(bm_iron_blk, (lx, ly, z0 + 1.225), (0.018, 0.144, 0.016))

        # Flared cast-iron lantern cup
        bm_append_cyl(bm_iron_blk, (lx, ly, z0 + 1.380), 0.024, 0.060, 0.064, segs=6)

        # Cozy glowing warm-amber hexagonal glass lantern (z = 1.41 .. 1.62)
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

        # Stepped pagoda cast-iron lantern roof hood & spire finial (max radius 0.075m!)
        bm_append_cyl(bm_iron_blk, (lx, ly, z0 + 1.656), 0.075, 0.024, 0.068, segs=6)
        bm_append_cyl(bm_iron_blk, (lx, ly, z0 + 1.714), 0.018, 0.004, 0.052, segs=6)

    # =========================================================================
    # A. WEST CUTAWAY DARK-BRICK TENEMENT FACADE (bx in [-4.62, -4.26])
    # =========================================================================
    wx_in = -4.26
    wx_out = -4.62
    wx_c = -4.44
    w_thick = 0.36

    west_bays = [
        (+0.98, +3.02, 1.24),
        (-1.02, +0.98, 1.18),
        (-3.02, -1.02, 1.06),
    ]
    # Single continuous concrete foundation plinth along entire West facade (zero bay-seam Z-fighting!)
    bm_append_box(bm_conc, (wx_c, 0.0, z0 + 0.058), (w_thick + 0.064, 6.06, 0.132), bevel=0.006)
    for y0_b, y1_b, zt_b in west_bays:
        # Tuck brick bay ends 22mm inside their flanking brick pilasters so end walls NEVER share coplanar faces!
        by0 = y0_b + 0.022
        by1 = y1_b - 0.022
        yc_b = (by0 + by1) * 0.5
        yl_b = by1 - by0
        bm_append_box(bm_brick, (wx_c, yc_b, (-0.092 + zt_b) * 0.5), (w_thick, yl_b, zt_b + 0.092))
        add_segmented_coping(wx_c, y0_b, y1_b, zt_b, w_thick + 0.076)

    for py, zt_p in ((+2.95, 1.24), (+0.98, 1.24), (-1.02, 1.18), (-2.95, 1.06)):
        # Pilasters rise cleanly from top of concrete foundation plinth to 10mm under coping cap (zero coplanar seams!)
        pz0 = z0 + 0.120
        pz1 = zt_p - 0.010
        bm_append_box(bm_brick, (wx_c, py, (pz0 + pz1) * 0.5), (w_thick + 0.048, 0.14, pz1 - pz0), bevel=0.005)

    # Recessed warm-lit golden amber & evening apartment windows on BOTH alley & exterior West faces
    west_windows_in = [
        (+2.26, 0.44, 0.50, 0.54, True),
        (+1.42, 0.44, 0.46, 0.54, False),
        (+0.42, 0.54, 0.44, 0.46, True),
        (-2.06, 0.36, 0.50, 0.50, True),
    ]
    for wy, zb, ww, wh, is_lit in west_windows_in:
        add_window(wx_in, +1.0, wy, zb, ww, wh, lit_amber=is_lit)

    # Dark-framed paneled tenement entry door opening onto West elevated brick dock (`by = -0.36`)!
    bm_append_box(bm_conc,    (wx_in + 0.022, -0.36, z_plat + 0.64), (0.056, 0.54, 0.058), bevel=0.006)
    bm_append_box(bm_frame,   (wx_in + 0.018, -0.36, z_plat + 0.31), (0.044, 0.46, 0.62))
    bm_append_box(bm_door_wd, (wx_in + 0.010, -0.36, z_plat + 0.31), (0.024, 0.38, 0.56))
    bm_append_box(bm_frame,   (wx_in + 0.024, -0.36, z_plat + 0.44), (0.018, 0.25, 0.18))
    bm_append_box(bm_frame,   (wx_in + 0.024, -0.36, z_plat + 0.18), (0.018, 0.25, 0.18))
    bm_append_box(bm_brass,   (wx_in + 0.036, -0.22, z_plat + 0.29), (0.016, 0.016, 0.048))

    # Ground-level dark-framed tenement basement/service doorway on North-West alley face
    bm_append_box(bm_conc,    (wx_in + 0.022, -1.42, 0.80), (0.056, 0.46, 0.058), bevel=0.006)
    bm_append_box(bm_frame,   (wx_in + 0.018, -1.42, 0.38), (0.042, 0.40, 0.78))
    bm_append_box(bm_door_wd, (wx_in + 0.010, -1.42, 0.38), (0.024, 0.32, 0.72))

    # Exterior West face windows matching concept art (visible left exterior!)
    west_windows_out = [
        (+2.24, 0.44, 0.52, 0.54, True),
        (+1.38, 0.44, 0.46, 0.54, True),
        (+0.38, 0.50, 0.46, 0.48, True),
        (-0.56, 0.50, 0.46, 0.48, False),
        (-2.06, 0.36, 0.52, 0.50, True),
    ]
    for wy, zb, ww, wh, is_lit in west_windows_out:
        add_window(wx_out, -1.0, wy, zb, ww, wh, lit_amber=is_lit)

    # 2 Hanging Black Wrought-Iron Mini Fire-Escape Balconies on OUTER West face (exact concept art!)
    add_fire_escape_balcony(wx_out, -1.0, +2.24, 0.38, 0.90, depth_x=0.31)
    add_fire_escape_balcony(wx_out, -1.0, -2.06, 0.30, 0.90, depth_x=0.31)

    # Outer West cast-iron rain downspout pipe between balconies (matches concept art facade!)
    bm_append_cyl(bm_iron_dk, (wx_out - 0.032, -0.04, 0.56), 0.022, 0.022, 1.18, segs=6)

    # Sleek black wrought-iron Juliet window balconies on INNER West alley face (bx <= -4.08 > 4.04!)
    add_fire_escape_balcony(wx_in, +1.0, +1.42, 0.40, 0.64, depth_x=0.17)
    add_fire_escape_balcony(wx_in, +1.0, -2.06, 0.30, 0.66, depth_x=0.17)

    # Cozy antique-brass wall sconce lighting the West elevated brick dock!
    add_wall_sconce(wx_in, +1.0, +0.02, 0.86)

    # Cast-iron rain downspout & electric meter box tucked on inner West wall
    bm_append_cyl(bm_iron_dk, (wx_in + 0.030, +2.86, 0.60), 0.020, 0.020, 1.22, segs=6)
    bm_append_box(bm_iron_dk, (wx_in + 0.032, -1.16, 0.42), (0.056, 0.14, 0.20), bevel=0.004)

    # 2 Tall Vintage Black Cast-Iron NYC Streetlamps on West sidewalk (`bx = -4.12`, inner X = -4.045!)
    add_streetlamp(-4.12, +2.42)
    add_streetlamp(-4.12, +1.24)

    # =========================================================================
    # B. EAST CUTAWAY DARK-BRICK TENEMENT FACADE + BODEGA STOREFRONT (bx in [+4.26, +4.62])
    # =========================================================================
    ex_in = +4.26
    ex_out = +4.62
    ex_c = +4.44

    east_bays = [
        (+0.98, +3.02, 1.44),
        (-1.02, +0.98, 1.22),
        (-3.02, -1.02, 1.08),
    ]
    # Single continuous concrete foundation plinth along entire East facade (zero bay-seam Z-fighting!)
    bm_append_box(bm_conc, (ex_c, 0.0, z0 + 0.058), (w_thick + 0.064, 6.06, 0.132), bevel=0.006)
    for y0_b, y1_b, zt_b in east_bays:
        # Tuck brick bay ends 22mm inside their flanking brick pilasters so end walls NEVER share coplanar faces!
        by0 = y0_b + 0.022
        by1 = y1_b - 0.022
        yc_b = (by0 + by1) * 0.5
        yl_b = by1 - by0
        bm_append_box(bm_brick, (ex_c, yc_b, (-0.092 + zt_b) * 0.5), (w_thick, yl_b, zt_b + 0.092))
        add_segmented_coping(ex_c, y0_b, y1_b, zt_b, w_thick + 0.076)

    for py, zt_p in ((+2.95, 1.44), (+0.98, 1.44), (-1.02, 1.22), (-2.95, 1.08)):
        # Pilasters rise cleanly from top of concrete foundation plinth to 10mm under coping cap (zero coplanar seams!)
        pz0 = z0 + 0.120
        pz1 = zt_p - 0.010
        bm_append_box(bm_brick, (ex_c, py, (pz0 + pz1) * 0.5), (w_thick + 0.048, 0.14, pz1 - pz0), bevel=0.005)

    # --- Cozy East Bodega / Deli Storefront (`by in [+1.48, +2.50]`) ---
    # Dark green wooden storefront kickplate, cornice & pilasters (front face ex_in - 0.052)
    bm_append_box(bm_store_gn, (ex_in - 0.024, +1.99, 0.085), (0.056, 1.04, 0.185), bevel=0.004)
    bm_append_box(bm_store_gn, (ex_in - 0.026, +1.99, 0.855), (0.060, 1.06, 0.115), bevel=0.004)
    for py_pil in (+1.49, +2.20, +2.49):
        bm_append_box(bm_store_gn, (ex_in - 0.024, py_pil, 0.46), (0.056, 0.056, 0.88), bevel=0.004)

    # Glowing Vivid Pink-Magenta Storefront Display Window (`by in [+1.52, +2.17]`, ACES-safe `emission=1.55`!)
    # Glass front at ex_in - 0.016, neon tube front at ex_in - 0.032, mullions front at ex_in - 0.040
    bm_append_box(bm_glow_pnk, (ex_in - 0.005, +1.845, 0.485), (0.022, 0.65, 0.59))
    bm_append_box(bm_glow_tub, (ex_in - 0.024, +1.845, 0.640), (0.018, 0.50, 0.044), bevel=0.004)
    bm_append_box(bm_glow_tub, (ex_in - 0.024, +1.845, 0.555), (0.016, 0.34, 0.026), bevel=0.003)
    bm_append_box(bm_frame,    (ex_in - 0.032, +1.845, 0.450), (0.016, 0.66, 0.020))
    bm_append_box(bm_frame,    (ex_in - 0.032, +1.845, 0.485), (0.016, 0.020, 0.60))

    # Glazed Bodega Entry Door (`by = +2.345`) with glowing warm-pink interior light
    bm_append_box(bm_door_wd,  (ex_in - 0.010, +2.345, 0.39), (0.024, 0.24, 0.78))
    bm_append_box(bm_glow_pnk, (ex_in - 0.024, +2.345, 0.55), (0.018, 0.16, 0.34))
    bm_append_box(bm_brass,    (ex_in - 0.036, +2.260, 0.37), (0.016, 0.016, 0.060))

    # North-East corner painted dark-green tenement doorway (`by = +2.74`)
    bm_append_box(bm_store_gn, (ex_in - 0.024, +2.74, 0.82), (0.060, 0.38, 0.085), bevel=0.005)
    bm_append_box(bm_door_wd,  (ex_in - 0.010, +2.74, 0.39), (0.024, 0.28, 0.78))
    bm_append_box(bm_glass_dk, (ex_in - 0.022, +2.74, 0.60), (0.016, 0.16, 0.22))

    # SIGNATURE 11-STRIPE CRIMSON-AND-CREAM FABRIC AWNING (`by in [+1.47, +2.51]`, `bx in [+4.055, +4.26]`)!
    awn_y0 = 1.47
    awn_y1 = 2.51
    n_stripes = 11
    stripe_w = (awn_y1 - awn_y0) / n_stripes
    x_back = ex_in
    x_front = 4.055
    z_back_top = 0.975
    z_front_top = 0.785
    z_val_bot = 0.718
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

    # --- Ground-Level Corrugated Metal Shop Shutter right beside Bodega (`by in [+1.03, +1.43]`) ---
    # Strictly North of the East Elevated Dock (`by >= +1.00`) so the entire shutter shows cleanly!
    sh_y = +1.23
    bm_append_box(bm_iron_blk, (ex_in - 0.024, sh_y, 0.78), (0.056, 0.42, 0.094), bevel=0.004)
    bm_append_box(bm_iron_dk,  (ex_in - 0.008, sh_y, 0.36), (0.020, 0.36, 0.74))
    for iz in range(8):
        bm_append_box(bm_iron_blk, (ex_in - 0.024, sh_y, 0.06 + iz * 0.088), (0.016, 0.34, 0.022))
    # Tiny glowing pink bodega side-sign cleanly +16mm proud of shutter box!
    bm_append_box(bm_glow_pnk, (ex_in - 0.054, sh_y, 0.78), (0.014, 0.24, 0.040))

    # 2nd-story upper windows right above Bodega awning & shutter (warm lit + evening dark!)
    add_window(ex_in, -1.0, +2.32, 1.04, 0.40, 0.32, lit_amber=True)
    add_window(ex_in, -1.0, +1.76, 1.04, 0.40, 0.32, lit_amber=True)
    add_window(ex_in, -1.0, +1.22, 1.04, 0.36, 0.32, lit_amber=False)

    # --- Middle-East Elevated Brick Dock Wall (`by in [-1.00, +0.98]`, deck at z_plat = 0.442) ---
    # Paneled dark wood tenement door opening directly onto East elevated brick stoop + upper windows + brass sconce!
    bm_append_box(bm_conc,    (ex_in - 0.022, +0.26, z_plat + 0.65), (0.056, 0.56, 0.060), bevel=0.006)
    bm_append_box(bm_frame,   (ex_in - 0.018, +0.26, z_plat + 0.31), (0.044, 0.46, 0.62))
    bm_append_box(bm_door_wd, (ex_in - 0.010, +0.26, z_plat + 0.31), (0.024, 0.38, 0.56))
    bm_append_box(bm_frame,   (ex_in - 0.024, +0.26, z_plat + 0.44), (0.018, 0.25, 0.18))
    bm_append_box(bm_frame,   (ex_in - 0.024, +0.26, z_plat + 0.18), (0.018, 0.25, 0.18))
    bm_append_box(bm_brass,   (ex_in - 0.036, +0.40, z_plat + 0.29), (0.016, 0.016, 0.048))
    add_window(ex_in, -1.0, -0.44, z_plat + 0.16, 0.44, 0.46, lit_amber=False)
    add_wall_sconce(ex_in, -1.0, -0.82, z_plat + 0.50)

    # --- South-East Bay (`by in [-3.02, -1.02]`): 2 Classic Recessed Tenement Windows ---
    add_window(ex_in, -1.0, -1.52, 0.36, 0.48, 0.50, lit_amber=False)
    add_window(ex_in, -1.0, -2.38, 0.36, 0.48, 0.50, lit_amber=True)

    # Exterior East-facing back windows + 2 wrought-iron fire-escape balconies (360-deg museum finish!)
    for wy, zb, ww, wh, is_lit in (
        (+2.14, 0.50, 0.50, 0.58, True),
        (+1.32, 0.50, 0.46, 0.58, False),
        (+0.22, 0.48, 0.48, 0.50, True),
        (-0.64, 0.48, 0.48, 0.50, False),
        (-2.06, 0.36, 0.50, 0.50, True),
    ):
        add_window(ex_out, +1.0, wy, zb, ww, wh, lit_amber=is_lit)
    add_fire_escape_balcony(ex_out, +1.0, -2.06, 0.30, 0.86, depth_x=0.30)
    add_fire_escape_balcony(ex_out, +1.0, +2.14, 0.44, 0.86, depth_x=0.30)

    # 1 Tall Vintage Black Cast-Iron NYC Streetlamp on North-East sidewalk just North of Bodega awning!
    add_streetlamp(+4.12, +2.60)

    objs = [
        bm_to_obj(bm_brick, "Backdrop_BrickWalls", mats["brick_wall"], box_uv_scale=1.50, ground_z=0.0, ao_range=0.42, ao_dark=0.35, top_lift=0.05),
        bm_to_obj(bm_conc, "Backdrop_StoneCopingSills", mats["concrete"], box_uv_scale=4.20, ground_z=0.0, ao_range=0.22, ao_dark=0.26, top_lift=0.12),
        bm_to_obj(bm_frame, "Backdrop_WindowFrames", mats["window_frame_ao"], vcol_ao_hex="#261f1c", ground_z=0.0, ao_range=0.24, ao_dark=0.30, top_lift=0.08),
        bm_to_obj(bm_glass_dk, "Backdrop_DarkWindows", mats["window_dark"]),
        bm_to_obj(bm_glow_win, "Backdrop_WarmWindows", mats["glow_window"]),
        bm_to_obj(bm_glow_lan, "Backdrop_LampLanterns", mats["glow_lantern"]),
        bm_to_obj(bm_glow_pnk, "Backdrop_BodegaPinkWindow", mats["glow_pink"]),
        bm_to_obj(bm_glow_tub, "Backdrop_BodegaNeonTube", mats["glow_pink_tube"]),
        bm_to_obj(bm_iron_blk, "Backdrop_IronLampsBalconies", mats["iron_black_ao"], vcol_ao_hex="#222831", ground_z=z0, ao_range=0.32, ao_dark=0.30, top_lift=0.16),
        bm_to_obj(bm_iron_dk, "Backdrop_IronAccents", mats["iron_dark_ao"], vcol_ao_hex="#3a424e", ground_z=z0, ao_range=0.30, ao_dark=0.30, top_lift=0.14),
        bm_to_obj(bm_awn_red, "Backdrop_AwningRed", mats["awning_red_ao"], vcol_ao_hex="#b52224", ground_z=0.68, ao_range=0.18, ao_dark=0.30, top_lift=0.10),
        bm_to_obj(bm_awn_crm, "Backdrop_AwningCream", mats["awning_cream_ao"], vcol_ao_hex="#ebe0cd", ground_z=0.68, ao_range=0.18, ao_dark=0.26, top_lift=0.09),
        bm_to_obj(bm_store_gn, "Backdrop_StorefrontTrim", mats["store_green_ao"], vcol_ao_hex="#1c382c", ground_z=z0, ao_range=0.28, ao_dark=0.32, top_lift=0.10),
        bm_to_obj(bm_door_wd, "Backdrop_TenementDoors", mats["door_wood_ao"], vcol_ao_hex="#5c3926", ground_z=z0, ao_range=0.26, ao_dark=0.32, top_lift=0.09),
        bm_to_obj(bm_brass, "Backdrop_BrassHardware", mats["brass_aged_ao"], vcol_ao_hex="#b08438", ground_z=z0 + 0.30, ao_range=0.18, ao_dark=0.28, top_lift=0.14),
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
        mobile_max_verts=28000,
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
