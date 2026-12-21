"""
HERO-TABLETOP — Studio Heroes Group 9 (Guardians of the Galaxy, Blender 5.2.1):
  1. hero_starlord (Star-Lord — Athletic Ravager space-outlaw, crimson-burgundy leather trench coat,
                    contoured open-top silver Element-Mask w/ rich crimson optics & tousled blonde hair,
                    twin over-under Quad Blasters locked in grip hands, cyan-orange jet-boot hover on Knowhere deck)
  2. hero_rocket   (Rocket Raccoon — Custom sculpted anthropomorphic raccoon gunslinger perched atop
                    a starship ammo-crate & tech-console plinth, expressive bandit-masked face,
                    tufted ears, striped bushy tail, navy/orange Guardians flight suit, broad leather
                    bandolier w/ canisters, oversized twin-barrel neon-orange plasma cannon in 5-fingered paws)
  3. hero_groot    (Groot — Towering Brute Flora Colossus, 1024px layered cedar/oak/lichen bark UV,
                    woodgrain-textured organic bark plates & root strips, asymmetric branching wooden crown,
                    surface-rooted emerald moss tufts & leaf sprigs, clear-sightline vine-whip on mossy plinth)
"""

import math
import os
import sys
import bpy
import bmesh
import numpy as np
from mathutils import Euler, Matrix, Vector

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(_HERE)
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

from sculpt_core import (
    add_faceted_box,
    add_faceted_cylinder,
    apply_modifiers,
    clear_scene,
    enforce_body_clearance,
    export_hero_dual,
    ground_scene_objects,
    hex_to_srgb,
    link_obj,
    make_pbr_mat,
    rot_deg,
    set_smooth,
    srgb_to_lin,
)
from studio_hero_engine import (
    FINGER_SETS,
    FS_FOOT_L_BASE,
    FS_FOOT_R_BASE,
    FS_HAND_L_ALL,
    FS_HAND_R_ALL,
    FS_HEAD_ALL,
    FS_TOES_L,
    FS_TOES_R,
    StudioHero,
    add_sphere_part,
    hex_rgb01,
    render_hero_verification_sheet,
)


# ---------------------------------------------------------------------------
# Shared Clean Sculpting & Geometry Utilities
# ---------------------------------------------------------------------------

def _bezier3(p0, p1, p2, p3, t):
    u = 1.0 - t
    return (
        p0 * (u * u * u)
        + p1 * (3.0 * u * u * t)
        + p2 * (3.0 * u * t * t)
        + p3 * (t * t * t)
    )


def _catmull_rom(pts, samples_per_seg=4):
    pts = [Vector(p) for p in pts]
    if len(pts) < 2:
        return pts
    ext = [pts[0] + (pts[0] - pts[1])] + pts + [pts[-1] + (pts[-1] - pts[-2])]
    out = []
    for i in range(1, len(ext) - 2):
        p0, p1, p2, p3 = ext[i - 1], ext[i], ext[i + 1], ext[i + 2]
        n = samples_per_seg if i < len(ext) - 3 else samples_per_seg + 1
        for s in range(n):
            t = s / float(samples_per_seg)
            t2 = t * t
            t3 = t2 * t
            p = 0.5 * (
                (2.0 * p1)
                + (-p0 + p2) * t
                + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * t2
                + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * t3
            )
            out.append(p)
    return out


def _interp_list(vals, n_out):
    if len(vals) == 1 or n_out <= 1:
        return [vals[0]] * n_out
    out = []
    for i in range(n_out):
        u = i / float(n_out - 1) * (len(vals) - 1)
        i0 = min(len(vals) - 2, int(math.floor(u)))
        f = u - i0
        out.append(vals[i0] * (1.0 - f) + vals[i0 + 1] * f)
    return out


def _make_mesh_obj(name, bm, mat, smooth=True):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    md = bpy.data.meshes.new(name)
    bm.to_mesh(md)
    bm.free()
    obj = bpy.data.objects.new(name, md)
    link_obj(obj)
    if mat is not None:
        obj.data.materials.append(mat)
    if smooth:
        set_smooth(obj)
    else:
        for p in obj.data.polygons:
            p.use_smooth = False
    return obj


def _solidify_and_apply(obj, thickness=0.0, offset=1.0, subsurf=0, bevel_w=0.0, edge_split_deg=None, smooth=True):
    if thickness > 1e-5:
        sol = obj.modifiers.new("Solidify", 'SOLIDIFY')
        sol.thickness = thickness
        sol.offset = offset
        sol.use_rim = True
        sol.use_even_offset = False
    if bevel_w > 1e-5:
        bv = obj.modifiers.new("Bevel", 'BEVEL')
        bv.width = bevel_w
        bv.segments = 2
        bv.limit_method = 'ANGLE'
        bv.angle_limit = math.radians(26.0)
    if subsurf > 0:
        ss = obj.modifiers.new("Subsurf", 'SUBSURF')
        ss.levels = subsurf
        ss.render_levels = subsurf
    if edge_split_deg is not None:
        es = obj.modifiers.new("EdgeSplit", 'EDGE_SPLIT')
        es.use_edge_angle = True
        es.split_angle = math.radians(edge_split_deg)
    apply_modifiers(obj)
    if smooth:
        set_smooth(obj)
    else:
        for p in obj.data.polygons:
            p.use_smooth = False
    return obj


def _loft_tube(
    bm,
    pts,
    rads,
    segs=10,
    aspect_x=1.0,
    aspect_y=1.0,
    cap_start=True,
    cap_end=True,
    taper_tip=False,
    up_hint=None,
    twist_turns=0.0,
    flute_amp=0.0,
    flute_freq=5,
):
    """Parallel-transport smooth tubular loft along a 3D polyline (zero twist kinks)."""
    n = len(pts)
    if n < 2:
        return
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
    for i, (pt, rad, td) in enumerate(zip(pts, rads, tangents)):
        if i > 0:
            q = tangents[i - 1].rotation_difference(td)
            ax = q @ ax
            ax = (ax - td * ax.dot(td)).normalized()
            ay = td.cross(ax).normalized()
        u = i / float(max(1, n - 1))
        tw = twist_turns * 2.0 * math.pi * u
        ct, st = math.cos(tw), math.sin(tw)
        ax_r = ax * ct + ay * st
        ay_r = -ax * st + ay * ct

        ring = []
        for k in range(segs):
            a = 2.0 * math.pi * k / segs
            rm = 1.0 + (flute_amp * math.sin(a * flute_freq + u * 4.5) if flute_amp > 1e-5 else 0.0)
            v_pos = pt + ax_r * (math.cos(a) * rad * aspect_x * rm) + ay_r * (math.sin(a) * rad * aspect_y * rm)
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
        if taper_tip:
            tip = bm.verts.new(pts[-1] + tangents[-1] * max(0.002, rads[-1] * 0.9))
            for k in range(segs):
                nk = (k + 1) % segs
                bm.faces.new((rings[-1][k], rings[-1][nk], tip))
        else:
            bm.faces.new(rings[-1])


def _build_torus_ribbon(name, center, radius, band_w, band_t, rot_mat, mat, segs=28):
    bm = bmesh.new()
    rings = []
    for i in range(segs):
        ang = 2.0 * math.pi * i / segs
        ca, sa = math.cos(ang), math.sin(ang)
        rad_dir = Vector((ca, sa, 0.0))
        c_pt = Vector((ca * radius, sa * radius, 0.0))
        hw = band_w * 0.5
        ht = band_t * 0.5
        p0 = c_pt - rad_dir * hw + Vector((0, 0, -ht))
        p1 = c_pt + rad_dir * hw + Vector((0, 0, -ht))
        p2 = c_pt + rad_dir * hw + Vector((0, 0,  ht))
        p3 = c_pt - rad_dir * hw + Vector((0, 0,  ht))
        rings.append([bm.verts.new(Vector(center) + (rot_mat @ p)) for p in (p0, p1, p2, p3)])
    for i in range(segs):
        ra = rings[i]
        rb = rings[(i + 1) % segs]
        for k in range(4):
            nk = (k + 1) % 4
            bm.faces.new((ra[k], ra[nk], rb[nk], rb[k]))
    return _make_mesh_obj(name, bm, mat, smooth=True)


def _add_diorama_disc(name, radius, height, mat, segs=24, z_base=0.0, bevel=0.009, center_xy=(0.0, 0.0)):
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


def _paint_mesh_vcol(obj, color_fn):
    """Paint smooth sRGB colors into 'Col' CORNER color attribute on a mesh object."""
    me = obj.data
    col_attr = me.color_attributes.get("Col") or me.color_attributes.new(
        name="Col", type='BYTE_COLOR', domain='CORNER'
    )
    verts = me.vertices
    for poly in me.polygons:
        for li in poly.loop_indices:
            vi = me.loops[li].vertex_index
            v = verts[vi]
            r, g, b = color_fn(v.co, v.normal)
            col_attr.data[li].color = (srgb_to_lin(r), srgb_to_lin(g), srgb_to_lin(b), 1.0)


def _log_export_stats(hero_id, objs):
    v_tot = sum(len(o.data.vertices) for o in objs if o.type == 'MESH')
    t_tot = sum(sum(max(1, len(p.vertices) - 2) for p in o.data.polygons) for o in objs if o.type == 'MESH')
    pts = [o.matrix_world @ v.co for o in objs if o.type == 'MESH' for v in o.data.vertices]
    if pts:
        mn_z = min(p.z for p in pts)
        mx_z = max(p.z for p in pts)
        mx_r = max(math.hypot(p.x, p.y) for p in pts)
        print(f"[STATS] {hero_id}: GLB={v_tot} verts, {t_tot} tris | H={mx_z - mn_z:.3f} (z={mn_z:.3f}..{mx_z:.3f}) | maxR={mx_r:.3f}")


def _measure_body_fs_bounds(hero, fs_set):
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


def _add_leaf_blade(bm, base_pos, fwd_dir, up_dir, length, width, arch=0.22):
    """Add a crisp folded organic pointed leaf blade into an existing bmesh."""
    f = fwd_dir.normalized()
    u = (up_dir - f * up_dir.dot(f))
    if u.length < 1e-4:
        u = Vector((0, 0, 1)) if abs(f.z) < 0.9 else Vector((1, 0, 0))
        u = (u - f * u.dot(f))
    u.normalize()
    s = f.cross(u).normalized()

    p0 = base_pos
    p1 = base_pos + f * (length * 0.36) + u * (length * arch * 0.65)
    p2 = base_pos + f * (length * 0.72) + u * (length * arch * 0.45)
    p3 = base_pos + f * length - u * (length * arch * 0.15)

    hw1 = width * 0.48
    hw2 = width * 0.34
    lift = width * 0.16

    v0 = bm.verts.new(p0)
    v1c = bm.verts.new(p1)
    v1l = bm.verts.new(p1 - s * hw1 + u * lift)
    v1r = bm.verts.new(p1 + s * hw1 + u * lift)
    v2c = bm.verts.new(p2)
    v2l = bm.verts.new(p2 - s * hw2 + u * lift * 0.7)
    v2r = bm.verts.new(p2 + s * hw2 + u * lift * 0.7)
    v3 = bm.verts.new(p3)

    bm.faces.new((v0, v1l, v1c))
    bm.faces.new((v0, v1c, v1r))
    bm.faces.new((v1l, v2l, v2c, v1c))
    bm.faces.new((v1c, v2c, v2r, v1r))
    bm.faces.new((v2l, v3, v2c))
    bm.faces.new((v2c, v3, v2r))


# ===========================================================================
# 1. HERO STAR-LORD — Ravager Space-Outlaw, Silver Element-Mask, Quad Blasters
# ===========================================================================

def _build_starlord_helmet(hero, hb, mat_silver, mat_gun, mat_dark, mat_lens_red, mat_brass):
    """Build Star-Lord's unmistakable contoured open-top metallic silver cybernetic respirator helmet:
    curved brow crown sealing seamlessly up to his tousled blonde hair (ZERO black forehead gap!),
    sculpted angular cheekbones, deep crimson-red optical lens goggles, corrugated breather-grill
    jawline, side respirator filters, and sleek ear-comm pods!"""
    sc = hero.total_scale
    hc = hb["center"]
    hw = hb["width"] * 0.5
    hd = hb["depth"] * 0.5
    eye_z = hb["eye_z"]
    front_y = hb["min_y"]
    chin_z = hb["min_z"]

    y0 = front_y - 0.015 * sc

    # 1. Dark inner face seal strictly recessed behind goggles & vents (NEVER poking above brow!)
    inner_seal = add_sphere_part(
        "SLMaskInnerDark",
        Vector((0.0, hc.y - 0.002 * sc, eye_z - 0.022 * sc)),
        1.0,
        mat_dark,
        segs=18,
        rings=12,
        scale_vec=(hw * 0.90, hd * 0.84, (eye_z - chin_z) * 0.80),
    )
    hero.attach_rigid_to_bone(inner_seal, "head")

    # 2. Contoured Sculpted Metallic Silver Element-Mask Faceplate (tapered heroic jaw, sleek brow crest!)
    L = {
        # Open-top curved metallic brow crown reaching seamlessly into the blonde hair roots!
        "A0": (0.000,      y0 + 0.004 * sc, eye_z + 0.052 * sc),  # central raised brow shield
        "A1": (0.025 * sc, y0 + 0.010 * sc, eye_z + 0.056 * sc),  # upper brow arch inner
        "A2": (0.055 * sc, y0 + 0.028 * sc, eye_z + 0.048 * sc),  # upper brow arch outer
        "A3": (0.074 * sc, y0 + 0.056 * sc, eye_z + 0.032 * sc),  # sweeping temple rim

        # Overhanging determined V-angled ocular brow ridge
        "B0": (0.000,      y0 - 0.005 * sc, eye_z + 0.015 * sc),  # glabella bridge
        "B1": (0.016 * sc, y0 - 0.001 * sc, eye_z + 0.018 * sc),  # inner eye brow
        "B2": (0.050 * sc, y0 + 0.017 * sc, eye_z + 0.023 * sc),  # outer eye brow (fierce upward sweep!)
        "B3": (0.077 * sc, y0 + 0.052 * sc, eye_z + 0.010 * sc),  # temple armor corner

        # Recessed optical goggle housing floor
        "C1": (0.016 * sc, y0 + 0.013 * sc, eye_z + 0.012 * sc),
        "C2": (0.049 * sc, y0 + 0.028 * sc, eye_z + 0.015 * sc),
        "C3": (0.016 * sc, y0 + 0.012 * sc, eye_z - 0.011 * sc),
        "C4": (0.049 * sc, y0 + 0.027 * sc, eye_z - 0.009 * sc),

        # Chiseled metallic nose bridge & contoured angular cheekbones
        "D0": (0.000,      y0 - 0.013 * sc, eye_z - 0.016 * sc),  # prominent central nose spine
        "D1": (0.014 * sc, y0 - 0.002 * sc, eye_z - 0.015 * sc),  # nose-cheek crease
        "D2": (0.051 * sc, y0 + 0.016 * sc, eye_z - 0.016 * sc),  # sculpted cheekbone apex
        "D3": (0.074 * sc, y0 + 0.055 * sc, eye_z - 0.018 * sc),  # swept side-cheek edge

        # Tapered upper respirator snout & swept-back cheek hollows (NOT boxy!)
        "E0": (0.000,      y0 - 0.017 * sc, eye_z - 0.042 * sc),  # tapered respirator bridge
        "E1": (0.020 * sc, y0 - 0.006 * sc, eye_z - 0.041 * sc),  # respirator upper corner
        "E2": (0.046 * sc, y0 + 0.018 * sc, eye_z - 0.039 * sc),  # tapered mid-cheek
        "E3": (0.065 * sc, y0 + 0.058 * sc, eye_z - 0.042 * sc),  # tapered side jaw wing

        # Tapered corrugated breather jawline & chiseled V-chin!
        "F0": (0.000,      y0 - 0.010 * sc, chin_z + 0.024 * sc), # lower breather lip
        "F1": (0.022 * sc, y0 + 0.000 * sc, chin_z + 0.025 * sc), # breather lower corner
        "F2": (0.041 * sc, y0 + 0.024 * sc, chin_z + 0.018 * sc), # sculpted jaw corner
        "F3": (0.054 * sc, y0 + 0.058 * sc, chin_z + 0.012 * sc), # rear mandible edge

        # Chiseled narrow chin guard
        "G0": (0.000,      y0 + 0.005 * sc, chin_z - 0.006 * sc),
        "G1": (0.018 * sc, y0 + 0.012 * sc, chin_z - 0.004 * sc),
        "G2": (0.036 * sc, y0 + 0.032 * sc, chin_z + 0.001 * sc),
    }

    bm_m = bmesh.new()
    vmap = {}

    def _v(key, sgn=1.0):
        x, y, z = L[key]
        if abs(x) < 1e-6:
            kid = (key, 0)
            if kid not in vmap:
                vmap[kid] = bm_m.verts.new(Vector((0.0, y, z)))
            return vmap[kid]
        kid = (key, 1 if sgn > 0 else -1)
        if kid not in vmap:
            vmap[kid] = bm_m.verts.new(Vector((sgn * x, y, z)))
        return vmap[kid]

    def _sym(keys):
        bm_m.faces.new([_v(k, 1.0) for k in keys])
        bm_m.faces.new([_v(k, -1.0) for k in reversed(keys)])

    _sym(("A0", "B0", "B1", "A1"))
    _sym(("A1", "B1", "B2", "A2"))
    _sym(("A2", "B2", "B3", "A3"))

    _sym(("B0", "D0", "D1", "C3", "C1", "B1"))
    _sym(("B1", "C1", "C2", "B2"))
    _sym(("B2", "C2", "C4", "D2"))
    _sym(("B2", "D2", "D3", "B3"))
    _sym(("C1", "C3", "C4", "C2"))
    _sym(("C3", "D1", "D2", "C4"))

    _sym(("D0", "E0", "E1", "D1"))
    _sym(("D1", "E1", "E2", "D2"))
    _sym(("D2", "E2", "E3", "D3"))

    _sym(("E0", "F0", "F1", "E1"))
    _sym(("E1", "F1", "F2", "E2"))
    _sym(("E2", "F2", "F3", "E3"))
    _sym(("F0", "G0", "G1", "F1"))
    _sym(("F1", "G1", "G2", "F2"))
    _sym(("F2", "G2", "F3"))

    mask_obj = _make_mesh_obj("SLMaskFaceplate", bm_m, mat_silver, smooth=False)
    _solidify_and_apply(mask_obj, 0.0052 * sc, offset=1.0, bevel_w=0.0012 * sc, edge_split_deg=28.0, smooth=True)
    hero.attach_rigid_to_bone(mask_obj, "head")

    # Dark gunmetal forehead vent trim notch & central brow spine crest!
    hero.attach_rigid_to_bone(
        add_faceted_box(
            "SLMaskForeheadCrest",
            Vector((0.0, y0 + 0.001 * sc, eye_z + 0.036 * sc)),
            (0.016 * sc, 0.012 * sc, 0.034 * sc),
            rot_deg(12, 0, 0),
            mat_gun,
            bevel=0.0018 * sc,
        ),
        "head",
    )

    # 3. Bold Glowing Deep Crimson-Red Optical Lens Goggles + Raised Silver Bezel Rings!
    for side, sgn in (("L", 1.0), ("R", -1.0)):
        p_tl = Vector((sgn * L["C1"][0], L["C1"][1], L["C1"][2]))
        p_tr = Vector((sgn * L["C2"][0], L["C2"][1], L["C2"][2]))
        p_bl = Vector((sgn * L["C3"][0], L["C3"][1], L["C3"][2]))
        p_br = Vector((sgn * L["C4"][0], L["C4"][1], L["C4"][2]))
        ec = (p_tl + p_tr + p_bl + p_br) * 0.25
        u_ax = ((p_tr - p_tl) + (p_br - p_bl)).normalized()
        v_raw = ((p_tl - p_bl) + (p_tr - p_br)).normalized()
        n_ax = u_ax.cross(v_raw).normalized()
        if n_ax.y > 0:
            n_ax = -n_ax
        v_ax = n_ax.cross(u_ax).normalized()
        if v_ax.z < 0:
            v_ax = -v_ax
        u_r = v_ax.cross(n_ax).normalized()
        rot_cyl = Matrix((u_r, v_ax, n_ax)).transposed()

        hero.attach_rigid_to_bone(
            add_faceted_cylinder(
                f"SLGoggleHousing_{side}", ec + n_ax * (0.003 * sc),
                0.0172 * sc, 0.0160 * sc, 0.010 * sc, rot_cyl, mat_gun, segs=16, bevel=0.0014 * sc,
            ),
            "head",
        )
        hero.attach_rigid_to_bone(
            _build_torus_ribbon(
                f"SLGoggleBezel_{side}", ec + n_ax * (0.0078 * sc),
                0.0156 * sc, 0.0038 * sc, 0.0044 * sc, rot_cyl, mat_silver, segs=18,
            ),
            "head",
        )
        hero.attach_rigid_to_bone(
            add_sphere_part(
                f"SLGoggleLens_{side}", ec + n_ax * (0.0062 * sc),
                0.0142 * sc, mat_lens_red, segs=16, rings=10,
                scale_vec=(1.10, 0.90, 0.56), rot_mat=rot_cyl,
            ),
            "head",
        )

    # 4. Angled Corrugated Breather-Grill Jawline & Side Respirator Filter Pods!
    hero.attach_rigid_to_bone(
        add_faceted_box(
            "SLBreatherCore",
            Vector((0.0, y0 - 0.014 * sc, chin_z + 0.036 * sc)),
            (0.042 * sc, 0.016 * sc, 0.034 * sc),
            rot_deg(-12, 0, 0), mat_dark, bevel=0.002 * sc,
        ),
        "head",
    )
    for k in range(4):
        fz = chin_z + (0.023 + k * 0.0082) * sc
        fy = y0 - (0.0175 + (3 - k) * 0.0012) * sc
        w_slat = (0.040 - abs(k - 1.5) * 0.004) * sc
        hero.attach_rigid_to_bone(
            add_faceted_box(
                f"SLBreatherSlat_{k}", Vector((0.0, fy, fz)),
                (w_slat, 0.010 * sc, 0.0040 * sc), rot_deg(-10, 0, 0),
                mat_gun if (k % 2 == 0) else mat_silver, bevel=0.0009 * sc,
            ),
            "head",
        )
    hero.attach_rigid_to_bone(
        add_faceted_box(
            "SLNoseSpine", Vector((0.0, y0 - 0.012 * sc, eye_z - 0.018 * sc)),
            (0.009 * sc, 0.014 * sc, 0.046 * sc), rot_deg(-8, 0, 0), mat_gun, bevel=0.0015 * sc,
        ),
        "head",
    )

    # Cheek respirator canisters, sleek silver ear-comm pods & contoured side-helmet armor bands!
    for side, sgn in (("L", 1.0), ("R", -1.0)):
        can_p = Vector((sgn * 0.043 * sc, y0 + 0.006 * sc, chin_z + 0.032 * sc))
        can_rot = rot_deg(82, 0, -sgn * 34)
        hero.attach_rigid_to_bone(
            add_faceted_cylinder(
                f"SLRespiratorPod_{side}", can_p, 0.0130 * sc, 0.0105 * sc, 0.023 * sc,
                can_rot, mat_gun, segs=14, bevel=0.0018 * sc,
            ),
            "head",
        )
        hero.attach_rigid_to_bone(
            add_faceted_cylinder(
                f"SLRespiratorRing_{side}", can_p + Vector((sgn * 0.006 * sc, -0.008 * sc, -0.002 * sc)),
                0.0090 * sc, 0.0085 * sc, 0.006 * sc, can_rot, mat_brass, segs=12, bevel=0.001 * sc,
            ),
            "head",
        )
        ep = Vector((sgn * (hw * 1.03), hc.y + 0.006 * sc, eye_z - 0.008 * sc))
        hero.attach_rigid_to_bone(
            add_faceted_cylinder(
                f"SLEarPod_{side}", ep, 0.029 * sc, 0.023 * sc, 0.015 * sc,
                rot_deg(0, 90, 0), mat_silver, segs=16, bevel=0.0025 * sc,
            ),
            "head",
        )
        hero.attach_rigid_to_bone(
            add_faceted_cylinder(
                f"SLEarPodCore_{side}", ep + Vector((sgn * 0.0055 * sc, 0.0, 0.0)),
                0.014 * sc, 0.013 * sc, 0.008 * sc, rot_deg(0, 90, 0), mat_gun, segs=14, bevel=0.0012 * sc,
            ),
            "head",
        )
        hero.attach_rigid_to_bone(
            add_faceted_box(
                f"SLTempleStrap_{side}",
                Vector((sgn * (hw * 0.98), (y0 + 0.052 * sc + ep.y) * 0.5, eye_z + 0.006 * sc)),
                (0.014 * sc, 0.058 * sc, 0.044 * sc), rot_deg(4, 0, -sgn * 14), mat_silver, bevel=0.003 * sc,
            ),
            "head",
        )
        hero.attach_rigid_to_bone(
            add_faceted_box(
                f"SLJawStrap_{side}",
                Vector((sgn * (hw * 0.88), hc.y - 0.010 * sc, chin_z + 0.022 * sc)),
                (0.014 * sc, 0.068 * sc, 0.025 * sc), rot_deg(18, 0, -sgn * 18), mat_gun, bevel=0.0025 * sc,
            ),
            "head",
        )

    # Contoured silver rear occipital band hugging the back of lower skull (leaves top hair open!)
    bm_hb = bmesh.new()
    n_arc = 16
    hb_pts = []
    for k in range(n_arc + 1):
        ang = -0.15 + (k / float(n_arc)) * (math.pi + 0.30)
        px = math.cos(ang) * (hw * 1.04)
        py = hc.y + math.sin(ang) * (hd * 1.02)
        pz = eye_z - 0.010 * sc - 0.014 * sc * math.sin(ang)
        hb_pts.append(Vector((px, py, pz)))
    _loft_tube(bm_hb, hb_pts, [0.013 * sc] * len(hb_pts), segs=8, aspect_x=0.55, aspect_y=1.55, up_hint=Vector((0, 0, 1)))
    hero.attach_rigid_to_bone(_make_mesh_obj("SLHelmetRearBand", bm_hb, mat_silver, smooth=True), "head")

    hero.attach_rigid_to_bone(
        add_faceted_box(
            "SLChinUnderSeal", Vector((0.0, y0 + 0.038 * sc, chin_z - 0.003 * sc)),
            (hw * 0.90, 0.050 * sc, 0.014 * sc), rot_deg(10, 0, 0), mat_gun, bevel=0.003 * sc,
        ),
        "head",
    )


