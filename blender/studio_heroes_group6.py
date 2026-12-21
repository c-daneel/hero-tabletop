"""
HERO-TABLETOP — Studio Heroes Group 6 (X-Men Acrobats & Mutants, Blender 5.2.1):
  1. hero_nightcrawler (Agile    — Deep BAMF! Teleportation Lunge, Spade Tail, Purple Brimstone Smoke Plinth)
  2. hero_gambit       (Athletic — Trench Coat Duster, Open-Top Cowl, Bo Staff, Glowing Magenta Card Fan)
  3. hero_beast        (Brute    — Feral Predator-Acrobat Crouch, Twin Hair Peaks, Fur Tufts, X-Trunks & Belt)
"""

import math
import os
import sys
import tempfile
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
    srgb_to_lin,
)
from studio_hero_engine import (
    FINGER_SETS,
    FS_EARS,
    FS_EYELIDS,
    FS_FOOT_L_BASE,
    FS_FOOT_R_BASE,
    FS_HAND_L_ALL,
    FS_HAND_R_ALL,
    FS_HEAD_ALL,
    FS_LIPS,
    FS_NOSE,
    FS_TOES_L,
    FS_TOES_R,
    StudioHero,
    _dilate_rgba,
    _rasterize_rest_uv_maps,
    _write_png_rgb,
    add_sphere_part,
    hex_rgb01,
    render_hero_verification_sheet,
)


# ---------------------------------------------------------------------------
# Shared Clean Sculpt Helpers
# ---------------------------------------------------------------------------

def _bezier3(p0, p1, p2, p3, t):
    u = 1.0 - t
    return (
        p0 * (u * u * u)
        + p1 * (3.0 * u * u * t)
        + p2 * (3.0 * u * t * t)
        + p3 * (t * t * t)
    )


def _sample_catmull_rom(pts, rads, samples_per_seg=4):
    """Smooth Catmull-Rom spline sampling for curves & radii."""
    n = len(pts)
    if n < 2:
        return list(pts), list(rads)
    ext_p = [pts[0] + (pts[0] - pts[1])] + list(pts) + [pts[-1] + (pts[-1] - pts[-2])]
    ext_r = [rads[0]] + list(rads) + [rads[-1]]
    out_p, out_r = [], []
    for i in range(n - 1):
        p0, p1, p2, p3 = ext_p[i], ext_p[i + 1], ext_p[i + 2], ext_p[i + 3]
        r0, r1, r2, r3 = ext_r[i], ext_r[i + 1], ext_r[i + 2], ext_r[i + 3]
        steps = samples_per_seg if i < n - 2 else samples_per_seg + 1
        for k in range(steps):
            t = k / float(samples_per_seg)
            t2 = t * t
            t3 = t2 * t
            pt = 0.5 * (
                (2.0 * p1)
                + (-p0 + p2) * t
                + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * t2
                + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * t3
            )
            rr = max(
                0.001,
                0.5 * (
                    (2.0 * r1)
                    + (-r0 + r2) * t
                    + (2.0 * r0 - 5.0 * r1 + 4.0 * r2 - r3) * t2
                    + (-r0 + 3.0 * r1 - 3.0 * r2 + r3) * t3
                ),
            )
            out_p.append(pt)
            out_r.append(rr)
    return out_p, out_r


def _loft_tube(bm, pts, rads, segs=12, aspect_x=1.0, aspect_y=1.0, cap_start=True, cap_end=True, up_hint=None):
    """Loft a smooth closed tubular mesh along a 3D polyline with parallel-transport framing (zero twist kinks!)."""
    n = len(pts)
    if n < 2:
        return None
    tangents = []
    for i in range(n):
        if i == 0:
            t = pts[1] - pts[0]
        elif i == n - 1:
            t = pts[-1] - pts[-2]
        else:
            t = pts[i + 1] - pts[i - 1]
        tangents.append(t.normalized() if t.length > 1e-6 else Vector((0, 0, 1)))

    ref = up_hint.normalized() if (up_hint is not None and up_hint.length > 1e-5) else Vector((0, 1, 0))
    if abs(tangents[0].dot(ref)) > 0.92:
        ref = Vector((1, 0, 0)) if abs(tangents[0].x) < 0.85 else Vector((0, 0, 1))
    ax = (ref - tangents[0] * ref.dot(tangents[0])).normalized()
    ay = tangents[0].cross(ax).normalized()

    rings = []
    frames = []
    for i, (pt, rad, td) in enumerate(zip(pts, rads, tangents)):
        if i > 0:
            q = tangents[i - 1].rotation_difference(td)
            ax = q @ ax
            ax = (ax - td * ax.dot(td)).normalized()
            ay = td.cross(ax).normalized()
        frames.append((pt, td, ax.copy(), ay.copy()))
        ring = []
        for k in range(segs):
            a = 2.0 * math.pi * k / segs
            v_pos = pt + ax * (math.cos(a) * rad * aspect_x) + ay * (math.sin(a) * rad * aspect_y)
            ring.append(bm.verts.new(v_pos))
        rings.append(ring)

    for ri in range(n - 1):
        ra, rb = rings[ri], rings[ri + 1]
        for k in range(segs):
            nk = (k + 1) % segs
            bm.faces.new((ra[k], ra[nk], rb[nk], rb[k]))
    if cap_start:
        bm.faces.new(list(reversed(rings[0])))
    if cap_end:
        bm.faces.new(rings[-1])
    return frames


def _make_bmesh_obj(name, bm, mat, smooth=True):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    md = bpy.data.meshes.new(name)
    bm.to_mesh(md)
    bm.free()
    obj = bpy.data.objects.new(name, md)
    link_obj(obj)
    obj.data.materials.append(mat)
    if smooth:
        set_smooth(obj)
    return obj


