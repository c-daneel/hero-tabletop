"""
HERO-TABLETOP — Bespoke Map Terrain Group 3 (Blender 5.2.1)

Builds, validates, dual-exports (.glb + WebGL2 mobile .json), and renders studio audit sheet
for all 8 bespoke props of Maps 7–8:

  7. Asgard Bifrost Bridge (asgard_bifrost):
       - terrain_asgard_elev    : Gilded Bifrost Prism Bastion (flat top EXACT z=0.440)
       - terrain_asgard_block_a : Golden Asgardian Winged Gate Pillar (z=0..1.40)
       - terrain_asgard_block_b : Eternal Flame Asgardian Brazier Monument (z=0..1.28)
       - terrain_asgard_hind    : Rainbow Bifrost Crystal Shards & Fallen Norse Shields (z=0..0.30)

  8. Wakanda Citadel Basin (wakanda_basin):
       - terrain_wakanda_elev    : Wakandan Vibranium-Inlaid Sun Terrace (flat top EXACT z=0.440)
       - terrain_wakanda_block_a : Black Panther Vibranium Totem Spire (z=0..1.38)
       - terrain_wakanda_block_b : Wakandan Royal Talon Hover-Skiff (z=0..0.68)
       - terrain_wakanda_hind    : Raw Glowing Vibranium Outcrop & Savanna Foliage (z=0..0.32)
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bpy
import bmesh
from mathutils import Euler, Matrix, Vector

from sculpt_core import (
    add_faceted_cylinder,
    add_sculpted_rock_mound,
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
    add_jagged_rock,
    add_prism_shard,
    add_sphere_ornament,
    add_torus_ring,
    render_terrain_audit_sheet,
    validate_and_export_terrain,
)

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODELS_DIR = os.path.join(_ROOT, "public", "models")
MOBILE_DIR = os.path.join(_ROOT, "blender", "mobile_meshes")
AUDIT_PNG = os.path.join(_ROOT, "qa-artifacts", "terrain_audit", "terrain_group3_audit.png")


# ---------------------------------------------------------------------------
# Crisp Sculpting & Architectural Geometry Helpers
# ---------------------------------------------------------------------------

def add_chamfer_box(name, center, size, rot_mat3, mat, bevel=0.006, smooth=False):
    """Crisp single-segment chamfered architectural block (or sharp 12-tri prism if bevel=0)."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    if bevel > 0.0:
        bmesh.ops.bevel(
            bm,
            geom=list(bm.edges),
            offset=bevel,
            segments=1,
            affect='EDGES',
            clamp_overlap=True,
        )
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


def add_lofted_prism(name, rings_spec, mat, rot_mat3=None, offset=(0.0, 0.0, 0.0), cap_bot=True, cap_top=True, smooth=False):
    """
    Loft a clean closed manifold mesh through a list of (z, [(x, y), ...]) cross-sections
    all having the same vertex count.
    """
    bm = bmesh.new()
    vrings = []
    off = Vector(offset)
    for z, pts_2d in rings_spec:
        ring = []
        for px, py in pts_2d:
            p = Vector((px, py, z))
            if rot_mat3 is not None:
                p = rot_mat3 @ p
            ring.append(bm.verts.new(p + off))
        vrings.append(ring)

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
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    link_obj(obj)
    obj.data.materials.append(mat)
    if smooth:
        set_smooth(obj)
    return obj


def add_slab_3d(name, pts_3d_side_a, pts_3d_side_b, mat, smooth=False):
    """Build a closed 3D faceted plate/fin directly from two matching 3D polygon loops (zero rotation bugs!)."""
    bm = bmesh.new()
    va = [bm.verts.new(Vector(p)) for p in pts_3d_side_a]
    vb = [bm.verts.new(Vector(p)) for p in pts_3d_side_b]
    n = len(va)
    bm.faces.new(list(reversed(va)))
    bm.faces.new(vb)
    for i in range(n):
        ni = (i + 1) % n
        bm.faces.new((va[i], va[ni], vb[ni], vb[i]))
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


def regular_poly_2d(sides, radius, rot_offset_deg=0.0, sx=1.0, sy=1.0):
    pts = []
    off = math.radians(rot_offset_deg)
    for i in range(sides):
        a = off + 2.0 * math.pi * i / sides
        pts.append((math.cos(a) * radius * sx, math.sin(a) * radius * sy))
    return pts


def chamfered_rect_2d(hx, hy, ch):
    """8-point chamfered rectangle centered at (0,0) in counter-clockwise order."""
    ch = min(ch, hx * 0.45, hy * 0.45)
    return [
        (-hx + ch, -hy),
        (hx - ch, -hy),
        (hx, -hy + ch),
        (hx, hy - ch),
        (hx - ch, hy),
        (-hx + ch, hy),
        (-hx, hy - ch),
        (-hx, -hy + ch),
    ]


def clip_objs_to_ground(objs, z_floor=0.0):
    """Guarantee grounded props never poke below z=0.0 when crystals/shields tilt."""
    for o in objs:
        if o.type != 'MESH':
            continue
        mw = o.matrix_world
        inv = mw.inverted_safe()
        changed = False
        for v in o.data.vertices:
            wp = mw @ v.co
            if wp.z < z_floor:
                wp.z = z_floor
                v.co = inv @ wp
                changed = True
        if changed:
            o.data.update()


def add_norse_shield(prefix, center, radius, rot_mat3, m_gold, m_antique, m_blue, m_red):
    """
    Crisp sculpted round Norse battle-shield in local space facing +Z (rotated via rot_mat3):
      - Royal-blue disc + crimson heraldic opposite quadrants
      - Beveled hammered-gold rim ring
      - Crossed golden metal bracing bands
      - Conical antique-gold central boss (umbe)
    """
    objs = []
    c = Vector(center)
    rm = rot_mat3 if rot_mat3 is not None else Matrix.Identity(3)

    objs.append(
        add_faceted_cylinder(
            f"{prefix}_Disc",
            c,
            radius * 0.96,
            radius * 0.94,
            0.020,
            rm,
            m_blue,
            segs=12,
            bevel=0.0,
            smooth=False,
        )
    )

    # Two crimson heraldic wedge quadrants proud on front (+Z) face (lean 4-pt arc)
    for qi, ang_start in enumerate((0.0, math.pi)):
        pts = [(0.0, 0.0)]
        for k in range(4):
            a = ang_start + (math.pi * 0.5) * (k / 3.0)
            pts.append((math.cos(a) * radius * 0.89, math.sin(a) * radius * 0.89))
        objs.append(
            add_extruded_poly(
                f"{prefix}_Quad{qi}",
                pts,
                0.008,
                0.015,
                m_red,
                rot_mat3=rm,
                offset=c,
                bevel=0.0,
            )
        )

    objs.append(
        add_torus_ring(
            f"{prefix}_Rim",
            c + rm @ Vector((0.0, 0.0, 0.004)),
            radius * 0.96,
            0.016,
            rm,
            m_gold,
            major_seg=12,
            minor_seg=5,
        )
    )

    for bi, yaw in enumerate((0.0, 90.0)):
        b_rm = rm @ rot_deg(0.0, 0.0, yaw)
        objs.append(
            add_chamfer_box(
                f"{prefix}_Cross{bi}",
                c + rm @ Vector((0.0, 0.0, 0.0155)),
                (radius * 1.80, 0.018, 0.007),
                b_rm,
                m_gold,
                bevel=0.0,
            )
        )

    objs.append(
        add_faceted_cylinder(
            f"{prefix}_Boss",
            c + rm @ Vector((0.0, 0.0, 0.028)),
            radius * 0.30,
            radius * 0.07,
            0.032,
            rm,
            m_antique,
            segs=8,
            bevel=0.0,
            smooth=True,
        )
    )
    return objs


def add_angled_chevron_bar(name, apex_pt, left_pt, right_pt, half_w, z_thick, mat):
    """Build a sharp V-shaped geometric chevron slab lying in XY (for terrace inlays)."""
    ax, ay, az = apex_pt
    lx, ly, _ = left_pt
    rx, ry, _ = right_pt
    vL = Vector((lx - ax, ly - ay)).normalized()
    vR = Vector((rx - ax, ry - ay)).normalized()
    nL = Vector((-vL.y, vL.x))
    nR = Vector((vR.y, -vR.x))
    bis = (vL + vR).normalized()
    if nL.dot(bis) > 0:
        nL = -nL
    if nR.dot(bis) > 0:
        nR = -nR

    p_apex_out = Vector((ax, ay)) - bis * (half_w * 1.35)
    p_apex_in = Vector((ax, ay)) + bis * (half_w * 1.35)
    p_l_out = Vector((lx, ly)) + nL * half_w
    p_l_in = Vector((lx, ly)) - nL * half_w
    p_r_out = Vector((rx, ry)) + nR * half_w
    p_r_in = Vector((rx, ry)) - nR * half_w

    pts = [
        (p_apex_out.x, p_apex_out.y),
        (p_r_out.x, p_r_out.y),
        (p_r_in.x, p_r_in.y),
        (p_apex_in.x, p_apex_in.y),
        (p_l_in.x, p_l_in.y),
        (p_l_out.x, p_l_out.y),
    ]
    return add_extruded_poly(name, pts, az - z_thick * 0.5, az + z_thick * 0.5, mat, bevel=0.0)


# ---------------------------------------------------------------------------
# Palette Factories
# ---------------------------------------------------------------------------