def _build_starlord_quiff_hair(hero, hb, mat_hair):
    """Build lush swept sandy-blonde crown hair emerging directly out of the open-top helmet rim
    with ZERO dark forehead gap!"""
    sc = hero.total_scale
    hc = hb["center"]
    hw = hb["width"] * 0.5
    hd = hb["depth"] * 0.5
    hh = hb["height"]
    crown_z = hb["max_z"]
    eye_z = hb["eye_z"]
    front_y = hb["min_y"]

    # Snug crown hair volume filling the entire open top down to the silver brow crest (z ~ eye_z + 0.044)!
    hero.extract_shell(
        "SLHairCrownCap",
        lambda rx, ry, rz, fs: (fs in FS_HEAD_ALL) and (
            (rz > 1.608 and ry > -0.140)
            or (rz > 1.562 and ry > -0.035)
            or (rz > 1.512 and ry > 0.018)
        ),
        mat_hair,
        offset=0.0085,
        thickness=0.018,
        smooth_iters=3,
    )

    bm = bmesh.new()
    # Thick overlapping sandy-blonde windswept quiff locks rooting directly behind the silver brow rim!
    quiff_specs = [
        (-0.76, -0.60, -0.44, 0.018, 0.27),
        (-0.50, -0.32, -0.10, 0.042, 0.31),
        (-0.22, -0.02,  0.22, 0.056, 0.34),
        ( 0.08,  0.26,  0.48, 0.054, 0.33),
        ( 0.34,  0.52,  0.70, 0.040, 0.30),
        ( 0.58,  0.72,  0.86, 0.022, 0.25),
    ]
    for u0, u1, u2, zl, rm in quiff_specs:
        p0 = Vector((u0 * hw * 0.80, hc.y + hd * 0.38, crown_z - hh * 0.03))
        p1 = Vector((u1 * hw * 0.88, hc.y - hd * 0.14, crown_z + hh * (0.04 + zl * 1.2)))
        p2 = Vector((u2 * hw * 0.90, front_y + hd * (0.09 + 0.32 * u1 * u1), eye_z + 0.052 * sc + hh * zl))
        p3 = Vector(((u2 + 0.12) * hw * 0.88, front_y + hd * (0.20 + 0.34 * u2 * u2), eye_z + 0.042 * sc + hh * zl * 0.45))
        pts = [_bezier3(p0, p1, p2, p3, k / 6.0) for k in range(7)]
        rads = [hw * rm * (0.90 + 0.22 * math.sin((k / 6.0) * math.pi)) * (1.0 - 0.70 * ((k / 6.0) ** 1.6)) for k in range(7)]
        _loft_tube(bm, pts, rads, segs=8, aspect_x=1.40, aspect_y=0.64, taper_tip=True, up_hint=Vector((0, 0, 1)))

    # Sculpted side & rear hair sweep seamlessly meeting the silver rear band
    for i in range(11):
        u = (i / 10.0) * 2.0 - 1.0
        ang = u * 1.32
        sx, cy = math.sin(ang), math.cos(ang)
        p0 = Vector((sx * hw * 0.78, hc.y + cy * hd * 0.58, crown_z - hh * 0.03))
        p1 = Vector((sx * hw * 1.00, hc.y + cy * hd * 0.96, hc.z + hh * 0.14))
        p2 = Vector((sx * hw * 0.98, hc.y + cy * hd * 1.00, eye_z - 0.008 * sc))
        _loft_tube(bm, [p0, p1, p2], [hw * 0.26, hw * 0.25, hw * 0.10], segs=7, aspect_x=1.35, aspect_y=0.58, taper_tip=True)

    obj = _make_mesh_obj("SLHairQuiff", bm, mat_hair, smooth=True)
    hero.attach_rigid_to_bone(obj, "head")
    return obj


def _build_starlord_quad_blaster(hero, side, mat_silver, mat_gun, mat_grip, mat_amber, mat_brass):
    """Build Star-Lord's iconic bold double-stacked over-under Quad Blaster anchored 100% locked
    inside `hand.{side}` grip frame BEFORE posing!"""
    sc = hero.total_scale * 1.16  # 16% heroic collectible boost for unmistakable tabletop silhouette!
    hf = hero.get_hand_frame(side)
    gc = hf["grip_center"]
    up_ax = hf["grip_axis"].normalized()
    f_raw = hf["finger_dir"]
    fwd_ax = (f_raw - up_ax * f_raw.dot(up_ax)).normalized()
    fwd_ax = (fwd_ax * math.cos(math.radians(8.0)) + up_ax * math.sin(math.radians(8.0))).normalized()
    up_ax = (up_ax - fwd_ax * up_ax.dot(fwd_ax)).normalized()
    side_ax = fwd_ax.cross(up_ax).normalized()
    rot3 = Matrix((side_ax, fwd_ax, up_ax)).transposed()
    rot_barrel = Matrix((side_ax, up_ax, fwd_ax)).transposed()

    def _p(sx, fy, uz):
        return gc + side_ax * (sx * sc) + fwd_ax * (fy * sc) + up_ax * (uz * sc)

    def _attach(o):
        return hero.attach_rigid_to_bone(o, f"hand.{side}")

    # Ergonomic dark pistol grip locked inside curled fingers
    _attach(add_faceted_box(
        f"SLBlasterGrip_{side}", _p(0.0, -0.004, -0.008),
        (0.020 * sc, 0.030 * sc, 0.084 * sc), rot3 @ rot_deg(-10, 0, 0), mat_grip, bevel=0.004 * sc,
    ))
    _attach(add_faceted_box(
        f"SLBlasterPommel_{side}", _p(0.0, -0.011, -0.048),
        (0.024 * sc, 0.036 * sc, 0.012 * sc), rot3, mat_silver, bevel=0.002 * sc,
    ))

    # Central gunmetal frame & trigger guard bow
    _attach(add_faceted_box(
        f"SLBlasterFrame_{side}", _p(0.0, 0.030, 0.044),
        (0.032 * sc, 0.124 * sc, 0.058 * sc), rot3, mat_gun, bevel=0.003 * sc,
    ))
    _attach(add_faceted_box(
        f"SLBlasterGuard_{side}", _p(0.0, 0.060, 0.002),
        (0.016 * sc, 0.012 * sc, 0.066 * sc), rot3 @ rot_deg(10, 0, 0), mat_silver, bevel=0.002 * sc,
    ))

    # LOWER BARREL ASSEMBLY (underslung silver plasma barrel + glowing amber muzzle)
    _attach(add_faceted_cylinder(
        f"SLBlasterLowBarrel_{side}", _p(0.0, 0.112, 0.018),
        0.0165 * sc, 0.0148 * sc, 0.145 * sc, rot_barrel, mat_silver, segs=14, bevel=0.002 * sc,
    ))
    _attach(add_faceted_box(
        f"SLBlasterLowShroud_{side}", _p(0.0, 0.106, 0.015),
        (0.038 * sc, 0.102 * sc, 0.026 * sc), rot3, mat_gun, bevel=0.003 * sc,
    ))
    _attach(add_faceted_cylinder(
        f"SLBlasterLowMuzzle_{side}", _p(0.0, 0.186, 0.018),
        0.0125 * sc, 0.0115 * sc, 0.014 * sc, rot_barrel, mat_amber, segs=12, bevel=0.001 * sc,
    ))

    # UPPER BARREL ASSEMBLY (longer raised iconic silver top barrel + side brass coils!)
    _attach(add_faceted_box(
        f"SLBlasterTopSlide_{side}", _p(0.0, 0.060, 0.074),
        (0.038 * sc, 0.185 * sc, 0.034 * sc), rot3, mat_silver, bevel=0.004 * sc,
    ))
    _attach(add_faceted_cylinder(
        f"SLBlasterTopBarrel_{side}", _p(0.0, 0.148, 0.072),
        0.0175 * sc, 0.0155 * sc, 0.152 * sc, rot_barrel, mat_silver, segs=14, bevel=0.002 * sc,
    ))
    _attach(add_faceted_cylinder(
        f"SLBlasterTopTip_{side}", _p(0.0, 0.226, 0.072),
        0.0135 * sc, 0.0125 * sc, 0.015 * sc, rot_barrel, mat_amber, segs=12, bevel=0.001 * sc,
    ))
    _attach(add_faceted_cylinder(
        f"SLBlasterRearCap_{side}", _p(0.0, -0.036, 0.070),
        0.017 * sc, 0.013 * sc, 0.030 * sc, rot_barrel, mat_gun, segs=12, bevel=0.002 * sc,
    ))
    _attach(add_faceted_box(
        f"SLBlasterMuzzleStrut_{side}", _p(0.0, 0.166, 0.045),
        (0.020 * sc, 0.022 * sc, 0.066 * sc), rot3, mat_silver, bevel=0.002 * sc,
    ))
    for s_off in (-0.021, 0.021):
        _attach(add_faceted_cylinder(
            f"SLBlasterCoil_{side}_{s_off:+.2f}", _p(s_off, 0.062, 0.056),
            0.0072 * sc, 0.0072 * sc, 0.078 * sc, rot_barrel, mat_brass, segs=10, bevel=0.001 * sc,
        ))


def _build_starlord_coat_skirts(hero, bones, mat_jacket):
    """Build Star-Lord's tailored, deeply pleated, open-front Ravager leather trench coat skirts
    AFTER posing — tucked smoothly UNDER his belt (ZERO waist shelf!) with split back tail vent
    and automatic BVH body-clearance so legs NEVER clip!"""
    pel_h = bones["pelvis"]["head"]
    pel_t = bones["pelvis"]["tail"]
    pel_m = bones["pelvis"]["matrix"].to_3x3()
    right_v = pel_m @ Vector((1.0, 0.0, 0.0))
    right_v = Vector((right_v.x, right_v.y, 0.0))
    if right_v.length < 1e-4:
        right_v = Vector((1.0, 0.0, 0.0))
    right_v.normalize()
    back_v = Vector((-right_v.y, right_v.x, 0.0))
    if back_v.y < 0:
        back_v = -back_v
    back_v.normalize()

    # Anchor top seam tucked tightly INSIDE the waist belt radius so the belt cinches seamlessly (ZERO waist step!)
    waist_c = pel_h.lerp(pel_t, 0.90)
    w_pts = [
        v.co for v in hero.body.data.vertices
        if abs(v.co.z - waist_c.z) < 0.045 and (v.co - waist_c).length < 0.22
    ]
    if w_pts:
        rx_w = max(0.102, max(abs((p - waist_c).dot(right_v)) for p in w_pts) + 0.002)
        ry_w = max(0.076, max(abs((p - waist_c).dot(back_v)) for p in w_pts) + 0.003)
    else:
        rx_w, ry_w = 0.118, 0.088

    # Build TWO dramatic tailored split coat tails (Left tail & Right tail separated by sleek back vent & open front!)
    clearance_targets = [
        o for o in hero.all_objs
        if o.type == 'MESH' and (o is hero.body or "boot" in o.name.lower())
    ]
    objs = []
    coat_len = 0.54
    for side, sgn in (("L", 1.0), ("R", -1.0)):
        u_segs = 18
        v_segs = 16
        bm = bmesh.new()
        grid = []
        for iv in range(v_segs + 1):
            tv = iv / float(v_segs)
            row = []
            # Smooth fitted waist -> natural billowing leather flare (zero stiff cone!)
            flare_x = 1.0 + 0.62 * (tv ** 1.15)
            flare_y = 1.0 + 0.72 * (tv ** 1.12)
            wind_back = 0.21 * (tv ** 1.45)
            wind_side = (0.045 + sgn * 0.048) * (tv ** 1.35)
            # Back vent opens smoothly below upper hip (tv > 0.25)!
            vent_gap = math.radians(2.0 + 13.0 * max(0.0, (tv - 0.18) / 0.82) ** 1.2)
            ang_start = sgn * vent_gap
            ang_end   = sgn * math.radians(134.0)
            for iu in range(u_segs + 1):
                tu = iu / float(u_segs)  # 0 = back vent edge, 1 = front lapel edge
                ang = ang_start + (ang_end - ang_start) * tu
                ca, sa = math.cos(ang), math.sin(ang)

                # Rich organic tailored drapery folds growing smoothly below waist
                fold_env = max(0.0, (tv - 0.08) / 0.92)
                pleat = (
                    math.sin(tu * math.pi * 3.5 + tv * 1.1) * 0.022
                    + math.cos(tu * math.pi * 5.0 - tv * 0.8) * 0.010
                ) * (fold_env ** 1.05)
                # Dramatic tailored hem: sweeps slightly longer at outer back corner, curving upward toward front lapels!
                hem_mult = 1.0 + 0.06 * math.sin(tu * math.pi) - 0.12 * (tu ** 2)
                hem_wave = 0.018 * math.sin(tu * math.pi * 3.0) * (tv ** 1.7)
                z_cur = waist_c.z - coat_len * tv * hem_mult + hem_wave

                # Extra wind clearance for front-right driving knee!
                extra_out = 0.068 * max(0.0, -ca) * (tv ** 1.15)
                rad_dir = right_v * sa + back_v * ca
                pos = (
                    Vector((waist_c.x, waist_c.y, z_cur))
                    + right_v * (sa * rx_w * flare_x + wind_side)
                    + back_v * (ca * ry_w * flare_y + wind_back)
                    + rad_dir * (pleat + extra_out)
                )
                row.append(bm.verts.new(pos))
            grid.append(row)

        for iv in range(v_segs):
            for iu in range(u_segs):
                if sgn > 0:
                    bm.faces.new((grid[iv][iu], grid[iv][iu + 1], grid[iv + 1][iu + 1], grid[iv + 1][iu]))
                else:
                    bm.faces.new((grid[iv][iu + 1], grid[iv][iu], grid[iv + 1][iu], grid[iv + 1][iu + 1]))

        tail_obj = _make_mesh_obj(f"SLCoatTail_{side}", bm, mat_jacket, smooth=True)
        enforce_body_clearance(
            tail_obj,
            clearance_targets,
            min_gap=0.020,
            push_bias=back_v * 0.82 + right_v * (sgn * 0.28) + Vector((0.0, 0.0, 0.04)),
            smooth_iters=6,
            pin_top_z=waist_c.z - 0.032,
        )
        _solidify_and_apply(tail_obj, 0.011, offset=1.0, subsurf=1, smooth=True)
        objs.append(tail_obj)
    return objs


