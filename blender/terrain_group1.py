"""
HERO-TABLETOP — Bespoke Map Terrain Sculpting: Group 1 (Maps 1–3)
Blender 5.2.1

Builds, validates, dual-exports (GLB + Mobile WebGL2 JSON), and renders a studio
audit contact sheet for all 12 terrain props:
  1. Alleyway Ambush (alley): elev, block_a, block_b, hind
  2. Downtown Manhattan (manhattan): elev, block_a, block_b, hind
  3. Stark Tower Plaza (stark_plaza): elev, block_a, block_b, hind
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
    add_jagged_rock,
    add_sphere_ornament,
    add_torus_ring,
    render_terrain_audit_sheet,
    validate_and_export_terrain,
)

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODELS_DIR = os.path.join(_ROOT, "public", "models")
MOBILE_DIR = os.path.join(_ROOT, "blender", "mobile_meshes")
AUDIT_PNG = os.path.join(_ROOT, "qa-artifacts", "terrain_audit", "terrain_group1_audit.png")


# ---------------------------------------------------------------------------
# Crisp Low-Poly Architectural & Diorama Primitive Helpers
# ---------------------------------------------------------------------------

def add_box(name, center, size, rot_mat3, mat, bevel=0.0, smooth=False, subdiv_xy=False):
    """Fast bmesh box with optional 1-segment chamfer and optional center XY vertex for deck checks."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    if subdiv_xy:
        # Subdivide top/bottom & side spans cleanly so center (0,0,z_top) has an exact vertex
        bmesh.ops.subdivide_edges(bm, edges=list(bm.edges), cuts=1, use_grid_fill=True)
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


