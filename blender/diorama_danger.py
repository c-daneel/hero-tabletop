"""
HERO-TABLETOP — Full-3D Sculpted Tabletop Diorama Board:
X-MANSION DANGER GROUNDS (22x14) — AAA Weathered PBR + Baked AO Edition

Museum-grade X-Men Danger Room holographic combat simulator diorama built
strictly to the diorama_core.py 22x14 tactical square grid contract
(TILE_SIZE=1.0, ELEV_H=0.45) and sculpted 1:1 to the approved concept art:

  - Deep weathered gunmetal PBR floor (`danger_board_albedo/normal/rough/emissive`,
    emission_strength=0.95) with vivid cyan glowing floor grates, crimson target
    rings, and bold yellow-black hazard lanes over a sleek matte-black collector
    plinth (SLAB_BOT_Z = -0.38, South rim <= 0.08m for 100% open sightlines!).
  - Heavy gritty dark-gunmetal industrial bulkhead walls (`shared_gunmetal_armor`
    PBR + baked crevice/ground AO) with architectural steel I-beam pilasters,
    exposed rust-red warning pipes & steel conduits, angled overhead floodlights,
    and 4 GIANT recessed beveled-corner armored bulkhead doors bearing raised
    circular X-Men "X" medallions & glowing cyan overhead status strips!
  - Professor X's iconic cantilevered curved cyan-lit Observation Gallery
    centered on the North wall (by >= 7.08) with sweeping curved tinted cyan
    panoramic glass (alpha=0.56), heavy vertical steel mullions, under-deck
    support girders, curved holographic telemetry console desk, and 3 glowing
    cyan tactical wall screens clearly visible inside!
  - 4 tall open-lattice dark industrial steel corner guard watchtowers
    ((1,3..4),(1,9..10),(20,3..4),(20,9..10)) with 6 corner/mid steel legs,
    crisp diagonal X-bracing struts, industrial metal climbing ladders, perimeter
    steel safety railings (r >= 0.45m clear), and corner floodlight/antenna masts!
  - Twin long grated dark-steel catwalks ((4,4..9) & (17,4..9)) with unmistakable
    safety-yellow industrial pipe handrails (#eab308) and wide sloped ribbed
    steel ramps with yellow handrails at BOTH ends; plus Central 2x2 heavy
    beveled gunmetal Command Stage ((10..11, 6..7)) with 4 broad steel stairs,
    glowing cyan corner deck beacons, and bold yellow-black hazard base trim!
  - 4 recessed square hydraulic floor pits with 3D yellow-black hazard coaming
    curbs, visible steel hydraulic lift pistons, and sculpted deep metallic
    royal-purple & slate-indigo X-Men Sentinel mecha busts ((8,6),(13,7),(2,6),
    (19,7)) with ridged armor chest plates, glowing amber-orange inverted
    triangle reactors, stern metallic faceplates, and fierce optic visors!
  - 10 tall crimson laser emitter pylons ((7,3),(14,3),(7,10),(14,10),(8,7),
    (13,6),(10,3),(11,10),(5,2),(16,11)) with heavy dark gunmetal pedestals,
    caged glowing orange-crimson vertical energy cores (emission=1.55), and
    armored octagonal caps!
  - 24 rim-clustered hindering cover tiles (z <= 0.34m, center r >= 0.285m clear,
    zero Z-fighting >= 12mm): 8 translucent glowing crimson holographic laser
    walls (alpha=0.52, emission=1.45), 8 angled dark-steel pop-up blast shields
    with proud yellow-black hazard top bezels, 4 recessed spinning serrated
    steel sawblade floor traps, and 4 bolted dark gunmetal training crate pairs!
"""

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

ROOT_DIR = os.path.abspath(os.path.join(SCRIPT_DIR, ".."))
SCRIPTS_DIR = os.path.join(ROOT_DIR, "scripts")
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
    apply_board_planar_uv,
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
# Exact 22x14 Tactical Grid Contract (matches src/game/map.ts `danger_room`)
# ---------------------------------------------------------------------------
W = 22
H = 14
TEX_DIR = os.path.join(SCRIPT_DIR, "diorama_tex")

CENTER_PLAT_TILES = [(10, 6), (11, 6), (10, 7), (11, 7)]
WEST_CATWALK_TILES = [(4, 4), (4, 5), (4, 6), (4, 7), (4, 8), (4, 9)]
EAST_CATWALK_TILES = [(17, 4), (17, 5), (17, 6), (17, 7), (17, 8), (17, 9)]
NW_TOWER_TILES = [(1, 3), (1, 4)]
SW_TOWER_TILES = [(1, 9), (1, 10)]
NE_TOWER_TILES = [(20, 3), (20, 4)]
SE_TOWER_TILES = [(20, 9), (20, 10)]

OPEN_FRAME_ELEV_TILES = set(
    WEST_CATWALK_TILES
    + EAST_CATWALK_TILES
    + NW_TOWER_TILES
    + SW_TOWER_TILES
    + NE_TOWER_TILES
    + SE_TOWER_TILES
)
ELEV_TILES = set(CENTER_PLAT_TILES) | OPEN_FRAME_ELEV_TILES

SENTINEL_TILES = [(8, 6), (13, 7), (2, 6), (19, 7)]
LASER_TILES = [
    (7, 3), (14, 3), (7, 10), (14, 10),
    (8, 7), (13, 6),
    (10, 3), (11, 10),
    (5, 2), (16, 11),
]
BLOCKING_TILES = set(SENTINEL_TILES + LASER_TILES)

# 24 Hindering Cover Tiles split across 4 authentic Danger Room archetypes
HOLO_COVER_TILES = [
    (3, 5), (3, 8), (18, 5), (18, 8),
    (6, 5), (6, 8), (15, 5), (15, 8),
]
SHIELD_COVER_TILES = [
    (9, 4), (10, 4), (12, 4),
    (9, 9), (11, 9), (12, 9),
    (7, 6), (14, 7),
]
SAW_COVER_TILES = [(9, 2), (12, 11), (6, 2), (15, 11)]
CRATE_COVER_TILES = [(2, 11), (19, 2), (5, 11), (16, 2)]

HINDERING_TILES = (
    HOLO_COVER_TILES + SHIELD_COVER_TILES + SAW_COVER_TILES + CRATE_COVER_TILES
)

assert len(ELEV_TILES) == 24
assert len(BLOCKING_TILES) == 14
assert len(HINDERING_TILES) == 24 and len(set(HINDERING_TILES)) == 24
assert not (ELEV_TILES & BLOCKING_TILES)
assert not (ELEV_TILES & set(HINDERING_TILES))
assert not (BLOCKING_TILES & set(HINDERING_TILES))


# ---------------------------------------------------------------------------
# Clean Low-Poly Architectural & Hard-Surface BMesh Primitives
# ---------------------------------------------------------------------------

def bm_append_box(bm, center, size, rot_mat3=None, bevel=0.0):
    """Append a closed box (optionally 1-seg chamfered) into bm."""
    tmp = bmesh.new()
    bmesh.ops.create_cube(tmp, size=1.0)
    bmesh.ops.scale(tmp, vec=Vector(size), verts=tmp.verts)
    if bevel > 0.0:
        bmesh.ops.bevel(
            tmp, geom=list(tmp.edges), offset=bevel, segments=1,
            affect="EDGES", clamp_overlap=True,
        )
    rm = rot_mat3.to_4x4() if rot_mat3 is not None else Matrix.Identity(4)
    bmesh.ops.transform(tmp, matrix=Matrix.Translation(Vector(center)) @ rm, verts=tmp.verts)
    bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces)
    vmap = [bm.verts.new(v.co) for v in tmp.verts]
    for f in tmp.faces:
        bm.faces.new([vmap[v.index] for v in f.verts])
    tmp.free()


def bm_append_prism(bm, pts_2d, z_bot, z_top, rot_mat3=None, offset=(0.0, 0.0, 0.0), bevel=0.0):
    """Extrude a CCW 2D polygon [(x,y), ...] from z_bot..z_top as a closed solid."""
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
            affect="EDGES", clamp_overlap=True,
        )
    rm = rot_mat3.to_4x4() if rot_mat3 is not None else Matrix.Identity(4)
    bmesh.ops.transform(tmp, matrix=Matrix.Translation(Vector(offset)) @ rm, verts=tmp.verts)
    bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces)
    vmap = [bm.verts.new(v.co) for v in tmp.verts]
    for f in tmp.faces:
        bm.faces.new([vmap[v.index] for v in f.verts])
    tmp.free()


def bm_append_tapered_prism(bm, pts_bot, pts_top, z_bot, z_top, rot_mat3=None, offset=(0.0, 0.0, 0.0)):
    """Loft a closed tapered prism between matching CCW 2D polygons."""
    tmp = bmesh.new()
    n = len(pts_bot)
    bv = [tmp.verts.new(Vector((px, py, z_bot))) for px, py in pts_bot]
    tv = [tmp.verts.new(Vector((px, py, z_top))) for px, py in pts_top]
    tmp.faces.new(list(reversed(bv)))
    tmp.faces.new(tv)
    for i in range(n):
        ni = (i + 1) % n
        tmp.faces.new((bv[i], bv[ni], tv[ni], tv[i]))
    rm = rot_mat3.to_4x4() if rot_mat3 is not None else Matrix.Identity(4)
    bmesh.ops.transform(tmp, matrix=Matrix.Translation(Vector(offset)) @ rm, verts=tmp.verts)
    bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces)
    vmap = [bm.verts.new(v.co) for v in tmp.verts]
    for f in tmp.faces:
        bm.faces.new([vmap[v.index] for v in f.verts])
    tmp.free()


def bm_append_cyl(bm, center, r1, r2, depth, rot_mat3=None, segs=10, cap_ends=True):
    """Append a closed cylinder/frustum into bm."""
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


def bm_append_ring(bm, center, r_in, r_out, depth, rot_mat3=None, segs=16):
    """Append a closed hollow ring tube centered at local origin along Z (-depth/2..+depth/2)."""
    tmp = bmesh.new()
    hz = depth * 0.5
    rings = []
    for s in range(segs):
        ang = 2.0 * math.pi * s / segs
        ca, sa = math.cos(ang), math.sin(ang)
        loop = [
            tmp.verts.new(Vector((r_in * ca, r_in * sa, -hz))),
            tmp.verts.new(Vector((r_out * ca, r_out * sa, -hz))),
            tmp.verts.new(Vector((r_out * ca, r_out * sa, +hz))),
            tmp.verts.new(Vector((r_in * ca, r_in * sa, +hz))),
        ]
        rings.append(loop)
    for s in range(segs):
        ns = (s + 1) % segs
        l0, l1 = rings[s], rings[ns]
        for k in range(4):
            nk = (k + 1) % 4
            tmp.faces.new((l0[k], l1[k], l1[nk], l0[nk]))
    rm = rot_mat3.to_4x4() if rot_mat3 is not None else Matrix.Identity(4)
    bmesh.ops.transform(tmp, matrix=Matrix.Translation(Vector(center)) @ rm, verts=tmp.verts)
    bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces)
    vmap = [bm.verts.new(v.co) for v in tmp.verts]
    for f in tmp.faces:
        bm.faces.new([vmap[v.index] for v in f.verts])
    tmp.free()


def bm_append_lathe(bm, profile_rz, center, rot_mat3=None, segs=12, scale_xy=(1.0, 1.0)):
    """Append a closed sculpted lathe solid from [(r, z), ...] ordered bottom->top."""
    tmp = bmesh.new()
    sx, sy = scale_xy
    rings = []
    for r, z in profile_rz:
        if r <= 1e-5:
            rings.append([tmp.verts.new(Vector((0.0, 0.0, z)))])
        else:
            loop = []
            for s in range(segs):
                ang = 2.0 * math.pi * s / segs
                loop.append(tmp.verts.new(Vector((r * sx * math.cos(ang), r * sy * math.sin(ang), z))))
            rings.append(loop)

    if len(rings[0]) > 1:
        tmp.faces.new(list(reversed(rings[0])))
    for ri in range(len(rings) - 1):
        r0, r1 = rings[ri], rings[ri + 1]
        if len(r0) == 1 and len(r1) > 1:
            for s in range(segs):
                ns = (s + 1) % segs
                tmp.faces.new((r0[0], r1[ns], r1[s]))
        elif len(r0) > 1 and len(r1) == 1:
            for s in range(segs):
                ns = (s + 1) % segs
                tmp.faces.new((r0[s], r0[ns], r1[0]))
        elif len(r0) > 1 and len(r1) > 1:
            for s in range(segs):
                ns = (s + 1) % segs
                tmp.faces.new((r0[s], r0[ns], r1[ns], r1[s]))
    if len(rings[-1]) > 1:
        tmp.faces.new(rings[-1])

    rm = rot_mat3.to_4x4() if rot_mat3 is not None else Matrix.Identity(4)
    bmesh.ops.transform(tmp, matrix=Matrix.Translation(Vector(center)) @ rm, verts=tmp.verts)
    bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces)
    vmap = [bm.verts.new(v.co) for v in tmp.verts]
    for f in tmp.faces:
        bm.faces.new([vmap[v.index] for v in f.verts])
    tmp.free()


def bm_append_quad(bm, p0, p1, p2, p3):
    """Append a single crisp quad (for double-sided translucent glass/holo panels)."""
    vs = [bm.verts.new(Vector(p)) for p in (p0, p1, p2, p3)]
    bm.faces.new(vs)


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


