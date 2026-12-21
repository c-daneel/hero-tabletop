"""
HERO-TABLETOP — Studio Heroes Group 13 (Elemental Bruiser & Cosmic Empath, Blender 5.2.1):
  1. villain_sandman (Sandman — Flint Marko: Heroic thick muscular build, crisp 1024px lime-emerald
                      & deep-forest-green horizontal striped T-shirt, rugged khaki work pants w/
                      conformed leather belt, belt loops & brass buckle, heavy work boots merging
                      into sand, sculpted classic auburn flat-top haircut w/ bold ribbed ridges,
                      fierce square-jawed gritted-teeth scowl, MASSIVE sculpted granular right-arm
                      sand sledgehammer w/ dynamic sand-spray plumes, oversized left-hand spiked
                      sand mace-fist, swirling desert-sand vortex plinth r <= 0.395)
  2. hero_mantis     (Mantis — Celestial Madonna & Empath: Female Agile graceful martial-artist,
                      silky cohesive jet-black hair framing her face & shoulders, twin graceful
                      S-curved glowing chartreuse-gold empath antennae, warm luminous light-jade
                      celadon skin w/ large soulful emerald eyes & serene smile, emerald &
                      chartreuse-green botanical warrior bodice w/ deltoid-hugging gold/emerald
                      petal epaulets, supple layered dark-green & gold waist sash/loin-drapes,
                      flush fingerless martial arm-wraps, emerald warrior boots w/ gold trim,
                      graceful kung-fu empath focus stance w/ ethereal glowing translucent
                      lime-gold psychic empathy rings & wisps on mossy cosmic-garden plinth)
"""

import math
import os
import sys
import bpy
import bmesh
import numpy as np
from mathutils import Euler, Matrix, Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

_BLENDER_DIR = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(_BLENDER_DIR)
if _BLENDER_DIR not in sys.path:
    sys.path.insert(0, _BLENDER_DIR)