def make_asgard_mats():
    return {
        "ivory": make_pbr_mat("AsgardIvory", "#f2ead8", roughness=0.66, coat=0.0, mobile_mat_type=0),
        "marble_shade": make_pbr_mat("AsgardMarbleShade", "#cfc2a8", roughness=0.76, coat=0.0, mobile_mat_type=0),
        "cracked": make_pbr_mat("AsgardBasaltCrack", "#56514a", roughness=0.86, coat=0.0, mobile_mat_type=0),
        "gold": make_pbr_mat("AsgardGold", "#f7c84d", metallic=0.78, roughness=0.27, mobile_mat_type=1),
        "antique": make_pbr_mat("AsgardAntiqueGold", "#c68f2c", metallic=0.76, roughness=0.35, mobile_mat_type=1),
        "blue": make_pbr_mat("AsgardCobalt", "#254f94", metallic=0.56, roughness=0.36, mobile_mat_type=1),
        "red": make_pbr_mat("AsgardCrimson", "#bd2d2d", roughness=0.64, coat=0.0, mobile_mat_type=0),
        "cyan": make_pbr_mat("BifrostCyan", "#3ceaff", emission_hex="#2de2ff", emission_strength=2.4, mobile_mat_type=3),
        "magenta": make_pbr_mat("BifrostMagenta", "#f44dff", emission_hex="#e639f6", emission_strength=2.3, mobile_mat_type=3),
        "amber": make_pbr_mat("BifrostAmber", "#ffbe2e", emission_hex="#ffaa14", emission_strength=2.4, mobile_mat_type=3),
        "violet": make_pbr_mat("BifrostViolet", "#9c5cff", emission_hex="#8b4dff", emission_strength=2.3, mobile_mat_type=3),
        "celestial": make_pbr_mat("AsgardCelestialOrb", "#80f3ff", emission_hex="#47e4ff", emission_strength=2.7, mobile_mat_type=3),
        "flame_core": make_pbr_mat("AsgardFlameCore", "#fff4b0", emission_hex="#ffe766", emission_strength=2.8, mobile_mat_type=3),
        "flame_mid": make_pbr_mat("AsgardFlameMid", "#ff9e18", emission_hex="#ff8c00", emission_strength=2.4, mobile_mat_type=3),
        "flame_outer": make_pbr_mat("AsgardFlameOuter", "#ff4f0d", emission_hex="#f23e00", emission_strength=2.2, mobile_mat_type=3),
    }


def make_wakanda_mats():
    return {
        "sandstone": make_pbr_mat("WakandaSandstone", "#d18d57", roughness=0.78, coat=0.0, mobile_mat_type=0),
        "terracotta": make_pbr_mat("WakandaTerracotta", "#a35b34", roughness=0.84, coat=0.0, mobile_mat_type=0),
        # Rich metallic gunmetal-obsidian catches studio bevel highlights crisply!
        "obsidian": make_pbr_mat("WakandaObsidian", "#34394d", metallic=0.62, roughness=0.29, mobile_mat_type=1),
        "obsidian_deep": make_pbr_mat("WakandaObsidianDeep", "#1d202e", metallic=0.58, roughness=0.35, mobile_mat_type=1),
        "basalt": make_pbr_mat("WakandaBasalt", "#383b4a", roughness=0.84, coat=0.0, mobile_mat_type=0),
        "bronze": make_pbr_mat("WakandaBronze", "#dfa34a", metallic=0.78, roughness=0.30, mobile_mat_type=1),
        "bronze_dark": make_pbr_mat("WakandaBronzeDark", "#9a6530", metallic=0.72, roughness=0.36, mobile_mat_type=1),
        "vib_glow": make_pbr_mat("WakandaVibGlow", "#aa47ff", emission_hex="#9429ff", emission_strength=2.3, mobile_mat_type=3),
        "vib_bright": make_pbr_mat("WakandaVibBright", "#cf7dff", emission_hex="#bd4cff", emission_strength=2.4, mobile_mat_type=3),
        "canopy": make_pbr_mat(
            "WakandaCanopy",
            "#8b5ba3",
            metallic=0.35,
            roughness=0.16,
            alpha=0.58,
            emission_hex="#68338a",
            emission_strength=0.55,
            mobile_mat_type=4,
        ),
        "olive": make_pbr_mat("SavannaOlive", "#6f8730", roughness=0.78, coat=0.0, mobile_mat_type=0),
        "gold_green": make_pbr_mat("SavannaGoldGreen", "#a2b43b", roughness=0.75, coat=0.0, mobile_mat_type=0),
        "bark": make_pbr_mat("SavannaBark", "#6a4b30", roughness=0.86, coat=0.0, mobile_mat_type=0),
    }


# ===========================================================================
# MAP 7: ASGARD BIFROST BRIDGE (asgard_bifrost)
# ===========================================================================

def build_asgard_elev():
    """
    Gilded Bifrost Prism Bastion (kind='elev', flat top EXACT z=0.440)
    Gleaming hammered-gold & ivory-marble bastion inlaid with iridescent rainbow-prism
    energy bars and beveled Norse architectural pilaster ribs.
    """
    clear_scene()
    m = make_asgard_mats()
    objs = []

    # 1. Grounded marble base plinth + antique-gold step molding
    objs.append(add_chamfer_box("AsgBasePlinth", (0, 0, 0.045), (0.98, 0.98, 0.090), None, m["marble_shade"], bevel=0.008))
    objs.append(add_chamfer_box("AsgBaseGold", (0, 0, 0.100), (0.94, 0.94, 0.032), None, m["antique"], bevel=0.004))

    # 2. Recessed ivory-marble bastion core
    objs.append(add_chamfer_box("AsgCore", (0, 0, 0.240), (0.86, 0.86, 0.260), None, m["ivory"], bevel=0.005))

    # 3. Beveled Norse architectural corner piers & pilaster ribs + glowing Bifrost side-slits
    for sx in (-1, 1):
        for sy in (-1, 1):
            objs.append(
                add_chamfer_box(
                    f"AsgCornerPier_{sx}_{sy}",
                    (sx * 0.435, sy * 0.435, 0.220),
                    (0.106, 0.106, 0.355),
                    None,
                    m["gold"],
                    bevel=0.006,
                )
            )
            objs.append(
                add_chamfer_box(
                    f"AsgCornerCap_{sx}_{sy}",
                    (sx * 0.435, sy * 0.435, 0.375),
                    (0.115, 0.115, 0.044),
                    None,
                    m["antique"],
                    bevel=0.0,
                )
            )

    side_slit_mats = [m["cyan"], m["magenta"], m["amber"]]
    for face_idx, yaw in enumerate((0, 90, 180, 270)):
        rm = rot_deg(0, 0, yaw)
        objs.append(
            add_chamfer_box(
                f"AsgDado_{face_idx}",
                rm @ Vector((0.0, -0.432, 0.238)),
                (0.72, 0.018, 0.215),
                rm,
                m["marble_shade"],
                bevel=0.0,
            )
        )
        for rx, rw in ((0.0, 0.068), (-0.235, 0.048), (0.235, 0.048)):
            objs.append(
                add_chamfer_box(
                    f"AsgPilaster_{face_idx}_{rx:.2f}",
                    rm @ Vector((rx, -0.452, 0.236)),
                    (rw, 0.052, 0.258),
                    rm,
                    m["gold"],
                    bevel=0.004,
                )
            )
            objs.append(
                add_chamfer_box(
                    f"AsgPilCap_{face_idx}_{rx:.2f}",
                    rm @ Vector((rx, -0.458, 0.345)),
                    (rw * 1.24, 0.058, 0.036),
                    rm,
                    m["antique"],
                    bevel=0.0,
                )
            )
        for si, (sx_pos, smat) in enumerate(((-0.118, side_slit_mats[face_idx % 3]), (0.118, side_slit_mats[(face_idx + 1) % 3]))):
            objs.append(
                add_chamfer_box(
                    f"AsgSidePrism_{face_idx}_{si}",
                    rm @ Vector((sx_pos, -0.440, 0.238)),
                    (0.046, 0.022, 0.188),
                    rm,
                    smat,
                    bevel=0.0,
                )
            )

    # 4. Flared hammered-gold upper cornice + Walkable flat deck with crisp >=5.5mm layer steps (ZERO Z-FIGHTING!)
    objs.append(add_chamfer_box("AsgCornice", (0, 0, 0.376), (0.97, 0.97, 0.040), None, m["gold"], bevel=0.006))
    # Ivory marble deck bed top = 0.425
    objs.append(add_chamfer_box("AsgTopDeck", (0, 0, 0.409), (0.98, 0.98, 0.032), None, m["ivory"], bevel=0.003))

    # 5. Iridescent Rainbow-Prism Energy Bars cleanly 6mm proud above deck (top = 0.431), rails cleanly 6mm proud (top = 0.431 non-overlapping!)
    prism_bands = [
        (-0.275, 0.050, m["violet"]),
        (-0.145, 0.056, m["cyan"]),
        (0.000, 0.064, m["amber"]),
        (0.145, 0.056, m["magenta"]),
        (0.275, 0.050, m["cyan"]),
    ]
    for bi, (bx, bw, bmat) in enumerate(prism_bands):
        objs.append(add_chamfer_box(f"AsgTopPrism_{bi}", (bx, 0.0, 0.428), (bw, 0.79, 0.006), None, bmat, bevel=0.0))

    for ri, rx in enumerate((-0.340, -0.210, -0.075, 0.075, 0.210, 0.340)):
        objs.append(add_chamfer_box(f"AsgTopRail_{ri}", (rx, 0.0, 0.428), (0.020, 0.79, 0.006), None, m["gold"], bevel=0.0))

    # Transverse Norse gold threshold bars at front & back (cleanly separated in Y from prism_bands & rails -> top = 0.437!)
    for sy in (-1, 1):
        objs.append(add_chamfer_box(f"AsgBridgeBar_{sy}", (0.0, sy * 0.415, 0.432), (0.76, 0.024, 0.010), None, m["antique"], bevel=0.0))

    # Center medallion 6mm proud above prism bars (top = 0.437), jewel 6mm proud above medallion (top = 0.443!)
    objs.append(add_extruded_poly("AsgCenterMedallion", regular_poly_2d(8, 0.135, 22.5), 0.428, 0.437, m["gold"], bevel=0.0))
    objs.append(add_extruded_poly("AsgCenterJewel", regular_poly_2d(4, 0.072, 0.0), 0.435, 0.443, m["cyan"], bevel=0.0))

    # 6. Low gilded perimeter rim trim STRICTLY at |x|,|y| > 0.445, non-overlapping corners, max z = 0.448!
    objs.append(add_chamfer_box("AsgRimEdge_0", (0.0, -0.471, 0.438), (0.96, 0.036, 0.020), None, m["gold"], bevel=0.002))
    objs.append(add_chamfer_box("AsgRimEdge_2", (0.0, 0.471, 0.438), (0.96, 0.036, 0.020), None, m["gold"], bevel=0.002))
    objs.append(add_chamfer_box("AsgRimEdge_1", (-0.471, 0.0, 0.438), (0.036, 0.888, 0.020), None, m["gold"], bevel=0.002))
    objs.append(add_chamfer_box("AsgRimEdge_3", (0.471, 0.0, 0.438), (0.036, 0.888, 0.020), None, m["gold"], bevel=0.002))

    validate_and_export_terrain("terrain_asgard_elev", objs, MODELS_DIR, MOBILE_DIR, kind="elev", mobile_target_tris=220)


