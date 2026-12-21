"""
HERO-TABLETOP — Bespoke Map Terrain Pack Group 2 (Maps 4–6) — Blender 5.2.1

Builds, validates, dual-exports (.glb + Mobile JSON), and renders a studio audit sheet
for all 12 bespoke tabletop terrain props across Maps 4–6:
  Map 4 — Helicarrier Deck (`helicarrier`):
    - terrain_helicarrier_elev    : Carrier Command Catwalk & Deck Elevator
    - terrain_helicarrier_block_a : Parked S.H.I.E.L.D. Quinjet Fighter
    - terrain_helicarrier_block_b : Carrier Radar & Anti-Air Turret Tower
    - terrain_helicarrier_hind    : Ordnance Munitions Cart & Deck Crates
  Map 5 — Castle Doom (`latveria`):
    - terrain_latveria_elev       : Gothic Castle Battlement & Arcane Dais
    - terrain_latveria_block_a    : Iron Doom-Monarch Statue Obelisk
    - terrain_latveria_block_b    : Latverian Arcane Brazier Spire
    - terrain_latveria_hind       : Shattered Gargoyle Masonry & Emerald Shards
  Map 6 — Grand Sanctum Nexus (`nexus`):
    - terrain_nexus_elev          : Brass-Trimmed Sanctum Mandala Dais
    - terrain_nexus_block_a       : Golden Multiverse Sling-Ring Portal Arch
    - terrain_nexus_block_b       : Sanctum Relic Pedestal & Floating Astral Crystal
    - terrain_nexus_hind          : Mystic Tomes, Brass Astrolabe & Runestones
"""

import math
import os
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import bpy
import bmesh
from mathutils import Matrix, Vector

from sculpt_core import (
    add_tapered_curve_mesh,
    clear_scene,
    ground_scene_objects,
    link_obj,
    make_pbr_mat,
    rot_deg,
    set_smooth,
)
from terrain_core import (
    ELEV_TOP_Z,
    add_arch_curve,
    add_extruded_poly,
    add_jagged_rock,
    add_prism_shard,
    add_sphere_ornament,
    add_torus_ring,
    render_terrain_audit_sheet,
    validate_and_export_terrain,
)

ROOT_DIR = os.path.dirname(SCRIPT_DIR)
MODELS_DIR = os.path.join(ROOT_DIR, "public", "models")
MOBILE_DIR = os.path.join(SCRIPT_DIR, "mobile_meshes")
AUDIT_PNG = os.path.join(ROOT_DIR, "qa-artifacts", "terrain_audit", "terrain_group2_audit.png")


# ---------------------------------------------------------------------------
# Crisp Low-Poly Hard-Surface & Architectural Primitives
# ---------------------------------------------------------------------------