from sculpt_core import (
    add_faceted_box,
    add_faceted_cylinder,
    apply_modifiers,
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
    FS_EARS,
    FS_EYELIDS,
    FS_FARM_L,
    FS_FARM_R,
    FS_FOOT_L_BASE,
    FS_FOOT_R_BASE,
    FS_HAND_L_ALL,
    FS_HAND_R_ALL,
    FS_HEAD_ALL,
    FS_LIPS,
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


def _catmull_rom(pts, samples_per_seg=5):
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
    min_z_clamp=None,
    max_r_low_z=None,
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
            rm = 1.0 + (flute_amp * math.sin(a * flute_freq + u * 5.0) if flute_amp > 1e-5 else 0.0)
            v_pos = pt + ax_r * (math.cos(a) * rad * aspect_x * rm) + ay_r * (math.sin(a) * rad * aspect_y * rm)
            if min_z_clamp is not None and v_pos.z < min_z_clamp:
                v_pos.z = min_z_clamp
            if max_r_low_z is not None:
                z_lim, r_lim = max_r_low_z
                if v_pos.z < z_lim:
                    r_xy = math.hypot(v_pos.x, v_pos.y)
                    if r_xy > r_lim:
                        sc_r = r_lim / r_xy
                        v_pos.x *= sc_r
                        v_pos.y *= sc_r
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
            tip_p = pts[-1] + tangents[-1] * max(0.002, rads[-1] * 0.95)
            if min_z_clamp is not None and tip_p.z < min_z_clamp:
                tip_p.z = min_z_clamp
            if max_r_low_z is not None:
                z_lim, r_lim = max_r_low_z
                if tip_p.z < z_lim:
                    r_xy = math.hypot(tip_p.x, tip_p.y)
                    if r_xy > r_lim:
                        tip_p.x *= r_lim / r_xy
                        tip_p.y *= r_lim / r_xy
            tip = bm.verts.new(tip_p)
            for k in range(segs):
                nk = (k + 1) % segs
                bm.faces.new((rings[-1][k], rings[-1][nk], tip))
        else:
            bm.faces.new(rings[-1])


def _build_spline_tube(
    name,
    ctrl_pts,
    ctrl_rads,
    mat,
    segs=12,
    samples_per_seg=4,
    aspect=(1.0, 1.0),
    twist_turns=0.0,
    cap_start=True,
    cap_end=True,
    taper_tip=True,
    flute_amp=0.0,
    flute_freq=5,
    up_hint=None,
    min_z_clamp=None,
    max_r_low_z=None,
):
    pts = _catmull_rom(ctrl_pts, samples_per_seg=samples_per_seg)
    rads = _interp_list(ctrl_rads, len(pts))
    bm = bmesh.new()
    _loft_tube(
        bm,
        pts,
        rads,
        segs=segs,
        aspect_x=aspect[0],
        aspect_y=aspect[1],
        cap_start=cap_start,
        cap_end=cap_end,
        taper_tip=taper_tip,
        up_hint=up_hint,
        twist_turns=twist_turns,
        flute_amp=flute_amp,
        flute_freq=flute_freq,
        min_z_clamp=min_z_clamp,
        max_r_low_z=max_r_low_z,
    )
    return _make_mesh_obj(name, bm, mat, smooth=True)


def _build_torus_ribbon(name, center, radius, band_w, band_t, rot_mat, mat, segs=32, arc_frac=1.0, wave_amp=0.0):
    bm = bmesh.new()
    n = max(8, int(round(segs * arc_frac)))
    closed = arc_frac >= 0.995
    rings = []
    for i in range(n + (0 if closed else 1)):
        t = i / float(segs)
        ang = 2.0 * math.pi * t
        ca, sa = math.cos(ang), math.sin(ang)
        z_w = math.sin(ang * 3.0) * wave_amp
        rad_dir = Vector((ca, sa, 0.0))
        c_pt = Vector((ca * radius, sa * radius, z_w))
        taper = 1.0 if closed else (math.sin((i / float(n)) * math.pi) ** 0.45)
        hw = band_w * 0.5 * taper
        ht = band_t * 0.5 * taper
        p0 = c_pt - rad_dir * hw + Vector((0, 0, -ht))
        p1 = c_pt + rad_dir * hw + Vector((0, 0, -ht))
        p2 = c_pt + rad_dir * hw + Vector((0, 0,  ht))
        p3 = c_pt - rad_dir * hw + Vector((0, 0,  ht))
        rings.append([bm.verts.new(Vector(center) + (rot_mat @ p)) for p in (p0, p1, p2, p3)])
    count = len(rings) if closed else len(rings) - 1
    for i in range(count):
        ra = rings[i]
        rb = rings[(i + 1) % len(rings)]
        for k in range(4):
            nk = (k + 1) % 4
            bm.faces.new((ra[k], ra[nk], rb[nk], rb[k]))
    if not closed:
        bm.faces.new(list(reversed(rings[0])))
        bm.faces.new(rings[-1])
    return _make_mesh_obj(name, bm, mat, smooth=True)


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


def _bake_uv_vcol_on_shell(shell_obj, body_rgb, res):
    """Copy painted UV texture colors into 'Col' vertex colors on any extracted shell reusing mat_body."""
    if shell_obj is None or body_rgb is None:
        return
    me = shell_obj.data
    uv_layer = me.uv_layers.active
    if not uv_layer:
        return
    col_attr = me.color_attributes.get("Col") or me.color_attributes.new(
        name="Col", type='BYTE_COLOR', domain='CORNER'
    )
    for poly in me.polygons:
        for li in poly.loop_indices:
            uv = uv_layer.data[li].uv
            px = max(0, min(res - 1, int(uv.x * res)))
            py = max(0, min(res - 1, int(uv.y * res)))
            c = body_rgb[py, px]
            col_attr.data[li].color = (srgb_to_lin(float(c[0])), srgb_to_lin(float(c[1])), srgb_to_lin(float(c[2])), 1.0)


def _copy_body_weights_and_armature(hero, obj, bvh=None, bm_body=None):
    """Copy smooth inverse-distance-weighted Bone-Heat vertex groups from hero.body via KDTree."""
    src_me = hero.body.data
    kd = KDTree(len(src_me.vertices))
    for i, v in enumerate(src_me.vertices):
        kd.insert(v.co, i)
    kd.balance()

    body_vgs = {vg.index: vg.name for vg in hero.body.vertex_groups}
    dst_vgs = {}
    for vg_name in body_vgs.values():
        dst_vgs[vg_name] = obj.vertex_groups.get(vg_name) or obj.vertex_groups.new(name=vg_name)

    for vi, v in enumerate(obj.data.vertices):
        accum = {}
        for _, s_vi, dist in kd.find_n(v.co, 4):
            w_d = 1.0 / max(1e-5, dist + 0.002)
            for g in src_me.vertices[s_vi].groups:
                if g.weight > 1e-4 and g.group in body_vgs:
                    gn = body_vgs[g.group]
                    accum[gn] = accum.get(gn, 0.0) + g.weight * w_d
        tot = sum(accum.values())
        if tot > 1e-6:
            for gn, wv in accum.items():
                wn = wv / tot
                if wn > 1e-4:
                    dst_vgs[gn].add([vi], wn, 'REPLACE')
        else:
            dst_vgs["chest"].add([vi], 1.0, 'REPLACE')

    mod = obj.modifiers.new("Armature", 'ARMATURE')
    mod.object = hero.arm
    mod.use_deform_preserve_volume = True
    hero.extra_objs.append(obj)
    return obj


def _build_body_conformed_belt(name, hero, z_rest, width, thick, offset, mat):
    """Build a 100% razor-clean, beveled, closed 3D leather/sash belt wrapped tightly around hero.body
    at rest height `z_rest` via BVH surface projection + copied Bone-Heat weights (ZERO jagged quad edges!)."""
    sc = hero.total_scale
    bm_body = bmesh.new()
    bm_body.from_mesh(hero.body.data)
    bm_body.faces.ensure_lookup_table()
    # Restrict projection to torso/pelvis faces so arms never grab the belt!
    del_f = [f for i, f in enumerate(bm_body.faces) if hero.poly_fs[i] not in (1, 18, 19)]
    if del_f:
        bmesh.ops.delete(bm_body, geom=del_f, context='FACES')
    bm_body.faces.ensure_lookup_table()
    bm_body.normal_update()
    bvh = BVHTree.FromBMesh(bm_body)

    n_seg = 40
    surf_pts = []
    surf_norms = []
    for i in range(n_seg):
        ang = 2.0 * math.pi * i / n_seg
        probe = Vector((math.cos(ang) * 0.30 * sc, math.sin(ang) * 0.30 * sc, z_rest * sc))
        loc, nrm, _, _ = bvh.find_nearest(probe)
        if loc is not None and nrm is not None:
            surf_pts.append(loc.copy())
            n_h = Vector((nrm.x, nrm.y, nrm.z * 0.25))
            surf_norms.append(n_h.normalized() if n_h.length > 1e-4 else Vector((math.cos(ang), math.sin(ang), 0.0)))
        else:
            surf_pts.append(Vector((math.cos(ang) * 0.16 * sc, math.sin(ang) * 0.12 * sc, z_rest * sc)))
            surf_norms.append(Vector((math.cos(ang), math.sin(ang), 0.0)))

    # Smooth projected ring gently & re-snap so belt wraps like tailored leather!
    for _ in range(3):
        sm_p = []
        sm_n = []
        for i in range(n_seg):
            p_pr = surf_pts[(i - 1) % n_seg]
            p_nx = surf_pts[(i + 1) % n_seg]
            np_i = surf_pts[i].lerp((p_pr + p_nx) * 0.5, 0.38)
            np_i.z = z_rest * sc  # keep belt 100% crisp horizontal!
            loc, nrm, _, _ = bvh.find_nearest(np_i)
            if loc is not None:
                loc_h = Vector((loc.x, loc.y, z_rest * sc))
                sm_p.append(loc_h)
                nh = Vector((nrm.x, nrm.y, 0.0))
                sm_n.append(nh.normalized() if nh.length > 1e-4 else surf_norms[i])
            else:
                sm_p.append(np_i)
                sm_n.append(surf_norms[i])
        surf_pts, surf_norms = sm_p, sm_n

    bm = bmesh.new()
    hw = width * 0.5 * sc
    th = thick * sc
    off = offset * sc
    up_v = Vector((0.0, 0.0, 1.0))
    rings = []
    for pt, nrm in zip(surf_pts, surf_norms):
        base_p = pt + nrm * off
        p0 = base_p - up_v * hw - nrm * (off * 0.65)
        p1 = base_p + up_v * hw - nrm * (off * 0.65)
        p2 = base_p + up_v * (hw * 0.96) + nrm * (th * 0.72)
        p3 = base_p + up_v * (hw * 0.78) + nrm * th
        p4 = base_p - up_v * (hw * 0.78) + nrm * th
        p5 = base_p - up_v * (hw * 0.96) + nrm * (th * 0.72)
        rings.append([bm.verts.new(p) for p in (p0, p1, p2, p3, p4, p5)])

    for i in range(n_seg):
        ra = rings[i]
        rb = rings[(i + 1) % n_seg]
        for k in range(6):
            nk = (k + 1) % 6
            bm.faces.new((ra[k], ra[nk], rb[nk], rb[k]))

    belt_obj = _make_mesh_obj(name, bm, mat, smooth=True)
    _copy_body_weights_and_armature(hero, belt_obj, bvh, bm_body)
    bm_body.free()
    return belt_obj, surf_pts, surf_norms


def _recenter_posed_hero_xy(hero, bones, obj_filter=lambda n: "bootfoot" in n.lower()):
    """Center posed hero cleanly at XY=(0,0) over the HeroClix click dial based on planted boots!"""
    fb = hero.get_posed_mesh_bounds(obj_filter)
    if (fb["max"] - fb["min"]).length < 1e-4:
        return (0.0, 0.0)
    shift = Vector((-fb["center"].x, -fb["center"].y, 0.0))
    for o in hero.all_objs:
        if o.type == 'MESH':
            for v in o.data.vertices:
                v.co += shift
            o.data.update()
    for binfo in bones.values():
        binfo["head"] = binfo["head"] + shift
        binfo["tail"] = binfo["tail"] + shift
        m4 = binfo["matrix"].copy()
        m4.translation = binfo["head"].copy()
        binfo["matrix"] = m4
    return (0.0, 0.0)


def _build_posed_waist_belt(name, hero, bones, mat, z_frac=0.58, width=0.050, thick=0.012, offset=0.005, z_bias=0.0):
    """Build a 100% crisp, level, non-distorted 3D beveled waist belt AFTER posing by projecting
    directly onto the posed torso/pants/bodice meshes via BVH (ZERO thigh-weight warping, ZERO clipping!)."""
    pel_h = bones["pelvis"]["head"]
    pel_t = bones["pelvis"]["tail"]
    waist_c = pel_h.lerp(pel_t, z_frac) + Vector((0.0, 0.0, z_bias))

    # Build combined BVH strictly from posed torso/clothing meshes around waist height
    bm_ref = bmesh.new()
    for o in hero.all_objs:
        if o.type != 'MESH':
            continue
        lname = o.name.lower()
        if any(k in lname for k in ("body", "pants", "shirt", "bodice")):
            me_tmp = o.data
            # Only copy faces near waist height so arms/hands NEVER interfere with belt projection!
            bm_o = bmesh.new()
            bm_o.from_mesh(me_tmp)
            keep_f = [
                f for f in bm_o.faces
                if abs(f.calc_center_median().z - waist_c.z) < 0.14
                and math.hypot(f.calc_center_median().x - waist_c.x, f.calc_center_median().y - waist_c.y) < 0.24
            ]
            if keep_f:
                del_f = [f for f in bm_o.faces if f not in keep_f]
                if del_f:
                    bmesh.ops.delete(bm_o, geom=del_f, context='FACES')
                bmesh.ops.recalc_face_normals(bm_o, faces=bm_o.faces)
                # Copy into bm_ref
                vmap = {}
                for f in bm_o.faces:
                    fverts = []
                    for v in f.verts:
                        if v.index not in vmap:
                            vmap[v.index] = bm_ref.verts.new(v.co)
                        fverts.append(vmap[v.index])
                    try:
                        bm_ref.faces.new(fverts)
                    except ValueError:
                        pass
            bm_o.free()
    bm_ref.normal_update()
    bvh = BVHTree.FromBMesh(bm_ref)

    # Raycast INWARD from a horizontal circle around waist_c -> always hits the EXACT outer surface of pants/shirt!
    n_seg = 44
    surf_pts = []
    surf_norms = []
    for i in range(n_seg):
        ang = 2.0 * math.pi * i / n_seg
        rad_dir = Vector((math.cos(ang), math.sin(ang), 0.0))
        origin = Vector((waist_c.x, waist_c.y, waist_c.z)) + rad_dir * 0.45
        hit, nrm, _, _ = bvh.ray_cast(origin, -rad_dir, 0.50)
        if hit is not None:
            surf_pts.append(hit.copy())
            nh = Vector((nrm.x, nrm.y, 0.0))
            surf_norms.append(nh.normalized() if nh.length > 0.25 else rad_dir)
        else:
            surf_pts.append(Vector((waist_c.x, waist_c.y, waist_c.z)) + rad_dir * 0.13)
            surf_norms.append(rad_dir)

    # Gentle radial smoothing while keeping belt >= max outer radius so zero cloth pokes through!
    for _ in range(3):
        sm_p = []
        for i in range(n_seg):
            p_pr = surf_pts[(i - 1) % n_seg]
            p_nx = surf_pts[(i + 1) % n_seg]
            avg = (p_pr + p_nx) * 0.5
            cur = surf_pts[i]
            # Smooth tangentially without shrinking inward past surface!
            cand = cur.lerp(avg, 0.42)
            r_cur = math.hypot(cur.x - waist_c.x, cur.y - waist_c.y)
            r_cnd = math.hypot(cand.x - waist_c.x, cand.y - waist_c.y)
            if r_cnd < r_cur:
                rad_d = Vector((cand.x - waist_c.x, cand.y - waist_c.y, 0.0)).normalized()
                cand = Vector((waist_c.x, waist_c.y, waist_c.z)) + rad_d * (r_cur * 0.85 + r_cnd * 0.15)
            cand.z = waist_c.z
            sm_p.append(cand)
        surf_pts = sm_p

    bm_ref.free()

    # Loft crisp beveled horizontal 6-point leather/sash strap loop!
    bm = bmesh.new()
    hw = width * 0.5
    up_v = Vector((0.0, 0.0, 1.0))
    rings = []
    out_dirs = []
    for i in range(n_seg):
        p_pr = surf_pts[(i - 1) % n_seg]
        p_nx = surf_pts[(i + 1) % n_seg]
        tang = (p_nx - p_pr)
        tang.z = 0.0
        tang = tang.normalized() if tang.length > 1e-5 else Vector((0.0, 1.0, 0.0))
        nrm = tang.cross(up_v).normalized()
        # Ensure nrm points outward away from waist_c
        if nrm.dot(surf_pts[i] - waist_c) < 0:
            nrm = -nrm
        out_dirs.append(nrm)
        base_p = surf_pts[i] + nrm * offset
        # Inner lip tucks cleanly inward so zero gap shows from above or below
        p0 = base_p - up_v * hw - nrm * (offset + 0.008)
        p1 = base_p + up_v * hw - nrm * (offset + 0.008)
        p2 = base_p + up_v * (hw * 0.96) + nrm * (thick * 0.72)
        p3 = base_p + up_v * (hw * 0.78) + nrm * thick
        p4 = base_p - up_v * (hw * 0.78) + nrm * thick
        p5 = base_p - up_v * (hw * 0.96) + nrm * (thick * 0.72)
        rings.append([bm.verts.new(p) for p in (p0, p1, p2, p3, p4, p5)])

    for i in range(n_seg):
        ra = rings[i]
        rb = rings[(i + 1) % n_seg]
        for k in range(6):
            nk = (k + 1) % 6
            bm.faces.new((ra[k], ra[nk], rb[nk], rb[k]))

    belt_obj = _make_mesh_obj(name, bm, mat, smooth=True)
    return belt_obj, surf_pts, out_dirs, waist_c


def _log_export_stats(hero_id, objs):
    v_tot = sum(len(o.data.vertices) for o in objs if o.type == 'MESH')
    t_tot = sum(sum(max(1, len(p.vertices) - 2) for p in o.data.polygons) for o in objs if o.type == 'MESH')
    pts = [o.matrix_world @ v.co for o in objs if o.type == 'MESH' for v in o.data.vertices]
    if pts:
        mn_z = min(p.z for p in pts)
        mx_z = max(p.z for p in pts)
        mx_r = max(math.hypot(p.x, p.y) for p in pts)
        pl_r = 0.0
        pl_src = ""
        for o in objs:
            if o.type != 'MESH':
                continue
            mw = o.matrix_world
            for v in o.data.vertices:
                wp = mw @ v.co
                if wp.z < 0.08:
                    r = math.hypot(wp.x, wp.y)
                    if r > pl_r:
                        pl_r = r
                        pl_src = o.name
        print(
            f"[STATS] {hero_id}: GLB={v_tot} verts, {t_tot} tris | "
            f"H={mx_z - mn_z:.3f} (z={mn_z:.3f}..{mx_z:.3f}) | maxR={mx_r:.3f} | plinthR={pl_r:.3f} ({pl_src})"
        )


def _add_leaf_blade(bm, base_pos, fwd_dir, up_dir, length, width, arch=0.22, fold=0.18):
    """Add a crisp organic folded pointed botanical leaf/petal blade into an existing bmesh."""
    f = fwd_dir.normalized()
    u = up_dir - f * up_dir.dot(f)
    if u.length < 1e-4:
        u = Vector((0, 0, 1)) if abs(f.z) < 0.9 else Vector((1, 0, 0))
        u = u - f * u.dot(f)
    u.normalize()
    s = f.cross(u).normalized()

    p0 = base_pos
    p1 = base_pos + f * (length * 0.34) + u * (length * arch * 0.68)
    p2 = base_pos + f * (length * 0.70) + u * (length * arch * 0.44)
    p3 = base_pos + f * length - u * (length * arch * 0.16)

    hw1 = width * 0.50
    hw2 = width * 0.34
    lift = width * fold

    v0 = bm.verts.new(p0)
    v1c = bm.verts.new(p1)
    v1l = bm.verts.new(p1 - s * hw1 + u * lift)
    v1r = bm.verts.new(p1 + s * hw1 + u * lift)
    v2c = bm.verts.new(p2)
    v2l = bm.verts.new(p2 - s * hw2 + u * lift * 0.72)
    v2r = bm.verts.new(p2 + s * hw2 + u * lift * 0.72)
    v3 = bm.verts.new(p3)

    bm.faces.new((v0, v1l, v1c))
    bm.faces.new((v0, v1c, v1r))
    bm.faces.new((v1l, v2l, v2c, v1c))
    bm.faces.new((v1c, v2c, v2r, v1r))
    bm.faces.new((v2l, v3, v2c))
    bm.faces.new((v2c, v3, v2r))


def _paint_comic_face_details(
    rgb,
    X,
    Y,
    Z,
    NY,
    FS,
    skin_col,
    lip_col,
    brow_col,
    front_mask,
    dz=0.0,
    brow_base_z=1.594,
    brow_arch=0.008,
    brow_thick=0.0040,
    brow_tilt=0.0,
    eyeliner_col=None,
    cheek_tint=None,
    lip_blend=0.78,
    smile_lift=0.0,
):
    """Paint crisp comic-realistic eyebrows, eyeliner, cheek contour, and lips for male & female bases."""
    Zf = Z - dz
    ax = np.abs(X)

    # 1. Naturally tapered comic eyebrows
    u_b = np.clip((ax - 0.011) / 0.044, 0.0, 1.0)
    taper = 0.55 + 0.55 * np.sin(u_b * math.pi)
    brow_curve = (
        brow_base_z
        + brow_arch * np.sin(u_b * math.pi)
        - (0.0040 + brow_tilt) * np.clip(1.0 - ax / 0.028, 0.0, 1.0)
        + brow_tilt * 0.65 * np.clip((ax - 0.028) / 0.026, 0.0, 1.0)
    )
    brow = front_mask & (ax > 0.010) & (ax < 0.056) & (np.abs(Zf - brow_curve) < brow_thick * taper) & (Y < -0.100)
    rgb[brow] = rgb[brow] * 0.14 + brow_col * 0.86

    # 2. Outer visible lips
    if dz < -0.01:
        u_w = np.clip(ax / 0.025, 0.0, 1.2)
        smile_off = smile_lift * (u_w ** 2.0)
        cupid = 0.0022 * np.sin(np.clip(ax / 0.015, 0.0, 1.0) * math.pi)
        lip_top = 1.4730 + cupid - 0.0068 * (u_w ** 2) + smile_off
        lip_bot = 1.4562 + 0.0092 * (u_w ** 2) + smile_off * 0.8
        outer_lips = front_mask & (Y < -0.128) & (ax < 0.0255) & (Z >= lip_bot) & (Z <= lip_top)
        lip_mask = outer_lips | ((FS == 8) & (Y < -0.105))
        rgb[lip_mask] = rgb[lip_mask] * (1.0 - lip_blend) + lip_col * lip_blend
        mouth_line = outer_lips & (np.abs(Z - (1.4658 + smile_off)) < 0.0014) & (ax < 0.023)
        rgb[mouth_line] = rgb[mouth_line] * 0.58
    else:
        lips = ((FS == 8) & (Y < -0.105)) | (front_mask & (Y < -0.126) & (ax < 0.026) & (Z > 1.498) & (Z < 1.518))
        rgb[lips] = rgb[lips] * (1.0 - lip_blend) + lip_col * lip_blend

    # 3. Soft Gaussian cheekbone contour warmth
    if cheek_tint is not None:
        ch_w = (
            np.exp(-(((ax - 0.040) / 0.022) ** 2))
            * np.exp(-(((Zf - 1.544) / 0.022) ** 2))
            * np.clip((-Y - 0.080) / 0.045, 0.0, 1.0)
            * np.where(front_mask, 1.0, 0.0)
        ) * 0.30
        rgb[:] = rgb * (1.0 - ch_w[..., None]) + cheek_tint * ch_w[..., None]

    # 4. Crisp upper/lower lash eyeliner on FS_EYELIDS (2, 3)
    lash_col = eyeliner_col if eyeliner_col is not None else brow_col
    lash = np.isin(FS, list(FS_EYELIDS)) & (Y < -0.100) & (Zf > 1.562) & (Zf < 1.592)
    rgb[lash] = rgb[lash] * 0.32 + lash_col * 0.68


# ===========================================================================
# 1. VILLAIN SANDMAN — Flint Marko (Heroic, Striped Tee, Giant Sand Weapons)
# ===========================================================================

def _sand_color_fn(p, n):
    """Rich multi-tone granular golden-ochre desert sand shading (burnt-ochre crevices -> warm gold peaks!)."""
    grain1 = math.sin(p.x * 195.0 + p.y * 165.0) * math.cos(p.z * 185.0 - p.x * 110.0)
    grain2 = math.sin(p.x * 84.0 - p.z * 92.0 + p.y * 70.0)
    strata = 0.5 + 0.5 * math.sin(p.z * 42.0 + math.atan2(p.y, p.x) * 4.0 + p.x * 18.0)
    up_f = max(0.0, min(1.0, n.z * 0.55 + 0.45))
    t = max(0.0, min(1.0, 0.28 + 0.38 * up_f + 0.16 * strata + 0.14 * grain1 + 0.10 * grain2))
    c_dark = (0.46, 0.29, 0.10)   # #754a1a deep toasted-ochre sand valleys
    c_mid  = (0.76, 0.55, 0.24)   # #c28c3d rich golden desert sand
    c_hi   = (0.91, 0.75, 0.43)   # #e8bf6e sunlit granular peaks
    if t < 0.5:
        u = t * 2.0
        return (
            c_dark[0] + (c_mid[0] - c_dark[0]) * u,
            c_dark[1] + (c_mid[1] - c_dark[1]) * u,
            c_dark[2] + (c_mid[2] - c_dark[2]) * u,
        )
    u = (t - 0.5) * 2.0
    return (
        c_mid[0] + (c_hi[0] - c_mid[0]) * u,
        c_mid[1] + (c_hi[1] - c_mid[1]) * u,
        c_mid[2] + (c_hi[2] - c_mid[2]) * u,
    )


def _sculpt_sandman_square_jaw_and_grit(hero):
    """Give Flint Marko his unmistakable broad chiseled square jaw & seat clenched gritted teeth
    right behind his parted snarling lips (zero hollow black O-mouth!)."""
    sc = hero.total_scale
    me = hero.body.data
    for vi, v in enumerate(me.vertices):
        if not (hero.vert_fs[vi] & FS_HEAD_ALL):
            continue
        rc = hero.rest_coords[vi]
        if 1.450 < rc.z < 1.525 and rc.y < -0.020:
            ax = abs(rc.x)
            wz = math.exp(-((rc.z - 1.482) / 0.025) ** 2)
            wx = math.exp(-((ax - 0.044) / 0.024) ** 2)
            wy = max(0.0, min(1.0, (-rc.y - 0.020) / 0.055))
            w = wz * wx * wy
            if w > 0.01:
                sgn = 1.0 if rc.x >= 0 else -1.0
                v.co.x += sgn * 0.0085 * sc * w
                v.co.y -= 0.0030 * sc * w
            w_chin = (
                math.exp(-((rc.z - 1.468) / 0.016) ** 2)
                * math.exp(-(rc.x / 0.028) ** 2)
                * max(0.0, min(1.0, (-rc.y - 0.095) / 0.03))
            )
            if w_chin > 0.01:
                v.co.y -= 0.0045 * sc * w_chin
                v.co.z -= 0.0022 * sc * w_chin
    me.update()

    # Bring clenched gritted teeth slightly forward & slightly wider so gleaming clenched teeth fill the snarling mouth!
    for o in hero.teeth_objs:
        if "teeth" in o.name.lower():
            for v in o.data.vertices:
                v.co.x *= 1.16
                v.co.y -= 0.0064 * sc
                v.co.z += 0.0014 * sc
            o.data.update()


def _build_sandman_flattop_hair(hero, mat_hair_vcol):
    """Sculpt Sandman's iconic classic comic thick auburn-brown flat-top haircut:
    authentic broad flat-top deck height (NOT a tall hat!), crisp angular pompadour front brow,
    BOLD sculpted front-to-back combed ribbed ridge lines shaded in vertex colors, and slim flush sideburns!"""
    hb = hero.get_head_bounds()
    hc = hb["center"]
    hw = hb["width"] * 0.5
    hd = hb["depth"] * 0.5
    hh = hb["height"]
    crown_z = hb["max_z"]
    front_y = hb["min_y"]
    back_y = hb["max_y"]
    eye_z = hb["eye_z"]
    sc = hero.total_scale

    # 1. Snug base hair scalp shell hugging back & temples cleanly (kept strictly inside FlatTop volume!)
    cap = hero.extract_shell(
        "SandmanHairCap",
        lambda rx, ry, rz, fs: (fs in FS_HEAD_ALL) and (
            (rz > 1.608 and ry > -0.132)
            or (rz > 1.545 and ry > -0.044)
            or (rz > 1.495 and ry > 0.008)
        ),
        mat_hair_vcol,
        offset=0.0025,
        thickness=0.0050,
        smooth_iters=2,
    )
    if cap is not None:
        _paint_mesh_vcol(cap, lambda p, n: (0.36, 0.17, 0.07))

    # 2. Classic Iconic Comic Flat-Top Sculpted Crown with BOLD Ribbed Combed Ridges!
    bm = bmesh.new()
    u_segs = 44   # high perimeter resolution so front-to-back combed ridges look razor-crisp!
    v_rings = 16

    # Authentic tough comic Flint Marko flat-top height: thick, broad, FLAT deck (NOT a tall flower-pot!)
    top_z = crown_z + hh * 0.038
    rim_front_z = eye_z + hh * 0.195  # crisp hairline just above furrowed brow
    rim_side_z  = eye_z + hh * 0.048  # cleanly above ear tops
    rim_back_z  = hb["min_z"] + hh * 0.30

    grid = []
    for iv in range(v_rings):
        tv = iv / float(v_rings - 1)  # 0 = lower rim, 0.50 = upper corner edge, 1.0 = deck center
        row = []
        for iu in range(u_segs):
            ang = 2.0 * math.pi * iu / u_segs
            ca, sa = math.cos(ang), math.sin(ang)

            # Superellipse squaring gives crisp rectangular flat-top temple corners
            sq = 0.25
            ca_sq = math.copysign(abs(ca) ** (1.0 - sq), ca)
            sa_sq = math.copysign(abs(sa) ** (1.0 - sq), sa)

            w_front = max(0.0, -sa) ** 1.4
            w_back = max(0.0, sa) ** 1.4
            w_side = max(0.0, 1.0 - w_front - w_back)
            base_z = rim_front_z * w_front + rim_back_z * w_back + rim_side_z * w_side

            if tv <= 0.48:
                s = tv / 0.48
                # Clean masculine straight-tapered temple walls (ZERO outward flower-pot flare!)
                rad_env = 0.96 + 0.055 * (s ** 0.85)
                z_cur = base_z + (top_z - base_z - hh * 0.018) * s
            elif tv <= 0.62:
                s = (tv - 0.48) / 0.14
                ang_b = s * (math.pi * 0.5)
                rad_env = 1.015 - 0.045 * (1.0 - math.cos(ang_b))
                z_cur = (top_z - hh * 0.018) + hh * 0.018 * math.sin(ang_b)
            else:
                s = (tv - 0.62) / 0.38
                rad_env = 0.97 * (1.0 - s * 0.96)
                z_cur = top_z + hh * 0.003 * (1.0 - s)

            # Classic flat-top crisp slightly raised front pompadour crest, gentle slope toward rear
            front_pomp = hh * 0.018 * max(0.0, -sa) * min(1.0, tv / 0.50)
            z_cur += front_pomp - hh * 0.018 * max(0.0, sa) * min(1.0, tv / 0.50)

            rx = hw * 1.04 * rad_env
            ry_f = (hc.y - (front_y + hd * 0.06)) * 1.07 * rad_env
            ry_b = (back_y - hc.y) * 1.15 * rad_env
            px = ca_sq * rx
            py = hc.y + (sa_sq * ry_b if sa >= 0 else sa_sq * ry_f)

            # BOLD SIGNATURE SANDMAN COMBED FLAT-TOP RIBBED RIDGES (7 crisp parallel ridges front-to-back!)
            rib_phase = (px / max(1e-4, hw * 0.175)) * math.pi
            rib_wave = math.cos(rib_phase)
            rib_crisp = math.copysign(abs(rib_wave) ** 0.72, rib_wave)
            if tv >= 0.46:
                deck_w = min(1.0, (tv - 0.46) / 0.14)
                z_cur += 0.0070 * sc * rib_crisp * deck_w
            if sa < -0.20 and 0.10 < tv < 0.64:
                front_w = max(0.0, (-sa - 0.20) / 0.80) * math.sin(min(1.0, tv / 0.64) * math.pi)
                py -= 0.0062 * sc * rib_crisp * front_w
            elif abs(ca) > 0.45 and tv < 0.54:
                side_rib = math.sin((z_cur - eye_z) / max(1e-4, hh * 0.068) * math.pi)
                px += math.copysign(0.0028 * sc * side_rib, ca)

            row.append(bm.verts.new(Vector((px, py, z_cur))))
        grid.append(row)

    for iv in range(v_rings - 1):
        for iu in range(u_segs):
            ni = (iu + 1) % u_segs
            bm.faces.new((grid[iv][iu], grid[iv][ni], grid[iv + 1][ni], grid[iv + 1][iu]))

    top_center = bm.verts.new(Vector((0.0, hc.y, top_z + hh * 0.006)))
    for iu in range(u_segs):
        ni = (iu + 1) % u_segs
        bm.faces.new((grid[-1][iu], grid[-1][ni], top_center))

    bot_center = bm.verts.new(Vector((0.0, hc.y + hd * 0.08, hc.z + hh * 0.04)))
    for iu in range(u_segs):
        ni = (iu + 1) % u_segs
        bm.faces.new((grid[0][ni], grid[0][iu], bot_center))

    hair_obj = _make_mesh_obj("SandmanFlatTop", bm, mat_hair_vcol, smooth=True)

    # Smooth continuous auburn-brown ribbed shading (ZERO hard square patch on back of head!)
    def _hair_vcol(p, n):
        rib = 0.5 + 0.5 * math.cos((p.x / max(1e-4, hw * 0.175)) * math.pi)
        side_g = 0.5 + 0.5 * math.sin(((p.z - eye_z) / max(1e-4, hh * 0.068)) * math.pi)
        w_top = max(0.0, min(1.0, (p.z - (crown_z - hh * 0.04)) / max(1e-4, hh * 0.09)))
        w_fr  = max(0.0, min(1.0, (hc.y - p.y) / max(1e-4, hd * 0.6)))
        w_rib = max(w_top, w_fr)
        k = rib * w_rib + (0.42 + 0.28 * side_g) * (1.0 - w_rib)
        up = max(0.0, min(1.0, n.z * 0.35 + 0.65))
        t = max(0.0, min(1.0, 0.22 + 0.52 * k + 0.24 * up))
        c0 = (0.24, 0.10, 0.04)  # deep espresso-auburn groove
        c1 = (0.50, 0.24, 0.10)  # iconic rich Sandman auburn-chestnut ridge
        return (c0[0] + (c1[0] - c0[0]) * t, c0[1] + (c1[1] - c0[1]) * t, c0[2] + (c1[2] - c0[2]) * t)

    _paint_mesh_vcol(hair_obj, _hair_vcol)
    hero.attach_rigid_to_bone(hair_obj, "head")
    return hair_obj


def _build_sandman_hammer(name, farm_h, farm_t, hand_t, mat_sand):
    """Build Sandman's COLOSSAL sculpted granular Right-Arm Morphing Sand Sledgehammer!
    Unmistakable heavy chamfered rectangular-octagonal sledgehammer head perpendicular to his
    swirling sand-encrusted right forearm, with deep wind-carved sand striations & dynamic
    aerodynamic sand-spray wake trailing backward!"""
    f_dir = (farm_t - farm_h).normalized()
    h_vec = hand_t - farm_t
    arm_dir = (f_dir * 0.72 + h_vec.normalized() * 0.28).normalized() if h_vec.length > 1e-4 else f_dir

    # Orient hammer striking axis cleanly perpendicular to forearm in a dramatic smashing angle
    # so the unmistakable T-shaped SLEDGEHAMMER silhouette pops from ALL 360 degrees!
    world_up = Vector((0.0, 0.0, 1.0))
    up_perp = (world_up - arm_dir * world_up.dot(arm_dir)).normalized()
    side_perp = arm_dir.cross(up_perp).normalized()
    ang_tilt = math.radians(22.0)
    strike_ax = (up_perp * math.cos(ang_tilt) + side_perp * math.sin(ang_tilt)).normalized()
    side_ax = arm_dir.cross(strike_ax).normalized()

    bm = bmesh.new()

    # 1. MORPHING GRANULAR SAND FOREARM HANDLE (sleeker muscular neck -> bold stepped sledgehammer head!)
    neck_start = farm_h.lerp(farm_t, 0.20)
    hammer_center = farm_t + arm_dir * 0.235

    n_st = 18
    segs = 20
    rings = []
    for i in range(n_st):
        u = i / float(n_st - 1)
        pos = neck_start.lerp(hammer_center, u)
        if u < 0.16:
            r_base = 0.040 + 0.012 * (u / 0.16)
        elif u < 0.72:
            s = (u - 0.16) / 0.56
            r_base = 0.052 + 0.016 * (s ** 1.10)
        else:
            s = (u - 0.72) / 0.28
            r_base = 0.068 + 0.032 * (s ** 1.65)

        ring = []
        for k in range(segs):
            a = 2.0 * math.pi * k / segs
            helix = math.sin(a * 4.0 - u * 12.5) * 0.0075 * min(1.0, u * 2.2)
            crag = math.cos(a * 7.0 + u * 18.0) * 0.0038 * min(1.0, u * 1.8)
            # Jagged creeping sand-claw fingers transitioning organically over forearm skin!
            seam_jag = 0.028 * math.sin(a * 6.0 + 0.5) * max(0.0, 1.0 - u / 0.24)
            r_tot = r_base + helix + crag
            p = pos + arm_dir * seam_jag + (strike_ax * math.cos(a) * 1.10 + side_ax * math.sin(a) * 0.96) * r_tot
            ring.append(bm.verts.new(p))
        rings.append(ring)

    for ri in range(n_st - 1):
        ra, rb = rings[ri], rings[ri + 1]
        for k in range(segs):
            nk = (k + 1) % segs
            bm.faces.new((ra[k], ra[nk], rb[nk], rb[k]))
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])

    # 2. COLOSSAL CHAMFERED OCTAGONAL-BLOCK SCULPTED SAND SLEDGEHAMMER HEAD!
    #    Bold flat striking faces + crisp beveled hammer shoulders + gritty granular surface ridges!
    half_span = 0.202
    h_st = 19
    h_segs = 24
    h_rings = []
    # Explicit crisp sledgehammer longitudinal profile: (v in -1..+1, r_mult)
    prof_pts = [
        (-1.00, 0.88), (-0.94, 1.04), (-0.82, 1.08), (-0.64, 1.02),
        (-0.42, 0.94), (-0.20, 0.92), ( 0.00, 0.93), ( 0.20, 0.92),
        ( 0.42, 0.94), ( 0.64, 1.02), ( 0.82, 1.08), ( 0.94, 1.04), (1.00, 0.88),
    ]
    prof_v = [p[0] for p in prof_pts]
    prof_r = [p[1] for p in prof_pts]

    for i in range(h_st):
        v = (i / float(h_st - 1)) * 2.0 - 1.0
        # Interpolate hammer longitudinal flare cleanly
        flare = 0.95
        for pi in range(len(prof_v) - 1):
            if prof_v[pi] <= v <= prof_v[pi + 1]:
                t_f = (v - prof_v[pi]) / max(1e-5, prof_v[pi + 1] - prof_v[pi])
                flare = prof_r[pi] * (1.0 - t_f) + prof_r[pi + 1] * t_f
                break
        r_arm = 0.110 * flare
        r_side = 0.104 * flare

        c_pt = hammer_center + strike_ax * (v * half_span)
        ring = []
        for k in range(h_segs):
            a = 2.0 * math.pi * k / h_segs
            ca, sa = math.cos(a), math.sin(a)
            # Crisp chamfered squared-octagonal sledgehammer cross-section (unmistakable flat anvil planes!)
            sq_ca = math.copysign(abs(ca) ** 0.72, ca)
            sq_sa = math.copysign(abs(sa) ** 0.72, sa)
            # Chunky granular living-sand ridges & sandstone fissures along the hammer body!
            sand_n = (
                0.0052 * math.sin(a * 6.0 + v * 11.0)
                + 0.0042 * math.cos(a * 10.0 - v * 16.0)
                + 0.0032 * math.sin(v * 24.0 + a * 4.0)
            )
            p = (
                c_pt
                + arm_dir * (sq_ca * r_arm + ca * sand_n)
                + side_ax * (sq_sa * r_side + sa * sand_n)
            )
            ring.append(bm.verts.new(p))
        h_rings.append(ring)

    for ri in range(h_st - 1):
        ra, rb = h_rings[ri], h_rings[ri + 1]
        for k in range(h_segs):
            nk = (k + 1) % h_segs
            bm.faces.new((ra[k], ra[nk], rb[nk], rb[k]))

    # Crisp flat beveled octagonal striking faces on BOTH ends of the sledgehammer!
    for end_idx, end_sgn in ((0, -1.0), (-1, 1.0)):
        face_c = hammer_center + strike_ax * (end_sgn * (half_span + 0.006))
        inner_r = []
        for k in range(h_segs):
            a = 2.0 * math.pi * k / h_segs
            ca, sa = math.cos(a), math.sin(a)
            sq_ca = math.copysign(abs(ca) ** 0.72, ca)
            sq_sa = math.copysign(abs(sa) ** 0.72, sa)
            bump = 0.0035 * math.sin(a * 7.0 + end_sgn * 2.0)
            pt = face_c + strike_ax * (end_sgn * (0.003 + bump)) + arm_dir * (sq_ca * 0.048) + side_ax * (sq_sa * 0.046)
            inner_r.append(bm.verts.new(pt))
        center_v = bm.verts.new(face_c + strike_ax * (end_sgn * 0.005))
        er = h_rings[end_idx]
        for k in range(h_segs):
            nk = (k + 1) % h_segs
            if end_sgn > 0:
                bm.faces.new((er[k], er[nk], inner_r[nk], inner_r[k]))
                bm.faces.new((inner_r[k], inner_r[nk], center_v))
            else:
                bm.faces.new((er[nk], er[k], inner_r[k], inner_r[nk]))
                bm.faces.new((inner_r[nk], inner_r[k], center_v))

    # 3. DYNAMIC AERODYNAMIC BACKWARD-SWEPT SAND-SPRAY PLUMES & GRANULAR CLODS!
    #    Sweep cleanly backward-upward along the hammer's swing wake (ZERO drooping icicles!).
    wake_dir = (Vector((-0.25, 0.85, 0.20)) - arm_dir * 0.25).normalized()
    for st_s, st_a, st_l, rlen, r0, csgn in (
        ( 0.145, -0.02,  0.06, 0.19, 0.034,  1.0),
        (-0.140, -0.03,  0.06, 0.17, 0.030, -1.0),
        ( 0.020, -0.07,  0.07, 0.16, 0.028,  1.0),
    ):
        p0 = hammer_center + strike_ax * st_s + arm_dir * st_a + side_ax * st_l
        p1 = p0 + wake_dir * (rlen * 0.36) + strike_ax * (csgn * 0.024)
        p2 = p0 + wake_dir * (rlen * 0.72) + strike_ax * (csgn * 0.044)
        p3 = p0 + wake_dir * rlen + strike_ax * (csgn * 0.038)
        pts = _catmull_rom([p0, p1, p2, p3], samples_per_seg=4)
        rads = _interp_list([r0, r0 * 0.74, r0 * 0.40, 0.004], len(pts))
        _loft_tube(
            bm, pts, rads, segs=8, aspect_x=1.35, aspect_y=0.62,
            cap_start=True, cap_end=True, taper_tip=True,
            twist_turns=0.35 * csgn, flute_amp=0.20, flute_freq=4,
        )

    # Chunky crumbling granular sand ridges & clods anchored along the hammer collar & trailing edge
    for idx_c, (cs, ca, cl, cr, scv) in enumerate((
        ( 0.110, -0.082,  0.055, 0.030, (1.2, 0.9, 1.1)),
        (-0.115, -0.078,  0.050, 0.028, (1.1, 1.2, 0.9)),
        ( 0.000, -0.105,  0.000, 0.036, (1.3, 0.95, 1.0)),
        ( 0.065,  0.088, -0.045, 0.026, (1.0, 1.15, 0.9)),
        (-0.070,  0.085, -0.045, 0.026, (1.15, 0.9, 1.0)),
    )):
        cp = hammer_center + strike_ax * cs + arm_dir * ca + side_ax * cl
        ret = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=cr)
        for v in ret["verts"]:
            nv = 1.0 + 0.26 * math.sin(v.co.x * 140.0 + idx_c * 2.1) * math.cos(v.co.y * 120.0 - idx_c)
            v.co.x *= scv[0] * nv
            v.co.y *= scv[1] * nv
            v.co.z *= scv[2] * nv
            v.co += cp

    # Coiling sand-stream band spiraling tightly up his morphing right forearm into the hammer collar!
    sw_pts = []
    for k in range(10):
        tk = k / 9.0
        ang = tk * math.pi * 2.6 + 0.4
        bp = neck_start.lerp(hammer_center - arm_dir * 0.07, tk)
        rad = 0.049 + 0.036 * tk
        sw_pts.append(bp + (strike_ax * math.cos(ang) + side_ax * math.sin(ang)) * rad)
    sw_sm = _catmull_rom(sw_pts, samples_per_seg=3)
    _loft_tube(bm, sw_sm, _interp_list([0.009, 0.017, 0.022, 0.025, 0.015], len(sw_sm)), segs=7, aspect_x=1.35, aspect_y=0.62, taper_tip=True)

    obj = _make_mesh_obj(name, bm, mat_sand, smooth=True)
    # Crisp edge-split at 44 deg gives sculpted hammer anvil corners sharp readability!
    es = obj.modifiers.new("HammerCrispEdges", 'EDGE_SPLIT')
    es.use_edge_angle = True
    es.split_angle = math.radians(44.0)
    apply_modifiers(obj)
    _paint_mesh_vcol(obj, _sand_color_fn)
    return obj


