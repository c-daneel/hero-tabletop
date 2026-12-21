"""
HERO-TABLETOP — Full-3D Sculpted & Full-PBR-Textured Diorama Board:
                Madripoor Neon Sky-Market (12x8)

Museum-grade cyberpunk rain-slick rooftop & neon street-canyon tabletop diorama
aligned 100.000% to the 12x8 tactical square grid (TILE_SIZE = 1.0, ELEV_H = 0.45)
with packed high-resolution PBR Albedo + Normal + Roughness + Emissive textures:
  - Carved rain-slick indigo-slate concrete rooftop slabs (`madripoor_board_*`)
    with glossy rainwater puddles, magenta/cyan billboard & warm golden kiosk
    reflections, and steel-grated bridge walkways (`mobile_mat_type=5`).
  - Deep Recessed Neon Street Canyon (12 tiles, asphalt at z = -0.32, strictly
    upward-facing normals, `madripoor_canyon_*`, `mobile_mat_type=6`) lined with
    glowing miniature storefront windows, shop awnings, towering projecting
    hot-pink/cyan/orange neon alley sign blades, street vending machines,
    noir gooseneck streetlamps, subtle crosswalk bars & 2 sleek parked noir
    cyber-sedans with glowing headlights & taillight bars!
  - Skyscraper canyon walls, elevated penthouses, rooftop parapets, HVAC bases,
    and concrete Jersey barriers textured with `madripoor_wall_*` via seamless
    triplanar box UVs (`apply_box_uv(..., 1.5)`, `mobile_mat_type=7`).
  - Twin Rooftop Crossings (elev=0, walkable flat z=-0.008, clear r < 0.42):
      * South Heavy Riveted Steel Overpass Skybridge [(5,5),(6,5)] with Warren
        girder truss underside, canyon wall knee-braces & slim X-braced rails.
      * North Sky-Tram Gantry Crossing [(5,2),(6,2)] with truss deck, slim
        railings, and adjacent twin A-frame cableway gantry towers spanning
        canyon tiles (5,3)-(6,3) supporting catenary cables & an iconic
        suspended glowing-amber Sky-Tram Gondola hovering cleanly overhead!
  - Elevated Penthouse Rooftop Decks (8 tiles, elev=1, flat walkable z=0.442):
      * West Penthouse [(0,2),(1,2),(0,3),(1,3)] w/ bulkhead service doors,
        conduit pipes, neon cornice & East steel rooftop stairs.
      * East Penthouse [(10,4),(11,4),(10,5),(11,5)] w/ bulkhead service doors,
        conduit pipes, neon cornice & West steel rooftop stairs.
  - 6 Heroic Blocking Landmarks (cleanly inside each tile footprint):
      * 2 Tall Holographic Neon Billboard Towers at (2,1) & (9,6) (z <= 1.65)
        with exposed open steel truss crowns & asymmetrical staggered kanji!
      * 2 Warm-Lantern Asian Night-Market Noodle Kiosks at (3,3) & (8,4)
        with curved upturned tiled eaves, warm interiors, barstools & lanterns!
      * 2 Heavy Industrial Rooftop HVAC Fan Units w/ curved weathered-bronze
        exhaust ducts & delicate curling translucent steam wisps at (1,6) & (10,1)!
  - 10 Hindering Cover Tiles (z <= 0.34, rim-clustered, clear centers):
      [(3,1),(4,2),(4,5),(3,6),(7,2),(7,5),(8,1),(8,6),(2,5),(9,2)]
  - Sleek Noir-Skyscraper Split Perimeter Frame (open at North & South canyon
    ends!) rimmed with alternating glowing hot-magenta & electric-cyan neon strips.

Outputs:
  - D:\\heroclix\\public\\models\\diorama_madripoor.glb
  - D:\\heroclix\\blender\\mobile_meshes\\diorama_madripoor.json  (<= 30,000 verts)
  - D:\\heroclix\\qa-artifacts\\diorama_audit\\madripoor_audit.png
"""

import json
import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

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
# Exact 12x8 Tactical Grid Contract
# ---------------------------------------------------------------------------

W = 12
H = 8
CANYON_Z = -0.320
RIM_W = 0.360

TEX_DIR = os.path.join(SCRIPT_DIR, "diorama_tex")

CANYON_TILES = {
    (5, 0), (6, 0), (5, 1), (6, 1),
    (5, 3), (6, 3), (5, 4), (6, 4),
    (5, 6), (6, 6), (5, 7), (6, 7),
}

NORTH_BRIDGE_TILES = {(5, 2), (6, 2)}
SOUTH_BRIDGE_TILES = {(5, 5), (6, 5)}
BRIDGE_TILES = NORTH_BRIDGE_TILES | SOUTH_BRIDGE_TILES

WEST_PENTHOUSE = {(0, 2), (1, 2), (0, 3), (1, 3)}
EAST_PENTHOUSE = {(10, 4), (11, 4), (10, 5), (11, 5)}
PENTHOUSE_TILES = WEST_PENTHOUSE | EAST_PENTHOUSE

BILLBOARD_TILES = [(2, 1), (9, 6)]
KIOSK_TILES = [(3, 3), (8, 4)]
HVAC_TILES = [(1, 6), (10, 1)]
BLOCKING_TILES = set(BILLBOARD_TILES + KIOSK_TILES + HVAC_TILES)

HINDERING_TILES = [
    (3, 1), (4, 2), (4, 5), (3, 6), (7, 2),
    (7, 5), (8, 1), (8, 6), (2, 5), (9, 2),
]

AUDIT_MARKERS = [
    (2, 7, 0, "#3b82f6"),   # West-South open rooftop
    (5, 5, 0, "#22c55e"),   # South Heavy Overpass Skybridge
    (0, 2, 1, "#f59e0b"),   # West Penthouse elevated deck
    (10, 4, 1, "#ef4444"),  # East Penthouse elevated deck
]

assert len(CANYON_TILES) == 12
assert len(BRIDGE_TILES) == 4
assert len(PENTHOUSE_TILES) == 8
assert len(BLOCKING_TILES) == 6
assert len(set(HINDERING_TILES)) == 10
assert not (CANYON_TILES & BRIDGE_TILES)
assert not (CANYON_TILES & PENTHOUSE_TILES)
assert not (CANYON_TILES & BLOCKING_TILES)
assert not (CANYON_TILES & set(HINDERING_TILES))
assert not (BRIDGE_TILES & PENTHOUSE_TILES)
assert not (BRIDGE_TILES & BLOCKING_TILES)
assert not (BRIDGE_TILES & set(HINDERING_TILES))
assert not (PENTHOUSE_TILES & BLOCKING_TILES)
assert not (PENTHOUSE_TILES & set(HINDERING_TILES))
assert not (BLOCKING_TILES & set(HINDERING_TILES))


# ---------------------------------------------------------------------------
# Lean Reusable BMesh Architectural Primitives
# ---------------------------------------------------------------------------

def bm_append_box(bm, center, size, rot_mat3=None, bevel=0.0):
    """Append an oriented box (optional 1-seg chamfer) directly into bm."""
    tmp = bmesh.new()
    bmesh.ops.create_cube(tmp, size=1.0)
    bmesh.ops.scale(tmp, vec=Vector(size), verts=tmp.verts)
    if bevel > 0.0:
        bmesh.ops.bevel(
            tmp, geom=list(tmp.edges), offset=bevel, segments=1,
            affect="EDGES", clamp_overlap=True,
        )
    rm = rot_mat3.to_4x4() if rot_mat3 is not None else Matrix.Identity(4)
    xf = Matrix.Translation(Vector(center)) @ rm
    bmesh.ops.transform(tmp, matrix=xf, verts=tmp.verts)
    bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces)
    vmap = [bm.verts.new(v.co) for v in tmp.verts]
    for f in tmp.faces:
        bm.faces.new([vmap[v.index] for v in f.verts])
    tmp.free()


def bm_append_trap_box(bm, center, size, top_scale_x=1.0, top_scale_y=1.0, rot_mat3=None):
    """Append an 8-vert tapered trapezoid prism (jersey barriers, awnings, roofs)."""
    hx, hy, hz = size[0] * 0.5, size[1] * 0.5, size[2] * 0.5
    local = [
        Vector((-hx, -hy, -hz)), Vector((hx, -hy, -hz)),
        Vector((hx, hy, -hz)), Vector((-hx, hy, -hz)),
        Vector((-hx * top_scale_x, -hy * top_scale_y, hz)),
        Vector((hx * top_scale_x, -hy * top_scale_y, hz)),
        Vector((hx * top_scale_x, hy * top_scale_y, hz)),
        Vector((-hx * top_scale_x, hy * top_scale_y, hz)),
    ]
    c = Vector(center)
    vs = [bm.verts.new((rot_mat3 @ p if rot_mat3 is not None else p) + c) for p in local]
    bm.faces.new((vs[3], vs[2], vs[1], vs[0]))
    bm.faces.new((vs[4], vs[5], vs[6], vs[7]))
    bm.faces.new((vs[0], vs[1], vs[5], vs[4]))
    bm.faces.new((vs[1], vs[2], vs[6], vs[5]))
    bm.faces.new((vs[2], vs[3], vs[7], vs[6]))
    bm.faces.new((vs[3], vs[0], vs[4], vs[7]))


def bm_append_cyl(bm, center, r1, r2, depth, rot_mat3=None, segs=10):
    """Append a crisp faceted cylinder or frustum into bm."""
    tmp = bmesh.new()
    bmesh.ops.create_cone(
        tmp, cap_ends=True, cap_tris=False, segments=segs,
        radius1=r1, radius2=r2, depth=depth,
    )
    rm = rot_mat3.to_4x4() if rot_mat3 is not None else Matrix.Identity(4)
    bmesh.ops.transform(tmp, matrix=Matrix.Translation(Vector(center)) @ rm, verts=tmp.verts)
    bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces)
    vmap = [bm.verts.new(v.co) for v in tmp.verts]
    for f in tmp.faces:
        bm.faces.new([vmap[v.index] for v in f.verts])
    tmp.free()


def bm_append_sphere(bm, center, radii, rot_mat3=None, segs=10, rings=7):
    """Append a scaled UV ellipsoid (paper lanterns, lamp bulbs)."""
    tmp = bmesh.new()
    bmesh.ops.create_uvsphere(tmp, u_segments=segs, v_segments=rings, radius=1.0)
    sc = Matrix.Diagonal((radii[0], radii[1], radii[2], 1.0))
    rm = rot_mat3.to_4x4() if rot_mat3 is not None else Matrix.Identity(4)
    bmesh.ops.transform(tmp, matrix=Matrix.Translation(Vector(center)) @ rm @ sc, verts=tmp.verts)
    bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces)
    vmap = [bm.verts.new(v.co) for v in tmp.verts]
    for f in tmp.faces:
        bm.faces.new([vmap[v.index] for v in f.verts])
    tmp.free()


def bm_append_tube(bm, points, radii, segs=6, cap_ends=True):
    """Parallel-transport low-poly swept tube (HVAC elbow ducts, catenary cables, pipes)."""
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
            ring.append(bm.verts.new(p + (n_vec * math.cos(a) + b_vec * math.sin(a)) * r))
        rings.append(ring)
    for i in range(len(rings) - 1):
        ra, rb = rings[i], rings[i + 1]
        for k in range(segs):
            nk = (k + 1) % segs
            bm.faces.new((ra[k], ra[nk], rb[nk], rb[k]))
    if cap_ends:
        bm.faces.new(list(reversed(rings[0])))
        bm.faces.new(rings[-1])


def bm_append_steam_cloud_puff(bm, center, rx, ry, rz, yaw_deg=0.0, seed=1, segs=12):
    """Build a soft, organically undulating flattened translucent vapor cloud layer (no harsh flat blades!)."""
    rng = random.Random(seed)
    rm = rot_deg(yaw=yaw_deg)
    c = Vector(center)
    v_top = bm.verts.new(c + Vector((0.0, 0.0, rz)))
    v_bot = bm.verts.new(c + Vector((0.0, 0.0, -rz * 0.65)))
    ring = []
    for i in range(segs):
        a = 2.0 * math.pi * i / segs
        wob = 0.78 + 0.34 * (0.5 + 0.5 * math.sin(a * 3.0 + seed)) + rng.uniform(-0.08, 0.08)
        lx = math.cos(a) * rx * wob
        ly = math.sin(a) * ry * wob
        lz = math.sin(a * 2.0 + seed) * rz * 0.28
        ring.append(bm.verts.new(c + rm @ Vector((lx, ly, lz))))
    for i in range(segs):
        ni = (i + 1) % segs
        bm.faces.new((v_top, ring[i], ring[ni]))
        bm.faces.new((v_bot, ring[ni], ring[i]))


def bm_append_quad(bm, p0, p1, p2, p3):
    vs = [bm.verts.new(Vector(p)) for p in (p0, p1, p2, p3)]
    return bm.faces.new(vs)


def bm_to_obj(bm, name, mat, smooth=False, box_uv_scale=None, recalc=True):
    if len(bm.faces) == 0:
        bm.free()
        return None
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


# ---------------------------------------------------------------------------
# PBR Material Suite (Ready-Made Textures + Crisp Cyberpunk Noir Accents)
# ---------------------------------------------------------------------------

