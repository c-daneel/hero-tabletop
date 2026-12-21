"""
HERO-TABLETOP — Studio Heroes Group 1 (Production Collectible Edition, Blender 5.2.1):
  1. hero_captain_america (Archetype: Heroic — Deep Lunging Shield-Guard & Haymaker Pose)
  2. hero_spiderman       (Archetype: Agile  — Iconic Rooftop Parapet Crouch & Braided Thwip Web)
  3. hero_hulk            (Archetype: Brute  — Ground-Shaking Smash Roar Pose, Torn Matte Shorts, Crater Base)

Uses blender/studio_hero_engine.py (2-bone analytic IK, forearm outer frame,
fitted superhero boots, smooth cloth mask & footies, wide-open roar jaw, tousled hair shell).
"""

import math
import os
import sys
import bpy
import bmesh
import numpy as np
from mathutils import Euler, Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from sculpt_core import (
    add_faceted_box,
    add_faceted_cylinder,
    apply_modifiers,
    export_hero_dual,
    ground_scene_objects,
    link_obj,
    make_pbr_mat,
    rot_deg,
    set_smooth,
)
from studio_hero_engine import (
    FS_EARS,
    FS_EYELIDS,
    FS_FACE_ONLY,
    FS_FOOT_L_BASE,
    FS_FOOT_R_BASE,
    FS_HAND_L_ALL,
    FS_HAND_R_ALL,
    FS_HEAD_ALL,
    FS_JAW,
    FS_LIPS,
    FS_NOSE,
    FS_TOES_L,
    FS_TOES_R,
    StudioHero,
    add_sphere_part,
    build_sculpted_hair_shell,
    hex_rgb01,
    render_hero_verification_sheet,
)


def _star_mask(px, py, r_outer, r_inner):
    """Exact straight-edged geometric 5-point upright star mask centered at (0, 0)."""
    ang = np.mod(np.arctan2(py, px) - math.pi * 0.5, 2.0 * math.pi)
    sector = 2.0 * math.pi / 5.0
    half_s = sector * 0.5  # pi / 5 = 36 deg
    phi = np.abs(np.mod(ang + half_s, sector) - half_s)
    sin_a = math.sin(half_s)
    cos_a = math.cos(half_s)
    denom = r_inner * sin_a * np.cos(phi) + (r_outer - r_inner * cos_a) * np.sin(phi)
    r_edge = (r_outer * r_inner * sin_a) / np.maximum(1e-6, denom)
    return np.hypot(px, py) <= r_edge


def _add_diorama_disc(name, radius, height, mat, segs=24, z_base=0.0, bevel=0.010):
    return add_faceted_cylinder(
        name,
        Vector((0.0, 0.0, z_base + height * 0.5)),
        radius * 1.03,
        radius,
        height,
        None,
        mat,
        segs=segs,
        bevel=bevel,
        smooth=False,
    )


def _measure_body_fs_bounds(hero, fs_set):
    """Measure exact posed world-space min/max/centroid of vertices belonging to `fs_set` on hero.body."""
    pts = [
        v.co.copy()
        for vi, v in enumerate(hero.body.data.vertices)
        if (hero.vert_fs[vi] & fs_set)
    ]
    if not pts:
        return {"min": Vector(), "max": Vector(), "center": Vector()}
    mn = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    mx = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    ctr = sum(pts, Vector()) / len(pts)
    return {"min": mn, "max": mx, "center": ctr}