def build_asgard_block_a():
    """
    Golden Asgardian Winged Gate Pillar (kind='block', z=0..1.40)
    Towering fluted gold-and-marble Norse column flanked by dramatic sweeping sculpted
    golden eagle-wings near the crown and topped with a blazing celestial sky-blue Bifrost beacon orb!
    """
    clear_scene()
    m = make_asgard_mats()
    objs = []

    # 1. Stepped octagonal temple base (z = 0.00 .. 0.24)
    objs.append(add_extruded_poly("AsgPilBase1", regular_poly_2d(8, 0.365, 22.5), 0.000, 0.085, m["marble_shade"], bevel=0.005))
    objs.append(add_extruded_poly("AsgPilBaseGold", regular_poly_2d(8, 0.325, 22.5), 0.080, 0.115, m["antique"], bevel=0.0))
    objs.append(add_extruded_poly("AsgPilBase2", regular_poly_2d(8, 0.265, 22.5), 0.110, 0.205, m["ivory"], bevel=0.005))

    for i in range(4):
        yaw = 45.0 + i * 90.0
        rm = rot_deg(0, 0, yaw)
        objs.append(
            add_lofted_prism(
                f"AsgBaseScroll_{i}",
                [
                    (0.02, [(-0.048, -0.34), (0.048, -0.34), (0.052, -0.17), (-0.052, -0.17)]),
                    (0.14, [(-0.042, -0.28), (0.042, -0.28), (0.046, -0.16), (-0.046, -0.16)]),
                    (0.25, [(-0.030, -0.19), (0.030, -0.19), (0.038, -0.14), (-0.038, -0.14)]),
                ],
                m["gold"],
                rot_mat3=rm,
            )
        )
    objs.append(add_torus_ring("AsgColBaseRing", (0, 0, 0.222), 0.185, 0.026, None, m["gold"], major_seg=12, minor_seg=5))

    # 2. Towering fluted gold-and-marble Norse column shaft (z = 0.22 .. 0.99)
    objs.append(
        add_faceted_cylinder(
            "AsgColShaft",
            (0, 0, 0.605),
            0.162,
            0.132,
            0.770,
            None,
            m["ivory"],
            segs=10,
            bevel=0.0,
            smooth=True,
        )
    )
    for i in range(8):
        ang = 2.0 * math.pi * i / 8.0 + math.pi / 8.0
        ca, sa = math.cos(ang), math.sin(ang)
        p0 = Vector((ca * 0.160, sa * 0.160, 0.23))
        p1 = Vector((ca * 0.132, sa * 0.132, 0.97))
        objs.append(add_tapered_curve_mesh(f"AsgFluteRib_{i}", [p0, p1], [0.021, 0.017], m["gold"], segs=5))

    for ci, (cz, cr) in enumerate(((0.46, 0.164), (0.74, 0.150))):
        objs.append(add_torus_ring(f"AsgCollar_{ci}", (0, 0, cz), cr, 0.021, None, m["antique"], major_seg=12, minor_seg=5))
        for si in range(4):
            a = si * math.pi * 0.5
            objs.append(
                add_chamfer_box(
                    f"AsgCollarGem_{ci}_{si}",
                    (math.cos(a) * (cr + 0.015), math.sin(a) * (cr + 0.015), cz),
                    (0.032, 0.032, 0.044),
                    rot_deg(0, 0, math.degrees(a)),
                    m["cyan"],
                    bevel=0.0,
                )
            )

    for sy in (-1, 1):
        objs.append(add_chamfer_box(f"AsgShaftInlay_{sy}", (0.0, sy * 0.146, 0.60), (0.036, 0.022, 0.60), None, m["cyan"], bevel=0.0))

    # 3. Flared Norse Crown Capital & Beacon Cradle (z = 0.94 .. 1.13)
    objs.append(
        add_lofted_prism(
            "AsgCapital",
            [
                (0.94, regular_poly_2d(8, 0.140, 22.5)),
                (1.02, regular_poly_2d(8, 0.215, 22.5, sx=1.14, sy=0.95)),
                (1.09, regular_poly_2d(8, 0.238, 22.5, sx=1.16, sy=0.98)),
                (1.13, regular_poly_2d(8, 0.185, 22.5)),
            ],
            m["gold"],
        )
    )
    objs.append(add_extruded_poly("AsgCapAbacus", chamfered_rect_2d(0.21, 0.175, 0.045), 1.095, 1.135, m["ivory"], bevel=0.004))

    for sy in (-1, 1):
        objs.append(
            add_extruded_poly(
                f"AsgCrownEmblem_{sy}",
                [(0.0, -0.072), (0.068, 0.0), (0.0, 0.082), (-0.068, 0.0)],
                -0.014,
                0.014,
                m["antique"],
                rot_mat3=rot_deg(90, 0, 0),
                offset=(0.0, sy * 0.185, 1.03),
                bevel=0.0,
            )
        )

    # 4 curved golden beacon cradle prongs reaching around the celestial orb
    for i in range(4):
        yaw = 45.0 + i * 90.0
        rm = rot_deg(0, 0, yaw)
        pts = [
            rm @ Vector((0.125, 0.0, 1.115)),
            rm @ Vector((0.155, 0.0, 1.190)),
            rm @ Vector((0.145, 0.0, 1.260)),
            rm @ Vector((0.105, 0.0, 1.300)),
        ]
        objs.append(add_tapered_curve_mesh(f"AsgBeaconProng_{i}", pts, [0.021, 0.017, 0.013, 0.007], m["gold"], segs=5))

    # 4. DRAMATIC SWEEPING SCULPTED GOLDEN EAGLE-WINGS (x = -0.455 .. +0.455, z = 0.64 .. 1.28)
    for side, sgn in (("L", -1.0), ("R", 1.0)):
        objs.append(
            add_chamfer_box(
                f"AsgWingMount_{side}",
                (sgn * 0.155, 0.006, 0.935),
                (0.082, 0.095, 0.165),
                rot_deg(0, sgn * 12, 0),
                m["antique"],
                bevel=0.005,
            )
        )
        arch_pts = [
            Vector((sgn * 0.140, 0.000, 0.955)),
            Vector((sgn * 0.245, 0.014, 1.075)),
            Vector((sgn * 0.355, 0.030, 1.185)),
            Vector((sgn * 0.450, 0.044, 1.275)),
        ]
        objs.append(add_tapered_curve_mesh(f"AsgWingArch_{side}", arch_pts, [0.034, 0.029, 0.022, 0.010], m["antique"], segs=6))

        feather_specs = [
            (0.175, 1.000, 0.454, 1.245, 0.008, 0.042, 0.062, 0.019),
            (0.170, 0.955, 0.438, 1.140, 0.012, 0.040, 0.062, 0.019),
            (0.164, 0.915, 0.408, 1.030, 0.016, 0.038, 0.060, 0.018),
            (0.156, 0.875, 0.366, 0.915, 0.018, 0.034, 0.056, 0.017),
            (0.150, 0.840, 0.316, 0.795, 0.020, 0.030, 0.052, 0.016),
            (0.146, 0.810, 0.256, 0.680, 0.020, 0.026, 0.048, 0.015),
        ]
        for fi, (rx, rz, tx, tz, ry, ty, fw, ft) in enumerate(feather_specs):
            p0 = Vector((sgn * rx, ry, rz))
            p1 = Vector((sgn * tx, ty, tz))
            vec = p1 - p0
            dx = vec.normalized()
            perp_z = dx.cross(Vector((0, 1, 0))).normalized()
            perp_y = perp_z.cross(dx).normalized()
            bm = bmesh.new()
            sec_def = [
                (0.00, fw * 0.44, ft * 0.55),
                (0.56, fw * 0.54, ft * 0.52),
                (0.86, fw * 0.35, ft * 0.34),
            ]
            rings = []
            for frac, hw, ht in sec_def:
                c_pt = p0 + vec * frac
                rings.append([
                    bm.verts.new(c_pt + perp_z * hw),
                    bm.verts.new(c_pt + perp_y * ht),
                    bm.verts.new(c_pt - perp_z * hw),
                    bm.verts.new(c_pt - perp_y * ht),
                ])
            tip_v = bm.verts.new(p1)
            bm.faces.new(list(reversed(rings[0])))
            for ri in range(len(rings) - 1):
                ra, rb = rings[ri], rings[ri + 1]
                for k in range(4):
                    nk = (k + 1) % 4
                    bm.faces.new((ra[k], ra[nk], rb[nk], rb[k]))
            for k in range(4):
                nk = (k + 1) % 4
                bm.faces.new((rings[-1][k], rings[-1][nk], tip_v))
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
            mesh = bpy.data.meshes.new(f"AsgFeather_{side}_{fi}")
            bm.to_mesh(mesh)
            bm.free()
            fobj = bpy.data.objects.new(f"AsgFeather_{side}_{fi}", mesh)
            link_obj(fobj)
            fobj.data.materials.append(m["gold"] if fi % 2 == 0 else m["antique"])
            objs.append(fobj)

    # 5. Blazing Celestial Sky-Blue Bifrost Beacon Orb + Tilted Gold Astrolabe Halo (max z = 1.40!)
    orb_z = 1.248
    objs.append(add_sphere_ornament("AsgBeaconOrb", (0.0, 0.0, orb_z), 0.104, None, m["celestial"], u_segs=12, v_segs=8, smooth=True))
    objs.append(add_torus_ring("AsgBeaconHalo1", (0.0, 0.0, orb_z), 0.142, 0.012, rot_deg(66, 20, 0), m["gold"], major_seg=14, minor_seg=5))
    objs.append(add_torus_ring("AsgBeaconHalo2", (0.0, 0.0, orb_z), 0.136, 0.010, rot_deg(70, -26, 35), m["antique"], major_seg=14, minor_seg=5))

    validate_and_export_terrain("terrain_asgard_block_a", objs, MODELS_DIR, MOBILE_DIR, kind="block", mobile_target_tris=280)