def bm_to_pbr_obj(
    bm,
    name,
    mat,
    scale=2.2,
    ground_z=0.0,
    smooth=False,
    ao_range=0.40,
    ao_dark=0.38,
    underside_dark=0.30,
    top_lift=0.08,
    tint_srgb=(1.16, 1.18, 1.22),
):
    """Create mesh with PBR material + triplanar box UVs + baked crevice & ground-contact AO."""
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


def bm_to_vcol_obj(
    bm,
    name,
    mat,
    base_hex,
    ground_z=0.0,
    smooth=False,
    ao_range=0.34,
    ao_dark=0.34,
    top_lift=0.10,
    underside_dark=0.28,
):
    """Create mesh with hand-painted miniature vertex-colored AO & crevice shading."""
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


def chamfer_rect_pts(hx, hy, ch):
    """CCW 8-vertex chamfered rectangle centered at (0,0)."""
    return [
        (-hx + ch, -hy), (hx - ch, -hy),
        (hx, -hy + ch), (hx, hy - ch),
        (hx - ch, hy), (-hx + ch, hy),
        (-hx, hy - ch), (-hx, -hy + ch),
    ]


def x_emblem_pts(r=0.305, arm_hw=0.062):
    """Exact 12-vertex non-overlapping CCW 'X' cross polygon centered at (0,0)."""
    s2 = math.sqrt(0.5)
    c = arm_hw / s2
    a = (r - arm_hw) * s2
    b = (r + arm_hw) * s2
    return [
        (0.0, -c),
        (a, -b), (b, -a),
        (c, 0.0),
        (b, a), (a, b),
        (0.0, c),
        (-a, b), (-b, a),
        (-c, 0.0),
        (-b, -a), (-a, -b),
    ]


# ---------------------------------------------------------------------------
# Materials (Weathered PBR + Baked AO + ACES-Filmic Saturated Emissives)
# ---------------------------------------------------------------------------

def build_materials():
    mats = {}

    # 1. Gritty Weathered Gunmetal Board Floor PBR (Albedo + Normal + Roughness + Emissive)
    mats["board"] = make_textured_pbr_mat(
        "Danger_BoardPBR",
        albedo_path=os.path.join(TEX_DIR, "danger_board_albedo.jpg"),
        normal_path=os.path.join(TEX_DIR, "danger_board_normal.png"),
        rough_path=os.path.join(TEX_DIR, "danger_board_rough.jpg"),
        emissive_path=os.path.join(TEX_DIR, "danger_board_emissive.jpg"),
        metallic=0.36,
        roughness=0.46,
        normal_strength=1.08,
        emission_strength=0.95,
        mobile_mat_type=5,
        mobile_hex="#464f5c",
        use_vcol_ao=False,
    )

    # 2. Primary Heavy Gritty Dark-Gunmetal Industrial Armor PBR + Baked AO
    mats["gunmetal"] = load_shared_pbr_mat(
        "Danger_Gunmetal",
        "shared_gunmetal_armor",
        tex_dir=TEX_DIR,
        metallic=0.58,
        roughness=0.48,
        normal_strength=1.15,
        mobile_mat_type=1,
        mobile_hex="#3b434f",
        use_vcol_ao=True,
    )

    # 3. Brushed Weathered Dark Titanium PBR + Baked AO (copings, X-emblems, grated ramps, sawblades)
    mats["titanium"] = load_shared_pbr_mat(
        "Danger_Titanium",
        "shared_titanium_dark",
        tex_dir=TEX_DIR,
        metallic=0.64,
        roughness=0.40,
        normal_strength=1.05,
        mobile_mat_type=1,
        mobile_hex="#5d6775",
        use_vcol_ao=True,
    )

    # 4. Hand-Painted Miniature VCol-AO Materials (zero flat plastic!)
    mats["vcol_matte"] = make_vcol_mat(
        "Danger_VColMatte", roughness=0.76, metallic=0.08, mobile_mat_type=0,
    )
    mats["vcol_yellow"] = make_vcol_mat(
        "Danger_VColYellow", roughness=0.44, metallic=0.06, mobile_mat_type=0,
    )
    mats["vcol_metal"] = make_vcol_mat(
        "Danger_VColMetal", roughness=0.42, metallic=0.56, mobile_mat_type=1,
    )
    mats["vcol_sentinel"] = make_vcol_mat(
        "Danger_VColSentinel", roughness=0.38, metallic=0.55, mobile_mat_type=1,
    )

    # 5. ACES-Filmic Pure Saturated Emissives (strictly 1.15 .. 1.75 — ZERO whiteout!)
    mats["glow_crimson"] = make_diorama_mat(
        "Danger_GlowCrimson", "#ef4444", roughness=0.20,
        emission_hex="#ff1e14", emission_strength=1.55, mobile_mat_type=3,
    )
    mats["glow_amber"] = make_diorama_mat(
        "Danger_GlowAmber", "#f59e0b", roughness=0.20,
        emission_hex="#ff8c00", emission_strength=1.55, mobile_mat_type=3,
    )
    mats["glow_cyan"] = make_diorama_mat(
        "Danger_GlowCyan", "#0ea5e9", roughness=0.20,
        emission_hex="#00c8ff", emission_strength=1.35, mobile_mat_type=3,
    )
    mats["glow_cyan_soft"] = make_diorama_mat(
        "Danger_GlowCyanSoft", "#0ea5e9", roughness=0.22,
        emission_hex="#0ea5e9", emission_strength=1.30, mobile_mat_type=3,
    )
    mats["glow_white"] = make_diorama_mat(
        "Danger_GlowWhite", "#e0f2fe", roughness=0.20,
        emission_hex="#bae6fd", emission_strength=1.65, mobile_mat_type=3,
    )
    mats["glow_green"] = make_diorama_mat(
        "Danger_GlowGreen", "#22c55e", roughness=0.22,
        emission_hex="#16a34a", emission_strength=1.30, mobile_mat_type=3,
    )

    # 6. Translucent Double-Sided Observation Cyan Glass (alpha=0.56)
    mats["obs_glass"] = make_diorama_mat(
        "Danger_ObsGlassCyan", "#0ea5e9", roughness=0.09, metallic=0.06,
        emission_hex="#0ea5e9", emission_strength=0.45, alpha=0.56, mobile_mat_type=4,
    )
    mats["obs_glass"].use_backface_culling = False

    # 7. Translucent Double-Sided Crimson Holographic Forcefield (alpha=0.52, emission=1.45)
    mats["holo_red"] = make_diorama_mat(
        "Danger_HoloRed", "#ef4444", roughness=0.12, metallic=0.0,
        emission_hex="#ef4444", emission_strength=1.45, alpha=0.52, mobile_mat_type=4,
    )
    mats["holo_red"].use_backface_culling = False

    return mats


# ---------------------------------------------------------------------------
# 1. Carved PBR Weathered Gunmetal Board Floor & Elevated Decks (22x14)
# ---------------------------------------------------------------------------

def build_danger_board_floor(mats):
    rng = random.Random(2214)
    tile_specs = {}

    for gy in range(H):
        for gx in range(W):
            is_elev = (gx, gy) in ELEV_TILES
            is_center = (gx, gy) in CENTER_PLAT_TILES
            is_open_elev = (gx, gy) in OPEN_FRAME_ELEV_TILES
            is_pit = (gx, gy) in SENTINEL_TILES

            if is_center:
                base_hex = "#586270"
                delta = rng.uniform(-0.012, 0.014)
                zt = elev_z(1)
                zb = -0.02
            elif is_open_elev:
                base_hex = "#525c69"
                delta = rng.uniform(-0.012, 0.012)
                zt = elev_z(1)
                zb = elev_z(1) - 0.084
            else:
                base_hex = "#1d222a" if is_pit else "#4c5563"
                checker = 0.014 if ((gx + gy) % 2 == 0) else -0.014
                delta = checker + rng.uniform(-0.014, 0.014)
                zt = elev_z(0)
                zb = -0.055

            # Note: `side_srgb` multiplies with `wall_mat` (gunmetal PBR with use_vcol_ao=True),
            # so use high neutral gray (#dce0e6) to get clean vertical top->bottom AO (0.86->0.53)!
            tile_specs[(gx, gy)] = {
                "z_top": zt,
                "z_bot": zb,
                "top_srgb": hex_vary(base_hex, delta=delta),
                "side_srgb": hex_vary("#dce0e6", delta=delta * 0.4),
                "bevel_xy": 0.024 if not is_elev else 0.018,
                "bevel_z": 0.016,
                "shrink": 0.008,
            }

    objs = []
    floor_obj = build_carved_board_surface(
        "Floor_DangerGrid",
        W,
        H,
        tile_specs,
        mat=mats["board"],
        wall_mat=mats["gunmetal"],
        wall_uv_scale=2.0,
    )
    objs.append(floor_obj)

    # Continuous weathered steel floor patches UNDER open-frame catwalks & watchtowers
    bm_under = bmesh.new()
    for (gx, gy) in sorted(OPEN_FRAME_ELEV_TILES):
        bx, by = tile_xy(gx, gy, W, H)
        bm_append_box(bm_under, (bx, by, -0.032), (0.992, 0.992, 0.048))
    under_obj = bm_to_obj(bm_under, "Floor_UnderBridgeDeck", mats["board"])
    apply_board_planar_uv(under_obj, W, H)
    objs.append(under_obj)

    # Dark gunmetal soffit underside caps beneath open-frame elevated decks
    bm_sof = bmesh.new()
    for cx in (-6.5, +6.5):
        bm_append_box(bm_sof, (cx, 0.0, elev_z(1) - 0.084), (0.97, 5.96, 0.018))
    for tx, ty in ((-9.5, +3.0), (-9.5, -3.0), (+9.5, +3.0), (+9.5, -3.0)):
        bm_append_box(bm_sof, (tx, ty, elev_z(1) - 0.084), (0.97, 1.96, 0.018))
    objs.append(bm_to_pbr_obj(bm_sof, "Floor_BridgeSoffits", mats["gunmetal"], scale=2.0, ground_z=0.35))

    # Sealed dark mortar backing underneath panel seam grooves
    bm_m = bmesh.new()
    bm_append_box(bm_m, (0.0, 0.0, -0.056), (W + 0.06, H + 0.06, 0.048))
    objs.append(bm_to_vcol_obj(bm_m, "Floor_MortarBack", mats["vcol_matte"], "#161a21", ground_z=-0.08))
    return objs


# ---------------------------------------------------------------------------
# 2. Matte-Black Collector Plinth + Heavy Gritty Dark-Gunmetal Bulkhead Walls
#    + I-Beam Pilasters + Exposed Warning Pipes + Overhead Floodlights
# ---------------------------------------------------------------------------