def add_cyl(name, center, r1, r2, depth, rot_mat3, mat, segs=10, bevel=0.0, smooth=True):
    """Lean bmesh cylinder/cone with optional 1-segment cap bevel."""
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=segs,
        radius1=r1,
        radius2=r2,
        depth=depth,
    )
    if bevel > 0.0:
        cap_edges = [e for e in bm.edges if abs(e.verts[0].co.z - e.verts[1].co.z) < 1e-4]
        if cap_edges:
            bmesh.ops.bevel(
                bm,
                geom=cap_edges,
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


def add_extruded_xz(name, pts_xz, y_min, y_max, mat, rot_mat3=None, offset=(0, 0, 0), bevel=0.004, smooth=False):
    """Extrude a 2D profile [(x, z), ...] along Y from y_min to y_max."""
    bm = bmesh.new()
    v0 = [bm.verts.new(Vector((px, y_min, pz))) for px, pz in pts_xz]
    v1 = [bm.verts.new(Vector((px, y_max, pz))) for px, pz in pts_xz]
    n = len(pts_xz)
    bm.faces.new(v0)
    bm.faces.new(list(reversed(v1)))
    for i in range(n):
        ni = (i + 1) % n
        bm.faces.new((v0[i], v1[i], v1[ni], v0[ni]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if bevel > 0.0:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel, segments=1, affect='EDGES', clamp_overlap=True)
    off_v = Vector(offset)
    if rot_mat3 is not None or off_v.length > 0:
        for v in bm.verts:
            p = rot_mat3 @ v.co if rot_mat3 is not None else v.co
            v.co = p + off_v
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    link_obj(obj)
    obj.data.materials.append(mat)
    if smooth:
        set_smooth(obj)
    return obj


def add_extruded_yz(name, pts_yz, x_min, x_max, mat, rot_mat3=None, offset=(0, 0, 0), bevel=0.004, smooth=False):
    """Extrude a 2D side profile [(y, z), ...] along X from x_min to x_max."""
    bm = bmesh.new()
    v0 = [bm.verts.new(Vector((x_min, py, pz))) for py, pz in pts_yz]
    v1 = [bm.verts.new(Vector((x_max, py, pz))) for py, pz in pts_yz]
    n = len(pts_yz)
    bm.faces.new(list(reversed(v0)))
    bm.faces.new(v1)
    for i in range(n):
        ni = (i + 1) % n
        bm.faces.new((v0[i], v0[ni], v1[ni], v1[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if bevel > 0.0:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel, segments=1, affect='EDGES', clamp_overlap=True)
    off_v = Vector(offset)
    if rot_mat3 is not None or off_v.length > 0:
        for v in bm.verts:
            p = rot_mat3 @ v.co if rot_mat3 is not None else v.co
            v.co = p + off_v
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    link_obj(obj)
    obj.data.materials.append(mat)
    if smooth:
        set_smooth(obj)
    return obj


def add_trash_bag(name, center_xy, radius, height, mat, tie_mat=None, seed=1, z_base=0.0):
    """Sculpted plump crinkled garbage bag with gathered tied neck, optional drawstring tie, & bunny-ear knot."""
    rng = random.Random(seed)
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=9, v_segments=6, radius=1.0)
    cx, cy = center_xy
    for v in bm.verts:
        u = (v.co.z + 1.0) * 0.5
        ang = math.atan2(v.co.y, v.co.x)
        fold = 1.0 + 0.09 * math.sin(ang * 5.0 + seed * 1.7) * math.sin(u * math.pi)
        bulge = 1.12 - 0.35 * (u ** 1.6) + 0.14 * math.sin(u * math.pi)
        if u > 0.80:
            t_neck = (u - 0.80) / 0.20
            bulge *= (1.0 - 0.68 * t_neck)
        jitter = 0.94 + 0.12 * rng.random()
        px = v.co.x * radius * bulge * fold * jitter + cx
        py = v.co.y * radius * bulge * fold * jitter + cy
        pz = z_base + max(0.0, u * height * 0.84)
        v.co = Vector((px, py, pz))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    link_obj(obj)
    obj.data.materials.append(mat)
    set_smooth(obj)
    parts = [obj]
    if tie_mat is not None:
        parts.append(add_cyl(
            f"{name}_Tie",
            Vector((cx, cy, z_base + height * 0.80)),
            radius * 0.34,
            radius * 0.32,
            height * 0.07,
            None,
            tie_mat,
            segs=7,
            smooth=False,
        ))
    parts.append(add_cyl(
        f"{name}_EarA",
        Vector((cx - radius * 0.10, cy, z_base + height * 0.90)),
        radius * 0.14,
        radius * 0.25,
        height * 0.21,
        rot_deg(12, -26, seed * 40),
        mat,
        segs=6,
        smooth=True,
    ))
    parts.append(add_cyl(
        f"{name}_EarB",
        Vector((cx + radius * 0.10, cy + radius * 0.04, z_base + height * 0.88)),
        radius * 0.13,
        radius * 0.23,
        height * 0.19,
        rot_deg(-14, 28, seed * 40 + 70),
        mat,
        segs=6,
        smooth=True,
    ))
    return parts


def add_traffic_cone(name, center_xy, height, mat_orange, mat_white, mat_base, yaw_deg=0.0):
    """Crisp NYC traffic cone with weighted black base, tapered orange body & white reflective collar."""
    cx, cy = center_xy
    r_base = height * 0.30
    rm = rot_deg(0, 0, yaw_deg)
    parts = []
    base_h = height * 0.10
    parts.append(add_box(f"{name}_Base", Vector((cx, cy, base_h * 0.5)), (r_base * 2.0, r_base * 2.0, base_h), rm, mat_base))
    z1 = base_h
    z2 = height * 0.56
    r_bot = r_base * 0.78
    r_m1 = r_bot * 0.52
    parts.append(add_cyl(f"{name}_Low", Vector((cx, cy, (z1 + z2) * 0.5)), r_bot, r_m1, z2 - z1, None, mat_orange, segs=9))
    z3 = height * 0.76
    r_m2 = r_bot * 0.34
    parts.append(add_cyl(f"{name}_Band", Vector((cx, cy, (z2 + z3) * 0.5)), r_m1 * 1.01, r_m2 * 1.01, z3 - z2, None, mat_white, segs=9))
    parts.append(add_cyl(f"{name}_Top", Vector((cx, cy, (z3 + height) * 0.5)), r_m2, r_bot * 0.14, height - z3, None, mat_orange, segs=9))
    return parts


def bake_world_transform(objs, rot_mat3, offset=(0, 0, 0)):
    """Bake rotation & translation into mesh vertices so world bounds & exports stay exact."""
    rm = rot_mat3.to_4x4() if rot_mat3 is not None else Matrix.Identity(4)
    xf = Matrix.Translation(Vector(offset)) @ rm
    for o in objs:
        if o.type != 'MESH':
            continue
        for v in o.data.vertices:
            v.co = xf @ v.co
        o.data.update()


def clamp_min_z_zero(objs):
    """Ensure no tilted debris shard ever dips below z=0.000."""
    for o in objs:
        if o.type != 'MESH':
            continue
        min_z = min((v.co.z for v in o.data.vertices), default=0.0)
        if min_z < 0.0:
            dz = -min_z
            for v in o.data.vertices:
                v.co.z += dz
            o.data.update()


# ===========================================================================
# MAP 1: ALLEYWAY AMBUSH (Hell's Kitchen rain-slicked brick alley)
# ===========================================================================

def build_alley_elev():
    """terrain_alley_elev: Brick Fire-Escape Ledge (exact z=0.440 walkable steel grate top!)."""
    clear_scene()
    m_brick_a = make_pbr_mat("AlleyBrickA", "#943d30", roughness=0.84, mobile_mat_type=0)
    m_brick_b = make_pbr_mat("AlleyBrickB", "#762e23", roughness=0.86, mobile_mat_type=0)
    m_mortar = make_pbr_mat("AlleyMortar", "#322e31", roughness=0.88, mobile_mat_type=0)
    m_stone = make_pbr_mat("AlleyPlinth", "#4d4c52", roughness=0.86, mobile_mat_type=0)
    m_iron = make_pbr_mat("AlleyCastIron", "#272e37", metallic=0.74, roughness=0.36, mobile_mat_type=1)
    m_grate = make_pbr_mat("AlleyGrateSteel", "#5f6c7b", metallic=0.80, roughness=0.32, mobile_mat_type=1)
    m_bolt = make_pbr_mat("AlleyBoltSteel", "#8b98a8", metallic=0.84, roughness=0.28, mobile_mat_type=1)
    m_rust = make_pbr_mat("AlleyRustAccent", "#733d24", roughness=0.78, mobile_mat_type=0)

    objs = []
    # Grounded rain-slicked stone footing slab (z=0.000..0.055)
    objs.append(add_box("BasePlinth", Vector((0, 0, 0.0275)), (0.980, 0.980, 0.055), None, m_stone))

    # Recessed dark mortar inner core (z=0.055..0.412)
    objs.append(add_box("MortarCore", Vector((0, 0, 0.2335)), (0.936, 0.936, 0.357), None, m_mortar))

    # 4 Distinct weathered brick courses creating crisp physical mortar shadow bands (width 0.956 so quoins sit cleanly proud!)
    courses = [
        (0.055, 0.132, 0.956, m_brick_b),
        (0.146, 0.224, 0.954, m_brick_a),
        (0.238, 0.316, 0.956, m_brick_b),
        (0.330, 0.402, 0.954, m_brick_a),
    ]
    for idx, (z0, z1, w, mat) in enumerate(courses):
        objs.append(add_box(f"BrickCourse_{idx}", Vector((0, 0, (z0 + z1) * 0.5)), (w, w, z1 - z0), None, mat))

    # Subtle weathered projecting brick relief blocks on all 4 facades
    for face_ang in (0, 90, 180, 270):
        rm = rot_deg(0, 0, face_ang)
        for bx, bz, bw, bm_mat in [
            (-0.24, 0.185, 0.14, m_brick_b),
            (0.18, 0.277, 0.16, m_brick_a),
            (-0.08, 0.366, 0.15, m_brick_b),
        ]:
            pos = rm @ Vector((bx, -0.483, bz))
            objs.append(add_box(f"Quoin_{face_ang}_{int(bz*100)}", pos, (bw, 0.012, 0.056), rm, bm_mat))

    # Cast-iron vertical corner angle-straps & diagonal under-ledge fire-escape brackets
    for sx in (-1, 1):
        for sy in (-1, 1):
            objs.append(add_box(f"CornerIron_{sx}_{sy}", Vector((sx * 0.474, sy * 0.474, 0.238)), (0.032, 0.032, 0.365), None, m_iron))
            objs.append(add_box(f"GussetX_{sx}_{sy}", Vector((sx * 0.422, sy * 0.472, 0.360)), (0.090, 0.024, 0.085), rot_deg(0, sx * 36, 0), m_iron))
            objs.append(add_box(f"GussetY_{sx}_{sy}", Vector((sx * 0.472, sy * 0.422, 0.360)), (0.024, 0.090, 0.085), rot_deg(-sy * 36, 0, 0), m_iron))

    # Front & side cast-iron under-ledge center corbel brackets with rusted tie-plate detail
    for face_ang in (0, 90, 180, 270):
        rm = rot_deg(0, 0, face_ang)
        p_br = rm @ Vector((0.0, -0.468, 0.370))
        objs.append(add_box(f"MidBracket_{face_ang}", p_br, (0.046, 0.044, 0.086), rm, m_rust if face_ang in (0, 180) else m_iron))
        p_tie = rm @ Vector((0.0, -0.483, 0.200))
        objs.append(add_box(f"TiePlate_{face_ang}", p_tie, (0.072, 0.012, 0.072), rot_deg(0, 45, face_ang), m_iron))

    # Fire-Escape Steel Perimeter Frame (z=0.402..0.440, outer 0.980 x 0.980, inner 0.876 x 0.876)
    frame_h = 0.038
    frame_z = ELEV_TOP_Z - frame_h * 0.5
    bar_w = 0.052
    objs.append(add_box("FrameFront", Vector((0, -0.490 + bar_w * 0.5, frame_z)), (0.980, bar_w, frame_h), None, m_iron))
    objs.append(add_box("FrameBack", Vector((0, 0.490 - bar_w * 0.5, frame_z)), (0.980, bar_w, frame_h), None, m_iron))
    objs.append(add_box("FrameLeft", Vector((-0.490 + bar_w * 0.5, 0, frame_z)), (bar_w, 0.980 - bar_w * 2, frame_h), None, m_iron))
    objs.append(add_box("FrameRight", Vector((0.490 - bar_w * 0.5, 0, frame_z)), (bar_w, 0.980 - bar_w * 2, frame_h), None, m_iron))

    # Dark recessed shadow backing beneath fire-escape grate slats (z=0.402..0.422)
    objs.append(add_box("GrateUnderPlate", Vector((0, 0, 0.412)), (0.876, 0.876, 0.020), None, m_mortar))

    # Walkable slatted brushed-steel fire-escape grate bars flush at EXACT z=0.440!
    slat_z = 0.432
    slat_h = 0.016  # top = EXACT 0.440!
    for i in range(7):
        sy = -0.375 + i * 0.125
        # Subdivide center slat (i==3) so exact vertex exists at (0, 0, 0.440) for validation!
        objs.append(add_box(f"GrateSlat_{i}", Vector((0, sy, slat_z)), (0.876, 0.068, slat_h), None, m_grate, subdiv_xy=(i == 3)))
    # Cross stringers recessed 8mm cleanly beneath the grate slats (top = 0.432, zero Z-fighting!)
    for sx in (-0.28, 0.0, 0.28):
        objs.append(add_box(f"GrateCross_{sx:+.2f}", Vector((sx, 0, 0.424)), (0.036, 0.876, 0.016), None, m_iron))

    # Bright riveted corner steel bolt studs at |x|,|y| > 0.445, height = 0.452 (<= 0.456!)
    for sx in (-1, 1):
        for sy in (-1, 1):
            objs.append(add_cyl(
                f"BoltStud_{sx}_{sy}",
                Vector((sx * 0.464, sy * 0.464, 0.446)),
                0.018,
                0.015,
                0.012,
                None,
                m_bolt,
                segs=6,
                smooth=False,
            ))

    validate_and_export_terrain("terrain_alley_elev", objs, MODELS_DIR, MOBILE_DIR, kind='elev', mobile_target_tris=210)


def build_alley_block_a():
    """terrain_alley_block_a: Industrial Alley Dumpster (battered dark-green steel, ajar lid, overflowing trash bags, hazard accent)."""
    clear_scene()
    m_green = make_pbr_mat("DumpsterGreen", "#25583e", metallic=0.38, roughness=0.42, mobile_mat_type=1)
    m_green_dk = make_pbr_mat("DumpsterGreenDk", "#183c2a", metallic=0.40, roughness=0.46, mobile_mat_type=1)
    m_rust = make_pbr_mat("DumpsterRust", "#753f24", roughness=0.72, mobile_mat_type=0)
    m_iron = make_pbr_mat("DumpsterIron", "#2e353f", metallic=0.68, roughness=0.40, mobile_mat_type=1)
    m_lid = make_pbr_mat("DumpsterLid", "#2a303a", roughness=0.60, mobile_mat_type=0)
    m_cavity = make_pbr_mat("DumpsterCavity", "#15181e", roughness=0.88, mobile_mat_type=0)
    m_bag_a = make_pbr_mat("TrashBagA", "#333a47", roughness=0.58, mobile_mat_type=0)
    m_bag_b = make_pbr_mat("TrashBagB", "#424b59", roughness=0.60, mobile_mat_type=0)
    m_tie = make_pbr_mat("TrashTieYellow", "#e5c142", roughness=0.74, mobile_mat_type=0)
    m_hazard = make_pbr_mat("DumpsterHazard", "#f0ae24", roughness=0.72, mobile_mat_type=0)
    m_flyer = make_pbr_mat("AlleyFlyer", "#efe6d2", roughness=0.82, mobile_mat_type=0)
    m_card = make_pbr_mat("AlleyCardboard", "#b5854f", roughness=0.84, mobile_mat_type=0)

    objs = []
    # 1. Rusted steel bumper skids & feet grounded cleanly at z=0.000..0.055
    for sx in (-0.27, 0.27):
        objs.append(add_box(f"Skid_{sx:+.2f}", Vector((sx, 0.0, 0.025)), (0.075, 0.45, 0.050), None, m_rust))
    for sx in (-0.31, 0.31):
        for sy in (-0.19, 0.19):
            objs.append(add_box(f"Foot_{sx:+.2f}_{sy:+.2f}", Vector((sx, sy, 0.022)), (0.055, 0.055, 0.044), None, m_iron))

    # 2. Sloped-front NYC steel dumpster main hull (z=0.050..0.505 front, 0.595 back)
    hull_yz = [
        (-0.21, 0.050),
        (0.21, 0.050),
        (0.24, 0.595),
        (-0.24, 0.505),
    ]
    objs.append(add_extruded_yz("DumpsterBody", hull_yz, -0.355, 0.355, m_green, bevel=0.006))

    # Dark recessed interior trash pit plate so ajar lid reveals depth
    objs.append(add_box("TrashCavity", Vector((0, 0.0, 0.485)), (0.65, 0.40, 0.04), rot_deg(-11, 0, 0), m_cavity))

    # Rolled steel upper reinforcement rim collar around all 4 sides
    rim_rot = rot_deg(-11, 0, 0)
    objs.append(add_box("RimFront", Vector((0, -0.244, 0.500)), (0.750, 0.036, 0.040), rim_rot, m_green_dk))
    objs.append(add_box("RimBack", Vector((0, 0.244, 0.594)), (0.750, 0.036, 0.040), rim_rot, m_green_dk))
    for sx in (-0.362, 0.362):
        objs.append(add_box(f"RimSide_{sx:+.2f}", Vector((sx, 0.0, 0.547)), (0.034, 0.510, 0.040), rim_rot, m_green_dk))

    # Stamped vertical structural steel ribs on front & back panels
    for rx in (-0.26, -0.13, 0.0, 0.13, 0.26):
        objs.append(add_box(f"FrontRib_{rx:+.2f}", Vector((rx, -0.232, 0.275)), (0.030, 0.022, 0.390), rot_deg(-4, 0, 0), m_green_dk))
        objs.append(add_box(f"BackRib_{rx:+.2f}", Vector((rx, 0.232, 0.315)), (0.030, 0.022, 0.460), rot_deg(4, 0, 0), m_green_dk))

    # Heavy rusted-steel forklift pocket sleeves on left & right sides
    for sx in (-0.382, 0.382):
        objs.append(add_box(f"ForkPocket_{sx:+.2f}", Vector((sx, 0.0, 0.265)), (0.056, 0.250, 0.105), None, m_rust))
        objs.append(add_box(f"ForkHole_{sx:+.2f}", Vector((sx + (0.026 if sx > 0 else -0.026), 0.0, 0.265)), (0.010, 0.190, 0.068), None, m_cavity))

    # Lower rusty bumper guard, amber hazard strips & torn street-flyer poster on front face
    objs.append(add_box("FrontBumper", Vector((0, -0.236, 0.095)), (0.720, 0.028, 0.048), None, m_rust))
    for hx in (-0.25, -0.14, 0.14, 0.25):
        objs.append(add_box(f"HazardMark_{hx:+.2f}", Vector((hx, -0.246, 0.415)), (0.068, 0.012, 0.044), rot_deg(-4, 0, 0), m_hazard))
    objs.append(add_box("StreetFlyer", Vector((0.065, -0.244, 0.290)), (0.098, 0.010, 0.128), rot_deg(-4, 6, 0), m_flyer))
    objs.append(add_box("FlyerBanner", Vector((0.065, -0.250, 0.328)), (0.078, 0.006, 0.026), rot_deg(-4, 6, 0), m_hazard))

    # 3. Double hinged black plastic lids: left closed, right propped dramatically ajar with overflowing trash!
    objs.append(add_cyl("HingeRod", Vector((0, 0.250, 0.608)), 0.014, 0.014, 0.74, rot_deg(0, 90, 0), m_iron, segs=7))

    # Left lid (closed neatly along sloped top)
    l_lid_rot = rot_deg(-11, 0, 0)
    objs.append(add_box("LidLeft", Vector((-0.180, 0.0, 0.568)), (0.352, 0.495, 0.030), l_lid_rot, m_lid, bevel=0.003))
    for lrx in (-0.28, -0.18, -0.08):
        objs.append(add_box(f"LidLeftRib_{lrx:+.2f}", Vector((lrx, 0.0, 0.585)), (0.022, 0.410, 0.014), l_lid_rot, m_iron))

    # Overflowing stuffed garbage bags & tilted cardboard shipping box peeking out from right half!
    objs.extend(add_trash_bag("DumpBag1", (0.14, -0.06), 0.135, 0.21, m_bag_a, tie_mat=m_tie, seed=11, z_base=0.455))
    objs.extend(add_trash_bag("DumpBag2", (0.24, 0.06), 0.115, 0.19, m_bag_b, tie_mat=m_tie, seed=23, z_base=0.475))
    objs.append(add_box("CrushedBox", Vector((0.05, -0.11, 0.555)), (0.15, 0.13, 0.10), rot_deg(-16, 22, 16), m_card))

    # Right lid hinged at rear (y=+0.245, z=0.608), propped clearly open (+16° upward -> front lifts to z=0.720!)
    hinge_p = Vector((0.180, 0.245, 0.608))
    open_rot = rot_deg(16, 0, 0)
    r_lid_center = hinge_p + open_rot @ Vector((0.0, -0.245, 0.016))
    objs.append(add_box("LidRight", r_lid_center, (0.352, 0.495, 0.030), open_rot, m_lid, bevel=0.003))
    # Crisp lighter handle lip on front edge of propped lid so ajar angle reads dramatically!
    lip_c = hinge_p + open_rot @ Vector((0.0, -0.495, 0.010))
    objs.append(add_box("LidRightLip", lip_c, (0.352, 0.020, 0.036), open_rot, m_iron))
    for rrx in (-0.10, 0.0, 0.10):
        rc = hinge_p + open_rot @ Vector((rrx, -0.245, 0.034))
        objs.append(add_box(f"LidRightRib_{rrx:+.2f}", rc, (0.022, 0.410, 0.014), open_rot, m_iron))

    bake_world_transform(objs, rot_deg(0, 0, 12))
    validate_and_export_terrain("terrain_alley_block_a", objs, MODELS_DIR, MOBILE_DIR, kind='block', mobile_target_tris=260)


def build_alley_block_b():
    """terrain_alley_block_b: Tenement Brick Chimney & Steam Vent Stack (tall z=1.28 brick flue, curved duct, glowing caged sconce)."""
    clear_scene()
    m_brick_a = make_pbr_mat("ChimBrickA", "#923c2f", roughness=0.84, mobile_mat_type=0)
    m_brick_b = make_pbr_mat("ChimBrickB", "#732d23", roughness=0.86, mobile_mat_type=0)
    m_mortar = make_pbr_mat("ChimMortar", "#363134", roughness=0.88, mobile_mat_type=0)
    m_stone = make_pbr_mat("ChimStone", "#706b66", roughness=0.84, mobile_mat_type=0)
    m_terra = make_pbr_mat("ChimTerracotta", "#a84c32", roughness=0.82, mobile_mat_type=0)
    m_iron = make_pbr_mat("ChimIron", "#272d36", metallic=0.74, roughness=0.36, mobile_mat_type=1)
    m_duct = make_pbr_mat("ChimDuct", "#9aa5b0", metallic=0.82, roughness=0.28, mobile_mat_type=1)
    m_duct_dk = make_pbr_mat("ChimDuctDk", "#5e6873", metallic=0.78, roughness=0.34, mobile_mat_type=1)
    m_soot = make_pbr_mat("ChimSoot", "#222024", roughness=0.90, mobile_mat_type=0)
    m_lamp = make_pbr_mat("AlleySconceGlow", "#ffc252", emission_hex="#ff9d24", emission_strength=2.7, roughness=0.22, mobile_mat_type=3)

    objs = []
    cx, cy = -0.08, 0.02

    # 1. Stepped stone foundation plinth (z=0.000..0.140)
    objs.append(add_box("BaseFoot", Vector((cx, cy, 0.035)), (0.56, 0.52, 0.070), None, m_stone))
    objs.append(add_box("BaseStep", Vector((cx, cy, 0.105)), (0.50, 0.46, 0.070), None, m_mortar))

    # 2. Tall weathered red-brick flue tower (z=0.140..1.080) with physical mortar channels
    objs.append(add_box("FlueCore", Vector((cx, cy, 0.610)), (0.42, 0.39, 0.940), None, m_mortar))
    n_tiers = 7
    for i in range(n_tiers):
        z0 = 0.145 + i * 0.134
        z1 = z0 + 0.118
        t = i / float(n_tiers - 1)
        wx = 0.475 - 0.055 * t
        wy = 0.435 - 0.050 * t
        objs.append(add_box(f"BrickTier_{i}", Vector((cx, cy, (z0 + z1) * 0.5)), (wx, wy, z1 - z0), None, m_brick_a if i % 2 == 0 else m_brick_b))

    # Corner stone/brick quoins along front edges
    for i in range(0, n_tiers, 2):
        zc = 0.204 + i * 0.134
        for sx in (-1, 1):
            objs.append(add_box(f"Quoin_{i}_{sx}", Vector((cx + sx * 0.222, cy - 0.195, zc)), (0.066, 0.060, 0.108), None, m_stone if i == 0 else m_brick_b))

    # Cast-iron soot cleanout door on lower front face
    objs.append(add_box("CleanoutFrame", Vector((cx, cy - 0.232, 0.310)), (0.18, 0.024, 0.22), None, m_iron))
    objs.append(add_box("CleanoutDoor", Vector((cx, cy - 0.244, 0.310)), (0.14, 0.016, 0.18), None, m_soot))
    objs.append(add_box("CleanoutLatch", Vector((cx + 0.05, cy - 0.255, 0.310)), (0.022, 0.018, 0.055), None, m_duct))

    # 3. Stepped weathered stone cornice cap + terracotta chimney pot + iron rain hood (z=1.080..1.280)
    objs.append(add_box("CorniceLow", Vector((cx, cy, 1.105)), (0.48, 0.44, 0.050), None, m_stone))
    objs.append(add_box("CorniceTop", Vector((cx, cy, 1.150)), (0.54, 0.50, 0.042), None, m_stone, bevel=0.004))
    objs.append(add_cyl("FluePot", Vector((cx, cy, 1.202)), 0.120, 0.105, 0.068, None, m_terra, segs=8))
    objs.append(add_cyl("FlueInnerSoot", Vector((cx, cy, 1.234)), 0.088, 0.088, 0.012, None, m_soot, segs=8))
    for sx in (-0.085, 0.085):
        for sy in (-0.085, 0.085):
            objs.append(add_box(f"CapStrut_{sx:+.2f}_{sy:+.2f}", Vector((cx + sx, cy + sy, 1.242)), (0.014, 0.014, 0.058), None, m_iron))
    objs.append(add_cyl("RainCap", Vector((cx, cy, 1.266)), 0.165, 0.032, 0.028, None, m_iron, segs=4, smooth=False))

    # 4. Galvanized brushed-steel curved exhaust elbow duct running down +X side!
    duct_x = cx + 0.355
    duct_pts = [
        Vector((cx + 0.16, cy, 0.96)),
        Vector((cx + 0.27, cy, 0.95)),
        Vector((duct_x - 0.02, cy, 0.91)),
        Vector((duct_x, cy, 0.84)),
        Vector((duct_x, cy, 0.52)),
        Vector((duct_x, cy, 0.24)),
        Vector((duct_x + 0.04, cy - 0.04, 0.18)),
    ]
    duct_rads = [0.068, 0.068, 0.066, 0.066, 0.066, 0.066, 0.078]
    objs.append(add_tapered_curve_mesh("ExhaustDuct", duct_pts, duct_rads, m_duct, segs=9, cap_ends=True))
    objs.append(add_box("VentCondenser", Vector((duct_x + 0.01, cy - 0.02, 0.090)), (0.19, 0.19, 0.180), None, m_duct_dk))
    for lz in (0.055, 0.095, 0.135):
        objs.append(add_box(f"Louver_{int(lz*100)}", Vector((duct_x + 0.01, cy - 0.118, lz)), (0.13, 0.016, 0.018), rot_deg(25, 0, 0), m_iron))
    for fz in (0.76, 0.54, 0.32):
        objs.append(add_cyl(f"DuctFlange_{int(fz*100)}", Vector((duct_x, cy, fz)), 0.078, 0.078, 0.026, None, m_duct_dk, segs=9))
        objs.append(add_box(f"DuctBracket_{int(fz*100)}", Vector((cx + 0.25, cy, fz)), (0.15, 0.042, 0.028), None, m_iron))

    # 5. Exposed Warm Glowing Amber Hell's Kitchen Caged Alley Sconce Lamp on front brick wall!
    lx, ly, lz = cx - 0.02, cy - 0.22, 0.77
    objs.append(add_box("SconceMount", Vector((lx, ly, lz)), (0.072, 0.022, 0.090), None, m_iron))
    arm_pts = [
        Vector((lx, ly - 0.01, lz + 0.01)),
        Vector((lx, ly - 0.07, lz + 0.05)),
        Vector((lx, ly - 0.14, lz + 0.03)),
        Vector((lx, ly - 0.16, lz - 0.01)),
    ]
    objs.append(add_tapered_curve_mesh("SconceGooseneck", arm_pts, 0.012, m_iron, segs=6))
    # Compact iron hood + generous exposed glowing amber glass lantern cylinder visible from isometric camera!
    objs.append(add_cyl("SconceCap", Vector((lx, ly - 0.16, lz - 0.018)), 0.058, 0.022, 0.026, None, m_iron, segs=8))
    objs.append(add_cyl("SconceGlassGlow", Vector((lx, ly - 0.16, lz - 0.068)), 0.046, 0.048, 0.082, None, m_lamp, segs=10))
    objs.append(add_cyl("SconceBaseRing", Vector((lx, ly - 0.16, lz - 0.112)), 0.032, 0.046, 0.016, None, m_iron, segs=8))

    validate_and_export_terrain("terrain_alley_block_b", objs, MODELS_DIR, MOBILE_DIR, kind='block', mobile_target_tris=260)


def build_alley_hind():
    """terrain_alley_hind: Alley Crates, Trash Bags & Cones (low z=0.28 perimeter cluster leaving center clear!)."""
    clear_scene()
    m_wood_a = make_pbr_mat("CrateWoodA", "#a07243", roughness=0.84, mobile_mat_type=0)
    m_wood_b = make_pbr_mat("CrateWoodB", "#744e2b", roughness=0.86, mobile_mat_type=0)
    m_bag_a = make_pbr_mat("HindBagA", "#323945", roughness=0.58, mobile_mat_type=0)
    m_bag_b = make_pbr_mat("HindBagB", "#424b5a", roughness=0.60, mobile_mat_type=0)
    m_tie = make_pbr_mat("HindBagTie", "#e8c547", roughness=0.72, mobile_mat_type=0)
    m_orange = make_pbr_mat("ConeOrange", "#f45d1a", roughness=0.62, mobile_mat_type=0)
    m_white = make_pbr_mat("ConeWhite", "#f0f4f8", roughness=0.58, mobile_mat_type=0)
    m_rubber = make_pbr_mat("ConeRubber", "#1c2026", roughness=0.84, mobile_mat_type=0)
    m_brick = make_pbr_mat("ChippedBrick", "#a24636", roughness=0.86, mobile_mat_type=0)
    m_brick_dk = make_pbr_mat("ChippedBrickDk", "#7a3025", roughness=0.88, mobile_mat_type=0)

    objs = []

    # 1. Back-Left (-0.27, +0.25): Slatted wooden shipping crate (0.25 x 0.23 x 0.23, angled 14°)
    crate_parts = []
    cw, cd, ch = 0.25, 0.23, 0.23
    crate_parts.append(add_box("CrateCore", Vector((0, 0, ch * 0.5)), (cw - 0.022, cd - 0.022, ch - 0.016), None, m_wood_a))
    for sz in (0.016, ch - 0.016):
        crate_parts.append(add_box(f"CrateRimF_{sz:.2f}", Vector((0, -cd * 0.5 + 0.012, sz)), (cw, 0.024, 0.032), None, m_wood_b))
        crate_parts.append(add_box(f"CrateRimB_{sz:.2f}", Vector((0, cd * 0.5 - 0.012, sz)), (cw, 0.024, 0.032), None, m_wood_b))
        crate_parts.append(add_box(f"CrateRimL_{sz:.2f}", Vector((-cw * 0.5 + 0.012, 0, sz)), (0.024, cd - 0.044, 0.032), None, m_wood_b))
        crate_parts.append(add_box(f"CrateRimR_{sz:.2f}", Vector((cw * 0.5 - 0.012, 0, sz)), (0.024, cd - 0.044, 0.032), None, m_wood_b))
    for sx in (-cw * 0.5 + 0.014, cw * 0.5 - 0.014):
        for sy in (-cd * 0.5 + 0.014, cd * 0.5 - 0.014):
            crate_parts.append(add_box(f"CratePost_{sx:+.2f}_{sy:+.2f}", Vector((sx, sy, ch * 0.5)), (0.028, 0.028, ch), None, m_wood_b))
    crate_parts.append(add_box("CrateDiagF", Vector((0, -cd * 0.5 + 0.011, ch * 0.5)), (cw * 0.96, 0.020, 0.028), rot_deg(0, 40, 0), m_wood_b))
    crate_parts.append(add_box("CrateDiagR", Vector((cw * 0.5 - 0.011, 0, ch * 0.5)), (0.020, cd * 0.94, 0.028), rot_deg(40, 0, 0), m_wood_b))
    for py in (-0.06, 0.0, 0.06):
        crate_parts.append(add_box(f"CrateTopSlat_{py:+.2f}", Vector((0, py, ch - 0.008)), (cw - 0.03, 0.048, 0.016), None, m_wood_a))
    bake_world_transform(crate_parts, rot_deg(0, 0, 14), (-0.27, 0.25, 0.0))
    objs.extend(crate_parts)

    # 2. Back-Right (+0.26, +0.22): Pair of plump crinkled charcoal trash bags with yellow tied drawstrings
    objs.extend(add_trash_bag("AlleyBagA", (0.24, 0.24), 0.135, 0.23, m_bag_a, tie_mat=m_tie, seed=5, z_base=0.0))
    objs.extend(add_trash_bag("AlleyBagB", (0.33, 0.09), 0.105, 0.18, m_bag_b, tie_mat=m_tie, seed=9, z_base=0.0))

    # 3. Front-Right (+0.29, -0.27): Bright orange-and-white NYC safety traffic cone (z=0.275)
    objs.extend(add_traffic_cone("AlleyCone", (0.29, -0.27), 0.275, m_orange, m_white, m_rubber, yaw_deg=18))

    # 4. Front-Left (-0.27, -0.25): Cluster of chipped red bricks & loose broken plank along rim
    brick_specs = [
        ((-0.30, -0.28, 0.026), (0.115, 0.058, 0.052), rot_deg(0, 0, 22), m_brick),
        ((-0.21, -0.32, 0.026), (0.105, 0.056, 0.052), rot_deg(0, 0, -18), m_brick_dk),
        ((-0.26, -0.29, 0.076), (0.095, 0.054, 0.048), rot_deg(0, 0, 58), m_brick),
        ((-0.35, -0.17, 0.022), (0.072, 0.054, 0.044), rot_deg(0, 0, -35), m_brick_dk),
        ((-0.13, -0.35, 0.022), (0.068, 0.050, 0.044), rot_deg(0, 0, 12), m_brick),
        ((-0.34, -0.04, 0.012), (0.052, 0.220, 0.020), rot_deg(0, 0, -10), m_wood_b),
    ]
    for i, (pos, sz, rm, mat) in enumerate(brick_specs):
        objs.append(add_box(f"Brick_{i}", Vector(pos), sz, rm, mat))

    validate_and_export_terrain("terrain_alley_hind", objs, MODELS_DIR, MOBILE_DIR, kind='hind', mobile_target_tris=190)


# ===========================================================================
# MAP 2: DOWNTOWN MANHATTAN (Classic Midtown NYC intersection)
# ===========================================================================

def build_manhattan_elev():
    """terrain_manhattan_elev: NYC Limestone & Concrete Rooftop (exact z=0.440 flat top, cornice, windows, ladder, yellow safety border)."""
    clear_scene()
    m_lime = make_pbr_mat("NYCLimestone", "#d6c8ae", roughness=0.80, mobile_mat_type=0)
    m_lime_dk = make_pbr_mat("NYCLimestoneDk", "#b4a488", roughness=0.84, mobile_mat_type=0)
    m_conc = make_pbr_mat("NYCRoofConcrete", "#878e99", roughness=0.84, mobile_mat_type=0)
    m_seam = make_pbr_mat("NYCRoofSeam", "#484e57", roughness=0.88, mobile_mat_type=0)
    m_granite = make_pbr_mat("NYCGraniteBase", "#525760", roughness=0.84, mobile_mat_type=0)
    m_glass = make_pbr_mat("NYCWindowGlass", "#1c2d40", metallic=0.44, roughness=0.26, mobile_mat_type=1)
    m_steel = make_pbr_mat("NYCLadderSteel", "#373f4a", metallic=0.76, roughness=0.34, mobile_mat_type=1)
    m_yellow = make_pbr_mat("NYCSafetyYellow", "#eeb60a", roughness=0.70, mobile_mat_type=0)

    objs = []
    # 1. Grounded dark granite footing plinth (z=0.000..0.060)
    objs.append(add_box("GraniteBase", Vector((0, 0, 0.030)), (0.976, 0.976, 0.060), None, m_granite))

    # 2. Main Midtown limestone wall core (z=0.060..0.365)
    objs.append(add_box("LimestoneBody", Vector((0, 0, 0.2125)), (0.932, 0.932, 0.305), None, m_lime))

    # Corner stone pilasters giving classical Midtown architectural framing
    for sx in (-1, 1):
        for sy in (-1, 1):
            objs.append(add_box(f"Pilaster_{sx}_{sy}", Vector((sx * 0.448, sy * 0.448, 0.2125)), (0.066, 0.066, 0.305), None, m_lime_dk))

    # 3. Recessed dark window slits + projecting sills & lintels on all 4 facades
    for face_ang in (0, 90, 180, 270):
        rm = rot_deg(0, 0, face_ang)
        wx_list = (-0.25, 0.25) if face_ang == 0 else (-0.25, 0.0, 0.25)
        for wx in wx_list:
            objs.append(add_box(f"WinGlass_{face_ang}_{wx:+.2f}", rm @ Vector((wx, -0.468, 0.218)), (0.118, 0.014, 0.165), rm, m_glass))
            objs.append(add_box(f"WinSill_{face_ang}_{wx:+.2f}", rm @ Vector((wx, -0.474, 0.128)), (0.144, 0.028, 0.020), rm, m_lime_dk))
            objs.append(add_box(f"WinLintel_{face_ang}_{wx:+.2f}", rm @ Vector((wx, -0.474, 0.308)), (0.144, 0.028, 0.022), rm, m_lime_dk))

    # 4. Classical stepped warm cream-limestone cornice molding wrapping all 4 sides (z=0.355..0.416)
    objs.append(add_box("CorniceStep1", Vector((0, 0, 0.368)), (0.960, 0.960, 0.026), None, m_lime_dk))
    objs.append(add_box("CorniceStep2", Vector((0, 0, 0.398)), (0.980, 0.980, 0.036), None, m_lime, bevel=0.003))

    # 5. Walkable top rooftop deck (crisp >=6mm layer separation -> ZERO Z-fighting!)
    top_h = 0.022
    top_z = 0.438 - top_h * 0.5  # concrete quadrants & yellow border top = 0.438
    # Tar seam backing plate 6mm below concrete quadrants (top = 0.432, zero z-fighting!)
    objs.append(add_box("RoofSeamBase", Vector((0, 0, 0.424)), (0.760, 0.760, 0.016), None, m_seam, subdiv_xy=True))
    # 4 flush concrete quadrants (each 0.370 x 0.370, leaving a crisp 0.020 expansion seam cross at x=0, y=0)
    for sx in (-1, 1):
        for sy in (-1, 1):
            objs.append(add_box(f"RoofQuad_{sx}_{sy}", Vector((sx * 0.195, sy * 0.195, top_z)), (0.370, 0.370, top_h), None, m_conc))
    # Central steel rooftop drain plate cleanly raised 6mm above concrete (top = 0.444 -> zero overlap flicker!)
    objs.append(add_box("RoofCenterDrain", Vector((0, 0, 0.434)), (0.100, 0.100, 0.020), None, m_steel))

    # Crisp yellow rooftop safety border ring (from 0.380 to 0.442, EXACT z=0.440 flush!)
    yw = 0.062
    objs.append(add_box("YellowFront", Vector((0, -0.380 - yw * 0.5, top_z)), (0.884, yw, top_h), None, m_yellow))
    objs.append(add_box("YellowBack", Vector((0, 0.380 + yw * 0.5, top_z)), (0.884, yw, top_h), None, m_yellow))
    objs.append(add_box("YellowLeft", Vector((-0.380 - yw * 0.5, 0, top_z)), (yw, 0.760, top_h), None, m_yellow))
    objs.append(add_box("YellowRight", Vector((0.380 + yw * 0.5, 0, top_z)), (yw, 0.760, top_h), None, m_yellow))

    # Outer limestone coping trim at |x|,|y| = 0.442..0.490 (rises subtly to 0.446 strictly outside r > 0.44!)
    cw = 0.048
    cop_h = 0.030
    cop_z = 0.416 + cop_h * 0.5
    objs.append(add_box("CopingFront", Vector((0, -0.490 + cw * 0.5, cop_z)), (0.980, cw, cop_h), None, m_lime))
    objs.append(add_box("CopingBack", Vector((0, 0.490 - cw * 0.5, cop_z)), (0.980, cw, cop_h), None, m_lime))
    objs.append(add_box("CopingLeft", Vector((-0.490 + cw * 0.5, 0, cop_z)), (cw, 0.980 - cw * 2, cop_h), None, m_lime))
    objs.append(add_box("CopingRight", Vector((0.490 - cw * 0.5, 0, cop_z)), (cw, 0.980 - cw * 2, cop_h), None, m_lime))

    # 6. Steel roof-access ladder rungs mounted on front (-Y) facade
    ly = -0.478
    for sx in (-0.075, 0.075):
        objs.append(add_box(f"LadderRail_{sx:+.2f}", Vector((sx, ly, 0.220)), (0.018, 0.018, 0.428), None, m_steel))
    for rz in (0.08, 0.155, 0.23, 0.305, 0.38):
        objs.append(add_box(f"LadderRung_{int(rz*100)}", Vector((0, ly, rz)), (0.145, 0.014, 0.014), None, m_steel))

    validate_and_export_terrain("terrain_manhattan_elev", objs, MODELS_DIR, MOBILE_DIR, kind='elev', mobile_target_tris=210)


def build_manhattan_block_a():
    """terrain_manhattan_block_a: Classic NYC Yellow Checker Cab (z=0..0.62, angled cleanly inside tile)."""
    clear_scene()
    m_yellow = make_pbr_mat("TaxiYellow", "#f8be14", metallic=0.22, roughness=0.28, coat=0.30, mobile_mat_type=1)
    m_yellow_dk = make_pbr_mat("TaxiYellowShade", "#d49808", metallic=0.22, roughness=0.32, coat=0.24, mobile_mat_type=1)
    m_chrome = make_pbr_mat("TaxiChrome", "#d8dfe8", metallic=0.88, roughness=0.24, mobile_mat_type=1)
    m_glass = make_pbr_mat("TaxiGlass", "#1b293a", metallic=0.45, roughness=0.24, coat=0.30, mobile_mat_type=1)
    m_tire = make_pbr_mat("TaxiTire", "#1a1d22", roughness=0.86, mobile_mat_type=0)
    m_blk = make_pbr_mat("TaxiCheckerBlk", "#14171c", roughness=0.68, mobile_mat_type=0)
    m_wht = make_pbr_mat("TaxiCheckerWht", "#f4f6f9", roughness=0.62, mobile_mat_type=0)
    m_sign = make_pbr_mat("TaxiSignGlow", "#ffe666", emission_hex="#ffd226", emission_strength=2.4, roughness=0.24, mobile_mat_type=3)
    m_head = make_pbr_mat("TaxiHeadlight", "#fff7d6", emission_hex="#fff0b3", emission_strength=2.6, roughness=0.24, mobile_mat_type=3)
    m_amber = make_pbr_mat("TaxiBlinker", "#ff9e1b", emission_hex="#ff8800", emission_strength=1.8, roughness=0.26, mobile_mat_type=3)
    m_tail = make_pbr_mat("TaxiTaillight", "#ef233c", emission_hex="#e61c34", emission_strength=2.1, roughness=0.24, mobile_mat_type=3)

    objs = []
    # 1. Four black tires grounded cleanly at z=0.000 (radius=0.100) + silver hubcaps!
    wheel_r = 0.100
    for sx in (-0.172, 0.172):
        for sy in (-0.235, 0.235):
            objs.append(add_cyl(
                f"Tire_{sx:+.2f}_{sy:+.2f}",
                Vector((sx, sy, wheel_r)),
                wheel_r,
                wheel_r,
                0.068,
                rot_deg(0, 90, 0),
                m_tire,
                segs=10,
            ))
            hub_x = sx + (0.036 if sx > 0 else -0.036)
            objs.append(add_cyl(
                f"Hub_{sx:+.2f}_{sy:+.2f}",
                Vector((hub_x, sy, wheel_r)),
                wheel_r * 0.56,
                wheel_r * 0.44,
                0.014,
                rot_deg(0, 90, 0),
                m_chrome,
                segs=8,
            ))

    # 2. Dark steel chassis undercarriage connecting axles cleanly (z=0.085..0.155)
    objs.append(add_box("Chassis", Vector((0, 0, 0.120)), (0.31, 0.68, 0.068), None, m_blk))

    # 3. Sculpted classic Checker Cab body silhouette (hood + central door body + trunk!)
    body_yz = [
        (-0.390, 0.145),
        (0.390, 0.145),
        (0.388, 0.315),
        (0.210, 0.335),
        (-0.140, 0.340),
        (-0.375, 0.308),
        (-0.395, 0.250),
    ]
    objs.append(add_extruded_yz("CabLowerBody", body_yz, -0.194, 0.194, m_yellow, bevel=0.010))

    # Subtle flared wheel-arch fender eyebrows
    for sx in (-0.198, 0.198):
        for sy in (-0.235, 0.235):
            objs.append(add_box(f"Fender_{sx:+.2f}_{sy:+.2f}", Vector((sx, sy, 0.215)), (0.022, 0.215, 0.044), None, m_yellow_dk))

    # 4. Swept Taxi Cabin & Roof (z=0.330..0.522)
    cabin_yz = [
        (-0.150, 0.330),
        (0.220, 0.330),
        (0.145, 0.522),
        (-0.075, 0.522),
    ]
    objs.append(add_extruded_yz("CabRoof", cabin_yz, -0.168, 0.168, m_yellow, bevel=0.010))

    # Dark-tinted windshield, rear window, side windows & chrome side mirrors!
    objs.append(add_box("Windshield", Vector((0, -0.118, 0.428)), (0.295, 0.016, 0.168), rot_deg(-21, 0, 0), m_glass))
    objs.append(add_box("RearWindow", Vector((0, 0.186, 0.428)), (0.295, 0.016, 0.168), rot_deg(22, 0, 0), m_glass))
    for sx in (-0.166, 0.166):
        objs.append(add_box(f"SideWinF_{sx:+.2f}", Vector((sx, -0.048, 0.426)), (0.016, 0.118, 0.132), None, m_glass))
        objs.append(add_box(f"SideWinR_{sx:+.2f}", Vector((sx, 0.095, 0.426)), (0.016, 0.118, 0.132), None, m_glass))
        # Chrome side-view mirror!
        objs.append(add_box(f"Mirror_{sx:+.2f}", Vector((sx + (0.042 if sx > 0 else -0.042), -0.120, 0.365)), (0.036, 0.024, 0.028), None, m_chrome))

    # 5. Crisp Iconic Black-and-White Checkered Side Trim Strip (continuous white backing + proud alternating black tiles -> crisp & lean!)
    for sx in (-0.197, 0.197):
        sign = 1.0 if sx > 0 else -1.0
        objs.append(add_box(f"ChkWhiteBar_{sx:+.2f}", Vector((sx, 0.000, 0.272)), (0.010, 0.440, 0.056), None, m_wht))
        for i in range(4):
            cy_hi = -0.185 + i * 0.110
            cy_lo = -0.130 + i * 0.110
            objs.append(add_box(f"ChkBlkHi_{sx:+.2f}_{i}", Vector((sx + sign * 0.004, cy_hi, 0.286)), (0.008, 0.055, 0.028), None, m_blk))
            objs.append(add_box(f"ChkBlkLo_{sx:+.2f}_{i}", Vector((sx + sign * 0.004, cy_lo, 0.258)), (0.008, 0.055, 0.028), None, m_blk))

    # 6. Chrome Front Grille, Bumpers, Glowing Headlights, Amber Blinkers & Crimson Taillights!
    objs.append(add_box("FrontBumper", Vector((0, -0.402, 0.165)), (0.405, 0.036, 0.044), None, m_chrome))
    objs.append(add_box("RearBumper", Vector((0, 0.400, 0.168)), (0.405, 0.036, 0.044), None, m_chrome))
    objs.append(add_box("FrontGrille", Vector((0, -0.392, 0.242)), (0.210, 0.022, 0.088), None, m_chrome))
    objs.append(add_box("GrilleRecess", Vector((0, -0.400, 0.242)), (0.180, 0.010, 0.064), None, m_blk))
    for gx in (-0.055, 0.0, 0.055):
        objs.append(add_box(f"GrilleBar_{gx:+.2f}", Vector((gx, -0.404, 0.242)), (0.014, 0.010, 0.068), None, m_chrome))
    # Front license plate
    objs.append(add_box("LicensePlate", Vector((0, -0.420, 0.165)), (0.082, 0.008, 0.034), None, m_wht))

    for sx in (-0.140, 0.140):
        objs.append(add_cyl(f"HeadBezel_{sx:+.2f}", Vector((sx, -0.388, 0.254)), 0.036, 0.036, 0.024, rot_deg(90, 0, 0), m_chrome, segs=8))
        objs.append(add_cyl(f"HeadGlow_{sx:+.2f}", Vector((sx, -0.398, 0.254)), 0.028, 0.028, 0.014, rot_deg(90, 0, 0), m_head, segs=8))
        objs.append(add_box(f"Blinker_{sx:+.2f}", Vector((sx, -0.395, 0.205)), (0.046, 0.014, 0.018), None, m_amber))
        objs.append(add_box(f"TailGlow_{sx:+.2f}", Vector((sx, 0.392, 0.255)), (0.072, 0.018, 0.046), None, m_tail))

    # 7. Glowing Yellow Rooftop TAXI Light Box (z=0.520..0.618)
    objs.append(add_box("TaxiSignBase", Vector((0, 0.025, 0.532)), (0.185, 0.078, 0.024), None, m_blk))
    objs.append(add_box("TaxiSignGlow", Vector((0, 0.025, 0.580)), (0.168, 0.066, 0.074), None, m_sign, bevel=0.004))
    objs.append(add_box("TaxiSignTextF", Vector((0, -0.009, 0.580)), (0.118, 0.006, 0.024), None, m_blk))
    objs.append(add_box("TaxiSignTextB", Vector((0, 0.059, 0.580)), (0.118, 0.006, 0.024), None, m_blk))

    bake_world_transform(objs, rot_deg(0, 0, 25))
    validate_and_export_terrain("terrain_manhattan_block_a", objs, MODELS_DIR, MOBILE_DIR, kind='block', mobile_target_tris=270)


def build_manhattan_block_b():
    """terrain_manhattan_block_b: Midtown Newsstand Kiosk & Street Lamp (z=0..1.25, striped awning, comic stacks, brass rail, NYC streetlamp)."""
    clear_scene()
    m_kiosk = make_pbr_mat("NewsstandGreen", "#245d48", metallic=0.46, roughness=0.40, mobile_mat_type=1)
    m_kiosk_dk = make_pbr_mat("NewsstandGreenDk", "#163d2f", metallic=0.50, roughness=0.44, mobile_mat_type=1)
    m_curb = make_pbr_mat("MidtownCurb", "#6a707a", roughness=0.84, mobile_mat_type=0)
    m_interior = make_pbr_mat("KioskInterior", "#181d22", roughness=0.88, mobile_mat_type=0)
    m_red = make_pbr_mat("AwningRed", "#cf2434", roughness=0.76, mobile_mat_type=0)
    m_cream = make_pbr_mat("AwningCream", "#f5efe2", roughness=0.78, mobile_mat_type=0)
    m_brass = make_pbr_mat("CounterBrass", "#e0ac38", metallic=0.86, roughness=0.26, mobile_mat_type=1)
    m_paper = make_pbr_mat("NewsPaper", "#eae2ce", roughness=0.84, mobile_mat_type=0)
    m_comic_r = make_pbr_mat("ComicRed", "#dc2626", roughness=0.74, mobile_mat_type=0)
    m_comic_b = make_pbr_mat("ComicBlue", "#2563eb", roughness=0.74, mobile_mat_type=0)
    m_comic_y = make_pbr_mat("ComicYellow", "#eab308", roughness=0.74, mobile_mat_type=0)
    m_lamp_iron = make_pbr_mat("StreetLampIron", "#202730", metallic=0.72, roughness=0.34, mobile_mat_type=1)
    m_sign_grn = make_pbr_mat("NYCStreetSign", "#187a42", roughness=0.68, mobile_mat_type=0)
    m_lantern = make_pbr_mat("StreetLanternGlow", "#ffe494", emission_hex="#ffc244", emission_strength=2.6, roughness=0.22, mobile_mat_type=3)

    objs = []
    # 1. Classic Dark-Green Cast-Iron Manhattan Newsstand Kiosk (shifted left-center x=-0.12, y=+0.05)
    kx, ky = -0.12, 0.05
    kw, kd = 0.56, 0.42

    # Grounded concrete sidewalk plinth (z=0.000..0.055)
    objs.append(add_box("KioskBase", Vector((kx, ky, 0.0275)), (kw + 0.05, kd + 0.05, 0.055), None, m_curb))

    # Lower paneled cast-iron booth walls (z=0.055..0.440)
    objs.append(add_box("KioskLowBody", Vector((kx, ky, 0.2475)), (kw, kd, 0.385), None, m_kiosk))
    for px in (-0.15, 0.15):
        objs.append(add_box(f"FrontPanel_{px:+.2f}", Vector((kx + px, ky - kd * 0.5 - 0.008, 0.245)), (0.21, 0.016, 0.28), None, m_kiosk_dk))
    for sx in (-1, 1):
        objs.append(add_box(f"SidePanel_{sx}", Vector((kx + sx * (kw * 0.5 + 0.008), ky, 0.245)), (0.016, 0.30, 0.28), None, m_kiosk_dk))

    # Back wall + dark recessed shop interior + 4 corner columns (z=0.440..0.840)
    objs.append(add_box("KioskBackWall", Vector((kx, ky + kd * 0.5 - 0.04, 0.640)), (kw, 0.08, 0.400), None, m_kiosk))
    objs.append(add_box("KioskInteriorBox", Vector((kx, ky + 0.05, 0.620)), (kw - 0.12, kd - 0.16, 0.360), None, m_interior))
    for sx in (-1, 1):
        for sy in (-1, 1):
            objs.append(add_box(
                f"KioskCol_{sx}_{sy}",
                Vector((kx + sx * (kw * 0.5 - 0.028), ky + sy * (kd * 0.5 - 0.028), 0.640)),
                (0.056, 0.056, 0.400),
                None,
                m_kiosk_dk,
            ))

    # Extended Front Display Counter & gleaming Brass Counter Rail (projects cleanly ahead of awning shadow!)
    counter_y = ky - kd * 0.5 - 0.105
    objs.append(add_box("DisplayCounter", Vector((kx, counter_y + 0.055, 0.445)), (kw + 0.04, 0.19, 0.032), None, m_kiosk_dk))
    objs.append(add_cyl("BrassRail", Vector((kx, counter_y - 0.032, 0.495)), 0.012, 0.012, kw + 0.03, rot_deg(0, 90, 0), m_brass, segs=8))
    for bx in (-0.24, 0.0, 0.24):
        objs.append(add_cyl(f"BrassPost_{bx:+.2f}", Vector((kx + bx, counter_y - 0.032, 0.470)), 0.009, 0.009, 0.050, None, m_brass, segs=6))

    # Clearly readable newspaper bundles & comic stacks sitting proudly on the extended counter!
    stacks = [
        (kx - 0.19, counter_y + 0.030, 0.486, (0.115, 0.090, 0.052), m_paper),
        (kx - 0.06, counter_y + 0.030, 0.494, (0.105, 0.090, 0.066), m_comic_r),
        (kx + 0.07, counter_y + 0.030, 0.490, (0.105, 0.090, 0.058), m_comic_b),
        (kx + 0.19, counter_y + 0.030, 0.496, (0.105, 0.090, 0.070), m_comic_y),
    ]
    for idx, (sx, sy, sz, ssz, smat) in enumerate(stacks):
        objs.append(add_box(f"NewsStack_{idx}", Vector((sx, sy, sz)), ssz, rot_deg(0, 0, (idx - 1.5) * 4), smat))

    # Crisp Red-and-White Striped Sloped Awning Canopy cleanly above counter (z=0.77..0.88)!
    n_stripes = 7
    awn_w = (kw + 0.04) / n_stripes
    awn_rot = rot_deg(-24, 0, 0)
    for i in range(n_stripes):
        ax = kx - (kw + 0.04) * 0.5 + (i + 0.5) * awn_w
        mat_s = m_red if i % 2 == 0 else m_cream
        objs.append(add_box(f"AwningTop_{i}", Vector((ax, ky - kd * 0.5 - 0.080, 0.825)), (awn_w * 0.99, 0.20, 0.022), awn_rot, mat_s))
        objs.append(add_box(f"AwningDrop_{i}", Vector((ax, ky - kd * 0.5 - 0.172, 0.762)), (awn_w * 0.99, 0.016, 0.052), None, mat_s))

    # Stepped cast-iron green kiosk cornice roof with brass trim bezel & "NEWS" header plaque (z=0.840..0.975)
    objs.append(add_box("KioskCornice1", Vector((kx, ky, 0.862)), (kw + 0.06, kd + 0.06, 0.046), None, m_kiosk_dk))
    objs.append(add_box("KioskCornice2", Vector((kx, ky, 0.912)), (kw - 0.03, kd - 0.03, 0.056), None, m_kiosk, bevel=0.004))
    objs.append(add_box("KioskRoofTrim", Vector((kx, ky, 0.942)), (kw - 0.12, kd - 0.12, 0.012), None, m_brass))
    objs.append(add_box("KioskSignBoard", Vector((kx, ky - kd * 0.5 + 0.02, 0.962)), (0.38, 0.026, 0.062), None, m_kiosk_dk))
    objs.append(add_box("KioskSignStripe", Vector((kx, ky - kd * 0.5 + 0.005, 0.962)), (0.32, 0.008, 0.030), None, m_brass))

    # 2. Adjacent Classic NYC Cast-Iron Streetlamp with green Midtown street-sign blade & glowing lantern (z=0.000..1.250!)
    lx, ly = 0.32, -0.14
    objs.append(add_cyl("LampFoot", Vector((lx, ly, 0.045)), 0.094, 0.076, 0.090, None, m_lamp_iron, segs=8))
    objs.append(add_cyl("LampPedestal", Vector((lx, ly, 0.165)), 0.070, 0.042, 0.150, None, m_lamp_iron, segs=8))
    objs.append(add_cyl("LampPole", Vector((lx, ly, 0.655)), 0.034, 0.022, 0.830, None, m_lamp_iron, segs=9))
    for rz in (0.25, 0.62, 0.96):
        objs.append(add_cyl(f"LampCollar_{int(rz*100)}", Vector((lx, ly, rz)), 0.044, 0.040, 0.024, None, m_lamp_iron, segs=8))
    # Classic NYC green street-sign blade mounted on pole!
    objs.append(add_box("StreetSignBlade", Vector((lx - 0.04, ly - 0.02, 0.84)), (0.16, 0.016, 0.046), rot_deg(0, 0, 15), m_sign_grn))
    objs.append(add_box("StreetSignText", Vector((lx - 0.04, ly - 0.030, 0.84)), (0.12, 0.006, 0.016), rot_deg(0, 0, 15), m_cream))
    # Ornate lantern cradle + warm glowing globe + peaked finial reaching z=1.250!
    objs.append(add_cyl("LanternCup", Vector((lx, ly, 1.075)), 0.028, 0.062, 0.048, None, m_lamp_iron, segs=8))
    objs.append(add_sphere_ornament("LanternGlobe", Vector((lx, ly, 1.150)), (0.076, 0.076, 0.078), None, m_lantern, u_segs=10, v_segs=7))
    objs.append(add_cyl("LanternCap", Vector((lx, ly, 1.218)), 0.090, 0.022, 0.036, None, m_lamp_iron, segs=8))
    objs.append(add_cyl("LanternFinial", Vector((lx, ly, 1.242)), 0.016, 0.004, 0.018, None, m_lamp_iron, segs=6))

    validate_and_export_terrain("terrain_manhattan_block_b", objs, MODELS_DIR, MOBILE_DIR, kind='block', mobile_target_tris=270)


def build_manhattan_hind():
    """terrain_manhattan_hind: Fire Hydrant, USPS Mailbox, Concrete Jersey Barrier & Cone (z=0..0.30 perimeter cluster)."""
    clear_scene()
    m_red = make_pbr_mat("HydrantRed", "#dc1f2b", metallic=0.28, roughness=0.34, coat=0.22, mobile_mat_type=1)
    m_silver = make_pbr_mat("HydrantSilver", "#d4dde6", metallic=0.86, roughness=0.26, mobile_mat_type=1)
    m_navy = make_pbr_mat("USPSNavy", "#234e98", metallic=0.28, roughness=0.36, coat=0.18, mobile_mat_type=1)
    m_white = make_pbr_mat("NYCWhite", "#f0f3f7", roughness=0.60, mobile_mat_type=0)
    m_conc = make_pbr_mat("BarrierConc", "#828892", roughness=0.86, mobile_mat_type=0)
    m_conc_dk = make_pbr_mat("BarrierConcDk", "#5b616b", roughness=0.88, mobile_mat_type=0)
    m_hazard = make_pbr_mat("BarrierYellow", "#f0b80c", roughness=0.72, mobile_mat_type=0)
    m_orange = make_pbr_mat("NYCConeOrange", "#f45d1a", roughness=0.62, mobile_mat_type=0)
    m_rubber = make_pbr_mat("NYCConeRubber", "#1c2026", roughness=0.84, mobile_mat_type=0)

    objs = []

    # 1. Front-Left (-0.28, -0.25): Iconic Bright-Red NYC Fire Hydrant with silver caps (z=0.000..0.280)
    hx, hy = -0.28, -0.25
    objs.append(add_cyl("HydBase", Vector((hx, hy, 0.018)), 0.072, 0.062, 0.036, None, m_red, segs=8))
    objs.append(add_cyl("HydBarrel", Vector((hx, hy, 0.115)), 0.052, 0.048, 0.165, None, m_red, segs=9))
    objs.append(add_cyl("HydCollar", Vector((hx, hy, 0.205)), 0.062, 0.058, 0.024, None, m_red, segs=9))
    objs.append(add_sphere_ornament("HydDome", Vector((hx, hy, 0.228)), (0.050, 0.050, 0.038), None, m_red, u_segs=9, v_segs=6))
    objs.append(add_cyl("HydTopNut", Vector((hx, hy, 0.268)), 0.018, 0.016, 0.024, None, m_silver, segs=6, smooth=False))
    for sx in (-1, 1):
        objs.append(add_cyl(f"HydNoz_{sx}", Vector((hx + sx * 0.058, hy, 0.155)), 0.022, 0.022, 0.036, rot_deg(0, 90, 0), m_red, segs=8))
        objs.append(add_cyl(f"HydCap_{sx}", Vector((hx + sx * 0.078, hy, 0.155)), 0.024, 0.020, 0.014, rot_deg(0, 90, 0), m_silver, segs=6, smooth=False))
    objs.append(add_cyl("HydFrontCap", Vector((hx, hy - 0.058, 0.148)), 0.028, 0.024, 0.022, rot_deg(90, 0, 0), m_silver, segs=6, smooth=False))

    # 2. Back-Left (-0.25, +0.25): Classic Navy-Blue Curved-Top USPS Mailbox angled neatly toward camera (z=0.000..0.300)
    mb = []
    for sx in (-0.068, 0.068):
        for sy in (-0.062, 0.062):
            mb.append(add_box(f"MBLeg_{sx:+.2f}_{sy:+.2f}", Vector((sx, sy, 0.030)), (0.024, 0.024, 0.060), None, m_navy))
    mb.append(add_box("MBBody", Vector((0, 0, 0.138)), (0.168, 0.158, 0.165), None, m_navy))
    mb.append(add_cyl("MBTopArch", Vector((0, 0, 0.220)), 0.084, 0.084, 0.158, rot_deg(90, 0, 0), m_navy, segs=10))
    mb.append(add_box("MBStripe", Vector((0, -0.082, 0.142)), (0.156, 0.008, 0.028), None, m_white))
    mb.append(add_box("MBChute", Vector((0, -0.090, 0.212)), (0.118, 0.038, 0.044), rot_deg(-22, 0, 0), m_silver))
    bake_world_transform(mb, rot_deg(0, 0, 14), (-0.25, 0.25, 0.0))
    objs.extend(mb)

    # 3. Back-Right (+0.20, +0.24): Chipped Grey Concrete Jersey Barrier Chunk (z=0.000..0.220)
    jb_pts_yz = [
        (-0.085, 0.000),
        (0.085, 0.000),
        (0.082, 0.045),
        (0.048, 0.100),
        (0.032, 0.215),
        (-0.032, 0.215),
        (-0.048, 0.100),
        (-0.082, 0.045),
    ]
    jb_parts = [
        add_extruded_yz("JerseyBarrier", jb_pts_yz, -0.175, 0.175, m_conc, bevel=0.004),
        add_box("JBReflectorA", Vector((-0.065, -0.042, 0.172)), (0.095, 0.012, 0.034), rot_deg(-10, 0, 0), m_hazard),
        add_box("JBReflectorB", Vector((0.065, -0.042, 0.172)), (0.095, 0.012, 0.034), rot_deg(-10, 0, 0), m_hazard),
        add_jagged_rock("JBChunk", Vector((0.205, -0.03, 0.025)), (0.055, 0.045, 0.042), m_conc_dk, seed=7),
    ]
    bake_world_transform(jb_parts, rot_deg(0, 0, -24), (0.20, 0.24, 0.0))
    clamp_min_z_zero(jb_parts)
    objs.extend(jb_parts)

    # 4. Front-Right (+0.30, -0.24): Bright orange NYC Traffic Cone (z=0.000..0.255)
    objs.extend(add_traffic_cone("NYCCone", (0.30, -0.24), 0.255, m_orange, m_white, m_rubber, yaw_deg=-15))

    validate_and_export_terrain("terrain_manhattan_hind", objs, MODELS_DIR, MOBILE_DIR, kind='hind', mobile_target_tris=190)


# ===========================================================================
# MAP 3: STARK TOWER PLAZA (Avengers High-Tech Corporate Plaza)
# ===========================================================================

def build_stark_elev():
    """terrain_stark_elev: Arc-Reactor Titanium Terrace (exact z=0.440 flat top, cyan Arc channels, blue glass panels, Stark ribs)."""
    clear_scene()
    m_white = make_pbr_mat("StarkPearlWhite", "#e4edf7", metallic=0.18, roughness=0.34, coat=0.22, mobile_mat_type=1)
    m_ti = make_pbr_mat("StarkTitanium", "#5d6e82", metallic=0.82, roughness=0.28, mobile_mat_type=1)
    m_ti_dk = make_pbr_mat("StarkTitaniumDk", "#2e3947", metallic=0.78, roughness=0.34, mobile_mat_type=1)
    m_glass = make_pbr_mat("StarkBlueGlass", "#1c7aa6", metallic=0.24, roughness=0.22, alpha=0.58, mobile_mat_type=4)
    m_cyan = make_pbr_mat("StarkArcCyan", "#3beeff", emission_hex="#18dcff", emission_strength=2.6, roughness=0.20, mobile_mat_type=3)

    objs = []
    # 1. Grounded brushed-titanium architectural plinth (z=0.000..0.060)
    objs.append(add_box("StarkBase", Vector((0, 0, 0.030)), (0.980, 0.980, 0.060), None, m_ti_dk))

    # 2. Inner dark-titanium structural core
    objs.append(add_box("StarkCore", Vector((0, 0, 0.225)), (0.850, 0.850, 0.330), None, m_ti_dk))

    # 3. Recessed glowing cyan Arc-energy horizontal channels along all 4 sides
    objs.append(add_box("ArcChannelLow", Vector((0, 0, 0.078)), (0.944, 0.944, 0.024), None, m_cyan))
    objs.append(add_box("ArcChannelHigh", Vector((0, 0, 0.368)), (0.952, 0.952, 0.026), None, m_cyan))

    # 4. Beveled translucent glass-blue side panels + angular Stark-tech support ribs on all 4 facades
    for face_ang in (0, 90, 180, 270):
        rm = rot_deg(0, 0, face_ang)
        objs.append(add_box(f"GlassPanel_{face_ang}", rm @ Vector((0, -0.456, 0.224)), (0.640, 0.024, 0.245), rm, m_glass, bevel=0.004))
        for rx in (-0.26, 0.26):
            rib_yz = [
                (-0.460, 0.055),
                (-0.490, 0.055),
                (-0.490, 0.140),
                (-0.478, 0.388),
                (-0.440, 0.388),
            ]
            objs.append(add_extruded_yz(f"StarkRib_{face_ang}_{rx:+.2f}", rib_yz, rx - 0.032, rx + 0.032, m_white, rot_mat3=rm, bevel=0.002))

    # Heavy chamfered titanium corner pillars
    for sx in (-1, 1):
        for sy in (-1, 1):
            objs.append(add_box(f"CornerPillar_{sx}_{sy}", Vector((sx * 0.454, sy * 0.454, 0.224)), (0.068, 0.068, 0.335), None, m_ti))

    # 5. Walkable top terrace deck (crisp >=5mm layer separation -> ZERO Z-fighting!)
    deck_h = 0.052
    deck_z = 0.438 - deck_h * 0.5  # pearl panels & titanium perimeter top = 0.438
    # Recessed dark-titanium seam backing 6mm under center deck (top = 0.432)
    objs.append(add_box("TopSeamBacking", Vector((0, 0, 0.409)), (0.660, 0.660, 0.046), None, m_ti_dk))
    # 4 modular pearl-white center deck panels at z=0.438 with crisp Stark cross-seam!
    for sx in (-1, 1):
        for sy in (-1, 1):
            objs.append(add_box(f"TopPearlQuad_{sx}_{sy}", Vector((sx * 0.170, sy * 0.170, deck_z)), (0.320, 0.320, deck_h), None, m_white))
    # Brushed-titanium octagonal Stark medallion cleanly 5mm proud (top = 0.443) + Arc dot 5mm proud (top = 0.448)!
    objs.append(add_cyl("TopCenterMedallion", Vector((0, 0, 0.429)), 0.115, 0.115, 0.028, rot_deg(0, 0, 22.5), m_ti, segs=8, smooth=False))
    objs.append(add_cyl("TopCenterArcDot", Vector((0, 0, 0.442)), 0.048, 0.048, 0.012, None, m_cyan, segs=8, smooth=False))

    # Glowing cyan Arc-energy inlay frame cleanly recessed 6mm in the perimeter channel (top = 0.432)
    cw = 0.028
    cz = 0.409
    ch = 0.046
    objs.append(add_box("TopCyanF", Vector((0, -0.330 - cw * 0.5, cz)), (0.716, cw, ch), None, m_cyan))
    objs.append(add_box("TopCyanB", Vector((0, 0.330 + cw * 0.5, cz)), (0.716, cw, ch), None, m_cyan))
    objs.append(add_box("TopCyanL", Vector((-0.330 - cw * 0.5, 0, cz)), (cw, 0.660, ch), None, m_cyan))
    objs.append(add_box("TopCyanR", Vector((0.330 + cw * 0.5, 0, cz)), (cw, 0.660, ch), None, m_cyan))

    # Outer brushed-titanium terrace perimeter deck (0.716..0.980, EXACT z=0.440!)
    tw = 0.132
    objs.append(add_box("TopTiF", Vector((0, -0.490 + tw * 0.5, deck_z)), (0.980, tw, deck_h), None, m_ti))
    objs.append(add_box("TopTiB", Vector((0, 0.490 - tw * 0.5, deck_z)), (0.980, tw, deck_h), None, m_ti))
    objs.append(add_box("TopTiL", Vector((-0.490 + tw * 0.5, 0, deck_z)), (tw, 0.716, deck_h), None, m_ti))
    objs.append(add_box("TopTiR", Vector((0.490 - tw * 0.5, 0, deck_z)), (tw, 0.716, deck_h), None, m_ti))

    # Sleek corner accent cleats at |x|,|y| > 0.450 rising subtly to z=0.450
    for sx in (-1, 1):
        for sy in (-1, 1):
            objs.append(add_box(f"CornerCleat_{sx}_{sy}", Vector((sx * 0.466, sy * 0.466, 0.445)), (0.042, 0.042, 0.010), None, m_white))

    validate_and_export_terrain("terrain_stark_elev", objs, MODELS_DIR, MOBILE_DIR, kind='elev', mobile_target_tris=220)


def build_stark_block_a():
    """terrain_stark_block_a: Stark Hover-Transport Tactical SUV (z=0..0.64, pearl-white & titanium, cyan canopy, repulsor nacelles, red-gold stripes)."""
    clear_scene()
    m_white = make_pbr_mat("SUVWhite", "#e4edf6", metallic=0.22, roughness=0.30, coat=0.28, mobile_mat_type=1)
    m_ti = make_pbr_mat("SUVTitanium", "#596a80", metallic=0.82, roughness=0.28, mobile_mat_type=1)
    m_ti_dk = make_pbr_mat("SUVDarkMetal", "#252f3d", metallic=0.72, roughness=0.36, mobile_mat_type=1)
    m_tire = make_pbr_mat("SUVTire", "#1a1f26", roughness=0.84, mobile_mat_type=0)
    m_red = make_pbr_mat("AvengersRed", "#d4202e", metallic=0.64, roughness=0.28, mobile_mat_type=1)
    m_gold = make_pbr_mat("AvengersGold", "#ebb93c", metallic=0.86, roughness=0.26, mobile_mat_type=1)
    m_canopy = make_pbr_mat("SUVCanopyGlass", "#1985b0", metallic=0.25, roughness=0.20, alpha=0.60, mobile_mat_type=4)
    m_cyan = make_pbr_mat("SUVRepulsorCyan", "#3bf0ff", emission_hex="#18dcff", emission_strength=2.6, roughness=0.20, mobile_mat_type=3)
    m_tail = make_pbr_mat("SUVTailGlow", "#ff263d", emission_hex="#e61c34", emission_strength=2.1, roughness=0.22, mobile_mat_type=3)

    objs = []
    # 1. Sculpted Armored Wheel/Hover Pods grounded at EXACT z=0.000 (radius=0.105) with glowing cyan repulsor hubs!
    wr = 0.105
    for sx in (-0.175, 0.175):
        for sy in (-0.235, 0.235):
            objs.append(add_cyl(f"PodWheel_{sx:+.2f}_{sy:+.2f}", Vector((sx, sy, wr)), wr, wr, 0.082, rot_deg(0, 90, 0), m_tire, segs=10))
            pod_x = sx + (0.042 if sx > 0 else -0.042)
            objs.append(add_cyl(f"PodRim_{sx:+.2f}_{sy:+.2f}", Vector((pod_x, sy, wr)), wr * 0.66, wr * 0.58, 0.014, rot_deg(0, 90, 0), m_ti, segs=8))
            objs.append(add_cyl(f"PodGlow_{sx:+.2f}_{sy:+.2f}", Vector((pod_x + (0.008 if sx > 0 else -0.008), sy, wr)), wr * 0.40, wr * 0.36, 0.010, rot_deg(0, 90, 0), m_cyan, segs=8))
            objs.append(add_box(f"PodArch_{sx:+.2f}_{sy:+.2f}", Vector((sx * 1.05, sy, 0.228)), (0.095, 0.230, 0.052), None, m_ti_dk))

    # 2. Dark-titanium armored chassis & belly skid plate (z=0.095..0.185)
    objs.append(add_box("ArmoredBelly", Vector((0, 0, 0.140)), (0.31, 0.72, 0.085), None, m_ti_dk))

    # 3. Futuristic Matte Pearl-White Armored Hull (swept stealth-SUV silhouette!)
    hull_yz = [
        (-0.395, 0.175),
        (0.395, 0.180),
        (0.380, 0.415),
        (0.240, 0.435),
        (-0.180, 0.420),
        (-0.375, 0.330),
        (-0.405, 0.245),
    ]
    objs.append(add_extruded_yz("SUVMainHull", hull_yz, -0.190, 0.190, m_white, bevel=0.012))

    # Armored dark-titanium front skid cowling & rear armored bumper
    objs.append(add_box("FrontSkid", Vector((0, -0.388, 0.195)), (0.33, 0.055, 0.072), rot_deg(-18, 0, 0), m_ti))
    objs.append(add_box("RearBumper", Vector((0, 0.388, 0.210)), (0.35, 0.050, 0.078), None, m_ti))

    # 4. Glowing Cyan Side Repulsor Nacelles tucked cleanly between wheel pods!
    for sx in (-0.208, 0.208):
        objs.append(add_box(f"NacelleHousing_{sx:+.2f}", Vector((sx, 0.0, 0.195)), (0.056, 0.260, 0.068), None, m_ti))
        glow_x = sx + (0.026 if sx > 0 else -0.026)
        objs.append(add_box(f"NacelleGlow_{sx:+.2f}", Vector((glow_x, 0.0, 0.195)), (0.012, 0.215, 0.034), None, m_cyan))

    # 5. Sleek Flush Red-and-Gold Avengers Racing Stripes sweeping cleanly along sloped hood & side flanks!
    # Hood line runs from (-0.180, 0.420) to (-0.375, 0.330) -> slope = atan2(0.090, 0.195) = 24.8°!
    hood_rot = rot_deg(-24.8, 0, 0)
    objs.append(add_box("HoodStripeRed", Vector((0, -0.285, 0.377)), (0.092, 0.205, 0.010), hood_rot, m_red))
    for gx in (-0.058, 0.058):
        objs.append(add_box(f"HoodStripeGold_{gx:+.2f}", Vector((gx, -0.285, 0.377)), (0.020, 0.205, 0.010), hood_rot, m_gold))
    for sx in (-0.194, 0.194):
        objs.append(add_box(f"SideRed_{sx:+.2f}", Vector((sx, 0.04, 0.345)), (0.012, 0.445, 0.032), None, m_red))
        objs.append(add_box(f"SideGold_{sx:+.2f}", Vector((sx, 0.04, 0.316)), (0.012, 0.425, 0.018), None, m_gold))

    # Glowing futuristic cyan front LED lightbar & crimson tail lightbar!
    objs.append(add_box("FrontLightBar", Vector((0, -0.402, 0.275)), (0.315, 0.018, 0.028), None, m_cyan))
    objs.append(add_box("RearLightBar", Vector((0, 0.388, 0.335)), (0.315, 0.018, 0.032), None, m_tail))

    # 6. Swept Aerodynamic Cyan-Tinted Canopy with dark cockpit core & crisp A-pillar mullions (z=0.40..0.585)
    core_yz = [
        (-0.175, 0.405),
        (0.275, 0.415),
        (0.195, 0.548),
        (-0.040, 0.548),
    ]
    objs.append(add_extruded_yz("CockpitCore", core_yz, -0.135, 0.135, m_ti_dk, bevel=0.005))

    canopy_yz = [
        (-0.215, 0.400),
        (0.295, 0.410),
        (0.205, 0.565),
        (-0.055, 0.565),
    ]
    objs.append(add_extruded_yz("CyanCanopy", canopy_yz, -0.162, 0.162, m_canopy, bevel=0.010, smooth=True))

    # Crisp dark-titanium A-pillar & B-pillar mullions wrapping the canopy!
    for sx in (-0.158, 0.158):
        objs.append(add_box(f"APillar_{sx:+.2f}", Vector((sx, -0.132, 0.484)), (0.018, 0.024, 0.220), rot_deg(-44, 0, 0), m_ti_dk))
        objs.append(add_box(f"BPillar_{sx:+.2f}", Vector((sx, 0.075, 0.486)), (0.018, 0.024, 0.156), None, m_ti_dk))

    # Armored white roof cap & side spine rails gripping the canopy
    objs.append(add_box("RoofSpine", Vector((0, 0.085, 0.575)), (0.210, 0.260, 0.026), None, m_white))
    for sx in (-0.125, 0.125):
        objs.append(add_box(f"RoofRail_{sx:+.2f}", Vector((sx, 0.095, 0.582)), (0.028, 0.280, 0.026), None, m_ti))

    # 7. Rooftop Stark Tactical Sensor / Comms Fin reaching z=0.638
    objs.append(add_box("CommsPod", Vector((0, 0.155, 0.608)), (0.095, 0.115, 0.042), None, m_ti_dk))
    objs.append(add_box("CommsFin", Vector((0, 0.175, 0.625)), (0.022, 0.085, 0.028), None, m_white))
    objs.append(add_box("CommsLED", Vector((0, 0.098, 0.610)), (0.055, 0.012, 0.016), None, m_cyan))

    bake_world_transform(objs, rot_deg(0, 0, 24))
    validate_and_export_terrain("terrain_stark_block_a", objs, MODELS_DIR, MOBILE_DIR, kind='block', mobile_target_tris=270)


def build_stark_block_b():
    """terrain_stark_block_b: Stark Holographic Arc-Reactor Pylon (towering z=1.38 triangular monument + floating glowing Arc-Reactor ring & core!)."""
    clear_scene()
    m_white = make_pbr_mat("PylonWhite", "#e4edf7", metallic=0.22, roughness=0.30, coat=0.26, mobile_mat_type=1)
    m_ti = make_pbr_mat("PylonTitanium", "#6a7b90", metallic=0.84, roughness=0.26, mobile_mat_type=1)
    m_ti_dk = make_pbr_mat("PylonDarkTi", "#283240", metallic=0.78, roughness=0.34, mobile_mat_type=1)
    m_gold = make_pbr_mat("PylonGold", "#ebb93c", metallic=0.88, roughness=0.24, mobile_mat_type=1)
    m_red = make_pbr_mat("PylonRed", "#d4202e", metallic=0.64, roughness=0.28, mobile_mat_type=1)
    m_cyan = make_pbr_mat("ArcTorusCyan", "#38eeff", emission_hex="#18dcff", emission_strength=2.7, roughness=0.18, mobile_mat_type=3)
    m_core = make_pbr_mat("ArcCoreHot", "#d6fcff", emission_hex="#8cf5ff", emission_strength=3.0, roughness=0.15, mobile_mat_type=3)
    m_holo = make_pbr_mat("ArcHoloField", "#24d8ff", metallic=0.15, roughness=0.18, alpha=0.45, mobile_mat_type=4)

    objs = []
    # 1. Stepped futuristic octagonal Stark plaza plinth (z=0.000..0.155)
    objs.append(add_cyl("PylonPlinthA", Vector((0, 0, 0.038)), 0.425, 0.405, 0.076, rot_deg(0, 0, 22.5), m_ti_dk, segs=8, smooth=False))
    objs.append(add_cyl("PylonGlowRing", Vector((0, 0, 0.088)), 0.388, 0.382, 0.026, rot_deg(0, 0, 22.5), m_cyan, segs=8, smooth=False))
    objs.append(add_cyl("PylonPlinthB", Vector((0, 0, 0.128)), 0.375, 0.335, 0.056, rot_deg(0, 0, 22.5), m_white, segs=8, smooth=False))

    # 2. Towering Sculpted Triangular Futuristic Pylon Frame (z=0.140..1.380!)
    for sx in (-1, 1):
        arm_xz = [
            (sx * 0.345, 0.135),
            (sx * 0.215, 0.135),
            (sx * 0.175, 0.620),
            (sx * 0.245, 0.940),
            (sx * 0.055, 1.320),
            (sx * 0.015, 1.380),
            (sx * 0.095, 1.345),
            (sx * 0.325, 0.940),
            (sx * 0.295, 0.540),
        ]
        if sx < 0:
            arm_xz = list(reversed(arm_xz))
        objs.append(add_extruded_xz(f"PylonArm_{sx}", arm_xz, -0.072, 0.072, m_white, bevel=0.005))

        liner_xz = [
            (sx * 0.220, 0.155),
            (sx * 0.190, 0.155),
            (sx * 0.155, 0.620),
            (sx * 0.220, 0.940),
            (sx * 0.042, 1.295),
            (sx * 0.068, 1.300),
            (sx * 0.252, 0.940),
            (sx * 0.185, 0.620),
        ]
        if sx < 0:
            liner_xz = list(reversed(liner_xz))
        objs.append(add_extruded_xz(f"PylonLiner_{sx}", liner_xz, -0.050, 0.050, m_ti))

        # Lower Avengers red-gold chevron accent blade on outer flank
        objs.append(add_box(f"PylonRedFin_{sx}", Vector((sx * 0.335, 0, 0.330)), (0.045, 0.095, 0.240), rot_deg(0, -sx * 8, 0), m_red))
        objs.append(add_box(f"PylonGoldTrim_{sx}", Vector((sx * 0.312, 0, 0.475)), (0.035, 0.105, 0.048), None, m_gold))

    # Front & Back structural swept titanium buttress fins
    for sy in (-1, 1):
        fin_yz = [
            (sy * 0.065, 0.140),
            (sy * 0.265, 0.140),
            (sy * 0.180, 0.420),
            (sy * 0.065, 0.660),
        ]
        if sy < 0:
            fin_yz = list(reversed(fin_yz))
        objs.append(add_extruded_yz(f"RearFrontFin_{sy}", fin_yz, -0.045, 0.045, m_ti_dk))

    # Central energy-conduit pedestal spine + heroic golden chevron collar rising beneath Arc-Reactor!
    objs.append(add_box("ConduitCore", Vector((0, 0, 0.405)), (0.140, 0.110, 0.530), None, m_ti_dk))
    objs.append(add_box("ConduitEmitter", Vector((0, 0, 0.680)), (0.175, 0.130, 0.042), None, m_ti))
    objs.append(add_box("ConduitGoldCollar", Vector((0, 0, 0.642)), (0.158, 0.124, 0.028), None, m_gold))
    for sy in (-0.056, 0.056):
        objs.append(add_box(f"ConduitGlow_{sy:+.2f}", Vector((0, sy, 0.400)), (0.042, 0.012, 0.430), None, m_cyan))

    # 3. FLOATING GLOWING CYAN ARC-REACTOR TORUS RING + INNER ENERGY CORE (center z=0.955, facing -Y!)
    arc_c = Vector((0.0, 0.0, 0.955))
    face_m = rot_deg(90, 0, 0)

    objs.append(add_torus_ring("ArcOuterRing", arc_c, 0.155, 0.026, face_m, m_cyan, major_seg=14, minor_seg=7))
    for i in range(8):
        ang = math.radians(i * 45.0)
        cx_c = math.cos(ang) * 0.155
        cz_c = math.sin(ang) * 0.155
        coil_rot = rot_deg(0, -i * 45.0, 0)
        objs.append(add_box(
            f"ArcCoil_{i}",
            arc_c + Vector((cx_c, 0.0, cz_c)),
            (0.068, 0.068, 0.022),
            coil_rot,
            m_gold if i % 2 == 0 else m_ti_dk,
        ))

    objs.append(add_cyl("ArcHoloDisc", arc_c, 0.132, 0.132, 0.014, face_m, m_holo, segs=12))
    objs.append(add_torus_ring("ArcInnerRing", arc_c, 0.072, 0.014, face_m, m_core, major_seg=10, minor_seg=6))
    objs.append(add_sphere_ornament("ArcCenterCore", arc_c, (0.048, 0.036, 0.048), None, m_core, u_segs=9, v_segs=6))

    validate_and_export_terrain("terrain_stark_block_b", objs, MODELS_DIR, MOBILE_DIR, kind='block', mobile_target_tris=270)


def build_stark_hind():
    """terrain_stark_hind: Stark Security Bollards, Navy Avengers Tech Cases & Shattered Planter Slab (z=0..0.28 perimeter cluster)."""
    clear_scene()
    m_white = make_pbr_mat("SHindWhite", "#e4edf7", metallic=0.20, roughness=0.32, coat=0.22, mobile_mat_type=1)
    m_ti = make_pbr_mat("SHindTitanium", "#68788c", metallic=0.82, roughness=0.28, mobile_mat_type=1)
    m_ti_dk = make_pbr_mat("SHindTiDk", "#323d4c", metallic=0.76, roughness=0.36, mobile_mat_type=1)
    m_cyan = make_pbr_mat("SHindCyan", "#3bf0ff", emission_hex="#18dcff", emission_strength=2.6, roughness=0.20, mobile_mat_type=3)
    m_navy = make_pbr_mat("AvengersCaseNavy", "#24406b", roughness=0.64, mobile_mat_type=0)
    m_gold = make_pbr_mat("AvengersLatchGold", "#f0bf3e", metallic=0.86, roughness=0.24, mobile_mat_type=1)
    m_red = make_pbr_mat("AvengersCaseBadge", "#d4202e", metallic=0.60, roughness=0.30, mobile_mat_type=1)
    m_soil = make_pbr_mat("PlanterSoil", "#47372c", roughness=0.90, mobile_mat_type=0)
    m_shrub = make_pbr_mat("PlazaShrub", "#31854f", roughness=0.82, mobile_mat_type=0)

    objs = []

    # 1. Front-Left (-0.30, -0.24) & Front-Right (+0.31, -0.21): Sleek Stark Security Bollards with glowing cyan light rings!
    for idx, (bx, by, bh) in enumerate([(-0.30, -0.24, 0.280), (0.31, -0.21, 0.265)]):
        objs.append(add_cyl(f"BollardBase_{idx}", Vector((bx, by, 0.018)), 0.068, 0.058, 0.036, None, m_ti_dk, segs=8, smooth=False))
        objs.append(add_cyl(f"BollardShaft_{idx}", Vector((bx, by, 0.120)), 0.052, 0.048, 0.172, None, m_white, segs=9))
        objs.append(add_cyl(f"BollardGlow_{idx}", Vector((bx, by, 0.218)), 0.050, 0.049, 0.028, None, m_cyan, segs=9))
        objs.append(add_cyl(f"BollardCap_{idx}", Vector((bx, by, 0.232 + (bh - 0.232) * 0.5)), 0.050, 0.036, bh - 0.232, None, m_ti, segs=9))

    # 2. Back-Left (-0.25, +0.25): Pair of Matte-Navy Avengers Equipment Cases with bold Champagne-Gold Latches!
    case_parts = []
    case_parts.append(add_box("TechCaseA", Vector((0, 0, 0.070)), (0.255, 0.175, 0.140), None, m_navy, bevel=0.004))
    case_parts.append(add_box("TechCaseARim", Vector((0, 0, 0.102)), (0.263, 0.182, 0.016), None, m_ti_dk))
    for lx in (-0.072, 0.072):
        case_parts.append(add_box(f"CaseLatch_{lx:+.2f}", Vector((lx, -0.092, 0.095)), (0.032, 0.014, 0.042), None, m_gold))
    case_parts.append(add_box("CaseHandle", Vector((0, -0.100, 0.064)), (0.076, 0.016, 0.016), None, m_ti))
    case_parts.append(add_box("CaseLED", Vector((0.0, -0.092, 0.122)), (0.034, 0.008, 0.012), None, m_cyan))
    # Second angled smaller Avengers case perched cleanly on top with red-gold emblem badge!
    case_parts.append(add_box("TechCaseB", Vector((-0.02, 0.02, 0.180)), (0.165, 0.122, 0.080), rot_deg(0, 0, -22), m_navy))
    case_parts.append(add_box("CaseBLatch", Vector((-0.048, -0.038, 0.182)), (0.040, 0.012, 0.028), rot_deg(0, 0, -22), m_gold))
    case_parts.append(add_box("CaseBEmblem", Vector((-0.02, 0.02, 0.222)), (0.056, 0.042, 0.008), rot_deg(0, 0, -22), m_red))
    bake_world_transform(case_parts, rot_deg(0, 0, 18), (-0.25, 0.25, 0.0))
    objs.extend(case_parts)

    # 3. Back-Right (+0.23, +0.24): Shattered Architectural Plaza Planter Slab + shrub & grounded fractured shards!
    pl_parts = []
    planter_2d = [
        (-0.15, -0.09),
        (0.14, -0.09),
        (0.15, 0.10),
        (-0.02, 0.11),
        (-0.12, 0.04),
    ]
    pl_parts.append(add_extruded_poly("PlanterBase", planter_2d, 0.000, 0.140, m_white, bevel=0.004))
    pl_parts.append(add_box("PlanterRimBack", Vector((0.02, 0.088, 0.152)), (0.26, 0.042, 0.028), None, m_ti))
    pl_parts.append(add_box("PlanterRimRight", Vector((0.126, 0.0, 0.152)), (0.042, 0.175, 0.028), None, m_ti))
    pl_parts.append(add_jagged_rock("PlanterSoilMound", Vector((0.01, -0.01, 0.130)), (0.10, 0.075, 0.045), m_soil, seed=3))
    pl_parts.append(add_jagged_rock("PlazaShrubA", Vector((0.03, 0.01, 0.180)), (0.095, 0.082, 0.072), m_shrub, seed=11))
    pl_parts.append(add_jagged_rock("PlazaShrubB", Vector((-0.05, 0.03, 0.160)), (0.068, 0.062, 0.055), m_shrub, seed=19))
    # Two shattered architectural white/titanium slab shards grounded cleanly on z=0.000!
    pl_parts.append(add_box("SlabShardA", Vector((-0.14, -0.14, 0.026)), (0.095, 0.068, 0.042), rot_deg(6, -8, 28), m_white))
    pl_parts.append(add_box("SlabShardB", Vector((-0.02, -0.16, 0.022)), (0.075, 0.055, 0.036), rot_deg(-5, 10, -20), m_ti))
    bake_world_transform(pl_parts, rot_deg(0, 0, -18), (0.23, 0.24, 0.0))
    clamp_min_z_zero(pl_parts)
    objs.extend(pl_parts)

    validate_and_export_terrain("terrain_stark_hind", objs, MODELS_DIR, MOBILE_DIR, kind='hind', mobile_target_tris=190)


# ===========================================================================
# Main Batch Execution + Studio Audit Sheet Render
# ===========================================================================

def main():
    builders = [
        # Map 1: Alleyway Ambush
        build_alley_elev,
        build_alley_block_a,
        build_alley_block_b,
        build_alley_hind,
        # Map 2: Downtown Manhattan
        build_manhattan_elev,
        build_manhattan_block_a,
        build_manhattan_block_b,
        build_manhattan_hind,
        # Map 3: Stark Tower Plaza
        build_stark_elev,
        build_stark_block_a,
        build_stark_block_b,
        build_stark_hind,
    ]
    for fn in builders:
        fn()

    map_rows = [
        ("Alleyway Ambush", ["terrain_alley_elev", "terrain_alley_block_a", "terrain_alley_block_b", "terrain_alley_hind"]),
        ("Downtown Manhattan", ["terrain_manhattan_elev", "terrain_manhattan_block_a", "terrain_manhattan_block_b", "terrain_manhattan_hind"]),
        ("Stark Tower Plaza", ["terrain_stark_elev", "terrain_stark_block_a", "terrain_stark_block_b", "terrain_stark_hind"]),
    ]
    render_terrain_audit_sheet(MODELS_DIR, map_rows, AUDIT_PNG)
    print("[GROUP 1 COMPLETE] All 12 props exported and visually audited.")


if __name__ == "__main__":
    main()