def _add_diorama_disc(name, radius, height, mat, segs=24, z_base=0.0, center_xy=(0.0, 0.0), bevel=0.009):
    return add_faceted_cylinder(
        name,
        Vector((center_xy[0], center_xy[1], z_base + height * 0.5)),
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


def _build_organic_tousled_hair(hero, name, mat_hair, style="nightcrawler"):
    """Build cohesive, comic-accurate sculpted tousled male hair hugging the Studio skull cleanly
    (ZERO vertical comb-tooth ridges, ZERO ear lumps — ears stay 100% crisp and clear!)."""
    hb = hero.get_head_bounds()
    hc = hb["center"]
    hw = hb["width"] * 0.5
    hd = hb["depth"] * 0.5
    hh = hb["height"]
    crown_z = hb["max_z"]
    brow_z = hb["eye_z"] + hh * 0.14
    front_y = hb["min_y"]
    back_y = hb["max_y"]
    dz = hero.z_shift_head

    # 1. Close-fitting sculpted hair base cap strictly EXCLUDING FS_EARS so ears never get covered in blobs!
    hero.extract_shell(
        f"{name}_Cap",
        lambda rx, ry, rz, fs: (fs in FS_HEAD_ALL) and (fs not in FS_EARS) and (
            ((rz - dz) > 1.608 and ry > -0.125)
            or ((rz - dz) > 1.562 and ry > -0.020)
            or ((rz - dz) > 1.505 and ry > 0.025)
        ),
        mat_hair,
        offset=0.0055,
        thickness=0.011,
        smooth_iters=3,
    )

    bm = bmesh.new()

    def _add_wave_lock(pts, rads, thick_z=0.44, wide_x=1.80, up_hint=Vector((0, 0, 1))):
        # NOTE: In _loft_tube, ax aligns with up_hint (vertical thickness when lock runs front-to-back!)
        # and ay = tangent x ax (horizontal breadth hugging the skull!). Keep thick_z small & wide_x broad!
        sp, sr = _sample_catmull_rom(pts, rads, samples_per_seg=3)
        _loft_tube(bm, sp, sr, segs=8, aspect_x=thick_z, aspect_y=wide_x, up_hint=up_hint)

    if style == "nightcrawler":
        # Classic Kurt Wagner tousled sweeping acrobatic hair:
        # Flat overlapping comic hair waves hugging the crown & sweeping cleanly back (ZERO vertical comb blades!)
        crown_waves = [
            # (u0, u1, u2, dz_mid, dz_tip, rad_m)
            (-0.76, -0.88, -0.82,  0.02, -0.05, 0.14),
            (-0.52, -0.62, -0.50,  0.06, -0.02, 0.17),
            (-0.26, -0.32, -0.18,  0.08,  0.00, 0.19),
            ( 0.02, -0.04,  0.14,  0.09,  0.00, 0.20),
            ( 0.28,  0.22,  0.44,  0.08, -0.02, 0.19),
            ( 0.54,  0.52,  0.72,  0.05, -0.04, 0.16),
            ( 0.76,  0.84,  0.86,  0.02, -0.06, 0.14),
        ]
        for u0, u1, u2, dz_m, dz_t, rm in crown_waves:
            p0 = Vector((u0 * hw * 0.68, front_y + hd * (0.34 + 0.34 * u0 * u0), crown_z - hh * 0.09))
            p1 = Vector((u1 * hw * 0.86, hc.y + hd * 0.08,                       crown_z + hh * dz_m))
            p2 = Vector((u2 * hw * 0.94, back_y - hd * (0.04 - 0.10 * abs(u2)),  crown_z - hh * (0.16 - dz_t)))
            p3 = Vector((u2 * hw * 0.86, back_y + hd * 0.08,                     hc.z - hh * 0.14))
            _add_wave_lock([p0, p1, p2, p3], [hw * rm * 0.48, hw * rm * 0.98, hw * rm * 0.90, hw * 0.05], thick_z=0.44, wide_x=1.88)

        # Sweeping tousled forehead bangs parting naturally off-center & framing brow flush to forehead!
        front_locks = [
            (-0.06, -0.44, -0.76,  0.02, 0.15),
            (-0.14, -0.32, -0.50, -0.04, 0.16),
            ( 0.04,  0.24,  0.44, -0.03, 0.17),
            ( 0.18,  0.48,  0.74,  0.00, 0.16),
            ( 0.42,  0.72,  0.90, -0.04, 0.13),
        ]
        for u0, u1, u2, dz_tip, rm in front_locks:
            p0 = Vector((u0 * hw * 0.56, hc.y + hd * 0.10, crown_z + hh * 0.03))
            p1 = Vector((u1 * hw * 0.82, front_y + hd * (0.20 + 0.34 * u1 * u1), brow_z + hh * 0.16))
            p2 = Vector((u2 * hw * 0.96, front_y + hd * (0.12 + 0.44 * u2 * u2), brow_z + hh * (0.04 + dz_tip)))
            _add_wave_lock([p0, p1, p2], [hw * rm, hw * rm * 0.95, hw * 0.04], thick_z=0.40, wide_x=1.78)

        # Cropped tousled nape locks strictly behind ears (up_hint=(0,1,0) so ax is front-back thickness & ay is width!)
        for i in range(7):
            u = (i / 6.0) * 2.0 - 1.0
            ang = u * 0.86
            sx, cy = math.sin(ang), math.cos(ang)
            p0 = Vector((sx * hw * 0.78, hc.y + cy * hd * 0.68, hc.z + hh * 0.16))
            p1 = Vector((sx * hw * 0.92, hc.y + cy * hd * 0.94, hc.z - hh * 0.08))
            p2 = Vector((sx * hw * 0.82, hc.y + cy * hd * 0.90, hb["min_z"] + hh * 0.16))
            _add_wave_lock([p0, p1, p2], [hw * 0.16, hw * 0.14, hw * 0.04], thick_z=0.46, wide_x=1.75, up_hint=Vector((0, 1, 0)))

    elif style == "gambit":
        # Classic 90s Jim Lee Gambit hair bursting cleanly from the open top of his black head sock!
        # Silky layered swept-back auburn hair waves (broad horizontal ribbons, ZERO vertical shark-fins!)
        crown_waves = [
            (-0.74, -0.86, -0.80,  0.04, 0.16),
            (-0.50, -0.62, -0.52,  0.08, 0.19),
            (-0.24, -0.32, -0.24,  0.10, 0.21),
            ( 0.04,  0.00,  0.06,  0.11, 0.21),
            ( 0.30,  0.38,  0.34,  0.09, 0.20),
            ( 0.54,  0.64,  0.58,  0.07, 0.18),
            ( 0.76,  0.86,  0.80,  0.03, 0.15),
        ]
        for u0, u1, u2, dz_top, rm in crown_waves:
            p0 = Vector((u0 * hw * 0.62, front_y + hd * (0.32 + 0.34 * u0 * u0), crown_z - hh * 0.08))
            p1 = Vector((u1 * hw * 0.88, hc.y + hd * 0.06,                       crown_z + hh * dz_top))
            p2 = Vector((u2 * hw * 0.95, back_y + hd * 0.06,                     crown_z - hh * 0.12))
            p3 = Vector((u2 * hw * 0.88, back_y + hd * 0.18,                     hc.z - hh * 0.16))
            _add_wave_lock([p0, p1, p2, p3], [hw * rm * 0.46, hw * rm * 1.02, hw * rm * 0.94, hw * 0.055], thick_z=0.44, wide_x=1.92)

        # Iconic 90s roguish tousled auburn bangs sweeping sideways & forward-down from center part!
        bang_specs = [
            (-0.04, -0.26, -0.44, -0.02, 0.16),
            (-0.10, -0.46, -0.74, -0.06, 0.17),
            (-0.34, -0.68, -0.94, -0.10, 0.15),
            ( 0.06,  0.28,  0.48, -0.01, 0.17),
            ( 0.14,  0.50,  0.78, -0.06, 0.17),
            ( 0.38,  0.72,  0.96, -0.10, 0.14),
        ]
        for u0, u1, u2, dz_tip, rm in bang_specs:
            p0 = Vector((u0 * hw * 0.50, hc.y + hd * 0.04, crown_z + hh * 0.06))
            p1 = Vector((u1 * hw * 0.84, front_y + hd * (0.16 + 0.34 * u1 * u1), brow_z + hh * 0.17))
            p2 = Vector((u2 * hw * 1.00, front_y + hd * (0.09 + 0.42 * u2 * u2), brow_z + hh * (0.03 + dz_tip)))
            _add_wave_lock([p0, p1, p2], [hw * rm, hw * rm * 0.95, hw * 0.045], thick_z=0.42, wide_x=1.82)

        # Lush tousled back-of-head locks sweeping smoothly down over back of cowl (ax=front-back thickness!)
        for i in range(7):
            u = (i / 6.0) * 2.0 - 1.0
            ang = u * 0.90
            sx, cy = math.sin(ang), math.cos(ang)
            p0 = Vector((sx * hw * 0.80, hc.y + cy * hd * 0.65, hc.z + hh * 0.20))
            p1 = Vector((sx * hw * 0.96, hc.y + cy * hd * 0.98, hc.z - hh * 0.06))
            p2 = Vector((sx * hw * 0.90, hc.y + cy * hd * 1.02, hb["min_z"] + hh * 0.10))
            _add_wave_lock([p0, p1, p2], [hw * 0.18, hw * 0.16, hw * 0.05], thick_z=0.48, wide_x=1.80, up_hint=Vector((0, 1, 0)))

    bmesh.ops.smooth_vert(bm, verts=bm.verts, factor=0.25, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    obj = _make_bmesh_obj(name, bm, mat_hair, smooth=True)
    hero.attach_rigid_to_bone(obj, "head")
    return obj


def _refine_roaring_maw_and_teeth(hero, hs, jaw_open_deg=17.0):
    """Ensure roaring jaw displays gleaming white fanged upper & lower teeth cleanly inside lips
    with the dark inner maw tucked strictly BEHIND the teeth (ZERO dark sphere poking outside lips!)."""
    me = hero.body.data
    lip_pts = [v.co for vi, v in enumerate(me.vertices) if (8 in hero.vert_fs[vi]) and v.co.y < -0.09 * hs]
    if lip_pts:
        mouth_cz = sum(p.z for p in lip_pts) / len(lip_pts)
        for vi, v in enumerate(me.vertices):
            vfs = hero.vert_fs[vi]
            p = v.co
            if (8 in vfs) and (p.y < -0.095 * hs):
                sgn = 1.0 if p.x >= 0.0 else -1.0
                if abs(p.x) > 0.010 * hs:
                    v.co.x += sgn * 0.0062 * hs * min(1.0, abs(p.x) / (0.028 * hs))
                if p.z < mouth_cz + 0.002 * hs:
                    v.co.z -= 0.0044 * hs
            elif (7 in vfs) and (8 not in vfs) and (p.y < -0.105 * hs) and (p.z < mouth_cz + 0.022 * hs):
                w_u = max(0.0, 1.0 - abs(p.x) / (0.042 * hs))
                v.co.z += 0.0058 * hs * w_u
        me.update()

    for o in hero.teeth_objs:
        pts = [v.co for v in o.data.vertices]
        if not pts:
            continue
        c = sum(pts, Vector()) / len(pts)
        if "maw" in o.name.lower():
            for v in o.data.vertices:
                rel = v.co - c
                v.co = Vector((c.x + rel.x * 0.86, c.y + 0.021 * hs + rel.y * 0.68, c.z + rel.z * 0.74))
            o.data.update()
        elif "teeth" in o.name.lower():
            for v in o.data.vertices:
                rel = v.co - c
                if rel.z >= 0.0:
                    v.co = Vector((c.x + rel.x * 1.03, c.y + rel.y - 0.0038 * hs, c.z + rel.z - 0.0042 * hs))
                else:
                    v.co = Vector((c.x + rel.x * 1.03, c.y + rel.y - 0.0082 * hs, c.z + rel.z + 0.0040 * hs))
            o.data.update()
            mat_bright_teeth = make_pbr_mat(
                "BeastRoarTeeth", "#faf8f0", metallic=0.0, roughness=0.22, coat=0.40,
                emission_hex="#f4f2e8", emission_strength=0.14, mobile_mat_type=0,
            )
            o.data.materials.clear()
            o.data.materials.append(mat_bright_teeth)


def _add_fur_tuft(bm, root, tip, r_base, up_hint=Vector((0, 0, 1)), aspect=(1.35, 0.52), segs=6):
    """Add an organically tapered fur-tuft fin along a slight curved arc."""
    d = tip - root
    if d.length < 1e-5:
        return
    mid = root.lerp(tip, 0.48) + up_hint.normalized() * (d.length * 0.08)
    pts = [root, mid, tip]
    rads = [r_base, r_base * 0.72, max(0.0012, r_base * 0.12)]
    _loft_tube(bm, pts, rads, segs=segs, aspect_x=aspect[0], aspect_y=aspect[1], cap_start=True, cap_end=True, up_hint=up_hint)


def _paint_shell_uv_texture(hero, shell_obj, tex_tag, paint_fn, res=1024, roughness=0.80):
    """Paint a razor-sharp 1024x1024 UV texture directly onto an extracted clothing shell (e.g., Beast's
    striped X-Men trunks) AND bake its vertex colors for Mobile WebGL2 — ZERO double-shell z-fighting!"""
    X, Y, Z, NY, FS, MASK = _rasterize_rest_uv_maps(hero.body, hero.rest_coords, hero.poly_fs, res=res, cache_key=hero.gender)
    rgb = np.clip(paint_fn(X, Y, Z, NY, FS), 0.0, 1.0).astype(np.float32)
    rgb = _dilate_rgba(rgb, MASK, iters=6)

    img_name = f"Tex_{tex_tag}"
    if img_name in bpy.data.images:
        bpy.data.images.remove(bpy.data.images[img_name])
    tmp_png = os.path.join(tempfile.gettempdir(), f"ht_{tex_tag}_uv.png")
    _write_png_rgb(tmp_png, rgb)
    img = bpy.data.images.load(tmp_png)
    img.name = img_name
    img.colorspace_settings.name = 'sRGB'
    img.pack()
    try:
        os.remove(tmp_png)
    except OSError:
        pass

    mat = bpy.data.materials.new(f"Mat_{tex_tag}")
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    tex_node = nt.nodes.new("ShaderNodeTexImage")
    tex_node.image = img
    tex_node.interpolation = 'Linear'
    nt.links.new(tex_node.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Metallic"].default_value = 0.01
    bsdf.inputs["Roughness"].default_value = max(0.72, float(roughness))
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.22
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.0
    mat["mobile_mat_type"] = 0
    mat["mobile_hex"] = "#151822"

    shell_obj.data.materials.clear()
    shell_obj.data.materials.append(mat)
    return rgb, res


def _bake_shell_vertex_colors(shell_obj, rgb, res):
    """Bake UV texture into shell's 'Col' vertex color attribute AFTER modifiers are applied for Mobile WebGL2!"""
    me = shell_obj.data
    uv_layer = me.uv_layers.active
    if not uv_layer:
        return
    col_attr = me.color_attributes.get("Col") or me.color_attributes.new(name="Col", type='BYTE_COLOR', domain='CORNER')
    for poly in me.polygons:
        for li in poly.loop_indices:
            uv = uv_layer.data[li].uv
            px = max(0, min(res - 1, int(uv.x * res)))
            py = max(0, min(res - 1, int(uv.y * res)))
            c = rgb[py, px]
            col_attr.data[li].color = (srgb_to_lin(float(c[0])), srgb_to_lin(float(c[1])), srgb_to_lin(float(c[2])), 1.0)


# ===========================================================================
# 1. HERO NIGHTCRAWLER — Agile Acrobat & Teleporter (height_mult=0.96)
# ===========================================================================
def build_hero_nightcrawler(models_dir, mobile_dir, audit_dir=None):
    hero = StudioHero(
        archetype="agile",
        height_mult=0.96,
        hand_styles={"L": "claw", "R": "claw"},
        expression={"brow": 0.5},
    )
    hs = hero.total_scale

    # 1. Iconic Comic Nightcrawler 1024x1024 UV Painting
    c_black    = hex_rgb01("#131620")
    c_black_hi = hex_rgb01("#1f2536")
    c_red      = hex_rgb01("#c81e2b")
    c_red_sh   = hex_rgb01("#8f131d")
    c_red_hi   = hex_rgb01("#de2c3a")
    c_indigo   = hex_rgb01("#233d82")
    c_indigo_d = hex_rgb01("#152759")
    c_indigo_h = hex_rgb01("#2e4fa0")
    c_lip      = hex_rgb01("#1a2b5c")
    c_brow     = hex_rgb01("#0b1228")
    c_white    = hex_rgb01("#eef2f8")

    def paint_nightcrawler(X, Y, Z, NY, FS):
        rgb = np.empty(X.shape + (3,), dtype=np.float32)
        rgb[:] = c_black

        ax = np.abs(X)
        is_head = np.isin(FS, list(FS_HEAD_ALL))
        is_uarm = np.isin(FS, [20, 21])
        is_farm = np.isin(FS, [11, 12])
        is_hands = np.isin(FS, list(FS_HAND_L_ALL | FS_HAND_R_ALL))

        # Subtle matte charcoal-navy athletic contour shading on black suit
        suit_hi = (Z > 0.35) & (~is_head) & (~is_hands) & (NY < -0.22)
        rgb[suit_hi] = c_black * 0.72 + c_black_hi * 0.28

        # Iconic Sharp Crimson-Red Chest & Back V-Panel!
        v_z_min = 0.935
        v_half_w = 0.008 + np.maximum(0.0, Z - v_z_min) * 0.435
        in_torso = (~is_head) & (~is_farm) & (~is_hands) & (Z >= v_z_min) & (Z <= 1.435)
        v_front = in_torso & (Y < 0.015) & (ax <= v_half_w)
        v_back_hw = 0.008 + np.maximum(0.0, Z - 0.965) * 0.44
        v_back = in_torso & (Y >= 0.015) & (Z >= 0.965) & (ax <= v_back_hw)
        red_sh_cap = is_uarm & (Z > 1.292)
        red_panel = v_front | v_back | red_sh_cap

        rgb[red_panel] = c_red
        chest_hi = v_front & (Z > 1.18) & (Z < 1.35) & (NY < -0.35)
        rgb[chest_hi] = c_red * 0.74 + c_red_hi * 0.26
        v_edge_f = in_torso & (Y < 0.015) & (np.abs(ax - v_half_w) < 0.0065) & (Z >= v_z_min - 0.005)
        v_edge_b = in_torso & (Y >= 0.015) & (Z >= 0.960) & (np.abs(ax - v_back_hw) < 0.0065)
        rgb[v_edge_f | v_edge_b] = c_red_sh

        st_line = v_front & (Z > 1.17) & (Z < 1.35) & (ax < 0.006)
        rgb[st_line] = c_red * 0.76 + c_red_sh * 0.24

        # White underpaint strictly inside glove & boot zones
        glove_zone = is_hands | (is_farm & (Z < 0.992))
        rgb[glove_zone] = c_white
        rgb[Z < 0.345] = c_white * 0.94

        # Deep Velvety Indigo-Blue Skin on Neck & Head!
        neck_skin = (~is_head) & (Z > 1.392) & (ax < 0.088)
        rgb[is_head | neck_skin] = c_indigo

        front_h = is_head & (Y < -0.040)
        cheek_hi = front_h & (ax > 0.018) & (ax < 0.056) & (Z > 1.525) & (Z < 1.568) & (Y < -0.090)
        rgb[cheek_hi] = c_indigo * 0.72 + c_indigo_h * 0.28
        jaw_sh = is_head & (Z < 1.490) & (Z > 1.430) & (ax > 0.025)
        rgb[jaw_sh] = c_indigo * 0.74 + c_indigo_d * 0.26

        # Deep indigo eye sockets so glowing yellow eyes POP!
        eye_sock = front_h & ((((ax - 0.032) / 0.024) ** 2 + ((Z - 1.577) / 0.0145) ** 2) < 1.0)
        rgb[eye_sock] = c_indigo * 0.40 + c_indigo_d * 0.60
        eyelids = np.isin(FS, list(FS_EYELIDS))
        rgb[eyelids] = c_indigo_d * 0.72

        brow_z = 1.592 + 0.009 * np.clip((ax - 0.010) / 0.044, 0.0, 1.0) - 0.004 * np.clip(1.0 - ax / 0.024, 0.0, 1.0)
        brow = front_h & (ax > 0.009) & (ax < 0.056) & (np.abs(Z - brow_z) < 0.0046) & (Y < -0.102)
        rgb[brow] = c_brow

        lips = (FS == 8) & (Y < -0.102)
        rgb[lips] = c_lip
        collar_rim = (~is_head) & (Z >= 1.384) & (Z <= 1.396) & (ax < 0.095)
        rgb[collar_rim] = c_red_sh

        return rgb

    hero.paint_body_uv_texture("hero_nightcrawler", paint_nightcrawler, res=1024, roughness=0.76, metallic=0.0, coat=0.0, mobile_mat_type=0)
    hero.paint_eyeballs(glow_hex="#fde047", glow_strength=3.5)

    # 2. Calibrated Matte-Satin PBR Materials
    mat_indigo_skin = make_pbr_mat("NightcrawlerSkin",  "#233d82", metallic=0.0,  roughness=0.76, coat=0.0, specular=0.22, mobile_mat_type=0)
    mat_dark_hair   = make_pbr_mat("NightcrawlerHair",  "#0e1428", metallic=0.0,  roughness=0.78, coat=0.0, specular=0.20, mobile_mat_type=0)
    mat_red_pad     = make_pbr_mat("NightcrawlerRed",   "#c81e2b", metallic=0.02, roughness=0.72, coat=0.0, specular=0.24, mobile_mat_type=0)
    mat_white       = make_pbr_mat("NightcrawlerWhite", "#eef2f8", metallic=0.0,  roughness=0.72, coat=0.0, specular=0.24, mobile_mat_type=0)
    mat_sole        = make_pbr_mat("NightcrawlerSole",  "#181d28", metallic=0.02, roughness=0.84, coat=0.0, specular=0.18, mobile_mat_type=0)

    # 3. Crisp White Athletic Acrobatic Boots (top_z=0.35) + Subtle Split-Toe Accent + Cuffed White Gloves!
    hero.build_fitted_boots(
        "NCBoots",
        mat_white,
        top_z=0.35,
        cuff_flare=0.016,
        sole_mat=mat_sole,
    )
    for side in ("L", "R"):
        bf_obj = bpy.data.objects.get(f"NCBoots_BootFoot_{side}")
        if bf_obj is not None:
            pts_f = [v.co for v in bf_obj.data.vertices]
            min_y = min(p.y for p in pts_f)
            cx_f = sum(p.x for p in pts_f) / len(pts_f)
            for v in bf_obj.data.vertices:
                if v.co.y < min_y + 0.048 * hs and abs(v.co.x - cx_f) < 0.015 * hs:
                    w_y = max(0.0, (min_y + 0.048 * hs - v.co.y) / (0.048 * hs))
                    w_x = math.cos((v.co.x - cx_f) / (0.015 * hs) * math.pi * 0.5)
                    v.co.y += 0.014 * hs * (w_y ** 1.4) * w_x
            bf_obj.data.update()

    hero.extract_shell(
        "NCGloves",
        lambda rx, ry, rz, fs: (fs in FS_HAND_L_ALL) or (fs in FS_HAND_R_ALL) or ((fs in (11, 12)) and rz < 0.992),
        mat_white,
        offset=0.0038,
        thickness=0.0058,
        cuff_z_band=(0.946, 0.992),
        cuff_flare=0.017,
        smooth_iters=2,
    )

    # 4. Sleek Structured Sculpted Crimson-Red Shoulder Epaulettes (crisp tailored silhouette, NOT puffy pillows!)
    sh_pads = hero.extract_shell(
        "NCShoulderPads",
        lambda rx, ry, rz, fs: (
            ((fs in (20, 21)) and (1.292 <= rz <= 1.425))
            or ((fs == 1) and (abs(rx) > 0.122) and (1.340 <= rz <= 1.430))
        ),
        mat_red_pad,
        offset=0.0065,
        thickness=0.0095,
        cuff_z_band=(1.320, 1.415),
        cuff_flare=0.014,
        smooth_iters=3,
    )
    if sh_pads is not None:
        # Shape crisp structured upward-outer comic epaulette wings (tailored ridge!)
        for v in sh_pads.data.vertices:
            rx = abs(v.co.x) / hs
            rz = v.co.z / hs
            if rx > 0.145 and rz > 1.335:
                w_x = min(1.0, (rx - 0.145) / 0.065)
                w_z = min(1.0, (rz - 1.335) / 0.055)
                v.co.z += 0.024 * hs * w_x * w_z
                v.co.x += math.copysign(0.020 * hs * w_x * w_z, v.co.x)
        sh_pads.data.update()

    # 5. Organic Swept Tousled Blue-Black Hair (ZERO vertical comb spikes!) + Clean Pointed Elfin Ears!
    _build_organic_tousled_hair(hero, "NCHair", mat_dark_hair, style="nightcrawler")

    hb = hero.get_head_bounds()
    for sgn, sname in ((-1.0, "R"), (1.0, "L")):
        ear_pts = [
            v.co for vi, v in enumerate(hero.body.data.vertices)
            if (hero.vert_fs[vi] & FS_EARS) and (v.co.x * sgn > 0.02 * hs)
        ]
        if ear_pts:
            e_root = sum(ear_pts, Vector()) / len(ear_pts)
            e_root.x -= sgn * 0.008 * hs
        else:
            e_root = Vector((sgn * hb["width"] * 0.45, hb["center"].y + 0.008 * hs, hb["eye_z"] - 0.008 * hs))

        bm_ear = bmesh.new()
        e_pts = [
            e_root,
            e_root + Vector((sgn * 0.022 * hs, 0.014 * hs, 0.008 * hs)),
            e_root + Vector((sgn * 0.044 * hs, 0.032 * hs, 0.022 * hs)),
            e_root + Vector((sgn * 0.062 * hs, 0.048 * hs, 0.036 * hs)),
        ]
        e_rads = [0.014 * hs, 0.0115 * hs, 0.0068 * hs, 0.0018 * hs]
        sp_p, sp_r = _sample_catmull_rom(e_pts, e_rads, samples_per_seg=3)
        _loft_tube(bm_ear, sp_p, sp_r, segs=8, aspect_x=0.55, aspect_y=1.35, up_hint=Vector((0, 0, 1)))
        hero.attach_rigid_to_bone(_make_bmesh_obj(f"NCElfinEar_{sname}", bm_ear, mat_indigo_skin, smooth=True), "head")

    # 6. DYNAMIC BAMF! CROUCHED TELEPORTATION LUNGE POSE (2-Bone IK!)
    pose_angles = {
        "pelvis": (-22,  14, 0),
        "spine":  (-14,  10, 0),
        "chest":  (-10,  10, 0),
        "neck":   ( 16, -10, 0),
        "head":   ( 24, -22, 0),
    }
    ik_targets = {
        "leg.L": {
            # Brought slightly tighter so BOTH boots perch 100% solidly inside the BAMF! smoke cloud & Oreo ring!
            "target": ( 0.19 * hs, -0.16 * hs, 0.08 * hs),
            "pole":   ( 0.36 * hs, -0.72 * hs, 0.46 * hs),
        },
        "leg.R": {
            "target": (-0.20 * hs,  0.15 * hs, 0.08 * hs),
            "pole":   (-0.40 * hs, -0.54 * hs, 0.44 * hs),
        },
        "arm.R": {
            "target":     (-0.24 * hs, -0.44 * hs, 0.84 * hs),
            "pole":       (-0.62 * hs,  0.12 * hs, 0.98 * hs),
            "hand_euler": (-10.0, 0.0, 0.0),
        },
        "arm.L": {
            "target":     ( 0.44 * hs,  0.10 * hs, 0.90 * hs),
            "pole":       ( 0.62 * hs,  0.46 * hs, 1.04 * hs),
            "hand_euler": (12.0, 0.0, 0.0),
        },
    }
    bones = hero.pose_and_finalize(
        pose_angles=pose_angles,
        target_scale=0.88,
        floor_z=0.102,
        pelvis_offset=(0.0, 0.0, -0.27 * hs),
        ik_targets=ik_targets,
        level_feet=("L", "R"),
        hand_twists={"L": 14.0, "R": -18.0},
    )

    # 7. ICONIC PREHENSILE SPADE TAIL (Parallel-transport S-curve sweeping dynamically from lower back!)
    pel_h = bones["pelvis"]["head"]
    pel_t = bones["pelvis"]["tail"]
    sacrum_z = pel_h.z * 0.64 + pel_t.z * 0.36
    back_pts = [
        v.co for v in hero.body.data.vertices
        if abs(v.co.z - sacrum_z) < 0.045 and abs(v.co.x - pel_h.x) < 0.055 and v.co.y > pel_h.y
    ]
    tail_y = (max(p.y for p in back_pts) - 0.022) if back_pts else (pel_h.y + 0.070)
    t_root = Vector((pel_h.x, tail_y, sacrum_z))

    tail_ctrl = [
        t_root,
        t_root + Vector(( 0.03,  0.14, -0.05)),
        t_root + Vector(( 0.14,  0.26, -0.02)),
        t_root + Vector(( 0.28,  0.25,  0.14)),
        t_root + Vector(( 0.34,  0.11,  0.34)),
        t_root + Vector(( 0.25, -0.02,  0.48)),
        t_root + Vector(( 0.19, -0.10,  0.55)),
    ]
    tail_rads = [0.025, 0.0195, 0.0165, 0.014, 0.012, 0.0095, 0.0072]
    t_pts, t_rads = _sample_catmull_rom(tail_ctrl, tail_rads, samples_per_seg=4)

    bm_tail = bmesh.new()
    frames = _loft_tube(bm_tail, t_pts, t_rads, segs=12, cap_start=True, cap_end=False, up_hint=Vector((0, 0, 1)))

    end_pt, end_tan, end_ax, end_ay = frames[-1]
    sp_fwd = end_tan.normalized()
    sp_wide = Vector((0.0, -0.25, 1.0)) - sp_fwd * Vector((0.0, -0.25, 1.0)).dot(sp_fwd)
    if sp_wide.length < 1e-4:
        sp_wide = end_ax
    sp_wide.normalize()
    sp_thk = sp_fwd.cross(sp_wide).normalized()

    bm_sp = bmesh.new()
    sp_len = 0.090
    sp_hw = 0.042
    sp_t = 0.0095
    v_neck  = bm_sp.verts.new(end_pt - sp_fwd * 0.012)
    v_barbL = bm_sp.verts.new(end_pt - sp_fwd * 0.018 + sp_wide * sp_hw)
    v_barbR = bm_sp.verts.new(end_pt - sp_fwd * 0.018 - sp_wide * sp_hw)
    v_midL  = bm_sp.verts.new(end_pt + sp_fwd * (sp_len * 0.26) + sp_wide * (sp_hw * 0.72))
    v_midR  = bm_sp.verts.new(end_pt + sp_fwd * (sp_len * 0.26) - sp_wide * (sp_hw * 0.72))
    v_tip   = bm_sp.verts.new(end_pt + sp_fwd * sp_len)
    v_top   = bm_sp.verts.new(end_pt + sp_fwd * (sp_len * 0.24) + sp_thk * sp_t)
    v_bot   = bm_sp.verts.new(end_pt + sp_fwd * (sp_len * 0.24) - sp_thk * sp_t)

    sp_ring = [v_neck, v_barbL, v_midL, v_tip, v_midR, v_barbR]
    for k in range(len(sp_ring)):
        nk = (k + 1) % len(sp_ring)
        bm_sp.faces.new((v_top, sp_ring[k], sp_ring[nk]))
        bm_sp.faces.new((v_bot, sp_ring[nk], sp_ring[k]))

    hero.add_post_prop(_make_bmesh_obj("NCTailShaft", bm_tail, mat_indigo_skin, smooth=True))
    hero.add_post_prop(_make_bmesh_obj("NCTailSpade", bm_sp, mat_indigo_skin, smooth=False))

    # 8. SCULPTURAL BILLOWING MATTE-VELVETY PURPLE-VIOLET BAMF! BRIMSTONE SMOKE CLOUD PLINTH (radius <= 0.40!)
    fb = hero.get_posed_mesh_bounds(lambda n: "bootfoot" in n.lower() or "sole" in n.lower())
    px = max(-0.02, min(0.02, fb["center"].x))
    py = max(-0.02, min(0.02, fb["center"].y))
    foot_z = fb["min"].z

    mat_bamf_base = make_pbr_mat("BamfCloudBase",  "#3b166e", metallic=0.0, roughness=0.92, coat=0.0, specular=0.04, mobile_mat_type=0)
    mat_bamf_dark = make_pbr_mat("BamfSmokeDark",  "#581ca8", metallic=0.0, roughness=0.94, coat=0.0, specular=0.04, alpha=0.72, mobile_mat_type=4)
    mat_bamf_mid  = make_pbr_mat("BamfSmokeMid",   "#7e22ce", metallic=0.0, roughness=0.94, coat=0.0, specular=0.04, alpha=0.58, emission_hex="#6b21a8", emission_strength=0.35, mobile_mat_type=4)
    mat_bamf_mag  = make_pbr_mat("BamfSmokeMag",   "#c026d3", metallic=0.0, roughness=0.92, coat=0.0, specular=0.04, alpha=0.48, emission_hex="#a855f7", emission_strength=0.58, mobile_mat_type=4)
    mat_bamf_glow = make_pbr_mat("BamfBrimGlow",   "#f5d0fe", metallic=0.0, roughness=0.25, emission_hex="#e879f9", emission_strength=3.8, mobile_mat_type=3)

    # Low clean dark-violet plinth collar seated strictly inside Oreo ring (R=0.360)
    hero.add_post_prop(_add_diorama_disc("NCBamfBaseDisc", 0.360, 0.036, mat_bamf_base, segs=22, z_base=0.0, center_xy=(px, py), bevel=0.008))

    # Rich layered billowing comic BAMF! smoke cloud puffs cradling BOTH boots (NO flat pancake, NO peeking polka-dots!)
    billow_specs = [
        # Lower grounding dark-violet cloud bank solidly supporting both boots (top ~ foot_z + 0.002)
        (Vector((px + 0.00, py + 0.00, 0.056)), 0.175, (1.28, 1.24, 0.44), mat_bamf_base),
        (Vector((px + 0.16, py - 0.12, 0.064)), 0.128, (1.18, 1.12, 0.52), mat_bamf_base),
        (Vector((px - 0.16, py + 0.12, 0.068)), 0.132, (1.18, 1.14, 0.56), mat_bamf_base),
        # Mid-ring billowing translucent violet/purple vapor lobes tightly nested around perimeter (max R <= 0.395!)
        (Vector((px + 0.23, py + 0.04, 0.095)), 0.112, (1.12, 1.08, 0.80), mat_bamf_dark),
        (Vector((px - 0.23, py - 0.02, 0.098)), 0.114, (1.12, 1.08, 0.84), mat_bamf_dark),
        (Vector((px + 0.04, py - 0.23, 0.082)), 0.110, (1.22, 1.02, 0.72), mat_bamf_dark),
        (Vector((px - 0.03, py + 0.23, 0.116)), 0.118, (1.24, 1.02, 0.88), mat_bamf_dark),
        (Vector((px + 0.18, py - 0.20, 0.084)), 0.098, (1.12, 1.04, 0.72), mat_bamf_mid),
        (Vector((px - 0.18, py - 0.19, 0.088)), 0.102, (1.12, 1.04, 0.76), mat_bamf_mid),
        (Vector((px + 0.19, py + 0.18, 0.125)), 0.102, (1.10, 1.06, 0.92), mat_bamf_mid),
        (Vector((px - 0.20, py + 0.17, 0.130)), 0.104, (1.10, 1.06, 0.94), mat_bamf_mid),
        # Upper swirling magenta-violet BAMF! smoke crests curling behind ankles/calves!
        (Vector((px - 0.14, py + 0.22, 0.182)), 0.078, (1.08, 1.02, 1.04), mat_bamf_mag),
        (Vector((px + 0.16, py + 0.18, 0.176)), 0.074, (1.06, 1.00, 1.02), mat_bamf_mag),
        (Vector((px - 0.24, py + 0.06, 0.156)), 0.072, (1.04, 1.02, 1.02), mat_bamf_mag),
    ]
    for bi, (bp, br, bsc, bmat) in enumerate(billow_specs):
        hero.add_post_prop(add_sphere_part(f"NCBamfBillow_{bi}", bp, br, bmat, segs=12, rings=8, scale_vec=bsc))

    # Glowing Magenta-Violet Brimstone Energy Cracks emerging cleanly between smoke billows!
    for k in range(6):
        ang = k * (math.pi / 3.0) + 0.30
        bm_cr = bmesh.new()
        cr_ctrl = [
            Vector((px + math.cos(ang) * 0.04,        py + math.sin(ang) * 0.04,        foot_z + 0.002)),
            Vector((px + math.cos(ang + 0.14) * 0.15, py + math.sin(ang + 0.14) * 0.15, foot_z + 0.008)),
            Vector((px + math.cos(ang - 0.10) * 0.26, py + math.sin(ang - 0.10) * 0.26, 0.095)),
            Vector((px + math.cos(ang + 0.04) * 0.33, py + math.sin(ang + 0.04) * 0.33, 0.052)),
        ]
        cp, cr = _sample_catmull_rom(cr_ctrl, [0.007, 0.0095, 0.007, 0.0025], samples_per_seg=3)
        _loft_tube(bm_cr, cp, cr, segs=6, aspect_x=0.65, aspect_y=1.45, up_hint=Vector((0, 0, 1)))
        hero.add_post_prop(_make_bmesh_obj(f"NCBrimCrack_{k}", bm_cr, mat_bamf_glow, smooth=True))

    # 3 graceful curling translucent magenta-violet BAMF! vapor tendrils rising around his flanks/rear!
    for wi, (sx, sy, dz, mat_w) in enumerate([
        (-0.24,  0.14, 0.34, mat_bamf_mag),
        ( 0.24,  0.10, 0.30, mat_bamf_mid),
        (-0.04,  0.25, 0.26, mat_bamf_mag),
    ]):
        bm_w = bmesh.new()
        w_ctrl = [
            Vector((px + sx * 0.76, py + sy * 0.76, 0.09)),
            Vector((px + sx * 1.00, py + sy * 1.02, 0.09 + dz * 0.38)),
            Vector((px + sx * 0.88, py + sy * 1.14, 0.09 + dz * 0.74)),
            Vector((px + sx * 1.02, py + sy * 1.00, 0.09 + dz)),
        ]
        wp, wr = _sample_catmull_rom(w_ctrl, [0.034, 0.024, 0.014, 0.003], samples_per_seg=4)
        _loft_tube(bm_w, wp, wr, segs=8, aspect_x=0.72, aspect_y=1.35)
        hero.add_post_prop(_make_bmesh_obj(f"NCBamfWisp_{wi}", bm_w, mat_w, smooth=True))

    ground_scene_objects(hero.all_objs, 0.0)
    export_hero_dual("hero_nightcrawler", hero.all_objs, models_dir, mobile_dir, mobile_target_tris=1850)
    if audit_dir:
        render_hero_verification_sheet(
            "hero_nightcrawler",
            os.path.join(models_dir, "hero_nightcrawler.glb"),
            os.path.join(audit_dir, "hero_nightcrawler_sheet.png"),
            os.path.join(models_dir, "clix_base.glb"),
        )


# ===========================================================================
# 2. HERO GAMBIT — 90s X-Men Ragin' Cajun (Athletic, height_mult=1.01)
# ===========================================================================
def build_hero_gambit(models_dir, mobile_dir, audit_dir=None):
    hero = StudioHero(
        archetype="athletic",
        height_mult=1.01,
        hand_styles={"L": "grip", "R": "open"},
        expression={"brow": 0.55},
    )
    hs = hero.total_scale

    exposed_finger_fs = set()
    for side in ("L", "R"):
        for fname in ("thumb", "index", "middle", "ring", "pinky"):
            exposed_finger_fs.update(FINGER_SETS[side][fname][1:])

    # 1. Iconic 90s Comic Gambit 1024x1024 UV Painting (deeper metallic magenta + richer warm Cajun skin!)
    c_char     = hex_rgb01("#1a1d27")
    c_char_hi  = hex_rgb01("#2a2f40")
    c_char_dk  = hex_rgb01("#10121a")
    c_mag      = hex_rgb01("#9c1c5d")
    c_mag_hi   = hex_rgb01("#c9307e")
    c_mag_sh   = hex_rgb01("#520b30")
    c_blue_acc = hex_rgb01("#1d4ed8")
    c_skin     = hex_rgb01("#d9a27e")
    c_skin_sh  = hex_rgb01("#b57b58")
    c_stubble  = hex_rgb01("#543a2e")
    c_lip      = hex_rgb01("#a26054")
    c_brow     = hex_rgb01("#4a2214")

    def paint_gambit(X, Y, Z, NY, FS):
        rgb = np.empty(X.shape + (3,), dtype=np.float32)
        rgb[:] = c_char

        ax = np.abs(X)
        is_head = np.isin(FS, list(FS_HEAD_ALL))
        is_ears = np.isin(FS, list(FS_EARS))
        is_arms = np.isin(FS, [20, 21, 11, 12])
        is_exp_fingers = np.isin(FS, list(exposed_finger_fs))

        leg_hi = (Z < 0.94) & (NY < -0.25)
        rgb[leg_hi] = c_char * 0.72 + c_char_hi * 0.28

        # Rich Metallic Magenta-Pink Segmented Chest Armor & Abdominal Ribs
        front_torso = (Y < -0.04) & (~is_head) & (~is_arms) & (Z >= 0.945) & (Z <= 1.385)
        armor_hw = 0.088 + np.clip((Z - 0.95) / 0.36, 0.0, 1.0) * 0.068
        in_cuirass = front_torso & (ax <= armor_hw)
        rgb[in_cuirass] = c_mag

        pec_hi = in_cuirass & (Z > 1.21) & (Z < 1.34) & (NY < -0.35)
        rgb[pec_hi] = c_mag * 0.56 + c_mag_hi * 0.44
        rib_zs = (1.335, 1.200, 1.148, 1.096, 1.044, 0.992)
        grooves = np.zeros_like(in_cuirass)
        for rz_g in rib_zs:
            curve_off = 0.012 * np.clip(ax / 0.12, 0.0, 1.0) if rz_g >= 1.20 else -0.008 * np.clip(ax / 0.10, 0.0, 1.0)
            grooves |= in_cuirass & (np.abs(Z - (rz_g + curve_off)) < 0.0055)
        rib_hi = np.zeros_like(in_cuirass)
        for rz_g in (1.148, 1.096, 1.044, 0.992):
            curve_off = -0.008 * np.clip(ax / 0.10, 0.0, 1.0)
            rib_hi |= in_cuirass & (Z > (rz_g + curve_off + 0.007)) & (Z < (rz_g + curve_off + 0.022)) & (ax < armor_hw - 0.012)
        rgb[rib_hi] = c_mag * 0.62 + c_mag_hi * 0.38
        sternum_split = in_cuirass & (Z > 0.98) & (Z < 1.33) & (ax < 0.0055)
        cuirass_border = front_torso & (np.abs(ax - armor_hw) < 0.0075)
        rgb[grooves | sternum_split] = c_mag_sh * 0.68 + c_char_dk * 0.32
        rgb[cuirass_border] = c_char_dk

        waist_band = (~is_head) & (~is_arms) & (Z >= 0.920) & (Z <= 0.952) & (ax < 0.175)
        rgb[waist_band] = c_char_dk
        hip_stripe = (Y < -0.03) & (Z >= 0.855) & (Z <= 0.922) & (ax > 0.068) & (ax < 0.145)
        rgb[hip_stripe] = c_blue_acc * 0.62 + c_char * 0.38

        rgb[is_exp_fingers] = c_skin

        # Signature Matte-Black Open-Top Head Sock / Cowl wrapping neck, ears, jaw & cheeks!
        neck_cowl = (~is_head) & (Z > 1.375) & (ax < 0.095)
        rgb[is_head | neck_cowl] = c_char_dk

        front_h = is_head & (Y < -0.048) & (~is_ears)
        face_hw = 0.040 + 0.022 * np.clip((Z - 1.470) / 0.115, 0.0, 1.0)
        face_open = front_h & (Z > 1.462) & (Z < 1.622) & (ax < face_hw)
        rgb[face_open] = c_skin

        cowl_rim = front_h & (Z > 1.454) & (Z < 1.615) & (ax >= face_hw) & (ax < face_hw + 0.008)
        rgb[cowl_rim] = c_char_dk * 0.7

        # Light rakish Cajun stubble across jaw, chin & upper lip
        stubble_zone = face_open & (Z < 1.524 - 0.14 * ax) & (Y < -0.070)
        grain = 0.5 + 0.5 * np.sin(X * 860.0 + Z * 640.0) * np.cos(Y * 720.0 - X * 510.0)
        stubble_w = np.clip((1.524 - 0.14 * ax - Z) / 0.025, 0.0, 1.0) * (0.24 + 0.15 * grain)
        rgb[stubble_zone] = (
            rgb[stubble_zone] * (1.0 - stubble_w[stubble_zone, None])
            + c_stubble * stubble_w[stubble_zone, None]
        )

        # Cheek warmth & deeper eye socket shading so his jet-black/glowing-crimson eyes POP!
        cheek = face_open & (ax > 0.020) & (ax < 0.056) & (Z > 1.522) & (Z < 1.564) & (Y < -0.088)
        cheek_warm = np.clip(c_skin * np.array([1.00, 0.84, 0.76], dtype=np.float32), 0.0, 1.0)
        rgb[cheek] = rgb[cheek] * 0.78 + cheek_warm * 0.22

        eye_sh = face_open & ((((ax - 0.032) / 0.022) ** 2 + ((Z - 1.577) / 0.013) ** 2) < 1.0)
        rgb[eye_sh] = rgb[eye_sh] * 0.68 + c_skin_sh * 0.32
        eyelids = np.isin(FS, list(FS_EYELIDS)) & (Y < -0.095)
        rgb[eyelids] = c_char_dk * 0.55 + c_skin_sh * 0.45

        brow_curve = 1.594 + 0.006 * np.sin(np.clip((ax - 0.011) / 0.043, 0.0, 1.0) * math.pi) - 0.005 * np.clip(1.0 - ax / 0.025, 0.0, 1.0)
        brow = face_open & (ax > 0.010) & (ax < 0.055) & (np.abs(Z - brow_curve) < 0.0045) & (Y < -0.104)
        rgb[brow] = rgb[brow] * 0.14 + c_brow * 0.86

        lips = (FS == 8) & (Y < -0.104)
        rgb[lips] = c_skin * 0.30 + c_lip * 0.70

        return rgb

    hero.paint_body_uv_texture("hero_gambit", paint_gambit, res=1024, roughness=0.74, metallic=0.0, coat=0.0, mobile_mat_type=0)

    # 100% glTF-Native Dramatic Glowing Crimson Irises on Pitch-Black Sclera!
    hero.paint_eyeballs(sclera_hex="#0c0a10", iris_hex="#dc2626", pupil_hex="#ff4d6d")
    mat_eye_sclera = make_pbr_mat("GambitEyeSclera", "#07060b", metallic=0.0, roughness=0.14, coat=0.0, mobile_mat_type=0)
    mat_eye_iris   = make_pbr_mat("GambitEyeIris",   "#dc2626", metallic=0.0, roughness=0.14, emission_hex="#ef4444", emission_strength=3.6, mobile_mat_type=3)
    mat_eye_pupil  = make_pbr_mat("GambitEyePupil",  "#ff5c7c", metallic=0.0, roughness=0.12, emission_hex="#ff4d6d", emission_strength=4.6, mobile_mat_type=3)
    for eo in (hero.eye_l, hero.eye_r):
        me_e = eo.data
        pts_e = [v.co for v in me_e.vertices]
        c_e = sum(pts_e, Vector()) / len(pts_e)
        me_e.materials.clear()
        me_e.materials.append(mat_eye_sclera)  # slot 0
        me_e.materials.append(mat_eye_iris)    # slot 1
        me_e.materials.append(mat_eye_pupil)   # slot 2
        for poly in me_e.polygons:
            pc = sum((me_e.vertices[vi].co for vi in poly.vertices), Vector()) / len(poly.vertices)
            fwd = -(pc - c_e).normalized().y
            if fwd > 0.945:
                poly.material_index = 2
            elif fwd > 0.775:
                poly.material_index = 1
            else:
                poly.material_index = 0

    # 2. Calibrated PBR Materials
    mat_coat        = make_pbr_mat("GambitTrenchCoat", "#7c5335", metallic=0.0,  roughness=0.78, coat=0.0, specular=0.20, mobile_mat_type=0)
    mat_coat_dark   = make_pbr_mat("GambitCoatLapel",  "#634027", metallic=0.0,  roughness=0.80, coat=0.0, specular=0.18, mobile_mat_type=0)
    mat_cowl        = make_pbr_mat("GambitHeadSock",   "#14161f", metallic=0.02, roughness=0.76, coat=0.0, specular=0.20, mobile_mat_type=0)
    mat_auburn_hair = make_pbr_mat("GambitHair",       "#6d351e", metallic=0.0,  roughness=0.76, coat=0.0, specular=0.22, mobile_mat_type=0)
    mat_boot_dark   = make_pbr_mat("GambitBootMetal",  "#282d38", metallic=0.74, roughness=0.32, coat=0.18, mobile_mat_type=1)
    mat_silver      = make_pbr_mat("GambitSilver",     "#d8e1eb", metallic=0.90, roughness=0.22, coat=0.28, mobile_mat_type=1)
    mat_staff_grip  = make_pbr_mat("GambitStaffGrip",  "#20242e", metallic=0.12, roughness=0.70, coat=0.0, mobile_mat_type=0)
    mat_sole        = make_pbr_mat("GambitSole",       "#14171f", metallic=0.02, roughness=0.84, coat=0.0, mobile_mat_type=0)
    mat_glove       = make_pbr_mat("GambitGloves",     "#1a1d26", metallic=0.02, roughness=0.76, coat=0.0, mobile_mat_type=0)
    mat_card_glow   = make_pbr_mat("GambitCardGlow",   "#ec4899", metallic=0.0,  roughness=0.18, emission_hex="#ec4899", emission_strength=3.8, mobile_mat_type=3)
    mat_card_face   = make_pbr_mat("GambitCardFace",   "#fdf2f8", metallic=0.0,  roughness=0.25, emission_hex="#fbcfe8", emission_strength=0.65, mobile_mat_type=3)
    mat_card_pip    = make_pbr_mat("GambitCardPip",    "#be123c", metallic=0.0,  roughness=0.25, emission_hex="#f43f5e", emission_strength=0.95, mobile_mat_type=3)

    # 3. Sleek Metallic Calf Greaves & Boots + Gleaming Silver Shin-Armor Plates + Dark Fingerless Gloves!
    hero.build_fitted_boots(
        "GambitBoots",
        mat_boot_dark,
        top_z=0.39,
        cuff_flare=0.014,
        sole_mat=mat_sole,
        trim_mat=mat_silver,
        trim_band=0.024,
        armor_style=True,
    )
    hero.extract_shell(
        "GambitSilverShins",
        lambda rx, ry, rz, fs: (fs in (15, 16)) and (0.125 <= rz <= 0.405) and (ry < 0.032),
        mat_silver,
        offset=0.0115,
        thickness=0.0075,
        smooth_iters=2,
    )
    hero.extract_shell(
        "GambitKneePlates",
        lambda rx, ry, rz, fs: (fs in (15, 16, 23, 24)) and (0.415 <= rz <= 0.485) and (ry < -0.012),
        mat_silver,
        offset=0.012,
        thickness=0.008,
        smooth_iters=2,
    )

    prox_finger_fs = set()
    for side in ("L", "R"):
        for fname in ("thumb", "index", "middle", "ring", "pinky"):
            prox_finger_fs.add(FINGER_SETS[side][fname][0])
    hero.extract_shell(
        "GambitFingerlessGloves",
        lambda rx, ry, rz, fs: (fs in (9, 10)) or (fs in prox_finger_fs) or ((fs in (11, 12)) and rz < 0.962),
        mat_glove,
        offset=0.004,
        thickness=0.0055,
        smooth_iters=2,
    )

    # 4. Sculpted Open-Top Head Sock Rim + Lush 90s Tousled Auburn-Chestnut Hair (ZERO comb spikes!)
    hero.extract_shell(
        "GambitHeadSockShell",
        lambda rx, ry, rz, fs: (
            ((fs in FS_HEAD_ALL) and (rz < 1.592) and ((ry > -0.055) or (abs(rx) > 0.054) or (rz < 1.464)))
            or ((fs == 1) and (rz > 1.385) and (abs(rx) < 0.095))
        ),
        mat_cowl,
        offset=0.0032,
        thickness=0.0048,
        smooth_iters=3,
    )
    _build_organic_tousled_hair(hero, "GambitHair", mat_auburn_hair, style="gambit")

    # 5. UPPER BROWN TRENCH COAT (Rigged via extract_shell BEFORE posing — ZERO arm clipping!)
    #    Clean crisp front opening down chest & abs + sleeved arms reaching down to wrists!
    hero.extract_shell(
        "GambitCoatUpper",
        lambda rx, ry, rz, fs: (
            (fs in (20, 21))
            or ((fs in (11, 12)) and (rz >= 0.940))
            or (
                (fs in (1, 18, 19))
                and (0.925 <= rz <= 1.428)
                and not ((ry < -0.036) and (abs(rx) < (0.106 + max(0.0, rz - 1.15) * 0.14)))
            )
        ),
        mat_coat,
        offset=0.013,
        thickness=0.0115,
        cuff_z_band=(0.940, 0.985),
        cuff_flare=0.010,
        smooth_iters=3,
    )

    # Popped Trench-Coat Collar + Clean Non-Clipping Folded Front Lapels (proud of coat edge, ZERO z-fighting!)
    ch_h, ch_t, _ = hero.get_bone_rest_info("chest")
    collar_pts = [v.co for vi, v in enumerate(hero.body.data.vertices) if (1 in hero.vert_fs[vi]) and (1.35 * hs < v.co.z < 1.43 * hs)]
    col_cy = (sum(p.y for p in collar_pts) / len(collar_pts)) if collar_pts else ch_t.y
    col_base_z = 1.385 * hs

    bm_col = bmesh.new()
    c_segs = 22
    c_bot, c_mid, c_top = [], [], []
    for k in range(c_segs + 1):
        u = (k / float(c_segs)) * 2.0 - 1.0
        ang = math.pi * 0.5 + u * (math.pi * 0.78)
        ca, sa = math.cos(ang), math.sin(ang)
        back_w = max(0.0, sa)
        rx_b = 0.098 * hs
        ry_b = 0.090 * hs
        rx_t = (0.120 + 0.014 * back_w) * hs
        ry_t = (0.110 + 0.018 * back_w) * hs
        h_col = (0.068 + 0.044 * back_w) * hs
        z0 = col_base_z - 0.016 * (1.0 - back_w) * hs
        c_bot.append(bm_col.verts.new(Vector((ca * rx_b, col_cy + sa * ry_b, z0))))
        c_mid.append(bm_col.verts.new(Vector((ca * (rx_b * 0.5 + rx_t * 0.5), col_cy + sa * (ry_b * 0.5 + ry_t * 0.5), z0 + h_col * 0.52))))
        c_top.append(bm_col.verts.new(Vector((ca * rx_t, col_cy + sa * ry_t, z0 + h_col))))
    for ra, rb in ((c_bot, c_mid), (c_mid, c_top)):
        for k in range(c_segs):
            bm_col.faces.new((ra[k], ra[k + 1], rb[k + 1], rb[k]))
    o_col = _make_bmesh_obj("GambitCoatCollar", bm_col, mat_coat_dark, smooth=True)
    sol_col = o_col.modifiers.new("Solidify", 'SOLIDIFY')
    sol_col.thickness = 0.010 * hs
    sol_col.offset = 0.0
    sol_col.use_rim = True
    sol_col.use_even_offset = False
    apply_modifiers(o_col)
    set_smooth(o_col)
    hero.attach_rigid_to_bone(o_col, "chest")

    # Sculpted Front Trench Lapels sitting cleanly PROUD of the open coat edge (ZERO patchy intersection!)
    bm_lap = bmesh.new()
    for sgn in (-1.0, 1.0):
        l_in = [
            Vector((sgn * 0.092 * hs, -0.106 * hs, 1.385 * hs)),
            Vector((sgn * 0.112 * hs, -0.148 * hs, 1.280 * hs)),
            Vector((sgn * 0.116 * hs, -0.148 * hs, 1.135 * hs)),
            Vector((sgn * 0.110 * hs, -0.132 * hs, 0.960 * hs)),
        ]
        l_out = [
            Vector((sgn * 0.150 * hs, -0.088 * hs, 1.375 * hs)),
            Vector((sgn * 0.174 * hs, -0.132 * hs, 1.270 * hs)),
            Vector((sgn * 0.158 * hs, -0.136 * hs, 1.140 * hs)),
            Vector((sgn * 0.132 * hs, -0.124 * hs, 0.960 * hs)),
        ]
        vin = [bm_lap.verts.new(p) for p in l_in]
        vout = [bm_lap.verts.new(p) for p in l_out]
        for k in range(3):
            if sgn > 0:
                bm_lap.faces.new((vin[k], vout[k], vout[k + 1], vin[k + 1]))
            else:
                bm_lap.faces.new((vin[k], vin[k + 1], vout[k + 1], vout[k]))
    o_lap = _make_bmesh_obj("GambitCoatLapels", bm_lap, mat_coat_dark, smooth=True)
    sol_lap = o_lap.modifiers.new("Solidify", 'SOLIDIFY')
    sol_lap.thickness = 0.0085 * hs
    sol_lap.offset = 0.0
    sol_lap.use_rim = True
    sol_lap.use_even_offset = False
    apply_modifiers(o_lap)
    set_smooth(o_lap)
    hero.attach_rigid_to_bone(o_lap, "chest")

    # 6. SIGNATURE WEAPON 1: GLEAMING SEGMENTED SILVER BO STAFF (100% Locked inside Left Grip Hand!)
    hf_l = hero.get_hand_frame("L")
    grip_l = hf_l["grip_center"]
    s_dir = hf_l["grip_axis"].normalized()
    y_ax = (hf_l["finger_dir"] - s_dir * hf_l["finger_dir"].dot(s_dir)).normalized()
    x_ax = y_ax.cross(s_dir).normalized()
    s_rot = Matrix((x_ax, y_ax, s_dir)).transposed()

    staff_lo = 0.72 * hs
    staff_hi = 0.80 * hs
    staff_c = grip_l + s_dir * ((staff_hi - staff_lo) * 0.5)
    hero.attach_rigid_to_bone(
        add_faceted_cylinder(
            "GambitBoStaff", staff_c,
            0.0138 * hs, 0.0138 * hs, staff_lo + staff_hi, s_rot, mat_silver, segs=14, bevel=0.002 * hs,
        ),
        "hand.L",
    )
    hero.attach_rigid_to_bone(
        add_faceted_cylinder(
            "GambitStaffGrip", grip_l,
            0.0156 * hs, 0.0156 * hs, 0.22 * hs, s_rot, mat_staff_grip, segs=14, bevel=0.002 * hs,
        ),
        "hand.L",
    )
    for ri, off_s in enumerate((-0.66, -0.42, -0.18, 0.18, 0.44, 0.72)):
        hero.attach_rigid_to_bone(
            add_faceted_cylinder(
                f"GambitStaffRing_{ri}", grip_l + s_dir * (off_s * hs),
                0.0172 * hs, 0.0172 * hs, 0.022 * hs, s_rot, mat_boot_dark, segs=14, bevel=0.003 * hs,
            ),
            "hand.L",
        )
    for ei, end_off in enumerate((-staff_lo - 0.012 * hs, staff_hi + 0.012 * hs)):
        hero.attach_rigid_to_bone(
            add_faceted_cylinder(
                f"GambitStaffCap_{ei}", grip_l + s_dir * end_off,
                0.0148 * hs, 0.0120 * hs, 0.026 * hs, s_rot, mat_silver, segs=14, bevel=0.002 * hs,
            ),
            "hand.L",
        )

    # 7. SAVE EXACT RIGHT FINGERTIP PINCH ANCHOR FOR UPRIGHT FRONT-FACING 3-CARD FAN (ZERO edge-on cards!)
    hf_r = hero.get_hand_frame("R")
    idx_tip_fs = FINGER_SETS["R"]["index"][2]
    mid_tip_fs = FINGER_SETS["R"]["middle"][2]
    thm_tip_fs = FINGER_SETS["R"]["thumb"][2]
    tip_pts = [
        v.co for vi, v in enumerate(hero.body.data.vertices)
        if (idx_tip_fs in hero.vert_fs[vi]) or (mid_tip_fs in hero.vert_fs[vi]) or (thm_tip_fs in hero.vert_fs[vi])
    ]
    if tip_pts:
        card_pinch_rest = sum(tip_pts, Vector()) / len(tip_pts) + hf_r["palm_normal"] * (0.006 * hs)
    else:
        card_pinch_rest = hf_r["grip_center"] + hf_r["finger_dir"] * (0.055 * hs)
    hr_rest_h, _, hr_rest_r3 = hero.get_bone_rest_info("hand.R")
    card_pinch_local = hr_rest_r3.inverted() @ (card_pinch_rest - hr_rest_h)

    # 8. CONFIDENT 90s COMIC GAMBIT STANCE (2-Bone IK!)
    pose_angles = {
        "pelvis": (-6, -12,  2),
        "spine":  (-4, -10, -2),
        "chest":  (-2,  -8, -2),
        "neck":   ( 4,  10,  0),
        "head":   ( 4,  18, -4),
    }
    ik_targets = {
        "leg.L": {
            "target": ( 0.21 * hs, -0.17 * hs, 0.09 * hs),
            "pole":   ( 0.30 * hs, -0.68 * hs, 0.48 * hs),
        },
        "leg.R": {
            "target": (-0.22 * hs,  0.15 * hs, 0.09 * hs),
            "pole":   (-0.34 * hs, -0.44 * hs, 0.48 * hs),
        },
        "arm.L": {
            "target":     ( 0.42 * hs, -0.18 * hs, 0.96 * hs),
            "pole":       ( 0.66 * hs,  0.22 * hs, 1.06 * hs),
            "hand_euler": (-14.0, 0.0, 12.0),
        },
        "arm.R": {
            # Right hand raised clearly forward-outward presenting his upright glowing 3-card fan!
            "target":     (-0.32 * hs, -0.40 * hs, 1.18 * hs),
            "pole":       (-0.62 * hs,  0.12 * hs, 1.02 * hs),
            "hand_euler": (10.0, -24.0, 12.0),
        },
    }
    target_scale = 0.88
    bones = hero.pose_and_finalize(
        pose_angles=pose_angles,
        target_scale=target_scale,
        floor_z=0.056,
        pelvis_offset=(0.0, 0.0, -0.10 * hs),
        ik_targets=ik_targets,
        level_feet=("L", "R"),
        hand_twists={"L": -18.0, "R": 18.0},
    )

    # 8b. SIGNATURE WEAPON 2: UPRIGHT BOLD FANNED SPREAD OF 3 GLOWING NEON MAGENTA-PINK PLAYING CARDS!
    #     Locked directly into his exact posed right fingertips & facing boldly toward Front & 3/4 cameras!
    hr_posed_m = bones["hand.R"]["matrix"]
    pinch_w = bones["hand.R"]["head"] + (hr_posed_m.to_3x3() @ card_pinch_local) * target_scale + Vector((0.002, -0.004, 0.008))
    # Upright fan plane aimed smoothly between Front (-Y) and 3/4 (+X,-Y) so broad white+magenta faces shine!
    cf_n = Vector((0.22, -0.96, 0.14)).normalized()
    cf_up = (Vector((-0.14, 0.08, 0.99)) - cf_n * Vector((-0.14, 0.08, 0.99)).dot(cf_n)).normalized()
    cf_right = cf_up.cross(cf_n).normalized()
    c_basis = Matrix((cf_right, cf_n, cf_up)).transposed()

    card_w = 0.066 * target_scale
    card_h = 0.098 * target_scale
    card_t = 0.0044 * target_scale
    for ci, (fan_deg, depth_off) in enumerate([(-28.0, -0.0042 * target_scale), (0.0, 0.0), (28.0, 0.0042 * target_scale)]):
        fan_rot = c_basis @ Matrix.Rotation(math.radians(fan_deg), 3, 'Y')
        c_loc_up = fan_rot @ Vector((0, 0, 1))
        c_loc_n  = fan_rot @ Vector((0, 1, 0))
        c_center = pinch_w + c_loc_up * (card_h * 0.46) + c_loc_n * depth_off

        hero.add_post_prop(add_faceted_box(
            f"GambitCardGlow_{ci}", c_center,
            (card_w, card_t, card_h), fan_rot, mat_card_glow, bevel=0.0014 * target_scale,
        ))
        hero.add_post_prop(add_faceted_box(
            f"GambitCardFace_{ci}", c_center,
            (card_w * 0.80, card_t * 1.18, card_h * 0.84), fan_rot, mat_card_face, bevel=0.0008 * target_scale,
        ))
        pip_rot = fan_rot @ Matrix.Rotation(math.radians(45.0), 3, 'Y')
        hero.add_post_prop(add_faceted_box(
            f"GambitCardPip_{ci}", c_center,
            (card_w * 0.30, card_t * 1.38, card_w * 0.30), pip_rot, mat_card_pip, bevel=0.0006 * target_scale,
        ))
        for s_corner in (-1.0, 1.0):
            corner_p = c_center + (fan_rot @ Vector((s_corner * card_w * 0.26, 0.0, s_corner * card_h * 0.28)))
            hero.add_post_prop(add_faceted_box(
                f"GambitCardCorner_{ci}_{s_corner:+.0f}", corner_p,
                (card_w * 0.12, card_t * 1.36, card_w * 0.12), pip_rot, mat_card_pip, bevel=0.0004 * target_scale,
            ))

    # 9. SMOOTH WIND-SWEPT FLOWING OPEN LOWER TRENCH COAT SKIRTS (Sculpted AFTER posing — ZERO leg notch!)
    pel_t = bones["pelvis"]["tail"]
    waist_z = pel_t.z + 0.014
    coat_u = bpy.data.objects.get("GambitCoatUpper")
    if coat_u is not None:
        w_pts = [v.co for v in coat_u.data.vertices if abs(v.co.z - (pel_t.z + 0.005)) < 0.045 and v.co.y > pel_t.y - 0.14]
        w_cx = (sum(p.x for p in w_pts) / len(w_pts)) if w_pts else pel_t.x
        w_cy = (sum(p.y for p in w_pts) / len(w_pts)) if w_pts else pel_t.y
    else:
        w_cx, w_cy = pel_t.x, pel_t.y

    leg_pts = [
        v.co for vi, v in enumerate(hero.body.data.vertices)
        if (hero.vert_fs[vi] & {15, 16, 23, 24}) and (v.co.z < waist_z)
    ]

    bm_sk = bmesh.new()
    u_segs = 32
    v_segs = 18
    sk_len = waist_z - 0.165
    coat_yaw = math.radians(-12.0)
    grid = []
    for iv in range(v_segs + 1):
        tv = iv / float(v_segs)
        z_cur = waist_z - sk_len * (tv ** 0.96)
        wind_x = -0.105 * (tv ** 1.38)
        wind_y = 0.175 * (tv ** 1.24)
        rx_base = 0.162 + 0.152 * (tv ** 0.85)
        ry_base = 0.132 + 0.146 * (tv ** 0.88)
        half_span = math.radians(130.0 - 14.0 * tv)

        row = []
        for iu in range(u_segs + 1):
            tu = (iu / float(u_segs)) * 2.0 - 1.0
            ang = math.pi * 0.5 + coat_yaw + tu * half_span
            ca, sa = math.cos(ang), math.sin(ang)

            fold_env = max(0.0, (tv - 0.12) / 0.88)
            fold = (
                0.022 * math.sin(tu * math.pi * 4.5 + tv * 1.4)
                + 0.010 * math.cos(tu * math.pi * 7.0 - tv * 1.1)
            ) * (fold_env ** 1.1)
            edge_w = max(0.0, (abs(tu) - 0.65) / 0.35) ** 1.6
            edge_flare = 0.044 * edge_w * (tv ** 1.12)
            hem_lift = 0.032 * edge_w * (tv ** 1.6) + 0.010 * math.sin(tu * math.pi * 3.5) * (tv ** 1.8)

            px_v = w_cx + wind_x + ca * (rx_base + fold + edge_flare)
            py_v = w_cy + wind_y + sa * (ry_base + fold + edge_flare * 0.65)
            pz_v = max(0.095, z_cur + hem_lift)

            cand = Vector((px_v, py_v, pz_v))
            rad_dir = Vector((px_v - w_cx, py_v - w_cy, 0.0))
            if rad_dir.length > 1e-4:
                rad_dir.normalize()
                for lp in leg_pts:
                    if abs(lp.z - pz_v) < 0.045:
                        dv = Vector((cand.x - lp.x, cand.y - lp.y, 0.0))
                        if dv.length < 0.036:
                            cand.x += rad_dir.x * (0.036 - dv.length + 0.008)
                            cand.y += rad_dir.y * (0.036 - dv.length + 0.008)
            row.append(bm_sk.verts.new(cand))
        grid.append(row)

    for iv in range(v_segs):
        for iu in range(u_segs):
            bm_sk.faces.new((grid[iv][iu], grid[iv][iu + 1], grid[iv + 1][iu + 1], grid[iv + 1][iu]))

    # Smooth interior & lower hem so radial leg clearance NEVER creates a sharp notch!
    smooth_vs = [v for row in grid[2:] for v in row]
    for _ in range(5):
        bmesh.ops.smooth_vert(bm_sk, verts=smooth_vs, factor=0.45, use_axis_x=True, use_axis_y=True, use_axis_z=False)

    o_sk = _make_bmesh_obj("GambitCoatSkirt", bm_sk, mat_coat, smooth=True)
    sol_sk = o_sk.modifiers.new("Solidify", 'SOLIDIFY')
    sol_sk.thickness = 0.011
    sol_sk.offset = 0.0
    sol_sk.use_rim = True
    sol_sk.use_even_offset = False
    apply_modifiers(o_sk)
    set_smooth(o_sk)
    hero.add_post_prop(o_sk)

    # Sleek tailored trench-coat waist sash seamlessly bridging upper & lower coat!
    bm_belt = bmesh.new()
    b_segs = 22
    b_lo, b_hi = [], []
    for k in range(b_segs + 1):
        u = (k / float(b_segs)) * 2.0 - 1.0
        ang = math.pi * 0.5 + coat_yaw + u * math.radians(130.0)
        ca, sa = math.cos(ang), math.sin(ang)
        b_lo.append(bm_belt.verts.new(Vector((w_cx + ca * 0.165, w_cy + sa * 0.135, waist_z - 0.014))))
        b_hi.append(bm_belt.verts.new(Vector((w_cx + ca * 0.165, w_cy + sa * 0.135, waist_z + 0.018))))
    for k in range(b_segs):
        bm_belt.faces.new((b_lo[k], b_lo[k + 1], b_hi[k + 1], b_hi[k]))
    o_cbelt = _make_bmesh_obj("GambitCoatBelt", bm_belt, mat_coat_dark, smooth=True)
    sol_cb = o_cbelt.modifiers.new("Solidify", 'SOLIDIFY')
    sol_cb.thickness = 0.0065
    sol_cb.offset = 1.0
    sol_cb.use_rim = True
    sol_cb.use_even_offset = False
    apply_modifiers(o_cbelt)
    set_smooth(o_cbelt)
    hero.add_post_prop(o_cbelt)

    # 10. URBAN COBBLESTONE / ALLEY PLINTH (radius <= 0.42!)
    fb = hero.get_posed_mesh_bounds(lambda n: "bootfoot" in n.lower() or "sole" in n.lower())
    px, py = fb["center"].x, fb["center"].y

    mat_asph   = make_pbr_mat("AlleyAsphalt", "#2b303a", metallic=0.02, roughness=0.88, coat=0.0, mobile_mat_type=0)
    mat_cob_a  = make_pbr_mat("AlleyCobbleA", "#4a5160", metallic=0.02, roughness=0.84, coat=0.0, mobile_mat_type=0)
    mat_cob_b  = make_pbr_mat("AlleyCobbleB", "#5c544e", metallic=0.02, roughness=0.86, coat=0.0, mobile_mat_type=0)
    mat_curb   = make_pbr_mat("AlleyCurb",    "#6e7480", metallic=0.02, roughness=0.80, coat=0.0, mobile_mat_type=0)

    hero.add_post_prop(_add_diorama_disc("GambitAlleyBase", 0.39, 0.042, mat_asph, segs=22, z_base=0.0, center_xy=(px, py), bevel=0.007))

    cob_specs = [
        (-0.22, -0.14, 0.125, 0.095,  6, mat_cob_a),
        (-0.08, -0.16, 0.125, 0.100, -4, mat_cob_b),
        ( 0.065,-0.16, 0.125, 0.100,  5, mat_cob_a),
        ( 0.22, -0.165,0.140, 0.155, -6, mat_cob_b),
        (-0.25,  0.00, 0.13,  0.100, -5, mat_cob_b),
        (-0.10, -0.01, 0.13,  0.102,  4, mat_cob_a),
        ( 0.06,  0.00, 0.13,  0.102, -4, mat_cob_b),
        ( 0.22,  0.02, 0.13,  0.100,  5, mat_cob_a),
        (-0.21,  0.14, 0.15,  0.115,  5, mat_cob_a),
        (-0.04,  0.15, 0.13,  0.098, -6, mat_cob_b),
        ( 0.13,  0.15, 0.13,  0.098,  5, mat_cob_a),
        ( 0.00, -0.28, 0.15,  0.082,  3, mat_cob_b),
    ]
    for ci, (cx_o, cy_o, sx, sy, rz_d, cmat) in enumerate(cob_specs):
        hero.add_post_prop(add_faceted_box(
            f"GambitCobble_{ci}",
            Vector((px + cx_o, py + cy_o, 0.045)),
            (sx, sy, 0.022),
            rot_deg(0, 0, rz_d),
            cmat,
            bevel=0.004,
        ))
    hero.add_post_prop(add_faceted_box(
        "GambitAlleyCurb",
        Vector((px + 0.04, py + 0.27, 0.062)),
        (0.32, 0.095, 0.048),
        rot_deg(0, 0, -10),
        mat_curb,
        bevel=0.006,
    ))

    ground_scene_objects(hero.all_objs, 0.0)
    export_hero_dual("hero_gambit", hero.all_objs, models_dir, mobile_dir, mobile_target_tris=1850)
    if audit_dir:
        render_hero_verification_sheet(
            "hero_gambit",
            os.path.join(models_dir, "hero_gambit.glb"),
            os.path.join(audit_dir, "hero_gambit_sheet.png"),
            os.path.join(models_dir, "clix_base.glb"),
        )


# ===========================================================================
# 3. HERO BEAST — Feral-Genius Cobalt-Blue Mutant (Brute, height_mult=0.86)
# ===========================================================================
def build_hero_beast(models_dir, mobile_dir, audit_dir=None):
    hero = StudioHero(
        archetype="brute",
        height_mult=0.86,
        hand_styles={"L": "claw", "R": "claw"},
        expression={
            "style": "roar",
            "brow": 0.9,
            "jaw_open": 17.0,
            "fang_scale": 1.85,
            "teeth_hex": "#faf8f0",
            "maw_hex": "#280a11",
        },
    )
    hs = hero.total_scale

    _refine_roaring_maw_and_teeth(hero, hs, jaw_open_deg=17.0)

    # 1. Rich Cobalt-Blue Fur 1024x1024 UV Painting
    c_fur      = hex_rgb01("#1e4ca1")
    c_fur_hi   = hex_rgb01("#3267c4")
    c_fur_sh   = hex_rgb01("#13306d")
    c_fur_dp   = hex_rgb01("#0b1e48")
    c_nose     = hex_rgb01("#102454")
    c_brow     = hex_rgb01("#09132c")
    c_lip      = hex_rgb01("#142f6a")
    c_trunks_b = hex_rgb01("#11141c")
    c_x_yel    = hex_rgb01("#eab308")

    def paint_beast(X, Y, Z, NY, FS):
        rgb = np.empty(X.shape + (3,), dtype=np.float32)
        hi = np.clip((Z - 0.45) / 1.15, 0.0, 1.0)
        rgb[:] = c_fur * (1.0 - 0.24 * hi[..., None]) + c_fur_hi * (0.24 * hi[..., None])

        # Directional fine fur-tuft contrast texture across entire furry body
        fur_grain = (
            0.5
            + 0.30 * np.sin(X * 290.0 + np.sin(Z * 110.0) * 2.2) * np.cos(Z * 170.0)
            + 0.20 * np.cos(Y * 260.0 - Z * 195.0)
        )
        fur_w = np.clip((fur_grain - 0.35) * 0.40, -0.15, 0.17)[..., None]
        rgb[:] = np.where(fur_w >= 0.0, rgb * (1.0 - fur_w) + c_fur_hi * fur_w, rgb * (1.0 + fur_w) + c_fur_sh * (-fur_w))

        ax = np.abs(X)
        front_w = np.clip((-Y - 0.03) / 0.09, 0.0, 1.0)
        st_w = front_w * np.exp(-((X / 0.017) ** 2)) * np.exp(-(((Z - 1.21) / 0.11) ** 2))
        pec_w = front_w * np.exp(-(((Z - 1.182) / 0.019) ** 2)) * np.exp(-(((ax - 0.095) / 0.068) ** 2))
        ab_w = front_w * np.exp(-(((Z - 1.06) / 0.085) ** 2)) * (np.exp(-((X / 0.012) ** 2)) + 0.55 * np.exp(-(((ax - 0.055) / 0.012) ** 2)))
        crev = np.clip(st_w * 0.22 + pec_w * 0.20 + ab_w * 0.14, 0.0, 0.28)[..., None]
        rgb[:] = rgb * (1.0 - crev) + c_fur_sh * crev

        limb_fringe = np.isin(FS, [11, 12, 15, 16]) & (NY > 0.10)
        rgb[limb_fringe] = rgb[limb_fringe] * 0.74 + c_fur_sh * 0.26

        # Matte jet-black underpaint strictly inside trunks zone
        under_trunks = (Z >= 0.755) & (Z <= 0.955) & (ax < 0.215)
        rgb[under_trunks] = c_trunks_b

        # Fierce Feral-Genius Face Painting
        is_head = np.isin(FS, list(FS_HEAD_ALL))
        front_h = is_head & (Y < -0.085)

        nose_tip = np.isin(FS, list(FS_NOSE)) & (Z > 1.525) & (Z < 1.564) & (ax < 0.024) & (Y < -0.112)
        rgb[nose_tip] = c_fur * 0.30 + c_nose * 0.70
        rgb[np.isin(FS, list(FS_EARS))] = c_fur * 0.45 + c_fur_sh * 0.55

        brow_z = 1.592 + 0.011 * np.clip((ax - 0.008) / 0.046, 0.0, 1.0)
        brow = front_h & (ax > 0.006) & (ax < 0.058) & (np.abs(Z - brow_z) < 0.0060)
        rgb[brow] = c_brow
        glabella = front_h & (ax < 0.012) & (Z > 1.580) & (Z < 1.610)
        rgb[glabella] = rgb[glabella] * 0.55 + c_fur_dp * 0.45

        eye_sh = front_h & ((((ax - 0.032) / 0.023) ** 2 + ((Z - 1.576) / 0.0145) ** 2) < 1.0)
        rgb[eye_sh] = rgb[eye_sh] * 0.62 + c_fur_dp * 0.38

        snarl_line = front_h & (ax > 0.022) & (ax < 0.052) & (np.abs((Z - 1.535) + (ax - 0.022) * 1.12) < 0.007)
        rgb[snarl_line] = rgb[snarl_line] * 0.72 + c_fur_sh * 0.28

        lips = (FS == 8) & (Y < -0.095)
        rgb[lips] = c_fur * 0.45 + c_lip * 0.55

        return rgb

    hero.paint_body_uv_texture("hero_beast", paint_beast, res=1024, roughness=0.82, metallic=0.0, coat=0.0, mobile_mat_type=0)
    hero.paint_eyeballs(sclera_hex="#f4f6fa", iris_hex="#f59e0b", pupil_hex="#090c14")

    # 2. Calibrated Matte PBR Materials
    mat_fur_dark  = make_pbr_mat("BeastHairDark",   "#122c66", metallic=0.0,  roughness=0.84, coat=0.0, specular=0.16, mobile_mat_type=0)
    mat_fur_mid   = make_pbr_mat("BeastFurMid",     "#1c4799", metallic=0.0,  roughness=0.82, coat=0.0, specular=0.18, mobile_mat_type=0)
    mat_trunks_bk = make_pbr_mat("BeastTrunksBlk",  "#13161f", metallic=0.02, roughness=0.80, coat=0.0, specular=0.18, mobile_mat_type=0)
    mat_x_yellow  = make_pbr_mat("BeastXYellow",    "#eab308", metallic=0.02, roughness=0.70, coat=0.0, specular=0.22, mobile_mat_type=0)
    mat_x_red     = make_pbr_mat("BeastXRed",       "#c81e2b", metallic=0.02, roughness=0.70, coat=0.0, specular=0.22, mobile_mat_type=0)
    mat_claw      = make_pbr_mat("BeastClaws",      "#161b26", metallic=0.04, roughness=0.58, coat=0.0, specular=0.26, mobile_mat_type=0)

    # 3. ICONIC COHESIVE BEAST HAIR: TWIN UPSWEPT CURVED HAIR PEAKS + BUSHY CHEEK SIDEBURNS!
    #    (Cohesive shaggy crown & sculpted curved peaks — ZERO detached beetle-horns, ZERO chin beads!)
    hero.extract_shell(
        "BeastCrownCap",
        lambda rx, ry, rz, fs: (fs in FS_HEAD_ALL) and (fs not in FS_EARS) and (
            (rz > 1.606 and ry > -0.125)
            or (rz > 1.548 and ry > -0.020)
            or (rz > 1.490 and ry > 0.020)
        ),
        mat_fur_dark,
        offset=0.0055,
        thickness=0.012,
        smooth_iters=3,
    )

    hb = hero.get_head_bounds()
    hc = hb["center"]
    hw = hb["width"] * 0.5
    hd = hb["depth"] * 0.5
    hh = hb["height"]

    bm_peaks = bmesh.new()
    # Sleek tapered shaggy central crown crest blending seamlessly into forehead widow's peak!
    for ci, u_c in enumerate((-0.34, 0.0, 0.34)):
        dz_w = -0.09 if ci == 1 else -0.07
        c0 = Vector((u_c * hw * 0.46, hb["min_y"] + hd * 0.32, hb["max_z"] + hh * dz_w))
        c1 = Vector((u_c * hw * 0.66, hc.y + hd * 0.08,        hb["max_z"] + hh * 0.02))
        c2 = Vector((u_c * hw * 0.76, hb["max_y"] + hd * 0.08, hb["max_z"] - hh * 0.05))
        c3 = Vector((u_c * hw * 0.70, hb["max_y"] + hd * 0.14, hc.z - hh * 0.14))
        sp_c, sr_c = _sample_catmull_rom([c0, c1, c2, c3], [hw * 0.11, hw * 0.19, hw * 0.18, hw * 0.04], samples_per_seg=3)
        _loft_tube(bm_peaks, sp_c, sr_c, segs=8, aspect_x=0.44, aspect_y=1.70, up_hint=Vector((0, 0, 1)))

    for sgn in (-1.0, 1.0):
        # Iconic Hank McCoy twin upswept curved fur peaks sweeping smoothly back & up from temples!
        p0 = Vector((sgn * hw * 0.34, hb["min_y"] + hd * 0.24, hb["max_z"] - hh * 0.06))
        p1 = Vector((sgn * hw * 0.86, hb["eye_y"] + hd * 0.12, hb["max_z"] + hh * 0.03))
        p2 = Vector((sgn * hw * 1.24, hc.y + hd * 0.42,        hb["max_z"] + hh * 0.15))
        p3 = Vector((sgn * hw * 1.40, hb["max_y"] + hd * 0.38, hb["max_z"] + hh * 0.26))
        pts_m = [_bezier3(p0, p1, p2, p3, k / 9.0) for k in range(10)]
        rads_m = [hw * (0.31 * (1.0 - 0.88 * ((k / 9.0) ** 1.15)) + 0.03) for k in range(10)]
        _loft_tube(bm_peaks, pts_m, rads_m, segs=10, aspect_x=1.22, aspect_y=0.72, up_hint=Vector((0, 0, 1)))

        # Blending temple wave sweeping seamlessly under primary peak to eliminate any crease!
        q0 = Vector((sgn * hw * 0.66, hb["eye_y"] + hd * 0.06, hb["eye_z"] + hh * 0.10))
        q1 = Vector((sgn * hw * 1.04, hc.y + hd * 0.16,        hb["max_z"] - hh * 0.02))
        q2 = Vector((sgn * hw * 1.24, hb["max_y"] + hd * 0.26, hb["max_z"] + hh * 0.09))
        sp_q, sr_q = _sample_catmull_rom([q0, q1, q2], [hw * 0.24, hw * 0.21, hw * 0.04], samples_per_seg=3)
        _loft_tube(bm_peaks, sp_q, sr_q, segs=8, aspect_x=1.18, aspect_y=0.72, up_hint=Vector((0, 0, 1)))

    # Shaggy nape hair hugging the back of skull (ax=front-back thin, ay=wide!)
    for ni in range(5):
        u = (ni / 4.0) * 2.0 - 1.0
        n0 = Vector((u * hw * 0.66, hc.y + hd * 0.48, hb["max_z"] - hh * 0.06))
        n1 = Vector((u * hw * 0.82, hb["max_y"] + hd * 0.16, hc.z + hh * 0.02))
        n2 = Vector((u * hw * 0.72, hb["max_y"] + hd * 0.22, hb["min_z"] + hh * 0.10))
        sp_n, sr_n = _sample_catmull_rom([n0, n1, n2], [hw * 0.20, hw * 0.17, hw * 0.045], samples_per_seg=3)
        _loft_tube(bm_peaks, sp_n, sr_n, segs=7, aspect_x=0.48, aspect_y=1.65, up_hint=Vector((0, 1, 0)))

    hero.attach_rigid_to_bone(_make_bmesh_obj("BeastHairPeaks", bm_peaks, mat_fur_dark, smooth=True), "head")

    # Sharp Shaggy Sculpted Blue Cheek Sideburns / Mutton-Chops (sleek tapered fur flares, NOT puffy rolls!)
    bm_chops = bmesh.new()
    for sgn in (-1.0, 1.0):
        # 5 sharp, flattened, tapering Jim Lee comic mutton-chop fur flares sweeping outward-back from cheeks & jaw!
        chop_waves = [
            (
                Vector((sgn * hw * 0.84, hc.y - hd * 0.06, hc.z + hh * 0.04)),
                Vector((sgn * hw * 1.10, hc.y + hd * 0.06, hc.z - hh * 0.03)),
                Vector((sgn * hw * 1.32, hc.y + hd * 0.22, hc.z - hh * 0.08)),
                0.15,
            ),
            (
                Vector((sgn * hw * 0.80, hc.y - hd * 0.14, hc.z - hh * 0.05)),
                Vector((sgn * hw * 1.08, hc.y - hd * 0.02, hc.z - hh * 0.12)),
                Vector((sgn * hw * 1.28, hc.y + hd * 0.16, hc.z - hh * 0.18)),
                0.16,
            ),
            (
                Vector((sgn * hw * 0.72, hc.y - hd * 0.22, hc.z - hh * 0.14)),
                Vector((sgn * hw * 1.02, hc.y - hd * 0.10, hc.z - hh * 0.22)),
                Vector((sgn * hw * 1.22, hc.y + hd * 0.08, hc.z - hh * 0.28)),
                0.16,
            ),
            (
                Vector((sgn * hw * 0.62, hc.y - hd * 0.28, hc.z - hh * 0.24)),
                Vector((sgn * hw * 0.90, hc.y - hd * 0.16, hc.z - hh * 0.30)),
                Vector((sgn * hw * 1.08, hc.y + hd * 0.02, hc.z - hh * 0.36)),
                0.14,
            ),
        ]
        for p0, p1, p2, rm in chop_waves:
            sp, sr = _sample_catmull_rom([p0, p1, p2], [hw * rm, hw * rm * 0.82, hw * 0.022], samples_per_seg=3)
            _loft_tube(bm_chops, sp, sr, segs=7, aspect_x=0.88, aspect_y=0.42, up_hint=Vector((0, 0, 1)))

        # Subtle pointed feral ear tip peeking cleanly behind temple peak
        e_pts = [
            v.co for vi, v in enumerate(hero.body.data.vertices)
            if (hero.vert_fs[vi] & FS_EARS) and (v.co.x * sgn > 0.02 * hs)
        ]
        e_root = (sum(e_pts, Vector()) / len(e_pts)) if e_pts else Vector((sgn * hw * 0.92, hc.y + hd * 0.10, hb["eye_z"] - hh * 0.04))
        _add_fur_tuft(
            bm_chops,
            e_root - Vector((sgn * 0.008 * hs, 0.0, 0.0)),
            e_root + Vector((sgn * 0.036 * hs, 0.026 * hs, 0.022 * hs)),
            0.014 * hs, up_hint=Vector((0, 0, 1)), aspect=(0.55, 1.35), segs=7,
        )
    hero.attach_rigid_to_bone(_make_bmesh_obj("BeastCheekChops", bm_chops, mat_fur_mid, smooth=True), "head")

    # 4. SLEEK FLUSH-ANGLED BLUE FUR-TUFT COLLARS ON FOREARMS & CALVES (natural furry mane!)
    for side, sgn in (("L", 1.0), ("R", -1.0)):
        fh, ft, _ = hero.get_bone_rest_info(f"farm.{side}")
        f_dir = (ft - fh).normalized()
        out_f = Vector((sgn * 0.78, 0.62, 0.08)).normalized()
        side_v = f_dir.cross(out_f).normalized()
        bm_ff = bmesh.new()
        for k in range(4):
            t_f = 0.24 + k * 0.18
            p_base = fh.lerp(ft, t_f) + out_f * (0.024 * hs)
            for j, ang_j in enumerate((-0.40, 0.0, 0.40)):
                tuft_dir = (-f_dir * 0.90 + out_f * 0.38 + side_v * ang_j * 0.22).normalized()
                r_p = p_base + side_v * (ang_j * 0.022 * hs)
                t_p = r_p + tuft_dir * ((0.062 if j == 1 else 0.050) * hs)
                _add_fur_tuft(bm_ff, r_p, t_p, 0.018 * hs, up_hint=out_f, aspect=(0.45, 1.48), segs=6)
        hero.attach_rigid_to_bone(_make_bmesh_obj(f"BeastForearmFur_{side}", bm_ff, mat_fur_mid, smooth=True), f"farm.{side}")

        sh_h, sh_t, _ = hero.get_bone_rest_info(f"shin.{side}")
        s_dir = (sh_t - sh_h).normalized()
        bm_cf = bmesh.new()
        for ring_t, n_t, r_in, t_len in [(0.62, 8, 0.048 * hs, 0.060 * hs), (0.76, 9, 0.042 * hs, 0.052 * hs)]:
            c_pt = sh_h.lerp(sh_t, ring_t)
            for k in range(n_t):
                ang = 2.0 * math.pi * k / n_t + (0.28 if ring_t > 0.68 else 0.0)
                rad_v = Vector((math.cos(ang), math.sin(ang), 0.0)).normalized()
                r_p = c_pt + rad_v * r_in
                t_p = r_p + (s_dir * 0.92 + rad_v * 0.36).normalized() * t_len
                _add_fur_tuft(bm_cf, r_p, t_p, 0.017 * hs, up_hint=rad_v, aspect=(0.45, 1.48), segs=6)
        hero.attach_rigid_to_bone(_make_bmesh_obj(f"BeastCalfFur_{side}", bm_cf, mat_fur_mid, smooth=True), f"shin.{side}")

    # 5. SINGLE-SHELL UV-PAINTED MATTE BLACK-AND-YELLOW STRIPED X-MEN TRUNKS (ZERO z-fighting!)
    #    + BRIGHT YELLOW SCULPTED X-BELT WITH BOLD RED-AND-BLACK CIRCULAR 'X' BUCKLE!
    trunks_shell = hero.extract_shell(
        "BeastTrunks",
        lambda rx, ry, rz, fs: (0.750 <= rz <= 0.956) and (abs(rx) < 0.225) and (fs in (18, 19, 23, 24)),
        mat_trunks_bk,
        offset=0.008,
        thickness=0.010,
        smooth_iters=2,
    )

    def paint_beast_trunks(X, Y, Z, NY, FS):
        rgb = np.empty(X.shape + (3,), dtype=np.float32)
        rgb[:] = c_trunks_b
        ax = np.abs(X)
        # Razor-sharp 90s Jim Lee X-Men yellow stripes on matte black trunks:
        # 1. Bold twin vertical yellow flank stripes on both hips!
        hip_stripe = (ax > 0.132) & (np.abs(Y + 0.005) < 0.044) & (Z > 0.755) & (Z < 0.955)
        # 2. Classic angled yellow V-trim framing the front groin/thigh seams!
        v_line = 0.855 - ax * 0.62
        front_v = (Y < -0.02) & (np.abs(Z - v_line) < 0.014) & (ax > 0.025) & (ax < 0.175)
        # 3. Crisp yellow leg-hem piping band around both upper thighs
        leg_hem = (Z >= 0.748) & (Z <= 0.774)
        # 4. Crisp upper yellow waistband stripe directly under X-belt
        waist_line = (Z >= 0.930) & (Z <= 0.958)
        rgb[hip_stripe | front_v | leg_hem | waist_line] = c_x_yel
        return rgb

    trunks_rgb, trunks_res = _paint_shell_uv_texture(hero, trunks_shell, "hero_beast_trunks", paint_beast_trunks, res=1024, roughness=0.80)

    hero.extract_shell(
        "BeastXBelt",
        lambda rx, ry, rz, fs: (0.938 <= rz <= 0.998) and (abs(rx) < 0.22),
        mat_x_yellow,
        offset=0.012,
        thickness=0.011,
        smooth_iters=2,
    )

    body_vs = [v.co for v in hero.body.data.vertices]
    bz = 0.968 * hs
    near_b = [p.y for p in body_vs if abs(p.z - bz) < 0.028 * hs and abs(p.x) < 0.045 * hs and p.y < 0]
    y_b = min(near_b) if near_b else -0.155 * hs
    hero.attach_rigid_to_bone(
        add_faceted_cylinder(
            "BeastBuckleRim", Vector((0.0, y_b - 0.020 * hs, bz)),
            0.050 * hs, 0.050 * hs, 0.014 * hs, rot_deg(90, 0, 0), mat_trunks_bk, segs=20, bevel=0.003 * hs,
        ),
        "pelvis",
    )
    hero.attach_rigid_to_bone(
        add_faceted_cylinder(
            "BeastBuckleRed", Vector((0.0, y_b - 0.024 * hs, bz)),
            0.042 * hs, 0.042 * hs, 0.014 * hs, rot_deg(90, 0, 0), mat_x_red, segs=20, bevel=0.002 * hs,
        ),
        "pelvis",
    )
    for ang in (45, -45):
        hero.attach_rigid_to_bone(
            add_faceted_box(
                f"BeastBuckleX_{ang}", Vector((0.0, y_b - 0.032 * hs, bz)),
                (0.068 * hs, 0.010 * hs, 0.014 * hs), rot_deg(0, ang, 0), mat_trunks_bk, bevel=0.0015 * hs,
            ),
            "pelvis",
        )

    # 6. SCULPTED DARK CLAWS ON BARE MUSCULAR BLUE TOES & CLAWED FINGERTIPS!
    me_b = hero.body.data
    for side in ("L", "R"):
        bm_hc = bmesh.new()
        hf = hero.get_hand_frame(side)
        for fname in ("thumb", "index", "middle", "ring", "pinky"):
            f_ids = FINGER_SETS[side][fname]
            p_prev = [v.co for vi, v in enumerate(me_b.vertices) if f_ids[2] in hero.vert_fs[vi]]
            p_tip  = [v.co for vi, v in enumerate(me_b.vertices) if f_ids[3] in hero.vert_fs[vi]]
            if not p_prev or not p_tip:
                continue
            c_prev = sum(p_prev, Vector()) / len(p_prev)
            c_tip  = sum(p_tip, Vector()) / len(p_tip)
            c_dir = (c_tip - c_prev).normalized()
            claw_len = (0.022 if fname == "thumb" else 0.024) * hs
            p0 = c_tip - c_dir * (0.005 * hs)
            p1 = c_tip + c_dir * (claw_len * 0.55) + hf["palm_normal"] * (0.003 * hs)
            p2 = c_tip + c_dir * claw_len + hf["palm_normal"] * (0.008 * hs)
            _loft_tube(bm_hc, [p0, p1, p2], [0.0056 * hs, 0.0038 * hs, 0.0010 * hs], segs=6, aspect_x=0.82, aspect_y=1.18)
        hero.attach_rigid_to_bone(_make_bmesh_obj(f"BeastHandClaws_{side}", bm_hc, mat_claw, smooth=True), f"hand.{side}")

    for side, sgn, toe_fs in (("L", 1.0, FS_TOES_L), ("R", -1.0, FS_TOES_R)):
        toe_pts = [v.co for vi, v in enumerate(me_b.vertices) if hero.vert_fs[vi] & toe_fs]
        if not toe_pts:
            continue
        t_min_x = min(p.x for p in toe_pts)
        t_max_x = max(p.x for p in toe_pts)
        bm_fc = bmesh.new()
        for ti in range(5):
            x_lo = t_min_x + (t_max_x - t_min_x) * (ti / 5.0)
            x_hi = t_min_x + (t_max_x - t_min_x) * ((ti + 1) / 5.0)
            bucket = [p for p in toe_pts if x_lo - 0.003 <= p.x <= x_hi + 0.003]
            if not bucket:
                continue
            front_p = min(bucket, key=lambda p: p.y)
            c_root = Vector((front_p.x, front_p.y + 0.006 * hs, max(0.009 * hs, front_p.z + 0.002 * hs)))
            c_mid  = c_root + Vector((sgn * 0.002 * hs, -0.014 * hs, 0.001 * hs))
            c_tip  = c_root + Vector((sgn * 0.004 * hs, -0.025 * hs, -0.005 * hs))
            r_b = (0.0068 if ((side == "L" and ti == 0) or (side == "R" and ti == 4)) else 0.0052) * hs
            _loft_tube(bm_fc, [c_root, c_mid, c_tip], [r_b, r_b * 0.68, 0.0012 * hs], segs=6, aspect_x=0.85, aspect_y=1.15)
        hero.attach_rigid_to_bone(_make_bmesh_obj(f"BeastFootClaws_{side}", bm_fc, mat_claw, smooth=True), f"foot.{side}")

    # 7. DEEP FERAL PREDATOR-ACROBAT CROUCH POSE (Clean separation between left foot & bracing left hand!)
    pose_angles = {
        "pelvis": (-24, -10, 0),
        "spine":  (-16,  -8, 0),
        "chest":  (-12,  -8, 0),
        "neck":   ( 20,   8, 0),
        "head":   ( 28,  18, 0),
    }
    ik_targets = {
        "leg.L": {
            # Left foot cleanly braced slightly further back & tighter inside masonry disc (ZERO overlap with front rock!)
            "target": ( 0.24 * hs,  0.04 * hs, 0.08 * hs),
            "pole":   ( 0.58 * hs, -0.58 * hs, 0.44 * hs),
        },
        "leg.R": {
            "target": (-0.23 * hs,  0.14 * hs, 0.08 * hs),
            "pole":   (-0.58 * hs, -0.48 * hs, 0.44 * hs),
        },
        "arm.L": {
            # Left hand bracing firmly forward-left onto a sculpted angular stone outcrop cleanly clear of left toes!
            "target":     ( 0.19 * hs, -0.34 * hs, 0.29 * hs),
            "pole":       ( 0.64 * hs,  0.06 * hs, 0.72 * hs),
            "hand_euler": (66.0, 0.0, 0.0),
        },
        "arm.R": {
            # Right clawed arm sweeping boldly forward-outward ready to pounce!
            "target":     (-0.36 * hs, -0.40 * hs, 0.84 * hs),
            "pole":       (-0.74 * hs,  0.10 * hs, 0.96 * hs),
            "hand_euler": (-14.0, 0.0, 0.0),
        },
    }
    bones = hero.pose_and_finalize(
        pose_angles=pose_angles,
        target_scale=0.86,
        floor_z=0.056,
        pelvis_offset=(0.0, 0.04 * hs, -0.34 * hs),
        ik_targets=ik_targets,
        level_feet=("L", "R"),
        hand_twists={"L": 10.0, "R": -12.0},
    )

    # Bake striped X-Men trunks UV texture into vertex colors AFTER pose/Solidify for Mobile WebGL2!
    if trunks_shell is not None and trunks_shell.name in bpy.data.objects:
        _bake_shell_vertex_colors(trunks_shell, trunks_rgb, trunks_res)

    # 8. CRACKED X-MANSION LAB-MASONRY PLINTH + SCULPTED ROCK CHUNK STRICTLY UNDER BRACING LEFT HAND (radius <= 0.42!)
    fb_L = _measure_body_fs_bounds(hero, {FS_FOOT_L_BASE} | FS_TOES_L)
    fb_R = _measure_body_fs_bounds(hero, {FS_FOOT_R_BASE} | FS_TOES_R)
    hb_L = _measure_body_fs_bounds(hero, FS_HAND_L_ALL)

    px = max(-0.03, min(0.03, (fb_L["center"].x + fb_R["center"].x) * 0.5))
    py = max(-0.04, min(0.04, (fb_L["center"].y + fb_R["center"].y + hb_L["center"].y * 0.5) / 2.5))

    mat_stone_d = make_pbr_mat("MansionSlateDark", "#323a48", metallic=0.02, roughness=0.88, coat=0.0, mobile_mat_type=0)
    mat_stone   = make_pbr_mat("MansionLimestone", "#69717e", metallic=0.02, roughness=0.82, coat=0.0, mobile_mat_type=0)
    mat_stone_w = make_pbr_mat("MansionAshlar",    "#818792", metallic=0.02, roughness=0.78, coat=0.0, mobile_mat_type=0)
    mat_lab_trm = make_pbr_mat("MansionLabSteel",  "#475569", metallic=0.72, roughness=0.34, coat=0.14, mobile_mat_type=1)

    hero.add_post_prop(_add_diorama_disc("BeastMansionBase", 0.41, 0.042, mat_stone_d, segs=20, z_base=0.0, center_xy=(px, py), bevel=0.007))

    slab_specs = [
        ( 0.00, -0.01, 0.19, 0.18,   5, mat_stone),
        ( 0.265, 0.005,0.25, 0.20,  -4, mat_stone_w),
        (-0.262, 0.100,0.24, 0.145, 22, mat_stone_w),
        (-0.20, -0.18, 0.16, 0.14,  12, mat_stone),
        ( 0.08,  0.22, 0.17, 0.14, -10, mat_stone),
    ]
    for si, (sx_o, sy_o, sx, sy, rz_d, smat) in enumerate(slab_specs):
        hero.add_post_prop(add_faceted_box(
            f"BeastMansionSlab_{si}",
            Vector((px + sx_o, py + sy_o, 0.045)),
            (sx, sy, 0.022),
            rot_deg(0, 0, rz_d),
            smat,
            bevel=0.004,
        ))
    hero.add_post_prop(add_faceted_box(
        "BeastLabStrip",
        Vector((px - 0.01, py + 0.02, 0.054)),
        (0.26, 0.022, 0.028),
        rot_deg(0, 0, -24),
        mat_lab_trm,
        bevel=0.002,
    ))

    # Sculpted Cracked Angular Masonry Outcrop seated STRICTLY beneath bracing Left Palm (ZERO foot clipping!)
    rock_top_z = max(0.098, hb_L["min"].z + 0.007)
    rock_h = max(0.062, rock_top_z - 0.036)
    rcx = hb_L["center"].x
    # Strictly ensure rear edge of rock sits cleanly forward of left toes!
    rcy = min(hb_L["center"].y, fb_L["min"].y - 0.105)
    r_dist = math.hypot(rcx - px, rcy - py)
    if r_dist > 0.270:
        rcx = px + (rcx - px) * (0.270 / r_dist)
        rcy = py + (rcy - py) * (0.270 / r_dist)

    bm_rk = bmesh.new()
    n_rk = 8
    r_bot, r_mid, r_top = [], [], []
    for k in range(n_rk):
        a = 2.0 * math.pi * k / n_rk + 0.25
        jag = 1.0 + 0.14 * math.sin(a * 3.0 + 0.4) + 0.07 * math.cos(a * 5.0)
        rb = 0.102 * jag
        rm = 0.092 * jag
        rt = 0.074 * (0.95 + 0.08 * math.cos(a * 2.0))
        r_bot.append(bm_rk.verts.new(Vector((rcx + math.cos(a) * rb, rcy + math.sin(a) * rb * 0.86, 0.036))))
        r_mid.append(bm_rk.verts.new(Vector((rcx + math.cos(a) * rm, rcy + math.sin(a) * rm * 0.86, 0.036 + rock_h * 0.54))))
        r_top.append(bm_rk.verts.new(Vector((rcx + math.cos(a) * rt, rcy + math.sin(a) * rt * 0.86, rock_top_z))))
    for ra, rb_v in ((r_bot, r_mid), (r_mid, r_top)):
        for k in range(n_rk):
            nk = (k + 1) % n_rk
            bm_rk.faces.new((ra[k], ra[nk], rb_v[nk], rb_v[k]))
    bm_rk.faces.new(list(reversed(r_bot)))
    bm_rk.faces.new(r_top)
    hero.add_post_prop(_make_bmesh_obj("BeastBraceRockMain", bm_rk, mat_stone_w, smooth=False))

    # Small chipped masonry rubble chunks strictly clear of BOTH feet & claws!
    for ri, (dx, dy, sz, ry_d) in enumerate([(-0.22, -0.20, 0.052, 22), (0.04, 0.27, 0.060, -18), (-0.12, 0.28, 0.046, 35)]):
        hero.add_post_prop(add_faceted_box(
            f"BeastRubble_{ri}",
            Vector((px + dx, py + dy, 0.042 + sz * 0.40)),
            (0.088, 0.076, sz),
            rot_deg(8, -6, ry_d),
            mat_stone if ri % 2 == 0 else mat_stone_w,
            bevel=0.007,
        ))

    ground_scene_objects(hero.all_objs, 0.0)
    export_hero_dual("hero_beast", hero.all_objs, models_dir, mobile_dir, mobile_target_tris=1850)
    if audit_dir:
        render_hero_verification_sheet(
            "hero_beast",
            os.path.join(models_dir, "hero_beast.glb"),
            os.path.join(audit_dir, "hero_beast_sheet.png"),
            os.path.join(models_dir, "clix_base.glb"),
        )


def main():
    _ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    models_dir = os.path.join(_ROOT, "public", "models")
    mobile_dir = os.path.join(_ROOT, "blender", "mobile_meshes")
    audit_dir  = os.path.join(_ROOT, "qa-artifacts", "studio_audit")

    only = None
    for a in sys.argv:
        if a.startswith("--only="):
            only = set(x.strip() for x in a.split("=", 1)[1].split(",") if x.strip())

    tasks = [
        ("hero_nightcrawler", build_hero_nightcrawler),
        ("hero_gambit",       build_hero_gambit),
        ("hero_beast",        build_hero_beast),
    ]
    for hid, fn in tasks:
        if only is None or hid in only:
            print(f"[GROUP 6] Building {hid}...")
            fn(models_dir, mobile_dir, audit_dir)
    print("[GROUP 6] DONE!")


if __name__ == "__main__":
    main()