def build_asgard_block_b():
    """
    Eternal Flame Asgardian Brazier Monument (kind='block', z=0..1.28)
    Stepped white-marble & antique-gold temple plinth mounted with round Norse battle-shields
    on the sides and crowned with a wide golden fire chalice holding sculpted glowing solar-amber flames!
    """
    clear_scene()
    m = make_asgard_mats()
    objs = []

    # 1. Stepped White-Marble & Antique-Gold Temple Plinth (z = 0.00 .. 0.69)
    objs.append(add_extruded_poly("AsgBrazBase1", chamfered_rect_2d(0.43, 0.43, 0.09), 0.000, 0.095, m["marble_shade"], bevel=0.005))
    objs.append(add_extruded_poly("AsgBrazStepGold", chamfered_rect_2d(0.385, 0.385, 0.08), 0.088, 0.125, m["antique"], bevel=0.0))
    objs.append(add_extruded_poly("AsgBrazBase2", chamfered_rect_2d(0.335, 0.335, 0.068), 0.120, 0.235, m["ivory"], bevel=0.005))

    objs.append(
        add_lofted_prism(
            "AsgBrazPlinthCore",
            [
                (0.23, chamfered_rect_2d(0.275, 0.275, 0.052)),
                (0.63, chamfered_rect_2d(0.240, 0.240, 0.046)),
            ],
            m["ivory"],
        )
    )

    for sx in (-1, 1):
        for sy in (-1, 1):
            objs.append(
                add_chamfer_box(
                    f"AsgBrazPil_{sx}_{sy}",
                    (sx * 0.250, sy * 0.250, 0.425),
                    (0.085, 0.085, 0.430),
                    rot_deg(0, 0, 45),
                    m["antique"],
                    bevel=0.004,
                )
            )

    objs.append(add_extruded_poly("AsgBrazCornice", chamfered_rect_2d(0.315, 0.315, 0.062), 0.615, 0.695, m["gold"], bevel=0.005))

    # 2. Mounted Round Norse Battle-Shields on all 4 monument faces (z = 0.29 .. 0.57)
    for fi, yaw in enumerate((0, 90, 180, 270)):
        face_rm = rot_deg(0, 0, yaw)
        shield_rm = face_rm @ rot_deg(96.0, 0.0, 0.0)
        shield_pos = face_rm @ Vector((0.0, -0.268, 0.435))
        objs.extend(
            add_norse_shield(
                f"AsgBrazShield_{fi}",
                shield_pos,
                0.145,
                shield_rm,
                m["gold"],
                m["antique"],
                m["blue"],
                m["red"],
            )
        )

    # 3. Wide Golden Fire Chalice & Scroll Brackets (z = 0.68 .. 0.96)
    objs.append(
        add_lofted_prism(
            "AsgChaliceStem",
            [
                (0.685, regular_poly_2d(10, 0.165)),
                (0.745, regular_poly_2d(10, 0.118)),
                (0.805, regular_poly_2d(10, 0.175)),
            ],
            m["antique"],
            smooth=True,
        )
    )
    objs.append(
        add_lofted_prism(
            "AsgChaliceBowl",
            [
                (0.790, regular_poly_2d(12, 0.160)),
                (0.845, regular_poly_2d(12, 0.275)),
                (0.915, regular_poly_2d(12, 0.355)),
                (0.955, regular_poly_2d(12, 0.370)),
                (0.948, regular_poly_2d(12, 0.315)),
                (0.875, regular_poly_2d(12, 0.220)),
            ],
            m["gold"],
            smooth=False,
        )
    )
    objs.append(add_torus_ring("AsgBowlRim", (0, 0, 0.950), 0.355, 0.024, None, m["antique"], major_seg=14, minor_seg=5))

    for i in range(4):
        yaw = 45.0 + i * 90.0
        rm = rot_deg(0, 0, yaw)
        pts = [
            rm @ Vector((0.255, 0.0, 0.685)),
            rm @ Vector((0.295, 0.0, 0.815)),
            rm @ Vector((0.340, 0.0, 0.935)),
        ]
        objs.append(add_tapered_curve_mesh(f"AsgBowlBracket_{i}", pts, [0.023, 0.019, 0.016], m["gold"], segs=5))

    # Molten ember dome filling the chalice interior
    objs.append(add_sphere_ornament("AsgEmberBed", (0.0, 0.0, 0.902), (0.285, 0.285, 0.068), None, m["flame_outer"], u_segs=10, v_segs=6, smooth=True))

    # 4. Dynamic 3-Tone Sculpted Glowing Eternal Flames (fiery orange-red fringe + solar-amber mid + white-gold spire!)
    core_pts = [
        Vector((0.00, 0.00, 0.90)),
        Vector((0.032, -0.022, 1.04)),
        Vector((-0.028, 0.024, 1.18)),
        Vector((0.012, -0.008, 1.280)),
    ]
    objs.append(add_tapered_curve_mesh("AsgFlameSpireCore", core_pts, [0.095, 0.072, 0.038, 0.003], m["flame_core"], segs=6))

    # 6 swirling outer licking flame tongues alternating fiery-red-orange & bright solar-amber!
    for i in range(6):
        a0 = 2.0 * math.pi * i / 6.0
        a1 = a0 + 0.38
        a2 = a0 + 0.78
        r0 = 0.185 if i % 2 == 0 else 0.145
        h_tip = 1.16 + 0.075 * (i % 2) + 0.025 * ((i + 1) % 3)
        fmat = m["flame_outer"] if i % 2 == 0 else m["flame_mid"]
        pts = [
            Vector((math.cos(a0) * r0, math.sin(a0) * r0, 0.91)),
            Vector((math.cos(a1) * (r0 * 1.12), math.sin(a1) * (r0 * 1.12), 1.02)),
            Vector((math.cos(a2) * (r0 * 0.58), math.sin(a2) * (r0 * 0.58), h_tip)),
        ]
        objs.append(add_tapered_curve_mesh(f"AsgFlameOuter_{i}", pts, [0.074, 0.048, 0.003], fmat, segs=5))

    # 3 bright gold-white inner licking tongues dancing around the core
    for i in range(3):
        a0 = 2.0 * math.pi * i / 3.0 + 0.45
        pts = [
            Vector((math.cos(a0) * 0.095, math.sin(a0) * 0.095, 0.92)),
            Vector((math.cos(a0 + 0.45) * 0.105, math.sin(a0 + 0.45) * 0.105, 1.07)),
            Vector((math.cos(a0 + 0.90) * 0.045, math.sin(a0 + 0.90) * 0.045, 1.19 + 0.025 * i)),
        ]
        objs.append(add_tapered_curve_mesh(f"AsgFlameInner_{i}", pts, [0.052, 0.034, 0.003], m["flame_core"], segs=5))

    validate_and_export_terrain("terrain_asgard_block_b", objs, MODELS_DIR, MOBILE_DIR, kind="block", mobile_target_tris=270)


def build_asgard_hind():
    """
    Rainbow Bifrost Crystal Shards & Fallen Norse Shields (kind='hind', z=0..0.30)
    Low luminous cover cluster: faceted glowing cyan, violet, magenta & gold Bifrost crystal
    spikes emerging from cracked golden flagstones beside a leaning gilded round Asgardian shield!
    """
    clear_scene()
    m = make_asgard_mats()
    objs = []

    # 1. Broken organic cracked golden flagstones around perimeter (open center for hero base!)
    flagstone_specs = [
        ((-0.24, 0.20, 0.015), (6, -5, 14), [(-0.19, -0.11), (0.04, -0.16), (0.18, -0.05), (0.14, 0.13), (-0.04, 0.18), (-0.18, 0.09)], 0.044, m["ivory"], True),
        ((0.23, -0.18, 0.014), (-5, 7, -22), [(-0.17, -0.09), (0.06, -0.16), (0.19, -0.02), (0.12, 0.14), (-0.08, 0.15), (-0.16, 0.04)], 0.042, m["gold"], False),
        ((-0.24, -0.19, 0.012), (-4, -6, 32), [(-0.15, -0.12), (0.08, -0.14), (0.16, 0.02), (0.06, 0.15), (-0.13, 0.12)], 0.036, m["marble_shade"], True),
        ((0.25, 0.22, 0.012), (5, 6, -15), [(-0.14, -0.10), (0.07, -0.13), (0.16, 0.04), (0.04, 0.15), (-0.12, 0.10)], 0.038, m["ivory"], True),
        ((0.02, 0.30, 0.010), (8, 2, 8), [(-0.13, -0.07), (0.09, -0.09), (0.13, 0.06), (-0.06, 0.09)], 0.034, m["gold"], False),
    ]
    for idx, (off, rdeg, pts, thick, smat, has_trim) in enumerate(flagstone_specs):
        rm = rot_deg(*rdeg)
        objs.append(add_extruded_poly(f"AsgFlag_{idx}", pts, -0.012, thick, smat, rot_mat3=rm, offset=off, bevel=0.004))
        if has_trim:
            t_pts = [(x * 0.74, y * 0.74) for x, y in pts]
            objs.append(add_extruded_poly(f"AsgFlagGold_{idx}", t_pts, thick - 0.006, thick + 0.005, m["gold"], rot_mat3=rm, offset=off, bevel=0.0))

    objs.append(add_jagged_rock("AsgRubbleA", (-0.25, 0.19, 0.03), (0.13, 0.12, 0.065), m["cracked"], seed=11))
    objs.append(add_jagged_rock("AsgRubbleB", (0.24, -0.19, 0.025), (0.12, 0.11, 0.055), m["cracked"], seed=17))
    objs.append(add_jagged_rock("AsgShieldPropRock", (-0.31, -0.10, 0.045), (0.095, 0.090, 0.090), m["marble_shade"], seed=23))

    # 2. Faceted Glowing Rainbow Bifrost Crystal Spikes (z = 0.00 .. 0.30)
    crystal_specs = [
        # Cluster A (back-left)
        ((-0.24, 0.21, 0.02), 0.060, 0.295, (14, -12, 18), m["cyan"]),
        ((-0.31, 0.16, 0.02), 0.048, 0.235, (20, -24, 52), m["violet"]),
        ((-0.17, 0.27, 0.02), 0.046, 0.215, (22, 14, -30), m["amber"]),
        ((-0.26, 0.12, 0.02), 0.040, 0.165, (-18, -16, 10), m["magenta"]),
        # Cluster B (front-right)
        ((0.25, -0.18, 0.02), 0.058, 0.275, (-16, 14, -20), m["magenta"]),
        ((0.18, -0.24, 0.02), 0.046, 0.215, (-22, -12, 35), m["cyan"]),
        ((0.32, -0.13, 0.02), 0.044, 0.185, (12, 24, 65), m["amber"]),
        # Cluster C (back-right)
        ((0.26, 0.22, 0.02), 0.050, 0.230, (16, 18, 25), m["violet"]),
        ((0.32, 0.16, 0.02), 0.038, 0.165, (-10, 26, -40), m["cyan"]),
        # Accent prism peeking right behind the leaning shield
        ((-0.33, -0.12, 0.02), 0.040, 0.195, (-12, -24, 22), m["violet"]),
    ]
    for ci, (pos, rad, h, rdeg, cmat) in enumerate(crystal_specs):
        objs.append(add_prism_shard(f"AsgCrystal_{ci}", pos, rad, h, rot_deg(*rdeg), cmat, sides=6, tip_ratio=0.28))

    # 3. Leaning Gilded Round Asgardian Shield (front-left, angled heroically toward camera!)
    shield_rm = rot_deg(58.0, 0.0, 32.0)
    objs.extend(
        add_norse_shield(
            "AsgFallenShield",
            (-0.22, -0.20, 0.132),
            0.155,
            shield_rm,
            m["gold"],
            m["antique"],
            m["blue"],
            m["red"],
        )
    )

    objs.append(add_tapered_curve_mesh("AsgFallenSpear", [Vector((0.02, 0.28, 0.048)), Vector((0.34, 0.24, 0.068))], [0.011, 0.013], m["antique"], segs=5))
    objs.append(add_prism_shard("AsgSpearHead", (0.34, 0.24, 0.068), 0.022, 0.085, rot_deg(0, 86, -8), m["gold"], sides=4, tip_ratio=0.65))

    clip_objs_to_ground(objs, 0.0)
    validate_and_export_terrain("terrain_asgard_hind", objs, MODELS_DIR, MOBILE_DIR, kind="hind", mobile_target_tris=190)


