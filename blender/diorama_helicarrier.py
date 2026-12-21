"""
HERO-TABLETOP — Full-3D Sculpted Tabletop Diorama Board:
HELICARRIER DECK (12x8) — Concept-Accurate PBR + Baked AO Edition (Pass 2 Refined)

Museum-grade S.H.I.E.L.D. Helicarrier Airborne Flight Deck diorama built strictly
to the diorama_core.py 12x8 tactical square grid contract (TILE_SIZE=1.0, ELEV_H=0.45)
and sculpted closely to the approved concept art:
  - Packed PBR weathered naval-steel flight deck (`helicarrier_board_albedo/normal/
    rough/emissive`) with white runway stripes, yellow-black N/S hazard borders,
    sharpened glowing electric-cyan central S.H.I.E.L.D. Shield-and-Eagle emblem
    (`emission_strength=0.95`), warm-amber deck beacons, and elevated grating.
  - Heavy Weathered Armored Naval Carrier Hull & Exposed Mechanical Side Piping:
    skinned in `shared_gunmetal_armor` + `shared_titanium_dark` PBR with baked
    crevice/ground AO (`apply_box_uv_and_ao`), deep recessed conduit trenches on ALL
    4 hull flanks packed with multi-layered horizontal steel pipes, valve drums,
    pipe clamps, vertical bulkhead ribs & corner bolsters.
  - 4 MASSIVE Vividly Glowing Electric-Blue Lift-Turbine Nacelles (`|bx| = 7.36`,
    `by = ±2.38`, outer `R = 0.92`, inner `R = 0.68`) anchored with heavy twin
    bolted steel mounting struts. ACES-safe pure saturated electric sapphire/cyan
    glow (`emission_strength = 1.48..1.72`) blazing behind 16 crisp dark-titanium
    pitched intake fan blades & sleek nose spinner cone, plus underside downwash glow.
  - Twin Open-Truss Elevated Command Bridges (`(0,3),(0,4),(1,3)` & `(10,4),(11,3),
    (11,4)` at `elev_z(1)=0.442`) supported on authentic open dark-steel H-beam
    columns & diagonal X cross-braces, framed with crisp translucent electric-cyan
    perimeter glass railings (`alpha=0.46`, `#22d3ee`, `emission=0.82` + `1.35` LED
    trim + prominent dark-steel vertical mullions), linked by authentic open-tread
    steel staircases descending onto `(1,4)` & `(10,3)`, and backed by armored
    control tower pedestals (`|bx| >= 6.08`) topped with curved lattice parabolic
    radar dishes & twin comms antenna masts!
  - Hero Blocking Landmarks (all strictly within <= 0.48m tile half-extent):
      * (5,3) & (6,4): 2 Large Sleek Diagonally-Posed S.H.I.E.L.D. Stealth Quinjets
        (swept delta wings, chined satin slate-blue AO-baked fuselage, smoked dark
        glass canopy, twin canted V-tail fins, electric-cyan rear thruster nozzles
        & wingtip accent panels).
      * (3,2): Heavy Beveled Octagonal Armored Pedestal (`shared_gunmetal_armor` + AO)
        mounting a chunky 6-barrel Gatling CIWS Phalanx cannon turret with ammo drums
        & targeting optic.
      * (8,5): Matching Armored Octagonal Pedestal mounting a large skyward-tilted
        curved parabolic lattice radar dish.
  - Deck Markings, Catapult Rails & Hindering Cover (8 tiles, `z <= 0.34m`, center
    radius `>= 0.285m` clear): flush twin catapult launch track rails (`z <= 0.006m`),
    8 warm-amber runway marker domes (`#f59e0b`, `emission=1.60`), angled hydraulic
    jet blast deflectors with yellow-black hazard trim, bright industrial-yellow
    S.H.I.E.L.D. ordnance tug tractors & missile/crate trailers, and bolted military
    steel cargo crates (`bake_miniature_ao_vcol`).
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
# Clean Hard-Surface BMesh Primitives (100% Closed Manifolds, Zero Z-Fighting)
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


def bm_append_ring_tube(bm, center, r_in, r_out, z_bot, z_top, segs=20, bevel_top=0.0, bevel_bot=0.0):
    """Append a closed circular hollow cylindrical ring (shroud/cowling) with optional lip bevels."""
    tmp = bmesh.new()
    cx, cy, cz = center
    rings = []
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
    """Append a crisp beveled octagonal naval pedestal frustum (flat faces at cardinal/45-deg normals)."""
    pb, pt = [], []
    for i in range(8):
        ang = (i + 0.5) * math.pi / 4.0
        ca, sa = math.cos(ang), math.sin(ang)
        pb.append((cx + r_bot * ca, cy + r_bot * sa))
        pt.append((cx + r_top * ca, cy + r_top * sa))
    bm_append_tapered_prism(bm, pb, pt, z_bot, z_top)


def bm_append_tube_path(bm, pts, radius, segs=5):
    """Sweep a closed tubular strut/handrail/lattice bar cleanly along exact 3D points."""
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


def bm_append_curved_dish(bm, width, height, depth, thickness, segs_x=5, segs_y=3, rot_mat3=None, offset=(0.0, 0.0, 0.0)):
    """Closed, solid curved parabolic naval radar dish facing +Y (concave toward +Y)."""
    tmp = bmesh.new()
    front = []
    back = []
    for iy in range(segs_y + 1):
        v = (iy / segs_y) * 2.0 - 1.0
        row_f = []
        row_b = []
        for ix in range(segs_x + 1):
            u = (ix / segs_x) * 2.0 - 1.0
            x_scale = 1.0 - 0.14 * (v * v)
            z_scale = 1.0 - 0.10 * (u * u)
            lx = u * (width * 0.5) * x_scale
            lz = v * (height * 0.5) * z_scale
            ly = depth * (u * u * 0.72 + v * v * 0.28) - depth * 0.45
            row_f.append(tmp.verts.new(Vector((lx, ly, lz))))
            row_b.append(tmp.verts.new(Vector((lx, ly - thickness, lz))))
        front.append(row_f)
        back.append(row_b)

    for iy in range(segs_y):
        for ix in range(segs_x):
            tmp.faces.new((front[iy][ix], front[iy][ix + 1], front[iy + 1][ix + 1], front[iy + 1][ix]))
            tmp.faces.new((back[iy][ix], back[iy + 1][ix], back[iy + 1][ix + 1], back[iy][ix + 1]))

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


def bm_append_lattice_dish_ribs(bm, width, height, depth, rot_mat3=None, offset=(0.0, 0.0, 0.0)):
    """Crisp low-poly 4-sided curved steel lattice ribs & outer stiffening rim proud of dish face."""
    rm = rot_mat3 if rot_mat3 is not None else Matrix.Identity(3)
    off = Vector(offset)

    def dish_pt(u, v, y_bias=0.015):
        x_scale = 1.0 - 0.14 * (v * v)
        z_scale = 1.0 - 0.10 * (u * u)
        lx = u * (width * 0.5) * x_scale
        lz = v * (height * 0.5) * z_scale
        ly = depth * (u * u * 0.72 + v * v * 0.28) - depth * 0.45 + y_bias
        return off + (rm @ Vector((lx, ly, lz)))

    for v in (-0.98, 0.0, 0.98):
        r_bar = 0.015 if abs(v) > 0.9 else 0.010
        pts = [dish_pt(-1.0 + 2.0 * k / 4.0, v, 0.015) for k in range(5)]
        bm_append_tube_path(bm, pts, radius=r_bar, segs=4)
    for u in (-0.98, -0.48, 0.0, 0.48, 0.98):
        r_bar = 0.015 if abs(u) > 0.9 else 0.010
        pts = [dish_pt(u, -1.0 + 2.0 * k / 3.0, 0.015) for k in range(4)]
        bm_append_tube_path(bm, pts, radius=r_bar, segs=4)


def bm_to_pbr_obj(bm, name, mat, uv_scale=2.0, ground_z=0.0, ao_range=0.34, ao_dark=0.22, underside_dark=0.18, top_lift=0.16, tint_srgb=(1.0, 1.0, 1.0), smooth=False):
    """Finalize a BMesh into a shared-PBR textured object with crisp miniature crevice & ground AO!"""
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    link_obj(obj)
    obj.data.materials.append(mat)
    if smooth:
        set_smooth(obj)
    apply_box_uv_and_ao(
        obj, scale=uv_scale, ground_z=ground_z,
        ao_range=ao_range, ao_dark=ao_dark,
        underside_dark=underside_dark, top_lift=top_lift,
        tint_srgb=tint_srgb,
    )
    return obj


def bm_to_vcol_obj(bm, name, mat, base_hex, ground_z=0.0, ao_range=0.28, ao_dark=0.24, top_lift=0.14, underside_dark=0.18, smooth=False):
    """Finalize a BMesh into a hand-painted miniature AO-baked vertex-colored object."""
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    link_obj(obj)
    obj.data.materials.append(mat)
    if smooth:
        set_smooth(obj)
    bake_miniature_ao_vcol(
        obj, base_hex=base_hex, ground_z=ground_z,
        ao_range=ao_range, ao_dark=ao_dark,
        top_lift=top_lift, underside_dark=underside_dark,
    )
    return obj


def bm_to_plain_obj(bm, name, mat, smooth=False):
    """Finalize a BMesh for emissive/glass/canopy materials without unused UV/Col overhead."""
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


# ---------------------------------------------------------------------------
# Studio-Grade PBR + AO + ACES-Disciplined Emissive Materials
# ---------------------------------------------------------------------------

def build_materials():
    mats = {}

    # 1. Refreshed Packed PBR Flight Deck Board Surface (weathered steel, crisp glowing SHIELD Shield-and-Eagle emblem)
    mats["board"] = make_textured_pbr_mat(
        "Heli_BoardPBR",
        albedo_path=os.path.join(TEX_DIR, "helicarrier_board_albedo.jpg"),
        normal_path=os.path.join(TEX_DIR, "helicarrier_board_normal.png"),
        rough_path=os.path.join(TEX_DIR, "helicarrier_board_rough.jpg"),
        emissive_path=os.path.join(TEX_DIR, "helicarrier_board_emissive.jpg"),
        metallic=0.24,
        roughness=0.56,
        normal_strength=1.0,
        emission_strength=0.95,
        mobile_mat_type=5,
        mobile_hex="#465260",
        use_vcol_ao=False,
    )

    # 2. Heavy Weathered Gunmetal Naval Carrier Armor PBR + Baked AO (hull, bolsters, towers, pedestals, shrouds, JBDs)
    mats["gunmetal_armor"] = load_shared_pbr_mat(
        "Heli_GunmetalArmor",
        "shared_gunmetal_armor",
        tex_dir=TEX_DIR,
        metallic=0.52,
        roughness=0.46,
        normal_strength=1.1,
        mobile_mat_type=1,
        mobile_hex="#475261",
        use_vcol_ao=True,
    )

    # 3. Weathered Brushed Naval Titanium Structural PBR + Baked AO (bridge trusses, rotor blades, inner armor panels)
    mats["titanium_dark"] = load_shared_pbr_mat(
        "Heli_TitaniumDark",
        "shared_titanium_dark",
        tex_dir=TEX_DIR,
        metallic=0.50,
        roughness=0.40,
        normal_strength=1.0,
        mobile_mat_type=1,
        mobile_hex="#3c4756",
        use_vcol_ao=True,
    )

    # 4. Shared Hand-Painted Miniature AO Satin Metallic Bucket (Quinjet stealth slate-blue, pipes, rails, barrels, dishes)
    # Satin metallic=0.46 so stealth jets & naval gun barrels stay crisp and readable (NEVER blackened by dark reflections!)
    mats["vcol_metal"] = make_vcol_mat(
        "Heli_VColMetal", roughness=0.38, metallic=0.46, mobile_mat_type=1,
    )

    # 5. Shared Hand-Painted Miniature AO Matte Bucket (yellow ordnance tugs, hazard trim, crates, olive missiles, tires)
    mats["vcol_matte"] = make_vcol_mat(
        "Heli_VColMatte", roughness=0.58, metallic=0.06, mobile_mat_type=0,
    )

    # 6. Sleek Smoked Dark Glass Quinjet Cockpit Canopy
    mats["canopy_glass"] = make_diorama_mat(
        "Heli_CanopyGlass", "#0c1c32", roughness=0.12, metallic=0.26, mobile_mat_type=1,
    )

    # 7. Translucent Glowing Electric-Cyan Bridge Safety Glass Railings (genuinely see-through + electric cyan glow!)
    mats["cyan_glass"] = make_diorama_mat(
        "Heli_CyanGlass", "#22d3ee", roughness=0.14, metallic=0.04,
        emission_hex="#22d3ee", emission_strength=0.78, alpha=0.46, mobile_mat_type=4,
    )
    mats["cyan_glass"].use_backface_culling = False

    # 8. ACES-SAFE Pure Saturated Emissives (STRICTLY 1.15 .. 1.75 — ZERO white washout under ACESFilmic!)
    mats["glow_blue_deep"] = make_diorama_mat(
        "Heli_GlowBlueDeep", "#0284c7", roughness=0.20,
        emission_hex="#0284c7", emission_strength=1.65, mobile_mat_type=3,
    )
    mats["glow_blue_elec"] = make_diorama_mat(
        "Heli_GlowBlueElec", "#0ea5e9", roughness=0.18,
        emission_hex="#0ea5e9", emission_strength=1.74, mobile_mat_type=3,
    )
    mats["glow_cyan"] = make_diorama_mat(
        "Heli_GlowCyan", "#38bdf8", roughness=0.18,
        emission_hex="#22d3ee", emission_strength=1.45, mobile_mat_type=3,
    )
    mats["glow_amber"] = make_diorama_mat(
        "Heli_GlowAmber", "#f59e0b", roughness=0.20,
        emission_hex="#f59e0b", emission_strength=1.62, mobile_mat_type=3,
    )
    mats["glow_red"] = make_diorama_mat(
        "Heli_GlowRed", "#ef4444", roughness=0.20,
        emission_hex="#ef4444", emission_strength=1.55, mobile_mat_type=3,
    )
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
                delta = rng.uniform(-0.012, 0.015)
                top_srgb = hex_vary("#5c6876", delta=delta)
                side_srgb = (0.96, 0.98, 1.0)
                zt = elev_z(1)          # 0.442
                zb = zt - 0.072         # 0.370 -> sleek 7.2cm industrial grated steel catwalk slab!
            else:
                checker = 0.010 if ((gx + gy) % 2 == 0) else -0.010
                delta = checker + rng.uniform(-0.012, 0.012)
                top_srgb = hex_vary("#45505e", delta=delta)
                side_srgb = (0.90, 0.92, 0.96)
                zt = elev_z(0)          # -0.008
                zb = -0.056

            tile_specs[(gx, gy)] = {
                "z_top": zt,
                "z_bot": zb,
                "top_srgb": top_srgb,
                "side_srgb": side_srgb,
                "bevel_xy": 0.020 if not is_elev else 0.016,
                "bevel_z": 0.013 if not is_elev else 0.011,
                "shrink": 0.006,
            }

    objs = []
    floor_obj = build_carved_board_surface(
        "Floor_HeliDeckGrid",
        W,
        H,
        tile_specs,
        mat=mats["board"],
        wall_mat=mats["gunmetal_armor"],
        wall_uv_scale=1.5,
    )
    objs.append(floor_obj)

    # Sealed dark mortar sub-slab safely below the seam grooves (top at -0.024 -> 16mm below deck top!)
    bm_m = bmesh.new()
    bm_append_box(bm_m, (0.0, 0.0, -0.056), (W + 0.04, H + 0.04, 0.064))
    objs.append(bm_to_vcol_obj(bm_m, "Floor_MortarBack", mats["vcol_matte"], "#14181f", ground_z=-0.08))

    # Ground-level dark armored deck plating underneath the 6 open-truss elevated catwalk tiles!
    bm_under = bmesh.new()
    for gx, gy in ELEV_TILES:
        bx, by = tile_xy(gx, gy, W, H)
        bm_append_box(bm_under, (bx, by, -0.026), (0.992, 0.992, 0.036))
    objs.append(bm_to_pbr_obj(bm_under, "Floor_UnderCatwalkDeck", mats["gunmetal_armor"], uv_scale=1.6, ground_z=-0.02, tint_srgb=(0.82, 0.85, 0.90)))

    # --- 2 Flush Ultra-Low-Profile 3D Catapult Launch Track Channels (strictly z <= 0.006m!) ---
    bm_cat_bed = bmesh.new()
    bm_cat_rail = bmesh.new()
    bm_cat_dark = bmesh.new()

    cat_tracks = [
        (-3.16,  0.55,  3.56,  2.85),  # NW launch catapult
        ( 3.16, -3.56, -0.55, -2.85),  # SE launch catapult
    ]
    for cx, y0, y1, shuttle_y in cat_tracks:
        yc = (y0 + y1) * 0.5
        length = y1 - y0
        bm_append_box(bm_cat_bed, (cx, yc, -0.006), (0.30, length, 0.008))
        for rx_off in (-0.100, 0.100):
            bm_append_box(bm_cat_rail, (cx + rx_off, yc, -0.0005), (0.044, length + 0.02, 0.011))
        bm_append_box(bm_cat_dark, (cx, yc, -0.001), (0.036, length - 0.04, 0.006))
        n_ties = 8
        for i in range(n_ties):
            ty = y0 + 0.14 + i * ((length - 0.28) / (n_ties - 1))
            bm_append_box(bm_cat_rail, (cx, ty, -0.001), (0.32, 0.032, 0.008))
        bm_append_box(bm_cat_rail, (cx, shuttle_y, 0.0005), (0.145, 0.17, 0.011))

    objs.append(bm_to_vcol_obj(bm_cat_bed, "Catapult_ChannelBeds", mats["vcol_metal"], "#323c4a", ground_z=-0.01))
    objs.append(bm_to_vcol_obj(bm_cat_rail, "Catapult_SteelRails", mats["vcol_metal"], "#8a99ad", ground_z=-0.01))
    objs.append(bm_to_vcol_obj(bm_cat_dark, "Catapult_SlotTrim", mats["vcol_matte"], "#171c24", ground_z=-0.01))

    # --- 8 Flush Glowing Warm-Amber Runway Marker Domes (z <= 0.006m!) ---
    bm_bez = bmesh.new()
    bm_amb = bmesh.new()
    for bx in (-3.5, 3.5):
        for by in (-3.0, -1.0, 1.0, 3.0):
            bm_append_cyl(bm_bez, (bx, by, -0.005), 0.084, 0.070, 0.010, segs=8)
            bm_append_cyl(bm_amb, (bx, by,  0.000), 0.056, 0.038, 0.012, segs=8)
    objs.append(bm_to_vcol_obj(bm_bez, "Catapult_LightBezels", mats["vcol_metal"], "#303a48", ground_z=-0.01))
    objs.append(bm_to_plain_obj(bm_amb, "Catapult_RunwayLights", mats["glow_amber"]))
    return objs


# ---------------------------------------------------------------------------
# 2. Heavy Weathered Armored Naval Carrier Hull & Exposed Mechanical Side Piping
# ---------------------------------------------------------------------------

def build_naval_hull_frame(mats):
    """
    Concept-accurate weathered naval carrier armored hull skirt (`SLAB_BOT_Z = -0.380 .. +0.028`):
      - Skinned in `shared_gunmetal_armor` + `shared_titanium_dark` PBR with baked AO!
      - Deeply recessed dark mechanical conduit trenches on ALL 4 exterior hull sides
        packed with multi-layered horizontal steel pipes, valve drums, pipe clamps,
        bolted maintenance bulkheads & heavy vertical armor buttresses!
      - Crisp bevel discipline on hero bolsters & coaming while keeping tiny clamps
        clean so Mobile JSON stays comfortably < 32,000 verts Uint16-safe!
    """
    objs = []
    hw = W * 0.5   # 6.0
    hh = H * 0.5   # 4.0
    rim_w = 0.36
    ox = hw + rim_w  # 6.36
    oy = hh + rim_w  # 4.36

    bm_armor = bmesh.new()
    bm_dark = bmesh.new()
    bm_pipe_steel = bmesh.new()
    bm_pipe_bronze = bmesh.new()
    bm_pipe_dark = bmesh.new()
    bm_haz_y = bmesh.new()
    bm_amb = bmesh.new()

    # 1. Lower beveled carrier keel base plinth (z = -0.380 .. -0.312)
    bm_append_box(bm_dark, (0.0, 0.0, -0.346), (2.0 * ox + 0.08, 2.0 * oy + 0.08, 0.068))

    # 2. Deeply recessed dark mechanical hull core (inset 0.14m for deep conduit bay shadow relief!)
    bm_append_box(bm_dark, (0.0, 0.0, -0.185), (2.0 * ox - 0.24, 2.0 * oy - 0.24, 0.265))

    # 3. Upper continuous beveled armored deck coaming frame (strictly outside 12x8 grid! z = -0.058 .. +0.026)
    bm_append_box(bm_armor, (0.0,  hh + rim_w * 0.508, -0.016), (2.0 * ox + 0.04, rim_w * 0.96, 0.084), bevel=0.012)
    bm_append_box(bm_armor, (0.0, -(hh + rim_w * 0.508), -0.016), (2.0 * ox + 0.04, rim_w * 0.96, 0.084), bevel=0.012)
    bm_append_box(bm_armor, (-(hw + rim_w * 0.508), 0.0, -0.016), (rim_w * 0.96, H + 0.04, 0.084), bevel=0.012)
    bm_append_box(bm_armor, ( (hw + rim_w * 0.508), 0.0, -0.016), (rim_w * 0.96, H + 0.04, 0.084), bevel=0.012)

    # Lower armored hull apron lip along perimeter (z = -0.316 .. -0.258)
    bm_append_box(bm_armor, (0.0,  oy - 0.045, -0.287), (2.0 * ox + 0.02, 0.13, 0.058))
    bm_append_box(bm_armor, (0.0, -(oy - 0.045), -0.287), (2.0 * ox + 0.02, 0.13, 0.058))
    bm_append_box(bm_armor, (-(ox - 0.045), 0.0, -0.287), (0.13, 2.0 * oy - 0.12, 0.058))
    bm_append_box(bm_armor, ( (ox - 0.045), 0.0, -0.287), (0.13, 2.0 * oy - 0.12, 0.058))

    # 4. Heavy beveled armored corner bolsters at NW, NE, SW, SE (z = -0.360 .. +0.028)
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            bm_append_box(
                bm_armor,
                (sx * (ox - 0.16), sy * (oy - 0.16), -0.166),
                (0.50, 0.50, 0.388),
                bevel=0.016,
            )
            bm_append_box(
                bm_dark,
                (sx * (ox - 0.10), sy * (oy - 0.10), -0.175),
                (0.32, 0.32, 0.24),
            )
            bm_append_box(
                bm_pipe_steel,
                (sx * (ox - 0.14), sy * (oy - 0.14), 0.028),
                (0.20, 0.20, 0.012),
            )

    # 5. North & South Exterior Hull Bulkhead Buttresses + Deeply Packed Mechanical Pipe Bays!
    ns_rib_xs = (-4.60, -2.30, 0.0, 2.30, 4.60)
    bay_spans_ns = [
        (-5.88, -4.82), (-4.38, -2.52), (-2.08, -0.22),
        ( 0.22,  2.08), ( 2.52,  4.38), ( 4.82,  5.88),
    ]
    for sy in (-1.0, 1.0):
        y_rib = sy * (oy - 0.015)
        y_bay = sy * (oy - 0.088)
        for rx in ns_rib_xs:
            bm_append_box(bm_armor, (rx, y_rib, -0.166), (0.38, 0.18, 0.366), bevel=0.010)
            bm_append_box(bm_dark,  (rx, y_rib + sy * 0.072, -0.168), (0.18, 0.056, 0.22))
            bm_append_box(bm_dark,  (rx, sy * (hh + 0.20), 0.026), (0.18, 0.24, 0.012))

        for b_idx, (bx0, bx1) in enumerate(bay_spans_ns):
            bcx = (bx0 + bx1) * 0.5
            blen = bx1 - bx0
            if blen < 1.30:
                bm_append_box(bm_armor, (bcx, y_bay + sy * 0.025, -0.166), (blen - 0.06, 0.08, 0.21))
                bm_append_box(bm_dark,  (bcx, y_bay + sy * 0.058, -0.166), (blen * 0.64, 0.036, 0.13))
                bm_append_cyl(bm_pipe_steel,  (bcx, y_bay + sy * 0.072, -0.132), 0.016, 0.016, blen * 0.72, rot_deg(roll=90.0), segs=6)
                bm_append_cyl(bm_pipe_bronze, (bcx, y_bay + sy * 0.072, -0.200), 0.016, 0.016, blen * 0.72, rot_deg(roll=90.0), segs=6)
            else:
                # 4 tiered horizontal naval carrier coolant/hydraulic pipes inside recessed trench!
                pipe_specs = [
                    (-0.095, 0.022, 0.020, bm_pipe_bronze),
                    (-0.145, 0.030, 0.045, bm_pipe_steel),
                    (-0.195, 0.024, 0.022, bm_pipe_dark),
                    (-0.236, 0.018, 0.044, bm_pipe_bronze),
                ]
                for pz, pr, py_out, dst in pipe_specs:
                    bm_append_cyl(
                        dst, (bcx, y_bay + sy * py_out, pz),
                        pr, pr, blen + 0.06, rot_deg(roll=90.0), segs=6,
                    )
                j_side = -1.0 if (b_idx % 2 == 0) else 1.0
                jx = bcx + j_side * (blen * 0.24)
                bm_append_box(bm_armor, (jx, y_bay + sy * 0.028, -0.166), (0.28, 0.105, 0.185))
                bm_append_cyl(bm_pipe_steel, (bcx - j_side * blen * 0.24, y_bay + sy * 0.038, -0.166), 0.044, 0.044, 0.14, segs=8)
                for frac in (-0.36, -0.04, 0.36):
                    vx = bcx + frac * blen
                    bm_append_box(bm_dark, (vx, y_bay + sy * 0.032, -0.166), (0.068, 0.095, 0.20))

        # Flush amber edge marker lights on N/S hull coaming lip (strictly outside |by| = 4.18!)
        for lx in (-4.8, -1.6, 1.6, 4.8):
            bm_append_box(bm_dark, (lx, sy * (hh + 0.19), 0.025), (0.14, 0.09, 0.014))
            bm_append_box(bm_amb,  (lx, sy * (hh + 0.19), 0.030), (0.088, 0.044, 0.012))

    # 6. East & West Armored Bulkhead Ribs + Exposed Side Piping + Cantilevered Tower Sponsons!
    for sx in (-1.0, 1.0):
        x_rib = sx * (ox - 0.015)
        x_bay = sx * (ox - 0.088)
        for ry in (-3.15, -1.18, 1.18, 3.15):
            bm_append_box(bm_armor, (x_rib, ry, -0.166), (0.18, 0.34, 0.366), bevel=0.010)
            bm_append_box(bm_dark,  (x_rib + sx * 0.072, ry, -0.168), (0.054, 0.16, 0.22))

        for by_c in (-2.18, 2.18):
            for pz, pr, px_out, dst in (
                (-0.105, 0.022, 0.025, bm_pipe_bronze),
                (-0.165, 0.030, 0.045, bm_pipe_steel),
                (-0.225, 0.022, 0.025, bm_pipe_dark),
            ):
                bm_append_cyl(
                    dst, (x_bay + sx * px_out, by_c, pz),
                    pr, pr, 1.72, rot_deg(pitch=90.0), segs=6,
                )
            for vy_off in (-0.42, 0.42):
                bm_append_box(bm_dark, (x_bay + sx * 0.032, by_c + vy_off, -0.166), (0.095, 0.068, 0.20))

        # Cantilevered armored hull sponson supporting outer Control Tower strictly at |bx| = 6.08..6.66!
        spon_x = sx * 6.37
        bm_append_box(bm_armor, (spon_x, 0.0, -0.166), (0.58, 1.50, 0.372), bevel=0.014)
        bm_append_box(bm_dark,  (spon_x, 0.0,  0.026), (0.52, 1.42, 0.028))
        for sy_b in (-0.52, 0.0, 0.52):
            bm_append_box(bm_dark, (sx * 6.50, sy_b, -0.255), (0.34, 0.12, 0.18))
        for sy_h in (-0.64, 0.64):
            bm_append_box(bm_haz_y, (sx * 6.60, sy_h, -0.025), (0.12, 0.08, 0.046))

    objs.append(bm_to_pbr_obj(bm_armor, "Frame_HullArmor", mats["gunmetal_armor"], uv_scale=2.0, ground_z=SLAB_BOT_Z))
    objs.append(bm_to_pbr_obj(bm_dark,  "Frame_HullCore",  mats["titanium_dark"],  uv_scale=2.0, ground_z=SLAB_BOT_Z, tint_srgb=(0.76, 0.80, 0.86)))
    objs.append(bm_to_vcol_obj(bm_pipe_steel,  "Frame_HullPipeSteel",  mats["vcol_metal"], "#8a9ab0", ground_z=SLAB_BOT_Z))
    objs.append(bm_to_vcol_obj(bm_pipe_bronze, "Frame_HullPipeBronze", mats["vcol_metal"], "#8d7c68", ground_z=SLAB_BOT_Z))
    objs.append(bm_to_vcol_obj(bm_pipe_dark,   "Frame_HullPipeDark",   mats["vcol_metal"], "#525e6e", ground_z=SLAB_BOT_Z))
    objs.append(bm_to_vcol_obj(bm_haz_y, "Frame_HullHazTrim", mats["vcol_matte"], "#eab308", ground_z=SLAB_BOT_Z))
    objs.append(bm_to_plain_obj(bm_amb,  "Frame_HullEdgeLights", mats["glow_amber"]))
    return objs


# ---------------------------------------------------------------------------
# 3. 4 MASSIVE Vividly Glowing Electric-Blue Lift-Turbine Nacelles
# ---------------------------------------------------------------------------

def build_lift_turbine_nacelles(mats):
    """
    4 MASSIVE circular lift-turbine nacelles projecting boldly off the West & East
    hull flanks (`|bx| = 7.36`, `by = ±2.38`, outer `R = 0.92`, inner `R = 0.68`):
      - Thick beveled circular gunmetal armor shroud (`shared_gunmetal_armor` + AO)
      - Sleek brushed-steel top intake throat collar + mid-height bumper belt + 8 exterior ribs
      - Heavy twin bolted steel mounting struts with hull flanges & hydraulic collars
      - 16 crisp satin dark-titanium pitched intake fan blades (ZERO Z-fighting!)
        silhouetted dramatically over VIVID ELECTRIC-BLUE glowing stator core!
      - ACES-safe pure electric sapphire/cyan glow (`emission = 1.45..1.74`) on deep
        stator bed, concentric ring, inner shroud liner AND downward exhaust ring!
    """
    objs = []
    bm_shroud = bmesh.new()
    bm_dark = bmesh.new()
    bm_lip = bmesh.new()
    bm_blade = bmesh.new()
    bm_glow_deep = bmesh.new()
    bm_glow_elec = bmesh.new()
    bm_glow_cyan = bmesh.new()

    turbine_centers = [
        (-7.36,  2.38, -1.0),  # NW Lift Turbine
        (-7.36, -2.38, -1.0),  # SW Lift Turbine
        ( 7.36,  2.38,  1.0),  # NE Lift Turbine
        ( 7.36, -2.38,  1.0),  # SE Lift Turbine
    ]

    r_out = 0.92
    r_in = 0.68
    z_bot = -0.355
    z_top = 0.085  # Sleeker concept-accurate carrier deck-flush turbine lip height!

    for cx, cy, sx in turbine_centers:
        # 1. Thick circular weathered gunmetal armor shroud cowling
        bm_append_ring_tube(
            bm_shroud, (cx, cy, 0.0), r_in, r_out, z_bot, z_top,
            segs=20, bevel_top=0.045, bevel_bot=0.0,
        )
        # Raised mid-height dark titanium circumferential armor bumper belt
        bm_append_ring_tube(
            bm_dark, (cx, cy, 0.0), r_out - 0.015, r_out + 0.048, -0.225, -0.045,
            segs=20, bevel_top=0.0, bevel_bot=0.0,
        )
        # Brushed-steel top intake throat collar lip (cleanly proud above shroud rim)
        bm_append_ring_tube(
            bm_lip, (cx, cy, 0.0), r_in - 0.012, r_in + 0.080, z_top - 0.020, z_top + 0.028,
            segs=20, bevel_top=0.014, bevel_bot=0.0,
        )

        # 2. 8 Bolted radial external armor rib brackets around shroud exterior
        for k in range(8):
            ang = k * (math.pi / 4.0) + math.pi / 8.0
            rx = cx + (r_out + 0.022) * math.cos(ang)
            ry = cy + (r_out + 0.022) * math.sin(ang)
            rm = rot_deg(yaw=math.degrees(ang))
            bm_append_box(bm_shroud, (rx, ry, -0.135), (0.110, 0.128, 0.37), rot_mat3=rm)
            bm_append_box(bm_lip,    (rx, ry,  0.045), (0.084, 0.084, 0.036), rot_mat3=rm)

        # 3. Heavy Twin Bolted Steel Mounting Struts anchoring cleanly into hull flank (|bx| = 6.32)
        hull_anchor_x = sx * 6.32
        for sy_p in (-1.0, 1.0):
            py_hull = cy + sy_p * 0.64
            py_nac  = cy + sy_p * 0.52
            px_nac  = cx - sx * 0.72
            p0 = Vector((hull_anchor_x, py_hull, -0.135))
            p1 = Vector((px_nac, py_nac, -0.135))
            dv = p1 - p0
            plen = dv.length
            pmid = (p0 + p1) * 0.5
            pyaw = math.degrees(math.atan2(dv.y, dv.x))
            rm_p = rot_deg(yaw=pyaw)
            bm_append_box(bm_shroud, pmid, (plen + 0.16, 0.210, 0.245), rot_mat3=rm_p, bevel=0.012)
            bm_append_box(bm_dark,   pmid, (plen * 0.54, 0.246, 0.124), rot_mat3=rm_p)
            bm_append_cyl(
                bm_lip, pmid + Vector((0, 0, 0.120)), 0.038, 0.038, plen + 0.06,
                rot_deg(yaw=pyaw) @ rot_deg(roll=90.0), segs=6,
            )
            bm_append_box(bm_dark, (hull_anchor_x + sx * 0.04, py_hull, -0.135), (0.16, 0.30, 0.31))

        # 4. VIVID ELECTRIC-BLUE TURBINE GLOW (ACES-safe pure sapphire/cyan, emission 1.45..1.74!)
        # Deep sapphire glowing internal stator bed disc (z = -0.182 .. -0.144)
        bm_append_cyl(bm_glow_deep, (cx, cy, -0.163), r_in - 0.008, r_in - 0.008, 0.038, segs=20)
        # Bright electric-blue concentric stator glow ring (cleanly 24mm proud above bed!)
        bm_append_ring_tube(bm_glow_elec, (cx, cy, 0.0), 0.22, 0.58, -0.160, -0.118, segs=20)
        # Inner shroud glowing electric-blue intake liner wall (cleanly 18mm proud inside shroud r_in!)
        bm_append_ring_tube(bm_glow_elec, (cx, cy, 0.0), r_in - 0.022, r_in + 0.016, -0.165, 0.004, segs=20)
        # Upper crisp electric-cyan intake ring accent (cleanly separated above liner!)
        bm_append_ring_tube(bm_glow_cyan, (cx, cy, 0.0), r_in - 0.026, r_in + 0.004, 0.008, 0.038, segs=20)
        # Underside downward-facing glowing electric-blue downwash thruster emitter (casts tabletop underglow!)
        bm_append_ring_tube(bm_glow_deep, (cx, cy, 0.0), 0.18, r_in + 0.02, z_bot - 0.016, z_bot + 0.026, segs=20)
        bm_append_cyl(bm_glow_elec, (cx, cy, z_bot - 0.010), 0.28, 0.28, 0.034, segs=14)

        # 5. 16 Crisp Satin Dark-Titanium Pitched Intake Fan Blades (ZERO Z-fighting!)
        n_blades = 16
        for b in range(n_blades):
            ang = b * (2.0 * math.pi / n_blades)
            r_mid = 0.432
            bx_b = cx + r_mid * math.cos(ang)
            by_b = cy + r_mid * math.sin(ang)
            rm_b = rot_deg(yaw=math.degrees(ang)) @ rot_deg(pitch=34.0)
            bm_append_box(bm_blade, (bx_b, by_b, -0.028), (0.455, 0.088, 0.018), rot_mat3=rm_b)

        # 6. Sleek Brushed Dark-Titanium Nose Spinner Cone + Electric-Cyan Base & Tip Accents
        bm_append_cyl(bm_glow_cyan, (cx, cy, -0.056), 0.236, 0.226, 0.032, segs=16)
        bm_append_cyl(bm_dark,      (cx, cy, -0.022), 0.212, 0.188, 0.054, segs=16)
        bm_append_cyl(bm_blade,     (cx, cy,  0.044), 0.184, 0.042, 0.115, segs=16)
        bm_append_cyl(bm_glow_cyan, (cx, cy,  0.112), 0.040, 0.016, 0.024, segs=10)

    objs.append(bm_to_pbr_obj(bm_shroud, "Turbines_ArmorShrouds",  mats["gunmetal_armor"], uv_scale=1.6, ground_z=SLAB_BOT_Z))
    objs.append(bm_to_pbr_obj(bm_dark,   "Turbines_MountBrackets", mats["titanium_dark"],  uv_scale=1.4, ground_z=SLAB_BOT_Z, tint_srgb=(0.78, 0.84, 0.90)))
    objs.append(bm_to_vcol_obj(bm_blade, "Turbines_RotorBlades",   mats["vcol_metal"],     "#47596e",    ground_z=-0.12, top_lift=0.18))
    objs.append(bm_to_vcol_obj(bm_lip,   "Turbines_SteelLips",     mats["vcol_metal"],     "#a6b5c8",    ground_z=-0.20, top_lift=0.15))
    objs.append(bm_to_plain_obj(bm_glow_deep, "Turbines_GlowBlueDeep", mats["glow_blue_deep"]))
    objs.append(bm_to_plain_obj(bm_glow_elec, "Turbines_GlowBlueElec", mats["glow_blue_elec"]))
    objs.append(bm_to_plain_obj(bm_glow_cyan, "Turbines_GlowCyanTrim", mats["glow_cyan"]))
    return objs


# ---------------------------------------------------------------------------
# 4. Twin Open-Truss Elevated Command Bridges, Glass Railings, Open-Tread Stairs & Towers
# ---------------------------------------------------------------------------

def build_command_bridges_and_towers(mats):
    """
    Twin Elevated Open-Truss Command-Bridge Catwalks ((0,3),(0,4),(1,3) & (10,4),(11,3),(11,4)):
      - Authentic OPEN dark-steel structural H-beam truss legs & diagonal X cross-braces
        supporting thick steel-grated catwalk decks (`elev_z(1) = 0.442`).
      - Crisp translucent glowing electric-cyan perimeter glass & steel safety railings
        with prominent vertical steel mullions (`>= 0.445m` from every tile center!).
      - Authentic OPEN-TREAD industrial steel staircases descending onto `(1,4)` & `(10,3)`!
      - Tall weathered armored control tower pedestals (`|bx| >= 6.08`) topped with
        curved lattice parabolic radar dishes & twin comms antenna masts!
    """
    objs = []
    z_gnd = elev_z(0)   # -0.008
    z_plat = elev_z(1)  #  0.442

    bm_armor = bmesh.new()
    bm_dark = bmesh.new()
    bm_steel_mid = bmesh.new()
    bm_steel_bright = bmesh.new()
    bm_glass = bmesh.new()
    bm_cyan = bmesh.new()
    bm_red = bmesh.new()

    # --- A. Under-Deck Structural Girders, H-Beam Truss Legs & Diagonal Cross-Braces ---
    for gx, gy in ELEV_TILES:
        bx, by = tile_xy(gx, gy, W, H)
        bm_append_box(bm_dark, (bx, by, 0.360), (0.94, 0.94, 0.020))
        for rib_off in (-0.32, 0.0, 0.32):
            bm_append_box(bm_armor, (bx + rib_off, by, 0.334), (0.052, 0.92, 0.036))

    bridge_col_coords = [
        # West Bridge columns beneath (0,3),(0,4),(1,3)
        (-5.86,  0.86), (-4.14,  0.86), (-4.14,  0.14),
        (-5.86, -0.86), (-5.14, -0.86), (-5.14,  0.14),
        # East Bridge columns beneath (11,3),(11,4),(10,4)
        ( 5.86, -0.86), ( 4.14, -0.86), ( 4.14, -0.14),
        ( 5.86,  0.86), ( 5.14,  0.86), ( 5.14, -0.14),
    ]
    col_h = 0.356  # z = -0.008 .. +0.348
    for cx, cy in bridge_col_coords:
        bm_append_box(bm_armor, (cx, cy, z_gnd + 0.018), (0.175, 0.175, 0.036))
        bm_append_box(bm_armor, (cx - 0.045, cy, z_gnd + col_h * 0.5), (0.030, 0.122, col_h))
        bm_append_box(bm_armor, (cx + 0.045, cy, z_gnd + col_h * 0.5), (0.030, 0.122, col_h))
        bm_append_box(bm_dark,  (cx, cy, z_gnd + col_h * 0.5), (0.064, 0.036, col_h))
        bm_append_box(bm_dark,  (cx, cy, 0.328), (0.168, 0.168, 0.040))

    # Diagonal Steel X-Truss Cross-Braces strictly beneath outer catwalk spans!
    truss_spans = [
        ((-5.86,  0.86), (-4.14,  0.86)),
        ((-4.14,  0.86), (-4.14,  0.14)),
        ((-5.86, -0.86), (-5.14, -0.86)),
        (( 5.86, -0.86), ( 4.14, -0.86)),
        (( 4.14, -0.86), ( 4.14, -0.14)),
        (( 5.86,  0.86), ( 5.14,  0.86)),
    ]
    z_tr_lo = z_gnd + 0.045
    z_tr_hi = 0.310
    for (x0, y0), (x1, y1) in truss_spans:
        bm_append_tube_path(bm_steel_mid, [Vector((x0, y0, z_tr_lo)), Vector((x1, y1, z_tr_hi))], radius=0.018, segs=4)
        bm_append_tube_path(bm_steel_mid, [Vector((x0, y0, z_tr_hi)), Vector((x1, y1, z_tr_lo))], radius=0.018, segs=4)
        bm_append_tube_path(bm_armor, [Vector((x0, y0, z_tr_lo + 0.01)), Vector((x1, y1, z_tr_lo + 0.01))], radius=0.015, segs=4)

    # Thick perimeter steel I-beam fascia girders framing underside of catwalks
    fascia_bars = [
        ((-5.00,  0.980, 0.354), (1.98, 0.042, 0.048)),
        ((-4.020, 0.500, 0.354), (0.042, 0.98, 0.048)),
        ((-4.50,  0.020, 0.354), (0.98, 0.042, 0.048)),
        ((-5.50, -0.980, 0.354), (0.98, 0.042, 0.048)),
        ((-5.020,-0.500, 0.354), (0.042, 0.98, 0.048)),
        (( 5.00, -0.980, 0.354), (1.98, 0.042, 0.048)),
        (( 4.020,-0.500, 0.354), (0.042, 0.98, 0.048)),
        (( 4.50, -0.020, 0.354), (0.98, 0.042, 0.048)),
        (( 5.50,  0.980, 0.354), (0.98, 0.042, 0.048)),
        (( 5.020, 0.500, 0.354), (0.042, 0.98, 0.048)),
    ]
    for f_pos, f_sz in fascia_bars:
        bm_append_box(bm_armor, f_pos, f_sz)

    # --- B. Translucent Electric-Cyan Glass & Steel Safety Railings (strictly >= 0.453m from tile centers!) ---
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
        rail_h = 0.235  # z = 0.442 .. 0.677
        # Bottom steel toe-kick frame
        bm_append_box(bm_dark, (mx, my, z_plat + 0.018), (length, 0.036, 0.036), rot_mat3=rm)
        # Translucent glowing cyan glass panel (10mm thick, recessed inside 26mm-wide steel posts!)
        bm_append_box(bm_glass, (mx, my, z_plat + 0.126), (max(0.02, length - 0.02), 0.010, 0.172), rot_mat3=rm)
        # Brushed steel top handrail + slim glowing electric-cyan accent rail cleanly separated underneath!
        bm_append_box(bm_steel_bright, (mx, my, z_plat + rail_h), (length + 0.016, 0.034, 0.022), rot_mat3=rm)
        bm_append_box(bm_cyan, (mx, my, z_plat + rail_h - 0.022), (max(0.02, length - 0.02), 0.018, 0.009), rot_mat3=rm)
        # Prominent vertical steel mullion stanchions every ~0.30m (read clearly through & around cyan glass!)
        n_posts = max(2, int(round(length / 0.30)) + 1)
        for i in range(n_posts):
            t = i / (n_posts - 1)
            px = x0 + dx * t
            py = y0 + dy * t
            post_w = 0.038 if (i == 0 or i == n_posts - 1) else 0.024
            bm_append_box(bm_dark, (px, py, z_plat + rail_h * 0.5), (post_w, post_w, rail_h + 0.014))

    west_rails = [
        ((-5.97,  0.97), (-4.03,  0.97)),
        ((-4.03,  0.97), (-4.03,  0.03)),
        ((-4.03,  0.03), (-5.03,  0.03)),
        ((-5.97, -0.97), (-5.03, -0.97)),
        ((-5.97,  0.97), (-5.97,  0.56)),
        ((-5.97, -0.56), (-5.97, -0.97)),
        ((-5.03,  0.03), (-5.03, -0.15)),
        ((-5.03, -0.85), (-5.03, -0.97)),
    ]
    for a, b in west_rails:
        add_glass_railing_seg(a, b)

    east_rails = [
        (( 5.97, -0.97), ( 4.03, -0.97)),
        (( 4.03, -0.97), ( 4.03, -0.03)),
        (( 4.03, -0.03), ( 5.03, -0.03)),
        (( 5.97,  0.97), ( 5.03,  0.97)),
        (( 5.97, -0.97), ( 5.97, -0.56)),
        (( 5.97,  0.56), ( 5.97,  0.97)),
        (( 5.03, -0.03), ( 5.03,  0.15)),
        (( 5.03,  0.85), ( 5.03,  0.97)),
    ]
    for a, b in east_rails:
        add_glass_railing_seg(a, b)

    # --- C. Authentic OPEN-TREAD Industrial Steel Staircases + Sloped Handrails ---
    stair_configs = [
        (-4.77, -0.50, -1.0),  # West stair: (0,4) descending East onto (1,4)
        ( 4.77,  0.50,  1.0),  # East stair: (11,3) descending West onto (10,3)
    ]
    stair_w = 0.60
    stair_run = 0.44
    n_steps = 7
    for sx_c, sy_c, climb_sgn in stair_configs:
        step_d = stair_run / n_steps
        step_h = (z_plat - z_gnd) / n_steps
        x_low  = sx_c - climb_sgn * (stair_run * 0.5)
        x_high = sx_c + climb_sgn * (stair_run * 0.5)

        for rv in (-stair_w * 0.5 - 0.022, stair_w * 0.5 + 0.022):
            p_lo = Vector((x_low, sy_c + rv, z_gnd + 0.025))
            p_hi = Vector((x_high + climb_sgn * 0.02, sy_c + rv, z_plat - 0.025))
            dv = p_hi - p_lo
            slen = dv.length
            smid = (p_lo + p_hi) * 0.5
            ang_xz = math.degrees(math.atan2(dv.z, abs(dv.x)))
            rm_str = rot_deg(roll=-climb_sgn * ang_xz)
            bm_append_box(bm_armor, smid, (slen + 0.05, 0.044, 0.088), rot_mat3=rm_str)
            bm_append_box(bm_dark,  (x_low, sy_c + rv, z_gnd + 0.014), (0.09, 0.06, 0.028))

        for i in range(n_steps):
            u_center = -stair_run * 0.5 + (i + 0.5) * step_d
            zs = z_gnd + (i + 1) * step_h
            if i == n_steps - 1:
                zs = min(zs, z_plat - 0.010)
            wx = sx_c + climb_sgn * u_center
            bm_append_box(bm_steel_mid, (wx, sy_c, zs - 0.011), (step_d + 0.018, stair_w, 0.022))
            wx_front = wx - climb_sgn * (step_d * 0.44)
            bm_append_box(bm_steel_bright, (wx_front, sy_c, zs - 0.005), (0.018, stair_w - 0.012, 0.014))

        for rv in (-stair_w * 0.5 - 0.022, stair_w * 0.5 + 0.022):
            y_r = sy_c + rv
            p_b_foot = Vector((x_low, y_r, z_gnd))
            p_b_top  = Vector((x_low, y_r, z_gnd + 0.225))
            p_m_foot = Vector((sx_c,  y_r, (z_gnd + z_plat) * 0.5))
            p_m_top  = Vector((sx_c,  y_r, (z_gnd + z_plat) * 0.5 + 0.225))
            p_t_top  = Vector((x_high + climb_sgn * 0.01, y_r, z_plat + 0.235))
            p_t_foot = Vector((x_high + climb_sgn * 0.01, y_r, z_plat - 0.01))
            bm_append_tube_path(bm_dark, [p_b_foot, p_b_top], radius=0.015, segs=4)
            bm_append_tube_path(bm_dark, [p_m_foot, p_m_top], radius=0.012, segs=4)
            bm_append_tube_path(bm_dark, [p_t_foot, p_t_top], radius=0.015, segs=4)
            bm_append_tube_path(bm_steel_bright, [p_b_top, p_t_top], radius=0.015, segs=5)
            bm_append_tube_path(
                bm_cyan,
                [p_b_top - Vector((0, 0, 0.080)), p_t_top - Vector((0, 0, 0.080))],
                radius=0.010, segs=4,
            )

    # --- D. Twin Cutaway Armored Control Tower Pedestals + Curved Lattice Radar Dishes ---
    # Strictly OUTSIDE playable deck (`|bx| >= 6.08`)!
    for sx in (-1.0, 1.0):
        tx = sx * 6.36
        bot_pts = [(-0.25, -0.54), (0.25, -0.54), (0.25, 0.54), (-0.25, 0.54)]
        top_pts = [(-0.18, -0.37), (0.18, -0.37), (0.18, 0.37), (-0.18, 0.37)]
        bm_append_tapered_prism(bm_armor, bot_pts, top_pts, 0.02, 1.06, offset=(tx, 0.0, 0.0))

        for sy_r in (-0.38, 0.38):
            bm_append_box(bm_dark, (tx, sy_r, 0.50), (0.42, 0.095, 0.92))
        bm_append_box(bm_armor, (tx, 0.0, 0.14), (0.52, 1.08, 0.24), bevel=0.010)

        inward_x = tx - sx * 0.205  # |bx| = 6.155 > 6.08
        bm_append_box(bm_dark,  (inward_x, 0.0, 0.80), (0.048, 0.66, 0.145))
        bm_append_box(bm_cyan,  (inward_x - sx * 0.016, 0.0, 0.80), (0.024, 0.56, 0.070))
        bm_append_box(bm_armor, (inward_x - sx * 0.015, 0.0, 0.89), (0.098, 0.70, 0.040))
        bm_append_box(bm_dark,  (tx - sx * 0.228, 0.0, 0.57), (0.045, 0.34, 0.24))

        bm_append_box(bm_armor, (tx, 0.0, 1.095), (0.44, 0.84, 0.074), bevel=0.008)
        bm_append_cyl(bm_dark,  (tx, 0.0, 1.180), 0.155, 0.132, 0.100, segs=10)
        bm_append_cyl(bm_cyan,  (tx, 0.0, 1.150), 0.150, 0.150, 0.020, segs=10)

        # Curved Parabolic Lattice Naval Radar Dish atop Tower (`|bx| >= 6.09`!)
        dish_yaw = -90.0 if sx < 0 else 90.0
        dish_rm = rot_deg(yaw=dish_yaw) @ rot_deg(pitch=16.0)
        dish_pos = (sx * 6.41, 0.0, 1.52)
        bm_append_box(bm_armor, (sx * 6.41, 0.0, 1.30), (0.15, 0.20, 0.18))
        bm_append_curved_dish(
            bm_steel_mid, width=0.58, height=0.40, depth=0.13, thickness=0.026,
            segs_x=5, segs_y=3, rot_mat3=dish_rm, offset=dish_pos,
        )
        bm_append_lattice_dish_ribs(
            bm_dark, width=0.58, height=0.40, depth=0.13, rot_mat3=dish_rm, offset=dish_pos,
        )
        bm_append_box(bm_dark, Vector(dish_pos) + (dish_rm @ Vector((0.0, -0.095, 0.0))), (0.17, 0.08, 0.19), rot_mat3=dish_rm)
        bm_append_cyl(bm_steel_bright, Vector(dish_pos) + (dish_rm @ Vector((0.0, 0.080, 0.0))), 0.018, 0.012, 0.16, rot_mat3=dish_rm @ rot_deg(pitch=90.0), segs=6)
        bm_append_box(bm_cyan, Vector(dish_pos) + (dish_rm @ Vector((0.0, 0.162, 0.0))), (0.145, 0.026, 0.028), rot_mat3=dish_rm)

        for sy_m, mh in ((-0.32, 0.80), (0.32, 0.60)):
            mx_m = sx * 6.48
            bm_append_cyl(bm_dark, (mx_m, sy_m, 1.13 + mh * 0.5), 0.026, 0.009, mh, segs=6)
            bm_append_box(bm_steel_bright, (mx_m, sy_m, 1.13 + mh * 0.62), (0.022, 0.24, 0.018))
            bm_append_box(bm_steel_bright, (mx_m, sy_m, 1.13 + mh * 0.82), (0.018, 0.15, 0.016))
        bm_append_cyl(bm_red, (sx * 6.48, -0.32, 1.13 + 0.815), 0.022, 0.018, 0.036, segs=6)

    objs.append(bm_to_pbr_obj(bm_armor, "Bridges_TowerAndTrussArmor", mats["gunmetal_armor"], uv_scale=1.5, ground_z=z_gnd))
    objs.append(bm_to_pbr_obj(bm_dark,  "Bridges_SteelStructure",     mats["titanium_dark"],  uv_scale=1.4, ground_z=z_gnd, tint_srgb=(0.82, 0.86, 0.92)))
    objs.append(bm_to_vcol_obj(bm_steel_mid,    "Bridges_StairTreadsAndDishes", mats["vcol_metal"], "#78889c", ground_z=z_gnd, top_lift=0.16))
    objs.append(bm_to_vcol_obj(bm_steel_bright, "Bridges_HandrailsAndMasts",    mats["vcol_metal"], "#b0bfd2", ground_z=z_gnd, top_lift=0.14))
    objs.append(bm_to_plain_obj(bm_glass, "Bridges_CyanGlassRails", mats["cyan_glass"]))
    objs.append(bm_to_plain_obj(bm_cyan,  "Bridges_CyanGlowTrim",   mats["glow_cyan"]))
    objs.append(bm_to_plain_obj(bm_red,   "Bridges_BeaconRed",      mats["glow_red"]))
    return objs


# ---------------------------------------------------------------------------
# 5. Hero Blocking Landmarks (5,3) & (6,4): TWO BIG SLEEK S.H.I.E.L.D. Stealth Quinjets
# ---------------------------------------------------------------------------

def build_quinjets(mats):
    """
    2 LARGE, SLEEK S.H.I.E.L.D. Stealth Quinjets on blocking tiles (5,3) & (6,4),
    angled dramatically nose-out along the diagonal (yaw = +135 deg SW & -45 deg NE)
    maximizing the tile diagonal (~1.10m length x 1.00m wingspan) while strictly
    inside <= 0.475m half-extent!
      - Crisp satin tactical stealth slate-blue fuselage (`#4d6178` + AO) & lighter
        slate-titanium dorsal armor panels (`#73879e` + AO) — clearly readable from
        all camera angles just like the concept art!
      - Dark smoked faceted cockpit canopy with metallic bow frame
      - Swept angular delta wings with bright electric-cyan wingtip accent panels
      - Outward-canted twin V-tail stealth vertical stabilizers + rear elevators
      - Twin vectored rear exhaust nozzles with vivid electric-blue afterburners!
    """
    objs = []
    bm_body = bmesh.new()
    bm_panel = bmesh.new()
    bm_dark = bmesh.new()
    bm_bright = bmesh.new()
    bm_canopy = bmesh.new()
    bm_rubber = bmesh.new()
    bm_cyan = bmesh.new()
    bm_thruster = bmesh.new()

    z_gnd = elev_z(0)  # -0.008

    jet_configs = [
        (5, 3,  135.0),
        (6, 4,  -45.0),
    ]

    for gx, gy, yaw_deg in jet_configs:
        bx, by = tile_xy(gx, gy, W, H)
        rm = rot_deg(yaw=yaw_deg)
        base_o = Vector((bx, by, z_gnd))

        def jpos(lx, ly, lz):
            return base_o + (rm @ Vector((lx, ly, lz)))

        # --- 1. 3-Point Tricycle Landing Gear Struts & Rubber Tires ---
        gear_pts = [(0.0, 0.34, 0.036), (-0.175, -0.14, 0.042), (0.175, -0.14, 0.042)]
        for gx_l, gy_l, wr in gear_pts:
            bm_append_cyl(bm_rubber, jpos(gx_l, gy_l, wr), wr, wr, 0.030, rot_mat3=rm @ rot_deg(roll=90.0), segs=8)
            bm_append_cyl(bm_bright, jpos(gx_l, gy_l, wr), wr * 0.46, wr * 0.46, 0.036, rot_mat3=rm @ rot_deg(roll=90.0), segs=6)
            bm_append_cyl(bm_bright, jpos(gx_l, gy_l, 0.088), 0.013, 0.013, 0.105, rot_mat3=rm, segs=6)

        # --- 2. Long Sharp Angular Stealth Chined Lifting-Body Fuselage (1.06m nose-to-tail!) ---
        fus_bot = [
            ( 0.00,  0.58),
            ( 0.10,  0.30),
            ( 0.19,  0.08),
            ( 0.19, -0.32),
            ( 0.13, -0.46),
            (-0.13, -0.46),
            (-0.19, -0.32),
            (-0.19,  0.08),
            (-0.10,  0.30),
        ]
        fus_top = [
            ( 0.00,  0.53),
            ( 0.075, 0.29),
            ( 0.155, 0.08),
            ( 0.155, -0.30),
            ( 0.110, -0.44),
            (-0.110, -0.44),
            (-0.155, -0.30),
            (-0.155,  0.08),
            (-0.075, 0.29),
        ]
        bm_append_tapered_prism(bm_body, fus_bot, fus_top, 0.110, 0.212, rot_mat3=rm, offset=base_o)

        # Upper stealth armor dorsal spine fairing (brighter slate-titanium tone for crisp silhouette!)
        spine_b = [
            ( 0.00,  0.29),
            ( 0.108, 0.08),
            ( 0.135, -0.30),
            ( 0.098, -0.43),
            (-0.098, -0.43),
            (-0.135, -0.30),
            (-0.108, 0.08),
        ]
        spine_t = [
            ( 0.00,  0.21),
            ( 0.070, 0.06),
            ( 0.094, -0.29),
            ( 0.066, -0.41),
            (-0.066, -0.41),
            (-0.094, -0.29),
            (-0.070, 0.06),
        ]
        bm_append_tapered_prism(bm_panel, spine_b, spine_t, 0.205, 0.294, rot_mat3=rm, offset=base_o)

        # Twin angular stealth side engine intakes & chined shoulder nacelles
        for sx_i in (-1.0, 1.0):
            bm_append_box(bm_dark,  jpos(sx_i * 0.148,  0.10, 0.166), (0.076, 0.27, 0.072), rot_mat3=rm)
            bm_append_box(bm_panel, jpos(sx_i * 0.168, -0.10, 0.184), (0.088, 0.36, 0.070), rot_mat3=rm)

        # --- 3. Dark Smoked Faceted Stealth Glass Cockpit Canopy + Crisp Metallic Bow Frame ---
        can_b = [(0.0, 0.39), (0.080, 0.17), (0.066, -0.04), (-0.066, -0.04), (-0.080, 0.17)]
        can_t = [(0.0, 0.28), (0.048, 0.14), (0.038,  0.00), (-0.038,  0.00), (-0.048, 0.14)]
        bm_append_tapered_prism(bm_canopy, can_b, can_t, 0.204, 0.316, rot_mat3=rm, offset=base_o)
        bm_append_box(bm_bright, jpos(0.0, 0.145, 0.302), (0.114, 0.024, 0.028), rot_mat3=rm)
        bm_append_box(bm_cyan,   jpos(0.0, 0.275, 0.252), (0.064, 0.024, 0.016), rot_mat3=rm)

        # --- 4. Wide Swept Angular Delta Stealth Wings + Bright Electric-Cyan Wingtip Panels! ---
        for sx_w in (-1.0, 1.0):
            w_pts = [
                (sx_w * 0.14,   0.14),
                (sx_w * 0.495, -0.075),
                (sx_w * 0.445, -0.195),
                (sx_w * 0.14,  -0.295),
            ]
            if sx_w < 0:
                w_pts.reverse()
            bm_append_prism(bm_body, w_pts, 0.150, 0.190, rot_mat3=rm, offset=base_o, bevel=0.006)

            # Raised stealth wing upper armor plating & dark VTOL fan turbine housing
            bm_append_box(
                bm_panel, jpos(sx_w * 0.295, -0.095, 0.196), (0.190, 0.142, 0.018),
                rot_mat3=rm @ rot_deg(yaw=sx_w * -18.0),
            )
            bm_append_cyl(bm_dark, jpos(sx_w * 0.268, -0.090, 0.206), 0.056, 0.056, 0.014, rot_mat3=rm, segs=10)

            # Iconic Electric-Cyan Wingtip Accent Panel (cleanly proud by 14mm!)
            tip_pts = [
                (sx_w * 0.405, -0.032),
                (sx_w * 0.502, -0.078),
                (sx_w * 0.452, -0.200),
                (sx_w * 0.365, -0.175),
            ]
            if sx_w < 0:
                tip_pts.reverse()
            bm_append_prism(bm_cyan, tip_pts, 0.154, 0.196, rot_mat3=rm, offset=base_o)

            # Swept horizontal rear tailplane elevators
            t_pts = [
                (sx_w * 0.115, -0.300),
                (sx_w * 0.265, -0.368),
                (sx_w * 0.228, -0.422),
                (sx_w * 0.115, -0.422),
            ]
            if sx_w < 0:
                t_pts.reverse()
            bm_append_prism(bm_panel, t_pts, 0.158, 0.184, rot_mat3=rm, offset=base_o)

            # Tall Outward-Canted Twin V-Tail Stealth Vertical Stabilizers
            fin_rm = rm @ rot_deg(roll=sx_w * -24.0)
            bm_append_box(
                bm_panel, jpos(sx_w * 0.150, -0.330, 0.315), (0.026, 0.215, 0.235),
                rot_mat3=fin_rm @ rot_deg(pitch=-24.0),
            )
            bm_append_box(
                bm_cyan, jpos(sx_w * 0.184, -0.365, 0.398), (0.018, 0.105, 0.022),
                rot_mat3=fin_rm,
            )

        # --- 5. Twin Rear Vectored Jet Exhaust Nozzles + Vivid Electric-Blue Afterburner Cores ---
        for sx_e in (-0.080, 0.080):
            bm_append_cyl(bm_dark,     jpos(sx_e, -0.450, 0.186), 0.062, 0.052, 0.098, rot_mat3=rm @ rot_deg(pitch=90.0), segs=10)
            bm_append_cyl(bm_thruster, jpos(sx_e, -0.492, 0.186), 0.044, 0.038, 0.030, rot_mat3=rm @ rot_deg(pitch=90.0), segs=8)
            bm_append_cyl(bm_cyan,     jpos(sx_e, -0.506, 0.186), 0.026, 0.022, 0.016, rot_mat3=rm @ rot_deg(pitch=90.0), segs=8)

    # Readable concept-accurate tactical slate-blue stealth paint (NO dark reflection crush!)
    objs.append(bm_to_vcol_obj(bm_body,   "Quinjets_StealthHull",       mats["vcol_metal"], "#5a708a", ground_z=z_gnd, ao_dark=0.20, top_lift=0.18))
    objs.append(bm_to_vcol_obj(bm_panel,  "Quinjets_ArmorPanels",       mats["vcol_metal"], "#8499b2", ground_z=z_gnd, ao_dark=0.18, top_lift=0.18))
    objs.append(bm_to_vcol_obj(bm_dark,   "Quinjets_IntakesAndNozzles", mats["vcol_metal"], "#26303e", ground_z=z_gnd))
    objs.append(bm_to_vcol_obj(bm_bright, "Quinjets_LandingGear",       mats["vcol_metal"], "#b4c3d6", ground_z=z_gnd))
    objs.append(bm_to_vcol_obj(bm_rubber, "Quinjets_Tires",             mats["vcol_matte"], "#181c22", ground_z=z_gnd))
    objs.append(bm_to_plain_obj(bm_canopy,   "Quinjets_CockpitCanopy",   mats["canopy_glass"]))
    objs.append(bm_to_plain_obj(bm_cyan,     "Quinjets_CyanWingTrim",    mats["glow_cyan"]))
    objs.append(bm_to_plain_obj(bm_thruster, "Quinjets_BlueThrusters",   mats["glow_blue_elec"]))
    return objs


# ---------------------------------------------------------------------------
# 6. Hero Blocking Landmarks (3,2) & (8,5): Octagonal CIWS Gatling Turret & Parabolic Radar Pod
# ---------------------------------------------------------------------------

def build_turret_and_radar_pods(mats):
    """
    Matching Twin Octagonal Armored Deck Weapon / Sensor Emplacements:
      - (3, 2): Heavy Beveled Octagonal Armored Bunker Pedestal (`shared_gunmetal_armor` + AO)
        mounting a chunky 6-barrel Gatling CIWS Phalanx cannon turret with side ammo drums & optic!
      - (8, 5): Matching Armored Octagonal Pedestal mounting a large curved parabolic
        lattice radar dish tilted skyward!
    Every vertex stays strictly inside <= 0.475m tile half-extent!
    """
    objs = []
    bm_armor = bmesh.new()
    bm_dark = bmesh.new()
    bm_steel_mid = bmesh.new()
    bm_steel_bright = bmesh.new()
    bm_cyan = bmesh.new()

    z_gnd = elev_z(0)  # -0.008

    def add_oct_pedestal(cx, cy):
        bm_append_oct_frustum(bm_dark,  cx, cy, 0.462, 0.448, z_gnd, z_gnd + 0.068)
        bm_append_oct_frustum(bm_armor, cx, cy, 0.425, 0.312, z_gnd + 0.060, z_gnd + 0.275)
        for i in range(8):
            ang_v = (i + 0.5) * (math.pi / 4.0)
            cv, sv = math.cos(ang_v), math.sin(ang_v)
            rm_v = rot_deg(yaw=math.degrees(ang_v)) @ rot_deg(roll=-27.8)
            bm_append_box(
                bm_dark,
                (cx + 0.376 * cv, cy + 0.376 * sv, z_gnd + 0.168),
                (0.066, 0.052, 0.195),
                rot_mat3=rm_v,
            )
            if i % 2 == 0:
                ang_f = i * (math.pi / 4.0)
                cf, sf = math.cos(ang_f), math.sin(ang_f)
                rm_f = rot_deg(yaw=math.degrees(ang_f)) @ rot_deg(roll=-25.9)
                bm_append_box(
                    bm_dark,
                    (cx + 0.354 * cf, cy + 0.354 * sf, z_gnd + 0.165),
                    (0.044, 0.168, 0.128),
                    rot_mat3=rm_f,
                )
                bm_append_box(
                    bm_steel_mid,
                    (cx + 0.374 * cf, cy + 0.374 * sf, z_gnd + 0.165),
                    (0.016, 0.114, 0.072),
                    rot_mat3=rm_f,
                )
        bm_append_cyl(bm_dark,      (cx, cy, z_gnd + 0.302), 0.305, 0.285, 0.062, segs=12)
        bm_append_cyl(bm_steel_mid, (cx, cy, z_gnd + 0.348), 0.256, 0.246, 0.036, segs=12)

    # --- A. Multi-Barrel Gatling CIWS Phalanx Cannon Turret at (3, 2) ---
    tx, ty = tile_xy(CIWS_TILE[0], CIWS_TILE[1], W, H)
    add_oct_pedestal(tx, ty)

    yaw_ciws = -112.0  # Aims dynamically ESE across central S.H.I.E.L.D. emblem!
    rm_c = rot_deg(yaw=yaw_ciws)
    o_c = Vector((tx, ty, z_gnd + 0.362))

    def cpos(lx, ly, lz):
        return o_c + (rm_c @ Vector((lx, ly, lz)))

    bm_append_box(bm_armor, cpos(0.0, -0.02, 0.038), (0.36, 0.30, 0.076), rot_mat3=rm_c)
    for sx_y in (-0.162, 0.162):
        bm_append_box(bm_steel_mid, cpos(sx_y, -0.02, 0.158), (0.074, 0.24, 0.215), rot_mat3=rm_c)
        bm_append_cyl(bm_dark, cpos(sx_y * 1.28, -0.04, 0.155), 0.080, 0.080, 0.068, rot_mat3=rm_c @ rot_deg(roll=90.0), segs=10)
        bm_append_cyl(bm_steel_bright, cpos(sx_y * 1.46, -0.04, 0.155), 0.052, 0.052, 0.018, rot_mat3=rm_c @ rot_deg(roll=90.0), segs=8)

    rm_gun = rm_c @ rot_deg(pitch=7.0)
    gun_o = cpos(0.0, -0.04, 0.190)

    def gpos(lx, ly, lz):
        return gun_o + (rm_gun @ Vector((lx, ly, lz)))

    bm_append_box(bm_steel_mid, gpos(0.0, -0.04, 0.0), (0.24, 0.34, 0.205), rot_mat3=rm_gun, bevel=0.012)
    bm_append_box(bm_dark,      gpos(0.0, -0.21, 0.01), (0.20, 0.095, 0.168), rot_mat3=rm_gun)
    bm_append_box(bm_steel_mid, gpos(0.0, -0.03, 0.148), (0.155, 0.21, 0.098), rot_mat3=rm_gun)
    bm_append_box(bm_dark,      gpos(0.0,  0.078, 0.148), (0.120, 0.026, 0.068), rot_mat3=rm_gun)
    bm_append_box(bm_cyan,      gpos(0.0,  0.094, 0.148), (0.088, 0.016, 0.036), rot_mat3=rm_gun)

    # 6-Barrel Rotary Gatling Cannon Cluster (clean gleaming steel barrels!)
    bm_append_cyl(bm_dark, gpos(0.0, 0.155, -0.005), 0.080, 0.075, 0.068, rot_mat3=rm_gun @ rot_deg(pitch=90.0), segs=10)
    barrel_len = 0.295
    for k in range(6):
        ang = k * (math.pi / 3.0)
        bx_b = 0.044 * math.cos(ang)
        bz_b = 0.044 * math.sin(ang) - 0.005
        bm_append_cyl(
            bm_steel_bright, gpos(bx_b, 0.17 + barrel_len * 0.5, bz_b),
            0.014, 0.013, barrel_len, rot_mat3=rm_gun @ rot_deg(pitch=90.0), segs=6,
        )
    bm_append_cyl(bm_dark, gpos(0.0, 0.17 + barrel_len * 0.5, -0.005), 0.022, 0.022, barrel_len - 0.01, rot_mat3=rm_gun @ rot_deg(pitch=90.0), segs=6)
    for clamp_y in (0.265, 0.365, 0.440):
        bm_append_cyl(bm_dark, gpos(0.0, clamp_y, -0.005), 0.065, 0.065, 0.026, rot_mat3=rm_gun @ rot_deg(pitch=90.0), segs=10)

    # --- B. Large Curved Parabolic Lattice Radar Dish Pod at (8, 5) ---
    rx, ry = tile_xy(RADAR_TILE[0], RADAR_TILE[1], W, H)
    add_oct_pedestal(rx, ry)

    yaw_rad = 148.0  # Faces boldly SSW across center deck toward hero camera!
    rm_r = rot_deg(yaw=yaw_rad)
    o_r = Vector((rx, ry, z_gnd + 0.362))

    def rpos(lx, ly, lz):
        return o_r + (rm_r @ Vector((lx, ly, lz)))

    bm_append_box(bm_armor, rpos(0.0, 0.0, 0.038), (0.32, 0.24, 0.076), rot_mat3=rm_r)
    for sx_f in (-0.132, 0.132):
        bm_append_box(bm_steel_mid, rpos(sx_f, -0.02, 0.158), (0.064, 0.165, 0.205), rot_mat3=rm_r)
    bm_append_cyl(bm_dark, rpos(0.0, -0.02, 0.222), 0.042, 0.042, 0.32, rot_mat3=rm_r @ rot_deg(roll=90.0), segs=8)

    # Large Skyward-Tilted Curved Parabolic Lattice Radar Dish (+26 deg!)
    dish_rm = rm_r @ rot_deg(pitch=26.0)
    dish_o = rpos(0.0, 0.02, 0.305)
    bm_append_curved_dish(
        bm_steel_mid, width=0.66, height=0.42, depth=0.145, thickness=0.028,
        segs_x=5, segs_y=3, rot_mat3=dish_rm, offset=dish_o,
    )
    bm_append_lattice_dish_ribs(
        bm_dark, width=0.66, height=0.42, depth=0.145, rot_mat3=dish_rm, offset=dish_o,
    )
    bm_append_box(bm_armor, dish_o + (dish_rm @ Vector((0.0, -0.105, 0.0))), (0.22, 0.11, 0.20), rot_mat3=dish_rm)
    for rx_rib in (-0.20, 0.0, 0.20):
        bm_append_box(bm_dark, dish_o + (dish_rm @ Vector((rx_rib, -0.035, 0.0))), (0.026, 0.048, 0.34), rot_mat3=dish_rm)
    for f_off in ((-0.14, -0.09), (0.14, -0.09), (0.0, 0.13)):
        p_dish = dish_o + (dish_rm @ Vector((f_off[0], 0.012, f_off[1])))
        p_tip  = dish_o + (dish_rm @ Vector((0.0, 0.195, 0.0)))
        bm_append_tube_path(bm_steel_bright, [p_dish, p_tip], radius=0.011, segs=4)
    bm_append_box(bm_dark, dish_o + (dish_rm @ Vector((0.0, 0.195, 0.0))), (0.17, 0.040, 0.046), rot_mat3=dish_rm)
    bm_append_box(bm_cyan, dish_o + (dish_rm @ Vector((0.0, 0.218, 0.0))), (0.138, 0.016, 0.024), rot_mat3=dish_rm)

    objs.append(bm_to_pbr_obj(bm_armor, "Pods_ArmorPedestals", mats["gunmetal_armor"], uv_scale=1.4, ground_z=z_gnd))
    objs.append(bm_to_pbr_obj(bm_dark,  "Pods_MechanicalDark", mats["titanium_dark"],  uv_scale=1.2, ground_z=z_gnd, tint_srgb=(0.82, 0.86, 0.92)))
    objs.append(bm_to_vcol_obj(bm_steel_mid,    "Pods_TurretAndDish",      mats["vcol_metal"], "#7b8a9d", ground_z=z_gnd, top_lift=0.16))
    objs.append(bm_to_vcol_obj(bm_steel_bright, "Pods_BarrelsAndFeedHorn", mats["vcol_metal"], "#b0bfd2", ground_z=z_gnd, top_lift=0.16))
    objs.append(bm_to_plain_obj(bm_cyan, "Pods_CyanSensors", mats["glow_cyan"]))
    return objs


# ---------------------------------------------------------------------------
# 7. 8 Hindering Cover Tiles (z <= 0.34m above deck, Center Radius >= 0.29m Clear!)
# ---------------------------------------------------------------------------

def build_hindering_cover(mats):
    """
    Concept-accurate flight-deck hindering cover strictly adhering to:
      - Height <= 0.32m above elev_z(0) (contract <= 0.34m)
      - Rim-clustered leaving wide-open center radius >= 0.295m clear on EVERY tile!
    """
    objs = []
    bm_jbd_armor = bmesh.new()
    bm_yellow = bmesh.new()
    bm_haz_y = bmesh.new()
    bm_haz_b = bmesh.new()
    bm_dark = bmesh.new()
    bm_steel_mid = bmesh.new()
    bm_steel_bright = bmesh.new()
    bm_rubber = bmesh.new()
    bm_olive = bmesh.new()
    bm_crate = bmesh.new()
    bm_cyan = bmesh.new()

    z_gnd = elev_z(0)  # -0.008

    # --- A. 2 Bright Industrial-Yellow S.H.I.E.L.D. Ordnance Tug Tractors / Trailers at (7,2) & (4,5) ---
    cart_configs = [
        (7, 2,  1.0, "missiles"),  # North rim of (7,2) -> yellow missile trailer
        (4, 5, -1.0, "crates"),    # South rim of (4,5) -> yellow ordnance tug + ammo crates
    ]
    for gx, gy, rim_s, payload in cart_configs:
        bx, by = tile_xy(gx, gy, W, H)
        cy = by + rim_s * 0.405  # min_r >= 0.305!
        cx = bx - rim_s * 0.04

        for wx_off in (-0.20, 0.20):
            for wy_off in (-0.078, 0.078):
                bm_append_cyl(bm_rubber, (cx + wx_off, cy + wy_off, z_gnd + 0.038), 0.038, 0.038, 0.026, rot_deg(pitch=90.0), segs=8)
                bm_append_cyl(bm_steel_bright, (cx + wx_off, cy + wy_off, z_gnd + 0.038), 0.018, 0.018, 0.030, rot_deg(pitch=90.0), segs=6)
            bm_append_cyl(bm_dark, (cx + wx_off, cy, z_gnd + 0.038), 0.012, 0.012, 0.16, rot_deg(pitch=90.0), segs=6)

        bm_append_box(bm_yellow, (cx, cy, z_gnd + 0.088), (0.52, 0.172, 0.052), bevel=0.006)
        bm_append_box(bm_dark,   (cx, cy, z_gnd + 0.056), (0.45, 0.132, 0.024))
        for sy_r in (-0.078, 0.078):
            bm_append_box(bm_haz_y, (cx, cy + sy_r, z_gnd + 0.122), (0.50, 0.016, 0.026))

        hitch_x = cx + rim_s * 0.31
        bm_append_box(bm_haz_b, (cx + rim_s * 0.265, cy, z_gnd + 0.088), (0.026, 0.176, 0.042))
        bm_append_box(bm_dark,  (hitch_x, cy, z_gnd + 0.068), (0.14, 0.026, 0.020))
        bm_append_cyl(bm_haz_y, (hitch_x + rim_s * 0.068, cy, z_gnd + 0.068), 0.022, 0.022, 0.016, segs=6)

        if payload == "missiles":
            for cr_x in (-0.15, 0.15):
                bm_append_box(bm_dark, (cx + cr_x, cy, z_gnd + 0.132), (0.034, 0.160, 0.058))
            m_offsets = [(-0.042, 0.164), (0.042, 0.164), (0.0, 0.224)]
            for my_off, mz_off in m_offsets:
                bm_append_cyl(bm_olive, (cx, cy + my_off, z_gnd + mz_off), 0.031, 0.031, 0.39, rot_deg(roll=90.0), segs=8)
                bm_append_cyl(
                    bm_steel_bright, (cx + rim_s * 0.232, cy + my_off, z_gnd + mz_off),
                    0.031 if rim_s > 0 else 0.006, 0.006 if rim_s > 0 else 0.031, 0.076,
                    rot_deg(roll=90.0), segs=6,
                )
                bm_append_cyl(bm_haz_y, (cx + rim_s * 0.140, cy + my_off, z_gnd + mz_off), 0.033, 0.033, 0.028, rot_deg(roll=90.0), segs=8)
                bm_append_box(bm_dark,  (cx - rim_s * 0.172, cy + my_off, z_gnd + mz_off), (0.048, 0.070, 0.008))
                bm_append_box(bm_dark,  (cx - rim_s * 0.172, cy + my_off, z_gnd + mz_off), (0.048, 0.008, 0.070))
        else:
            bm_append_box(bm_yellow,    (cx + rim_s * 0.18, cy, z_gnd + 0.150), (0.15, 0.156, 0.092), bevel=0.006)
            bm_append_box(bm_dark,      (cx + rim_s * 0.12, cy, z_gnd + 0.208), (0.03, 0.128, 0.046))
            bm_append_box(bm_crate,     (cx - rim_s * 0.06, cy, z_gnd + 0.170), (0.29, 0.152, 0.124), bevel=0.006)
            bm_append_box(bm_steel_mid, (cx - rim_s * 0.06, cy, z_gnd + 0.258), (0.23, 0.134, 0.068))
            for strap_x in (-0.14, 0.02):
                bm_append_box(bm_haz_b, (cx + rim_s * strap_x, cy, z_gnd + 0.178), (0.018, 0.164, 0.140))
            bm_append_box(bm_cyan, (cx - rim_s * 0.06, cy - rim_s * 0.082, z_gnd + 0.174), (0.056, 0.012, 0.016))

    # --- B. 4 Angled Hydraulic Steel Jet Blast Deflectors (JBDs) at (2,5), (9,2), (5,5), (6,2) ---
    jbd_configs = [
        (2, 5, -1.0, 0.72),
        (9, 2,  1.0, 0.72),
        (5, 5, -1.0, 0.64),
        (6, 2,  1.0, 0.64),
    ]
    for gx, gy, rim_s, jbd_w in jbd_configs:
        bx, by = tile_xy(gx, gy, W, H)
        cy_base = by + rim_s * 0.402
        bm_append_box(bm_dark, (bx, cy_base, z_gnd + 0.020), (jbd_w, 0.170, 0.040))

        tilt_deg = rim_s * 32.0
        rm_j = rot_deg(pitch=tilt_deg)
        panel_c = Vector((bx, by + rim_s * 0.406, z_gnd + 0.152))
        bm_append_box(bm_jbd_armor, panel_c, (jbd_w - 0.02, 0.034, 0.270), rot_mat3=rm_j)
        for sx_e in (-1.0, 1.0):
            bm_append_box(
                bm_dark, panel_c + (rm_j @ Vector((sx_e * (jbd_w * 0.5 - 0.024), 0.0, 0.0))),
                (0.032, 0.048, 0.274), rot_mat3=rm_j,
            )
        # Vertical structural ribs on BOTH front & back faces of JBD so rear view looks crisp & armored!
        n_ribs = 5
        for i in range(n_ribs):
            rx_r = -jbd_w * 0.35 + i * (jbd_w * 0.70 / (n_ribs - 1))
            bm_append_box(
                bm_dark, panel_c + (rm_j @ Vector((rx_r, 0.0, 0.0))),
                (0.036, 0.068, 0.228), rot_mat3=rm_j,
            )
        # Horizontal rear armor stiffener cross-beam connecting hydraulic mounts
        bm_append_box(
            bm_dark, panel_c + (rm_j @ Vector((0.0, rim_s * 0.022, 0.055))),
            (jbd_w - 0.04, 0.028, 0.042), rot_mat3=rm_j,
        )
        # Crisp alternating yellow-and-black hazard safety stripes along top lip (visible from BOTH sides!)
        top_lip = panel_c + (rm_j @ Vector((0.0, 0.0, 0.132)))
        n_hz = 6
        seg_w = (jbd_w - 0.02) / n_hz
        for i in range(n_hz):
            hx = -((jbd_w - 0.02) * 0.5) + (i + 0.5) * seg_w
            dst_h = bm_haz_y if (i % 2 == 0) else bm_haz_b
            bm_append_box(dst_h, top_lip + (rm_j @ Vector((hx, 0.0, 0.0))), (seg_w - 0.004, 0.056, 0.046), rot_mat3=rm_j)
        # Side yellow-black hazard trim accents on outer frame cheeks
        for sx_e in (-1.0, 1.0):
            bm_append_box(
                bm_haz_y, panel_c + (rm_j @ Vector((sx_e * (jbd_w * 0.5 - 0.018), 0.0, 0.045))),
                (0.024, 0.054, 0.064), rot_mat3=rm_j,
            )
        # Twin gleaming steel hydraulic lifting piston rams behind blast shield!
        for px_h in (-jbd_w * 0.28, jbd_w * 0.28):
            p_lo = Vector((bx + px_h, by + rim_s * 0.472, z_gnd + 0.026))
            p_hi = panel_c + (rm_j @ Vector((px_h, rim_s * 0.018, 0.060)))
            bm_append_tube_path(bm_steel_bright, [p_lo, p_hi], radius=0.015, segs=5)
            bm_append_tube_path(bm_dark, [p_lo, (p_lo + p_hi) * 0.52], radius=0.024, segs=5)

    # --- C. 2 Bolted Dark Military Steel Cargo Crate Clusters at (1,5) & (10,2) ---
    crate_configs = [
        (1, 5, -1.0),
        (10, 2, 1.0),
    ]
    for gx, gy, rim_s in crate_configs:
        bx, by = tile_xy(gx, gy, W, H)
        c1x = bx + rim_s * 0.27
        c1y = by + rim_s * 0.394
        bm_append_box(bm_crate, (c1x, c1y, z_gnd + 0.108), (0.34, 0.176, 0.216), bevel=0.006)
        bm_append_box(bm_dark,  (c1x, c1y, z_gnd + 0.220), (0.35, 0.186, 0.022))
        for sx_b in (-0.135, 0.135):
            bm_append_box(bm_steel_mid, (c1x + sx_b, c1y, z_gnd + 0.108), (0.040, 0.192, 0.226))
        bm_append_box(bm_haz_y, (c1x, c1y - rim_s * 0.094, z_gnd + 0.148), (0.17, 0.012, 0.024))
        bm_append_box(bm_cyan,  (c1x, c1y - rim_s * 0.094, z_gnd + 0.096), (0.064, 0.012, 0.016))

        c2x = bx - rim_s * 0.23
        c2y = by + rim_s * 0.408
        bm_append_box(bm_steel_mid, (c2x, c2y, z_gnd + 0.078), (0.30, 0.152, 0.156), bevel=0.006)
        bm_append_box(bm_dark,      (c2x, c2y, z_gnd + 0.160), (0.31, 0.162, 0.018))
        bm_append_box(bm_yellow,    (c2x + rim_s * 0.05, c2y, z_gnd + 0.216), (0.14, 0.106, 0.094))
        bm_append_box(bm_dark,      (c2x + rim_s * 0.05, c2y, z_gnd + 0.268), (0.058, 0.018, 0.016))

    objs.append(bm_to_pbr_obj(bm_jbd_armor, "Cover_JbdArmorPlates", mats["gunmetal_armor"], uv_scale=1.2, ground_z=z_gnd, tint_srgb=(0.78, 0.82, 0.88)))
    objs.append(bm_to_vcol_obj(bm_yellow,       "Cover_TugYellow",      mats["vcol_matte"], "#f4b810", ground_z=z_gnd, top_lift=0.14))
    objs.append(bm_to_vcol_obj(bm_haz_y,        "Cover_HazYellow",      mats["vcol_matte"], "#f7c918", ground_z=z_gnd, top_lift=0.12))
    objs.append(bm_to_vcol_obj(bm_haz_b,        "Cover_HazBlack",       mats["vcol_matte"], "#1b2028", ground_z=z_gnd))
    objs.append(bm_to_vcol_obj(bm_rubber,       "Cover_CartTires",      mats["vcol_matte"], "#181c22", ground_z=z_gnd))
    objs.append(bm_to_vcol_obj(bm_olive,        "Cover_MissilesOlive",  mats["vcol_matte"], "#6b7d60", ground_z=z_gnd, top_lift=0.14))
    objs.append(bm_to_vcol_obj(bm_crate,        "Cover_CargoCrates",    mats["vcol_matte"], "#526072", ground_z=z_gnd, top_lift=0.14))
    objs.append(bm_to_vcol_obj(bm_dark,         "Cover_SteelDark",      mats["vcol_metal"], "#2c3644", ground_z=z_gnd))
    objs.append(bm_to_vcol_obj(bm_steel_mid,    "Cover_SteelMid",       mats["vcol_metal"], "#68778a", ground_z=z_gnd))
    objs.append(bm_to_vcol_obj(bm_steel_bright, "Cover_HydraulicSteel", mats["vcol_metal"], "#b0c0d4", ground_z=z_gnd))
    objs.append(bm_to_plain_obj(bm_cyan,        "Cover_CyanLocks",      mats["glow_cyan"]))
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
            if o.name.startswith("Bridges_") and abs(wp.x) > 6.02:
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
            "Quinjets_",
            "Pods_",
            "Cover_",
        ),
        mobile_max_verts=28000,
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