def _build_sandman_spiked_mace(name, farm_h, farm_t, hand_t, mat_sand):
    """Build Sandman's MASSIVE Left-Arm Morphing Spiked Sand Mace / Crushing Fist!"""
    f_dir = (farm_t - farm_h).normalized()
    h_vec = hand_t - farm_t
    arm_dir = (f_dir * 0.65 + h_vec.normalized() * 0.35).normalized() if h_vec.length > 1e-4 else f_dir

    ref = Vector((0.0, 0.0, 1.0)) if abs(arm_dir.z) < 0.85 else Vector((1.0, 0.0, 0.0))
    ax1 = arm_dir.cross(ref).normalized()
    ax2 = arm_dir.cross(ax1).normalized()

    neck_start = farm_h.lerp(farm_t, 0.24)
    mace_center = farm_t + arm_dir * 0.148
    mace_rad = 0.106

    bm = bmesh.new()

    # 1. Swirling sand morphing forearm sleeve
    n_st = 14
    segs = 18
    rings = []
    for i in range(n_st):
        u = i / float(n_st - 1)
        pos = neck_start.lerp(mace_center, u)
        if u < 0.18:
            r_b = 0.041 + 0.013 * (u / 0.18)
        else:
            s = (u - 0.18) / 0.82
            r_b = 0.054 + 0.044 * (s ** 1.35)
        ring = []
        for k in range(segs):
            a = 2.0 * math.pi * k / segs
            helix = math.sin(a * 4.0 + u * 11.0) * 0.0068 * min(1.0, u * 2.0)
            seam_jag = 0.025 * math.sin(a * 6.0 - 0.4) * max(0.0, 1.0 - u / 0.24)
            p = pos + arm_dir * seam_jag + (ax1 * math.cos(a) + ax2 * math.sin(a)) * (r_b + helix)
            ring.append(bm.verts.new(p))
        rings.append(ring)
    for ri in range(n_st - 1):
        ra, rb = rings[ri], rings[ri + 1]
        for k in range(segs):
            nk = (k + 1) % segs
            bm.faces.new((ra[k], ra[nk], rb[nk], rb[k]))
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])

    # 2. Massive Gnarled Granular Sand Mace-Fist Core
    ret_ball = bmesh.ops.create_icosphere(bm, subdivisions=3, radius=mace_rad)
    for v in ret_ball["verts"]:
        d = v.co.normalized()
        along = d.dot(arm_dir)
        ridge = (
            0.10 * math.sin(d.x * 12.0 + d.z * 10.0)
            + 0.07 * math.cos(d.y * 15.0 - d.x * 9.0)
            + 0.05 * math.sin(along * 12.0 + math.atan2(d.dot(ax2), d.dot(ax1)) * 4.0)
        )
        stretch = 1.12 if along > 0 else 1.00
        v.co = mace_center + d * (mace_rad * (1.0 + ridge) * (1.0 + 0.12 * max(0.0, along)) * stretch)

    # 3. 16 Bold Sculpted Faceted Sand Spikes erupting menacingly around the mace!
    spike_dirs = [(arm_dir, 0.095, 0.034)]
    for ring_ang, n_sp, sp_len, sp_r, phase in (
        (math.radians(44.0),  5, 0.090, 0.032, 0.20),
        (math.radians(88.0),  6, 0.084, 0.030, 0.72),
        (math.radians(126.0), 4, 0.068, 0.025, 0.45),
    ):
        for k in range(n_sp):
            phi = 2.0 * math.pi * k / n_sp + phase
            sdir = (
                arm_dir * math.cos(ring_ang)
                + (ax1 * math.cos(phi) + ax2 * math.sin(phi)) * math.sin(ring_ang)
            ).normalized()
            spike_dirs.append((sdir, sp_len, sp_r))

    for s_idx, (sdir, slen, srad) in enumerate(spike_dirs):
        s_base = mace_center + sdir * (mace_rad * 0.74)
        s_ref = Vector((0, 0, 1)) if abs(sdir.z) < 0.85 else Vector((1, 0, 0))
        s_lat = sdir.cross(s_ref).normalized()
        pts_sp = [
            s_base,
            s_base + sdir * (slen * 0.48) + s_lat * (0.005 * math.sin(s_idx * 1.7)),
            s_base + sdir * slen + s_lat * (0.009 * math.sin(s_idx * 1.7)),
        ]
        _loft_tube(
            bm, pts_sp, [srad, srad * 0.56, 0.003],
            segs=6, cap_start=True, cap_end=True, taper_tip=True,
            flute_amp=0.14, flute_freq=3,
        )

    # 4. Coiling sand plume wrapping up his left forearm into the spiked mace!
    sw_pts = []
    for k in range(9):
        tk = k / 8.0
        ang = -tk * math.pi * 2.2 - 0.3
        bp = neck_start.lerp(mace_center - arm_dir * 0.03, tk)
        rad = 0.049 + 0.042 * tk
        sw_pts.append(bp + (ax1 * math.cos(ang) + ax2 * math.sin(ang)) * rad)
    sw_sm = _catmull_rom(sw_pts, samples_per_seg=3)
    _loft_tube(bm, sw_sm, _interp_list([0.010, 0.018, 0.023, 0.015], len(sw_sm)), segs=7, aspect_x=1.30, aspect_y=0.64, taper_tip=True)

    obj = _make_mesh_obj(name, bm, mat_sand, smooth=True)
    _paint_mesh_vcol(obj, _sand_color_fn)
    return obj