def build_hero_starlord(models_dir, mobile_dir, audit_dir=None):
    hero = StudioHero(
        archetype="athletic",
        height_mult=1.01,
        hand_styles={"L": "grip", "R": "grip"},
        expression={"brow": 0.4},
    )
    hs = hero.total_scale
    hb = hero.get_head_bounds()

    # 1. Crisp 1024x1024 UV-painted Ravager flight shirt, dark charcoal trousers, skin neck & fingerless hands
    c_charcoal = hex_rgb01("#252a38")
    c_char_d   = hex_rgb01("#191d28")
    c_shirt    = hex_rgb01("#2f3545")
    c_burg_u   = hex_rgb01("#681421")
    c_skin     = hex_rgb01("#dfa985")
    c_blonde   = hex_rgb01("#b98c4a")
    c_gun      = hex_rgb01("#1c212c")
    c_pipe     = hex_rgb01("#4f586b")

    exposed_finger_fs = []
    for side in ("L", "R"):
        for fn in ("index", "middle", "ring", "pinky"):
            exposed_finger_fs.extend(FINGER_SETS[side][fn][1:])
        exposed_finger_fs.extend(FINGER_SETS[side]["thumb"][1:])
    exposed_finger_fs = list(set(exposed_finger_fs))

    def paint_starlord(X, Y, Z, NY, FS):
        rgb = np.empty(X.shape + (3,), dtype=np.float32)
        rgb[:] = c_charcoal
        ax = np.abs(X)

        leg_seam = (Z > 0.36) & (Z < 0.92) & ((np.abs(Y) < 0.016) | ((Z > 0.43) & (Z < 0.51) & (Y < -0.02)))
        rgb[leg_seam] = c_char_d

        # Dark slate-charcoal flight shirt on chest front + subtle vertical tactical ribs
        chest_front = (Z >= 0.94) & (Z <= 1.385) & (Y < -0.02) & (ax < 0.095)
        rib = (np.sin(Z * 185.0) > 0.35) & chest_front
        rgb[chest_front] = c_shirt
        rgb[rib] = c_charcoal
        rgb[chest_front & (ax < 0.007)] = c_pipe

        # Burgundy under-paint beneath jacket sleeves/back so ZERO seam gaps show
        under_jacket = (
            ((Z >= 0.94) & (Z <= 1.40) & (~chest_front) & (~np.isin(FS, list(FS_HEAD_ALL))))
            | (np.isin(FS, [20, 21, 11, 12]) & (Z > 0.915))
        )
        rgb[under_jacket] = c_burg_u

        # Fingerless gloves: charcoal palm/wrist + warm skin exposed finger tips
        is_hand = np.isin(FS, list(FS_HAND_L_ALL | FS_HAND_R_ALL))
        rgb[is_hand] = c_char_d
        rgb[np.isin(FS, exposed_finger_fs)] = c_skin

        # Warm skin neck cleanly visible beneath helmet jaw (regardless of FS boundary!)
        is_head = np.isin(FS, list(FS_HEAD_ALL))
        rgb[is_head] = c_gun
        neck_skin = (Z >= 1.382) & (Z <= 1.472) & (ax < 0.082)
        rgb[neck_skin] = c_skin
        # Sandy-blonde scalp under open-top crown hair so ZERO dark hairline peeks!
        scalp = is_head & ((Z > 1.592) | ((Y > -0.03) & (Z > 1.515)))
        rgb[scalp] = c_blonde

        rgb[Z < 0.37] = c_char_d
        return rgb

    hero.paint_body_uv_texture("hero_starlord", paint_starlord, res=1024, roughness=0.74, metallic=0.0, coat=0.0, mobile_mat_type=0)

    # 2. Calibrated Matte-Satin & True Metallic PBR Materials
    mat_jacket   = make_pbr_mat("SLJacket",      "#8b1d2c", metallic=0.02, roughness=0.72, coat=0.0, specular=0.24, mobile_mat_type=0)
    mat_jacket_d = make_pbr_mat("SLJacketDark",  "#59101c", metallic=0.02, roughness=0.76, coat=0.0, specular=0.22, mobile_mat_type=0)
    mat_leather  = make_pbr_mat("SLLeather",     "#5a3118", metallic=0.02, roughness=0.70, coat=0.0, specular=0.22, mobile_mat_type=0)
    mat_boot     = make_pbr_mat("SLBoot",        "#1e222e", metallic=0.04, roughness=0.68, coat=0.0, specular=0.24, mobile_mat_type=0)
    mat_sole     = make_pbr_mat("SLBootSole",    "#10131a", metallic=0.02, roughness=0.84, coat=0.0, specular=0.18, mobile_mat_type=0)
    mat_glove    = make_pbr_mat("SLGlove",       "#1e222e", metallic=0.02, roughness=0.72, coat=0.0, specular=0.22, mobile_mat_type=0)
    mat_hair     = make_pbr_mat("SLBlondeHair",  "#c59650", metallic=0.0,  roughness=0.76, coat=0.0, specular=0.20, mobile_mat_type=0)
    mat_silver   = make_pbr_mat("SLSilver",      "#d4dde8", metallic=0.88, roughness=0.24, coat=0.24, mobile_mat_type=1)
    mat_gun      = make_pbr_mat("SLGunmetal",    "#2d3545", metallic=0.82, roughness=0.30, coat=0.16, mobile_mat_type=1)
    mat_dark     = make_pbr_mat("SLDarkSeal",    "#11151e", metallic=0.08, roughness=0.68, coat=0.0,  mobile_mat_type=0)
    mat_brass    = make_pbr_mat("SLBrass",       "#d2a23c", metallic=0.86, roughness=0.26, coat=0.20, mobile_mat_type=1)
    # Deep saturated glowing crimson optics (calibrated for AgX so they stay vivid crimson-red, NOT white!)
    mat_lens_red = make_pbr_mat("SLRedOptic",    "#cc0818", metallic=0.0,  roughness=0.16, coat=0.45, emission_hex="#d40616", emission_strength=2.1, mobile_mat_type=3)
    mat_amber    = make_pbr_mat("SLAmberPlasma", "#ff7a0a", metallic=0.0,  roughness=0.18, coat=0.0,  emission_hex="#ff6a00", emission_strength=2.5, mobile_mat_type=3)

    # 3. Sculpted Tousled Sandy-Blonde Crown Hair BEFORE shrinking head
    _build_starlord_quiff_hair(hero, hb, mat_hair)

    # 4. Shrink Studio head cleanly underneath open-top Silver Element-Mask Helmet!
    hero.shrink_head_for_helmet(amount=0.011, include_face=True, hide_eyes=True)
    _build_starlord_helmet(hero, hb, mat_silver, mat_gun, mat_dark, mat_lens_red, mat_brass)

    # 5. Ravager Crimson-Burgundy Leather Trench Jacket (Upper Body + Sleeves + Contoured Ribbed Shoulders + Collar)
    def _jacket_pred(rx, ry, rz, fs):
        if fs in FS_HEAD_ALL:
            return False
        if fs in (20, 21):
            return True
        if fs in (11, 12) and rz > 0.915:
            return True
        if 0.938 <= rz <= 1.415 and fs in (1, 18, 19):
            if ry < -0.025:
                open_hw = 0.048 + max(0.0, rz - 1.18) * 0.20
                return abs(rx) >= open_hw
            return True
        return False

    hero.extract_shell(
        "SLJacketUpper",
        _jacket_pred,
        mat_jacket,
        offset=0.0065,
        thickness=0.010,
        cuff_z_band=(0.915, 0.960),
        cuff_flare=0.008,
        smooth_iters=3,
    )

    # Clean tailored ribbed dark-burgundy shoulder armor patches (ZERO interleaving/z-fighting!)
    hero.extract_shell(
        "SLShoulderPatches",
        lambda rx, ry, rz, fs: (fs in (1, 20, 21)) and (1.280 <= rz <= 1.404) and (abs(rx) >= 0.126) and (abs(rx) <= 0.236),
        mat_jacket_d,
        offset=0.0205,
        thickness=0.011,
        smooth_iters=3,
    )
    # Crisp non-overlapping horizontal quilted leather ribs molded strictly onto upper deltoid cap!
    for ri, (z_lo, z_hi) in enumerate(((1.318, 1.334), (1.348, 1.364), (1.376, 1.392))):
        hero.extract_shell(
            f"SLShoulderQuilt_{ri}",
            lambda rx, ry, rz, fs, a=z_lo, b=z_hi: (fs in (1, 20, 21)) and (a <= rz <= b) and (abs(rx) >= 0.142) and (abs(rx) <= 0.218) and (abs(ry) < 0.052),
            mat_jacket,
            offset=0.032,
            thickness=0.005,
            smooth_iters=2,
        )

    # High Sculpted Upturned Ravager Leather Collar wrapping cleanly around back & sides of neck!
    ch_h, ch_t, _ = hero.get_bone_rest_info("chest")
    col_c = Vector((0.0, ch_t.y + 0.002 * hs, ch_t.z - 0.004 * hs))
    bm_col = bmesh.new()
    c_u, c_v = 20, 6
    c_grid = []
    for iv in range(c_v + 1):
        tv = iv / float(c_v)
        row = []
        r_x = (0.086 + 0.020 * tv) * hs
        r_y = (0.078 + 0.022 * tv) * hs
        for iu in range(c_u + 1):
            tu = (iu / float(c_u)) * 2.0 - 1.0
            ang = tu * math.radians(122.0)
            sa, ca = math.sin(ang), math.cos(ang)
            col_h = (0.092 - 0.028 * (tu * tu)) * hs
            pz = col_c.z + col_h * tv
            row.append(bm_col.verts.new(Vector((sa * r_x, col_c.y + ca * r_y, pz))))
        c_grid.append(row)
    for iv in range(c_v):
        for iu in range(c_u):
            bm_col.faces.new((c_grid[iv][iu], c_grid[iv][iu + 1], c_grid[iv + 1][iu + 1], c_grid[iv + 1][iu]))
    col_obj = _make_mesh_obj("SLJacketCollar", bm_col, mat_jacket, smooth=True)
    _solidify_and_apply(col_obj, 0.009 * hs, offset=1.0)
    hero.attach_rigid_to_bone(col_obj, "chest")

    # Sculpted Front Jacket Lapels + Brass Studs
    body_vs = [v.co for v in hero.body.data.vertices]
    for side, sgn in (("L", 1.0), ("R", -1.0)):
        lap_pts = []
        for k in range(7):
            tz = k / 6.0
            lz = (0.960 + tz * 0.410) * hs
            lx = sgn * (0.056 + max(0.0, (lz / hs) - 1.18) * 0.19) * hs
            near = [p.y for p in body_vs if abs(p.z - lz) < 0.025 * hs and abs(p.x - lx) < 0.030 * hs and p.y < 0]
            ly = (min(near) if near else -0.125 * hs) - 0.015 * hs
            lap_pts.append(Vector((lx, ly, lz)))
        bm_l = bmesh.new()
        _loft_tube(bm_l, lap_pts, [0.0115 * hs] * len(lap_pts), segs=8, aspect_x=1.45, aspect_y=0.62, up_hint=Vector((0, -1, 0)))
        hero.attach_rigid_to_bone(_make_mesh_obj(f"SLLapel_{side}", bm_l, mat_jacket_d, smooth=True), "chest")
        for bi in (2, 4, 5):
            hero.attach_rigid_to_bone(
                add_faceted_cylinder(
                    f"SLLapelStud_{side}_{bi}",
                    lap_pts[bi] + Vector((0, -0.006 * hs, 0)),
                    0.006 * hs, 0.0055 * hs, 0.005 * hs, rot_deg(90, 0, 0), mat_brass, segs=10, bevel=0.001 * hs,
                ),
                "chest",
            )

    # Diagonal Ravager Leather Cross-Chest Strap + Antique Brass Chest Buckle
    strap_pts = []
    for k in range(9):
        t = k / 8.0
        sx = (0.125 - t * 0.250) * hs
        sz = (1.375 - t * 0.400) * hs
        near = [p.y for p in body_vs if abs(p.z - sz) < 0.028 * hs and abs(p.x - sx) < 0.032 * hs and p.y < 0]
        sy = (min(near) if near else -0.130 * hs) - 0.019 * hs
        strap_pts.append(Vector((sx, sy, sz)))
    bm_st = bmesh.new()
    _loft_tube(bm_st, strap_pts, [0.015 * hs] * len(strap_pts), segs=8, aspect_x=1.55, aspect_y=0.45, up_hint=Vector((0, -1, 0)))
    hero.attach_rigid_to_bone(_make_mesh_obj("SLChestStrap", bm_st, mat_leather, smooth=True), "chest")
    bk_p = strap_pts[3] + Vector((0, -0.006 * hs, 0))
    hero.attach_rigid_to_bone(
        add_faceted_box("SLChestBuckle", bk_p, (0.044 * hs, 0.014 * hs, 0.034 * hs), rot_deg(0, -34, 0), mat_brass, bevel=0.003 * hs),
        "chest",
    )
    hero.attach_rigid_to_bone(
        add_faceted_box("SLChestBuckleIn", bk_p + Vector((0, -0.004 * hs, 0)), (0.024 * hs, 0.010 * hs, 0.016 * hs), rot_deg(0, -34, 0), mat_gun, bevel=0.002 * hs),
        "chest",
    )

    # Brown Leather Ravager Belt + Hip Pouches + Guardians Crest Brass Buckle (cinches cleanly over coat waist!)
    hero.extract_shell(
        "SLBelt",
        lambda rx, ry, rz, fs: (0.906 <= rz <= 0.982) and (abs(rx) < 0.205) and (fs in (18, 19)),
        mat_leather,
        offset=0.016,
        thickness=0.012,
        smooth_iters=3,
    )
    bz = 0.947 * hs
    near_b = [p.y for p in body_vs if abs(p.z - bz) < 0.025 * hs and abs(p.x) < 0.035 * hs and p.y < 0]
    yb = (min(near_b) if near_b else -0.118 * hs) - 0.026 * hs
    hero.attach_rigid_to_bone(
        add_faceted_cylinder("SLBeltBuckleBase", Vector((0.0, yb, bz)), 0.036 * hs, 0.032 * hs, 0.014 * hs, rot_deg(90, 0, 0), mat_brass, segs=12, bevel=0.003 * hs),
        "pelvis",
    )
    hero.attach_rigid_to_bone(
        add_faceted_box("SLBeltBuckleCrest", Vector((0.0, yb - 0.006 * hs, bz)), (0.046 * hs, 0.008 * hs, 0.019 * hs), rot_deg(0, 0, 0), mat_silver, bevel=0.002 * hs),
        "pelvis",
    )
    for side, sgn in (("L", 1.0), ("R", -1.0)):
        hero.attach_rigid_to_bone(
            add_faceted_box(
                f"SLHipPouch_{side}",
                Vector((sgn * 0.168 * hs, -0.028 * hs, 0.935 * hs)),
                (0.034 * hs, 0.056 * hs, 0.062 * hs), rot_deg(0, 0, sgn * 12), mat_leather, bevel=0.005 * hs,
            ),
            "pelvis",
        )

    # 6. Fingerless Gloves + Armored Jet-Boots with Metallic Silver Ankle Jet-Thruster Pods!
    glove_palm_fs = {9, 10}
    for side in ("L", "R"):
        for fn in ("index", "middle", "ring", "pinky", "thumb"):
            glove_palm_fs.add(FINGER_SETS[side][fn][0])
    hero.extract_shell(
        "SLFingerlessGloves",
        lambda rx, ry, rz, fs: (fs in glove_palm_fs) or ((fs in (11, 12)) and rz <= 0.922),
        mat_glove,
        offset=0.0035,
        thickness=0.0055,
        smooth_iters=2,
    )

    hero.build_fitted_boots(
        "SLBoots", mat_boot, top_z=0.388, cuff_flare=0.014,
        sole_mat=mat_sole, trim_mat=mat_gun, trim_band=0.022, armor_style=True,
    )
    for side, sgn in (("L", 1.0), ("R", -1.0)):
        ank_h, foot_t, _ = hero.get_bone_rest_info(f"foot.{side}")
        pod_p = Vector((ank_h.x + sgn * 0.056 * hs, ank_h.y + 0.012 * hs, ank_h.z + 0.014 * hs))
        pod_rot = rot_deg(-18, -sgn * 10, 0)
        hero.attach_rigid_to_bone(
            add_faceted_cylinder(f"SLBootThruster_{side}", pod_p, 0.023 * hs, 0.018 * hs, 0.090 * hs, pod_rot, mat_silver, segs=16, bevel=0.003 * hs),
            f"foot.{side}",
        )
        hero.attach_rigid_to_bone(
            add_faceted_cylinder(f"SLBootThrusterCap_{side}", pod_p + Vector((0, -0.006 * hs, 0.045 * hs)), 0.016 * hs, 0.010 * hs, 0.022 * hs, pod_rot, mat_gun, segs=14, bevel=0.002 * hs),
            f"foot.{side}",
        )
        hero.attach_rigid_to_bone(
            add_faceted_cylinder(f"SLBootThrusterNoz_{side}", pod_p + Vector((0, 0.012 * hs, -0.047 * hs)), 0.018 * hs, 0.025 * hs, 0.026 * hs, pod_rot, mat_gun, segs=14, bevel=0.002 * hs),
            f"foot.{side}",
        )
        hero.attach_rigid_to_bone(
            add_faceted_cylinder(f"SLBootThrusterGlow_{side}", pod_p + Vector((0, 0.014 * hs, -0.058 * hs)), 0.016 * hs, 0.016 * hs, 0.012 * hs, pod_rot, mat_amber, segs=12, bevel=0.001 * hs),
            f"foot.{side}",
        )
        hero.attach_rigid_to_bone(
            add_faceted_box(f"SLBootThrusterMount_{side}", pod_p + Vector((-sgn * 0.022 * hs, 0.0, 0.004 * hs)), (0.028 * hs, 0.042 * hs, 0.030 * hs), None, mat_gun, bevel=0.003 * hs),
            f"foot.{side}",
        )

    # 7. Twin Over-Under Quad Blasters locked inside BOTH grip hands BEFORE posing!
    _build_starlord_quad_blaster(hero, "L", mat_silver, mat_gun, mat_glove, mat_amber, mat_brass)
    _build_starlord_quad_blaster(hero, "R", mat_silver, mat_gun, mat_glove, mat_amber, mat_brass)

    # 8. DYNAMIC JET-BOOT HOVER STRIDE & SWAGGERING DUAL-WIELD GUNSLINGER POSE!
    pose_angles = {
        "pelvis": (-6, -15,  4),
        "spine":  (-5, -10, -2),
        "chest":  (-4,  -8, -2),
        "neck":   ( 6,  12,  0),
        "head":   ( 6,  21, -4),
        "foot.L": (-24, 0, 0),
        "foot.R": (-20, 0, 0),
    }
    ik_targets = {
        "leg.R": {
            "target": (-0.18 * hs, -0.10 * hs, 0.30 * hs),
            "pole":   (-0.28 * hs, -0.82 * hs, 0.64 * hs),
        },
        "leg.L": {
            "target": ( 0.22 * hs,  0.20 * hs, 0.06 * hs),
            "pole":   ( 0.32 * hs, -0.45 * hs, 0.44 * hs),
        },
        # Classic dynamic bent-elbow dual-wield gunslinger stance showcasing BOTH Quad Blasters!
        "arm.R": {
            "target": (-0.30 * hs, -0.58 * hs, 1.24 * hs),
            "pole":   (-0.68 * hs,  0.14 * hs, 1.02 * hs),
            "hand_euler": (0.0, 0.0, -6.0),
        },
        "arm.L": {
            "target": ( 0.46 * hs, -0.42 * hs, 1.12 * hs),
            "pole":   ( 0.78 * hs,  0.22 * hs, 1.00 * hs),
            "hand_euler": (0.0, 0.0, 14.0),
        },
    }
    bones = hero.pose_and_finalize(
        pose_angles=pose_angles,
        target_scale=0.86,
        floor_z=0.165,  # Crisp ~0.16 hover lift above plinth deck (punchy exhaust plumes, NOT stilts!)
        ik_targets=ik_targets,
        hand_twists={"R": -22.0, "L": 24.0},
    )

    # 9. Post-Pose Tailored Pleated Split Ravager Leather Coat Tails (ZERO waist shelf, ZERO clipping!)
    for o in _build_starlord_coat_skirts(hero, bones, mat_jacket):
        hero.add_post_prop(o)

    # 10. Twin Sculptural Translucent Glowing Cyan-Orange Jet-Boot Exhaust Flames onto Knowhere Deck!
    mat_jet_orange = make_pbr_mat(
        "SLJetOrangeCore", "#ff5200", metallic=0.0, roughness=0.20, coat=0.0,
        emission_hex="#ff4500", emission_strength=2.9, mobile_mat_type=3,
    )
    mat_jet_cyan = make_pbr_mat(
        "SLJetCyanPlume", "#0ec5f5", metallic=0.0, roughness=0.20, coat=0.0,
        emission_hex="#06b6d4", emission_strength=1.4, alpha=0.40, mobile_mat_type=4,
    )
    mat_jet_ring = make_pbr_mat(
        "SLJetShockRing", "#38e8ff", metallic=0.0, roughness=0.18, coat=0.0,
        emission_hex="#22d3ee", emission_strength=2.6, mobile_mat_type=3,
    )

    plinth_h = 0.054
    for side in ("L", "R"):
        noz_b = hero.get_posed_mesh_bounds(lambda n, s=side: n == f"SLBootThrusterGlow_{s}")
        sole_b = hero.get_posed_mesh_bounds(lambda n, s=side: n == f"SLBoots_Sole_{s}")
        if (noz_b["max"] - noz_b["min"]).length > 1e-4:
            src = noz_b["center"].copy()
        elif (sole_b["max"] - sole_b["min"]).length > 1e-4:
            src = Vector((sole_b["center"].x, sole_b["center"].y, sole_b["min"].z + 0.012))
        else:
            src = bones[f"foot.{side}"]["head"].copy()

        dst_xy = Vector((src.x * 0.88, src.y * 0.88 + 0.035))
        if dst_xy.length > 0.26:
            dst_xy = dst_xy.normalized() * 0.26
        dst = Vector((dst_xy.x, dst_xy.y, plinth_h))

        mid_ctrl = src.lerp(dst, 0.48) + Vector((0.0, 0.022, 0.0))
        n_s = 10
        f_pts = [_bezier3(src, src.lerp(mid_ctrl, 0.6), mid_ctrl.lerp(dst, 0.5), dst, i / float(n_s - 1)) for i in range(n_s)]
        # Vibrant fiery orange inner exhaust core visible clearly inside the translucent cyan sheath!
        r_core = [0.021 + 0.016 * (i / float(n_s - 1)) ** 0.72 * (1.0 - 0.20 * (i / float(n_s - 1))) for i in range(n_s)]
        r_out  = [0.026 + 0.044 * (i / float(n_s - 1)) ** 0.85 for i in range(n_s)]

        bm_fc = bmesh.new()
        _loft_tube(bm_fc, f_pts, r_core, segs=12, flute_amp=0.14, flute_freq=4)
        hero.add_post_prop(_make_mesh_obj(f"SLJetCore_{side}", bm_fc, mat_jet_orange, smooth=True))

        bm_fo = bmesh.new()
        _loft_tube(bm_fo, f_pts[1:], r_out[1:], segs=14, twist_turns=0.55, flute_amp=0.18, flute_freq=5)
        hero.add_post_prop(_make_mesh_obj(f"SLJetOuter_{side}", bm_fo, mat_jet_cyan, smooth=True))

        j_dir = (dst - src).normalized()
        q_j = Vector((0, 0, -1)).rotation_difference(j_dir).to_matrix()
        for k, frac in enumerate((0.32, 0.66)):
            rp = f_pts[int(frac * (n_s - 1))]
            hero.add_post_prop(_build_torus_ribbon(f"SLJetShock_{side}_{k}", rp, 0.032 + 0.016 * frac, 0.006, 0.004, q_j, mat_jet_ring, segs=18))
        # Orange-centered + cyan-rimmed exhaust blast wash on deck!
        hero.add_post_prop(add_faceted_cylinder(
            f"SLJetWashOrange_{side}", Vector((dst.x, dst.y, plinth_h + 0.006)),
            0.056, 0.032, 0.010, None, mat_jet_orange, segs=16, bevel=0.0,
        ))
        hero.add_post_prop(add_faceted_cylinder(
            f"SLJetWash_{side}", Vector((dst.x, dst.y, plinth_h + 0.004)),
            0.098, 0.062, 0.008, None, mat_jet_cyan, segs=18, bevel=0.0,
        ))

    # 11. Cosmic Knowhere Metal-Grate Starship Plinth (radius <= 0.42!)
    mat_deck     = make_pbr_mat("SLKnowhereDeck",  "#2c3545", metallic=0.72, roughness=0.36, coat=0.16, mobile_mat_type=1)
    mat_deck_sub = make_pbr_mat("SLKnowhereSub",   "#161c26", metallic=0.50, roughness=0.52, coat=0.0,  mobile_mat_type=1)
    mat_hazard   = make_pbr_mat("SLKnowhereAmber", "#e88a1a", metallic=0.0,  roughness=0.28, coat=0.0, emission_hex="#f59e0b", emission_strength=2.2, mobile_mat_type=3)

    hero.add_post_prop(_add_diorama_disc("SLKnowhereBase", 0.375, plinth_h - 0.008, mat_deck_sub, segs=16, z_base=0.0))
    hero.add_post_prop(_build_torus_ribbon("SLKnowhereRim", Vector((0, 0, plinth_h - 0.004)), 0.352, 0.044, 0.018, Matrix.Identity(3), mat_deck, segs=16))
    for k in range(-3, 4):
        off = k * 0.082
        bar_len = 2.0 * math.sqrt(max(0.02, 0.335 ** 2 - off * off))
        hero.add_post_prop(add_faceted_box(
            f"SLGrateX_{k}", Vector((0.0, off, plinth_h - 0.003)),
            (bar_len, 0.016, 0.010), None, mat_deck, bevel=0.0015,
        ))
        hero.add_post_prop(add_faceted_box(
            f"SLGrateY_{k}", Vector((off, 0.0, plinth_h - 0.003)),
            (0.016, bar_len, 0.010), None, mat_deck, bevel=0.0015,
        ))
    for k in range(4):
        ang = k * (math.pi * 0.5) + math.pi * 0.25
        bp = Vector((math.cos(ang) * 0.348, math.sin(ang) * 0.348, plinth_h + 0.003))
        hero.add_post_prop(add_faceted_box(
            f"SLDeckBeacon_{k}", bp, (0.064, 0.014, 0.007), rot_deg(0, 0, math.degrees(ang) + 90.0), mat_hazard, bevel=0.001,
        ))

    ground_scene_objects(hero.all_objs, 0.0)
    _log_export_stats("hero_starlord", hero.all_objs)
    export_hero_dual("hero_starlord", hero.all_objs, models_dir, mobile_dir, mobile_target_tris=1850)
    if audit_dir:
        render_hero_verification_sheet(
            "hero_starlord",
            os.path.join(models_dir, "hero_starlord.glb"),
            os.path.join(audit_dir, "hero_starlord_sheet.png"),
            os.path.join(models_dir, "clix_base.glb"),
        )