# ===========================================================================
# 1. CAPTAIN AMERICA (Archetype: Heroic — Lunging Combat Shield-Guard & Punch)
# ===========================================================================
def build_hero_captain_america(models_dir, mobile_dir, audit_dir=None):
    hero = StudioHero(
        archetype="heroic",
        height_mult=1.00,
        hand_styles={"L": "fist", "R": "fist"},
        expression={"style": "stern", "brow": 0.55},
    )
    hs = hero.total_scale

    # 1. Crisp 1024x1024 UV-painted classic comic Captain America suit + clean lower face
    c_navy   = hex_rgb01("#1a4590")
    c_navy_d = hex_rgb01("#102c62")
    c_white  = hex_rgb01("#f3f6fa")
    c_red    = hex_rgb01("#d01e2b")
    c_skin   = hex_rgb01("#e3b492")
    c_skin_s = hex_rgb01("#c68e6e")
    c_lip    = hex_rgb01("#b27062")
    c_brow   = hex_rgb01("#543822")

    def paint_cap(X, Y, Z, NY, FS):
        rgb = np.empty(X.shape + (3,), dtype=np.float32)
        rgb[:] = c_navy

        # Subtle chainmail scale texture on upper chest, traps & shoulders (1.155 < Z < 1.445)
        upper_suit = (Z > 1.152) & (Z < 1.445) & (~np.isin(FS, list(FS_HEAD_ALL)))
        scale_pat = 0.5 + 0.5 * np.sin(X * 265.0) * np.sin(Z * 265.0)
        rgb[upper_suit] = c_navy * (0.91 + 0.11 * scale_pat[upper_suit, None])

        # Clean crisp vertical red & white abdominal stripes (0.945 < Z < 1.158, front & back!)
        ab_band = (Z >= 0.945) & (Z <= 1.156) & (np.abs(X) < 0.172)
        stripe_idx = np.floor((X + 0.022) / 0.044).astype(np.int32)
        is_red = (np.mod(stripe_idx, 2) == 0)
        rgb[ab_band & is_red] = c_red
        rgb[ab_band & (~is_red)] = c_white
        stripe_top = (Z > 1.152) & (Z <= 1.164) & (np.abs(X) < 0.180)
        rgb[stripe_top] = c_navy_d

        # Laser-crisp geometric 5-point white chest star centered on sternum!
        front_chest = (Y < -0.05) & (NY < -0.15) & (Z > 1.17) & (Z < 1.36)
        star_f = front_chest & _star_mask(X, Z - 1.258, 0.058, 0.0225)
        rgb[star_f] = c_white
        # Matching crisp star on upper back
        back_chest = (Y > 0.03) & (NY > 0.15) & (Z > 1.18) & (Z < 1.36)
        star_b = back_chest & _star_mask(X, Z - 1.265, 0.048, 0.0185)
        rgb[star_b] = c_white

        # Subtle dark red underpaint inside boot zone for seamless cuff edges
        rgb[Z < 0.34] = c_red * 0.75

        # Crisp contoured skin cutout on lower face & eye sockets (ZERO blue cheek bleed!)
        is_head = np.isin(FS, list(FS_HEAD_ALL))
        front_face = is_head & (Y < -0.052)
        lower_face = front_face & (Z < 1.544 - 0.19 * np.abs(X)) & (Z > 1.442) & (np.abs(X) < 0.066)
        eye_cut_l = front_face & (((X - 0.032) / 0.0205) ** 2 + ((Z - 1.577) / 0.011) ** 2 < 1.0)
        eye_cut_r = front_face & (((X + 0.032) / 0.0205) ** 2 + ((Z - 1.577) / 0.011) ** 2 < 1.0)
        skin_mask = lower_face | eye_cut_l | eye_cut_r
        rgb[skin_mask] = c_skin

        # Subtle sculpted jaw/eye-socket shadow & masculine comic mouth definition
        jaw_sh = lower_face & (Z < 1.478) & (np.abs(X) > 0.020)
        rgb[jaw_sh] = rgb[jaw_sh] * 0.86 + c_skin_s * 0.14
        eye_rim_sh = (eye_cut_l | eye_cut_r) & (Z > 1.581)
        rgb[eye_rim_sh] = rgb[eye_rim_sh] * 0.82 + c_skin_s * 0.18
        lips = (FS == 8) & (Y < -0.105)
        rgb[lips] = c_skin * 0.44 + c_lip * 0.56

        # Stern brow line visible cleanly along upper eye cutout
        ax = np.abs(X)
        brow_z = 1.588 + 0.004 * np.clip((ax - 0.015) / 0.035, 0.0, 1.0)
        brow_m = (eye_cut_l | eye_cut_r) & (np.abs(Z - brow_z) < 0.0034)
        rgb[brow_m] = c_brow

        # Clean dark navy chinstrap hugging jaw line
        chinstrap = is_head & (np.abs(X) > 0.052) & (np.abs(X) < 0.080) & (Z > 1.452) & (Z < 1.546) & (Y < -0.030)
        rgb[chinstrap] = c_navy_d

        # Crisp white 'A' painted cleanly on cowl forehead beneath 3D embossed 'A'
        forehead = is_head & (Y < -0.112) & (Z > 1.606) & (Z < 1.658) & (np.abs(X) < 0.028)
        a_leg_l = np.abs(X + (Z - 1.652) * 0.40) < 0.0042
        a_leg_r = np.abs(X - (Z - 1.652) * 0.40) < 0.0042
        a_bar = (np.abs(Z - 1.623) < 0.0036) & (np.abs(X) < 0.013)
        rgb[forehead & (a_leg_l | a_leg_r | a_bar) & (Z < 1.652) & (Z > 1.610)] = c_white

        return rgb

    hero.paint_body_uv_texture("hero_captain_america", paint_cap, res=1024, roughness=0.72)
    hero.paint_eyeballs(sclera_hex="#f4f6fa", iris_hex="#2563eb", pupil_hex="#090c14")

    # 2. PBR Materials (Realistic matte-satin comic cloth/leather/tactical helmet + metallic Vibranium Shield!)
    mat_red_leather = make_pbr_mat("CapRedLeather", "#c81e2b", metallic=0.02, roughness=0.58, coat=0.0,  specular=0.28, mobile_mat_type=0)
    mat_dark_sole   = make_pbr_mat("CapBootSole",   "#161a22", metallic=0.04, roughness=0.82, coat=0.0,  specular=0.20, mobile_mat_type=0)
    mat_helm_blue   = make_pbr_mat("CapHelmBlue",   "#1a4590", metallic=0.10, roughness=0.54, coat=0.0,  specular=0.30, mobile_mat_type=0)
    mat_white_trim  = make_pbr_mat("CapWhite",      "#f5f7fb", metallic=0.04, roughness=0.50, coat=0.0,  specular=0.26, mobile_mat_type=0)
    mat_brown       = make_pbr_mat("CapLeather",    "#6a3b1c", metallic=0.02, roughness=0.68, coat=0.0,  specular=0.24, mobile_mat_type=0)
    mat_strap_lth   = make_pbr_mat("CapShieldStrap","#5a3016", metallic=0.02, roughness=0.72, coat=0.0,  specular=0.22, mobile_mat_type=0)
    mat_silver      = make_pbr_mat("CapSilver",     "#dbe3ee", metallic=0.88, roughness=0.22, coat=0.20, mobile_mat_type=1)

    # 3. Fitted Superhero Boots (ZERO bare painted toes!) + Rolled Red Leather Gauntlets
    hero.build_fitted_boots(
        "CapBoots",
        mat_red_leather,
        top_z=0.375,
        cuff_flare=0.018,
        sole_mat=mat_dark_sole,
    )
    hero.extract_shell(
        "CapGloves",
        lambda rx, ry, rz, fs: (fs in FS_HAND_L_ALL) or (fs in FS_HAND_R_ALL) or ((fs in (11, 12)) and rz < 0.998),
        mat_red_leather,
        offset=0.004,
        thickness=0.007,
        cuff_z_band=(0.945, 0.998),
        cuff_flare=0.016,
        smooth_iters=2,
    )

    # 4. Clean Smooth Helmet Dome + Crisp Beveled Forehead 'A' + Sculpted Feathered Cheek Wings
    hero.extract_shell(
        "CapHelmet",
        lambda rx, ry, rz, fs: (
            (fs in FS_HEAD_ALL)
            and (
                (rz > 1.598)
                or (ry > -0.056 and rz > 1.495)
                or (abs(rx) > 0.058 and rz > 1.520)
                or (abs(rx) > 0.054 and ry < -0.030 and 1.460 < rz < 1.535)
            )
        ),
        mat_helm_blue,
        offset=0.005,
        thickness=0.0075,
        smooth_iters=3,
    )

    hb = hero.get_head_bounds()
    forehead_pts = [
        v.co for vi, v in enumerate(hero.body.data.vertices)
        if (hero.vert_fs[vi] & FS_HEAD_ALL)
        and abs(v.co.x) < 0.022 * hs
        and (hb["eye_z"] + 0.028 * hs) < v.co.z < (hb["eye_z"] + 0.068 * hs)
        and v.co.y < hb["center"].y - 0.04 * hs
    ]
    fh_y = min((p.y for p in forehead_pts), default=hb["min_y"] + 0.008 * hs)
    a_y_bot = fh_y - 0.0115 * hs
    a_z_mid = hb["eye_z"] + 0.047 * hs

    bm_a = bmesh.new()
    a_segs = [
        (Vector((-0.0155 * hs, a_y_bot,               a_z_mid - 0.017 * hs)),
         Vector((-0.0020 * hs, a_y_bot + 0.0085 * hs, a_z_mid + 0.020 * hs)), 0.0058 * hs),
        (Vector(( 0.0155 * hs, a_y_bot,               a_z_mid - 0.017 * hs)),
         Vector(( 0.0020 * hs, a_y_bot + 0.0085 * hs, a_z_mid + 0.020 * hs)), 0.0058 * hs),
        (Vector((-0.0105 * hs, a_y_bot + 0.0025 * hs, a_z_mid - 0.004 * hs)),
         Vector(( 0.0105 * hs, a_y_bot + 0.0025 * hs, a_z_mid - 0.004 * hs)), 0.0052 * hs),
    ]
    for p0, p1, w_bar in a_segs:
        d = p1 - p0
        ret = bmesh.ops.create_cube(bm_a, size=1.0)
        rm = d.normalized().to_track_quat('Z', 'Y').to_matrix().to_4x4()
        xf = Matrix.Translation((p0 + p1) * 0.5) @ rm @ Matrix.Diagonal((w_bar, 0.0075 * hs, d.length + 0.002 * hs, 1.0))
        bmesh.ops.transform(bm_a, matrix=xf, verts=ret["verts"])
    bmesh.ops.bevel(bm_a, geom=list(bm_a.edges), offset=0.0014 * hs, segments=2, affect='EDGES')
    bmesh.ops.recalc_face_normals(bm_a, faces=bm_a.faces)
    md_a = bpy.data.meshes.new("CapForeheadA")
    bm_a.to_mesh(md_a)
    bm_a.free()
    oa = bpy.data.objects.new("CapForeheadA", md_a)
    link_obj(oa)
    oa.data.materials.append(mat_white_trim)
    set_smooth(oa)
    hero.attach_rigid_to_bone(oa, "head")

    # Crisp Sculpted Layered Feathered Cheek Wings seated tightly on L & R helmet temples!
    temple_hw = hb["width"] * 0.505
    for sgn, sname in ((1.0, "L"), (-1.0, "R")):
        bm_w = bmesh.new()
        plumes = [
            (0.018,  0.022, 0.024, 0.088, 0.058, 0.015),
            (0.024,  0.010, 0.019, 0.084, 0.036, 0.013),
            (0.030, -0.001, 0.014, 0.074, 0.018, 0.011),
        ]
        for ry0, rz0, tx_fl, ty1, tz1, wz in plumes:
            p_r_top = Vector((sgn * (temple_hw - 0.004 * hs), hb["eye_y"] + ry0 * hs, hb["eye_z"] + (rz0 + wz * 0.5) * hs))
            p_r_bot = Vector((sgn * (temple_hw - 0.004 * hs), hb["eye_y"] + ry0 * hs, hb["eye_z"] + (rz0 - wz * 0.5) * hs))
            p_m_top = Vector((sgn * (temple_hw + tx_fl * 0.55 * hs), hb["eye_y"] + (ry0 + ty1) * 0.52 * hs, hb["eye_z"] + (rz0 + tz1 + wz * 0.45) * 0.52 * hs))
            p_m_bot = Vector((sgn * (temple_hw + tx_fl * 0.45 * hs), hb["eye_y"] + (ry0 + ty1) * 0.50 * hs, hb["eye_z"] + (rz0 + tz1 - wz * 0.55) * 0.48 * hs))
            p_tip   = Vector((sgn * (temple_hw + tx_fl * hs), hb["eye_y"] + ty1 * hs, hb["eye_z"] + tz1 * hs))
            v0 = bm_w.verts.new(p_r_bot)
            v1 = bm_w.verts.new(p_r_top)
            v2 = bm_w.verts.new(p_m_top)
            v3 = bm_w.verts.new(p_tip)
            v4 = bm_w.verts.new(p_m_bot)
            f1 = (v0, v1, v2, v4) if sgn > 0 else (v4, v2, v1, v0)
            f2 = (v4, v2, v3) if sgn > 0 else (v3, v2, v4)
            bm_w.faces.new(f1)
            bm_w.faces.new(f2)
        bmesh.ops.recalc_face_normals(bm_w, faces=bm_w.faces)
        md_w = bpy.data.meshes.new(f"CapWing_{sname}")
        bm_w.to_mesh(md_w)
        bm_w.free()
        wo = bpy.data.objects.new(f"CapWing_{sname}", md_w)
        link_obj(wo)
        wo.data.materials.append(mat_white_trim)
        sol = wo.modifiers.new("Solidify", 'SOLIDIFY')
        sol.thickness = 0.0055 * hs
        sol.offset = 0.0
        sol.use_even_offset = False
        apply_modifiers(wo)
        set_smooth(wo)
        hero.attach_rigid_to_bone(wo, "head")

    # 5. Conformed Tactical Brown Utility Belt + Metallic Buckle + Pouches
    hero.extract_shell(
        "CapBelt",
        lambda rx, ry, rz, fs: (0.942 <= rz <= 0.996) and (abs(rx) < 0.19),
        mat_brown,
        offset=0.008,
        thickness=0.012,
        smooth_iters=2,
    )
    ph, pt, _ = hero.get_bone_rest_info("pelvis")
    belt_z = ph.z + (pt.z - ph.z) * 0.92
    buckle = add_faceted_box(
        "CapBuckle",
        Vector((0.0, -0.132 * hs, belt_z)),
        (0.068 * hs, 0.024 * hs, 0.056 * hs),
        None,
        mat_silver,
        bevel=0.005,
    )
    hero.attach_rigid_to_bone(buckle, "pelvis")
    for ang_deg in (-58, -30, 30, 58, 152, -152):
        a = math.radians(ang_deg)
        px = math.sin(a) * 0.165 * hs
        py = -math.cos(a) * 0.128 * hs
        pouch = add_faceted_box(
            f"CapPouch_{ang_deg}",
            Vector((px, py, belt_z - 0.004 * hs)),
            (0.044 * hs, 0.032 * hs, 0.058 * hs),
            rot_deg(0, 0, -ang_deg),
            mat_brown,
            bevel=0.006,
        )
        hero.attach_rigid_to_bone(pouch, "pelvis")

    # 6. ICONIC CURVED VIBRANIUM SHIELD ON OUTER LEFT FOREARM ("farm.L") IN REST SPACE!
    #    GUARANTEED ZERO HAND/FOREARM CLIPPING: shield back sits strictly outside max_out + 0.022*hs!
    ff = hero.get_forearm_outer_frame("L")
    out_n = ff["out_normal"].normalized()
    f_axis = ff["axis"].normalized()
    ax_x = ff["side_axis"].normalized()
    ax_y = out_n.cross(ax_x).normalized()  # right-handed basis: ax_x x ax_y == out_n!
    sh_rot = Matrix((ax_x, ax_y, out_n)).transposed()

    sh_back_pos = ff["center"] + out_n * (ff["max_out"] + 0.022 * hs) + f_axis * (0.010 * hs)

    mat_sh_red   = make_pbr_mat("ShieldRed",   "#d61c29", metallic=0.62, roughness=0.19, coat=0.72, mobile_mat_type=1)
    mat_sh_white = make_pbr_mat("ShieldWhite", "#f2f6fb", metallic=0.58, roughness=0.18, coat=0.72, mobile_mat_type=1)
    mat_sh_blue  = make_pbr_mat("ShieldBlue",  "#16469e", metallic=0.66, roughness=0.19, coat=0.72, mobile_mat_type=1)
    mat_sh_back  = make_pbr_mat("ShieldBack",  "#8e99a8", metallic=0.82, roughness=0.28, coat=0.25, mobile_mat_type=1)

    r_max = 0.305 * hs
    dome_h = 0.052 * hs
    sh_thick = 0.016 * hs
    rings = [0.0, r_max * 0.415, r_max * 0.610, r_max * 0.805, r_max]
    band_mats = [mat_sh_blue, mat_sh_red, mat_sh_white, mat_sh_red]
    segs = 40

    def _finish_solid_shield_part(name, bm, mat):
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        vol = sum(
            f.verts[0].co.dot(f.verts[i].co.cross(f.verts[i + 1].co)) / 6.0
            for f in bm.faces
            for i in range(1, len(f.verts) - 1)
        )
        if vol < 0.0:
            bmesh.ops.reverse_faces(bm, faces=bm.faces)
        md = bpy.data.meshes.new(name)
        bm.to_mesh(md)
        bm.free()
        ob = bpy.data.objects.new(name, md)
        link_obj(ob)
        ob.data.materials.append(mat)
        set_smooth(ob)
        hero.attach_rigid_to_bone(ob, "farm.L")
        return ob

    # 6a. Watertight Solid Curved Brushed-Steel Backing Shell (concave inner face strictly -out_n toward forearm!)
    #     Sits cleanly from z_b to z_b + 0.48*sh_thick and inset inside the red outer rim (r = 0.985*r_max) -> ZERO Z-fighting!
    bm_bk = bmesh.new()
    bk_rings = [0.0, r_max * 0.415, r_max * 0.610, r_max * 0.805, r_max * 0.982]
    bk_f, bk_b = [], []
    bk_cf = bm_bk.verts.new(sh_back_pos + sh_rot @ Vector((0.0, 0.0, dome_h + sh_thick * 0.48)))
    bk_cb = bm_bk.verts.new(sh_back_pos + sh_rot @ Vector((0.0, 0.0, dome_h)))
    for ri in range(1, 5):
        rad = bk_rings[ri]
        zb = dome_h * (1.0 - (rad / r_max) ** 2)
        zf = zb + sh_thick * 0.48
        rf_row, rb_row = [], []
        for k in range(segs):
            a = 2.0 * math.pi * k / segs
            ca, sa = math.cos(a), math.sin(a)
            rf_row.append(bm_bk.verts.new(sh_back_pos + sh_rot @ Vector((ca * rad, sa * rad, zf))))
            rb_row.append(bm_bk.verts.new(sh_back_pos + sh_rot @ Vector((ca * rad, sa * rad, zb))))
        bk_f.append(rf_row)
        bk_b.append(rb_row)
    for k in range(segs):
        nk = (k + 1) % segs
        bm_bk.faces.new((bk_cf, bk_f[0][k], bk_f[0][nk]))
        bm_bk.faces.new((bk_cb, bk_b[0][nk], bk_b[0][k]))
    for bi in range(1, 4):
        for k in range(segs):
            nk = (k + 1) % segs
            bm_bk.faces.new((bk_f[bi - 1][k], bk_f[bi][k], bk_f[bi][nk], bk_f[bi - 1][nk]))
            bm_bk.faces.new((bk_b[bi - 1][nk], bk_b[bi][nk], bk_b[bi][k], bk_b[bi - 1][k]))
    for k in range(segs):
        nk = (k + 1) % segs
        bm_bk.faces.new((bk_f[3][k], bk_b[3][k], bk_b[3][nk], bk_f[3][nk]))
    _finish_solid_shield_part("CapShieldInnerBack", bm_bk, mat_sh_back)

    # 6b. 4 Closed Watertight Solid Concentric Front Enamel Bands (Blue, Red, White, Red + Outer Wrap Rim)!
    #     Every single band has sealed front, back, inner & outer walls -> positive signed volume, single material!
    for band_i in range(4):
        r_in, r_out = rings[band_i], rings[band_i + 1]
        bm_b = bmesh.new()
        v_in_f, v_out_f, v_in_b, v_out_b = [], [], [], []
        z_base_in = dome_h * (1.0 - (r_in / r_max) ** 2)
        z_base_out = dome_h * (1.0 - (r_out / r_max) ** 2)
        # Front bands occupy upper half [0.54..1.00]*sh_thick (0.06*sh_thick clear of steel backing -> zero Z-fight!);
        # Outer red band (band_i==3) wraps cleanly around the outer perimeter lip down to z_base_out!
        z_b_in = z_base_in + sh_thick * 0.54
        z_b_out = z_base_out + (0.0 if band_i == 3 else sh_thick * 0.54)
        z_f_in = z_base_in + sh_thick
        z_f_out = z_base_out + sh_thick
        for k in range(segs):
            a = 2.0 * math.pi * k / segs
            ca, sa = math.cos(a), math.sin(a)
            v_out_f.append(bm_b.verts.new(sh_back_pos + sh_rot @ Vector((ca * r_out, sa * r_out, z_f_out))))
            v_out_b.append(bm_b.verts.new(sh_back_pos + sh_rot @ Vector((ca * r_out, sa * r_out, z_b_out))))
            if r_in > 1e-5:
                v_in_f.append(bm_b.verts.new(sh_back_pos + sh_rot @ Vector((ca * r_in, sa * r_in, z_f_in))))
                v_in_b.append(bm_b.verts.new(sh_back_pos + sh_rot @ Vector((ca * r_in, sa * r_in, z_b_in))))
        if r_in <= 1e-5:
            cf = bm_b.verts.new(sh_back_pos + sh_rot @ Vector((0.0, 0.0, dome_h + sh_thick + 0.002 * hs)))
            cb = bm_b.verts.new(sh_back_pos + sh_rot @ Vector((0.0, 0.0, dome_h + sh_thick * 0.54)))
            for k in range(segs):
                nk = (k + 1) % segs
                bm_b.faces.new((cf, v_out_f[k], v_out_f[nk]))
                bm_b.faces.new((cb, v_out_b[nk], v_out_b[k]))
                bm_b.faces.new((v_out_f[k], v_out_b[k], v_out_b[nk], v_out_f[nk]))
        else:
            for k in range(segs):
                nk = (k + 1) % segs
                bm_b.faces.new((v_in_f[k], v_out_f[k], v_out_f[nk], v_in_f[nk]))
                bm_b.faces.new((v_in_b[nk], v_out_b[nk], v_out_b[k], v_in_b[k]))
                # Seal BOTH outer AND inner walls so every band is a closed watertight solid!
                bm_b.faces.new((v_out_f[k], v_out_b[k], v_out_b[nk], v_out_f[nk]))
                bm_b.faces.new((v_in_b[k], v_in_f[k], v_in_f[nk], v_in_b[nk]))
        _finish_solid_shield_part(f"CapShieldBand_{band_i}", bm_b, band_mats[band_i])

    # Raised Crisp 5-Point Metallic White Star centered on the Blue Dome (closed watertight solid)!
    bm_s = bmesh.new()
    st_pts_top = []
    st_pts_bot = []
    r_st_out = r_max * 0.375
    r_st_in  = r_max * 0.146
    for k in range(10):
        a = math.pi * 0.5 + k * math.pi / 5.0
        rad = r_st_out if k % 2 == 0 else r_st_in
        z_surf = dome_h * (1.0 - (rad / r_max) ** 2) + sh_thick
        st_pts_bot.append(bm_s.verts.new(sh_back_pos + sh_rot @ Vector((math.cos(a) * rad, math.sin(a) * rad, z_surf - 0.002 * hs))))
        st_pts_top.append(bm_s.verts.new(sh_back_pos + sh_rot @ Vector((math.cos(a) * rad * 0.96, math.sin(a) * rad * 0.96, z_surf + 0.0045 * hs))))
    center_s = bm_s.verts.new(sh_back_pos + sh_rot @ Vector((0.0, 0.0, dome_h + sh_thick + 0.010 * hs)))
    center_s_bot = bm_s.verts.new(sh_back_pos + sh_rot @ Vector((0.0, 0.0, dome_h + sh_thick - 0.002 * hs)))
    for k in range(10):
        nk = (k + 1) % 10
        bm_s.faces.new((center_s, st_pts_top[k], st_pts_top[nk]))
        bm_s.faces.new((st_pts_bot[k], st_pts_bot[nk], st_pts_top[nk], st_pts_top[k]))
        bm_s.faces.new((center_s_bot, st_pts_bot[nk], st_pts_bot[k]))
    _finish_solid_shield_part("CapShieldStar", bm_s, mat_sh_white)

    # TWO Sculpted Brown Leather Interior Arm Straps + Metal D-Brackets wrapping from Shield Back around Left Forearm!
    arm_r = max(0.044 * hs, ff["max_out"] * 0.88)
    for si, along_off in enumerate((-0.072 * hs, 0.068 * hs)):
        bm_st = bmesh.new()
        strap_w = 0.026 * hs
        strap_thick = 0.007 * hs
        n_arc = 16
        loop_c = ff["center"] + f_axis * along_off
        z_shield_anchor = (sh_back_pos - loop_c).dot(out_n) + dome_h * 0.72
        pts_in = []
        pts_out = []
        for k in range(n_arc + 1):
            t = k / float(n_arc)
            ang = math.radians(-105.0 + 210.0 * t)
            ca, sa = math.cos(ang), math.sin(ang)
            if k == 0 or k == n_arc:
                sgn_s = -1.0 if k == 0 else 1.0
                r_out_pt = loop_c + ax_x * (sgn_s * (arm_r + 0.018 * hs)) + out_n * (z_shield_anchor + 0.006 * hs)
                r_in_pt  = loop_c + ax_x * (sgn_s * (arm_r + 0.011 * hs)) + out_n * (z_shield_anchor + 0.006 * hs)
            else:
                rad_x = arm_r + 0.012 * hs
                rad_n = arm_r + 0.008 * hs
                blend = abs(t - 0.5) * 2.0
                off_n = -ca * rad_n + (blend ** 2.2) * (z_shield_anchor * 0.65)
                off_x = sa * rad_x
                base_p = loop_c + ax_x * off_x + out_n * off_n
                n_dir = (ax_x * sa - out_n * ca).normalized()
                r_in_pt = base_p
                r_out_pt = base_p + n_dir * strap_thick
            pts_in.append((r_in_pt - f_axis * (strap_w * 0.5), r_in_pt + f_axis * (strap_w * 0.5)))
            pts_out.append((r_out_pt - f_axis * (strap_w * 0.5), r_out_pt + f_axis * (strap_w * 0.5)))

        rings_s = []
        for (il, ir), (ol, or_) in zip(pts_in, pts_out):
            rings_s.append((
                bm_st.verts.new(il),
                bm_st.verts.new(ir),
                bm_st.verts.new(or_),
                bm_st.verts.new(ol),
            ))
        for k in range(len(rings_s) - 1):
            a, b = rings_s[k], rings_s[k + 1]
            for j in range(4):
                nj = (j + 1) % 4
                bm_st.faces.new((a[j], a[nj], b[nj], b[j]))
        bm_st.faces.new(list(reversed(rings_s[0])))
        bm_st.faces.new(rings_s[-1])
        bmesh.ops.recalc_face_normals(bm_st, faces=bm_st.faces)
        md_st = bpy.data.meshes.new(f"CapShieldStrap_{si}")
        bm_st.to_mesh(md_st)
        bm_st.free()
        o_st = bpy.data.objects.new(f"CapShieldStrap_{si}", md_st)
        link_obj(o_st)
        o_st.data.materials.append(mat_strap_lth)
        set_smooth(o_st)
        hero.attach_rigid_to_bone(o_st, "farm.L")

        for sgn_s in (-1.0, 1.0):
            clasp_p = loop_c + ax_x * (sgn_s * (arm_r + 0.015 * hs)) + out_n * (z_shield_anchor - 0.002 * hs)
            clasp = add_faceted_box(
                f"CapShieldClasp_{si}_{int(sgn_s)}",
                clasp_p,
                (0.016 * hs, 0.032 * hs, 0.012 * hs),
                sh_rot,
                mat_silver,
                bevel=0.002,
            )
            hero.attach_rigid_to_bone(clasp, "farm.L")

    # 7. DYNAMIC DEEP LUNGING COMBAT STRIDE + UPRIGHT SHIELD-GUARD & HAYMAKER POSE (2-Bone IK!)
    pose_angles = {
        "pelvis": (-10, -18, 0),
        "spine":  (-8, -14, 0),
        "chest":  (-6, -12, 0),
        "neck":   (8, 16, 0),
        "head":   (12, 26, 0),  # Fierce heroic gaze forward over his Vibranium Shield!
    }
    ik_targets = {
        "leg.L": {
            "target": (0.21 * hs, -0.27 * hs, 0.09 * hs),
            "pole":   (0.38 * hs, -0.78 * hs, 0.46 * hs),
        },
        "leg.R": {
            "target": (-0.22 * hs, 0.23 * hs, 0.09 * hs),
            "pole":   (-0.48 * hs, -0.34 * hs, 0.44 * hs),
        },
        "arm.L": {
            # Left forearm angled slightly upward-forward in classic Captain America shield guard,
            # displaying the iconic Vibranium star boldly Front-3/4 without blocking his face or chest star!
            "target": (0.26 * hs, -0.46 * hs, 1.12 * hs),
            "pole":   (0.64 * hs, -0.02 * hs, 0.85 * hs),
        },
        "arm.R": {
            # Right fist coiled tightly in a heroic ~95-deg boxer's haymaker tucked close to his flank!
            "target": (-0.35 * hs, 0.04 * hs, 1.00 * hs),
            "pole":   (-0.54 * hs, 0.44 * hs, 0.84 * hs),
        },
    }
    bones = hero.pose_and_finalize(
        pose_angles=pose_angles,
        target_scale=0.88,
        floor_z=0.058,
        pelvis_offset=(0.0, 0.0, -0.18 * hs),
        ik_targets=ik_targets,
        level_feet=("L", "R"),
        hand_twists={"L": -52.0, "R": 12.0},
    )

    # 8. Grounded Cracked Cobblestone + Scattered Battle Bricks Diorama Plinth!
    mat_stone   = make_pbr_mat("CapStone",     "#525d6d", roughness=0.80, coat=0.0, mobile_mat_type=0)
    mat_stone_d = make_pbr_mat("CapStoneDark", "#3a4350", roughness=0.86, coat=0.0, mobile_mat_type=0)
    mat_brick   = make_pbr_mat("CapBrick",     "#9e4334", roughness=0.78, coat=0.0, mobile_mat_type=0)

    fL = bones["foot.L"]["head"]
    fR = bones["foot.R"]["head"]
    req_r = max(0.35, math.hypot(fL.x, fL.y) + 0.12, math.hypot(fR.x, fR.y) + 0.12)
    base_r = min(0.40, req_r)
    hero.add_post_prop(_add_diorama_disc("CapBaseStone", base_r, 0.046, mat_stone_d, segs=24, z_base=0.0, bevel=0.005))

    cobble_specs = [
        ( 0.00,  0.00, 0.15, 0.14,   8),
        ( 0.21, -0.22, 0.21, 0.20, -18),
        (-0.22,  0.17, 0.21, 0.19,  18),
        (-0.18, -0.15, 0.15, 0.13,  22),
        ( 0.18,  0.16, 0.15, 0.13, -20),
        (-0.01, -0.24, 0.14, 0.11,   4),
        ( 0.01,  0.24, 0.14, 0.11,  -6),
    ]
    for ci, (cx, cy, sx, sy, rz) in enumerate(cobble_specs):
        hero.add_post_prop(add_faceted_box(
            f"CapCobble_{ci}",
            Vector((cx, cy, 0.048)),
            (sx, sy, 0.020),
            rot_deg(0, 0, rz),
            mat_stone,
            bevel=0.004,
        ))

    brick_specs = [
        (-0.20, -0.16, 0.071, (0.078, 0.044, 0.028), (4, -6, 26)),
        (-0.18, -0.27, 0.056, (0.064, 0.038, 0.022), (-3, 5, -18)),
        ( 0.20,  0.16, 0.071, (0.076, 0.042, 0.028), (5, 4, -34)),
        ( 0.14,  0.28, 0.056, (0.062, 0.036, 0.022), (-2, -4, 15)),
        (-0.01,  0.25, 0.069, (0.066, 0.040, 0.024), (3, 2, 42)),
    ]
    for bi, (bx, by, bz, dims, rxyz) in enumerate(brick_specs):
        if math.hypot(bx - fL.x, by - fL.y) < 0.12 or math.hypot(bx - fR.x, by - fR.y) < 0.12:
            continue
        hero.add_post_prop(add_faceted_box(
            f"CapBrick_{bi}",
            Vector((bx, by, bz)),
            dims,
            rot_deg(*rxyz),
            mat_brick,
            bevel=0.004,
        ))

    ground_scene_objects(hero.all_objs, 0.0)
    export_hero_dual("hero_captain_america", hero.all_objs, models_dir, mobile_dir, mobile_target_tris=7400)
    if audit_dir:
        render_hero_verification_sheet(
            "hero_captain_america",
            os.path.join(models_dir, "hero_captain_america.glb"),
            os.path.join(audit_dir, "hero_captain_america_audit.png"),
            os.path.join(models_dir, "clix_base.glb"),
        )