def _build_sandman_vortex_plinth(hero, bones, mat_sand, mat_rock):
    """Build Sandman's sculpted golden desert-sand dune plinth (STRICTLY r <= 0.392 at base, z_base=0.0!)
    with crisp wind-rippled terraced sand dunes & hugging helical cyclone-sand plumes curling cleanly
    UP around his work boots & calves (ZERO awkward arches bridging between his knees!)."""
    plinth_h = 0.058
    radius = 0.376

    # 1. Sculpted Organic Wind-Rippled Desert-Sand Dune Plinth Disc (strictly r <= 0.392!)
    bm_d = bmesh.new()
    segs = 32
    rings_r = [0.0, 0.38, 0.72, 0.92, 1.00]
    bot_outer = []
    top_rings = []

    fL = bones["foot.L"]["head"]
    fR = bones["foot.R"]["head"]

    for ri, rf in enumerate(rings_r):
        if ri == 0:
            top_rings.append([bm_d.verts.new(Vector((0.0, 0.0, plinth_h + 0.005)))])
            continue
        ring = []
        for k in range(segs):
            ang = 2.0 * math.pi * k / segs
            jag = 1.0 + 0.022 * math.sin(ang * 3.0 + 0.4) + 0.014 * math.cos(ang * 5.0 - 0.8)
            r_cur = min(0.388, radius * rf * jag)
            px = math.cos(ang) * r_cur
            py = math.sin(ang) * r_cur
            d_foot = min(math.hypot(px - fL.x, py - fL.y), math.hypot(px - fR.x, py - fR.y))
            foot_flat = max(0.0, min(1.0, (d_foot - 0.085) / 0.11))
            ripple = (0.014 * math.sin(ang * 4.0 + rf * 5.5) + 0.009 * math.cos(ang * 7.0 - 0.6)) * foot_flat * rf
            edge_drop = -0.014 * max(0.0, (rf - 0.82) / 0.18) ** 1.4
            pz = plinth_h + ripple + edge_drop
            ring.append(bm_d.verts.new(Vector((px, py, pz))))
        top_rings.append(ring)

    for k in range(segs):
        ang = 2.0 * math.pi * k / segs
        jag = 1.0 + 0.022 * math.sin(ang * 3.0 + 0.4) + 0.014 * math.cos(ang * 5.0 - 0.8)
        r_b = min(0.392, radius * 1.02 * jag)
        bot_outer.append(bm_d.verts.new(Vector((math.cos(ang) * r_b, math.sin(ang) * r_b, 0.0))))

    c_top = top_rings[0][0]
    for k in range(segs):
        nk = (k + 1) % segs
        bm_d.faces.new((c_top, top_rings[1][k], top_rings[1][nk]))
    for ri in range(1, len(top_rings) - 1):
        ra, rb = top_rings[ri], top_rings[ri + 1]
        for k in range(segs):
            nk = (k + 1) % segs
            bm_d.faces.new((ra[k], rb[k], rb[nk], ra[nk]))
    outer_top = top_rings[-1]
    for k in range(segs):
        nk = (k + 1) % segs
        bm_d.faces.new((bot_outer[k], bot_outer[nk], outer_top[nk], outer_top[k]))
    bm_d.faces.new(list(reversed(bot_outer)))

    dune_obj = _make_mesh_obj("SandmanDunePlinth", bm_d, mat_sand, smooth=True)
    _paint_mesh_vcol(dune_obj, _sand_color_fn)
    hero.add_post_prop(dune_obj)

    # 2. HUGGING CYCLONE SAND-VORTEX MOUNDS & SPIRALING ANKLE/CALF SAND PLUMES!
    #    Every single plume stays tightly coiled around each boot/calf or sweeps cleanly around the outer perimeter
    #    (ZERO awkward arches bridging between his legs, strictly <= 0.392 at base!).
    bm_sw = bmesh.new()
    for side, foot_b, shin_b in (("L", bones["foot.L"], bones["shin.L"]), ("R", bones["foot.R"], bones["shin.R"])):
        ank = foot_b["head"]
        calf_mid = shin_b["head"].lerp(shin_b["tail"], 0.56)
        sgn = 1.0 if side == "L" else -1.0

        # Sculpted sand drift bank enveloping boot heel & ankle smoothly into dune plinth!
        ret_m = bmesh.ops.create_cone(
            bm_sw, cap_ends=True, cap_tris=False, segments=16,
            radius1=0.118, radius2=0.064, depth=0.125,
        )
        for v in ret_m["verts"]:
            ang_v = math.atan2(v.co.y, v.co.x)
            w_mod = 1.0 + 0.18 * math.sin(ang_v * 5.0 + (0.6 if side == "L" else -0.6))
            v.co.x *= w_mod
            v.co.y *= w_mod
            v.co += Vector((ank.x, ank.y, plinth_h + 0.048))
            if v.co.z < plinth_h * 0.45:
                v.co.z = plinth_h * 0.45
            r_xy = math.hypot(v.co.x, v.co.y)
            if r_xy > 0.382:
                v.co.x *= 0.382 / r_xy
                v.co.y *= 0.382 / r_xy

        # Twin sleek spiraling sandstorm ribbons hugging closely UP each boot -> calf!
        for ti, a_off in enumerate((0.4 if side == "L" else 3.5, 3.3 if side == "L" else 0.4)):
            t_pts = []
            for k in range(7):
                tk = k / 6.0
                ang = a_off + sgn * tk * 4.2
                # Hug closely around ankle/calf (0.115 at base -> 0.065 near mid-calf!)
                r_xy = (0.115 - 0.048 * tk) if ti == 0 else (0.098 - 0.036 * tk)
                cx = ank.x * (1.0 - tk * 0.50) + calf_mid.x * (tk * 0.50)
                cy = ank.y * (1.0 - tk * 0.50) + calf_mid.y * (tk * 0.50)
                pz = plinth_h * 0.72 + (0.31 if ti == 0 else 0.22) * (tk ** 0.90)
                px = cx + math.cos(ang) * r_xy
                py = cy + math.sin(ang) * r_xy
                r_tot = math.hypot(px, py)
                if r_tot > 0.370:
                    px *= 0.370 / r_tot
                    py *= 0.370 / r_tot
                t_pts.append(Vector((px, py, pz)))
            sm_pts = _catmull_rom(t_pts, samples_per_seg=4)
            rads = _interp_list([0.032, 0.025, 0.019, 0.012, 0.003], len(sm_pts))
            _loft_tube(
                bm_sw, sm_pts, rads, segs=9, aspect_x=1.40, aspect_y=0.55,
                cap_start=True, cap_end=True, taper_tip=True,
                twist_turns=0.45 * sgn, flute_amp=0.18, flute_freq=4,
                min_z_clamp=plinth_h * 0.35, max_r_low_z=(0.14, 0.388),
            )

    # Outer cyclone sand-crest ribbons swirling cleanly around the outer dune rim (strictly inside r <= 0.388!)
    for a0, a1, z_peak, r_b in (
        ( 0.15,  1.85, 0.24, 0.320),
        ( 2.85,  4.55, 0.22, 0.318),
    ):
        w_pts = []
        for k in range(7):
            tk = k / 6.0
            ang = a0 + (a1 - a0) * tk
            rr = r_b * (1.0 - 0.14 * tk)
            pz = plinth_h * 0.78 + z_peak * (tk ** 0.85)
            w_pts.append(Vector((math.cos(ang) * rr, math.sin(ang) * rr, pz)))
        sm_w = _catmull_rom(w_pts, samples_per_seg=4)
        w_rads = _interp_list([0.038, 0.032, 0.024, 0.015, 0.004], len(sm_w))
        _loft_tube(
            bm_sw, sm_w, w_rads, segs=9, aspect_x=1.45, aspect_y=0.52,
            cap_start=True, cap_end=True, taper_tip=True,
            twist_turns=0.35, flute_amp=0.18, flute_freq=4,
            min_z_clamp=plinth_h * 0.35, max_r_low_z=(0.14, 0.388),
        )

    swirl_obj = _make_mesh_obj("SandmanVortexPlumes", bm_sw, mat_sand, smooth=True)
    # Strictly enforce r <= 0.388 on ALL lower plume vertices so plinth fits 100% inside the dial!
    for v in swirl_obj.data.vertices:
        if v.co.z < 0.16:
            r_xy = math.hypot(v.co.x, v.co.y)
            if r_xy > 0.388:
                v.co.x *= 0.388 / r_xy
                v.co.y *= 0.388 / r_xy
    swirl_obj.data.update()
    _paint_mesh_vcol(swirl_obj, _sand_color_fn)
    hero.add_post_prop(swirl_obj)

    # 3. Rugged desert sandstone outcrops nestled cleanly INSIDE the dune rim (strictly r <= 0.37!)
    rock_specs = [
        (-0.24, -0.17, plinth_h + 0.010, (0.072, 0.052, 0.032), ( 8, -10,  28)),
        ( 0.25,  0.14, plinth_h + 0.012, (0.076, 0.054, 0.036), (-6,   8, -32)),
        (-0.04,  0.26, plinth_h + 0.010, (0.068, 0.048, 0.030), ( 5,   6,  14)),
    ]
    for ri, (rx, ry, rz, dims, rxyz) in enumerate(rock_specs):
        if math.hypot(rx - fL.x, ry - fL.y) < 0.14 or math.hypot(rx - fR.x, ry - fR.y) < 0.14:
            continue
        hero.add_post_prop(add_faceted_box(
            f"SandmanSandstone_{ri}", Vector((rx, ry, rz)), dims, rot_deg(*rxyz), mat_rock, bevel=0.007,
        ))