# ===========================================================================
# 2. HERO ROCKET — Custom Sculpted Anthropomorphic Raccoon Gunslinger!
# ===========================================================================

def _sculpt_rocket_head(head_center, head_rot, mat_fur_vc, mat_fur_white, mat_ear_in, mat_nose, mat_eye_glow, mat_pupil, mat_brow, mat_teeth):
    """Sculpt an unmistakable, expressive collectible-statue Rocket Raccoon head:
    continuous organic sculpted skull + tapered white muzzle + dark bandit eye-mask +
    fierce angled brows + glowing amber-orange eyes w/ dark pupils + shiny black nose +
    soft swept fluffy white cheek-whisker tufts + pointed dark-edged tufted raccoon ears!"""
    objs = []
    hc = Vector(head_center)
    hm4 = Matrix.Translation(hc) @ head_rot.to_4x4()

    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=28, v_segments=18, radius=1.0)
    for v in bm.verts:
        x, y, z = v.co.x, v.co.y, v.co.z
        sx = 0.118 * (1.0 + 0.18 * max(0.0, -z) - 0.14 * max(0.0, z))
        sy = 0.108
        sz = 0.106
        px, py, pz = x * sx, y * sy, z * sz

        if y < -0.15:
            fw = max(0.0, (-y - 0.15) / 0.85)
            mz_w = math.exp(-(((z + 0.18) / 0.42) ** 2))
            mx_w = math.exp(-((x / 0.52) ** 2))
            snout_w = (fw ** 1.25) * mz_w * mx_w
            py -= 0.088 * snout_w
            px *= (1.0 - 0.34 * snout_w)
            pz -= 0.012 * snout_w
            if z > -0.12:
                pz -= 0.010 * snout_w * max(0.0, (z + 0.12))

        cheek_w = math.exp(-(((abs(x) - 0.72) / 0.36) ** 2)) * math.exp(-(((z + 0.24) / 0.34) ** 2)) * max(0.0, (0.35 - y) / 1.2)
        px += (1.0 if x >= 0 else -1.0) * 0.036 * cheek_w
        py -= 0.010 * cheek_w

        for sgn in (-1.0, 1.0):
            dx = (px - sgn * 0.044) / 0.028
            dz = (pz - 0.014) / 0.022
            if py < -0.04 and (dx * dx + dz * dz) < 1.25:
                ew = math.exp(-(dx * dx + dz * dz) * 1.45)
                py += 0.020 * ew

        brow_z = 0.036 + 0.014 * min(1.0, abs(px) / 0.06)
        brow_w = math.exp(-(((pz - brow_z) / 0.015) ** 2)) * math.exp(-((px / 0.072) ** 2)) * max(0.0, (-py - 0.055) / 0.055)
        py -= 0.014 * brow_w

        if y < -0.25 and z < -0.35:
            jw = max(0.0, (-z - 0.35) / 0.65) * max(0.0, (-y - 0.25) / 0.75)
            py += 0.018 * jw

        v.co = Vector((px, py, pz))

    head_obj = _make_mesh_obj("RocketHead", bm, mat_fur_vc, smooth=True)
    ss = head_obj.modifiers.new("Subsurf", 'SUBSURF')
    ss.levels = 2
    ss.render_levels = 2
    apply_modifiers(head_obj)
    set_smooth(head_obj)

    c_fur_base  = hex_to_srgb("#7e6a58")
    c_fur_light = hex_to_srgb("#a99683")
    c_fur_dark  = hex_to_srgb("#3e3128")
    c_mask      = hex_to_srgb("#1b1512")
    c_white     = hex_to_srgb("#efeae1")
    c_mouth     = hex_to_srgb("#221210")

    def _paint_rocket_head(co, norm):
        x, y, z = co.x, co.y, co.z
        ax = abs(x)
        grain = 0.94 + 0.12 * (0.5 + 0.5 * math.sin(x * 160.0 + z * 120.0) * math.cos(y * 140.0))
        r, g, b = c_fur_base[0] * grain, c_fur_base[1] * grain, c_fur_base[2] * grain

        if y < -0.02 and z > 0.010 and ax < 0.024:
            t = max(0.0, 1.0 - ax / 0.024)
            r = r * (1.0 - 0.65 * t) + c_fur_dark[0] * (0.65 * t)
            g = g * (1.0 - 0.65 * t) + c_fur_dark[1] * (0.65 * t)
            b = b * (1.0 - 0.65 * t) + c_fur_dark[2] * (0.65 * t)

        snout_m = (y < -0.095) and (z < 0.008 - ax * 0.45) and (z > -0.075)
        cheek_white = (y < -0.015) and (z < -0.008) and (z > -0.088) and (ax > 0.032)
        brow_white = (y < -0.050) and (abs(z - (0.044 + ax * 0.16)) < 0.011) and (ax > 0.016) and (ax < 0.078)
        if snout_m or cheek_white or brow_white:
            w = 0.92 if (snout_m or brow_white) else 0.80
            r = r * (1.0 - w) + c_white[0] * w
            g = g * (1.0 - w) + c_white[1] * w
            b = b * (1.0 - w) + c_white[2] * w

        if y < -0.032:
            ex = (ax - 0.052) / 0.044
            ez = ((z - 0.010) + (ax - 0.045) * 0.24) / 0.027
            d2 = ex * ex + ez * ez
            if d2 < 1.15:
                mw = max(0.0, min(1.0, (1.15 - d2) / 0.35))
                r = r * (1.0 - mw) + c_mask[0] * mw
                g = g * (1.0 - mw) + c_mask[1] * mw
                b = b * (1.0 - mw) + c_mask[2] * mw

        if y < -0.128 and abs(z - (-0.041 + max(0.0, x) * 0.12)) < 0.0046 and ax < 0.044:
            r, g, b = c_mouth

        if z > 0.055 and ax > 0.025:
            r = r * 0.75 + c_fur_light[0] * 0.25
            g = g * 0.75 + c_fur_light[1] * 0.25
            b = b * 0.75 + c_fur_light[2] * 0.25

        return (max(0.0, min(1.0, r)), max(0.0, min(1.0, g)), max(0.0, min(1.0, b)))

    _paint_mesh_vcol(head_obj, _paint_rocket_head)
    head_obj.data.transform(hm4)
    objs.append(head_obj)

    # Shiny black wet nose + cute peeking white canine smirk fangs!
    nose_p = hm4 @ Vector((0.0, -0.174, -0.015))
    objs.append(add_sphere_part(
        "RocketNose", nose_p, 0.020, mat_nose, segs=14, rings=10,
        scale_vec=(1.15, 0.85, 0.82), rot_mat=head_rot,
    ))
    for side, sgn in (("L", 1.0), ("R", -1.0)):
        fp = hm4 @ Vector((sgn * 0.020, -0.149, -0.044 + max(0.0, sgn) * 0.002))
        objs.append(add_faceted_cylinder(
            f"RocketFang_{side}", fp, 0.0012, 0.0042, 0.010, head_rot @ rot_deg(-12, 0, 0),
            mat_teeth, segs=8, bevel=0.0, smooth=True,
        ))

    # Expressive glowing amber-orange eyes (`eye` in name for Close-Up camera framing!)
    for side, sgn in (("L", 1.0), ("R", -1.0)):
        eye_loc = Vector((sgn * 0.044, -0.098, 0.014))
        eye_w = hm4 @ eye_loc
        objs.append(add_sphere_part(
            f"RocketEye_{side}", eye_w, 0.0198, mat_eye_glow, segs=16, rings=12,
            scale_vec=(1.02, 0.90, 1.00), rot_mat=head_rot,
        ))
        pup_w = hm4 @ (eye_loc + Vector((sgn * 0.002, -0.0156, 0.001)))
        objs.append(add_sphere_part(
            f"RocketPupil_{side}", pup_w, 0.0094, mat_pupil, segs=12, rings=8,
            scale_vec=(0.88, 0.46, 1.05), rot_mat=head_rot,
        ))
        glint_w = hm4 @ (eye_loc + Vector((sgn * 0.0065, -0.0178, 0.0065)))
        objs.append(add_sphere_part(
            f"RocketEyeGlint_{side}", glint_w, 0.0033, mat_teeth, segs=8, rings=6,
        ))
        bm_br = bmesh.new()
        br_pts = [
            hm4 @ Vector((sgn * 0.016, -0.106, 0.028)),
            hm4 @ Vector((sgn * 0.042, -0.104, 0.036)),
            hm4 @ Vector((sgn * 0.072, -0.086, 0.042)),
        ]
        _loft_tube(bm_br, br_pts, [0.0075, 0.0105, 0.0055], segs=8, aspect_x=1.25, aspect_y=0.72, taper_tip=True)
        objs.append(_make_mesh_obj(f"RocketBrow_{side}", bm_br, mat_brow, smooth=True))

    # Lush Softly Curved Swept-Back White Cheek-Whisker Fur Ruffs (organic fur volume, NOT stiff spikes!)
    bm_ck = bmesh.new()
    for sgn in (-1.0, 1.0):
        tufts = [
            (Vector((sgn * 0.082, -0.056, -0.012)), Vector((sgn * 0.128, -0.022, -0.016)), Vector((sgn * 0.150,  0.018, -0.028)), 0.024),
            (Vector((sgn * 0.086, -0.048, -0.032)), Vector((sgn * 0.136, -0.010, -0.042)), Vector((sgn * 0.156,  0.030, -0.056)), 0.027),
            (Vector((sgn * 0.076, -0.040, -0.052)), Vector((sgn * 0.122, -0.004, -0.066)), Vector((sgn * 0.138,  0.032, -0.080)), 0.022),
        ]
        for p0, p1, p2, rad in tufts:
            pts = [hm4 @ _bezier3(p0, p0.lerp(p1, 0.6), p1.lerp(p2, 0.55), p2, k / 4.0) for k in range(5)]
            rads = [rad, rad * 0.92, rad * 0.72, rad * 0.42, 0.004]
            _loft_tube(bm_ck, pts, rads, segs=8, aspect_x=1.20, aspect_y=0.75, taper_tip=True)
    objs.append(_make_mesh_obj("RocketCheekTufts", bm_ck, mat_fur_white, smooth=True))

    # Twin Pointed Dark-Edged Tufted Raccoon Ears
    for side, sgn in (("L", 1.0), ("R", -1.0)):
        bm_eo = bmesh.new()
        bm_ei = bmesh.new()
        e_base = Vector((sgn * 0.068, 0.006, 0.072))
        e_mid  = Vector((sgn * 0.106, 0.012, 0.138))
        e_tip  = Vector((sgn * 0.118, 0.026, 0.186))
        e_pts = [hm4 @ _bezier3(e_base, e_base.lerp(e_mid, 0.6), e_mid.lerp(e_tip, 0.55), e_tip, k / 6.0) for k in range(7)]
        e_rads = [0.036, 0.038, 0.034, 0.028, 0.020, 0.011, 0.004]
        _loft_tube(bm_eo, e_pts, e_rads, segs=10, aspect_x=1.18, aspect_y=0.52, taper_tip=True, up_hint=head_rot @ Vector((0, -1, 0)))
        eo = _make_mesh_obj(f"RocketEarOuter_{side}", bm_eo, mat_fur_vc, smooth=True)
        _inv = hm4.inverted()
        def _paint_ear(co, norm, _inv_m=_inv):
            lc = _inv_m @ co
            if lc.y < 0.002 and lc.z > 0.095:
                return c_white
            if lc.z > 0.155 or lc.y > 0.024:
                return c_mask
            return c_fur_base
        _paint_mesh_vcol(eo, _paint_ear)
        objs.append(eo)

        ei_pts = [hm4 @ (p_l + Vector((-sgn * 0.003, -0.013, 0.002))) for p_l in [
            e_base.lerp(e_mid, 0.25), e_mid, e_mid.lerp(e_tip, 0.68)
        ]]
        _loft_tube(bm_ei, ei_pts, [0.020, 0.018, 0.005], segs=8, aspect_x=0.95, aspect_y=0.32, taper_tip=True, up_hint=head_rot @ Vector((0, -1, 0)))
        objs.append(_make_mesh_obj(f"RocketEarInner_{side}", bm_ei, mat_ear_in, smooth=True))

    return objs


