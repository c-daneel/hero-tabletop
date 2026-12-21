"""
HERO-TABLETOP — Full-3D Sculpted Tabletop Diorama Board:
STARK TOWER PLAZA (16x12) — High-Resolution PBR Textured Edition (V2 Polish)

Museum-grade Avengers corporate sky-plaza diorama built strictly to the
diorama_core.py 16x12 tactical square grid contract (TILE_SIZE=1.0, ELEV_H=0.45)
and sculpted faithfully to the approved concept art:
  - Packed PBR sunlit architectural white-granite & pale-slate corporate pavers
    (`stark_board_albedo/normal/rough/emissive`) crisscrossed by glowing
    electric-cyan fiber-optic grid lines, central glowing Arc Reactor mandala,
    and dark brushed-titanium flanking helipad decks with glowing "H" rings.
  - Sleek Brushed-Titanium Architectural Diorama Frame (SLAB_BOT_Z=-0.38 to
    z=+0.034, South edge completely low & unobstructed <= 0.04m!) featuring
    machined satin-silver beveled lips, mitered chrome corner bolsters, deeply
    recessed dark-gunmetal channel, and twin glowing electric-cyan horizontal
    LED light bars on all 4 sides.
  - North Outer Rim Stark Tower Cutaway Lobby Facade & Twin Reflecting Pools
    (strictly outside playable board at by > +6.04):
      * Open-top architectural section-cut Stark Tower lobby facade (H ~1.44m)
        in gleaming brushed-chrome & translucent glass: twin hollow cutaway
        vestibule portal towers with gleaming curved chrome drum columns and
        recessed revolving glass entrances, finely mullioned translucent glass
        curtain walls, L-shaped brushed-chrome cutaway wing piers, 3-step grand
        lobby entrance stair, and lush manicured boxwood hedge strips.
      * Twin symmetrical sunken turquoise-slate architectural reflecting water
        pools (NW & NE) with crisp beveled concrete coping, dark slate basin
        beds, recessed underwater cyan cove light strips, and faceted rippled
        glossy translucent turquoise-slate water planes (zero Z-fighting!).
      * NW & NE outer corner manicured boxwood planter strips & 6 sleek glowing
        electric-cyan architectural bollard lights on the West/East outer aprons.
  - Central 2x2 Raised Glowing Arc Reactor Terrace ((7,5),(8,5),(7,6),(8,6) at
    elev_z(1)=0.442) with wide brushed-steel North & South staircases, sleek
    translucent architectural glass railings (flowing smoothly down the stair
    balustrades!) with brushed-chrome posts strictly along outer edges
    (>= 0.455m from tile centers), and 4 lush green concrete corner planters
    brimming with sculpted multi-tone boxwood shrubs nestled into stair flanks.
  - Twin Flanking Elevated Cantilevered Stark Helipad Decks ((1,4..7)+(2,5) &
    (14,4..7)+(13,6) at elev_z(1)=0.442) built open-underneath over plaza
    pavers with dark-titanium I-beam legs, diagonal X-brace trusses, diagonal
    cantilever struts, satin-silver fascia trim + slim glowing cyan under-lip
    bars, open brushed-silver double-bar perimeter safety railings (>= 0.455m
    from tile centers), and twin wide 7-step South steel staircases onto clear
    tiles (1,8) and (14,8)!
  - 8 Sculpted Blocking Landmarks (EVERY vertex strictly within <= 0.48m tile
    half-extent):
      * (4,4), (11,7), (4,7), (11,4): 4 Sleek Wheelless Titanium-Slate & Cyan
        Stark Tactical Hover-SUVs (bold sculpted satin-titanium aerodynamic
        body, glossy dark-tinted panoramic windshield, glowing electric-cyan
        hover repulsor pods & wraparound underglow strips, icy blade headlights
        & vivid crimson-red taillight bars).
      * (6,2), (9,9), (6,9), (9,2): 4 Tall Glowing Holographic Electric-Cyan
        Arc-Reactor Energy Pylons (stepped octagonal brushed-titanium projector
        pedestals with 8 angled metallic buttress ribs & twin glowing blue
        emitter rings + tall faceted translucent electric-blue holographic
        energy columns, slim luminous inner beam, 4 floating cyan holo rings &
        brushed-chrome emitter fin rails).
  - 16 Rim-Clustered Hindering Cover Tiles (height <= 0.34m above deck, tile
    center radius >= 0.285m completely clear for miniatures!):
      * Architectural white-concrete planter benches brimming with lush shrubs
      * Brushed-chrome security stanchion posts with glowing cyan barrier bars
      * Futuristic brushed-titanium Stark equipment cases & architectural
        white-concrete plaza benches!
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
# Exact 16x12 Tactical Grid Contract (matches src/game/map.ts `stark_plaza`)
# ---------------------------------------------------------------------------
W = 16
H = 12

TEX_DIR = os.path.join(SCRIPT_DIR, "diorama_tex")

CENTER_TERRACE_TILES = [(7, 5), (8, 5), (7, 6), (8, 6)]
WEST_HELIPAD_TILES = [(1, 4), (1, 5), (1, 6), (1, 7), (2, 5)]
EAST_HELIPAD_TILES = [(14, 4), (14, 5), (14, 6), (14, 7), (13, 6)]
HELIPAD_TILES = set(WEST_HELIPAD_TILES + EAST_HELIPAD_TILES)
ELEV_TILES = set(CENTER_TERRACE_TILES) | HELIPAD_TILES

SUV_TILES = [(4, 4), (11, 7), (4, 7), (11, 4)]
PYLON_TILES = [(6, 2), (9, 9), (6, 9), (9, 2)]
BLOCKING_TILES = set(SUV_TILES + PYLON_TILES)

HINDERING_TILES = [
    (3, 2), (12, 9), (3, 9), (12, 2),
    (5, 5), (10, 6), (5, 6), (10, 5),
    (7, 3), (8, 8), (7, 8), (8, 3),
    (2, 8), (13, 3), (0, 5), (15, 6),
]

assert len(ELEV_TILES) == 14
assert len(BLOCKING_TILES) == 8
assert len(set(HINDERING_TILES)) == 16
assert not (ELEV_TILES & BLOCKING_TILES)
assert not (ELEV_TILES & set(HINDERING_TILES))
assert not (BLOCKING_TILES & set(HINDERING_TILES))

# Outer diorama architectural envelope (strictly outside W x H = [-8..+8] x [-6..+6])
SIDE_APRON_W = 0.46    # West/East outer plaza strip (|bx| = 8.01..8.47)
NORTH_APRON_D = 1.62   # North outer lobby & reflecting pool terrace (by = +6.01..+7.63)
FRAME_W = 0.42         # Sleek brushed-titanium perimeter diorama frame width
X_APRON = W * 0.5 + SIDE_APRON_W          # 8.46
Y_NORTH_APRON = H * 0.5 + NORTH_APRON_D   # 7.62
Y_SOUTH_BOARD = -H * 0.5                  # -6.00
X_OUT = X_APRON + FRAME_W                 # 8.88
Y_NORTH_OUT = Y_NORTH_APRON + FRAME_W     # 8.04
Y_SOUTH_OUT = Y_SOUTH_BOARD - FRAME_W     # -6.42


# ---------------------------------------------------------------------------
# Clean Low-Poly Architectural & Hard-Surface BMesh Helpers
# ---------------------------------------------------------------------------

def bm_append_box(bm, center, size, rot_mat3=None, bevel=0.0):
    """Append an exact transformed closed box (optionally 1-seg chamfered) into bm."""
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


def bm_append_tapered_prism(bm, pts_bot, pts_top, z_bot, z_top, rot_mat3=None, offset=(0.0, 0.0, 0.0)):
    """Loft a closed tapered prism between matching CCW 2D polygons pts_bot and pts_top."""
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


def bm_append_cyl(bm, center, r1, r2, depth, rot_mat3=None, segs=12, cap_ends=True):
    """Append a closed cylinder/cone into bm."""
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


def bm_append_ring_tube(bm, center, r_in, r_out, z_bot, z_top, segs=12):
    """Append a closed hollow cylindrical/polygonal ring tube."""
    tmp = bmesh.new()
    cx, cy, cz = center
    prof = [(r_in, z_bot), (r_out, z_bot), (r_out, z_top), (r_in, z_top)]
    rings = []
    for s in range(segs):
        ang = 2.0 * math.pi * s / segs
        ca, sa = math.cos(ang), math.sin(ang)
        rings.append([tmp.verts.new(Vector((cx + r * ca, cy + r * sa, cz + z))) for (r, z) in prof])
    for s in range(segs):
        ns = (s + 1) % segs
        l0, l1 = rings[s], rings[ns]
        for k in range(4):
            nk = (k + 1) % 4
            tmp.faces.new((l0[k], l1[k], l1[nk], l0[nk]))
    bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces)
    vmap = [bm.verts.new(v.co) for v in tmp.verts]
    for f in tmp.faces:
        bm.faces.new([vmap[v.index] for v in f.verts])
    tmp.free()


def bm_append_oct_frustum(bm, cx, cy, r_bot, r_top, z_bot, z_top, segs=8):
    """Append a crisp beveled polygonal frustum (octagonal/hexagonal)."""
    pb, pt = [], []
    for i in range(segs):
        ang = (i + 0.5) * (2.0 * math.pi / segs)
        ca, sa = math.cos(ang), math.sin(ang)
        pb.append((cx + r_bot * ca, cy + r_bot * sa))
        pt.append((cx + r_top * ca, cy + r_top * sa))
    bm_append_tapered_prism(bm, pb, pt, z_bot, z_top)


def bm_append_tube_path(bm, pts, radius, segs=6):
    """Sweep a closed tubular handrail/strut cleanly along exact 3D points."""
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
            ring.append(bm.verts.new(p + (u * math.cos(a) + v * math.sin(a)) * radius))
        rings.append(ring)
    for i in range(len(rings) - 1):
        r0, r1 = rings[i], rings[i + 1]
        for s in range(segs):
            ns = (s + 1) % segs
            bm.faces.new((r0[s], r0[ns], r1[ns], r1[s]))
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])


def bm_append_sloped_glass_quad(bm, p_bl, p_br, p_tr, p_tl, thickness=0.010):
    """Append a thin closed sloped architectural glass panel along a stair balustrade."""
    v_bl, v_br, v_tr, v_tl = Vector(p_bl), Vector(p_br), Vector(p_tr), Vector(p_tl)
    n = (v_br - v_bl).cross(v_tl - v_bl).normalized()
    off = n * (thickness * 0.5)
    f0 = [bm.verts.new(p + off) for p in (v_bl, v_br, v_tr, v_tl)]
    b0 = [bm.verts.new(p - off) for p in (v_bl, v_br, v_tr, v_tl)]
    bm.faces.new((f0[0], f0[1], f0[2], f0[3]))
    bm.faces.new((b0[3], b0[2], b0[1], b0[0]))
    for i in range(4):
        ni = (i + 1) % 4
        bm.faces.new((b0[i], b0[ni], f0[ni], f0[i]))


def bm_append_shrub_cluster(bm_dark, bm_mid, bm_light, cx, cy, z_base, sx, sy, sh, rng):
    """Sculpt lush, fuller multi-tone architectural boxwood foliage hedges inside a planter."""
    # Guaranteed dense lush coverage using all 3 green foliage tones (dark, mid, sunlit highlight)!
    n_x = max(3, int(round(sx / 0.145)))
    n_y = max(1, int(round(sy / 0.155)))
    idx = 0
    for ix in range(n_x):
        for iy in range(n_y):
            tx = -0.5 + (ix + 0.5) / n_x
            ty = -0.5 + (iy + 0.5) / n_y
            jx = rng.uniform(-0.018, 0.018)
            jy = rng.uniform(-0.014, 0.014)
            px = cx + tx * (sx * 0.80) + jx
            py = cy + ty * (sy * 0.56) + jy
            rx = min(sx / max(1.6, n_x * 0.92), sy * 0.54) * rng.uniform(0.94, 1.12)
            ry = min(sy * 0.52, rx) * rng.uniform(0.92, 1.08)
            rx = max(0.052, min(rx, sx * 0.36))
            ry = max(0.048, min(ry, sy * 0.52))
            h_clump = sh * rng.uniform(0.84, 1.04)

            tmp = bmesh.new()
            bmesh.ops.create_icosphere(tmp, subdivisions=1, radius=1.0)
            for v in tmp.verts:
                v.co.x *= rx * rng.uniform(0.90, 1.10)
                v.co.y *= ry * rng.uniform(0.90, 1.10)
                if v.co.z < 0.0:
                    v.co.z *= h_clump * 0.24
                else:
                    v.co.z *= h_clump * 0.76 * rng.uniform(0.92, 1.08)
            rot_m = rot_deg(yaw=rng.uniform(0.0, 360.0)).to_4x4()
            bmesh.ops.transform(
                tmp,
                matrix=Matrix.Translation(Vector((px, py, z_base + h_clump * 0.24))) @ rot_m,
                verts=tmp.verts,
            )
            bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces)
            dst = bm_dark if (idx % 3 == 0) else (bm_mid if (idx % 3 == 1) else bm_light)
            idx += 1
            vmap = [dst.verts.new(v.co) for v in tmp.verts]
            for f in tmp.faces:
                dst.faces.new([vmap[v.index] for v in f.verts])
            tmp.free()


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
# Studio-Grade PBR Materials (Desktop GLB + Mobile WebGL2 Tags)
# ---------------------------------------------------------------------------

def build_materials():
    mats = {}

    # 1. Packed PBR Stark Plaza Floor Surface (white-granite pavers, cyan fiber-optic grid, Arc Reactor & Helipads)
    mats["board"] = make_textured_pbr_mat(
        "Stark_BoardPBR",
        albedo_path=os.path.join(TEX_DIR, "stark_board_albedo.jpg"),
        normal_path=os.path.join(TEX_DIR, "stark_board_normal.png"),
        rough_path=os.path.join(TEX_DIR, "stark_board_rough.jpg"),
        emissive_path=os.path.join(TEX_DIR, "stark_board_emissive.jpg"),
        metallic=0.10,
        roughness=0.46,
        normal_strength=0.90,
        emission_strength=0.84,
        mobile_mat_type=5,
        mobile_hex="#c4ccd6",
    )

    # 2. Packed PBR Brushed Architectural Titanium Wall Suite (risers, terrace plinths, lobby architectural walls)
    mats["wall"] = make_textured_pbr_mat(
        "Stark_WallPBR",
        albedo_path=os.path.join(TEX_DIR, "stark_wall_albedo.jpg"),
        normal_path=os.path.join(TEX_DIR, "stark_wall_normal.png"),
        rough_path=os.path.join(TEX_DIR, "stark_wall_rough.jpg"),
        metallic=0.58,
        roughness=0.34,
        normal_strength=0.86,
        emission_strength=0.0,
        mobile_mat_type=7,
        mobile_hex="#929fae",
    )

    # Sleek Metallic Stark Alloys (metallic >= 0.54 -> consolidated cleanly into Metal PBR bucket by optimize_glbs!)
    mats["titanium_bright"] = make_diorama_mat("Stark_TitaniumBright", "#d2dce8", roughness=0.22, metallic=0.82, mobile_mat_type=1)
    mats["titanium_chrome"] = make_diorama_mat("Stark_TitaniumChrome", "#b8c5d4", roughness=0.20, metallic=0.86, mobile_mat_type=1)
    mats["titanium_frame"] = make_diorama_mat("Stark_TitaniumFrame", "#9aa8b8", roughness=0.28, metallic=0.76, mobile_mat_type=1)
    mats["titanium_mid"] = make_diorama_mat("Stark_TitaniumMid", "#6c7a8c", roughness=0.34, metallic=0.70, mobile_mat_type=1)
    mats["titanium_dark"] = make_diorama_mat("Stark_TitaniumDark", "#333d4b", roughness=0.40, metallic=0.64, mobile_mat_type=1)
    mats["gunmetal_channel"] = make_diorama_mat("Stark_GunmetalChannel", "#1d242e", roughness=0.46, metallic=0.58, mobile_mat_type=1)
    # Brighter satin titanium-graphite Hover-SUV body so curves & stealth creases pop clearly against the plaza!
    mats["suv_body"] = make_diorama_mat("Stark_SuvBody", "#5a6676", roughness=0.28, metallic=0.72, mobile_mat_type=1)
    mats["suv_trim"] = make_diorama_mat("Stark_SuvTrim", "#a2b0c2", roughness=0.24, metallic=0.82, mobile_mat_type=1)
    mats["case_titanium"] = make_diorama_mat("Stark_CaseTitanium", "#687687", roughness=0.36, metallic=0.68, mobile_mat_type=1)

    # Crisp Matte Architectural Concrete, Granite Apron, Pool Slate & Lush Boxwood Shrubbery (metallic <= 0.14)
    mats["plaza_granite"] = make_diorama_mat("Stark_PlazaGranite", "#cfd6de", roughness=0.58, metallic=0.05, mobile_mat_type=0)
    mats["concrete_white"] = make_diorama_mat("Stark_ConcreteWhite", "#e0e6ec", roughness=0.66, metallic=0.02, mobile_mat_type=0)
    mats["concrete_mid"] = make_diorama_mat("Stark_ConcreteMid", "#b4bdc8", roughness=0.72, metallic=0.04, mobile_mat_type=0)
    mats["mortar_dark"] = make_diorama_mat("Stark_MortarDark", "#232a35", roughness=0.86, metallic=0.04, mobile_mat_type=0)
    mats["pool_bed"] = make_diorama_mat("Stark_PoolBed", "#133544", roughness=0.60, metallic=0.06, mobile_mat_type=0)
    mats["soil_dark"] = make_diorama_mat("Stark_SoilDark", "#2a231c", roughness=0.92, metallic=0.00, mobile_mat_type=0)
    mats["shrub_dark"] = make_diorama_mat("Stark_ShrubDark", "#245420", roughness=0.78, metallic=0.00, mobile_mat_type=0)
    mats["shrub_mid"] = make_diorama_mat("Stark_ShrubMid", "#3f7d2d", roughness=0.74, metallic=0.00, mobile_mat_type=0)
    mats["shrub_light"] = make_diorama_mat("Stark_ShrubLight", "#67a642", roughness=0.70, metallic=0.00, mobile_mat_type=0)

    # Sleek Glossy Dark-Tinted Hover-SUV Panoramic Windshield & Lobby Dark Interior Glass (untouched by optimizer!)
    mats["tinted_glass"] = make_diorama_mat("Stark_TintedGlass", "#0d1b2e", roughness=0.09, metallic=0.22, mobile_mat_type=1)

    # Vivid Electric-Cyan & Accent Emissives (mobile_mat_type=3)
    mats["glow_cyan"] = make_diorama_mat(
        "Stark_GlowCyan", "#22d3ee", roughness=0.16,
        emission_hex="#0ea5e9", emission_strength=4.6, mobile_mat_type=3,
    )
    mats["glow_cyan_hot"] = make_diorama_mat(
        "Stark_GlowCyanHot", "#7dd3fc", roughness=0.14,
        emission_hex="#38bdf8", emission_strength=5.8, mobile_mat_type=3,
    )
    mats["glow_red"] = make_diorama_mat(
        "Stark_GlowRed", "#ef4444", roughness=0.18,
        emission_hex="#ef4444", emission_strength=5.0, mobile_mat_type=3,
    )

    # Translucent Architectural Glass, Electric-Blue Holographic Pylon Shell & Reflecting Pool Water (mobile_mat_type=4)
    mats["arch_glass"] = make_diorama_mat(
        "Stark_ArchGlass", "#9cdaf2", roughness=0.10, metallic=0.06,
        emission_hex="#38bdf8", emission_strength=0.16, alpha=0.28, mobile_mat_type=4,
    )
    mats["arch_glass"].use_backface_culling = False

    mats["holo_cyan"] = make_diorama_mat(
        "Stark_HoloCyan", "#0ea5e9", roughness=0.14, metallic=0.04,
        emission_hex="#22d3ee", emission_strength=2.9, alpha=0.44, mobile_mat_type=4,
    )
    mats["holo_cyan"].use_backface_culling = False

    mats["pool_water"] = make_diorama_mat(
        "Stark_PoolWater", "#297e96", roughness=0.05, metallic=0.14,
        emission_hex="#0ea5e9", emission_strength=0.18, alpha=0.74, mobile_mat_type=4,
    )
    mats["pool_water"].use_backface_culling = False

    return mats


# ---------------------------------------------------------------------------
# 1. Carved 16x12 Stark Plaza Surface + Open-Underneath Helipad Ground Paving
# ---------------------------------------------------------------------------

def build_board_surface(mats):
    rng = random.Random(616)
    tile_specs = {}

    for gy in range(H):
        for gx in range(W):
            coord = (gx, gy)
            if coord in HELIPAD_TILES:
                delta = rng.uniform(-0.012, 0.014)
                top_srgb = hex_vary("#4c5664", delta=delta)
                side_srgb = hex_vary("#36404e", delta=delta * 0.4)
                zt = elev_z(1)          # 0.442
                zb = zt - 0.112         # 0.330 -> crisp 11.2cm cantilevered open-underneath helipad slab!
            elif coord in CENTER_TERRACE_TILES:
                delta = rng.uniform(-0.010, 0.012)
                top_srgb = hex_vary("#cfd7e0", delta=delta)
                side_srgb = hex_vary("#8894a4", delta=delta * 0.4)
                zt = elev_z(1)          # 0.442
                zb = -0.045             # Solid architectural stepped plinth to plaza floor
            else:
                checker = 0.010 if ((gx + gy) % 2 == 0) else -0.008
                delta = checker + rng.uniform(-0.010, 0.010)
                top_srgb = hex_vary("#c8d0da", delta=delta)
                side_srgb = hex_vary("#7c8794", delta=delta * 0.4)
                zt = elev_z(0)          # -0.008
                zb = -0.056

            tile_specs[coord] = {
                "z_top": zt,
                "z_bot": zb,
                "top_srgb": top_srgb,
                "side_srgb": side_srgb,
                "bevel_xy": 0.020 if coord not in ELEV_TILES else 0.018,
                "bevel_z": 0.012,
                "shrink": 0.006,
            }

    objs = []
    floor_obj = build_carved_board_surface(
        "Floor_StarkPlazaGrid",
        W,
        H,
        tile_specs,
        mat=mats["board"],
        wall_mat=mats["wall"],
        wall_uv_scale=1.25,
    )
    objs.append(floor_obj)

    # Dark sealed mortar sub-slab cleanly below the tile seam grooves (top at -0.024 -> 16mm below floor top!)
    bm_m = bmesh.new()
    bm_append_box(bm_m, (0.0, 0.0, -0.056), (W + 0.04, H + 0.04, 0.064))
    objs.append(bm_to_obj(bm_m, "Floor_MortarBack", mats["mortar_dark"]))

    # Ground-level clean architectural plaza paving underneath the 10 open-frame helipad tiles!
    bm_under = bmesh.new()
    for gx, gy in HELIPAD_TILES:
        bx, by = tile_xy(gx, gy, W, H)
        bm_append_box(bm_under, (bx, by, -0.026), (0.988, 0.988, 0.036))
    objs.append(bm_to_obj(bm_under, "Floor_UnderHelipadPaving", mats["concrete_mid"]))

    return objs


# ---------------------------------------------------------------------------
# 2. Sleek Brushed-Titanium Architectural Frame + Recessed Cyan LED Light Bars
# ---------------------------------------------------------------------------

def build_titanium_frame_and_apron(mats):
    """
    Razor-clean satin brushed-titanium perimeter diorama frame surrounding the
    16x12 plaza + extended North lobby/reflecting-pool apron + slim E/W margins:
      - Solid under-tray from SLAB_BOT_Z = -0.380 to -0.300.
      - Satin-silver beveled upper cap lip (z = -0.052..+0.032) & lower plinth rail (-0.380..-0.272).
      - Deeply recessed dark-gunmetal perimeter channel (-0.272..-0.052).
      - Twin recessed glowing electric-cyan horizontal LED light bars along all 4 outer sides!
      - South front rim strictly <= +0.036m for 100% unobstructed camera viewing!
    """
    objs = []
    bm_frame = bmesh.new()
    bm_chrome = bmesh.new()
    bm_chan = bmesh.new()
    bm_cyan = bmesh.new()
    bm_granite = bmesh.new()

    tot_w = X_OUT * 2.0                  # 17.76
    tot_h = Y_NORTH_OUT - Y_SOUTH_OUT    # 14.46
    yc_all = (Y_NORTH_OUT + Y_SOUTH_OUT) * 0.5  # +0.81

    # 1. Solid dark-titanium under-tray & recessed core body (z = -0.380..-0.052)
    bm_append_box(bm_chan, (0.0, yc_all, -0.340), (tot_w - 0.04, tot_h - 0.04, 0.080), bevel=0.012)
    bm_append_box(bm_chan, (0.0, yc_all, -0.185), (tot_w - 0.16, tot_h - 0.16, 0.266))

    # 2. Lower continuous beveled brushed-titanium base plinth rails (z = -0.380..-0.272)
    z_bot_c = -0.326
    h_bot = 0.108
    bm_append_box(bm_frame, (0.0, Y_SOUTH_OUT + FRAME_W * 0.5, z_bot_c), (tot_w, FRAME_W, h_bot), bevel=0.012)
    bm_append_box(bm_frame, (0.0, Y_NORTH_OUT - FRAME_W * 0.5, z_bot_c), (tot_w, FRAME_W, h_bot), bevel=0.012)
    bm_append_box(bm_frame, (-(X_OUT - FRAME_W * 0.5), yc_all, z_bot_c), (FRAME_W, tot_h - 2.0 * FRAME_W + 0.04, h_bot), bevel=0.012)
    bm_append_box(bm_frame, ( (X_OUT - FRAME_W * 0.5), yc_all, z_bot_c), (FRAME_W, tot_h - 2.0 * FRAME_W + 0.04, h_bot), bevel=0.012)

    # 3. Upper continuous beveled brushed-titanium perimeter rim (z = -0.056..+0.032 <= 0.04m!)
    z_top_c = -0.012
    h_top = 0.088
    bm_append_box(bm_frame, (0.0, Y_SOUTH_OUT + FRAME_W * 0.5, z_top_c), (tot_w, FRAME_W, h_top), bevel=0.014)
    bm_append_box(bm_frame, (0.0, Y_NORTH_OUT - FRAME_W * 0.5, z_top_c), (tot_w, FRAME_W, h_top), bevel=0.014)
    bm_append_box(bm_frame, (-(X_OUT - FRAME_W * 0.5), yc_all, z_top_c), (FRAME_W, tot_h - 2.0 * FRAME_W + 0.04, h_top), bevel=0.014)
    bm_append_box(bm_frame, ( (X_OUT - FRAME_W * 0.5), yc_all, z_top_c), (FRAME_W, tot_h - 2.0 * FRAME_W + 0.04, h_top), bevel=0.014)

    # 4. Crisp machined brushed-chrome vertical corner bolsters & mid-span frame dividers (z = -0.376..+0.034)
    for sx in (-1.0, 1.0):
        for y_corner in (Y_SOUTH_OUT + FRAME_W * 0.5, Y_NORTH_OUT - FRAME_W * 0.5):
            bm_append_box(
                bm_chrome,
                (sx * (X_OUT - FRAME_W * 0.5), y_corner, -0.171),
                (FRAME_W + 0.024, FRAME_W + 0.024, 0.410),
                bevel=0.016,
            )
    # Center divider brackets on South/North & West/East framing the twin LED light bars
    for y_face in (Y_SOUTH_OUT + 0.05, Y_NORTH_OUT - 0.05):
        bm_append_box(bm_chrome, (0.0, y_face, -0.165), (0.68, 0.14, 0.225), bevel=0.010)
    for sx in (-1.0, 1.0):
        bm_append_box(bm_chrome, (sx * (X_OUT - 0.05), yc_all, -0.165), (0.14, 0.64, 0.225), bevel=0.010)

    # 5. Twin Recessed Glowing Electric-Cyan Horizontal LED Light Bars along all 4 sides!
    led_z = -0.165
    led_h = 0.046
    led_t = 0.034
    for y_led in (Y_SOUTH_OUT + 0.058, Y_NORTH_OUT - 0.058):
        for seg_cx in (-4.42, 4.42):
            bm_append_box(bm_cyan, (seg_cx, y_led, led_z), (7.10, led_t, led_h), bevel=0.004)
    for sx in (-1.0, 1.0):
        x_led = sx * (X_OUT - 0.058)
        for seg_cy in (yc_all - 3.65, yc_all + 3.65):
            bm_append_box(bm_cyan, (x_led, seg_cy, led_z), (led_t, 5.55, led_h), bevel=0.004)

    # 6. Outer Architectural Granite Apron Slabs (strictly OUTSIDE the 16x12 playable grid!)
    ap_z = -0.036
    ap_h = 0.056  # top at -0.008
    side_len = Y_NORTH_APRON - Y_SOUTH_BOARD
    side_yc = (Y_NORTH_APRON + Y_SOUTH_BOARD) * 0.5
    for sx in (-1.0, 1.0):
        bm_append_box(bm_granite, (sx * 8.240, side_yc, ap_z), (0.450, side_len + 0.02, ap_h))

    # North outer terrace apron surrounding the twin reflecting pools (pools cut out at bx in ±[4.75..7.55], by in [+6.30..+7.38]!)
    bm_append_box(bm_granite, (0.0, 6.822, ap_z), (9.50, 1.615, ap_h))
    for sx in (-1.0, 1.0):
        bm_append_box(bm_granite, (sx * 6.38, 6.158, ap_z), (3.28, 0.285, ap_h))
        bm_append_box(bm_granite, (sx * 6.38, 7.505, ap_z), (3.28, 0.250, ap_h))
        bm_append_box(bm_granite, (sx * 7.785, 6.840, ap_z), (0.470, 1.120, ap_h))

    objs.append(bm_to_obj(bm_frame, "Frame_TitaniumRim", mats["titanium_frame"]))
    objs.append(bm_to_obj(bm_chrome, "Frame_ChromeBolsters", mats["titanium_chrome"]))
    objs.append(bm_to_obj(bm_chan, "Frame_GunmetalChannel", mats["gunmetal_channel"]))
    objs.append(bm_to_obj(bm_cyan, "Frame_PerimeterCyanLED", mats["glow_cyan"]))
    objs.append(bm_to_obj(bm_granite, "Frame_OuterPlazaApron", mats["plaza_granite"]))
    return objs


# ---------------------------------------------------------------------------
# 3. North Outer Rim: Open-Top Cutaway Stark Tower Lobby Facade, Rippled
#    Reflecting Water Pools & Manicured Planter Strips + Cyan Bollard Lights
# ---------------------------------------------------------------------------

def build_north_backdrop_and_pools(mats):
    """
    Signature concept-art North backdrop strictly outside the playable grid (by > +6.06):
      - Open-Top Cutaway Stark Tower Lobby Facade (bx in [-4.52..+4.52], by in [+6.48..+7.48], H~1.44m):
          * Twin OPEN-TOP architectural cutaway brushed-chrome vestibule portal towers
            (matching the concept art's signature architectural section-cut walls!) with
            gleaming curved cylindrical chrome drum columns, recessed glass revolving doors,
            interior glowing cyan lobby floor strips, and crisp silver wall top-caps!
          * Finely mullioned translucent glass curtain wall between the twin vestibules +
            wide 3-step brushed-granite & chrome entrance grand stair (by=+6.08..+6.48).
          * Twin symmetrical finely mullioned flanking glass curtain wings ending in bold
            L-shaped brushed-chrome cutaway wing piers & brimming manicured green boxwood hedges!
      - Twin Symmetrical Sunken Turquoise-Slate Reflecting Water Pools (NW & NE):
          * Crisp beveled white-concrete coping, dark slate basin beds, underwater glowing
            cyan cove-light strips, and subtly faceted rippled upward +Z glossy translucent
            water planes (ZERO Z-fighting!) catching crisp studio specular highlights!
      - NW & NE Outer Corner Manicured Boxwood Planter Strips & 6 Sleek Glowing Electric-Cyan
        Architectural Bollard Lights on the West/East outer aprons (|bx| = 8.24).
    """
    objs = []
    rng = random.Random(709)

    bm_wall = bmesh.new()
    bm_chrome = bmesh.new()
    bm_bright = bmesh.new()
    bm_dark = bmesh.new()
    bm_glass = bmesh.new()
    bm_tint = bmesh.new()
    bm_cyan = bmesh.new()
    bm_conc = bmesh.new()
    bm_soil = bmesh.new()
    bm_sd = bmesh.new()
    bm_sm = bmesh.new()
    bm_sl = bmesh.new()
    bm_pool_bed = bmesh.new()
    bm_water = bmesh.new()

    z_gnd = elev_z(0)  # -0.008

    # --- A. Open-Top Cutaway Stark Tower Lobby Facade (by = +6.48 .. +7.48) ---
    # 1. Wide 3-Step Grand Entrance Staircase (bx in [-1.42..+1.42], by in [+6.08..+6.48])
    for step_i in range(3):
        sy0 = 6.08 + step_i * 0.13
        sy1 = 6.52
        sz_top = z_gnd + (step_i + 1) * 0.048
        bm_append_box(
            bm_conc,
            (0.0, (sy0 + sy1) * 0.5, (z_gnd + sz_top) * 0.5),
            (2.86 - step_i * 0.04, sy1 - sy0, sz_top - z_gnd),
            bevel=0.004,
        )
        bm_append_box(bm_bright, (0.0, sy0 + 0.012, sz_top - 0.004), (2.86 - step_i * 0.04, 0.022, 0.012))

    # Lobby raised marble threshold floor (bx in [-4.50..+4.50], by in [+6.52..+7.46], top z=+0.136)
    bm_append_box(bm_conc, (0.0, 6.99, 0.064), (8.96, 0.94, 0.144))

    # 2. Twin OPEN-TOP Cutaway Brushed-Chrome Vestibule Portal Towers (bx = -1.78 & +1.78, H = 1.44m!)
    # True architectural section-cut walls (open hollow top with gleaming silver cutaway lip!) — matches concept art 1:1!
    vest_h = 1.44
    for sx in (-1.0, 1.0):
        vx = sx * 1.78
        vy_front = 6.58
        vy_back = 7.42
        vy_mid = (vy_front + vy_back) * 0.5
        wt = 0.13  # Crisp architectural cutaway wall thickness!

        # U-shaped perimeter structural walls (Left, Right, Rear) + crisp bright top section-cut wall caps!
        bm_append_box(bm_chrome, (vx - 0.54, vy_mid, z_gnd + vest_h * 0.5), (wt, 0.84, vest_h), bevel=0.008)
        bm_append_box(bm_chrome, (vx + 0.54, vy_mid, z_gnd + vest_h * 0.5), (wt, 0.84, vest_h), bevel=0.008)
        bm_append_box(bm_wall, (vx, vy_back - wt * 0.5, z_gnd + vest_h * 0.5), (1.16, wt, vest_h), bevel=0.008)

        # Gleaming bright silver top section-cut coping rims around the OPEN hollow cutaway vestibule top!
        bm_append_box(bm_bright, (vx - 0.54, vy_mid, z_gnd + vest_h + 0.014), (wt + 0.028, 0.88, 0.032), bevel=0.005)
        bm_append_box(bm_bright, (vx + 0.54, vy_mid, z_gnd + vest_h + 0.014), (wt + 0.028, 0.88, 0.032), bevel=0.005)
        bm_append_box(bm_bright, (vx, vy_back - wt * 0.5, z_gnd + vest_h + 0.014), (1.22, wt + 0.028, 0.032), bevel=0.005)
        # Front horizontal lintel beam bridging the twin chrome drums (leaves interior hollow behind it!)
        bm_append_box(bm_chrome, (vx, vy_front + 0.07, z_gnd + vest_h - 0.08), (1.12, 0.16, 0.16), bevel=0.008)
        bm_append_box(bm_bright, (vx, vy_front + 0.07, z_gnd + vest_h + 0.014), (1.18, 0.19, 0.032), bevel=0.005)

        # Recessed interior dark granite floor + subtle glowing cyan lobby threshold accent inside open vestibule!
        bm_append_box(bm_dark, (vx, vy_mid, z_gnd + 0.155), (0.94, 0.68, 0.04))
        bm_append_box(bm_cyan, (vx, vy_front + 0.28, z_gnd + 0.180), (0.72, 0.045, 0.016))

        # Signature Twin Bold Gleaming Brushed-Chrome Cylindrical Corner Drum Columns!
        for c_off in (-0.42, 0.42):
            cx_col = vx + c_off
            bm_append_cyl(bm_bright, (cx_col, vy_front + 0.05, z_gnd + (vest_h - 0.02) * 0.5), 0.185, 0.185, vest_h - 0.02, segs=14)
            bm_append_cyl(bm_dark, (cx_col, vy_front + 0.05, z_gnd + 0.065), 0.198, 0.198, 0.13, segs=14)
            bm_append_cyl(bm_chrome, (cx_col, vy_front + 0.05, z_gnd + vest_h * 0.48), 0.195, 0.195, 0.038, segs=14)
            bm_append_cyl(bm_chrome, (cx_col, vy_front + 0.05, z_gnd + vest_h - 0.09), 0.198, 0.198, 0.044, segs=14)

        # Recessed glossy dark-tinted lobby revolving entrance doors & crisp vertical chrome door stiles!
        bm_append_box(bm_tint, (vx, vy_front + 0.34, z_gnd + 0.66), (0.64, 0.04, 1.02))
        bm_append_box(bm_bright, (vx, vy_front + 0.31, z_gnd + 0.66), (0.04, 0.06, 1.02))
        bm_append_box(bm_bright, (vx, vy_front + 0.31, z_gnd + 0.96), (0.66, 0.06, 0.04))
        bm_append_box(bm_glass, (vx, vy_front + 0.12, z_gnd + 1.14), (0.60, 0.022, 0.24))

    # 3. Central Finely-Mullioned Translucent Glass Curtain Wall Linking Twin Vestibules (bx in [-1.18..+1.18])
    curt_h = 1.24
    bm_append_box(bm_glass, (0.0, 6.96, z_gnd + 0.14 + (curt_h - 0.14) * 0.5), (2.34, 0.024, curt_h - 0.14))
    bm_append_box(bm_bright, (0.0, 6.96, z_gnd + curt_h + 0.025), (2.46, 0.13, 0.065), bevel=0.008)
    bm_append_box(bm_bright, (0.0, 6.94, z_gnd + 0.88), (2.36, 0.065, 0.036))
    bm_append_box(bm_dark, (0.0, 6.96, z_gnd + 0.16), (2.38, 0.085, 0.055))
    # 7 crisp vertical brushed-chrome curtain-wall structural fin mullions!
    for k in range(7):
        mx = -0.96 + k * 0.32
        bm_append_box(bm_chrome, (mx, 6.94, z_gnd + 0.14 + (curt_h - 0.12) * 0.5), (0.040, 0.092, curt_h - 0.12))

    # 4. Twin Symmetrical Finely-Mullioned Flanking Glass Curtain Wings + L-Shaped Chrome Cutaway End Piers!
    wing_h = 1.22
    for sx in (-1.0, 1.0):
        x_in = sx * 2.38
        x_out = sx * 4.44
        x_mid = (x_in + x_out) * 0.5
        w_len = abs(x_out - x_in)

        bm_append_box(bm_glass, (x_mid, 7.16, z_gnd + 0.14 + (wing_h - 0.14) * 0.5), (w_len, 0.024, wing_h - 0.14))
        bm_append_box(bm_bright, (x_mid, 7.16, z_gnd + wing_h + 0.028), (w_len + 0.12, 0.13, 0.068), bevel=0.008)
        bm_append_box(bm_bright, (x_mid, 7.13, z_gnd + 0.80), (w_len, 0.062, 0.034))
        bm_append_box(bm_dark, (x_mid, 7.16, z_gnd + 0.15), (w_len + 0.04, 0.095, 0.055))
        # 7 slender vertical brushed-chrome fin mullions per wing (exact architectural curtain-wall rhythm!)
        for k in range(7):
            fx = x_in + sx * (0.20 + k * 0.30)
            bm_append_box(bm_chrome, (fx, 7.13, z_gnd + 0.14 + (wing_h - 0.12) * 0.5), (0.040, 0.105, wing_h - 0.12))

        # Bold L-shaped brushed-chrome cutaway architectural end pier wrapping forward (exact concept-art match!)
        bm_append_box(bm_chrome, (x_out, 7.05, z_gnd + (wing_h + 0.10) * 0.5), (0.16, 0.62, wing_h + 0.10), bevel=0.010)
        bm_append_box(bm_chrome, (x_out - sx * 0.18, 6.76, z_gnd + (wing_h + 0.06) * 0.5), (0.28, 0.15, wing_h + 0.06), bevel=0.010)
        bm_append_box(bm_bright, (x_out, 7.05, z_gnd + wing_h + 0.115), (0.19, 0.66, 0.036), bevel=0.005)
        bm_append_box(bm_bright, (x_out - sx * 0.18, 6.76, z_gnd + wing_h + 0.078), (0.31, 0.18, 0.036), bevel=0.005)

        # Long lush manicured green boxwood planter strip hugging each glass wing (by = +6.76)!
        pl_x = sx * 3.34
        bm_append_box(bm_conc, (pl_x, 6.76, z_gnd + 0.095), (1.76, 0.36, 0.19), bevel=0.008)
        bm_append_box(bm_soil, (pl_x, 6.76, z_gnd + 0.182), (1.64, 0.26, 0.026))
        bm_append_shrub_cluster(bm_sd, bm_sm, bm_sl, pl_x, 6.76, z_gnd + 0.185, 1.62, 0.27, 0.23, rng)

        # Crisp white-concrete planter box right in front of each vestibule pier (by = +6.28)!
        ent_px = sx * 1.98
        bm_append_box(bm_conc, (ent_px, 6.28, z_gnd + 0.085), (0.88, 0.28, 0.17), bevel=0.008)
        bm_append_box(bm_soil, (ent_px, 6.28, z_gnd + 0.162), (0.78, 0.20, 0.022))
        bm_append_shrub_cluster(bm_sd, bm_sm, bm_sl, ent_px, 6.28, z_gnd + 0.165, 0.76, 0.20, 0.18, rng)

    # --- B. Twin Symmetrical Sunken Architectural Reflecting Water Pools (NW & NE, by = +6.30..+7.38) ---
    for sx in (-1.0, 1.0):
        px_c = sx * 6.15     # spans bx in [4.75 .. 7.55] -> 2.80m wide!
        py_c = 6.84          # spans by in [6.30 .. 7.38] -> 1.08m deep!
        pw = 2.80
        pd = 1.08
        z_bed = -0.155
        z_wat = -0.024       # 131mm above pool floor, 50mm below coping top -> ZERO Z-fighting!

        # Dark slate recessed pool basin bed + 4 inner basin walls
        bm_append_box(bm_pool_bed, (px_c, py_c, z_bed - 0.025), (pw + 0.08, pd + 0.08, 0.050))
        bm_append_box(bm_pool_bed, (px_c, py_c - pd * 0.5 - 0.03, -0.075), (pw + 0.12, 0.06, 0.175))
        bm_append_box(bm_pool_bed, (px_c, py_c + pd * 0.5 + 0.03, -0.075), (pw + 0.12, 0.06, 0.175))
        bm_append_box(bm_pool_bed, (px_c - pw * 0.5 - 0.03, py_c, -0.075), (0.06, pd + 0.06, 0.175))
        bm_append_box(bm_pool_bed, (px_c + pw * 0.5 + 0.03, py_c, -0.075), (0.06, pd + 0.06, 0.175))

        # Crisp beveled architectural coping lip surrounding the pool (top at z = +0.024) + inner chrome water edge!
        cw = 0.095
        cz = 0.002
        ch = 0.044
        bm_append_box(bm_conc, (px_c, py_c - pd * 0.5 - cw * 0.5, cz), (pw + cw * 2.0, cw, ch), bevel=0.006)
        bm_append_box(bm_conc, (px_c, py_c + pd * 0.5 + cw * 0.5, cz), (pw + cw * 2.0, cw, ch), bevel=0.006)
        bm_append_box(bm_conc, (px_c - pw * 0.5 - cw * 0.5, py_c, cz), (cw, pd + 0.02, ch), bevel=0.006)
        bm_append_box(bm_conc, (px_c + pw * 0.5 + cw * 0.5, py_c, cz), (cw, pd + 0.02, ch), bevel=0.006)

        # Underwater glowing electric-cyan cove light bars tucked cleanly along N/S inner pool walls (z = -0.082)
        bm_append_box(bm_cyan, (px_c, py_c - pd * 0.5 + 0.024, -0.082), (pw - 0.16, 0.026, 0.024))
        bm_append_box(bm_cyan, (px_c, py_c + pd * 0.5 - 0.024, -0.082), (pw - 0.16, 0.026, 0.024))
        # Subtle submerged architectural stepping weir baffles
        for bx_off in (-0.82, 0.0, 0.82):
            bm_append_box(bm_dark, (px_c + bx_off, py_c, -0.105), (0.14, pd - 0.18, 0.045))

        # Subtly Rippled Upward-Facing (+Z normal!) Glossy Translucent Reflecting Water Sheet!
        # 8x3 clean grid with gentle 4mm sculptural wave crests so studio light sparkles organically!
        nx, ny = 8, 3
        w_hx = pw * 0.5 + 0.004
        w_hy = pd * 0.5 + 0.004
        grid_v = []
        for iy in range(ny + 1):
            row = []
            fy = iy / ny
            wy = py_c - w_hy + fy * (2.0 * w_hy)
            for ix in range(nx + 1):
                fx = ix / nx
                wx = px_c - w_hx + fx * (2.0 * w_hx)
                # Keep perimeter flush, subtle architectural breeze ripple across interior
                interior = math.sin(fx * math.pi) * math.sin(fy * math.pi)
                dz = 0.0055 * interior * math.sin(fx * 9.5 + fy * 4.5 + (0.0 if sx < 0 else 1.7))
                row.append(bm_water.verts.new(Vector((wx, wy, z_wat + dz))))
            grid_v.append(row)
        for iy in range(ny):
            for ix in range(nx):
                bm_water.faces.new((
                    grid_v[iy][ix],
                    grid_v[iy][ix + 1],
                    grid_v[iy + 1][ix + 1],
                    grid_v[iy + 1][ix],
                ))

    # --- C. NW & NE Outer Corner Lush Manicured Boxwood Planter Strips (|bx| = 8.08..8.40, by = +6.14..+7.46) ---
    for sx in (-1.0, 1.0):
        cx_p = sx * 8.16
        bm_append_box(bm_conc, (cx_p, 6.82, z_gnd + 0.085), (0.44, 1.38, 0.17), bevel=0.008)
        bm_append_box(bm_soil, (cx_p, 6.82, z_gnd + 0.162), (0.34, 1.26, 0.022))
        bm_append_shrub_cluster(bm_sd, bm_sm, bm_sl, cx_p, 6.82, z_gnd + 0.165, 0.34, 1.24, 0.22, rng)

    # --- D. 6 Sleek Glowing Electric-Cyan Architectural Bollard Lights on West/East Outer Aprons (|bx| = 8.24!) ---
    for sx in (-1.0, 1.0):
        for by_b in (-4.85, 3.35, 5.75):
            bx_b = sx * 8.24
            bm_append_cyl(bm_dark, (bx_b, by_b, z_gnd + 0.022), 0.086, 0.080, 0.044, segs=10)
            bm_append_cyl(bm_chrome, (bx_b, by_b, z_gnd + 0.102), 0.060, 0.060, 0.120, segs=10)
            bm_append_cyl(bm_cyan, (bx_b, by_b, z_gnd + 0.248), 0.052, 0.052, 0.175, segs=10)
            for ang_g in (0.0, math.pi * 0.5, math.pi, math.pi * 1.5):
                bm_append_box(
                    bm_chrome,
                    (bx_b + 0.056 * math.cos(ang_g), by_b + 0.056 * math.sin(ang_g), z_gnd + 0.248),
                    (0.015, 0.015, 0.180),
                )
            bm_append_cyl(bm_bright, (bx_b, by_b, z_gnd + 0.348), 0.068, 0.062, 0.030, segs=10)

    objs.append(bm_to_obj(bm_wall, "Backdrop_LobbyWalls", mats["wall"], box_uv_scale=1.1))
    objs.append(bm_to_obj(bm_chrome, "Backdrop_LobbyChrome", mats["titanium_chrome"]))
    objs.append(bm_to_obj(bm_bright, "Backdrop_LobbyTrim", mats["titanium_bright"]))
    objs.append(bm_to_obj(bm_dark, "Backdrop_LobbyDark", mats["titanium_dark"]))
    objs.append(bm_to_obj(bm_glass, "Backdrop_LobbyGlass", mats["arch_glass"]))
    objs.append(bm_to_obj(bm_tint, "Backdrop_LobbyDoors", mats["tinted_glass"]))
    objs.append(bm_to_obj(bm_cyan, "Backdrop_CyanAccents", mats["glow_cyan"]))
    objs.append(bm_to_obj(bm_conc, "Backdrop_ConcretePlanters", mats["concrete_white"]))
    objs.append(bm_to_obj(bm_soil, "Backdrop_PlanterSoil", mats["soil_dark"]))
    objs.append(bm_to_obj(bm_sd, "Backdrop_ShrubsDark", mats["shrub_dark"]))
    objs.append(bm_to_obj(bm_sm, "Backdrop_ShrubsMid", mats["shrub_mid"]))
    objs.append(bm_to_obj(bm_sl, "Backdrop_ShrubsLight", mats["shrub_light"]))
    objs.append(bm_to_obj(bm_pool_bed, "Backdrop_PoolBasins", mats["pool_bed"]))
    objs.append(bm_to_obj(bm_water, "Backdrop_ReflectingWater", mats["pool_water"], smooth=True))
    return objs


# ---------------------------------------------------------------------------
# 4. Central 2x2 Raised Arc Reactor Terrace: Wide N/S Brushed-Steel Stairs,
#    Translucent Glass Railings (+ Stair Balustrades) & Lush Corner Planters
# ---------------------------------------------------------------------------

def build_central_terrace_details(mats):
    """
    Enhances the Central 2x2 Raised Glowing Arc Reactor Terrace ((7,5),(8,5),(7,6),(8,6),
    bx in [-1.0..+1.0], by in [-1.0..+1.0], top at elev_z(1)=0.442):
      - Crisp brushed-chrome upper fascia trim & glowing cyan lower cove light strip
        wrapping exposed West/East risers (strictly offset >= 14mm outward, zero Z-fighting!).
      - Wide brushed-steel staircases on North (by=+1.00..+1.40, onto clear (7,4)/(8,4))
        and South (by=-1.00..-1.40, onto clear (7,7)/(8,7)) with bright silver step nosings
        and sleek sloped translucent glass & brushed-chrome stair balustrades!
      - Sleek translucent architectural glass safety railings with brushed-chrome posts
        strictly along outer perimeter (>= 0.455m from tile centers!).
      - 4 lush green concrete corner planter boxes brimming with 3-tone boxwood shrubs
        nestled cleanly into the North & South stair flanks!
    """
    objs = []
    rng = random.Random(404)
    z_gnd = elev_z(0)   # -0.008
    z_plat = elev_z(1)  #  0.442

    bm_chrome = bmesh.new()
    bm_bright = bmesh.new()
    bm_dark = bmesh.new()
    bm_glass = bmesh.new()
    bm_cyan = bmesh.new()
    bm_conc = bmesh.new()
    bm_soil = bmesh.new()
    bm_sd = bmesh.new()
    bm_sm = bmesh.new()
    bm_sl = bmesh.new()

    # 1. Architectural titanium plinth trim & glowing cyan lower riser cove strip on W/E faces
    for sx in (-1.0, 1.0):
        bm_append_box(bm_chrome, (sx * 1.012, 0.0, z_plat - 0.030), (0.028, 2.02, 0.044))
        bm_append_box(bm_dark, (sx * 1.010, 0.0, z_gnd + 0.046), (0.024, 1.96, 0.092))
        bm_append_box(bm_cyan, (sx * 1.022, 0.0, z_gnd + 0.056), (0.015, 1.84, 0.020))

    # 2. Translucent Architectural Glass Railings with Brushed-Chrome Posts (>= 0.455m from every tile center!)
    def add_glass_railing(p0, p1):
        x0, y0 = p0
        x1, y1 = p1
        dx, dy = x1 - x0, y1 - y0
        length = math.hypot(dx, dy)
        if length < 0.04:
            return
        mx, my = (x0 + x1) * 0.5, (y0 + y1) * 0.5
        rm = rot_deg(yaw=math.degrees(math.atan2(dy, dx)))
        rail_h = 0.224
        bm_append_box(bm_dark, (mx, my, z_plat + 0.016), (length, 0.026, 0.032), rot_mat3=rm)
        bm_append_box(bm_glass, (mx, my, z_plat + 0.120), (max(0.02, length - 0.02), 0.010, 0.174), rot_mat3=rm)
        bm_append_box(bm_bright, (mx, my, z_plat + rail_h), (length + 0.016, 0.028, 0.020), rot_mat3=rm)
        n_posts = max(2, int(round(length / 0.48)) + 1)
        for i in range(n_posts):
            t = i / (n_posts - 1)
            px = x0 + dx * t
            py = y0 + dy * t
            pw = 0.030 if (i == 0 or i == n_posts - 1) else 0.018
            bm_append_box(bm_chrome, (px, py, z_plat + rail_h * 0.5), (pw, pw, rail_h + 0.010))

    terrace_rails = [
        ((-0.97, -0.97), (-0.97,  0.97)),  # West edge
        (( 0.97, -0.97), ( 0.97,  0.97)),  # East edge
        ((-0.97,  0.97), (-0.48,  0.97)),  # North-West wing return
        (( 0.48,  0.97), ( 0.97,  0.97)),  # North-East wing return
        ((-0.97, -0.97), (-0.48, -0.97)),  # South-West wing return
        (( 0.48, -0.97), ( 0.97, -0.97)),  # South-East wing return
    ]
    for a, b in terrace_rails:
        add_glass_railing(a, b)

    # 3. Wide Brushed-Steel Staircases on South & North + Sloped Translucent Glass Balustrades!
    stair_w = 0.84
    stair_run = 0.40
    stair_steps = 6
    stair_defs = [
        ("Center_StairS", 0.0, -1.20, '+Y'),
        ("Center_StairN", 0.0,  1.20, '-Y'),
    ]
    for sname, sx_c, sy_c, sdir in stair_defs:
        objs.extend(build_sculpted_staircase(
            sname, sx_c, sy_c, z_gnd, z_plat, sdir,
            width=stair_w, mat=mats["titanium_mid"], steps=stair_steps, run=stair_run,
            side_curbs=True, curb_mat=mats["titanium_dark"],
        ))
        step_d = stair_run / stair_steps
        step_h = (z_plat - z_gnd) / stair_steps
        climb_sgn = 1.0 if sdir == '+Y' else -1.0
        for i in range(stair_steps):
            u_front = -stair_run * 0.5 + i * step_d + 0.008
            zs = z_gnd + (i + 1) * step_h
            if i == stair_steps - 1:
                zs = min(zs, z_plat - 0.006)
            wy = sy_c + climb_sgn * u_front
            bm_append_box(bm_bright, (sx_c, wy, zs - 0.003), (stair_w - 0.014, 0.022, 0.012))

        for rx in (-(stair_w * 0.5 + 0.036), (stair_w * 0.5 + 0.036)):
            y_low = sy_c - climb_sgn * (stair_run * 0.5 - 0.01)
            y_high = sy_c + climb_sgn * (stair_run * 0.5 + 0.01)
            p_b_foot = Vector((rx, y_low, z_gnd))
            p_b_top = Vector((rx, y_low, z_gnd + 0.215))
            p_t_top = Vector((rx, y_high, z_plat + 0.224))
            p_t_foot = Vector((rx, y_high, z_plat - 0.01))
            bm_append_tube_path(bm_chrome, [p_b_foot, p_b_top], radius=0.014, segs=6)
            bm_append_tube_path(bm_chrome, [p_t_foot, p_t_top], radius=0.014, segs=6)
            bm_append_tube_path(bm_bright, [p_b_top, p_t_top], radius=0.015, segs=6)
            # Sleek translucent glass panel inset inside the sloped stair railing (matches concept art!)
            bm_append_sloped_glass_quad(
                bm_glass,
                (rx, y_low, z_gnd + 0.06),
                (rx, y_high, z_plat + 0.03),
                (rx, y_high, z_plat + 0.205),
                (rx, y_low, z_gnd + 0.200),
                thickness=0.010,
            )

    # 4. 4 Lush Green Concrete Corner Planter Boxes Nestled Against the Stair Flanks!
    for sy in (-1.0, 1.0):
        for sx in (-1.0, 1.0):
            px = sx * 0.745
            py = sy * 1.110
            bm_append_box(bm_conc, (px, py, z_gnd + 0.095), (0.44, 0.19, 0.19), bevel=0.006)
            bm_append_box(bm_soil, (px, py, z_gnd + 0.180), (0.37, 0.130, 0.020))
            bm_append_shrub_cluster(bm_sd, bm_sm, bm_sl, px, py, z_gnd + 0.184, 0.38, 0.145, 0.165, rng)

    objs.append(bm_to_obj(bm_chrome, "Center_ChromeRailPosts", mats["titanium_chrome"]))
    objs.append(bm_to_obj(bm_bright, "Center_BrightRails", mats["titanium_bright"]))
    objs.append(bm_to_obj(bm_dark, "Center_DarkTrim", mats["titanium_dark"]))
    objs.append(bm_to_obj(bm_glass, "Center_ArchGlassRails", mats["arch_glass"]))
    objs.append(bm_to_obj(bm_cyan, "Center_CyanCoveTrim", mats["glow_cyan"]))
    objs.append(bm_to_obj(bm_conc, "Center_FlankPlanters", mats["concrete_white"]))
    objs.append(bm_to_obj(bm_soil, "Center_PlanterSoil", mats["soil_dark"]))
    objs.append(bm_to_obj(bm_sd, "Center_ShrubsDark", mats["shrub_dark"]))
    objs.append(bm_to_obj(bm_sm, "Center_ShrubsMid", mats["shrub_mid"]))
    objs.append(bm_to_obj(bm_sl, "Center_ShrubsLight", mats["shrub_light"]))
    return objs


# ---------------------------------------------------------------------------
# 5. Twin Flanking Elevated Cantilevered Stark Helipad Decks, Steel Support
#    Trusses, Double-Bar Silver Safety Railings & Wide 7-Step South Stairs
# ---------------------------------------------------------------------------

def build_helipad_decks(mats):
    """
    Enhances the Twin Flanking Elevated Stark Helipad Decks:
      - West Helipad: (1,4),(1,5),(1,6),(1,7),(2,5) -> wide 7-step South stair onto clear (1,8)!
      - East Helipad: (14,4),(14,5),(14,6),(14,7),(13,6) -> wide 7-step South stair onto clear (14,8)!
    """
    objs = []
    z_gnd = elev_z(0)   # -0.008
    z_plat = elev_z(1)  #  0.442

    bm_dark = bmesh.new()
    bm_mid = bmesh.new()
    bm_chrome = bmesh.new()
    bm_bright = bmesh.new()
    bm_cyan = bmesh.new()

    # --- A. Under-Deck Soffits, Cross-Beams & Cantilevered Steel Truss Columns ---
    for gx, gy in HELIPAD_TILES:
        bx, by = tile_xy(gx, gy, W, H)
        bm_append_box(bm_dark, (bx, by, 0.320), (0.94, 0.94, 0.026))
        for ry in (-0.30, 0.0, 0.30):
            bm_append_box(bm_mid, (bx, by + ry, 0.294), (0.90, 0.052, 0.032))

    west_cols = [
        (-6.86,  1.86), (-6.14,  1.86),
        (-6.86,  0.00), (-6.14,  0.00),
        (-6.86, -1.86), (-6.14, -1.86),
    ]
    east_cols = [
        ( 6.86,  1.86), ( 6.14,  1.86),
        ( 6.86,  0.00), ( 6.14,  0.00),
        ( 6.86, -1.86), ( 6.14, -1.86),
    ]
    col_h = 0.312
    for cx, cy in (west_cols + east_cols):
        bm_append_box(bm_dark, (cx, cy, z_gnd + 0.018), (0.165, 0.165, 0.036), bevel=0.004)
        bm_append_box(bm_mid, (cx - 0.042, cy, z_gnd + col_h * 0.5), (0.026, 0.112, col_h))
        bm_append_box(bm_mid, (cx + 0.042, cy, z_gnd + col_h * 0.5), (0.026, 0.112, col_h))
        bm_append_box(bm_dark, (cx, cy, z_gnd + col_h * 0.5), (0.068, 0.032, col_h))
        bm_append_box(bm_dark, (cx, cy, 0.292), (0.160, 0.160, 0.034), bevel=0.004)

    # Diagonal Steel X-Brace Trusses between paired helipad legs
    x_brace_pairs = [
        ((-6.86,  1.86), (-6.14,  1.86)),
        ((-6.86, -1.86), (-6.14, -1.86)),
        ((-6.86,  1.86), (-6.86,  0.00)),
        ((-6.86,  0.00), (-6.86, -1.86)),
        (( 6.86,  1.86), ( 6.14,  1.86)),
        (( 6.86, -1.86), ( 6.14, -1.86)),
        (( 6.86,  1.86), ( 6.86,  0.00)),
        (( 6.86,  0.00), ( 6.86, -1.86)),
    ]
    for (x0, y0), (x1, y1) in x_brace_pairs:
        p0b, p0t = Vector((x0, y0, z_gnd + 0.04)), Vector((x0, y0, 0.280))
        p1b, p1t = Vector((x1, y1, z_gnd + 0.04)), Vector((x1, y1, 0.280))
        bm_append_tube_path(bm_dark, [p0b, p1t], radius=0.017, segs=5)
        bm_append_tube_path(bm_dark, [p1b, p0t], radius=0.017, segs=5)

    # Diagonal Cantilevered Support Struts cradling projecting (2,5) & (13,6) wings!
    for y_st in (0.16, 0.84):
        bm_append_tube_path(bm_mid, [Vector((-6.14, y_st, z_gnd + 0.05)), Vector((-5.14, y_st, 0.296))], radius=0.026, segs=6)
        bm_append_box(bm_dark, (-5.14, y_st, 0.294), (0.12, 0.12, 0.036))
    for y_st in (-0.84, -0.16):
        bm_append_tube_path(bm_mid, [Vector(( 6.14, y_st, z_gnd + 0.05)), Vector(( 5.14, y_st, 0.296))], radius=0.026, segs=6)
        bm_append_box(bm_dark, ( 5.14, y_st, 0.294), (0.12, 0.12, 0.036))

    # --- B. Sleek Satin-Silver Deck Fascia Girder + Slim Recessed Cyan Under-Lip Strip ---
    def add_fascia_edge(p0, p1):
        x0, y0 = p0
        x1, y1 = p1
        dx, dy = x1 - x0, y1 - y0
        length = math.hypot(dx, dy)
        mx, my = (x0 + x1) * 0.5, (y0 + y1) * 0.5
        rm = rot_deg(yaw=math.degrees(math.atan2(dy, dx)))
        bm_append_box(bm_bright, (mx, my, 0.394), (length + 0.024, 0.026, 0.046), rot_mat3=rm)
        bm_append_box(bm_dark, (mx, my, 0.348), (length + 0.012, 0.022, 0.040), rot_mat3=rm)
        bm_append_box(bm_cyan, (mx, my, 0.354), (max(0.02, length - 0.08), 0.016, 0.014), rot_mat3=rm)

    west_fascia = [
        ((-7.014, -2.014), (-7.014,  2.014)),
        ((-7.014,  2.014), (-5.986,  2.014)),
        ((-5.986,  2.014), (-5.986,  1.014)),
        ((-5.986,  1.014), (-4.986,  1.014)),
        ((-4.986,  1.014), (-4.986, -0.014)),
        ((-4.986, -0.014), (-5.986, -0.014)),
        ((-5.986, -0.014), (-5.986, -2.014)),
        ((-5.986, -2.014), (-7.014, -2.014)),
    ]
    east_fascia = [
        (( 7.014, -2.014), ( 7.014,  2.014)),
        (( 7.014,  2.014), ( 5.986,  2.014)),
        (( 5.986,  2.014), ( 5.986,  0.014)),
        (( 5.986,  0.014), ( 4.986,  0.014)),
        (( 4.986,  0.014), ( 4.986, -1.014)),
        (( 4.986, -1.014), ( 5.986, -1.014)),
        (( 5.986, -1.014), ( 5.986, -2.014)),
        (( 5.986, -2.014), ( 7.014, -2.014)),
    ]
    for a, b in (west_fascia + east_fascia):
        add_fascia_edge(a, b)

    # --- C. Open Brushed-Silver Double-Bar Safety Railings (>= 0.455m from every tile center!) ---
    def add_silver_railing(p0, p1):
        x0, y0 = p0
        x1, y1 = p1
        dx, dy = x1 - x0, y1 - y0
        length = math.hypot(dx, dy)
        if length < 0.04:
            return
        mx, my = (x0 + x1) * 0.5, (y0 + y1) * 0.5
        rm = rot_deg(yaw=math.degrees(math.atan2(dy, dx)))
        rail_h = 0.215
        bm_append_box(bm_dark, (mx, my, z_plat + 0.014), (length, 0.024, 0.026), rot_mat3=rm)
        bm_append_box(bm_bright, (mx, my, z_plat + rail_h), (length + 0.016, 0.024, 0.020), rot_mat3=rm)
        bm_append_box(bm_chrome, (mx, my, z_plat + rail_h * 0.54), (length, 0.018, 0.015), rot_mat3=rm)
        n_posts = max(2, int(round(length / 0.52)) + 1)
        for i in range(n_posts):
            t = i / (n_posts - 1)
            px = x0 + dx * t
            py = y0 + dy * t
            pw = 0.026 if (i == 0 or i == n_posts - 1) else 0.018
            bm_append_box(bm_chrome, (px, py, z_plat + rail_h * 0.5), (pw, pw, rail_h + 0.008))

    # Leave crisp 0.78m South stair opening on (1,7) at bx in [-6.89..-6.11] and (14,7) at bx in [+6.11..+6.89]!
    west_rails = [
        ((-6.97, -1.97), (-6.97,  1.97)),
        ((-6.97,  1.97), (-6.03,  1.97)),
        ((-6.03,  1.97), (-6.03,  0.97)),
        ((-6.03,  0.97), (-5.03,  0.97)),
        ((-5.03,  0.97), (-5.03,  0.03)),
        ((-5.03,  0.03), (-6.03,  0.03)),
        ((-6.03,  0.03), (-6.03, -1.97)),
        ((-6.97, -1.97), (-6.89, -1.97)),
        ((-6.11, -1.97), (-6.03, -1.97)),
    ]
    east_rails = [
        (( 6.97, -1.97), ( 6.97,  1.97)),
        (( 6.97,  1.97), ( 6.03,  1.97)),
        (( 6.03,  1.97), ( 6.03, -0.03)),
        (( 6.03, -0.03), ( 5.03, -0.03)),
        (( 5.03, -0.03), ( 5.03, -0.97)),
        (( 5.03, -0.97), ( 6.03, -0.97)),
        (( 6.03, -0.97), ( 6.03, -1.97)),
        (( 6.97, -1.97), ( 6.89, -1.97)),
        (( 6.11, -1.97), ( 6.03, -1.97)),
    ]
    for a, b in (west_rails + east_rails):
        add_silver_railing(a, b)

    # --- D. Twin Wide 7-Step Brushed-Steel South Helipad Staircases onto clear (1,8) & (14,8)! ---
    stair_w = 0.72
    stair_run = 0.44
    stair_steps = 7
    for sname, sx_c in (("Helipad_StairW", -6.50), ("Helipad_StairE", 6.50)):
        sy_c = -2.22  # spans by = -2.44 .. -2.00 cleanly inside clear tile (1,8)/(14,8), climbing +Y!
        objs.extend(build_sculpted_staircase(
            sname, sx_c, sy_c, z_gnd, z_plat, '+Y',
            width=stair_w, mat=mats["titanium_mid"], steps=stair_steps, run=stair_run,
            side_curbs=True, curb_mat=mats["titanium_dark"],
        ))
        step_d = stair_run / stair_steps
        step_h = (z_plat - z_gnd) / stair_steps
        for i in range(stair_steps):
            u_front = -stair_run * 0.5 + i * step_d + 0.007
            zs = z_gnd + (i + 1) * step_h
            if i == stair_steps - 1:
                zs = min(zs, z_plat - 0.006)
            bm_append_box(bm_bright, (sx_c, sy_c + u_front, zs - 0.003), (stair_w - 0.014, 0.022, 0.012))

        for rx_off in (-(stair_w * 0.5 + 0.036), (stair_w * 0.5 + 0.036)):
            rx = sx_c + rx_off
            y_low = sy_c - stair_run * 0.5 + 0.01
            y_high = sy_c + stair_run * 0.5 + 0.01
            p_bf = Vector((rx, y_low, z_gnd))
            p_bt = Vector((rx, y_low, z_gnd + 0.21))
            p_tt = Vector((rx, y_high, z_plat + 0.215))
            p_tf = Vector((rx, y_high, z_plat - 0.01))
            bm_append_tube_path(bm_chrome, [p_bf, p_bt], radius=0.013, segs=6)
            bm_append_tube_path(bm_chrome, [p_tf, p_tt], radius=0.013, segs=6)
            bm_append_tube_path(bm_bright, [p_bt, p_tt], radius=0.014, segs=6)
            bm_append_tube_path(bm_chrome, [p_bt - Vector((0, 0, 0.095)), p_tt - Vector((0, 0, 0.095))], radius=0.009, segs=5)

    objs.append(bm_to_obj(bm_dark, "Helipads_SteelTrusses", mats["titanium_dark"]))
    objs.append(bm_to_obj(bm_mid, "Helipads_SteelBeams", mats["titanium_mid"]))
    objs.append(bm_to_obj(bm_chrome, "Helipads_ChromeRails", mats["titanium_chrome"]))
    objs.append(bm_to_obj(bm_bright, "Helipads_BrightTrim", mats["titanium_bright"]))
    objs.append(bm_to_obj(bm_cyan, "Helipads_CyanFasciaLED", mats["glow_cyan"]))
    return objs


# ---------------------------------------------------------------------------
# 6. Blocking Landmarks: 4 Sleek Wheelless Titanium & Cyan Stark Hover-SUVs
# ---------------------------------------------------------------------------

def build_hover_suvs(mats):
    """
    4 bold, sleek wheelless titanium-slate & electric-cyan Stark Tactical Hover-SUVs
    on blocking tiles (4,4), (11,7), (4,7), (11,4) — EVERY vertex strictly <= 0.47m!
      - Bolder satin-titanium sculptural bodywork (`#5a6676`) with bright silver roof
        frame & beltline trim contrasting sharply against the glossy dark windshield!
      - Prominent electric-cyan hover repulsor pads & wraparound glowing cyan underglow
        rocker skirts clearly visible from 3/4, low tabletop, and top-down angles!
      - Sharp icy-cyan front LED blade headlights & vivid crimson-red taillight bars!
    """
    objs = []
    bm_body = bmesh.new()
    bm_trim = bmesh.new()
    bm_dark = bmesh.new()
    bm_glass = bmesh.new()
    bm_cyan = bmesh.new()
    bm_hot = bmesh.new()
    bm_red = bmesh.new()

    z_gnd = elev_z(0)  # -0.008

    # Dynamic mirrored patrol angles (local +Y = vehicle nose forward!)
    # Length 0.85m (±0.425), width 0.44m (±0.22): rotated ±18 deg stays strictly <= 0.465m!
    suv_configs = [
        (4,  4, -108.0),  # NW convoy facing ESE
        (11, 7,   72.0),  # SE convoy facing WNW
        (4,  7,  -72.0),  # SW convoy facing ENE
        (11, 4,  108.0),  # NE convoy facing WSW
    ]

    for gx, gy, yaw_deg in suv_configs:
        bx, by = tile_xy(gx, gy, W, H)
        rm = rot_deg(yaw=yaw_deg)
        base_o = Vector((bx, by, z_gnd))

        def spos(lx, ly, lz):
            return base_o + (rm @ Vector((lx, ly, lz)))

        # 1. Grounded Dark Recessed Central Hover Anchor Plinth (z = 0.00..0.072)
        bm_append_box(bm_dark, spos(0.0, 0.0, 0.036), (0.22, 0.48, 0.072), rot_mat3=rm)

        # 2. Prominent Glowing Electric-Cyan Hover Repulsor Pads & Wraparound Underglow Ring!
        for rx in (-0.155, 0.155):
            for ry in (-0.235, 0.235):
                bm_append_cyl(bm_dark, spos(rx, ry, 0.058), 0.070, 0.076, 0.028, rot_mat3=rm, segs=10)
                bm_append_cyl(bm_cyan, spos(rx, ry, 0.030), 0.072, 0.062, 0.026, rot_mat3=rm, segs=10)
                bm_append_cyl(bm_hot, spos(rx, ry, 0.022), 0.042, 0.036, 0.018, rot_mat3=rm, segs=8)
            # Vivid glowing cyan wraparound hover underglow side rocker bar (protruding cleanly along skirt!)
            bm_append_box(bm_cyan, spos(rx * 1.28, 0.0, 0.068), (0.032, 0.64, 0.028), rot_mat3=rm)
        # Front & rear glowing cyan underglow chin bars!
        bm_append_box(bm_cyan, spos(0.0,  0.375, 0.068), (0.28, 0.032, 0.024), rot_mat3=rm)
        bm_append_box(bm_cyan, spos(0.0, -0.375, 0.068), (0.28, 0.032, 0.024), rot_mat3=rm)

        # 3. Main Aerodynamic Faceted Satin-Titanium Hover-SUV Lower Body (z = 0.072..0.252)
        hull_bot = [
            ( 0.00,  0.425), ( 0.160,  0.37), ( 0.212,  0.19),
            ( 0.212, -0.24), ( 0.172, -0.40), (-0.172, -0.40),
            (-0.212, -0.24), (-0.212,  0.19), (-0.160,  0.37),
        ]
        hull_mid = [
            ( 0.00,  0.405), ( 0.168,  0.35), ( 0.216,  0.18),
            ( 0.216, -0.24), ( 0.176, -0.39), (-0.176, -0.39),
            (-0.216, -0.24), (-0.216,  0.18), (-0.168,  0.35),
        ]
        hull_top = [
            ( 0.00,  0.375), ( 0.150,  0.32), ( 0.192,  0.15),
            ( 0.192, -0.23), ( 0.158, -0.37), (-0.158, -0.37),
            (-0.192, -0.23), (-0.192,  0.15), (-0.150,  0.32),
        ]
        bm_append_tapered_prism(bm_body, hull_bot, hull_mid, 0.072, 0.168, rot_mat3=rm, offset=base_o)
        bm_append_tapered_prism(bm_body, hull_mid, hull_top, 0.168, 0.250, rot_mat3=rm, offset=base_o)

        # Sculpted Wheelless Side Hover-Pod Fenders + Crisp Bright-Silver Beltline Accent Trim
        for sx in (-1.0, 1.0):
            bm_append_box(bm_dark, spos(sx * 0.208,  0.21, 0.135), (0.036, 0.20, 0.095), rot_mat3=rm, bevel=0.008)
            bm_append_box(bm_dark, spos(sx * 0.208, -0.22, 0.135), (0.036, 0.20, 0.095), rot_mat3=rm, bevel=0.008)
            bm_append_box(bm_trim, spos(sx * 0.204,  0.00, 0.210), (0.026, 0.58, 0.022), rot_mat3=rm)

        # 4. Sleek Tapered Panoramic Glossy Dark-Tinted Greenhouse Cabin (z = 0.244..0.372)
        cab_bot = [
            ( 0.146,  0.20), ( 0.162, -0.02), ( 0.152, -0.30),
            (-0.152, -0.30), (-0.162, -0.02), (-0.146,  0.20),
        ]
        cab_top = [
            ( 0.112,  0.06), ( 0.126, -0.07), ( 0.118, -0.26),
            (-0.118, -0.26), (-0.126, -0.07), (-0.112,  0.06),
        ]
        bm_append_tapered_prism(bm_glass, cab_bot, cab_top, 0.244, 0.366, rot_mat3=rm, offset=base_o)

        # Armored Satin-Titanium Roof Cap + Bright-Silver Aero Roof Rails + Hood Power Dome!
        roof_bot = [
            ( 0.118,  0.068), ( 0.132, -0.07), ( 0.124, -0.27),
            (-0.124, -0.27), (-0.132, -0.07), (-0.118,  0.068),
        ]
        roof_top = [
            ( 0.102,  0.052), ( 0.116, -0.07), ( 0.108, -0.26),
            (-0.108, -0.26), (-0.116, -0.07), (-0.102,  0.052),
        ]
        bm_append_tapered_prism(bm_body, roof_bot, roof_top, 0.360, 0.388, rot_mat3=rm, offset=base_o)
        for rx in (-0.098, 0.098):
            bm_append_box(bm_trim, spos(rx, -0.10, 0.396), (0.020, 0.29, 0.016), rot_mat3=rm)
        for sx in (-1.0, 1.0):
            bm_append_box(bm_body, spos(sx * 0.146, -0.05, 0.305), (0.024, 0.040, 0.120), rot_mat3=rm @ rot_deg(roll=-sx * 14.0))
            bm_append_box(bm_body, spos(sx * 0.138, -0.27, 0.305), (0.024, 0.048, 0.120), rot_mat3=rm @ rot_deg(roll=-sx * 14.0))
        bm_append_box(bm_trim, spos(0.0, 0.268, 0.252), (0.16, 0.17, 0.018), rot_mat3=rm)

        # 5. Front Stark Grille, Icy-Cyan LED Blade Headlights & Rear Vivid Crimson Taillight Bar!
        bm_append_box(bm_dark, spos(0.0, 0.402, 0.160), (0.22, 0.030, 0.060), rot_mat3=rm)
        bm_append_box(bm_hot, spos(-0.118, 0.392, 0.205), (0.090, 0.030, 0.022), rot_mat3=rm @ rot_deg(yaw=14.0))
        bm_append_box(bm_hot, spos( 0.118, 0.392, 0.205), (0.090, 0.030, 0.022), rot_mat3=rm @ rot_deg(yaw=-14.0))
        bm_append_box(bm_dark, spos(0.0, -0.396, 0.130), (0.26, 0.028, 0.062), rot_mat3=rm)
        bm_append_box(bm_red, spos(0.0, -0.396, 0.208), (0.295, 0.028, 0.028), rot_mat3=rm)

    objs.append(bm_to_obj(bm_body, "SUVs_TitaniumBody", mats["suv_body"]))
    objs.append(bm_to_obj(bm_trim, "SUVs_SilverTrim", mats["suv_trim"]))
    objs.append(bm_to_obj(bm_dark, "SUVs_DarkFenders", mats["titanium_dark"]))
    objs.append(bm_to_obj(bm_glass, "SUVs_TintedCanopy", mats["tinted_glass"]))
    objs.append(bm_to_obj(bm_cyan, "SUVs_HoverGlowCyan", mats["glow_cyan"]))
    objs.append(bm_to_obj(bm_hot, "SUVs_HeadlightHot", mats["glow_cyan_hot"]))
    objs.append(bm_to_obj(bm_red, "SUVs_TaillightRed", mats["glow_red"]))
    return objs


# ---------------------------------------------------------------------------
# 7. Blocking Landmarks: 4 Tall Glowing Holographic Electric-Cyan Arc Pylons
# ---------------------------------------------------------------------------

def build_arc_reactor_pylons(mats):
    """
    4 tall glowing holographic electric-cyan Arc-Reactor energy pylons on
    blocking tiles (6,2), (9,9), (6,9), (9,2) — EVERY vertex strictly <= 0.44m!
    V2 holographic color balance:
      - Rich translucent electric-blue/cyan hexagonal outer hologram column (`#0ea5e9/#22d3ee`)
        paired with a slim luminous sky-cyan inner core beam & 4 glowing blue data rings
        (so the pylon glows vivid holographic electric-blue instead of washed-out white!).
      - Stepped octagonal dark/bright brushed-titanium projector pedestal with 8 angled
        radial metallic buttress claws and twin glowing cyan projector collars!
    """
    objs = []
    bm_dark = bmesh.new()
    bm_mid = bmesh.new()
    bm_chrome = bmesh.new()
    bm_holo = bmesh.new()
    bm_cyan = bmesh.new()
    bm_hot = bmesh.new()

    z_gnd = elev_z(0)  # -0.008

    for gx, gy in PYLON_TILES:
        bx, by = tile_xy(gx, gy, W, H)

        # 1. Stepped Octagonal Brushed-Titanium Projector Pedestal (z = 0.00 .. 0.285m)
        bm_append_oct_frustum(bm_dark, bx, by, 0.405, 0.368, z_gnd, z_gnd + 0.075, segs=8)
        bm_append_oct_frustum(bm_mid, bx, by, 0.340, 0.270, z_gnd + 0.075, z_gnd + 0.218, segs=8)
        bm_append_oct_frustum(bm_chrome, bx, by, 0.264, 0.232, z_gnd + 0.218, z_gnd + 0.286, segs=8)

        # 8 Radial Angled Titanium Buttress Ribs around pedestal
        for k in range(8):
            ang = k * (math.pi / 4.0)
            ca, sa = math.cos(ang), math.sin(ang)
            rm_f = rot_deg(yaw=math.degrees(ang))
            bm_append_box(
                bm_chrome,
                (bx + 0.322 * ca, by + 0.322 * sa, z_gnd + 0.122),
                (0.118, 0.044, 0.200),
                rot_mat3=rm_f @ rot_deg(pitch=-18.0),
                bevel=0.005,
            )

        # Twin Vivid Electric-Cyan Pedestal Energy Rings + Glowing Projector Lens Aperture!
        bm_append_ring_tube(bm_cyan, (bx, by, z_gnd), 0.318, 0.354, 0.076, 0.106, segs=12)
        bm_append_ring_tube(bm_cyan, (bx, by, z_gnd), 0.240, 0.272, 0.206, 0.234, segs=12)
        bm_append_cyl(bm_hot, (bx, by, z_gnd + 0.288), 0.196, 0.180, 0.022, segs=12)

        # 2. Tall Translucent Electric-Cyan Hexagonal Holographic Energy Column (z = 0.29..1.20m)
        bm_append_cyl(bm_holo, (bx, by, z_gnd + 0.745), 0.175, 0.160, 0.905, segs=6)

        # Slim Luminous Sky-Cyan Central Arc-Reactor Beam Core + 4 Floating Cyan Holographic Rings!
        bm_append_cyl(bm_hot, (bx, by, z_gnd + 0.740), 0.038, 0.028, 0.880, segs=8)
        for rz, rr in ((0.44, 0.194), (0.64, 0.188), (0.84, 0.182), (1.04, 0.174)):
            bm_append_ring_tube(bm_cyan, (bx, by, z_gnd), rr - 0.018, rr, rz - 0.012, rz + 0.012, segs=6)

        # 6 Vertical Luminous Cyan Corner Beam Edges tracing the holographic prism!
        for k in range(6):
            ang = k * (math.pi / 3.0)
            bm_append_cyl(
                bm_cyan,
                (bx + 0.166 * math.cos(ang), by + 0.166 * math.sin(ang), z_gnd + 0.745),
                0.010, 0.008, 0.885, segs=5,
            )

        # 3. 3 Slim Vertical Brushed-Chrome Holo-Emitter Fin Rails + Minimalist Top Crown Ring!
        for k in range(3):
            ang = k * (2.0 * math.pi / 3.0) + math.pi / 6.0
            ca, sa = math.cos(ang), math.sin(ang)
            rm_e = rot_deg(yaw=math.degrees(ang))
            bm_append_box(bm_dark, (bx + 0.214 * ca, by + 0.214 * sa, z_gnd + 0.348), (0.050, 0.034, 0.150), rot_mat3=rm_e)
            bm_append_box(bm_chrome, (bx + 0.196 * ca, by + 0.196 * sa, z_gnd + 0.775), (0.026, 0.022, 0.765), rot_mat3=rm_e)
        bm_append_ring_tube(bm_chrome, (bx, by, z_gnd), 0.122, 0.166, 1.175, 1.215, segs=6)
        bm_append_cyl(bm_cyan, (bx, by, z_gnd + 1.210), 0.068, 0.028, 0.032, segs=6)

    objs.append(bm_to_obj(bm_dark, "Pylons_PedestalDark", mats["titanium_dark"]))
    objs.append(bm_to_obj(bm_mid, "Pylons_PedestalMid", mats["titanium_mid"]))
    objs.append(bm_to_obj(bm_chrome, "Pylons_EmitterChrome", mats["titanium_chrome"]))
    objs.append(bm_to_obj(bm_holo, "Pylons_HoloShell", mats["holo_cyan"]))
    objs.append(bm_to_obj(bm_cyan, "Pylons_CyanRings", mats["glow_cyan"]))
    objs.append(bm_to_obj(bm_hot, "Pylons_HotEnergyCore", mats["glow_cyan_hot"]))
    return objs


# ---------------------------------------------------------------------------
# 8. 16 Rim-Clustered Hindering Cover Tiles (H <= 0.34m, Center r >= 0.285m!)
# ---------------------------------------------------------------------------

def build_hindering_cover(mats):
    """
    16 rim-clustered modern Stark Plaza cover tiles matching the approved concept art:
      - ALL geometry strictly <= 0.34m tall above elev_z(0)
      - ALL geometry pushed cleanly to one tile rim so center radius >= 0.285m is 100% clear!
      1. Architectural White-Concrete Planter Benches brimming with Lush Green Shrubs (6 tiles)
      2. Brushed-Chrome Security Stanchion Posts with Glowing Cyan Barrier Bars (6 tiles)
      3. Futuristic Brushed-Titanium Stark Tactical Equipment Cases (2 tiles)
      4. Minimalist Architectural White-Concrete Plaza Benches (2 tiles)
    """
    objs = []
    rng = random.Random(808)
    z_gnd = elev_z(0)  # -0.008

    bm_conc = bmesh.new()
    bm_soil = bmesh.new()
    bm_sd = bmesh.new()
    bm_sm = bmesh.new()
    bm_sl = bmesh.new()
    bm_chrome = bmesh.new()
    bm_bright = bmesh.new()
    bm_dark = bmesh.new()
    bm_case = bmesh.new()
    bm_cyan = bmesh.new()

    cover_layout = [
        # 6 Architectural White-Concrete Planter Benches with Lush Green Shrubs
        (3,  2, "planter", "N"),
        (12, 9, "planter", "S"),
        (3,  9, "planter", "S"),
        (12, 2, "planter", "N"),
        (2,  8, "planter", "S"),
        (13, 3, "planter", "N"),
        # 6 Brushed-Chrome Security Stanchion Posts with Glowing Cyan Barrier Bars
        (7,  3, "stanchion", "N"),
        (8,  8, "stanchion", "S"),
        (7,  8, "stanchion", "S"),
        (8,  3, "stanchion", "N"),
        (0,  5, "stanchion", "W"),
        (15, 6, "stanchion", "E"),
        # 2 Futuristic Brushed-Titanium Stark Tactical Equipment Cases
        (5,  5, "cases", "N"),
        (10, 6, "cases", "S"),
        # 2 Architectural Concrete Plaza Benches
        (5,  6, "bench", "W"),
        (10, 5, "bench", "E"),
    ]
    assert len(cover_layout) == len(HINDERING_TILES)
    assert {(gx, gy) for gx, gy, _, _ in cover_layout} == set(HINDERING_TILES)

    for gx, gy, kind, rim_dir in cover_layout:
        bx, by = tile_xy(gx, gy, W, H)

        if rim_dir == "N":
            off_x, off_y, yaw = 0.0, 0.386, 0.0
        elif rim_dir == "S":
            off_x, off_y, yaw = 0.0, -0.386, 180.0
        elif rim_dir == "E":
            off_x, off_y, yaw = 0.386, 0.0, -90.0
        else:  # "W"
            off_x, off_y, yaw = -0.386, 0.0, 90.0

        cx, cy = bx + off_x, by + off_y
        rm = rot_deg(yaw=yaw)
        horiz = rim_dir in ("N", "S")

        if kind == "planter":
            # Crisp architectural white-concrete planter trough (0.76 x 0.168 x 0.156m) + lush green boxwood!
            bm_append_box(bm_conc, (cx, cy, z_gnd + 0.078), (0.76, 0.168, 0.156), rot_mat3=rm, bevel=0.008)
            bm_append_box(bm_dark, (cx, cy, z_gnd + 0.014), (0.72, 0.140, 0.026), rot_mat3=rm)
            bm_append_box(bm_soil, (cx, cy, z_gnd + 0.148), (0.67, 0.116, 0.020), rot_mat3=rm)
            sx_s, sy_s = (0.66, 0.125) if horiz else (0.125, 0.66)
            bm_append_shrub_cluster(bm_sd, bm_sm, bm_sl, cx, cy, z_gnd + 0.152, sx_s, sy_s, 0.150, rng)

        elif kind == "stanchion":
            # 3 Sleek Brushed-Chrome Security Stanchion Posts with Glowing Cyan Barrier Rails!
            s_cx = bx + (0.0 if horiz else (0.398 if rim_dir == "E" else -0.398))
            s_cy = by + (0.398 if rim_dir == "N" else (-0.398 if rim_dir == "S" else 0.0))
            for u in (-0.35, 0.0, 0.35):
                px = s_cx + (u if horiz else 0.0)
                py = s_cy + (0.0 if horiz else u)
                bm_append_cyl(bm_dark, (px, py, z_gnd + 0.012), 0.056, 0.048, 0.024, segs=10)
                bm_append_cyl(bm_chrome, (px, py, z_gnd + 0.154), 0.022, 0.020, 0.272, segs=8)
                bm_append_cyl(bm_bright, (px, py, z_gnd + 0.296), 0.028, 0.024, 0.022, segs=8)
            bar_sx, bar_sy = (0.72, 0.020) if horiz else (0.020, 0.72)
            bm_append_box(bm_bright, (s_cx, s_cy, z_gnd + 0.256), (bar_sx, bar_sy, 0.020))
            bm_append_box(bm_cyan, (s_cx, s_cy, z_gnd + 0.168), (bar_sx, bar_sy * 0.85, 0.024))

        elif kind == "cases":
            # Twin Futuristic Bolted Brushed-Titanium Stark Tactical Equipment Cases!
            c_o = Vector((cx, cy, z_gnd))
            def cpos(lx, ly, lz):
                return c_o + (rm @ Vector((lx, ly, lz)))
            bm_append_box(bm_case, cpos(-0.10, 0.0, 0.125), (0.46, 0.166, 0.250), rot_mat3=rm, bevel=0.010)
            bm_append_box(bm_dark, cpos(-0.10, 0.0, 0.252), (0.44, 0.152, 0.028), rot_mat3=rm, bevel=0.004)
            for rx in (-0.25, -0.10, 0.05):
                bm_append_box(bm_bright, cpos(rx, 0.0, 0.132), (0.032, 0.176, 0.242), rot_mat3=rm)
            bm_append_box(bm_cyan, cpos(-0.10, -0.086, 0.175), (0.16, 0.015, 0.022), rot_mat3=rm)
            bm_append_box(bm_case, cpos(0.25, 0.0, 0.094), (0.20, 0.158, 0.188), rot_mat3=rm, bevel=0.008)
            bm_append_box(bm_bright, cpos(0.25, 0.0, 0.192), (0.15, 0.044, 0.018), rot_mat3=rm)
            bm_append_box(bm_cyan, cpos(0.25, -0.082, 0.124), (0.09, 0.014, 0.020), rot_mat3=rm)

        else:  # "bench"
            # Sleek Architectural White-Concrete Stark Plaza Bench!
            b_o = Vector((cx, cy, z_gnd))
            def bpos(lx, ly, lz):
                return b_o + (rm @ Vector((lx, ly, lz)))
            bm_append_box(bm_conc, bpos(0.0, 0.0, 0.168), (0.74, 0.166, 0.072), rot_mat3=rm, bevel=0.008)
            for lx in (-0.27, 0.27):
                bm_append_box(bm_dark, bpos(lx, 0.0, 0.068), (0.105, 0.146, 0.136), rot_mat3=rm)
            bm_append_box(bm_bright, bpos(0.0, 0.0, 0.126), (0.66, 0.114, 0.026), rot_mat3=rm)
            bm_append_box(bm_cyan, bpos(0.0, -0.074, 0.128), (0.44, 0.015, 0.018), rot_mat3=rm)

    objs.append(bm_to_obj(bm_conc, "Cover_ConcretePlanters", mats["concrete_white"]))
    objs.append(bm_to_obj(bm_soil, "Cover_PlanterSoil", mats["soil_dark"]))
    objs.append(bm_to_obj(bm_sd, "Cover_ShrubsDark", mats["shrub_dark"]))
    objs.append(bm_to_obj(bm_sm, "Cover_ShrubsMid", mats["shrub_mid"]))
    objs.append(bm_to_obj(bm_sl, "Cover_ShrubsLight", mats["shrub_light"]))
    objs.append(bm_to_obj(bm_chrome, "Cover_ChromeStanchions", mats["titanium_chrome"]))
    objs.append(bm_to_obj(bm_bright, "Cover_BrightRails", mats["titanium_bright"]))
    objs.append(bm_to_obj(bm_dark, "Cover_DarkBases", mats["titanium_dark"]))
    objs.append(bm_to_obj(bm_case, "Cover_TitaniumCases", mats["case_titanium"]))
    objs.append(bm_to_obj(bm_cyan, "Cover_CyanBars", mats["glow_cyan"]))
    return objs


# ---------------------------------------------------------------------------
# Strict Tactical Grid & Visual Quality Contract Verification
# ---------------------------------------------------------------------------

def verify_tactical_grid(objs):
    z_gnd = elev_z(0)
    z_plat = elev_z(1)

    south_edge_max_z = -99.0
    backdrop_min_y = 99.0
    rail_min_r = 99.0
    suv_max_off = 0.0
    pylon_max_off = 0.0
    hind_max_z = -99.0
    hind_min_r = 99.0

    for o in objs:
        if o is None or o.type != 'MESH':
            continue
        mw = o.matrix_world
        for v in o.data.vertices:
            wp = mw @ v.co
            if wp.y < -H * 0.5 - 0.01 and abs(wp.x) <= X_OUT + 0.1:
                south_edge_max_z = max(south_edge_max_z, wp.z)
            if o.name.startswith("Backdrop_") and abs(wp.x) <= W * 0.5 + 0.02:
                backdrop_min_y = min(backdrop_min_y, wp.y)
            if o.name in ("Center_ArchGlassRails", "Center_ChromeRailPosts", "Helipads_ChromeRails", "Helipads_BrightTrim") and wp.z > z_plat + 0.015:
                if abs(wp.y) <= 2.02 and (abs(wp.x) <= 1.02 or abs(wp.x) >= 4.98):
                    # Exclude sloped stair balustrades extending beyond |by| > 1.01 on central terrace
                    if abs(wp.x) <= 1.02 and abs(wp.y) > 1.01:
                        continue
                    best_r = min(
                        math.hypot(wp.x - tile_xy(gx, gy, W, H)[0], wp.y - tile_xy(gx, gy, W, H)[1])
                        for gx, gy in ELEV_TILES
                    )
                    rail_min_r = min(rail_min_r, best_r)
            if o.name.startswith("SUVs_"):
                best_off = min(
                    max(abs(wp.x - tile_xy(gx, gy, W, H)[0]), abs(wp.y - tile_xy(gx, gy, W, H)[1]))
                    for gx, gy in SUV_TILES
                )
                suv_max_off = max(suv_max_off, best_off)
            if o.name.startswith("Pylons_"):
                best_off = min(
                    max(abs(wp.x - tile_xy(gx, gy, W, H)[0]), abs(wp.y - tile_xy(gx, gy, W, H)[1]))
                    for gx, gy in PYLON_TILES
                )
                pylon_max_off = max(pylon_max_off, best_off)
            if o.name.startswith("Cover_"):
                hind_max_z = max(hind_max_z, wp.z)
                best_r = min(
                    math.hypot(wp.x - tile_xy(gx, gy, W, H)[0], wp.y - tile_xy(gx, gy, W, H)[1])
                    for gx, gy in HINDERING_TILES
                )
                hind_min_r = min(hind_min_r, best_r)

    print(f"[QA CHECK] South Open Edge max Z = {south_edge_max_z:.3f} (contract <= 0.050)")
    print(f"[QA CHECK] North Backdrop & Pools min by = {backdrop_min_y:.3f} (contract > 6.040)")
    print(f"[QA CHECK] Elevated Railings min tile-center r = {rail_min_r:.3f} (contract >= 0.440)")
    print(f"[QA CHECK] Hover-SUVs max tile half-extent = {suv_max_off:.3f} (contract <= 0.480)")
    print(f"[QA CHECK] Arc-Reactor Pylons max tile half-extent = {pylon_max_off:.3f} (contract <= 0.480)")
    print(f"[QA CHECK] Hindering Cover max H = {hind_max_z - z_gnd:.3f} (<= 0.340), min center r = {hind_min_r:.3f} (>= 0.280)")

    assert south_edge_max_z <= 0.050, f"South edge too tall! max Z = {south_edge_max_z:.3f}"
    assert backdrop_min_y > 6.040, f"North backdrop intrudes into playable board! min_y = {backdrop_min_y:.3f}"
    assert rail_min_r >= 0.440, f"Elevated railing encroaches on tile center! min_r = {rail_min_r:.3f}"
    assert suv_max_off <= 0.480, f"Hover-SUV spills outside blocking tile! max_off = {suv_max_off:.3f}"
    assert pylon_max_off <= 0.480, f"Pylon spills outside blocking tile! max_off = {pylon_max_off:.3f}"
    assert (hind_max_z - z_gnd) <= 0.340, f"Hindering cover too tall! H = {hind_max_z - z_gnd:.3f}"
    assert hind_min_r >= 0.280, f"Hindering cover encroaches on tile center! min_r = {hind_min_r:.3f}"


# ---------------------------------------------------------------------------
# Main Build + Dual Export + Draco Optimization + 4-Panel Studio Audit Render
# ---------------------------------------------------------------------------

def build_stark_diorama():
    clear_scene()
    mats = build_materials()

    objs = []
    objs.extend(build_board_surface(mats))
    objs.extend(build_titanium_frame_and_apron(mats))
    objs.extend(build_north_backdrop_and_pools(mats))
    objs.extend(build_central_terrace_details(mats))
    objs.extend(build_helipad_decks(mats))
    objs.extend(build_hover_suvs(mats))
    objs.extend(build_arc_reactor_pylons(mats))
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
    audit_png = r"D:\heroclix\qa-artifacts\diorama_audit\stark_audit.png"

    export_diorama_dual(
        "diorama_stark",
        objs,
        models_dir,
        mobile_dir,
        mobile_keep_exact_prefixes=(
            "Floor_",
            "Frame_",
            "Backdrop_",
            "Center_",
            "Helipads_",
            "Helipad_Stair",
            "SUVs_",
            "Pylons_",
            "Cover_",
        ),
        mobile_max_verts=28000,
    )

    glb_path = os.path.join(models_dir, "diorama_stark.glb")
    p0, p1, b0, b1 = optimize_one(glb_path)
    print(
        f"[OPT] diorama_stark.glb prims: {p0} -> {p1} | "
        f"size: {b0 / 1024:.1f}KB -> {b1 / 1024:.1f}KB"
    )

    sample_markers = [
        (7, 11, 0, "#3b82f6"),   # Hero spawn South plaza
        (8,  0, 0, "#ef4444"),   # Villain spawn North plaza
        (7,  5, 1, "#38bdf8"),   # Central 2x2 Elevated Arc Reactor Terrace
        (1,  5, 1, "#f59e0b"),   # West Elevated Helipad Deck
        (14, 6, 1, "#a855f7"),   # East Elevated Helipad Deck
        (3,  9, 0, "#22c55e"),   # Hindering cover tile center clearance proof!
    ]
    render_diorama_audit_sheet(glb_path, audit_png, W, H, sample_markers=sample_markers)


if __name__ == "__main__":
    build_stark_diorama()