def build_materials():
    p = lambda fn: os.path.join(TEX_DIR, fn)
    mats = {}

    # 1. Board rooftop PBR (Slot 0 of build_carved_board_surface)
    mats["board"] = make_textured_pbr_mat(
        "Madripoor_BoardPBR",
        albedo_path=p("madripoor_board_albedo.jpg"),
        normal_path=p("madripoor_board_normal.png"),
        rough_path=p("madripoor_board_rough.jpg"),
        emissive_path=p("madripoor_board_emissive.jpg"),
        metallic=0.08,
        roughness=0.64,
        normal_strength=1.0,
        emission_strength=1.1,
        mobile_mat_type=5,
        mobile_hex="#353a50",
    )

    # 2. Deep rain-slick neon downtown Street Canyon asphalt PBR (z = -0.32)
    mats["canyon"] = make_textured_pbr_mat(
        "Madripoor_CanyonPBR",
        albedo_path=p("madripoor_canyon_albedo.jpg"),
        emissive_path=p("madripoor_canyon_emissive.jpg"),
        metallic=0.05,
        roughness=0.22,
        emission_strength=1.25,
        mobile_mat_type=6,
        mobile_hex="#1c1f33",
    )

    # 3. Wet noir concrete & skyscraper wall paneling PBR (Slot 1 + box UV scale 1.5)
    mats["wall"] = make_textured_pbr_mat(
        "Madripoor_WallPBR",
        albedo_path=p("madripoor_wall_albedo.jpg"),
        normal_path=p("madripoor_wall_normal.png"),
        rough_path=p("madripoor_wall_rough.jpg"),
        metallic=0.08,
        roughness=0.68,
        normal_strength=1.0,
        emission_strength=0.0,
        mobile_mat_type=7,
        mobile_hex="#33384c",
    )

    # Matte architectural concrete, timber, tile, rubber (NO shiny plastic!)
    mats["concrete_dark"] = make_diorama_mat("Madripoor_ConcreteDark", "#1d202d", roughness=0.86, metallic=0.0, mobile_mat_type=0)
    mats["concrete_mid"] = make_diorama_mat("Madripoor_ConcreteMid", "#646c80", roughness=0.82, metallic=0.0, mobile_mat_type=0)
    mats["concrete_light"] = make_diorama_mat("Madripoor_ConcreteLight", "#7b8499", roughness=0.84, metallic=0.0, mobile_mat_type=0)
    mats["billboard_back"] = make_diorama_mat("Madripoor_BillboardBack", "#141722", roughness=0.76, metallic=0.04, mobile_mat_type=0)
    mats["wood_warm"] = make_diorama_mat("Madripoor_WoodWarm", "#8c5935", roughness=0.80, metallic=0.0, mobile_mat_type=0)
    mats["wood_dark"] = make_diorama_mat("Madripoor_WoodDark", "#472c1c", roughness=0.84, metallic=0.0, mobile_mat_type=0)
    mats["roof_tile"] = make_diorama_mat("Madripoor_RoofTile", "#4d5369", roughness=0.78, metallic=0.0, mobile_mat_type=0)
    mats["stool_red"] = make_diorama_mat("Madripoor_StoolRed", "#c23542", roughness=0.76, metallic=0.0, mobile_mat_type=0)
    mats["noren_cloth"] = make_diorama_mat("Madripoor_NorenCloth", "#8a2936", roughness=0.88, metallic=0.0, mobile_mat_type=0)
    mats["rubber"] = make_diorama_mat("Madripoor_Rubber", "#1a1d24", roughness=0.88, metallic=0.0, mobile_mat_type=0)
    mats["crate_steel"] = make_diorama_mat("Madripoor_CrateSteel", "#687590", roughness=0.74, metallic=0.05, mobile_mat_type=0)
    mats["crosswalk_paint"] = make_diorama_mat("Madripoor_Crosswalk", "#656e82", roughness=0.84, metallic=0.0, mobile_mat_type=0)

    # Crisp metallic industrial steel, aluminum, weathered bronze HVAC ducts & cyber-sedans
    mats["dark_steel"] = make_diorama_mat("Madripoor_DarkSteel", "#272d3c", roughness=0.40, metallic=0.70, mobile_mat_type=1)
    mats["mid_steel"] = make_diorama_mat("Madripoor_MidSteel", "#616e86", roughness=0.36, metallic=0.68, mobile_mat_type=1)
    mats["light_steel"] = make_diorama_mat("Madripoor_LightSteel", "#9aa6bc", roughness=0.30, metallic=0.78, mobile_mat_type=1)
    mats["bronze_duct"] = make_diorama_mat("Madripoor_BronzeDuct", "#9c6d4a", roughness=0.36, metallic=0.74, mobile_mat_type=1)
    mats["car_crimson"] = make_diorama_mat("Madripoor_CarCrimson", "#822440", roughness=0.30, metallic=0.68, mobile_mat_type=1)
    mats["car_silver"] = make_diorama_mat("Madripoor_CarSilver", "#6e7f9a", roughness=0.30, metallic=0.72, mobile_mat_type=1)

    # Vivid Cyberpunk Emissives (mobile_mat_type=3)
    mats["neon_magenta"] = make_diorama_mat("Madripoor_NeonMagenta", "#ec4899", roughness=0.20, emission_hex="#ff3ea5", emission_strength=4.2, mobile_mat_type=3)
    mats["neon_cyan"] = make_diorama_mat("Madripoor_NeonCyan", "#22d3ee", roughness=0.20, emission_hex="#22e8ff", emission_strength=4.2, mobile_mat_type=3)
    mats["neon_amber"] = make_diorama_mat("Madripoor_NeonAmber", "#f59e0b", roughness=0.22, emission_hex="#ffb524", emission_strength=3.8, mobile_mat_type=3)
    mats["neon_lantern"] = make_diorama_mat("Madripoor_NeonLantern", "#fb7132", roughness=0.24, emission_hex="#ff6b26", emission_strength=4.4, mobile_mat_type=3)
    mats["neon_red"] = make_diorama_mat("Madripoor_NeonRed", "#ef4444", roughness=0.22, emission_hex="#ff2c3b", emission_strength=4.0, mobile_mat_type=3)
    mats["neon_white"] = make_diorama_mat("Madripoor_NeonWhite", "#e0f2fe", roughness=0.18, emission_hex="#eef8ff", emission_strength=4.6, mobile_mat_type=3)

    # Translucent Holographic Panels & Ethereal Rising Steam Wisps (mobile_mat_type=4)
    mats["steam_wisp"] = make_diorama_mat(
        "Madripoor_SteamWisp",
        "#e0f0ff",
        roughness=0.90,
        metallic=0.0,
        emission_hex="#c6e2ff",
        emission_strength=0.40,
        alpha=0.16,
        mobile_mat_type=4,
    )
    mats["steam_wisp"].use_backface_culling = False

    mats["holo_magenta"] = make_diorama_mat(
        "Madripoor_HoloMagenta",
        "#ec4899",
        roughness=0.20,
        metallic=0.0,
        emission_hex="#ff3ea5",
        emission_strength=0.95,
        alpha=0.45,
        mobile_mat_type=4,
    )
    mats["holo_magenta"].use_backface_culling = False

    mats["holo_cyan"] = make_diorama_mat(
        "Madripoor_HoloCyan",
        "#22d3ee",
        roughness=0.20,
        metallic=0.0,
        emission_hex="#22e8ff",
        emission_strength=0.95,
        alpha=0.45,
        mobile_mat_type=4,
    )
    mats["holo_cyan"].use_backface_culling = False

    return mats


# ---------------------------------------------------------------------------
# 1. Carved Rain-Slick Rooftop Surface + Elevated Penthouse Decks (12x8)
# ---------------------------------------------------------------------------

def build_rooftop_surface(mats):
    rng = random.Random(7077)
    tile_specs = {}

    for gy in range(H):
        for gx in range(W):
            if (gx, gy) in CANYON_TILES:
                continue  # Omit recessed deep street canyon tiles!

            is_pent = (gx, gy) in PENTHOUSE_TILES
            is_bridge = (gx, gy) in BRIDGE_TILES
            is_canyon_edge = (gx in (4, 7))

            jitter = rng.uniform(-0.018, 0.018)
            checker = 0.014 if ((gx + gy) % 2 == 0) else -0.014

            if is_pent:
                top_srgb = hex_vary("#454c66", delta=jitter + checker * 0.6)
                side_srgb = hex_vary("#31364a", delta=jitter * 0.5)
                zt = elev_z(1)
                zb = -0.025
                bxy, bz, sh = 0.024, 0.018, 0.008
            elif is_bridge:
                top_srgb = hex_vary("#505c74", delta=jitter * 0.7)
                side_srgb = hex_vary("#2c3242", delta=jitter * 0.4)
                zt = elev_z(0)
                zb = -0.058  # High clearance underneath so the neon street canyon shines cleanly through!
                bxy, bz, sh = 0.024, 0.016, 0.008
            else:
                base = "#353a50"
                if (gx, gy) in ((2, 1), (2, 2), (3, 1), (9, 6), (8, 6), (9, 5)):
                    base = "#423757"
                elif (gx, gy) in ((3, 3), (3, 4), (4, 3), (8, 4), (8, 3), (7, 4)):
                    base = "#483e49"
                top_srgb = hex_vary(base, delta=jitter + checker)
                side_srgb = hex_vary("#2a2f42", delta=jitter * 0.4)
                zt = elev_z(0)
                zb = SLAB_BOT_Z if is_canyon_edge else -0.060
                bxy, bz, sh = 0.028, 0.018, 0.008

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
    board_obj = build_carved_board_surface(
        "Floor_RooftopGrid",
        W,
        H,
        tile_specs,
        mat=mats["board"],
        slab_bot_z=SLAB_BOT_Z,
        wall_mat=mats["wall"],
        wall_uv_scale=1.5,
    )
    objs.append(board_obj)

    # Sealed dark concrete sub-roof mortar backing under West & East building blocks (never under canyon!)
    bm_m = bmesh.new()
    bm_append_box(bm_m, (-3.50, 0.0, -0.070), (4.98, H - 0.02, 0.050))
    bm_append_box(bm_m, ( 3.50, 0.0, -0.070), (4.98, H - 0.02, 0.050))
    objs.append(bm_to_obj(bm_m, "Floor_MortarBack", mats["concrete_dark"]))
    return objs


# ---------------------------------------------------------------------------
# 2. Deep Rain-Slick Neon Street Canyon Asphalt + Storefronts + Cyber-Sedans
# ---------------------------------------------------------------------------

