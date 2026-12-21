"""
HERO-TABLETOP — Bespoke Map Terrain Sculpting Script: Group 4 (Maps 9–10)
Blender 5.2.1

Exports 8 validated desktop GLB + mobile WebGL2 JSON terrain props:
  Map 9 — X-Mansion Danger Grounds (danger_room):
    - terrain_danger_elev    (kind='elev',  mobile_target_tris=220)
    - terrain_danger_block_a (kind='block', mobile_target_tris=280)
    - terrain_danger_block_b (kind='block', mobile_target_tris=270)
    - terrain_danger_hind    (kind='hind',  mobile_target_tris=190)

  Map 10 — Titan Wasteland (titan_crater):
    - terrain_titan_elev     (kind='elev',  mobile_target_tris=220)
    - terrain_titan_block_a  (kind='block', mobile_target_tris=280)
    - terrain_titan_block_b  (kind='block', mobile_target_tris=270)
    - terrain_titan_hind     (kind='hind',  mobile_target_tris=190)
"""

import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bpy
import bmesh
from mathutils import Matrix, Vector

from sculpt_core import (
    add_tapered_curve_mesh,
    clear_scene,
    link_obj,
    make_pbr_mat,
    rot_deg,
    set_smooth,
)
from terrain_core import (
    ELEV_TOP_Z,
    add_extruded_poly,
    add_prism_shard,
    render_terrain_audit_sheet,
    validate_and_export_terrain,
)

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODELS_DIR = os.path.join(_ROOT, "public", "models")
MOBILE_DIR = os.path.join(_ROOT, "blender", "mobile_meshes")
AUDIT_PNG = os.path.join(_ROOT, "qa-artifacts", "terrain_audit", "terrain_group4_audit.png")


# ---------------------------------------------------------------------------
# Compact Hard-Surface, Architectural & Alien Rock Mesh Helpers
# ---------------------------------------------------------------------------