def _sculpt_rocket_paw_gripping(name, grip_center, grip_axis, palm_out, side_sgn, mat_glove, mat_fur):
    """Build a crisp 5-fingered gloved raccoon paw wrapped TIGHTLY around a weapon handle/fore-grip!"""
    objs = []
    # grip_axis runs along handle (up for rear pistol grip, forward for fore-grip); palm_out points toward back of hand!
    g = grip_axis.normalized()
    d = (palm_out - g * palm_out.dot(g)).normalized()  # dorsal back-of-hand outward normal!
    s = g.cross(d).normalized() * side_sgn             # direction fingers curl around handle!
    rm = Matrix((s * side_sgn, d, g)).transposed()

    # Gloved back of hand hugging side/back of grip!
    palm_c = grip_center + d * 0.022
    objs.append(add_faceted_box(
        f"{name}_Palm", palm_c, (0.040, 0.022, 0.048), rm, mat_glove, bevel=0.006, smooth=True,
    ))
    # 4 curled furred raccoon fingers wrapping tightly around the front of the grip!
    bm_f = bmesh.new()
    for fi, z_off in enumerate((-0.016, -0.0055, 0.0055, 0.016)):
        p0 = palm_c + g * z_off + s * 0.014
        p1 = grip_center + g * z_off + d * 0.012 + s * 0.028
        p2 = grip_center + g * z_off - d * 0.018 + s * 0.024
        p3 = grip_center + g * z_off - d * 0.024 + s * 0.002
        _loft_tube(bm_f, [p0, p1, p2, p3], [0.0060, 0.0055, 0.0050, 0.0040], segs=7, taper_tip=True)
    # Opposable thumb curling around opposite side of handle!
    t0 = palm_c + g * 0.018 - s * 0.012
    t1 = grip_center + g * 0.024 + d * 0.004 - s * 0.026
    t2 = grip_center + g * 0.024 - d * 0.018 - s * 0.012
    _loft_tube(bm_f, [t0, t1, t2], [0.0068, 0.0060, 0.0044], segs=7, taper_tip=True)
    objs.append(_make_mesh_obj(f"{name}_Fingers", bm_f, mat_fur, smooth=True))
    return objs


def _build_rocket_heavy_cannon(grip_r, grip_l, mat_gun, mat_silver, mat_orange_glow, mat_orange_paint, mat_dark):
    """Build Rocket's badass oversized Guardians Heavy Twin-Barrel Plasma Cannon cradled
    solidly between his right pistol-grip paw (`grip_r`) and left fore-grip paw (`grip_l`)!"""
    objs = []
    aim = (grip_l - grip_r).normalized()
    up_raw = Vector((0.0, 0.0, 1.0))
    up_ax = (up_raw - aim * up_raw.dot(aim)).normalized()
    side_ax = aim.cross(up_ax).normalized()
    rot_box = Matrix((side_ax, aim, up_ax)).transposed()
    rot_cyl = Matrix((side_ax, up_ax, aim)).transposed()

    def _p(sx, ay, uz):
        return grip_r + side_ax * sx + aim * ay + up_ax * uz

    span = (grip_l - grip_r).length

    # Rear pistol grip (inside Right paw) & angled vertical tactical fore-grip (inside Left paw!)
    objs.append(add_faceted_box(
        "RocketGunRearGrip", _p(0.0, 0.0, 0.006),
        (0.026, 0.038, 0.098), rot_box @ rot_deg(-12, 0, 0), mat_dark, bevel=0.004,
    ))
    objs.append(add_faceted_box(
        "RocketGunForeGrip", grip_l + up_ax * 0.018,
        (0.028, 0.038, 0.088), rot_box @ rot_deg(10, 0, 0), mat_dark, bevel=0.005,
    ))

    # Heavy Rear Shoulder Stock & Main Gunmetal Receiver Chassis
    objs.append(add_faceted_box(
        "RocketGunStock", _p(0.0, -0.105, 0.062),
        (0.056, 0.145, 0.098), rot_box, mat_gun, bevel=0.008,
    ))
    objs.append(add_faceted_box(
        "RocketGunStockPad", _p(0.0, -0.180, 0.058),
        (0.062, 0.022, 0.112), rot_box, mat_dark, bevel=0.005,
    ))
    objs.append(add_faceted_box(
        "RocketGunChassis", _p(0.0, span * 0.50, 0.078),
        (0.094, span + 0.18, 0.106), rot_box, mat_gun, bevel=0.010,
    ))
    objs.append(add_faceted_box(
        "RocketGunShroud", _p(0.0, span * 0.56, 0.128),
        (0.072, span + 0.10, 0.026), rot_box, mat_orange_paint, bevel=0.006,
    ))

    # Massive Twin Heavy Plasma Barrels + Rotary Cooling Fins + Neon-Orange Plasma Muzzles!
    barrel_start = span + 0.06
    barrel_len = 0.278
    barrel_mid = barrel_start + barrel_len * 0.5
    for bi, (bx, bz) in enumerate(((0.0, 0.108), (0.0, 0.050))):
        objs.append(add_faceted_cylinder(
            f"RocketGunBarrel_{bi}", _p(bx, barrel_mid, bz),
            0.028, 0.024, barrel_len, rot_cyl, mat_silver, segs=16, bevel=0.003,
        ))
        objs.append(add_faceted_cylinder(
            f"RocketGunMuzzleBrake_{bi}", _p(bx, barrel_start + barrel_len - 0.018, bz),
            0.034, 0.036, 0.048, rot_cyl, mat_gun, segs=12, bevel=0.004,
        ))
        objs.append(add_faceted_cylinder(
            f"RocketGunMuzzleGlow_{bi}", _p(bx, barrel_start + barrel_len + 0.005, bz),
            0.023, 0.021, 0.016, rot_cyl, mat_orange_glow, segs=14, bevel=0.001,
        ))

    for fi in range(4):
        fy = barrel_start + 0.045 + fi * 0.048
        objs.append(add_faceted_box(
            f"RocketGunCoolingFin_{fi}", _p(0.0, fy, 0.079),
            (0.088, 0.014, 0.118), rot_box, mat_gun, bevel=0.003,
        ))

    # Blazing Neon-Orange Side Energy Power Cells w/ Metallic Protective Rings
    for sgn in (-1.0, 1.0):
        cell_p = _p(sgn * 0.058, span * 0.48, 0.078)
        objs.append(add_faceted_cylinder(
            f"RocketGunCellCore_{sgn:+.0f}", cell_p, 0.022, 0.022, 0.135, rot_cyl, mat_orange_glow, segs=14, bevel=0.002,
        ))
        for cap_off in (-0.068, 0.0, 0.068):
            objs.append(add_faceted_cylinder(
                f"RocketGunCellRing_{sgn:+.0f}_{cap_off:+.2f}", _p(sgn * 0.058, span * 0.48 + cap_off, 0.078),
                0.027, 0.027, 0.016, rot_cyl, mat_silver, segs=14, bevel=0.002,
            ))

    # Top Targeting Scope + Neon-Orange Lens
    scope_p = _p(0.0, span * 0.35, 0.166)
    objs.append(add_faceted_box("RocketGunScopeRail", _p(0.0, span * 0.35, 0.144), (0.026, 0.092, 0.024), rot_box, mat_silver, bevel=0.003))
    objs.append(add_faceted_cylinder("RocketGunScope", scope_p, 0.020, 0.024, 0.115, rot_cyl, mat_gun, segs=14, bevel=0.003))
    objs.append(add_faceted_cylinder("RocketGunScopeLens", _p(0.0, span * 0.35 + 0.058, 0.166), 0.018, 0.017, 0.008, rot_cyl, mat_orange_glow, segs=12, bevel=0.001))

    return objs


def _build_rocket_ammo_plinth(plinth_top_z, mat_crate, mat_crate_d, mat_orange, mat_silver, mat_cyan_glow, mat_amber_glow):
    """Build a detailed metallic Guardians starship ammo-crate & tech-console plinth
    (total height ~0.365, radius <= 0.42!)."""
    objs = []
    deck_h = 0.048
    objs.append(_add_diorama_disc("RocketShipDeck", 0.395, deck_h, mat_crate_d, segs=20, z_base=0.0))
    # Proud metallic deck rim embedded 2mm into RocketShipDeck (top=0.060 -> 12mm proud of 0.048 deck!)
    objs.append(_build_torus_ribbon("RocketDeckRing", Vector((0, 0, deck_h + 0.005)), 0.378, 0.024, 0.014, Matrix.Identity(3), mat_crate, segs=20))

    crate_h = plinth_top_z - deck_h
    crate_rot = rot_deg(0, 0, 14.0)
    crate_c = Vector((0.0, 0.012, deck_h + crate_h * 0.5))
    cw, cd = 0.42, 0.35
    objs.append(add_faceted_box("RocketAmmoCrate", crate_c, (cw, cd, crate_h), crate_rot, mat_crate, bevel=0.014))

    lid_z = plinth_top_z - 0.016
    objs.append(add_faceted_box("RocketCrateLid", Vector((0.0, 0.012, lid_z)), (cw + 0.028, cd + 0.024, 0.032), crate_rot, mat_crate_d, bevel=0.007))
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            p = crate_c + crate_rot @ Vector((sx * (cw * 0.48), sy * (cd * 0.48), 0.0))
            objs.append(add_faceted_box(f"RocketCrateCorner_{sx:+.0f}_{sy:+.0f}", p, (0.056, 0.056, crate_h + 0.010), crate_rot, mat_crate_d, bevel=0.006))

    for sy in (-1.0, 1.0):
        sp = crate_c + crate_rot @ Vector((0.0, sy * (cd * 0.505), 0.035))
        objs.append(add_faceted_box(f"RocketCrateStripe_{sy:+.0f}", sp, (cw * 0.72, 0.014, 0.044), crate_rot, mat_orange, bevel=0.003))
        for lx in (-0.11, 0.11):
            lp = crate_c + crate_rot @ Vector((lx, sy * (cd * 0.515), crate_h * 0.36))
            objs.append(add_faceted_box(f"RocketCrateLatch_{sy:+.0f}_{lx:+.2f}", lp, (0.032, 0.018, 0.058), crate_rot, mat_silver, bevel=0.003))

    con_p = crate_c + crate_rot @ Vector((-0.095, -cd * 0.525, -0.025))
    con_rot = crate_rot @ rot_deg(-22, 0, 0)
    objs.append(add_faceted_box("RocketTechConsole", con_p, (0.155, 0.042, 0.135), con_rot, mat_crate_d, bevel=0.006))
    objs.append(add_faceted_box(
        "RocketTechScreen", con_p + con_rot @ Vector((0.0, -0.022, 0.016)),
        (0.118, 0.006, 0.064), con_rot, mat_cyan_glow, bevel=0.001,
    ))
    for bi, bx in enumerate((-0.038, 0.0, 0.038)):
        objs.append(add_faceted_box(
            f"RocketTechBtn_{bi}", con_p + con_rot @ Vector((bx, -0.023, -0.036)),
            (0.022, 0.008, 0.014), con_rot, mat_amber_glow if bi == 1 else mat_orange, bevel=0.001,
        ))

    for sx in (-1.0, 1.0):
        hp = crate_c + crate_rot @ Vector((sx * (cw * 0.515), 0.0, 0.02))
        objs.append(add_faceted_box(f"RocketCrateHandle_{sx:+.0f}", hp, (0.022, 0.125, 0.024), crate_rot, mat_silver, bevel=0.004))

    for ci, (cx, cy, ang) in enumerate(((0.275, -0.175, 28), (-0.255, -0.205, -42))):
        cp = Vector((cx, cy, deck_h + 0.022))
        crot = rot_deg(90, 0, ang)
        objs.append(add_faceted_cylinder(f"RocketSpareCell_{ci}", cp, 0.020, 0.020, 0.092, crot, mat_silver, segs=12, bevel=0.002))
        objs.append(add_faceted_cylinder(f"RocketSpareGlow_{ci}", cp, 0.021, 0.021, 0.034, crot, mat_amber_glow, segs=12, bevel=0.001))

    return objs