def build_neon_street_canyon(mats):
    """
    Continuous deep wet-asphalt street floor at z = -0.32 spanning bx in [-1.015, +1.015],
    by in [-4.36, +4.36] with STRICTLY upward-facing normals (never calls recalc_face_normals!),
    mapped with `madripoor_canyon_albedo/emissive` via `apply_board_planar_uv(obj, 12, 8)`.
    Flanked by miniature glowing cyberpunk storefronts, towering vertical neon alley sign
    blades, glowing street vending machines, crosswalk stripes, gooseneck streetlamps &
    2 sleek parked noir cyber-sedans!
    """
    objs = []
    hh = H * 0.5
    y0 = -(hh + RIM_W)
    y1 = +(hh + RIM_W)
    x0, x1 = -1.015, +1.015

    # 2A. Open Street Asphalt Sheet (STRICT upward normals +Z, zero recalc_face_normals!)
    bm_road = bmesh.new()
    nx, ny = 8, 32
    grid = []
    for iy in range(ny + 1):
        py = y0 + (y1 - y0) * (iy / ny)
        row = []
        for ix in range(nx + 1):
            px = x0 + (x1 - x0) * (ix / nx)
            row.append(bm_road.verts.new(Vector((px, py, CANYON_Z))))
        grid.append(row)
    for iy in range(ny):
        for ix in range(nx):
            bm_road.faces.new((grid[iy][ix], grid[iy][ix + 1], grid[iy + 1][ix + 1], grid[iy + 1][ix]))
    bm_road.normal_update()
    for f in bm_road.faces:
        if f.normal.z < 0.0:
            f.normal_flip()
    bm_road.normal_update()
    assert all(f.normal.z > 0.99 for f in bm_road.faces), "Canyon asphalt face normal not pointing UP!"

    road_obj = bm_to_obj(bm_road, "Floor_CanyonAsphalt", mats["canyon"], smooth=False, recalc=False)
    apply_board_planar_uv(road_obj, W, H)
    objs.append(road_obj)

    # 2B. Canyon Sidewalks, Crosswalks, Storefronts, Tall Vertical Neon Blades, Vending & Streetlamps
    bm_walk = bmesh.new()
    bm_cross = bmesh.new()
    bm_dark = bmesh.new()
    bm_steel = bmesh.new()
    bm_mag = bmesh.new()
    bm_cya = bmesh.new()
    bm_amb = bmesh.new()
    bm_lan = bmesh.new()

    # Narrow raised rain-wet concrete sidewalks hugging both canyon skyscraper walls
    for sx in (-1.0, 1.0):
        bm_append_box(bm_walk, (sx * 0.915, 0.0, CANYON_Z + 0.015), (0.17, y1 - y0 - 0.02, 0.030))
        # Split canyon cornice lip strictly along open canyon stretches (z in [-0.051, -0.029], clear of 2nd-story windows!)
        for cy_lip, lip_len in [(-3.17, 2.30), (0.0, 1.96), (+3.17, 2.30)]:
            bm_append_box(bm_dark, (sx * 0.989, cy_lip, -0.040), (0.022, lip_len, 0.022))

    # Crisp raised pedestrian crosswalk bars near North & South canyon portals (14mm proud of asphalt!)
    for sy_cw in (-3.76, +3.76):
        for x_bar in (-0.64, -0.40, -0.17, +0.17, +0.40, +0.64):
            bm_append_box(bm_cross, (x_bar, sy_cw, CANYON_Z + 0.007), (0.10, 0.24, 0.014))

    # Miniature Storefront Facades along West (x=-1.0) & East (x=+1.0) canyon walls
    bay_ys = [-3.45, -2.55, -0.45, +0.45, +2.55, +3.45]
    for sx in (-1.0, 1.0):
        xw = sx * 0.995
        in_dir = -sx

        bm_append_box(bm_dark, (xw + in_dir * 0.018, 0.0, -0.155), (0.036, y1 - y0 - 0.06, 0.022))

        for bi, cy in enumerate(bay_ys):
            # Ground-floor glowing storefront shop window + dark mullions + sloped shop awning
            bm_append_box(bm_dark, (xw + in_dir * 0.008, cy, -0.232), (0.016, 0.56, 0.118))
            win_bm = bm_amb if ((bi + (0 if sx < 0 else 1)) % 3 != 2) else bm_cya
            bm_append_box(win_bm, (xw + in_dir * 0.024, cy, -0.232), (0.016, 0.50, 0.092))
            for my in (-0.16, 0.0, 0.16):
                bm_append_box(bm_dark, (xw + in_dir * 0.039, cy + my, -0.232), (0.014, 0.016, 0.098))

            # Miniature sloped corrugated shopfront awning overhanging sidewalk
            bm_append_box(
                bm_steel,
                (xw + in_dir * 0.058, cy, -0.168),
                (0.100, 0.58, 0.016),
                rot_deg(roll=22.0 * sx),
            )
            # Glowing underside shop-sign strip
            strip_bm = bm_mag if (sx < 0) else bm_cya
            bm_append_box(strip_bm, (xw + in_dir * 0.092, cy, -0.183), (0.016, 0.46, 0.018))

            # Second-story noir apartment / office lit windows (-0.131 .. -0.061, cleanly below canyon lip -0.051!)
            for wy_off, lit_kind in [(-0.18, "amb"), (0.18, "cya" if sx > 0 else "mag")]:
                wy = cy + wy_off
                bm_append_box(bm_dark, (xw + in_dir * 0.008, wy, -0.096), (0.016, 0.23, 0.070))
                if (bi + (1 if wy_off > 0 else 0)) % 3 != 0:
                    tbm = bm_amb if lit_kind == "amb" else (bm_cya if lit_kind == "cya" else bm_mag)
                    bm_append_box(tbm, (xw + in_dir * 0.024, wy, -0.096), (0.016, 0.18, 0.052))

        # Tiny glowing cyberpunk street vending machines tucked along sidewalks
        for vy, vk in [(-2.12, "cya"), (+2.12, "mag")]:
            bm_append_box(bm_dark, (xw + in_dir * 0.068, vy, CANYON_Z + 0.078), (0.084, 0.12, 0.115))
            vbm = bm_cya if (vk == "cya") ^ (sx > 0) else bm_mag
            bm_append_box(vbm, (xw + in_dir * 0.118, vy, CANYON_Z + 0.088), (0.016, 0.092, 0.066))

        # Bold Projecting Vertical Cyberpunk Neon Alley Sign Blades!
        # Several dramatic tall blades rise cleanly beside the canyon lip (strictly inside canyon |x|<0.98!)
        blade_defs = [
            # (by, col_k, z_bot, z_top, proj_w)
            (-3.02, "lan" if sx < 0 else "cya", -0.25, +0.02, 0.145),
            (-2.18, "mag" if sx < 0 else "lan", -0.24, -0.04, 0.135),
            (-0.42, "mag" if sx < 0 else "cya", -0.24, +0.16, 0.145),  # Iconic tall mid-canyon blade like concept_07!
            (+0.02, "cya" if sx < 0 else "lan", -0.23, -0.05, 0.125),
            (+2.18, "mag" if sx < 0 else "cya", -0.24, -0.04, 0.135),
            (+3.04, "cya" if sx < 0 else "mag", -0.25, +0.06, 0.145),
        ]
        for by_s, col_k, zb_s, zt_s, pw_s in blade_defs:
            bx_s = xw + in_dir * (pw_s * 0.5 + 0.055)
            h_s = zt_s - zb_s
            zc_s = 0.5 * (zb_s + zt_s)
            for bz_b in (zb_s + 0.045, min(-0.04, zt_s - 0.045)):
                bm_append_box(bm_dark, (xw + in_dir * 0.0275, by_s, bz_b), (0.055, 0.014, 0.016))
            bm_append_box(bm_dark, (bx_s, by_s, zc_s), (pw_s, 0.020, h_s))
            tbm = bm_mag if col_k == "mag" else (bm_cya if col_k == "cya" else bm_lan)
            bm_append_box(tbm, (bx_s, by_s, zc_s), (pw_s - 0.028, 0.048, h_s - 0.028))

        # Tiny Noir Curved Gooseneck Streetlamps along sidewalk
        for ly in (-3.28, -0.82, +0.82, +3.28):
            lx = xw + in_dir * 0.135
            bm_append_cyl(bm_dark, (lx, ly, CANYON_Z + 0.118), 0.012, 0.009, 0.215, segs=6)
            bm_append_box(bm_dark, (lx + in_dir * 0.038, ly, CANYON_Z + 0.220), (0.078, 0.014, 0.014), rot_deg(roll=-14.0 * sx))
            bm_append_box(bm_amb,  (lx + in_dir * 0.070, ly, CANYON_Z + 0.209), (0.034, 0.022, 0.015))

    objs.append(bm_to_obj(bm_walk, "Canyon_Sidewalks", mats["concrete_mid"]))
    objs.append(bm_to_obj(bm_cross, "Canyon_Crosswalks", mats["crosswalk_paint"]))
    objs.append(bm_to_obj(bm_dark, "Canyon_FacadeFrames", mats["dark_steel"]))
    objs.append(bm_to_obj(bm_steel, "Canyon_ShopAwnings", mats["mid_steel"]))
    objs.append(bm_to_obj(bm_mag, "Canyon_NeonMagenta", mats["neon_magenta"]))
    objs.append(bm_to_obj(bm_cya, "Canyon_NeonCyan", mats["neon_cyan"]))
    objs.append(bm_to_obj(bm_amb, "Canyon_WindowsAmber", mats["neon_amber"]))
    objs.append(bm_to_obj(bm_lan, "Canyon_SignsOrange", mats["neon_lantern"]))

    # 2C. 2 Tiny Parked Noir Cyber-Sedans Down on the Rainy Street (z = -0.32)!
    bm_car1 = bmesh.new()
    bm_car2 = bmesh.new()
    bm_cglass = bmesh.new()
    bm_ctire = bmesh.new()
    bm_ctrim = bmesh.new()
    bm_chead = bmesh.new()
    bm_ctail = bmesh.new()

    sedan_specs = [
        # (bx, by, yaw_deg, body_bm) — local +Y is front nose!
        (+0.36, -2.85, 176.0, bm_car1),  # South alley foreground (crimson noir, facing South!)
        (-0.36, +2.75,   4.0, bm_car2),  # North alley (gunmetal cyber-sedan, facing North!)
    ]
    for sx_c, sy_c, yaw_c, body_bm in sedan_specs:
        rm = rot_deg(yaw=yaw_c)
        z0 = CANYON_Z
        def xf(lx, ly, lz):
            return Vector((sx_c, sy_c, z0)) + rm @ Vector((lx, ly, lz))

        bm_append_box(body_bm, xf(0.0, 0.0, 0.056), (0.30, 0.68, 0.074), rm, bevel=0.011)
        bm_append_trap_box(body_bm, xf(0.0, -0.04, 0.114), (0.252, 0.35, 0.056), top_scale_x=0.82, top_scale_y=0.72, rot_mat3=rm)
        bm_append_trap_box(bm_cglass, xf(0.0, -0.04, 0.112), (0.284, 0.382, 0.038), top_scale_x=0.82, top_scale_y=0.72, rot_mat3=rm)
        bm_append_box(bm_ctrim, xf(0.0,  0.342, 0.042), (0.29, 0.024, 0.032), rm)
        bm_append_box(bm_ctrim, xf(0.0, -0.342, 0.042), (0.29, 0.024, 0.032), rm)
        bm_append_box(bm_ctrim, xf(0.0,  0.20,  0.100), (0.14, 0.13, 0.014), rm)
        for wx in (-0.14, 0.14):
            for wy in (-0.20, 0.20):
                bm_append_cyl(bm_ctire, xf(wx, wy, 0.034), 0.034, 0.034, 0.034, rm @ rot_deg(roll=90.0), segs=10)
        for hx in (-0.098, 0.098):
            bm_append_box(bm_chead, xf(hx, 0.346, 0.072), (0.068, 0.018, 0.024), rm)
        bm_append_box(bm_ctail, xf(0.0, -0.346, 0.072), (0.25, 0.018, 0.024), rm)

    objs.append(bm_to_obj(bm_car1, "Canyon_SedanCrimson", mats["car_crimson"]))
    objs.append(bm_to_obj(bm_car2, "Canyon_SedanSilver", mats["car_silver"]))
    objs.append(bm_to_obj(bm_cglass, "Canyon_SedanGlass", mats["billboard_back"]))
    objs.append(bm_to_obj(bm_ctire, "Canyon_SedanTires", mats["rubber"]))
    objs.append(bm_to_obj(bm_ctrim, "Canyon_SedanTrim", mats["light_steel"]))
    objs.append(bm_to_obj(bm_chead, "Canyon_SedanHeadlights", mats["neon_white"]))
    objs.append(bm_to_obj(bm_ctail, "Canyon_SedanTaillights", mats["neon_red"]))

    return [o for o in objs if o is not None]


# ---------------------------------------------------------------------------
# 3. Sleek Split Noir-Skyscraper Diorama Perimeter Frame + Neon Trim Strips
# ---------------------------------------------------------------------------

def build_noir_perimeter_frame(mats):
    """
    Sleek dark noir-skyscraper diorama plinth slab (`z = -0.38 .. +0.06`) split
    cleanly open at BOTH North & South street canyon ends (`bx in [-1.00, +1.00]`)
    so the recessed neon street alley is open end-to-end!
    Rimmed with alternating glowing hot-magenta & electric-cyan neon trim strips,
    corner metallic bolsters & 2 tiny rooftop satellite comms dishes on outer corners!
    """
    objs = []
    hw = W * 0.5  # 6.0
    hh = H * 0.5  # 4.0
    ox = hw + RIM_W  # 6.36
    oy = hh + RIM_W  # 4.36

    bm_wall = bmesh.new()
    bm_plinth = bmesh.new()
    bm_coping = bmesh.new()
    bm_dark = bmesh.new()
    bm_light = bmesh.new()
    bm_mag = bmesh.new()
    bm_cya = bmesh.new()

    # Continuous solid stepped dark museum under-tray plinth base (top at z = -0.370, 50mm below CANYON_Z = -0.320!)
    bm_append_box(bm_plinth, (0.0, 0.0, -0.383), (ox * 2.0 + 0.10, oy * 2.0 + 0.10, 0.026), bevel=0.006)

    # Closed watertight vertical roadbed end aprons sealing the 50mm canyon drop at y = ±oy with ZERO +Z face!
    for sy_end in (-1.0, 1.0):
        ye = sy_end * oy
        yi = sy_end * (oy - 0.052)
        zt_a = CANYON_Z
        zb_a = -0.372
        tmp_w = bmesh.new()
        v0 = tmp_w.verts.new(Vector((-1.015, ye, zb_a)))
        v1 = tmp_w.verts.new(Vector((+1.015, ye, zb_a)))
        v2 = tmp_w.verts.new(Vector((+1.015, ye, zt_a)))
        v3 = tmp_w.verts.new(Vector((-1.015, ye, zt_a)))
        v4 = tmp_w.verts.new(Vector((-1.015, yi, zb_a)))
        v5 = tmp_w.verts.new(Vector((+1.015, yi, zb_a)))
        tmp_w.faces.new((v0, v1, v2, v3))
        tmp_w.faces.new((v3, v2, v5, v4))
        tmp_w.faces.new((v0, v4, v5, v1))
        tmp_w.faces.new((v0, v3, v4))
        tmp_w.faces.new((v1, v5, v2))
        bmesh.ops.recalc_face_normals(tmp_w, faces=tmp_w.faces)
        vmap = [bm_plinth.verts.new(v.co) for v in tmp_w.verts]
        for f in tmp_w.faces:
            bm_plinth.faces.new([vmap[v.index] for v in f.verts])
        tmp_w.free()

    for sx in (-1.0, 1.0):
        # West/East outer skyscraper wall block strictly outside playable |bx|=6.00 (z in [-0.375, -0.002])
        bm_append_box(bm_wall, (sx * (hw + RIM_W * 0.5), 0.0, -0.1885), (RIM_W, oy * 2.0, 0.373), bevel=0.010)
        # Non-overlapping North/South wing slabs stopping cleanly at |x| = hw (zero corner overlap!)
        wing_w = hw - 1.005  # 4.995
        wing_cx = sx * (1.005 + wing_w * 0.5)
        wing_pw = (hw + RIM_W * 0.10) - 1.005  # 5.031 (meets E/W parapet curb inner edge at 6.036)
        wing_pcx = sx * (1.005 + wing_pw * 0.5)
        wing_cw = (hw + RIM_W * 0.07) - 1.005  # 5.0202 (meets E/W coping inner edge at 6.0252)
        wing_ccx = sx * (1.005 + wing_cw * 0.5)
        for sy in (-1.0, 1.0):
            bm_append_box(bm_wall, (wing_cx, sy * (hh + RIM_W * 0.5), -0.1885), (wing_w, RIM_W, 0.373), bevel=0.010)
            # Crisp raised rooftop parapet curb strictly on top (z in [-0.002, +0.062]) & non-overlapping corners
            bm_append_box(bm_wall, (wing_pcx, sy * (hh + RIM_W * 0.55), 0.030), (wing_pw, RIM_W * 0.90, 0.064), bevel=0.006)
            bm_append_box(bm_coping, (wing_ccx, sy * (hh + RIM_W * 0.55), 0.072), (wing_cw, RIM_W * 0.96, 0.020), bevel=0.004)
            # Metallic outer corner armor bolster + canyon-end return pilaster (top 14mm below curb top!)
            bm_append_box(bm_dark, (sx * (ox - 0.03), sy * (oy - 0.03), -0.1635), (0.12, 0.12, 0.423), bevel=0.008)
            bm_append_box(bm_dark, (sx * 1.028, sy * (oy - 0.035), -0.1635), (0.072, 0.090, 0.423), bevel=0.006)

        # West/East raised rooftop parapet curb + metallic coping cap (z in [-0.002, +0.062] & [0.062, 0.082])
        bm_append_box(bm_wall, (sx * (hw + RIM_W * 0.55), 0.0, 0.030), (RIM_W * 0.90, oy * 2.0, 0.064), bevel=0.006)
        bm_append_box(bm_coping, (sx * (hw + RIM_W * 0.55), 0.0, 0.072), (RIM_W * 0.96, oy * 2.0 + 0.02, 0.020), bevel=0.004)

        # Alternating glowing HOT-MAGENTA & ELECTRIC-CYAN perimeter neon trim strips (strictly >=16mm steps!)
        z_led = -0.026
        bm_append_box(bm_dark, (sx * (ox + 0.008), 0.0, z_led), (0.016, oy * 2.0 - 0.18, 0.050))
        ew_segs = [
            (-3.08, 2.02, "mag" if sx < 0 else "cya"),
            (-0.98, 1.88, "cya" if sx < 0 else "mag"),
            (+0.98, 1.88, "mag" if sx < 0 else "cya"),
            (+3.08, 2.02, "cya" if sx < 0 else "mag"),
        ]
        for cy_l, l_len, kind in ew_segs:
            tbm = bm_mag if kind == "mag" else bm_cya
            bm_append_box(tbm, (sx * (ox + 0.025), cy_l, z_led), (0.018, l_len, 0.030))

        ns_segs = [
            (2.05, 1.76, "cya"),
            (3.78, 1.56, "mag"),
            (5.42, 1.56, "cya"),
        ]
        wing_lw = (ox - 0.09) - 1.064  # stops cleanly between canyon pilaster & corner bolster
        wing_lcx = sx * (1.064 + wing_lw * 0.5)
        for sy in (-1.0, 1.0):
            bm_append_box(bm_dark, (wing_lcx, sy * (oy + 0.008), z_led), (wing_lw, 0.016, 0.050))
            for ax, l_len, kind in ns_segs:
                flip = (sx * sy < 0)
                use_mag = (kind == "mag") ^ flip
                tbm = bm_mag if use_mag else bm_cya
                bm_append_box(tbm, (sx * ax, sy * (oy + 0.025), z_led), (l_len, 0.018, 0.030))

        # Subtle neon roofline accent strip running cleanly 16mm proud inward from canyon cliff cornice!
        for by_seg, seg_len, is_m in [(-3.0, 1.88, sx < 0), (0.0, 1.88, sx > 0), (+3.0, 1.88, sx < 0)]:
            tbm = bm_mag if is_m else bm_cya
            bm_append_box(tbm, (sx * 0.970, by_seg, -0.040), (0.016, seg_len, 0.016))

    # 2 Sleek Rooftop Satellite Comms Dish Pods perched strictly on outer non-playable parapet corners!
    for sx, sy, yaw_d in [(-1.0, +1.0, -40.0), (+1.0, -1.0, 140.0)]:
        dx = sx * (hw + 0.20)  # |x| = 6.20 (strictly outside playable |x|=6.00!)
        dy = sy * (hh + 0.20)  # |y| = 4.20 (strictly outside playable |y|=4.00!)
        bm_append_box(bm_dark,  (dx, dy, 0.142), (0.20, 0.20, 0.12), bevel=0.010)
        bm_append_box(bm_cya,   (dx - sx * 0.108, dy, 0.160), (0.016, 0.055, 0.024))
        bm_append_cyl(bm_light, (dx, dy, 0.24), 0.020, 0.015, 0.13, segs=8)
        rm_d = rot_deg(pitch=38.0, yaw=yaw_d)
        bm_append_cyl(bm_light, (dx, dy, 0.34), 0.135, 0.032, 0.048, rm_d, segs=12)
        bm_append_cyl(bm_dark,  (dx, dy, 0.36), 0.012, 0.008, 0.085, rm_d, segs=6)

    objs.append(bm_to_obj(bm_wall, "Frame_SkyscraperSlabs", mats["wall"], box_uv_scale=1.5))
    objs.append(bm_to_obj(bm_plinth, "Frame_UnderTray", mats["concrete_dark"]))
    objs.append(bm_to_obj(bm_coping, "Frame_ParapetCoping", mats["mid_steel"]))
    objs.append(bm_to_obj(bm_dark, "Frame_DarkChannels", mats["dark_steel"]))
    objs.append(bm_to_obj(bm_light, "Frame_CommsDishes", mats["light_steel"]))
    objs.append(bm_to_obj(bm_mag, "Frame_NeonMagenta", mats["neon_magenta"]))
    objs.append(bm_to_obj(bm_cya, "Frame_NeonCyan", mats["neon_cyan"]))
    return [o for o in objs if o is not None]