def build_chamber_walls_and_plinth(mats):
    """
    Heavy industrial dark-gunmetal Danger Room bulkhead walls enclosing North
    (by > 7.06), West (bx < -11.06), and East (bx > +11.06), stepping down cleanly
    toward a low open South front rim (z <= 0.07m) atop a sleek matte-black
    collector plinth (SLAB_BOT_Z = -0.38).
    """
    objs = []
    hw = W * 0.5   # 11.0
    hh = H * 0.5   #  7.0

    ox = hw + 0.80      # 11.80
    oy_n = hh + 0.92    # +7.92
    oy_s = hh + 0.36    # -7.36

    # --- A. Sleek Matte-Black Collector Base Plinth (SLAB_BOT_Z = -0.38) ---
    bm_plinth = bmesh.new()
    # Main sleek matte-black tabletop slab slightly proud at bottom for museum bevel
    bm_append_box(
        bm_plinth,
        (0.0, (oy_n - oy_s) * 0.5, (SLAB_BOT_Z - 0.055) * 0.5),
        (ox * 2.0 + 0.06, oy_n + oy_s + 0.06, -0.055 - SLAB_BOT_Z),
        bevel=0.018,
    )
    # Rear North plinth extension directly beneath Professor X Observation Gallery
    bm_append_box(
        bm_plinth,
        (0.0, 8.40, (SLAB_BOT_Z - 0.055) * 0.5),
        (5.84, 0.96, -0.055 - SLAB_BOT_Z),
        bevel=0.016,
    )
    objs.append(bm_to_vcol_obj(
        bm_plinth, "Frame_CollectorPlinth", mats["vcol_matte"], "#13161b",
        ground_z=SLAB_BOT_Z, ao_range=0.14, ao_dark=0.22, top_lift=0.04,
    ))

    bm_gun = bmesh.new()
    bm_tit = bmesh.new()
    bm_dark = bmesh.new()
    bm_redpipe = bmesh.new()
    bm_conduit = bmesh.new()
    bm_white = bmesh.new()

    # Perimeter gunmetal floor apron strictly outside |bx| > 11.02 / |by| > 7.02
    bm_append_box(bm_gun, (0.0, -(hh + 0.185), -0.024), (ox * 2.0 - 0.02, 0.35, 0.088), bevel=0.010)
    bm_append_box(bm_gun, (0.0, +(hh + 0.465), -0.024), (ox * 2.0 - 0.02, 0.91, 0.088), bevel=0.010)
    bm_append_box(bm_gun, (-(hw + 0.405), 0.0, -0.024), (0.79, H + 0.02, 0.088), bevel=0.010)
    bm_append_box(bm_gun, (+(hw + 0.405), 0.0, -0.024), (0.79, H + 0.02, 0.088), bevel=0.010)
    # Low crisp South front edge curb trim (z_top = +0.052 <= 0.10!)
    bm_append_box(bm_dark, (0.0, -(hh + 0.26), +0.034), (ox * 2.0 - 0.08, 0.12, 0.036))

    # --- B. Heavy Gritty North Bulkhead Wall (by in [7.48 .. 7.90], z = 0.01 .. 1.54) ---
    z_w0 = 0.01
    z_w_hi = 1.54
    h_hi = z_w_hi - z_w0
    zc_hi = (z_w0 + z_w_hi) * 0.5

    bm_append_box(bm_gun, (0.0, 7.69, zc_hi), (ox * 2.0 - 0.04, 0.42, h_hi))
    for sx in (-1.0, 1.0):
        # Heavy top armored coping beam outside ObsRoom (|bx| in 2.72 .. 11.78 -> len 9.06, center 7.25)
        bm_append_box(bm_tit, (sx * 7.25, 7.69, z_w_hi + 0.040), (9.06, 0.50, 0.080), bevel=0.010)
        # Upper cornice shadow channel & lower armored baseboard skirt (>= 18mm proud)
        bm_append_box(bm_dark, (sx * 7.25, 7.452, z_w_hi - 0.10), (8.98, 0.068, 0.100))
        bm_append_box(bm_dark, (sx * 7.25, 7.456, 0.105), (8.98, 0.064, 0.185))
        # Mid-height riveted horizontal armor belt
        bm_append_box(bm_tit, (sx * 9.90, 7.460, 0.78), (2.70, 0.044, 0.065))

    # --- C. Stepped Cutaway West & East Bulkhead Walls (Concept-Art Silhouette!) ---
    ew_sections = [
        (-1.65, +7.48, 1.54),
        (-5.15, -1.65, 1.04),
        (-7.20, -5.15, 0.56),
    ]
    for sx in (-1.0, 1.0):
        xw = sx * 11.58
        xw_in = sx * 11.342
        for y0, y1, zt in ew_sections:
            yc = (y0 + y1) * 0.5
            yl = y1 - y0
            zh = zt - z_w0
            zc = (z_w0 + zt) * 0.5
            bm_append_box(bm_gun, (xw, yc, zc), (0.42, yl, zh))
            bm_append_box(bm_tit, (xw, yc, zt + 0.040), (0.50, yl - 0.02, 0.080), bevel=0.010)
            if zt >= 0.96:
                bm_append_box(bm_dark, (xw_in, yc, zt - 0.10), (0.068, yl - 0.08, 0.100))
            bm_append_box(bm_dark, (xw_in, yc, 0.105), (0.064, yl - 0.06, 0.185))
        # Crisp beveled front end-cap at South-West / South-East wall termination
        bm_append_box(bm_dark, (xw, -7.23, 0.295), (0.48, 0.10, 0.59))

    # --- D. Thick Structural I-Beam Buttress Piers (North, West, East) ---
    def add_ibeam_pilaster(px, py, zt, face_axis="Y", inward_sign=-1.0):
        zh = zt - z_w0 + 0.04
        zc = z_w0 + zh * 0.5
        if face_axis == "Y":
            # Main pier body + projecting inner I-beam flange + beveled top capital + floor gusset
            bm_append_box(bm_gun, (px, py, zc), (0.48, 0.56, zh), bevel=0.014)
            bm_append_box(bm_dark, (px, py + inward_sign * 0.295, zc), (0.20, 0.06, zh - 0.12))
            bm_append_box(bm_tit, (px, py + inward_sign * 0.335, zc), (0.36, 0.036, zh - 0.14))
            bm_append_box(bm_tit, (px, py, zt + 0.086), (0.54, 0.64, 0.082), bevel=0.010)
            bm_append_box(bm_dark, (px, py + inward_sign * 0.33, 0.16), (0.46, 0.085, 0.30))
        else:
            bm_append_box(bm_gun, (px, py, zc), (0.56, 0.48, zh), bevel=0.014)
            bm_append_box(bm_dark, (px + inward_sign * 0.295, py, zc), (0.06, 0.20, zh - 0.12))
            bm_append_box(bm_tit, (px + inward_sign * 0.335, py, zc), (0.036, 0.36, zh - 0.14))
            bm_append_box(bm_tit, (px, py, zt + 0.086), (0.64, 0.54, 0.082), bevel=0.010)
            bm_append_box(bm_dark, (px + inward_sign * 0.33, py, 0.16), (0.085, 0.46, 0.30))

    for px in (-11.40, -8.35, -3.55, +3.55, +8.35, +11.40):
        add_ibeam_pilaster(px, 7.64, z_w_hi, face_axis="Y", inward_sign=-1.0)

    for sx in (-1.0, 1.0):
        for py, zt in ((+4.55, 1.54), (-1.65, 1.54), (-5.15, 1.04)):
            add_ibeam_pilaster(sx * 11.53, py, zt, face_axis="X", inward_sign=-sx)

    # --- E. Exposed Rust-Red Warning Pipes & Vertical Steel Conduits ---
    for sx in (-1.0, 1.0):
        # Horizontal rust-red warning pipes & dark steel conduits along North corner bays
        bm_append_cyl(bm_redpipe, (sx * 9.88, 7.42, 0.30), 0.032, 0.032, 2.48, rot_deg(roll=90.0), segs=8)
        bm_append_cyl(bm_conduit, (sx * 9.88, 7.42, 0.42), 0.026, 0.026, 2.48, rot_deg(roll=90.0), segs=8)
        bm_append_cyl(bm_redpipe, (sx * 3.12, 7.42, 0.34), 0.030, 0.030, 0.56, rot_deg(roll=90.0), segs=8)
        # Vertical twin conduits flanking North X-blast doors
        for dx_off in (-1.30, +1.30):
            bm_append_cyl(bm_conduit, (sx * 5.95 + dx_off, 7.42, 0.72), 0.026, 0.026, 1.24, None, segs=8)
            bm_append_cyl(bm_redpipe, (sx * 5.95 + dx_off * 1.06, 7.42, 0.64), 0.022, 0.022, 1.08, None, segs=8)
        # West & East exposed warning pipe runs & vertical conduits
        bm_append_cyl(bm_redpipe, (sx * 11.31, 6.00, 0.30), 0.032, 0.032, 2.42, rot_deg(pitch=90.0), segs=8)
        bm_append_cyl(bm_conduit, (sx * 11.31, 6.00, 0.42), 0.026, 0.026, 2.42, rot_deg(pitch=90.0), segs=8)
        bm_append_cyl(bm_redpipe, (sx * 11.31, -3.40, 0.30), 0.030, 0.030, 2.90, rot_deg(pitch=90.0), segs=8)
        bm_append_cyl(bm_conduit, (sx * 11.31, -3.40, 0.42), 0.024, 0.024, 2.90, rot_deg(pitch=90.0), segs=8)
        for dy_off in (-1.32, +1.32):
            bm_append_cyl(bm_conduit, (sx * 11.31, 1.40 + dy_off, 0.72), 0.026, 0.026, 1.24, None, segs=8)

    # --- F. Angled Industrial Overhead Floodlights along North, West & East Cornices ---
    def add_floodlight(pos, yaw_deg):
        rm = rot_deg(yaw=yaw_deg)
        # Articulated steel wall bracket + angled dark floodlight hood + glowing white LED lens
        bm_append_box(bm_dark, pos, (0.085, 0.16, 0.075), rm)
        lamp_off = rm @ Vector((0.0, -0.105, -0.070))
        rm_tilt = rm @ rot_deg(pitch=40.0)
        bm_append_box(bm_dark, Vector(pos) + lamp_off, (0.175, 0.135, 0.105), rm_tilt)
        lens_off = rm @ Vector((0.0, -0.162, -0.114))
        bm_append_box(bm_white, Vector(pos) + lens_off, (0.140, 0.024, 0.072), rm_tilt)

    for lx in (-10.0, -7.45, -4.45, +4.45, +7.45, +10.0):
        add_floodlight((lx, 7.41, 1.38), 0.0)
    for ly in (+6.10, +3.10, -0.25, -3.40):
        z_l = 1.38 if ly > -1.65 else 0.90
        add_floodlight((-11.30, ly, z_l), +90.0)
        add_floodlight((+11.30, ly, z_l), -90.0)

    objs.append(bm_to_pbr_obj(bm_gun, "Walls_ChamberGunmetal", mats["gunmetal"], scale=2.2, ground_z=0.0, ao_dark=0.42))
    objs.append(bm_to_pbr_obj(bm_tit, "Walls_TitaniumCoping", mats["titanium"], scale=2.0, ground_z=0.0, ao_dark=0.34))
    objs.append(bm_to_vcol_obj(bm_dark, "Walls_DarkHardware", mats["vcol_metal"], "#262c35", ground_z=0.0))
    objs.append(bm_to_vcol_obj(bm_redpipe, "Walls_RedWarningPipes", mats["vcol_metal"], "#842e24", ground_z=0.0))
    objs.append(bm_to_vcol_obj(bm_conduit, "Walls_SteelConduits", mats["vcol_metal"], "#444e5c", ground_z=0.0))
    objs.append(bm_to_obj(bm_white, "Walls_FloodlightsGlow", mats["glow_white"]))
    return objs


# ---------------------------------------------------------------------------
# 3. Professor X's Iconic Curved Cyan-Lit Observation Gallery (North Center)
# ---------------------------------------------------------------------------