def build_hero_rocket(models_dir, mobile_dir, audit_dir=None):
    clear_scene()
    objs = []

    mat_fur_vc      = make_pbr_mat("RocketFurVC",      "#7e6a58", metallic=0.0,  roughness=0.80, coat=0.0, specular=0.18, use_vertex_color=True, mobile_mat_type=0)
    mat_fur_base    = make_pbr_mat("RocketFurBase",    "#7e6a58", metallic=0.0,  roughness=0.80, coat=0.0, specular=0.18, mobile_mat_type=0)
    mat_fur_white   = make_pbr_mat("RocketFurWhite",   "#efeae1", metallic=0.0,  roughness=0.82, coat=0.0, specular=0.16, mobile_mat_type=0)
    mat_ear_in      = make_pbr_mat("RocketEarInner",   "#c49888", metallic=0.0,  roughness=0.78, coat=0.0, specular=0.18, mobile_mat_type=0)
    mat_brow        = make_pbr_mat("RocketBrowDark",   "#1f1814", metallic=0.0,  roughness=0.80, coat=0.0, specular=0.18, mobile_mat_type=0)
    mat_nose        = make_pbr_mat("RocketNoseWet",    "#12141a", metallic=0.02, roughness=0.24, coat=0.55, mobile_mat_type=2)
    mat_eye_glow    = make_pbr_mat("RocketAmberEye",   "#f5900c", metallic=0.0,  roughness=0.14, coat=0.55, emission_hex="#f07e06", emission_strength=1.8, mobile_mat_type=3)
    mat_pupil       = make_pbr_mat("RocketPupil",      "#080a0e", metallic=0.0,  roughness=0.12, coat=0.60, mobile_mat_type=0)
    mat_teeth       = make_pbr_mat("RocketTeeth",      "#f5f2ea", metallic=0.0,  roughness=0.25, coat=0.30, mobile_mat_type=0)
    mat_suit_navy   = make_pbr_mat("RocketSuitNavy",   "#1d345c", metallic=0.02, roughness=0.74, coat=0.0, specular=0.22, mobile_mat_type=0)
    mat_suit_orange = make_pbr_mat("RocketSuitOrange", "#ea6018", metallic=0.02, roughness=0.72, coat=0.0, specular=0.24, mobile_mat_type=0)
    mat_leather     = make_pbr_mat("RocketLeather",    "#5a3118", metallic=0.02, roughness=0.72, coat=0.0, specular=0.22, mobile_mat_type=0)
    mat_boot        = make_pbr_mat("RocketBoot",       "#1e232e", metallic=0.04, roughness=0.68, coat=0.0, specular=0.24, mobile_mat_type=0)
    mat_gun         = make_pbr_mat("RocketGunmetal",   "#2d3646", metallic=0.82, roughness=0.28, coat=0.18, mobile_mat_type=1)
    mat_silver      = make_pbr_mat("RocketSilver",     "#cfd8e4", metallic=0.86, roughness=0.24, coat=0.22, mobile_mat_type=1)
    # Deep saturated neon-orange plasma glow calibrated for AgX (stays vivid blazing neon-orange!)
    mat_orange_glow = make_pbr_mat("RocketPlasmaCore", "#ff5200", metallic=0.0,  roughness=0.18, coat=0.0, emission_hex="#ff4400", emission_strength=2.3, mobile_mat_type=3)
    mat_crate       = make_pbr_mat("RocketCrateSteel", "#354154", metallic=0.64, roughness=0.38, coat=0.12, mobile_mat_type=1)
    mat_crate_d     = make_pbr_mat("RocketCrateDark",  "#1e2532", metallic=0.58, roughness=0.46, coat=0.08, mobile_mat_type=1)
    mat_cyan_glow   = make_pbr_mat("RocketConsoleC",   "#18d8f5", metallic=0.0,  roughness=0.18, coat=0.0, emission_hex="#0ea5e9", emission_strength=2.1, mobile_mat_type=3)

    z0 = 0.365
    objs.extend(_build_rocket_ammo_plinth(z0, mat_crate, mat_crate_d, mat_suit_orange, mat_silver, mat_cyan_glow, mat_orange_glow))

    torso_yaw = math.radians(-14.0)
    torso_rot = Matrix.Rotation(torso_yaw, 3, 'Z') @ rot_deg(-8.0, 0.0, 0.0)
    pelvis_c  = Vector((0.0, 0.025, z0 + 0.255))
    waist_c   = pelvis_c + torso_rot @ Vector((0.0, 0.0, 0.085))
    chest_c   = waist_c  + torso_rot @ Vector((0.0, 0.0, 0.145))
    neck_top  = chest_c  + torso_rot @ Vector((0.0, -0.008, 0.072))
    head_c    = neck_top + Vector((0.0, -0.024, 0.088))
    head_rot  = rot_deg(4.0, -3.0, 6.0)

    # Sculpted Guardians Flight Suit Torso w/ integrated bright-orange chest yoke & side stripes!
    bm_t = bmesh.new()
    t_stations = [
        (-0.075, 0.095, 0.078,  0.008),
        (-0.015, 0.108, 0.088,  0.004),
        ( 0.060, 0.092, 0.078, -0.002),
        ( 0.145, 0.122, 0.095, -0.006),
        ( 0.215, 0.132, 0.092, -0.004),
        ( 0.260, 0.078, 0.068, -0.004),
    ]
    t_rings = []
    segs = 22
    for lz, rx, ry, yo in t_stations:
        ring = []
        for k in range(segs):
            a = 2.0 * math.pi * k / segs
            ca, sa = math.cos(a), math.sin(a)
            p_loc = Vector((ca * rx, yo + sa * ry, lz))
            ring.append(bm_t.verts.new(pelvis_c + torso_rot @ p_loc))
        t_rings.append(ring)
    for ri in range(len(t_rings) - 1):
        ra, rb = t_rings[ri], t_rings[ri + 1]
        for k in range(segs):
            nk = (k + 1) % segs
            bm_t.faces.new((ra[k], ra[nk], rb[nk], rb[k]))
    bm_t.faces.new(list(reversed(t_rings[0])))
    bm_t.faces.new(t_rings[-1])
    torso_obj = _make_mesh_obj("RocketTorsoSuit", bm_t, mat_suit_navy, smooth=True)
    _solidify_and_apply(torso_obj, 0.0, subsurf=1, smooth=True)
    objs.append(torso_obj)

    # Contoured Curved Bright-Orange Guardians Chest Armor Yoke (wraps naturally around torso curve!)
    bm_yk = bmesh.new()
    yk_u, yk_v = 14, 6
    yk_grid = []
    for iv in range(yk_v + 1):
        tv = iv / float(yk_v)
        row = []
        lz = 0.125 + tv * 0.108  # upper ribcage to collar
        rx = 0.128 + 0.010 * math.sin(tv * math.pi)
        ry = 0.102 + 0.006 * math.sin(tv * math.pi)
        for iu in range(yk_u + 1):
            tu = (iu / float(yk_u)) * 2.0 - 1.0  # -1..+1 across front chest (-Y)!
            ang = tu * math.radians(66.0)
            p_loc = Vector((math.sin(ang) * rx, -0.005 - math.cos(ang) * ry, lz - 0.018 * (1.0 - tu * tu) * (1.0 - tv)))
            row.append(bm_yk.verts.new(pelvis_c + torso_rot @ p_loc))
        yk_grid.append(row)
    for iv in range(yk_v):
        for iu in range(yk_u):
            bm_yk.faces.new((yk_grid[iv][iu], yk_grid[iv][iu + 1], yk_grid[iv + 1][iu + 1], yk_grid[iv + 1][iu]))
    yoke_obj = _make_mesh_obj("RocketChestYoke", bm_yk, mat_suit_orange, smooth=True)
    _solidify_and_apply(yoke_obj, 0.012, offset=1.0, smooth=True)
    objs.append(yoke_obj)

    objs.append(add_faceted_box(
        "RocketBackOrangePack", chest_c + torso_rot @ Vector((0.0, 0.078, 0.006)),
        (0.140, 0.044, 0.115), torso_rot @ rot_deg(6, 0, 0), mat_suit_orange, bevel=0.010, smooth=True,
    ))
    objs.append(add_faceted_cylinder(
        "RocketCollarOrange", chest_c + torso_rot @ Vector((0.0, -0.002, 0.056)),
        0.092, 0.082, 0.036, torso_rot, mat_suit_orange, segs=18, bevel=0.006,
    ))
    objs.append(add_faceted_cylinder(
        "RocketNeckFur", chest_c + torso_rot @ Vector((0.0, -0.008, 0.088)),
        0.070, 0.062, 0.078, torso_rot, mat_fur_base, segs=16, bevel=0.008,
    ))

    # Sleek Contoured Armored Guardians Shoulder Pads (angled tactical shells, NOT spherical balls!)
    sh_L = chest_c + torso_rot @ Vector(( 0.138, -0.004, 0.014))
    sh_R = chest_c + torso_rot @ Vector((-0.138, -0.004, 0.014))
    for side, sgn, shp in (("L", 1.0, sh_L), ("R", -1.0, sh_R)):
        objs.append(add_faceted_box(
            f"RocketPauldron_{side}", shp + Vector((sgn * 0.010, 0.0, 0.016)),
            (0.082, 0.096, 0.056), torso_rot @ rot_deg(0, -sgn * 26, 0), mat_suit_orange, bevel=0.016, smooth=True,
        ))
        objs.append(add_faceted_box(
            f"RocketPauldronTrim_{side}", shp + Vector((sgn * 0.036, 0.0, 0.006)),
            (0.022, 0.074, 0.024), torso_rot @ rot_deg(0, -sgn * 28, 0), mat_gun, bevel=0.005,
        ))

    # Tactical Leather Belt, Buckles, Hip Pouches & Broad Snug Cross-Bandolier w/ Heavy Canisters!
    objs.append(add_faceted_cylinder(
        "RocketBelt", pelvis_c + torso_rot @ Vector((0.0, 0.002, 0.034)),
        0.114, 0.112, 0.040, torso_rot, mat_leather, segs=18, bevel=0.005,
    ))
    objs.append(add_faceted_box(
        "RocketBeltBuckle", pelvis_c + torso_rot @ Vector((0.0, -0.106, 0.034)),
        (0.050, 0.022, 0.044), torso_rot, mat_silver, bevel=0.005,
    ))
    for sgn in (-1.0, 1.0):
        objs.append(add_faceted_box(
            f"RocketBeltPouch_{sgn:+.0f}", pelvis_c + torso_rot @ Vector((sgn * 0.116, -0.018, 0.030)),
            (0.036, 0.054, 0.052), torso_rot, mat_leather, bevel=0.006,
        ))

    # Broad Flat Tailored Leather Cross-Bandolier hugging snugly over chest yoke & back!
    band_ctrl = [
        chest_c + torso_rot @ Vector(( 0.094, -0.040,  0.054)),
        chest_c + torso_rot @ Vector(( 0.056, -0.108,  0.022)),
        chest_c + torso_rot @ Vector(( 0.002, -0.116, -0.025)),
        chest_c + torso_rot @ Vector((-0.058, -0.104, -0.074)),
        pelvis_c + torso_rot @ Vector((-0.106, -0.058,  0.048)),
        pelvis_c + torso_rot @ Vector((-0.108,  0.055,  0.048)),
        chest_c + torso_rot @ Vector(( 0.008,  0.108,  0.004)),
        chest_c + torso_rot @ Vector(( 0.094,  0.046,  0.054)),
    ]
    b_pts = _catmull_rom(band_ctrl + [band_ctrl[0]], samples_per_seg=3)
    bm_bd = bmesh.new()
    _loft_tube(bm_bd, b_pts, [0.020] * len(b_pts), segs=8, aspect_x=1.65, aspect_y=0.34, up_hint=torso_rot @ Vector((0, -1, 0)))
    objs.append(_make_mesh_obj("RocketBandolier", bm_bd, mat_leather, smooth=True))

    # 3 Chunky Metallic Grenade Canisters seated proudly along upper chest bandolier (100% clear above cannon scope!)
    for gi, gp_loc in enumerate((
        Vector(( 0.072, -0.106,  0.036)),
        Vector(( 0.032, -0.122,  0.008)),
        Vector((-0.010, -0.124, -0.022)),
    )):
        gp = chest_c + torso_rot @ gp_loc
        grot = torso_rot @ rot_deg(0, -40, 0)
        objs.append(add_faceted_cylinder(f"RocketGrenade_{gi}", gp, 0.0155, 0.0155, 0.044, grot, mat_gun, segs=12, bevel=0.0025))
        objs.append(add_faceted_cylinder(f"RocketGrenadeGlow_{gi}", gp, 0.0165, 0.0165, 0.012, grot, mat_orange_glow, segs=12, bevel=0.001))

    # Expressive Sculpted Rocket Raccoon Head!
    objs.extend(_sculpt_rocket_head(
        head_c, head_rot, mat_fur_vc, mat_fur_white, mat_ear_in,
        mat_nose, mat_eye_glow, mat_pupil, mat_brow, mat_teeth,
    ))

    # Wide-Braced Athletic Raccoon Legs & Armored Boots Planted Solidly Atop Crate
    leg_specs = [
        ("L",  1.0, Vector(( 0.072, 0.004, -0.055)), Vector(( 0.118, -0.062, z0 + 0.145)), Vector(( 0.126, -0.036, z0 + 0.052)), Vector(( 0.24, -0.97, 0.0))),
        ("R", -1.0, Vector((-0.072, 0.004, -0.055)), Vector((-0.116,  0.005, z0 + 0.148)), Vector((-0.118,  0.058, z0 + 0.052)), Vector((-0.26, -0.96, 0.0))),
    ]
    for side, sgn, h_loc, kn_w, ank_w, f_dir in leg_specs:
        hip_w = pelvis_c + torso_rot @ h_loc
        bm_lg = bmesh.new()
        l_pts = _catmull_rom([hip_w, hip_w.lerp(kn_w, 0.55), kn_w, kn_w.lerp(ank_w, 0.55), ank_w], samples_per_seg=3)
        l_rads = _interp_list([0.058, 0.052, 0.044, 0.042, 0.036], len(l_pts))
        _loft_tube(bm_lg, l_pts, l_rads, segs=14, aspect_x=0.95, aspect_y=1.08)
        objs.append(_make_mesh_obj(f"RocketLeg_{side}", bm_lg, mat_suit_navy, smooth=True))

        objs.append(add_sphere_part(
            f"RocketKneePad_{side}", kn_w + Vector((sgn * 0.006, -0.036, 0.0)),
            0.032, mat_suit_orange, segs=12, rings=8, scale_vec=(0.92, 0.65, 1.05),
        ))

        fwd = f_dir.normalized()
        rt = Vector((fwd.y, -fwd.x, 0.0)).normalized()
        rot_ft = Matrix((rt, -fwd, Vector((0, 0, 1)))).transposed()
        objs.append(add_faceted_cylinder(
            f"RocketBootCuff_{side}", ank_w + Vector((0, 0, 0.036)),
            0.044, 0.049, 0.088, None, mat_boot, segs=14, bevel=0.005,
        ))
        objs.append(add_faceted_cylinder(
            f"RocketBootStrap_{side}", ank_w + Vector((0, 0, 0.058)),
            0.050, 0.050, 0.016, None, mat_suit_orange, segs=14, bevel=0.002,
        ))
        foot_c = Vector((ank_w.x, ank_w.y, z0 + 0.034)) + fwd * 0.034
        objs.append(add_sphere_part(
            f"RocketBootUpper_{side}", foot_c, 0.048, mat_boot, segs=14, rings=10,
            scale_vec=(0.94, 1.48, 0.72), rot_mat=rot_ft,
        ))
        objs.append(add_faceted_box(
            f"RocketBootSole_{side}", Vector((foot_c.x, foot_c.y, z0 + 0.012)),
            (0.086, 0.142, 0.024), rot_ft, mat_crate_d, bevel=0.005,
        ))
        objs.append(add_sphere_part(
            f"RocketBootToeCap_{side}", foot_c + fwd * 0.048 + Vector((0, 0, -0.006)),
            0.032, mat_gun, segs=12, rings=8, scale_vec=(0.95, 0.90, 0.65), rot_mat=rot_ft,
        ))

    # Flexed Arms + 5-Fingered Gloved Paws Tightly Locked Onto Both Cannon Grips!
    grip_r = Vector((-0.112, -0.118, z0 + 0.285))
    grip_l = Vector(( 0.092, -0.228, z0 + 0.300))

    elbow_r = Vector((-0.205, -0.012, z0 + 0.302))
    elbow_l = Vector(( 0.194, -0.092, z0 + 0.312))

    # Wrist ends seat directly into the dorsal side of each gripping paw!
    aim_dir = (grip_l - grip_r).normalized()
    wrist_r = grip_r + Vector((-0.022,  0.016, 0.0))
    wrist_l = grip_l + Vector(( 0.022,  0.014, 0.0))

    for side, sgn, sh_p, el_p, wr_p in (("R", -1.0, sh_R, elbow_r, wrist_r), ("L", 1.0, sh_L, elbow_l, wrist_l)):
        bm_ar = bmesh.new()
        a_pts = _catmull_rom([sh_p, sh_p.lerp(el_p, 0.55), el_p, el_p.lerp(wr_p, 0.55), wr_p], samples_per_seg=3)
        a_rads = _interp_list([0.046, 0.040, 0.037, 0.034, 0.028], len(a_pts))
        _loft_tube(bm_ar, a_pts, a_rads, segs=14)
        objs.append(_make_mesh_obj(f"RocketArm_{side}", bm_ar, mat_suit_navy, smooth=True))
        fc = el_p.lerp(wr_p, 0.72)
        fdir = (wr_p - el_p).normalized()
        frot = fdir.to_track_quat('Z', 'Y').to_matrix()
        objs.append(add_faceted_cylinder(
            f"RocketForearmGuard_{side}", fc, 0.034, 0.032, 0.056, frot, mat_suit_orange, segs=12, bevel=0.004,
        ))

    # 5-fingered gloved raccoon paws wrapped TIGHTLY around rear pistol grip & vertical fore-grip!
    objs.extend(_sculpt_rocket_paw_gripping("RocketPawR", grip_r, Vector((0, 0, 1)), Vector((-0.85, 0.52, 0.0)), -1.0, mat_boot, mat_fur_base))
    objs.extend(_sculpt_rocket_paw_gripping("RocketPawL", grip_l, Vector((0, 0, 1)), Vector(( 0.78, 0.62, 0.0)),  1.0, mat_boot, mat_fur_base))

    # Oversized Heavy Twin-Barrel Guardians Plasma Cannon!
    objs.extend(_build_rocket_heavy_cannon(grip_r, grip_l, mat_gun, mat_silver, mat_orange_glow, mat_suit_orange, mat_boot))

    # Lush Curved Fluffy Striped Ringed Raccoon Tail
    tail_ctrl = [
        pelvis_c + torso_rot @ Vector((0.0,  0.072, -0.035)),
        pelvis_c + torso_rot @ Vector((-0.035, 0.185, -0.045)),
        pelvis_c + torso_rot @ Vector((-0.110, 0.295,  0.010)),
        pelvis_c + torso_rot @ Vector((-0.155, 0.345,  0.115)),
        pelvis_c + torso_rot @ Vector((-0.130, 0.320,  0.225)),
        pelvis_c + torso_rot @ Vector((-0.080, 0.285,  0.295)),
    ]
    t_pts = _catmull_rom(tail_ctrl, samples_per_seg=4)
    n_tp = len(t_pts)
    t_rads = [max(0.020, 0.044 + 0.036 * math.sin((i / float(n_tp - 1)) * math.pi * 0.85) - 0.014 * ((i / float(n_tp - 1)) ** 3)) for i in range(n_tp)]

    bm_tl = bmesh.new()
    _loft_tube(bm_tl, t_pts, t_rads, segs=16, aspect_x=1.05, aspect_y=1.02, taper_tip=True, flute_amp=0.06, flute_freq=6)
    tail_obj = _make_mesh_obj("RocketRingedTail", bm_tl, mat_fur_vc, smooth=True)
    _solidify_and_apply(tail_obj, 0.0, subsurf=1, smooth=True)

    c_t_brown = hex_to_srgb("#8c7662")
    c_t_dark  = hex_to_srgb("#181412")
    arc_len = [0.0]
    for i in range(1, n_tp):
        arc_len.append(arc_len[-1] + (t_pts[i] - t_pts[i - 1]).length)
    tot_len = max(1e-4, arc_len[-1])

    def _paint_tail(co, norm):
        best_i = 0
        best_d = 1e9
        for idx, tp in enumerate(t_pts):
            d = (co - tp).length_squared
            if d < best_d:
                best_d = d
                best_i = idx
        u = arc_len[best_i] / tot_len
        stripe = math.sin(u * math.pi * 11.5 - 0.4)
        w_dark = max(0.0, min(1.0, (0.15 - stripe) / 0.35))
        if u > 0.88:
            w_dark = 1.0
        return (
            c_t_brown[0] * (1.0 - w_dark) + c_t_dark[0] * w_dark,
            c_t_brown[1] * (1.0 - w_dark) + c_t_dark[1] * w_dark,
            c_t_brown[2] * (1.0 - w_dark) + c_t_dark[2] * w_dark,
        )

    _paint_mesh_vcol(tail_obj, _paint_tail)
    objs.append(tail_obj)

    ground_scene_objects(objs, 0.0)
    _log_export_stats("hero_rocket", objs)
    export_hero_dual("hero_rocket", objs, models_dir, mobile_dir, mobile_target_tris=1850)
    if audit_dir:
        render_hero_verification_sheet(
            "hero_rocket",
            os.path.join(models_dir, "hero_rocket.glb"),
            os.path.join(audit_dir, "hero_rocket_sheet.png"),
            os.path.join(models_dir, "clix_base.glb"),
        )


# ===========================================================================
# 3. HERO GROOT — Towering Sculpted Flora Colossus, Bark Armor, Moss & Vine Whip
# ===========================================================================