def build_villain_sandman(models_dir, mobile_dir, audit_dir=None):
    hero = StudioHero(
        archetype="heroic",
        height_mult=1.01,
        hand_styles={"L": "fist", "R": "fist"},
        expression={"brow": 1.0, "jaw_open": 5.4},
    )
    hs = hero.total_scale

    _sculpt_sandman_square_jaw_and_grit(hero)

    # 1. RAZOR-SHARP 1024px UV TEXTURE:
    c_lime    = hex_rgb01("#22a047")
    c_forest  = hex_rgb01("#0f4a22")
    c_khaki   = hex_rgb01("#7c6244")
    c_khaki_d = hex_rgb01("#5a442c")
    c_leather = hex_rgb01("#3b2514")
    c_boot    = hex_rgb01("#6b4c30")
    c_skin    = hex_rgb01("#d9a27e")
    c_skin_s  = hex_rgb01("#b27854")
    c_stubble = hex_rgb01("#8c6148")
    c_lip     = hex_rgb01("#9a564c")
    c_brow    = hex_rgb01("#582a12")
    c_sand    = hex_rgb01("#c48e3b")
    c_sand_d  = hex_rgb01("#8c5e20")

    def paint_sandman(X, Y, Z, NY, FS):
        rgb = np.empty(X.shape + (3,), dtype=np.float32)
        rgb[:] = c_skin
        ax = np.abs(X)

        is_head  = np.isin(FS, list(FS_HEAD_ALL))
        is_uarm  = np.isin(FS, [20, 21])
        is_farm  = np.isin(FS, [11, 12])
        is_hand  = np.isin(FS, list(FS_HAND_L_ALL | FS_HAND_R_ALL))
        is_leg   = np.isin(FS, [13, 14, 15, 16, 23, 24]) | np.isin(FS, list(FS_TOES_L | FS_TOES_R))
        is_torso = (~is_head) & (~is_uarm) & (~is_farm) & (~is_hand) & (~is_leg)

        # --- CLASSIC HORIZONTAL STRIPED T-SHIRT (Torso + Short Sleeves down to Z=1.182!) ---
        collar_z = 1.382 + 0.040 * np.clip(ax / 0.090, 0.0, 1.2) ** 1.7
        in_shirt_torso  = is_torso & (Z >= 0.932) & (Z < collar_z)
        in_shirt_sleeve = is_uarm & (Z >= 1.182)
        in_shirt = in_shirt_torso | in_shirt_sleeve

        stripe_phase = np.mod((Z - 0.942) / 0.058, 1.0)
        is_dark_stripe = stripe_phase < 0.48
        knit_sh = np.clip(0.92 + 0.08 * (-NY), 0.86, 1.04)[..., None]
        rgb[in_shirt & (~is_dark_stripe)] = c_lime * knit_sh[in_shirt & (~is_dark_stripe)]
        rgb[in_shirt & is_dark_stripe]    = c_forest * knit_sh[in_shirt & is_dark_stripe]

        collar_rib = is_torso & (np.abs(Z - (collar_z - 0.008)) < 0.011) & (ax < 0.115)
        sleeve_hem = is_uarm & (Z >= 1.180) & (Z <= 1.202)
        rgb[collar_rib | sleeve_hem] = c_forest

        # --- RUGGED KHAKI WORK PANTS (belt built crisp post-pose so zero dark bleed under belt!) ---
        pants_mask = (is_torso & (Z < 0.938)) | (is_leg & (Z >= 0.250))
        twill = 0.96 + 0.04 * np.sin(X * 180.0 + Z * 180.0)
        rgb[pants_mask] = c_khaki * twill[pants_mask, None]
        fly_seam = is_torso & (Z < 0.894) & (Z > 0.775) & (Y < -0.06) & (ax < 0.006)
        side_seam = is_leg & (Z > 0.25) & (Z < 0.86) & (np.abs(Y + 0.005) < 0.008)
        rgb[fly_seam | side_seam] = c_khaki_d

        rgb[is_leg & (Z < 0.260)] = c_boot

        # --- ORGANIC GRANULAR SAND TRANSITION ON FOREARMS ---
        sand_grain = np.sin(X * 220.0 + Z * 240.0) * np.cos(Y * 210.0 - Z * 190.0)
        sand_line = 1.036 + 0.022 * np.sin(X * 42.0 + Y * 38.0) + 0.012 * sand_grain
        farm_sand = is_farm & (Z < sand_line)
        farm_blend = is_farm & (Z >= sand_line) & (Z < sand_line + 0.048)
        rgb[is_hand | farm_sand] = c_sand * (0.88 + 0.16 * sand_grain[is_hand | farm_sand, None])
        speck_w = np.clip(1.0 - (Z - sand_line) / 0.048, 0.0, 1.0)
        speck_hit = farm_blend & ((sand_grain * 0.5 + 0.5) < speck_w * 0.85)
        rgb[speck_hit] = c_sand_d * 0.65 + c_sand * 0.35

        neck_skin = is_torso & (Z >= collar_z) & (ax < 0.105)
        rgb[neck_skin & (Z < 1.430) & (Y < -0.01)] = c_skin * 0.88 + c_skin_s * 0.12

        # --- FIERCE RUGGED FLINT MARKO FACE ---
        front_h = is_head & (Y < -0.040)
        _paint_comic_face_details(
            rgb, X, Y, Z, NY, FS, c_skin, c_lip, c_brow, front_h,
            dz=0.0, brow_base_z=1.589, brow_arch=0.002, brow_thick=0.0054, brow_tilt=0.0080,
            eyeliner_col=hex_rgb01("#3b2316"),
            cheek_tint=c_skin * 0.84 + c_skin_s * 0.16, lip_blend=0.55,
        )
        # Deep scowling brow furrow & rugged eye-socket shadow
        frown = front_h & (ax < 0.012) & (Z > 1.572) & (Z < 1.600) & (Y < -0.105)
        rgb[frown] = rgb[frown] * 0.64 + c_skin_s * 0.36
        # Smooth Gaussian 5-o'clock tough-guy stubble along square jaw & chin (ZERO hard cheek edge!)
        st_w = (
            np.exp(-(((Z - 1.486) / 0.030) ** 2))
            * np.exp(-((ax / 0.056) ** 2))
            * np.clip((-Y - 0.060) / 0.045, 0.0, 1.0)
            * np.where(front_h & (~(FS == 8)), 1.0, 0.0)
        )
        st_tex = 0.72 + 0.28 * np.sin(X * 480.0) * np.cos(Z * 480.0)
        st_blend = np.clip(st_w * 0.22 * st_tex, 0.0, 0.28)
        rgb[:] = rgb * (1.0 - st_blend[..., None]) + c_stubble * st_blend[..., None]

        # Auburn scalp underpaint under flat-top hair + painted crisp tapered temple sideburns!
        scalp = is_head & (((Z > 1.604) & (Y > -0.132)) | ((Z > 1.535) & (Y > -0.044)))
        sideburn = is_head & (ax > 0.062) & (Z > 1.508) & (Z < 1.576) & (Y > -0.088) & (Y < -0.042)
        rgb[scalp | sideburn] = c_brow

        return rgb

    mat_body = hero.paint_body_uv_texture(
        "villain_sandman", paint_sandman, res=1024,
        roughness=0.78, metallic=0.0, coat=0.0, mobile_mat_type=0,
    )
    hero.paint_eyeballs(sclera_hex="#f2f4f7", iris_hex="#634525", pupil_hex="#090a0d")

    # 2. PBR Materials (Matte-Satin Collectible Finish)
    mat_forest   = make_pbr_mat("SandmanForestTrim", "#0f4a22", metallic=0.0,  roughness=0.80, coat=0.0, specular=0.18, mobile_mat_type=0)
    mat_khaki    = make_pbr_mat("SandmanKhaki",      "#7c6244", metallic=0.0,  roughness=0.84, coat=0.0, specular=0.16, mobile_mat_type=0)
    mat_belt     = make_pbr_mat("SandmanLeather",    "#3d2817", metallic=0.02, roughness=0.70, coat=0.0, specular=0.22, mobile_mat_type=0)
    mat_brass    = make_pbr_mat("SandmanBrass",      "#d4a238", metallic=0.88, roughness=0.28, coat=0.15, mobile_mat_type=1)
    mat_boot     = make_pbr_mat("SandmanWorkBoot",   "#6b4c30", metallic=0.02, roughness=0.76, coat=0.0, specular=0.20, mobile_mat_type=0)
    mat_sole     = make_pbr_mat("SandmanBootSole",   "#261c14", metallic=0.02, roughness=0.86, coat=0.0, specular=0.16, mobile_mat_type=0)
    mat_hair_vc  = make_pbr_mat("SandmanFlatTopMat", "#6e381c", metallic=0.0,  roughness=0.78, coat=0.0, specular=0.18, use_vertex_color=True, mobile_mat_type=0)
    mat_sand     = make_pbr_mat("SandmanGranularSand", "#c48e3b", metallic=0.0, roughness=0.88, coat=0.0, specular=0.12, use_vertex_color=True, mobile_mat_type=0)
    mat_rock     = make_pbr_mat("SandmanSandstone",  "#966f3c", metallic=0.0,  roughness=0.88, coat=0.0, specular=0.14, mobile_mat_type=0)

    # 3. 3D Sculpted Clothing Shells:
    shirt_shell = hero.extract_shell(
        "SandmanStripedShirt",
        lambda rx, ry, rz, fs: (
            ((fs in (1, 19)) and (0.928 <= rz <= 1.380 + 0.040 * min(1.2, abs(rx) / 0.090) ** 1.7))
            or ((fs in (20, 21)) and (rz >= 1.182))
        ),
        mat_body,
        offset=0.0040,
        thickness=0.0065,
        smooth_iters=2,
    )
    hero.extract_shell(
        "SandmanCollarRib",
        lambda rx, ry, rz, fs: (fs == 1) and (abs(rz - (1.374 + 0.040 * min(1.2, abs(rx) / 0.090) ** 1.7)) < 0.015) and (abs(rx) < 0.115),
        mat_forest,
        offset=0.0070,
        thickness=0.0060,
        smooth_iters=2,
    )
    pants_shell = hero.extract_shell(
        "SandmanKhakiPants",
        lambda rx, ry, rz, fs: (
            ((fs in (18, 19)) and (rz <= 0.935))
            or ((fs in (23, 24, 15, 16)) and (0.165 <= rz <= 0.935))
        ),
        mat_khaki,
        offset=0.0080,
        thickness=0.0105,
        cuff_z_band=(0.165, 0.240),
        cuff_flare=0.008,
        smooth_iters=3,
    )
    # Soften rear glute cleft on pants shell so khaki trousers read as rugged canvas work pants (NOT spandex!)
    if pants_shell is not None:
        bm_p = bmesh.new()
        bm_p.from_mesh(pants_shell.data)
        rear_vs = [v for v in bm_p.verts if v.co.y > 0.025 * hs and 0.72 * hs < v.co.z < 0.90 * hs and abs(v.co.x) < 0.11 * hs]
        if rear_vs:
            for _ in range(8):
                bmesh.ops.smooth_vert(bm_p, verts=rear_vs, factor=0.55, use_axis_x=False, use_axis_y=True, use_axis_z=False)
            for v in rear_vs:
                wx = math.exp(-(v.co.x / (0.042 * hs)) ** 2)
                v.co.y += 0.010 * hs * wx
        bm_p.normal_update()
        bm_p.to_mesh(pants_shell.data)
        bm_p.free()
        pants_shell.data.update()

    # Heavy tan-brown work boots merging cleanly into sand!
    hero.build_fitted_boots(
        "SandmanBoots",
        mat_boot,
        top_z=0.255,
        cuff_flare=0.008,
        sole_mat=mat_sole,
    )

    # 4. Signature Sculpted Auburn-Brown Ribbed Flat-Top Hair!
    _build_sandman_flattop_hair(hero, mat_hair_vc)

    # 5. Tuck bare hands slightly inward so skin fingers NEVER poke through sand hammer or mace!
    me_b = hero.body.data
    for side, h_fs in (("L", FS_HAND_L_ALL), ("R", FS_HAND_R_ALL)):
        wr_h, hand_t, _ = hero.get_bone_rest_info(f"hand.{side}")
        hc_in = wr_h.lerp(hand_t, 0.35)
        for vi, v in enumerate(me_b.vertices):
            if hero.vert_fs[vi] & h_fs:
                v.co = v.co.lerp(hc_in, 0.48)
    me_b.update()

    # 6. POWERFUL BRAWLING SMASH STANCE
    plinth_h = 0.058
    pose_angles = {
        "pelvis": (-10, -14,  0),
        "spine":  ( -8, -10,  0),
        "chest":  ( -6, -12,  0),
        "neck":   (  8,  14,  0),
        "head":   ( 10,  22, -2),
    }
    ik_targets = {
        # Compact powerful brawling stance so BOTH heavy work boots rest 100% solidly INSIDE the dune plinth (r <= 0.395)!
        "leg.L": {
            "target": ( 0.172 * hs, -0.148 * hs, 0.08 * hs),
            "pole":   ( 0.30 * hs, -0.68 * hs, 0.48 * hs),
        },
        "leg.R": {
            "target": (-0.172 * hs,  0.140 * hs, 0.08 * hs),
            "pole":   (-0.28 * hs, -0.34 * hs, 0.48 * hs),
        },
        # Right arm sweeps cleanly outward-right so the forearm handle -> MASSIVE T-shaped Sand Sledgehammer pops!
        "arm.R": {
            "target": (-0.50 * hs, -0.14 * hs, 1.06 * hs),
            "pole":   (-0.63 * hs,  0.24 * hs, 1.02 * hs),
            "hand_euler": (0.0, 0.0, 0.0),
        },
        "arm.L": {
            "target": ( 0.36 * hs, -0.34 * hs, 1.24 * hs),
            "pole":   ( 0.56 * hs,  0.14 * hs, 0.96 * hs),
            "hand_euler": (0.0, 0.0, 0.0),
        },
    }
    bones = hero.pose_and_finalize(
        pose_angles=pose_angles,
        target_scale=0.90,
        floor_z=plinth_h,
        pelvis_offset=(0.0, 0.0, -0.15 * hs),
        ik_targets=ik_targets,
        level_feet=("L", "R"),
        hand_twists={"R": -12.0, "L": 14.0},
    )

    _bake_uv_vcol_on_shell(shirt_shell, hero.body_texture_rgb, hero.body_texture_res)
    _recenter_posed_hero_xy(hero, bones, lambda n: "bootfoot" in n.lower())

    # 6B. POST-POSE RAZOR-CLEAN LEATHER WORK BELT + 5 KHAKI BELT LOOPS + BRASS BUCKLE (ZERO back warping!)
    belt_obj, belt_pts, belt_norms, _ = _build_posed_waist_belt(
        "SandmanLeatherBelt", hero, bones, mat_belt,
        z_frac=0.72, width=0.048, thick=0.011, offset=0.004,
    )
    hero.add_post_prop(belt_obj)
    for li in (5, 14, 22, 30, 39):
        bp = belt_pts[li]
        bn = belt_norms[li]
        rot_l = bn.to_track_quat('-Y', 'Z').to_matrix()
        hero.add_post_prop(add_faceted_box(
            f"SandmanBeltLoop_{li}", bp + bn * 0.012,
            (0.013, 0.011, 0.054), rot_l, mat_khaki, bevel=0.002,
        ))
    front_i = min(range(len(belt_pts)), key=lambda i: belt_pts[i].y)
    bf_p = belt_pts[front_i]
    bf_n = belt_norms[front_i]
    rot_b = bf_n.to_track_quat('-Y', 'Z').to_matrix()
    hero.add_post_prop(add_faceted_box(
        "SandmanBrassBuckle", bf_p + bf_n * 0.014,
        (0.062, 0.016, 0.052), rot_b, mat_brass, bevel=0.004,
    ))
    hero.add_post_prop(add_faceted_box(
        "SandmanBuckleInset", bf_p + bf_n * 0.020,
        (0.038, 0.009, 0.030), rot_b, mat_belt, bevel=0.002,
    ))

    # 7. MASSIVE SCULPTED MORPHING SAND WEAPONS!
    hero.add_post_prop(_build_sandman_hammer(
        "SandmanSandHammer",
        bones["farm.R"]["head"],
        bones["farm.R"]["tail"],
        bones["hand.R"]["tail"],
        mat_sand,
    ))
    hero.add_post_prop(_build_sandman_spiked_mace(
        "SandmanSpikedMace",
        bones["farm.L"]["head"],
        bones["farm.L"]["tail"],
        bones["hand.L"]["tail"],
        mat_sand,
    ))

    # 8. SWIRLING DESERT-SAND VORTEX PLINTH (strictly r <= 0.395!)
    _build_sandman_vortex_plinth(hero, bones, mat_sand, mat_rock)

    ground_scene_objects(hero.all_objs, 0.0)
    _log_export_stats("villain_sandman", hero.all_objs)
    export_hero_dual("villain_sandman", hero.all_objs, models_dir, mobile_dir, mobile_target_tris=1900)
    if audit_dir:
        render_hero_verification_sheet(
            "villain_sandman",
            os.path.join(models_dir, "villain_sandman.glb"),
            os.path.join(audit_dir, "villain_sandman_sheet.png"),
            os.path.join(models_dir, "clix_base.glb"),
        )


# ===========================================================================
# 2. HERO MANTIS — Celestial Madonna & Empath (Female Agile)
# ===========================================================================

def _paint_mantis_empath_eyes(hero):
    """Paint Mantis's mesmerizing large soulful dark-emerald empath eyes (iconic wide deep-emerald
    irises with lustrous dark pupils & fresh bright sclera!)."""
    mat = make_pbr_mat("MantisEmpathEyes", "#ffffff", metallic=0.0, roughness=0.08, coat=0.85, mobile_mat_type=0)
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    vc = nt.nodes.new("ShaderNodeVertexColor")
    vc.layer_name = "Col"
    nt.links.new(vc.outputs["Color"], bsdf.inputs["Base Color"])

    sclera     = hex_to_srgb("#eef7f0")
    iris_ring  = hex_to_srgb("#052214")
    iris_mid   = hex_to_srgb("#116e3a")
    iris_glow  = hex_to_srgb("#2ebd66")
    pupil      = hex_to_srgb("#030605")

    for eo in (hero.eye_l, hero.eye_r):
        me = eo.data
        pts = [v.co for v in me.vertices]
        center = sum(pts, Vector()) / len(pts)
        col_attr = me.color_attributes.get("Col") or me.color_attributes.new(name="Col", type='BYTE_COLOR', domain='CORNER')
        for poly in me.polygons:
            for li in poly.loop_indices:
                vi = me.loops[li].vertex_index
                d = (me.vertices[vi].co - center).normalized()
                fwd = -d.y
                if fwd > 0.915:
                    c = pupil
                elif fwd > 0.855:
                    c = iris_glow
                elif fwd > 0.770:
                    c = iris_mid
                elif fwd > 0.715:
                    c = iris_ring
                else:
                    c = sclera
                col_attr.data[li].color = (srgb_to_lin(c[0]), srgb_to_lin(c[1]), srgb_to_lin(c[2]), 1.0)
        me.materials.clear()
        me.materials.append(mat)