def build_observation_control_room(mats):
    """
    Heavy cantilevered dark-gunmetal armored observation deck overhanging the
    North wall (bx in [-2.68..+2.68], by >= 7.08, soaring to z = 2.24m):
      - Heavy under-deck support girders & recessed dark structural bay
      - Sweeping curved panoramic tinted cyan window (alpha=0.56) with heavy
        vertical dark-steel mullions
      - Richly visible cyan-lit interior telemetry studio: curved control
        console desk with glowing touchscreens, 3 large glowing cyan telemetry
        wall screens (#0ea5e9, emission=1.30), cyan cove studio light, and
        Professor X hover-chair command podium!
    """
    objs = []
    bm_gun = bmesh.new()
    bm_tit = bmesh.new()
    bm_dark = bmesh.new()
    bm_cyan = bmesh.new()
    bm_cyan_soft = bmesh.new()
    bm_glass = bmesh.new()

    n_arc = 12
    half_w = 2.62
    y_back_out = 8.80

    def front_arc_pt(t, inset=0.0):
        # Sweeps smoothly forward from North wall (7.64 -> front bow at 7.12 > 7.08!)
        x = t * (half_w - inset)
        y = (7.120 + inset) + 0.520 * (abs(t) ** 2.25)
        return (x, y)

    arc_ts = [-1.0 + 2.0 * i / n_arc for i in range(n_arc + 1)]
    outer_arc = [front_arc_pt(t, inset=0.0) for t in arc_ts]
    inner_arc = [front_arc_pt(t, inset=0.18) for t in arc_ts]

    # --- A. Heavy Under-Deck Support Girders & Armored Recessed Under-Wall ---
    bm_append_box(bm_gun, (0.0, 7.62, 0.48), (5.20, 0.34, 0.94))
    for bx_b in (-2.15, -1.08, 0.0, +1.08, +2.15):
        t_b = bx_b / half_w
        _, yf = front_arc_pt(t_b, inset=0.06)
        span_y = max(0.18, 7.54 - yf)
        # Heavy angled under-deck cantilevered steel support girder
        bm_append_box(
            bm_dark,
            (bx_b, (yf + 7.54) * 0.5, 0.72),
            (0.14, span_y, 0.44),
            rot_deg(pitch=-30.0),
        )
        # Vertical lower support column tying girder down to floor apron
        bm_append_box(bm_gun, (bx_b, 7.42, 0.38), (0.18, 0.16, 0.74))
    # Subtle under-deck cyan soffit accent light bar (recessed behind front lip)
    bm_append_box(bm_cyan_soft, (0.0, 7.24, 0.93), (2.40, 0.048, 0.032))

    # --- B. Heavy Cantilevered Curved Gunmetal Balcony Belly (z = 0.95 .. 1.24) ---
    deck_poly = list(outer_arc) + [(half_w, y_back_out), (-half_w, y_back_out)]
    bm_append_prism(bm_gun, deck_poly, 0.95, 1.24, bevel=0.016)

    # Curved titanium exterior armor fascia bands framing the panoramic glass
    for i in range(n_arc):
        p0 = Vector((outer_arc[i][0], outer_arc[i][1], 0.0))
        p1 = Vector((outer_arc[i + 1][0], outer_arc[i + 1][1], 0.0))
        d = p1 - p0
        seg_len = d.length + 0.018
        mid = (p0 + p1) * 0.5
        yaw = math.degrees(math.atan2(d.y, d.x))
        rm = rot_deg(yaw=yaw)
        out_n = Vector((d.y, -d.x, 0.0)).normalized()
        for bz, bh in ((0.98, 0.046), (1.22, 0.052), (1.96, 0.060)):
            c = mid + out_n * 0.018
            bm_append_box(bm_tit, (c.x, c.y, bz), (seg_len, 0.046, bh), rm)

    # --- C. Sweeping Curved Panoramic Tinted Cyan Glass + Heavy Vertical Steel Mullions ---
    z_g0 = 1.25
    z_g1 = 1.94
    for i in range(n_arc):
        x0, y0 = outer_arc[i]
        x1, y1 = outer_arc[i + 1]
        v0 = Vector((x0, y0, 0.0))
        v1 = Vector((x1, y1, 0.0))
        d = v1 - v0
        in_n = Vector((-d.y, d.x, 0.0)).normalized()
        g0 = v0 + in_n * 0.050
        g1 = v1 + in_n * 0.050
        bm_append_quad(
            bm_glass,
            (g0.x, g0.y, z_g0),
            (g1.x, g1.y, z_g0),
            (g1.x, g1.y, z_g1),
            (g0.x, g0.y, z_g1),
        )
        if i in (0, 2, 4, 6, 8, 10):
            bm_append_box(bm_dark, (x0, y0 + 0.024, (z_g0 + z_g1) * 0.5), (0.074, 0.088, z_g1 - z_g0 + 0.04))
    xe, ye = outer_arc[-1]
    bm_append_box(bm_dark, (xe, ye + 0.024, (z_g0 + z_g1) * 0.5), (0.074, 0.088, z_g1 - z_g0 + 0.04))

    # --- D. Heavy Cutaway Upper Armored Hull Walls & Parapet (z = 1.24 .. 2.22) ---
    bm_append_box(bm_gun, (0.0, 8.63, 1.71), (half_w * 2.0 + 0.10, 0.34, 0.96))
    bm_append_box(bm_tit, (0.0, 8.63, 2.225), (half_w * 2.0 + 0.16, 0.40, 0.076), bevel=0.010)
    # Exterior vertical rear armor buttress ribs on back wall (sharp from TR back 3/4 view!)
    for rx in (-2.05, -0.72, +0.72, +2.05):
        bm_append_box(bm_dark, (rx, 8.83, 1.46), (0.20, 0.08, 1.38))
    for sx in (-1.0, 1.0):
        bm_append_box(bm_gun, (sx * (half_w - 0.12), 8.05, 1.71), (0.32, 0.90, 0.96))
        bm_append_box(bm_tit, (sx * (half_w - 0.12), 8.05, 2.225), (0.38, 0.94, 0.076), bevel=0.010)

    # Top curved cornice lintel beam bridging cleanly over the panoramic window (z = 1.94 .. 2.22)
    for i in range(n_arc):
        p0 = Vector((outer_arc[i][0], outer_arc[i][1], 0.0))
        p1 = Vector((outer_arc[i + 1][0], outer_arc[i + 1][1], 0.0))
        d = p1 - p0
        seg_len = d.length + 0.022
        mid = (p0 + p1) * 0.5
        yaw = math.degrees(math.atan2(d.y, d.x))
        rm = rot_deg(yaw=yaw)
        in_n = Vector((-d.y, d.x, 0.0)).normalized()
        c = mid + in_n * 0.090
        bm_append_box(bm_gun, (c.x, c.y, 2.055), (seg_len, 0.24, 0.21), rm)
        bm_append_box(bm_tit, (c.x, c.y, 2.192), (seg_len, 0.28, 0.064), rm)

    # --- E. Glowing Cyan-Lit Interior Telemetry Studio, Curved Console & Monitors ---
    # Dark steel control room floor deck
    bm_append_box(bm_dark, (0.0, 7.92, 1.255), (4.66, 1.12, 0.028))

    # Sweeping curved holographic telemetry console desk behind panoramic glass
    for i in range(1, n_arc - 1):
        p0 = Vector((inner_arc[i][0], inner_arc[i][1], 0.0))
        p1 = Vector((inner_arc[i + 1][0], inner_arc[i + 1][1], 0.0))
        d = p1 - p0
        seg_len = d.length + 0.014
        mid = (p0 + p1) * 0.5
        yaw = math.degrees(math.atan2(d.y, d.x))
        rm = rot_deg(yaw=yaw)
        in_n = Vector((-d.y, d.x, 0.0)).normalized()
        desk_c = mid + in_n * 0.19
        bm_append_box(bm_dark, (desk_c.x, desk_c.y, 1.39), (seg_len, 0.26, 0.26), rm)
        # Angled glowing cyan holographic telemetry touchscreen cleanly proud of console top
        scr_c = mid + in_n * 0.175
        bm_append_box(bm_cyan, (scr_c.x, scr_c.y, 1.545), (seg_len * 0.82, 0.17, 0.040), rm @ rot_deg(pitch=-26.0))

    # 3 Huge Glowing Cyan Holographic Telemetry Monitors mounted on back interior wall (by = 8.44)
    for mx, mw, mh in ((0.0, 1.66, 0.56), (-1.48, 0.92, 0.46), (+1.48, 0.92, 0.46)):
        # Dark steel monitor frame housing
        bm_append_box(bm_dark, (mx, 8.435, 1.72), (mw + 0.14, 0.064, mh + 0.10))
        # Glowing cyan telemetry screen face (18mm proud of frame center -> clear front face!)
        bm_append_box(bm_cyan_soft, (mx, 8.392, 1.72), (mw, 0.024, mh))
        # Crisp dark telemetry crosshair bars (18mm proud of screen face -> ZERO Z-fighting!)
        bm_append_box(bm_dark, (mx, 8.368, 1.72), (mw * 0.94, 0.016, 0.024))
        bm_append_box(bm_dark, (mx, 8.368, 1.72), (0.024, 0.016, mh * 0.92))

    # Glowing cyan overhead interior studio cove strip lighting the control bay
    bm_append_box(bm_cyan_soft, (0.0, 8.38, 2.08), (4.40, 0.055, 0.042))
    # Twin side telemetry console panels on interior East/West booth walls
    for sx in (-1.0, 1.0):
        bm_append_box(bm_dark, (sx * 2.30, 8.05, 1.68), (0.06, 0.64, 0.46))
        bm_append_box(bm_cyan, (sx * 2.255, 8.05, 1.68), (0.022, 0.52, 0.34))

    # Professor X Hover-Chair Command Podium centered inside the gallery
    bm_append_cyl(bm_tit, (0.0, 7.98, 1.34), 0.24, 0.20, 0.15, None, segs=10)
    bm_append_box(bm_dark, (0.0, 8.02, 1.52), (0.36, 0.24, 0.30))

    objs.append(bm_to_pbr_obj(bm_gun, "ObsRoom_GunmetalHull", mats["gunmetal"], scale=2.0, ground_z=0.0))
    objs.append(bm_to_pbr_obj(bm_tit, "ObsRoom_TitaniumTrim", mats["titanium"], scale=2.0, ground_z=0.95))
    objs.append(bm_to_vcol_obj(bm_dark, "ObsRoom_DarkFrames", mats["vcol_metal"], "#232932", ground_z=0.95))
    objs.append(bm_to_obj(bm_cyan, "ObsRoom_ConsoleGlow", mats["glow_cyan"]))
    objs.append(bm_to_obj(bm_cyan_soft, "ObsRoom_StudioScreensGlow", mats["glow_cyan_soft"]))
    objs.append(bm_to_obj(bm_glass, "ObsRoom_CyanGlass", mats["obs_glass"]))
    return objs


# ---------------------------------------------------------------------------
# 4. 4 Giant Recessed Beveled Circular "X" Armored Bulkhead Blast Doors
# ---------------------------------------------------------------------------

def build_x_blast_doors(mats):
    """
    4 massive recessed beveled armored bulkhead blast doors bearing the iconic
    raised circular X-Men 'X' medallion, 45-deg chamfered upper airlock corners,
    glowing cyan overhead door status strips, and side security consoles!
    """
    objs = []
    bm_gun = bmesh.new()
    bm_tit = bmesh.new()
    bm_dark = bmesh.new()
    bm_cyan = bmesh.new()
    bm_green = bmesh.new()
    bm_red = bmesh.new()
    bm_hy = bmesh.new()
    bm_hb = bmesh.new()

    x_pts = x_emblem_pts(r=0.310, arm_hw=0.064)

    def add_blast_door(center_xy, face_yaw_deg):
        rm = rot_deg(yaw=face_yaw_deg)
        base_v = Vector((center_xy[0], center_xy[1], 0.0))

        def to_w(lx, ly, lz):
            return base_v + (rm @ Vector((lx, ly, lz)))

        # 1. Heavy Beveled Armored Bulkhead Surround Frame (width 2.12m, height 1.28m)
        for sx in (-1.0, 1.0):
            bm_append_box(bm_gun, to_w(sx * 0.94, -0.060, 0.64), (0.24, 0.14, 1.28), rm, bevel=0.014)
            # 45-degree chamfered upper corner gusset blocks (concept-art octagonal airlock frame!)
            bm_append_box(
                bm_gun, to_w(sx * 0.72, -0.060, 1.02), (0.30, 0.13, 0.18),
                rm @ rot_deg(roll=sx * -45.0),
            )
        bm_append_box(bm_gun, to_w(0.0, -0.060, 1.19), (2.14, 0.15, 0.20), rm, bevel=0.014)

        # Crisp Glowing Cyan Overhead Door Status Strip housed in dark armored bezel
        bm_append_box(bm_dark, to_w(0.0, -0.115, 1.32), (0.76, 0.105, 0.095), rm)
        bm_append_box(bm_cyan, to_w(0.0, -0.175, 1.32), (0.60, 0.024, 0.048), rm)

        # 2. Recessed Dark Cavity + Twin Heavy Weathered Blast Door Leaves (zero Z-fighting >= 16mm!)
        bm_append_box(bm_dark, to_w(0.0, -0.014, 0.58), (1.68, 0.024, 1.08), rm)
        for sx in (-1.0, 1.0):
            bm_append_box(bm_gun, to_w(sx * 0.42, -0.042, 0.58), (0.78, 0.036, 1.04), rm, bevel=0.008)
            # Recessed dark armor horizontal ribs stepped cleanly proud (+20mm)
            bm_append_box(bm_tit, to_w(sx * 0.56, -0.068, 0.87), (0.34, 0.020, 0.064), rm)
            bm_append_box(bm_tit, to_w(sx * 0.56, -0.068, 0.29), (0.34, 0.020, 0.064), rm)
            bm_append_box(bm_dark, to_w(sx * 0.58, -0.064, 0.58), (0.28, 0.016, 0.044), rm)

        # 3. GIANT Raised Circular Embossed X-Men "X" Medallion (clean 16mm+ relief steps!)
        rm_disc = rm @ rot_deg(pitch=90.0)
        bm_append_cyl(bm_dark, to_w(0.0, -0.072, 0.59), 0.390, 0.390, 0.028, rm_disc, segs=16)
        bm_append_ring(bm_tit, to_w(0.0, -0.094, 0.59), 0.295, 0.398, 0.036, rm_disc, segs=16)
        bm_append_prism(
            bm_tit, x_pts, -0.022, +0.022,
            rot_mat3=rm_disc, offset=to_w(0.0, -0.102, 0.59),
        )

        # 4. Side Security Access Keypad Console with Green/Red Status LEDs
        bm_append_box(bm_dark, to_w(-1.18, -0.028, 0.56), (0.16, 0.052, 0.28), rm)
        bm_append_box(bm_green, to_w(-1.18, -0.062, 0.62), (0.078, 0.018, 0.048), rm)
        bm_append_box(bm_red, to_w(-1.18, -0.062, 0.51), (0.078, 0.018, 0.048), rm)

        # 5. Industrial Hazard Threshold Sill Plate (stepped alternating yellow/black blocks!)
        bm_append_box(bm_hb, to_w(0.0, -0.120, 0.024), (1.76, 0.115, 0.024), rm)
        for k in (-3, -2, -1, 0, 1, 2, 3):
            bm_append_box(bm_hy, to_w(k * 0.23, -0.120, 0.042), (0.11, 0.095, 0.016), rm)

    add_blast_door((-5.95, 7.48), 0.0)
    add_blast_door((+5.95, 7.48), 0.0)
    add_blast_door((-11.37, +1.40), +90.0)
    add_blast_door((+11.37, +1.40), -90.0)

    objs.append(bm_to_pbr_obj(bm_gun, "Doors_GunmetalBulkhead", mats["gunmetal"], scale=1.8, ground_z=0.0))
    objs.append(bm_to_pbr_obj(bm_tit, "Doors_XMedallions", mats["titanium"], scale=1.6, ground_z=0.0))
    objs.append(bm_to_vcol_obj(bm_dark, "Doors_DarkCavities", mats["vcol_metal"], "#20252e", ground_z=0.0))
    objs.append(bm_to_obj(bm_cyan, "Doors_StatusCyan", mats["glow_cyan"]))
    objs.append(bm_to_obj(bm_green, "Doors_KeypadGreen", mats["glow_green"]))
    objs.append(bm_to_obj(bm_red, "Doors_KeypadRed", mats["glow_crimson"]))
    objs.append(bm_to_vcol_obj(bm_hy, "Doors_HazardYellow", mats["vcol_yellow"], "#eab308", ground_z=0.0))
    objs.append(bm_to_vcol_obj(bm_hb, "Doors_HazardBlack", mats["vcol_matte"], "#16191f", ground_z=0.0))
    return objs


# ---------------------------------------------------------------------------
# 5. Central 2x2 Armored Command Stage + Twin Long Yellow-Railed Catwalks
#    + 4 Tall Open-Lattice Dark Steel Corner Guard Watchtowers
# ---------------------------------------------------------------------------

