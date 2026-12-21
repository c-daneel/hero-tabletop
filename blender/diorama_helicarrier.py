"""
HERO-TABLETOP — Full-3D Sculpted Tabletop Diorama Board:
HELICARRIER DECK (12x8) — High-Resolution PBR Textured Edition

Museum-grade S.H.I.E.L.D. Helicarrier Airborne Flight Deck diorama built strictly
to the diorama_core.py 12x8 tactical square grid contract (TILE_SIZE=1.0, ELEV_H=0.45)
and sculpted closely to the approved concept art:
  - Packed PBR weathered naval-steel flight deck (`helicarrier_board_albedo/normal/
    rough/emissive`) with white runway stripes, yellow-black N/S hazard borders,
    glowing icy-cyan central S.H.I.E.L.D. emblem, amber runway deck beacons, and
    perforated grating on the twin elevated command bridges.
  - 4 HUGE Glowing Electric-Blue Circular Lift-Turbine Nacelles jutting dramatically
    from the West & East armored hull flanks (|bx| ~ 7.18, by = ±2.15), each with a
    thick beveled circular armor shroud, 8 radial exterior ribs, twin heavy mounting
    pylons with hydraulic collars, 12 pitched metallic rotor blades, aerodynamic
    titanium spinner cone, blazing electric-blue internal stator glow core, and
    downward-glowing thruster underglow ring!
  - Armored Cutaway Naval Hull Diorama Frame (SLAB_BOT_Z = -0.38 to z = +0.026,
    South edge completely unobstructed) featuring beveled gunmetal coaming, heavy
    corner bolsters, vertical armor bulkheads, recessed industrial pipe manifolds
    & service hatches, and cantilevered side sponsons.
  - Twin Elevated Open-Frame Armored Command-Bridge Catwalks ((0,3),(0,4),(1,3) &
    (10,4),(11,3),(11,4) at elev_z(1)=0.442) supported by dark-steel I-beam columns
    & gussets over recessed deck plating, wrapped with translucent glowing cyan
    glass safety railings (r >= 0.45m from tile centers), linked by twin inclined
    industrial steel staircases onto (1,4) & (10,3), and backed by cutaway armored
    radar-mast control towers strictly outside |bx| > 6.06!
  - 2 Ultra-Low-Profile 3D Flight-Deck Catapult Launch Track Channels (z <= 0.006m)
    and 8 flush beveled glowing amber runway deck lenses (z <= 0.004m).
  - 4 Sculpted Blocking Landmarks (all strictly within <= 0.48m tile half-extent):
      * (5,3) & (6,4): 2 Sleek Parked S.H.I.E.L.D. Quinjet Stealth Tactical Jets
        (chined fuselage, swept stealth wings with electric-cyan wingtip stripes,
        tinted faceted cockpit canopy, canted V-tail fins, glowing cyan twin rear
        thrusters, tricycle landing gear).
      * (3,2): Armored Carrier CIWS 6-Barrel Rotary Gatling Turret Pod on stepped
        octagonal armored pedestal with cyan sensor optics.
      * (8,5): Armored Carrier Swept-Dish Parabolic Radar Pod on matching stepped
        octagonal pedestal with glowing cyan transceiver bar.
  - 8 Rim-Clustered Hindering Cover Tiles (z <= 0.34m above deck, center radius
    >= 0.29m clear): yellow wheeled carrier missile & ordnance carts, angled
    hydraulic jet blast deflectors with yellow-black hazard trim, and bolted
    dark-titanium cargo crate clusters!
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
# Exact 12x8 Tactical Grid Contract (matches src/game/map.ts `helicarrier`)
# ---------------------------------------------------------------------------
W = 12
H = 8

TEX_DIR = os.path.join(SCRIPT_DIR, "diorama_tex")

WEST_BRIDGE_TILES = [(0, 3), (0, 4), (1, 3)]
EAST_BRIDGE_TILES = [(10, 4), (11, 3), (11, 4)]
ELEV_TILES = set(WEST_BRIDGE_TILES + EAST_BRIDGE_TILES)

QUINJET_TILES = [(5, 3), (6, 4)]
CIWS_TILE = (3, 2)
RADAR_TILE = (8, 5)
BLOCKING_TILES = set(QUINJET_TILES + [CIWS_TILE, RADAR_TILE])

HINDERING_TILES = [
    (4, 5), (7, 2), (2, 5), (9, 2),
    (5, 5), (6, 2), (1, 5), (10, 2),
]

assert len(ELEV_TILES) == 6
assert len(BLOCKING_TILES) == 4
assert len(set(HINDERING_TILES)) == 8
assert not (ELEV_TILES & BLOCKING_TILES)
assert not (ELEV_TILES & set(HINDERING_TILES))
assert not (BLOCKING_TILES & set(HINDERING_TILES))


# ---------------------------------------------------------------------------
# Clean Low-Poly Architectural & Hard-Surface BMesh Primitives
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
            affect='EDGES', clamp_overlap=True,
        )
    rm = rot_mat3.to_4x4() if rot_mat3 is not None else Matrix.Identity(4)
    bmesh.ops.transform(tmp, matrix=Matrix.Translation(Vector(offset)) @ rm, verts=tmp.verts)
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


def bm_append_cyl(bm, center, r1, r2, depth, rot_mat3=None, segs=14, cap_ends=True):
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


def bm_append_ring_tube(bm, center, r_in, r_out, z_bot, z_top, segs=24, bevel_top=0.0, bevel_bot=0.0):
    """Append a closed circular hollow cylindrical ring (shroud/cowling) with optional top/bottom lip bevels."""
    tmp = bmesh.new()
    cx, cy, cz = center
    rings = []
    # Profile loops (r, z) in CCW cross-section order around the ring wall
    prof = []
    if bevel_bot > 0.0:
        prof.append((r_in + bevel_bot * 0.6, z_bot))
        prof.append((r_out - bevel_bot * 0.8, z_bot))
        prof.append((r_out, z_bot + bevel_bot))
    else:
        prof.append((r_in, z_bot))
        prof.append((r_out, z_bot))

    if bevel_top > 0.0:
        prof.append((r_out, z_top - bevel_top))
        prof.append((r_out - bevel_top * 0.8, z_top))
        prof.append((r_in + bevel_top * 0.6, z_top))
        prof.append((r_in, z_top - bevel_top * 0.7))
    else:
        prof.append((r_out, z_top))
        prof.append((r_in, z_top))

    if bevel_bot > 0.0:
        prof.append((r_in, z_bot + bevel_bot * 0.7))

    np_ = len(prof)
    for s in range(segs):
        ang = 2.0 * math.pi * s / segs
        ca, sa = math.cos(ang), math.sin(ang)
        loop = [tmp.verts.new(Vector((cx + r * ca, cy + r * sa, cz + z))) for (r, z) in prof]
        rings.append(loop)

    for s in range(segs):
        ns = (s + 1) % segs
        l0, l1 = rings[s], rings[ns]
        for k in range(np_):
            nk = (k + 1) % np_
            tmp.faces.new((l0[k], l1[k], l1[nk], l0[nk]))

    bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces)
    vmap = [bm.verts.new(v.co) for v in tmp.verts]
    for f in tmp.faces:
        bm.faces.new([vmap[v.index] for v in f.verts])
    tmp.free()


def bm_append_oct_frustum(bm, cx, cy, r_bot, r_top, z_bot, z_top):
    """Append a crisp beveled octagonal naval pedestal frustum."""
    pb, pt = [], []
    for i in range(8):
        ang = (i + 0.5) * math.pi / 4.0
        ca, sa = math.cos(ang), math.sin(ang)
        pb.append((cx + r_bot * ca, cy + r_bot * sa))
        pt.append((cx + r_top * ca, cy + r_top * sa))
    bm_append_tapered_prism(bm, pb, pt, z_bot, z_top)


def bm_append_tube_path(bm, pts, radius, segs=6):
    """Sweep a closed tubular handrail/pipe cleanly along exact 3D points."""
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


def bm_append_curved_dish(bm, width, height, depth, thickness, segs_x=6, segs_y=4, rot_mat3=None, offset=(0.0, 0.0, 0.0)):
    """
    Build a closed, solid curved parabolic naval radar dish facing +Y (concave toward +Y),
    centered at origin in local space before applying rot_mat3 & offset.
    """
    tmp = bmesh.new()
    front = []
    back = []
    for iy in range(segs_y + 1):
        v = (iy / segs_y) * 2.0 - 1.0  # -1..+1
        row_f = []
        row_b = []
        for ix in range(segs_x + 1):
            u = (ix / segs_x) * 2.0 - 1.0  # -1..+1
            # Slight oval/clipped naval radar contour
            x_scale = 1.0 - 0.14 * (v * v)
            z_scale = 1.0 - 0.10 * (u * u)
            lx = u * (width * 0.5) * x_scale
            lz = v * (height * 0.5) * z_scale
            # Parabolic forward dish curve: edges curve toward +Y, center recessed toward -Y
            ly = depth * (u * u * 0.72 + v * v * 0.28) - depth * 0.45
            row_f.append(tmp.verts.new(Vector((lx, ly, lz))))
            row_b.append(tmp.verts.new(Vector((lx, ly - thickness, lz))))
        front.append(row_f)
        back.append(row_b)

    for iy in range(segs_y):
        for ix in range(segs_x):
            tmp.faces.new((front[iy][ix], front[iy][ix + 1], front[iy + 1][ix + 1], front[iy + 1][ix]))
            tmp.faces.new((back[iy][ix], back[iy + 1][ix], back[iy + 1][ix + 1], back[iy][ix + 1]))

    # Seal all 4 perimeter rims so the dish is a 100% closed manifold!
    for ix in range(segs_x):
        tmp.faces.new((front[0][ix], back[0][ix], back[0][ix + 1], front[0][ix + 1]))
        tmp.faces.new((front[segs_y][ix], front[segs_y][ix + 1], back[segs_y][ix + 1], back[segs_y][ix]))
    for iy in range(segs_y):
        tmp.faces.new((front[iy][0], front[iy + 1][0], back[iy + 1][0], back[iy][0]))
        tmp.faces.new((front[iy][segs_x], back[iy][segs_x], back[iy + 1][segs_x], front[iy + 1][segs_x]))

    rm = rot_mat3.to_4x4() if rot_mat3 is not None else Matrix.Identity(4)
    bmesh.ops.transform(tmp, matrix=Matrix.Translation(Vector(offset)) @ rm, verts=tmp.verts)
    bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces)
    vmap = [bm.verts.new(v.co) for v in tmp.verts]
    for f in tmp.faces:
        bm.faces.new([vmap[v.index] for v in f.verts])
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

    # 1. Packed PBR Flight Deck Board Surface (weathered steel, runway stripes, glowing cyan SHIELD emblem & amber lights)
    mats["board"] = make_textured_pbr_mat(
        "Heli_BoardPBR",
        albedo_path=os.path.join(TEX_DIR, "helicarrier_board_albedo.jpg"),
        normal_path=os.path.join(TEX_DIR, "helicarrier_board_normal.png"),
        rough_path=os.path.join(TEX_DIR, "helicarrier_board_rough.jpg"),
        emissive_path=os.path.join(TEX_DIR, "helicarrier_board_emissive.jpg"),
        metallic=0.22,
        roughness=0.58,
        normal_strength=0.95,
        emission_strength=0.88,
        mobile_mat_type=5,
        mobile_hex="#465260",
    )

    # 2. Packed PBR Naval Steel Armor Wall Suite (risers, cutaway hull armor, control tower shells)
    mats["hull_wall"] = make_textured_pbr_mat(
        "Heli_HullWallPBR",
        albedo_path=os.path.join(TEX_DIR, "helicarrier_wall_albedo.jpg"),
        normal_path=os.path.join(TEX_DIR, "helicarrier_wall_normal.png"),
        rough_path=os.path.join(TEX_DIR, "helicarrier_wall_rough.jpg"),
        metallic=0.42,
        roughness=0.52,
        normal_strength=0.95,
        emission_strength=0.0,
        mobile_mat_type=7,
        mobile_hex="#3c4654",
    )

    # Metallic naval alloys (metallic >= 0.54 -> consolidated cleanly into Metal PBR bucket by optimize_glbs!)
    mats["steel_dark"] = make_diorama_mat("Heli_SteelDark", "#2b3340", roughness=0.44, metallic=0.60, mobile_mat_type=1)
    mats["steel_hull"] = make_diorama_mat("Heli_SteelHull", "#4c586a", roughness=0.42, metallic=0.64, mobile_mat_type=1)
    mats["steel_mid"] = make_diorama_mat("Heli_SteelMid", "#708096", roughness=0.36, metallic=0.68, mobile_mat_type=1)
    mats["steel_bright"] = make_diorama_mat("Heli_SteelBright", "#b2c0d2", roughness=0.26, metallic=0.78, mobile_mat_type=1)
    mats["titanium_jet"] = make_diorama_mat("Heli_TitaniumJet", "#445368", roughness=0.34, metallic=0.66, mobile_mat_type=1)
    mats["titanium_panel"] = make_diorama_mat("Heli_TitaniumPanel", "#687b94", roughness=0.32, metallic=0.72, mobile_mat_type=1)
    mats["pipe_copper"] = make_diorama_mat("Heli_PipeBronze", "#8a7a68", roughness=0.38, metallic=0.68, mobile_mat_type=1)
    mats["rotor_blade"] = make_diorama_mat("Heli_RotorBlade", "#8ca6c2", roughness=0.26, metallic=0.78, mobile_mat_type=1)

    # Matte industrial / tactical finishes (metallic <= 0.14, roughness >= 0.42 -> consolidated cleanly into Matte bucket!)
    mats["mortar"] = make_diorama_mat("Heli_Mortar", "#14181f", roughness=0.88, metallic=0.04, mobile_mat_type=0)
    mats["under_deck"] = make_diorama_mat("Heli_UnderDeck", "#262e39", roughness=0.78, metallic=0.10, mobile_mat_type=0)
    mats["rubber"] = make_diorama_mat("Heli_Rubber", "#181c22", roughness=0.86, metallic=0.02, mobile_mat_type=0)
    mats["haz_yellow"] = make_diorama_mat("Heli_HazYellow", "#f5be18", roughness=0.44, metallic=0.08, mobile_mat_type=0)
    mats["cart_yellow"] = make_diorama_mat("Heli_CartYellow", "#f0ae14", roughness=0.46, metallic=0.10, mobile_mat_type=0)
    mats["haz_black"] = make_diorama_mat("Heli_HazBlack", "#1b2028", roughness=0.76, metallic=0.06, mobile_mat_type=0)
    mats["missile_olive"] = make_diorama_mat("Heli_MissileOlive", "#6c7c64", roughness=0.52, metallic=0.12, mobile_mat_type=0)
    mats["crate_slate"] = make_diorama_mat("Heli_CrateSlate", "#4e5a6b", roughness=0.60, metallic=0.14, mobile_mat_type=0)

    # Glossy tinted Quinjet stealth cockpit canopy (metallic=0.28, roughness=0.14 -> untouched sleek dark glass!)
    mats["canopy_glass"] = make_diorama_mat("Heli_CanopyGlass", "#0f2036", roughness=0.14, metallic=0.28, mobile_mat_type=1)

    # Vivid emissives (mobile_mat_type=3)
    mats["glow_cyan"] = make_diorama_mat(
        "Heli_GlowCyan", "#38bdf8", roughness=0.18,
        emission_hex="#38bdf8", emission_strength=4.6, mobile_mat_type=3,
    )
    mats["glow_cyan_hot"] = make_diorama_mat(
        "Heli_GlowCyanHot", "#e0f2fe", roughness=0.14,
        emission_hex="#bae6fd", emission_strength=7.2, mobile_mat_type=3,
    )
    mats["glow_blue_core"] = make_diorama_mat(
        "Heli_GlowBlueCore", "#0284c7", roughness=0.20,
        emission_hex="#0ea5e9", emission_strength=5.8, mobile_mat_type=3,
    )
    mats["glow_amber"] = make_diorama_mat(
        "Heli_GlowAmber", "#fbbf24", roughness=0.20,
        emission_hex="#f59e0b", emission_strength=5.2, mobile_mat_type=3,
    )
    mats["glow_red"] = make_diorama_mat(
        "Heli_GlowRed", "#ef4444", roughness=0.20,
        emission_hex="#ef4444", emission_strength=4.4, mobile_mat_type=3,
    )

    # Translucent glowing electric-cyan glass safety railings (mobile_mat_type=4, double-sided, genuinely see-through!)
    mats["cyan_glass"] = make_diorama_mat(
        "Heli_CyanGlass", "#38bdf8", roughness=0.14, metallic=0.04,
        emission_hex="#38bdf8", emission_strength=0.45, alpha=0.30, mobile_mat_type=4,
    )
    mats["cyan_glass"].use_backface_culling = False
    return mats


# ---------------------------------------------------------------------------
# 1. Carved 12x8 Flight Deck Surface + Ultra-Low Catapult Rails & Runway Lights
# ---------------------------------------------------------------------------

def build_board_and_catapults(mats):
    rng = random.Random(312)
    tile_specs = {}

    for gy in range(H):
        for gx in range(W):
            is_elev = (gx, gy) in ELEV_TILES
            if is_elev:
                delta = rng.uniform(-0.014, 0.018)
                top_srgb = hex_vary("#596574", delta=delta)
                side_srgb = hex_vary("#394350", delta=delta * 0.5)
                zt = elev_z(1)          # 0.442
                zb = zt - 0.100         # 0.342 -> authentic 10cm thick open-underneath catwalk deck!
            else:
                checker = 0.012 if ((gx + gy) % 2 == 0) else -0.010
                delta = checker + rng.uniform(-0.014, 0.014)
                top_srgb = hex_vary("#45505e", delta=delta)
                side_srgb = hex_vary("#2c3440", delta=delta * 0.4)
                zt = elev_z(0)          # -0.008
                zb = -0.058

            tile_specs[(gx, gy)] = {
                "z_top": zt,
                "z_bot": zb,
                "top_srgb": top_srgb,
                "side_srgb": side_srgb,
                "bevel_xy": 0.022 if not is_elev else 0.018,
                "bevel_z": 0.014 if not is_elev else 0.012,
                "shrink": 0.006,
            }

    objs = []
    # Slot 0 = mats["board"] (top-down planar UVs), Slot 1 = mats["hull_wall"] (box UVs)
    floor_obj = build_carved_board_surface(
        "Floor_HeliDeckGrid",
        W,
        H,
        tile_specs,
        mat=mats["board"],
        wall_mat=mats["hull_wall"],
        wall_uv_scale=1.2,
    )
    objs.append(floor_obj)

    # Sealed dark mortar sub-slab safely below the seam grooves (top at -0.024 -> 16mm below deck top!)
    bm_m = bmesh.new()
    bm_append_box(bm_m, (0.0, 0.0, -0.056), (W + 0.04, H + 0.04, 0.064))
    objs.append(bm_to_obj(bm_m, "Floor_MortarBack", mats["mortar"]))

    # Ground-level dark armored flight deck plating underneath the 6 open-frame elevated catwalk tiles!
    bm_under = bmesh.new()
    for gx, gy in ELEV_TILES:
        bx, by = tile_xy(gx, gy, W, H)
        bm_append_box(bm_under, (bx, by, -0.026), (0.992, 0.992, 0.036))
    objs.append(bm_to_obj(bm_under, "Floor_UnderCatwalkDeck", mats["under_deck"]))

    # --- 2 Recessed Ultra-Low-Profile 3D Flight-Deck Catapult Launch Track Channels (z <= 0.006m!) ---
    # NW lane at bx = -3.14 (by = +0.62..+3.58) & 180-deg symmetric SE lane at bx = +3.14 (by = -3.58..-0.62)
    bm_cat_bed = bmesh.new()
    bm_cat_rail = bmesh.new()
    bm_cat_dark = bmesh.new()

    cat_tracks = [
        (-3.14,  0.62,  3.58,  2.85),  # NW launch catapult + shuttle position
        ( 3.14, -3.58, -0.62, -2.85),  # SE launch catapult + shuttle position
    ]
    for cx, y0, y1, shuttle_y in cat_tracks:
        yc = (y0 + y1) * 0.5
        length = y1 - y0
        # Recessed dark track trough base (top at -0.002 -> +6mm above deck, zero Z-fighting!)
        bm_append_box(bm_cat_bed, (cx, yc, -0.006), (0.28, length, 0.008))
        # Twin gleaming brushed-steel catapult launch rails (top at +0.005 -> strictly <= 0.006m!)
        for rx_off in (-0.095, 0.095):
            bm_append_box(bm_cat_rail, (cx + rx_off, yc, -0.0005), (0.042, length + 0.02, 0.011))
        # Central recessed dark steam-slot guide bar
        bm_append_box(bm_cat_dark, (cx, yc, -0.001), (0.036, length - 0.04, 0.006))
        # Transverse tie-down plates every 0.36m
        n_ties = 8
        for i in range(n_ties):
            ty = y0 + 0.14 + i * ((length - 0.28) / (n_ties - 1))
            bm_append_box(bm_cat_rail, (cx, ty, -0.001), (0.31, 0.036, 0.008))
        # Low-profile catapult tow shuttle shoe (top at +0.006m!)
        bm_append_box(bm_cat_rail, (cx, shuttle_y, 0.0005), (0.14, 0.16, 0.011))

    objs.append(bm_to_obj(bm_cat_bed, "Catapult_ChannelBeds", mats["steel_dark"]))
    objs.append(bm_to_obj(bm_cat_rail, "Catapult_SteelRails", mats["steel_mid"]))
    objs.append(bm_to_obj(bm_cat_dark, "Catapult_SlotTrim", mats["haz_black"]))

    # --- 8 Flush Glowing Amber Runway Deck Beacon Lenses (exact painted light coords, z <= 0.004m!) ---
    bm_bez = bmesh.new()
    bm_amb = bmesh.new()
    for bx in (-3.5, 3.5):
        for by in (-3.0, -1.0, 1.0, 3.0):
            bm_append_cyl(bm_bez, (bx, by, -0.005), 0.072, 0.062, 0.010, segs=10)
            bm_append_cyl(bm_amb, (bx, by, -0.001), 0.046, 0.036, 0.010, segs=10)
    objs.append(bm_to_obj(bm_bez, "Catapult_LightBezels", mats["steel_dark"]))
    objs.append(bm_to_obj(bm_amb, "Catapult_RunwayLights", mats["glow_amber"]))
    return objs


# ---------------------------------------------------------------------------
# 2. Armored Cutaway Naval Hull Diorama Frame + Recessed External Pipe Bays
# ---------------------------------------------------------------------------

def build_naval_hull_frame(mats):
    """
    Weathered gunmetal cutaway naval carrier hull framing the 12x8 deck:
      - Solid under-keel hull body (SLAB_BOT_Z = -0.380 to z = -0.048).
      - Beveled top deck coaming lip (z = -0.048..+0.026, strictly outside |bx|>6.01 or |by|>4.01).
      - Heavy armored corner bolsters & exterior vertical bulkhead ribs every ~2.0m.
      - Recessed dark mechanical hull bays packed with 3D horizontal industrial pipes,
        flange collars, and bolted service access panels (especially prominent along South & sides!).
      - Twin cantilevered West/East armored sponsons at |bx| = 6.06..6.62, by in [-0.68,+0.68]
        anchoring the cutaway radar-mast control towers cleanly outside the playable board!
      - South front edge stays strictly <= +0.032m for 100% unobstructed tabletop viewing!
    """
    objs = []
    hw = W * 0.5   # 6.0
    hh = H * 0.5   # 4.0
    rim_w = 0.36
    ox = hw + rim_w  # 6.36
    oy = hh + rim_w  # 4.36

    bm_hull = bmesh.new()
    bm_wall = bmesh.new()
    bm_dark = bmesh.new()
    bm_pipe = bmesh.new()
    bm_bright = bmesh.new()
    bm_haz_y = bmesh.new()
    bm_amb = bmesh.new()

    # Lower beveled display keel foot (z = -0.380..-0.310)
    bm_append_box(bm_dark, (0.0, 0.0, -0.345), (2.0 * ox + 0.08, 2.0 * oy + 0.08, 0.070), bevel=0.016)

    # Recessed main hull core (inset slightly so outer armor ribs & pipe bays have deep 3D shadow relief!)
    bm_append_box(bm_dark, (0.0, 0.0, -0.185), (2.0 * ox - 0.14, 2.0 * oy - 0.14, 0.270))

    # Upper continuous armored coaming deck ledge (strictly outside 12x8 grid! z = -0.056..+0.024)
    # 4 perimeter top coaming beams
    bm_append_box(bm_hull, (0.0,  hh + rim_w * 0.505, -0.016), (2.0 * ox + 0.04, rim_w * 0.96, 0.080), bevel=0.012)
    bm_append_box(bm_hull, (0.0, -(hh + rim_w * 0.505), -0.016), (2.0 * ox + 0.04, rim_w * 0.96, 0.080), bevel=0.012)
    bm_append_box(bm_hull, (-(hw + rim_w * 0.505), 0.0, -0.016), (rim_w * 0.96, H + 0.04, 0.080), bevel=0.012)
    bm_append_box(bm_hull, ( (hw + rim_w * 0.505), 0.0, -0.016), (rim_w * 0.96, H + 0.04, 0.080), bevel=0.012)

    # Lower hull apron skirt band along perimeter (z = -0.315..-0.255)
    bm_append_box(bm_hull, (0.0,  oy - 0.05, -0.285), (2.0 * ox + 0.02, 0.14, 0.062), bevel=0.008)
    bm_append_box(bm_hull, (0.0, -(oy - 0.05), -0.285), (2.0 * ox + 0.02, 0.14, 0.062), bevel=0.008)
    bm_append_box(bm_hull, (-(ox - 0.05), 0.0, -0.285), (0.14, 2.0 * oy - 0.12, 0.062), bevel=0.008)
    bm_append_box(bm_hull, ( (ox - 0.05), 0.0, -0.285), (0.14, 2.0 * oy - 0.12, 0.062), bevel=0.008)

    # Heavy beveled corner armor bolsters at NW, NE, SW, SE (z = -0.355..+0.028)
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            bm_append_box(
                bm_wall,
                (sx * (ox - 0.14), sy * (oy - 0.14), -0.163),
                (0.46, 0.46, 0.382),
                bevel=0.018,
            )
            # Corner top tie-down steel cap plate
            bm_append_box(
                bm_bright,
                (sx * (ox - 0.12), sy * (oy - 0.12), 0.027),
                (0.22, 0.22, 0.012),
                bevel=0.003,
            )

    # North & South armored vertical bulkhead buttresses + recessed industrial pipe bays!
    ns_rib_xs = (-4.55, -2.25, 0.0, 2.25, 4.55)
    for sy in (-1.0, 1.0):
        y_face = sy * (oy - 0.02)
        y_bay = sy * (oy - 0.065)
        for rx in ns_rib_xs:
            bm_append_box(bm_wall, (rx, y_face, -0.165), (0.36, 0.16, 0.360), bevel=0.012)
            bm_append_box(bm_hull, (rx, y_face + sy * 0.035, -0.165), (0.16, 0.08, 0.22), bevel=0.006)

        # Recessed pipe manifolds between ribs (4 main bays along South & North hull walls!)
        bay_spans = [(-5.90, -4.78), (-4.32, -2.48), (-2.02, -0.22), (0.22, 2.02), (2.48, 4.32), (4.78, 5.90)]
        for bx0, bx1 in bay_spans:
            bcx = (bx0 + bx1) * 0.5
            blen = bx1 - bx0
            # Recessed armored hull hatch panels on outer bays, triple industrial pipes on inner 4 bays!
            if blen < 1.35:
                bm_append_box(bm_wall, (bcx, y_bay, -0.165), (blen - 0.06, 0.08, 0.22), bevel=0.008)
                bm_append_box(bm_bright, (bcx, y_bay + sy * 0.035, -0.165), (blen * 0.55, 0.024, 0.11))
            else:
                # 3 tiered horizontal industrial hull coolant pipes + flange collars!
                for pz, pr, dst in ((-0.105, 0.026, bm_pipe), (-0.165, 0.032, bm_bright), (-0.225, 0.024, bm_pipe)):
                    bm_append_cyl(
                        dst, (bcx, y_bay + sy * 0.015, pz),
                        pr, pr, blen + 0.04, rot_deg(roll=90.0), segs=8,
                    )
                # Vertical pipe clamp brackets & valve collars
                for frac in (-0.32, 0.0, 0.32):
                    vx = bcx + frac * blen
                    bm_append_box(bm_hull, (vx, y_bay + sy * 0.015, -0.165), (0.075, 0.088, 0.19), bevel=0.005)

        # Flush amber edge marker lights on the N/S hull coaming lip (strictly outside |by| = 4.18!)
        for lx in (-4.8, -1.6, 1.6, 4.8):
            bm_append_box(bm_dark, (lx, sy * (hh + 0.19), 0.025), (0.14, 0.09, 0.014))
            bm_append_box(bm_amb, (lx, sy * (hh + 0.19), 0.029), (0.09, 0.045, 0.012))

    # East & West armored bulkhead ribs + recessed hull piping + cantilevered Control Tower Sponsons!
    for sx in (-1.0, 1.0):
        x_face = sx * (ox - 0.02)
        x_bay = sx * (ox - 0.065)
        for ry in (-3.10, -1.15, 1.15, 3.10):
            bm_append_box(bm_wall, (x_face, ry, -0.165), (0.16, 0.34, 0.360), bevel=0.012)
        # Hull piping along the N and S flank bays behind the turbines
        for by_c in (-2.15, 2.15):
            for pz, pr in ((-0.12, 0.026), (-0.21, 0.028)):
                bm_append_cyl(
                    bm_pipe, (x_bay + sx * 0.015, by_c, pz),
                    pr, pr, 1.65, rot_deg(pitch=90.0), segs=8,
                )
        # Cantilevered armored hull sponson supporting the outer Control Tower strictly at |bx| = 6.08..6.64!
        spon_x = sx * 6.36
        bm_append_box(bm_wall, (spon_x, 0.0, -0.165), (0.56, 1.48, 0.370), bevel=0.018)
        bm_append_box(bm_hull, (spon_x, 0.0, 0.026), (0.52, 1.42, 0.028), bevel=0.008)
        # Diagonal lower hull sponson keel support brackets
        for sy_b in (-0.52, 0.0, 0.52):
            bm_append_box(bm_dark, (sx * 6.46, sy_b, -0.255), (0.34, 0.12, 0.18), bevel=0.006)
        # Subtle safety-yellow warning stripes on outer sponson corner lips
        for sy_h in (-0.64, 0.64):
            bm_append_box(bm_haz_y, (sx * 6.56, sy_h, -0.025), (0.12, 0.08, 0.045))

    objs.append(bm_to_obj(bm_hull, "Frame_HullCoaming", mats["steel_hull"]))
    objs.append(bm_to_obj(bm_wall, "Frame_HullArmor", mats["hull_wall"], box_uv_scale=1.2))
    objs.append(bm_to_obj(bm_dark, "Frame_HullCore", mats["steel_dark"]))
    objs.append(bm_to_obj(bm_pipe, "Frame_HullPipes", mats["pipe_copper"]))
    objs.append(bm_to_obj(bm_bright, "Frame_HullPipeBright", mats["steel_mid"]))
    objs.append(bm_to_obj(bm_haz_y, "Frame_HullHazTrim", mats["haz_yellow"]))
    objs.append(bm_to_obj(bm_amb, "Frame_HullEdgeLights", mats["glow_amber"]))
    return objs


# ---------------------------------------------------------------------------
# 3. 4 HUGE Glowing Electric-Blue Circular Lift-Turbine Nacelles
# ---------------------------------------------------------------------------

def build_lift_turbine_nacelles(mats):
    """
    Signature Helicarrier silhouette: 4 massive cantilevered circular lift-turbine
    nacelles projecting from the West & East armored hull walls at (bx = ±7.22, by = ±2.18).
    Each nacelle includes:
      - Thick stepped circular armored cowling shroud (outer R=0.78, inner R=0.59, 24 segs)
      - Chamfered brushed-steel top intake lip ring & lower bumper ring
      - 8 external bolted vertical armor rib brackets around the cowling perimeter
      - Twin heavy armored mounting pylon arms with hydraulic struts anchoring cleanly into hull
      - 12 pitched metallic airfoil rotor turbine blades radiating from central hub
      - Central aerodynamic titanium spinner cone + glowing cyan collar ring
      - Blazing electric-blue turbine glow stator bed + inner glow liner ring + underside downwash glow!
    """
    objs = []
    bm_shroud = bmesh.new()
    bm_lip = bmesh.new()
    bm_dark = bmesh.new()
    bm_blade = bmesh.new()
    bm_glow_blue = bmesh.new()
    bm_glow_cyan = bmesh.new()
    bm_glow_hot = bmesh.new()

    turbine_centers = [
        (-7.32,  2.36, -1.0),  # NW Lift Turbine
        (-7.32, -2.36, -1.0),  # SW Lift Turbine
        ( 7.32,  2.36,  1.0),  # NE Lift Turbine
        ( 7.32, -2.36,  1.0),  # SE Lift Turbine
    ]

    r_out = 0.85
    r_in = 0.64
    z_bot = -0.350
    z_top = 0.115

    for cx, cy, sx in turbine_centers:
        # 1. Main thick circular armored shroud cowling
        bm_append_ring_tube(
            bm_shroud, (cx, cy, 0.0), r_in, r_out, z_bot, z_top,
            segs=24, bevel_top=0.048, bevel_bot=0.040,
        )
        # Raised mid-height armored circumferential bumper belt
        bm_append_ring_tube(
            bm_dark, (cx, cy, 0.0), r_out - 0.02, r_out + 0.042, -0.21, -0.02,
            segs=24, bevel_top=0.016, bevel_bot=0.016,
        )
        # Gleaming brushed-steel top intake throat collar lip
        bm_append_ring_tube(
            bm_lip, (cx, cy, 0.0), r_in - 0.014, r_in + 0.072, z_top - 0.024, z_top + 0.026,
            segs=24, bevel_top=0.016, bevel_bot=0.008,
        )

        # 2. 8 Bolted radial external armor rib brackets around shroud exterior
        for k in range(8):
            ang = k * (math.pi / 4.0) + math.pi / 8.0
            rx = cx + (r_out + 0.020) * math.cos(ang)
            ry = cy + (r_out + 0.020) * math.sin(ang)
            rm = rot_deg(yaw=math.degrees(ang))
            bm_append_box(bm_shroud, (rx, ry, -0.115), (0.105, 0.125, 0.39), rot_mat3=rm, bevel=0.012)
            bm_append_box(bm_lip, (rx, ry, 0.068), (0.082, 0.082, 0.042), rot_mat3=rm, bevel=0.006)

        # 3. Twin heavy armored structural mounting pylons anchoring nacelle cleanly into hull wall (|bx|=6.32)
        hull_anchor_x = sx * 6.32
        for sy_p in (-1.0, 1.0):
            py_hull = cy + sy_p * 0.60
            py_nac = cy + sy_p * 0.48
            px_nac = cx - sx * 0.66
            p0 = Vector((hull_anchor_x, py_hull, -0.125))
            p1 = Vector((px_nac, py_nac, -0.125))
            dv = p1 - p0
            plen = dv.length
            pmid = (p0 + p1) * 0.5
            pyaw = math.degrees(math.atan2(dv.y, dv.x))
            rm_p = rot_deg(yaw=pyaw)
            # Main thick steel pylon girder
            bm_append_box(bm_shroud, pmid, (plen + 0.14, 0.190, 0.235), rot_mat3=rm_p, bevel=0.015)
            # Upper & lower bolted hydraulic coupling collars
            bm_append_box(bm_dark, pmid, (plen * 0.56, 0.225, 0.115), rot_mat3=rm_p, bevel=0.008)
            bm_append_cyl(bm_lip, pmid + Vector((0, 0, 0.105)), 0.038, 0.038, plen + 0.04, rot_deg(yaw=pyaw) @ rot_deg(roll=90.0), segs=8)
            # Heavy hull socket mount flange
            bm_append_box(bm_dark, (hull_anchor_x + sx * 0.04, py_hull, -0.125), (0.15, 0.28, 0.30), bevel=0.010)

        # 4. Blazing Electric-Blue Turbine Energy Glow Core & Inner Liner (radiating UP through rotor blades!)
        # Deep glowing electric-blue stator floor disc (z = -0.158..-0.122)
        bm_append_cyl(bm_glow_blue, (cx, cy, -0.140), r_in - 0.01, r_in - 0.01, 0.036, segs=24)
        # Mid bright cyan concentric energy ring (z = -0.138..-0.098, embedded cleanly 16mm into stator, 24mm proud!)
        bm_append_ring_tube(bm_glow_cyan, (cx, cy, 0.0), 0.22, 0.52, -0.138, -0.098, segs=20)
        # Inner shroud glowing electric-cyan intake liner wall (cleanly 18mm proud inside shroud!)
        bm_append_ring_tube(bm_glow_cyan, (cx, cy, 0.0), r_in - 0.018, r_in + 0.018, -0.145, 0.020, segs=24)
        # Underside downward-facing glowing cyan thruster exhaust ring (for tabletop blue underglow!)
        bm_append_ring_tube(bm_glow_blue, (cx, cy, 0.0), 0.18, r_in - 0.01, z_bot - 0.014, z_bot + 0.030, segs=20)
        bm_append_cyl(bm_glow_hot, (cx, cy, z_bot - 0.008), 0.24, 0.24, 0.036, segs=14)

        # 5. 12 Pitched Metallic Airfoil Turbine Rotor Blades (z = -0.055..+0.045)
        n_blades = 12
        for b in range(n_blades):
            ang = b * (2.0 * math.pi / n_blades)
            # Blade spans radially from r=0.20 to r=0.635, pitched 28 degrees so glowing blue core shines between blades!
            r_mid = 0.418
            bx_b = cx + r_mid * math.cos(ang)
            by_b = cy + r_mid * math.sin(ang)
            rm_b = rot_deg(yaw=math.degrees(ang)) @ rot_deg(pitch=28.0)
            bm_append_box(bm_blade, (bx_b, by_b, -0.008), (0.435, 0.118, 0.020), rot_mat3=rm_b, bevel=0.004)
            # Crisp dark leading-edge root rib (12mm proud on both top and bottom of blade — zero coplanar overlap!)
            bm_append_box(bm_dark, (cx + 0.26 * math.cos(ang), cy + 0.26 * math.sin(ang), -0.008), (0.15, 0.045, 0.044), rot_mat3=rm_b)

        # 6. Central Aerodynamic Titanium Nose Spinner Cone + Hot Cyan Base Collar
        bm_append_cyl(bm_glow_hot, (cx, cy, -0.035), 0.232, 0.220, 0.038, segs=16)
        bm_append_cyl(bm_dark, (cx, cy, -0.015), 0.212, 0.190, 0.048, segs=16)
        bm_append_cyl(bm_lip, (cx, cy, 0.055), 0.185, 0.038, 0.125, segs=16)
        bm_append_cyl(bm_glow_hot, (cx, cy, 0.122), 0.040, 0.014, 0.024, segs=10)

    objs.append(bm_to_obj(bm_shroud, "Turbines_ArmorShrouds", mats["steel_hull"]))
    objs.append(bm_to_obj(bm_lip, "Turbines_SteelLips", mats["steel_bright"]))
    objs.append(bm_to_obj(bm_dark, "Turbines_MountBrackets", mats["steel_dark"]))
    objs.append(bm_to_obj(bm_blade, "Turbines_RotorBlades", mats["rotor_blade"]))
    objs.append(bm_to_obj(bm_glow_blue, "Turbines_GlowBlueCore", mats["glow_blue_core"]))
    objs.append(bm_to_obj(bm_glow_cyan, "Turbines_GlowCyanRings", mats["glow_cyan"]))
    objs.append(bm_to_obj(bm_glow_hot, "Turbines_GlowHotCore", mats["glow_cyan_hot"]))
    return objs


# ---------------------------------------------------------------------------
# 4. Twin Elevated Command-Bridge Catwalks, Glass Railings, Stairs & Control Towers
# ---------------------------------------------------------------------------

def build_command_bridges_and_towers(mats):
    """
    Enhances the twin elevated armored command-bridge catwalks:
      - West Bridge: (0,3), (0,4), (1,3) -> staircase descends East onto (1,4)
      - East Bridge: (10,4), (11,3), (11,4) -> staircase descends West onto (10,3)
    Features:
      - Open-underneath armored soffit & transverse steel I-beams (z = 0.30..0.342)
      - Heavy dark-steel I-beam stanchion support columns & corner gusset braces
      - Translucent glowing electric-cyan glass safety railings strictly at outer rim
        (>= 0.453m from every tile center -> ZERO obstruction for miniatures!)
      - Twin inclined steel staircases (`build_sculpted_staircase`) with dark step
        nosings, side steel stringers & sloped cyan-accented handrails!
      - Twin Cutaway Armored Radar-Mast Control Towers strictly outside playable
        deck (|bx| >= 6.08) with glowing cyan command viewports, curved parabolic
        naval radar dishes & tall twin comms needle masts!
    """
    objs = []
    z_gnd = elev_z(0)   # -0.008
    z_plat = elev_z(1)  #  0.442

    bm_dark = bmesh.new()
    bm_hull = bmesh.new()
    bm_wall = bmesh.new()
    bm_bright = bmesh.new()
    bm_glass = bmesh.new()
    bm_cyan = bmesh.new()
    bm_red = bmesh.new()

    # --- A. Under-Deck Structural Soffits, Cross-Beams & Heavy Steel I-Beam Support Columns ---
    for gx, gy in ELEV_TILES:
        bx, by = tile_xy(gx, gy, W, H)
        # Closed underside soffit slab inset 20mm inside the tile edge (z = 0.318..0.346, zero Z-fighting!)
        bm_append_box(bm_dark, (bx, by, 0.332), (0.94, 0.94, 0.028))
        # Exposed steel cross-girder ribs hanging beneath deck
        for rib_off in (-0.30, 0.0, 0.30):
            bm_append_box(bm_hull, (bx + rib_off, by, 0.304), (0.055, 0.90, 0.036))

    # Heavy I-beam corner support columns standing cleanly beneath the two L-shaped bridges!
    bridge_col_coords = [
        # West Bridge columns beneath (0,3),(0,4),(1,3)
        (-5.86,  0.86), (-4.14,  0.86), (-4.14,  0.14),
        (-5.86, -0.86), (-5.14, -0.86), (-5.14,  0.14),
        # East Bridge columns beneath (11,3),(11,4),(10,4)
        ( 5.86, -0.86), ( 4.14, -0.86), ( 4.14, -0.14),
        ( 5.86,  0.86), ( 5.14,  0.86), ( 5.14, -0.14),
    ]
    col_h = 0.326  # z = -0.008 .. +0.318
    for cx, cy in bridge_col_coords:
        # Bolted square steel baseplate on flight deck
        bm_append_box(bm_dark, (cx, cy, z_gnd + 0.016), (0.16, 0.16, 0.032), bevel=0.004)
        # True H/I-beam shaft (flanges + recessed web)
        bm_append_box(bm_hull, (cx - 0.042, cy, z_gnd + col_h * 0.5), (0.026, 0.115, col_h))
        bm_append_box(bm_hull, (cx + 0.042, cy, z_gnd + col_h * 0.5), (0.026, 0.115, col_h))
        bm_append_box(bm_dark, (cx, cy, z_gnd + col_h * 0.5), (0.068, 0.032, col_h))
        # Upper structural capital collar under soffit
        bm_append_box(bm_dark, (cx, cy, 0.302), (0.155, 0.155, 0.036), bevel=0.004)

    # Perimeter horizontal steel fascia lip wrapping the lower edge of the elevated decks (z = 0.322..0.354)
    # West bridge fascia beams
    bm_append_box(bm_hull, (-5.00,  0.985, 0.336), (1.98, 0.032, 0.036))
    bm_append_box(bm_hull, (-4.015, 0.500, 0.336), (0.032, 0.98, 0.036))
    bm_append_box(bm_hull, (-4.50,  0.015, 0.336), (0.98, 0.032, 0.036))
    bm_append_box(bm_hull, (-5.50, -0.985, 0.336), (0.98, 0.032, 0.036))
    bm_append_box(bm_hull, (-5.015, -0.500, 0.336), (0.032, 0.98, 0.036))
    # East bridge fascia beams (180-deg symmetric)
    bm_append_box(bm_hull, ( 5.00, -0.985, 0.336), (1.98, 0.032, 0.036))
    bm_append_box(bm_hull, ( 4.015, -0.500, 0.336), (0.032, 0.98, 0.036))
    bm_append_box(bm_hull, ( 4.50, -0.015, 0.336), (0.98, 0.032, 0.036))
    bm_append_box(bm_hull, ( 5.50,  0.985, 0.336), (0.98, 0.032, 0.036))
    bm_append_box(bm_hull, ( 5.015,  0.500, 0.336), (0.032, 0.98, 0.036))

    # --- B. Translucent Glowing Cyan Glass Safety Railings (strictly >= 0.453m from every tile center!) ---
    def add_glass_railing_seg(p0_xy, p1_xy):
        x0, y0 = p0_xy
        x1, y1 = p1_xy
        dx, dy = x1 - x0, y1 - y0
        length = math.hypot(dx, dy)
        if length < 0.05:
            return
        mx, my = (x0 + x1) * 0.5, (y0 + y1) * 0.5
        yaw = math.degrees(math.atan2(dy, dx))
        rm = rot_deg(yaw=yaw)
        rail_h = 0.225  # z = 0.442 .. 0.667
        # Bottom dark-steel toe-kick base strip
        bm_append_box(bm_dark, (mx, my, z_plat + 0.018), (length, 0.030, 0.036), rot_mat3=rm)
        # Translucent icy-cyan glass safety balustrade panel (real 12mm 3D solid, genuinely see-through!)
        bm_append_box(bm_glass, (mx, my, z_plat + 0.120), (max(0.02, length - 0.02), 0.012, 0.168), rot_mat3=rm)
        # Top metallic handrail bar + ultra-slim glowing cyan accent strip underneath
        bm_append_box(bm_bright, (mx, my, z_plat + rail_h), (length + 0.016, 0.030, 0.022), rot_mat3=rm)
        bm_append_box(bm_cyan, (mx, my, z_plat + rail_h - 0.016), (max(0.02, length - 0.02), 0.018, 0.008), rot_mat3=rm)
        # Crisp vertical stanchion posts every ~0.34m so the glass railing shows authentic architectural mullions!
        n_posts = max(2, int(round(length / 0.34)) + 1)
        for i in range(n_posts):
            t = i / (n_posts - 1)
            px = x0 + dx * t
            py = y0 + dy * t
            post_w = 0.032 if (i == 0 or i == n_posts - 1) else 0.018
            bm_append_box(bm_dark, (px, py, z_plat + rail_h * 0.5), (post_w, post_w, rail_h + 0.012))

    # West Bridge perimeter railings (inset 0.030m from outer edge -> 0.470m from tile centers; inner edge >= 0.455m!)
    west_rails = [
        ((-5.97,  0.97), (-4.03,  0.97)),  # North 2-tile rim
        ((-4.03,  0.97), (-4.03,  0.03)),  # East rim of (1,3)
        ((-4.03,  0.03), (-5.03,  0.03)),  # South rim of (1,3)
        ((-5.97, -0.97), (-5.03, -0.97)),  # South rim of (0,4)
        ((-5.97,  0.97), (-5.97,  0.56)),  # West rim N of control tower
        ((-5.97, -0.56), (-5.97, -0.97)),  # West rim S of control tower
        # Short stub posts flanking the East staircase opening on (0,4) (opening y in [-0.82, -0.18])
        ((-5.03,  0.03), (-5.03, -0.16)),
        ((-5.03, -0.84), (-5.03, -0.97)),
    ]
    for a, b in west_rails:
        add_glass_railing_seg(a, b)

    # East Bridge perimeter railings (180-deg symmetric!)
    east_rails = [
        (( 5.97, -0.97), ( 4.03, -0.97)),  # South 2-tile rim
        (( 4.03, -0.97), ( 4.03, -0.03)),  # West rim of (10,4)
        (( 4.03, -0.03), ( 5.03, -0.03)),  # North rim of (10,4)
        (( 5.97,  0.97), ( 5.03,  0.97)),  # North rim of (11,3)
        (( 5.97, -0.97), ( 5.97, -0.56)),  # East rim S of control tower
        (( 5.97,  0.56), ( 5.97,  0.97)),  # East rim N of control tower
        # Short stub posts flanking the West staircase opening on (11,3) (opening y in [+0.18, +0.82])
        (( 5.03, -0.03), ( 5.03,  0.16)),
        (( 5.03,  0.84), ( 5.03,  0.97)),
    ]
    for a, b in east_rails:
        add_glass_railing_seg(a, b)

    # --- C. Twin Inclined Industrial Steel Staircases + Sloped Handrails ---
    # West Staircase: (0,4) East edge x=-5.00 descending East onto (1,4) (climbing '-X')
    # East Staircase: (11,3) West edge x=+5.00 descending West onto (10,3) (climbing '+X')
    stair_configs = [
        ("Bridge_StairW", -4.79, -0.50, '-X'),
        ("Bridge_StairE",  4.79,  0.50, '+X'),
    ]
    stair_w = 0.58
    stair_run = 0.40
    stair_steps = 6
    for sname, sx_c, sy_c, sdir in stair_configs:
        objs.extend(build_sculpted_staircase(
            sname, sx_c, sy_c, z_gnd, z_plat, sdir,
            width=stair_w, mat=mats["steel_hull"], steps=stair_steps, run=stair_run,
            side_curbs=True, curb_mat=mats["steel_dark"],
        ))
        # Anti-slip metallic step nosing bars + exact endpoint-swept steel & cyan handrails!
        step_d = stair_run / stair_steps
        step_h = (z_plat - z_gnd) / stair_steps
        climb_sgn = 1.0 if sdir == '+X' else -1.0
        for i in range(stair_steps):
            u_front = -stair_run * 0.5 + i * step_d + 0.008
            zs = z_gnd + (i + 1) * step_h
            if i == stair_steps - 1:
                zs = min(zs, z_plat - 0.006)
            wx = sx_c + climb_sgn * u_front
            bm_append_box(bm_bright, (wx, sy_c, zs - 0.003), (0.024, stair_w - 0.014, 0.014))

        for rv in (-0.33, 0.33):
            x_low = sx_c - climb_sgn * (stair_run * 0.5 - 0.01)
            x_high = sx_c + climb_sgn * (stair_run * 0.5 + 0.01)
            y_r = sy_c + rv
            p_b_foot = Vector((x_low, y_r, z_gnd))
            p_b_top = Vector((x_low, y_r, z_gnd + 0.22))
            p_t_top = Vector((x_high, y_r, z_plat + 0.225))
            p_t_foot = Vector((x_high, y_r, z_plat - 0.01))
            bm_append_tube_path(bm_dark, [p_b_foot, p_b_top], radius=0.014, segs=6)
            bm_append_tube_path(bm_dark, [p_t_foot, p_t_top], radius=0.014, segs=6)
            bm_append_tube_path(bm_bright, [p_b_top, p_t_top], radius=0.015, segs=6)
            bm_append_tube_path(
                bm_cyan,
                [p_b_top - Vector((0, 0, 0.075)), p_t_top - Vector((0, 0, 0.075))],
                radius=0.010, segs=5,
            )

    # --- D. Twin Cutaway Armored Radar-Mast Control Towers (strictly OUTSIDE |bx| >= 6.08!) ---
    for sx in (-1.0, 1.0):
        # Tower center sits squarely on cantilevered hull sponson at |bx| = 6.35, by = 0.0
        tx = sx * 6.35
        # 1. Tapered armored naval bridge bunker (z = 0.02..1.02)
        # Strictly stays within x in [6.09, 6.61] (inner face |bx| = 6.09 > 6.04!)
        bot_pts = [(-0.25, -0.52), (0.25, -0.52), (0.25, 0.52), (-0.25, 0.52)]
        top_pts = [(-0.18, -0.36), (0.18, -0.36), (0.18, 0.36), (-0.18, 0.36)]
        bm_append_tapered_prism(bm_wall, bot_pts, top_pts, 0.02, 1.02, offset=(tx, 0.0, 0.0))

        # External vertical structural armor buttress ribs on tower sides
        for sy_r in (-0.36, 0.36):
            bm_append_box(bm_dark, (tx, sy_r, 0.48), (0.42, 0.09, 0.88), bevel=0.008)
        # Armored lower mechanical base collar
        bm_append_box(bm_hull, (tx, 0.0, 0.14), (0.52, 1.06, 0.24), bevel=0.012)

        # Glowing electric-cyan armored command-bridge viewport window slit facing INWARD onto the deck!
        inward_x = tx - sx * 0.205  # at |bx| = 6.145 (strictly outside 6.06!)
        bm_append_box(bm_dark, (inward_x, 0.0, 0.78), (0.048, 0.64, 0.14), bevel=0.006)
        bm_append_box(bm_cyan, (inward_x - sx * 0.016, 0.0, 0.78), (0.024, 0.54, 0.072))
        # Armored brow visor overhanging bridge window
        bm_append_box(bm_hull, (inward_x - sx * 0.015, 0.0, 0.865), (0.095, 0.68, 0.038), bevel=0.005)
        # Lower deck-level armored hatch door facing catwalk
        bm_append_box(bm_dark, (tx - sx * 0.225, 0.0, 0.56), (0.045, 0.32, 0.22), bevel=0.005)

        # 2. Upper Armored Sensor Roof Deck & Pedestal Collar (z = 1.02..1.16)
        bm_append_box(bm_hull, (tx, 0.0, 1.055), (0.42, 0.80, 0.070), bevel=0.010)
        bm_append_cyl(bm_dark, (tx, 0.0, 1.135), 0.145, 0.125, 0.095, segs=12)
        bm_append_cyl(bm_cyan, (tx, 0.0, 1.110), 0.142, 0.142, 0.020, segs=12)

        # 3. Sculpted Curved Naval Parabolic Radar Dish atop Tower (strictly |bx| >= 6.08!)
        # Dish center at (sx * 6.40, 0.0, 1.46), width 0.54m, facing inward (+X for West, -X for East)
        dish_yaw = -90.0 if sx < 0 else 90.0  # local +Y points inward toward flight deck!
        dish_rm = rot_deg(yaw=dish_yaw) @ rot_deg(pitch=14.0)
        dish_pos = (sx * 6.40, 0.0, 1.46)
        # Pedestal fork cradle
        bm_append_box(bm_hull, (sx * 6.40, 0.0, 1.25), (0.14, 0.18, 0.16), bevel=0.006)
        bm_append_curved_dish(
            bm_bright, width=0.54, height=0.38, depth=0.12, thickness=0.028,
            segs_x=6, segs_y=4, rot_mat3=dish_rm, offset=dish_pos,
        )
        # Rear structural dish backing hub + front feed horn transceiver
        bm_append_box(bm_dark, Vector(dish_pos) + (dish_rm @ Vector((0.0, -0.09, 0.0))), (0.16, 0.08, 0.18), rot_mat3=dish_rm, bevel=0.005)
        bm_append_cyl(bm_dark, Vector(dish_pos) + (dish_rm @ Vector((0.0, 0.075, 0.0))), 0.020, 0.013, 0.15, rot_mat3=dish_rm @ rot_deg(pitch=90.0), segs=8)
        bm_append_box(bm_cyan, Vector(dish_pos) + (dish_rm @ Vector((0.0, 0.155, 0.0))), (0.14, 0.028, 0.030), rot_mat3=dish_rm)

        # 4. Twin Tall Comms/Antenna Needle Masts + Crossbars + Red Aviation Beacon (|bx| = 6.46!)
        for sy_m, mh in ((-0.30, 0.74), (0.30, 0.56)):
            mx_m = sx * 6.46
            bm_append_cyl(bm_dark, (mx_m, sy_m, 1.09 + mh * 0.5), 0.024, 0.009, mh, segs=8)
            bm_append_box(bm_bright, (mx_m, sy_m, 1.09 + mh * 0.62), (0.022, 0.22, 0.018))
            bm_append_box(bm_bright, (mx_m, sy_m, 1.09 + mh * 0.82), (0.018, 0.14, 0.016))
        # Glowing red aviation warning light on tallest spire tip
        bm_append_cyl(bm_red, (sx * 6.46, -0.30, 1.09 + 0.755), 0.022, 0.018, 0.036, segs=8)

    objs.append(bm_to_obj(bm_dark, "Bridges_SteelStructure", mats["steel_dark"]))
    objs.append(bm_to_obj(bm_hull, "Bridges_SteelGirders", mats["steel_hull"]))
    objs.append(bm_to_obj(bm_wall, "Bridges_TowerArmor", mats["hull_wall"], box_uv_scale=1.1))
    objs.append(bm_to_obj(bm_bright, "Bridges_RailAndDishes", mats["steel_bright"]))
    objs.append(bm_to_obj(bm_glass, "Bridges_CyanGlassRails", mats["cyan_glass"]))
    objs.append(bm_to_obj(bm_cyan, "Bridges_CyanGlowTrim", mats["glow_cyan"]))
    objs.append(bm_to_obj(bm_red, "Bridges_BeaconRed", mats["glow_red"]))
    return objs


# ---------------------------------------------------------------------------
# 5. Blocking Landmarks (5,3) & (6,4): 2 Parked S.H.I.E.L.D. Quinjet Stealth Jets
# ---------------------------------------------------------------------------

def build_quinjets(mats):
    """
    2 sleek parked S.H.I.E.L.D. Quinjet Stealth Tactical Jets on blocking tiles
    (5,3) and (6,4), mirrored diagonally across the central glowing S.H.I.E.L.D.
    emblem with EVERY vertex kept cleanly within <= 0.47m half-extent of its tile!
    Sculpted features:
      - Faceted chined stealth fuselage + sharp radar nose cone + twin side air intakes
      - Swept angular delta/stealth wings with bright electric-cyan wingtip trim stripes
      - Tinted glossy faceted stealth cockpit canopy with metallic canopy frame & cyan HUD
      - Canted twin outward-angled stealth V-tail vertical stabilizers
      - Twin rear vectored jet exhaust nozzles with blazing electric-cyan afterburners
      - 3-point tricycle landing gear struts & rubber tires seated firmly at z = -0.008!
    """
    objs = []
    bm_body = bmesh.new()
    bm_panel = bmesh.new()
    bm_dark = bmesh.new()
    bm_bright = bmesh.new()
    bm_canopy = bmesh.new()
    bm_rubber = bmesh.new()
    bm_cyan = bmesh.new()
    bm_hot = bmesh.new()

    z_gnd = elev_z(0)  # -0.008

    # (gx, gy, yaw_deg): local +Y is nose forward!
    # (5,3) faces SSW (+160 deg) & (6,4) faces NNE (-20 deg) -> mirrored dynamic carrier pose!
    jet_configs = [
        (5, 3,  160.0),
        (6, 4,  -20.0),
    ]

    for gx, gy, yaw_deg in jet_configs:
        bx, by = tile_xy(gx, gy, W, H)
        rm = rot_deg(yaw=yaw_deg)
        base_o = Vector((bx, by, z_gnd))

        def jpos(lx, ly, lz):
            return base_o + (rm @ Vector((lx, ly, lz)))

        # --- 1. 3-Point Tricycle Landing Gear Struts & Wheels (seated at z=0.0 local) ---
        gear_pts = [(0.0, 0.25, 0.034), (-0.155, -0.11, 0.038), (0.155, -0.11, 0.038)]
        for gx_l, gy_l, wr in gear_pts:
            # Rubber wheel
            bm_append_cyl(bm_rubber, jpos(gx_l, gy_l, wr), wr, wr, 0.028, rot_mat3=rm @ rot_deg(roll=90.0), segs=10)
            bm_append_cyl(bm_bright, jpos(gx_l, gy_l, wr), wr * 0.48, wr * 0.48, 0.032, rot_mat3=rm @ rot_deg(roll=90.0), segs=8)
            # Hydraulic strut up into fuselage belly
            bm_append_cyl(bm_bright, jpos(gx_l, gy_l, 0.075), 0.012, 0.012, 0.088, rot_mat3=rm, segs=6)

        # --- 2. Main Faceted Stealth Lifting-Body Fuselage (bolder heroic proportions, fits <= 0.47m!) ---
        fus_bot = [
            (0.00,  0.46),
            (0.09,  0.24),
            (0.175, 0.05),
            (0.175, -0.27),
            (0.125, -0.38),
            (-0.125, -0.38),
            (-0.175, -0.27),
            (-0.175, 0.05),
            (-0.09,  0.24),
        ]
        fus_top = [
            (0.00,  0.42),
            (0.068, 0.23),
            (0.145, 0.05),
            (0.145, -0.26),
            (0.105, -0.37),
            (-0.105, -0.37),
            (-0.145, -0.26),
            (-0.145, 0.05),
            (-0.068, 0.23),
        ]
        bm_append_tapered_prism(bm_body, fus_bot, fus_top, 0.098, 0.190, rot_mat3=rm, offset=base_o)

        # Upper dorsal stealth armor spine fairing (z = 0.184..0.265 -> strong silhouette!)
        spine_b = [
            (0.00,  0.22),
            (0.098, 0.06),
            (0.120, -0.26),
            (0.088, -0.36),
            (-0.088, -0.36),
            (-0.120, -0.26),
            (-0.098, 0.06),
        ]
        spine_t = [
            (0.00,  0.16),
            (0.064, 0.04),
            (0.085, -0.25),
            (0.060, -0.35),
            (-0.060, -0.35),
            (-0.085, -0.25),
            (-0.064, 0.04),
        ]
        bm_append_tapered_prism(bm_panel, spine_b, spine_t, 0.184, 0.262, rot_mat3=rm, offset=base_o)

        # Twin angular stealth side engine nacelles flanking cockpit
        for sx_i in (-1.0, 1.0):
            bm_append_box(bm_dark, jpos(sx_i * 0.135, 0.07, 0.148), (0.070, 0.24, 0.066), rot_mat3=rm, bevel=0.009)
            bm_append_box(bm_panel, jpos(sx_i * 0.158, -0.08, 0.162), (0.082, 0.32, 0.062), rot_mat3=rm, bevel=0.009)

        # --- 3. Tinted Faceted Stealth Cockpit Canopy + Cyan HUD Accent ---
        can_b = [(0.0, 0.30), (0.072, 0.13), (0.058, -0.03), (-0.058, -0.03), (-0.072, 0.13)]
        can_t = [(0.0, 0.21), (0.042, 0.11), (0.034,  0.00), (-0.034,  0.00), (-0.042, 0.11)]
        bm_append_tapered_prism(bm_canopy, can_b, can_t, 0.186, 0.282, rot_mat3=rm, offset=base_o)
        # Canopy center metal frame bow + bright nose radome tip accent
        bm_append_box(bm_bright, jpos(0.0, 0.115, 0.268), (0.105, 0.020, 0.026), rot_mat3=rm)
        bm_append_box(bm_cyan, jpos(0.0, 0.215, 0.228), (0.060, 0.024, 0.016), rot_mat3=rm)

        # --- 4. Swept Angular Stealth Main Wings + Glowing Electric-Cyan Wingtip Stripes! ---
        for sx_w in (-1.0, 1.0):
            # Swept trapezoidal stealth wing polygon (spans x from 0.12 to 0.425!)
            w_pts = [
                (sx_w * 0.12,  0.08),
                (sx_w * 0.425, -0.08),
                (sx_w * 0.402, -0.205),
                (sx_w * 0.12, -0.255),
            ]
            if sx_w < 0:
                w_pts.reverse()
            bm_append_prism(bm_body, w_pts, 0.136, 0.172, rot_mat3=rm, offset=base_o, bevel=0.007)

            # Upper stealth wing armor plating + VTOL turbine disc detail
            bm_append_box(bm_panel, jpos(sx_w * 0.258, -0.108, 0.176), (0.160, 0.125, 0.014), rot_mat3=rm @ rot_deg(yaw=sx_w * -16.0))
            bm_append_cyl(bm_dark, jpos(sx_w * 0.235, -0.098, 0.182), 0.048, 0.048, 0.012, rot_mat3=rm, segs=10)

            # Iconic Bright Electric-Cyan Wingtip Accent Stripe (matches concept art!)
            tip_pts = [
                (sx_w * 0.352, -0.052),
                (sx_w * 0.428, -0.082),
                (sx_w * 0.406, -0.208),
                (sx_w * 0.336, -0.188),
            ]
            if sx_w < 0:
                tip_pts.reverse()
            bm_append_prism(bm_cyan, tip_pts, 0.140, 0.176, rot_mat3=rm, offset=base_o)

            # Swept horizontal rear tailplane elevators
            t_pts = [
                (sx_w * 0.11, -0.255),
                (sx_w * 0.270, -0.335),
                (sx_w * 0.248, -0.405),
                (sx_w * 0.11, -0.382),
            ]
            if sx_w < 0:
                t_pts.reverse()
            bm_append_prism(bm_panel, t_pts, 0.145, 0.168, rot_mat3=rm, offset=base_o, bevel=0.004)

            # Canted Twin V-Tail Vertical Stabilizer Fins (tall sleek stealth fins rising to z=0.40!)
            fin_rm = rm @ rot_deg(roll=sx_w * -24.0)
            bm_append_box(bm_panel, jpos(sx_w * 0.145, -0.295, 0.285), (0.024, 0.195, 0.205), rot_mat3=fin_rm @ rot_deg(pitch=-22.0), bevel=0.005)
            bm_append_box(bm_cyan, jpos(sx_w * 0.175, -0.330, 0.358), (0.018, 0.095, 0.020), rot_mat3=fin_rm)

        # --- 5. Twin Rear Vectored Jet Exhaust Nozzles + Blazing Electric-Blue Afterburner Cores ---
        for sx_e in (-0.076, 0.076):
            bm_append_cyl(bm_dark, jpos(sx_e, -0.380, 0.168), 0.056, 0.048, 0.085, rot_mat3=rm @ rot_deg(pitch=90.0), segs=12)
            bm_append_cyl(bm_cyan, jpos(sx_e, -0.415, 0.168), 0.038, 0.034, 0.028, rot_mat3=rm @ rot_deg(pitch=90.0), segs=10)
            bm_append_cyl(bm_hot,  jpos(sx_e, -0.424, 0.168), 0.022, 0.020, 0.016, rot_mat3=rm @ rot_deg(pitch=90.0), segs=8)

    objs.append(bm_to_obj(bm_body, "Quinjets_StealthHull", mats["titanium_jet"]))
    objs.append(bm_to_obj(bm_panel, "Quinjets_ArmorPanels", mats["titanium_panel"]))
    objs.append(bm_to_obj(bm_dark, "Quinjets_IntakesAndNozzles", mats["steel_dark"]))
    objs.append(bm_to_obj(bm_bright, "Quinjets_LandingGear", mats["steel_bright"]))
    objs.append(bm_to_obj(bm_canopy, "Quinjets_CockpitCanopy", mats["canopy_glass"]))
    objs.append(bm_to_obj(bm_rubber, "Quinjets_Tires", mats["rubber"]))
    objs.append(bm_to_obj(bm_cyan, "Quinjets_CyanTrimAndGlow", mats["glow_cyan"]))
    objs.append(bm_to_obj(bm_hot, "Quinjets_AfterburnerCore", mats["glow_cyan_hot"]))
    return objs


# ---------------------------------------------------------------------------
# 6. Blocking Landmarks (3,2) & (8,5): CIWS Gatling Turret Pod & Swept-Dish Radar Pod
# ---------------------------------------------------------------------------

def build_turret_and_radar_pods(mats):
    """
    Signature pair of armored naval defense pods matching the concept art:
      - (3, 2): Armored Carrier CIWS 6-Barrel Rotary Gatling Turret Pod
      - (8, 5): Armored Carrier Swept-Dish Parabolic Radar Pod
    Both sit on matching heavy stepped octagonal armored naval pedestals with
    vertical armor buttresses, recessed louver panels & glowing electric-cyan
    status ring collars — every vertex strictly inside <= 0.47m half-extent!
    """
    objs = []
    bm_hull = bmesh.new()
    bm_dark = bmesh.new()
    bm_mid = bmesh.new()
    bm_bright = bmesh.new()
    bm_cyan = bmesh.new()

    z_gnd = elev_z(0)  # -0.008

    def add_oct_pedestal(cx, cy):
        # Heavy lower octagonal armored skirt base (z = -0.008..+0.056)
        bm_append_oct_frustum(bm_dark, cx, cy, 0.455, 0.440, z_gnd, z_gnd + 0.064)
        # Main sloped octagonal armored bunker pedestal (r=0.415 -> 0.305 over h=0.200; apothem slope = 26.8 deg!)
        bm_append_oct_frustum(bm_hull, cx, cy, 0.415, 0.305, z_gnd + 0.058, z_gnd + 0.258)
        # 8 crisp vertical corner armor buttresses + 4 cleanly proud side access hatches (ZERO grazing overlap!)
        # Note: bm_append_oct_frustum places vertices at (i+0.5)*45 deg -> flat face normals are at i*45 deg!
        # At z_mid (z_gnd + 0.158), flat face apothem = 0.360 * cos(22.5 deg) = 0.3326, slope angle = atan((0.11*0.9239)/0.20) = 26.9 deg!
        for i in range(8):
            # 8 corner vertex ribs at (i+0.5)*45 deg (protruding cleanly from radial r=0.355 to 0.405!)
            ang_v = (i + 0.5) * (math.pi / 4.0)
            cv, sv = math.cos(ang_v), math.sin(ang_v)
            rm_v = rot_deg(yaw=math.degrees(ang_v)) @ rot_deg(roll=-28.8)
            bm_append_box(
                bm_mid,
                (cx + 0.365 * cv, cy + 0.365 * sv, z_gnd + 0.158),
                (0.062, 0.048, 0.185),
                rot_mat3=rm_v,
                bevel=0.005,
            )
            # 4 bold recessed/framed side armor hatch plaques on cardinal flat faces (i = 0,2,4,6 -> ang_f = i*45 deg!)
            # Placed at r = 0.342 with thickness 0.042 -> extends 0.321..0.363, outer face is cleanly 30mm PROUD of apothem 0.3326!
            if i % 2 == 0:
                ang_f = i * (math.pi / 4.0)
                cf, sf = math.cos(ang_f), math.sin(ang_f)
                rm_f = rot_deg(yaw=math.degrees(ang_f)) @ rot_deg(roll=-26.9)
                bm_append_box(
                    bm_dark,
                    (cx + 0.344 * cf, cy + 0.344 * sf, z_gnd + 0.156),
                    (0.042, 0.155, 0.120),
                    rot_mat3=rm_f,
                    bevel=0.004,
                )
                bm_append_box(
                    bm_bright,
                    (cx + 0.362 * cf, cy + 0.362 * sf, z_gnd + 0.156),
                    (0.016, 0.105, 0.068),
                    rot_mat3=rm_f,
                )
        # Glowing cyan status ring groove + upper rotating azimuth turret bearing collar
        bm_append_cyl(bm_cyan, (cx, cy, z_gnd + 0.266), 0.280, 0.280, 0.022, segs=16)
        bm_append_cyl(bm_dark, (cx, cy, z_gnd + 0.304), 0.292, 0.272, 0.060, segs=16)
        bm_append_cyl(bm_mid,  (cx, cy, z_gnd + 0.342), 0.242, 0.232, 0.030, segs=16)

    # --- A. Armored Carrier CIWS 6-Barrel Rotary Gatling Turret Pod at (3, 2) ---
    tx, ty = tile_xy(CIWS_TILE[0], CIWS_TILE[1], W, H)
    add_oct_pedestal(tx, ty)

    yaw_ciws = -32.0  # Aims dynamically toward center/SE across the flight deck!
    rm_c = rot_deg(yaw=yaw_ciws)
    o_c = Vector((tx, ty, z_gnd + 0.345))

    def cpos(lx, ly, lz):
        return o_c + (rm_c @ Vector((lx, ly, lz)))

    # Armored rotating gimbal yoke (twin side trunnion cheeks)
    bm_append_box(bm_hull, cpos(0.0, -0.02, 0.035), (0.34, 0.28, 0.072), rot_mat3=rm_c, bevel=0.008)
    for sx_y in (-0.155, 0.155):
        bm_append_box(bm_hull, cpos(sx_y, -0.02, 0.145), (0.068, 0.22, 0.195), rot_mat3=rm_c, bevel=0.008)
        # Side ammunition drum pods
        bm_append_cyl(bm_dark, cpos(sx_y * 1.24, -0.04, 0.145), 0.068, 0.068, 0.055, rot_mat3=rm_c @ rot_deg(roll=90.0), segs=10)

    # Armored gun breech housing (slightly elevated +8 deg!)
    rm_gun = rm_c @ rot_deg(pitch=8.0)
    gun_o = cpos(0.0, -0.02, 0.175)

    def gpos(lx, ly, lz):
        return gun_o + (rm_gun @ Vector((lx, ly, lz)))

    bm_append_box(bm_mid,  gpos(0.0, -0.04, 0.0), (0.22, 0.32, 0.185), rot_mat3=rm_gun, bevel=0.012)
    bm_append_box(bm_dark, gpos(0.0, -0.20, 0.01), (0.19, 0.09, 0.155), rot_mat3=rm_gun, bevel=0.008)
    # Top electro-optical targeting radar/FLIR sensor pod with glowing cyan optic lens!
    bm_append_box(bm_hull, gpos(0.0, -0.03, 0.135), (0.14, 0.19, 0.092), rot_mat3=rm_gun, bevel=0.008)
    bm_append_box(bm_dark, gpos(0.0,  0.068, 0.135), (0.11, 0.024, 0.065), rot_mat3=rm_gun)
    bm_append_box(bm_cyan, gpos(0.0,  0.082, 0.135), (0.082, 0.016, 0.036), rot_mat3=rm_gun)

    # 6-Barrel Rotary CIWS Gatling Cannon Cluster (front tip stays inside <= 0.46m from tile center!)
    bm_append_cyl(bm_dark, gpos(0.0, 0.145, -0.005), 0.072, 0.068, 0.065, rot_mat3=rm_gun @ rot_deg(pitch=90.0), segs=12)
    barrel_len = 0.285
    for k in range(6):
        ang = k * (math.pi / 3.0)
        bx_b = 0.038 * math.cos(ang)
        bz_b = 0.038 * math.sin(ang) - 0.005
        bm_append_cyl(bm_bright, gpos(bx_b, 0.16 + barrel_len * 0.5, bz_b), 0.012, 0.011, barrel_len, rot_mat3=rm_gun @ rot_deg(pitch=90.0), segs=6)
    # Central rotor shaft + 2 bolted barrel clamp collars + perforated muzzle ring
    bm_append_cyl(bm_dark, gpos(0.0, 0.16 + barrel_len * 0.5, -0.005), 0.018, 0.018, barrel_len - 0.01, rot_mat3=rm_gun @ rot_deg(pitch=90.0), segs=8)
    for clamp_y in (0.26, 0.36, 0.425):
        bm_append_cyl(bm_dark, gpos(0.0, clamp_y, -0.005), 0.056, 0.056, 0.024, rot_mat3=rm_gun @ rot_deg(pitch=90.0), segs=10)

    # --- B. Armored Carrier Swept-Dish Parabolic Radar Pod at (8, 5) ---
    rx, ry = tile_xy(RADAR_TILE[0], RADAR_TILE[1], W, H)
    add_oct_pedestal(rx, ry)

    yaw_rad = 146.0  # Aims dramatically NW across central SHIELD emblem toward West bridge!
    rm_r = rot_deg(yaw=yaw_rad)
    o_r = Vector((rx, ry, z_gnd + 0.345))

    def rpos(lx, ly, lz):
        return o_r + (rm_r @ Vector((lx, ly, lz)))

    # Armored azimuth fork yoke cradling tilted parabolic radar array
    bm_append_box(bm_hull, rpos(0.0, 0.0, 0.035), (0.30, 0.22, 0.072), rot_mat3=rm_r, bevel=0.008)
    for sx_f in (-0.125, 0.125):
        bm_append_box(bm_hull, rpos(sx_f, -0.02, 0.145), (0.058, 0.15, 0.185), rot_mat3=rm_r, bevel=0.008)
    bm_append_cyl(bm_dark, rpos(0.0, -0.02, 0.205), 0.038, 0.038, 0.30, rot_mat3=rm_r @ rot_deg(roll=90.0), segs=10)

    # Swept Curved Parabolic Naval Radar Dish (tilted upward +22 deg!)
    dish_rm = rm_r @ rot_deg(pitch=22.0)
    dish_o = rpos(0.0, 0.02, 0.265)
    bm_append_curved_dish(
        bm_mid, width=0.58, height=0.35, depth=0.12, thickness=0.028,
        segs_x=6, segs_y=4, rot_mat3=dish_rm, offset=dish_o,
    )
    # Dish rim stiffening bezel & rear armored servo drive housing
    bm_append_box(bm_dark, dish_o + (dish_rm @ Vector((0.0, -0.095, 0.0))), (0.20, 0.10, 0.18), rot_mat3=dish_rm, bevel=0.008)
    for rx_rib in (-0.18, 0.0, 0.18):
        bm_append_box(bm_dark, dish_o + (dish_rm @ Vector((rx_rib, -0.03, 0.0))), (0.024, 0.045, 0.30), rot_mat3=dish_rm)
    # Tripod front feed-horn struts + glowing electric-cyan transceiver sensor bar!
    for f_off in ((-0.12, -0.08), (0.12, -0.08), (0.0, 0.11)):
        p_dish = dish_o + (dish_rm @ Vector((f_off[0], 0.01, f_off[1])))
        p_tip = dish_o + (dish_rm @ Vector((0.0, 0.175, 0.0)))
        bm_append_tube_path(bm_bright, [p_dish, p_tip], radius=0.011, segs=5)
    bm_append_box(bm_dark, dish_o + (dish_rm @ Vector((0.0, 0.175, 0.0))), (0.16, 0.038, 0.044), rot_mat3=dish_rm, bevel=0.005)
    bm_append_box(bm_cyan, dish_o + (dish_rm @ Vector((0.0, 0.196, 0.0))), (0.135, 0.018, 0.024), rot_mat3=dish_rm)

    objs.append(bm_to_obj(bm_hull, "Pods_ArmorPedestals", mats["steel_hull"]))
    objs.append(bm_to_obj(bm_dark, "Pods_MechanicalDark", mats["steel_dark"]))
    objs.append(bm_to_obj(bm_mid, "Pods_TurretAndDish", mats["steel_mid"]))
    objs.append(bm_to_obj(bm_bright, "Pods_BarrelsAndStruts", mats["steel_bright"]))
    objs.append(bm_to_obj(bm_cyan, "Pods_CyanSensors", mats["glow_cyan"]))
    return objs


# ---------------------------------------------------------------------------
# 7. 8 Hindering Cover Tiles (z <= 0.34m above floor, Center Radius >= 0.29m Clear!)
# ---------------------------------------------------------------------------

def build_hindering_cover(mats):
    """
    Authentic S.H.I.E.L.D. flight-deck hindering cover strictly adhering to:
      - Height <= 0.32m above elev_z(0) (contract <= 0.34m)
      - Rim-clustered leaving a wide-open center radius >= 0.29m clear on EVERY tile!
    Prop types matching the concept art:
      - (7,2): Yellow Wheeled Carrier Missile Cart (carrying 3 sleek olive/steel tactical missiles)
      - (4,5): Yellow Wheeled Carrier Ordnance/Cargo Cart (carrying strapped bolted crates)
      - (2,5), (9,2), (5,5), (6,2): Angled Hydraulic Jet Blast Deflectors (JBDs) with
        slatted blast panels, twin hydraulic lifting rams & yellow-black hazard edge stripes!
      - (1,5), (10,2): Bolted Dark-Titanium Cargo Crate Clusters with yellow trim & cyan locks!
    """
    objs = []
    bm_yellow = bmesh.new()
    bm_haz_y = bmesh.new()
    bm_haz_b = bmesh.new()
    bm_dark = bmesh.new()
    bm_hull = bmesh.new()
    bm_bright = bmesh.new()
    bm_rubber = bmesh.new()
    bm_olive = bmesh.new()
    bm_crate = bmesh.new()
    bm_cyan = bmesh.new()

    z_gnd = elev_z(0)  # -0.008

    # --- A. 2 Yellow Wheeled Carrier Missile / Ordnance Carts at (7,2) & (4,5) ---
    # Tucked strictly along one edge (|dy| in [0.30, 0.475] -> center radius >= 0.30m!)
    cart_configs = [
        (7, 2,  1.0, "missiles"),  # North rim of (7,2) -> yellow missile trailer!
        (4, 5, -1.0, "crates"),    # South rim of (4,5) -> yellow ordnance cargo cart!
    ]
    for gx, gy, rim_s, payload in cart_configs:
        bx, by = tile_xy(gx, gy, W, H)
        cy = by + rim_s * 0.405  # spans y in [rim*0.315 .. rim*0.495] -> min_r >= 0.315!
        cx = bx - rim_s * 0.05   # leaves space for front tow-hitch tongue on the opposite end!

        # 4 Rubber wheels + silver hubs (z = 0..0.072)
        for wx_off in (-0.19, 0.19):
            for wy_off in (-0.074, 0.074):
                bm_append_cyl(bm_rubber, (cx + wx_off, cy + wy_off, z_gnd + 0.036), 0.036, 0.036, 0.022, rot_deg(pitch=90.0), segs=10)
                bm_append_cyl(bm_bright, (cx + wx_off, cy + wy_off, z_gnd + 0.036), 0.017, 0.017, 0.026, rot_deg(pitch=90.0), segs=8)
            bm_append_cyl(bm_dark, (cx + wx_off, cy, z_gnd + 0.036), 0.011, 0.011, 0.15, rot_deg(pitch=90.0), segs=6)

        # Bright industrial safety-yellow flat trailer bed + corner bumper guards
        bm_append_box(bm_yellow, (cx, cy, z_gnd + 0.082), (0.48, 0.162, 0.044), bevel=0.006)
        bm_append_box(bm_dark,   (cx, cy, z_gnd + 0.056), (0.42, 0.125, 0.022))
        # Yellow side rails + angled front tow hitch tongue
        for sy_r in (-0.074, 0.074):
            bm_append_box(bm_haz_y, (cx, cy + sy_r, z_gnd + 0.114), (0.46, 0.014, 0.024))
        hitch_x = cx + rim_s * 0.30
        bm_append_box(bm_dark, (hitch_x, cy, z_gnd + 0.068), (0.14, 0.024, 0.018))
        bm_append_cyl(bm_haz_y, (hitch_x + rim_s * 0.065, cy, z_gnd + 0.068), 0.020, 0.020, 0.014, segs=8)

        if payload == "missiles":
            # Dark steel missile cradle racks + 3 sleek carrier tactical missiles!
            for cr_x in (-0.14, 0.14):
                bm_append_box(bm_dark, (cx + cr_x, cy, z_gnd + 0.125), (0.032, 0.154, 0.055))
            # 2 lower missiles + 1 upper centered missile (pyramid stack, top z <= 0.25!)
            m_offsets = [(-0.040, 0.155), (0.040, 0.155), (0.0, 0.210)]
            for my_off, mz_off in m_offsets:
                bm_append_cyl(bm_olive, (cx, cy + my_off, z_gnd + mz_off), 0.028, 0.028, 0.36, rot_deg(roll=90.0), segs=10)
                # Tapered aerodynamic warhead nose cone + yellow identification band + rear tail fins!
                bm_append_cyl(bm_bright, (cx + rim_s * 0.215, cy + my_off, z_gnd + mz_off), 0.028 if rim_s > 0 else 0.005, 0.005 if rim_s > 0 else 0.028, 0.072, rot_deg(roll=90.0), segs=8)
                bm_append_cyl(bm_haz_y,  (cx + rim_s * 0.130, cy + my_off, z_gnd + mz_off), 0.030, 0.030, 0.026, rot_deg(roll=90.0), segs=8)
                bm_append_box(bm_dark,   (cx - rim_s * 0.158, cy + my_off, z_gnd + mz_off), (0.046, 0.064, 0.008))
                bm_append_box(bm_dark,   (cx - rim_s * 0.158, cy + my_off, z_gnd + mz_off), (0.046, 0.008, 0.064))
        else:
            # Stacked bolted titanium ordnance crates strapped onto the yellow cargo cart!
            bm_append_box(bm_crate, (cx - 0.11, cy, z_gnd + 0.160), (0.20, 0.145, 0.115), bevel=0.006)
            bm_append_box(bm_crate, (cx + 0.11, cy, z_gnd + 0.150), (0.18, 0.140, 0.095), bevel=0.006)
            bm_append_box(bm_hull,  (cx - 0.03, cy, z_gnd + 0.245), (0.21, 0.125, 0.068), bevel=0.005)
            for strap_x in (-0.11, 0.11):
                bm_append_box(bm_haz_b, (cx + strap_x, cy, z_gnd + 0.165), (0.018, 0.156, 0.126))
            bm_append_box(bm_cyan, (cx - 0.11, cy - rim_s * 0.075, z_gnd + 0.165), (0.055, 0.012, 0.016))

    # --- B. 4 Angled Hydraulic Jet Blast Deflectors (JBDs) at (2,5), (9,2), (5,5), (6,2) ---
    jbd_configs = [
        (2, 5, -1.0, 0.68),  # South-rim JBD
        (9, 2,  1.0, 0.68),  # North-rim JBD
        (5, 5, -1.0, 0.60),  # South-rim inner JBD
        (6, 2,  1.0, 0.60),  # North-rim inner JBD
    ]
    for gx, gy, rim_s, jbd_w in jbd_configs:
        bx, by = tile_xy(gx, gy, W, H)
        # Base plate tucked strictly at |dy| in [0.315, 0.485] -> center radius >= 0.30m!
        cy_base = by + rim_s * 0.402
        bm_append_box(bm_dark, (bx, cy_base, z_gnd + 0.018), (jbd_w, 0.165, 0.036), bevel=0.004)
        # Angled armored battleship-steel blast deflector plate tilting cleanly inside |dy| >= 0.30m!
        tilt_deg = rim_s * 32.0
        rm_j = rot_deg(pitch=tilt_deg)
        panel_c = Vector((bx, by + rim_s * 0.405, z_gnd + 0.145))
        bm_append_box(bm_hull, panel_c, (jbd_w - 0.02, 0.030, 0.255), rot_mat3=rm_j, bevel=0.005)
        # Side dark-steel armored frame rails on both edges of the JBD blast shield
        for sx_e in (-1.0, 1.0):
            bm_append_box(bm_dark, panel_c + (rm_j @ Vector((sx_e * (jbd_w * 0.5 - 0.022), 0.0, 0.0))), (0.028, 0.038, 0.258), rot_mat3=rm_j)
        # Vertical corrugated heat-dissipation ribs on blast face
        n_ribs = 5
        for i in range(n_ribs):
            rx_r = -jbd_w * 0.35 + i * (jbd_w * 0.70 / (n_ribs - 1))
            bm_append_box(bm_dark, panel_c + (rm_j @ Vector((rx_r, -rim_s * 0.017, 0.0))), (0.028, 0.016, 0.210), rot_mat3=rm_j)
        # Crisp alternating yellow-and-black hazard safety stripes along top lip of the JBD!
        top_lip = panel_c + (rm_j @ Vector((0.0, 0.0, 0.125)))
        n_hz = 6
        seg_w = (jbd_w - 0.02) / n_hz
        for i in range(n_hz):
            hx = -((jbd_w - 0.02) * 0.5) + (i + 0.5) * seg_w
            dst_h = bm_haz_y if (i % 2 == 0) else bm_haz_b
            bm_append_box(dst_h, top_lip + (rm_j @ Vector((hx, 0.0, 0.0))), (seg_w - 0.004, 0.042, 0.036), rot_mat3=rm_j)
        # Twin angled steel hydraulic lifting piston rams behind the blast shield!
        for px_h in (-jbd_w * 0.28, jbd_w * 0.28):
            p_lo = Vector((bx + px_h, by + rim_s * 0.470, z_gnd + 0.024))
            p_hi = panel_c + (rm_j @ Vector((px_h, rim_s * 0.015, 0.055)))
            bm_append_tube_path(bm_bright, [p_lo, p_hi], radius=0.014, segs=6)
            bm_append_tube_path(bm_dark, [p_lo, (p_lo + p_hi) * 0.52], radius=0.022, segs=6)

    # --- C. 2 Bolted Dark-Titanium Cargo Crate Clusters at (1,5) & (10,2) ---
    crate_configs = [
        (1, 5, -1.0),  # SW flank near West bridge
        (10, 2, 1.0),  # NE flank near East bridge
    ]
    for gx, gy, rim_s in crate_configs:
        bx, by = tile_xy(gx, gy, W, H)
        # Primary double-stacked military cargo crate tucked into outer corner (min_r >= 0.305m!)
        c1x = bx + rim_s * 0.27
        c1y = by + rim_s * 0.392
        bm_append_box(bm_crate, (c1x, c1y, z_gnd + 0.102), (0.32, 0.172, 0.204), bevel=0.008)
        bm_append_box(bm_dark,  (c1x, c1y, z_gnd + 0.208), (0.33, 0.180, 0.020), bevel=0.004)
        for sx_b in (-0.13, 0.13):
            bm_append_box(bm_hull, (c1x + sx_b, c1y, z_gnd + 0.102), (0.038, 0.184, 0.214), bevel=0.004)
        bm_append_box(bm_haz_y, (c1x, c1y - rim_s * 0.090, z_gnd + 0.140), (0.16, 0.012, 0.022))
        bm_append_box(bm_cyan,  (c1x, c1y - rim_s * 0.090, z_gnd + 0.092), (0.060, 0.012, 0.016))

        # Secondary lower equipment case tucked along the adjacent rim edge (|dy| >= 0.325!)
        c2x = bx - rim_s * 0.23
        c2y = by + rim_s * 0.408
        bm_append_box(bm_hull,  (c2x, c2y, z_gnd + 0.075), (0.29, 0.148, 0.150), bevel=0.007)
        bm_append_box(bm_dark,  (c2x, c2y, z_gnd + 0.154), (0.30, 0.156, 0.016), bevel=0.004)
        bm_append_box(bm_yellow, (c2x + rim_s * 0.05, c2y, z_gnd + 0.208), (0.13, 0.102, 0.090), bevel=0.006)
        bm_append_box(bm_dark,  (c2x + rim_s * 0.05, c2y, z_gnd + 0.258), (0.055, 0.016, 0.014))

    objs.append(bm_to_obj(bm_yellow, "Cover_CartYellow", mats["cart_yellow"]))
    objs.append(bm_to_obj(bm_haz_y, "Cover_HazYellow", mats["haz_yellow"]))
    objs.append(bm_to_obj(bm_haz_b, "Cover_HazBlack", mats["haz_black"]))
    objs.append(bm_to_obj(bm_dark, "Cover_SteelDark", mats["steel_dark"]))
    objs.append(bm_to_obj(bm_hull, "Cover_ArmorPlates", mats["steel_hull"]))
    objs.append(bm_to_obj(bm_bright, "Cover_HydraulicSteel", mats["steel_bright"]))
    objs.append(bm_to_obj(bm_rubber, "Cover_CartTires", mats["rubber"]))
    objs.append(bm_to_obj(bm_olive, "Cover_MissilesOlive", mats["missile_olive"]))
    objs.append(bm_to_obj(bm_crate, "Cover_CargoCrates", mats["crate_slate"]))
    objs.append(bm_to_obj(bm_cyan, "Cover_CyanLocks", mats["glow_cyan"]))
    return objs


# ---------------------------------------------------------------------------
# Strict Tactical Grid & Concept-Art Contract QA Assertions
# ---------------------------------------------------------------------------

def verify_tactical_grid(objs):
    z_gnd = elev_z(0)
    z_plat = elev_z(1)

    south_edge_max_z = -99.0
    catapult_max_z = -99.0
    turbine_min_abs_x = 99.0
    tower_min_abs_x = 99.0
    rail_min_r = 99.0
    quinjet_max_off = 0.0
    pod_max_off = 0.0
    hind_max_z = -99.0
    hind_min_r = 99.0

    for o in objs:
        if o is None or o.type != 'MESH':
            continue
        mw = o.matrix_world
        for v in o.data.vertices:
            wp = mw @ v.co
            if wp.y < -H * 0.5 - 0.02 and abs(wp.x) <= W * 0.5 + 0.45:
                south_edge_max_z = max(south_edge_max_z, wp.z)
            if o.name.startswith("Catapult_"):
                catapult_max_z = max(catapult_max_z, wp.z)
            if o.name.startswith("Turbines_"):
                turbine_min_abs_x = min(turbine_min_abs_x, abs(wp.x))
            if o.name == "Bridges_TowerArmor" or (o.name.startswith("Bridges_") and abs(wp.x) > 6.02):
                tower_min_abs_x = min(tower_min_abs_x, abs(wp.x))
            if o.name == "Bridges_CyanGlassRails" and wp.z > z_plat + 0.005:
                best_r = min(
                    math.hypot(wp.x - tile_xy(gx, gy, W, H)[0], wp.y - tile_xy(gx, gy, W, H)[1])
                    for gx, gy in ELEV_TILES
                )
                rail_min_r = min(rail_min_r, best_r)
            if o.name.startswith("Quinjets_"):
                best_off = min(
                    max(abs(wp.x - tile_xy(gx, gy, W, H)[0]), abs(wp.y - tile_xy(gx, gy, W, H)[1]))
                    for gx, gy in QUINJET_TILES
                )
                quinjet_max_off = max(quinjet_max_off, best_off)
            if o.name.startswith("Pods_"):
                best_off = min(
                    max(abs(wp.x - tile_xy(gx, gy, W, H)[0]), abs(wp.y - tile_xy(gx, gy, W, H)[1]))
                    for gx, gy in (CIWS_TILE, RADAR_TILE)
                )
                pod_max_off = max(pod_max_off, best_off)
            if o.name.startswith("Cover_"):
                hind_max_z = max(hind_max_z, wp.z)
                best_r = min(
                    math.hypot(wp.x - tile_xy(gx, gy, W, H)[0], wp.y - tile_xy(gx, gy, W, H)[1])
                    for gx, gy in HINDERING_TILES
                )
                hind_min_r = min(hind_min_r, best_r)

    print(f"[QA CHECK] South Open Edge max Z = {south_edge_max_z:.3f} (contract <= 0.045)")
    print(f"[QA CHECK] Catapult Tracks & Lights max Z = {catapult_max_z:.4f} (contract <= 0.008)")
    print(f"[QA CHECK] Lift Turbines min |bx| = {turbine_min_abs_x:.3f} (contract > 6.040)")
    print(f"[QA CHECK] Cutaway Control Towers min |bx| = {tower_min_abs_x:.3f} (contract > 6.060)")
    print(f"[QA CHECK] Elevated Glass Railings min tile-center r = {rail_min_r:.3f} (contract >= 0.440)")
    print(f"[QA CHECK] Parked Quinjets max tile half-extent = {quinjet_max_off:.3f} (contract <= 0.480)")
    print(f"[QA CHECK] CIWS & Radar Pods max tile half-extent = {pod_max_off:.3f} (contract <= 0.480)")
    print(f"[QA CHECK] Hindering Cover max H = {hind_max_z - z_gnd:.3f} (<= 0.340), min center r = {hind_min_r:.3f} (>= 0.280)")

    assert south_edge_max_z <= 0.045, f"South edge blocked! max Z = {south_edge_max_z:.3f}"
    assert catapult_max_z <= 0.008, f"Catapult rails too tall! max Z = {catapult_max_z:.4f}"
    assert turbine_min_abs_x > 6.040, f"Lift turbines intrude into playable deck! min |bx| = {turbine_min_abs_x:.3f}"
    assert tower_min_abs_x > 6.060, f"Control tower intrudes into playable deck! min |bx| = {tower_min_abs_x:.3f}"
    assert rail_min_r >= 0.440, f"Glass railings encroach on elevated tile center! min_r = {rail_min_r:.3f}"
    assert quinjet_max_off <= 0.480, f"Quinjet spills outside blocking tile! max_off = {quinjet_max_off:.3f}"
    assert pod_max_off <= 0.480, f"Turret/Radar pod spills outside blocking tile! max_off = {pod_max_off:.3f}"
    assert (hind_max_z - z_gnd) <= 0.340, f"Hindering cover too tall! H = {hind_max_z - z_gnd:.3f}"
    assert hind_min_r >= 0.280, f"Hindering cover encroaches on tile center! min_r = {hind_min_r:.3f}"


# ---------------------------------------------------------------------------
# Main Build + Dual Export + Draco Optimization + 4-Panel Studio Audit Render
# ---------------------------------------------------------------------------

def build_helicarrier_diorama():
    clear_scene()
    mats = build_materials()

    objs = []
    objs.extend(build_board_and_catapults(mats))
    objs.extend(build_naval_hull_frame(mats))
    objs.extend(build_lift_turbine_nacelles(mats))
    objs.extend(build_command_bridges_and_towers(mats))
    objs.extend(build_quinjets(mats))
    objs.extend(build_turret_and_radar_pods(mats))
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
    audit_png = r"D:\heroclix\qa-artifacts\diorama_audit\helicarrier_audit.png"

    export_diorama_dual(
        "diorama_helicarrier",
        objs,
        models_dir,
        mobile_dir,
        mobile_keep_exact_prefixes=(
            "Floor_",
            "Catapult_",
            "Frame_",
            "Turbines_",
            "Bridges_",
            "Bridge_Stair",
            "Quinjets_",
            "Pods_",
            "Cover_",
        ),
        mobile_max_verts=26000,
    )

    glb_path = os.path.join(models_dir, "diorama_helicarrier.glb")
    p0, p1, b0, b1 = optimize_one(glb_path)
    print(
        f"[OPT] diorama_helicarrier.glb prims: {p0} -> {p1} | "
        f"size: {b0 / 1024:.1f}KB -> {b1 / 1024:.1f}KB"
    )

    sample_markers = [
        (5, 7, 0, "#3b82f6"),   # Hero spawn South deck
        (6, 0, 0, "#ef4444"),   # Villain spawn North deck
        (1, 3, 1, "#38bdf8"),   # West Elevated Command Bridge
        (10, 4, 1, "#f59e0b"),  # East Elevated Command Bridge
        (4, 5, 0, "#22c55e"),   # Hindering cover tile center clearance proof!
    ]
    render_diorama_audit_sheet(glb_path, audit_png, W, H, sample_markers=sample_markers)


if __name__ == "__main__":
    build_helicarrier_diorama()