# ===========================================================================
# MAP 8: WAKANDA CITADEL BASIN (wakanda_basin)
# ===========================================================================

def build_wakanda_elev():
    """
    Wakandan Vibranium-Inlaid Sun Terrace (kind='elev', flat top EXACT z=0.440)
    Sculpted warm sandstone-terracotta & dark-obsidian stepped plateau accented with
    glowing violet Vibranium geometric chevron strips and brushed bronze-gold trim!
    """
    clear_scene()
    m = make_wakanda_mats()
    objs = []

    # 1. Stepped Dark-Obsidian Foundation Plinth (z = 0.00 .. 0.11)
    objs.append(add_chamfer_box("WakBasePlinth", (0, 0, 0.048), (0.98, 0.98, 0.096), None, m["obsidian"], bevel=0.008))
    objs.append(add_chamfer_box("WakBaseBronze", (0, 0, 0.104), (0.94, 0.94, 0.028), None, m["bronze"], bevel=0.0))

    # 2. Warm Sandstone-Terracotta Stepped Terrace Core (z = 0.11 .. 0.36)
    objs.append(add_chamfer_box("WakSandCore", (0, 0, 0.238), (0.88, 0.88, 0.248), None, m["sandstone"], bevel=0.005))
    objs.append(add_chamfer_box("WakTerraBand", (0, 0, 0.236), (0.90, 0.90, 0.090), None, m["terracotta"], bevel=0.0))

    # 3. Bold Angular Wakandan Corner Buttress Fins + Side Geometric Chevron Panels
    for sx in (-1, 1):
        for sy in (-1, 1):
            objs.append(
                add_lofted_prism(
                    f"WakCornerFin_{sx}_{sy}",
                    [
                        (0.02, [(-0.068, -0.068), (0.068, -0.068), (0.068, 0.068), (-0.068, 0.068)]),
                        (0.39, [(-0.052, -0.052), (0.052, -0.052), (0.052, 0.052), (-0.052, 0.052)]),
                    ],
                    m["obsidian"],
                    offset=(sx * 0.422, sy * 0.422, 0.0),
                )
            )
            objs.append(
                add_chamfer_box(
                    f"WakCornerBronze_{sx}_{sy}",
                    (sx * 0.455, sy * 0.455, 0.220),
                    (0.036, 0.036, 0.335),
                    rot_deg(0, 0, 45),
                    m["bronze"],
                    bevel=0.0,
                )
            )

    for fi, yaw in enumerate((0, 90, 180, 270)):
        rm = rot_deg(0, 0, yaw)
        objs.append(
            add_extruded_poly(
                f"WakWallPanel_{fi}",
                [(-0.27, -0.105), (0.27, -0.105), (0.20, 0.105), (-0.20, 0.105)],
                -0.018,
                0.018,
                m["obsidian_deep"],
                rot_mat3=rm @ rot_deg(90, 0, 0),
                offset=rm @ Vector((0.0, -0.452, 0.238)),
                bevel=0.003,
            )
        )
        for sgn in (-1.0, 1.0):
            objs.append(
                add_chamfer_box(
                    f"WakSideVib_{fi}_{sgn:+.0f}",
                    rm @ Vector((sgn * 0.088, -0.468, 0.238)),
                    (0.165, 0.022, 0.032),
                    rm @ rot_deg(0, sgn * 36, 0),
                    m["vib_glow"],
                    bevel=0.0,
                )
            )
            objs.append(
                add_chamfer_box(
                    f"WakSideBrz_{fi}_{sgn:+.0f}",
                    rm @ Vector((sgn * 0.145, -0.464, 0.238)),
                    (0.165, 0.018, 0.026),
                    rm @ rot_deg(0, sgn * 36, 0),
                    m["bronze"],
                    bevel=0.0,
                )
            )

    # 4. Cantilevered Dark-Obsidian Terrace Lip + Walkable Sun Terrace Deck (crisp 6mm layer steps -> ZERO Z-FIGHTING!)
    objs.append(add_chamfer_box("WakUpperLip", (0, 0, 0.376), (0.98, 0.98, 0.040), None, m["obsidian"], bevel=0.005))
    # Sandstone deck top = 0.425
    objs.append(add_chamfer_box("WakTopSand", (0, 0, 0.409), (0.98, 0.98, 0.032), None, m["sandstone"], bevel=0.003))

    # Corner obsidian triangles cleanly 6mm proud above sandstone (top = 0.431!)
    for sx in (-1, 1):
        for sy in (-1, 1):
            tri = [(sx * 0.452, sy * 0.452), (sx * 0.245, sy * 0.452), (sx * 0.452, sy * 0.245)]
            if sx * sy < 0:
                tri.reverse()
            objs.append(add_extruded_poly(f"WakCornerPlate_{sx}_{sy}", tri, 0.423, 0.431, m["obsidian"], bevel=0.0))

    # 5. Glowing Violet Vibranium Geometric Chevron Strips cleanly 6mm proud above sandstone (top = 0.432!)
    for sgn, tag in ((-1.0, "F"), (1.0, "B")):
        objs.append(
            add_angled_chevron_bar(
                f"WakTopVibOuter_{tag}",
                (0.0, sgn * 0.34, 0.4285),
                (-0.31, sgn * 0.11, 0.4285),
                (0.31, sgn * 0.11, 0.4285),
                half_w=0.027,
                z_thick=0.007,
                mat=m["vib_glow"],
            )
        )
        objs.append(
            add_angled_chevron_bar(
                f"WakTopBrzInner_{tag}",
                (0.0, sgn * 0.215, 0.4285),
                (-0.20, sgn * 0.065, 0.4285),
                (0.20, sgn * 0.065, 0.4285),
                half_w=0.020,
                z_thick=0.007,
                mat=m["bronze"],
            )
        )

    # Center bronze diamond 6mm proud above chevrons (top = 0.438), center vibranium diamond 6mm proud (top = 0.444!)
    objs.append(add_extruded_poly("WakCenterBronze", regular_poly_2d(4, 0.105, 0.0), 0.428, 0.438, m["bronze"], bevel=0.0))
    objs.append(add_extruded_poly("WakCenterVib", regular_poly_2d(4, 0.062, 0.0), 0.436, 0.444, m["vib_bright"], bevel=0.0))

    for sx in (-1, 1):
        objs.append(add_chamfer_box(f"WakSideInlay_{sx}", (sx * 0.32, 0.0, 0.4285), (0.16, 0.036, 0.007), None, m["bronze"], bevel=0.0))

    # 6. Brushed Bronze-Gold Outer Rim Trim STRICTLY at |x|,|y| > 0.448, non-overlapping corners, max z = 0.448!
    objs.append(add_chamfer_box("WakRimTrim_0", (0.0, -0.472, 0.438), (0.96, 0.034, 0.020), None, m["bronze"], bevel=0.002))
    objs.append(add_chamfer_box("WakRimTrim_2", (0.0, 0.472, 0.438), (0.96, 0.034, 0.020), None, m["bronze"], bevel=0.002))
    objs.append(add_chamfer_box("WakRimTrim_1", (-0.472, 0.0, 0.438), (0.034, 0.892, 0.020), None, m["bronze"], bevel=0.002))
    objs.append(add_chamfer_box("WakRimTrim_3", (0.472, 0.0, 0.438), (0.034, 0.892, 0.020), None, m["bronze"], bevel=0.002))

    validate_and_export_terrain("terrain_wakanda_elev", objs, MODELS_DIR, MOBILE_DIR, kind="elev", mobile_target_tris=220)