# ===========================================================================
# 2. SPIDER-MAN (Archetype: Agile — Iconic Deep Rooftop Parapet Crouch!)
# ===========================================================================
def build_hero_spiderman(models_dir, mobile_dir, audit_dir=None):
    hero = StudioHero(
        archetype="agile",
        height_mult=1.00,
        hand_styles={"L": "thwip", "R": "open"},
        expression={"style": "neutral", "brow": 0.0},
    )
    hs = hero.total_scale

    # 1. CRITICAL: Smooth human lips, nostrils, ears into sleek taut cloth mask + weld bare toes!
    hero.smooth_mask_face(smooth_mouth=True, smooth_nose=0.45, smooth_ears=True)
    hero.smooth_sock_feet()

    # Gently smooth protruding outer lip/mouth ridge into a sleek taut spandex mask curve
    # (uses smooth Gaussian Y-flattening on outer lip crest ONLY — keeps mouth seam 100% closed!)
    bm_sp = bmesh.new()
    bm_sp.from_mesh(hero.body.data)
    bm_sp.verts.ensure_lookup_table()
    lip_pts = [bm_sp.verts[vi].co for vi in range(len(bm_sp.verts)) if (hero.vert_fs[vi] & FS_LIPS)]
    if lip_pts:
        lip_min_y = min(p.y for p in lip_pts)
        lip_mid_z = sum(p.z for p in lip_pts) / len(lip_pts)
        # Smooth outer lip & philtrum protrusion cleanly back into taut cloth mask contour
        for vi in range(len(bm_sp.verts)):
            v = bm_sp.verts[vi]
            rc = hero.rest_coords[vi]
            if (hero.vert_fs[vi] & FS_HEAD_ALL) and (v.co.y < lip_min_y + 0.012 * hs):
                wx = math.exp(-(rc.x / 0.026) ** 2)
                wz = math.exp(-((rc.z - 1.508) / 0.014) ** 2)
                w = wx * wz
                if w > 0.05:
                    # Tuck protruding outer lip ridge gently inward along +Y for sleek cloth mask!
                    v.co.y += 0.0048 * hs * w
        # Gentle 6-iteration smooth on outer-only mouth/chin surface (never pulls inner mouth bag open!)
        outer_mouth_vs = [
            bm_sp.verts[vi] for vi in range(len(bm_sp.verts))
            if (hero.vert_fs[vi] & FS_HEAD_ALL)
            and abs(hero.rest_coords[vi].x) < 0.036
            and 1.482 < hero.rest_coords[vi].z < 1.530
            and bm_sp.verts[vi].co.y < lip_min_y + 0.010 * hs
        ]
        if outer_mouth_vs:
            for _ in range(6):
                bmesh.ops.smooth_vert(bm_sp, verts=outer_mouth_vs, factor=0.45, use_axis_x=False, use_axis_y=True, use_axis_z=False)
    bm_sp.normal_update()
    bm_sp.to_mesh(hero.body.data)
    bm_sp.free()
    hero.body.data.update()

    # Build sleek, form-fitting MATTE crimson spandex athletic footies enclosing bare toes 100%,
    # with SMOOTH ANATOMICAL ANKLE WEIGHT-BLENDING between shin.{side} and foot.{side}
    # (ZERO ankle step/notch in deep crouches AND ZERO bare toes!)
    mat_spidey_sock = make_pbr_mat("SpideySockFoot", "#d41b27", metallic=0.0, roughness=0.74, coat=0.0, specular=0.22, mobile_mat_type=0)
    mat_spidey_sole = make_pbr_mat("SpideyFootSole", "#1b1f29", metallic=0.02, roughness=0.82, coat=0.0, specular=0.20, mobile_mat_type=0)
    me_sp = hero.body.data
    for side, sgn, foot_fs, toe_fs in (("L", 1.0, FS_FOOT_L_BASE, FS_TOES_L), ("R", -1.0, FS_FOOT_R_BASE, FS_TOES_R)):
        f_pts = [
            v.co for vi, v in enumerate(me_sp.vertices)
            if (foot_fs in hero.vert_fs[vi]) or (hero.vert_fs[vi] & toe_fs)
        ]
        if not f_pts:
            continue
        min_z = min(p.z for p in f_pts)
        ank_h, foot_t, _ = hero.get_bone_rest_info(f"foot.{side}")
        fwd = Vector((foot_t.x - ank_h.x, foot_t.y - ank_h.y, 0.0))
        if fwd.length < 1e-4:
            fwd = Vector((sgn * 0.14, -0.99, 0.0))
        fwd.normalize()
        right = Vector((fwd.y, -fwd.x, 0.0)).normalized()
        heel_c = Vector((ank_h.x, ank_h.y, min_z))
        projs = [(p - heel_c).dot(fwd) for p in f_pts]
        p_heel = min(projs) - 0.004 * hs
        p_toe  = max(projs) + 0.008 * hs
        lats = [(p - heel_c).dot(right) for p in f_pts]
        lat_mid = (min(lats) + max(lats)) * 0.5
        lat_hw = (max(lats) - min(lats)) * 0.49

        # Sleek low-profile spandex athletic footie tapering seamlessly into ankle/calf (ZERO bulky boot notch!)
        stations = [
            (0.02, 0.66, 0.118, 0.010),
            (0.18, 0.80, 0.115, 0.007),
            (0.38, 0.85, 0.088, 0.008),
            (0.58, 0.92, 0.062, 0.007),
            (0.78, 0.88, 0.044, 0.007),
            (0.92, 0.70, 0.033, 0.008),
            (1.00, 0.35, 0.022, 0.010),
        ]
        bm_f = bmesh.new()
        segs_f = 16
        rings_f = []
        for t, hwm, tz, bz in stations:
            dist = p_heel + (p_toe - p_heel) * t
            hw_s = lat_hw * hwm
            z_lo = min_z + bz * hs
            z_hi = min_z + tz * hs
            zh = (z_hi - z_lo) * 0.5
            ring = []
            for k in range(segs_f):
                ang = 2.0 * math.pi * k / segs_f
                ca, sa = math.cos(ang), math.sin(ang)
                if sa < 0:
                    zz = z_lo + zh * (1.0 + sa * 0.92) * 0.25
                else:
                    zz = z_lo + zh * (0.25 + 1.75 * (sa ** 0.84))
                pos = heel_c + fwd * dist + right * (lat_mid + ca * hw_s)
                pos.z = zz
                ring.append(bm_f.verts.new(pos))
            rings_f.append(ring)
        for ri in range(len(rings_f) - 1):
            ra, rb = rings_f[ri], rings_f[ri + 1]
            for k in range(segs_f):
                nk = (k + 1) % segs_f
                bm_f.faces.new((ra[k], ra[nk], rb[nk], rb[k]))
        bm_f.faces.new(list(reversed(rings_f[0])))
        toe_tip = bm_f.verts.new(heel_c + fwd * (p_toe + 0.008 * hs) + right * lat_mid + Vector((0, 0, min_z + 0.017 * hs)))
        for k in range(segs_f):
            nk = (k + 1) % segs_f
            bm_f.faces.new((rings_f[-1][k], rings_f[-1][nk], toe_tip))
        bmesh.ops.recalc_face_normals(bm_f, faces=bm_f.faces)
        md_f = bpy.data.meshes.new(f"SpideySockFoot_{side}")
        bm_f.to_mesh(md_f)
        bm_f.free()
        of = bpy.data.objects.new(f"SpideySockFoot_{side}", md_f)
        link_obj(of)
        of.data.materials.append(mat_spidey_sock)
        set_smooth(of)

        # Smooth anatomical ankle weight blending (foot.{side} + shin.{side}) so the ankle collar
        # bends seamlessly with the lower calf in deep crouches (ZERO broken ankle notch!)
        vg_foot = of.vertex_groups.new(name=f"foot.{side}")
        vg_shin = of.vertex_groups.new(name=f"shin.{side}")
        z_blend_lo = ank_h.z - 0.005 * hs
        z_blend_hi = ank_h.z + 0.048 * hs
        for vi, v in enumerate(of.data.vertices):
            proj_along = (v.co - heel_c).dot(fwd)
            t_along = (proj_along - p_heel) / max(1e-4, p_toe - p_heel)
            if v.co.z <= z_blend_lo or t_along > 0.45:
                w_sh = 0.0
            else:
                tz_w = max(0.0, min(1.0, (v.co.z - z_blend_lo) / max(1e-4, z_blend_hi - z_blend_lo)))
                tl_w = max(0.0, min(1.0, (0.45 - t_along) / 0.30))
                w_sh = (tz_w * tz_w * (3.0 - 2.0 * tz_w)) * tl_w * 0.82
            vg_foot.add([vi], 1.0 - w_sh, 'REPLACE')
            if w_sh > 1e-4:
                vg_shin.add([vi], w_sh, 'REPLACE')
        mod_a = of.modifiers.new("Armature", 'ARMATURE')
        mod_a.object = hero.arm
        mod_a.use_deform_preserve_volume = True
        hero.extra_objs.append(of)

        # Thin flexible dark grip sole strictly under bottom of athletic footie
        bm_sl = bmesh.new()
        s_rings = []
        for t, hwm, _, _ in stations:
            dist = p_heel + (p_toe - p_heel) * t
            hw_s = lat_hw * hwm * 0.98
            arch_lift = 0.003 * hs if (0.26 < t < 0.44) else 0.0
            p_l = heel_c + fwd * dist + right * (lat_mid - hw_s)
            p_r = heel_c + fwd * dist + right * (lat_mid + hw_s)
            s_rings.append((
                bm_sl.verts.new(Vector((p_l.x, p_l.y, min_z + arch_lift))),
                bm_sl.verts.new(Vector((p_r.x, p_r.y, min_z + arch_lift))),
                bm_sl.verts.new(Vector((p_r.x, p_r.y, min_z + 0.010 * hs))),
                bm_sl.verts.new(Vector((p_l.x, p_l.y, min_z + 0.010 * hs))),
            ))
        for ri in range(len(s_rings) - 1):
            a, b = s_rings[ri], s_rings[ri + 1]
            for k in range(4):
                nk = (k + 1) % 4
                bm_sl.faces.new((a[k], a[nk], b[nk], b[k]))
        bm_sl.faces.new(list(reversed(s_rings[0])))
        bm_sl.faces.new(s_rings[-1])
        bmesh.ops.recalc_face_normals(bm_sl, faces=bm_sl.faces)
        md_sl = bpy.data.meshes.new(f"SpideyFootSole_{side}")
        bm_sl.to_mesh(md_sl)
        bm_sl.free()
        osl = bpy.data.objects.new(f"SpideyFootSole_{side}", md_sl)
        link_obj(osl)
        osl.data.materials.append(mat_spidey_sole)
        set_smooth(osl)
        hero.attach_rigid_to_bone(osl, f"foot.{side}")

        # Tuck bare Studio toes strictly inside sleek crimson footie so ZERO toes EVER peek out!
        center_f = heel_c + fwd * ((p_heel + p_toe) * 0.42) + right * lat_mid + Vector((0, 0, min_z + 0.026 * hs))
        for vi, v in enumerate(me_sp.vertices):
            if (foot_fs in hero.vert_fs[vi]) or (hero.vert_fs[vi] & toe_fs):
                v.co = v.co.lerp(center_f, 0.58)
    me_sp.update()

    c_red   = hex_rgb01("#db1c28")
    c_blue  = hex_rgb01("#14429a")
    c_black = hex_rgb01("#0b0d12")

    def paint_spidey(X, Y, Z, NY, FS):
        rgb = np.empty(X.shape + (3,), dtype=np.float32)
        rgb[:] = c_blue

        is_head = np.isin(FS, list(FS_HEAD_ALL))
        torso_center_w = 0.044 + 0.122 * np.clip((Z - 0.94) / 0.36, 0.0, 1.0)
        red_chest = (Z >= 0.945) & (Z <= 1.44) & (np.abs(X) < torso_center_w)
        belt_z = 0.960 - 0.048 * np.clip(1.0 - np.abs(X) / 0.13, 0.0, 1.0) * (Y < 0.01)
        red_belt = (np.abs(Z - belt_z) < 0.022) & (np.abs(X) < 0.175)
        is_arm = np.isin(FS, [11, 12, 20, 21])
        red_shoulders = is_arm & (Z > 1.245)
        red_outer_arm = is_arm & (np.abs(X) > 0.22 + (1.28 - Z) * 0.34) & (Z > 0.96)
        red_gloves = np.isin(FS, list(FS_HAND_L_ALL | FS_HAND_R_ALL)) | (np.isin(FS, [11, 12]) & (Z < 0.975))
        red_boots = (Z < 0.355)

        red_mask = is_head | red_chest | red_belt | red_shoulders | red_outer_arm | red_gloves | red_boots
        rgb[red_mask] = c_red

        border_torso = (Z > 0.96) & (Z < 1.34) & (np.abs(np.abs(X) - torso_center_w) < 0.0055)
        rgb[border_torso] = c_black

        # Crisp Spiderweb Lines on Mask (centered neatly at nose bridge between eyes!)
        hx = X
        hz = Z - 1.568
        hr = np.hypot(hx, hz)
        hang = np.arctan2(hz, hx)
        head_web_r = (np.abs(np.sin(hang * 6.0)) < 0.062) & (hr > 0.015)
        head_web_c = np.abs(np.sin(hr * 92.0)) < 0.072
        rgb[is_head & (head_web_r | head_web_c)] = c_black

        tx = X
        tz = Z - 1.255
        tr = np.hypot(tx, tz)
        tang = np.arctan2(tz, tx)
        torso_web = (np.abs(np.sin(tang * 7.0)) < 0.056) | (np.abs(np.sin(tr * 68.0)) < 0.066)
        rgb[(red_chest | red_shoulders) & (~is_head) & torso_web] = c_black

        limb_web = (np.abs(np.sin(Z * 86.0)) < 0.068) | (np.abs(np.sin(np.arctan2(Y, X) * 6.0)) < 0.060)
        rgb[(red_boots | red_gloves) & limb_web] = c_black

        # Iconic Black Chest Spider centered on sternum (Z=1.245, front)
        fc = (Y < -0.06) & (NY < -0.15) & (Z > 1.15) & (Z < 1.34)
        sx = np.abs(X)
        sz = Z - 1.245
        sp_body = (
            ((sx / 0.0125) ** 2 + ((sz + 0.015) / 0.024) ** 2 < 1.0)
            | ((sx / 0.010) ** 2 + ((sz - 0.014) / 0.014) ** 2 < 1.0)
        )
        sp_legs = np.zeros_like(sp_body)
        for z_off, slope in [(0.022, 0.88), (0.008, 0.36), (-0.008, -0.36), (-0.024, -0.88)]:
            leg_z = z_off + slope * np.maximum(0.0, sx - 0.010)
            sp_legs |= (sx > 0.008) & (sx < 0.060) & (np.abs(sz - leg_z) < 0.0038)
        rgb[fc & (sp_body | sp_legs)] = c_black

        # Iconic Round Crimson Spider WITH 8 Curved Legs on Royal Blue Upper Back!
        bc = (Y > 0.04) & (NY > 0.15) & (Z > 1.16) & (Z < 1.39)
        bsx = np.abs(X)
        bsz = Z - 1.275
        bsp_body = (
            ((bsx / 0.023) ** 2 + ((bsz + 0.014) / 0.030) ** 2 < 1.0)
            | ((bsx / 0.014) ** 2 + ((bsz - 0.019) / 0.016) ** 2 < 1.0)
        )
        bsp_legs = np.zeros_like(bsp_body)
        for z_off, slope, max_x in [(0.022, 0.72, 0.068), (0.007, 0.25, 0.074), (-0.009, -0.28, 0.074), (-0.026, -0.78, 0.066)]:
            leg_z = z_off + slope * np.maximum(0.0, bsx - 0.018)
            bsp_legs |= (bsx > 0.014) & (bsx < max_x) & (np.abs(bsz - leg_z) < 0.0054)
        rgb[bc & (bsp_body | bsp_legs)] = c_red

        return rgb

    hero.paint_body_uv_texture("hero_spiderman", paint_spidey, res=1024, roughness=0.74, coat=0.0)

    # Tuck internal eyeballs cleanly inside head behind opaque sculpted white mask lenses
    hb = hero.get_head_bounds()
    hc = hb["center"]
    mat_mask_in = make_pbr_mat("SpideyEyeInner", "#090b10", roughness=0.35, mobile_mat_type=0)
    eye_centers = {}
    for sname, eo in (("L", hero.eye_l), ("R", hero.eye_r)):
        pts_e = [v.co.copy() for v in eo.data.vertices]
        eye_centers[sname] = sum(pts_e, Vector()) / len(pts_e)
        eo.data.materials.clear()
        eo.data.materials.append(mat_mask_in)
        # Shrink eyeballs slightly back inside socket so they NEVER clip through mask eyelids
        for v in eo.data.vertices:
            v.co = v.co.lerp(hc, 0.35)
        eo.data.update()

    # 2. Bold Expressive Iconic Todd McFarlane / Classic Comic Spider-Man Curved White Lenses + Thick Black Rims!
    mat_lens_w = make_pbr_mat(
        "SpideyLensWhite", "#fafcff", metallic=0.02, roughness=0.10, coat=0.90,
        emission_hex="#ffffff", emission_strength=0.22, mobile_mat_type=0,
    )
    mat_lens_b = make_pbr_mat("SpideyLensRim", "#05070b", metallic=0.04, roughness=0.18, coat=0.62, mobile_mat_type=0)

    # Dramatic expressive high-arch comic Spider-Man teardrop lenses (bold, wide, unmistakable!)
    outline = [
        (-0.025, -0.010),  # sharp inner nose-bridge point
        (-0.015,  0.004),  # inner ascending brow curve
        (-0.002,  0.016),  # upper-inner arch
        ( 0.013,  0.025),  # dramatic high outer brow sweep
        ( 0.027,  0.027),  # iconic McFarlane upper apex!
        ( 0.036,  0.016),  # outer temple corner
        ( 0.033,  0.001),  # outer cheek sweep
        ( 0.024, -0.012),  # lower outer curve
        ( 0.011, -0.019),  # full expressive lower rim
        (-0.004, -0.019),  # bottom inner curve
        (-0.016, -0.016),  # taper back to nose bridge
    ]
    for sgn, sname in ((1.0, "L"), (-1.0, "R")):
        e_c = eye_centers[sname]
        # Seat lenses cleanly proud of the smoothed red mask surface (ZERO red brow poke-through!)
        eye_c = e_c + Vector((sgn * 0.001 * hs, -0.0185 * hs, 0.003 * hs))
        for layer, scale_xy, depth_off, thick_m, mat_l in [
            ("Rim",   1.52, 0.000,  0.0064, mat_lens_b),
            ("White", 1.20, 0.0052, 0.0046, mat_lens_w),
        ]:
            bm_l = bmesh.new()
            vs = []
            for ox, oz in outline:
                lx = sgn * ox * scale_xy * hs
                lz = oz * scale_xy * hs
                # Wrap cleanly back along curved temples without dipping into the brow!
                curve_y = (ox * ox * 24.0 + max(0.0, ox) * 0.14 + oz * oz * 11.0) * hs
                vs.append(bm_l.verts.new(eye_c + Vector((lx, -depth_off * hs + curve_y, lz))))
            c_v = bm_l.verts.new(eye_c + Vector((sgn * 0.002 * hs, -(depth_off + 0.0048) * hs, 0.002 * hs)))
            for k in range(len(vs)):
                nk = (k + 1) % len(vs)
                bm_l.faces.new((c_v, vs[k], vs[nk]) if sgn > 0 else (c_v, vs[nk], vs[k]))
            bmesh.ops.recalc_face_normals(bm_l, faces=bm_l.faces)
            md_l = bpy.data.meshes.new(f"SpideyEye_{layer}_{sname}")
            bm_l.to_mesh(md_l)
            bm_l.free()
            ol = bpy.data.objects.new(f"SpideyEye_{layer}_{sname}", md_l)
            link_obj(ol)
            ol.data.materials.append(mat_l)
            sol = ol.modifiers.new("Solidify", 'SOLIDIFY')
            sol.thickness = thick_m * hs
            sol.offset = 0.0
            sol.use_even_offset = False
            apply_modifiers(ol)
            set_smooth(ol)
            hero.attach_rigid_to_bone(ol, "head")

    # Sleek Metallic Silver Web-Shooter Cuffs at Wrists
    mat_web_cuff = make_pbr_mat("SpideyWebCuff", "#cbd5e1", metallic=0.78, roughness=0.22, mobile_mat_type=1)
    hero.extract_shell(
        "SpideyWebShooters",
        lambda rx, ry, rz, fs: (fs in (11, 12)) and (0.884 <= rz <= 0.908),
        mat_web_cuff,
        offset=0.004,
        thickness=0.0045,
        smooth_iters=1,
    )

    # 3. DEEP ICONIC SPIDER-MAN ACROBATIC ROOFTOP PERCH POSE (2-Bone IK!)
    pose_angles = {
        "pelvis": (-32, 14, 0),
        "spine":  (-18, 10, 0),
        "chest":  (-12, 10, 0),
        "neck":   (22, -12, 0),
        "head":   (32, -22, 0),  # Head tilted UP staring intensely straight forward!
    }
    ik_targets = {
        "leg.L": {
            # Perched dynamically on the brick rooftop parapet — knee angled cleanly outward-forward
            # so Back view stays clean without folding up behind his shoulder blade!
            "target": (0.24 * hs, -0.17 * hs, 0.28 * hs),
            "pole":   (0.56 * hs, -0.66 * hs, 0.50 * hs),
        },
        "leg.R": {
            # Braced wide & low on the roof slab with clean unbroken knee->shin->ankle->foot line!
            "target": (-0.25 * hs, 0.10 * hs, 0.09 * hs),
            "pole":   (-0.46 * hs, -0.56 * hs, 0.44 * hs),
        },
        "arm.R": {
            # Planted DOWN onto the front-right rooftop stone ledge with flat clinging spider palm!
            "target":     (-0.20 * hs, -0.29 * hs, 0.30 * hs),
            "pole":       (-0.56 * hs,  0.14 * hs, 0.72 * hs),
            "hand_euler": (76.0, 0.0, 0.0),
        },
        "arm.L": {
            # Swept BOLDLY FORWARD & OUTWARD shooting a dramatic THWIP web line cleanly inside camera frame!
            "target":     (0.32 * hs, -0.46 * hs, 0.76 * hs),
            "pole":       (0.60 * hs, -0.06 * hs, 0.84 * hs),
            "hand_euler": (24.0, 0.0, 0.0),
        },
    }
    bones = hero.pose_and_finalize(
        pose_angles=pose_angles,
        target_scale=0.90,
        floor_z=0.056,
        pelvis_offset=(0.0, 0.02 * hs, -0.41 * hs),
        ik_targets=ik_targets,
        level_feet=("L", "R"),
        hand_twists={"L": -12.0, "R": 8.0},
    )

    # 4. COHESIVE ARCHITECTURAL NYC BRICK ROOFTOP CORNER PARAPET & LIMESTONE CORNICE DIORAMA!
    #    Measures exact posed bottom Z & XY of Left Sock-Foot, Right Sock-Foot, and Planted Right Palm!
    fb_L = hero.get_posed_mesh_bounds(lambda nm: nm in ("SpideySockFoot_L", "SpideyFootSole_L"))
    fb_R = hero.get_posed_mesh_bounds(lambda nm: nm in ("SpideySockFoot_R", "SpideyFootSole_R"))
    hb_R = _measure_body_fs_bounds(hero, FS_HAND_R_ALL)

    mat_conc    = make_pbr_mat("SpideyConcrete",  "#566170", roughness=0.84, coat=0.0, mobile_mat_type=0)
    mat_tar     = make_pbr_mat("SpideyRoofTar",   "#3c4450", roughness=0.88, coat=0.0, mobile_mat_type=0)
    mat_limest  = make_pbr_mat("SpideyLimestone", "#989fa9", roughness=0.76, coat=0.0, mobile_mat_type=0)
    mat_brick   = make_pbr_mat("SpideyBrick",     "#9a3f30", roughness=0.78, coat=0.0, mobile_mat_type=0)
    mat_brick_d = make_pbr_mat("SpideyBrickDark", "#722b20", roughness=0.84, coat=0.0, mobile_mat_type=0)
    mat_vent    = make_pbr_mat("SpideyRoofMetal", "#374151", metallic=0.62, roughness=0.42, mobile_mat_type=1)

    # Main NYC concrete/tar rooftop base slab directly underneath his braced Right Foot!
    roof_top_z = fb_R["min"].z
    slab_top_z = max(0.032, roof_top_z - 0.012)
    hero.add_post_prop(_add_diorama_disc("SpideyRoofSlab", 0.37, slab_top_z, mat_conc, segs=20, z_base=0.0, bevel=0.005))
    hero.add_post_prop(_add_diorama_disc("SpideyRoofTarPad", 0.35, (roof_top_z - slab_top_z) + 0.002, mat_tar, segs=18, z_base=slab_top_z - 0.002, bevel=0.003))

    # Build a UNIFIED stepped L-shaped NYC rooftop corner parapet connecting Left Perch -> Front-Right Stone Ledge!
    l_top_z = fb_L["min"].z + 0.004
    l_h = max(0.08, l_top_z - roof_top_z)
    l_cx = fb_L["center"].x + 0.012
    l_cy = fb_L["center"].y + 0.004
    cap_h = 0.036
    brick_h = max(0.04, l_h - cap_h)
    brick_bot_z = slab_top_z - 0.002
    brick_full_h = (roof_top_z + brick_h) - brick_bot_z

    # Corner Brick Pier under Left Perched Foot
    hero.add_post_prop(add_faceted_box(
        "SpideyParapetPier_L",
        Vector((l_cx, l_cy, brick_bot_z + brick_full_h * 0.5)),
        (0.22, 0.24, brick_full_h),
        rot_deg(0, 0, -8),
        mat_brick,
        bevel=0.005,
    ))
    # Architectural limestone cornice band + coping capstone under Left Foot
    hero.add_post_prop(add_faceted_box(
        "SpideyParapetCornice_L",
        Vector((l_cx, l_cy, l_top_z - cap_h - 0.011)),
        (0.238, 0.258, 0.020),
        rot_deg(0, 0, -8),
        mat_limest,
        bevel=0.004,
    ))
    hero.add_post_prop(add_faceted_box(
        "SpideyParapetCap_L",
        Vector((l_cx, l_cy, l_top_z - cap_h * 0.5)),
        (0.255, 0.275, cap_h),
        rot_deg(0, 0, -8),
        mat_limest,
        bevel=0.006,
    ))

    # Front-Right Stepped Rooftop Parapet Ledge directly under Planted Right Hand!
    r_top_z = hb_R["min"].z + 0.005
    r_h = max(0.06, r_top_z - roof_top_z)
    r_cx = hb_R["center"].x - 0.004
    r_cy = hb_R["center"].y - 0.004
    r_cap_h = 0.032
    r_brick_h = max(0.03, r_h - r_cap_h)
    r_brick_full_h = (roof_top_z + r_brick_h) - brick_bot_z
    hero.add_post_prop(add_faceted_box(
        "SpideyParapetPier_R",
        Vector((r_cx, r_cy, brick_bot_z + r_brick_full_h * 0.5)),
        (0.19, 0.18, r_brick_full_h),
        rot_deg(0, 0, 8),
        mat_brick,
        bevel=0.005,
    ))
    hero.add_post_prop(add_faceted_box(
        "SpideyParapetCap_R",
        Vector((r_cx, r_cy, r_top_z - r_cap_h * 0.5)),
        (0.215, 0.205, r_cap_h),
        rot_deg(0, 0, 8),
        mat_limest,
        bevel=0.006,
    ))

    # Continuous Front-Edge Brick Parapet Curtain Wall bridging Left Pier & Front-Right Ledge into ONE cohesive corner!
    bridge_h = min(r_h, l_h) * 0.72
    bridge_full_h = (roof_top_z + bridge_h) - brick_bot_z
    b_p0 = Vector((l_cx - 0.04, l_cy - 0.05, 0.0))
    b_p1 = Vector((r_cx + 0.04, r_cy - 0.02, 0.0))
    b_mid = (b_p0 + b_p1) * 0.5
    b_vec = b_p1 - b_p0
    b_yaw = math.degrees(math.atan2(b_vec.y, b_vec.x))
    hero.add_post_prop(add_faceted_box(
        "SpideyFrontBridgeBrick",
        Vector((b_mid.x, b_mid.y, brick_bot_z + bridge_full_h * 0.5)),
        (b_vec.length + 0.06, 0.11, bridge_full_h),
        rot_deg(0, 0, b_yaw),
        mat_brick_d,
        bevel=0.004,
    ))
    hero.add_post_prop(add_faceted_box(
        "SpideyFrontBridgeCap",
        Vector((b_mid.x, b_mid.y, roof_top_z + bridge_h + 0.011)),
        (b_vec.length + 0.08, 0.13, 0.022),
        rot_deg(0, 0, b_yaw),
        mat_limest,
        bevel=0.004,
    ))

    # Subtle recessed brick mortar courses across Left Pier
    n_courses = max(2, int(brick_h / 0.048))
    for ci in range(n_courses):
        cz = roof_top_z + (ci + 0.5) * (brick_h / n_courses)
        hero.add_post_prop(add_faceted_box(
            f"SpideyParapetCourse_L_{ci}",
            Vector((l_cx, l_cy, cz)),
            (0.226, 0.246, 0.008),
            rot_deg(0, 0, -8),
            mat_brick_d,
            bevel=0.002,
        ))

    # Low roof parapet curbing along rear-left side + compact roof vent pipe (keeps Right Foot 100% clear!)
    rear_curb_full_h = (roof_top_z + 0.096) - brick_bot_z
    hero.add_post_prop(add_faceted_box(
        "SpideyRearCurb",
        Vector((0.14, 0.18, brick_bot_z + rear_curb_full_h * 0.5)),
        (0.16, 0.14, rear_curb_full_h),
        rot_deg(0, 0, -12),
        mat_brick_d,
        bevel=0.004,
    ))
    hero.add_post_prop(add_faceted_box(
        "SpideyRearCurbCap",
        Vector((0.14, 0.18, roof_top_z + 0.106)),
        (0.18, 0.16, 0.022),
        rot_deg(0, 0, -12),
        mat_limest,
        bevel=0.004,
    ))
    pipe_full_h = (roof_top_z + 0.136) - brick_bot_z
    hero.add_post_prop(add_faceted_cylinder(
        "SpideyRoofPipe",
        Vector((0.23, 0.16, brick_bot_z + pipe_full_h * 0.5)),
        0.026, 0.026, pipe_full_h, None, mat_vent, segs=12, bevel=0.003,
    ))

    # 5. SLEEK CURVING BRAIDED DOUBLE-HELIX SILK WEB LINE + LAYERED COMIC SPIDERWEB IMPACT BURST!
    #    Launches directly from posed Left Wrist Web-Shooter boldly forward-outward (clear of chest & 100% INSIDE frame!)
    hl = bones["hand.L"]
    w_start = hl["head"].lerp(hl["tail"], 0.35)
    w_dir = Vector((0.56, -0.81, -0.14)).normalized()
    w_len = 0.26
    w_end = w_start + w_dir * w_len

    mat_web = make_pbr_mat(
        "SpideyWebSilk", "#f5f8fc", metallic=0.0, roughness=0.18, coat=0.48,
        emission_hex="#e6eef8", emission_strength=0.25, mobile_mat_type=0,
    )

    ref = Vector((0, 0, 1)) if abs(w_dir.z) < 0.85 else Vector((1, 0, 0))
    wx = ref.cross(w_dir).normalized()
    wy = w_dir.cross(wx).normalized()

    def _web_spine(t):
        base = w_start.lerp(w_end, t)
        arc_z = math.sin(t * math.pi) * 0.028
        arc_x = math.sin(t * math.pi * 1.15) * 0.014
        return base + wy * arc_z + wx * arc_x

    bm_w = bmesh.new()
    n_steps = 18
    for strand in (0, 1):
        prev_ring = None
        for step in range(n_steps + 1):
            t = step / float(n_steps)
            sp_c = _web_spine(t)
            ang = t * 11.5 + strand * math.pi
            helix_r = 0.0022 + 0.0085 * (t ** 1.15)
            sp = sp_c + (wx * math.cos(ang) + wy * math.sin(ang)) * helix_r
            rad = 0.0036 + 0.0020 * math.sin(t * math.pi * 0.7)
            ring = [
                bm_w.verts.new(sp + (wx * math.cos(k * math.pi / 3.0) + wy * math.sin(k * math.pi / 3.0)) * rad)
                for k in range(6)
            ]
            if prev_ring is not None:
                for k in range(6):
                    nk = (k + 1) % 6
                    bm_w.faces.new((prev_ring[k], prev_ring[nk], ring[nk], ring[k]))
            else:
                bm_w.faces.new(list(reversed(ring)))
            if step == n_steps:
                bm_w.faces.new(ring)
            prev_ring = ring

    # Sculpted Layered Circular Comic Spiderweb Impact Burst at Tip (8 Spokes + 3 Concentric Scalloped Rings!)
    tip_c = _web_spine(1.0)
    t_tan = (_web_spine(1.0) - _web_spine(0.92)).normalized()
    tx = (Vector((0, 0, 1)) if abs(t_tan.z) < 0.85 else Vector((1, 0, 0))).cross(t_tan).normalized()
    ty = t_tan.cross(tx).normalized()

    def _add_silk_tube(p0, p1, r0, r1, segs_t=6):
        d = p1 - p0
        if d.length < 1e-5:
            return
        ret_s = bmesh.ops.create_cone(bm_w, cap_ends=True, segments=segs_t, radius1=r0, radius2=r1, depth=d.length)
        rm = d.normalized().to_track_quat('Z', 'Y').to_matrix().to_4x4()
        bmesh.ops.transform(bm_w, matrix=Matrix.Translation((p0 + p1) * 0.5) @ rm, verts=ret_s["verts"])

    n_spokes = 8
    burst_r = 0.082
    spoke_dirs = []
    for k in range(n_spokes):
        a = k * (2.0 * math.pi / n_spokes) + 0.18
        sdir = (tx * math.cos(a) + ty * math.sin(a) + t_tan * 0.18).normalized()
        spoke_dirs.append(sdir)
        spoke_len = burst_r * (0.90 + 0.18 * ((k % 2) * 2 - 1) * 0.5)
        _add_silk_tube(tip_c, tip_c + sdir * spoke_len, 0.0040, 0.0017, segs_t=6)

    for ring_frac, ring_r in [(0.34, 0.0028), (0.62, 0.0026), (0.86, 0.0022)]:
        for k in range(n_spokes):
            nk = (k + 1) % n_spokes
            len_a = burst_r * (0.90 + 0.18 * ((k % 2) * 2 - 1) * 0.5) * ring_frac
            len_b = burst_r * (0.90 + 0.18 * ((nk % 2) * 2 - 1) * 0.5) * ring_frac
            pa = tip_c + spoke_dirs[k] * len_a
            pb = tip_c + spoke_dirs[nk] * len_b
            pm = pa.lerp(pb, 0.5)
            pm = tip_c + (pm - tip_c) * 0.86
            _add_silk_tube(pa, pm, ring_r, ring_r * 0.92, segs_t=5)
            _add_silk_tube(pm, pb, ring_r * 0.92, ring_r, segs_t=5)

    ret_hub = bmesh.ops.create_uvsphere(bm_w, u_segments=8, v_segments=6, radius=0.008)
    bmesh.ops.transform(bm_w, matrix=Matrix.Translation(tip_c), verts=ret_hub["verts"])

    bmesh.ops.recalc_face_normals(bm_w, faces=bm_w.faces)
    md_web = bpy.data.meshes.new("SpideyWebBurst")
    bm_w.to_mesh(md_web)
    bm_w.free()
    o_web = bpy.data.objects.new("SpideyWebBurst", md_web)
    link_obj(o_web)
    o_web.data.materials.append(mat_web)
    set_smooth(o_web)
    hero.add_post_prop(o_web)

    ground_scene_objects(hero.all_objs, 0.0)
    export_hero_dual("hero_spiderman", hero.all_objs, models_dir, mobile_dir, mobile_target_tris=7400)
    if audit_dir:
        render_hero_verification_sheet(
            "hero_spiderman",
            os.path.join(models_dir, "hero_spiderman.glb"),
            os.path.join(audit_dir, "hero_spiderman_audit.png"),
            os.path.join(models_dir, "clix_base.glb"),
        )