def add_chamfer_box(name, center, size, rot_mat3, mat, bevel=0.0, smooth=False):
    """Crisp hard-surface box with optional 1-segment chamfer bevel (lean tri count!)."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    if bevel > 0.0:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel, segments=1, affect='EDGES', clamp_overlap=True)
    rm = rot_mat3.to_4x4() if rot_mat3 is not None else Matrix.Identity(4)
    bmesh.ops.transform(bm, matrix=Matrix.Translation(center) @ rm, verts=bm.verts)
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


def add_clean_cyl(name, center, r1, r2, depth, rot_mat3, mat, segs=10, smooth=True):
    """Lean cylinder/frustum without heavy bevel subdivision."""
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs, radius1=r1, radius2=r2, depth=depth)
    rm = rot_mat3.to_4x4() if rot_mat3 is not None else Matrix.Identity(4)
    bmesh.ops.transform(bm, matrix=Matrix.Translation(center) @ rm, verts=bm.verts)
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


def add_bar(name, p0, p1, w_x, w_y, mat):
    """Oriented rectangular structural beam/strut bridging p0 -> p1 cleanly."""
    v0 = Vector(p0)
    v1 = Vector(p1)
    d = v1 - v0
    length = d.length
    if length < 1e-5:
        return None
    z_ax = d.normalized()
    ref = Vector((0, 0, 1)) if abs(z_ax.z) < 0.90 else Vector((1, 0, 0))
    x_ax = ref.cross(z_ax).normalized()
    y_ax = z_ax.cross(x_ax).normalized()
    rm = Matrix((x_ax, y_ax, z_ax)).transposed()
    mid = (v0 + v1) * 0.5
    return add_chamfer_box(name, mid, (w_x, w_y, length), rm, mat, bevel=0.0)


def add_tube(name, p0, p1, r0, r1, mat, segs=8, smooth=True):
    """Oriented cylindrical strut/barrel/pipe bridging p0 -> p1 cleanly."""
    v0 = Vector(p0)
    v1 = Vector(p1)
    d = v1 - v0
    length = d.length
    if length < 1e-5:
        return None
    z_ax = d.normalized()
    ref = Vector((0, 0, 1)) if abs(z_ax.z) < 0.90 else Vector((1, 0, 0))
    x_ax = ref.cross(z_ax).normalized()
    y_ax = z_ax.cross(x_ax).normalized()
    rm = Matrix((x_ax, y_ax, z_ax)).transposed()
    mid = (v0 + v1) * 0.5
    return add_clean_cyl(name, mid, r0, r1, length, rm, mat, segs=segs, smooth=smooth)


def add_octa_crystal(name, center, r_mid, h_bot, h_top, rot_mat3, mat, sides=8):
    """Multifaceted double-terminated mystic crystal gem (flat-faceted for jewel sparkle!)."""
    bm = bmesh.new()
    v_bot = bm.verts.new(Vector((0.0, 0.0, -h_bot)))
    v_top = bm.verts.new(Vector((0.0, 0.0, h_top)))
    ring_lo = []
    ring_hi = []
    z_lo = -h_bot * 0.34
    z_hi = h_top * 0.36
    for i in range(sides):
        a = 2.0 * math.pi * i / sides
        r_var = r_mid * (1.0 if i % 2 == 0 else 0.90)
        ring_lo.append(bm.verts.new(Vector((math.cos(a) * r_var * 0.90, math.sin(a) * r_var * 0.90, z_lo))))
        ring_hi.append(bm.verts.new(Vector((math.cos(a) * r_var, math.sin(a) * r_var, z_hi))))
    for i in range(sides):
        ni = (i + 1) % sides
        bm.faces.new((v_bot, ring_lo[ni], ring_lo[i]))
        bm.faces.new((ring_lo[i], ring_lo[ni], ring_hi[ni], ring_hi[i]))
        bm.faces.new((ring_hi[i], ring_hi[ni], v_top))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    c = Vector(center)
    for v in bm.verts:
        p = rot_mat3 @ v.co if rot_mat3 is not None else v.co
        v.co = p + c
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    link_obj(obj)
    obj.data.materials.append(mat)
    return obj


def add_lofted_mesh(name, section_rings, rot_mat3, offset, mat, cap_start=True, cap_end=True, smooth=False):
    """Loft a sequence of equal-length 3D vertex rings into a sleek faceted hull/body."""
    bm = bmesh.new()
    vrings = []
    off = Vector(offset)
    for ring in section_rings:
        vr = []
        for pt in ring:
            p = Vector(pt)
            if rot_mat3 is not None:
                p = rot_mat3 @ p
            vr.append(bm.verts.new(p + off))
        vrings.append(vr)
    n_pts = len(vrings[0])
    for ri in range(len(vrings) - 1):
        ra, rb = vrings[ri], vrings[ri + 1]
        for k in range(n_pts):
            nk = (k + 1) % n_pts
            bm.faces.new((ra[k], ra[nk], rb[nk], rb[k]))
    if cap_start and n_pts >= 3:
        bm.faces.new(list(reversed(vrings[0])))
    if cap_end and n_pts >= 3:
        bm.faces.new(vrings[-1])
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


def oct_pts(r, chamfer_ratio=0.414):
    """Regular/chamfered octagon 2D polygon vertices in XY plane."""
    c = r * chamfer_ratio
    return [
        (r, -c), (r, c), (c, r), (-c, r),
        (-r, c), (-r, -c), (-c, -r), (c, -r),
    ]


def rect_chamfer_pts(hx, hy, ch):
    """Chamfered rectangle 2D polygon vertices in XY plane."""
    return [
        (hx, -hy + ch), (hx, hy - ch),
        (hx - ch, hy), (-hx + ch, hy),
        (-hx, hy - ch), (-hx, -hy + ch),
        (-hx + ch, -hy), (hx - ch, -hy),
    ]


# ===========================================================================
# MAP 4: HELICARRIER DECK (`helicarrier` — S.H.I.E.L.D. Carrier Runway)
# ===========================================================================

def _heli_mats():
    return {
        "gunmetal": make_pbr_mat("HeliGunmetal", "#5a7490", metallic=0.66, roughness=0.34, mobile_mat_type=1),
        "stealth": make_pbr_mat("HeliStealthNavy", "#3a5473", metallic=0.62, roughness=0.33, mobile_mat_type=1),
        "titanium": make_pbr_mat("HeliTitanium", "#b2c4d9", metallic=0.80, roughness=0.26, mobile_mat_type=1),
        "deck_dark": make_pbr_mat("HeliDeckDark", "#2b3747", metallic=0.05, roughness=0.76, mobile_mat_type=0),
        "rubber": make_pbr_mat("HeliRubber", "#1c222b", metallic=0.0, roughness=0.88, mobile_mat_type=0),
        "olive": make_pbr_mat("HeliOliveAmmo", "#5a7347", metallic=0.05, roughness=0.68, mobile_mat_type=0),
        "amber": make_pbr_mat("HeliHazardAmber", "#f7be0c", metallic=0.05, roughness=0.58, mobile_mat_type=0),
        "red": make_pbr_mat("HeliFuelRed", "#d93030", metallic=0.05, roughness=0.58, mobile_mat_type=0),
        "white_mark": make_pbr_mat("HeliWhiteMark", "#e6effa", metallic=0.05, roughness=0.62, mobile_mat_type=0),
        "cyan_glow": make_pbr_mat(
            "HeliCyanGlow", "#28e4ff", metallic=0.0, roughness=0.24,
            emission_hex="#24e2ff", emission_strength=2.3, mobile_mat_type=3,
        ),
        "canopy": make_pbr_mat(
            "HeliCanopyGlass", "#1991ba", metallic=0.18, roughness=0.16, alpha=0.64,
            emission_hex="#1ea8d4", emission_strength=0.60, mobile_mat_type=4,
        ),
        "beacon_red": make_pbr_mat(
            "HeliBeaconRed", "#ff451a", metallic=0.0, roughness=0.22,
            emission_hex="#ff3e14", emission_strength=2.6, mobile_mat_type=3,
        ),
    }


def build_helicarrier_elev():
    """4.1 Carrier Command Catwalk & Deck Elevator (flat walkable deck EXACT z=0.440)."""
    clear_scene()
    m = _heli_mats()
    objs = []

    # 1. Grounded heavy naval steel base apron (0.98 x 0.98, z=0.000..0.056)
    objs.append(add_chamfer_box("BaseFrame", (0, 0, 0.028), (0.98, 0.98, 0.056), None, m["gunmetal"], bevel=0.004))

    # 2. Recessed dark armored elevator core (z=0.050..0.365) creating deep hydraulic bays
    objs.append(add_chamfer_box("InnerCore", (0, 0, 0.208), (0.72, 0.72, 0.316), None, m["deck_dark"], bevel=0.0))

    # 3. 4 Heavy Riveted Corner Hydraulic Pilasters + Titanium Collar Bands
    for sx in (-1, 1):
        for sy in (-1, 1):
            px, py = sx * 0.415, sy * 0.415
            objs.append(add_chamfer_box(f"CornerPillar_{sx}_{sy}", (px, py, 0.215), (0.148, 0.148, 0.360), None, m["gunmetal"], bevel=0.0))
            objs.append(add_chamfer_box(f"CornerCollar_{sx}_{sy}", (px, py, 0.160), (0.158, 0.158, 0.030), None, m["titanium"], bevel=0.0))
            objs.append(add_chamfer_box(f"CornerCollarHi_{sx}_{sy}", (px, py, 0.300), (0.158, 0.158, 0.028), None, m["titanium"], bevel=0.0))
            # Corner tie-down bumper cleat strictly outside r > 0.44, z <= 0.450
            objs.append(add_chamfer_box(f"DeckCleat_{sx}_{sy}", (sx * 0.464, sy * 0.464, 0.444), (0.044, 0.044, 0.012), None, m["titanium"], bevel=0.0))

    # 4. Recessed Hydraulic Scissor-Struts & Vertical Cyan Status Bars on ALL 4 Sides
    for side_idx in range(4):
        rm = rot_deg(0, 0, side_idx * 90.0)
        def _pt(x, y, z):
            return rm @ Vector((x, y, z))

        # X-scissor hydraulic struts tucked inside bay at y = -0.40
        objs.append(add_bar(f"ScissorA_{side_idx}", _pt(-0.29, -0.395, 0.068), _pt(0.29, -0.395, 0.348), 0.034, 0.024, m["titanium"]))
        objs.append(add_bar(f"ScissorB_{side_idx}", _pt(0.29, -0.412, 0.068), _pt(-0.29, -0.412, 0.348), 0.034, 0.024, m["titanium"]))
        objs.append(add_clean_cyl(f"ScissorPin_{side_idx}", _pt(0.0, -0.404, 0.208), 0.034, 0.034, 0.044, rm @ rot_deg(90, 0, 0), m["gunmetal"], segs=8))
        # Twin vertical piston rods flanking scissor bay
        for sx in (-0.27, 0.27):
            objs.append(add_tube(f"Piston_{side_idx}_{sx}", _pt(sx, -0.42, 0.056), _pt(sx, -0.42, 0.360), 0.016, 0.016, m["stealth"], segs=6))
        # Glowing cyan horizontal diagnostic light recessed above scissor strut
        objs.append(add_chamfer_box(f"SideCyan_{side_idx}", _pt(0.0, -0.382, 0.335), (0.46, 0.016, 0.022), rm, m["cyan_glow"], bevel=0.0))

        # High-visibility AMBER / BLACK aviation hazard edge bars along top fascia (z=0.372..0.436)
        for bi in range(5):
            bx = -0.32 + bi * 0.16
            b_mat = m["amber"] if bi % 2 == 0 else m["rubber"]
            objs.append(add_chamfer_box(f"HazBar_{side_idx}_{bi}", _pt(bx, -0.483, 0.402), (0.148, 0.018, 0.056), rm, b_mat, bevel=0.0))

        # Glowing cyan runway marker strip inlaid cleanly 6mm proud on outer deck collar (top = 0.428, zero z-fighting!)
        objs.append(add_chamfer_box(f"RunwayCyan_{side_idx}", _pt(0.0, -0.444, 0.425), (0.56, 0.026, 0.006), rm, m["cyan_glow"], bevel=0.0))

    # 5. Upper Steel Deck Platform & Walkable Command Surface (>=5.5mm layer steps -> ZERO Z-FIGHTING!)
    # Base steel collar top at z = 0.422
    objs.append(add_chamfer_box("UpperDeckFrame", (0, 0, 0.391), (0.974, 0.974, 0.062), None, m["gunmetal"], bevel=0.003))
    # Anti-slip dark deck bed top at z = 0.428 (6mm above frame!)
    objs.append(add_chamfer_box("WalkableDeck", (0, 0, 0.424), (0.81, 0.81, 0.008), None, m["deck_dark"], bevel=0.0))
    # Brushed-titanium carrier deck cross-plate top at z = 0.4335 (5.5mm above deck!)
    objs.append(add_chamfer_box("DeckStripeX", (0, 0, 0.4305), (0.68, 0.044, 0.006), None, m["gunmetal"], bevel=0.0))
    objs.append(add_chamfer_box("DeckStripeY", (0, 0, 0.4305), (0.044, 0.68, 0.006), None, m["gunmetal"], bevel=0.0))
    # Octagonal command pad top at z = 0.4395 (6mm above stripes!)
    objs.append(add_extruded_poly("DeckCenterOct", oct_pts(0.21, 0.414), 0.432, 0.4395, m["gunmetal"], bevel=0.0))
    # Amber H-marker cleanly 5.5mm proud on top of center octagon (top = 0.445!)
    objs.append(add_chamfer_box("DeckCenterMark", (0, 0, 0.442), (0.14, 0.024, 0.006), None, m["amber"], bevel=0.0))
    objs.append(add_chamfer_box("DeckCenterMarkL", (-0.06, 0, 0.442), (0.024, 0.14, 0.006), None, m["amber"], bevel=0.0))
    objs.append(add_chamfer_box("DeckCenterMarkR", (0.06, 0, 0.442), (0.024, 0.14, 0.006), None, m["amber"], bevel=0.0))

    validate_and_export_terrain("terrain_helicarrier_elev", objs, MODELS_DIR, MOBILE_DIR, kind='elev', mobile_target_tris=210)


def build_helicarrier_block_a():
    """4.2 Parked S.H.I.E.L.D. Quinjet Fighter (diagonal cleanly inside tile, z=0..0.68)."""
    clear_scene()
    m = _heli_mats()
    objs = []

    # Diagonal orientation: nose points front-left (-Y, -X); scaled cleanly so ZERO XY auto-clamp!
    yaw_mat = rot_deg(0, 0, -34.0)
    origin = Vector((-0.02, -0.015, 0.0))
    sc = 0.89  # guarantees rotated span fits cleanly inside [-0.45, +0.45]!

    def _xform(pt):
        return yaw_mat @ Vector((pt[0] * sc, pt[1] * sc, pt[2])) + origin

    # 1. Low carrier deck tarmac tie-down pad grounded cleanly at z=0.000
    objs.append(add_extruded_poly("RunwayPad", oct_pts(0.405, 0.42), 0.000, 0.014, m["deck_dark"], bevel=0.0))
    for sx in (-1, 1):
        objs.append(add_chamfer_box(f"PadStripe_{sx}", _xform((sx * 0.27, -0.02, 0.016)), (0.026, 0.44, 0.005), yaw_mat, m["amber"], bevel=0.0))

    # 2. Landing Gear Struts & Wheels (grounded solidly on z=0.010..0.185)
    gear_pts = [
        (0.0, -0.24, 0.032),
        (-0.14, 0.11, 0.040),
        (0.14, 0.11, 0.040),
    ]
    for gi, (gx, gy, gr) in enumerate(gear_pts):
        objs.append(add_tube(f"GearStrut_{gi}", _xform((gx, gy, gr)), _xform((gx * 0.85, gy + 0.02, 0.185)), 0.013, 0.016, m["titanium"], segs=6))
        objs.append(add_clean_cyl(
            f"Tire_{gi}",
            _xform((gx, gy, gr + 0.006)),
            gr, gr, 0.048,
            yaw_mat @ rot_deg(0, 90, 0),
            m["rubber"], segs=8,
        ))
        if gi == 0:
            objs.append(add_chamfer_box("NoseChock", _xform((0.0, -0.295, 0.025)), (0.068, 0.026, 0.022), yaw_mat, m["amber"], bevel=0.0))

    # 3. Sculpted Stealth-Navy Fuselage (lofted angular hexagonal stealth cross-sections!)
    def _ring(y, w_bot, w_mid, w_top, z_bot, z_mid, z_top):
        return [
            (-w_bot * sc, y * sc, z_bot), (w_bot * sc, y * sc, z_bot),
            (w_mid * sc, y * sc, z_mid), (w_top * sc, y * sc, z_top),
            (-w_top * sc, y * sc, z_top), (-w_mid * sc, y * sc, z_mid),
        ]

    fuse_sections = [
        _ring(-0.43, 0.010, 0.018, 0.008, 0.178, 0.190, 0.204),
        _ring(-0.32, 0.054, 0.090, 0.044, 0.160, 0.212, 0.260),
        _ring(-0.14, 0.100, 0.150, 0.078, 0.148, 0.236, 0.344),
        _ring(0.08,  0.120, 0.170, 0.102, 0.152, 0.254, 0.386),
        _ring(0.28,  0.106, 0.146, 0.086, 0.172, 0.256, 0.358),
        _ring(0.38,  0.078, 0.102, 0.056, 0.205, 0.258, 0.318),
    ]
    objs.append(add_lofted_mesh("QuinjetHull", fuse_sections, yaw_mat, origin, m["stealth"], smooth=False))

    # Brushed-titanium nose pitot probe & bright white S.H.I.E.L.D. nose chevron
    objs.append(add_tube("NosePitot", _xform((0, -0.425, 0.190)), _xform((0, -0.485, 0.192)), 0.007, 0.002, m["titanium"], segs=6))
    objs.append(add_chamfer_box("NoseChevron", _xform((0, -0.33, 0.254)), (0.078, 0.092, 0.014), yaw_mat @ rot_deg(16, 0, 0), m["white_mark"], bevel=0.0))

    # 4. Faceted Dark-Cyan Cockpit Canopy + Gunmetal Structural Canopy Mullions
    canopy_sections = [
        [(-0.022 * sc, -0.29 * sc, 0.258), (0.022 * sc, -0.29 * sc, 0.258), (0.014 * sc, -0.27 * sc, 0.285), (-0.014 * sc, -0.27 * sc, 0.285)],
        [(-0.070 * sc, -0.16 * sc, 0.308), (0.070 * sc, -0.16 * sc, 0.308), (0.045 * sc, -0.15 * sc, 0.402), (-0.045 * sc, -0.15 * sc, 0.402)],
        [(-0.078 * sc, -0.02 * sc, 0.342), (0.078 * sc, -0.02 * sc, 0.342), (0.048 * sc, -0.02 * sc, 0.426), (-0.048 * sc, -0.02 * sc, 0.426)],
        [(-0.064 * sc,  0.09 * sc, 0.368), (0.064 * sc,  0.09 * sc, 0.368), (0.036 * sc,  0.09 * sc, 0.398), (-0.036 * sc,  0.09 * sc, 0.398)],
    ]
    objs.append(add_lofted_mesh("QuinjetCanopy", canopy_sections, yaw_mat, origin, m["canopy"], smooth=False))
    objs.append(add_bar("CanopySpine", _xform((0.0, -0.28, 0.280)), _xform((0.0, -0.02, 0.430)), 0.013, 0.013, m["titanium"]))
    objs.append(add_bar("CanopyBowL", _xform((-0.074, -0.11, 0.330)), _xform((-0.046, -0.11, 0.418)), 0.011, 0.011, m["gunmetal"]))
    objs.append(add_bar("CanopyBowR", _xform((0.074, -0.11, 0.330)), _xform((0.046, -0.11, 0.418)), 0.011, 0.011, m["gunmetal"]))

    # Dorsal armor spine & glowing cyan S.H.I.E.L.D. spine core
    objs.append(add_chamfer_box("DorsalSpine", _xform((0, 0.16, 0.386)), (0.105, 0.22, 0.036), yaw_mat @ rot_deg(-7, 0, 0), m["gunmetal"], bevel=0.0))
    objs.append(add_chamfer_box("DorsalCyan", _xform((0, 0.16, 0.405)), (0.030, 0.15, 0.010), yaw_mat @ rot_deg(-7, 0, 0), m["cyan_glow"], bevel=0.0))

    # 5. Swept Delta Wings + VTOL Fans + Nacelles + Glowing Turbofan Intake Rings + Canted Tail Fins!
    for side, sx in [("L", -1.0), ("R", 1.0)]:
        w_pts = [
            (sx * 0.12 * sc, -0.14 * sc),
            (sx * 0.42 * sc,  0.14 * sc),
            (sx * 0.43 * sc,  0.24 * sc),
            (sx * 0.33 * sc,  0.29 * sc),
            (sx * 0.11 * sc,  0.26 * sc),
        ]
        if sx < 0:
            w_pts = list(reversed(w_pts))
        objs.append(add_extruded_poly(
            f"DeltaWing_{side}", w_pts, 0.215, 0.258, m["stealth"],
            rot_mat3=yaw_mat, offset=origin, bevel=0.0,
        ))
        objs.append(add_bar(f"LeadEdge_{side}", _xform((sx * 0.14, -0.135, 0.238)), _xform((sx * 0.42, 0.145, 0.238)), 0.022, 0.022, m["titanium"]))
        objs.append(add_chamfer_box(f"WingStripe_{side}", _xform((sx * 0.29, 0.18, 0.262)), (0.105, 0.042, 0.008), yaw_mat @ rot_deg(0, 0, sx * -28), m["amber"], bevel=0.0))
        objs.append(add_chamfer_box(f"Winglet_{side}", _xform((sx * 0.425, 0.19, 0.270)), (0.016, 0.095, 0.084), yaw_mat @ rot_deg(0, sx * 24, 0), m["gunmetal"], bevel=0.0))
        objs.append(add_chamfer_box(f"NavLight_{side}", _xform((sx * 0.432, 0.145, 0.242)), (0.018, 0.036, 0.016), yaw_mat, m["cyan_glow"], bevel=0.0))

        # Wing-root VTOL Hover-Fan Ring
        objs.append(add_torus_ring(f"VtolRim_{side}", _xform((sx * 0.245, 0.12, 0.262)), 0.052, 0.011, yaw_mat, m["titanium"], major_seg=12, minor_seg=5))
        objs.append(add_clean_cyl(f"VtolGlow_{side}", _xform((sx * 0.245, 0.12, 0.258)), 0.040, 0.040, 0.012, yaw_mat, m["cyan_glow"], segs=10))

        # Armored Engine Nacelles + Glowing Blue Turbofan Intake & Exhaust Rings
        objs.append(add_chamfer_box(f"Nacelle_{side}", _xform((sx * 0.178, 0.09, 0.288)), (0.106, 0.305, 0.108), yaw_mat, m["gunmetal"], bevel=0.004))
        intake_rot = yaw_mat @ rot_deg(90, 0, 0)
        objs.append(add_torus_ring(f"IntakeRing_{side}", _xform((sx * 0.178, -0.080, 0.288)), 0.042, 0.011, intake_rot, m["cyan_glow"], major_seg=12, minor_seg=5))
        objs.append(add_clean_cyl(f"IntakeHub_{side}", _xform((sx * 0.178, -0.072, 0.288)), 0.020, 0.010, 0.026, intake_rot, m["titanium"], segs=8))
        objs.append(add_clean_cyl(f"Nozzle_{side}", _xform((sx * 0.178, 0.278, 0.288)), 0.045, 0.036, 0.052, intake_rot, m["deck_dark"], segs=10))
        objs.append(add_torus_ring(f"Afterburner_{side}", _xform((sx * 0.178, 0.304, 0.288)), 0.030, 0.008, intake_rot, m["cyan_glow"], major_seg=10, minor_seg=5))

        # Twin Outward-Canted Tail Stabilizers soaring to z = 0.675!
        fin_canted = [
            [(x * sc + sx * 0.125 * sc, y * sc, z) for (x, y, z) in [
                (-0.011, 0.14, 0.31), (0.011, 0.14, 0.31), (0.011, 0.33, 0.31), (-0.011, 0.33, 0.31),
            ]],
            [(x * sc + sx * 0.245 * sc, y * sc, z) for (x, y, z) in [
                (-0.007, 0.24, 0.672), (0.007, 0.24, 0.672), (0.007, 0.36, 0.650), (-0.007, 0.36, 0.650),
            ]],
        ]
        objs.append(add_lofted_mesh(f"TailFin_{side}", fin_canted, yaw_mat, origin, m["stealth"], smooth=False))
        objs.append(add_bar(f"TailEdge_{side}", _xform((sx * 0.125, 0.14, 0.32)), _xform((sx * 0.245, 0.24, 0.670)), 0.018, 0.022, m["titanium"]))

    ground_scene_objects(objs, 0.0)
    validate_and_export_terrain("terrain_helicarrier_block_a", objs, MODELS_DIR, MOBILE_DIR, kind='block', mobile_target_tris=280)


def build_helicarrier_block_b():
    """4.3 Carrier Radar & Anti-Air Turret Tower (cleanly inside [-0.45,+0.45], z=0..1.35)."""
    clear_scene()
    m = _heli_mats()
    objs = []

    # 1. Armored Naval Bulkhead Base Pedestal (z=0.000..0.48)
    objs.append(add_extruded_poly("BaseFoot", oct_pts(0.415, 0.44), 0.000, 0.065, m["deck_dark"], bevel=0.0))
    for side_idx in range(4):
        rm = rot_deg(0, 0, side_idx * 90.0)
        objs.append(add_chamfer_box(f"BaseHaz_{side_idx}", rm @ Vector((0, -0.416, 0.036)), (0.34, 0.014, 0.044), rm, m["amber"], bevel=0.0))

    # Tapered armored bunker pedestal body (z=0.060..0.465)
    bunker_rings = [
        [(x, y, 0.060) for (x, y) in oct_pts(0.375, 0.44)],
        [(x, y, 0.465) for (x, y) in oct_pts(0.310, 0.44)],
    ]
    objs.append(add_lofted_mesh("BunkerPedestal", bunker_rings, None, (0, 0, 0), m["gunmetal"], smooth=False))

    # 4 Heavy vertical corner buttress armor fins
    for ai in range(4):
        rm = rot_deg(0, 0, ai * 90.0 + 45.0)
        objs.append(add_chamfer_box(f"BunkerFin_{ai}", rm @ Vector((0, -0.33, 0.255)), (0.068, 0.095, 0.375), rm @ rot_deg(-9, 0, 0), m["stealth"], bevel=0.0))

    # Front Armored Bulkhead Hatch Door + Wheel-Lock + Cyan Console (facing -Y)
    objs.append(add_chamfer_box("HatchFrame", (0, -0.342, 0.235), (0.21, 0.038, 0.29), rot_deg(-9, 0, 0), m["titanium"], bevel=0.0))
    objs.append(add_chamfer_box("HatchDoor", (0, -0.354, 0.235), (0.16, 0.024, 0.24), rot_deg(-9, 0, 0), m["stealth"], bevel=0.0))
    objs.append(add_torus_ring("HatchWheel", (0, -0.372, 0.235), 0.036, 0.008, rot_deg(81, 0, 0), m["amber"], major_seg=8, minor_seg=4))
    objs.append(add_chamfer_box("HatchCyan", (0, -0.335, 0.415), (0.18, 0.022, 0.026), None, m["cyan_glow"], bevel=0.0))

    # Turret Deck Collar Ring & Amber Trim Rim (z=0.460..0.545)
    objs.append(add_extruded_poly("DeckRim", oct_pts(0.355, 0.42), 0.460, 0.515, m["titanium"], bevel=0.0))
    objs.append(add_chamfer_box("DeckRimAmber", (0, -0.356, 0.488), (0.28, 0.014, 0.028), None, m["amber"], bevel=0.0))
    objs.append(add_clean_cyl("TurretRing", (0, 0.02, 0.545), 0.250, 0.240, 0.065, None, m["deck_dark"], segs=12))

    # 2. Twin Defensive Anti-Air Turret Housing (centered y=+0.02 so barrels stay cleanly <= 0.45!)
    tur_yaw = rot_deg(0, 0, 18.0)
    tur_c = Vector((0.0, 0.02, 0.695))
    objs.append(add_chamfer_box("TurretHull", tur_c, (0.31, 0.36, 0.23), tur_yaw, m["stealth"], bevel=0.010))
    objs.append(add_chamfer_box("TurretCheekL", tur_c + tur_yaw @ Vector((-0.160, -0.01, 0.0)), (0.055, 0.24, 0.165), tur_yaw, m["gunmetal"], bevel=0.0))
    objs.append(add_chamfer_box("TurretCheekR", tur_c + tur_yaw @ Vector((0.160, -0.01, 0.0)), (0.055, 0.24, 0.165), tur_yaw, m["gunmetal"], bevel=0.0))
    objs.append(add_chamfer_box("TurretBustle", tur_c + tur_yaw @ Vector((0, 0.19, 0.01)), (0.24, 0.11, 0.17), tur_yaw, m["gunmetal"], bevel=0.0))
    objs.append(add_chamfer_box("TurretAmber", tur_c + tur_yaw @ Vector((0, 0.248, 0.01)), (0.20, 0.014, 0.045), tur_yaw, m["amber"], bevel=0.0))
    objs.append(add_chamfer_box("OpticsBox", tur_c + tur_yaw @ Vector((0.115, -0.165, 0.065)), (0.072, 0.080, 0.068), tur_yaw, m["titanium"], bevel=0.0))
    objs.append(add_clean_cyl("OpticsLens", tur_c + tur_yaw @ Vector((0.115, -0.208, 0.065)), 0.024, 0.024, 0.014, tur_yaw @ rot_deg(90, 0, 0), m["cyan_glow"], segs=8))

    # Twin Elevated Defensive Barrels (stays cleanly inside Y >= -0.44!)
    gun_rot = tur_yaw @ rot_deg(20.0, 0, 0)
    for bx in (-0.060, 0.060):
        b_base = tur_c + tur_yaw @ Vector((bx, -0.16, -0.01))
        b_mid = b_base + gun_rot @ Vector((0, -0.11, 0))
        b_tip = b_base + gun_rot @ Vector((0, -0.245, 0))
        objs.append(add_tube(f"GunShroud_{bx}", b_base, b_mid, 0.032, 0.026, m["gunmetal"], segs=8))
        objs.append(add_tube(f"GunBarrel_{bx}", b_mid, b_tip, 0.018, 0.015, m["titanium"], segs=8))
        objs.append(add_tube(f"MuzzleBrake_{bx}", b_tip, b_tip + gun_rot @ Vector((0, -0.032, 0)), 0.024, 0.022, m["deck_dark"], segs=8))

    # 3. Upper Radar Mast Pylon & Angled Slatted Naval Radar Dish Array (z=0.80..1.28)
    objs.append(add_clean_cyl("RadarPedestal", (0.0, 0.06, 0.895), 0.112, 0.084, 0.19, None, m["gunmetal"], segs=10))
    objs.append(add_chamfer_box("RadarYoke", (0.0, 0.06, 1.005), (0.14, 0.10, 0.065), rot_deg(0, 0, -18), m["titanium"], bevel=0.0))

    rad_rot = rot_deg(-16.0, 0, -18.0)
    rad_c = Vector((0.0, 0.05, 1.135))
    objs.append(add_chamfer_box("RadarFrameL", rad_c + rad_rot @ Vector((-0.255, -0.018, 0)), (0.036, 0.045, 0.255), rad_rot @ rot_deg(0, 0, -14), m["stealth"], bevel=0.0))
    objs.append(add_chamfer_box("RadarFrameR", rad_c + rad_rot @ Vector((0.255, -0.018, 0)), (0.036, 0.045, 0.255), rad_rot @ rot_deg(0, 0, 14), m["stealth"], bevel=0.0))
    objs.append(add_chamfer_box("RadarSpine", rad_c + rad_rot @ Vector((0.0, 0.022, 0)), (0.065, 0.042, 0.245), rad_rot, m["gunmetal"], bevel=0.0))
    # 5 Crisp bright titanium reflector slats!
    for si in range(5):
        sz = -0.096 + si * 0.048
        objs.append(add_chamfer_box(f"RadarSlat_{si}", rad_c + rad_rot @ Vector((0.0, 0.0, sz)), (0.49, 0.016, 0.022), rad_rot, m["titanium"], bevel=0.0))
    horn_tip = rad_c + rad_rot @ Vector((0.0, -0.130, 0.0))
    objs.append(add_bar("FeedArmL", rad_c + rad_rot @ Vector((-0.11, 0.0, -0.05)), horn_tip, 0.012, 0.012, m["titanium"]))
    objs.append(add_bar("FeedArmR", rad_c + rad_rot @ Vector((0.11, 0.0, -0.05)), horn_tip, 0.012, 0.012, m["titanium"]))
    objs.append(add_chamfer_box("FeedHorn", horn_tip, (0.044, 0.044, 0.038), rad_rot, m["amber"], bevel=0.0))

    # 4. Communications Whip Antenna & Glowing Red-Amber Aviation Warning Beacon (z=1.35!)
    mast_x, mast_y = -0.17, 0.16
    objs.append(add_tube("CommsBase", (mast_x, mast_y, 0.51), (mast_x, mast_y, 1.04), 0.022, 0.014, m["titanium"], segs=6))
    objs.append(add_tube("CommsWhip", (mast_x, mast_y, 1.04), (mast_x, mast_y, 1.345), 0.010, 0.004, m["titanium"], segs=6))
    objs.append(add_bar("CommsCross", (mast_x - 0.08, mast_y, 1.18), (mast_x + 0.08, mast_y, 1.18), 0.010, 0.010, m["titanium"]))
    objs.append(add_clean_cyl("BeaconCollar", (0.14, 0.10, 1.255), 0.028, 0.022, 0.035, None, m["deck_dark"], segs=8))
    objs.append(add_sphere_ornament("BeaconGlow", (0.14, 0.10, 1.300), 0.036, None, m["beacon_red"], u_segs=8, v_segs=6))
    objs.append(add_sphere_ornament("WhipBeacon", (mast_x, mast_y, 1.340), 0.020, None, m["beacon_red"], u_segs=8, v_segs=5))

    ground_scene_objects(objs, 0.0)
    validate_and_export_terrain("terrain_helicarrier_block_b", objs, MODELS_DIR, MOBILE_DIR, kind='block', mobile_target_tris=270)


def build_helicarrier_hind():
    """4.4 Ordnance Munitions Cart & Deck Crates (low perimeter cover z=0..0.28)."""
    clear_scene()
    m = _heli_mats()
    objs = []

    # 1. Ordnance Munitions Cart & Stacked Olive Ammo Cases (rear-left cluster, z=0..0.275)
    cart_rot = rot_deg(0, 0, 18.0)
    cart_c = Vector((-0.19, 0.19, 0.0))

    def _cp(x, y, z):
        return cart_c + cart_rot @ Vector((x, y, z))

    for wx in (-0.13, 0.13):
        for wy in (-0.08, 0.08):
            objs.append(add_clean_cyl(f"CartWheel_{wx}_{wy}", _cp(wx, wy, 0.028), 0.028, 0.028, 0.022, cart_rot @ rot_deg(90, 0, 0), m["rubber"], segs=8))
    objs.append(add_chamfer_box("CartBed", _cp(0, 0, 0.068), (0.34, 0.22, 0.030), cart_rot, m["gunmetal"], bevel=0.0))
    objs.append(add_bar("CartRailL", _cp(-0.16, -0.09, 0.075), _cp(-0.19, -0.09, 0.255), 0.014, 0.014, m["amber"]))
    objs.append(add_bar("CartRailR", _cp(-0.16,  0.09, 0.075), _cp(-0.19,  0.09, 0.255), 0.014, 0.014, m["amber"]))
    objs.append(add_bar("CartHandle", _cp(-0.19, -0.095, 0.255), _cp(-0.19, 0.095, 0.255), 0.015, 0.015, m["amber"]))
    objs.append(add_chamfer_box("AmmoCrateBot", _cp(0.01, 0.0, 0.138), (0.28, 0.18, 0.115), cart_rot, m["olive"], bevel=0.004))
    objs.append(add_chamfer_box("AmmoLatch1", _cp(0.01, -0.092, 0.155), (0.16, 0.012, 0.024), cart_rot, m["amber"], bevel=0.0))
    objs.append(add_chamfer_box("AmmoCrateTop", _cp(0.04, 0.01, 0.232), (0.19, 0.135, 0.082), cart_rot @ rot_deg(0, 0, -14), m["olive"], bevel=0.0))
    objs.append(add_chamfer_box("AmmoStripeTop", _cp(0.04, 0.01, 0.275), (0.15, 0.032, 0.008), cart_rot @ rot_deg(0, 0, -14), m["amber"], bevel=0.0))

    # 2. Signal-Red Aviation Fuel Canisters (front-left perimeter, z=0..0.24)
    for fi, (fx, fy, fh, fr) in enumerate([(-0.30, -0.22, 0.235, 0.068), (-0.17, -0.31, 0.195, 0.058)]):
        objs.append(add_clean_cyl(f"FuelDrum_{fi}", (fx, fy, fh * 0.5), fr, fr, fh, None, m["red"], segs=10))
        objs.append(add_torus_ring(f"FuelRibA_{fi}", (fx, fy, fh * 0.34), fr + 0.003, 0.008, None, m["titanium"], major_seg=10, minor_seg=4))
        objs.append(add_torus_ring(f"FuelRibB_{fi}", (fx, fy, fh * 0.70), fr + 0.003, 0.008, None, m["amber"], major_seg=10, minor_seg=4))
        objs.append(add_clean_cyl(f"FuelCap_{fi}", (fx + 0.018, fy - 0.012, fh + 0.012), 0.016, 0.014, 0.024, None, m["titanium"], segs=6))

    # 3. High-Vis Yellow Aviation Wheel Chocks linked by cord (front-right perimeter, z=0..0.105)
    chock_pts = [(-0.045, 0.0), (0.045, 0.0), (0.0, 0.085)]
    for ci, (cx, cy, cyaw) in enumerate([(0.20, -0.30, 22), (0.32, -0.18, -32)]):
        c_rot = rot_deg(90, 0, cyaw)
        objs.append(add_extruded_poly(f"WheelChock_{ci}", chock_pts, -0.055, 0.055, m["amber"], rot_mat3=c_rot, offset=(cx, cy, 0.002), bevel=0.0))
    objs.append(add_tube("ChockCord", (0.21, -0.28, 0.022), (0.30, -0.20, 0.022), 0.008, 0.008, m["rubber"], segs=6))

    # 4. Coiled Naval Steel Arrestor Cable & Deck Tie-Down Fitting + Side Crate (rear-right, z=0..0.20)
    objs.append(add_chamfer_box("TieDownPad", (0.27, 0.24, 0.016), (0.22, 0.22, 0.032), rot_deg(0, 0, 12), m["deck_dark"], bevel=0.0))
    objs.append(add_torus_ring("ArrestorCoil1", (0.27, 0.24, 0.050), 0.088, 0.020, None, m["titanium"], major_seg=12, minor_seg=5))
    objs.append(add_torus_ring("ArrestorCoil2", (0.26, 0.25, 0.082), 0.072, 0.018, rot_deg(6, -5, 0), m["titanium"], major_seg=12, minor_seg=5))
    objs.append(add_chamfer_box("SideCrate", (0.31, 0.02, 0.080), (0.16, 0.20, 0.160), rot_deg(0, 0, -8), m["gunmetal"], bevel=0.004))
    objs.append(add_chamfer_box("SideCrateBand", (0.31, 0.02, 0.162), (0.14, 0.040, 0.008), rot_deg(0, 0, -8), m["amber"], bevel=0.0))
    objs.append(add_chamfer_box("SideCrateGlow", (0.228, 0.02, 0.110), (0.012, 0.10, 0.022), rot_deg(0, 0, -8), m["cyan_glow"], bevel=0.0))

    ground_scene_objects(objs, 0.0)
    validate_and_export_terrain("terrain_helicarrier_hind", objs, MODELS_DIR, MOBILE_DIR, kind='hind', mobile_target_tris=190)


# ===========================================================================
# MAP 5: CASTLE DOOM (`latveria` — Gothic Latverian Courtyard)
# ===========================================================================

def _latveria_mats():
    return {
        "granite": make_pbr_mat("LatGranite", "#424b59", metallic=0.0, roughness=0.84, mobile_mat_type=0),
        "stone_hi": make_pbr_mat("LatStoneTrim", "#687385", metallic=0.0, roughness=0.80, mobile_mat_type=0),
        "basalt": make_pbr_mat("LatBasalt", "#232933", metallic=0.0, roughness=0.88, mobile_mat_type=0),
        "moss": make_pbr_mat("LatMoss", "#487346", metallic=0.0, roughness=0.86, mobile_mat_type=0),
        "cowl": make_pbr_mat("LatDoomCowl", "#1c7847", metallic=0.0, roughness=0.76, sheen=0.25, mobile_mat_type=0),
        "steel": make_pbr_mat("LatSteel", "#a3b1c4", metallic=0.80, roughness=0.26, mobile_mat_type=1),
        "iron": make_pbr_mat("LatWroughtIron", "#3c4654", metallic=0.72, roughness=0.36, mobile_mat_type=1),
        "gold": make_pbr_mat("LatAntiqueGold", "#d9ab43", metallic=0.80, roughness=0.28, mobile_mat_type=1),
        "ember": make_pbr_mat(
            "LatArcaneEmber", "#0b8c3c", metallic=0.0, roughness=0.28,
            emission_hex="#0ca646", emission_strength=1.1, mobile_mat_type=3,
        ),
        "emerald": make_pbr_mat(
            "LatArcaneEmerald", "#14e860", metallic=0.0, roughness=0.22,
            emission_hex="#14eb62", emission_strength=1.9, mobile_mat_type=3,
        ),
        "emerald_core": make_pbr_mat(
            "LatEmeraldCore", "#9cffbe", metallic=0.0, roughness=0.20,
            emission_hex="#8cffb6", emission_strength=2.6, mobile_mat_type=3,
        ),
    }


def build_latveria_elev():
    """5.1 Gothic Castle Battlement & Arcane Dais (flat walkable top EXACT z=0.440)."""
    clear_scene()
    m = _latveria_mats()
    objs = []

    # 1. Stepped Carved Dark-Slate Granite Base Plinth (0.98 x 0.98, z=0.000..0.072)
    objs.append(add_chamfer_box("PlinthBase", (0, 0, 0.028), (0.98, 0.98, 0.056), None, m["granite"], bevel=0.004))
    objs.append(add_chamfer_box("PlinthStep", (0, 0, 0.068), (0.93, 0.93, 0.032), None, m["stone_hi"], bevel=0.0))

    # 2. Recessed Deep-Basalt Core Masonry (z=0.075..0.375)
    objs.append(add_chamfer_box("MasonryCore", (0, 0, 0.225), (0.81, 0.81, 0.300), None, m["basalt"], bevel=0.0))

    # 3. 4 Carved Corner Battlement Buttresses + Muted-Gold Corner Trim Clasps!
    for sx in (-1, 1):
        for sy in (-1, 1):
            px, py = sx * 0.412, sy * 0.412
            objs.append(add_chamfer_box(f"CornerButtress_{sx}_{sy}", (px, py, 0.225), (0.150, 0.150, 0.310), None, m["granite"], bevel=0.0))
            # Muted-gold corner metal bracket wrapping top edge (outside r > 0.44, z <= 0.450)
            objs.append(add_chamfer_box(f"GoldCornerCap_{sx}_{sy}", (sx * 0.458, sy * 0.458, 0.432), (0.068, 0.068, 0.036), None, m["gold"], bevel=0.0))
            objs.append(add_chamfer_box(f"GoldCornerBand_{sx}_{sy}", (px, py, 0.215), (0.158, 0.158, 0.026), None, m["gold"], bevel=0.0))

    # 4. Medieval Stepped Stone Arch Moldings & Glowing Emerald Rune Strips on ALL 4 Sides!
    for side_idx in range(4):
        rm = rot_deg(0, 0, side_idx * 90.0)
        def _pt(x, y, z):
            return rm @ Vector((x, y, z))

        for px in (-0.125, 0.125):
            objs.append(add_chamfer_box(f"ArcadePier_{side_idx}_{px}", _pt(px, -0.435, 0.215), (0.058, 0.070, 0.270), rm, m["stone_hi"], bevel=0.0))

        for bay_x in (-0.245, 0.0, 0.245):
            objs.append(add_bar(f"ArchL_{side_idx}_{bay_x}", _pt(bay_x - 0.095, -0.446, 0.265), _pt(bay_x, -0.446, 0.348), 0.036, 0.052, m["stone_hi"]))
            objs.append(add_bar(f"ArchR_{side_idx}_{bay_x}", _pt(bay_x + 0.095, -0.446, 0.265), _pt(bay_x, -0.446, 0.348), 0.036, 0.052, m["stone_hi"]))
            objs.append(add_chamfer_box(f"BayRune_{side_idx}_{bay_x}", _pt(bay_x, -0.412, 0.205), (0.034, 0.018, 0.185), rm, m["emerald"], bevel=0.0))

        objs.append(add_chamfer_box(f"CorniceRune_{side_idx}", _pt(0.0, -0.456, 0.366), (0.66, 0.022, 0.022), rm, m["emerald"], bevel=0.0))
        for di in (-0.26, 0.0, 0.26):
            objs.append(add_chamfer_box(f"Corbel_{side_idx}_{di}", _pt(di, -0.468, 0.394), (0.105, 0.044, 0.034), rm, m["stone_hi"], bevel=0.0))

    # 5. Top Battlement Cornice & Walkable Carved Stone Deck (6mm layer steps -> ZERO Z-FIGHTING!)
    # Cornice top = 0.424
    objs.append(add_chamfer_box("UpperCornice", (0, 0, 0.404), (0.974, 0.974, 0.040), None, m["granite"], bevel=0.003))
    # Light-slate flagstone bed top = 0.430 (6mm above cornice!)
    objs.append(add_chamfer_box("WalkableStoneTop", (0, 0, 0.426), (0.86, 0.86, 0.008), None, m["stone_hi"], bevel=0.0))
    # Distinct darker-granite carved octagonal courtyard floor cleanly 6mm proud (top = 0.436!)
    objs.append(add_extruded_poly("FloorOctagon", oct_pts(0.32, 0.414), 0.429, 0.436, m["granite"], bevel=0.0))
    # Brass cross-line & emerald corner runes cleanly 6mm proud (top = 0.442 / 0.436!)
    objs.append(add_chamfer_box("FloorCrossX", (0, 0, 0.439), (0.50, 0.020, 0.006), None, m["gold"], bevel=0.0))
    objs.append(add_chamfer_box("FloorCrossY", (0, 0, 0.439), (0.020, 0.50, 0.006), None, m["gold"], bevel=0.0))
    for ai in range(4):
        rm = rot_deg(0, 0, ai * 90.0 + 45.0)
        objs.append(add_chamfer_box(f"TopRune_{ai}", rm @ Vector((0, -0.37, 0.433)), (0.095, 0.022, 0.006), rm, m["emerald"], bevel=0.0))

    validate_and_export_terrain("terrain_latveria_elev", objs, MODELS_DIR, MOBILE_DIR, kind='elev', mobile_target_tris=220)


def build_latveria_block_a():
    """5.2 Iron Doom-Monarch Statue Obelisk (gothic plinth + hooded iron monarch bust, z=0..1.38)."""
    clear_scene()
    m = _latveria_mats()
    objs = []

    # 1. Imposing Carved Gothic Stone Plinth (z=0.000..0.68)
    objs.append(add_extruded_poly("PlinthFoot", rect_chamfer_pts(0.42, 0.39, 0.08), 0.000, 0.085, m["granite"], bevel=0.004))
    objs.append(add_extruded_poly("PlinthStep", rect_chamfer_pts(0.35, 0.32, 0.06), 0.080, 0.165, m["stone_hi"], bevel=0.0))
    shaft_rings = [
        [(x, y, 0.160) for (x, y) in rect_chamfer_pts(0.30, 0.27, 0.05)],
        [(x, y, 0.595) for (x, y) in rect_chamfer_pts(0.25, 0.22, 0.045)],
    ]
    objs.append(add_lofted_mesh("PlinthShaft", shaft_rings, None, (0, 0, 0), m["granite"], smooth=False))
    for sy in (-1, 1):
        objs.append(add_chamfer_box(f"FrontNiche_{sy}", (0, sy * 0.242, 0.38), (0.22, 0.030, 0.34), None, m["basalt"], bevel=0.0))
        objs.append(add_chamfer_box(f"PlinthRune_{sy}", (0, sy * 0.256, 0.38), (0.042, 0.016, 0.26), None, m["emerald"], bevel=0.0))
        objs.append(add_bar(f"NicheArchL_{sy}", (-0.11, sy * 0.262, 0.49), (0.0, sy * 0.262, 0.57), 0.024, 0.024, m["gold"]))
        objs.append(add_bar(f"NicheArchR_{sy}", (0.11, sy * 0.262, 0.49), (0.0, sy * 0.262, 0.57), 0.024, 0.024, m["gold"]))

    objs.append(add_extruded_poly("CapitalLo", rect_chamfer_pts(0.31, 0.27, 0.055), 0.585, 0.640, m["stone_hi"], bevel=0.0))
    objs.append(add_extruded_poly("CapitalHi", rect_chamfer_pts(0.35, 0.30, 0.060), 0.635, 0.685, m["granite"], bevel=0.004))

    # Flanking Antique-Gold Heraldic Shields on Left & Right Sides of the Plinth (emerald gem seated flush at shield center!)
    shield_2d = [
        (-0.115, 0.155), (0.115, 0.155),
        (0.115, 0.015), (0.078, -0.095),
        (0.0, -0.165), (-0.078, -0.095), (-0.115, 0.015),
    ]
    for sx in (-1, 1):
        sh_rot = rot_deg(90, 0, sx * 75.0)
        sh_pos = Vector((sx * 0.305, -0.04, 0.38))
        objs.append(add_extruded_poly(f"GoldShield_{sx}", shield_2d, -0.016, 0.016, m["gold"], rot_mat3=sh_rot, offset=sh_pos, bevel=0.0))
        objs.append(add_extruded_poly(f"ShieldInner_{sx}", [(x * 0.72, y * 0.72) for x, y in shield_2d], -0.022, 0.022, m["steel"], rot_mat3=sh_rot, offset=sh_pos, bevel=0.0))
        # Outward normal of the extruded shield in local Z is (0, 0, +1) -> world = sh_rot @ (0, 0, 1) -> points outward for sx=+1 or inward for sx=-1
        out_n = sh_rot @ Vector((0, 0, 1))
        if out_n.x * sx < 0:
            out_n = -out_n
        objs.append(add_sphere_ornament(f"ShieldGem_{sx}", sh_pos + out_n * 0.024 + Vector((0, 0, 0.015)), 0.024, None, m["emerald"], u_segs=8, v_segs=5))

    # 2. Menacing Stylized Hooded Iron Monarch Bust (facing -Y, z=0.68..1.38!)
    chest_rings = [
        [(-0.22, -0.13, 0.685), (0.22, -0.13, 0.685), (0.26, 0.0, 0.685), (0.20, 0.14, 0.685), (-0.20, 0.14, 0.685), (-0.26, 0.0, 0.685)],
        [(-0.26, -0.16, 0.855), (0.26, -0.16, 0.855), (0.33, 0.0, 0.855), (0.25, 0.17, 0.855), (-0.25, 0.17, 0.855), (-0.33, 0.0, 0.855)],
        [(-0.18, -0.13, 0.965), (0.18, -0.13, 0.965), (0.24, 0.0, 0.965), (0.19, 0.15, 0.965), (-0.19, 0.15, 0.965), (-0.24, 0.0, 0.965)],
    ]
    objs.append(add_lofted_mesh("MonarchTorso", chest_rings, None, (0, 0, 0), m["steel"], smooth=False))
    objs.append(add_chamfer_box("ChestEmeraldDrape", (0, -0.155, 0.78), (0.17, 0.036, 0.18), rot_deg(-8, 0, 0), m["cowl"], bevel=0.004))
    objs.append(add_chamfer_box("ChestGoldTrim", (0, -0.172, 0.86), (0.20, 0.022, 0.028), None, m["gold"], bevel=0.0))

    # Broad Armored Pauldron Shoulder Plates + Twin Iconic Circular Gold Cloak Clasps!
    for sx in (-1, 1):
        objs.append(add_sphere_ornament(f"Pauldron_{sx}", (sx * 0.27, 0.0, 0.89), (0.125, 0.145, 0.095), rot_deg(0, sx * -22, 0), m["steel"], u_segs=10, v_segs=7))
        objs.append(add_torus_ring(f"PauldronTrim_{sx}", (sx * 0.29, 0.0, 0.855), 0.105, 0.014, rot_deg(0, sx * -28, 0), m["gold"], major_seg=10, minor_seg=4))
        objs.append(add_clean_cyl(f"CloakClasp_{sx}", (sx * 0.135, -0.155, 0.915), 0.044, 0.044, 0.024, rot_deg(82, 0, sx * -16), m["gold"], segs=10))
        objs.append(add_clean_cyl(f"ClaspPin_{sx}", (sx * 0.135, -0.168, 0.915), 0.018, 0.018, 0.016, rot_deg(82, 0, sx * -16), m["emerald"], segs=8))
    objs.append(add_arch_curve("ClaspChain", (0, -0.165, 0.905), 0.125, -0.042, 0.011, m["gold"], start_deg=10, end_deg=170, segs=8, cross_segs=5))

    # 3. Sculpted Deep-Emerald Draped Gothic Cowl & Hood (z=0.90..1.38!)
    objs.append(add_chamfer_box("CowlBackMantle", (0, 0.135, 0.84), (0.48, 0.13, 0.30), rot_deg(12, 0, 0), m["cowl"], bevel=0.018, smooth=True))
    hood_sections = [
        [(-0.165, -0.11, 0.94), (-0.175, -0.135, 1.12), (-0.115, -0.160, 1.27), (0.0, -0.175, 1.375),
         (0.115, -0.160, 1.27), (0.175, -0.135, 1.12), (0.165, -0.11, 0.94), (0.0, -0.05, 0.92)],
        [(-0.185, 0.02, 0.93), (-0.200, 0.02, 1.14), (-0.135, 0.02, 1.30), (0.0, 0.01, 1.380),
         (0.135, 0.02, 1.30), (0.200, 0.02, 1.14), (0.185, 0.02, 0.93), (0.0, 0.05, 0.91)],
        [(-0.135, 0.17, 0.94), (-0.145, 0.19, 1.11), (-0.090, 0.21, 1.24), (0.0, 0.22, 1.285),
         (0.090, 0.21, 1.24), (0.145, 0.19, 1.11), (0.135, 0.17, 0.94), (0.0, 0.16, 0.93)],
    ]
    objs.append(add_lofted_mesh("MonarchHood", hood_sections, None, (0, 0, 0), m["cowl"], cap_start=False, cap_end=True, smooth=True))
    # Subtle antique-gold royal trim piping hugging the pointed front hood arch!
    hood_rim_pts = [
        (-0.165, -0.118, 0.95), (-0.175, -0.142, 1.12), (-0.115, -0.168, 1.27),
        (0.0, -0.182, 1.375), (0.115, -0.168, 1.27), (0.175, -0.142, 1.12), (0.165, -0.118, 0.95),
    ]
    objs.append(add_tapered_curve_mesh("HoodGoldPiping", hood_rim_pts, 0.011, m["gold"], segs=5))
    objs.append(add_sphere_ornament("HoodShadow", (0, -0.01, 1.13), (0.145, 0.125, 0.165), None, m["basalt"], u_segs=10, v_segs=7))

    # 4. Metallic Brushed-Steel Mask Faceplate + Riveted Grille + Piercing Glowing Emerald Eyes!
    mask_rings = [
        [(-0.070, -0.085, 0.975), (0.0, -0.122, 0.968), (0.070, -0.085, 0.975), (0.068, 0.01, 0.985), (-0.068, 0.01, 0.985)],
        [(-0.096, -0.095, 1.085), (0.0, -0.142, 1.078), (0.096, -0.095, 1.085), (0.092, 0.02, 1.095), (-0.092, 0.02, 1.095)],
        [(-0.105, -0.095, 1.185), (0.0, -0.145, 1.182), (0.105, -0.095, 1.185), (0.098, 0.02, 1.195), (-0.098, 0.02, 1.195)],
        [(-0.082, -0.070, 1.265), (0.0, -0.115, 1.268), (0.082, -0.070, 1.265), (0.075, 0.02, 1.260), (-0.075, 0.02, 1.260)],
    ]
    objs.append(add_lofted_mesh("IronMask", mask_rings, None, (0, 0, 0), m["steel"], smooth=False))
    objs.append(add_chamfer_box("MaskBrowL", (-0.044, -0.132, 1.190), (0.074, 0.040, 0.026), rot_deg(0, -14, -18), m["steel"], bevel=0.0))
    objs.append(add_chamfer_box("MaskBrowR", (0.044, -0.132, 1.190), (0.074, 0.040, 0.026), rot_deg(0, 14, 18), m["steel"], bevel=0.0))
    objs.append(add_chamfer_box("MaskNose", (0.0, -0.144, 1.125), (0.026, 0.042, 0.082), rot_deg(-12, 0, 0), m["steel"], bevel=0.0))
    objs.append(add_chamfer_box("MouthGrille", (0.0, -0.132, 1.032), (0.095, 0.026, 0.056), None, m["basalt"], bevel=0.0))
    for gx in (-0.032, 0.0, 0.032):
        objs.append(add_chamfer_box(f"GrilleBar_{gx}", (gx, -0.146, 1.032), (0.012, 0.012, 0.054), None, m["steel"], bevel=0.0))
    for sx in (-1, 1):
        objs.append(add_chamfer_box(f"DoomEye_{sx}", (sx * 0.044, -0.138, 1.158), (0.044, 0.020, 0.019), rot_deg(0, sx * 12, sx * 16), m["emerald_core"], bevel=0.0))

    ground_scene_objects(objs, 0.0)
    validate_and_export_terrain("terrain_latveria_block_a", objs, MODELS_DIR, MOBILE_DIR, kind='block', mobile_target_tris=280)


def build_latveria_block_b():
    """5.3 Latverian Arcane Brazier Spire (turret column + iron cauldron + 3-tone emerald crystal flames, z=0..1.36)."""
    clear_scene()
    m = _latveria_mats()
    objs = []

    # 1. Stepped Octagonal Gothic Stone Base (z=0.000..0.22)
    objs.append(add_extruded_poly("BrazierFoot", oct_pts(0.415, 0.414), 0.000, 0.080, m["granite"], bevel=0.004))
    objs.append(add_extruded_poly("BrazierStep", oct_pts(0.325, 0.414), 0.075, 0.175, m["stone_hi"], bevel=0.0))

    # 2. Tall Fluted Octagonal Gothic Stone Turret Column (z=0.17..0.85)
    col_rings = [
        [(x, y, 0.170) for (x, y) in oct_pts(0.245, 0.414)],
        [(x, y, 0.480) for (x, y) in oct_pts(0.195, 0.414)],
        [(x, y, 0.785) for (x, y) in oct_pts(0.215, 0.414)],
        [(x, y, 0.855) for (x, y) in oct_pts(0.275, 0.414)],
    ]
    objs.append(add_lofted_mesh("TurretColumn", col_rings, None, (0, 0, 0), m["granite"], smooth=False))

    # 4 Sweeping Wrought-Iron Flying Buttress Straps + Glowing Emerald Vertical Runes!
    for ai in range(4):
        rm = rot_deg(0, 0, ai * 90.0 + 45.0)
        p_bot = rm @ Vector((0, -0.355, 0.080))
        p_mid = rm @ Vector((0, -0.235, 0.460))
        p_top = rm @ Vector((0, -0.275, 0.850))
        objs.append(add_bar(f"ButtressLo_{ai}", p_bot, p_mid, 0.048, 0.056, m["iron"]))
        objs.append(add_bar(f"ButtressHi_{ai}", p_mid, p_top, 0.044, 0.050, m["iron"]))
        rm_card = rot_deg(0, 0, ai * 90.0)
        objs.append(add_chamfer_box(f"ShaftRune_{ai}", rm_card @ Vector((0, -0.210, 0.49)), (0.036, 0.018, 0.42), rm_card, m["emerald"], bevel=0.0))

    # 2 Riveted Wrought-Iron Tension Bands with Antique-Gold Studs
    for bz, br in [(0.34, 0.228), (0.64, 0.218)]:
        objs.append(add_clean_cyl(f"IronBand_{bz}", (0, 0, bz), br, br, 0.046, None, m["iron"], segs=8, smooth=False))
        for si in range(4):
            ang = 2.0 * math.pi * si / 4.0 + math.pi / 4.0
            objs.append(add_chamfer_box(f"Stud_{bz}_{si}", (math.cos(ang) * (br + 0.008), math.sin(ang) * (br + 0.008), bz), (0.028, 0.028, 0.028), rot_deg(0, 0, math.degrees(ang)), m["gold"], bevel=0.0))

    # 3. Ornate Wrought-Iron Cauldron Brazier Bowl (z=0.84..1.05)
    bowl_rings = [
        [(math.cos(a) * 0.21, math.sin(a) * 0.21, 0.845) for a in [2 * math.pi * i / 10 for i in range(10)]],
        [(math.cos(a) * 0.34, math.sin(a) * 0.34, 0.945) for a in [2 * math.pi * i / 10 for i in range(10)]],
        [(math.cos(a) * 0.36, math.sin(a) * 0.36, 1.035) for a in [2 * math.pi * i / 10 for i in range(10)]],
    ]
    objs.append(add_lofted_mesh("CauldronBowl", bowl_rings, None, (0, 0, 0), m["iron"], smooth=False))
    objs.append(add_torus_ring("BowlGoldRim", (0, 0, 1.028), 0.355, 0.024, None, m["gold"], major_seg=12, minor_seg=5))
    for si in range(8):
        ang = 2.0 * math.pi * si / 8.0
        ca, sa = math.cos(ang), math.sin(ang)
        objs.append(add_prism_shard(
            f"RimSpike_{si}",
            (ca * 0.345, sa * 0.345, 0.98),
            0.030, 0.135,
            rot_deg(0, 0, math.degrees(ang)) @ rot_deg(0, 26, 0),
            m["iron"], sides=4, tip_ratio=0.45,
        ))
    # Deep glowing emerald ember bed inside cauldron (contrasts crisply with bright crystal flames!)
    objs.append(add_clean_cyl("EmberBed", (0, 0, 1.015), 0.315, 0.295, 0.034, None, m["ember"], segs=10))

    # 4. Blazing 3-Tone Sculpted Glowing Emerald-Green Arcane Crystal Flames (z=1.00..1.36!)
    objs.append(add_prism_shard("FlameCoreMain", (0.0, 0.0, 0.99), 0.095, 0.370, rot_deg(4, -3, 12), m["emerald_core"], sides=6, tip_ratio=0.50))
    objs.append(add_prism_shard("FlameCoreSub", (-0.05, -0.04, 1.00), 0.068, 0.280, rot_deg(-14, -10, 35), m["emerald_core"], sides=5, tip_ratio=0.48))

    flame_specs = [
        (0.11, -0.07, 0.070, 0.29, -18, 16, 15),
        (-0.12, -0.08, 0.068, 0.27, -20, -18, 45),
        (0.02, -0.14, 0.066, 0.26, -24, 4, 80),
        (0.14, 0.08, 0.066, 0.27, 16, 20, 120),
        (-0.13, 0.10, 0.068, 0.28, 18, -16, 175),
        (0.01, 0.14, 0.064, 0.25, 22, -6, 225),
    ]
    for fi, (fx, fy, fr, fh, fp, froll, fyaw) in enumerate(flame_specs):
        objs.append(add_prism_shard(
            f"ArcaneFlame_{fi}", (fx, fy, 0.99), fr, fh,
            rot_deg(fp, froll, fyaw), m["emerald"], sides=5, tip_ratio=0.48,
        ))

    ground_scene_objects(objs, 0.0)
    validate_and_export_terrain("terrain_latveria_block_b", objs, MODELS_DIR, MOBILE_DIR, kind='block', mobile_target_tris=270)


def build_latveria_hind():
    """5.4 Shattered Gargoyle Masonry & Emerald Shards (low courtyard cover z=0..0.29)."""
    clear_scene()
    m = _latveria_mats()
    objs = []

    # 1. Broken Gothic Arch Keystone & Shattered Gargoyle Wing Block (rear-left, z=0..0.28)
    objs.append(add_chamfer_box("ArchRubbleBase", (-0.21, 0.20, 0.075), (0.28, 0.22, 0.150), rot_deg(0, 0, 22), m["granite"], bevel=0.006))
    objs.append(add_chamfer_box("GothicKeystone", (-0.24, 0.22, 0.190), (0.16, 0.14, 0.145), rot_deg(12, -16, 26), m["stone_hi"], bevel=0.006))
    wing_pts = [(0.0, 0.0), (0.18, 0.02), (0.22, 0.12), (0.13, 0.16), (0.04, 0.11)]
    objs.append(add_extruded_poly("GargoyleWing", wing_pts, -0.018, 0.018, m["stone_hi"], rot_mat3=rot_deg(78, -14, 34), offset=(-0.29, 0.11, 0.12), bevel=0.0))
    objs.append(add_jagged_rock("MossPatch1", (-0.11, 0.27, 0.045), (0.10, 0.08, 0.055), m["moss"], seed=11))

    # 2. Fallen Brushed-Steel Latverian Heraldic Shield resting on rubble (front-right, z=0..0.20)
    objs.append(add_jagged_rock("ShieldRock", (0.25, -0.18, 0.055), (0.12, 0.10, 0.075), m["granite"], seed=23))
    shield_2d = [
        (-0.11, 0.14), (0.11, 0.14),
        (0.11, 0.01), (0.072, -0.09),
        (0.0, -0.155), (-0.072, -0.09), (-0.11, 0.01),
    ]
    sh_rot = rot_deg(36, -18, -32)
    sh_pos = Vector((0.20, -0.22, 0.095))
    objs.append(add_extruded_poly("FallenShieldRim", shield_2d, -0.014, 0.014, m["gold"], rot_mat3=sh_rot, offset=sh_pos, bevel=0.0))
    objs.append(add_extruded_poly("FallenShieldFace", [(x * 0.78, y * 0.78) for x, y in shield_2d], -0.019, 0.019, m["steel"], rot_mat3=sh_rot, offset=sh_pos, bevel=0.0))

    # 3. Glowing Emerald Mystic Crystal Splinters erupting from cracked stones (z=0..0.285!)
    objs.append(add_jagged_rock("CrystalBaseL", (-0.26, -0.22, 0.042), (0.13, 0.11, 0.064), m["basalt"], seed=31))
    objs.append(add_prism_shard("ShardL1", (-0.27, -0.22, 0.025), 0.050, 0.245, rot_deg(-14, 12, 20), m["emerald"], sides=6, tip_ratio=0.38))
    objs.append(add_prism_shard("ShardL2", (-0.21, -0.27, 0.020), 0.036, 0.185, rot_deg(18, 22, 65), m["emerald_core"], sides=5, tip_ratio=0.38))
    objs.append(add_prism_shard("ShardL3", (-0.33, -0.17, 0.020), 0.032, 0.148, rot_deg(-22, -16, 120), m["emerald"], sides=5, tip_ratio=0.38))

    objs.append(add_jagged_rock("CrystalBaseR", (0.26, 0.21, 0.045), (0.13, 0.12, 0.068), m["granite"], seed=47))
    objs.append(add_jagged_rock("MossPatch2", (0.31, 0.13, 0.032), (0.08, 0.07, 0.042), m["moss"], seed=53))
    objs.append(add_prism_shard("ShardR1", (0.26, 0.22, 0.025), 0.045, 0.225, rot_deg(12, -18, 40), m["emerald"], sides=6, tip_ratio=0.38))
    objs.append(add_prism_shard("ShardR2", (0.20, 0.28, 0.020), 0.032, 0.155, rot_deg(-16, 14, 150), m["emerald_core"], sides=5, tip_ratio=0.38))

    objs.append(add_chamfer_box("PaverSlab1", (-0.02, -0.34, 0.028), (0.18, 0.13, 0.056), rot_deg(0, 4, -12), m["stone_hi"], bevel=0.0))
    objs.append(add_chamfer_box("PaverSlab2", (0.06, 0.33, 0.024), (0.16, 0.12, 0.048), rot_deg(3, 0, 16), m["granite"], bevel=0.0))

    ground_scene_objects(objs, 0.0)
    validate_and_export_terrain("terrain_latveria_hind", objs, MODELS_DIR, MOBILE_DIR, kind='hind', mobile_target_tris=190)


# ===========================================================================
# MAP 6: GRAND SANCTUM NEXUS (`nexus` — Multiverse Sanctum Sanctorum)
# ===========================================================================

def _nexus_mats():
    return {
        "burgundy": make_pbr_mat("NexBurgundyMarble", "#7a2737", metallic=0.02, roughness=0.60, mobile_mat_type=0),
        "mahogany": make_pbr_mat("NexMahogany", "#422219", metallic=0.0, roughness=0.72, mobile_mat_type=0),
        "ivory": make_pbr_mat("NexIvoryStone", "#ccb999", metallic=0.0, roughness=0.76, mobile_mat_type=0),
        "brass": make_pbr_mat("NexAntiqueBrass", "#e0ad42", metallic=0.82, roughness=0.25, mobile_mat_type=1),
        "bronze": make_pbr_mat("NexDarkBronze", "#855f30", metallic=0.72, roughness=0.34, mobile_mat_type=1),
        "gold_glow": make_pbr_mat(
            "NexGoldGlow", "#ffaa14", metallic=0.0, roughness=0.22,
            emission_hex="#ffa614", emission_strength=2.2, mobile_mat_type=3,
        ),
        "spark_bright": make_pbr_mat(
            "NexSparkBright", "#ffe066", metallic=0.0, roughness=0.20,
            emission_hex="#ffd240", emission_strength=2.6, mobile_mat_type=3,
        ),
        # Rich translucent fiery burnt-amber portal field so the glowing golden spark ring & swirling vortex rings pop!
        "portal_disc": make_pbr_mat(
            "NexPortalDisc", "#c2440a", metallic=0.0, roughness=0.20, alpha=0.48,
            emission_hex="#cf5310", emission_strength=0.65, mobile_mat_type=4,
        ),
        "portal_core": make_pbr_mat(
            "NexPortalCore", "#591d8c", metallic=0.0, roughness=0.20, alpha=0.55,
            emission_hex="#732ab8", emission_strength=0.55, mobile_mat_type=4,
        ),
        # Rich faceted royal-violet amethyst astral crystal (keeps crisp facet shading instead of clipping flat pink!)
        "violet_crystal": make_pbr_mat(
            "NexVioletCrystal", "#7c22e8", metallic=0.14, roughness=0.20,
            emission_hex="#8229eb", emission_strength=1.45, mobile_mat_type=3,
        ),
        "violet_core": make_pbr_mat(
            "NexVioletCore", "#d59eff", metallic=0.0, roughness=0.18,
            emission_hex="#c980ff", emission_strength=2.2, mobile_mat_type=3,
        ),
        "book_red": make_pbr_mat("NexBookRed", "#962030", metallic=0.0, roughness=0.74, mobile_mat_type=0),
        "book_blue": make_pbr_mat("NexBookBlue", "#254b8f", metallic=0.0, roughness=0.74, mobile_mat_type=0),
    }


def build_nexus_elev():
    """6.1 Brass-Trimmed Sanctum Mandala Dais (flat walkable top EXACT z=0.440, ZERO Z-FIGHTING!)."""
    clear_scene()
    m = _nexus_mats()
    objs = []

    # 1. Stepped Dark-Mahogany Architectural Base + Brass Shoe Molding (0.98 x 0.98, z=0.000..0.082)
    objs.append(add_chamfer_box("MahoganyBase", (0, 0, 0.030), (0.98, 0.98, 0.060), None, m["mahogany"], bevel=0.004))
    objs.append(add_chamfer_box("BrassShoe", (0, 0, 0.068), (0.935, 0.935, 0.024), None, m["brass"], bevel=0.0))

    # 2. Rich Burgundy-Marble Recessed Core (z=0.075..0.370)
    objs.append(add_chamfer_box("BurgundyCore", (0, 0, 0.222), (0.86, 0.86, 0.296), None, m["burgundy"], bevel=0.0))

    # 3. 4 Stepped Mahogany & Antique-Brass Corner Pilasters
    for sx in (-1, 1):
        for sy in (-1, 1):
            px, py = sx * 0.422, sy * 0.422
            objs.append(add_chamfer_box(f"CornerWood_{sx}_{sy}", (px, py, 0.225), (0.132, 0.132, 0.305), None, m["mahogany"], bevel=0.0))
            objs.append(add_chamfer_box(f"CornerBrassHi_{sx}_{sy}", (px, py, 0.335), (0.144, 0.144, 0.026), None, m["brass"], bevel=0.0))
            objs.append(add_chamfer_box(f"CornerBrassLo_{sx}_{sy}", (px, py, 0.115), (0.144, 0.144, 0.026), None, m["brass"], bevel=0.0))
            # Delicate antique-brass corner finial strictly outside r > 0.44, z <= 0.448
            objs.append(add_chamfer_box(f"CornerFinial_{sx}_{sy}", (sx * 0.464, sy * 0.464, 0.443), (0.048, 0.048, 0.010), None, m["brass"], bevel=0.0))

    # 4. Sanctum Geometric Brass Trim & Glowing Amber-Gold Mandala Bars on ALL 4 Sides!
    for side_idx in range(4):
        rm = rot_deg(0, 0, side_idx * 90.0)
        def _pt(x, y, z):
            return rm @ Vector((x, y, z))

        objs.append(add_chamfer_box(f"SideGlowHi_{side_idx}", _pt(0.0, -0.440, 0.315), (0.64, 0.018, 0.024), rm, m["gold_glow"], bevel=0.0))
        objs.append(add_chamfer_box(f"SideGlowLo_{side_idx}", _pt(0.0, -0.440, 0.132), (0.64, 0.018, 0.024), rm, m["gold_glow"], bevel=0.0))
        objs.append(add_chamfer_box(f"MandalaBrass_{side_idx}", _pt(0.0, -0.444, 0.224), (0.145, 0.024, 0.145), rm @ rot_deg(0, 45, 0), m["brass"], bevel=0.0))
        objs.append(add_chamfer_box(f"MandalaGlow_{side_idx}", _pt(0.0, -0.453, 0.224), (0.088, 0.014, 0.088), rm @ rot_deg(0, 45, 0), m["gold_glow"], bevel=0.0))
        for bx in (-0.21, 0.21):
            objs.append(add_chamfer_box(f"SideBrassBar_{side_idx}_{bx}", _pt(bx, -0.445, 0.224), (0.028, 0.024, 0.215), rm, m["brass"], bevel=0.0))

    # 5. Stepped Cornice & Walkable Sanctum Mandala Deck (crisp 5.5mm layer steps -> ZERO Z-FIGHTING!)
    objs.append(add_chamfer_box("CorniceBrass", (0, 0, 0.376), (0.945, 0.945, 0.024), None, m["brass"], bevel=0.0))
    # Mahogany outer rim frame top = 0.417
    objs.append(add_chamfer_box("CorniceMahog", (0, 0, 0.400), (0.974, 0.974, 0.034), None, m["mahogany"], bevel=0.003))
    # Burgundy-marble walkable deck bed top = 0.423 (6mm above frame!)
    objs.append(add_chamfer_box("WalkableBurgundy", (0, 0, 0.419), (0.87, 0.87, 0.008), None, m["burgundy"], bevel=0.0))
    # Outer antique-brass octagonal mandala ring top = 0.4285 (5.5mm proud!)
    objs.append(add_extruded_poly("DeckBrassOct", oct_pts(0.365, 0.414), 0.422, 0.4285, m["brass"], bevel=0.0))
    # Inner burgundy marble medallion top = 0.434 (5.5mm proud!)
    objs.append(add_extruded_poly("DeckBurgundyIn", oct_pts(0.315, 0.414), 0.427, 0.434, m["burgundy"], bevel=0.0))
    # Antique-brass cardinal mandala spokes top = 0.4395 (5.5mm proud!)
    objs.append(add_chamfer_box("DeckCrossX", (0, 0, 0.4365), (0.68, 0.024, 0.006), None, m["brass"], bevel=0.0))
    objs.append(add_chamfer_box("DeckCrossY", (0, 0, 0.4365), (0.024, 0.68, 0.006), None, m["brass"], bevel=0.0))
    # Central warm-ivory Sanctum medallion top = 0.4455 (6mm proud above spokes!)
    objs.append(add_extruded_poly("DeckIvoryCenter", oct_pts(0.165, 0.414), 0.438, 0.4455, m["ivory"], bevel=0.0))

    validate_and_export_terrain("terrain_nexus_elev", objs, MODELS_DIR, MOBILE_DIR, kind='elev', mobile_target_tris=220)


def build_nexus_block_a():
    """6.2 Golden Multiverse Sling-Ring Portal Arch (cleanly inside [-0.45,+0.45], translucent swirling vortex, z=0..1.38)."""
    clear_scene()
    m = _nexus_mats()
    objs = []

    # 1. Ornate Stepped Stone-and-Brass Mystic Pedestal (z=0.000..0.31)
    objs.append(add_extruded_poly("PortalBase", rect_chamfer_pts(0.415, 0.275, 0.070), 0.000, 0.078, m["mahogany"], bevel=0.004))
    objs.append(add_extruded_poly("PortalStepBrass", rect_chamfer_pts(0.370, 0.238, 0.060), 0.074, 0.112, m["brass"], bevel=0.0))
    objs.append(add_extruded_poly("PortalDais", rect_chamfer_pts(0.335, 0.208, 0.052), 0.108, 0.260, m["burgundy"], bevel=0.004))
    objs.append(add_extruded_poly("PortalCap", rect_chamfer_pts(0.365, 0.228, 0.058), 0.255, 0.308, m["ivory"], bevel=0.0))

    for sy in (-1, 1):
        objs.append(add_chamfer_box(f"PedestalRune_{sy}", (0, sy * 0.212, 0.184), (0.28, 0.016, 0.044), None, m["gold_glow"], bevel=0.0))
        objs.append(add_chamfer_box(f"PedestalBrassBar_{sy}", (0, sy * 0.245, 0.040), (0.42, 0.020, 0.022), None, m["brass"], bevel=0.0))

    # Twin Ornate Swept Antique-Brass Portal Cradle Pillars anchoring the ring!
    for sx in (-1, 1):
        pts = [
            (sx * 0.31, 0.0, 0.29),
            (sx * 0.365, 0.0, 0.44),
            (sx * 0.395, 0.0, 0.62),
            (sx * 0.375, 0.0, 0.78),
        ]
        rads = [0.040, 0.034, 0.026, 0.018]
        objs.append(add_tapered_curve_mesh(f"CradlePillar_{sx}", pts, rads, m["brass"], segs=7))
        objs.append(add_sphere_ornament(f"CradleOrb_{sx}", (sx * 0.345, 0.0, 0.34), 0.044, None, m["bronze"], u_segs=8, v_segs=5))

    # 2. Tall Glowing Circular Golden Spark-Ring Portal (center z=0.835, cleanly within X=[-0.45,+0.45], Z<=1.38!)
    p_center = Vector((0.0, 0.0, 0.835))
    xz_rot = rot_deg(90.0, 0.0, 0.0)

    # Outer ornate antique-brass Sanctum halo ring + 8 brass directional compass lugs
    objs.append(add_torus_ring("PortalOuterBrass", p_center, 0.390, 0.024, xz_rot, m["brass"], major_seg=20, minor_seg=5))
    for i in range(8):
        ang = 2.0 * math.pi * i / 8.0
        px = math.cos(ang) * 0.398
        pz = p_center.z + math.sin(ang) * 0.398
        objs.append(add_chamfer_box(f"PortalLug_{i}", (px, 0.0, pz), (0.042, 0.056, 0.042), rot_deg(0, -math.degrees(ang) + 45, 0), m["brass"], bevel=0.0))

    # Blazing golden Sling-Ring spark torus!
    objs.append(add_torus_ring("SlingRingGlow", p_center, 0.348, 0.028, xz_rot, m["gold_glow"], major_seg=20, minor_seg=6))

    # 12 Tangential Flying Sling-Ring Golden Spark Streaks spraying off the circular vortex!
    for si in range(12):
        ang = 2.0 * math.pi * si / 12.0
        r_s = 0.362
        sx_p = math.cos(ang) * r_s
        sz_p = p_center.z + math.sin(ang) * r_s
        sy_p = (0.022 if si % 2 == 0 else -0.022)
        tang_deg = math.degrees(ang) + 10.0
        spark_rot = rot_deg(0.0, 90.0 - tang_deg, 0.0)
        h_spark = 0.115 if si % 2 == 0 else 0.090
        if abs(sx_p) > 0.32:
            h_spark *= 0.65
        objs.append(add_prism_shard(f"Spark_{si}", (sx_p, sy_p, sz_p), 0.017, h_spark, spark_rot, m["spark_bright"], sides=4, tip_ratio=0.55))

    # 3. Translucent Swirling Burnt-Amber Energy Disc + Cosmic Violet Dimensional Core + Golden Mandala Vortex!
    objs.append(add_clean_cyl("PortalEnergyDisc", p_center, 0.335, 0.335, 0.012, xz_rot, m["portal_disc"], segs=18))
    objs.append(add_clean_cyl("PortalDimCore", p_center, 0.175, 0.175, 0.018, xz_rot, m["portal_core"], segs=16))
    # Crisp swirling golden vortex rings proud front & back so the dimensional depth reads instantly!
    objs.append(add_torus_ring("VortexRingA", p_center + Vector((0, -0.016, 0)), 0.245, 0.011, xz_rot, m["gold_glow"], major_seg=16, minor_seg=5))
    objs.append(add_torus_ring("VortexRingB", p_center + Vector((0, 0.016, 0)), 0.245, 0.011, xz_rot, m["gold_glow"], major_seg=16, minor_seg=5))
    objs.append(add_torus_ring("VortexCoreRing", p_center, 0.125, 0.011, xz_rot, m["spark_bright"], major_seg=14, minor_seg=5))

    # 4. Orbiting Golden Mystic Runes hovering cleanly forward & back of the portal arch!
    rune_angles = [28, 66, 114, 152, 208, 332]
    for ri, deg in enumerate(rune_angles):
        ang = math.radians(deg)
        rx = math.cos(ang) * 0.388
        rz = p_center.z + math.sin(ang) * 0.388
        ry = -0.095 if ri % 2 == 0 else 0.095
        objs.append(add_chamfer_box(f"OrbitRune_{ri}", (rx, ry, rz), (0.044, 0.014, 0.064), rot_deg(0, -deg + 90, 0), m["spark_bright"], bevel=0.0))

    # Top Sanctum crown finial rune peaking cleanly at z = 1.375!
    objs.append(add_octa_crystal("PortalCrownGem", (0.0, 0.0, 1.305), 0.044, 0.060, 0.068, None, m["spark_bright"], sides=6))

    ground_scene_objects(objs, 0.0)
    validate_and_export_terrain("terrain_nexus_block_a", objs, MODELS_DIR, MOBILE_DIR, kind='block', mobile_target_tris=280)


def build_nexus_block_b():
    """6.3 Sanctum Relic Pedestal & Floating Astral Crystal (faceted royal-violet & gold crystal, z=0..1.36)."""
    clear_scene()
    m = _nexus_mats()
    objs = []

    # 1. Stepped Carved Burgundy-and-Brass Reliquary Base (z=0.000..0.28)
    objs.append(add_extruded_poly("RelicBaseMahog", oct_pts(0.395, 0.414), 0.000, 0.075, m["mahogany"], bevel=0.004))
    objs.append(add_extruded_poly("RelicBaseBrass", oct_pts(0.345, 0.414), 0.072, 0.112, m["brass"], bevel=0.0))
    objs.append(add_extruded_poly("RelicBaseMarble", oct_pts(0.305, 0.414), 0.108, 0.235, m["burgundy"], bevel=0.004))
    objs.append(add_extruded_poly("RelicBaseCollar", oct_pts(0.245, 0.414), 0.230, 0.275, m["bronze"], bevel=0.0))

    # 2. Tall Faceted Burgundy-Marble Reliquary Spire Shaft (z=0.27..0.85)
    spire_rings = [
        [(x, y, 0.270) for (x, y) in oct_pts(0.205, 0.414)],
        [(x, y, 0.560) for (x, y) in oct_pts(0.160, 0.414)],
        [(x, y, 0.775) for (x, y) in oct_pts(0.185, 0.414)],
        [(x, y, 0.855) for (x, y) in oct_pts(0.255, 0.414)],
    ]
    objs.append(add_lofted_mesh("RelicSpireShaft", spire_rings, None, (0, 0, 0), m["burgundy"], smooth=False))

    # 4 Swept Antique-Brass Buttress Ribs & Glowing Violet Arcane Inlay Bars
    for ai in range(4):
        rm = rot_deg(0, 0, ai * 90.0 + 45.0)
        pts = [
            rm @ Vector((0, -0.32, 0.11)),
            rm @ Vector((0, -0.22, 0.34)),
            rm @ Vector((0, -0.19, 0.58)),
            rm @ Vector((0, -0.25, 0.84)),
        ]
        objs.append(add_tapered_curve_mesh(f"SpireRib_{ai}", pts, [0.028, 0.022, 0.018, 0.024], m["brass"], segs=6))
        rm_c = rot_deg(0, 0, ai * 90.0)
        objs.append(add_chamfer_box(f"RelicVioletRune_{ai}", rm_c @ Vector((0, -0.175, 0.52)), (0.032, 0.016, 0.38), rm_c, m["violet_crystal"], bevel=0.0))
        objs.append(add_chamfer_box(f"RelicBaseGlow_{ai}", rm_c @ Vector((0, -0.308, 0.172)), (0.11, 0.014, 0.044), rm_c, m["gold_glow"], bevel=0.0))

    # Ornate Flared Brass Capital Crown Bowl (z=0.84..0.90)
    objs.append(add_torus_ring("RelicCapitalRing", (0, 0, 0.858), 0.245, 0.026, None, m["brass"], major_seg=14, minor_seg=5))
    objs.append(add_clean_cyl("RelicFocusCup", (0, 0, 0.870), 0.145, 0.105, 0.045, None, m["ivory"], segs=10))
    objs.append(add_sphere_ornament("FocusBead", (0, 0, 0.905), 0.040, None, m["gold_glow"], u_segs=8, v_segs=6))

    # 3. 4 Sweeping Ornate Golden Cradle Prongs curving dramatically around the Astral Crystal!
    for ai in range(4):
        rm = rot_deg(0, 0, ai * 90.0 + 45.0)
        prong_pts = [
            rm @ Vector((0, -0.225, 0.855)),
            rm @ Vector((0, -0.285, 0.960)),
            rm @ Vector((0, -0.270, 1.090)),
            rm @ Vector((0, -0.195, 1.195)),
            rm @ Vector((0, -0.155, 1.245)),
        ]
        rads = [0.028, 0.024, 0.020, 0.014, 0.007]
        objs.append(add_tapered_curve_mesh(f"CradleProng_{ai}", prong_pts, rads, m["brass"], segs=6))

    # Tilted Antique-Brass Astrolabe Orbit Ring encircling the floating crystal
    objs.append(add_torus_ring("AstralOrbitRing", (0, 0, 1.150), 0.258, 0.014, rot_deg(32, -22, 15), m["brass"], major_seg=18, minor_seg=5))

    # 4. Levitating Glowing Royal-Violet & Gold Multifaceted Astral Crystal (z=0.94..1.36!)
    cryst_c = Vector((0.0, 0.0, 1.150))
    cryst_rot = rot_deg(6, -5, 18)
    objs.append(add_octa_crystal("AstralCrystal", cryst_c, 0.118, 0.205, 0.210, cryst_rot, m["violet_crystal"], sides=8))
    objs.append(add_torus_ring("CrystalGoldBandA", cryst_c, 0.135, 0.013, cryst_rot @ rot_deg(24, 18, 0), m["gold_glow"], major_seg=14, minor_seg=5))
    objs.append(add_torus_ring("CrystalGoldBandB", cryst_c, 0.132, 0.012, cryst_rot @ rot_deg(-28, -20, 45), m["brass"], major_seg=14, minor_seg=5))

    # 3 Orbiting Glowing Lavender Crystal Satellite Shards!
    sat_specs = [
        (0.24, -0.14, 1.19, 0.026, 0.052, 18, -14),
        (-0.23, -0.12, 1.07, 0.024, 0.048, -16, 20),
        (0.04, 0.24, 1.22, 0.025, 0.050, 14, 12),
    ]
    for si, (sx, sy, sz, sr, sh, sp, sroll) in enumerate(sat_specs):
        objs.append(add_octa_crystal(f"SatShard_{si}", (sx, sy, sz), sr, sh, sh, rot_deg(sp, sroll, si * 55), m["violet_core"], sides=6))

    ground_scene_objects(objs, 0.0)
    validate_and_export_terrain("terrain_nexus_block_b", objs, MODELS_DIR, MOBILE_DIR, kind='block', mobile_target_tris=270)


def build_nexus_hind():
    """6.4 Mystic Tomes, Brass Astrolabe & Runestones (low non-overlapping Sanctum cover z=0..0.295)."""
    clear_scene()
    m = _nexus_mats()
    objs = []

    def _add_spellbook(prefix, pos, size, yaw_deg, cover_mat):
        bx, by, bz = size
        rm = rot_deg(0, 0, yaw_deg)
        c = Vector(pos)
        objs.append(add_chamfer_box(f"{prefix}_Bot", c + rm @ Vector((0, 0, 0.007)), (bx, by, 0.014), rm, cover_mat, bevel=0.0))
        objs.append(add_chamfer_box(f"{prefix}_Top", c + rm @ Vector((0, 0, bz - 0.007)), (bx, by, 0.014), rm, cover_mat, bevel=0.0))
        objs.append(add_chamfer_box(f"{prefix}_Spine", c + rm @ Vector((-bx * 0.47, 0, bz * 0.5)), (0.018, by, bz), rm, cover_mat, bevel=0.0))
        objs.append(add_chamfer_box(f"{prefix}_Pages", c + rm @ Vector((0.006, 0, bz * 0.5)), (bx * 0.90, by * 0.90, bz - 0.024), rm, m["ivory"], bevel=0.0))
        objs.append(add_chamfer_box(f"{prefix}_Clasp", c + rm @ Vector((bx * 0.48, 0, bz * 0.5)), (0.014, 0.036, bz * 0.65), rm, m["brass"], bevel=0.0))
        objs.append(add_chamfer_box(f"{prefix}_Emblem", c + rm @ Vector((0.01, 0, bz + 0.003)), (bx * 0.34, by * 0.34, 0.007), rm @ rot_deg(0, 0, 45), m["brass"], bevel=0.0))

    # 1. Stacked Leather-and-Gold Spellbooks (rear-left cluster, z=0..0.21)
    _add_spellbook("Tome1", (-0.23, 0.21, 0.000), (0.24, 0.18, 0.070), 18.0, m["book_red"])
    _add_spellbook("Tome2", (-0.22, 0.20, 0.070), (0.21, 0.16, 0.066), -12.0, m["book_blue"])
    _add_spellbook("Tome3", (-0.24, 0.19, 0.136), (0.18, 0.14, 0.060), 34.0, m["mahogany"])

    # 2. Miniature Brass Armillary Sphere / Astrolabe (front-right, cleanly separated from candles! z=0..0.292)
    astro_x, astro_y = 0.29, -0.19
    objs.append(add_clean_cyl("AstroFoot", (astro_x, astro_y, 0.014), 0.084, 0.064, 0.028, None, m["bronze"], segs=10))
    objs.append(add_clean_cyl("AstroStem", (astro_x, astro_y, 0.054), 0.020, 0.015, 0.060, None, m["brass"], segs=8))
    astro_c = Vector((astro_x, astro_y, 0.186))
    objs.append(add_torus_ring("AstroRing1", astro_c, 0.095, 0.010, rot_deg(90, 0, 20), m["brass"], major_seg=14, minor_seg=4))
    objs.append(add_torus_ring("AstroRing2", astro_c, 0.091, 0.009, rot_deg(90, 0, -45), m["brass"], major_seg=14, minor_seg=4))
    objs.append(add_torus_ring("AstroRing3", astro_c, 0.085, 0.009, rot_deg(24, -18, 0), m["brass"], major_seg=14, minor_seg=4))
    objs.append(add_tube("AstroAxis", astro_c + Vector((-0.05, 0.03, -0.092)), astro_c + Vector((0.05, -0.03, 0.092)), 0.007, 0.007, m["bronze"], segs=6))
    objs.append(add_sphere_ornament("AstroSun", astro_c, 0.026, None, m["gold_glow"], u_segs=8, v_segs=5))

    # 3. Flickering Golden Ritual Candles on Brass Saucer (rear-center-right, cleanly visible beside astrolabe! z=0..0.245)
    cx, cy = 0.14, 0.28
    objs.append(add_clean_cyl("CandleDish", (cx, cy, 0.012), 0.112, 0.122, 0.024, None, m["brass"], segs=10))
    candle_specs = [
        (0.0, 0.01, 0.028, 0.168),
        (-0.055, -0.035, 0.024, 0.122),
        (0.052, -0.028, 0.022, 0.092),
    ]
    for ci, (ox, oy, cr, ch) in enumerate(candle_specs):
        px, py = cx + ox, cy + oy
        objs.append(add_clean_cyl(f"CandleWax_{ci}", (px, py, 0.022 + ch * 0.5), cr, cr * 0.94, ch, None, m["ivory"], segs=8))
        objs.append(add_prism_shard(f"CandleFlame_{ci}", (px, py, 0.020 + ch), cr * 0.62, 0.055, None, m["spark_bright"], sides=5, tip_ratio=0.58))

    # 4. Glowing Carved Runestone Tiles (front-left perimeter, z=0..0.095)
    objs.append(add_extruded_poly("RunestoneA", oct_pts(0.135, 0.42), 0.000, 0.046, m["ivory"], rot_mat3=rot_deg(0, 0, 14), offset=(-0.25, -0.23, 0.0), bevel=0.0))
    objs.append(add_chamfer_box("RuneGlyphA", (-0.25, -0.23, 0.049), (0.095, 0.095, 0.006), rot_deg(0, 0, 59), m["violet_crystal"], bevel=0.0))
    objs.append(add_extruded_poly("RunestoneB", oct_pts(0.095, 0.42), 0.000, 0.038, m["burgundy"], rot_mat3=rot_deg(12, -8, -22), offset=(-0.12, -0.31, 0.012), bevel=0.0))
    objs.append(add_chamfer_box("RuneGlyphB", (-0.12, -0.31, 0.053), (0.068, 0.068, 0.006), rot_deg(12, -8, 23), m["gold_glow"], bevel=0.0))

    ground_scene_objects(objs, 0.0)
    validate_and_export_terrain("terrain_nexus_hind", objs, MODELS_DIR, MOBILE_DIR, kind='hind', mobile_target_tris=190)


# ===========================================================================
# Main Batch Export & Visual Audit Sheet Render
# ===========================================================================

def main():
    print("\n=== BUILDING HERO-TABLETOP TERRAIN GROUP 2 (MAPS 4-6) — POLISHED PASS 2 ===")
    # Map 4: Helicarrier Deck
    build_helicarrier_elev()
    build_helicarrier_block_a()
    build_helicarrier_block_b()
    build_helicarrier_hind()

    # Map 5: Castle Doom (Latveria)
    build_latveria_elev()
    build_latveria_block_a()
    build_latveria_block_b()
    build_latveria_hind()

    # Map 6: Grand Sanctum Nexus
    build_nexus_elev()
    build_nexus_block_a()
    build_nexus_block_b()
    build_nexus_hind()

    map_rows = [
        ("Helicarrier Deck", [
            "terrain_helicarrier_elev",
            "terrain_helicarrier_block_a",
            "terrain_helicarrier_block_b",
            "terrain_helicarrier_hind",
        ]),
        ("Castle Doom (Latveria)", [
            "terrain_latveria_elev",
            "terrain_latveria_block_a",
            "terrain_latveria_block_b",
            "terrain_latveria_hind",
        ]),
        ("Grand Sanctum Nexus", [
            "terrain_nexus_elev",
            "terrain_nexus_block_a",
            "terrain_nexus_block_b",
            "terrain_nexus_hind",
        ]),
    ]
    render_terrain_audit_sheet(MODELS_DIR, map_rows, AUDIT_PNG)
    print("\n=== TERRAIN GROUP 2 COMPLETE! ===")


if __name__ == "__main__":
    main()