def build_wakanda_block_a():
    """
    Black Panther Vibranium Totem Spire (kind='block', z=0..1.38)
    Sleek futuristic gunmetal-obsidian & brushed-gold monolithic spire with bold angular
    geometric African-futurist reliefs and an unmistakable stylized glowing-violet Vibranium
    panther-head crest (pointed ears, fierce glowing purple eyes, gold collar accents) at the summit!
    """
    clear_scene()
    m = make_wakanda_mats()
    objs = []

    # 1. Stepped Ceremonial Wakandan Plinth (z = 0.00 .. 0.21)
    objs.append(add_extruded_poly("WakTotemBase1", chamfered_rect_2d(0.36, 0.32, 0.10), 0.000, 0.088, m["obsidian"], bevel=0.005))
    objs.append(add_extruded_poly("WakTotemBaseBrz", chamfered_rect_2d(0.318, 0.278, 0.085), 0.084, 0.116, m["bronze"], bevel=0.0))
    objs.append(add_extruded_poly("WakTotemBase2", chamfered_rect_2d(0.275, 0.238, 0.072), 0.112, 0.205, m["sandstone"], bevel=0.004))
    for sy in (-1, 1):
        objs.append(add_chamfer_box(f"WakBaseVib_{sy}", (0.0, sy * 0.244, 0.158), (0.22, 0.022, 0.026), None, m["vib_glow"], bevel=0.0))

    # 2. Sleek Tapered Futuristic Gunmetal-Obsidian Monolithic Spire (z = 0.19 .. 0.96)
    objs.append(
        add_lofted_prism(
            "WakSpireCore",
            [
                (0.19, chamfered_rect_2d(0.220, 0.175, 0.070)),
                (0.54, chamfered_rect_2d(0.158, 0.135, 0.052)),
                (0.84, chamfered_rect_2d(0.188, 0.150, 0.058)),
                (0.96, chamfered_rect_2d(0.218, 0.162, 0.068)),
            ],
            m["obsidian"],
        )
    )

    # Graceful swept futuristic shoulder blade-fins flanking ±X sides (tapered, NOT boxy!)
    for sgn in (-1.0, 1.0):
        # 3D swept blade fin built cleanly in XZ plane with thickness in Y
        pts_a = [
            (sgn * 0.17, -0.028, 0.22),
            (sgn * 0.31, -0.024, 0.26),
            (sgn * 0.26, -0.022, 0.56),
            (sgn * 0.36, -0.026, 0.86),
            (sgn * 0.25, -0.026, 0.94),
            (sgn * 0.15, -0.028, 0.88),
        ]
        pts_b = [(x, -y, z) for (x, y, z) in pts_a]
        if sgn < 0:
            pts_a, pts_b = list(reversed(pts_a)), list(reversed(pts_b))
        objs.append(add_slab_3d(f"WakSideFin_{sgn:+.0f}", pts_a, pts_b, m["obsidian_deep"]))

        # Gleaming brushed bronze-gold outer sweep trim along the blade fin
        objs.append(
            add_tapered_curve_mesh(
                f"WakFinTrim_{sgn:+.0f}",
                [
                    Vector((sgn * 0.312, 0.0, 0.26)),
                    Vector((sgn * 0.262, 0.0, 0.56)),
                    Vector((sgn * 0.364, 0.0, 0.86)),
                    Vector((sgn * 0.252, 0.0, 0.945)),
                ],
                [0.017, 0.015, 0.019, 0.014],
                m["bronze"],
                segs=5,
            )
        )
        # Subtle glowing violet Vibranium line inlaid inside each blade
        objs.append(
            add_chamfer_box(
                f"WakFinVib_{sgn:+.0f}",
                (sgn * 0.235, -0.030, 0.58),
                (0.020, 0.018, 0.48),
                rot_deg(0, sgn * -8, 0),
                m["vib_glow"],
                bevel=0.0,
            )
        )

    # Bold Angular Geometric African-Futurist Gold & Violet V-Chevron Reliefs on front (-Y) & back (+Y)
    for sy in (-1.0, 1.0):
        objs.append(add_chamfer_box(f"WakSpineVib_{sy:+.0f}", (0.0, sy * 0.156, 0.55), (0.028, 0.024, 0.58), None, m["vib_glow"], bevel=0.0))
        for ci, cz in enumerate((0.30, 0.45, 0.60, 0.75)):
            cmat = m["bronze"] if ci % 2 == 0 else m["vib_glow"]
            for sgn in (-1.0, 1.0):
                objs.append(
                    add_chamfer_box(
                        f"WakChev_{sy:+.0f}_{ci}_{sgn:+.0f}",
                        (sgn * 0.068, sy * 0.165, cz),
                        (0.140, 0.022, 0.028),
                        rot_deg(0, sgn * 32, 0),
                        cmat,
                        bevel=0.0,
                    )
                )

    # 3. Iconic Royal Gold Panther Claw-Necklace Collar (z = 0.89 .. 1.02)
    objs.append(
        add_lofted_prism(
            "WakGoldCollar",
            [
                (0.900, chamfered_rect_2d(0.245, 0.188, 0.072)),
                (0.970, chamfered_rect_2d(0.262, 0.202, 0.078)),
                (1.015, chamfered_rect_2d(0.205, 0.165, 0.062)),
            ],
            m["bronze"],
        )
    )
    # 5 sharp gleaming gold panther-fang pendants across the front collar
    for fi, fx in enumerate((-0.135, -0.068, 0.0, 0.068, 0.135)):
        flen = 0.092 if fi == 2 else (0.076 if fi in (1, 3) else 0.062)
        fy = -0.200 + abs(fx) * 0.18
        objs.append(add_prism_shard(f"WakCollarFang_{fi}", (fx, fy, 0.945), 0.021, flen, rot_deg(172, 0, 0), m["bronze"], sides=4, tip_ratio=0.68))

    # 4. SLEEK UNMISTAKABLE BLACK PANTHER TOTEM HEAD CREST (z = 0.98 .. 1.38, facing -Y!)
    # Sculpted clean faceted gunmetal-obsidian panther head so brow, cheekbones, snout & ears read instantly!
    panther_head_rings = [
        (0.99, [
            (0.00, -0.170),
            (0.105, -0.120),
            (0.155, -0.010),
            (0.135, 0.120),
            (0.00, 0.160),
            (-0.135, 0.120),
            (-0.155, -0.010),
            (-0.105, -0.120),
        ]),
        (1.10, [
            (0.00, -0.220),
            (0.128, -0.145),
            (0.215, -0.025),
            (0.168, 0.130),
            (0.00, 0.185),
            (-0.168, 0.130),
            (-0.215, -0.025),
            (-0.128, -0.145),
        ]),
        (1.195, [
            (0.00, -0.195),
            (0.125, -0.148),
            (0.188, -0.018),
            (0.152, 0.128),
            (0.00, 0.172),
            (-0.152, 0.128),
            (-0.188, -0.018),
            (-0.125, -0.148),
        ]),
        (1.270, [
            (0.00, -0.132),
            (0.095, -0.092),
            (0.138, 0.005),
            (0.112, 0.105),
            (0.00, 0.132),
            (-0.112, 0.105),
            (-0.138, 0.005),
            (-0.095, -0.092),
        ]),
    ]
    objs.append(add_lofted_prism("WakPantherSkull", panther_head_rings, m["obsidian"]))

    # Sculpted projecting angular feline snout / muzzle + metallic bronze nose & sleek gold bridge!
    objs.append(
        add_lofted_prism(
            "WakPantherMuzzle",
            [
                (1.025, [(-0.072, -0.162), (0.072, -0.162), (0.056, -0.246), (-0.056, -0.246)]),
                (1.110, [(-0.084, -0.162), (0.084, -0.162), (0.052, -0.264), (-0.052, -0.264)]),
                (1.152, [(-0.068, -0.158), (0.068, -0.158), (0.036, -0.232), (-0.036, -0.232)]),
            ],
            m["obsidian"],
        )
    )
    # Sculpted triangular brushed-bronze feline nose + sleek gold nasal ridge crest
    objs.append(add_chamfer_box("WakPantherNose", (0.0, -0.256, 1.106), (0.068, 0.032, 0.038), rot_deg(20, 0, 0), m["bronze"], bevel=0.004))
    objs.append(add_chamfer_box("WakPantherBridge", (0.0, -0.208, 1.158), (0.024, 0.082, 0.020), rot_deg(36, 0, 0), m["bronze"], bevel=0.0))

    # Overhanging dark-obsidian fierce feline brow ridges & gold cheek armor lines
    for sgn in (-1.0, 1.0):
        objs.append(
            add_chamfer_box(
                f"WakBrowRidge_{sgn:+.0f}",
                (sgn * 0.088, -0.178, 1.210),
                (0.110, 0.044, 0.026),
                rot_deg(-12, sgn * -24, sgn * -22),
                m["obsidian_deep"],
                bevel=0.003,
            )
        )
        # FIERCE GLOWING PURPLE PANTHER EYES — clean dominant focal point!
        objs.append(
            add_chamfer_box(
                f"WakEyeRim_{sgn:+.0f}",
                (sgn * 0.090, -0.180, 1.176),
                (0.094, 0.032, 0.034),
                rot_deg(-8, sgn * -24, sgn * -26),
                m["vib_glow"],
                bevel=0.0,
            )
        )
        objs.append(
            add_chamfer_box(
                f"WakEyeCore_{sgn:+.0f}",
                (sgn * 0.090, -0.189, 1.176),
                (0.074, 0.022, 0.022),
                rot_deg(-8, sgn * -24, sgn * -26),
                m["vib_bright"],
                bevel=0.0,
            )
        )
        # Crisp gold royal panther cheek-contour edge trim (clean Wakandan tribal-tech lines!)
        objs.append(
            add_chamfer_box(
                f"WakCheekGold_{sgn:+.0f}",
                (sgn * 0.168, -0.098, 1.105),
                (0.092, 0.026, 0.022),
                rot_deg(0, sgn * 18, sgn * -44),
                m["bronze"],
                bevel=0.0,
            )
        )

    # Subtle glowing gold forehead diamond (keeps eyes clean and uncluttered!)
    objs.append(
        add_extruded_poly(
            "WakForeheadCrest",
            [(0.0, -0.034), (0.026, 0.0), (0.0, 0.038), (-0.026, 0.0)],
            -0.012,
            0.012,
            m["bronze"],
            rot_mat3=rot_deg(74, 0, 0),
            offset=(0.0, -0.170, 1.236),
            bevel=0.0,
        )
    )

    # Tall Sharp Pointed Swept Panther Ears reaching z = 1.38!
    for sgn in (-1.0, 1.0):
        ear_rm = rot_deg(-10.0, sgn * 18.0, sgn * -12.0)
        objs.append(
            add_prism_shard(
                f"WakPantherEar_{sgn:+.0f}",
                (sgn * 0.132, 0.010, 1.222),
                0.058,
                0.166,
                ear_rm,
                m["obsidian"],
                sides=4,
                tip_ratio=0.78,
            )
        )
        objs.append(
            add_prism_shard(
                f"WakEarVib_{sgn:+.0f}",
                (sgn * 0.126, -0.020, 1.236),
                0.028,
                0.102,
                ear_rm,
                m["vib_glow"],
                sides=4,
                tip_ratio=0.75,
            )
        )
        objs.append(
            add_tapered_curve_mesh(
                f"WakEarGold_{sgn:+.0f}",
                [Vector((sgn * 0.178, 0.008, 1.232)), Vector((sgn * 0.172, 0.042, 1.376))],
                [0.012, 0.005],
                m["bronze"],
                segs=5,
            )
        )

    validate_and_export_terrain("terrain_wakanda_block_a", objs, MODELS_DIR, MOBILE_DIR, kind="block", mobile_target_tris=280)