# ---------------------------------------------------------------------------
# 4. Twin Rooftop Crossings + Cableway Gantry Towers & Suspended Sky-Tram Gondola
# ---------------------------------------------------------------------------

def build_bridges_and_skytram(mats):
    """
    - South Heavy Riveted Steel Overpass Skybridge [(5,5),(6,5)] at by = -1.5:
        * Cantilevered dark-steel Warren girder truss underside + canyon wall
          knee-braces anchored at bx = ±1.0.
        * Slim industrial X-braced side railings strictly at by = -1.5 ± 0.468
          (inner clearance >= 0.44m!).
    - North Sky-Tram Gantry Crossing [(5,2),(6,2)] at by = +1.5:
        * Reinforced steel sky-walk underside truss + slim side railings
          strictly at by = +1.5 ± 0.468 (100% open sky above for flying minis!).
    - Twin Tall Dark-Steel A-Frame Cableway Gantry Towers + Iconic Suspended
      Glowing-Amber Sky-Tram Gondola spanning canyon tiles (5,3)-(6,3) at by = +0.46!
    """
    objs = []
    z_deck = elev_z(0)  # -0.008

    bm_dark = bmesh.new()
    bm_mid = bmesh.new()
    bm_light = bmesh.new()
    bm_mag = bmesh.new()
    bm_cya = bmesh.new()
    bm_amb = bmesh.new()
    bm_red = bmesh.new()
    bm_wht = bmesh.new()

    def build_steel_skybridge(y_center, is_south=True):
        for sy in (-1.0, 1.0):
            yg = y_center + sy * 0.455
            # Girder top flange strictly below bridge slab bottom (-0.058) to prevent wall Z-fighting!
            bm_append_box(bm_dark, (0.0, yg, -0.072), (2.02, 0.074, 0.022))
            bm_append_box(bm_dark, (0.0, yg, -0.146), (2.02, 0.068, 0.022))
            bm_append_box(bm_mid,  (0.0, yg, -0.109), (1.98, 0.032, 0.052))

            for tx_i in range(-3, 4):
                tx = tx_i * 0.28
                ang = 42.0 if (tx_i % 2 == 0) else -42.0
                bm_append_box(bm_dark, (tx, yg, -0.109), (0.024, 0.044, 0.088), rot_deg(roll=ang))

            for sx in (-1.0, 1.0):
                bm_append_box(
                    bm_dark,
                    (sx * 0.82, yg, -0.185),
                    (0.38, 0.052, 0.044),
                    rot_deg(roll=32.0 * sx),
                )
                bm_append_box(bm_mid, (sx * 0.985, yg, -0.235), (0.044, 0.092, 0.088))

            # Slim industrial side railings strictly at y_center ± 0.468 (inner clearance >= 0.438m!)
            yr = y_center + sy * 0.468
            bm_append_box(bm_dark,  (0.0, yr, z_deck + 0.028), (1.98, 0.028, 0.056))
            bm_append_box(bm_mid,   (0.0, yr, z_deck + 0.135), (1.98, 0.022, 0.020))
            bm_append_box(bm_light, (0.0, yr, z_deck + 0.232), (2.04, 0.044, 0.026), bevel=0.004)

            posts_x = [-0.97, -0.58, -0.19, +0.19, +0.58, +0.97]
            for px in posts_x:
                bm_append_box(bm_dark, (px, yr, z_deck + 0.110), (0.036, 0.040, 0.218))
            for i in range(len(posts_x) - 1):
                mx = 0.5 * (posts_x[i] + posts_x[i + 1])
                if is_south:
                    bm_append_box(bm_mid, (mx, yr + 0.002, z_deck + 0.136), (0.016, 0.016, 0.236), rot_deg(roll=52.0))
                    bm_append_box(bm_mid, (mx, yr - 0.002, z_deck + 0.136), (0.016, 0.016, 0.236), rot_deg(roll=-52.0))
                else:
                    bm_append_box(bm_mid, (mx, yr, z_deck + 0.136), (0.016, 0.018, 0.236), rot_deg(roll=52.0 if i % 2 == 0 else -52.0))

            # Subtle deck-edge walkway LED markers strictly 16mm proud of kick-plate inner face
            led_bm = bm_cya if is_south else bm_amb
            for lx_s in (-0.75, 0.0, +0.75):
                bm_append_box(led_bm, (lx_s, yr - sy * 0.022, z_deck + 0.038), (0.085, 0.016, 0.014))

            # Glowing neon accent strip tucked 16mm proud along the outer steel girder beam!
            neon_bm = (bm_cya if sy < 0 else bm_mag) if is_south else (bm_amb if sy < 0 else bm_cya)
            bm_append_box(neon_bm, (0.0, yg + sy * 0.045, -0.109), (1.78, 0.016, 0.018))

        for cx in (-0.65, 0.0, +0.65):
            bm_append_box(bm_dark, (cx, y_center, -0.114), (0.048, 0.88, 0.052))

        for sx in (-1.0, 1.0):
            # Recessed expansion joint plate sitting 16mm below walkable z_deck (-0.024)
            bm_append_box(bm_light, (sx * 1.000, y_center, z_deck - 0.022), (0.056, 0.88, 0.012))

    build_steel_skybridge(y_center=-1.50, is_south=True)
    build_steel_skybridge(y_center=+1.50, is_south=False)

    # --- TWIN A-FRAME CABLEWAY GANTRY TOWERS & SUSPENDED SKY-TRAM GONDOLA ---
    gy_tram = +0.46
    z_tower_top = 1.20

    for sx in (-1.0, 1.0):
        tx = sx * 0.975  # Outer edge <= 1.035 -> >= 0.465m clear of (4,3)/(7,3) centers!
        bm_append_box(bm_dark, (tx, gy_tram, -0.13), (0.125, 0.40, 0.38), bevel=0.008)
        bm_append_box(bm_mid,  (tx, gy_tram, 0.04),  (0.140, 0.44, 0.056), bevel=0.006)

        # Slightly tapered A-frame twin vertical steel truss legs (wide base 0.34 -> 0.24 top!)
        for sy_s in (-1.0, 1.0):
            bm_append_box(
                bm_dark,
                (tx, gy_tram + sy_s * 0.145, 0.62),
                (0.066, 0.058, 1.15),
                rot_deg(pitch=3.2 * sy_s),
            )
            bm_append_box(
                bm_light,
                (tx - sx * 0.041, gy_tram + sy_s * 0.145, 0.62),
                (0.016, 0.044, 1.12),
                rot_deg(pitch=3.2 * sy_s),
            )

        # Horizontal & diagonal lattice cross-bracing between the A-frame legs
        for bz_r, w_r in [(0.28, 0.32), (0.56, 0.30), (0.86, 0.27), (1.14, 0.25)]:
            bm_append_box(bm_dark, (tx, gy_tram, bz_r), (0.058, w_r, 0.036))
        for i, bz_m in enumerate((0.42, 0.71, 1.00)):
            bm_append_box(bm_mid, (tx, gy_tram, bz_m), (0.030, 0.29, 0.022), rot_deg(pitch=44.0 if i % 2 == 0 else -44.0))

        # Cantilevered top pulley cross-arm + twin grooved cable sheaves
        bm_append_box(bm_mid, (tx - sx * 0.055, gy_tram, z_tower_top), (0.24, 0.34, 0.058), bevel=0.006)
        for sy_w in (-0.09, +0.09):
            bm_append_cyl(bm_light, (tx - sx * 0.11, gy_tram + sy_w, z_tower_top - 0.046), 0.050, 0.050, 0.026, rot_deg(pitch=90.0), segs=12)

        # Top aviation red beacon + glowing magenta/cyan vertical tower neon accent + gantry header sign
        bm_append_box(bm_red, (tx, gy_tram, z_tower_top + 0.050), (0.048, 0.048, 0.042))
        neon_t = bm_mag if sx < 0 else bm_cya
        bm_append_box(neon_t, (tx - sx * 0.040, gy_tram, 0.58), (0.016, 0.024, 0.76))
        bm_append_box(bm_amb, (tx - sx * 0.145, gy_tram, z_tower_top + 0.002), (0.018, 0.24, 0.026))

    # Twin gracefully sagging catenary steel suspension cables
    for sy_c in (-0.088, +0.088):
        pts_top = []
        pts_bot = []
        n_seg = 12
        for i in range(n_seg + 1):
            t = i / n_seg
            px = -0.90 + 1.80 * t
            sag = 0.088 * math.sin(t * math.pi)
            pts_top.append((px, gy_tram + sy_c, z_tower_top - 0.038 - sag))
            pts_bot.append((px, gy_tram + sy_c, z_tower_top - 0.118 - sag * 0.76))
        bm_append_tube(bm_dark, pts_top, 0.011, segs=6, cap_ends=True)
        if sy_c < 0:
            bm_append_tube(bm_mid, pts_bot, 0.008, segs=6, cap_ends=True)

    # --- ICONIC SUSPENDED GLOWING-AMBER SKY-TRAM GONDOLA ---
    gx_cab = 0.0
    z_cable_mid = z_tower_top - 0.038 - 0.088  # ~1.074
    z_cab_top = 0.815
    z_cab_bot = 0.455
    z_cab_mid = (z_cab_top + z_cab_bot) * 0.5  # 0.635

    # Overhead cable bogie trolley + twin arched hanger struts
    bm_append_box(bm_dark, (gx_cab, gy_tram, z_cable_mid + 0.006), (0.26, 0.22, 0.050), bevel=0.006)
    for wx_t in (-0.082, +0.082):
        bm_append_cyl(bm_light, (gx_cab + wx_t, gy_tram, z_cable_mid + 0.008), 0.032, 0.032, 0.26, rot_deg(pitch=90.0), segs=8)
    for sy_h in (-0.058, +0.058):
        bm_append_box(bm_dark, (gx_cab, gy_tram + sy_h, (z_cable_mid + z_cab_top) * 0.5), (0.044, 0.026, z_cable_mid - z_cab_top + 0.02))
    bm_append_box(bm_mid, (gx_cab, gy_tram, z_cab_top + 0.026), (0.30, 0.23, 0.040), bevel=0.006)

    # Sleek chamfered cabin body, rounded roofline, glowing wrap-around amber panoramic glass
    bm_append_box(bm_mid,   (gx_cab, gy_tram, z_cab_bot + 0.060), (0.45, 0.31, 0.120), bevel=0.016)
    bm_append_box(bm_dark,  (gx_cab, gy_tram, z_cab_bot + 0.012), (0.38, 0.26, 0.028), bevel=0.006)
    bm_append_box(bm_mid,   (gx_cab, gy_tram, z_cab_top - 0.026), (0.46, 0.32, 0.052), bevel=0.014)
    bm_append_box(bm_light, (gx_cab, gy_tram, z_cab_bot + 0.128), (0.480, 0.340, 0.016))

    # Glowing warm-amber cabin window belt
    bm_append_box(bm_amb, (gx_cab, gy_tram, z_cab_mid + 0.044), (0.42, 0.29, 0.160))

    # Crisp dark mullions + metallic corner posts
    for cx_p in (-0.212, -0.072, +0.072, +0.212):
        for sy_p in (-0.148, +0.148):
            bm_append_box(bm_dark, (gx_cab + cx_p, gy_tram + sy_p, z_cab_mid + 0.044), (0.026, 0.024, 0.172))
    for sx_e in (-0.212, +0.212):
        bm_append_box(bm_dark, (gx_cab + sx_e, gy_tram, z_cab_mid + 0.044), (0.024, 0.026, 0.172))

    # Glowing cyan waist stripe + end headlights + underside warm safety lamp
    bm_append_box(bm_cya, (gx_cab, gy_tram, z_cab_bot + 0.070), (0.478, 0.338, 0.018))
    bm_append_box(bm_wht, (gx_cab + 0.248, gy_tram, z_cab_bot + 0.068), (0.016, 0.11, 0.024))
    bm_append_box(bm_red, (gx_cab - 0.248, gy_tram, z_cab_bot + 0.068), (0.016, 0.11, 0.024))
    bm_append_box(bm_amb, (gx_cab, gy_tram, z_cab_bot - 0.008), (0.16, 0.10, 0.014))

    objs.append(bm_to_obj(bm_dark, "Bridges_DarkSteel", mats["dark_steel"]))
    objs.append(bm_to_obj(bm_mid, "Bridges_MidSteel", mats["mid_steel"]))
    objs.append(bm_to_obj(bm_light, "Bridges_LightSteel", mats["light_steel"]))
    objs.append(bm_to_obj(bm_mag, "Bridges_NeonMagenta", mats["neon_magenta"]))
    objs.append(bm_to_obj(bm_cya, "Bridges_NeonCyan", mats["neon_cyan"]))
    objs.append(bm_to_obj(bm_amb, "Bridges_GondolaAmber", mats["neon_amber"]))
    objs.append(bm_to_obj(bm_red, "Bridges_TowerBeacons", mats["neon_red"]))
    objs.append(bm_to_obj(bm_wht, "Bridges_GondolaLights", mats["neon_white"]))
    return [o for o in objs if o is not None]