def build_elevated_structures(mats):
    """
    - Central 2x2 Armored Command Stage ((10..11, 6..7)): heavy dark beveled
      gunmetal deck, 4 broad steel staircases, glowing cyan corner deck beacons,
      and bold 3D yellow-black hazard perimeter corner trim.
    - Twin 6-Tile Grated Dark-Steel Catwalks ((4,4..9) & (17,4..9)): elevated on
      dark structural steel stanchions with unmistakable safety-yellow industrial
      pipe handrails (#eab308) along BOTH flanks & wide sloped yellow-railed
      ribbed steel ramps descending cleanly at BOTH ends!
    - 4 Tall Open-Lattice Dark-Steel Corner Guard Watchtowers ((1,3..4),(1,9..10),
      (20,3..4),(20,9..10)): 6 steel legs, diagonal X-bracing struts on all open
      sides, industrial metal climbing ladders, outer steel safety railings
      (r >= 0.455m clear), and slim overhead floodlight/antenna masts!
    """
    objs = []
    z_gnd = elev_z(0)   # -0.008
    z_deck = elev_z(1)  # +0.442

    bm_gun = bmesh.new()
    bm_tit = bmesh.new()
    bm_dark = bmesh.new()
    bm_yellow = bmesh.new()
    bm_hb = bmesh.new()
    bm_cyan = bmesh.new()
    bm_white = bmesh.new()

    # =========================================================================
    # A. CENTRAL 2x2 ARMORED COMMAND STAGE ((10..11, 6..7))
    # =========================================================================
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            # Heavy chamfered gunmetal corner armored pier skirts
            bm_append_box(bm_gun, (sx * 0.96, sy * 0.96, 0.21), (0.30, 0.30, 0.43), bevel=0.022)
            bm_append_box(bm_tit, (sx * 0.98, sy * 0.98, 0.410), (0.24, 0.24, 0.042))
            # Crisp glowing cyan corner deck beacon lights (top corner pads + side bevel strips!)
            bm_append_box(bm_cyan, (sx * 0.94, sy * 0.94, 0.440), (0.11, 0.11, 0.018))
            bm_append_box(bm_cyan, (sx * 1.115, sy * 0.72, 0.360), (0.024, 0.24, 0.036))
            bm_append_box(bm_cyan, (sx * 0.72, sy * 1.115, 0.360), (0.24, 0.024, 0.036))
            # Bold 3D yellow-black hazard corner base blocks (stepped >= 14mm proud!)
            bm_append_box(bm_hb, (sx * 1.08, sy * 1.08, 0.036), (0.32, 0.32, 0.072))
            bm_append_box(bm_yellow, (sx * 1.08, sy * 1.08, 0.080), (0.22, 0.22, 0.018))

    for s in (-1.0, 1.0):
        bm_append_box(bm_tit, (0.0, s * 1.028, 0.396), (1.76, 0.056, 0.060))
        bm_append_box(bm_tit, (s * 1.028, 0.0, 0.396), (0.056, 1.76, 0.060))
        bm_append_box(bm_dark, (0.0, s * 1.045, 0.048), (1.82, 0.080, 0.096))
        bm_append_box(bm_dark, (s * 1.045, 0.0, 0.048), (0.080, 1.82, 0.096))

    # 4 Broad Steel Staircases descending N/S/W/E from Central Command Stage
    stair_objs = []
    stair_objs.extend(build_sculpted_staircase(
        "Elev_CenterStairN", 0.0, +1.20, z_gnd, z_deck, "-Y",
        width=0.84, mat=mats["titanium"], steps=5, run=0.40, side_curbs=True, curb_mat=mats["gunmetal"],
    ))
    stair_objs.extend(build_sculpted_staircase(
        "Elev_CenterStairS", 0.0, -1.20, z_gnd, z_deck, "+Y",
        width=0.84, mat=mats["titanium"], steps=5, run=0.40, side_curbs=True, curb_mat=mats["gunmetal"],
    ))
    stair_objs.extend(build_sculpted_staircase(
        "Elev_CenterStairW", -1.20, 0.0, z_gnd, z_deck, "+X",
        width=0.76, mat=mats["titanium"], steps=5, run=0.40, side_curbs=True, curb_mat=mats["gunmetal"],
    ))
    stair_objs.extend(build_sculpted_staircase(
        "Elev_CenterStairE", +1.20, 0.0, z_gnd, z_deck, "-X",
        width=0.76, mat=mats["titanium"], steps=5, run=0.40, side_curbs=True, curb_mat=mats["gunmetal"],
    ))
    for so in stair_objs:
        apply_box_uv_and_ao(so, scale=1.8, ground_z=0.0, ao_dark=0.38)
    objs.extend(stair_objs)

    # =========================================================================
    # B. TWIN 6-TILE YELLOW-RAILED GRATED STEEL CATWALKS ((4,4..9) & (17,4..9))
    # =========================================================================
    for cx in (-6.5, +6.5):
        # 5 heavy dark structural steel H-beam support bents over the tiled floor
        for py in (-2.88, -1.44, 0.0, +1.44, +2.88):
            bm_append_box(bm_gun, (cx, py, 0.312), (0.94, 0.078, 0.074))
            for sx in (-1.0, 1.0):
                lx = cx + sx * 0.445
                bm_append_box(bm_dark, (lx, py, 0.178), (0.078, 0.078, 0.372))
                bm_append_box(bm_tit, (lx, py, 0.014), (0.135, 0.135, 0.036))

        # Longitudinal steel deck I-beam fascia girders + diagonal knee braces + YELLOW PIPE RAILINGS
        for sx in (-1.0, 1.0):
            gx_b = cx + sx * 0.518
            bm_append_box(bm_gun, (gx_b, 0.0, 0.392), (0.052, 5.96, 0.090))
            bm_append_box(bm_tit, (gx_b + sx * 0.020, 0.0, 0.422), (0.024, 5.98, 0.026))
            for y0, y1 in ((-2.88, -1.44), (-1.44, 0.0), (0.0, +1.44), (+1.44, +2.88)):
                ym = (y0 + y1) * 0.5
                bm_append_box(bm_dark, (cx + sx * 0.445, ym - 0.36, 0.255), (0.034, 0.40, 0.036), rot_deg(pitch=+36.0))
                bm_append_box(bm_dark, (cx + sx * 0.445, ym + 0.36, 0.255), (0.034, 0.40, 0.036), rot_deg(pitch=-36.0))

            # Unmistakable Safety-Yellow Industrial Pipe Handrails (rx = cx ± 0.480 >= 0.45m!)
            rx = cx + sx * 0.480
            post_ys = [-2.94, -2.00, -1.00, 0.00, +1.00, +2.00, +2.94]
            for py in post_ys:
                bm_append_cyl(bm_yellow, (rx, py, z_deck + 0.148), 0.022, 0.022, 0.296, None, segs=6)
            for i in range(len(post_ys) - 1):
                ym = (post_ys[i] + post_ys[i + 1]) * 0.5
                seg_l = (post_ys[i + 1] - post_ys[i]) - 0.036
                # Double horizontal yellow industrial pipe rails (top + mid)
                bm_append_cyl(bm_yellow, (rx, ym, z_deck + 0.282), 0.020, 0.020, seg_l, rot_deg(pitch=90.0), segs=6)
                bm_append_cyl(bm_yellow, (rx, ym, z_deck + 0.150), 0.015, 0.015, seg_l, rot_deg(pitch=90.0), segs=6)
                # Yellow toe-kick rail slightly stepped inside post centerline
                bm_append_box(bm_yellow, (rx, ym, z_deck + 0.032), (0.024, seg_l - 0.02, 0.048))

        # Wide Sloped Ribbed Industrial Steel Ramps + Safety-Yellow Handrails at BOTH Ends!
        ramp_run = 0.68
        ramp_dz = z_deck - z_gnd  # 0.450
        ramp_len = math.hypot(ramp_run, ramp_dz)
        ramp_ang = math.degrees(math.atan2(ramp_dz, ramp_run))  # ~33.5 deg
        for sy in (-1.0, 1.0):
            # Center of sloped ramp from by = sy * 2.98 (z_deck) down to by = sy * (2.98 + ramp_run) (z_gnd)
            y_top = sy * 2.98
            y_bot = sy * (2.98 + ramp_run)
            y_mid = (y_top + y_bot) * 0.5
            z_mid = (z_deck + z_gnd) * 0.5
            rm_ramp = rot_deg(pitch=-sy * ramp_ang)
            # Sloped grated steel ramp deck plate
            bm_append_box(bm_tit, (cx, y_mid, z_mid - 0.026), (0.82, ramp_len, 0.052), rm_ramp)
            # 8 crisp raised anti-slip steel tread ribs along the ramp surface (14mm proud!)
            for ri in range(8):
                t = (ri + 0.5) / 8.0
                ry = y_top + (y_bot - y_top) * t
                rz = z_deck + (z_gnd - z_deck) * t + 0.012
                bm_append_box(bm_dark, (cx, ry, rz), (0.76, 0.030, 0.018), rm_ramp)
            # Sloped dark-gunmetal side stringer beams & bottom landing anchor block
            for sx in (-1.0, 1.0):
                bm_append_box(bm_gun, (cx + sx * 0.44, y_mid, z_mid - 0.020), (0.068, ramp_len + 0.04, 0.115), rm_ramp)
                # Continuous sloped safety-yellow pipe handrails descending smoothly down BOTH sides
                rx = cx + sx * 0.470
                bm_append_cyl(
                    bm_yellow, (rx, y_mid, z_mid + 0.265), 0.020, 0.020, ramp_len + 0.05,
                    rot_deg(pitch=90.0 - sy * ramp_ang), segs=6,
                )
                bm_append_cyl(
                    bm_yellow, (rx, y_mid, z_mid + 0.145), 0.015, 0.015, ramp_len + 0.03,
                    rot_deg(pitch=90.0 - sy * ramp_ang), segs=6,
                )
                # Vertical yellow ramp bottom & mid stanchion posts
                bm_append_cyl(bm_yellow, (rx, y_bot - sy * 0.02, z_gnd + 0.145), 0.022, 0.022, 0.295, None, segs=6)
                bm_append_cyl(bm_yellow, (rx, y_mid, z_mid + 0.135), 0.018, 0.018, 0.275, None, segs=6)

    # =========================================================================
    # C. 4 TALL OPEN-LATTICE DARK STEEL CORNER GUARD WATCHTOWERS
    #    ((1,3..4),(1,9..10),(20,3..4),(20,9..10))
    # =========================================================================
    tower_defs = [
        ("NW", 1, +3.0, -1.0, -1.0, +1.0),
        ("SW", 1, -3.0, +1.0, -1.0, -1.0),
        ("NE", 20, +3.0, -1.0, +1.0, +1.0),
        ("SE", 20, -3.0, +1.0, +1.0, -1.0),
    ]
    for _tname, gx, yc, stair_sy, out_sx, out_sy in tower_defs:
        tx, _ = tile_xy(gx, 0, W, H)

        # 6 Sturdy Open-Lattice Dark-Steel Vertical Legs + Bolted Floor Baseplates
        for sx in (-1.0, 1.0):
            for sy in (-1.0, 0.0, 1.0):
                ly = yc + sy * 0.945
                lx = tx + sx * 0.465
                w_leg = 0.092 if sy != 0.0 else 0.070
                bm_append_box(bm_dark, (lx, ly, 0.195), (w_leg, w_leg, 0.406))
                bm_append_box(bm_tit, (lx, ly, 0.014), (w_leg + 0.048, w_leg + 0.048, 0.036))

        # Horizontal perimeter steel deck I-beam fascia + crisp diagonal X-bracing struts!
        for sx in (-1.0, 1.0):
            bm_append_box(bm_gun, (tx + sx * 0.518, yc, 0.392), (0.052, 1.96, 0.090))
            bm_append_box(bm_tit, (tx + sx * 0.534, yc, 0.422), (0.024, 1.98, 0.026))
            # Open-truss mid-height tie beam + diagonal X-braces (18mm X-offset -> ZERO Z-fighting!)
            bm_append_box(bm_dark, (tx + sx * 0.465, yc, 0.195), (0.032, 1.88, 0.032))
            for by_seg in (yc - 0.47, yc + 0.47):
                bm_append_box(bm_tit, (tx + sx * 0.456, by_seg, 0.190), (0.024, 0.96, 0.030), rot_deg(pitch=+21.5))
                bm_append_box(bm_tit, (tx + sx * 0.484, by_seg, 0.190), (0.024, 0.96, 0.030), rot_deg(pitch=-21.5))
        for sy in (-1.0, 1.0):
            bm_append_box(bm_gun, (tx, yc + sy * 1.018, 0.392), (0.96, 0.052, 0.090))
            if sy != stair_sy:
                bm_append_box(bm_tit, (tx, yc + sy * 0.936, 0.190), (0.94, 0.024, 0.030), rot_deg(roll=+21.5))
                bm_append_box(bm_tit, (tx, yc + sy * 0.964, 0.190), (0.94, 0.024, 0.030), rot_deg(roll=-21.5))

        # Industrial Steel Perimeter Watchtower Safety Railings (r >= 0.465m clear of tile centers!)
        rail_h = 0.285
        for sx in (-1.0, 1.0):
            rx = tx + sx * 0.480
            for py in (yc - 0.96, yc, yc + 0.96):
                bm_append_box(bm_dark, (rx, py, z_deck + rail_h * 0.52), (0.042, 0.042, rail_h + 0.020))
            for y_seg in (yc - 0.48, yc + 0.48):
                bm_append_box(bm_tit, (rx, y_seg, z_deck + rail_h), (0.034, 0.90, 0.030))
                bm_append_box(bm_dark, (rx, y_seg, z_deck + rail_h * 0.52), (0.026, 0.90, 0.024))
                bm_append_box(bm_gun, (rx, y_seg, z_deck + 0.032), (0.024, 0.88, 0.048))
        ry_end = yc - stair_sy * 0.96
        bm_append_box(bm_tit, (tx, ry_end, z_deck + rail_h), (0.90, 0.034, 0.030))
        bm_append_box(bm_dark, (tx, ry_end, z_deck + rail_h * 0.52), (0.90, 0.026, 0.024))
        bm_append_box(bm_gun, (tx, ry_end, z_deck + 0.032), (0.88, 0.024, 0.048))

        # Steep Industrial Open-Rung Metal Climbing Ladder on inward end (concept-art signature!)
        lad_y_top = yc + stair_sy * 1.02
        lad_y_bot = yc + stair_sy * 1.24
        lad_ym = (lad_y_top + lad_y_bot) * 0.5
        lad_zm = (z_deck + z_gnd) * 0.5
        lad_len = math.hypot(0.22, z_deck - z_gnd) + 0.16
        lad_ang = math.degrees(math.atan2(0.22, z_deck - z_gnd))  # steep ~26 deg lean
        rm_lad = rot_deg(pitch=stair_sy * lad_ang)
        for sx in (-1.0, 1.0):
            # Dual steel ladder side rails rising slightly above deck for safety handholds
            bm_append_box(bm_dark, (tx + sx * 0.24, lad_ym, lad_zm + 0.06), (0.036, 0.044, lad_len), rm_lad)
        # 6 crisp brushed-titanium horizontal climbing rungs
        for ri in range(6):
            t = (ri + 0.5) / 6.0
            ry = lad_y_bot + (lad_y_top - lad_y_bot) * t
            rz = z_gnd + (z_deck - z_gnd) * t
            bm_append_cyl(bm_tit, (tx, ry, rz), 0.016, 0.016, 0.46, rot_deg(roll=90.0), segs=6)

        # Slim Overhead Floodlight & Tactical Sensor/Antenna Mast on outermost corner!
        ax = tx + out_sx * 0.480
        ay = yc + out_sy * 0.960
        bm_append_cyl(bm_dark, (ax, ay, z_deck + 0.56), 0.036, 0.020, 0.88, None, segs=8)
        bm_append_cyl(bm_tit, (ax, ay, z_deck + 1.12), 0.016, 0.008, 0.30, None, segs=6)
        in_yaw = math.degrees(math.atan2(-ay, -ax))
        rm_ant = rot_deg(yaw=in_yaw)
        # Cross-arm dipole bar + angled radar dish + overhead floodlamp
        bm_append_box(bm_tit, (ax, ay, z_deck + 0.92), (0.024, 0.30, 0.024), rm_ant)
        dish_pos = Vector((ax, ay, z_deck + 0.72)) + (rm_ant @ Vector((0.068, 0.0, 0.0)))
        bm_append_cyl(bm_tit, dish_pos, 0.098, 0.032, 0.046, rm_ant @ rot_deg(roll=90.0), segs=10)
        lamp_housing = Vector((ax, ay, z_deck + 0.48)) + (rm_ant @ Vector((0.042, 0.0, 0.0)))
        bm_append_box(bm_dark, lamp_housing, (0.068, 0.135, 0.085), rm_ant)
        lamp_lens = Vector((ax, ay, z_deck + 0.48)) + (rm_ant @ Vector((0.084, 0.0, 0.0)))
        bm_append_box(bm_white, lamp_lens, (0.020, 0.108, 0.056), rm_ant)

    objs.append(bm_to_pbr_obj(bm_gun, "Elev_GunmetalStructure", mats["gunmetal"], scale=2.0, ground_z=0.0))
    objs.append(bm_to_pbr_obj(bm_tit, "Elev_TitaniumDecksTrim", mats["titanium"], scale=1.8, ground_z=0.0))
    objs.append(bm_to_vcol_obj(bm_dark, "Elev_DarkSteelTruss", mats["vcol_metal"], "#282f3a", ground_z=0.0))
    objs.append(bm_to_vcol_obj(bm_yellow, "Elev_YellowRailings", mats["vcol_yellow"], "#eab308", ground_z=0.0))
    objs.append(bm_to_vcol_obj(bm_hb, "Elev_HazardBlack", mats["vcol_matte"], "#16191f", ground_z=0.0))
    objs.append(bm_to_obj(bm_cyan, "Elev_DeckBeaconsCyan", mats["glow_cyan"]))
    objs.append(bm_to_obj(bm_white, "Elev_TowerLampsWhite", mats["glow_white"]))
    return objs