def build_wakanda_block_b():
    """
    Wakandan Royal Talon Hover-Skiff (kind='block', z=0..0.68)
    Sleek angular faceted gunmetal-obsidian & brushed-bronze magnetic hovercraft with
    dramatic swept forward twin prongs, wide tinted bronze-violet cockpit canopy, upright
    cantilevered dorsal tail fins, and glowing purple Vibranium repulsor rings underneath!
    """
    clear_scene()
    m = make_wakanda_mats()
    objs = []

    # Heroic 24 deg yaw so the tabletop isometric camera gets an iconic 3/4 view of prongs, canopy & repulsors!
    ship_yaw = rot_deg(0.0, 0.0, 24.0)

    def xf(pt):
        return ship_yaw @ Vector(pt)

    # 1. Grounded Magnetic Repulsor Cushion & Glowing Purple Vibranium Repulsor Rings (z = 0.00 .. 0.22)
    # Sleek low dark-obsidian landing/repulsor pad touching z = 0.00 cleanly
    objs.append(add_extruded_poly("SkiffDockBase", regular_poly_2d(8, 0.22, 22.5), 0.000, 0.032, m["obsidian_deep"], rot_mat3=ship_yaw, bevel=0.003))
    # Translucent glowing purple repulsor thrust cushion lifting the hull!
    objs.append(add_faceted_cylinder("SkiffHoverField", (0.0, 0.01, 0.115), 0.155, 0.205, 0.185, ship_yaw, m["canopy"], segs=12, bevel=0.0, smooth=True))

    # Main blazing Vibranium repulsor rings underneath
    objs.append(add_torus_ring("SkiffRepRingGround", xf((0.0, 0.01, 0.036)), 0.225, 0.018, ship_yaw, m["vib_glow"], major_seg=14, minor_seg=5))
    objs.append(add_torus_ring("SkiffRepRingMid", xf((0.0, 0.01, 0.112)), 0.195, 0.016, ship_yaw, m["vib_bright"], major_seg=14, minor_seg=5))
    objs.append(add_torus_ring("SkiffRepRingHull", xf((0.0, 0.01, 0.195)), 0.215, 0.020, ship_yaw, m["vib_glow"], major_seg=14, minor_seg=5))

    # Forward twin & aft Vibranium repulsor emitter rings tucked beneath the prongs & wings
    for ri, (rx, ry, rz, rad) in enumerate(((-0.205, -0.18, 0.172, 0.072), (0.205, -0.18, 0.172, 0.072), (0.0, 0.21, 0.180, 0.085))):
        objs.append(add_torus_ring(f"SkiffSubRep_{ri}", xf((rx, ry, rz)), rad, 0.015, ship_yaw, m["vib_bright"], major_seg=12, minor_seg=5))

    # 2. Sleek Wide Angular Faceted Gunmetal-Obsidian & Bronze Main Hull (z = 0.20 .. 0.45)
    hull_rings = [
        (0.200, [
            (0.00, -0.20),
            (0.20, -0.09),
            (0.27, 0.08),
            (0.18, 0.29),
            (0.00, 0.35),
            (-0.18, 0.29),
            (-0.27, 0.08),
            (-0.20, -0.09),
        ]),
        (0.305, [
            (0.00, -0.25),
            (0.25, -0.11),
            (0.34, 0.06),
            (0.22, 0.32),
            (0.00, 0.38),
            (-0.22, 0.32),
            (-0.34, 0.06),
            (-0.25, -0.11),
        ]),
        (0.415, [
            (0.00, -0.19),
            (0.18, -0.08),
            (0.24, 0.06),
            (0.17, 0.27),
            (0.00, 0.33),
            (-0.17, 0.27),
            (-0.24, 0.06),
            (-0.18, -0.08),
        ]),
    ]
    objs.append(add_lofted_prism("SkiffMainHull", hull_rings, m["obsidian"], rot_mat3=ship_yaw))

    # Brushed bronze-gold armored dorsal deck plate & nose beak crest
    objs.append(add_chamfer_box("SkiffDorsalSpine", xf((0.0, 0.20, 0.425)), (0.095, 0.25, 0.044), ship_yaw @ rot_deg(-8, 0, 0), m["bronze"], bevel=0.005))
    objs.append(add_chamfer_box("SkiffNoseCrest", xf((0.0, -0.220, 0.330)), (0.085, 0.105, 0.056), ship_yaw @ rot_deg(16, 0, 0), m["bronze"], bevel=0.005))

    # 3. SWEPT FORWARD TWIN PRONGS (Royal Talon Mandibles) + UPRIGHT CANTILEVERED TAIL FINS!
    for sgn in (-1.0, 1.0):
        # Swept forward obsidian talon prong (reaches y = -0.43 cleanly within [-0.46, +0.46]!)
        prong_rings = [
            (0.215, [
                (sgn * 0.140, -0.04),
                (sgn * 0.295, -0.03),
                (sgn * 0.265, -0.31),
                (sgn * 0.135, -0.405),
                (sgn * 0.098, -0.355),
                (sgn * 0.125, -0.19),
            ]),
            (0.315, [
                (sgn * 0.130, -0.03),
                (sgn * 0.330, -0.01),
                (sgn * 0.290, -0.325),
                (sgn * 0.130, -0.425),
                (sgn * 0.090, -0.370),
                (sgn * 0.115, -0.18),
            ]),
            (0.378, [
                (sgn * 0.150, -0.05),
                (sgn * 0.275, -0.04),
                (sgn * 0.235, -0.295),
                (sgn * 0.135, -0.385),
                (sgn * 0.110, -0.345),
                (sgn * 0.135, -0.18),
            ]),
        ]
        if sgn < 0:
            prong_rings = [(z, list(reversed(pts))) for z, pts in prong_rings]
        objs.append(add_lofted_prism(f"SkiffProng_{sgn:+.0f}", prong_rings, m["obsidian"], rot_mat3=ship_yaw))

        # Brushed bronze-gold upper armor wing chevron plates on both sides (huge tabletop visual pop!)
        wing_a = [
            xf((sgn * 0.16, -0.22, 0.388)),
            xf((sgn * 0.27, -0.28, 0.372)),
            xf((sgn * 0.33, 0.05, 0.352)),
            xf((sgn * 0.22, 0.24, 0.398)),
        ]
        wing_b = [p + Vector((0, 0, -0.026)) for p in wing_a]
        if sgn < 0:
            wing_a, wing_b = list(reversed(wing_a)), list(reversed(wing_b))
        objs.append(add_slab_3d(f"SkiffBronzeArmor_{sgn:+.0f}", wing_b, wing_a, m["bronze"]))

        # Bold bronze outer leading-edge blade running from talon tip to wingtip
        objs.append(
            add_tapered_curve_mesh(
                f"SkiffWingBronze_{sgn:+.0f}",
                [
                    xf((sgn * 0.132, -0.418, 0.318)),
                    xf((sgn * 0.296, -0.315, 0.320)),
                    xf((sgn * 0.358, 0.048, 0.318)),
                    xf((sgn * 0.252, 0.305, 0.315)),
                ],
                [0.015, 0.025, 0.030, 0.022],
                m["bronze"],
                segs=5,
            )
        )

        # Glowing bright purple Vibranium energy/weapon conduit along inner prong edge!
        objs.append(
            add_tapered_curve_mesh(
                f"SkiffProngVib_{sgn:+.0f}",
                [
                    xf((sgn * 0.106, -0.365, 0.320)),
                    xf((sgn * 0.130, -0.185, 0.335)),
                    xf((sgn * 0.170, -0.025, 0.372)),
                ],
                [0.012, 0.015, 0.014],
                m["vib_bright"],
                segs=5,
            )
        )

        # TRUE 3D UPRIGHT CANTILEVERED DORSAL TAIL FINS (exact 3D coords -> z = 0.36..0.675, ZERO stray polys!)
        # Outward dihedral sweep from x=±0.16 at root (z=0.38) to x=±0.27 at tip (z=0.675)!
        fin_in = [
            xf((sgn * 0.155, 0.07, 0.395)),
            xf((sgn * 0.165, 0.31, 0.365)),
            xf((sgn * 0.265, 0.35, 0.675)),
            xf((sgn * 0.245, 0.21, 0.635)),
        ]
        fin_out = [
            xf((sgn * 0.188, 0.07, 0.390)),
            xf((sgn * 0.198, 0.31, 0.360)),
            xf((sgn * 0.282, 0.35, 0.672)),
            xf((sgn * 0.262, 0.21, 0.632)),
        ]
        if sgn < 0:
            fin_in, fin_out = list(reversed(fin_in)), list(reversed(fin_out))
        objs.append(add_slab_3d(f"SkiffTailFin_{sgn:+.0f}", fin_in, fin_out, m["obsidian_deep"]))

        # Brushed bronze-gold leading-edge fin trim
        objs.append(
            add_tapered_curve_mesh(
                f"SkiffFinTrim_{sgn:+.0f}",
                [
                    xf((sgn * 0.172, 0.075, 0.395)),
                    xf((sgn * 0.254, 0.215, 0.638)),
                    xf((sgn * 0.274, 0.350, 0.676)),
                ],
                [0.014, 0.013, 0.008],
                m["bronze"],
                segs=5,
            )
        )

        # Aft glowing purple thruster nozzle
        objs.append(
            add_faceted_cylinder(
                f"SkiffAftThruster_{sgn:+.0f}",
                xf((sgn * 0.115, 0.340, 0.305)),
                0.044,
                0.036,
                0.042,
                ship_yaw @ rot_deg(90, 0, 0),
                m["vib_glow"],
                segs=8,
                bevel=0.0,
                smooth=True,
            )
        )

    # 4. Wide Tinted Bronze-Violet Faceted Cockpit Canopy + Glowing Interior Holo-Console (z = 0.39 .. 0.60)
    objs.append(add_chamfer_box("SkiffCockpitHUD", xf((0.0, -0.09, 0.440)), (0.115, 0.095, 0.044), ship_yaw @ rot_deg(-18, 0, 0), m["vib_bright"], bevel=0.0))

    canopy_rings = [
        (0.395, [
            (0.00, -0.230),
            (0.132, -0.100),
            (0.152, 0.075),
            (0.100, 0.205),
            (0.00, 0.240),
            (-0.100, 0.205),
            (-0.152, 0.075),
            (-0.132, -0.100),
        ]),
        (0.515, [
            (0.00, -0.150),
            (0.092, -0.052),
            (0.108, 0.065),
            (0.068, 0.152),
            (0.00, 0.178),
            (-0.068, 0.152),
            (-0.108, 0.065),
            (-0.092, -0.052),
        ]),
        (0.585, [
            (0.00, -0.058),
            (0.048, -0.012),
            (0.055, 0.045),
            (0.035, 0.092),
            (0.00, 0.108),
            (-0.035, 0.092),
            (-0.055, 0.045),
            (-0.048, -0.012),
        ]),
    ]
    objs.append(add_lofted_prism("SkiffCanopyGlass", canopy_rings, m["canopy"], rot_mat3=ship_yaw))

    objs.append(
        add_tapered_curve_mesh(
            "SkiffCanopySpine",
            [xf((0.0, -0.230, 0.402)), xf((0.0, -0.146, 0.520)), xf((0.0, -0.054, 0.592)), xf((0.0, 0.105, 0.590)), xf((0.0, 0.240, 0.408))],
            [0.012, 0.012, 0.011, 0.011, 0.012],
            m["bronze"],
            segs=5,
        )
    )
    for sgn in (-1.0, 1.0):
        objs.append(
            add_tapered_curve_mesh(
                f"SkiffCanopyFrame_{sgn:+.0f}",
                [xf((sgn * 0.132, -0.095, 0.402)), xf((sgn * 0.092, -0.048, 0.520)), xf((sgn * 0.048, -0.010, 0.590))],
                [0.010, 0.010, 0.009],
                m["bronze"],
                segs=5,
            )
        )

    clip_objs_to_ground(objs, 0.0)
    validate_and_export_terrain("terrain_wakanda_block_b", objs, MODELS_DIR, MOBILE_DIR, kind="block", mobile_target_tris=280)