# ---------------------------------------------------------------------------
# 5. Elevated Penthouse Rooftop Decks (Parapets, Bulkhead Doors, Pipes & Stairs)
# ---------------------------------------------------------------------------

def build_penthouse_details_and_stairs(mats):
    """
    West Penthouse [(0,2),(1,2),(0,3),(1,3)] -> bx in [-6,-4], by in [0,+2]
      + steel rooftop stairs descending East into (2, 2..3)
    East Penthouse [(10,4),(11,4),(10,5),(11,5)] -> bx in [+4,+6], by in [-2,0]
      + steel rooftop stairs descending West into (9, 4..5)
    Every top penthouse tile stays 100% flat & unobstructed at z = 0.442 (r < 0.44)!
    """
    objs = []
    z_gnd = elev_z(0)
    z_top = elev_z(1)

    bm_dark = bmesh.new()
    bm_mid = bmesh.new()
    bm_light = bmesh.new()
    bm_pipe = bmesh.new()
    bm_mag = bmesh.new()
    bm_cya = bmesh.new()
    bm_amb = bmesh.new()

    def add_rail(p0, p1, z0=z_top, h=0.19, skip_p0=False, skip_p1=False):
        v0 = Vector((p0[0], p0[1], 0.0))
        v1 = Vector((p1[0], p1[1], 0.0))
        d = v1 - v0
        ln = d.length
        if ln < 0.02:
            return
        u = d / ln
        # Trim bars at shared corners by half-post/half-rail width so corners never overlap!
        a0 = v0 + (u * 0.018 if skip_p0 else Vector((0.0, 0.0, 0.0)))
        a1 = v1 - (u * 0.018 if skip_p1 else Vector((0.0, 0.0, 0.0)))
        seg_ln = (a1 - a0).length
        mid = (a0 + a1) * 0.5
        rm = rot_deg(yaw=math.degrees(math.atan2(d.y, d.x)))
        bm_append_box(bm_dark,  (mid.x, mid.y, z0 + 0.022), (seg_ln, 0.024, 0.044), rm)
        bm_append_box(bm_mid,   (mid.x, mid.y, z0 + h * 0.56), (seg_ln, 0.018, 0.016), rm)
        top_a0 = v0 + (u * 0.016 if skip_p0 else -u * 0.015)
        top_a1 = v1 - (u * 0.016 if skip_p1 else -u * 0.015)
        top_mid = (top_a0 + top_a1) * 0.5
        bm_append_box(bm_light, (top_mid.x, top_mid.y, z0 + h), ((top_a1 - top_a0).length, 0.030, 0.022), rm)
        n_p = max(2, int(round(ln / 0.50)) + 1)
        post_h = h - 0.011
        for i in range(n_p):
            if i == 0 and skip_p0:
                continue
            if i == n_p - 1 and skip_p1:
                continue
            pt = v0.lerp(v1, i / (n_p - 1))
            bm_append_box(bm_dark, (pt.x, pt.y, z0 + post_h * 0.5), (0.036, 0.036, post_h))

    pent_specs = [
        ("West", -6.0, -4.0,  0.0, +2.0, +1.0, "mag"),
        ("East", +4.0, +6.0, -2.0,  0.0, -1.0, "cya"),
    ]

    for label, xmin, xmax, ymin, ymax, in_s, neon_k in pent_specs:
        xc = 0.5 * (xmin + xmax)
        yc = 0.5 * (ymin + ymax)
        x_in = xmax if in_s > 0 else xmin
        x_out = xmin if in_s > 0 else xmax
        eps = 0.022

        # Perimeter metallic fascia collar tucked just below z_top (butt-jointed, zero corner overlap!)
        bm_append_box(bm_mid, (xc, ymax + 0.012, z_top - 0.024), (1.988, 0.036, 0.042))
        bm_append_box(bm_mid, (xc, ymin - 0.012, z_top - 0.024), (1.988, 0.036, 0.042))
        bm_append_box(bm_mid, (x_in + in_s * 0.012, yc, z_top - 0.024), (0.036, 2.060, 0.042))
        bm_append_box(bm_mid, (x_out - in_s * 0.012, yc, z_top - 0.024), (0.036, 2.060, 0.042))

        # Glowing neon architectural under-cornice strip along exposed penthouse facades
        neon_bm = bm_mag if neon_k == "mag" else bm_cya
        neon_alt = bm_cya if neon_k == "mag" else bm_mag
        bm_append_box(neon_bm,  (xc, ymax + 0.020, z_top - 0.085), (1.84, 0.016, 0.022))
        bm_append_box(neon_bm,  (xc, ymin - 0.020, z_top - 0.085), (1.84, 0.016, 0.022))
        bm_append_box(neon_alt, (x_in + in_s * 0.020, yc + 0.62, z_top - 0.085), (0.016, 0.62, 0.022))
        bm_append_box(neon_alt, (x_in + in_s * 0.020, yc - 0.62, z_top - 0.085), (0.016, 0.62, 0.022))

        # Recessed industrial rooftop access doors + louvered intake grilles + conduit pipes on N/S sidewalls!
        for sy_p in (-1.0, 1.0):
            py_w = (ymax + 0.016) if sy_p > 0 else (ymin - 0.016)
            # Bulkhead steel service door on inner bay + amber doorway lamp (>=16mm step proud!)
            door_x = xc + in_s * 0.42
            bm_append_box(bm_dark,  (door_x, py_w, 0.165), (0.34, 0.020, 0.31))
            bm_append_box(bm_mid,   (door_x, py_w + sy_p * 0.018, 0.165), (0.27, 0.016, 0.26))
            bm_append_box(bm_amb,   (door_x, py_w + sy_p * 0.020, 0.335), (0.14, 0.016, 0.026))
            # Louvered mechanical vent grille on outer bay + horizontal copper conduit pipes
            vent_x = xc - in_s * 0.42
            bm_append_box(bm_dark,  (vent_x, py_w, 0.195), (0.48, 0.020, 0.18))
            for vz in (0.145, 0.195, 0.245):
                bm_append_box(bm_light, (vent_x, py_w + sy_p * 0.018, vz), (0.42, 0.016, 0.020))
            for pz in (0.06, 0.30):
                bm_append_cyl(bm_pipe, (xc, py_w + sy_p * 0.024, pz), 0.014, 0.014, 1.88, rot_deg(roll=90.0), segs=6)

        # Slim penthouse rooftop safety railings on outer edges (stair opening at yc ± 0.27, deduplicated corners!)
        rx_in = x_in - in_s * eps
        rx_out = x_out + in_s * eps
        ry_min = ymin + eps
        ry_max = ymax - eps
        add_rail((rx_out, ry_min), (rx_out, ry_max))
        add_rail((rx_out, ry_max), (rx_in,  ry_max), skip_p0=True)
        add_rail((rx_out, ry_min), (rx_in,  ry_min), skip_p0=True)
        add_rail((rx_in,  yc + 0.27), (rx_in, ry_max), skip_p1=True)
        add_rail((rx_in,  ry_min),    (rx_in, yc - 0.27), skip_p0=True)

        # Sculpted steel rooftop staircase descending into adjacent ground tiles
        stair_dir = "-X" if in_s > 0 else "+X"
        stair_x = x_in + in_s * 0.175
        objs.extend(build_sculpted_staircase(
            f"Penthouse_{label}_Stairs",
            stair_x,
            yc,
            z_gnd,
            z_top,
            stair_dir,
            width=0.44,
            mat=mats["light_steel"],
            steps=5,
            run=0.35,
            side_curbs=True,
            curb_mat=mats["dark_steel"],
        ))
        for sy_r in (-0.255, +0.255):
            bm_append_box(bm_light, (stair_x, yc + sy_r, 0.33), (0.42, 0.024, 0.024), rot_deg(roll=48.0 * in_s))
            bm_append_box(bm_dark,  (x_in + in_s * 0.34, yc + sy_r, 0.10), (0.030, 0.030, 0.21))

    objs.append(bm_to_obj(bm_dark, "Penthouse_DarkSteel", mats["dark_steel"]))
    objs.append(bm_to_obj(bm_mid, "Penthouse_MidSteel", mats["mid_steel"]))
    objs.append(bm_to_obj(bm_light, "Penthouse_Handrails", mats["light_steel"]))
    objs.append(bm_to_obj(bm_pipe, "Penthouse_ConduitPipes", mats["bronze_duct"]))
    objs.append(bm_to_obj(bm_mag, "Penthouse_NeonMagenta", mats["neon_magenta"]))
    objs.append(bm_to_obj(bm_cya, "Penthouse_NeonCyan", mats["neon_cyan"]))
    objs.append(bm_to_obj(bm_amb, "Penthouse_DoorLamps", mats["neon_amber"]))
    return [o for o in objs if o is not None]


# ---------------------------------------------------------------------------
# 6. 2 Tall Glowing Holographic Neon Billboard Towers at (2,1) & (9,6)
# ---------------------------------------------------------------------------

