"""
HERO-TABLETOP — Master Blender 5.2 Hero-Tabletop Diorama Sculpt Builder & Portrait Sheet Renderer
Invokes the 3 specialized anatomical sculptor modules + tabletop props, exporting:
  - public/models/*.glb (high-detail desktop Three.js PBR assets)
  - blender/mobile_meshes/*.json (smooth-normal quantized meshes for pure-JS WebGL2 mobile app)
  - Optional 2x3 close-up EEVEE studio portrait sheet PNG for visual QA inspection!
"""

import math
import os
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import bpy
import bmesh
from mathutils import Vector, Matrix

from sculpt_core import (
    clear_scene,
    make_pbr_mat,
    make_empty,
    link_obj,
    add_faceted_box,
    add_faceted_cylinder,
    export_hero_dual,
    set_smooth,
    apply_modifiers,
    hex_to_lin_rgba,
)
from heroes_tech_agile import build_hero_spiderman, build_hero_ironman
from heroes_mythic import build_hero_thor, build_villain_doom
from heroes_mutant_symbiote import build_villain_magneto, build_villain_venom
from heroes_brawlers import build_hero_captain_america, build_hero_hulk
from heroes_mystic_mutant import build_hero_wolverine, build_villain_loki
from heroes_cosmic_goblin import build_villain_goblin, build_villain_thanos


# ---------------------------------------------------------------------------
# Tabletop Hardware & City Diorama Props (Dual-Exported to Desktop & Mobile!)
# ---------------------------------------------------------------------------