def _build_mantis_hair_and_antennae(hero, mat_hair, mat_ant_stem, mat_ant_glow, mat_ant_halo):
    """Build ONE sleek, cohesive, salon-sculpted jet-black flowing hairstyle wrapping seamlessly from her
    center-parted crown over her temples & ears (ZERO bald side gaps, ZERO stiff sausage tubes!), framing
    her cheeks softly and flowing down over her shoulders + twin graceful S-curved glowing antennae!"""
    hb = hero.get_head_bounds()
    hc = hb["center"]
    hw = hb["width"] * 0.5
    hd = hb["depth"] * 0.5
    hh = hb["height"]
    crown_z = hb["max_z"]
    front_y = hb["min_y"]
    back_y = hb["max_y"]
    eye_z = hb["eye_z"]
    dz = hero.z_shift_head
    sc = hero.total_scale

    # Tuck ears subtly inward by ~10% so ears NEVER poke through sleek jet-black hair curtains!
    me_h = hero.body.data
    for vi, v in enumerate(me_h.vertices):
        if hero.vert_fs[vi] & FS_EARS:
            v.co.x *= 0.88
    me_h.update()

    # 1. Full snug jet-black scalp cap covering crown, upper temples & entire rear skull seamlessly!
    hero.extract_shell(
        "MantisHairCap",
        lambda rx, ry, rz, fs: (fs in FS_HEAD_ALL) and (
            ((rz - dz) > 1.608 and ry > -0.106)
            or ((rz - dz) > 1.535 and ry > -0.056)
            or ((rz - dz) > 1.485 and ry > -0.010)
        ),
        mat_hair,
        offset=0.0068,
        thickness=0.012,
        smooth_iters=4,
    )

    # 2. ONE COHESIVE C2-CONTINUOUS SILKY JET-BLACK FLOWING SHOULDER-LENGTH HAIRSTYLE!
    #    Gentle temple framing + airy feathered shoulder sweep (ZERO round hood/wimple outline, ZERO ear poke!)
    bm_h = bmesh.new()
    u_s, v_s = 32, 18
    grid = []
    for iv in range(v_s + 1):
        tv = iv / float(v_s)
        row = []
        z_crest = hh * 0.044 * math.sin(min(1.0, tv * 2.1) * math.pi) * ((1.0 - tv) ** 0.78)
        z_h = (crown_z - hh * 0.022) + z_crest - (hh * 1.44) * (tv ** 1.04)

        # Sweeps smoothly behind shoulders so hair never clips torso
        y_back_sweep = hd * (0.28 * tv + 0.56 * (tv ** 1.50)) + hd * 0.06 * math.sin(tv * math.pi * 1.4)

        # Frame sides/ears softly (1.76 rad = just in front of ears -> open luminous cheekbones, NOT a tight hood!)
        arc_span = 1.76 - 0.14 * (tv ** 1.2)
        # Gentle outward flip & airy shoulder fullness near tv=0.7..1.0 (salon-layered look, NOT inward-curled wimple!)
        rad_x = hw * (0.94 + 0.26 * math.sin(min(1.0, tv * 1.30) * math.pi * 0.5) + 0.30 * (tv ** 1.15))
        rad_y = hd * (0.88 + 0.24 * math.sin(min(1.0, tv * 1.25) * math.pi * 0.5) + 0.24 * (tv ** 1.20))

        for iu in range(u_s + 1):
            tu = (iu / float(u_s)) * 2.0 - 1.0
            tu2 = tu * tu
            ang = tu * arc_span
            dome_drop = -hh * 0.12 * (tu2 ** 1.25) * ((1.0 - tv) ** 1.15)
            front_edge_w = max(0.0, (abs(tu) - 0.65) / 0.35) ** 1.4
            front_short = hh * 0.26 * front_edge_w * (tv ** 1.15)
            shoulder_flare = hw * 0.08 * front_edge_w * (tv ** 1.4)
            wave = hw * 0.048 * math.sin(tu * math.pi * 6.0 + tv * 1.8) * (0.14 + 0.86 * tv)
            hem_v = -hh * 0.20 * (1.0 - tu2) * (tv ** 1.65)

            top_tuck = 0.68 + 0.32 * min(1.0, tv * 3.8)
            sa = math.sin(ang)
            ca = math.cos(ang)
            px = sa * rad_x * top_tuck + (math.copysign(shoulder_flare, tu) if abs(tu) > 0.01 else 0.0)
            py_base = hc.y + ca * rad_y * top_tuck
            py = py_base + y_back_sweep * (1.0 - 0.52 * front_edge_w) + wave
            pz = z_h + dome_drop + front_short + hem_v
            row.append(bm_h.verts.new(Vector((px, py, pz))))
        grid.append(row)

    for iv in range(v_s):
        for iu in range(u_s):
            bm_h.faces.new((grid[iv][iu], grid[iv][iu + 1], grid[iv + 1][iu + 1], grid[iv + 1][iu]))

    # Soft tucked silky temple bangs sweeping gently off center-part into the side curtains (hug skull tightly!)
    for sgn in (-1.0, 1.0):
        b0 = Vector((sgn * hw * 0.14, front_y + hd * 0.42, crown_z - hh * 0.03))
        b1 = Vector((sgn * hw * 0.66, front_y + hd * 0.48, eye_z + hh * 0.22))
        b2 = Vector((sgn * hw * 1.02, hc.y - hd * 0.06,    eye_z + hh * 0.02))
        b3 = Vector((sgn * hw * 1.12, hc.y + hd * 0.18,    hb["min_z"] - hh * 0.06))
        bpts = _catmull_rom([b0, b1, b2, b3], samples_per_seg=4)
        brads = _interp_list([hw * 0.06, hw * 0.11, hw * 0.10, hw * 0.04], len(bpts))
        _loft_tube(bm_h, bpts, brads, segs=7, aspect_x=0.45, aspect_y=1.18, taper_tip=True, up_hint=Vector((0, 1, 0)))

    hair_obj = _make_mesh_obj("MantisSleekHair", bm_h, mat_hair, smooth=True)
    ss = hair_obj.modifiers.new("HairSub", 'SUBSURF')
    ss.levels = 1
    ss.render_levels = 1
    sol = hair_obj.modifiers.new("Solidify", 'SOLIDIFY')
    sol.thickness = 0.011 * sc
    sol.offset = 0.0
    sol.use_rim = True
    sol.use_even_offset = False
    apply_modifiers(hair_obj)
    set_smooth(hair_obj)
    hero.attach_rigid_to_bone(hair_obj, "head")

    # 3. ICONIC TWIN GRACEFUL S-CURVED EMPATH ANTENNAE WITH GLOWING CHARTREUSE-GOLD BULBS!
    fh_pts = [
        v.co for vi, v in enumerate(hero.body.data.vertices)
        if (hero.vert_fs[vi] & FS_HEAD_ALL)
        and abs(v.co.x) < 0.036 * sc
        and (eye_z + 0.028 * sc) < v.co.z < (eye_z + 0.056 * sc)
        and v.co.y < hc.y
    ]
    fh_y = min((p.y for p in fh_pts), default=front_y + 0.012 * sc)
    root_z = eye_z + 0.042 * sc

    for side, sgn in (("L", 1.0), ("R", -1.0)):
        # Delicate organic insectoid S-curve sweeping forward -> arching smoothly up -> graceful outward curl at tip!
        a0 = Vector((sgn * 0.017 * sc, fh_y + 0.010 * sc, root_z - 0.002 * sc))
        a1 = Vector((sgn * 0.022 * sc, fh_y - 0.022 * sc, root_z + 0.028 * sc))
        a2 = Vector((sgn * 0.036 * sc, fh_y - 0.042 * sc, root_z + 0.082 * sc))
        a3 = Vector((sgn * 0.068 * sc, fh_y - 0.032 * sc, root_z + 0.138 * sc))
        a4 = Vector((sgn * 0.104 * sc, fh_y - 0.008 * sc, root_z + 0.158 * sc))

        stem = _build_spline_tube(
            f"MantisAntenna_{side}",
            [a0, a1, a2, a3, a4],
            [0.0056 * sc, 0.0040 * sc, 0.0032 * sc, 0.0028 * sc, 0.0026 * sc],
            mat_ant_stem,
            segs=10,
            samples_per_seg=5,
            taper_tip=False,
        )
        hero.attach_rigid_to_bone(stem, "head")

        tip_dir = (a4 - a3).normalized()
        tip_rot = tip_dir.to_track_quat('Z', 'Y').to_matrix()
        bulb_c = a4 + tip_dir * (0.0080 * sc)
        hero.attach_rigid_to_bone(
            add_sphere_part(
                f"MantisAntBulb_{side}", bulb_c, 0.0110 * sc, mat_ant_glow,
                segs=14, rings=10, scale_vec=(0.80, 0.80, 1.38), rot_mat=tip_rot,
            ),
            "head",
        )
        hero.attach_rigid_to_bone(
            add_sphere_part(
                f"MantisAntHalo_{side}", bulb_c, 0.0175 * sc, mat_ant_halo,
                segs=12, rings=8, scale_vec=(0.86, 0.86, 1.30), rot_mat=tip_rot,
            ),
            "head",
        )


def _build_mantis_botanical_shoulder_trim(hero, mat_gold, mat_emerald):
    """Sculpt deltoid-hugging curved golden & emerald botanical petal shoulder epaulets + sternum lotus
    snapped FLUSH along her collarbone & upper shoulder curve (ZERO sticking-out horizontal wings!)."""
    sc = hero.total_scale
    bm_body = bmesh.new()
    bm_body.from_mesh(hero.body.data)
    bm_body.faces.ensure_lookup_table()
    bvh = BVHTree.FromBMesh(bm_body)

    # 1. Curved Deltoid-Hugging Botanical Leaf-Petal Shoulder Caps (snapped directly onto body surface + Bone-Heat rigged!)
    for side, sgn in (("L", 1.0), ("R", -1.0)):
        bm_g = bmesh.new()
        bm_e = bmesh.new()

        # Clean layered deltoid-hugging golden petal epaulets with nested emerald central leaf (ZERO poking tips!)
        petal_paths = [
            (-0.022 * sc, -0.028 * sc, 0.032 * sc, 0.00, 1.00, True),   # front golden collarbone petal
            ( 0.000 * sc, -0.042 * sc, 0.044 * sc, 0.00, 1.00, True),   # central broad golden deltoid petal
            ( 0.022 * sc, -0.026 * sc, 0.032 * sc, 0.00, 1.00, True),   # rear golden scapula petal
            ( 0.000 * sc, -0.036 * sc, 0.020 * sc, 0.18, 0.84, False),  # nested central emerald leaf nestled strictly inside gold!
        ]
        for y_off, z_drop, p_wid, t_lo, t_hi, is_g in petal_paths:
            pts_c = []
            nrms_c = []
            for k in range(6):
                tk = t_lo + (t_hi - t_lo) * (k / 5.0)
                px = sgn * (0.084 + 0.078 * tk) * sc
                py = (-0.010 * sc + y_off) * (1.0 - 0.15 * tk)
                pz = (1.334 * sc) + z_drop * (tk ** 1.35)
                loc, nrm, _, _ = bvh.find_nearest(Vector((px, py, pz)))
                if loc is not None and nrm is not None:
                    nd = nrm.normalized()
                    pts_c.append(loc + nd * ((0.0055 if is_g else 0.0105) * sc))
                    nrms_c.append(nd)
                else:
                    pts_c.append(Vector((px, py, pz)))
                    nrms_c.append(Vector((sgn * 0.5, 0.0, 0.86)).normalized())

            # Loft a crisp pointed leaf-petal ribbon hugging the snapped shoulder curve!
            target_bm = bm_g if is_g else bm_e
            rows = []
            for k, (pt, nd) in enumerate(zip(pts_c, nrms_c)):
                tk = k / 5.0
                if k == 0:
                    td = (pts_c[1] - pts_c[0]).normalized()
                elif k == 5:
                    td = (pts_c[5] - pts_c[4]).normalized()
                else:
                    td = (pts_c[k + 1] - pts_c[k - 1]).normalized()
                lat = td.cross(nd)
                if lat.length < 1e-4:
                    lat = Vector((0, 1, 0))
                lat.normalize()
                hw_p = p_wid * 0.5 * (math.sin(tk * math.pi) ** 0.65)
                lift = 0.0028 * sc * math.sin(tk * math.pi)
                if k == 0 or k == 5:
                    rows.append([target_bm.verts.new(pt)])
                else:
                    rows.append([
                        target_bm.verts.new(pt - lat * hw_p),
                        target_bm.verts.new(pt + nd * lift),
                        target_bm.verts.new(pt + lat * hw_p),
                    ])
            # Stitch pointed leaf mesh cleanly
            target_bm.faces.new((rows[0][0], rows[1][0], rows[1][1]))
            target_bm.faces.new((rows[0][0], rows[1][1], rows[1][2]))
            for ri in range(1, 4):
                ra, rb = rows[ri], rows[ri + 1]
                target_bm.faces.new((ra[0], rb[0], rb[1], ra[1]))
                target_bm.faces.new((ra[1], rb[1], rb[2], ra[2]))
            target_bm.faces.new((rows[4][0], rows[5][0], rows[4][1]))
            target_bm.faces.new((rows[4][1], rows[5][0], rows[4][2]))

        for lbl, bm_x, mat_x, th in (
            (f"MantisShoulderEpauletGold_{side}", bm_g, mat_gold, 0.0042 * sc),
            (f"MantisShoulderEpauletLeaf_{side}", bm_e, mat_emerald, 0.0038 * sc),
        ):
            ob = _make_mesh_obj(lbl, bm_x, mat_x, smooth=True)
            sol = ob.modifiers.new("Solidify", 'SOLIDIFY')
            sol.thickness = th
            sol.offset = 1.0
            sol.use_even_offset = False
            apply_modifiers(ob)
            set_smooth(ob)
            _copy_body_weights_and_armature(hero, ob, bvh, bm_body)

    # 2. Delicate Sculpted Golden Botanical Lotus Emblem seated flush on upper sternum (`chest`!)
    raw_st = Vector((0.0, -0.140 * sc, 1.210 * sc))
    loc_s, nrm_s, _, _ = bvh.find_nearest(raw_st)
    st_pt = (loc_s + nrm_s.normalized() * (0.007 * sc)) if loc_s is not None else raw_st
    st_n = nrm_s.normalized() if nrm_s is not None else Vector((0.0, -1.0, 0.0))
    bm_em = bmesh.new()
    for ang_d, plen, pwid in ((0, 0.040, 0.020), (-42, 0.034, 0.017), (42, 0.034, 0.017), (180, 0.046, 0.019)):
        rad = math.radians(ang_d)
        fdir = Vector((math.sin(rad), -0.10, math.cos(rad))).normalized()
        _add_leaf_blade(bm_em, st_pt, fdir, st_n, plen * sc, pwid * sc, arch=0.10, fold=0.18)
    emb_obj = _make_mesh_obj("MantisChestLotus", bm_em, mat_gold, smooth=True)
    sol_e = emb_obj.modifiers.new("Solidify", 'SOLIDIFY')
    sol_e.thickness = 0.0042 * sc
    sol_e.offset = 1.0
    sol_e.use_even_offset = False
    apply_modifiers(emb_obj)
    set_smooth(emb_obj)
    hero.attach_rigid_to_bone(emb_obj, "chest")

    bm_body.free()