def build_neon_billboard_towers(mats):
    """
    2 iconic riveted dark-steel truss neon billboard towers at (2,1) & (9,6),
    fitting cleanly inside each tile footprint (<= ±0.46) and z <= 1.63!
    Features:
      - Exposed riveted dark-steel 4-corner girder skeleton + open cross-braced
        industrial truss crown rising visibly above the top signs (like concept_07!)
      - Asymmetrical staggered multi-panel glowing hot-magenta, electric-cyan,
        warm-amber & lantern-orange holographic kanji/cyber sign frames with
        crisp varied sculpted Kanji/Katakana neon strokes!
    """
    objs = []
    z_gnd = elev_z(0)

    bm_wall = bmesh.new()
    bm_dark = bmesh.new()
    bm_mid = bmesh.new()
    bm_back = bmesh.new()
    bm_mag = bmesh.new()
    bm_cya = bmesh.new()
    bm_amb = bmesh.new()
    bm_lan = bmesh.new()
    bm_red = bmesh.new()
    bm_hmag = bmesh.new()
    bm_hcya = bmesh.new()

    def add_neon_sign_panel(cx, cy, cz, w, h, yaw_deg, neon_bm, holo_bm, pattern=0):
        """Crisp glowing cyberpunk neon frame + varied stylized Kanji/Katakana strokes (>=14mm layer spacing!)."""
        rm = rot_deg(yaw=yaw_deg)
        def loc(lx, ly, lz):
            return Vector((cx, cy, cz)) + rm @ Vector((lx, ly, lz))

        # Backing box: local y in [-0.012, +0.012]
        bm_append_box(bm_back, loc(0.0, 0.0, 0.0), (w, 0.024, h), rm)

        # Neon border inset 14mm inside backing outer edges, local y in [+0.022, +0.038], non-overlapping corners!
        bt = 0.017
        w_b = max(0.06, w - 0.028)
        h_b = max(0.06, h - 0.028)
        y_tube = 0.030
        bm_append_box(neon_bm, loc(0.0, y_tube,  h_b * 0.5 - bt * 0.5), (w_b, 0.016, bt), rm)
        bm_append_box(neon_bm, loc(0.0, y_tube, -h_b * 0.5 + bt * 0.5), (w_b, 0.016, bt), rm)
        h_side = max(0.01, h_b - 2.0 * bt)
        bm_append_box(neon_bm, loc(-w_b * 0.5 + bt * 0.5, y_tube, 0.0), (bt, 0.016, h_side), rm)
        bm_append_box(neon_bm, loc( w_b * 0.5 - bt * 0.5, y_tube, 0.0), (bt, 0.016, h_side), rm)

        # Translucent holo face: outward +Y normal, strictly 14mm proud of backing (+0.026) & inside neon border!
        if holo_bm is not None:
            hw_h = max(0.01, w_b * 0.5 - bt - 0.004)
            hh_h = max(0.01, h_b * 0.5 - bt - 0.004)
            y_holo = 0.026
            p0 = loc(-hw_h, y_holo, -hh_h)
            p1 = loc( hw_h, y_holo, -hh_h)
            p2 = loc( hw_h, y_holo,  hh_h)
            p3 = loc(-hw_h, y_holo,  hh_h)
            bm_append_quad(holo_bm, p0, p3, p2, p1)

        iw, ih = w * 0.62, h * 0.64
        sw = 0.015
        y_g = 0.044
        y_gv = 0.046  # 2mm stagger on vertical/slanted strokes prevents crossing same-mat coplanarity
        if pattern == 0:  # Tall vertical Madripoor Night-Market 3-glyph Kanji column!
            # Top glyph (roof + slash)
            bm_append_box(neon_bm, loc(0.0, y_g,  ih * 0.36), (iw * 0.80, 0.012, sw), rm)
            bm_append_box(neon_bm, loc(-iw * 0.14, y_gv, ih * 0.24), (sw, 0.012, ih * 0.20), rm @ rot_deg(roll=18.0))
            bm_append_box(neon_bm, loc( iw * 0.16, y_gv, ih * 0.24), (sw, 0.012, ih * 0.22), rm @ rot_deg(roll=-16.0))
            # Middle glyph (gate radical)
            bm_append_box(neon_bm, loc(0.0, y_g,  ih * 0.05), (iw * 0.72, 0.012, sw), rm)
            bm_append_box(neon_bm, loc(-iw * 0.26, y_gv, -ih * 0.03), (sw, 0.012, ih * 0.20), rm)
            bm_append_box(neon_bm, loc( iw * 0.26, y_gv, -ih * 0.03), (sw, 0.012, ih * 0.20), rm)
            bm_append_box(neon_bm, loc(0.0, y_g, -ih * 0.04), (iw * 0.44, 0.012, sw), rm)
            # Bottom glyph (dragon/city base)
            bm_append_box(neon_bm, loc(0.0, y_g, -ih * 0.22), (iw * 0.84, 0.012, sw), rm)
            bm_append_box(neon_bm, loc(0.0, y_gv, -ih * 0.31), (sw, 0.012, ih * 0.24), rm)
            bm_append_box(neon_bm, loc(-iw * 0.22, y_g, -ih * 0.34), (iw * 0.28, 0.012, sw), rm @ rot_deg(roll=-24.0))
            bm_append_box(neon_bm, loc( iw * 0.22, y_g, -ih * 0.34), (iw * 0.28, 0.012, sw), rm @ rot_deg(roll=24.0))
        elif pattern == 1:  # Sleek wide horizontal cyberpunk Katakana banner
            bm_append_box(neon_bm, loc(-iw * 0.32, y_g,  ih * 0.18), (iw * 0.24, 0.012, sw), rm)
            bm_append_box(neon_bm, loc(-iw * 0.30, y_gv, -ih * 0.06), (sw, 0.012, ih * 0.56), rm @ rot_deg(roll=-14.0))
            bm_append_box(neon_bm, loc( 0.0,       y_g,  ih * 0.02), (iw * 0.22, 0.012, sw), rm)
            bm_append_box(neon_bm, loc( 0.0,       y_gv, 0.0),       (sw, 0.012, ih * 0.62), rm)
            bm_append_box(neon_bm, loc( iw * 0.30, y_g,  ih * 0.16), (iw * 0.24, 0.012, sw), rm)
            bm_append_box(neon_bm, loc( iw * 0.30, y_g, -ih * 0.18), (iw * 0.24, 0.012, sw), rm)
            bm_append_box(neon_bm, loc( iw * 0.36, y_gv, 0.0),       (sw, 0.012, ih * 0.44), rm)
        elif pattern == 2:  # Bold tall red-orange/amber cyber crest kanji (right tower hero!)
            bm_append_box(neon_bm, loc(0.0, y_g,  ih * 0.34), (iw * 0.82, 0.012, sw), rm)
            bm_append_box(neon_bm, loc(0.0, y_g,  ih * 0.14), (iw * 0.58, 0.012, sw), rm)
            bm_append_box(neon_bm, loc(-iw * 0.28, y_gv, ih * 0.06), (sw, 0.012, ih * 0.46), rm)
            bm_append_box(neon_bm, loc( iw * 0.28, y_gv, ih * 0.06), (sw, 0.012, ih * 0.46), rm)
            bm_append_box(neon_bm, loc(0.0, y_g, -ih * 0.12), (iw * 0.78, 0.012, sw), rm)
            bm_append_box(neon_bm, loc(-iw * 0.16, y_gv, -ih * 0.30), (sw, 0.012, ih * 0.30), rm @ rot_deg(roll=22.0))
            bm_append_box(neon_bm, loc( iw * 0.16, y_gv, -ih * 0.30), (sw, 0.012, ih * 0.30), rm @ rot_deg(roll=-22.0))
        else:  # Slim vertical neon side-blade accent glyph
            for gz_k in (ih * 0.30, 0.0, -ih * 0.30):
                bm_append_box(neon_bm, loc(0.0, y_g, gz_k), (iw * 0.68, 0.012, sw), rm)
            bm_append_box(neon_bm, loc(0.0, y_gv, 0.0), (sw, 0.012, ih * 0.72), rm)

    for idx, (gx, gy) in enumerate(BILLBOARD_TILES):
        bx, by = tile_xy(gx, gy, W, H)

        # Heavy concrete & riveted steel base plinth + glowing base accent ring (non-overlapping Z stack!)
        bm_append_box(bm_wall, (bx, by, z_gnd + 0.065), (0.78, 0.78, 0.130), bevel=0.012)
        base_glow = bm_cya if idx == 0 else bm_mag
        bm_append_box(base_glow, (bx, by, z_gnd + 0.140), (0.70, 0.70, 0.020))
        bm_append_box(bm_dark, (bx, by, z_gnd + 0.178), (0.66, 0.66, 0.056), bevel=0.008)
        bm_append_box(bm_mid,  (bx, by, z_gnd + 0.220), (0.72, 0.72, 0.028))

        # Exposed 4-corner riveted dark-steel lattice truss core (z = 0.22 .. 1.58, crown rises openly above signs!)
        z_bot_t = z_gnd + 0.220
        z_top_t = z_gnd + 1.580
        h_t = z_top_t - z_bot_t
        zc_t = 0.5 * (z_bot_t + z_top_t)
        core_r = 0.265

        for sx in (-1.0, 1.0):
            for sy in (-1.0, 1.0):
                bm_append_box(bm_dark, (bx + sx * core_r, by + sy * core_r, zc_t), (0.056, 0.056, h_t))
        # Structural horizontal ring beams fitted strictly BETWEEN corner posts (zero corner overlap!)
        span_r = core_r * 2.0 - 0.056
        for bz_l in (0.40, 0.74, 1.08, 1.34, z_top_t - 0.02):
            bm_append_box(bm_dark, (bx, by + core_r, bz_l), (span_r, 0.036, 0.038))
            bm_append_box(bm_dark, (bx, by - core_r, bz_l), (span_r, 0.036, 0.038))
            bm_append_box(bm_dark, (bx + core_r, by, bz_l), (0.036, span_r, 0.038))
            bm_append_box(bm_dark, (bx - core_r, by, bz_l), (0.036, span_r, 0.038))
        # Diagonal steel X-bracing on ALL 4 open crown faces + roof cross-X + aviation beacon (staggered 4mm!)
        for sy in (-1.0, 1.0):
            bm_append_box(bm_mid, (bx, by + sy * (core_r + 0.002), 1.45), (0.46, 0.018, 0.020), rot_deg(roll=26.0))
            bm_append_box(bm_mid, (bx, by + sy * (core_r - 0.002), 1.45), (0.46, 0.018, 0.020), rot_deg(roll=-26.0))
        for sx in (-1.0, 1.0):
            bm_append_box(bm_mid, (bx + sx * (core_r + 0.002), by, 1.45), (0.018, 0.46, 0.020), rot_deg(pitch=26.0))
            bm_append_box(bm_mid, (bx + sx * (core_r - 0.002), by, 1.45), (0.018, 0.46, 0.020), rot_deg(pitch=-26.0))
        bm_append_box(bm_mid, (bx, by, z_top_t - 0.008), (0.58, 0.024, 0.022), rot_deg(yaw=45.0))
        bm_append_box(bm_mid, (bx, by, z_top_t - 0.014), (0.58, 0.024, 0.022), rot_deg(yaw=-45.0))
        bm_append_cyl(bm_dark, (bx + 0.16, by + 0.16, z_top_t + 0.028), 0.014, 0.010, 0.060, segs=6)
        bm_append_box(bm_red,  (bx + 0.16, by + 0.16, z_top_t + 0.060), (0.032, 0.032, 0.028))

        # Inner dark service shaft core (leaving steel corners visibly protruding!)
        bm_append_box(bm_back, (bx, by, 0.76), (0.40, 0.40, 1.08))

        def pick_neon(k):
            if k == "mag":
                return bm_mag, bm_hmag
            if k == "cya":
                return bm_cya, bm_hcya
            if k == "lan":
                return bm_lan, None
            return bm_amb, None

        # Asymmetrical staggered neon sign composition on all 4 sides (>=17mm clear of ring beams & posts!)
        d_face = 0.312
        if idx == 0:  # West Tower (2,1): Hot-Magenta + Electric-Cyan + subtle Amber
            # South face (-Y): Top wide cyan + Mid-left tall magenta + Mid-right slim amber + Bottom wide cyan
            add_neon_sign_panel(bx, by - d_face, z_gnd + 1.18, 0.46, 0.22, 180.0, *pick_neon("cya"), pattern=1)
            add_neon_sign_panel(bx - 0.09, by - d_face - 0.018, z_gnd + 0.75, 0.30, 0.56, 180.0, *pick_neon("mag"), pattern=0)
            add_neon_sign_panel(bx + 0.16, by - d_face, z_gnd + 0.76, 0.15, 0.48, 180.0, *pick_neon("amb"), pattern=3)
            add_neon_sign_panel(bx, by - d_face, z_gnd + 0.34, 0.46, 0.19, 180.0, *pick_neon("cya"), pattern=1)
            # East face (+X): Tall cyan main + bottom magenta banner + upper magenta accent
            add_neon_sign_panel(bx + d_face, by, z_gnd + 1.19, 0.46, 0.20, -90.0, *pick_neon("mag"), pattern=1)
            add_neon_sign_panel(bx + d_face + 0.018, by + 0.06, z_gnd + 0.76, 0.34, 0.58, -90.0, *pick_neon("cya"), pattern=0)
            add_neon_sign_panel(bx + d_face, by, z_gnd + 0.34, 0.46, 0.19, -90.0, *pick_neon("mag"), pattern=1)
            # North face (+Y)
            add_neon_sign_panel(bx, by + d_face, z_gnd + 1.18, 0.46, 0.22, 0.0, *pick_neon("mag"), pattern=1)
            add_neon_sign_panel(bx + 0.08, by + d_face + 0.018, z_gnd + 0.75, 0.32, 0.56, 0.0, *pick_neon("cya"), pattern=0)
            add_neon_sign_panel(bx - 0.16, by + d_face, z_gnd + 0.76, 0.14, 0.46, 0.0, *pick_neon("mag"), pattern=3)
            add_neon_sign_panel(bx, by + d_face, z_gnd + 0.34, 0.46, 0.19, 0.0, *pick_neon("amb"), pattern=1)
            # West face (-X)
            add_neon_sign_panel(bx - d_face, by, z_gnd + 1.19, 0.46, 0.20, 90.0, *pick_neon("cya"), pattern=1)
            add_neon_sign_panel(bx - d_face - 0.018, by, z_gnd + 0.75, 0.42, 0.56, 90.0, *pick_neon("mag"), pattern=0)
            add_neon_sign_panel(bx - d_face, by, z_gnd + 0.34, 0.46, 0.19, 90.0, *pick_neon("cya"), pattern=1)
        else:  # East Tower (9,6): Bold Warm-Orange/Amber Hero Kanji + Magenta + Electric-Cyan (like concept_07!)
            # South face (-Y)
            add_neon_sign_panel(bx, by - d_face, z_gnd + 1.18, 0.46, 0.22, 180.0, *pick_neon("mag"), pattern=1)
            add_neon_sign_panel(bx - 0.06, by - d_face - 0.018, z_gnd + 0.75, 0.34, 0.58, 180.0, *pick_neon("lan"), pattern=2)
            add_neon_sign_panel(bx + 0.17, by - d_face, z_gnd + 0.76, 0.14, 0.48, 180.0, *pick_neon("cya"), pattern=3)
            add_neon_sign_panel(bx, by - d_face, z_gnd + 0.34, 0.46, 0.19, 180.0, *pick_neon("cya"), pattern=1)
            # East face (+X)
            add_neon_sign_panel(bx + d_face, by, z_gnd + 1.19, 0.46, 0.20, -90.0, *pick_neon("cya"), pattern=1)
            add_neon_sign_panel(bx + d_face + 0.018, by - 0.06, z_gnd + 0.75, 0.34, 0.58, -90.0, *pick_neon("mag"), pattern=0)
            add_neon_sign_panel(bx + d_face, by, z_gnd + 0.34, 0.46, 0.19, -90.0, *pick_neon("amb"), pattern=1)
            # North face (+Y)
            add_neon_sign_panel(bx, by + d_face, z_gnd + 1.18, 0.46, 0.22, 0.0, *pick_neon("cya"), pattern=1)
            add_neon_sign_panel(bx + 0.06, by + d_face + 0.018, z_gnd + 0.75, 0.34, 0.58, 0.0, *pick_neon("amb"), pattern=2)
            add_neon_sign_panel(bx - 0.17, by + d_face, z_gnd + 0.76, 0.14, 0.48, 0.0, *pick_neon("mag"), pattern=3)
            add_neon_sign_panel(bx, by + d_face, z_gnd + 0.34, 0.46, 0.19, 0.0, *pick_neon("mag"), pattern=1)
            # West face (-X)
            add_neon_sign_panel(bx - d_face, by, z_gnd + 1.19, 0.46, 0.20, 90.0, *pick_neon("mag"), pattern=1)
            add_neon_sign_panel(bx - d_face - 0.018, by, z_gnd + 0.75, 0.40, 0.56, 90.0, *pick_neon("cya"), pattern=0)
            add_neon_sign_panel(bx - d_face, by, z_gnd + 0.34, 0.46, 0.19, 90.0, *pick_neon("lan"), pattern=1)

    objs.append(bm_to_obj(bm_wall, "Billboards_BasePlinths", mats["wall"], box_uv_scale=1.5))
    objs.append(bm_to_obj(bm_dark, "Billboards_SteelTruss", mats["dark_steel"]))
    objs.append(bm_to_obj(bm_mid, "Billboards_TrussBracing", mats["mid_steel"]))
    objs.append(bm_to_obj(bm_back, "Billboards_SignBackings", mats["billboard_back"]))
    objs.append(bm_to_obj(bm_mag, "Billboards_NeonMagenta", mats["neon_magenta"]))
    objs.append(bm_to_obj(bm_cya, "Billboards_NeonCyan", mats["neon_cyan"]))
    objs.append(bm_to_obj(bm_amb, "Billboards_NeonAmber", mats["neon_amber"]))
    objs.append(bm_to_obj(bm_lan, "Billboards_NeonOrange", mats["neon_lantern"]))
    objs.append(bm_to_obj(bm_red, "Billboards_Beacons", mats["neon_red"]))
    objs.append(bm_to_obj(bm_hmag, "Billboards_HoloMagenta", mats["holo_magenta"]))
    objs.append(bm_to_obj(bm_hcya, "Billboards_HoloCyan", mats["holo_cyan"]))
    return [o for o in objs if o is not None]


# ---------------------------------------------------------------------------
# 7. 2 Warm-Lantern Asian Night-Market Noodle Kiosks at (3,3) & (8,4)
# ---------------------------------------------------------------------------