# ---------------------------------------------------------------------------
# 6. 4 Recessed Hydraulic Floor Pits with Sculpted Dark Metallic-Purple /
#    Slate-Indigo SENTINEL MECHA BUSTS ((8,6),(13,7),(2,6),(19,7))
# ---------------------------------------------------------------------------

def build_sentinel_busts(mats):
    """
    4 iconic emerging X-Men Sentinel Mecha Busts rising out of recessed square
    hydraulic floor pits with 3D yellow-black hazard stripe coaming curbs &
    visible hydraulic lift pistons!
    Sculpted in deep weathered metallic royal-purple (#4c286e) & dark gunmetal-
    indigo (#32244a) with baked miniature AO (ZERO neon pink plastic!), glowing
    amber-orange inverted triangle chest reactors & fierce optic visors!
    Strictly contained within <= 0.475m tile half-extent!
    """
    objs = []
    bm_purple = bmesh.new()
    bm_indigo = bmesh.new()
    bm_face = bmesh.new()
    bm_gun = bmesh.new()
    bm_tit = bmesh.new()
    bm_pit_abyss = bmesh.new()
    bm_hy = bmesh.new()
    bm_hb = bmesh.new()
    bm_glow = bmesh.new()

    sentinel_specs = [
        (8, 6, +20.0),
        (13, 7, -20.0),
        (2, 6, +26.0),
        (19, 7, -26.0),
    ]

    # Broad sculpted armored Sentinel chest hull (strictly <= 0.468m half-extent!)
    torso_bot = [
        (-0.24, -0.15), (+0.24, -0.15),
        (+0.29, -0.03), (+0.26, +0.15),
        (+0.18, +0.20), (-0.18, +0.20),
        (-0.26, +0.15), (-0.29, -0.03),
    ]
    torso_top = [
        (-0.28, -0.18), (+0.28, -0.18),
        (+0.35, -0.03), (+0.30, +0.18),
        (+0.20, +0.23), (-0.20, +0.23),
        (-0.30, +0.18), (-0.35, -0.03),
    ]
    # Prominent inverted triangular chest reactor bezel & glowing amber core
    tri_bezel_pts = [(-0.148, +0.112), (+0.148, +0.112), (0.0, -0.138)]
    tri_core_pts = [(-0.106, +0.082), (+0.106, +0.082), (0.0, -0.098)]

    # Smooth domed classic Sentinel helmet cranium rising cleanly to z = 1.16m
    helmet_dome_prof = [
        (0.178, 0.895),
        (0.190, 0.968),
        (0.174, 1.052),
        (0.128, 1.116),
        (0.060, 1.152),
        (0.000, 1.164),
    ]
    # Massive rounded layered armored shoulder pauldrons
    pauldron_prof = [
        (0.124, 0.00),
        (0.154, 0.17),
        (0.160, 0.36),
        (0.136, 0.49),
        (0.084, 0.56),
        (0.000, 0.58),
    ]

    for gx, gy, yaw_deg in sentinel_specs:
        bx, by = tile_xy(gx, gy, W, H)
        base_v = Vector((bx, by, 0.0))
        rm = rot_deg(yaw=yaw_deg)

        def to_w(lx, ly, lz):
            return base_v + (rm @ Vector((lx, ly, lz)))

        # 1. Dark Recessed Square Hydraulic Pit Liner + 3D Hazard Coaming Rim (<= 0.468m!)
        bm_append_box(bm_pit_abyss, (bx, by, -0.002), (0.72, 0.72, 0.018))
        # Dark gunmetal square pit frame walls (outer ±0.462, inner ±0.352)
        for s in (-1.0, 1.0):
            bm_append_box(bm_gun, (bx, by + s * 0.408, 0.018), (0.924, 0.108, 0.056))
            bm_append_box(bm_gun, (bx + s * 0.408, by, 0.018), (0.108, 0.712, 0.056))
            # Bold 3D Hazard-Black base curb cap (14mm proud of coaming!)
            bm_append_box(bm_hb, (bx, by + s * 0.408, 0.054), (0.900, 0.092, 0.018))
            bm_append_box(bm_hb, (bx + s * 0.408, by, 0.054), (0.092, 0.720, 0.018))
            # Bold 3D Safety-Yellow hazard stripe blocks (14mm proud of black cap -> ZERO Z-fighting!)
            for k in (-3, -2, -1, 0, 1, 2, 3):
                bm_append_box(bm_hy, (bx + k * 0.125, by + s * 0.408, 0.068), (0.064, 0.086, 0.014))
            for k in (-2, -1, 0, 1, 2):
                bm_append_box(bm_hy, (bx + s * 0.408, by + k * 0.132, 0.068), (0.086, 0.066, 0.014))

        # 4 Angled Steel Hydraulic Lift Pistons rising out of pit corners into Sentinel torso!
        for sx in (-1.0, 1.0):
            for sy in (-1.0, 1.0):
                px = bx + sx * 0.305
                py = by + sy * 0.285
                tilt = rot_deg(pitch=-26.0 * sy, roll=26.0 * sx)
                bm_append_cyl(bm_gun, (px, py, 0.095), 0.036, 0.030, 0.21, tilt, segs=8)
                bm_append_cyl(bm_tit, (px - sx * 0.048, py - sy * 0.044, 0.190), 0.020, 0.020, 0.17, tilt, segs=8)

        # 2. Broad Sculpted Deep Metallic-Purple Torso + Dark-Indigo Collar & Ridged Chest Plate
        bm_append_tapered_prism(bm_purple, torso_bot, torso_top, 0.015, 0.580, rot_mat3=rm, offset=base_v)
        # Upper armored shoulder yoke block
        bm_append_box(bm_purple, to_w(0.0, 0.015, 0.600), (0.56, 0.34, 0.095), rm, bevel=0.018)

        # Classic ridged Sentinel V-collar gorget & sculpted pectoral armor plates in dark gunmetal-indigo
        for sx in (-1.0, 1.0):
            bm_append_box(
                bm_indigo,
                to_w(sx * 0.172, -0.175, 0.515),
                (0.218, 0.068, 0.096),
                rm @ rot_deg(yaw=sx * 18.0, roll=sx * -16.0),
            )
            bm_append_box(
                bm_purple,
                to_w(sx * 0.185, -0.182, 0.315),
                (0.175, 0.060, 0.220),
                rm @ rot_deg(yaw=sx * 14.0),
            )
            # Horizontal ridged side chest vents (dark indigo)
            for vz in (0.20, 0.27):
                bm_append_box(
                    bm_indigo, to_w(sx * 0.225, -0.170, vz), (0.11, 0.042, 0.028),
                    rm @ rot_deg(yaw=sx * 22.0),
                )

        # Iconic Inverted Glowing Amber-Orange Triangular Chest Reactor (clean 18mm+ relief!)
        rm_chest = rm @ rot_deg(pitch=96.0)
        bm_append_prism(bm_indigo, tri_bezel_pts, -0.024, +0.024, rot_mat3=rm_chest, offset=to_w(0.0, -0.194, 0.368))
        bm_append_prism(bm_glow, tri_core_pts, -0.016, +0.016, rot_mat3=rm_chest, offset=to_w(0.0, -0.220, 0.368))

        # Dorsal armored power-pack & twin recessed exhaust vents
        bm_append_box(bm_indigo, to_w(0.0, +0.225, 0.385), (0.36, 0.105, 0.36), rm, bevel=0.014)
        for sx in (-1.0, 1.0):
            bm_append_cyl(bm_gun, to_w(sx * 0.11, +0.282, 0.445), 0.050, 0.042, 0.09, rm @ rot_deg(pitch=90.0), segs=8)

        # 3. Massive Rounded Layered Shoulder Pauldrons (strictly <= 0.465m half-extent!)
        for sx in (-1.0, 1.0):
            bm_append_lathe(
                bm_purple, pauldron_prof, to_w(sx * 0.302, 0.01, 0.035),
                rot_mat3=rm @ rot_deg(roll=sx * -8.0), segs=12, scale_xy=(0.88, 1.14),
            )
            # Dark-indigo layered pauldron armor trim band (cleanly proud, NOT magenta!)
            bm_append_cyl(
                bm_indigo, to_w(sx * 0.316, 0.01, 0.375), 0.156, 0.150, 0.072,
                rm @ rot_deg(roll=sx * -8.0), segs=12,
            )
            # Mechanical dark gunmetal shoulder joint ring
            bm_append_cyl(bm_gun, to_w(sx * 0.292, 0.01, 0.135), 0.138, 0.138, 0.064, rm, segs=10)

        # 4. Stern Metallic Faceplate & Classic Domed Purple-Indigo Sentinel Helmet
        bm_append_cyl(bm_gun, to_w(0.0, 0.01, 0.680), 0.132, 0.120, 0.145, rm, segs=10)
        bm_append_cyl(bm_indigo, to_w(0.0, 0.01, 0.654), 0.156, 0.148, 0.048, rm, segs=10)

        # Smooth domed metallic royal-purple cranium + swept armored cheek-guards & heavy brow
        bm_append_lathe(
            bm_purple, helmet_dome_prof, to_w(0.0, 0.015, 0.0),
            rot_mat3=rm, segs=12, scale_xy=(0.95, 1.08),
        )
        bm_append_box(bm_purple, to_w(0.0, 0.025, 0.822), (0.326, 0.302, 0.195), rm, bevel=0.016)
        # Swept armored cheek-guard jaws flanking the faceplate
        for sx in (-1.0, 1.0):
            bm_append_box(
                bm_purple, to_w(sx * 0.128, -0.112, 0.818), (0.078, 0.120, 0.175),
                rm @ rot_deg(yaw=sx * 16.0), bevel=0.010,
            )
        # Heavy menacing brow visor overhang
        bm_append_box(bm_purple, to_w(0.0, -0.132, 0.940), (0.292, 0.136, 0.068), rm, bevel=0.010)
        bm_append_box(bm_indigo, to_w(0.0, -0.174, 0.956), (0.248, 0.060, 0.050), rm)

        # Stern Metallic Dark-Titanium Robotic Faceplate + Nose Bridge + Mechanical Mouth Vent
        bm_append_box(bm_face, to_w(0.0, -0.148, 0.848), (0.205, 0.080, 0.172), rm)
        bm_append_box(bm_face, to_w(0.0, -0.118, 0.758), (0.175, 0.105, 0.078), rm, bevel=0.010)
        bm_append_box(bm_indigo, to_w(0.0, -0.196, 0.855), (0.040, 0.026, 0.098), rm)
        bm_append_box(bm_gun, to_w(0.0, -0.196, 0.788), (0.110, 0.024, 0.028), rm)

        # Fierce Glowing Yellow-Orange Optic Visor Eyes (cleanly proud in brow recess!)
        for sx in (-1.0, 1.0):
            bm_append_box(
                bm_glow,
                to_w(sx * 0.064, -0.198, 0.892),
                (0.074, 0.026, 0.036),
                rm @ rot_deg(yaw=sx * 12.0, roll=sx * -8.0),
            )

        # Sleek Sculpted Dark-Indigo Helmet Crown Crest Fins (classic proportional 3-ridge crest!)
        bm_append_box(bm_indigo, to_w(0.0, -0.105, 1.058), (0.062, 0.160, 0.130), rm @ rot_deg(pitch=+34.0))
        bm_append_box(bm_indigo, to_w(0.0, +0.018, 1.148), (0.066, 0.205, 0.090), rm)
        bm_append_box(bm_indigo, to_w(0.0, +0.142, 1.045), (0.062, 0.155, 0.140), rm @ rot_deg(pitch=-38.0))
        for sx in (-1.0, 1.0):
            bm_append_box(
                bm_indigo, to_w(sx * 0.076, +0.018, 1.112), (0.028, 0.195, 0.068),
                rm @ rot_deg(roll=sx * -18.0),
            )

        # Circular Dark-Indigo & Brushed-Titanium Ear Sensor Pods
        for sx in (-1.0, 1.0):
            bm_append_cyl(
                bm_indigo, to_w(sx * 0.184, 0.015, 0.892), 0.076, 0.066, 0.044,
                rm @ rot_deg(roll=90.0), segs=10,
            )
            bm_append_cyl(
                bm_tit, to_w(sx * 0.210, 0.015, 0.892), 0.036, 0.036, 0.020,
                rm @ rot_deg(roll=90.0), segs=8,
            )

    objs.append(bm_to_vcol_obj(
        bm_purple, "Sentinels_PurpleArmor", mats["vcol_sentinel"], "#7e48ba",
        ground_z=0.0, smooth=True, ao_range=0.36, ao_dark=0.30, top_lift=0.12,
    ))
    objs.append(bm_to_vcol_obj(
        bm_indigo, "Sentinels_IndigoTrim", mats["vcol_sentinel"], "#543f82",
        ground_z=0.0, smooth=True, ao_range=0.34, ao_dark=0.30, top_lift=0.10,
    ))
    objs.append(bm_to_vcol_obj(
        bm_face, "Sentinels_Faceplates", mats["vcol_metal"], "#6d788b",
        ground_z=0.60, ao_range=0.20, ao_dark=0.22, top_lift=0.12,
    ))
    objs.append(bm_to_pbr_obj(bm_gun, "Sentinels_PitAndJoints", mats["gunmetal"], scale=1.6, ground_z=0.0))
    objs.append(bm_to_pbr_obj(bm_tit, "Sentinels_PistonsTitanium", mats["titanium"], scale=1.5, ground_z=0.0))
    objs.append(bm_to_vcol_obj(bm_pit_abyss, "Sentinels_PitAbyss", mats["vcol_matte"], "#11141a", ground_z=-0.02))
    objs.append(bm_to_vcol_obj(bm_hy, "Sentinels_PitHazardYellow", mats["vcol_yellow"], "#eab308", ground_z=0.0))
    objs.append(bm_to_vcol_obj(bm_hb, "Sentinels_PitHazardBlack", mats["vcol_matte"], "#16191f", ground_z=0.0))
    objs.append(bm_to_obj(bm_glow, "Sentinels_AmberOpticsCore", mats["glow_amber"]))
    return objs