# ===========================================================================
# 3. HULK (Archetype: Brute — Ferocious Wide-Open Smash Roar & Shattered Crater!)
# ===========================================================================
def _refine_hulk_roaring_maw_and_teeth(hero, hs):
    """Ensure Hulk's wide-open roaring mouth displays gleaming white bared upper & lower teeth
    with a deep dark inner roar strictly BEHIND the lips (ZERO dark sphere poking outside lips!)."""
    # 1. Widen mouth corners & pull upper/lower lip rims slightly forward/apart for a classic wide Hulk roar!
    me = hero.body.data
    lip_pts = [v.co for vi, v in enumerate(me.vertices) if (8 in hero.vert_fs[vi]) and v.co.y < -0.09 * hs]
    if lip_pts:
        mouth_cx = 0.0
        mouth_cy = min(p.y for p in lip_pts)
        mouth_cz = sum(p.z for p in lip_pts) / len(lip_pts)
        for vi, v in enumerate(me.vertices):
            vfs = hero.vert_fs[vi]
            p = v.co
            # Widen mouth opening laterally & retract lip center slightly outward so teeth shine clearly!
            if (8 in vfs) and (p.y < -0.095 * hs):
                sgn = 1.0 if p.x >= 0.0 else -1.0
                if abs(p.x) > 0.010 * hs:
                    v.co.x += sgn * 0.0065 * hs * min(1.0, abs(p.x) / (0.028 * hs))
                # Drop lower lip slightly deeper for dramatic open roaring jaw
                if p.z < mouth_cz + 0.002 * hs:
                    v.co.z -= 0.0045 * hs
            elif (7 in vfs) and (8 not in vfs) and (p.y < -0.105 * hs) and (p.z < mouth_cz + 0.022 * hs):
                # Lift snarling upper lip slightly higher to bare upper teeth fiercely!
                w_u = max(0.0, 1.0 - abs(p.x) / (0.042 * hs))
                v.co.z += 0.0055 * hs * w_u
        me.update()

    # 2. Seat HeroMaw strictly INSIDE behind teeth (NEVER protruding through lips!) & prominently display gleaming upper & lower roaring teeth!
    for o in hero.teeth_objs:
        pts = [v.co for v in o.data.vertices]
        if not pts:
            continue
        c = sum(pts, Vector()) / len(pts)
        if "maw" in o.name.lower():
            # Push dark inner maw strictly BACKWARD (+Y) inside the open mouth cavity behind the teeth!
            for v in o.data.vertices:
                rel = v.co - c
                v.co = Vector((c.x + rel.x * 0.90, c.y + 0.019 * hs + rel.y * 0.72, c.z + rel.z * 0.78))
            o.data.update()
        elif "teeth" in o.name.lower():
            # Bring upper teeth slightly DOWN and lower teeth slightly UP + forward into the visible
            # open roaring gap (NEVER hidden up behind upper lip or down behind lower lip!)
            for v in o.data.vertices:
                rel = v.co - c
                if rel.z >= 0.0:
                    # Upper teeth row: drop cleanly into open mouth opening + nudge forward
                    v.co = Vector((
                        c.x + rel.x * 1.00,
                        c.y + rel.y - 0.0042 * hs,
                        c.z + rel.z - 0.0045 * hs,
                    ))
                else:
                    # Lower teeth row: raise cleanly into open mouth opening + bring forward from TMJ arc
                    v.co = Vector((
                        c.x + rel.x * 1.00,
                        c.y + rel.y - 0.0095 * hs,
                        c.z + rel.z + 0.0042 * hs,
                    ))
            o.data.update()
            # Bright crisp comic ivory teeth material so roaring teeth read clearly inside deep mouth shadow!
            mat_bright_teeth = make_pbr_mat(
                "HulkRoarTeeth", "#faf8f0", metallic=0.0, roughness=0.16, coat=0.55,
                emission_hex="#f4f2e8", emission_strength=0.16, mobile_mat_type=0,
            )
            o.data.materials.clear()
            o.data.materials.append(mat_bright_teeth)