def build_noodle_kiosks(mats):
    """
    2 warm-glowing Asian night-market ramen/noodle kiosks at (3,3) & (8,4),
    fitting cleanly inside each tile footprint (<= ±0.485)!
    Tiered upturned Asian tiled roofs, warm glowing counter interiors, hanging
    crimson noren curtains, steaming broth pots & bowls, 3 tiny red-topped
    barstools, glowing kanji menu fascia, and prominent glowing warm orange-red
    paper lanterns on front AND rear corners!
    """
    objs = []
    z_gnd = elev_z(0)

    bm_base = bmesh.new()
    bm_wood = bmesh.new()
    bm_wdark = bmesh.new()
    bm_roof = bmesh.new()
    bm_steel = bmesh.new()
    bm_light = bmesh.new()
    bm_red = bmesh.new()
    bm_noren = bmesh.new()
    bm_amb = bmesh.new()
    bm_lan = bmesh.new()

    for idx, (gx, gy) in enumerate(KIOSK_TILES):
        bx, by = tile_xy(gx, gy, W, H)
        yaw_k = -4.0 if idx == 0 else 4.0
        rm = rot_deg(yaw=yaw_k)
        def xf(lx, ly, lz):
            return Vector((bx, by, z_gnd)) + rm @ Vector((lx, ly, lz))

        # Concrete rooftop foundation pad
        bm_append_box(bm_base, xf(0.0, 0.04, 0.022), (0.86, 0.72, 0.044), rm, bevel=0.006)

        # Back & Side timber-framed kiosk walls fitted strictly BETWEEN the 4 corner posts (zero overlap!)
        bm_append_box(bm_wdark, xf(0.0,   0.282, 0.325), (0.648, 0.040, 0.562), rm)
        bm_append_box(bm_wdark, xf(-0.36, 0.045, 0.325), (0.044, 0.398, 0.562), rm)
        bm_append_box(bm_wdark, xf( 0.36, 0.045, 0.325), (0.044, 0.398, 0.562), rm)

        # 4 Warm timber corner support posts (z in [0.044, 0.606], 14mm proud of infill walls!)
        for px in (-0.36, 0.36):
            for py in (-0.19, 0.28):
                bm_append_box(bm_wood, xf(px, py, 0.325), (0.072, 0.072, 0.562), rm)

        # Wooden front serving counter + wide customer bar ledge (local y = -0.20)
        bm_append_box(bm_wdark, xf(0.0, -0.18, 0.155), (0.648, 0.13, 0.222), rm)
        bm_append_box(bm_wood,  xf(0.0, -0.21, 0.285), (0.78, 0.22, 0.038), rm, bevel=0.006)

        # Rich glowing warm-gold interior counter kitchen backdrop, side warm reflectors & overhead bar lamp!
        bm_append_box(bm_amb, xf(0.0,   0.250, 0.415), (0.62, 0.024, 0.32), rm)
        bm_append_box(bm_amb, xf(-0.328, 0.045, 0.415), (0.020, 0.36, 0.26), rm)
        bm_append_box(bm_amb, xf( 0.328, 0.045, 0.415), (0.020, 0.36, 0.26), rm)
        bm_append_box(bm_amb, xf(0.0,  -0.02,  0.585), (0.62, 0.28,  0.024), rm)

        # Interior menu shelf + steel ramen broth pots + 3 crimson ramen bowls on counter!
        bm_append_box(bm_wood,  xf(0.0,   0.18, 0.39), (0.64, 0.08, 0.022), rm)
        bm_append_cyl(bm_light, xf(-0.15, 0.05, 0.325), 0.066, 0.060, 0.095, rm, segs=10)
        bm_append_cyl(bm_light, xf( 0.14, 0.05, 0.315), 0.055, 0.050, 0.080, rm, segs=8)
        for bx_b in (-0.22, 0.0, +0.22):
            bm_append_cyl(bm_red, xf(bx_b, -0.21, 0.322), 0.034, 0.045, 0.036, rm, segs=8)

        # Traditional Japanese/Asian split fabric Noren curtain flaps hanging along top front opening!
        for nx_f in (-0.21, -0.07, +0.07, +0.21):
            bm_append_box(bm_noren, xf(nx_f, -0.215, 0.525), (0.115, 0.016, 0.115), rm)

        # 3 Charming tiny red-topped ramen barstools lined up along the front counter
        for sx_s in (-0.22, 0.0, +0.22):
            bm_append_cyl(bm_wdark, xf(sx_s, -0.355, 0.090), 0.022, 0.018, 0.15, rm, segs=6)
            bm_append_cyl(bm_red,   xf(sx_s, -0.355, 0.175), 0.058, 0.054, 0.030, rm, segs=10)

        # Side wooden supply crate & stainless broth drum tucked cleanly inside tile footprint
        bm_append_box(bm_wood,  xf(-0.415, -0.12, 0.090), (0.11, 0.13, 0.14), rm, bevel=0.006)
        bm_append_cyl(bm_steel, xf( 0.415, -0.12, 0.100), 0.046, 0.046, 0.16, rm, segs=8)

        # Tiered Curved-Eave Asian Tiled Stall Roof (lower overhanging eave + upper hipped ridge!)
        bm_append_box(bm_wdark, xf(0.0, 0.04, 0.620), (0.91, 0.76, 0.028), rm)
        bm_append_trap_box(bm_roof, xf(0.0, 0.04, 0.688), (0.90, 0.75, 0.125), top_scale_x=0.76, top_scale_y=0.72, rot_mat3=rm)
        # Upturned Asian corner eave trim flanges & warm weathered bronze ridge beam
        for sy_e in (-1.0, 1.0):
            bm_append_box(bm_roof, xf(0.0, 0.04 + sy_e * 0.372, 0.642), (0.91, 0.055, 0.026), rm @ rot_deg(pitch=18.0 * sy_e))
        bm_append_box(bm_wood, xf(0.0, 0.04, 0.765), (0.74, 0.086, 0.042), rm, bevel=0.006)
        # Sculpted roof tile ribs
        for rx_r in (-0.32, -0.16, 0.0, 0.16, 0.32):
            bm_append_box(bm_wdark, xf(rx_r, -0.13, 0.696), (0.022, 0.34, 0.022), rm @ rot_deg(pitch=-20.0))
            bm_append_box(bm_wdark, xf(rx_r,  0.21, 0.696), (0.022, 0.34, 0.022), rm @ rot_deg(pitch=20.0))
        # Rooftop kitchen exhaust unit & vent flue
        bm_append_box(bm_steel, xf( 0.15, 0.06, 0.805), (0.21, 0.17, 0.088), rm, bevel=0.006)
        bm_append_cyl(bm_steel, xf(-0.18, 0.14, 0.825), 0.034, 0.028, 0.135, rm, segs=8)

        # Illuminated front kanji signboard + warm rear glowing menu board (16mm proud of dark backing!)
        bm_append_box(bm_wdark, xf(0.0, -0.265, 0.590), (0.58, 0.036, 0.095), rm)
        bm_append_box(bm_amb,   xf(0.0, -0.291, 0.590), (0.52, 0.016, 0.064), rm)
        bm_append_box(bm_wdark, xf(0.0,  0.315, 0.460), (0.44, 0.026, 0.115), rm)
        bm_append_box(bm_lan,   xf(0.0,  0.336, 0.460), (0.38, 0.016, 0.082), rm)

        # Iconic Glowing Warm Orange-Red Hanging Paper Lanterns (visible in Front, Back, Low & Top-Down!)
        lantern_pts = [
            (-0.405, -0.315, 0.515, 0.074, 0.090),
            (+0.405, -0.315, 0.515, 0.074, 0.090),
            (-0.395, +0.345, 0.520, 0.062, 0.075),
        ]
        for lx_l, ly_l, lz_l, lr_xy, lr_z in lantern_pts:
            bm_append_cyl(bm_wdark, xf(lx_l, ly_l, lz_l + lr_z + 0.018), 0.008, 0.008, 0.050, rm, segs=6)
            bm_append_sphere(bm_lan, xf(lx_l, ly_l, lz_l), (lr_xy, lr_xy, lr_z), rm, segs=10, rings=7)
            bm_append_cyl(bm_wdark, xf(lx_l, ly_l, lz_l + lr_z - 0.004), lr_xy * 0.52, lr_xy * 0.52, 0.018, rm, segs=8)
            bm_append_cyl(bm_wdark, xf(lx_l, ly_l, lz_l - lr_z + 0.004), lr_xy * 0.50, lr_xy * 0.50, 0.018, rm, segs=8)

    objs.append(bm_to_obj(bm_base, "Kiosks_ConcretePads", mats["concrete_mid"]))
    objs.append(bm_to_obj(bm_wood, "Kiosks_WarmTimber", mats["wood_warm"]))
    objs.append(bm_to_obj(bm_wdark, "Kiosks_DarkFrames", mats["wood_dark"]))
    objs.append(bm_to_obj(bm_roof, "Kiosks_TiledRoofs", mats["roof_tile"]))
    objs.append(bm_to_obj(bm_steel, "Kiosks_SteelVents", mats["mid_steel"]))
    objs.append(bm_to_obj(bm_light, "Kiosks_PotsSteel", mats["light_steel"]))
    objs.append(bm_to_obj(bm_red, "Kiosks_StoolsAndBowls", mats["stool_red"]))
    objs.append(bm_to_obj(bm_noren, "Kiosks_NorenCurtains", mats["noren_cloth"]))
    objs.append(bm_to_obj(bm_amb, "Kiosks_InteriorGlow", mats["neon_amber"]))
    objs.append(bm_to_obj(bm_lan, "Kiosks_PaperLanterns", mats["neon_lantern"], smooth=True))
    return [o for o in objs if o is not None]


# ---------------------------------------------------------------------------
# 8. 2 Heavy Industrial Rooftop HVAC Fan Units w/ Wispy Steam at (1,6) & (10,1)
# ---------------------------------------------------------------------------

def build_hvac_units(mats):
    """
    2 heavy weathered-steel rooftop HVAC chiller fan units at (1,6) & (10,1):
      - `mat_wall`-textured concrete mounting plinths (`apply_box_uv(obj, 1.5)`)
      - Twin chamfered steel chiller cabinets with high-contrast bright steel
        circular fan shrouds, 6-blade turbines & protective cross-bars
      - Chunky curved weathered-bronze elbow exhaust ducts looping into rooftop
      - Delicate twisting double-sided translucent rising steam vapor ribbons
        (`mobile_mat_type=4`, `alpha=0.22`) — zero floating cotton-balls!
    """
    objs = []
    z_gnd = elev_z(0)

    bm_wall = bmesh.new()
    bm_mid = bmesh.new()
    bm_dark = bmesh.new()
    bm_light = bmesh.new()
    bm_duct = bmesh.new()
    bm_cya = bmesh.new()
    bm_amb = bmesh.new()
    bm_steam = bmesh.new()

    for idx, (gx, gy) in enumerate(HVAC_TILES):
        bx, by = tile_xy(gx, gy, W, H)
        yaw_h = 0.0 if idx == 0 else 180.0
        rm = rot_deg(yaw=yaw_h)
        def xf(lx, ly, lz):
            return Vector((bx, by, z_gnd)) + rm @ Vector((lx, ly, lz))

        # Raised wet-concrete rooftop mounting pad (textured with mat_wall!)
        bm_append_box(bm_wall, xf(0.0, 0.0, 0.040), (0.88, 0.74, 0.080), rm, bevel=0.010)

        # Twin chunky weathered-steel chiller fan cabinets side-by-side (centered at ly = 0.02, y in [-0.22, +0.26])
        bm_append_box(bm_mid,  xf(0.0, 0.02, 0.240), (0.76, 0.48, 0.33), rm, bevel=0.015)
        bm_append_box(bm_dark, xf(0.0, 0.02, 0.240), (0.044, 0.512, 0.296), rm)
        bm_append_box(bm_light, xf(0.0, 0.02, 0.413), (0.77, 0.49, 0.016), rm)  # Crisp bright top rim (16mm proud!)

        # Recessed side intake louver panels centered on ly = 0.02 (+16mm dark frame, +14mm bright slats!)
        for s_y in (-1.0, 1.0):
            for vx_o in (-0.195, +0.195):
                bm_append_box(bm_dark, xf(vx_o, 0.02 + s_y * 0.248, 0.225), (0.25, 0.016, 0.17), rm)
                for vz in (0.17, 0.225, 0.28):
                    bm_append_box(bm_light, xf(vx_o, 0.02 + s_y * 0.263, vz), (0.22, 0.014, 0.018), rm)
        bm_append_box(bm_dark, xf(-0.388, 0.02, 0.24), (0.038, 0.19, 0.17), rm)
        bm_append_box(bm_cya,  xf(-0.415, -0.02, 0.285), (0.016, 0.036, 0.024), rm)
        bm_append_box(bm_amb,  xf(-0.415,  0.04, 0.285), (0.016, 0.036, 0.024), rm)

        # Dual recessed circular industrial fan shrouds + 6-blade turbines + protective cross guards (>=14mm vertical steps!)
        for fx_o in (-0.192, +0.192):
            bm_append_cyl(bm_dark,  xf(fx_o, 0.02, 0.429), 0.168, 0.168, 0.016, rm, segs=14)
            bm_append_cyl(bm_light, xf(fx_o, 0.02, 0.445), 0.174, 0.162, 0.016, rm, segs=14)
            bm_append_cyl(bm_dark,  xf(fx_o, 0.02, 0.460), 0.140, 0.140, 0.014, rm, segs=14)
            bm_append_cyl(bm_light, xf(fx_o, 0.02, 0.476), 0.042, 0.032, 0.022, rm, segs=8)
            for bi in range(6):
                ba = bi * 60.0 + idx * 25.0
                rm_b = rm @ rot_deg(yaw=ba) @ rot_deg(pitch=22.0)
                b_pos = xf(fx_o, 0.02, 0.474) + (rm @ rot_deg(yaw=ba)) @ Vector((0.078, 0.0, 0.0))
                bm_append_box(bm_light, b_pos, (0.105, 0.034, 0.012), rm_b)
            bm_append_box(bm_dark, xf(fx_o, 0.02, 0.494), (0.31, 0.013, 0.013), rm)
            bm_append_box(bm_dark, xf(fx_o, 0.02, 0.497), (0.013, 0.31, 0.013), rm)

        # Chunky Curved Weathered-Bronze Exhaust Ducts looping cleanly into the rooftop!
        for dx_e in (-0.22, +0.22):
            pts_f = [
                xf(dx_e, -0.21, 0.255),
                xf(dx_e, -0.34, 0.255),
                xf(dx_e, -0.395, 0.195),
                xf(dx_e, -0.395, 0.055),
            ]
            bm_append_tube(bm_duct, pts_f, 0.050, segs=8, cap_ends=True)
            bm_append_cyl(bm_dark, xf(dx_e, -0.395, 0.065), 0.064, 0.064, 0.028, rm, segs=8)
        for sx_e in (-1.0, 1.0):
            pts_s = [
                xf(sx_e * 0.36, 0.05, 0.22),
                xf(sx_e * 0.435, 0.05, 0.195),
                xf(sx_e * 0.438, 0.05, 0.045),
            ]
            bm_append_tube(bm_duct, pts_s, 0.042, segs=8, cap_ends=True)

        # Subtle Layered Translucent Rising Steam Vapor Haze Clouds above the active exhaust fans!
        puff_defs = [
            (-0.19,  0.02, 0.540, 0.115, 0.095, 0.026,  18.0 + yaw_h, 11 + idx * 10),
            (-0.15,  0.05, 0.610, 0.140, 0.115, 0.028,  65.0 + yaw_h, 12 + idx * 10),
            (-0.10,  0.08, 0.685, 0.155, 0.125, 0.026, 122.0 + yaw_h, 13 + idx * 10),
            ( 0.19,  0.02, 0.550, 0.108, 0.090, 0.024,  42.0 + yaw_h, 14 + idx * 10),
            ( 0.22,  0.06, 0.630, 0.132, 0.108, 0.026,  98.0 + yaw_h, 15 + idx * 10),
        ]
        for px, py, pz, rx, ry, rz, pyaw, pseed in puff_defs:
            bm_append_steam_cloud_puff(bm_steam, xf(px, py, pz), rx, ry, rz, yaw_deg=pyaw, seed=pseed, segs=12)

    objs.append(bm_to_obj(bm_wall, "HVAC_ConcreteBases", mats["wall"], box_uv_scale=1.5))
    objs.append(bm_to_obj(bm_mid, "HVAC_SteelCabinets", mats["mid_steel"]))
    objs.append(bm_to_obj(bm_dark, "HVAC_DarkShrouds", mats["dark_steel"]))
    objs.append(bm_to_obj(bm_light, "HVAC_FanBlades", mats["light_steel"]))
    objs.append(bm_to_obj(bm_duct, "HVAC_ExhaustDucts", mats["bronze_duct"], smooth=True))
    objs.append(bm_to_obj(bm_cya, "HVAC_LedCyan", mats["neon_cyan"]))
    objs.append(bm_to_obj(bm_amb, "HVAC_LedAmber", mats["neon_amber"]))
    objs.append(bm_to_obj(bm_steam, "HVAC_SteamWisps", mats["steam_wisp"], smooth=True))
    return [o for o in objs if o is not None]