def build_wakanda_hind():
    """
    Raw Glowing Vibranium Outcrop & Savanna Foliage (kind='hind', z=0..0.32)
    Low perimeter terrain cover: dark basalt boulders bursting with glowing bright-violet
    Vibranium crystal prisms alongside stylized warm-olive & golden-green sculpted savanna foliage!
    """
    clear_scene()
    m = make_wakanda_mats()
    objs = []

    # 1. Dark Basalt Boulders & Warm Sandstone Ledges (perimeter clusters leaving open hero center!)
    objs.append(add_jagged_rock("WakBasaltA1", (-0.24, 0.18, 0.050), (0.185, 0.155, 0.145), m["basalt"], seed=31))
    objs.append(add_jagged_rock("WakBasaltA2", (-0.34, 0.05, 0.032), (0.115, 0.105, 0.098), m["basalt"], seed=37))
    objs.append(add_jagged_rock("WakBasaltB1", (0.24, -0.19, 0.042), (0.175, 0.145, 0.128), m["basalt"], seed=41))
    objs.append(add_jagged_rock("WakSandShelf1", (0.09, -0.29, 0.024), (0.125, 0.090, 0.066), m["sandstone"], seed=47))
    objs.append(add_jagged_rock("WakSandShelf2", (-0.10, 0.30, 0.022), (0.110, 0.085, 0.060), m["terracotta"], seed=53))

    # 2. Prominent Bursting Glowing Bright-Violet Vibranium Crystal Prisms (z = 0.04 .. 0.32!)
    vib_crystals = [
        # Back-left major Vibranium crystal burst
        ((-0.24, 0.19, 0.06), 0.064, 0.275, (14, -14, 15), m["vib_glow"]),
        ((-0.17, 0.12, 0.05), 0.052, 0.240, (-18, 14, -25), m["vib_bright"]),
        ((-0.32, 0.22, 0.05), 0.054, 0.225, (20, -24, 42), m["vib_bright"]),
        ((-0.28, 0.07, 0.04), 0.044, 0.185, (-22, -16, 8), m["vib_glow"]),
        ((-0.36, 0.05, 0.04), 0.038, 0.165, (10, -28, -20), m["vib_bright"]),
        # Front-right major Vibranium crystal burst
        ((0.25, -0.18, 0.05), 0.060, 0.265, (-15, 16, -18), m["vib_glow"]),
        ((0.18, -0.23, 0.04), 0.048, 0.220, (-22, -12, 32), m["vib_bright"]),
        ((0.32, -0.13, 0.04), 0.046, 0.195, (14, 24, 60), m["vib_glow"]),
        ((0.22, -0.10, 0.04), 0.038, 0.160, (18, -14, -40), m["vib_bright"]),
    ]
    for ci, (pos, rad, h, rdeg, cmat) in enumerate(vib_crystals):
        objs.append(add_prism_shard(f"WakVibPrism_{ci}", pos, rad, h, rot_deg(*rdeg), cmat, sides=6, tip_ratio=0.30))

    # 3. Stylized Warm-Olive & Golden-Green Sculpted Savanna Foliage Clusters!
    acacia_root = Vector((0.23, 0.21, 0.00))
    objs.append(
        add_tapered_curve_mesh(
            "WakAcaciaTrunk1",
            [acacia_root, acacia_root + Vector((0.02, -0.02, 0.10)), acacia_root + Vector((0.05, 0.02, 0.19))],
            [0.032, 0.022, 0.015],
            m["bark"],
            segs=5,
        )
    )
    objs.append(
        add_tapered_curve_mesh(
            "WakAcaciaTrunk2",
            [acacia_root + Vector((0.0, 0.0, 0.04)), acacia_root + Vector((-0.05, -0.03, 0.12)), acacia_root + Vector((-0.08, 0.01, 0.17))],
            [0.024, 0.018, 0.012],
            m["bark"],
            segs=5,
        )
    )
    objs.append(add_sculpted_rock_mound("WakAcaciaPadLow", (0.24, 0.22, 0.145), (0.185, 0.165, 0.085), m["olive"], seed=61))
    objs.append(add_sculpted_rock_mound("WakAcaciaPadTop", (0.26, 0.23, 0.195), (0.145, 0.130, 0.072), m["gold_green"], seed=67))
    objs.append(add_sculpted_rock_mound("WakAcaciaPadSide", (0.13, 0.22, 0.130), (0.105, 0.095, 0.062), m["olive"], seed=71))

    # Front-left spiky sculpted savanna aloe/agave rosette + olive turf
    rosette_c = Vector((-0.24, -0.20, 0.005))
    objs.append(add_sculpted_rock_mound("WakSavannaTurf", (-0.25, -0.20, 0.00), (0.145, 0.135, 0.055), m["olive"], seed=73))
    for ring_i, (n_blades, tilt_deg, bl_len, bl_w, bmat, yaw_off) in enumerate((
        (6, 52.0, 0.215, 0.044, m["olive"], 0.0),
        (5, 28.0, 0.240, 0.038, m["gold_green"], 30.0),
    )):
        for bi in range(n_blades):
            ang = yaw_off + bi * (360.0 / n_blades)
            rm = rot_deg(0.0, 0.0, ang) @ rot_deg(tilt_deg, 0.0, 0.0)
            bm = bmesh.new()
            pts_sec = [
                (0.00, bl_w * 0.55, 0.012, 0.000),
                (0.42, bl_w * 0.48, 0.010, -0.015),
                (0.76, bl_w * 0.26, 0.007, -0.038),
            ]
            rings = []
            for frac, hw, ht, curve_y in pts_sec:
                z = bl_len * frac
                rings.append([
                    bm.verts.new(Vector((-hw, curve_y, z))),
                    bm.verts.new(Vector((0.0, curve_y + ht, z))),
                    bm.verts.new(Vector((hw, curve_y, z))),
                    bm.verts.new(Vector((0.0, curve_y - ht, z))),
                ])
            tip = bm.verts.new(Vector((0.0, -0.058, bl_len)))
            bm.faces.new(list(reversed(rings[0])))
            for ri in range(len(rings) - 1):
                ra, rb = rings[ri], rings[ri + 1]
                for k in range(4):
                    nk = (k + 1) % 4
                    bm.faces.new((ra[k], ra[nk], rb[nk], rb[k]))
            for k in range(4):
                nk = (k + 1) % 4
                bm.faces.new((rings[-1][k], rings[-1][nk], tip))
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
            for v in bm.verts:
                v.co = (rm @ v.co) + rosette_c
            mesh = bpy.data.meshes.new(f"WakBlade_{ring_i}_{bi}")
            bm.to_mesh(mesh)
            bm.free()
            bobj = bpy.data.objects.new(f"WakBlade_{ring_i}_{bi}", mesh)
            link_obj(bobj)
            bobj.data.materials.append(bmat)
            objs.append(bobj)

    objs.append(add_sculpted_rock_mound("WakScrubTuft", (0.31, 0.08, 0.00), (0.095, 0.090, 0.085), m["gold_green"], seed=79))

    clip_objs_to_ground(objs, 0.0)
    validate_and_export_terrain("terrain_wakanda_hind", objs, MODELS_DIR, MOBILE_DIR, kind="hind", mobile_target_tris=190)


# ===========================================================================
# Main Batch Build & Studio Visual Audit Sheet
# ===========================================================================

def main():
    print("=== BUILDING BESPOKE TERRAIN GROUP 3 (Maps 7–8: Asgard & Wakanda) ===")
    build_asgard_elev()
    build_asgard_block_a()
    build_asgard_block_b()
    build_asgard_hind()

    build_wakanda_elev()
    build_wakanda_block_a()
    build_wakanda_block_b()
    build_wakanda_hind()

    map_rows = [
        (
            "asgard_bifrost",
            [
                "terrain_asgard_elev",
                "terrain_asgard_block_a",
                "terrain_asgard_block_b",
                "terrain_asgard_hind",
            ],
        ),
        (
            "wakanda_basin",
            [
                "terrain_wakanda_elev",
                "terrain_wakanda_block_a",
                "terrain_wakanda_block_b",
                "terrain_wakanda_hind",
            ],
        ),
    ]
    render_terrain_audit_sheet(MODELS_DIR, map_rows, AUDIT_PNG)
    print("=== TERRAIN GROUP 3 COMPLETE ===")


if __name__ == "__main__":
    main()