def _paint_bark_vcol(obj, dark_bias=0.0):
    """Paint rich procedural vertical woodgrain bark ridges & deep dark fissures into 'Col' vertex colors
    so EVERY 3D bark plate, crown, pauldron & root blends seamlessly with Groot's UV bark body!"""
    c_mid  = hex_to_srgb("#75563d")
    c_dark = hex_to_srgb("#22160c")
    c_hi   = hex_to_srgb("#9e7c58")

    def _fn(co, norm):
        ang = math.atan2(co.y, co.x)
        w = 0.25 * math.sin(co.z * 18.0 + ang * 2.0) + 0.12 * math.cos(co.z * 38.0 - ang * 3.0)
        g = math.sin(ang * 30.0 + co.x * 46.0 + w * 5.0) * 0.62 + math.cos(co.y * 58.0 + co.z * 14.0) * 0.38
        fiss = max(0.0, min(1.0, (-g - 0.06 + dark_bias) / 0.65))
        ridge = max(0.0, min(1.0, (g - 0.18 - dark_bias * 0.4) / 0.62))
        r = c_mid[0] * (1.0 - fiss) + c_dark[0] * fiss
        gr = c_mid[1] * (1.0 - fiss) + c_dark[1] * fiss
        b = c_mid[2] * (1.0 - fiss) + c_dark[2] * fiss
        r = r * (1.0 - ridge * 0.50) + c_hi[0] * (ridge * 0.50)
        gr = gr * (1.0 - ridge * 0.50) + c_hi[1] * (ridge * 0.50)
        b = b * (1.0 - ridge * 0.50) + c_hi[2] * (ridge * 0.50)
        return (r, gr, b)

    _paint_mesh_vcol(obj, _fn)


def _sculpt_bark_ridge_displacement(obj, amp=0.0045):
    """Add subtle organic vertical wood-bark ridge displacement onto an extracted bark shell."""
    for v in obj.data.vertices:
        p = v.co
        ang = math.atan2(p.y, p.x)
        g = math.sin(ang * 24.0 + p.z * 12.0) * 0.6 + math.cos(p.x * 65.0 + p.y * 65.0) * 0.4
        v.co += v.normal * (g * amp)
    obj.data.update()


def _build_groot_crown(hero, hb, mat_bark_vc):
    """Build Groot's unmistakable chunky asymmetric wooden bark crest/crown rising organically
    out of his forehead & skull (textured with vertical woodgrain bark, ZERO floating bits!)."""
    sc = hero.total_scale
    hc = hb["center"]
    hw = hb["width"] * 0.5
    hd = hb["depth"] * 0.5
    eye_z = hb["eye_z"]
    front_y = hb["min_y"]

    # Organic bark cap seamlessly encasing upper skull
    cap = hero.extract_shell(
        "GrootBarkCap",
        lambda rx, ry, rz, fs: (fs in FS_HEAD_ALL) and (
            (rz > 1.592 and ry > -0.145)
            or (rz > 1.522 and ry > -0.038)
            or (rz > 1.472 and ry > 0.015)
        ),
        mat_bark_vc,
        offset=0.0055,
        thickness=0.015,
        smooth_iters=2,
    )
    if cap:
        _paint_bark_vcol(cap, dark_bias=0.04)

    # Chunky interlocking organic wooden crown slabs sweeping up asymmetrically from his brow & crown!
    bm_cr = bmesh.new()
    prong_specs = [
        # (ang_deg, y_bias, h_len, base_rad, lean_x, lean_y)
        (-74, -0.12, 0.098, 0.025, -0.014,  0.015),
        (-52, -0.54, 0.138, 0.030, -0.012,  0.010),
        (-28, -0.78, 0.175, 0.034, -0.006,  0.008),
        ( -4, -0.84, 0.158, 0.033,  0.004,  0.010),
        ( 22, -0.76, 0.198, 0.036,  0.010,  0.008),  # iconic taller right-brow wooden crest!
        ( 46, -0.52, 0.152, 0.031,  0.016,  0.012),
        ( 70, -0.14, 0.108, 0.026,  0.018,  0.018),
        # Cohesive inner & rear crown bark ribs creating a solid thick tree-trunk crown!
        (-52,  0.40, 0.125, 0.030, -0.012,  0.022),
        (-18,  0.64, 0.152, 0.033, -0.005,  0.026),
        ( 18,  0.66, 0.162, 0.034,  0.006,  0.024),
        ( 52,  0.42, 0.122, 0.029,  0.014,  0.020),
        (-10,  0.06, 0.148, 0.032, -0.004,  0.012),
        ( 20,  0.10, 0.172, 0.033,  0.008,  0.014),
    ]
    for idx, (ang_d, yb, hl, brad, lx, ly) in enumerate(prong_specs):
        ang = math.radians(ang_d)
        sx = math.sin(ang) * hw * (0.86 if yb < 0 else 0.78)
        sy = hc.y + yb * hd * 0.88
        sz = eye_z + (0.022 if yb < 0 else 0.018) * sc
        p0 = Vector((sx, sy, sz))
        p1 = p0 + Vector((lx * 0.45 * sc, ly * 0.40 * sc, hl * 0.48 * sc))
        p2 = p0 + Vector((lx * 0.85 * sc, ly * 0.82 * sc, hl * 0.82 * sc))
        p3 = p0 + Vector((lx * 1.05 * sc, ly * 1.05 * sc, hl * sc))
        pts = [_bezier3(p0, p1, p2, p3, k / 5.0) for k in range(6)]
        rads = [brad * sc * (1.0 - 0.65 * ((k / 5.0) ** 1.3)) for k in range(6)]
        _loft_tube(bm_cr, pts, rads, segs=8, aspect_x=0.80, aspect_y=1.28, taper_tip=True, flute_amp=0.16, flute_freq=3)

        if idx in (2, 4):
            tp0 = pts[3]
            tp1 = tp0 + Vector(((0.022 if idx == 4 else -0.020) * sc, 0.008 * sc, 0.038 * sc))
            tp2 = tp1 + Vector(((0.010 if idx == 4 else -0.008) * sc, 0.010 * sc, 0.026 * sc))
            _loft_tube(bm_cr, [tp0, tp1, tp2], [0.013 * sc, 0.009 * sc, 0.003 * sc], segs=6, taper_tip=True)

    crown_obj = _make_mesh_obj("GrootWoodenCrown", bm_cr, mat_bark_vc, smooth=True)
    _paint_bark_vcol(crown_obj, dark_bias=0.06)
    hero.attach_rigid_to_bone(crown_obj, "head")

    # Rugged sculpted brow-bark ridge overhanging Groot's glowing amber eyes
    bm_br = bmesh.new()
    for sgn in (-1.0, 1.0):
        b_pts = [
            Vector((sgn * 0.008 * sc, front_y - 0.003 * sc, eye_z + 0.016 * sc)),
            Vector((sgn * 0.044 * sc, front_y + 0.007 * sc, eye_z + 0.024 * sc)),
            Vector((sgn * 0.072 * sc, hc.y - 0.016 * sc,    eye_z + 0.018 * sc)),
        ]
        _loft_tube(bm_br, b_pts, [0.011 * sc, 0.015 * sc, 0.009 * sc], segs=7, aspect_x=1.2, aspect_y=0.72, taper_tip=True)
    brow_obj = _make_mesh_obj("GrootBrowBark", bm_br, mat_bark_vc, smooth=True)
    _paint_bark_vcol(brow_obj, dark_bias=0.16)
    hero.attach_rigid_to_bone(brow_obj, "head")


def _build_groot_bark_armor_and_roots(hero, mat_bark_vc):
    """Build organic woodgrain-textured bark shoulder pauldrons, forearm bark bracers,
    bark shin guards, and gnarled spreading root-toes (ZERO smooth brown diaper/shorts,
    ZERO floating off-limb ribs!)."""
    sc = hero.total_scale

    # 1. Organic Rugged Bark Shoulder Pauldrons (extracted directly from shoulders -> 100% Bone-Heat fitted!)
    sh_shell = hero.extract_shell(
        "GrootBarkShoulders",
        lambda rx, ry, rz, fs: (fs in (1, 20, 21)) and (1.235 <= rz <= 1.430) and (abs(rx) >= 0.118) and (abs(rx) <= 0.285),
        mat_bark_vc,
        offset=0.008,
        thickness=0.016,
        hem_jag_z=1.245,
        hem_jag_amp=0.036,
        smooth_iters=2,
    )
    if sh_shell:
        _sculpt_bark_ridge_displacement(sh_shell, 0.005 * sc)
        _paint_bark_vcol(sh_shell, dark_bias=0.05)

    # 2. Rugged Forearm Bark Gauntlets (jagged organic bark strips clinging tightly to forearms!)
    fa_shell = hero.extract_shell(
        "GrootBarkForearms",
        lambda rx, ry, rz, fs: (fs in (11, 12)) and (0.890 <= rz <= 1.095),
        mat_bark_vc,
        offset=0.007,
        thickness=0.014,
        hem_jag_z=1.085,
        hem_jag_amp=0.034,
        smooth_iters=2,
    )
    if fa_shell:
        _sculpt_bark_ridge_displacement(fa_shell, 0.0045 * sc)
        _paint_bark_vcol(fa_shell, dark_bias=0.12)

    # 3. Layered Interwoven Bark Shin/Root Greaves flowing seamlessly into gnarled root-toes!
    gr_shell = hero.extract_shell(
        "GrootBarkGreaves",
        lambda rx, ry, rz, fs: (fs in (15, 16)) and (0.085 <= rz <= 0.445),
        mat_bark_vc,
        offset=0.007,
        thickness=0.013,
        hem_jag_z=0.435,
        hem_jag_amp=0.040,
        smooth_iters=2,
    )
    if gr_shell:
        _sculpt_bark_ridge_displacement(gr_shell, 0.0045 * sc)
        _paint_bark_vcol(gr_shell, dark_bias=0.08)

    # 4. Sculpted Organic Interwoven Bark-Hip Rib Straps (sampled STRICTLY from pelvis/thigh face sets -> ZERO floating strips!)
    hip_vs = [
        v.co for vi, v in enumerate(hero.body.data.vertices)
        if (hero.vert_fs[vi] & {18, 19, 23, 24}) and (abs(v.co.x) < 0.245 * sc)
    ]
    bm_hip = bmesh.new()
    for si in range(12):
        ang = (si / 12.0) * 2.0 * math.pi + 0.12
        strip_pts = []
        for kz in range(6):
            tz = kz / 5.0
            zz = (1.015 - tz * 0.260) * sc
            best_r = 0.0
            for p in hip_vs:
                if abs(p.z - zz) < 0.036 * sc:
                    pa = math.atan2(p.y, p.x)
                    da = abs(((pa - ang + math.pi) % (2.0 * math.pi)) - math.pi)
                    if da < 0.26:
                        best_r = max(best_r, math.hypot(p.x, p.y))
            if best_r < 0.06 * sc:
                best_r = 0.145 * sc
            best_r = min(best_r, 0.235 * sc)
            twist_a = ang + 0.10 * math.sin(tz * math.pi * 1.5 + si)
            rad_pt = best_r + 0.002 * sc
            strip_pts.append(Vector((math.cos(twist_a) * rad_pt, math.sin(twist_a) * rad_pt, zz)))
        rads = [0.017 * sc, 0.021 * sc, 0.020 * sc, 0.016 * sc, 0.010 * sc, 0.004 * sc]
        _loft_tube(bm_hip, strip_pts, rads, segs=6, aspect_x=1.45, aspect_y=0.58, taper_tip=True)
    hip_obj = _make_mesh_obj("GrootBarkHipWeave", bm_hip, mat_bark_vc, smooth=True)
    _paint_bark_vcol(hip_obj, dark_bias=0.12)
    hero.attach_rigid_to_bone(hip_obj, "pelvis")

    # 5. Smooth Sock Feet + Sculpted Woodgrain Gnarled Spreading Root-Toes!
    hero.smooth_sock_feet()
    for side, sgn in (("L", 1.0), ("R", -1.0)):
        ank_h, foot_t, _ = hero.get_bone_rest_info(f"foot.{side}")
        fwd = Vector((foot_t.x - ank_h.x, foot_t.y - ank_h.y, 0.0)).normalized()
        rt = Vector((fwd.y, -fwd.x, 0.0)).normalized()
        bm_rt = bmesh.new()
        for r_ang, r_len, r_rad in ((-34, 0.165, 0.024), (-10, 0.195, 0.027), (14, 0.188, 0.026), (38, 0.155, 0.022)):
            ra = math.radians(r_ang)
            rdir = (fwd * math.cos(ra) + rt * (sgn * math.sin(ra))).normalized()
            p0 = Vector((ank_h.x, ank_h.y, ank_h.z + 0.032 * sc))
            p1 = p0 + rdir * (r_len * 0.45 * sc) + Vector((0, 0, -0.022 * sc))
            p2 = p0 + rdir * (r_len * 0.85 * sc) + Vector((0, 0, -ank_h.z - 0.018 * sc))
            p3 = p0 + rdir * (r_len * 1.12 * sc) + Vector((0, 0, -ank_h.z - 0.024 * sc))
            pts = [_bezier3(p0, p1, p2, p3, k / 5.0) for k in range(6)]
            for p in pts:
                p.z = max(0.002 * sc, p.z)
            rads = [r_rad * sc * (1.0 - 0.76 * ((k / 5.0) ** 1.1)) for k in range(6)]
            _loft_tube(bm_rt, pts, rads, segs=7, aspect_x=1.18, aspect_y=0.78, taper_tip=True)
        rt_obj = _make_mesh_obj(f"GrootRootToes_{side}", bm_rt, mat_bark_vc, smooth=True)
        _paint_bark_vcol(rt_obj, dark_bias=0.14)
        hero.attach_rigid_to_bone(rt_obj, f"foot.{side}")


def hs_safe(v):
    return v


def _build_groot_post_pose_moss_and_leaves(hero, bones, mat_moss, mat_leaf, mat_leaf_hi):
    """Anchor lush sculpted emerald-green moss tufts & crisp leaf sprigs DIRECTLY onto actual
    POSED surface vertices of Groot's shoulders, collar & crown — GUARANTEED ZERO FLOATING!"""
    sh_obj = bpy.data.objects.get("GrootBarkShoulders")
    cr_obj = bpy.data.objects.get("GrootWoodenCrown")
    sh_pts = [v.co.copy() for v in sh_obj.data.vertices] if sh_obj else []
    cr_pts = [v.co.copy() for v in cr_obj.data.vertices] if cr_obj else []

    bm_ms = bmesh.new()
    bm_lf1 = bmesh.new()
    bm_lf2 = bmesh.new()

    def _add_moss_cluster(anchor, rad, n_leaves=4, seed=0):
        # Embed cushion core slightly down (-Z * 0.35*rad) so it hugs wood 100% seamlessly!
        base = anchor + Vector((0.0, 0.0, -rad * 0.25))
        for k in range(5):
            ang = k * 1.28 + seed * 0.7
            off = Vector((math.cos(ang) * rad * 0.65, math.sin(ang) * rad * 0.58, (k % 2) * rad * 0.22))
            ret = bmesh.ops.create_icosphere(bm_ms, subdivisions=1, radius=rad * (0.62 + 0.24 * (k % 2)))
            bmesh.ops.transform(
                bm_ms,
                matrix=Matrix.Translation(base + off) @ Matrix.Diagonal((1.22, 1.05, 0.62, 1.0)),
                verts=ret["verts"],
            )
        for li in range(n_leaves):
            la = li * (2.0 * math.pi / max(1, n_leaves)) + seed * 0.9
            ldir = Vector((math.cos(la) * 0.72, math.sin(la) * 0.72 - 0.15, 0.68)).normalized()
            tbm = bm_lf1 if ((li + seed) % 2 == 0) else bm_lf2
            _add_leaf_blade(tbm, base + Vector((0.0, 0.0, rad * 0.42)), ldir, Vector((0, 0, 1)), rad * 2.1, rad * 0.96)

    # 1. Shoulder & collar moss clusters sampled straight from top vertices of posed GrootBarkShoulders!
    for sgn, seed in ((1.0, 1), (-1.0, 4)):
        side_pts = [p for p in sh_pts if p.x * sgn > 0.08]
        if side_pts:
            # Highest crest on inner shoulder/collar + mid-top deltoid crest + rear shoulder ridge!
            inner_pts = [p for p in side_pts if abs(p.x) < 0.21]
            outer_pts = [p for p in side_pts if abs(p.x) >= 0.21]
            if inner_pts:
                p_in = max(inner_pts, key=lambda p: p.z)
                _add_moss_cluster(p_in, 0.032, n_leaves=5, seed=seed)
            if outer_pts:
                p_out = max(outer_pts, key=lambda p: p.z)
                _add_moss_cluster(p_out, 0.028, n_leaves=4, seed=seed + 1)
            back_pts = [p for p in side_pts if p.y > 0.03]
            if back_pts:
                p_bk = max(back_pts, key=lambda p: p.z)
                _add_moss_cluster(p_bk, 0.026, n_leaves=4, seed=seed + 2)

    # 2. Forearm moss & leaf cluster on outstretched left forearm!
    fa_obj = bpy.data.objects.get("GrootBarkForearms")
    if fa_obj:
        fa_l_pts = [v.co.copy() for v in fa_obj.data.vertices if v.co.x > 0.18]
        if fa_l_pts:
            p_fa = max(fa_l_pts, key=lambda p: p.z)
            _add_moss_cluster(p_fa, 0.024, n_leaves=4, seed=11)

    # 3. Crown crevice moss & crisp leaves anchored strictly onto actual posed GrootWoodenCrown vertices!
    if cr_pts:
        z_min_c = min(p.z for p in cr_pts)
        z_max_c = max(p.z for p in cr_pts)
        z_band = z_min_c + (z_max_c - z_min_c) * 0.58
        band_pts = [p for p in cr_pts if abs(p.z - z_band) < 0.035]
        if band_pts:
            p_cr_l = max(band_pts, key=lambda p: p.x - p.y * 0.4)
            p_cr_r = max(band_pts, key=lambda p: -p.x - p.y * 0.4)
            _add_moss_cluster(p_cr_l, 0.019, n_leaves=4, seed=7)
            _add_moss_cluster(p_cr_r, 0.017, n_leaves=3, seed=9)

    return [
        _make_mesh_obj("GrootBodyMoss", bm_ms, mat_moss, smooth=True),
        _make_mesh_obj("GrootBodyLeavesA", bm_lf1, mat_leaf, smooth=True),
        _make_mesh_obj("GrootBodyLeavesB", bm_lf2, mat_leaf_hi, smooth=True),
    ]