def _build_mantis_layered_loin_drapes(hero, bones, mat_dark_green, mat_chartreuse, mat_gold):
    """Build Mantis's supple, graceful, ZERO-FLOATING dark-green & gold layered waist sash/loin-drapes AFTER posing:
    - Sleek multi-pleated dark-emerald front & back botanical cloth loin-panels hugging her stride smoothly
    - Crisp flush golden trim borders along each loin-panel edge
    - Conformed layered chartreuse & gold side hip-petal flaps anchored DIRECTLY INSIDE her waist belt (ZERO floating!)
    - Sculpted golden waist lotus clasp."""
    pel_h = bones["pelvis"]["head"]
    pel_t = bones["pelvis"]["tail"]
    pel_m = bones["pelvis"]["matrix"].to_3x3()
    right_v = pel_m @ Vector((1.0, 0.0, 0.0))
    right_v = Vector((right_v.x, right_v.y, 0.0))
    right_v = right_v.normalized() if right_v.length > 1e-4 else Vector((1.0, 0.0, 0.0))
    fwd_v = Vector((right_v.y, -right_v.x, 0.0))
    if fwd_v.y > 0:
        fwd_v = -fwd_v
    fwd_v.normalize()
    back_v = -fwd_v

    waist_c = pel_h.lerp(pel_t, 0.72)
    w_pts = [
        v.co for v in hero.body.data.vertices
        if abs(v.co.z - waist_c.z) < 0.040 and (v.co - waist_c).length < 0.20
    ]
    rx_w = max(0.098, max((abs((p - waist_c).dot(right_v)) for p in w_pts), default=0.108) + 0.003)
    rf_w = max(0.076, max(((p - waist_c).dot(fwd_v) for p in w_pts), default=0.082) + 0.005)
    rb_w = max(0.078, max(((p - waist_c).dot(back_v) for p in w_pts), default=0.084) + 0.005)

    clearance_targets = [
        o for o in hero.all_objs
        if o.type == 'MESH' and (o is hero.body or "boot" in o.name.lower())
    ]

    # 1. Supple, Flowing, Naturally Draped Dark-Emerald Front & Back Cloth Loin-Panels!
    #    Close silky vertical drape hugging her martial-arts stride cleanly in ALL views (ZERO rear wedge gap!)
    for lbl, out_d, r_off, length, top_w, bot_w, side_sway in (
        ("Front", fwd_v,  rf_w, 0.42, 0.120, 0.158,  0.020),
        ("Back",  back_v, rb_w, 0.39, 0.126, 0.172, -0.016),
    ):
        u_segs, v_segs = 14, 18
        bm = bmesh.new()
        w_mid = waist_c + out_d * (r_off - 0.004)
        grid = []
        for iv in range(v_segs + 1):
            tv = iv / float(v_segs)
            leaf_env = 1.0 - 0.62 * max(0.0, (tv - 0.58) / 0.42) ** 1.45
            hw = ((top_w * 0.5) * (1.0 - tv * 0.60) + (bot_w * 0.5) * (tv ** 0.78)) * leaf_env
            z_drop = -length * (tv ** 0.98)
            # Back panel follows her rear thigh curve gently downward (zero sticking-out air wedge in Side view!)
            if lbl == "Front":
                out_curve = 0.005 + 0.020 * (tv ** 1.25) + 0.006 * math.sin(tv * math.pi)
            else:
                out_curve = 0.006 + 0.036 * math.sin(min(1.0, tv * 1.45) * math.pi * 0.55) + 0.018 * (tv ** 1.5)
            sway = side_sway * (tv ** 1.35)
            row = []
            for iu in range(u_segs + 1):
                tu = (iu / float(u_segs)) * 2.0 - 1.0
                hip_wrap = -0.016 * (tu * tu) * ((1.0 - tv) ** 1.35)
                pleat = (0.5 + 0.5 * math.cos(tu * math.pi * 3.0 + tv * 0.8)) * 0.008 * (tv ** 0.80)
                tip_dip = -0.038 * (1.0 - tu * tu) * (tv ** 1.75)
                p = (
                    w_mid
                    + right_v * (tu * hw + sway)
                    + out_d * (out_curve + hip_wrap + pleat)
                    + Vector((0.0, 0.0, z_drop + tip_dip))
                )
                row.append(bm.verts.new(p))
            grid.append(row)

        for iv in range(v_segs):
            for iu in range(u_segs):
                bm.faces.new((grid[iv][iu], grid[iv][iu + 1], grid[iv + 1][iu + 1], grid[iv + 1][iu]))

        panel = _make_mesh_obj(f"MantisLoinDrape_{lbl}", bm, mat_dark_green, smooth=True)
        enforce_body_clearance(
            panel, clearance_targets,
            min_gap=0.007,
            push_bias=out_d + Vector((0.0, 0.0, 0.02)),
            smooth_iters=7,
            pin_top_z=w_mid.z - 0.022,
        )

        # Flush metallic-gold border piping stitched right onto the loin-drape perimeter!
        p_verts = panel.data.vertices
        left_edge  = [p_verts[iv * (u_segs + 1) + 0].co.copy() for iv in range(v_segs + 1)]
        bot_edge   = [p_verts[v_segs * (u_segs + 1) + iu].co.copy() for iu in range(1, u_segs)]
        right_edge = [p_verts[iv * (u_segs + 1) + u_segs].co.copy() for iv in range(v_segs, -1, -1)]
        trim_pts = [p + out_d * 0.0032 for p in (left_edge + bot_edge + right_edge)]
        hero.add_post_prop(_build_spline_tube(
            f"MantisLoinGoldTrim_{lbl}", trim_pts, [0.0046] * len(trim_pts),
            mat_gold, segs=6, samples_per_seg=2, aspect=(1.05, 0.85), taper_tip=False,
        ))

        sol = panel.modifiers.new("Solidify", 'SOLIDIFY')
        sol.thickness = 0.0068
        sol.offset = 1.0
        sol.use_rim = True
        sol.use_even_offset = False
        apply_modifiers(panel)
        set_smooth(panel)
        hero.add_post_prop(panel)

    # 2. CONFORMED MULTI-ROW LAYERED SIDE HIP-PETAL SASHES ROOTED DIRECTLY INSIDE THE WAIST BELT (ZERO FLOATING!)
    for side, sgn in (("L", 1.0), ("R", -1.0)):
        lat_out = right_v * sgn
        # Top edge tucked firmly INSIDE waist sash belt (rx_w - 0.006) so it NEVER detaches!
        hip_root = waist_c + lat_out * (rx_w - 0.004) + Vector((0.0, 0.0, 0.002))
        for p_idx, (fwd_shift, length_p, w_top, w_mid_p, mat_p, th_p) in enumerate((
            ( 0.000, 0.21, 0.088, 0.115, mat_chartreuse, 0.0060),
            ( 0.000, 0.16, 0.048, 0.056, mat_gold,       0.0052),
        )):
            u_p, v_p = 8, 12
            bm_hp = bmesh.new()
            h_grid = []
            for iv in range(v_p + 1):
                tv = iv / float(v_p)
                leaf_t = 1.0 - 0.82 * max(0.0, (tv - 0.45) / 0.55) ** 1.35
                hw = ((w_top * 0.5) * (1.0 - tv * 0.5) + (w_mid_p * 0.5) * (tv ** 0.7)) * leaf_t
                # Hugs gracefully outward over the hip bone curve then hangs naturally down!
                lat_flare = (0.008 if p_idx == 0 else 0.015) + 0.044 * math.sin(min(1.0, tv * 1.15) * math.pi * 0.65)
                z_drop = -length_p * (tv ** 0.96)
                row = []
                for iu in range(u_p + 1):
                    tu = (iu / float(u_p)) * 2.0 - 1.0
                    wrap = -0.014 * (tu * tu) * (1.0 - 0.4 * tv)
                    tip = -0.026 * (1.0 - tu * tu) * (tv ** 1.6)
                    pt = (
                        hip_root
                        + fwd_v * (fwd_shift + tu * hw)
                        + lat_out * (lat_flare + wrap)
                        + Vector((0.0, 0.0, z_drop + tip))
                    )
                    row.append(bm_hp.verts.new(pt))
                h_grid.append(row)
            for iv in range(v_p):
                for iu in range(u_p):
                    bm_hp.faces.new((h_grid[iv][iu], h_grid[iv][iu + 1], h_grid[iv + 1][iu + 1], h_grid[iv + 1][iu]))

            ob_h = _make_mesh_obj(f"MantisHipPetal_{side}_{p_idx}", bm_hp, mat_p, smooth=True)
            enforce_body_clearance(
                ob_h, clearance_targets,
                min_gap=0.008 if p_idx == 0 else 0.014,
                push_bias=lat_out + Vector((0.0, 0.0, 0.03)),
                smooth_iters=5,
                pin_top_z=hip_root.z - 0.026,
            )
            sol_h = ob_h.modifiers.new("Solidify", 'SOLIDIFY')
            sol_h.thickness = th_p
            sol_h.offset = 1.0
            sol_h.use_rim = True
            sol_h.use_even_offset = False
            apply_modifiers(ob_h)
            set_smooth(ob_h)
            hero.add_post_prop(ob_h)

    # 3. Sculpted Golden Waist Lotus Clasp centered flush on front of dark-green sash!
    clasp_c = waist_c + fwd_v * (rf_w + 0.015) + Vector((0.0, 0.0, 0.004))
    bm_cl = bmesh.new()
    for ang_d, clen, cwid in ((0, 0.040, 0.021), (-52, 0.038, 0.019), (52, 0.038, 0.019), (180, 0.048, 0.022)):
        rad = math.radians(ang_d)
        fd = (right_v * math.sin(rad) + Vector((0.0, 0.0, math.cos(rad)))).normalized()
        _add_leaf_blade(bm_cl, clasp_c, fd, fwd_v, clen, cwid, arch=0.08, fold=0.20)
    clasp_obj = _make_mesh_obj("MantisWaistGoldClasp", bm_cl, mat_gold, smooth=True)
    sol_c = clasp_obj.modifiers.new("Solidify", 'SOLIDIFY')
    sol_c.thickness = 0.0052
    sol_c.offset = 1.0
    sol_c.use_even_offset = False
    apply_modifiers(clasp_obj)
    set_smooth(clasp_obj)
    hero.add_post_prop(clasp_obj)


def _build_mantis_empath_fx(hero, bones, palm_local_l, palm_local_r, target_scale, mat_ring, mat_wisp, mat_core):
    """Build ethereal, delicate glowing translucent lime-gold psychic empathy rings & curling lotus-wisps
    floating gracefully around BOTH poised open martial-arts palms (ZERO stiff bar across torso, ZERO face occlusion!)."""
    hl_m = bones["hand.L"]["matrix"]
    hr_m = bones["hand.R"]["matrix"]
    pL = bones["hand.L"]["head"] + (hl_m.to_3x3() @ palm_local_l) * target_scale
    pR = bones["hand.R"]["head"] + (hr_m.to_3x3() @ palm_local_r) * target_scale

    for side, pc, sgn, rot_a, rot_b in (
        ("L", pL,  1.0, rot_deg(62,  18,  26), rot_deg(-38,  44, -20)),
        ("R", pR, -1.0, rot_deg(54, -22, -30), rot_deg(-44, -36,  24)),
    ):
        # Soft luminous translucent empath core hovering right over open palm
        hero.add_post_prop(add_sphere_part(f"MantisEmpathCore_{side}", pc, 0.020, mat_core, segs=12, rings=8))
        # Nested delicate tilted psychic empathy rings!
        hero.add_post_prop(_build_torus_ribbon(
            f"MantisEmpathRingOuter_{side}", pc, 0.070, 0.0072, 0.0036, rot_a, mat_ring, segs=32, arc_frac=0.88, wave_amp=0.004,
        ))
        hero.add_post_prop(_build_torus_ribbon(
            f"MantisEmpathRingInner_{side}", pc, 0.046, 0.0055, 0.0030, rot_b, mat_wisp, segs=28, arc_frac=0.82, wave_amp=0.003,
        ))
        # Twin delicate translucent curling psychic empathy wisps swirling gracefully outward around each palm!
        for wi, (z_off, a_sgn) in enumerate(((0.02, 1.0), (-0.03, -1.0))):
            t_pts = [
                pc + Vector((sgn * 0.032,  0.012, -0.048 + z_off)),
                pc + Vector((sgn * 0.074, -0.026, -0.004 + z_off)),
                pc + Vector((sgn * 0.056, -0.044,  0.048 + z_off)),
                pc + Vector((sgn * 0.016, -0.024,  0.082 + z_off)),
            ]
            hero.add_post_prop(_build_spline_tube(
                f"MantisEmpathWisp_{side}_{wi}", t_pts, [0.0020, 0.0058, 0.0048, 0.0018],
                mat_wisp if wi == 0 else mat_ring, segs=8, samples_per_seg=4,
                aspect=(1.40, 0.50), twist_turns=0.45 * a_sgn,
            ))


def _build_mantis_garden_plinth(hero, bones, mat_stone, mat_stone_dk, mat_moss, mat_moss_hi, mat_fern, mat_blossom):
    """Build Mantis's sculpted mossy cosmic-garden stepping-stone plinth (r <= 0.39, z_base = 0.0):
    terraced carved stone disc (14.0mm vertical step -> ZERO Z-fighting!), plush multi-toned moss
    cushions, delicate botanical fern fronds, and glowing chartreuse-gold cosmic garden lotus blossoms!"""
    plinth_h = 0.056
    base_h = 0.042
    fL = bones["foot.L"]["head"]
    fR = bones["foot.R"]["head"]

    # 1. Sculpted Terraced Ancient Stepping-Stone Plinth (strictly r <= 0.388 <= 0.39, top at z = 0.042!)
    bm_st = bmesh.new()
    segs = 22
    bot_r, top_r = [], []
    for k in range(segs):
        ang = 2.0 * math.pi * k / segs
        stone_w = 1.0 + 0.024 * math.sin(ang * 3.0 + 0.3) + 0.015 * math.cos(ang * 5.0 - 0.4)
        rb = min(0.388, 0.378 * stone_w)
        rt = min(0.368, 0.358 * stone_w)
        bot_r.append(bm_st.verts.new(Vector((math.cos(ang) * rb, math.sin(ang) * rb, 0.0))))
        top_r.append(bm_st.verts.new(Vector((math.cos(ang) * rt, math.sin(ang) * rt, base_h))))
    for k in range(segs):
        nk = (k + 1) % segs
        bm_st.faces.new((bot_r[k], bot_r[nk], top_r[nk], top_r[k]))
    bm_st.faces.new(list(reversed(bot_r)))
    bm_st.faces.new(top_r)
    stone_obj = _make_mesh_obj("MantisGardenStoneBase", bm_st, mat_stone, smooth=False)
    bv = stone_obj.modifiers.new("Bevel", 'BEVEL')
    bv.width = 0.006
    bv.segments = 2
    bv.limit_method = 'ANGLE'
    bv.angle_limit = math.radians(30.0)
    apply_modifiers(stone_obj)
    hero.add_post_prop(stone_obj)

    # Upper carved ancient stepping-stone dais (z = 0.036..0.056 -> 14.0mm above base, exact match with floor_z = 0.056!)
    hero.add_post_prop(add_faceted_cylinder(
        "MantisSteppingSlab", Vector((0.0, 0.0, plinth_h - 0.010)),
        0.308, 0.296, 0.020, None, mat_stone_dk, segs=18, bevel=0.004, smooth=False,
    ))

    # 2. Lush Layered Velvet Emerald & Bright-Moss Cushions around stepping-stone rim (clear of boots!)
    moss_spots = [
        (-0.25, -0.17, 0.059, 0.076, (1.28, 0.94, 0.44), mat_moss),
        (-0.20, -0.22, 0.061, 0.050, (1.15, 0.90, 0.48), mat_moss_hi),
        ( 0.26,  0.14, 0.059, 0.080, (1.22, 0.96, 0.46), mat_moss),
        ( 0.21,  0.20, 0.061, 0.052, (1.12, 0.92, 0.46), mat_moss_hi),
        (-0.08,  0.26, 0.058, 0.070, (1.30, 0.88, 0.42), mat_moss),
        ( 0.23, -0.18, 0.057, 0.066, (1.15, 0.90, 0.42), mat_moss),
        (-0.27,  0.11, 0.058, 0.068, (1.18, 0.88, 0.42), mat_moss_hi),
        ( 0.06, -0.27, 0.056, 0.060, (1.22, 0.85, 0.36), mat_moss),
    ]
    for mi, (mx, my, mz, mrad, msc, mmat) in enumerate(moss_spots):
        if math.hypot(mx - fL.x, my - fL.y) < 0.135 or math.hypot(mx - fR.x, my - fR.y) < 0.135:
            continue
        hero.add_post_prop(add_sphere_part(
            f"MantisMossPad_{mi}", Vector((mx, my, mz)), mrad, mmat,
            segs=12, rings=8, scale_vec=msc,
        ))

    # 3. Sculpted Botanical Garden Fern Sprigs & Glowing Chartreuse-Gold Cosmic Blossoms!
    bm_f = bmesh.new()
    bm_fl = bmesh.new()
    fern_clusters = [
        (-0.25, -0.16, 0.061, -2.5),
        ( 0.26,  0.15, 0.061,  0.5),
        (-0.10,  0.26, 0.059,  1.9),
        ( 0.24, -0.17, 0.059, -0.7),
        (-0.26,  0.10, 0.059,  2.8),
    ]
    for fx, fy, fz, base_ang in fern_clusters:
        if math.hypot(fx - fL.x, fy - fL.y) < 0.14 or math.hypot(fx - fR.x, fy - fR.y) < 0.14:
            continue
        f_orig = Vector((fx, fy, fz))
        for li in range(5):
            a = base_ang + (li - 2.0) * 0.52
            fd = Vector((math.cos(a) * 0.72, math.sin(a) * 0.72, 0.68 - 0.08 * (li % 2))).normalized()
            ud = Vector((-math.cos(a) * 0.35, -math.sin(a) * 0.35, 0.92)).normalized()
            _add_leaf_blade(bm_f, f_orig, fd, ud, 0.092 + 0.016 * (li % 2), 0.034, arch=0.26, fold=0.20)
        bl_c = f_orig + Vector((0.0, 0.0, 0.024))
        for bi in range(5):
            ba = base_ang + bi * (2.0 * math.pi / 5.0)
            bd = Vector((math.cos(ba) * 0.74, math.sin(ba) * 0.74, 0.66)).normalized()
            _add_leaf_blade(bm_fl, bl_c, bd, Vector((0, 0, 1)), 0.034, 0.017, arch=0.22, fold=0.18)

    if len(bm_f.verts) > 0:
        fern_obj = _make_mesh_obj("MantisGardenFerns", bm_f, mat_fern, smooth=True)
        sol_f = fern_obj.modifiers.new("Solidify", 'SOLIDIFY')
        sol_f.thickness = 0.0045
        sol_f.offset = 0.0
        sol_f.use_even_offset = False
        apply_modifiers(fern_obj)
        set_smooth(fern_obj)
        hero.add_post_prop(fern_obj)
    else:
        bm_f.free()

    if len(bm_fl.verts) > 0:
        fl_obj = _make_mesh_obj("MantisGardenBlossoms", bm_fl, mat_blossom, smooth=True)
        sol_bl = fl_obj.modifiers.new("Solidify", 'SOLIDIFY')
        sol_bl.thickness = 0.0038
        sol_bl.offset = 0.0
        sol_bl.use_even_offset = False
        apply_modifiers(fl_obj)
        set_smooth(fl_obj)
        hero.add_post_prop(fl_obj)
    else:
        bm_fl.free()