# ---------------------------------------------------------------------------
# 9. 10 Hindering Cover Tiles (Rain-Wet Jersey Barriers, Cargo Crates, Hatches)
# ---------------------------------------------------------------------------

def build_hindering_cover(mats):
    """
    Exact 10 Hindering Cover tiles:
      [(3,1),(4,2),(4,5),(3,6),(7,2),(7,5),(8,1),(8,6),(2,5),(9,2)]
    Crisp high-readability low-profile cover (z <= 0.33 above floor, clustered
    strictly toward tile rim & corners so miniature bases stand cleanly in center!).
    """
    objs = []
    z_gnd = elev_z(0)

    bm_wall = bmesh.new()
    bm_conc = bmesh.new()
    bm_crate = bmesh.new()
    bm_dark = bmesh.new()
    bm_light = bmesh.new()
    bm_cya = bmesh.new()
    bm_amb = bmesh.new()

    def add_jersey_barrier(cx, cy, yaw_deg, length=0.64, height=0.310):
        """Chunky rain-wet concrete rooftop Jersey barrier with lighter concrete coping & end reflector."""
        rm = rot_deg(yaw=yaw_deg)
        bm_append_trap_box(bm_wall, (cx, cy, z_gnd + 0.058), (length, 0.145, 0.116), top_scale_x=0.98, top_scale_y=0.68, rot_mat3=rm)
        bm_append_trap_box(bm_wall, (cx, cy, z_gnd + 0.205), (length - 0.01, 0.098, 0.185), top_scale_x=0.98, top_scale_y=0.64, rot_mat3=rm)
        bm_append_box(bm_conc, (cx, cy, z_gnd + height), (length + 0.01, 0.068, 0.026), rm, bevel=0.005)
        for rx_r in (-length * 0.30, 0.0, length * 0.30):
            p_r = Vector((cx, cy, z_gnd + 0.175)) + rm @ Vector((rx_r, 0.0, 0.0))
            bm_append_box(bm_dark, p_r, (0.028, 0.126, 0.19), rm)
        # Subtle glowing amber end-reflector pips so barriers read crisply against dark rooftops!
        for ex_r in (-length * 0.44, length * 0.44):
            p_e = Vector((cx, cy, z_gnd + 0.275)) + rm @ Vector((ex_r, 0.0, 0.0))
            bm_append_box(bm_amb, p_e, (0.042, 0.096, 0.016), rm)

    def add_bolted_crate_stack(cx, cy, yaw_deg, stacked=True, tag_cyan=True):
        """Chunky bolted industrial steel cargo crate with diagonal X-ribs & bright steel corners (>=14mm steps!)."""
        rm = rot_deg(yaw=yaw_deg)
        sx, sy, sz = 0.190, 0.165, 0.190
        bm_append_box(bm_crate, (cx, cy, z_gnd + sz * 0.5), (sx, sy, sz), rm, bevel=0.008)
        bm_append_box(bm_light, (cx, cy, z_gnd + sz + 0.008), (sx + 0.028, sy + 0.028, 0.016), rm)
        # Bright metallic corner frame struts & cross-brace strap (14mm proud, staggered height!)
        bm_append_box(bm_light, (cx, cy, z_gnd + sz * 0.5), (sx + 0.028, 0.034, sz - 0.028), rm)
        bm_append_box(bm_light, (cx, cy, z_gnd + sz * 0.5), (0.034, sy + 0.028, sz - 0.032), rm)
        tbm = bm_cya if tag_cyan else bm_amb
        bm_append_box(tbm, Vector((cx, cy, z_gnd + 0.115)) + rm @ Vector((0.0, -(sy * 0.5 + 0.022), 0.0)), (0.062, 0.016, 0.026), rm)
        if stacked:
            rm2 = rot_deg(yaw=yaw_deg + 18.0)
            bm_append_box(bm_dark,  (cx, cy, z_gnd + sz + 0.059), (0.118, 0.105, 0.086), rm2, bevel=0.006)
            bm_append_box(bm_light, (cx, cy, z_gnd + sz + 0.059), (0.146, 0.030, 0.058), rm2)

    def add_exhaust_hatch(cx, cy, yaw_deg):
        """Crisp bolted rooftop ventilation / access hatch with bright steel louver slats (z <= 0.16)."""
        rm = rot_deg(yaw=yaw_deg)
        bm_append_box(bm_conc,  (cx, cy, z_gnd + 0.050), (0.24, 0.20, 0.100), rm, bevel=0.008)
        bm_append_box(bm_dark,  (cx, cy, z_gnd + 0.110), (0.20, 0.16, 0.026), rm)
        for lx in (-0.06, -0.02, +0.02, +0.06):
            bm_append_box(bm_light, Vector((cx, cy, z_gnd + 0.131)) + rm @ Vector((lx, 0.0, 0.0)), (0.020, 0.135, 0.016), rm)
        bm_append_box(bm_cya, Vector((cx, cy, z_gnd + 0.070)) + rm @ Vector((0.0, -0.108, 0.0)), (0.042, 0.016, 0.018), rm)

    cover_layouts = [
        (4, 2,  0.424,  0.00,  90.0, "crate", -0.38,  0.38,  16.0),
        (7, 2, -0.424,  0.00,  90.0, "crate",  0.38,  0.38, -16.0),
        (4, 5,  0.424,  0.00,  90.0, "crate", -0.38, -0.38, -14.0),
        (7, 5, -0.424,  0.00,  90.0, "crate",  0.38, -0.38,  14.0),
        (3, 1,  0.00,   0.424,  0.0, "hatch",  0.37, -0.38,   6.0),
        (8, 6,  0.00,  -0.424,  0.0, "hatch", -0.37,  0.38,  -6.0),
        (3, 6,  0.00,  -0.424,  0.0, "crate", -0.38,  0.38,  22.0),
        (8, 1,  0.00,   0.424,  0.0, "crate",  0.38, -0.38, -22.0),
        (2, 5, -0.424,  0.00,  90.0, "hatch",  0.37, -0.38,  10.0),
        (9, 2,  0.424,  0.00,  90.0, "hatch", -0.37,  0.38, -10.0),
    ]

    for i, (gx, gy, bdx, bdy, byaw, aux_kind, adx, ady, ayaw) in enumerate(cover_layouts):
        bx, by = tile_xy(gx, gy, W, H)
        add_jersey_barrier(bx + bdx, by + bdy, byaw, length=0.62, height=0.310)
        if aux_kind == "crate":
            add_bolted_crate_stack(bx + adx, by + ady, ayaw, stacked=True, tag_cyan=(i % 2 == 0))
        else:
            add_exhaust_hatch(bx + adx, by + ady, ayaw)

    objs.append(bm_to_obj(bm_wall, "Cover_JerseyBarriers", mats["wall"], box_uv_scale=1.5))
    objs.append(bm_to_obj(bm_conc, "Cover_ConcreteCaps", mats["concrete_light"]))
    objs.append(bm_to_obj(bm_crate, "Cover_CargoCrates", mats["crate_steel"]))
    objs.append(bm_to_obj(bm_dark, "Cover_DarkHardware", mats["dark_steel"]))
    objs.append(bm_to_obj(bm_light, "Cover_SteelStraps", mats["light_steel"]))
    objs.append(bm_to_obj(bm_cya, "Cover_TagsCyan", mats["neon_cyan"]))
    objs.append(bm_to_obj(bm_amb, "Cover_TagsAmber", mats["neon_amber"]))
    return [o for o in objs if o is not None]


# ---------------------------------------------------------------------------
# Programmatic Tactical Grid & Normal Contract Verification
# ---------------------------------------------------------------------------

def verify_madripoor_contract(objs):
    z_gnd = elev_z(0)
    z_elev = elev_z(1)

    canyon_obj = next((o for o in objs if o.name == "Floor_CanyonAsphalt"), None)
    assert canyon_obj is not None, "Missing Floor_CanyonAsphalt!"
    min_nz = min(p.normal.z for p in canyon_obj.data.polygons)
    assert min_nz > 0.99, f"Floor_CanyonAsphalt has downward/tilted face normal nz={min_nz:.3f}!"

    hind_max_z = -1e9
    hind_min_r = 1e9
    blk_max_off = 0.0
    bb_max_z = -1e9
    bridge_min_clear = 1e9
    pent_min_clear = 1e9

    for o in objs:
        if o.type != "MESH":
            continue
        mw = o.matrix_world
        if o.name.startswith("Cover_"):
            for v in o.data.vertices:
                wp = mw @ v.co
                hind_max_z = max(hind_max_z, wp.z)
                best_r = min(
                    math.hypot(wp.x - tile_xy(gx, gy, W, H)[0], wp.y - tile_xy(gx, gy, W, H)[1])
                    for gx, gy in HINDERING_TILES
                )
                hind_min_r = min(hind_min_r, best_r)

        if o.name.startswith(("Billboards_", "Kiosks_", "HVAC_")):
            tiles_ref = BILLBOARD_TILES if o.name.startswith("Billboards_") else (KIOSK_TILES if o.name.startswith("Kiosks_") else HVAC_TILES)
            for v in o.data.vertices:
                wp = mw @ v.co
                best = min(
                    max(abs(wp.x - tile_xy(gx, gy, W, H)[0]), abs(wp.y - tile_xy(gx, gy, W, H)[1]))
                    for gx, gy in tiles_ref
                )
                blk_max_off = max(blk_max_off, best)
                if o.name.startswith("Billboards_"):
                    bb_max_z = max(bb_max_z, wp.z)

        if o.name.startswith("Bridges_"):
            for v in o.data.vertices:
                wp = mw @ v.co
                if wp.z > z_gnd + 0.015:
                    for gx, gy in BRIDGE_TILES:
                        tx, ty = tile_xy(gx, gy, W, H)
                        d = math.hypot(wp.x - tx, wp.y - ty)
                        if abs(wp.x - tx) < 0.52 and abs(wp.y - ty) < 0.52:
                            bridge_min_clear = min(bridge_min_clear, d)

        if o.name.startswith("Penthouse_") and "Stairs" not in o.name:
            for v in o.data.vertices:
                wp = mw @ v.co
                if wp.z > z_elev + 0.015:
                    for gx, gy in PENTHOUSE_TILES:
                        tx, ty = tile_xy(gx, gy, W, H)
                        d = math.hypot(wp.x - tx, wp.y - ty)
                        if abs(wp.x - tx) < 0.52 and abs(wp.y - ty) < 0.52:
                            pent_min_clear = min(pent_min_clear, d)

    print(f"[QA CHECK] Canyon asphalt min normal.z = {min_nz:.4f} (must be > 0.99)")
    print(f"[QA CHECK] Hindering cover max Z above floor = {hind_max_z - z_gnd:.3f} (<= 0.340), min center r = {hind_min_r:.3f}")
    print(f"[QA CHECK] Blocking landmarks max tile half-extent = {blk_max_off:.3f} (<= 0.498), Billboard max Z = {bb_max_z:.3f} (<= 1.65)")
    print(f"[QA CHECK] Bridge deck min clearance radius = {bridge_min_clear:.3f} (>= 0.420)")
    print(f"[QA CHECK] Penthouse deck min clearance radius = {pent_min_clear:.3f} (>= 0.420)")

    assert (hind_max_z - z_gnd) <= 0.340, f"Hindering too tall: {hind_max_z - z_gnd:.3f}"
    assert hind_min_r >= 0.320, f"Hindering encroaches center: {hind_min_r:.3f}"
    assert blk_max_off <= 0.498, f"Blocking spills outside tile: {blk_max_off:.3f}"
    assert bb_max_z <= 1.650, f"Billboard exceeds 1.65: {bb_max_z:.3f}"
    assert bridge_min_clear >= 0.420, f"Bridge clutter inside r<0.42: {bridge_min_clear:.3f}"
    assert pent_min_clear >= 0.420, f"Penthouse clutter inside r<0.42: {pent_min_clear:.3f}"


def report_mobile_stats(json_path):
    with open(json_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    v_cnt = data["vCount"]
    t_cnt = data["tCount"]
    cols = data["col"]
    mt_counts = {}
    for i in range(3, len(cols), 4):
        mt = cols[i]
        mt_counts[mt] = mt_counts.get(mt, 0) + 1
    print(f"[MOBILE STATS] vCount={v_cnt} (budget <= 30000), tCount={t_cnt}")
    print(f"[MOBILE MAT_TYPES] {dict(sorted(mt_counts.items()))}")
    assert v_cnt <= 30000, f"Mobile vCount {v_cnt} exceeds 30,000 budget!"


# ---------------------------------------------------------------------------
# Main Build + Dual Export + 4-Panel Studio Audit Render
# ---------------------------------------------------------------------------

def build_madripoor_diorama():
    clear_scene()
    mats = build_materials()

    objs = []
    objs.extend(build_rooftop_surface(mats))
    objs.extend(build_neon_street_canyon(mats))
    objs.extend(build_noir_perimeter_frame(mats))
    objs.extend(build_bridges_and_skytram(mats))
    objs.extend(build_penthouse_details_and_stairs(mats))
    objs.extend(build_neon_billboard_towers(mats))
    objs.extend(build_noodle_kiosks(mats))
    objs.extend(build_hvac_units(mats))
    objs.extend(build_hindering_cover(mats))

    verify_madripoor_contract(objs)

    models_dir = r"D:\heroclix\public\models"
    mobile_dir = r"D:\heroclix\blender\mobile_meshes"
    audit_png = r"D:\heroclix\qa-artifacts\diorama_audit\madripoor_audit.png"

    export_diorama_dual(
        "diorama_madripoor",
        objs,
        models_dir,
        mobile_dir,
        mobile_keep_exact_prefixes=(
            "Floor_",
            "Frame_",
            "Canyon_",
            "Bridges_",
            "Penthouse_",
            "Billboards_",
            "Kiosks_",
            "HVAC_",
            "Cover_",
        ),
        mobile_max_verts=30000,
    )

    report_mobile_stats(os.path.join(mobile_dir, "diorama_madripoor.json"))

    glb_path = os.path.join(models_dir, "diorama_madripoor.glb")
    render_diorama_audit_sheet(glb_path, audit_png, W, H, sample_markers=AUDIT_MARKERS)


if __name__ == "__main__":
    build_madripoor_diorama()