# ---------------------------------------------------------------------------
# 7. 10 Tall Crimson Laser Emitter Pylons (`LASER_TILES`)
# ---------------------------------------------------------------------------

def build_laser_emitter_towers(mats):
    """
    10 heavy octagonal dark-gunmetal pedestals supporting vertical glowing
    orange-crimson laser energy core columns (emission=1.55) caged in 4 dark
    steel structural ribs & armored octagonal cap!
    """
    objs = []
    bm_gun = bmesh.new()
    bm_tit = bmesh.new()
    bm_dark = bmesh.new()
    bm_crimson = bmesh.new()

    plinth_pts = chamfer_rect_pts(0.32, 0.32, 0.098)

    for gx, gy in LASER_TILES:
        bx, by = tile_xy(gx, gy, W, H)

        # Heavy bolted octagonal dark-gunmetal floor pedestal
        bm_append_prism(bm_gun, plinth_pts, -0.012, 0.102, offset=(bx, by, 0.0), bevel=0.010)
        bm_append_cyl(bm_tit, (bx, by, 0.132), 0.210, 0.180, 0.060, None, segs=8)
        bm_append_cyl(bm_crimson, (bx, by, 0.176), 0.155, 0.155, 0.028, None, segs=8)

        # Vertical glowing orange-crimson laser energy core column (pure saturated red-orange!)
        bm_append_cyl(bm_crimson, (bx, by, 0.525), 0.112, 0.108, 0.680, None, segs=10)

        # 4 sleek dark-steel vertical structural cage ribs + 2 mid containment bands
        for k in range(4):
            ang = math.radians(45.0 + k * 90.0)
            fx = bx + math.cos(ang) * 0.148
            fy = by + math.sin(ang) * 0.148
            rm_f = rot_deg(yaw=45.0 + k * 90.0)
            bm_append_box(bm_dark, (fx, fy, 0.530), (0.070, 0.048, 0.715), rm_f)
            ex = bx + math.cos(ang) * 0.188
            ey = by + math.sin(ang) * 0.188
            bm_append_box(bm_tit, (ex, ey, 0.530), (0.020, 0.026, 0.650), rm_f)

        # Mid structural ring collars cleanly outside core radius (+18mm clear)
        for rz in (0.37, 0.68):
            bm_append_ring(bm_dark, (bx, by, rz), 0.130, 0.165, 0.030, None, segs=8)

        # Heavy chamfered octagonal dark-gunmetal armored emitter cap
        bm_append_cyl(bm_gun, (bx, by, 0.900), 0.194, 0.158, 0.082, None, segs=8)
        bm_append_cyl(bm_tit, (bx, by, 0.950), 0.134, 0.104, 0.026, None, segs=8)
        bm_append_cyl(bm_crimson, (bx, by, 0.972), 0.056, 0.044, 0.024, None, segs=8)

    objs.append(bm_to_pbr_obj(bm_gun, "Lasers_GunmetalBaseCap", mats["gunmetal"], scale=1.6, ground_z=0.0))
    objs.append(bm_to_pbr_obj(bm_tit, "Lasers_TitaniumTrim", mats["titanium"], scale=1.5, ground_z=0.0))
    objs.append(bm_to_vcol_obj(bm_dark, "Lasers_DarkCageRibs", mats["vcol_metal"], "#242a34", ground_z=0.0))
    objs.append(bm_to_obj(bm_crimson, "Lasers_CrimsonCore", mats["glow_crimson"]))
    return objs


# ---------------------------------------------------------------------------
# 8. 24 Rim-Clustered Hindering Cover Tiles (Height <= 0.34m, Center r >= 0.285m)
# ---------------------------------------------------------------------------