def _add_loft_ring(name, rings, mat, segs=32):
    bm = bmesh.new()
    vrings = []
    for z, rx, ry in rings:
        ring = []
        for i in range(segs):
            a = 2.0 * math.pi * i / segs
            ring.append(bm.verts.new((math.cos(a) * rx, math.sin(a) * ry, z)))
        vrings.append(ring)
    for ri in range(len(vrings) - 1):
        ra, rb = vrings[ri], vrings[ri + 1]
        for i in range(segs):
            ni = (i + 1) % segs
            bm.faces.new((ra[i], ra[ni], rb[ni], rb[i]))
    bm.faces.new(list(reversed(vrings[0])))
    bm.faces.new(vrings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    link_obj(obj)
    obj.data.materials.append(mat)
    set_smooth(obj)
    return obj


def _add_torus(name, major_r, minor_r, mat, z=0.0, major_seg=36, minor_seg=10):
    bm = bmesh.new()
    rings = []
    for i in range(major_seg):
        th = 2.0 * math.pi * i / major_seg
        ct, st = math.cos(th), math.sin(th)
        ring = []
        for j in range(minor_seg):
            ph = 2.0 * math.pi * j / minor_seg
            cp, sp = math.cos(ph), math.sin(ph)
            r = major_r + minor_r * cp
            ring.append(bm.verts.new((r * ct, r * st, z + minor_r * sp)))
        rings.append(ring)
    for i in range(major_seg):
        ni = (i + 1) % major_seg
        for j in range(minor_seg):
            nj = (j + 1) % minor_seg
            bm.faces.new((rings[i][j], rings[ni][j], rings[ni][nj], rings[i][nj]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    link_obj(obj)
    obj.data.materials.append(mat)
    set_smooth(obj)
    return obj


def _add_curved_cone_slab(
    name,
    z0, r0, z1, r1,
    phi_start, phi_end,
    v_start, v_end,
    off_in, off_out,
    mat,
    u_segs=18,
):
    """Build a solid curved shell patch hugging the conical base skirt between
    azimuth [phi_start, phi_end] (0 = front -Y, pi = back +Y) and slope t [v_start, v_end]."""
    dr = r0 - r1
    dz = z1 - z0
    slant = math.hypot(dr, dz)
    cos_a = dz / slant
    sin_a = dr / slant

    def _pt(phi, v, off):
        rb = r0 + v * (r1 - r0) + off * cos_a
        zb = z0 + v * (z1 - z0) + off * sin_a
        return Vector((rb * math.sin(phi), -rb * math.cos(phi), zb))

    bm = bmesh.new()
    # 4 longitudinal rails: (v_start, off_in), (v_start, off_out), (v_end, off_out), (v_end, off_in)
    rings = []
    for i in range(u_segs + 1):
        t = i / float(u_segs)
        phi = phi_start + t * (phi_end - phi_start)
        ring = [
            bm.verts.new(_pt(phi, v_start, off_in)),
            bm.verts.new(_pt(phi, v_start, off_out)),
            bm.verts.new(_pt(phi, v_end, off_out)),
            bm.verts.new(_pt(phi, v_end, off_in)),
        ]
        rings.append(ring)

    for i in range(u_segs):
        rA = rings[i]
        rB = rings[i + 1]
        for k in range(4):
            nk = (k + 1) % 4
            bm.faces.new((rA[k], rB[k], rB[nk], rA[nk]))

    # End caps
    bm.faces.new((rings[0][0], rings[0][3], rings[0][2], rings[0][1]))
    bm.faces.new((rings[-1][0], rings[-1][1], rings[-1][2], rings[-1][3]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    link_obj(obj)
    obj.data.materials.append(mat)
    set_smooth(obj)
    return obj


def build_clix_base(models_dir, mobile_dir):
    clear_scene()
    m_plastic = make_pbr_mat("ClixBlackPlastic", "#12151e", metallic=0.10, roughness=0.34, coat=0.22, mobile_mat_type=0)
    m_inner = make_pbr_mat("ClixInnerDeck", "#1d2230", metallic=0.14, roughness=0.50, mobile_mat_type=0)
    m_ring = make_pbr_mat("ClixTeamRing", "#3b82f6", metallic=0.42, roughness=0.24, coat=0.35, mobile_mat_type=1)
    m_trim = make_pbr_mat("ClixWindowTrim", "#d8e1ee", metallic=0.84, roughness=0.22, mobile_mat_type=1)
    m_arc = make_pbr_mat("ClixArcDivider", "#e2e8f0", metallic=0.65, roughness=0.28, mobile_mat_type=1)

    # Wide 47.6-deg "Oreo" collector combat-dial collar (mirrored in MiniatureRig.ts & mobile_webgl2_template.html!)
    z0, r0 = 0.026, 0.466
    z1, r1 = 0.140, 0.362

    objs = []
    objs.append(_add_loft_ring("BaseHousing", [
        (0.0, 0.460, 0.460), (0.022, 0.468, 0.468), (z0, r0, r0),
        (z1, r1, r1), (0.149, 0.355, 0.355),
    ], m_plastic, segs=48))
    for i in range(28):
        a = 2.0 * math.pi * i / 28.0
        objs.append(add_faceted_box(
            f"ClickTooth_{i}",
            Vector((math.cos(a) * 0.467, math.sin(a) * 0.467, 0.013)),
            (0.022, 0.020, 0.025),
            Matrix.Rotation(a, 3, 'Z'),
            m_plastic, bevel=0.0,
        ))
    objs.append(_add_torus("TeamRing", 0.360, 0.013, m_ring, z=0.145, major_seg=44, minor_seg=10))
    objs.append(add_faceted_cylinder("TopPlinth", Vector((0, 0, 0.150)), 0.352, 0.346, 0.016, None, m_inner, segs=36, bevel=0.003))

    # Molded panoramic metallic bezels framing Front (phi=0) & Rear (phi=pi) recessed combat-dial windows.
    # The 360-deg printed collector collar sits cleanly at off=+0.0055, tucked inside these bezels (off_out=+0.0135)!
    phi_outer = math.radians(49.5)
    phi_inner = math.radians(46.5)
    v_bot_out, v_bot_in = 0.030, 0.095
    v_top_in, v_top_out = 0.905, 0.968

    for side_name, phi_c in (("Front", 0.0), ("Back", math.pi)):
        objs.append(_add_curved_cone_slab(
            f"WindowBezel{side_name}Bot", z0, r0, z1, r1,
            phi_c - phi_outer, phi_c + phi_outer,
            v_bot_out, v_bot_in, -0.005, 0.0135, m_trim, u_segs=24,
        ))
        objs.append(_add_curved_cone_slab(
            f"WindowBezel{side_name}Top", z0, r0, z1, r1,
            phi_c - phi_outer, phi_c + phi_outer,
            v_top_in, v_top_out, -0.005, 0.0135, m_trim, u_segs=24,
        ))
        objs.append(_add_curved_cone_slab(
            f"WindowBezel{side_name}L", z0, r0, z1, r1,
            phi_c - phi_outer, phi_c - phi_inner,
            v_bot_in, v_top_in, -0.005, 0.0135, m_trim, u_segs=4,
        ))
        objs.append(_add_curved_cone_slab(
            f"WindowBezel{side_name}R", z0, r0, z1, r1,
            phi_c + phi_inner, phi_c + phi_outer,
            v_bot_in, v_top_in, -0.005, 0.0135, m_trim, u_segs=4,
        ))

    # Molded 180-deg Front-Arc sightline divider ribs on Left (-90 deg) and Right (+90 deg) flanks
    arc_half = math.radians(0.85)
    for side_name, phi_arc in (("Left", -math.pi * 0.5), ("Right", math.pi * 0.5)):
        objs.append(_add_curved_cone_slab(
            f"FrontArcRib{side_name}", z0, r0, z1, r1,
            phi_arc - arc_half, phi_arc + arc_half,
            0.04, 0.96, -0.004, 0.0095, m_arc, u_segs=2,
        ))

    objs.append(add_faceted_cylinder("FrontArrow", Vector((0, -0.354, 0.159)), 0.036, 0.004, 0.016, Matrix.Rotation(math.radians(-30), 3, 'Z'), m_ring, segs=3, bevel=0.0))

    export_hero_dual("clix_base", objs, models_dir, mobile_dir, mobile_target_tris=1100)


def build_action_token(models_dir, mobile_dir):
    clear_scene()
    m_rim = make_pbr_mat("TokenRim", "#f59e0b", metallic=0.48, roughness=0.20, coat=0.55, emission_hex="#f59e0b", emission_strength=0.65, mobile_mat_type=1)
    m_core = make_pbr_mat("TokenCore", "#fef3c7", metallic=0.1, roughness=0.18, emission_hex="#fbbf24", emission_strength=1.4, mobile_mat_type=3)
    objs = [
        add_faceted_cylinder("TokenDisc", Vector((0, 0, 0.017)), 0.105, 0.098, 0.034, None, m_rim, segs=20, bevel=0.006),
        add_faceted_cylinder("TokenMedallion", Vector((0, 0, 0.036)), 0.056, 0.050, 0.010, None, m_core, segs=6, bevel=0.002),
    ]
    export_hero_dual("action_token", objs, models_dir, mobile_dir, mobile_target_tris=120)


def build_terrain_props(models_dir, mobile_dir):
    # 1. Elevated Rooftop
    clear_scene()
    m_c = make_pbr_mat("RooftopConcrete", "#64748b", roughness=0.78, coat=0.05)
    m_t = make_pbr_mat("RooftopTrim", "#475569", metallic=0.15, roughness=0.62)
    m_s = make_pbr_mat("HazardAmber", "#d97706", roughness=0.50)
    m_m = make_pbr_mat("RooftopSteel", "#334155", metallic=0.78, roughness=0.35, mobile_mat_type=1)
    objs = [
        add_faceted_box("MainSlab", Vector((0, 0, 0.20)), (0.94, 0.94, 0.40), None, m_c, bevel=0.016),
        add_faceted_box("RoofDeck", Vector((0, 0, 0.4125)), (0.98, 0.98, 0.055), None, m_t, bevel=0.010),
        add_faceted_box("HazardBar", Vector((0, -0.44, 0.442)), (0.52, 0.06, 0.012), None, m_s, bevel=0.002),
        add_faceted_box("AccessRung1", Vector((0, -0.48, 0.14)), (0.28, 0.04, 0.022), None, m_m, bevel=0.003),
        add_faceted_box("AccessRung2", Vector((0, -0.48, 0.28)), (0.28, 0.04, 0.022), None, m_m, bevel=0.003),
    ]
    for sx in (-1, 1):
        for sy in (-1, 1):
            objs.append(add_faceted_box(f"CornerPilaster_{sx}_{sy}", Vector((sx * 0.42, sy * 0.42, 0.21)), (0.14, 0.14, 0.42), None, m_t, bevel=0.010))
    export_hero_dual("terrain_elevated", objs, models_dir, mobile_dir, mobile_target_tris=220)

    # 2. Blocking Shattered Skyscraper Pillar
    clear_scene()
    m_pc = make_pbr_mat("PillarConcrete", "#525866", roughness=0.82)
    m_pd = make_pbr_mat("PillarDark", "#333945", roughness=0.75)
    m_rb = make_pbr_mat("RustSteel", "#9a3412", metallic=0.75, roughness=0.44, mobile_mat_type=1)
    objs = [
        add_faceted_cylinder("PillarPlinth", Vector((0, 0, 0.09)), 0.42, 0.38, 0.18, None, m_pd, segs=8, bevel=0.010, smooth=False),
        add_faceted_box("PillarShaft", Vector((0, 0, 0.56)), (0.52, 0.52, 0.84), None, m_pc, bevel=0.020),
        add_faceted_box("PillarBreak", Vector((0.03, -0.02, 0.98)), (0.44, 0.46, 0.22), Matrix.Rotation(math.radians(14), 3, 'X'), m_pc, bevel=0.016),
        add_faceted_box("SteelBeam1", Vector((-0.10, 0.06, 1.12)), (0.07, 0.07, 0.48), Matrix.Rotation(math.radians(-14), 3, 'Y'), m_rb, bevel=0.005),
        add_faceted_box("SteelBeam2", Vector((0.11, -0.08, 1.08)), (0.045, 0.045, 0.38), Matrix.Rotation(math.radians(18), 3, 'Y'), m_rb, bevel=0.004),
        add_faceted_box("Rubble1", Vector((0.31, -0.24, 0.07)), (0.22, 0.18, 0.14), Matrix.Rotation(0.6, 3, 'Z'), m_pc, bevel=0.012),
        add_faceted_box("Rubble2", Vector((-0.30, 0.26, 0.055)), (0.18, 0.22, 0.11), Matrix.Rotation(-0.5, 3, 'Z'), m_pd, bevel=0.010),
    ]
    export_hero_dual("terrain_blocking_pillar", objs, models_dir, mobile_dir, mobile_target_tris=240)

    # 3. Blocking Armored Van
    clear_scene()
    m_vb = make_pbr_mat("VanBody", "#1d4ed8", metallic=0.45, roughness=0.28, coat=0.42, mobile_mat_type=1)
    m_vs = make_pbr_mat("VanStripe", "#f8fafc", roughness=0.32)
    m_vg = make_pbr_mat("VanGlass", "#0f172a", metallic=0.30, roughness=0.10, coat=0.65, mobile_mat_type=2)
    m_vt = make_pbr_mat("VanTire", "#111318", roughness=0.84)
    m_vr = make_pbr_mat("VanBeacon", "#ef4444", emission_hex="#ef4444", emission_strength=2.6, mobile_mat_type=3)
    objs = [
        add_faceted_box("VanChassis", Vector((0, 0, 0.20)), (0.82, 0.50, 0.24), None, m_vb, bevel=0.022),
        add_faceted_box("VanCargo", Vector((-0.10, 0, 0.40)), (0.58, 0.46, 0.24), None, m_vb, bevel=0.022),
        add_faceted_box("VanStripeBand", Vector((0, 0, 0.24)), (0.835, 0.515, 0.055), None, m_vs, bevel=0.006),
        add_faceted_box("VanWindshield", Vector((0.20, 0, 0.39)), (0.12, 0.40, 0.16), Matrix.Rotation(math.radians(-22), 3, 'Y'), m_vg, bevel=0.006),
        add_faceted_box("VanSiren", Vector((0.06, 0, 0.545)), (0.09, 0.22, 0.055), None, m_vr, bevel=0.006),
    ]
    for wx in (-0.24, 0.24):
        for wy in (-0.24, 0.24):
            objs.append(add_faceted_cylinder(f"Wheel_{wx}_{wy}", Vector((wx, wy, 0.11)), 0.11, 0.11, 0.08, Matrix.Rotation(math.radians(90), 3, 'X'), m_vt, segs=14, bevel=0.008))
    export_hero_dual("terrain_blocking_van", objs, models_dir, mobile_dir, mobile_target_tris=280)

    # 4. Hindering Street Rubble
    clear_scene()
    m_rg = make_pbr_mat("RubbleGray", "#6b7280", roughness=0.84)
    m_by = make_pbr_mat("BarrierYellow", "#eab308", roughness=0.48)
    m_bd = make_pbr_mat("BarrierDark", "#1e293b", roughness=0.58)
    m_tc = make_pbr_mat("TacticalCrate", "#4d7c0f", metallic=0.22, roughness=0.50)
    objs = [
        add_faceted_box("BarrierBase", Vector((-0.06, 0.12, 0.09)), (0.58, 0.16, 0.18), Matrix.Rotation(math.radians(18), 3, 'Z'), m_rg, bevel=0.014),
        add_faceted_box("BarrierTop", Vector((-0.06, 0.12, 0.19)), (0.56, 0.11, 0.06), Matrix.Rotation(math.radians(18), 3, 'Z'), m_by, bevel=0.006),
        add_faceted_box("Crate", Vector((0.24, -0.14, 0.10)), (0.24, 0.22, 0.20), Matrix.Rotation(math.radians(-24), 3, 'Z'), m_tc, bevel=0.012),
        add_faceted_box("Chunk1", Vector((-0.24, -0.18, 0.04)), (0.24, 0.20, 0.08), Matrix.Rotation(0.5, 3, 'Z'), m_bd, bevel=0.010),
        add_faceted_box("Chunk2", Vector((0.02, -0.24, 0.05)), (0.18, 0.16, 0.10), Matrix.Rotation(-0.4, 3, 'Z'), m_rg, bevel=0.008),
    ]
    export_hero_dual("terrain_hindering_rubble", objs, models_dir, mobile_dir, mobile_target_tris=200)


# ---------------------------------------------------------------------------
# Close-Up Studio EEVEE Visual QA Lineup Render (Front 3/4 Portrait Quality!)
# ---------------------------------------------------------------------------

def render_superhero_closeup_lineup(models_dir, out_png_path, wave="wave1"):
    clear_scene()
    scene = bpy.context.scene
    scene.render.engine = 'BLENDER_EEVEE'
    scene.render.resolution_x = 1800
    scene.render.resolution_y = 900
    scene.render.filepath = out_png_path
    scene.render.image_settings.file_format = 'PNG'

    world = bpy.data.worlds.new("StudioWorld")
    scene.world = world
    if not world.node_tree:
        world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = hex_to_lin_rgba("#161d2c")
        bg.inputs["Strength"].default_value = 1.05

    m_floor = make_pbr_mat("StudioFloor", "#1e2534", metallic=0.12, roughness=0.45)
    add_faceted_box("StudioTable", Vector((0, 0, -0.1)), (20, 12, 0.2), None, m_floor, bevel=0.0)

    if wave == "wave2":
        chars = [
            ("hero_captain_america.glb", -3.15, 0.15, "#2563eb", math.radians(14)),
            ("hero_wolverine.glb",       -1.92, -0.12, "#eab308", math.radians(8)),
            ("hero_hulk.glb",            -0.64, -0.25, "#16a34a", math.radians(4)),
            ("villain_loki.glb",          0.64, -0.25, "#10b981", math.radians(-4)),
            ("villain_goblin.glb",        1.92, -0.12, "#a855f7", math.radians(-8)),
            ("villain_thanos.glb",        3.15, 0.15, "#f59e0b", math.radians(-14)),
        ]
    else:
        chars = [
            ("hero_spiderman.glb", -3.05, 0.15, "#dc2626", math.radians(14)),
            ("hero_ironman.glb",   -1.83, -0.15, "#f59e0b", math.radians(8)),
            ("hero_thor.glb",      -0.61, -0.25, "#3b82f6", math.radians(4)),
            ("villain_doom.glb",    0.61, -0.25, "#16a34a", math.radians(-4)),
            ("villain_magneto.glb", 1.83, -0.15, "#a855f7", math.radians(-8)),
            ("villain_venom.glb",   3.05, 0.15, "#64748b", math.radians(-14)),
        ]

    for fname, x_pos, y_pos, ring_hex, z_rot in chars:
        before = set(bpy.context.scene.objects)
        bpy.ops.import_scene.gltf(filepath=os.path.join(models_dir, "clix_base.glb"))
        for o in [o for o in bpy.context.scene.objects if o not in before]:
            if o.parent is None:
                o.location.x += x_pos
                o.location.y += y_pos
                o.rotation_euler.z += z_rot
            if o.name.startswith("TeamRing") and o.data and o.data.materials:
                o.data.materials[0] = make_pbr_mat(f"Ring_{fname}", ring_hex, metallic=0.45, roughness=0.22)

        before = set(bpy.context.scene.objects)
        bpy.ops.import_scene.gltf(filepath=os.path.join(models_dir, fname))
        for o in [o for o in bpy.context.scene.objects if o not in before]:
            if o.parent is None:
                o.location.x += x_pos
                o.location.y += y_pos
                o.location.z += 0.156
                o.rotation_euler.z += z_rot

    # Dramatic museum miniature 3-point studio lighting
    key_d = bpy.data.lights.new("KeyLight", type='AREA')
    key_d.energy = 420.0
    key_d.size = 5.5
    key_d.color = (1.0, 0.96, 0.90)
    link_obj(bpy.data.objects.new("KeyLight", key_d), loc=(-3.2, -6.5, 5.2), rot=(math.radians(52), 0, math.radians(-22)))

    fill_d = bpy.data.lights.new("FillLight", type='AREA')
    fill_d.energy = 210.0
    fill_d.size = 6.5
    fill_d.color = (0.76, 0.88, 1.0)
    link_obj(bpy.data.objects.new("FillLight", fill_d), loc=(4.5, -5.2, 3.6), rot=(math.radians(58), 0, math.radians(34)))

    rim_d = bpy.data.lights.new("RimLight", type='AREA')
    rim_d.energy = 290.0
    rim_d.size = 7.5
    rim_d.color = (0.62, 0.82, 1.0)
    link_obj(bpy.data.objects.new("RimLight", rim_d), loc=(0.0, 5.0, 4.2), rot=(math.radians(-50), 0, math.radians(180)))

    cam_d = bpy.data.cameras.new("PreviewCam")
    cam_d.lens = 36.0
    cam_o = bpy.data.objects.new("PreviewCam", cam_d)
    link_obj(cam_o, loc=(0.0, -7.2, 2.25))
    direction = Vector((0.0, 0.0, 0.85)) - cam_o.location
    cam_o.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()
    scene.camera = cam_o

    os.makedirs(os.path.dirname(out_png_path), exist_ok=True)
    bpy.ops.render.render(write_still=True)
    print(f"[LINEUP RENDERED] {out_png_path}")


def main():
    argv = sys.argv
    args = argv[argv.index("--") + 1:] if "--" in argv else []
    wave2_only = "--wave2-only" in args
    only_ids = None
    for a in args:
        if a.startswith("--only="):
            only_ids = set(x.strip() for x in a.split("=", 1)[1].split(",") if x.strip())
    pos_args = [a for a in args if not a.startswith("--")]
    models_dir = pos_args[0] if len(pos_args) > 0 else os.path.abspath("public/models")
    mobile_dir = pos_args[1] if len(pos_args) > 1 else os.path.abspath("blender/mobile_meshes")
    preview_path = pos_args[2] if len(pos_args) > 2 else ""

    builders = [
        ("hero_spiderman", build_hero_spiderman),
        ("hero_ironman", build_hero_ironman),
        ("hero_thor", build_hero_thor),
        ("villain_doom", build_villain_doom),
        ("villain_magneto", build_villain_magneto),
        ("villain_venom", build_villain_venom),
        ("hero_captain_america", build_hero_captain_america),
        ("hero_hulk", build_hero_hulk),
        ("hero_wolverine", build_hero_wolverine),
        ("villain_loki", build_villain_loki),
        ("villain_goblin", build_villain_goblin),
        ("villain_thanos", build_villain_thanos),
    ]

    print(f"[HERO-TABLETOP] Sculpting Collector-Grade 8-Head Miniatures -> {models_dir}")
    if only_ids is not None:
        if "clix_base" in only_ids:
            build_clix_base(models_dir, mobile_dir)
        for hid, fn in builders:
            if hid in only_ids:
                fn(models_dir, mobile_dir)
    else:
        if not wave2_only:
            build_clix_base(models_dir, mobile_dir)
            build_action_token(models_dir, mobile_dir)
            build_terrain_props(models_dir, mobile_dir)
            for hid, fn in builders[:6]:
                fn(models_dir, mobile_dir)
        for hid, fn in builders[6:]:
            fn(models_dir, mobile_dir)

    if preview_path:
        render_superhero_closeup_lineup(models_dir, preview_path, wave="wave2" if wave2_only else "wave1")

    print("[HERO-TABLETOP] ALL SCULPTS + MOBILE WEBGL2 MESHES COMPLETE!")


if __name__ == "__main__":
    main()