def _build_groot_vine_whip(bones, mat_bark_vc, mat_vine_l, mat_leaf, mat_leaf_hi):
    """Build twisting organic wood vine-tendrils & leafy shoots erupting dynamically FORWARD-OUTWARD
    from Groot's outstretched left forearm & hand (100% CLEAR of his face in ALL 5 panels!)."""
    objs = []
    fh = bones["farm.L"]["head"]
    ft = bones["farm.L"]["tail"]
    ht = bones["hand.L"]["tail"]
    # Aim outward (+X) & forward (-Y) strictly away from Groot's head/face!
    fdir = (ht - fh).normalized()
    out_x = Vector((1.0, 0.0, 0.0))
    fwd_y = Vector((0.0, -1.0, 0.0))
    up_v  = Vector((0.0, 0.0, 1.0))

    # Braided primary wooden vine-whip erupting smoothly from wrist & fingers outward-forward-upward!
    p0 = fh.lerp(ft, 0.55)
    p1 = ft + out_x * 0.018
    p2 = ht + fdir * 0.045 + out_x * 0.035
    p3 = ht + fwd_y * 0.175 + out_x * 0.165 + up_v * 0.065
    p4 = ht + fwd_y * 0.295 + out_x * 0.255 + up_v * 0.155
    p5 = ht + fwd_y * 0.345 + out_x * 0.215 + up_v * 0.255
    main_pts = _catmull_rom([p0, p1, p2, p3, p4, p5], samples_per_seg=4)
    n_m = len(main_pts)
    main_rads = [0.025 * (1.0 - 0.84 * ((i / float(n_m - 1)) ** 1.15)) + 0.004 for i in range(n_m)]

    bm_v = bmesh.new()
    _loft_tube(bm_v, main_pts, main_rads, segs=9, twist_turns=1.4, flute_amp=0.14, flute_freq=4, taper_tip=True)
    v_main = _make_mesh_obj("GrootVinePrimary", bm_v, mat_bark_vc, smooth=True)
    _paint_bark_vcol(v_main, dark_bias=0.04)
    objs.append(v_main)

    bm_v2 = bmesh.new()
    bm_lf1 = bmesh.new()
    bm_lf2 = bmesh.new()

    # Twining secondary helix wrapping tightly around main vine + sprouting emerald leaf blades!
    twine_pts = []
    twine_rads = []
    for i, mp in enumerate(main_pts):
        u = i / float(n_m - 1)
        ang = u * math.pi * 5.2
        orbit = 0.026 * (1.0 - 0.62 * u) + 0.007
        t_dir = (main_pts[min(n_m - 1, i + 1)] - main_pts[max(0, i - 1)]).normalized()
        ax = t_dir.cross(up_v)
        if ax.length < 1e-4:
            ax = Vector((1, 0, 0))
        ax.normalize()
        ay = t_dir.cross(ax).normalized()
        tp = mp + (ax * math.cos(ang) + ay * math.sin(ang)) * orbit
        twine_pts.append(tp)
        twine_rads.append(0.013 * (1.0 - 0.80 * u) + 0.0025)
        if i >= 6 and (i % 2 == 0):
            ldir = (ax * math.cos(ang + 0.5) + ay * math.sin(ang + 0.5) + t_dir * 0.55).normalized()
            target_bm = bm_lf1 if (i % 4 == 0) else bm_lf2
            _add_leaf_blade(target_bm, tp, ldir, up_v, 0.082 * (1.0 - 0.30 * u), 0.038 * (1.0 - 0.25 * u))
            # Opposite budding twin leaf for lush foliage silhouette!
            ldir2 = (-ax * math.cos(ang + 0.3) - ay * math.sin(ang + 0.3) + t_dir * 0.45 + up_v * 0.3).normalized()
            _add_leaf_blade(bm_lf2 if (i % 4 == 0) else bm_lf1, tp, ldir2, up_v, 0.064 * (1.0 - 0.30 * u), 0.030 * (1.0 - 0.25 * u))
    _loft_tube(bm_v2, twine_pts, twine_rads, segs=7, taper_tip=True)

    # Two additional lashing branch tendrils fanning outward-forward from the outstretched hand (strictly +X away from face!)
    for bi, (ox_m, fy_m, uz_m) in enumerate(((0.28, 0.20, -0.05), (0.18, 0.30, 0.14))):
        b_ctrl = [
            ft.lerp(ht, 0.72),
            ht + out_x * (ox_m * 0.35) + fwd_y * (fy_m * 0.35) + up_v * (uz_m * 0.30),
            ht + out_x * (ox_m * 0.78) + fwd_y * (fy_m * 0.72) + up_v * (uz_m * 0.65),
            ht + out_x * ox_m + fwd_y * fy_m + up_v * uz_m,
        ]
        b_pts = _catmull_rom(b_ctrl, samples_per_seg=4)
        b_rads = [0.015 * (1.0 - 0.84 * (k / float(len(b_pts) - 1))) + 0.002 for k in range(len(b_pts))]
        _loft_tube(bm_v2, b_pts, b_rads, segs=7, taper_tip=True)
        for li in (5, 8, 10):
            if li < len(b_pts) - 1:
                ldir = (b_pts[li + 1] - b_pts[li - 1] + Vector((0.35, -0.20, 0.45))).normalized()
                _add_leaf_blade(bm_lf2 if bi == 0 else bm_lf1, b_pts[li], ldir, up_v, 0.056, 0.027)

    objs.append(_make_mesh_obj("GrootVineTendrils", bm_v2, mat_vine_l, smooth=True))
    objs.append(_make_mesh_obj("GrootVineLeavesA", bm_lf1, mat_leaf, smooth=True))
    objs.append(_make_mesh_obj("GrootVineLeavesB", bm_lf2, mat_leaf_hi, smooth=True))
    return objs


def build_hero_groot(models_dir, mobile_dir, audit_dir=None):
    hero = StudioHero(
        archetype="brute",
        height_mult=1.12,
        hand_styles={"L": "open", "R": "claw"},
        expression={"brow": 0.45},
    )
    hs = hero.total_scale
    hero.smooth_mask_face(smooth_mouth=False, smooth_nose=0.45, smooth_ears=True)
    hb = hero.get_head_bounds()

    # 1. Rich 1024x1024 Layered Dark-Oak, Warm-Cedar & Organic Crevice Lichen Bark UV (ZERO polka dots!)
    c_cedar   = hex_rgb01("#75563d")
    c_oak_dk  = hex_rgb01("#2b1d12")
    c_tan_hi  = hex_rgb01("#9c7b58")
    c_lichen  = hex_rgb01("#426930")
    c_eye_soc = hex_rgb01("#19100a")
    c_mouth   = hex_rgb01("#21140b")

    def paint_groot(X, Y, Z, NY, FS):
        rgb = np.empty(X.shape + (3,), dtype=np.float32)
        ax = np.abs(X)

        is_arm = np.isin(FS, [20, 21, 11, 12]) | np.isin(FS, list(FS_HAND_L_ALL | FS_HAND_R_ALL))
        ang = np.arctan2(Y, X)
        warp_t = 0.28 * np.sin(Z * 14.0 + ang * 2.0) + 0.14 * np.cos(Z * 29.0 - ang * 3.0)
        grain_trunk = np.sin(ang * 26.0 + warp_t * 6.5) * 0.55 + np.sin(ang * 54.0 - Z * 18.0 + warp_t * 8.0) * 0.45
        grain_arm = np.sin((Z * 0.72 + ax * 0.68) * 16.0 + Y * 110.0) * 0.55 + np.cos(Y * 185.0 + Z * 24.0) * 0.45
        grain = np.where(is_arm, grain_arm, grain_trunk)

        fissure = np.clip((-grain - 0.16) / 0.66, 0.0, 1.0)[..., None]
        ridge   = np.clip(( grain - 0.24) / 0.64, 0.0, 1.0)[..., None]
        rgb[:] = c_cedar * (1.0 - fissure) + c_oak_dk * fissure
        rgb[:] = rgb * (1.0 - ridge * 0.55) + c_tan_hi * (ridge * 0.55)

        knot = np.clip(np.sin(Z * 42.0 + ang * 5.0) * np.cos(ang * 13.0) - 0.55, 0.0, 1.0)[..., None]
        rgb[:] = rgb * (1.0 - knot * 0.45) + c_oak_dk * (knot * 0.45)

        # Subtle organic domain-warped lichen streaks ONLY inside upper-shoulder/collar bark crevices (ZERO polka dots!)
        fiss_scalar = np.clip((-grain - 0.10) / 0.65, 0.0, 1.0)
        w1 = np.sin(X * 19.0 + Z * 11.0 + Y * 15.0)
        w2 = np.cos(X * 37.0 - Z * 27.0 + w1 * 2.4)
        w3 = np.sin(Y * 43.0 + Z * 33.0 + w2 * 1.9)
        fbm = 0.45 * w1 + 0.35 * w2 + 0.20 * w3
        lichen_zone = (
            ((Z > 1.24) & (Z < 1.44) & (~np.isin(FS, list(FS_HEAD_ALL))))
            | ((Y > 0.04) & (Z > 1.12) & (Z < 1.38))
        )
        lichen_w = np.where(lichen_zone, np.clip((fbm - 0.05) * 1.35, 0.0, 1.0) * (0.35 + 0.65 * fiss_scalar), 0.0)[..., None]
        rgb[:] = rgb * (1.0 - lichen_w * 0.58) + c_lichen * (lichen_w * 0.58)

        # Noble Groot Bark Face: deep dark-oak eye sockets + subtle vertical bark lines + gentle carved mouth
        is_head = np.isin(FS, list(FS_HEAD_ALL))
        front_h = is_head & (Y < -0.075)
        eye_l_soc = front_h & ((((X - 0.032) / 0.025) ** 2 + ((Z - 1.576) / 0.018) ** 2) < 1.0)
        eye_r_soc = front_h & ((((X + 0.032) / 0.025) ** 2 + ((Z - 1.576) / 0.018) ** 2) < 1.0)
        rgb[eye_l_soc | eye_r_soc] = c_eye_soc

        face_grain = front_h & (np.sin(X * 290.0 + np.sin(Z * 45.0) * 1.4) < -0.52)
        rgb[face_grain] = rgb[face_grain] * 0.52 + c_oak_dk * 0.48

        lips = (FS == 8) & (Y < -0.102)
        rgb[lips] = c_cedar * 0.38 + c_mouth * 0.62
        mouth_crease = front_h & (ax < 0.034) & (np.abs(Z - (1.504 + 0.14 * ax * ax * 18.0)) < 0.0038)
        rgb[mouth_crease] = c_mouth

        return rgb

    hero.paint_body_uv_texture("hero_groot", paint_groot, res=1024, roughness=0.84, metallic=0.0, coat=0.0, mobile_mat_type=0)
    hero.paint_eyeballs(glow_hex="#fbbf24", glow_strength=3.6)

    # 2. Matte-Organic Botanical Bark (Vertex-Colored Woodgrain!), Moss & Foliage Materials
    mat_bark_vc = make_pbr_mat("GrootBarkVC",   "#6b4f38", metallic=0.0, roughness=0.84, coat=0.0, specular=0.16, use_vertex_color=True, mobile_mat_type=0)
    mat_vine_l  = make_pbr_mat("GrootVineTan",  "#866646", metallic=0.0, roughness=0.82, coat=0.0, specular=0.18, mobile_mat_type=0)
    mat_moss    = make_pbr_mat("GrootMoss",     "#3b742a", metallic=0.0, roughness=0.88, coat=0.0, specular=0.14, mobile_mat_type=0)
    mat_leaf    = make_pbr_mat("GrootLeaf",     "#4ca334", metallic=0.0, roughness=0.76, coat=0.0, specular=0.20, mobile_mat_type=0)
    mat_leaf_hi = make_pbr_mat("GrootLeafHi",   "#75bd40", metallic=0.0, roughness=0.74, coat=0.0, specular=0.20, mobile_mat_type=0)

    # 3. Asymmetric Branching Wooden Crown, Woodgrain Bark Armor, Hip Root-Weave & Root-Toes!
    _build_groot_crown(hero, hb, mat_bark_vc)
    _build_groot_bark_armor_and_roots(hero, mat_bark_vc)

    # 4. HEROIC STRIDING REACH POSE (Left Arm Extended Boldly Forward-Outward, 100% Clear of Face!)
    pose_angles = {
        "pelvis": (-6, -12,  3),
        "spine":  (-5,  -8, -2),
        "chest":  (-4,  -6, -2),
        "neck":   ( 6,  10,  0),
        "head":   ( 5,  16, -3),
    }
    ik_targets = {
        "leg.L": {
            "target": ( 0.24 * hs, -0.18 * hs, 0.08 * hs),
            "pole":   ( 0.40 * hs, -0.72 * hs, 0.46 * hs),
        },
        "leg.R": {
            "target": (-0.23 * hs,  0.17 * hs, 0.08 * hs),
            "pole":   (-0.38 * hs, -0.42 * hs, 0.46 * hs),
        },
        "arm.L": {
            # Left arm reaching boldly FORWARD & OUTWARD (+X) so vine whip clears face 100%!
            "target": ( 0.56 * hs, -0.52 * hs, 1.24 * hs),
            "pole":   ( 0.84 * hs,  0.10 * hs, 1.12 * hs),
            "hand_euler": (-10.0, 0.0, 12.0),
        },
        "arm.R": {
            # Right massive clawed hand braced wide-forward-low!
            "target": (-0.46 * hs, -0.24 * hs, 0.96 * hs),
            "pole":   (-0.78 * hs,  0.22 * hs, 1.08 * hs),
        },
    }
    bones = hero.pose_and_finalize(
        pose_angles=pose_angles,
        target_scale=0.82,
        floor_z=0.062,
        pelvis_offset=(0.0, 0.0, -0.11 * hs),
        ik_targets=ik_targets,
        level_feet=("L", "R"),
        hand_twists={"L": -14.0, "R": 16.0},
    )

    # 5. Surface-Rooted Post-Pose Emerald Moss Tufts & Leaf Sprigs (ZERO floating bits!)
    for o in _build_groot_post_pose_moss_and_leaves(hero, bones, mat_moss, mat_leaf, mat_leaf_hi):
        hero.add_post_prop(o)

    # 6. Post-Pose Extending Organic Vine-Whip & Leafy Shoots Erupting Outward from Left Forearm/Hand!
    for o in _build_groot_vine_whip(bones, mat_bark_vc, mat_vine_l, mat_leaf, mat_leaf_hi):
        hero.add_post_prop(o)

    # 7. Cracked Mossy Alien-Soil Plinth (radius <= 0.43) w/ Gripping Spreading Roots!
    mat_soil   = make_pbr_mat("GrootAlienSoil",  "#362a20", metallic=0.0, roughness=0.90, coat=0.0, specular=0.14, mobile_mat_type=0)
    mat_rock   = make_pbr_mat("GrootAlienRock",  "#4e5650", metallic=0.0, roughness=0.86, coat=0.0, specular=0.16, mobile_mat_type=0)
    mat_spore  = make_pbr_mat("GrootSporeGlow",  "#f59e0b", metallic=0.0, roughness=0.22, coat=0.0, emission_hex="#f59e0b", emission_strength=2.2, mobile_mat_type=3)

    fb_L = _measure_body_fs_bounds(hero, {FS_FOOT_L_BASE} | FS_TOES_L)
    fb_R = _measure_body_fs_bounds(hero, {FS_FOOT_R_BASE} | FS_TOES_R)
    plinth_r = 0.405
    plinth_h = 0.062
    hero.add_post_prop(_add_diorama_disc("GrootSoilPlinth", plinth_r, plinth_h, mat_soil, segs=18, z_base=0.0, bevel=0.012))

    for k in range(7):
        ang = k * (2.0 * math.pi / 7.0) + 0.35
        rr = plinth_r * 0.72
        px, py = math.cos(ang) * rr, math.sin(ang) * rr
        # Deeply embedded rocks standing >= 12.5mm proud of GrootSoilPlinth (top ~0.0815 vs 0.062)
        hero.add_post_prop(add_faceted_box(
            f"GrootSoilRock_{k}", Vector((px, py, plinth_h * 0.96)),
            (0.115, 0.088, 0.044), rot_deg((k % 2) * 8 - 4, 6, math.degrees(ang)), mat_rock, bevel=0.008,
        ))

    bm_gr = bmesh.new()
    bm_pm = bmesh.new()
    bm_pl = bmesh.new()
    foot_centers = [
        Vector((fb_L["center"].x, fb_L["center"].y, plinth_h + 0.008)),
        Vector((fb_R["center"].x, fb_R["center"].y, plinth_h + 0.008)),
    ]
    for fi, fc in enumerate(foot_centers):
        for ri in range(4):
            a = (fi * 3.14) + ri * 1.48 - 0.85
            rdir = Vector((math.cos(a), math.sin(a), 0.0))
            p0 = fc
            p1 = fc + rdir * 0.12 + Vector((0, 0, 0.012))
            edge_xy = Vector((fc.x + rdir.x * 0.24, fc.y + rdir.y * 0.24))
            if edge_xy.length > plinth_r - 0.012:
                edge_xy = edge_xy.normalized() * (plinth_r - 0.012)
            p2 = Vector((edge_xy.x, edge_xy.y, plinth_h + 0.004))
            rim_xy = edge_xy.normalized() * (plinth_r + 0.006)
            p3 = Vector((rim_xy.x, rim_xy.y, 0.014))
            pts = [_bezier3(p0, p1, p2, p3, k / 5.0) for k in range(6)]
            rads = [0.020, 0.018, 0.016, 0.014, 0.011, 0.005]
            _loft_tube(bm_gr, pts, rads, segs=7, taper_tip=True)

            mp = p1.lerp(p2, 0.5)
            ret = bmesh.ops.create_icosphere(bm_pm, subdivisions=1, radius=0.028)
            bmesh.ops.transform(bm_pm, matrix=Matrix.Translation(mp + Vector((0, 0, 0.008))) @ Matrix.Diagonal((1.3, 1.1, 0.55, 1.0)), verts=ret["verts"])
            if ri % 2 == 0:
                _add_leaf_blade(bm_pl, mp + Vector((0, 0, 0.014)), (rdir + Vector((0, 0, 0.75))).normalized(), Vector((0, 0, 1)), 0.056, 0.026)

    roots_obj = _make_mesh_obj("GrootPlinthRoots", bm_gr, mat_bark_vc, smooth=True)
    _paint_bark_vcol(roots_obj, dark_bias=0.14)
    hero.add_post_prop(roots_obj)
    hero.add_post_prop(_make_mesh_obj("GrootPlinthMoss", bm_pm, mat_moss, smooth=True))
    hero.add_post_prop(_make_mesh_obj("GrootPlinthLeaves", bm_pl, mat_leaf_hi, smooth=True))

    for si, (sx, sy, sz) in enumerate(((0.18, -0.26, plinth_h + 0.022), (-0.24, -0.14, plinth_h + 0.024), (0.04, 0.28, plinth_h + 0.022))):
        hero.add_post_prop(add_sphere_part(f"GrootSpore_{si}", Vector((sx, sy, sz)), 0.013, mat_spore, segs=10, rings=8))

    ground_scene_objects(hero.all_objs, 0.0)
    _log_export_stats("hero_groot", hero.all_objs)
    export_hero_dual("hero_groot", hero.all_objs, models_dir, mobile_dir, mobile_target_tris=1850)
    if audit_dir:
        render_hero_verification_sheet(
            "hero_groot",
            os.path.join(models_dir, "hero_groot.glb"),
            os.path.join(audit_dir, "hero_groot_sheet.png"),
            os.path.join(models_dir, "clix_base.glb"),
        )


# ---------------------------------------------------------------------------
# CLI Entrypoint
# ---------------------------------------------------------------------------

def main():
    models_dir = os.path.join(_ROOT, "public", "models")
    mobile_dir = os.path.join(_ROOT, "blender", "mobile_meshes")
    audit_dir  = os.path.join(_ROOT, "qa-artifacts", "studio_audit")

    only = None
    for arg in sys.argv:
        if arg.startswith("--only="):
            only = {x.strip() for x in arg.split("=", 1)[1].split(",") if x.strip()}

    tasks = [
        ("hero_starlord", build_hero_starlord),
        ("hero_rocket",   build_hero_rocket),
        ("hero_groot",    build_hero_groot),
    ]
    for hid, fn in tasks:
        if only is None or hid in only:
            print(f"[GROUP 9] Building {hid}...")
            fn(models_dir, mobile_dir, audit_dir)
    print("[GROUP 9] DONE!")


if __name__ == "__main__":
    main()