def build_hindering_cover(mats):
    """
    24 authentic Danger Room hindering cover tiles strictly rim-clustered
    (every vertex >= 0.29m from tile center, max height <= 0.335m above floor,
    ZERO Z-fighting >= 12mm everywhere):
      1. 8 Translucent Glowing Crimson Holographic Laser Walls (alpha=0.52, emission=1.45)
      2. 8 Angled Dark-Steel Pop-Up Cover Shields with bold yellow-black hazard top bezels
      3. 4 Recessed Mechanical Spinning Steel Sawblade Floor Traps
      4. 4 Bolted Dark-Gunmetal Training Equipment Crate Clusters!
    """
    objs = []
    z_gnd = elev_z(0)  # -0.008

    bm_gun = bmesh.new()
    bm_tit = bmesh.new()
    bm_dark = bmesh.new()
    bm_hy = bmesh.new()
    bm_hb = bmesh.new()
    bm_crimson = bmesh.new()
    bm_cyan = bmesh.new()
    bm_holo = bmesh.new()

    # ---- A. 8 Translucent Glowing Crimson Holographic Laser Walls ----
    holo_specs = [
        (3, 5, "N"), (3, 8, "S"), (18, 5, "N"), (18, 8, "S"),
        (6, 5, "W"), (6, 8, "W"), (15, 5, "E"), (15, 8, "E"),
    ]
    for gx, gy, edge in holo_specs:
        bx, by = tile_xy(gx, gy, W, H)
        off = 0.405
        if edge == "N":
            cx, cy, yaw = bx, by + off, 0.0
        elif edge == "S":
            cx, cy, yaw = bx, by - off, 180.0
        elif edge == "W":
            cx, cy, yaw = bx - off, by, 90.0
        else:
            cx, cy, yaw = bx + off, by, -90.0

        rm = rot_deg(yaw=yaw)
        cv = Vector((cx, cy, 0.0))

        def hw(lx, ly, lz):
            return cv + (rm @ Vector((lx, ly, lz)))

        # Dark gunmetal floor projector rail + twin heavy armored emitter end-posts
        bm_append_box(bm_gun, hw(0.0, 0.0, z_gnd + 0.022), (0.78, 0.088, 0.048), rm)
        bm_append_box(bm_crimson, hw(0.0, 0.0, z_gnd + 0.056), (0.64, 0.024, 0.016), rm)
        for sx in (-1.0, 1.0):
            bm_append_box(bm_gun, hw(sx * 0.365, 0.0, z_gnd + 0.160), (0.094, 0.100, 0.320), rm)
            bm_append_box(bm_tit, hw(sx * 0.365, 0.0, z_gnd + 0.326), (0.102, 0.108, 0.020), rm)
            bm_append_box(bm_crimson, hw(sx * 0.310, 0.0, z_gnd + 0.186), (0.020, 0.032, 0.246), rm)

        # Crisp double-sided translucent glowing crimson laser forcefield plane
        p0 = hw(-0.300, 0.0, z_gnd + 0.064)
        p1 = hw(+0.300, 0.0, z_gnd + 0.064)
        p2 = hw(+0.300, 0.0, z_gnd + 0.312)
        p3 = hw(-0.300, 0.0, z_gnd + 0.312)
        bm_append_quad(bm_holo, p0, p1, p2, p3)

        # 4 Horizontal glowing crimson holographic scan ribs cleanly enclosing the quad (>= 14mm thickness)
        for lz in (0.092, 0.164, 0.236, 0.308):
            bm_append_box(bm_crimson, hw(0.0, 0.0, z_gnd + lz), (0.600, 0.016, 0.012), rm)

    # ---- B. 8 Angled Dark-Steel Pop-Up Cover Shields with Bold Hazard Bezels ----
    shield_specs = [
        (9, 4, "S"), (10, 4, "S"), (12, 4, "S"),
        (9, 9, "N"), (11, 9, "N"), (12, 9, "N"),
        (7, 6, "W"), (14, 7, "E"),
    ]
    for gx, gy, edge in shield_specs:
        bx, by = tile_xy(gx, gy, W, H)
        off = 0.405
        if edge == "S":
            cx, cy, yaw = bx, by - off, 0.0
        elif edge == "N":
            cx, cy, yaw = bx, by + off, 180.0
        elif edge == "W":
            cx, cy, yaw = bx - off, by, -90.0
        else:
            cx, cy, yaw = bx + off, by, +90.0

        rm = rot_deg(yaw=yaw)
        cv = Vector((cx, cy, 0.0))

        def sw(lx, ly, lz):
            return cv + (rm @ Vector((lx, ly, lz)))

        # Bolted floor hinge base track + angled weathered gunmetal blast shield plate
        bm_append_box(bm_dark, sw(0.0, 0.0, z_gnd + 0.018), (0.76, 0.124, 0.042), rm)
        rm_tilt = rm @ rot_deg(pitch=-11.0)
        bm_append_box(bm_gun, sw(0.0, 0.0, z_gnd + 0.164), (0.72, 0.056, 0.302), rm_tilt)
        for sx in (-1.0, 1.0):
            bm_append_box(bm_dark, sw(sx * 0.345, 0.0, z_gnd + 0.162), (0.056, 0.080, 0.294), rm_tilt)
            # Rear angled titanium hydraulic support struts
            bm_append_box(bm_tit, sw(sx * 0.22, +0.052, z_gnd + 0.112), (0.036, 0.052, 0.195), rm @ rot_deg(pitch=+22.0))

        # Bold Yellow-and-Black Hazard Top Bezel Band on BOTH faces (14mm + 14mm proud -> ZERO Z-fighting!)
        for f_s in (-1.0, 1.0):
            bm_append_box(bm_hb, sw(0.0, f_s * 0.042, z_gnd + 0.254), (0.64, 0.028, 0.084), rm_tilt)
            for k in (-2, -1, 0, 1, 2):
                bm_append_box(bm_hy, sw(k * 0.124, f_s * 0.056, z_gnd + 0.254), (0.060, 0.028, 0.062), rm_tilt)

    # ---- C. 4 Recessed Mechanical Spinning Steel Sawblade Floor Traps ----
    saw_specs = [(9, 2, "N"), (12, 11, "S"), (6, 2, "N"), (15, 11, "S")]
    n_teeth = 12
    saw_pts = [(-0.25, 0.0)]
    for i in range(n_teeth):
        a0 = math.pi * (1.0 - i / n_teeth)
        am = math.pi * (1.0 - (i + 0.40) / n_teeth)
        a1 = math.pi * (1.0 - (i + 1.0) / n_teeth)
        r_root = 0.192
        r_tip = 0.252
        saw_pts.append((r_root * math.cos(a0), r_root * math.sin(a0)))
        saw_pts.append((r_tip * math.cos(am), r_tip * math.sin(am)))
        if i == n_teeth - 1:
            saw_pts.append((r_root * math.cos(a1), r_root * math.sin(a1)))
    saw_pts.append((+0.25, 0.0))

    for gx, gy, edge in saw_specs:
        bx, by = tile_xy(gx, gy, W, H)
        sy = +1.0 if edge == "N" else -1.0
        cy = by + sy * 0.395
        # Recessed armored floor slot housing + yellow warning rails + gleaming serrated steel sawblade
        bm_append_box(bm_gun, (bx, cy, z_gnd + 0.036), (0.74, 0.150, 0.076))
        for ds in (-1.0, 1.0):
            bm_append_box(bm_hb, (bx, cy + ds * 0.062, z_gnd + 0.080), (0.68, 0.030, 0.014))
            bm_append_box(bm_hy, (bx, cy + ds * 0.062, z_gnd + 0.094), (0.62, 0.022, 0.014))
        bm_append_prism(
            bm_tit, saw_pts, -0.014, +0.014,
            rot_mat3=rot_deg(pitch=90.0), offset=(bx, cy, z_gnd + 0.075),
        )
        bm_append_cyl(bm_dark, (bx, cy, z_gnd + 0.108), 0.058, 0.058, 0.052, rot_deg(pitch=90.0), segs=10)
        for sx in (-1.0, 1.0):
            bm_append_box(bm_dark, (bx + sx * 0.305, cy, z_gnd + 0.104), (0.086, 0.108, 0.074))

    # ---- D. 4 Bolted Dark-Gunmetal Training Equipment Crate Clusters ----
    crate_specs = [
        (2, 11, -1.0, -1.0),
        (19, 2, +1.0, +1.0),
        (5, 11, +1.0, -1.0),
        (16, 2, -1.0, +1.0),
    ]
    for gx, gy, cx_s, cy_s in crate_specs:
        bx, by = tile_xy(gx, gy, W, H)
        c1x = bx + cx_s * 0.335
        c1y = by + cy_s * 0.365
        # Heavy bolted weathered gunmetal crate with projecting top/bottom bumper frames & hazard stripe
        bm_append_box(bm_gun, (c1x, c1y, z_gnd + 0.150), (0.27, 0.20, 0.296), bevel=0.008)
        bm_append_box(bm_dark, (c1x, c1y, z_gnd + 0.286), (0.294, 0.224, 0.040))
        bm_append_box(bm_dark, (c1x, c1y, z_gnd + 0.026), (0.294, 0.224, 0.044))
        # Proud yellow hazard band (+16mm proud of crate body -> ZERO Z-fighting!)
        bm_append_box(bm_hy, (c1x, c1y, z_gnd + 0.160), (0.298, 0.062, 0.048))
        bm_append_box(bm_tit, (c1x, c1y, z_gnd + 0.314), (0.21, 0.13, 0.016))
        bm_append_box(bm_cyan, (c1x - cx_s * 0.148, c1y, z_gnd + 0.214), (0.016, 0.056, 0.028))

        # Secondary compact dark-steel equipment case tucked cleanly along tile edge
        c2x = bx - cx_s * 0.055
        c2y = by + cy_s * 0.408
        bm_append_box(bm_dark, (c2x, c2y, z_gnd + 0.098), (0.22, 0.136, 0.196), rot_deg(yaw=cx_s * 8.0))
        bm_append_box(bm_tit, (c2x, c2y, z_gnd + 0.204), (0.18, 0.098, 0.018), rot_deg(yaw=cx_s * 8.0))

    objs.append(bm_to_pbr_obj(bm_gun, "Cover_GunmetalBody", mats["gunmetal"], scale=1.6, ground_z=0.0))
    objs.append(bm_to_pbr_obj(bm_tit, "Cover_TitaniumBlades", mats["titanium"], scale=1.4, ground_z=0.0))
    objs.append(bm_to_vcol_obj(bm_dark, "Cover_DarkSteel", mats["vcol_metal"], "#242a34", ground_z=0.0))
    objs.append(bm_to_vcol_obj(bm_hy, "Cover_HazardYellow", mats["vcol_yellow"], "#eab308", ground_z=0.0))
    objs.append(bm_to_vcol_obj(bm_hb, "Cover_HazardBlack", mats["vcol_matte"], "#16191f", ground_z=0.0))
    objs.append(bm_to_obj(bm_crimson, "Cover_CrimsonEmitters", mats["glow_crimson"]))
    objs.append(bm_to_obj(bm_cyan, "Cover_CyanStatus", mats["glow_cyan"]))
    objs.append(bm_to_obj(bm_holo, "Cover_HoloBarriers", mats["holo_red"]))
    return objs


# ---------------------------------------------------------------------------
# Strict Automated Grid, Clearance & Camera-View QA Verifier
# ---------------------------------------------------------------------------

def verify_tactical_grid(objs):
    z_gnd = elev_z(0)
    hw, hh = W * 0.5, H * 0.5

    south_rim_max_z = -1e9
    outer_wall_min_margin = 1e9
    obs_min_y = 1e9
    door_min_margin = 1e9
    sentinel_max_off = 0.0
    laser_max_off = 0.0
    hind_max_z = -1e9
    hind_min_r = 1e9
    rail_min_r = 1e9

    elev_centers = [tile_xy(gx, gy, W, H) for (gx, gy) in ELEV_TILES]
    sent_centers = [tile_xy(gx, gy, W, H) for (gx, gy) in SENTINEL_TILES]
    laser_centers = [tile_xy(gx, gy, W, H) for (gx, gy) in LASER_TILES]
    hind_centers = [tile_xy(gx, gy, W, H) for (gx, gy) in HINDERING_TILES]

    for o in objs:
        if o.type != "MESH":
            continue
        mw = o.matrix_world
        for p in o.data.polygons:
            pc = mw @ p.center
            if o.name.startswith(("Frame_", "Walls_")) and pc.y < -hh - 0.02 and abs(pc.x) < hw - 0.02:
                south_rim_max_z = max(south_rim_max_z, pc.z)
        for v in o.data.vertices:
            wp = mw @ v.co
            if o.name.startswith(("Frame_", "Walls_")) and wp.y < -hh - 0.02 and abs(wp.x) < hw - 0.02:
                south_rim_max_z = max(south_rim_max_z, wp.z)
            if o.name.startswith("Walls_") and wp.z > 0.04:
                margin = max(abs(wp.x) - hw, wp.y - hh, -hh - wp.y)
                outer_wall_min_margin = min(outer_wall_min_margin, margin)
            if o.name.startswith("ObsRoom_"):
                obs_min_y = min(obs_min_y, wp.y)
            if o.name.startswith("Doors_"):
                margin = max(abs(wp.x) - hw, wp.y - hh)
                door_min_margin = min(door_min_margin, margin)
            if o.name.startswith("Sentinels_"):
                best = min(max(abs(wp.x - cx), abs(wp.y - cy)) for cx, cy in sent_centers)
                sentinel_max_off = max(sentinel_max_off, best)
            if o.name.startswith("Lasers_"):
                best = min(max(abs(wp.x - cx), abs(wp.y - cy)) for cx, cy in laser_centers)
                laser_max_off = max(laser_max_off, best)
            if o.name.startswith("Cover_"):
                hind_max_z = max(hind_max_z, wp.z)
                best_r = min(math.hypot(wp.x - cx, wp.y - cy) for cx, cy in hind_centers)
                hind_min_r = min(hind_min_r, best_r)
            if o.name == "Elev_YellowRailings" and wp.z > elev_z(1) + 0.02:
                best_r = min(math.hypot(wp.x - cx, wp.y - cy) for cx, cy in elev_centers)
                rail_min_r = min(rail_min_r, best_r)

    print(f"[QA CHECK] South Front Rim max Z = {south_rim_max_z:.3f} (contract <= 0.100)")
    print(f"[QA CHECK] Outer Cutaway Walls min clearance outside grid = {outer_wall_min_margin:.3f} (contract > 0.040)")
    print(f"[QA CHECK] Professor X Observation Gallery min by = {obs_min_y:.3f} (contract > 7.040)")
    print(f"[QA CHECK] Circular X Blast Doors min clearance outside grid = {door_min_margin:.3f} (contract > 0.040)")
    print(f"[QA CHECK] Catwalk Yellow Railings min tile-center r = {rail_min_r:.3f} (contract >= 0.440)")
    print(f"[QA CHECK] Sentinel Busts max tile half-extent = {sentinel_max_off:.3f} (contract <= 0.480)")
    print(f"[QA CHECK] Laser Emitter Towers max tile half-extent = {laser_max_off:.3f} (contract <= 0.480)")
    print(f"[QA CHECK] Hindering Cover max H = {hind_max_z - z_gnd:.3f} (<= 0.340), min center r = {hind_min_r:.3f} (>= 0.280)")

    assert south_rim_max_z <= 0.100, f"South rim blocks view! max Z = {south_rim_max_z:.3f}"
    assert outer_wall_min_margin > 0.040, f"Walls intrude into playable board! margin = {outer_wall_min_margin:.3f}"
    assert obs_min_y > 7.040, f"Observation gallery overhangs playable board! min_y = {obs_min_y:.3f}"
    assert door_min_margin > 0.040, f"Blast doors intrude into playable board! margin = {door_min_margin:.3f}"
    assert rail_min_r >= 0.440, f"Catwalk railings encroach on tile center! min_r = {rail_min_r:.3f}"
    assert sentinel_max_off <= 0.480, f"Sentinel spills outside blocking tile! max_off = {sentinel_max_off:.3f}"
    assert laser_max_off <= 0.480, f"Laser tower spills outside blocking tile! max_off = {laser_max_off:.3f}"
    assert (hind_max_z - z_gnd) <= 0.340, f"Hindering cover too tall! H = {hind_max_z - z_gnd:.3f}"
    assert hind_min_r >= 0.280, f"Hindering cover encroaches on tile center! min_r = {hind_min_r:.3f}"


# ---------------------------------------------------------------------------
# Main Build + Dual Export + Draco Optimization + 4-Panel Studio Audit Render
# ---------------------------------------------------------------------------

def build_danger_diorama():
    clear_scene()
    mats = build_materials()

    objs = []
    objs.extend(build_danger_board_floor(mats))
    objs.extend(build_chamber_walls_and_plinth(mats))
    objs.extend(build_observation_control_room(mats))
    objs.extend(build_x_blast_doors(mats))
    objs.extend(build_elevated_structures(mats))
    objs.extend(build_sentinel_busts(mats))
    objs.extend(build_laser_emitter_towers(mats))
    objs.extend(build_hindering_cover(mats))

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
    audit_png = r"D:\heroclix\qa-artifacts\diorama_audit\danger_audit.png"

    export_diorama_dual(
        "diorama_danger",
        objs,
        models_dir,
        mobile_dir,
        mobile_keep_exact_prefixes=(
            "Floor_",
            "Frame_",
            "Walls_",
            "ObsRoom_",
            "Doors_",
            "Elev_",
            "Lasers_",
            "Cover_",
        ),
        mobile_max_verts=29000,
    )

    glb_path = os.path.join(models_dir, "diorama_danger.glb")
    p0, p1, b0, b1 = optimize_one(glb_path)
    print(
        f"[OPT] diorama_danger.glb prims: {p0} -> {p1} | "
        f"size: {b0 / 1024:.1f}KB -> {b1 / 1024:.1f}KB"
    )

    sample_markers = [
        (10, 13, 0, "#3b82f6"),   # Hero spawn South floor
        (11, 0, 0, "#ef4444"),    # Villain spawn North floor
        (10, 6, 1, "#38bdf8"),    # Central 2x2 Elevated Command Stage
        (4, 6, 1, "#eab308"),     # West Yellow-Railed Wing Catwalk
        (20, 3, 1, "#22c55e"),    # NE Open-Lattice Corner Guard Watchtower
        (6, 5, 0, "#f43f5e"),     # Hindering Holo-Barrier center clearance proof
    ]
    render_diorama_audit_sheet(glb_path, audit_png, W, H, sample_markers=sample_markers)


if __name__ == "__main__":
    build_danger_diorama()