def _build_hulk_tousled_hair(hero, mat_hair):
    """Build sleek, organic tousled shaggy comic Hulk hair hugging close against the forehead & skull
    (NO thick boxy forehead shelf/wedges, NO piano-key bars, NO cheek flaps, NO ponytail!)."""
    hb = hero.get_head_bounds()
    hc = hb["center"]
    hw = hb["width"] * 0.5
    hd = hb["depth"] * 0.5
    hh = hb["height"]
    crown_z = hb["max_z"]
    brow_z  = hb["eye_z"] + hh * 0.145
    front_y = hb["min_y"]

    # 1. Slim close-fitting matte hair cap hugging crown, upper brow, temples & back (ZERO overhanging ledge!)
    hero.extract_shell(
        "HulkHairCap",
        lambda rx, ry, rz, fs: (fs in FS_HEAD_ALL) and (
            (rz > 1.606 and ry > -0.132)
            or (rz > 1.555 and ry > -0.018)
            or (rz > 1.505 and ry > 0.022)
        ),
        mat_hair,
        offset=0.0035,
        thickness=0.0085,
        smooth_iters=3,
    )

    # 2. Overlapping thin organically-tapered tousled comic hair locks lying FLUSH against forehead, crown & nape!
    bm = bmesh.new()

    def _add_lock(pts, radii, flat_ratio=0.40):
        segs = 8
        rings = []
        for idx, (pt, rad) in enumerate(zip(pts, radii)):
            if idx == 0:
                t_dir = (pts[1] - pts[0]).normalized()
            elif idx == len(pts) - 1:
                t_dir = (pts[-1] - pts[-2]).normalized()
            else:
                t_dir = (pts[idx + 1] - pts[idx - 1]).normalized()
            ref = Vector((0, 1, 0)) if abs(t_dir.y) < 0.85 else Vector((1, 0, 0))
            ax = ref.cross(t_dir).normalized()
            ay = t_dir.cross(ax).normalized()
            ring = []
            for k in range(segs):
                a = 2.0 * math.pi * k / segs
                rx = rad * 1.78 * math.cos(a)
                ry = rad * flat_ratio * math.sin(a)
                ring.append(bm.verts.new(pt + ax * rx + ay * ry))
            rings.append(ring)
        for ri in range(len(rings) - 1):
            ra, rb = rings[ri], rings[ri + 1]
            for k in range(segs):
                nk = (k + 1) % segs
                bm.faces.new((ra[k], ra[nk], rb[nk], rb[k]))
        bm.faces.new(list(reversed(rings[0])))
        bm.faces.new(rings[-1])

    # 11 overlapping thin organic shaggy brow locks lying FLUSH against forehead (NO comb gaps, NO boxy ledge!)
    bang_specs = [
        # (u_root, u_tip, dz_tip, rad_mult)
        (-0.80, -0.88,  0.04, 0.14),
        (-0.64, -0.72,  0.01, 0.16),
        (-0.48, -0.56, -0.03, 0.17),
        (-0.32, -0.39,  0.00, 0.18),
        (-0.16, -0.22, -0.04, 0.18),
        ( 0.00,  0.05, -0.01, 0.19),
        ( 0.16,  0.23, -0.04, 0.18),
        ( 0.34,  0.41,  0.00, 0.18),
        ( 0.50,  0.58, -0.03, 0.17),
        ( 0.66,  0.74,  0.01, 0.16),
        ( 0.80,  0.88,  0.04, 0.14),
    ]
    for u0, u1, dz_var, rad_m in bang_specs:
        um = (u0 + u1) * 0.5
        p0 = Vector((u0 * hw * 0.72, hc.y + hd * 0.08, crown_z - hh * 0.03))
        p1 = Vector((um * hw * 0.86, front_y + hd * (0.28 + 0.36 * um * um), brow_z + hh * 0.17))
        p2 = Vector((u1 * hw * 0.93, front_y + hd * (0.19 + 0.44 * u1 * u1), brow_z + hh * 0.07))
        p3 = Vector((u1 * hw * 0.93, front_y + hd * (0.17 + 0.46 * u1 * u1), brow_z + hh * dz_var))
        _add_lock([p0, p1, p2, p3], [hw * rad_m * 0.98, hw * rad_m * 1.05, hw * rad_m * 0.72, hw * 0.035], flat_ratio=0.36)

    # Subtle low-profile tousled crown layers sweeping smoothly back-to-front along the skull dome
    crown_specs = [
        (-0.52, -0.60, 0.01, 0.14),
        (-0.24, -0.32, 0.02, 0.15),
        ( 0.02,  0.08, 0.02, 0.15),
        ( 0.28,  0.36, 0.02, 0.15),
        ( 0.52,  0.60, 0.01, 0.14),
    ]
    for u0, u1, dz_top, rad_m in crown_specs:
        p0 = Vector((u0 * hw * 0.58, hc.y + hd * 0.50, crown_z - hh * 0.05))
        p1 = Vector(((u0 + u1) * 0.5 * hw * 0.72, hc.y + hd * 0.06, crown_z + hh * dz_top))
        p2 = Vector((u1 * hw * 0.84, front_y + hd * (0.26 + 0.38 * u1 * u1), brow_z + hh * 0.14))
        _add_lock([p0, p1, p2], [hw * rad_m, hw * rad_m * 1.05, hw * 0.05], flat_ratio=0.38)

    # Cropped shaggy nape locks strictly BEHIND the ears (sleek organic tapered tips!)
    for i in range(9):
        u = (i / 8.0) * 2.0 - 1.0
        ang = u * 0.92
        sx = math.sin(ang)
        cy = math.cos(ang)
        p0 = Vector((sx * hw * 0.82, hc.y + cy * hd * 0.66, hc.z + hh * 0.20))
        p1 = Vector((sx * hw * 0.94, hc.y + cy * hd * 0.90, hc.z - hh * 0.04))
        p2 = Vector((sx * hw * 0.88, hc.y + cy * hd * 0.86, hb["min_z"] + hh * 0.20))
        _add_lock([p0, p1, p2], [hw * 0.15, hw * 0.14, hw * 0.045], flat_ratio=0.44)

    for _ in range(2):
        bmesh.ops.smooth_vert(bm, verts=bm.verts, factor=0.38, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    md = bpy.data.meshes.new("HulkTousledHair")
    bm.to_mesh(md)
    bm.free()
    obj = bpy.data.objects.new("HulkTousledHair", md)
    link_obj(obj)
    obj.data.materials.append(mat_hair)
    set_smooth(obj)
    hero.attach_rigid_to_bone(obj, "head")
    return obj


def build_hero_hulk(models_dir, mobile_dir, audit_dir=None):
    hero = StudioHero(
        archetype="brute",
        height_mult=1.04,
        hand_styles={"L": "fist", "R": "fist"},
        expression={
            "style": "roar",
            "brow": 1.0,
            "jaw_open": 24.0,
            "fang_scale": 1.1,
            "teeth_hex": "#f5f3ea",
            "maw_hex": "#280a11",
        },
    )
    hs = hero.total_scale

    # CRITICAL: Refine open roaring jaw, tuck inner maw strictly BEHIND teeth, widen gleaming bared teeth!
    _refine_hulk_roaring_maw_and_teeth(hero, hs)

    c_green     = hex_rgb01("#3c9632")
    c_green_hi  = hex_rgb01("#55b646")
    c_green_sh  = hex_rgb01("#235e1e")
    c_green_dp  = hex_rgb01("#1a4716")
    c_brow      = hex_rgb01("#0d130d")
    c_lip       = hex_rgb01("#245c1f")
    c_purple_bg = hex_rgb01("#582286")

    def paint_hulk(X, Y, Z, NY, FS):
        rgb = np.empty(X.shape + (3,), dtype=np.float32)
        hi = np.clip((Z - 0.52) / 1.08, 0.0, 1.0)
        rgb[:] = c_green * (1.0 - 0.28 * hi[..., None]) + c_green_hi * (0.28 * hi[..., None])

        # Soft smooth Gaussian chest muscle shading (ZERO hard-edged rectangle lines!)
        front_w = np.clip((-Y - 0.04) / 0.08, 0.0, 1.0)
        st_w = front_w * np.exp(-((X / 0.018) ** 2)) * np.exp(-(((Z - 1.21) / 0.11) ** 2))
        pec_w = front_w * np.exp(-(((Z - 1.182) / 0.018) ** 2)) * np.exp(-(((np.abs(X) - 0.095) / 0.065) ** 2))
        chest_sh = np.clip(st_w * 0.10 + pec_w * 0.09, 0.0, 0.14)[..., None]
        rgb[:] = rgb * (1.0 - chest_sh) + c_green_sh * chest_sh

        # Matte violet backing directly beneath torn shorts zone (ZERO skin peek at seams!)
        under_shorts = (Z >= 0.65) & (Z <= 0.955) & (np.abs(X) < 0.21)
        rgb[under_shorts] = c_purple_bg

        # Fierce raging face painting: dark V-furrowed brows, glabella rage creases, nasal/cheekbone tension!
        front_head = np.isin(FS, list(FS_HEAD_ALL)) & (Y < -0.090)
        ax = np.abs(X)
        brow_z = 1.592 + 0.012 * np.clip((ax - 0.008) / 0.046, 0.0, 1.0)
        brow = front_head & (ax > 0.006) & (ax < 0.058) & (np.abs(Z - brow_z) < 0.0062)
        rgb[brow] = c_brow

        glabella = front_head & (ax < 0.012) & (Z > 1.582) & (Z < 1.610)
        rgb[glabella] = rgb[glabella] * 0.65 + c_green_dp * 0.35

        eye_sh = front_head & ((((ax - 0.032) / 0.024) ** 2 + ((Z - 1.576) / 0.015) ** 2) < 1.0)
        rgb[eye_sh] = rgb[eye_sh] * 0.72 + c_green_sh * 0.28

        nose_wr = front_head & (ax < 0.018) & (Z > 1.545) & (Z < 1.575)
        rgb[nose_wr] = rgb[nose_wr] * 0.84 + c_green_sh * 0.16
        snarl_line = front_head & (ax > 0.022) & (ax < 0.052) & (np.abs((Z - 1.535) + (ax - 0.022) * 1.15) < 0.007)
        rgb[snarl_line] = rgb[snarl_line] * 0.78 + c_green_sh * 0.22

        lips = (FS == 8) & (Y < -0.095)
        rgb[lips] = c_green * 0.55 + c_lip * 0.45

        return rgb

    hero.paint_body_uv_texture("hero_hulk", paint_hulk, res=1024, roughness=0.72)
    hero.paint_eyeballs(sclera_hex="#effae6", iris_hex="#22e050", pupil_hex="#071207")

    # 2. MATTE Torn Comic Violet Shorts (ZERO shiny latex! Deep shredded ragged comic hem & clean waistband!)
    mat_shorts = make_pbr_mat(
        "HulkPurpleShorts", "#622896",
        metallic=0.0, roughness=0.88, coat=0.0, specular=0.20, mobile_mat_type=0,
    )
    hero.extract_shell(
        "HulkTornShorts",
        lambda rx, ry, rz, fs: (0.595 <= rz <= (0.950 if ry > 0.015 else 0.958)) and (abs(rx) < 0.215),
        mat_shorts,
        offset=0.008,
        thickness=0.012,
        hem_jag_z=0.61,
        hem_jag_amp=0.055,
        smooth_iters=2,
    )

    # 3. Sleek Organic Tousled Shaggy Comic Hulk Hair (close-fitting brow locks, ZERO boxy shelf!)
    mat_hair = make_pbr_mat("HulkHair", "#111518", metallic=0.0, roughness=0.84, coat=0.0, specular=0.18, mobile_mat_type=0)
    _build_hulk_tousled_hair(hero, mat_hair)

    # 4. ICONIC GROUND-SHAKING HULK SMASH POSE (Full 4-Limb 1-DOF Anatomical 2-Bone IK!):
    pose_angles = {
        "pelvis": (-10, -8, 0),
        "spine":  (-8, -6, 0),
        "chest":  (-6, -6, 0),
        "neck":   (8, 6, 0),
        "head":   (10, 10, 0),  # Thick powerful bull-neck roaring straight forward!
    }
    ik_targets = {
        "leg.L": {
            "target": (0.29 * hs, -0.18 * hs, 0.08 * hs),
            "pole":   (0.62 * hs, -0.68 * hs, 0.44 * hs),
        },
        "leg.R": {
            "target": (-0.28 * hs, 0.14 * hs, 0.08 * hs),
            "pole":   (-0.60 * hs, -0.48 * hs, 0.44 * hs),
        },
        "arm.L": {
            # Thick, powerfully muscled forward-wide smash arc (ZERO elbow twist/flattening!)
            "target": (0.50 * hs, -0.40 * hs, 1.00 * hs),
            "pole":   (0.82 * hs,  0.16 * hs, 1.04 * hs),
        },
        "arm.R": {
            # Massive RIGHT fist cocked wide-forward-low (smooth anterior deltoid/pec transition, ZERO crease!)
            "target": (-0.48 * hs, -0.32 * hs, 0.84 * hs),
            "pole":   (-0.82 * hs,  0.14 * hs, 0.96 * hs),
        },
    }
    bones = hero.pose_and_finalize(
        pose_angles=pose_angles,
        target_scale=0.86,
        floor_z=0.056,
        pelvis_offset=(0.0, 0.0, -0.20 * hs),
        ik_targets=ik_targets,
        level_feet=("L", "R"),
        hand_twists={"L": 0.0, "R": 6.0},
    )

    # 5. Shattered Concrete Gamma-Smash Impact Crater Base with Upturned Slabs & Subtle Gamma Fissures!
    mat_slab   = make_pbr_mat("HulkSlab",     "#4b5563", roughness=0.86, coat=0.0, mobile_mat_type=0)
    mat_slab_d = make_pbr_mat("HulkSlabDark", "#333b46", roughness=0.90, coat=0.0, mobile_mat_type=0)
    mat_glow   = make_pbr_mat(
        "HulkCrackGlow", "#34d399", roughness=0.28, coat=0.0,
        emission_hex="#22c55e", emission_strength=1.25, mobile_mat_type=3,
    )

    fb_L = _measure_body_fs_bounds(hero, {FS_FOOT_L_BASE} | FS_TOES_L)
    fb_R = _measure_body_fs_bounds(hero, {FS_FOOT_R_BASE} | FS_TOES_R)
    foot_r = max(
        0.36,
        math.hypot(fb_L["max"].x, fb_L["min"].y) + 0.03,
        math.hypot(fb_R["min"].x, fb_R["max"].y) + 0.03,
    )
    crater_r = min(0.41, foot_r)
    hero.add_post_prop(_add_diorama_disc("HulkCraterBase", crater_r, 0.034, mat_slab_d, segs=18, z_base=0.0, bevel=0.005))

    for pi, (px, py, sx, sy, rz) in enumerate([
        ( 0.27, -0.20, 0.22, 0.20, -35),
        (-0.29,  0.11, 0.22, 0.20,  20),
        (-0.14, -0.23, 0.17, 0.15,  28),
        ( 0.15,  0.22, 0.17, 0.15, -26),
    ]):
        hero.add_post_prop(add_faceted_box(
            f"HulkFloorPlate_{pi}",
            Vector((px, py, 0.044)),
            (sx, sy, 0.024),
            rot_deg(0, 0, rz),
            mat_slab,
            bevel=0.004,
        ))

    for k in range(6):
        a = k * (math.pi / 3.0) + 0.25
        hero.add_post_prop(add_faceted_box(
            f"HulkGammaCrack_{k}",
            Vector((math.cos(a) * 0.13, math.sin(a) * 0.13, 0.039)),
            (0.22, 0.011, 0.012),
            rot_deg(0, 0, math.degrees(a)),
            mat_glow,
            bevel=0.001,
        ))

    # Chunkier, more dramatic upturned shattered concrete crater rim slabs strictly clear of feet!
    fL_c = fb_L["center"]
    fR_c = fb_R["center"]
    for k in range(8):
        a = k * (math.pi / 4.0) + 0.18
        dist = crater_r - 0.048
        sx = math.cos(a) * dist
        sy = math.sin(a) * dist
        if math.hypot(sx - fL_c.x, sy - fL_c.y) < 0.155 or math.hypot(sx - fR_c.x, sy - fR_c.y) < 0.155:
            dist = crater_r - 0.008
            sx = math.cos(a) * dist
            sy = math.sin(a) * dist
        tilt = 26.0 + (k % 3) * 9.0
        slab_rot = Matrix.Rotation(a, 3, 'Z') @ Matrix.Rotation(math.radians(-tilt), 3, 'Y')
        hero.add_post_prop(add_faceted_box(
            f"HulkCraterSlab_{k}",
            Vector((sx, sy, 0.062 + (k % 2) * 0.014)),
            (0.105, 0.092, 0.048),
            slab_rot,
            mat_slab,
            bevel=0.005,
        ))

    ground_scene_objects(hero.all_objs, 0.0)
    export_hero_dual("hero_hulk", hero.all_objs, models_dir, mobile_dir, mobile_target_tris=7400)
    if audit_dir:
        render_hero_verification_sheet(
            "hero_hulk",
            os.path.join(models_dir, "hero_hulk.glb"),
            os.path.join(audit_dir, "hero_hulk_audit.png"),
            os.path.join(models_dir, "clix_base.glb"),
        )


def main():
    models_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "public", "models"))
    mobile_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "mobile_meshes"))
    audit_dir  = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "qa-artifacts", "studio_heroes"))

    only = None
    for a in sys.argv:
        if a.startswith("--only="):
            only = set(x.strip() for x in a.split("=", 1)[1].split(",") if x.strip())

    tasks = [
        ("hero_captain_america", build_hero_captain_america),
        ("hero_spiderman",       build_hero_spiderman),
        ("hero_hulk",            build_hero_hulk),
    ]
    for hid, fn in tasks:
        if only is None or hid in only:
            print(f"[GROUP 1] Building {hid}...")
            fn(models_dir, mobile_dir, audit_dir)
    print("[GROUP 1] DONE!")


if __name__ == "__main__":
    main()