def add_chamfer_box(name, center, size, rot_mat3, mat, bevel=0.005, smooth=False, clamp_z_min=None):
    """Crisp 1-segment chamfered box with optional z>=0 grounding clip for tilted wreckage."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if bevel > 0.0:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel, segments=1, affect='EDGES', clamp_overlap=True)
    rm = rot_mat3.to_4x4() if rot_mat3 is not None else Matrix.Identity(4)
    bmesh.ops.transform(bm, matrix=Matrix.Translation(center) @ rm, verts=bm.verts)
    if clamp_z_min is not None:
        for v in bm.verts:
            if v.co.z < clamp_z_min:
                v.co.z = clamp_z_min
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    link_obj(obj)
    obj.data.materials.append(mat)
    if smooth:
        set_smooth(obj)
    return obj


def add_skewed_stripe(name, center, width, depth, height, skew_x, rot_mat3, mat):
    """Parallelogram hazard stripe with strictly horizontal top & bottom edges (zero corner poke-out!)."""
    bm = bmesh.new()
    hw, hd, hh = width * 0.5, depth * 0.5, height * 0.5
    bot_v = [
        bm.verts.new(Vector((-hw - skew_x, -hd, -hh))),
        bm.verts.new(Vector((+hw - skew_x, -hd, -hh))),
        bm.verts.new(Vector((+hw - skew_x, +hd, -hh))),
        bm.verts.new(Vector((-hw - skew_x, +hd, -hh))),
    ]
    top_v = [
        bm.verts.new(Vector((-hw + skew_x, -hd, +hh))),
        bm.verts.new(Vector((+hw + skew_x, -hd, +hh))),
        bm.verts.new(Vector((+hw + skew_x, +hd, +hh))),
        bm.verts.new(Vector((-hw + skew_x, +hd, +hh))),
    ]
    bm.faces.new(list(reversed(bot_v)))
    bm.faces.new(top_v)
    for i in range(4):
        ni = (i + 1) % 4
        bm.faces.new((bot_v[i], bot_v[ni], top_v[ni], top_v[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    rm = rot_mat3.to_4x4() if rot_mat3 is not None else Matrix.Identity(4)
    bmesh.ops.transform(bm, matrix=Matrix.Translation(center) @ rm, verts=bm.verts)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    link_obj(obj)
    obj.data.materials.append(mat)
    return obj


def add_tapered_frustum(name, bot_center, top_center, bot_xy, top_xy, mat, rot_mat3=None, offset=(0, 0, 0), bevel=0.004, smooth=False, clamp_z_min=None):
    """Tapered/sheared 4-sided armored frustum between bot_center and top_center."""
    bm = bmesh.new()
    bx, by = bot_xy[0] * 0.5, bot_xy[1] * 0.5
    tx, ty = top_xy[0] * 0.5, top_xy[1] * 0.5
    bc = Vector(bot_center)
    tc = Vector(top_center)

    bot_v = [
        bm.verts.new(bc + Vector((-bx, -by, 0.0))),
        bm.verts.new(bc + Vector((+bx, -by, 0.0))),
        bm.verts.new(bc + Vector((+bx, +by, 0.0))),
        bm.verts.new(bc + Vector((-bx, +by, 0.0))),
    ]
    top_v = [
        bm.verts.new(tc + Vector((-tx, -ty, 0.0))),
        bm.verts.new(tc + Vector((+tx, -ty, 0.0))),
        bm.verts.new(tc + Vector((+tx, +ty, 0.0))),
        bm.verts.new(tc + Vector((-tx, +ty, 0.0))),
    ]
    bm.faces.new(list(reversed(bot_v)))
    bm.faces.new(top_v)
    for i in range(4):
        ni = (i + 1) % 4
        bm.faces.new((bot_v[i], bot_v[ni], top_v[ni], top_v[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if bevel > 0.0:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel, segments=1, affect='EDGES', clamp_overlap=True)
    off_v = Vector(offset)
    if rot_mat3 is not None or off_v.length > 0.0:
        for v in bm.verts:
            p = rot_mat3 @ v.co if rot_mat3 is not None else v.co
            v.co = p + off_v
    if clamp_z_min is not None:
        for v in bm.verts:
            if v.co.z < clamp_z_min:
                v.co.z = clamp_z_min
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    link_obj(obj)
    obj.data.materials.append(mat)
    if smooth:
        set_smooth(obj)
    return obj


def add_loft_rings(name, rings_pts, mat, cap_bot=True, cap_top=True, rot_mat3=None, offset=(0, 0, 0), smooth=False, clamp_z_min=None):
    """Loft a series of equal-length 3D vertex loops into a closed sculpted hard-surface shell."""
    bm = bmesh.new()
    vrings = []
    for ring in rings_pts:
        vrings.append([bm.verts.new(Vector(p)) for p in ring])
    n = len(vrings[0])
    for ri in range(len(vrings) - 1):
        ra, rb = vrings[ri], vrings[ri + 1]
        for i in range(n):
            ni = (i + 1) % n
            bm.faces.new((ra[i], ra[ni], rb[ni], rb[i]))
    if cap_bot:
        bm.faces.new(list(reversed(vrings[0])))
    if cap_top:
        bm.faces.new(vrings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    off_v = Vector(offset)
    if rot_mat3 is not None or off_v.length > 0.0:
        for v in bm.verts:
            p = rot_mat3 @ v.co if rot_mat3 is not None else v.co
            v.co = p + off_v
    if clamp_z_min is not None:
        for v in bm.verts:
            if v.co.z < clamp_z_min:
                v.co.z = clamp_z_min
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    link_obj(obj)
    obj.data.materials.append(mat)
    if smooth:
        set_smooth(obj)
    return obj


def add_chamfer_cyl(name, center, r1, r2, depth, rot_mat3, mat, segs=10, bevel=0.0, smooth=False):
    """Compact cylinder/cone with optional 1-segment bevel."""
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs, radius1=r1, radius2=r2, depth=depth)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if bevel > 0.0:
        sharp_edges = [e for e in bm.edges if len(e.link_faces) == 2 and e.calc_face_angle(0.0) > math.radians(38)]
        if sharp_edges:
            bmesh.ops.bevel(bm, geom=sharp_edges, offset=bevel, segments=1, affect='EDGES', clamp_overlap=True)
    rm = rot_mat3.to_4x4() if rot_mat3 is not None else Matrix.Identity(4)
    bmesh.ops.transform(bm, matrix=Matrix.Translation(center) @ rm, verts=bm.verts)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    link_obj(obj)
    obj.data.materials.append(mat)
    if smooth:
        set_smooth(obj)
    return obj


def add_chiseled_rock(name, center, radii, mat, seed=1, flat_top_z=None, clamp_xy=None, subdivisions=1):
    """Low-poly sharp-faceted alien basalt boulder grounded cleanly at z >= 0 and clamped within tile bounds."""
    rng = random.Random(seed)
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=subdivisions, radius=1.0)
    rx, ry, rz = radii
    cx, cy, cz = center
    for v in bm.verts:
        n = 0.80 + 0.36 * rng.random()
        px = v.co.x * rx * n + cx
        py = v.co.y * ry * n + cy
        pz = v.co.z * rz * n + cz
        if clamp_xy is not None:
            px = max(-clamp_xy, min(clamp_xy, px))
            py = max(-clamp_xy, min(clamp_xy, py))
        if pz < 0.0:
            pz = 0.0
        if flat_top_z is not None and pz > flat_top_z:
            pz = flat_top_z
        v.co = Vector((px, py, pz))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    link_obj(obj)
    obj.data.materials.append(mat)
    return obj


def oct_pts(rx, ry, chamfer=0.28):
    """2D chamfered-rectangle / octagon points centered at (0, 0)."""
    cx = rx * (1.0 - chamfer)
    cy = ry * (1.0 - chamfer)
    return [
        (-cx, -ry), (+cx, -ry),
        (+rx, -cy), (+rx, +cy),
        (+cx, +ry), (-cx, +ry),
        (-rx, +cy), (-rx, -cy),
    ]


def jitter_poly_pts(rx, ry, n_pts=10, seed=1, jitter=0.06, clamp_xy=0.49):
    """Irregular fractured polygonal rock perimeter clamped strictly inside [-clamp_xy, +clamp_xy]."""
    rng = random.Random(seed)
    pts = []
    for i in range(n_pts):
        ang = 2.0 * math.pi * i / n_pts + rng.uniform(-0.08, 0.08)
        ca, sa = math.cos(ang), math.sin(ang)
        scale = 1.0 / max(abs(ca) ** 1.35 + abs(sa) ** 1.35, 1e-4) ** (1.0 / 1.35)
        r_var = 1.0 + rng.uniform(-jitter, jitter)
        px = max(-clamp_xy, min(clamp_xy, ca * rx * scale * r_var))
        py = max(-clamp_xy, min(clamp_xy, sa * ry * scale * r_var))
        pts.append((px, py))
    return pts


def add_slanted_oct_column(name, rx_bot, ry_bot, rx_top, ry_top, z_bot, z_top, mat,
                           slope_bot=(0.0, 0.0), slope_top=(0.0, 0.0), chamfer=0.28,
                           rot_mat3=None, offset=(0, 0, 0), bevel=0.004):
    """8-sided chamfered monolith shaft with arbitrary angled top/bottom fracture planes."""
    p_bot = oct_pts(rx_bot, ry_bot, chamfer)
    p_top = oct_pts(rx_top, ry_top, chamfer)
    ring_bot = [(px, py, z_bot + slope_bot[0] * px + slope_bot[1] * py) for px, py in p_bot]
    ring_top = [(px, py, z_top + slope_top[0] * px + slope_top[1] * py) for px, py in p_top]

    bm = bmesh.new()
    bv = [bm.verts.new(Vector(p)) for p in ring_bot]
    tv = [bm.verts.new(Vector(p)) for p in ring_top]
    n = len(bv)
    bm.faces.new(list(reversed(bv)))
    bm.faces.new(tv)
    for i in range(n):
        ni = (i + 1) % n
        bm.faces.new((bv[i], bv[ni], tv[ni], tv[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if bevel > 0.0:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel, segments=1, affect='EDGES', clamp_overlap=True)
    off_v = Vector(offset)
    if rot_mat3 is not None or off_v.length > 0.0:
        for v in bm.verts:
            p = rot_mat3 @ v.co if rot_mat3 is not None else v.co
            v.co = p + off_v
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    link_obj(obj)
    obj.data.materials.append(mat)
    return obj


# ---------------------------------------------------------------------------
# Shared Material Palettes
# ---------------------------------------------------------------------------

def make_danger_mats():
    return {
        "titanium": make_pbr_mat("DR_Titanium", "#8f9eae", metallic=0.74, roughness=0.31, mobile_mat_type=1),
        "steel_mid": make_pbr_mat("DR_SteelMid", "#556475", metallic=0.72, roughness=0.35, mobile_mat_type=1),
        "gunmetal": make_pbr_mat("DR_Gunmetal", "#2e3744", metallic=0.68, roughness=0.38, mobile_mat_type=1),
        "charcoal": make_pbr_mat("DR_Charcoal", "#1a1f28", metallic=0.05, roughness=0.78, mobile_mat_type=0),
        "chrome": make_pbr_mat("DR_Chrome", "#d0dce8", metallic=0.88, roughness=0.24, mobile_mat_type=1),
        "hazard_y": make_pbr_mat("DR_HazardYellow", "#f5be0b", metallic=0.02, roughness=0.62, mobile_mat_type=0),
        "glow_red": make_pbr_mat("DR_GlowRed", "#ff263b", metallic=0.0, roughness=0.35, emission_hex="#ff1e34", emission_strength=2.5, mobile_mat_type=3),
        "glow_amber": make_pbr_mat("DR_GlowAmber", "#ff9e14", metallic=0.0, roughness=0.35, emission_hex="#ff8c00", emission_strength=2.2, mobile_mat_type=3),
        "glow_eye": make_pbr_mat("DR_GlowEye", "#ffe438", metallic=0.0, roughness=0.30, emission_hex="#ffde1a", emission_strength=2.8, mobile_mat_type=3),
        "holo_red": make_pbr_mat("DR_HoloRed", "#ff3048", metallic=0.0, roughness=0.28, emission_hex="#ff2038", emission_strength=1.55, alpha=0.52, mobile_mat_type=4),
        "holo_amber": make_pbr_mat("DR_HoloAmber", "#ff9e1a", metallic=0.0, roughness=0.28, emission_hex="#ff8c00", emission_strength=1.75, alpha=0.60, mobile_mat_type=4),
        "sent_purple": make_pbr_mat("DR_SentPurple", "#6332a0", metallic=0.64, roughness=0.31, mobile_mat_type=1),
        "sent_magenta": make_pbr_mat("DR_SentMagenta", "#bd3892", metallic=0.60, roughness=0.33, mobile_mat_type=1),
        "sent_dark": make_pbr_mat("DR_SentDark", "#2b2342", metallic=0.68, roughness=0.36, mobile_mat_type=1),
    }


def make_titan_mats():
    return {
        "rust": make_pbr_mat("TN_RustBasalt", "#a64e2c", metallic=0.0, roughness=0.86, mobile_mat_type=0),
        "ochre": make_pbr_mat("TN_OchreStrata", "#c86e3c", metallic=0.0, roughness=0.84, mobile_mat_type=0),
        "charcoal": make_pbr_mat("TN_CharcoalRock", "#362b2d", metallic=0.0, roughness=0.88, mobile_mat_type=0),
        "ash": make_pbr_mat("TN_AshRock", "#5f3d33", metallic=0.0, roughness=0.86, mobile_mat_type=0),
        "q_metal": make_pbr_mat("TN_QShipGunmetal", "#313844", metallic=0.78, roughness=0.32, mobile_mat_type=1),
        "q_bronze": make_pbr_mat("TN_QShipBronze", "#a87e48", metallic=0.76, roughness=0.33, mobile_mat_type=1),
        "q_steel": make_pbr_mat("TN_QShipSteel", "#646f7f", metallic=0.76, roughness=0.33, mobile_mat_type=1),
        "magma": make_pbr_mat("TN_MagmaGlow", "#ff5214", metallic=0.0, roughness=0.34, emission_hex="#ff4500", emission_strength=2.5, mobile_mat_type=3),
        "amber_rift": make_pbr_mat("TN_AmberRift", "#ffb422", metallic=0.0, roughness=0.30, emission_hex="#ff9a00", emission_strength=2.8, mobile_mat_type=3),
    }


# ===========================================================================
# MAP 9 — X-MANSION DANGER GROUNDS (danger_room)
# ===========================================================================

def build_danger_elev():
    """
    Danger Room Hard-Light Training Platform
    - Grounded at z = 0.000, footprint [-0.490, +0.490]
    - Flat walkable brushed titanium-steel modular deck at EXACT z = 0.440
    - Hydraulic corner struts, crisp skewed yellow-black hazard strip apron, recessed glowing crimson/amber hard-light grid!
    """
    clear_scene()
    m = make_danger_mats()
    objs = []

    # 1. Heavy modular base anchor plate (z = 0.00 .. 0.085)
    objs.append(add_chamfer_box("BaseFoot", (0.0, 0.0, 0.0425), (0.96, 0.96, 0.085), None, m["gunmetal"], bevel=0.007))

    # 2. Recessed dark steel central sub-core (z = 0.08 .. 0.345)
    objs.append(add_chamfer_box("SubCore", (0.0, 0.0, 0.212), (0.78, 0.78, 0.265), None, m["charcoal"], bevel=0.0))

    # 3. Four heavy corner hydraulic strut assemblies (z = 0.05 .. 0.385)
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            cx, cy = sx * 0.415, sy * 0.415
            objs.append(add_chamfer_box(
                f"CornerHousing_{sx}_{sy}",
                (cx, cy, 0.215),
                (0.135, 0.135, 0.305),
                None,
                m["steel_mid"],
                bevel=0.005,
            ))
            # Gleaming hydraulic chrome piston angled inward under deck overhang
            objs.append(add_tapered_curve_mesh(
                f"Piston_{sx}_{sy}",
                [Vector((sx * 0.448, sy * 0.448, 0.07)), Vector((sx * 0.385, sy * 0.385, 0.365))],
                [0.028, 0.024],
                m["chrome"],
                segs=7,
                cap_ends=True,
            ))
            # Compact corner bumper lug strictly proud of DeckRimRail (outer 0.493 vs rail 0.486 -> zero Z-fighting!)
            objs.append(add_chamfer_box(
                f"RimClamp_{sx}_{sy}",
                (sx * 0.470, sy * 0.470, 0.422),
                (0.046, 0.046, 0.052),
                None,
                m["gunmetal"],
                bevel=0.0,
            ))

    # 4. Side hard-light conduit bars + razor-clean horizontal-edged skewed yellow-black hazard strips!
    for side_idx, yaw in enumerate((0.0, 90.0, 180.0, 270.0)):
        rm = rot_deg(0.0, 0.0, yaw)
        # Recessed crimson hard-light side energy bar (z = 0.19 .. 0.255)
        objs.append(add_chamfer_box(
            f"SideGlow_{side_idx}",
            rm @ Vector((0.0, -0.405, 0.222)),
            (0.62, 0.030, 0.062),
            rm,
            m["glow_red"],
            bevel=0.0,
        ))
        # Protective gunmetal rib guards over side emitter
        for gx in (-0.17, 0.0, 0.17):
            objs.append(add_chamfer_box(
                f"SideGuard_{side_idx}_{gx:.2f}",
                rm @ Vector((gx, -0.422, 0.222)),
                (0.036, 0.026, 0.135),
                rm,
                m["gunmetal"],
                bevel=0.0,
            ))
        # Dark charcoal hazard apron backing (z = 0.320 .. 0.392)
        objs.append(add_chamfer_box(
            f"ApronBack_{side_idx}",
            rm @ Vector((0.0, -0.455, 0.356)),
            (0.84, 0.052, 0.072),
            rm,
            m["charcoal"],
            bevel=0.0,
        ))
        # Crisp parallelogram yellow hazard stripes proud of ApronBack (outer -0.493 vs ApronBack -0.481 -> 12mm relief!)
        for hi, hx in enumerate((-0.30, -0.15, 0.0, 0.15, 0.30)):
            objs.append(add_skewed_stripe(
                f"HazStripe_{side_idx}_{hi}",
                rm @ Vector((hx, -0.485, 0.356)),
                width=0.076,
                depth=0.016,
                height=0.054,
                skew_x=0.018,
                rot_mat3=rm,
                mat=m["hazard_y"],
            ))

    # 5. Recessed glowing hard-light deck sub-grid plate (strictly 8mm BELOW titanium deck!)
    objs.append(add_chamfer_box("DeckSubBase", (0.0, 0.0, 0.402), (0.94, 0.94, 0.040), None, m["gunmetal"], bevel=0.0))
    objs.append(add_chamfer_box("DeckGlowGrid", (0.0, 0.0, 0.427), (0.90, 0.90, 0.006), None, m["glow_amber"], bevel=0.0))
    for side_idx, yaw in enumerate((0.0, 90.0, 180.0, 270.0)):
        rm = rot_deg(0.0, 0.0, yaw)
        objs.append(add_chamfer_box(
            f"RimGlow_{side_idx}",
            rm @ Vector((0.0, -0.445, 0.431)),
            (0.80, 0.024, 0.006),
            rm,
            m["glow_red"],
            bevel=0.0,
        ))

    # 6. WALKABLE TITANIUM DECK QUADRANTS + NON-OVERLAPPING PERIMETER FRAME + PROUD CENTER HUB (ZERO Z-FIGHTING!)
    # Perimeter frame rails (outer 0.486, top = 0.440, North/South & East/West non-overlapping corners!)
    objs.append(add_chamfer_box("DeckRimRail_0", (0.0, -0.469, 0.418), (0.972, 0.034, 0.044), None, m["steel_mid"], bevel=0.0))
    objs.append(add_chamfer_box("DeckRimRail_2", (0.0, 0.469, 0.418), (0.972, 0.034, 0.044), None, m["steel_mid"], bevel=0.0))
    objs.append(add_chamfer_box("DeckRimRail_1", (-0.469, 0.0, 0.418), (0.034, 0.904, 0.044), None, m["steel_mid"], bevel=0.0))
    objs.append(add_chamfer_box("DeckRimRail_3", (0.469, 0.0, 0.418), (0.034, 0.904, 0.044), None, m["steel_mid"], bevel=0.0))

    # Titanium deck quadrants top = 0.438 (8mm above amber hard-light cross-grid!)
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            objs.append(add_chamfer_box(
                f"DeckQuad_{sx}_{sy}",
                (sx * 0.222, sy * 0.222, 0.420),
                (0.418, 0.418, 0.036),
                None,
                m["titanium"],
                bevel=0.002,
            ))

    # Center octagonal hub cleanly 7mm proud above DeckQuad (top = 0.445 vs DeckQuad 0.438 -> ZERO Z-FIGHTING!)
    objs.append(add_extruded_poly(
        "DeckCenterHub",
        oct_pts(0.145, 0.145, chamfer=0.30),
        0.410,
        0.445,
        m["steel_mid"],
        bevel=0.0,
    ))

    validate_and_export_terrain("terrain_danger_elev", objs, MODELS_DIR, MOBILE_DIR, kind='elev', mobile_target_tris=220)


def build_danger_block_a():
    """
    Iconic Sentinel Mecha Head & Shoulder Mount (z = 0.00 .. 1.32)
    Towering classic purple-and-magenta Sentinel robot head & armored shoulder collar emerging
    from a heavy hydraulic steel Danger Room combat test-plinth!
    """
    clear_scene()
    m = make_danger_mats()
    objs = []

    # 1. Heavy Hydraulic Steel Danger Room Test-Plinth (z = 0.00 .. 0.27)
    objs.append(add_extruded_poly(
        "PlinthBase",
        oct_pts(0.44, 0.41, chamfer=0.26),
        0.00,
        0.10,
        m["gunmetal"],
        bevel=0.006,
    ))
    objs.append(add_slanted_oct_column(
        "PlinthRiser",
        0.39, 0.36, 0.34, 0.31,
        0.095, 0.25,
        m["steel_mid"],
        chamfer=0.26,
        bevel=0.005,
    ))
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            objs.append(add_chamfer_box(
                f"PlinthClamp_{sx}_{sy}",
                (sx * 0.36, sy * 0.33, 0.068),
                (0.11, 0.09, 0.135),
                rot_deg(0.0, 0.0, sx * sy * 38.0),
                m["hazard_y"],
                bevel=0.003,
            ))
            objs.append(add_chamfer_box(
                f"PlinthBolt_{sx}_{sy}",
                (sx * 0.36, sy * 0.33, 0.144),
                (0.06, 0.055, 0.022),
                rot_deg(0.0, 0.0, sx * sy * 38.0),
                m["charcoal"],
                bevel=0.0,
            ))
    objs.append(add_chamfer_box("PlinthStatus", (0.0, -0.342, 0.175), (0.34, 0.026, 0.036), None, m["glow_amber"], bevel=0.0))

    # 2. Armored Sentinel Shoulder Collar / Gorget & Mechanical Neck (z = 0.24 .. 0.58)
    objs.append(add_chamfer_cyl("NeckCore", (0.0, 0.02, 0.42), 0.165, 0.145, 0.34, None, m["sent_dark"], segs=10, bevel=0.0))
    for nz in (0.36, 0.48):
        objs.append(add_chamfer_cyl(f"NeckRing_{nz:.2f}", (0.0, 0.02, nz), 0.178, 0.178, 0.032, None, m["gunmetal"], segs=10, bevel=0.0))

    # Broad Sentinel Royal Purple chest/shoulder collar sweeping wide!
    objs.append(add_tapered_frustum(
        "CollarChest",
        (0.0, 0.02, 0.24),
        (0.0, 0.01, 0.45),
        (0.76, 0.52),
        (0.83, 0.46),
        m["sent_purple"],
        bevel=0.008,
    ))
    objs.append(add_tapered_frustum(
        "GorgetFront",
        (0.0, -0.24, 0.24),
        (0.0, -0.22, 0.48),
        (0.42, 0.14),
        (0.32, 0.12),
        m["sent_purple"],
        bevel=0.006,
    ))
    objs.append(add_chamfer_cyl(
        "ChestCoreRim",
        (0.0, -0.295, 0.355),
        0.072, 0.062, 0.035,
        rot_deg(90.0, 0.0, 0.0),
        m["sent_magenta"],
        segs=10,
        bevel=0.0,
    ))
    objs.append(add_chamfer_cyl(
        "ChestCoreGlow",
        (0.0, -0.312, 0.355),
        0.045, 0.045, 0.022,
        rot_deg(90.0, 0.0, 0.0),
        m["glow_red"],
        segs=10,
        bevel=0.0,
    ))

    # Swept Magenta Shoulder Pauldron Flanges + Chrome Hydraulic Pistons
    for sx in (-1.0, 1.0):
        objs.append(add_tapered_frustum(
            f"Pauldron_{sx}",
            (sx * 0.34, 0.02, 0.36),
            (sx * 0.39, 0.03, 0.58),
            (0.16, 0.44),
            (0.11, 0.36),
            m["sent_magenta"],
            bevel=0.006,
        ))
        objs.append(add_chamfer_box(
            f"PauldronVent_{sx}",
            (sx * 0.35, -0.20, 0.44),
            (0.085, 0.034, 0.14),
            rot_deg(-10.0, sx * 12.0, 0.0),
            m["gunmetal"],
            bevel=0.0,
        ))
        # Chrome hydraulic neck tendon
        objs.append(add_tapered_curve_mesh(
            f"NeckPiston_{sx}",
            [Vector((sx * 0.22, -0.08, 0.36)), Vector((sx * 0.14, -0.02, 0.58))],
            [0.026, 0.022],
            m["chrome"],
            segs=7,
            cap_ends=True,
        ))
        # Plinth-to-shoulder hydraulic jack struts
        objs.append(add_tapered_curve_mesh(
            f"PlinthPiston_{sx}",
            [Vector((sx * 0.34, -0.18, 0.14)), Vector((sx * 0.31, -0.12, 0.36))],
            [0.022, 0.019],
            m["chrome"],
            segs=6,
            cap_ends=True,
        ))

    # 3. TOWERING SCULPTED SENTINEL MECHA HEAD (z = 0.54 .. 1.32)
    head_rot = rot_deg(-3.5, 0.0, 6.0)
    head_pivot = Vector((0.0, -0.01, 0.88))

    def _to_head(pt):
        return head_pivot + head_rot @ (Vector(pt) - head_pivot)

    def _head_box(name, local_c, size, mat, local_rot=None, bevel=0.005):
        rm = head_rot @ local_rot if local_rot is not None else head_rot
        return add_chamfer_box(name, _to_head(local_c), size, rm, mat, bevel=bevel)

    # 3a. Broad, Square-Jawed Classic Comic-Book Sentinel Helmet Cranium (lofted!)
    def _head_ring(z, rx, ry_front, ry_back, ch=0.26):
        cx = rx * (1.0 - ch)
        yf = -ry_front
        yb = +ry_back
        cy_f = -ry_front * (1.0 - ch)
        cy_b = +ry_back * (1.0 - ch)
        return [
            (-cx, yf, z), (+cx, yf, z),
            (+rx, cy_f, z), (+rx, cy_b, z),
            (+cx, yb, z), (-cx, yb, z),
            (-rx, cy_b, z), (-rx, cy_f, z),
        ]

    cranium_rings = [
        _head_ring(0.55, 0.190, 0.175, 0.185, 0.28),  # strong lower jaw base
        _head_ring(0.69, 0.240, 0.215, 0.235, 0.26),  # broad cheek / jaw
        _head_ring(0.86, 0.278, 0.232, 0.268, 0.24),  # wide temple / brow
        _head_ring(1.01, 0.282, 0.242, 0.276, 0.25),  # forehead visor ridge
        _head_ring(1.14, 0.246, 0.216, 0.250, 0.27),  # upper dome
        _head_ring(1.23, 0.172, 0.155, 0.182, 0.28),  # crown top
    ]
    xf_rings = [[_to_head(p) for p in ring] for ring in cranium_rings]
    objs.append(add_loft_rings("SentinelCranium", xf_rings, m["sent_purple"], smooth=False))

    # 3b. Sweeping Magenta Central Forehead Crest / Fin (z = 0.96 .. 1.32!)
    crest_pts = [
        (-0.250, 1.00),
        (-0.220, 1.24),
        (-0.080, 1.32),
        (+0.180, 1.26),
        (+0.252, 1.08),
        (+0.160, 1.00),
    ]
    bm_c = bmesh.new()
    w_half = 0.044
    lv = [bm_c.verts.new(_to_head(Vector((-w_half, py, pz)))) for py, pz in crest_pts]
    rv = [bm_c.verts.new(_to_head(Vector((+w_half, py, pz)))) for py, pz in crest_pts]
    bm_c.faces.new(list(reversed(lv)))
    bm_c.faces.new(rv)
    for i in range(len(crest_pts)):
        ni = (i + 1) % len(crest_pts)
        bm_c.faces.new((lv[i], lv[ni], rv[ni], rv[i]))
    bmesh.ops.recalc_face_normals(bm_c, faces=bm_c.faces)
    bmesh.ops.bevel(bm_c, geom=list(bm_c.edges), offset=0.005, segments=1, affect='EDGES', clamp_overlap=True)
    mesh_c = bpy.data.meshes.new("SentinelCrest")
    bm_c.to_mesh(mesh_c)
    bm_c.free()
    obj_c = bpy.data.objects.new("SentinelCrest", mesh_c)
    link_obj(obj_c)
    obj_c.data.materials.append(m["sent_magenta"])
    objs.append(obj_c)

    # Crown magenta side strips + brushed-titanium forehead temple vent accents
    for sx in (-1.0, 1.0):
        objs.append(_head_box(
            f"CrownStrip_{sx}",
            (sx * 0.148, -0.04, 1.155),
            (0.048, 0.34, 0.062),
            m["sent_magenta"],
            local_rot=rot_deg(-10.0, sx * -20.0, 0.0),
            bevel=0.0,
        ))
        objs.append(_head_box(
            f"TempleVent_{sx}",
            (sx * 0.145, -0.228, 1.085),
            (0.068, 0.024, 0.032),
            m["chrome"],
            local_rot=rot_deg(-14.0, sx * -10.0, sx * 12.0),
            bevel=0.0,
        ))

    # 3c. Heavy Chiseled Overhanging Brow Visor Hood (menacing V-scowl!)
    for sx in (-1.0, 1.0):
        objs.append(_head_box(
            f"BrowHood_{sx}",
            (sx * 0.125, -0.242, 0.985),
            (0.195, 0.115, 0.072),
            m["sent_purple"],
            local_rot=rot_deg(-12.0, sx * -14.0, sx * 15.0),
            bevel=0.004,
        ))
        objs.append(_head_box(
            f"BrowTrim_{sx}",
            (sx * 0.125, -0.258, 1.012),
            (0.175, 0.052, 0.026),
            m["sent_magenta"],
            local_rot=rot_deg(-12.0, sx * -14.0, sx * 15.0),
            bevel=0.0,
        ))

    # 3d. Deep Dark Eye Visor Recess + Broad Fierce Crimson-Yellow Optical Eyes!
    objs.append(_head_box("EyeSocketDark", (0.0, -0.228, 0.900), (0.37, 0.068, 0.098), m["charcoal"], bevel=0.0))
    objs.append(_head_box("NoseBridge", (0.0, -0.260, 0.870), (0.050, 0.078, 0.168), m["sent_magenta"], local_rot=rot_deg(12.0, 0.0, 0.0), bevel=0.003))

    for sx in (-1.0, 1.0):
        eye_rot = rot_deg(-4.0, sx * -13.0, sx * 12.0)
        objs.append(_head_box(
            f"EyeCrimson_{sx}",
            (sx * 0.106, -0.252, 0.908),
            (0.122, 0.036, 0.058),
            m["glow_red"],
            local_rot=eye_rot,
            bevel=0.0,
        ))
        objs.append(_head_box(
            f"EyeCore_{sx}",
            (sx * 0.106, -0.268, 0.908),
            (0.092, 0.018, 0.030),
            m["glow_eye"],
            local_rot=eye_rot,
            bevel=0.0,
        ))

    # 3e. Angled Armored Cheek Guards + Magenta Side Flanks
    for sx in (-1.0, 1.0):
        objs.append(_head_box(
            f"CheekGuard_{sx}",
            (sx * 0.188, -0.200, 0.765),
            (0.118, 0.158, 0.190),
            m["sent_purple"],
            local_rot=rot_deg(6.0, sx * 10.0, sx * 24.0),
            bevel=0.005,
        ))
        objs.append(_head_box(
            f"CheekAccent_{sx}",
            (sx * 0.240, -0.158, 0.785),
            (0.048, 0.138, 0.148),
            m["sent_magenta"],
            local_rot=rot_deg(4.0, sx * 8.0, sx * 20.0),
            bevel=0.0,
        ))

    # 3f. Recessed Mechanical Mouth Grille (Gleaming Chrome Louvers!) + Strong Chiseled Chin
    objs.append(_head_box("MouthCavity", (0.0, -0.222, 0.692), (0.215, 0.068, 0.138), m["charcoal"], bevel=0.0))
    for gz in (0.642, 0.675, 0.708, 0.741):
        objs.append(_head_box(f"GrilleBar_{gz:.3f}", (0.0, -0.252, gz), (0.185, 0.022, 0.018), m["chrome"], bevel=0.0))
    objs.append(_head_box("GrilleCenter", (0.0, -0.254, 0.692), (0.022, 0.026, 0.128), m["gunmetal"], bevel=0.0))
    objs.append(_head_box("ChinPlate", (0.0, -0.230, 0.584), (0.205, 0.118, 0.088), m["sent_magenta"], local_rot=rot_deg(-14.0, 0.0, 0.0), bevel=0.005))

    # 3g. Iconic Sentinel Cylindrical Ear Sensor Pods
    for sx in (-1.0, 1.0):
        ear_rm = head_rot @ rot_deg(0.0, 90.0, 0.0)
        objs.append(add_chamfer_cyl(f"EarPod_{sx}", _to_head((sx * 0.288, 0.01, 0.878)), 0.094, 0.084, 0.095, ear_rm, m["sent_magenta"], segs=10, bevel=0.0))
        objs.append(add_chamfer_cyl(f"EarHub_{sx}", _to_head((sx * 0.332, 0.01, 0.878)), 0.056, 0.050, 0.036, ear_rm, m["chrome"], segs=8, bevel=0.0))
        objs.append(add_chamfer_cyl(f"EarGlow_{sx}", _to_head((sx * 0.350, 0.01, 0.878)), 0.026, 0.026, 0.016, ear_rm, m["glow_red"], segs=8, bevel=0.0))

    validate_and_export_terrain("terrain_danger_block_a", objs, MODELS_DIR, MOBILE_DIR, kind='block', mobile_target_tris=280)


def build_danger_block_b():
    """
    Danger Room Laser-Turret Emitter Tower (z = 0.00 .. 1.35)
    Armored cylindrical steel combat-training column with cooling fins, bold yellow-black warning collar,
    rotating turret head, twin crimson laser-emitter barrels, and glowing red targeting sensor core!
    """
    clear_scene()
    m = make_danger_mats()
    objs = []

    # 1. Heavy Armored Stabilizer Base & 4 Buttress Feet (z = 0.00 .. 0.24)
    objs.append(add_chamfer_cyl("BaseRing", (0.0, 0.0, 0.045), 0.38, 0.35, 0.09, None, m["gunmetal"], segs=12, bevel=0.004))
    objs.append(add_chamfer_cyl("BaseCone", (0.0, 0.0, 0.16), 0.31, 0.23, 0.15, None, m["steel_mid"], segs=12, bevel=0.0))

    for i in range(4):
        ang = 45.0 + i * 90.0
        rm = rot_deg(0.0, 0.0, ang)
        objs.append(add_chamfer_box(f"FootStrut_{i}", rm @ Vector((0.31, 0.0, 0.085)), (0.24, 0.11, 0.17), rm, m["gunmetal"], bevel=0.004))
        objs.append(add_chamfer_box(f"FootToe_{i}", rm @ Vector((0.39, 0.0, 0.036)), (0.10, 0.13, 0.072), rm, m["hazard_y"], bevel=0.0))

    # 2. Armored Cylindrical Combat Column + 6 Vertical Cooling Fins + Crimson Energy Coils (z = 0.23 .. 0.78)
    objs.append(add_chamfer_cyl("TowerShaft", (0.0, 0.0, 0.505), 0.205, 0.195, 0.55, None, m["titanium"], segs=12, bevel=0.0))
    # Crimson laser-capacitor rings recessed behind the dark radiator cooling fins (better contrast vs yellow collar!)
    for cz in (0.37, 0.54):
        objs.append(add_chamfer_cyl(f"CoreBand_{cz:.2f}", (0.0, 0.0, cz), 0.214, 0.214, 0.044, None, m["glow_red"], segs=12, bevel=0.0))

    for fi in range(6):
        ang = fi * 60.0 + 30.0
        rm = rot_deg(0.0, 0.0, ang)
        objs.append(add_chamfer_box(f"CoolFin_{fi}", rm @ Vector((0.235, 0.0, 0.475)), (0.115, 0.036, 0.43), rm, m["gunmetal"], bevel=0.0))
        objs.append(add_chamfer_box(f"CoolFinTrim_{fi}", rm @ Vector((0.292, 0.0, 0.475)), (0.018, 0.022, 0.35), rm, m["chrome"], bevel=0.0))

    # 3. Single Unmistakable Bold Yellow-Black Warning Collar (z = 0.72 .. 0.84)
    objs.append(add_chamfer_cyl("WarnCollarBase", (0.0, 0.0, 0.78), 0.245, 0.245, 0.125, None, m["charcoal"], segs=12, bevel=0.0))
    for wi in range(8):
        ang = wi * 45.0
        rm = rot_deg(0.0, 0.0, ang)
        objs.append(add_chamfer_box(f"WarnTile_{wi}", rm @ Vector((0.248, 0.0, 0.78)), (0.028, 0.088, 0.096), rm, m["hazard_y"], bevel=0.0))

    # 4. Rotating Armored Turret Head & Twin Crimson Laser-Emitter Barrels (z = 0.84 .. 1.35)
    turret_yaw = 16.0
    trm = rot_deg(0.0, 0.0, turret_yaw)
    t_orig = Vector((0.0, 0.0, 1.00))

    def _tpos(local_pt):
        return t_orig + trm @ Vector(local_pt)

    objs.append(add_chamfer_cyl("SwivelRing", (0.0, 0.0, 0.865), 0.19, 0.19, 0.055, None, m["chrome"], segs=10, bevel=0.0))
    objs.append(add_chamfer_box("TurretCore", _tpos((0.0, 0.02, 0.00)), (0.40, 0.40, 0.26), trm, m["steel_mid"], bevel=0.007))
    objs.append(add_tapered_frustum(
        "TurretCap",
        (0.0, 0.02, 1.12),
        (0.0, 0.04, 1.22),
        (0.38, 0.38),
        (0.26, 0.28),
        m["titanium"],
        rot_mat3=trm,
        bevel=0.005,
    ))
    objs.append(add_chamfer_box("TurretPack", _tpos((0.0, 0.22, 0.01)), (0.30, 0.10, 0.20), trm, m["gunmetal"], bevel=0.0))
    objs.append(add_chamfer_box("TurretPackGlow", _tpos((0.0, 0.272, 0.01)), (0.20, 0.018, 0.08), trm, m["glow_red"], bevel=0.0))

    # Central Glowing Red Targeting Sensor Core
    sens_rm = trm @ rot_deg(90.0, 0.0, 0.0)
    objs.append(add_chamfer_cyl("SensorBezel", _tpos((0.0, -0.195, 0.01)), 0.095, 0.084, 0.06, sens_rm, m["gunmetal"], segs=10, bevel=0.0))
    objs.append(add_chamfer_cyl("SensorLens", _tpos((0.0, -0.222, 0.01)), 0.068, 0.064, 0.024, sens_rm, m["glow_red"], segs=10, bevel=0.0))
    objs.append(add_chamfer_cyl("SensorPupil", _tpos((0.0, -0.234, 0.01)), 0.028, 0.028, 0.014, sens_rm, m["glow_eye"], segs=8, bevel=0.0))

    # Twin Protruding Crimson Laser-Emitter Barrels (tightly within Y >= -0.44!)
    for sx in (-1.0, 1.0):
        bx = sx * 0.225
        objs.append(add_chamfer_box(f"GunPod_{sx}", _tpos((bx, -0.01, -0.01)), (0.11, 0.27, 0.16), trm, m["gunmetal"], bevel=0.004))
        objs.append(add_chamfer_box(f"GunStripe_{sx}", _tpos((sx * 0.280, -0.01, 0.02)), (0.014, 0.17, 0.042), trm, m["hazard_y"], bevel=0.0))
        objs.append(add_chamfer_cyl(f"LaserBarrel_{sx}", _tpos((bx, -0.23, -0.01)), 0.040, 0.034, 0.25, sens_rm, m["titanium"], segs=10, bevel=0.0))
        for ry in (-0.19, -0.285):
            objs.append(add_chamfer_cyl(f"LaserRing_{sx}_{ry:.2f}", _tpos((bx, ry, -0.01)), 0.050, 0.050, 0.028, sens_rm, m["glow_red"], segs=10, bevel=0.0))
        objs.append(add_chamfer_cyl(f"LaserMuzzle_{sx}", _tpos((bx, -0.362, -0.01)), 0.046, 0.038, 0.038, sens_rm, m["gunmetal"], segs=10, bevel=0.0))
        objs.append(add_chamfer_cyl(f"LaserTip_{sx}", _tpos((bx, -0.384, -0.01)), 0.026, 0.026, 0.018, sens_rm, m["glow_eye"], segs=8, bevel=0.0))

    # Top Targeting Beacon Dome & Dual Sensor Antennae (max Z = 1.35!)
    objs.append(add_chamfer_cyl("TopBeaconBase", _tpos((0.0, 0.03, 0.23)), 0.068, 0.055, 0.04, trm, m["gunmetal"], segs=10, bevel=0.0))
    objs.append(add_chamfer_cyl("TopBeaconGlow", _tpos((0.0, 0.03, 0.268)), 0.042, 0.032, 0.042, trm, m["glow_red"], segs=8, bevel=0.0))
    objs.append(add_chamfer_cyl("AntennaTall", _tpos((-0.11, 0.11, 0.265)), 0.014, 0.007, 0.165, trm, m["chrome"], segs=6, bevel=0.0))
    objs.append(add_chamfer_cyl("AntennaTip", _tpos((-0.11, 0.11, 0.342)), 0.017, 0.017, 0.018, trm, m["glow_amber"], segs=6, bevel=0.0))
    objs.append(add_chamfer_cyl("AntennaShort", _tpos((+0.10, 0.12, 0.242)), 0.012, 0.007, 0.115, trm, m["chrome"], segs=6, bevel=0.0))

    validate_and_export_terrain("terrain_danger_block_b", objs, MODELS_DIR, MOBILE_DIR, kind='block', mobile_target_tris=270)


def build_danger_hind():
    """
    Holographic Target Barriers & Training Pylons (z = 0.00 .. 0.30)
    Low perimeter Danger Room simulator cover: angled translucent crimson/amber hard-light
    chevron shield projectors on steel emitters, metallic grate bumper, and yellow-striped cones!
    """
    clear_scene()
    m = make_danger_mats()
    objs = []

    def _add_holo_barrier(tag, center_xy, yaw_deg, holo_mat, chevron_mat):
        cx, cy = center_xy
        rm = rot_deg(0.0, 0.0, yaw_deg)
        objs.append(add_chamfer_box(f"{tag}_Base", (cx, cy, 0.032), (0.38, 0.13, 0.064), rm, m["gunmetal"], bevel=0.004))
        objs.append(add_chamfer_box(f"{tag}_Slot", Vector((cx, cy, 0.068)), (0.31, 0.038, 0.016), rm, chevron_mat, bevel=0.0))
        for sx in (-1.0, 1.0):
            p = Vector((cx, cy, 0.11)) + rm @ Vector((sx * 0.165, 0.0, 0.0))
            objs.append(add_chamfer_box(f"{tag}_Post_{sx}", p, (0.048, 0.088, 0.125), rm @ rot_deg(-12.0, 0.0, 0.0), m["titanium"], bevel=0.0))
            pb = Vector((cx, cy, 0.035)) + rm @ Vector((sx * 0.192, 0.0, 0.0))
            objs.append(add_chamfer_box(f"{tag}_Haz_{sx}", pb, (0.016, 0.095, 0.044), rm, m["hazard_y"], bevel=0.0))

        shield_rm = rm @ rot_deg(-14.0, 0.0, 0.0)
        p_sh = Vector((cx, cy, 0.185)) + rm @ Vector((0.0, 0.022, 0.0))
        objs.append(add_chamfer_box(f"{tag}_HoloPane", p_sh, (0.30, 0.018, 0.215), shield_rm, holo_mat, bevel=0.0))
        for sx in (-1.0, 1.0):
            p_chev = p_sh + shield_rm @ Vector((sx * 0.056, -0.011, 0.015))
            objs.append(add_chamfer_box(
                f"{tag}_Chev_{sx}",
                p_chev,
                (0.115, 0.008, 0.028),
                shield_rm @ rot_deg(0.0, sx * -26.0, 0.0),
                chevron_mat,
                bevel=0.0,
            ))
        p_top = p_sh + shield_rm @ Vector((0.0, 0.0, 0.105))
        objs.append(add_chamfer_box(f"{tag}_TopRim", p_top, (0.305, 0.024, 0.014), shield_rm, chevron_mat, bevel=0.0))

    _add_holo_barrier("HoloA", (-0.19, -0.27), -18.0, m["holo_red"], m["glow_amber"])
    _add_holo_barrier("HoloB", (+0.19, +0.26), 158.0, m["holo_amber"], m["glow_red"])

    # Low Metallic Grate Bumper Barricade at back-left
    g_rm = rot_deg(0.0, 0.0, 52.0)
    g_pos = Vector((-0.30, +0.16, 0.0))
    objs.append(add_chamfer_box("GrateBase", g_pos + Vector((0, 0, 0.028)), (0.28, 0.14, 0.056), g_rm, m["gunmetal"], bevel=0.004))
    objs.append(add_chamfer_box("GrateSlope", g_pos + g_rm @ Vector((0.0, 0.0, 0.105)), (0.26, 0.032, 0.145), g_rm @ rot_deg(24.0, 0.0, 0.0), m["titanium"], bevel=0.0))
    for gz in (0.075, 0.112, 0.148):
        objs.append(add_chamfer_box(
            f"GrateSlot_{gz:.3f}",
            g_pos + g_rm @ Vector((0.0, -0.022 + (gz - 0.075) * 0.42, gz)),
            (0.21, 0.016, 0.016),
            g_rm @ rot_deg(24.0, 0.0, 0.0),
            m["charcoal"],
            bevel=0.0,
        ))
    objs.append(add_chamfer_box("GrateTrim", g_pos + g_rm @ Vector((0.0, 0.028, 0.178)), (0.265, 0.036, 0.024), g_rm, m["hazard_y"], bevel=0.0))

    # Two Yellow-Striped Tactical Training Cones / Pylons
    for pi, (px, py, h) in enumerate(((+0.30, -0.22, 0.25), (-0.08, +0.34, 0.22))):
        objs.append(add_chamfer_cyl(f"PylonBase_{pi}", (px, py, 0.018), 0.088, 0.082, 0.036, None, m["charcoal"], segs=6, bevel=0.0))
        objs.append(add_chamfer_cyl(f"PylonBody_{pi}", (px, py, 0.036 + h * 0.45), 0.064, 0.024, h * 0.90, None, m["hazard_y"], segs=8, bevel=0.0))
        objs.append(add_chamfer_cyl(f"PylonBand_{pi}", (px, py, 0.036 + h * 0.46), 0.050, 0.042, 0.044, None, m["charcoal"], segs=8, bevel=0.0))
        objs.append(add_chamfer_cyl(f"PylonTip_{pi}", (px, py, 0.036 + h * 0.94), 0.022, 0.016, 0.026, None, m["glow_red"], segs=8, bevel=0.0))

    validate_and_export_terrain("terrain_danger_hind", objs, MODELS_DIR, MOBILE_DIR, kind='hind', mobile_target_tris=190)


# ===========================================================================
# MAP 10 — TITAN WASTELAND (titan_crater)
# ===========================================================================

def build_titan_elev():
    """
    Shattered Alien Basalt & Molten-Vein Mesa
    - Grounded at z = 0.000, strictly within [-0.490, +0.490] (ZERO XY clamping!)
    - Flat walkable alien basalt plateau top deck at EXACT z = 0.440
    - Stepped fractured volcanic strata cliffs in rust-orange, terracotta, & charcoal with
      narrow jagged glowing magma-orange fissure cracks carving through the basalt!
    """
    clear_scene()
    m = make_titan_mats()
    objs = []

    # 1. Deep Volcanic Charcoal Base Tier (z = 0.00 .. 0.165) — solid full-width rock foundation!
    objs.append(add_extruded_poly(
        "MesaBaseStrata",
        jitter_poly_pts(0.482, 0.482, n_pts=12, seed=101, jitter=0.038, clamp_xy=0.488),
        0.00,
        0.165,
        m["charcoal"],
        bevel=0.006,
    ))

    # 2. Inner Recessed Glowing Magma Core (tucked cleanly behind cliff basalt, glowing ONLY through top cracks!)
    objs.append(add_extruded_poly(
        "MesaMagmaCore",
        oct_pts(0.365, 0.365, chamfer=0.22),
        0.24,
        0.431,  # Strictly 0.009 BELOW the flat z=0.440 deck!
        m["magma"],
        bevel=0.0,
    ))

    # 3. Stepped Mid-Strata Fractured Basalt Shelves wrapping the entire perimeter (z = 0.14 .. 0.36)
    # Using solid full-width geological rock ledges so cliffs look layered & rocky (never a big orange box!)
    objs.append(add_extruded_poly(
        "MesaMidStrataA",
        jitter_poly_pts(0.468, 0.468, n_pts=12, seed=205, jitter=0.048, clamp_xy=0.486),
        0.145,
        0.265,
        m["rust"],
        bevel=0.006,
    ))
    objs.append(add_extruded_poly(
        "MesaMidStrataB",
        jitter_poly_pts(0.478, 0.478, n_pts=12, seed=307, jitter=0.044, clamp_xy=0.488),
        0.250,
        0.360,
        m["ash"],
        bevel=0.006,
    ))

    # 4. Rugged Perimeter Basalt Buttress Crags strictly clamped inside [-0.488, +0.488] and z <= 0.434!
    crag_specs = [
        ((-0.40, -0.39, 0.18), (0.11, 0.11, 0.22), m["charcoal"], 11),
        ((+0.39, -0.40, 0.19), (0.12, 0.10, 0.23), m["rust"], 12),
        ((+0.40, +0.39, 0.18), (0.11, 0.12, 0.22), m["charcoal"], 13),
        ((-0.39, +0.40, 0.19), (0.12, 0.11, 0.23), m["rust"], 14),
        ((-0.14, -0.43, 0.16), (0.15, 0.070, 0.19), m["ochre"], 15),
        ((+0.16, -0.43, 0.14), (0.14, 0.070, 0.17), m["ash"], 16),
        ((-0.43, -0.04, 0.17), (0.070, 0.16, 0.20), m["ochre"], 17),
        ((+0.43, +0.06, 0.17), (0.070, 0.16, 0.20), m["rust"], 18),
        ((-0.05, +0.43, 0.17), (0.16, 0.070, 0.20), m["rust"], 19),
    ]
    for ci, (pos, rad, mat, sd) in enumerate(crag_specs):
        objs.append(add_chiseled_rock(
            f"CliffCrag_{ci}", pos, rad, mat,
            seed=sd, flat_top_z=0.432, clamp_xy=0.488, subdivisions=1,
        ))

    # 5. Narrow Dramatic Jagged Molten-Orange Magma Fissure Veins carving up all 4 cliff faces!
    for fi, yaw in enumerate((0.0, 90.0, 180.0, 270.0)):
        rm = rot_deg(0.0, 0.0, yaw)
        pts = [
            rm @ Vector((-0.09, -0.474, 0.06)),
            rm @ Vector((-0.02, -0.476, 0.18)),
            rm @ Vector((+0.06, -0.474, 0.29)),
            rm @ Vector((+0.01, -0.474, 0.41)),
        ]
        objs.append(add_tapered_curve_mesh(
            f"CliffMagmaVein_{fi}",
            pts,
            [0.013, 0.018, 0.016, 0.012],
            m["amber_rift"] if fi % 2 == 0 else m["magma"],
            segs=5,
            cap_ends=True,
        ))
        # Subtle horizontal magma seam peeking between mid basalt strata
        objs.append(add_tapered_curve_mesh(
            f"StrataMagmaSeam_{fi}",
            [rm @ Vector((-0.26, -0.466, 0.252)), rm @ Vector((+0.02, -0.472, 0.262)), rm @ Vector((+0.28, -0.466, 0.248))],
            [0.009, 0.013, 0.009],
            m["magma"],
            segs=5,
            cap_ends=True,
        ))

    # 6. EXACT FLAT WALKABLE ALIEN BASALT TOP SLABS (z = 0.35 .. EXACT 0.440!)
    # Three interlocking fractured polygonal slabs spanning [-0.488, +0.488] separated by narrow
    # jagged fissures where the recessed fiery-amber lava crack glows cleanly underneath!
    slab_nw = [
        (-0.488, -0.488),
        (-0.08, -0.488),
        (-0.03, -0.14),
        (+0.06, +0.04),
        (-0.14, +0.16),
        (-0.488, +0.18),
    ]
    slab_ne = [
        (-0.488, +0.215),
        (-0.12, +0.195),
        (+0.09, +0.07),
        (+0.22, +0.16),
        (+0.488, +0.08),
        (+0.488, +0.488),
        (-0.488, +0.488),
    ]
    slab_se = [
        (-0.045, -0.488),
        (+0.488, -0.488),
        (+0.488, +0.045),
        (+0.22, +0.125),
        (+0.10, +0.035),
        (+0.005, -0.14),
    ]
    objs.append(add_extruded_poly("DeckSlab_NW", slab_nw, 0.35, ELEV_TOP_Z, m["rust"], bevel=0.004))
    objs.append(add_extruded_poly("DeckSlab_NE", slab_ne, 0.35, ELEV_TOP_Z, m["ochre"], bevel=0.004))
    objs.append(add_extruded_poly("DeckSlab_SE", slab_se, 0.35, ELEV_TOP_Z, m["charcoal"], bevel=0.004))

    # Recessed glowing fiery-amber fissure core strictly BELOW z = 0.440 (top max = 0.428 + 0.009 = 0.437!)
    objs.append(add_tapered_curve_mesh(
        "TopCrackGlow",
        [Vector((-0.38, +0.195, 0.428)), Vector((-0.12, +0.175, 0.429)), Vector((+0.08, +0.055, 0.429)), Vector((+0.40, +0.065, 0.428))],
        [0.007, 0.009, 0.010, 0.007],
        m["amber_rift"],
        segs=5,
        cap_ends=True,
    ))
    objs.append(add_tapered_curve_mesh(
        "TopCrackBranch",
        [Vector((+0.07, +0.05, 0.429)), Vector((-0.015, -0.14, 0.428)), Vector((-0.062, -0.40, 0.428))],
        [0.009, 0.008, 0.007],
        m["amber_rift"],
        segs=5,
        cap_ends=True,
    ))

    validate_and_export_terrain("terrain_titan_elev", objs, MODELS_DIR, MOBILE_DIR, kind='elev', mobile_target_tris=220)


def build_titan_block_a():
    """
    Crashed Alien Q-Ship Hull Rib & Engine Fin (z = 0.00 .. 1.18)
    Dramatic sweeping dark-gunmetal & weathered-bronze alien starship crescent rib jammed at a
    violent diagonal slant into a scorched alien basalt crater mound, centered cleanly across
    the tile (ZERO XY clamping, Z min = 0.000!) with ribbed armor plating, swept engine fin,
    and blazing fiery-orange plasma engine embers!
    """
    clear_scene()
    m = make_titan_mats()
    objs = []

    # 1. Scorched Alien Rock Impact Crater Mound (z = 0.00 .. 0.30, strictly inside ±0.44!)
    objs.append(add_extruded_poly(
        "CraterSlab",
        jitter_poly_pts(0.430, 0.405, n_pts=10, seed=404, jitter=0.065, clamp_xy=0.450),
        0.00,
        0.080,
        m["charcoal"],
        bevel=0.005,
    ))
    mound_rocks = [
        ((-0.26, -0.18, 0.09), (0.18, 0.16, 0.14), m["rust"], 21),
        ((+0.25, +0.20, 0.13), (0.19, 0.18, 0.21), m["ash"], 22),
        ((+0.28, -0.16, 0.10), (0.15, 0.15, 0.16), m["charcoal"], 23),
        ((-0.22, +0.22, 0.12), (0.17, 0.16, 0.19), m["ochre"], 24),
        ((+0.02, +0.25, 0.14), (0.19, 0.14, 0.22), m["rust"], 25),
        ((-0.04, -0.25, 0.08), (0.16, 0.13, 0.12), m["ochre"], 26),
    ]
    for ri, (pos, rad, mat, sd) in enumerate(mound_rocks):
        objs.append(add_chiseled_rock(f"CraterRock_{ri}", pos, rad, mat, seed=sd, clamp_xy=0.448, subdivisions=1))

    # Molten crater blast scorch glow pool around the buried hull impact zone!
    objs.append(add_extruded_poly(
        "ImpactGlowPool",
        jitter_poly_pts(0.22, 0.18, n_pts=8, seed=409, jitter=0.14, clamp_xy=0.35),
        0.055,
        0.105,
        m["magma"],
        offset=(-0.03, -0.06, 0.0),
        bevel=0.003,
    ))

    # 2. Centered Sweeping Curved Alien Q-Ship Hull Arch/Crescent (z = 0.04 .. 1.18!)
    # Sweeps gracefully from buried lower-left (-0.15, -0.05, 0.04) arcing boldly UP and curving
    # across the tile center toward upper-right (+0.26, +0.06, 1.16) like Thanos's broken Q-Ship ring!
    n_seg = 9
    spine_pts = []
    for i in range(n_seg + 1):
        t = i / float(n_seg)
        px = -0.15 + 0.16 * math.sin(t * math.pi * 0.65) + 0.34 * (t ** 1.45) - 0.10 * math.sin(t * math.pi)
        py = -0.05 + 0.11 * t - 0.05 * math.sin(t * math.pi)
        pz = 0.04 + 1.08 * math.sin(t * math.pi * 0.50)
        spine_pts.append(Vector((px, py, pz)))

    spine_tans = []
    for i in range(len(spine_pts)):
        if i == 0:
            tan = (spine_pts[1] - spine_pts[0]).normalized()
        elif i == len(spine_pts) - 1:
            tan = (spine_pts[-1] - spine_pts[-2]).normalized()
        else:
            tan = (spine_pts[i + 1] - spine_pts[i - 1]).normalized()
        spine_tans.append(tan)

    hull_rings = []
    frames = []
    for i, (pt, tan) in enumerate(zip(spine_pts, spine_tans)):
        t = i / float(n_seg)
        w_side = 0.150 * (1.0 - 0.46 * (t ** 1.2))
        w_rad = 0.175 * (1.0 - 0.50 * (t ** 1.3))
        # tan x +Y points strictly OUTWARD UPPER-LEFT (-X, +Z) -> outer convex dorsal spine!
        # -rad_v points strictly INWARD LOWER-RIGHT (+X, -Z) -> concave plasma engine belly!
        side_v = Vector((0.0, 1.0, 0.0))
        rad_v = tan.cross(side_v).normalized()
        side_v = rad_v.cross(tan).normalized()
        frames.append((pt, tan, rad_v, side_v, w_rad, w_side))

        prof = [
            (+1.00 * w_rad,  0.00 * w_side),  # sharp outer convex dorsal spine
            (+0.45 * w_rad, +0.92 * w_side),  # rear bevel
            (-0.65 * w_rad, +0.78 * w_side),  # rear inner flank
            (-0.92 * w_rad,  0.00 * w_side),  # recessed concave inner engine keel
            (-0.65 * w_rad, -0.78 * w_side),  # front inner flank
            (+0.45 * w_rad, -0.92 * w_side),  # front outer bevel
        ]
        hull_rings.append([pt + rad_v * pr + side_v * ps for pr, ps in prof])

    objs.append(add_loft_rings("QShipHullSpine", hull_rings, m["q_metal"], smooth=False, clamp_z_min=0.0))

    # 3. Bold Weathered-Bronze Ribbed Alien Hull Plating Bands wrapping the curved arch!
    for idx in (1, 2, 3, 5, 6, 7):
        pt, tan, rad_v, side_v, w_rad, w_side = frames[idx]
        rm_rib = Matrix((rad_v, side_v, tan)).transposed()
        objs.append(add_chamfer_box(
            f"HullBronzeRib_{idx}",
            pt + rad_v * (0.04 * w_rad),
            (w_rad * 2.12, w_side * 2.10, 0.056),
            rm_rib,
            m["q_bronze"],
            bevel=0.004,
            clamp_z_min=0.0,
        ))

    # 4. Swept Alien Engine Stabilizer Dorsal Fin projecting proudly off the OUTER CONVEX LEFT SPINE!
    p_f0, _, r_f0, s_f0, wr0, _ = frames[2]
    p_f1, _, r_f1, s_f1, wr1, _ = frames[5]
    p_f2, _, r_f2, s_f2, wr2, _ = frames[8]
    fin_poly = [
        p_f0 + r_f0 * (wr0 * 0.45),
        p_f0 + r_f0 * (wr0 * 1.48) + Vector((0.0, 0.0, 0.05)),
        p_f1 + r_f1 * (wr1 * 1.95) + Vector((0.0, 0.0, 0.12)),
        p_f2 + r_f2 * (wr2 * 1.65) + Vector((0.0, 0.0, 0.07)),
        p_f2 + r_f2 * (wr2 * 0.35),
    ]
    fin_poly = [Vector((max(-0.44, min(0.43, p.x)), max(-0.40, min(0.40, p.y)), max(0.08, min(1.18, p.z)))) for p in fin_poly]
    bm_f = bmesh.new()
    thick = 0.030
    fv_l = [bm_f.verts.new(p - s_f1 * thick) for p in fin_poly]
    fv_r = [bm_f.verts.new(p + s_f1 * thick) for p in fin_poly]
    bm_f.faces.new(list(reversed(fv_l)))
    bm_f.faces.new(fv_r)
    for i in range(len(fin_poly)):
        ni = (i + 1) % len(fin_poly)
        bm_f.faces.new((fv_l[i], fv_l[ni], fv_r[ni], fv_r[i]))
    bmesh.ops.recalc_face_normals(bm_f, faces=bm_f.faces)
    bmesh.ops.bevel(bm_f, geom=list(bm_f.edges), offset=0.004, segments=1, affect='EDGES', clamp_overlap=True)
    mf = bpy.data.meshes.new("QShipDorsalFin")
    bm_f.to_mesh(mf)
    bm_f.free()
    of = bpy.data.objects.new("QShipDorsalFin", mf)
    link_obj(of)
    of.data.materials.append(m["q_steel"])
    objs.append(of)

    objs.append(add_tapered_curve_mesh(
        "FinBronzeEdge",
        [fin_poly[1], fin_poly[2], fin_poly[3]],
        [0.020, 0.025, 0.016],
        m["q_bronze"],
        segs=6,
        cap_ends=True,
    ))

    # 5. Blazing Fiery-Orange Plasma Engine Turbine & Exposed Embers along the CONCAVE INNER BELLY!
    eng_pts = [frames[i][0] - frames[i][2] * (frames[i][4] * 0.78) - frames[i][3] * (frames[i][5] * 0.30) for i in range(1, 8)]
    objs.append(add_tapered_curve_mesh(
        "PlasmaConduit",
        eng_pts,
        [0.046, 0.056, 0.064, 0.058, 0.048, 0.038, 0.026],
        m["magma"],
        segs=7,
        cap_ends=True,
    ))
    for idx in (2, 4, 6):
        pt, tan, rad_v, side_v, w_rad, w_side = frames[idx]
        rm_e = Matrix((rad_v, side_v, tan)).transposed()
        e_pos = pt - rad_v * (w_rad * 0.88) - side_v * (w_side * 0.30)
        objs.append(add_chamfer_box(
            f"EngineEmber_{idx}",
            e_pos,
            (0.068, 0.090, 0.076),
            rm_e,
            m["amber_rift"],
            bevel=0.0,
        ))

    # 6. Counterbalancing Jagged Torn Hull Spars & Steel Rib Shrapnel on the right crater flank!
    objs.append(add_tapered_frustum(
        "TornSparA",
        (+0.18, -0.14, 0.04),
        (+0.36, -0.24, 0.58),
        (0.14, 0.09),
        (0.038, 0.028),
        m["q_metal"],
        bevel=0.004,
        clamp_z_min=0.0,
    ))
    objs.append(add_tapered_frustum(
        "TornSparB",
        (+0.16, +0.14, 0.05),
        (+0.38, +0.20, 0.46),
        (0.12, 0.08),
        (0.034, 0.028),
        m["q_bronze"],
        bevel=0.003,
        clamp_z_min=0.0,
    ))

    validate_and_export_terrain("terrain_titan_block_a", objs, MODELS_DIR, MOBILE_DIR, kind='block', mobile_target_tris=280)


def build_titan_block_b():
    """
    Gravity-Shattered Alien Monolith Spire (z = 0.00 .. 1.39)
    Weathered ancient charcoal-and-rust Titan temple obelisk cracked sharply near the middle
    with a crisp open glowing fiery-amber gravity-rift split, floating basalt chips, and a
    dramatically canted floating upper stone crown!
    """
    clear_scene()
    m = make_titan_mats()
    objs = []

    # 1. Stepped Ancient Titan Temple Plinth & Fallen Basalt Rubble (z = 0.00 .. 0.22)
    objs.append(add_extruded_poly("TempleBaseA", oct_pts(0.42, 0.42, chamfer=0.28), 0.00, 0.105, m["charcoal"], bevel=0.006))
    objs.append(add_extruded_poly("TempleBaseB", oct_pts(0.34, 0.34, chamfer=0.28), 0.100, 0.205, m["rust"], bevel=0.005))
    for i in range(4):
        rm = rot_deg(0.0, 0.0, i * 90.0 + 45.0)
        objs.append(add_chamfer_box(f"PlinthGlow_{i}", rm @ Vector((0.30, 0.0, 0.108)), (0.11, 0.030, 0.022), rm, m["magma"], bevel=0.0))

    objs.append(add_chiseled_rock("BaseRubbleA", (-0.31, -0.25, 0.08), (0.12, 0.11, 0.11), m["ash"], seed=31, clamp_xy=0.45, subdivisions=1))
    objs.append(add_chiseled_rock("BaseRubbleB", (+0.32, -0.22, 0.07), (0.11, 0.10, 0.095), m["ochre"], seed=32, clamp_xy=0.45, subdivisions=1))
    objs.append(add_chiseled_rock("BaseRubbleC", (+0.26, +0.30, 0.09), (0.13, 0.12, 0.12), m["charcoal"], seed=33, clamp_xy=0.45, subdivisions=1))

    # 2. Lower Cracked Ancient Obelisk Shaft (z = 0.20 .. 0.69 with sharp diagonal fracture!)
    fracture_slope = (0.36, -0.14)
    objs.append(add_slanted_oct_column(
        "MonolithLower",
        0.255, 0.255, 0.202, 0.202,
        0.20, 0.68,
        m["charcoal"],
        slope_bot=(0.0, 0.0),
        slope_top=fracture_slope,
        chamfer=0.26,
        bevel=0.005,
    ))
    for i in range(4):
        rm = rot_deg(0.0, 0.0, i * 90.0)
        objs.append(add_chamfer_box(f"LowerRelief_{i}", rm @ Vector((0.0, -0.222, 0.42)), (0.165, 0.032, 0.32), rm, m["rust"], bevel=0.0))
        objs.append(add_chamfer_box(f"LowerGlyph_{i}", rm @ Vector((0.0, -0.242, 0.42)), (0.040, 0.016, 0.22), rm, m["ochre"], bevel=0.0))

    # 3. Crisp Open Fiery-Amber Gravity-Rift Energy Split (z = 0.66 .. 0.96!)
    # Slim luminous fracture crust on lower sheared edge + sleek crystalline energy bridge + floating chips!
    objs.append(add_slanted_oct_column(
        "LowerSplitGlow",
        0.192, 0.192, 0.184, 0.184,
        0.672, 0.702,
        m["magma"],
        slope_bot=fracture_slope,
        slope_top=fracture_slope,
        chamfer=0.26,
        bevel=0.0,
    ))
    # Narrow blazing crystalline plasma needle bridging the open gravity split!
    objs.append(add_prism_shard("RiftCoreUp", (0.01, -0.01, 0.68), 0.072, 0.27, rot_deg(5.0, 10.0, 15.0), m["amber_rift"], sides=6, tip_ratio=0.38))
    objs.append(add_prism_shard("RiftCoreDown", (0.025, 0.00, 0.95), 0.068, 0.26, rot_deg(174.0, -9.0, 25.0), m["magma"], sides=6, tip_ratio=0.38))

    # 3 sleek swirling fiery-amber gravity-rift energy arcs suspending the floating stone crown!
    for ai, ang_deg in enumerate((25.0, 145.0, 265.0)):
        a = math.radians(ang_deg)
        ca, sa = math.cos(a), math.sin(a)
        p0 = Vector((ca * 0.14, sa * 0.14, 0.66 + fracture_slope[0] * ca * 0.14))
        p1 = Vector((ca * 0.23, sa * 0.23, 0.81))
        p2 = Vector((ca * 0.15 + 0.045, sa * 0.15 - 0.02, 0.94 + fracture_slope[0] * ca * 0.14))
        objs.append(add_tapered_curve_mesh(
            f"GravityArc_{ai}",
            [p0, p1, p2],
            [0.014, 0.019, 0.013],
            m["amber_rift"],
            segs=5,
            cap_ends=True,
        ))

    # 4 levitating basalt chips orbiting the open gravity-rift split!
    float_shards = [
        ((-0.26, -0.15, 0.82), (0.056, 0.046, 0.040), m["rust"], 41),
        ((+0.27, -0.12, 0.90), (0.052, 0.044, 0.052), m["ochre"], 42),
        ((-0.14, +0.25, 0.87), (0.048, 0.050, 0.038), m["charcoal"], 43),
        ((+0.12, -0.25, 0.77), (0.042, 0.038, 0.034), m["rust"], 44),
    ]
    for fi, (pos, rad, mat, sd) in enumerate(float_shards):
        objs.append(add_chiseled_rock(f"LevShard_{fi}", pos, rad, mat, seed=sd, clamp_xy=0.44, subdivisions=1))

    # 4. Canted Floating Upper Monolith Crown & Pyramidal Capstone (z = 0.89 .. 1.39!)
    crown_rot = rot_deg(-8.0, 13.0, 10.0)
    crown_pivot = Vector((0.042, -0.018, 0.965))

    objs.append(add_slanted_oct_column(
        "UpperSplitGlow",
        0.178, 0.178, 0.184, 0.184,
        -0.048, -0.020,
        m["amber_rift"],
        slope_bot=fracture_slope,
        slope_top=fracture_slope,
        chamfer=0.26,
        rot_mat3=crown_rot,
        offset=crown_pivot,
        bevel=0.0,
    ))
    objs.append(add_slanted_oct_column(
        "MonolithUpper",
        0.192, 0.192, 0.148, 0.148,
        -0.025, 0.255,
        m["charcoal"],
        slope_bot=fracture_slope,
        slope_top=(0.0, 0.0),
        chamfer=0.26,
        rot_mat3=crown_rot,
        offset=crown_pivot,
        bevel=0.004,
    ))
    objs.append(add_slanted_oct_column(
        "CrownRuneBand",
        0.168, 0.168, 0.162, 0.162,
        0.132, 0.178,
        m["amber_rift"],
        chamfer=0.26,
        rot_mat3=crown_rot,
        offset=crown_pivot,
        bevel=0.0,
    ))
    for i in range(4):
        rm_f = crown_rot @ rot_deg(0.0, 0.0, i * 90.0)
        p_rib = crown_pivot + rm_f @ Vector((0.0, -0.172, 0.105))
        objs.append(add_chamfer_box(f"UpperRelief_{i}", p_rib, (0.112, 0.026, 0.155), rm_f, m["rust"], bevel=0.0))

    objs.append(add_slanted_oct_column(
        "MonolithApex",
        0.155, 0.155, 0.012, 0.012,
        0.250, 0.435,
        m["ochre"],
        chamfer=0.28,
        rot_mat3=crown_rot,
        offset=crown_pivot,
        bevel=0.003,
    ))

    validate_and_export_terrain("terrain_titan_block_b", objs, MODELS_DIR, MOBILE_DIR, kind='block', mobile_target_tris=270)


def build_titan_hind():
    """
    Alien Crater Boulders, Wreckage Plates & Ember Cracks (z = 0.00 .. 0.29)
    Low perimeter Titan wasteland cover grounded cleanly at z = 0.000 leaving clear center space:
    jagged burnt-sienna basalt rocks, bent dark-steel & bronze starship hull shards, and glowing molten embers!
    """
    clear_scene()
    m = make_titan_mats()
    objs = []

    # 1. Perimeter Jagged Burnt-Sienna, Ochre & Charcoal Basalt Crater Boulders (z = 0.00 .. 0.29)
    boulders = [
        ((-0.27, +0.25, 0.12), (0.17, 0.15, 0.16), m["rust"], 51),
        ((-0.14, +0.34, 0.08), (0.12, 0.10, 0.11), m["charcoal"], 52),
        ((+0.28, -0.24, 0.11), (0.16, 0.15, 0.15), m["ochre"], 53),
        ((+0.34, -0.07, 0.075), (0.10, 0.11, 0.10), m["rust"], 54),
        ((+0.27, +0.26, 0.10), (0.15, 0.14, 0.14), m["ash"], 55),
    ]
    for bi, (pos, rad, mat, sd) in enumerate(boulders):
        objs.append(add_chiseled_rock(f"CraterBoulder_{bi}", pos, rad, mat, seed=sd, flat_top_z=0.29, clamp_xy=0.45, subdivisions=1))

    # 2. Two Bent Dark-Steel & Weathered-Bronze Starship Hull Wreckage Plates (grounded flush at z = 0.000!)
    w1_rm = rot_deg(-28.0, 12.0, -24.0)
    objs.append(add_chamfer_box("WreckPlateA", (-0.25, -0.24, 0.125), (0.31, 0.044, 0.25), w1_rm, m["q_steel"], bevel=0.004, clamp_z_min=0.0))
    objs.append(add_chamfer_box(
        "WreckRibA",
        Vector((-0.25, -0.24, 0.125)) + w1_rm @ Vector((0.0, -0.026, 0.025)),
        (0.27, 0.024, 0.056),
        w1_rm,
        m["q_bronze"],
        bevel=0.0,
        clamp_z_min=0.0,
    ))
    objs.append(add_chiseled_rock("WreckDirtA", (-0.26, -0.19, 0.045), (0.14, 0.11, 0.068), m["rust"], seed=61, clamp_xy=0.45, subdivisions=1))

    w2_rm = rot_deg(18.0, -24.0, 68.0)
    objs.append(add_chamfer_box("WreckPlateB", (-0.34, +0.01, 0.115), (0.25, 0.038, 0.22), w2_rm, m["q_metal"], bevel=0.004, clamp_z_min=0.0))
    objs.append(add_chamfer_box(
        "WreckRibB",
        Vector((-0.34, +0.01, 0.115)) + w2_rm @ Vector((0.0, -0.022, 0.03)),
        (0.21, 0.022, 0.048),
        w2_rm,
        m["q_bronze"],
        bevel=0.0,
        clamp_z_min=0.0,
    ))

    # 3. Glowing Molten-Amber Crater Ember Cracks & Crystalline Embers
    ember_clusters = [
        ((+0.02, -0.33), 0.12, 0.044),
        ((+0.25, +0.08), 0.10, 0.038),
        ((-0.02, +0.31), 0.09, 0.036),
    ]
    for ei, ((ex, ey), er, eh) in enumerate(ember_clusters):
        objs.append(add_extruded_poly(
            f"EmberCrack_{ei}",
            jitter_poly_pts(er, er * 0.72, n_pts=7, seed=70 + ei, jitter=0.20, clamp_xy=0.44),
            0.00,
            eh,
            m["magma"],
            offset=(ex, ey, 0.0),
            bevel=0.0,
        ))
        objs.append(add_prism_shard(
            f"EmberShardA_{ei}",
            (ex - 0.02, ey, 0.02),
            0.034,
            0.16 + 0.02 * (ei % 2),
            rot_deg(12.0 - ei * 8.0, -14.0 + ei * 10.0, ei * 55.0),
            m["amber_rift"],
            sides=5,
            tip_ratio=0.35,
        ))
        objs.append(add_prism_shard(
            f"EmberShardB_{ei}",
            (ex + 0.03, ey + 0.02, 0.02),
            0.026,
            0.115,
            rot_deg(-16.0, 18.0 - ei * 12.0, ei * 70.0 + 30.0),
            m["magma"],
            sides=5,
            tip_ratio=0.38,
        ))

    validate_and_export_terrain("terrain_titan_hind", objs, MODELS_DIR, MOBILE_DIR, kind='hind', mobile_target_tris=190)


# ===========================================================================
# Main Batch Execution & Visual Audit Contact Sheet
# ===========================================================================

def main():
    print("=== HERO-TABLETOP TERRAIN GROUP 4 (MAPS 9-10: DANGER ROOM & TITAN WASTELAND) ===")
    build_danger_elev()
    build_danger_block_a()
    build_danger_block_b()
    build_danger_hind()

    build_titan_elev()
    build_titan_block_a()
    build_titan_block_b()
    build_titan_hind()

    map_rows = [
        (
            "danger_room",
            [
                "terrain_danger_elev",
                "terrain_danger_block_a",
                "terrain_danger_block_b",
                "terrain_danger_hind",
            ],
        ),
        (
            "titan_crater",
            [
                "terrain_titan_elev",
                "terrain_titan_block_a",
                "terrain_titan_block_b",
                "terrain_titan_hind",
            ],
        ),
    ]
    render_terrain_audit_sheet(MODELS_DIR, map_rows, AUDIT_PNG)
    print("=== TERRAIN GROUP 4 COMPLETE ===")


if __name__ == "__main__":
    main()