def build_hero_mantis(models_dir, mobile_dir, audit_dir=None):
    hero = StudioHero(
        archetype="female_agile",
        height_mult=1.00,
        hand_styles={"L": "open", "R": "open"},
        expression={"brow": 0.05},
    )
    hs = hero.total_scale
    dz = hero.z_shift_head  # -0.0435 for female Studio base!

    # 1. RAZOR-SHARP 1024px UV TEXTURE:
    #    - Warm luminous iconic comic light-jade / celadon skin (#c4e2b4) w/ warm soft peach-celadon blush,
    #      sleek natural dark brows, winged jet-black eyeliner, serene confident smile!
    #    - Rich Emerald (#15803d) & Chartreuse-Green (#4ade80) Botanical Warrior Suit w/ Gold Filigree Piping!
    c_skin      = hex_rgb01("#c6e4b2")  # warm vibrant luminous comic light-jade skin
    c_skin_sh   = hex_rgb01("#95bc85")
    c_cheek     = hex_rgb01("#dfb4a4")  # soft warm rosy-peach organic blush
    c_lip       = hex_rgb01("#c45264")  # warm confident rose-berry smile
    c_brow      = hex_rgb01("#101418")
    c_lash      = hex_rgb01("#080a0e")
    c_hair_u    = hex_rgb01("#090b0f")
    c_emerald   = hex_rgb01("#15803d")
    c_forest    = hex_rgb01("#0c4524")
    c_legging   = hex_rgb01("#0c351e")
    c_chart     = hex_rgb01("#4ade80")
    c_gold      = hex_rgb01("#e5b83b")

    def _mantis_bodice_mask(rx, ry, rz, shrink_top=0.0):
        ax = np.abs(rx) if isinstance(rx, np.ndarray) else abs(rx)
        is_front = (ry < -0.015) if isinstance(ry, np.ndarray) else (ry < -0.015)
        if isinstance(rx, np.ndarray):
            front_z = 1.215 + 0.088 * np.clip(ax / 0.115, 0.0, 1.1) ** 1.15 - 0.025 * np.exp(-((ax / 0.032) ** 2))
            back_z  = 1.248 + 0.045 * np.clip(ax / 0.120, 0.0, 1.0)
            top_z = np.where(is_front, front_z, back_z) - shrink_top
        else:
            front_z = 1.215 + 0.088 * min(1.1, ax / 0.115) ** 1.15 - 0.025 * math.exp(-((ax / 0.032) ** 2))
            back_z  = 1.248 + 0.045 * min(1.0, ax / 0.120)
            top_z = (front_z if is_front else back_z) - shrink_top
        return (rz >= 0.855) & (rz <= top_z) & (ax <= 0.168)

    def paint_mantis(X, Y, Z, NY, FS):
        rgb = np.empty(X.shape + (3,), dtype=np.float32)
        rgb[:] = c_skin
        ax = np.abs(X)

        is_head  = np.isin(FS, list(FS_HEAD_ALL))
        is_farm  = np.isin(FS, [11, 12])
        is_leg   = np.isin(FS, [13, 14, 15, 16, 23, 24]) | np.isin(FS, list(FS_TOES_L | FS_TOES_R))
        is_torso = np.isin(FS, [1, 18, 19])

        sh_skin = (~is_head) & (NY > 0.22)
        rgb[sh_skin] = c_skin * 0.84 + c_skin_sh * 0.16

        # --- BOTANICAL EMERALD & CHARTREUSE BODICE ---
        in_bodice = is_torso & _mantis_bodice_mask(X, Y, Z, shrink_top=0.002)
        rgb[in_bodice] = c_emerald

        sin_v = np.maximum(0.0, np.sin(np.clip((Z - 0.88) / 0.36, 0.0, 1.0) * math.pi))
        leaf_w = 0.068 * (sin_v ** 0.72) + 0.012
        chart_front = in_bodice & (Y < -0.02) & (ax < leaf_w)
        chart_back  = in_bodice & (Y > 0.02) & (ax < leaf_w * 0.78)
        rgb[chart_front | chart_back] = c_chart

        side_rib = in_bodice & (ax > 0.072) & (Z < 1.15)
        rgb[side_rib] = c_forest

        gold_leaf_f = in_bodice & (Y < -0.02) & (np.abs(ax - leaf_w) < 0.0072)
        gold_leaf_b = in_bodice & (Y > 0.02) & (np.abs(ax - leaf_w * 0.78) < 0.0068)
        front_top_z = 1.215 + 0.088 * np.clip(ax / 0.115, 0.0, 1.1) ** 1.15 - 0.025 * np.exp(-((ax / 0.032) ** 2))
        gold_neck = in_bodice & (Y < -0.01) & (np.abs(Z - (front_top_z - 0.010)) < 0.0090)
        gold_waist = is_torso & (np.abs(Z - 0.935) < 0.014)
        rgb[gold_leaf_f | gold_leaf_b | gold_neck | gold_waist] = c_gold

        # --- SLEEK DARK-EMERALD MARTIAL LEGGINGS + CHARTREUSE THIGH VINE STRIPE + HIGH BOOTS ---
        pelvis_low = is_torso & (Z < 0.870)
        thigh_leg = is_leg & (Z >= 0.395)
        rgb[pelvis_low | thigh_leg] = c_legging

        vine_x = 0.132 + 0.016 * np.sin(Z * 14.0)
        thigh_chart = np.isin(FS, [23, 24]) & (Z > 0.42) & (Z < 0.82) & (ax > vine_x)
        thigh_gold  = np.isin(FS, [23, 24]) & (Z > 0.42) & (Z < 0.82) & (np.abs(ax - vine_x) < 0.0068)
        rgb[thigh_chart] = c_emerald * 0.55 + c_chart * 0.45
        rgb[thigh_gold] = c_gold

        rgb[is_leg & (Z < 0.405)] = c_emerald

        # Fingerless emerald martial forearm-wrap underpaint
        arm_wrap = is_farm & (Z < 1.032) & (Z > 0.868)
        rgb[arm_wrap] = c_emerald
        wrap_trim = is_farm & ((np.abs(Z - 1.028) < 0.009) | (np.abs(Z - 0.874) < 0.008))
        rgb[wrap_trim] = c_gold

        # --- SERENE EXPRESSIVE EMPATH FACE (female base dz=-0.0435!) ---
        front_h = is_head & (Y < -0.040)
        _paint_comic_face_details(
            rgb, X, Y, Z, NY, FS, c_skin, c_lip, c_brow, front_h,
            dz=dz, brow_base_z=1.590, brow_arch=0.0055, brow_thick=0.0036, brow_tilt=-0.001,
            eyeliner_col=c_lash, cheek_tint=c_cheek, lip_blend=0.86, smile_lift=0.0034,
        )
        # Sleek winged jet-black upper-eyelash eyeliner framing her large expressive emerald eyes!
        lash_arc_z = 1.539 + 0.0034 * np.sin(np.clip((ax - 0.015) / 0.034, 0.0, 1.0) * math.pi)
        lash_wing = front_h & (ax > 0.015) & (ax < 0.054) & (np.abs(Z - lash_arc_z) < 0.0030) & (Y < -0.110)
        rgb[lash_wing] = rgb[lash_wing] * 0.12 + c_lash * 0.88

        # Jet-black scalp underpaint under hair cap
        Zf = Z - dz
        scalp = is_head & (((Zf > 1.608) & (Y > -0.106)) | ((Zf > 1.535) & (Y > -0.056)) | ((Zf > 1.485) & (Y > -0.010)))
        rgb[scalp] = c_hair_u

        return rgb

    mat_body = hero.paint_body_uv_texture(
        "hero_mantis", paint_mantis, res=1024,
        roughness=0.72, metallic=0.0, coat=0.0, mobile_mat_type=0,
    )
    _paint_mantis_empath_eyes(hero)

    # 2. PBR Materials (ZERO white sheen retroreflection so dark emerald drapes stay lush deep emerald 360 deg!)
    mat_hair       = make_pbr_mat("MantisJetHair",      "#090b10", metallic=0.0,  roughness=0.52, coat=0.0,  sheen=0.0, specular=0.22, mobile_mat_type=0)
    mat_ant_stem   = make_pbr_mat("MantisAntStem",      "#357440", metallic=0.0,  roughness=0.66, coat=0.0,  sheen=0.0, specular=0.20, mobile_mat_type=0)
    mat_ant_glow   = make_pbr_mat("MantisAntGlow",      "#bef264", metallic=0.0,  roughness=0.12, emission_hex="#d9f99d", emission_strength=3.8, mobile_mat_type=3)
    mat_ant_halo   = make_pbr_mat("MantisAntHalo",      "#a3e635", metallic=0.0,  roughness=0.18, emission_hex="#bef264", emission_strength=2.2, alpha=0.38, mobile_mat_type=4)

    mat_emerald    = make_pbr_mat("MantisEmerald",      "#15803d", metallic=0.02, roughness=0.68, coat=0.0,  sheen=0.0, specular=0.22, mobile_mat_type=0)
    mat_dark_green = make_pbr_mat("MantisDarkGreen",    "#0b4a23", metallic=0.0,  roughness=0.76, coat=0.0,  sheen=0.0, specular=0.16, mobile_mat_type=0)
    mat_chartreuse = make_pbr_mat("MantisChartreuse",   "#4ade80", metallic=0.0,  roughness=0.70, coat=0.0,  sheen=0.0, specular=0.20, mobile_mat_type=0)
    mat_gold       = make_pbr_mat("MantisBotanicalGold","#e5b83b", metallic=0.90, roughness=0.25, coat=0.22, mobile_mat_type=1)
    mat_sole       = make_pbr_mat("MantisBootSole",     "#0c2918", metallic=0.02, roughness=0.82, coat=0.0,  specular=0.18, mobile_mat_type=0)

    mat_fx_ring    = make_pbr_mat("MantisEmpathRing",   "#a3e635", metallic=0.0,  roughness=0.14, emission_hex="#bef264", emission_strength=2.8, alpha=0.58, mobile_mat_type=4)
    mat_fx_wisp    = make_pbr_mat("MantisEmpathWisp",   "#d9f99d", metallic=0.0,  roughness=0.12, emission_hex="#bef264", emission_strength=3.2, alpha=0.50, mobile_mat_type=4)
    mat_fx_core    = make_pbr_mat("MantisEmpathCore",   "#ecfccb", metallic=0.0,  roughness=0.08, emission_hex="#d9f99d", emission_strength=4.2, alpha=0.70, mobile_mat_type=4)

    mat_stone      = make_pbr_mat("MantisGardenStone",  "#4e5a56", metallic=0.02, roughness=0.84, coat=0.0,  specular=0.18, mobile_mat_type=0)
    mat_stone_dk   = make_pbr_mat("MantisStoneSlab",    "#384340", metallic=0.02, roughness=0.86, coat=0.0,  specular=0.16, mobile_mat_type=0)
    mat_moss       = make_pbr_mat("MantisVelvetMoss",   "#2b7334", metallic=0.0,  roughness=0.90, coat=0.0,  specular=0.12, mobile_mat_type=0)
    mat_moss_hi    = make_pbr_mat("MantisBrightMoss",   "#4d9e3f", metallic=0.0,  roughness=0.88, coat=0.0,  specular=0.12, mobile_mat_type=0)
    mat_fern       = make_pbr_mat("MantisGardenFern",   "#229944", metallic=0.0,  roughness=0.74, coat=0.0,  specular=0.18, mobile_mat_type=0)
    mat_blossom    = make_pbr_mat("MantisCosmicBlossom","#bef264", metallic=0.0,  roughness=0.22, emission_hex="#d9f99d", emission_strength=2.6, mobile_mat_type=3)

    # 3. Silky Cohesive Jet-Black Hair & Twin Graceful S-Curved Glowing Empath Antennae!
    _build_mantis_hair_and_antennae(hero, mat_hair, mat_ant_stem, mat_ant_glow, mat_ant_halo)

    # 4. 3D Botanical Warrior Costume:
    #    - Fitted 3D Emerald & Chartreuse Botanical Bodice Shell reusing UV texture for real garment step!
    bodice_shell = hero.extract_shell(
        "MantisBodiceShell",
        lambda rx, ry, rz, fs: (fs in (1, 18, 19)) and bool(_mantis_bodice_mask(rx, ry, rz)),
        mat_body,
        offset=0.0032,
        thickness=0.0052,
        smooth_iters=3,
    )
    #    - Deltoid-Hugging Curved Golden & Emerald Leaf-Petal Shoulder Epaulets + Sternum Lotus!
    _build_mantis_botanical_shoulder_trim(hero, mat_gold, mat_emerald)

    #    - Sleek Flush-Fitted Emerald-and-Gold Fingerless Martial Arm-Wraps (ZERO loose floating loops!)
    hero.extract_shell(
        "MantisEmeraldArmWraps",
        lambda rx, ry, rz, fs: (fs in (11, 12)) and (0.868 <= rz <= 1.030),
        mat_emerald, offset=0.0040, thickness=0.0060,
        cuff_z_band=(0.996, 1.030), cuff_flare=0.006, smooth_iters=2,
    )
    hero.extract_shell(
        "MantisArmWrapGoldBands",
        lambda rx, ry, rz, fs: (fs in (11, 12)) and (
            (1.015 <= rz <= 1.034)
            or (0.942 <= rz <= 0.958)
            or (0.866 <= rz <= 0.884)
        ),
        mat_gold, offset=0.0082, thickness=0.0048, smooth_iters=2,
    )

    #    - Sleek Emerald-Green Warrior Boots w/ Gold Trim!
    hero.build_fitted_boots(
        "MantisWarriorBoots",
        mat_emerald,
        top_z=0.405,
        cuff_flare=0.013,
        sole_mat=mat_sole,
        trim_mat=mat_gold,
        trim_band=0.022,
    )

    # Save exact REST open-palm channeling centers for BOTH hands BEFORE posing!
    palm_locals = {}
    for side in ("L", "R"):
        hf = hero.get_hand_frame(side)
        p_rest = hf["inner_palm"] + hf["palm_normal"] * (0.048 * hs) + hf["finger_dir"] * (0.018 * hs)
        hh_r, _, hr3 = hero.get_bone_rest_info(f"hand.{side}")
        palm_locals[side] = hr3.inverted() @ (p_rest - hh_r)

    # 5. GRACEFUL POISED MARTIAL-ARTS EMPATH FOCUS STANCE (Balanced kung-fu guard, ZERO stiff T-pose!)
    plinth_h = 0.056
    pose_angles = {
        "pelvis": (-5, -20,  4),
        "spine":  ( 2,  -8, -2),
        "chest":  (-2, -10, -2),
        "neck":   ( 4,  16,  1),
        "head":   ( 4,  20, -3),
    }
    ik_targets = {
        "leg.L": {
            "target": ( 0.14 * hs, -0.22 * hs, 0.08 * hs),
            "pole":   ( 0.24 * hs, -0.74 * hs, 0.48 * hs),
        },
        "leg.R": {
            "target": (-0.17 * hs,  0.19 * hs, 0.08 * hs),
            "pole":   (-0.26 * hs, -0.34 * hs, 0.48 * hs),
        },
        # Poised graceful kung-fu empath focus arms (bent natural elbows, open palms framing center cleanly!)
        "arm.R": {
            "target": (-0.23 * hs, -0.36 * hs, 1.15 * hs),
            "pole":   (-0.46 * hs,  0.08 * hs, 0.94 * hs),
            "hand_euler": (-22.0, 0.0, -10.0),
        },
        "arm.L": {
            "target": ( 0.26 * hs, -0.31 * hs, 0.96 * hs),
            "pole":   ( 0.46 * hs,  0.14 * hs, 0.88 * hs),
            "hand_euler": (-16.0, 0.0, 12.0),
        },
    }
    target_scale = 0.87
    bones = hero.pose_and_finalize(
        pose_angles=pose_angles,
        target_scale=target_scale,
        floor_z=plinth_h,
        pelvis_offset=(0.0, 0.0, -0.14 * hs),
        ik_targets=ik_targets,
        level_feet=("L", "R"),
        hand_twists={"R": -28.0, "L": 24.0},
    )

    _bake_uv_vcol_on_shell(bodice_shell, hero.body_texture_rgb, hero.body_texture_res)
    _recenter_posed_hero_xy(hero, bones, lambda n: "bootfoot" in n.lower())

    # 6A. POST-POSE CRISP LEVEL DARK-GREEN & GOLD WAIST SASH GIRDLE BELT (100% level 360 deg!)
    sash_b, _, _, _ = _build_posed_waist_belt("MantisWaistSashBelt", hero, bones, mat_dark_green, z_frac=0.72, width=0.056, thick=0.010, offset=0.004)
    gold_t, _, _, _ = _build_posed_waist_belt("MantisWaistGoldTop",  hero, bones, mat_gold,       z_frac=0.72, width=0.010, thick=0.012, offset=0.005, z_bias= 0.025)
    gold_b, _, _, _ = _build_posed_waist_belt("MantisWaistGoldBot",  hero, bones, mat_gold,       z_frac=0.72, width=0.010, thick=0.012, offset=0.005, z_bias=-0.025)
    for o_b in (sash_b, gold_t, gold_b):
        hero.add_post_prop(o_b)

    # 6B. SUPPLE LAYERED DARK-GREEN & GOLD WAIST SASH / LOIN-DRAPES (ZERO floating, ZERO clipping!)
    _build_mantis_layered_loin_drapes(hero, bones, mat_dark_green, mat_chartreuse, mat_gold)

    # 7. ETHEREAL GLOWING TRANSLUCENT LIME-GOLD PSYCHIC EMPATHY RINGS & WISPS!
    _build_mantis_empath_fx(
        hero, bones, palm_locals["L"], palm_locals["R"], target_scale,
        mat_fx_ring, mat_fx_wisp, mat_fx_core,
    )

    # 8. SCULPTED MOSSY COSMIC-GARDEN STEPPING-STONE PLINTH (strictly r <= 0.39!)
    _build_mantis_garden_plinth(hero, bones, mat_stone, mat_stone_dk, mat_moss, mat_moss_hi, mat_fern, mat_blossom)

    ground_scene_objects(hero.all_objs, 0.0)
    _log_export_stats("hero_mantis", hero.all_objs)
    export_hero_dual("hero_mantis", hero.all_objs, models_dir, mobile_dir, mobile_target_tris=1900)
    if audit_dir:
        render_hero_verification_sheet(
            "hero_mantis",
            os.path.join(models_dir, "hero_mantis.glb"),
            os.path.join(audit_dir, "hero_mantis_sheet.png"),
            os.path.join(models_dir, "clix_base.glb"),
        )


def main():
    models_dir = os.path.join(_ROOT, "public", "models")
    mobile_dir = os.path.join(_ROOT, "blender", "mobile_meshes")
    audit_dir  = os.path.join(_ROOT, "qa-artifacts", "studio_audit")

    only = None
    for a in sys.argv:
        if a.startswith("--only="):
            only = set(x.strip() for x in a.split("=", 1)[1].split(",") if x.strip())

    tasks = [
        ("villain_sandman", build_villain_sandman),
        ("hero_mantis",     build_hero_mantis),
    ]
    for hid, fn in tasks:
        if only is None or hid in only:
            print(f"[GROUP 13] Building {hid}...")
            fn(models_dir, mobile_dir, audit_dir)
    print("[GROUP 13] DONE!")


if __name__ == "__main__":
    main()
