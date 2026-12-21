"""
HERO-TABLETOP — Studio Heroes Group 11 (Powerhouse Bruisers, Blender 5.2.1):
  1. villain_juggernaut (Brute — Cain Marko: Iconic Smooth Riveted Crimson-Bronze Bullet-Dome Helmet
                         merging smoothly onto Massive Flared Shoulder Collar, Recessed Visor w/
                         Shadowed Fierce Eyes & Gritted Stern Jaw, Smooth Sculpted Armored Chest &
                         Back Harness Plates, Riveted Bicep Bands, Studded Forearm Bracers & Knuckles,
                         Bulky Treaded Armored Boots, Cracked Concrete Impact Crater Plinth)
  2. hero_she_hulk      (Female Heroic w/ Boosted Amazonian Musculature — Jennifer Walters:
                         Vibrant Emerald-Green Skin, Confident Comic Smirk & Lush Emerald Eyes,
                         Silky Swept Voluminous Dark-Forest-Green Flowing Hair w/ Guaranteed Body
                         Clearance, Razor-Sharp White & Royal-Purple Heroic Leotard, Tall Purple
                         Boots w/ White Trim, Fingerless Athletic Gloves, Cracked Metropolitan Plinth)
  3. hero_thing         (Brute — Ben Grimm: Craggy Voronoi Terracotta-Orange Masonry UV + Sculpted
                         Continuous Overhanging Craggy Brow Ridge + ~85 Broad Flat-Topped Interlocking
                         Beveled 3D Rock Plates across Skull, Shoulders, Chest, Back, Forearms, Boulder
                         Fists & Broad 4-Toed Bare Rocky Feet, Classic Cobalt-Blue F4 Trunks, White Belt
                         w/ Sculpted Circular '4' Buckle, Shattered NYC Street Sidewalk Plinth)
"""

import math
import os
import sys
import bpy
import bmesh
import numpy as np
from mathutils import Euler, Matrix, Vector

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
    FS_NOSE,
    FS_SHIN_L,
    FS_SHIN_R,
    FS_THIGH_L,
    FS_THIGH_R,
    FS_TOES_L,
    FS_TOES_R,
    FS_UARM_L,
    FS_UARM_R,
    StudioHero,
    add_sphere_part,
    hex_rgb01,
    render_hero_verification_sheet,
)


# ---------------------------------------------------------------------------
# Shared Clean Sculpting & Geometry Helpers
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


def _build_spline_tube(
    name,
    ctrl_pts,
    ctrl_rads,
    mat,
    segs=10,
    samples_per_seg=4,
    aspect=(1.0, 1.0),
    cap_start=True,
    cap_end=True,
    taper_tip=True,
):
    pts = _catmull_rom(ctrl_pts, samples_per_seg=samples_per_seg)
    rads = _interp_list(ctrl_rads, len(pts))
    bm = bmesh.new()
    rings = []
    prev_ax = None
    for idx, (pt, rad) in enumerate(zip(pts, rads)):
        if idx == 0:
            tdir = (pts[1] - pts[0]).normalized()
        elif idx == len(pts) - 1:
            tdir = (pts[-1] - pts[-2]).normalized()
        else:
            tdir = (pts[idx + 1] - pts[idx - 1]).normalized()
        if tdir.length < 1e-6:
            tdir = Vector((0, 0, 1))
        if prev_ax is None:
            ref = Vector((0, 1, 0)) if abs(tdir.y) < 0.85 else Vector((1, 0, 0))
            ax = ref.cross(tdir).normalized()
        else:
            ax = prev_ax - tdir * prev_ax.dot(tdir)
            if ax.length < 1e-4:
                ref = Vector((0, 1, 0)) if abs(tdir.y) < 0.85 else Vector((1, 0, 0))
                ax = ref.cross(tdir)
            ax.normalize()
        prev_ax = ax
        ay = tdir.cross(ax).normalized()
        ring = []
        for k in range(segs):
            a = 2.0 * math.pi * k / segs
            v = pt + (ax * (math.cos(a) * aspect[0]) + ay * (math.sin(a) * aspect[1])) * rad
            ring.append(bm.verts.new(v))
        rings.append(ring)

    for ri in range(len(rings) - 1):
        ra, rb = rings[ri], rings[ri + 1]
        for k in range(segs):
            nk = (k + 1) % segs
            bm.faces.new((ra[k], ra[nk], rb[nk], rb[k]))
    if cap_start:
        bm.faces.new(list(reversed(rings[0])))
    if cap_end:
        if taper_tip:
            tip_dir = (pts[-1] - pts[-2]).normalized()
            tip_v = bm.verts.new(pts[-1] + tip_dir * max(0.002, rads[-1] * 0.85))
            for k in range(segs):
                nk = (k + 1) % segs
                bm.faces.new((rings[-1][k], rings[-1][nk], tip_v))
        else:
            bm.faces.new(rings[-1])
    return _make_mesh_obj(name, bm, mat, smooth=True)


def _add_diorama_disc(name, radius, height, mat, center_xy=(0.0, 0.0), segs=24, z_base=0.0, bevel=0.008):
    return add_faceted_cylinder(
        name,
        Vector((center_xy[0], center_xy[1], z_base + height * 0.5)),
        radius * 1.02,
        radius,
        height,
        None,
        mat,
        segs=segs,
        bevel=bevel,
        smooth=False,
    )


def _add_fractured_slab_mosaic(prefix, disc_radius, z_bot, z_top, seeds_and_mats, segs=24, half_gap=0.007, bevel=0.0025):
    """Build non-overlapping convex Voronoi-clipped beveled concrete/stone slabs inside disc_radius,
    separated horizontally by 2*half_gap crisp 3D fracture fissures (ZERO inter-slab coplanar overlap!)."""
    def _clip_halfplane(poly, mid_x, mid_y, nx, ny, limit):
        if not poly:
            return []
        out = []
        s = poly[-1]
        sd = (s[0] - mid_x) * nx + (s[1] - mid_y) * ny - limit
        for e in poly:
            ed = (e[0] - mid_x) * nx + (e[1] - mid_y) * ny - limit
            if ed <= 1e-9:
                if sd > 1e-9:
                    t = sd / (sd - ed)
                    out.append((s[0] + t * (e[0] - s[0]), s[1] + t * (e[1] - s[1])))
                out.append(e)
            elif sd <= 1e-9:
                t = sd / (sd - ed)
                out.append((s[0] + t * (e[0] - s[0]), s[1] + t * (e[1] - s[1])))
            s, sd = e, ed
        return out

    base_disc = [
        (math.cos(2.0 * math.pi * k / segs) * disc_radius, math.sin(2.0 * math.pi * k / segs) * disc_radius)
        for k in range(segs)
    ]
    objs = []
    for idx, (sx, sy, smat) in enumerate(seeds_and_mats):
        poly = list(base_disc)
        for jdx, (ox, oy, _) in enumerate(seeds_and_mats):
            if jdx == idx:
                continue
            dx, dy = ox - sx, oy - sy
            dist = math.hypot(dx, dy)
            if dist < 1e-5:
                continue
            nx, ny = dx / dist, dy / dist
            mx, my = 0.5 * (sx + ox), 0.5 * (sy + oy)
            poly = _clip_halfplane(poly, mx, my, nx, ny, -half_gap)
            if len(poly) < 3:
                break
        # Deduplicate near-coincident vertices before extruding
        clean = []
        for p in poly:
            if not clean or math.hypot(p[0] - clean[-1][0], p[1] - clean[-1][1]) > 1e-4:
                clean.append(p)
        if len(clean) >= 2 and math.hypot(clean[0][0] - clean[-1][0], clean[0][1] - clean[-1][1]) <= 1e-4:
            clean.pop()
        if len(clean) < 3:
            continue
        area2 = sum(clean[i][0] * clean[(i + 1) % len(clean)][1] - clean[(i + 1) % len(clean)][0] * clean[i][1] for i in range(len(clean)))
        if area2 < 0.0:
            clean.reverse()
        if abs(area2) * 0.5 < 1e-4:
            continue

        bm = bmesh.new()
        bot_v = [bm.verts.new(Vector((x, y, z_bot))) for x, y in clean]
        top_v = [bm.verts.new(Vector((x, y, z_top))) for x, y in clean]
        n_v = len(clean)
        for i in range(n_v):
            ni = (i + 1) % n_v
            bm.faces.new((bot_v[i], bot_v[ni], top_v[ni], top_v[i]))
        bm.faces.new(list(reversed(bot_v)))
        bm.faces.new(top_v)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        if bevel > 1e-5:
            top_set = set(top_v)
            top_edges = [e for e in bm.edges if (e.verts[0] in top_set and e.verts[1] in top_set)]
            if top_edges:
                bmesh.ops.bevel(bm, geom=top_edges, offset=bevel, segments=2, affect='EDGES', clamp_overlap=True)
        objs.append(_make_mesh_obj(f"{prefix}_{idx}", bm, smat, smooth=False))
    return objs


def _measure_body_fs_bounds(hero, fs_set):
    pts = [
        v.co.copy()
        for vi, v in enumerate(hero.body.data.vertices)
        if (hero.vert_fs[vi] & fs_set)
    ]
    if not pts:
        return {"min": Vector(), "max": Vector(), "center": Vector(), "pts": []}
    mn = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    mx = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    ctr = sum(pts, Vector()) / len(pts)
    return {"min": mn, "max": mx, "center": ctr, "pts": pts}


def _center_posed_hero_xy(hero, bones, foot_obj_filter=None):
    """Shift posed hero objects & bone snapshots horizontally so exact foot-box midpoint sits at (0, 0)."""
    pts = []
    if foot_obj_filter is not None:
        for o in hero.all_objs:
            if o.type == 'MESH' and foot_obj_filter(o.name):
                pts.extend(v.co.copy() for v in o.data.vertices)
    if not pts:
        fb_l = _measure_body_fs_bounds(hero, {FS_FOOT_L_BASE} | FS_TOES_L)
        fb_r = _measure_body_fs_bounds(hero, {FS_FOOT_R_BASE} | FS_TOES_R)
        pts = fb_l["pts"] + fb_r["pts"]
    if pts:
        dx = 0.5 * (min(p.x for p in pts) + max(p.x for p in pts))
        dy = 0.5 * (min(p.y for p in pts) + max(p.y for p in pts))
    else:
        fL = bones["foot.L"]["head"]
        fR = bones["foot.R"]["head"]
        dx, dy = (fL.x + fR.x) * 0.5, (fL.y + fR.y) * 0.5

    shift = Vector((-dx, -dy, 0.0))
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


def _basis_from_normal(n_vec, up_hint=Vector((0, 0, 1))):
    z = Vector(n_vec).normalized()
    h = Vector(up_hint)
    if abs(z.dot(h.normalized())) > 0.95:
        h = Vector((1, 0, 0))
    x = h.cross(z).normalized()
    y = z.cross(x).normalized()
    return Matrix((
        (x.x, y.x, z.x),
        (x.y, y.y, z.y),
        (x.z, y.z, z.z),
    ))


def _log_export_stats(hero_id, objs):
    v_tot = sum(len(o.data.vertices) for o in objs if o.type == 'MESH')
    t_tot = sum(sum(max(1, len(p.vertices) - 2) for p in o.data.polygons) for o in objs if o.type == 'MESH')
    pts = [o.matrix_world @ v.co for o in objs if o.type == 'MESH' for v in o.data.vertices]
    if pts:
        mn_z = min(p.z for p in pts)
        mx_z = max(p.z for p in pts)
        mx_r = max(math.hypot(p.x, p.y) for p in pts)
        base_pts = [p for p in pts if p.z < 0.11]
        base_r = max((math.hypot(p.x, p.y) for p in base_pts), default=0.0)
        print(
            f"[STATS] {hero_id}: GLB={v_tot} verts, {t_tot} tris | "
            f"H={mx_z - mn_z:.3f} (z={mn_z:.3f}..{mx_z:.3f}) | maxR={mx_r:.3f} | baseR={base_r:.3f}"
        )


def _add_rivet(bm, pos, normal, rad, height):
    n = Vector(normal).normalized()
    rot3 = _basis_from_normal(n)
    ret = bmesh.ops.create_uvsphere(bm, u_segments=8, v_segments=5, radius=1.0)
    xf = (
        Matrix.Translation(Vector(pos))
        @ rot3.to_4x4()
        @ Matrix.Diagonal((rad, rad, height, 1.0))
    )
    bmesh.ops.transform(bm, matrix=xf, verts=ret["verts"])


def _paint_custom_eyeballs(hero, sclera_hex, iris_hex, pupil_hex, iris_thresh=0.835, pupil_thresh=0.950):
    """Custom eyeball painting with adjustable iris size for expressive superheroine/comic eyes."""
    mat = make_pbr_mat("HeroEyesCustomVCol", "#ffffff", metallic=0.0, roughness=0.08, coat=0.90, mobile_mat_type=0)
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    vc = nt.nodes.new("ShaderNodeVertexColor")
    vc.layer_name = "Col"
    nt.links.new(vc.outputs["Color"], bsdf.inputs["Base Color"])

    sclera = hex_to_srgb(sclera_hex)
    iris = hex_to_srgb(iris_hex)
    pupil = hex_to_srgb(pupil_hex)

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
                if fwd > pupil_thresh:
                    c = pupil
                elif fwd > iris_thresh:
                    c = iris
                else:
                    c = sclera
                col_attr.data[li].color = (srgb_to_lin(c[0]), srgb_to_lin(c[1]), srgb_to_lin(c[2]), 1.0)
        me.materials.clear()
        me.materials.append(mat)


# ===========================================================================
# 1. VILLAIN JUGGERNAUT — Cain Marko (Brute, Massive Crimson-Bronze Dome!)
# ===========================================================================

def _sculpt_juggernaut_titan_bulk(hero):
    """Give Cain Marko extra massive trapezius, broad barrel chest, heavy deltoids & forearm power."""
    sc = hero.total_scale
    me = hero.body.data
    for vi, v in enumerate(me.vertices):
        rc = hero.rest_coords[vi]
        vfs = hero.vert_fs[vi]
        p = v.co

        if (1 in vfs) and (1.12 < rc.z < 1.44):
            wz = math.exp(-(((rc.z - 1.30) / 0.12) ** 2))
            v.co.x *= (1.0 + 0.08 * wz)
            if rc.y < 0.0:
                v.co.y -= 0.014 * sc * wz
            else:
                v.co.y += 0.012 * sc * wz
            if rc.z > 1.32:
                w_trap = math.exp(-(((rc.z - 1.39) / 0.055) ** 2)) * math.exp(-((abs(rc.x) - 0.10) / 0.09) ** 2)
                v.co.z += 0.022 * sc * w_trap

        if (FS_UARM_L in vfs) or (FS_UARM_R in vfs):
            side = "L" if (FS_UARM_L in vfs) else "R"
            sh, el, _ = hero.get_bone_rest_info(f"uarm.{side}")
            u_vec = el - sh
            L_u = max(1e-5, u_vec.length)
            u_dir = u_vec / L_u
            tu = (p - sh).dot(u_dir) / L_u
            proj = sh + u_dir * (tu * L_u)
            rv = p - proj
            if rv.length > 1e-4 and -0.05 < tu < 0.92:
                w = math.exp(-(((tu - 0.36) / 0.36) ** 2))
                v.co += rv.normalized() * (0.012 * sc * w)

        if (FS_FARM_L in vfs) or (FS_FARM_R in vfs):
            side = "L" if (FS_FARM_L in vfs) else "R"
            el, wr, _ = hero.get_bone_rest_info(f"farm.{side}")
            f_vec = wr - el
            L_f = max(1e-5, f_vec.length)
            f_dir = f_vec / L_f
            tf = (p - el).dot(f_dir) / L_f
            proj = el + f_dir * (tf * L_f)
            rv = p - proj
            if rv.length > 1e-4 and 0.05 < tf < 0.95:
                w = math.exp(-(((tf - 0.48) / 0.38) ** 2))
                v.co += rv.normalized() * (0.011 * sc * w)

        if (vfs & FS_HAND_L_ALL) or (vfs & FS_HAND_R_ALL):
            side = "L" if (vfs & FS_HAND_L_ALL) else "R"
            hh_b, ht_b, _ = hero.get_bone_rest_info(f"hand.{side}")
            hc_m = hh_b.lerp(ht_b, 0.50)
            v.co = hc_m + (v.co - hc_m) * 1.12

        if (FS_THIGH_L in vfs) or (FS_THIGH_R in vfs):
            side = "L" if (FS_THIGH_L in vfs) else "R"
            hp, kn, _ = hero.get_bone_rest_info(f"thigh.{side}")
            t_vec = kn - hp
            L_t = max(1e-5, t_vec.length)
            t_dir = t_vec / L_t
            tt = (p - hp).dot(t_dir) / L_t
            proj = hp + t_dir * (tt * L_t)
            rv = p - proj
            if rv.length > 1e-4 and 0.08 < tt < 0.88:
                w = math.exp(-(((tt - 0.45) / 0.32) ** 2))
                v.co += rv.normalized() * (0.010 * sc * w)

    me.update()
    hero.morphed_coords = [v.co.copy() for v in me.vertices]
    hero.hand_frames = {
        "L": hero._compute_hand_frame("L"),
        "R": hero._compute_hand_frame("R"),
    }


def _refine_juggernaut_gritted_jaw(hero):
    hs = hero.total_scale
    for o in hero.teeth_objs:
        pts = [v.co for v in o.data.vertices]
        if not pts:
            continue
        c = sum(pts, Vector()) / len(pts)
        if "maw" in o.name.lower():
            for v in o.data.vertices:
                rel = v.co - c
                v.co = Vector((c.x + rel.x * 0.85, c.y + 0.017 * hs + rel.y * 0.65, c.z + rel.z * 0.66))
            o.data.update()
        elif "teeth" in o.name.lower():
            for v in o.data.vertices:
                rel = v.co - c
                if rel.z >= 0.0:
                    v.co = Vector((c.x + rel.x * 1.02, c.y + rel.y - 0.0025 * hs, c.z + rel.z - 0.0028 * hs))
                else:
                    v.co = Vector((c.x + rel.x * 1.02, c.y + rel.y - 0.0055 * hs, c.z + rel.z + 0.0044 * hs))
            o.data.update()
            mat_grit = make_pbr_mat(
                "JuggGrittedTeeth", "#f4f0e6", metallic=0.0, roughness=0.20, coat=0.40,
                emission_hex="#ece7d8", emission_strength=0.10, mobile_mat_type=0,
            )
            o.data.materials.clear()
            o.data.materials.append(mat_grit)


def _build_juggernaut_dome_helmet_and_collar(hero, hb, mat_helm, mat_helm_dk, mat_rivet):
    """Build Juggernaut's UNMISTAKABLE broad hemispherical-bullet crimson-bronze dome helmet
    merging seamlessly straight into his massive curved shoulder collar, with a crisp recessed
    arched-rectangular visor opening (ZERO awkward hanging chin-bar!) showing his fierce
    shadowed eyes & gritted stern jaw underneath, plus raised riveted dome & brow seams!"""
    hs = hero.total_scale
    hc = hb["center"]
    hw = hb["width"] * 0.5
    hd = hb["depth"] * 0.5
    eye_z = hb["eye_z"]
    chin_z = hb["min_z"]

    # Clean smooth dome base descending cleanly INTO shoulder collar (ZERO floating gap!)
    dome_rx = hw + 0.058 * hs
    dome_ry = hd + 0.052 * hs
    dome_top_z = hb["max_z"] + 0.048 * hs
    dome_brow_z = eye_z + 0.022 * hs
    dome_bot_z = chin_z - 0.068 * hs  # Extends deeply inside shoulder collar!
    dome_cy = hc.y + 0.005 * hs

    u_segs = 48
    v_segs = 22
    bm_dome = bmesh.new()
    grid = []

    def _dome_point(theta, tv):
        """True wide hemispherical-parabolic bullet dome flaring smoothly down into the collar."""
        ca, sa = math.cos(theta), math.sin(theta)
        if tv <= 0.54:
            # Pure smooth hemispherical dome crown above brow rim!
            phi = (tv / 0.54) * (math.pi * 0.5)
            rad_env = math.sin(phi) ** 0.94
            pz = dome_top_z - (dome_top_z - dome_brow_z) * (1.0 - math.cos(phi))
        else:
            st = (tv - 0.54) / 0.46
            # Continuous smooth outward flare into broad collar base (NO pinched bucket cylinder!)
            rad_env = 1.0 + 0.24 * (st ** 1.35)
            pz = dome_brow_z - (dome_brow_z - dome_bot_z) * st
        px = sa * dome_rx * rad_env
        py = dome_cy - ca * dome_ry * rad_env
        return Vector((px, py, pz))

    for iv in range(v_segs + 1):
        tv = iv / float(v_segs)
        row = []
        for iu in range(u_segs):
            theta = (iu / float(u_segs)) * 2.0 * math.pi
            if theta > math.pi:
                theta -= 2.0 * math.pi
            row.append(bm_dome.verts.new(_dome_point(theta, tv)))
        grid.append(row)

    # Clean arched-rectangular Juggernaut face cutout:
    #   - Wide recessed rectangular brow/eye visor slot (|ang| < 33 deg) right below brow rim
    #   - Clean slightly-tapered cheek guards framing his gritted jaw straight down to the collar
    #     (OPEN at bottom chin->collar edge so ZERO awkward bucket chin-loop floats in front of his neck!)
    for iv in range(v_segs):
        for iu in range(u_segs):
            niu = (iu + 1) % u_segs
            v00, v01 = grid[iv][iu], grid[iv][niu]
            v11, v10 = grid[iv + 1][niu], grid[iv + 1][iu]
            fc = (v00.co + v01.co + v11.co + v10.co) * 0.25

            ang_f = abs(math.atan2(fc.x, -(fc.y - dome_cy)))
            if fc.z <= dome_brow_z - 0.002 * hs:
                # Wider rectangular eye slot at top, sleek smooth taper along cheeks down to chin/collar!
                t_jaw = max(0.0, min(1.0, (dome_brow_z - fc.z) / max(1e-4, dome_brow_z - chin_z)))
                cut_ang = math.radians(31.0 - 7.5 * (t_jaw ** 1.4))
                if ang_f < cut_ang:
                    continue
            bm_dome.faces.new((v00, v01, v11, v10))

    # Closed smooth top dome apex
    apex_v = bm_dome.verts.new(Vector((0.0, dome_cy, dome_top_z + 0.002 * hs)))
    for iu in range(u_segs):
        niu = (iu + 1) % u_segs
        bm_dome.faces.new((apex_v, grid[0][niu], grid[0][iu]))

    loose = [v for v in bm_dome.verts if not v.link_faces]
    if loose:
        bmesh.ops.delete(bm_dome, geom=loose, context='VERTS')

    o_dome = _make_mesh_obj("JuggHelmetDome", bm_dome, mat_helm, smooth=True)
    sol = o_dome.modifiers.new("Solidify", 'SOLIDIFY')
    sol.thickness = 0.022 * hs
    sol.offset = -0.35
    sol.use_rim = True
    sol.use_even_offset = False
    ss = o_dome.modifiers.new("Subsurf", 'SUBSURF')
    ss.levels = 1
    ss.render_levels = 1
    apply_modifiers(o_dome)
    set_smooth(o_dome)
    hero.attach_rigid_to_bone(o_dome, "head")

    # 2. CRISP RAISED BEVELED BROW RIM BAND & CLEAN DOME SEAM RIBS (ZERO jagged vertical bar kinks!)
    bm_trim = bmesh.new()

    def _add_curved_band(pts_3d, width_z, thick_r, close=False):
        n = len(pts_3d)
        rings = []
        for i, p in enumerate(pts_3d):
            if i == 0:
                td = (pts_3d[1] - pts_3d[0]).normalized()
            elif i == n - 1:
                td = (pts_3d[-1] - pts_3d[-2]).normalized()
            else:
                td = (pts_3d[i + 1] - pts_3d[i - 1]).normalized()
            out_r = Vector((p.x, p.y - dome_cy, max(0.0, (p.z - eye_z) * 0.65))).normalized()
            side = td.cross(out_r)
            if side.length < 1e-4:
                side = Vector((0, 0, 1))
            side.normalize()
            hw_b = width_z * 0.5
            ht_b = thick_r * 0.5
            rings.append([
                bm_trim.verts.new(p - side * hw_b - out_r * ht_b),
                bm_trim.verts.new(p + side * hw_b - out_r * ht_b),
                bm_trim.verts.new(p + side * hw_b + out_r * ht_b),
                bm_trim.verts.new(p - side * hw_b + out_r * ht_b),
            ])
        cnt = n if close else (n - 1)
        for i in range(cnt):
            ra = rings[i]
            rb = rings[(i + 1) % n]
            for k in range(4):
                nk = (k + 1) % 4
                bm_trim.faces.new((ra[k], ra[nk], rb[nk], rb[k]))
        if not close:
            bm_trim.faces.new(list(reversed(rings[0])))
            bm_trim.faces.new(rings[-1])

    # Crisp horizontal riveted brow rim band encircling the dome right above his eyes!
    brow_pts = []
    for k in range(36):
        th = (k / 36.0) * 2.0 * math.pi
        p = _dome_point(th, 0.54)
        out_n = Vector((p.x, p.y - dome_cy, 0.0)).normalized()
        brow_pts.append(p + out_n * (0.010 * hs))
    _add_curved_band(brow_pts, 0.019 * hs, 0.011 * hs, close=True)

    # Smooth curved cheek-guard edge rims framing the face opening smoothly straight down into collar!
    for sgn in (-1.0, 1.0):
        side_bar = []
        for k in range(8):
            tk = k / 7.0
            tv = 0.54 + tk * 0.42
            ang_c = math.radians(31.0 - 7.5 * (tk ** 1.4))
            p = _dome_point(sgn * ang_c, tv)
            out_n = Vector((p.x, p.y - dome_cy, 0.0)).normalized()
            side_bar.append(p + out_n * (0.009 * hs))
        _add_curved_band(side_bar, 0.015 * hs, 0.010 * hs, close=False)

    # Clean twin symmetrical dome panel seam ribs + center crown seam rib!
    for seam_ang_deg in (0.0, -40.0, 40.0):
        seam_pts = []
        a_r = math.radians(seam_ang_deg)
        for k in range(17):
            u = (k / 16.0) * 2.0 - 1.0
            tv = abs(u) * 0.54
            th = a_r if u <= 0 else (math.pi - a_r)
            p = _dome_point(th, max(0.02, tv))
            out_n = (p - Vector((0.0, dome_cy, eye_z))).normalized()
            seam_pts.append(p + out_n * (0.009 * hs))
        _add_curved_band(seam_pts, 0.015 * hs, 0.009 * hs, close=False)

    o_trim = _make_mesh_obj("JuggHelmetSeams", bm_trim, mat_helm_dk, smooth=True)
    hero.attach_rigid_to_bone(o_trim, "head")

    # 3. CRISP METALLIC BRONZE RIVETS ALONG BROW RIM, CHEEK GUARDS & DOME SEAMS!
    bm_riv = bmesh.new()
    for k in range(16):
        th = (k / 16.0) * 2.0 * math.pi
        p = _dome_point(th, 0.54)
        out_n = Vector((p.x, p.y - dome_cy, 0.0)).normalized()
        _add_rivet(bm_riv, p + out_n * (0.015 * hs), out_n, 0.0064 * hs, 0.0054 * hs)
    for seam_ang_deg in (0.0, -40.0, 40.0):
        a_r = math.radians(seam_ang_deg)
        for u in (-0.72, -0.36, 0.36, 0.72):
            tv = abs(u) * 0.54
            th = a_r if u <= 0 else (math.pi - a_r)
            p = _dome_point(th, tv)
            out_n = (p - Vector((0.0, dome_cy, eye_z))).normalized()
            _add_rivet(bm_riv, p + out_n * (0.014 * hs), out_n, 0.0058 * hs, 0.0048 * hs)
    for sgn in (-1.0, 1.0):
        for tk in (0.30, 0.65):
            tv = 0.54 + tk * 0.42
            ang_c = math.radians(34.5 - 6.0 * tk)
            p = _dome_point(sgn * ang_c, tv)
            out_n = Vector((p.x, p.y - dome_cy, 0.0)).normalized()
            _add_rivet(bm_riv, p + out_n * (0.013 * hs), out_n, 0.0062 * hs, 0.0052 * hs)

    o_riv = _make_mesh_obj("JuggHelmetRivets", bm_riv, mat_rivet, smooth=True)
    hero.attach_rigid_to_bone(o_riv, "head")

    # 4. MASSIVE CONTINUOUS CURVED SHOULDER-DOME COLLAR PLATE (merges helmet base seamlessly onto shoulders!)
    chest_top_pts = [
        v.co for vi, v in enumerate(hero.body.data.vertices)
        if (1 in hero.vert_fs[vi]) and (1.28 * hs < v.co.z < 1.44 * hs)
    ]
    sh_rx = max((abs(p.x) for p in chest_top_pts), default=0.25 * hs) * 1.06
    sh_front_y = min((p.y for p in chest_top_pts), default=-0.16 * hs)
    sh_back_y  = max((p.y for p in chest_top_pts), default= 0.14 * hs)
    col_cy = (sh_front_y + sh_back_y) * 0.5
    col_ry = (sh_back_y - sh_front_y) * 0.55

    bm_col = bmesh.new()
    cu_segs = 36
    cv_segs = 10
    c_grid = []
    # Top lip rises snugly around cheek-guards & dome base (seamless collar-to-helmet integration!)
    z_col_top = chin_z + 0.012 * hs
    z_col_bot = 1.270 * hs
    rx_in = dome_rx * 1.14
    ry_in = dome_ry * 1.11

    for iv in range(cv_segs + 1):
        tv = iv / float(cv_segs)
        row = []
        rx = rx_in + (sh_rx + 0.044 * hs - rx_in) * (tv ** 0.78)
        ry = ry_in + (col_ry + 0.028 * hs - ry_in) * (tv ** 0.84)
        cy = dome_cy * (1.0 - tv) + col_cy * tv
        for iu in range(cu_segs):
            ang = (iu / float(cu_segs)) * 2.0 * math.pi
            ca, sa = math.cos(ang), math.sin(ang)
            lat_lift  =  0.042 * hs * (sa * sa) * (tv ** 1.05)
            front_dip = -0.042 * hs * max(0.0, ca) * (tv ** 1.15)
            back_dip  = -0.024 * hs * max(0.0, -ca) * (tv ** 1.15)
            pz = z_col_top - (z_col_top - z_col_bot) * (tv ** 1.12) + lat_lift + front_dip + back_dip
            px = sa * rx
            py = cy - ca * ry
            row.append(bm_col.verts.new(Vector((px, py, pz))))
        c_grid.append(row)

    for iv in range(cv_segs):
        for iu in range(cu_segs):
            niu = (iu + 1) % cu_segs
            bm_col.faces.new((c_grid[iv][iu], c_grid[iv][niu], c_grid[iv + 1][niu], c_grid[iv + 1][iu]))

    o_col = _make_mesh_obj("JuggShoulderCollar", bm_col, mat_helm, smooth=True)
    sol_c = o_col.modifiers.new("Solidify", 'SOLIDIFY')
    sol_c.thickness = 0.022 * hs
    sol_c.offset = 1.0
    sol_c.use_rim = True
    sol_c.use_even_offset = False
    apply_modifiers(o_col)
    set_smooth(o_col)
    hero.attach_rigid_to_bone(o_col, "chest")

    # Raised bronze rivets circling the flared shoulder collar rim!
    bm_criv = bmesh.new()
    for k in range(14):
        ang = (k / 14.0) * 2.0 * math.pi
        ca, sa = math.cos(ang), math.sin(ang)
        tv = 0.85
        rx = rx_in + (sh_rx + 0.044 * hs - rx_in) * (tv ** 0.78) + 0.023 * hs
        ry = ry_in + (col_ry + 0.028 * hs - ry_in) * (tv ** 0.84) + 0.023 * hs
        cy = dome_cy * (1.0 - tv) + col_cy * tv
        lat_lift  =  0.042 * hs * (sa * sa) * (tv ** 1.05)
        front_dip = -0.042 * hs * max(0.0, ca) * (tv ** 1.15)
        back_dip  = -0.024 * hs * max(0.0, -ca) * (tv ** 1.15)
        pz = z_col_top - (z_col_top - z_col_bot) * (tv ** 1.12) + lat_lift + front_dip + back_dip + 0.008 * hs
        pt = Vector((sa * rx, cy - ca * ry, pz))
        nrm = Vector((sa, -ca, 0.55)).normalized()
        _add_rivet(bm_criv, pt, nrm, 0.0082 * hs, 0.0068 * hs)
    o_criv = _make_mesh_obj("JuggCollarRivets", bm_criv, mat_rivet, smooth=True)
    hero.attach_rigid_to_bone(o_criv, "chest")


def _build_juggernaut_clean_harness_straps(hero, mat_armor_red, mat_helm_metal, mat_rivet):
    """Build smooth, solid, zero-hole beveled 3D crimson-bronze armored chest/back harness bands
    curving snugly along the morphed torso surface (eliminates patchy extracted-shell back gaps!)."""
    hs = hero.total_scale
    torso_pts = [
        v.co for vi, v in enumerate(hero.body.data.vertices)
        if (hero.vert_fs[vi] & {1, 19}) and (abs(v.co.x) < 0.24 * hs)
    ]

    def _surf_y(x_t, z_t, is_front=True):
        near = [
            p.y for p in torso_pts
            if abs(p.x - x_t) < 0.028 * hs and abs(p.z - z_t) < 0.028 * hs
            and (p.y < 0.0 if is_front else p.y > 0.0)
        ]
        if near:
            return (min(near) - 0.011 * hs) if is_front else (max(near) + 0.011 * hs)
        return (-0.165 * hs) if is_front else (0.145 * hs)

    def _build_flat_armor_strap(sname, pts_3d, width, thick, mat_s, bone_n="chest"):
        pts = _catmull_rom(pts_3d, samples_per_seg=3)
        bm = bmesh.new()
        rings = []
        for idx, p in enumerate(pts):
            if idx == 0:
                td = (pts[1] - pts[0]).normalized()
            elif idx == len(pts) - 1:
                td = (pts[-1] - pts[-2]).normalized()
            else:
                td = (pts[idx + 1] - pts[idx - 1]).normalized()
            out_n = Vector((p.x * 0.45, p.y, 0.0))
            if out_n.length < 1e-4:
                out_n = Vector((0.0, -1.0, 0.0))
            out_n.normalize()
            side = td.cross(out_n).normalized()
            out_n = side.cross(td).normalized()
            hw_s = width * 0.5
            ht_s = thick * 0.5
            rings.append([
                bm.verts.new(p - side * hw_s - out_n * ht_s),
                bm.verts.new(p + side * hw_s - out_n * ht_s),
                bm.verts.new(p + side * hw_s + out_n * ht_s),
                bm.verts.new(p - side * hw_s + out_n * ht_s),
            ])
        for ri in range(len(rings) - 1):
            ra, rb = rings[ri], rings[ri + 1]
            for k in range(4):
                nk = (k + 1) % 4
                bm.faces.new((ra[k], ra[nk], rb[nk], rb[k]))
        bm.faces.new(list(reversed(rings[0])))
        bm.faces.new(rings[-1])
        o = _make_mesh_obj(sname, bm, mat_s, smooth=True)
        hero.attach_rigid_to_bone(o, bone_n)
        return o

    # 1. Twin front & back V-harness straps sweeping smoothly from shoulder collar -> upper waist (flush against chest!)
    for sgn, lbl in ((1.0, "L"), (-1.0, "R")):
        for is_front, flbl in ((True, "F"), (False, "B")):
            s_pts = []
            for k in range(6):
                tk = k / 5.0
                zz = (1.320 - tk * 0.275) * hs
                xx = sgn * (0.165 - tk * 0.105) * hs
                yy = _surf_y(xx, zz, is_front=is_front)
                # Tuck strap ends subtly inward at lower waist so ZERO gap opens when spine flexes forward!
                if not is_front:
                    yy -= (0.012 * hs) * (tk ** 1.6)
                s_pts.append(Vector((xx, yy, zz)))
            _build_flat_armor_strap(f"JuggHarnessStrap_{lbl}_{flbl}", s_pts, 0.058 * hs, 0.018 * hs, mat_armor_red, "chest")

    # 2. Horizontal mid-chest armored cross-band (front & back!) connecting both diagonal straps!
    for is_front, flbl in ((True, "F"), (False, "B")):
        h_pts = []
        for k in range(7):
            u = (k / 6.0) * 2.0 - 1.0
            xx = u * 0.185 * hs
            zz = 1.180 * hs
            yy = _surf_y(xx, zz, is_front=is_front)
            h_pts.append(Vector((xx, yy, zz)))
        _build_flat_armor_strap(f"JuggHarnessBand_{flbl}", h_pts, 0.048 * hs, 0.018 * hs, mat_armor_red, "chest")

    # 3. Central beveled crimson-bronze chest medallion + matching rear armored spine plate + bronze rivets!
    ch_f_y = _surf_y(0.0, 1.180 * hs, is_front=True)
    ch_b_y = _surf_y(0.0, 1.195 * hs, is_front=False)
    o_med_f = add_faceted_cylinder(
        "JuggChestMedallionF", Vector((0.0, ch_f_y - 0.012 * hs, 1.180 * hs)),
        0.072 * hs, 0.062 * hs, 0.024 * hs, rot_deg(90, 0, 0), mat_helm_metal, segs=12, bevel=0.005 * hs,
    )
    o_med_b = add_faceted_cylinder(
        "JuggChestMedallionB", Vector((0.0, ch_b_y + 0.010 * hs, 1.195 * hs)),
        0.074 * hs, 0.064 * hs, 0.024 * hs, rot_deg(90, 0, 0), mat_helm_metal, segs=12, bevel=0.005 * hs,
    )
    hero.attach_rigid_to_bone(o_med_f, "chest")
    hero.attach_rigid_to_bone(o_med_b, "chest")

    bm_riv = bmesh.new()
    for a_deg in (0, 60, 120, 180, 240, 300):
        a = math.radians(a_deg)
        _add_rivet(
            bm_riv,
            Vector((math.cos(a) * 0.048 * hs, ch_f_y - 0.024 * hs, 1.180 * hs + math.sin(a) * 0.048 * hs)),
            Vector((0.0, -1.0, 0.0)), 0.0068 * hs, 0.0058 * hs,
        )
        _add_rivet(
            bm_riv,
            Vector((math.cos(a) * 0.050 * hs, ch_b_y + 0.022 * hs, 1.195 * hs + math.sin(a) * 0.050 * hs)),
            Vector((0.0, 1.0, 0.0)), 0.0068 * hs, 0.0058 * hs,
        )
    # Rivets along front & back diagonal straps
    for sgn in (-1.0, 1.0):
        for tk in (0.28, 0.65):
            zz = (1.320 - tk * 0.340) * hs
            xx = sgn * (0.165 - tk * 0.115) * hs
            yf = _surf_y(xx, zz, is_front=True) - 0.011 * hs
            yb = _surf_y(xx, zz, is_front=False) + 0.011 * hs
            _add_rivet(bm_riv, Vector((xx, yf, zz)), Vector((sgn * 0.2, -1.0, 0.0)), 0.0072 * hs, 0.0060 * hs)
            _add_rivet(bm_riv, Vector((xx, yb, zz)), Vector((sgn * 0.2,  1.0, 0.0)), 0.0072 * hs, 0.0060 * hs)
    hero.attach_rigid_to_bone(_make_mesh_obj("JuggHarnessRivets", bm_riv, mat_rivet, smooth=True), "chest")


def build_villain_juggernaut(models_dir, mobile_dir, audit_dir=None):
    hero = StudioHero(
        archetype="brute",
        height_mult=1.04,
        hand_styles={"L": "fist", "R": "fist"},
        expression={
            "style": "roar",
            "brow": 1.0,
            "jaw_open": 10.0,
            "fang_scale": 1.0,
            "teeth_hex": "#f4f0e6",
            "maw_hex": "#220a0d",
        },
    )
    hs = hero.total_scale

    # 1. Extra unstoppable Cain Marko brute mass + tight clenched gritted-teeth snarl!
    _sculpt_juggernaut_titan_bulk(hero)
    _refine_juggernaut_gritted_jaw(hero)

    hero.shrink_head_for_helmet(amount=0.012, include_face=False, hide_eyes=False)
    hb = hero.get_head_bounds()

    # 2. Razor-Sharp 1024px UV Classic Mahogany-Crimson Juggernaut Suit + Clean Shadowed Face!
    c_crim_suit = hex_rgb01("#7e2220")
    c_crim_hi   = hex_rgb01("#992c27")
    c_crim_dark = hex_rgb01("#4c1513")
    c_skin      = hex_rgb01("#c98a64")
    c_skin_sh   = hex_rgb01("#68371f")
    c_brow      = hex_rgb01("#1e0e08")
    c_lip       = hex_rgb01("#8c4e38")

    def paint_juggernaut(X, Y, Z, NY, FS):
        rgb = np.empty(X.shape + (3,), dtype=np.float32)
        ax = np.abs(X)
        is_head = np.isin(FS, list(FS_HEAD_ALL))
        is_farm = np.isin(FS, [FS_FARM_L, FS_FARM_R])
        is_hand = np.isin(FS, list(FS_HAND_L_ALL | FS_HAND_R_ALL))
        is_torso = (~is_head) & (~np.isin(FS, [FS_UARM_L, FS_UARM_R, FS_FARM_L, FS_FARM_R])) & (~is_hand)

        z_grad = np.clip((Z - 0.35) / 1.15, 0.0, 1.0)
        rib = 0.5 + 0.5 * np.sin(Z * 210.0) * np.cos(X * 140.0)
        rgb[:] = (
            c_crim_suit * (0.86 + 0.14 * z_grad[..., None])
            + c_crim_hi * (0.08 * rib[..., None])
        )

        # Classic darker mahogany-crimson trunks & oblique armor undersuit panels
        trunks = (Z >= 0.67) & (Z <= 0.96) & (ax < 0.23)
        oblique_dark = is_torso & (Z > 0.96) & (Z < 1.24) & (ax > 0.105)
        rgb[trunks | oblique_dark] = c_crim_dark
        rgb[is_farm & (Z < 1.075)] = c_crim_dark
        rgb[is_hand] = c_crim_dark
        rgb[Z < 0.42] = c_crim_dark

        # Clean full front-face skin inside helmet cutout (generous width ax < 0.095 so ZERO cheek seams!)
        rgb[is_head] = c_crim_dark
        front_face = is_head & (Y < -0.025) & (ax < 0.095) & (Z > 1.425) & (Z < 1.620)
        rgb[front_face] = c_skin

        # Smooth organic helmet brow shadow fading softly across upper eyes & nose bridge (ZERO hard step!)
        visor_sh_w = np.clip((Z - 1.552) / 0.036, 0.0, 1.0) * 0.56
        visor_sh_w = np.where(front_face, visor_sh_w, 0.0)
        rgb = rgb * (1.0 - visor_sh_w[..., None]) + c_skin_sh * visor_sh_w[..., None]
        eye_sock = front_face & ((((ax - 0.032) / 0.023) ** 2 + ((Z - 1.576) / 0.014) ** 2) < 1.0)
        rgb[eye_sock] = c_skin * 0.32 + c_skin_sh * 0.68

        # Fierce V-furrowed brows
        brow_z = 1.592 + 0.011 * np.clip((ax - 0.008) / 0.045, 0.0, 1.0)
        brow = front_face & (ax > 0.006) & (ax < 0.056) & (np.abs(Z - brow_z) < 0.0060)
        rgb[brow] = c_brow

        jaw_sh = front_face & (Z < 1.478) & (ax > 0.028)
        rgb[jaw_sh] = rgb[jaw_sh] * 0.76 + c_skin_sh * 0.24
        lips = (FS == 8) & (Y < -0.095)
        rgb[lips] = c_skin * 0.45 + c_lip * 0.55

        return rgb

    hero.paint_body_uv_texture(
        "villain_juggernaut", paint_juggernaut, res=1024,
        roughness=0.72, metallic=0.02, coat=0.0, mobile_mat_type=0,
    )
    hero.paint_eyeballs(sclera_hex="#eef3f8", iris_hex="#334c6b", pupil_hex="#070a10")

    # 3. PBR Materials
    mat_helm_metal = make_pbr_mat("JuggHelmMetal",   "#7c251e", metallic=0.78, roughness=0.30, coat=0.22, mobile_mat_type=1)
    mat_helm_dark  = make_pbr_mat("JuggHelmTrim",    "#541914", metallic=0.80, roughness=0.34, coat=0.18, mobile_mat_type=1)
    mat_rivet      = make_pbr_mat("JuggBronzeRivet", "#b87a42", metallic=0.88, roughness=0.28, coat=0.20, mobile_mat_type=1)
    mat_armor_red  = make_pbr_mat("JuggArmorRed",    "#6e1e1a", metallic=0.68, roughness=0.34, coat=0.18, mobile_mat_type=1)
    mat_boot_crim  = make_pbr_mat("JuggBootCrim",    "#5c1a17", metallic=0.42, roughness=0.44, coat=0.08, mobile_mat_type=1)
    mat_sole_dark  = make_pbr_mat("JuggBootSole",    "#18161a", metallic=0.05, roughness=0.84, coat=0.0,  specular=0.18, mobile_mat_type=0)

    # 4. SIGNATURE SMOOTH RIVETED BULLET-DOME HELMET & MASSIVE CURVED SHOULDER COLLAR!
    _build_juggernaut_dome_helmet_and_collar(hero, hb, mat_helm_metal, mat_helm_dark, mat_rivet)

    # 5. CLEAN SOLID BEVELED ARMORED CHEST & BACK HARNESS STRAPS, BELT, BICEP BANDS & STUDDED BRACERS!
    _build_juggernaut_clean_harness_straps(hero, mat_armor_red, mat_helm_metal, mat_rivet)

    hero.extract_shell(
        "JuggArmoredBelt",
        lambda rx, ry, rz, fs: (0.922 <= rz <= 1.016) and (abs(rx) < 0.24) and (fs in (1, 18, 19)),
        mat_helm_metal, offset=0.011, thickness=0.016, smooth_iters=3,
    )
    pel_pts = [
        v.co for vi, v in enumerate(hero.body.data.vertices)
        if (18 in hero.vert_fs[vi] or 19 in hero.vert_fs[vi]) and (0.92 * hs < v.co.z < 1.02 * hs)
    ]
    pel_min_y = min((p.y for p in pel_pts), default=-0.16 * hs)
    belt_buckle = add_faceted_box(
        "JuggBeltBuckle",
        Vector((0.0, pel_min_y - 0.026 * hs, 0.968 * hs)),
        (0.118 * hs, 0.032 * hs, 0.092 * hs), None, mat_helm_dark, bevel=0.008 * hs,
    )
    hero.attach_rigid_to_bone(belt_buckle, "pelvis")
    belt_stud = add_faceted_cylinder(
        "JuggBeltStud",
        Vector((0.0, pel_min_y - 0.041 * hs, 0.968 * hs)),
        0.028 * hs, 0.024 * hs, 0.012 * hs, rot_deg(90, 0, 0), mat_rivet, segs=12, bevel=0.003 * hs,
    )
    hero.attach_rigid_to_bone(belt_stud, "pelvis")

    # Iconic thick crimson-bronze upper-arm bicep bands + studded forearm gauntlets/bracers!
    hero.extract_shell(
        "JuggBicepBands",
        lambda rx, ry, rz, fs: (fs in (FS_UARM_L, FS_UARM_R)) and (1.175 <= rz <= 1.242),
        mat_helm_metal, offset=0.012, thickness=0.015, smooth_iters=2,
    )
    hero.extract_shell(
        "JuggForearmBracers",
        lambda rx, ry, rz, fs: (fs in (FS_FARM_L, FS_FARM_R)) and (0.875 <= rz <= 1.078),
        mat_helm_metal, offset=0.011, thickness=0.016,
        cuff_z_band=(1.032, 1.078), cuff_flare=0.014, smooth_iters=2,
    )
    hero.extract_shell(
        "JuggWristCuffs",
        lambda rx, ry, rz, fs: (fs in (FS_FARM_L, FS_FARM_R)) and (0.880 <= rz <= 0.922),
        mat_helm_dark, offset=0.018, thickness=0.010, smooth_iters=2,
    )

    for side in ("L", "R"):
        ff = hero.get_forearm_outer_frame(side)
        f_mid = ff["center"]
        f_ax = ff["axis"]
        f_out = ff["out_normal"]
        f_side = ff["side_axis"]
        r_arm = ff["max_out"] + 0.016 * hs
        bm_fr = bmesh.new()
        for t_off in (-0.068 * hs, 0.0, 0.068 * hs):
            for ang_d in (-72, -24, 24, 72, 145, -145):
                ar = math.radians(ang_d)
                nrm = (f_out * math.cos(ar) + f_side * math.sin(ar)).normalized()
                pt = f_mid + f_ax * t_off + nrm * r_arm
                _add_rivet(bm_fr, pt, nrm, 0.0076 * hs, 0.0068 * hs)
        hero.attach_rigid_to_bone(_make_mesh_obj(f"JuggBracerStuds_{side}", bm_fr, mat_rivet, smooth=True), f"farm.{side}")

        # Armored gauntlet dorsal plate + bronze knuckle studs on massive fists!
        hf = hero.get_hand_frame(side)
        dn = hf["dorsal_normal"]
        fd = hf["finger_dir"]
        hb_pt = hf["knuckles"].get("hand_back")
        if hb_pt is not None:
            rot_g = _basis_from_normal(dn, fd)
            o_gp = add_faceted_box(
                f"JuggFistPlate_{side}", hb_pt + dn * (0.006 * hs),
                (0.068 * hs, 0.064 * hs, 0.018 * hs), rot_g, mat_helm_dark, bevel=0.005 * hs,
            )
            hero.attach_rigid_to_bone(o_gp, f"hand.{side}")
        bm_kn = bmesh.new()
        for kname in ("index", "middle", "ring", "pinky"):
            kp = hf["knuckles"].get(kname)
            if kp is not None:
                _add_rivet(bm_kn, kp + dn * (0.008 * hs), dn, 0.0115 * hs, 0.0095 * hs)
        hero.attach_rigid_to_bone(_make_mesh_obj(f"JuggKnuckleStuds_{side}", bm_kn, mat_rivet, smooth=True), f"hand.{side}")

    # 6. BULKY TREADED ARMORED BOOTS + HEAVY KNEE ARMOR PLATES!
    hero.build_fitted_boots(
        "JuggBoots", mat_boot_crim, top_z=0.415, cuff_flare=0.018,
        sole_mat=mat_sole_dark, trim_mat=mat_helm_metal, trim_band=0.030, armor_style=True,
    )
    hero.extract_shell(
        "JuggKneeArmor",
        lambda rx, ry, rz, fs: (fs in (FS_SHIN_L, FS_SHIN_R, FS_THIGH_L, FS_THIGH_R)) and (0.415 <= rz <= 0.508) and (ry < -0.010),
        mat_helm_metal, offset=0.014, thickness=0.014, smooth_iters=2,
    )

    # 7. UNSTOPPABLE FORWARD CHARGING SMASH POSE (Compact planted stance so 100% of boots sit INSIDE r<=0.40 plinth!)
    pose_angles = {
        "pelvis": (-13,  -8, 0),
        "spine":  ( -9,  -8, 0),
        "chest":  ( -7,  -8, 0),
        "neck":   ( 13,   8, 0),
        "head":   ( 15,  14, 0),
    }
    ik_targets = {
        "leg.L": {
            "target": ( 0.114 * hs, -0.032 * hs, 0.08 * hs),
            "pole":   ( 0.420 * hs, -0.720 * hs, 0.46 * hs),
        },
        "leg.R": {
            "target": (-0.114 * hs,  0.056 * hs, 0.08 * hs),
            "pole":   (-0.420 * hs, -0.460 * hs, 0.46 * hs),
        },
        "arm.R": {
            # Massive right battering-ram fist driving powerfully forward-across at an iconic smashing angle!
            "target": (-0.36 * hs, -0.44 * hs, 0.98 * hs),
            "pole":   (-0.76 * hs,  0.14 * hs, 1.02 * hs),
            "hand_euler": (12.0, 0.0, 0.0),
        },
        "arm.L": {
            # Massive left arm coiled back-wide in a ferocious power-smash windup!
            "target": ( 0.44 * hs, -0.14 * hs, 0.96 * hs),
            "pole":   ( 0.78 * hs,  0.34 * hs, 1.04 * hs),
            "hand_euler": (-10.0, 0.0, 0.0),
        },
    }
    bones = hero.pose_and_finalize(
        pose_angles=pose_angles,
        target_scale=0.95,
        floor_z=0.060,
        pelvis_offset=(0.0, 0.0, -0.20 * hs),
        ik_targets=ik_targets,
        level_feet=("L", "R"),
        hand_twists={"R": 16.0, "L": -14.0},
    )
    _center_posed_hero_xy(hero, bones, foot_obj_filter=lambda n: "bootfoot" in n.lower() or "sole_" in n.lower())

    # 8. CRACKED CONCRETE IMPACT CRATER PLINTH (strictly r <= 0.40, ALL boot toes & heels 100% grounded!)
    mat_conc    = make_pbr_mat("JuggConcrete",     "#5c6470", roughness=0.86, coat=0.0, specular=0.18, mobile_mat_type=0)
    mat_conc_dk = make_pbr_mat("JuggConcreteDk",   "#383f4a", roughness=0.90, coat=0.0, specular=0.16, mobile_mat_type=0)
    mat_conc_lt = make_pbr_mat("JuggConcreteLt",   "#737d8c", roughness=0.84, coat=0.0, specular=0.18, mobile_mat_type=0)
    mat_crack   = make_pbr_mat("JuggImpactCrack",  "#181b22", roughness=0.92, coat=0.0, specular=0.14, mobile_mat_type=0)

    crater_r = 0.400
    # Lower sub-crater disc to 0.048 so non-overlapping fractured concrete slabs sit 12mm proud at z=0.060 (=floor_z!)
    hero.add_post_prop(_add_diorama_disc("JuggCraterBase", crater_r, 0.048, mat_conc_dk, segs=22, z_base=0.0, bevel=0.008))

    jugg_slabs = [
        ( 0.21, -0.05, mat_conc),    # Left boot solid concrete slab
        (-0.21,  0.06, mat_conc),    # Right boot solid concrete slab
        (-0.15, -0.25, mat_conc_lt), # Front-SW fractured concrete shard
        ( 0.15,  0.25, mat_conc_lt), # Back-NE fractured concrete shard
    ]
    for slab_o in _add_fractured_slab_mosaic(
        "JuggConcretePlate", 0.386, 0.046, 0.060, jugg_slabs, segs=22, half_gap=0.007, bevel=0.0025,
    ):
        hero.add_post_prop(slab_o)

    # Measure exact posed boot XY boxes so crater slabs NEVER clip boots AND stay inside r <= 0.39!
    boot_l_b = hero.get_posed_mesh_bounds(lambda n: "bootfoot_l" in n.lower() or "sole_l" in n.lower())
    boot_r_b = hero.get_posed_mesh_bounds(lambda n: "bootfoot_r" in n.lower() or "sole_r" in n.lower())

    def _clear_of_boots(px, py, margin=0.065):
        for bb in (boot_l_b, boot_r_b):
            if (bb["min"].x - margin <= px <= bb["max"].x + margin) and (bb["min"].y - margin <= py <= bb["max"].y + margin):
                return False
        return True

    for k in range(8):
        a = k * (math.pi / 4.0) + 0.25
        dist = 0.318
        sx, sy = math.cos(a) * dist, math.sin(a) * dist
        if not _clear_of_boots(sx, sy, margin=0.068):
            continue
        tilt = 28.0 + (k % 3) * 10.0
        slab_rot = Matrix.Rotation(a, 3, 'Z') @ Matrix.Rotation(math.radians(-tilt), 3, 'Y')
        hero.add_post_prop(add_faceted_box(
            f"JuggCraterSlab_{k}",
            Vector((sx, sy, 0.078 + (k % 2) * 0.016)),
            (0.086, 0.080, 0.036),
            slab_rot,
            mat_conc_lt if (k % 2 == 0) else mat_conc,
            bevel=0.005,
        ))

    chunk_specs = [
        ( 0.23,  0.22, 0.098, (0.060, 0.050, 0.044), ( 22, -18,  40)),
        (-0.23, -0.21, 0.094, (0.058, 0.048, 0.040), (-18,  26, -32)),
        ( 0.02,  0.30, 0.088, (0.062, 0.046, 0.038), ( 30,  12,  18)),
        (-0.02, -0.31, 0.084, (0.058, 0.044, 0.036), (-24, -14, -22)),
    ]
    for ci, (cx, cy, cz, dims, rxyz) in enumerate(chunk_specs):
        if not _clear_of_boots(cx, cy, margin=0.060):
            continue
        hero.add_post_prop(add_faceted_box(
            f"JuggRubbleChunk_{ci}", Vector((cx, cy, cz)), dims,
            rot_deg(*rxyz), mat_conc_lt, bevel=0.006,
        ))

    ground_scene_objects(hero.all_objs, 0.0)
    _log_export_stats("villain_juggernaut", hero.all_objs)
    export_hero_dual("villain_juggernaut", hero.all_objs, models_dir, mobile_dir, mobile_target_tris=1950)
    if audit_dir:
        render_hero_verification_sheet(
            "villain_juggernaut",
            os.path.join(models_dir, "villain_juggernaut.glb"),
            os.path.join(audit_dir, "villain_juggernaut_sheet.png"),
            os.path.join(models_dir, "clix_base.glb"),
        )


# ===========================================================================
# 2. HERO SHE-HULK — Jennifer Walters (Amazonian Female Heroic!)
# ===========================================================================

def _sculpt_she_hulk_amazonian_physique_and_smirk(hero):
    """Boost female_heroic into a tall, powerfully sculpted Amazonian gamma superheroine
    with natural defined muscles and Jennifer Walters' confident heroic smirk!"""
    sc = hero.total_scale
    dz = hero.z_shift_head
    me = hero.body.data

    for vi, v in enumerate(me.vertices):
        rc = hero.rest_coords[vi]
        vfs = hero.vert_fs[vi]
        p = v.co

        if (1 in vfs) and (1.10 < rc.z < 1.38):
            wz = math.exp(-(((rc.z - 1.27) / 0.10) ** 2))
            v.co.x *= (1.0 + 0.065 * wz)

        if (FS_UARM_L in vfs) or (FS_UARM_R in vfs):
            side = "L" if (FS_UARM_L in vfs) else "R"
            sh, el, _ = hero.get_bone_rest_info(f"uarm.{side}")
            u_vec = el - sh
            L_u = max(1e-5, u_vec.length)
            u_dir = u_vec / L_u
            tu = (p - sh).dot(u_dir) / L_u
            proj = sh + u_dir * (tu * L_u)
            rv = p - proj
            if rv.length > 1e-4 and -0.05 < tu < 0.92:
                w_delt = math.exp(-(((tu - 0.12) / 0.18) ** 2))
                w_bic  = math.exp(-(((tu - 0.52) / 0.25) ** 2))
                v.co += rv.normalized() * (0.0080 * sc * w_delt + 0.0072 * sc * w_bic)

        if (FS_FARM_L in vfs) or (FS_FARM_R in vfs):
            side = "L" if (FS_FARM_L in vfs) else "R"
            el, wr, _ = hero.get_bone_rest_info(f"farm.{side}")
            f_vec = wr - el
            L_f = max(1e-5, f_vec.length)
            f_dir = f_vec / L_f
            tf = (p - el).dot(f_dir) / L_f
            proj = el + f_dir * (tf * L_f)
            rv = p - proj
            if rv.length > 1e-4 and 0.04 < tf < 0.88:
                w_fa = math.exp(-(((tf - 0.34) / 0.28) ** 2))
                v.co += rv.normalized() * (0.0055 * sc * w_fa)

        if (FS_THIGH_L in vfs) or (FS_THIGH_R in vfs):
            side = "L" if (FS_THIGH_L in vfs) else "R"
            hp, kn, _ = hero.get_bone_rest_info(f"thigh.{side}")
            t_vec = kn - hp
            L_t = max(1e-5, t_vec.length)
            t_dir = t_vec / L_t
            tt = (p - hp).dot(t_dir) / L_t
            proj = hp + t_dir * (tt * L_t)
            rv = p - proj
            if rv.length > 1e-4 and 0.06 < tt < 0.90:
                w_th = math.exp(-(((tt - 0.44) / 0.30) ** 2))
                v.co += rv.normalized() * (0.0075 * sc * w_th)

        if (FS_SHIN_L in vfs) or (FS_SHIN_R in vfs):
            side = "L" if (FS_SHIN_L in vfs) else "R"
            kn, an, _ = hero.get_bone_rest_info(f"shin.{side}")
            s_vec = an - kn
            L_s = max(1e-5, s_vec.length)
            s_dir = s_vec / L_s
            ts = (p - kn).dot(s_dir) / L_s
            proj = kn + s_dir * (ts * L_s)
            rv = p - proj
            if rv.length > 1e-4 and 0.10 < ts < 0.72:
                w_cf = math.exp(-(((ts - 0.34) / 0.20) ** 2))
                v.co += rv.normalized() * (0.0054 * sc * w_cf)

        # Confident heroic smirk on female Studio mouth corners!
        if (vfs & FS_HEAD_ALL) and rc.y < -0.105:
            zf = rc.z - dz
            if 1.490 < zf < 1.524 and 0.012 < abs(rc.x) < 0.036:
                w_m = math.exp(-(((abs(rc.x) - 0.025) / 0.010) ** 2)) * math.exp(-(((zf - 1.506) / 0.010) ** 2))
                asym = 1.25 if rc.x > 0 else 0.85
                v.co.z += 0.0032 * sc * w_m * asym
                v.co.y += 0.0020 * sc * w_m * asym

    me.update()
    hero.morphed_coords = [v.co.copy() for v in me.vertices]
    hero.hand_frames = {
        "L": hero._compute_hand_frame("L"),
        "R": hero._compute_hand_frame("R"),
    }


def _build_she_hulk_flowing_hair(hero, mat_hair):
    """Build ONE lush, cohesive, silky rounded-dome S-wave dark-forest-green superheroine mane:
    - Sleek rounded crown cap & continuous side-part forehead hairline (ZERO two-horn lumps!)
    - Wide billowing S-wave flowing hair curtain sweeping gracefully over her upper back & behind shoulders
    - Soft sculpted integrated side waves framing cheeks cleanly (ZERO hanging clay sausages!)
    Returns the main flowing hair curtain object so we can enforce guaranteed post-pose back/shoulder clearance!"""
    hs = hero.total_scale
    dz = hero.z_shift_head
    hb = hero.get_head_bounds()
    hc = hb["center"]
    hw = hb["width"] * 0.5
    hd = hb["depth"] * 0.5
    hh = hb["height"]
    crown_z = hb["max_z"]
    brow_z = hb["eye_z"] + hh * 0.14
    front_y = hb["min_y"]

    # 1. Snug silk-smooth cranial hair cap hugging upper skull, temples & nape cleanly above forehead
    hero.extract_shell(
        "SheHulkHairCap",
        lambda rx, ry, rz, fs: (fs in FS_HEAD_ALL) and (
            ((rz - dz) > 1.612 and ry > -0.112)
            or ((rz - dz) > 1.548 and ry > -0.038)
            or ((rz - dz) > 1.492 and ry > 0.010)
        ),
        mat_hair, offset=0.0050, thickness=0.0115, smooth_iters=4,
    )

    # 2. ONE COHESIVE LUSH VOLUMINOUS S-WAVE FLOWING MANE CURTAIN (rounded dome -> wide wavy mid-back waterfall!)
    bm = bmesh.new()
    u_s, v_s = 28, 22
    hgrid = []
    for iv in range(v_s + 1):
        tv = iv / float(v_s)
        row = []
        # Silky rounded cranial crown (tv=0..0.24) transitioning smoothly into wide billowing waterfall (tv=0.24..1.0)!
        if tv < 0.24:
            st = tv / 0.24
            z_h = (crown_z + 0.006 * hs) - (hh * 0.34) * (st ** 1.25)
            dome_w = 0.48 + 0.72 * math.sin(st * math.pi * 0.5)
        else:
            st = (tv - 0.24) / 0.76
            z_h = (crown_z + 0.006 * hs - hh * 0.34) - (hh * 1.88) * (st ** 0.98)
            # Lush, glamorous Jennifer Walters wavy hair flaring over shoulders & tapering gracefully across mid-back!
            dome_w = 1.20 + 0.36 * math.sin(st * math.pi * 0.78) + 0.24 * (st ** 1.10)

        # Generous rear clearance sweeping cleanly behind upper back & both shoulder blades (even under -15 deg head yaw!)
        s_wave_y = 0.020 * hs * math.sin(tv * math.pi * 2.2)
        y_sweep = (hc.y + hd * 0.34) + hd * (1.22 * (tv ** 0.70) + 1.08 * (tv ** 1.25)) + s_wave_y
        x_wind = hw * 0.24 * (tv ** 1.30)
        arc_span = 1.28 + 0.20 * math.sin(tv * math.pi * 0.70)
        rad_x = hw * dome_w

        for iu in range(u_s + 1):
            tu = (iu / float(u_s)) * 2.0 - 1.0  # -1..+1
            ang = tu * arc_span
            wave_r = 0.013 * hs * math.sin(tu * math.pi * 5.5 + tv * 3.4) * (0.18 + 0.82 * tv)
            wave_2 = 0.006 * hs * math.cos(tu * math.pi * 9.0 - tv * 2.2) * (0.20 + 0.80 * tv)
            wave_x = 0.012 * hs * math.sin(tv * math.pi * 2.6 + abs(tu) * 1.4) * (1.0 if tu >= 0 else -1.0) * (tv ** 0.85)
            # Graceful feathered V-taper hem cascading down mid-back!
            taper_z = -hh * 0.24 * (1.0 - 0.82 * tu * tu) * (tv ** 1.45) - hh * 0.05 * math.cos(tu * math.pi * 3.5) * (tv ** 1.6)
            px = math.sin(ang) * rad_x + x_wind + wave_x
            # Slight extra rear lift along outer shoulder edges (|tu| > 0.5) so hair drapes 100% clear over traps!
            edge_clear_y = 0.024 * hs * (tu * tu) * math.sin(tv * math.pi)
            py = hc.y + math.cos(ang) * hd * (0.58 + 0.36 * tv) + (y_sweep - (hc.y + hd * 0.58)) + wave_r + wave_2 + edge_clear_y
            if iv == 0:
                px *= 0.38
                py = hc.y + hd * 0.12 + math.cos(ang) * hd * 0.24
            row.append(bm.verts.new(Vector((px, py, z_h + taper_z))))
        hgrid.append(row)

    for iv in range(v_s):
        for iu in range(u_s):
            bm.faces.new((hgrid[iv][iu], hgrid[iv][iu + 1], hgrid[iv + 1][iu + 1], hgrid[iv + 1][iu]))

    o_curt = _make_mesh_obj("SheHulkHairMane", bm, mat_hair, smooth=True)
    sol = o_curt.modifiers.new("Solidify", 'SOLIDIFY')
    sol.thickness = 0.022 * hs
    sol.offset = 0.0
    sol.use_even_offset = False
    ss = o_curt.modifiers.new("Subsurf", 'SUBSURF')
    ss.levels = 1
    ss.render_levels = 1
    apply_modifiers(o_curt)
    set_smooth(o_curt)
    hero.attach_rigid_to_bone(o_curt, "head")

    # 3. Sleek Flush-Rooted Side Temple Waves (sweeping cleanly behind shoulders into back mane — ZERO shoulder graze!)
    lock_defs = [
        # Left temple-framing wave rooted cleanly inside crown -> curving around temple -> blending cleanly behind back!
        (
            [
                Vector(( hw * 0.18, hc.y - hd * 0.12,    crown_z - hh * 0.085)),
                Vector(( hw * 0.82, front_y + hd * 0.44, brow_z + hh * 0.095)),
                Vector(( hw * 1.18, hc.y + hd * 0.68,    hc.z - hh * 0.16)),
                Vector(( hw * 1.38, hc.y + hd * 1.32,    hb["min_z"] - hh * 0.56)),
            ],
            [hw * 0.10, hw * 0.18, hw * 0.21, hw * 0.06],
        ),
        # Right temple-framing wave rooted cleanly inside crown -> curving smoothly back into right side of mane!
        (
            [
                Vector((-hw * 0.18, hc.y - hd * 0.12,    crown_z - hh * 0.085)),
                Vector((-hw * 0.80, front_y + hd * 0.42, brow_z + hh * 0.090)),
                Vector((-hw * 1.16, hc.y + hd * 0.72,    hc.z - hh * 0.16)),
                Vector((-hw * 1.22, hc.y + hd * 1.36,    hb["min_z"] - hh * 0.50)),
            ],
            [hw * 0.10, hw * 0.18, hw * 0.20, hw * 0.06],
        ),
    ]
    lock_objs = []
    for li, (lpts, lrads) in enumerate(lock_defs):
        lobj = _build_spline_tube(
            f"SheHulkHairWave_{li}", lpts, lrads, mat_hair,
            segs=10, samples_per_seg=4, aspect=(1.15, 0.52), taper_tip=True,
        )
        hero.attach_rigid_to_bone(lobj, "head")
        lock_objs.append(lobj)

    return [o_curt] + lock_objs


def build_hero_she_hulk(models_dir, mobile_dir, audit_dir=None):
    hero = StudioHero(
        archetype="female_heroic",
        height_mult=1.06,
        hand_styles={"L": "fist", "R": "fist"},
        expression={"brow": 0.30},
    )
    hs = hero.total_scale
    dz = hero.z_shift_head  # -0.0435 for female Studio base!

    # 1. Boost into tall, powerfully sculpted Amazonian gamma superheroine + confident smirk!
    _sculpt_she_hulk_amazonian_physique_and_smirk(hero)

    # 2. Razor-Sharp 1024px UV Classic White & Royal-Purple Heroic Leotard + Vibrant Emerald-Green Skin!
    c_skin      = hex_rgb01("#2fa84f")
    c_skin_hi   = hex_rgb01("#49c466")
    c_skin_sh   = hex_rgb01("#1b7032")
    c_cheek     = hex_rgb01("#43bd5e")
    c_lid_sh    = hex_rgb01("#1c7838")
    c_brow      = hex_rgb01("#0b2e15")
    c_lash      = hex_rgb01("#07150b")
    c_lip       = hex_rgb01("#166b32")
    c_lip_hi    = hex_rgb01("#278a46")
    c_lip_line  = hex_rgb01("#0c401c")
    c_hair_base = hex_rgb01("#0f3d1c")

    c_white     = hex_rgb01("#f1f5f9")
    c_white_sh  = hex_rgb01("#d6e0ec")
    c_purple    = hex_rgb01("#7e22ce")
    c_purple_dk = hex_rgb01("#581c87")

    def paint_she_hulk(X, Y, Z, NY, FS):
        rgb = np.empty(X.shape + (3,), dtype=np.float32)
        ax = np.abs(X)
        Zf = Z - dz
        is_head  = np.isin(FS, list(FS_HEAD_ALL))
        is_arm   = np.isin(FS, [FS_UARM_L, FS_UARM_R, FS_FARM_L, FS_FARM_R])
        is_hand  = np.isin(FS, list(FS_HAND_L_ALL | FS_HAND_R_ALL))
        is_leg   = np.isin(FS, [FS_THIGH_L, FS_THIGH_R, FS_SHIN_L, FS_SHIN_R])
        is_torso = (~is_head) & (~is_arm) & (~is_hand) & (~is_leg)

        # Vibrant emerald-green skin with athletic sunlit contour gradient
        z_hi = np.clip((Z - 0.35) / 1.20, 0.0, 1.0)
        rgb[:] = c_skin * (0.86 + 0.14 * z_hi[..., None]) + c_skin_hi * (0.12 * z_hi[..., None])
        back_sh = np.clip((NY - 0.15) / 0.85, 0.0, 1.0) * 0.18
        rgb[:] = rgb * (1.0 - back_sh[..., None]) + c_skin_sh * back_sh[..., None]

        # CLASSIC WHITE & ROYAL-PURPLE HEROIC LEOTARD (Clean smooth armhole SDF — ZERO armpit jaggies!)
        front_w = np.clip((-Y + 0.02) / 0.10, 0.0, 1.0)
        neck_scoop_f = 1.242 + 0.095 * (np.clip(ax / 0.088, 0.0, 1.25) ** 2.0)
        neck_scoop_b = 1.275 + 0.065 * (np.clip(ax / 0.090, 0.0, 1.25) ** 2.0)
        neck_cut_z   = neck_scoop_f * front_w + neck_scoop_b * (1.0 - front_w)

        # Smooth continuous athletic tank-strap armhole (full bust/rib coverage below Z=1.16, smooth curve up to strap!)
        armhole_u = np.clip((Z - 1.155) / 0.125, 0.0, 1.0)
        armhole_s = armhole_u * armhole_u * (3.0 - 2.0 * armhole_u)
        armhole_max_x = 0.178 - 0.068 * armhole_s
        strap_band = is_torso & (Z >= 1.24) & (Z <= 1.415) & (ax >= 0.062) & (ax <= 0.110)

        # Clean high-cut athletic comic V-hip leotard (front & smooth athletic back!)
        hip_v_f = 0.728 + 1.08 * np.clip(ax - 0.012, 0.0, 0.175)
        hip_v_b = 0.750 + 0.82 * np.clip(ax - 0.018, 0.0, 0.175)
        hip_v_z = hip_v_f * front_w + hip_v_b * (1.0 - front_w)

        leotard_core = is_torso & (ax <= armhole_max_x) & (Z >= hip_v_z) & (Z <= neck_cut_z)
        leotard_all = leotard_core | strap_band

        # Razor-sharp hourglass white center bodice framed by rich royal-purple side panels!
        waist_narrow = 0.048 + 0.048 * (np.abs(Z - 0.995) / 0.24) ** 1.35
        white_panel = leotard_core & (ax < waist_narrow) & (Z > hip_v_z + 0.014)
        purple_panel = leotard_all & (~white_panel)

        rgb[white_panel] = c_white * (0.94 + 0.06 * front_w[white_panel, None]) + c_white_sh * (0.06 * (1.0 - front_w[white_panel, None]))
        rgb[purple_panel] = c_purple

        # Crisp dark-purple contour piping seams (clean neckline, side seams, armholes & hip cut!)
        v_belt_z = 0.896 + 0.34 * np.minimum(ax, 0.165)
        v_belt_under = leotard_all & (np.abs(Z - v_belt_z) < 0.021)
        rgb[v_belt_under] = c_purple_dk

        seam_side = leotard_core & (np.abs(ax - waist_narrow) < 0.0058)
        seam_neck = leotard_core & (np.abs(Z - neck_cut_z) < 0.0075) & (ax < 0.110)
        seam_arm  = is_torso & (Z > 1.155) & (Z < 1.35) & (np.abs(ax - armhole_max_x) < 0.0055)
        seam_hip  = leotard_core & (np.abs(Z - hip_v_z) < 0.0075) & (Z < 0.94)
        rgb[seam_side | seam_neck | seam_arm | seam_hip] = c_purple_dk

        # Fingerless athletic purple gloves (forearm cuff + palm, emerald fingers free!)
        palm_mask = np.isin(FS, [9, 10])
        glove_arm = np.isin(FS, [FS_FARM_L, FS_FARM_R]) & (Z < 0.992)
        glove_trim_u = np.isin(FS, [FS_FARM_L, FS_FARM_R]) & (Z >= 0.978) & (Z <= 0.996)
        rgb[palm_mask | glove_arm] = c_purple
        rgb[glove_trim_u] = c_white

        # Tall purple boots underpaint
        rgb[Z < 0.42] = c_purple_dk

        # Dark forest-green scalp strictly ABOVE hairline & behind temples (ZERO dark forehead triangle!)
        scalp = is_head & ((Zf > 1.632) | ((Y > -0.026) & (Zf > 1.505)))
        rgb[scalp] = c_hair_base

        # GORGEOUS CONFIDENT COMIC HEROINE FACE!
        front_h = is_head & (Y < -0.045)

        cheek_m = front_h & (ax > 0.020) & (ax < 0.058) & (Zf > 1.522) & (Zf < 1.564) & (Y < -0.068)
        rgb[cheek_m] = rgb[cheek_m] * 0.72 + c_cheek * 0.28
        jaw_sh = front_h & (Zf < 1.484) & (ax > 0.024)
        rgb[jaw_sh] = rgb[jaw_sh] * 0.85 + c_skin_sh * 0.15

        # Subtle lush emerald eye-shadow crease above eyelids for charismatic comic depth
        lid_cre = front_h & (ax > 0.015) & (ax < 0.050) & (Z > 1.543) & (Z < 1.552) & (Y < -0.104)
        rgb[lid_cre] = rgb[lid_cre] * 0.68 + c_lid_sh * 0.32

        # Confident, sleek tapered dark-forest eyebrows (inner corner determined, graceful outer arch!)
        brow_u = np.clip((ax - 0.011) / 0.042, 0.0, 1.0)
        brow_curve = 1.590 + 0.0085 * np.sin(brow_u * math.pi * 0.82) - 0.0040 * (1.0 - brow_u) ** 1.8
        brow_half_w = 0.0038 * (1.0 - 0.45 * (brow_u ** 1.6))
        brow_m = front_h & (ax > 0.011) & (ax < 0.054) & (np.abs(Zf - brow_curve) < brow_half_w) & (Y < -0.072)
        rgb[brow_m] = rgb[brow_m] * 0.08 + c_brow * 0.92

        # Crisp winged comic upper-eyelash eyeliner framing her vibrant emerald eyes!
        lash_arc_z = 1.539 + 0.0032 * np.sin(np.clip((ax - 0.016) / 0.034, 0.0, 1.0) * math.pi)
        lash_outer = front_h & (ax > 0.016) & (ax < 0.052) & (np.abs(Z - lash_arc_z) < 0.0032) & (Y < -0.112)
        lash_inner = np.isin(FS, list(FS_EYELIDS)) & (Y < -0.100) & (Z > 1.530) & (Z < 1.545)
        rgb[lash_outer | lash_inner] = rgb[lash_outer | lash_inner] * 0.18 + c_lash * 0.82

        # Lush confident comic emerald lips with subtle highlight & smirk curve!
        x_lip_n = np.clip(ax / 0.0275, 0.0, 1.2)
        smirk_lift = 0.0020 * (x_lip_n ** 1.5) * np.where(X > 0, 1.25, 0.85)
        lip_mid = 1.464 + smirk_lift
        up_lip_top = lip_mid + 0.0082 * np.cos(x_lip_n * math.pi * 0.5) * (0.86 + 0.18 * np.sin(np.clip(ax / 0.011, 0.0, 1.0) * math.pi))
        lo_lip_bot = lip_mid - 0.0102 * np.cos(x_lip_n * math.pi * 0.5)
        lip_zone = front_h & (ax < 0.0275) & (Y < -0.126) & (Z >= lo_lip_bot) & (Z <= up_lip_top)
        lip_lower_hi = lip_zone & (Z < lip_mid - 0.0025) & (ax < 0.016)
        lip_seam = lip_zone & (np.abs(Z - lip_mid) < 0.0016)
        rgb[lip_zone] = c_skin * 0.10 + c_lip * 0.90
        rgb[lip_lower_hi] = c_lip * 0.55 + c_lip_hi * 0.45
        rgb[lip_seam] = c_lip_line

        return rgb

    hero.paint_body_uv_texture(
        "hero_she_hulk", paint_she_hulk, res=1024,
        roughness=0.72, metallic=0.0, coat=0.0, mobile_mat_type=0,
    )
    # Lush vibrant larger emerald irises so her eyes look gorgeous, fierce & charismatic (NOT wide-eyed staring!)
    _paint_custom_eyeballs(
        hero, sclera_hex="#eef6f0", iris_hex="#159642", pupil_hex="#071a0b",
        iris_thresh=0.805, pupil_thresh=0.942,
    )

    # 3. PBR Materials
    mat_purple      = make_pbr_mat("SheHulkPurple",   "#7e22ce", metallic=0.02, roughness=0.66, coat=0.0, specular=0.24, mobile_mat_type=0)
    mat_purple_dk   = make_pbr_mat("SheHulkPurpleDk", "#581c87", metallic=0.02, roughness=0.68, coat=0.0, specular=0.22, mobile_mat_type=0)
    mat_white_trim  = make_pbr_mat("SheHulkWhite",    "#f1f5f9", metallic=0.02, roughness=0.64, coat=0.0, specular=0.24, mobile_mat_type=0)
    mat_boot_sole   = make_pbr_mat("SheHulkBootSole", "#1b1426", metallic=0.04, roughness=0.84, coat=0.0, specular=0.18, mobile_mat_type=0)
    mat_hair        = make_pbr_mat("SheHulkHair",     "#0f3d1c", metallic=0.0,  roughness=0.74, coat=0.0, specular=0.20, mobile_mat_type=0)
    mat_silver      = make_pbr_mat("SheHulkBuckle",   "#dce5f0", metallic=0.88, roughness=0.24, coat=0.22, mobile_mat_type=1)

    # 4. LUSH SILKY FLOWING DARK-FOREST-GREEN MANE!
    hair_objs = _build_she_hulk_flowing_hair(hero, mat_hair)

    # 5. TALL PURPLE CALF-HIGH BOOTS W/ WHITE TRIM + FINGERLESS ATHLETIC GLOVE CUFFS + V-HIP BELT!
    hero.build_fitted_boots(
        "SheHulkBoots", mat_purple, top_z=0.415, cuff_flare=0.015,
        sole_mat=mat_boot_sole, trim_mat=mat_white_trim, trim_band=0.022,
    )
    hero.extract_shell(
        "SheHulkGloves",
        lambda rx, ry, rz, fs: (fs in (9, 10)) or ((fs in (FS_FARM_L, FS_FARM_R)) and rz < 0.992),
        mat_purple, offset=0.004, thickness=0.0065,
        cuff_z_band=(0.948, 0.992), cuff_flare=0.013, smooth_iters=2,
    )
    hero.extract_shell(
        "SheHulkGloveTrim",
        lambda rx, ry, rz, fs: (fs in (FS_FARM_L, FS_FARM_R)) and (0.972 <= rz <= 0.996),
        mat_white_trim, offset=0.010, thickness=0.005, smooth_iters=2,
    )
    hero.extract_shell(
        "SheHulkBelt",
        lambda rx, ry, rz, fs: (
            (fs in (18, 19))
            and (abs(rx) < 0.185)
            and (abs(rz - (0.896 + 0.34 * min(abs(rx), 0.165))) < 0.022)
        ),
        mat_purple_dk, offset=0.0065, thickness=0.008, smooth_iters=3,
    )
    pel_f = [
        v.co for vi, v in enumerate(hero.body.data.vertices)
        if (18 in hero.vert_fs[vi] or 19 in hero.vert_fs[vi]) and (abs(v.co.x) < 0.04 * hs) and (0.87 * hs < v.co.z < 0.94 * hs) and (v.co.y < -0.05 * hs)
    ]
    pel_y = min((p.y for p in pel_f), default=-0.12 * hs)
    belt_v_clasp = add_faceted_box(
        "SheHulkBeltClasp",
        Vector((0.0, pel_y - 0.014 * hs, 0.900 * hs)),
        (0.042 * hs, 0.016 * hs, 0.036 * hs), rot_deg(0, 45, 0), mat_silver, bevel=0.004 * hs,
    )
    hero.attach_rigid_to_bone(belt_v_clasp, "pelvis")

    # 6. DYNAMIC NATURAL AMAZONIAN BRAWLER STANCE (Right punch coiled boldly forward-up, Left guard low, Boots inside r<=0.385!)
    pose_angles = {
        "pelvis": (-6,  12,  3),
        "spine":  (-4,   8, -2),
        "chest":  (-2,   8, -2),
        "neck":   ( 3,  -8,  0),
        "head":   ( 3, -15, -3),  # Confident slight heroic head tilt looking forward!
    }
    ik_targets = {
        "leg.L": {
            "target": ( 0.165 * hs, -0.165 * hs, 0.08 * hs),
            "pole":   ( 0.320 * hs, -0.740 * hs, 0.48 * hs),
        },
        "leg.R": {
            "target": (-0.165 * hs,  0.145 * hs, 0.08 * hs),
            "pole":   (-0.300 * hs, -0.400 * hs, 0.48 * hs),
        },
        "arm.R": {
            # Natural dynamic heroic raised smash-ready fist (elbow tucked lower-inward -> sleek natural superheroine posture!)
            "target": (-0.28 * hs, -0.42 * hs, 1.30 * hs),
            "pole":   (-0.44 * hs,  0.24 * hs, 0.86 * hs),
            "hand_euler": (10.0, 0.0, 0.0),
        },
        "arm.L": {
            # Left fist braced powerfully forward-low in brawler guard (clean silhouette!)
            "target": ( 0.30 * hs, -0.34 * hs, 0.96 * hs),
            "pole":   ( 0.56 * hs,  0.18 * hs, 0.96 * hs),
            "hand_euler": (-8.0, 0.0, 0.0),
        },
    }
    bones = hero.pose_and_finalize(
        pose_angles=pose_angles,
        target_scale=0.92,
        floor_z=0.056,
        pelvis_offset=(0.0, 0.0, -0.10 * hs),
        ik_targets=ik_targets,
        level_feet=("L", "R"),
        hand_twists={"R": -22.0, "L": 18.0},
    )
    _center_posed_hero_xy(hero, bones, foot_obj_filter=lambda n: "bootfoot" in n.lower() or "sole_" in n.lower())

    # Hair mane already sweeps cleanly behind shoulders & upper back with generous clearance (no post-solidify wall pinch!)
    _ = hair_objs

    # 7. CRACKED METROPOLITAN STONE PLINTH (r = 0.385 <= 0.39, 100% of both boots comfortably inside!)
    mat_metro    = make_pbr_mat("SHMetroStone",   "#5c6472", roughness=0.84, coat=0.0, specular=0.18, mobile_mat_type=0)
    mat_metro_dk = make_pbr_mat("SHMetroStoneDk", "#3c4350", roughness=0.88, coat=0.0, specular=0.16, mobile_mat_type=0)
    mat_metro_lt = make_pbr_mat("SHMetroGranite", "#7b8494", roughness=0.80, coat=0.0, specular=0.20, mobile_mat_type=0)
    mat_crack    = make_pbr_mat("SHMetroCrack",   "#1a1f28", roughness=0.92, coat=0.0, specular=0.14, mobile_mat_type=0)

    # Lower sub-plinth to 0.044 so non-overlapping metropolitan stone pavers sit 12mm proud at z=0.056 (=floor_z!)
    hero.add_post_prop(_add_diorama_disc("SHMetroBase", 0.385, 0.044, mat_metro_dk, segs=22, z_base=0.0, bevel=0.008))

    sh_pavers = [
        ( 0.00,  0.00, mat_metro),    # Central plaza paver
        ( 0.22, -0.15, mat_metro_lt), # Left boot granite paver
        (-0.20,  0.16, mat_metro_lt), # Right boot granite paver
        (-0.18, -0.20, mat_metro),    # Front-SW plaza paver
        ( 0.18,  0.20, mat_metro),    # Back-NE plaza paver
    ]
    for pav_o in _add_fractured_slab_mosaic(
        "SHMetroPaver", 0.372, 0.042, 0.056, sh_pavers, segs=22, half_gap=0.0065, bevel=0.0025,
    ):
        hero.add_post_prop(pav_o)

    boot_l_b = hero.get_posed_mesh_bounds(lambda n: "bootfoot_l" in n.lower() or "sole_l" in n.lower())
    boot_r_b = hero.get_posed_mesh_bounds(lambda n: "bootfoot_r" in n.lower() or "sole_r" in n.lower())

    def _clear_of_sh_boots(px, py, margin=0.060):
        for bb in (boot_l_b, boot_r_b):
            if (bb["min"].x - margin <= px <= bb["max"].x + margin) and (bb["min"].y - margin <= py <= bb["max"].y + margin):
                return False
        return True

    stone_chunks = [
        (-0.24, -0.17, 0.070, (0.092, 0.060, 0.030), ( 12, -16,  32), mat_metro_lt),
        ( 0.24,  0.16, 0.072, (0.088, 0.060, 0.032), (-14,  18, -28), mat_metro),
        ( 0.05,  0.27, 0.068, (0.078, 0.050, 0.026), ( 10,  12,  14), mat_metro_lt),
        (-0.08, -0.27, 0.067, (0.074, 0.046, 0.024), (-12, -10, -18), mat_metro),
    ]
    for si, (sx, sy, sz, dims, rxyz, smat) in enumerate(stone_chunks):
        if not _clear_of_sh_boots(sx, sy, margin=0.055):
            continue
        hero.add_post_prop(add_faceted_box(
            f"SHMetroChunk_{si}", Vector((sx, sy, sz)), dims, rot_deg(*rxyz), smat, bevel=0.005,
        ))

    ground_scene_objects(hero.all_objs, 0.0)
    _log_export_stats("hero_she_hulk", hero.all_objs)
    export_hero_dual("hero_she_hulk", hero.all_objs, models_dir, mobile_dir, mobile_target_tris=1950)
    if audit_dir:
        render_hero_verification_sheet(
            "hero_she_hulk",
            os.path.join(models_dir, "hero_she_hulk.glb"),
            os.path.join(audit_dir, "hero_she_hulk_sheet.png"),
            os.path.join(models_dir, "clix_base.glb"),
        )


# ===========================================================================
# 3. HERO THE THING — Ben Grimm (Brute, Broad Interlocking 3D Rock Plates!)
# ===========================================================================

def _sculpt_thing_rocky_anatomy(hero):
    """Morph brute Studio base into Ben Grimm's unmistakable stocky-massive blocky silhouette."""
    sc = hero.total_scale
    me = hero.body.data

    hero.smooth_mask_face(smooth_mouth=False, smooth_nose=0.10, smooth_ears=True)
    hero.smooth_sock_feet()

    for vi, v in enumerate(me.vertices):
        rc = hero.rest_coords[vi]
        vfs = hero.vert_fs[vi]
        p = v.co

        # 1. Iconic heavy overhanging Ben Grimm brow ridge + blocky craggy rock skull (NO hat-brim look!)
        if (vfs & FS_HEAD_ALL):
            # Heavy natural anatomical craggy brow shelf protruding over deep-set sky-blue eyes
            if rc.y < -0.065 and 1.576 < rc.z < 1.640 and abs(rc.x) < 0.072:
                wx = math.exp(-((rc.x / 0.056) ** 2))
                wz = math.exp(-(((rc.z - 1.605) / 0.020) ** 2))
                w = wx * wz
                v.co.y -= 0.026 * sc * w
                v.co.z -= 0.004 * sc * w
            # Slight blocky geological flattening across upper cranium so skull reads thick & rocky!
            if rc.z > 1.635:
                v.co.z -= 0.005 * sc * max(0.0, (rc.z - 1.635) / 0.055)
                v.co.x *= 1.05
            # Broad stubborn rocky jaw & heavy square chin
            if rc.y < -0.050 and 1.445 < rc.z < 1.522 and abs(rc.x) < 0.080:
                wj = math.exp(-(((rc.z - 1.474) / 0.028) ** 2)) * math.exp(-((abs(rc.x) - 0.036) / 0.034) ** 2)
                sgn = 1.0 if p.x >= 0 else -1.0
                v.co.x += sgn * 0.015 * sc * wj
                v.co.y -= 0.008 * sc * wj
            # Stubborn scowl corner dip
            if (8 in vfs or 22 in vfs) and 1.490 < rc.z < 1.520 and 0.016 < abs(rc.x) < 0.044:
                wf = math.exp(-(((abs(rc.x) - 0.028) / 0.012) ** 2)) * math.exp(-(((rc.z - 1.505) / 0.010) ** 2))
                v.co.z -= 0.0050 * sc * wf

        # 2. Broad stocky-massive shoulders, trapezius & barrel chest!
        if (1 in vfs) and (1.10 < rc.z < 1.45):
            wz = math.exp(-(((rc.z - 1.29) / 0.13) ** 2))
            v.co.x *= (1.0 + 0.10 * wz)
            if rc.y < 0.0:
                v.co.y -= 0.015 * sc * wz
            else:
                v.co.y += 0.016 * sc * wz

        # 3. Massive forearms & gigantic boulder fists!
        if (FS_FARM_L in vfs) or (FS_FARM_R in vfs):
            side = "L" if (FS_FARM_L in vfs) else "R"
            el, wr, _ = hero.get_bone_rest_info(f"farm.{side}")
            f_vec = wr - el
            L_f = max(1e-5, f_vec.length)
            f_dir = f_vec / L_f
            tf = (p - el).dot(f_dir) / L_f
            proj = el + f_dir * (tf * L_f)
            rv = p - proj
            if rv.length > 1e-4 and 0.05 < tf < 0.96:
                w = math.exp(-(((tf - 0.50) / 0.40) ** 2))
                v.co += rv.normalized() * (0.015 * sc * w)

        if (vfs & FS_HAND_L_ALL) or (vfs & FS_HAND_R_ALL):
            side = "L" if (vfs & FS_HAND_L_ALL) else "R"
            hh_b, ht_b, _ = hero.get_bone_rest_info(f"hand.{side}")
            hc_m = hh_b.lerp(ht_b, 0.50)
            v.co = hc_m + (v.co - hc_m) * 1.16

        # 4. Tuck delicate Studio human toes cleanly INSIDE his sculpted blocky 4-toed rocky bare feet!
        if (vfs & FS_TOES_L) or (vfs & FS_TOES_R):
            side = "L" if (vfs & FS_TOES_L) else "R"
            ank_h, foot_t, _ = hero.get_bone_rest_info(f"foot.{side}")
            center_f = Vector((ank_h.x, (ank_h.y + foot_t.y) * 0.50, 0.025 * sc))
            v.co = v.co.lerp(center_f, 0.52)

    me.update()
    hero.morphed_coords = [v.co.copy() for v in me.vertices]
    hero.hand_frames = {
        "L": hero._compute_hand_frame("L"),
        "R": hero._compute_hand_frame("R"),
    }


def _voronoi_masonry_field(X, Y, Z, cell_scale):
    """Fast vectorized 3D jittered Voronoi cellular stone masonry field for NumPy 1024x1024 UV."""
    px = X * cell_scale
    py = Y * cell_scale
    pz = Z * cell_scale

    ix = np.floor(px).astype(np.int32)
    iy = np.floor(py).astype(np.int32)
    iz = np.floor(pz).astype(np.int32)

    d1 = np.full(X.shape, 1e9, dtype=np.float32)
    d2 = np.full(X.shape, 1e9, dtype=np.float32)
    best_h = np.zeros(X.shape, dtype=np.float32)

    for ox in (-1, 0, 1):
        nx = ix + ox
        for oy in (-1, 0, 1):
            ny = iy + oy
            for oz in (-1, 0, 1):
                nz = iz + oz
                h1 = ((nx * 73856093) ^ (ny * 19349663) ^ (nz * 83492791)) & 0xFFFF
                h2 = ((nx * 41234567) ^ (ny * 87654321) ^ (nz * 12345679)) & 0xFFFF
                h3 = ((nx * 91827364) ^ (ny * 19283746) ^ (nz * 56473829)) & 0xFFFF
                jx = 0.12 + 0.76 * (h1.astype(np.float32) / 65535.0)
                jy = 0.12 + 0.76 * (h2.astype(np.float32) / 65535.0)
                jz = 0.12 + 0.76 * (h3.astype(np.float32) / 65535.0)

                dx = (nx.astype(np.float32) + jx) - px
                dy = (ny.astype(np.float32) + jy) - py
                dz = (nz.astype(np.float32) + jz) - pz
                dist = np.sqrt(dx * dx + dy * dy + dz * dz)

                is_closer = dist < d1
                d2 = np.where(is_closer, d1, np.minimum(d2, dist))
                d1 = np.where(is_closer, dist, d1)
                best_h = np.where(is_closer, (h1.astype(np.float32) / 65535.0), best_h)

    return (d2 - d1), best_h


def _build_thing_3d_rock_plates(hero, mat_rock_vc):
    """Sculpt Ben Grimm's iconic continuous overhanging rocky brow shelf + ~82 broad flat-topped
    interlocking beveled 3D geological stone slabs hugging skull, shoulders, chest, back, forearms,
    boulder fists, calves & broad 4-toed bare rocky feet (ZERO mushroom wart bumps!)."""
    sc = hero.total_scale
    me = hero.body.data

    bm_tmp = bmesh.new()
    bm_tmp.from_mesh(me)
    bm_tmp.normal_update()
    v_coords = [v.co.copy() for v in bm_tmp.verts]
    v_norms  = [v.normal.copy() for v in bm_tmp.verts]
    bm_tmp.free()

    c_top_hi  = hex_to_srgb("#e68a33")
    c_top_mid = hex_to_srgb("#d97724")
    c_top_dk  = hex_to_srgb("#c25e14")
    c_bevel   = hex_to_srgb("#8c3d0a")
    c_crevice = hex_to_srgb("#4a1d04")

    def _sample_surface(target_rest, fs_allow=None):
        tx, ty, tz = target_rest
        best_i = -1
        best_d2 = 1e9
        for vi, rc in enumerate(hero.rest_coords):
            if fs_allow is not None and not (hero.vert_fs[vi] & fs_allow):
                continue
            dx = rc.x - tx
            dy = rc.y - ty
            dz = rc.z - tz
            d2 = dx * dx + dy * dy + dz * dz
            if d2 < best_d2:
                best_d2 = d2
                best_i = vi
        if best_i < 0:
            return Vector((tx * sc, ty * sc, tz * sc)), Vector((0.0, -1.0, 0.0))
        return v_coords[best_i].copy(), v_norms[best_i].normalized()

    def _add_flat_stone_slab(bm, center, outward_n, w_size, h_size, thick, seed=1, up_hint=Vector((0, 0, 1)), tilt_deg=0.0):
        """Broad flat-topped beveled geological flagstone slab (ZERO pointy domes/warts!).
        Embedded deeply (-0.52*thick) into body with crisp beveled masonry edges & dark crevice rim."""
        n = outward_n.normalized()
        rot3 = _basis_from_normal(n, up_hint)
        if abs(tilt_deg) > 1e-3:
            rot3 = rot3 @ Matrix.Rotation(math.radians(tilt_deg), 3, 'Z')

        n_sides = 7
        ang_off = (seed * 0.73) % (2.0 * math.pi)
        base_r, mid_r, top_r = [], [], []

        z_bot = -0.52 * thick
        z_mid =  0.16 * thick
        z_top =  0.48 * thick  # Clean flat-topped flagstone plateau (ZERO knobby peaks!)

        for k in range(n_sides):
            a = ang_off + (2.0 * math.pi * k / n_sides)
            jag = 0.86 + 0.24 * (0.5 + 0.5 * math.sin(k * 2.7 + seed * 1.9))
            ca, sa = math.cos(a), math.sin(a)
            rx = w_size * 0.5 * jag * ca
            ry = h_size * 0.5 * jag * sa
            z_tilt = (0.06 * thick) * (ca * math.sin(seed) + sa * math.cos(seed * 1.3))
            base_r.append(bm.verts.new(center + rot3 @ Vector((rx * 1.05, ry * 1.05, z_bot))))
            mid_r.append(bm.verts.new(center + rot3 @ Vector((rx * 1.00, ry * 1.00, z_mid + z_tilt * 0.5))))
            top_r.append(bm.verts.new(center + rot3 @ Vector((rx * 0.84, ry * 0.84, z_top + z_tilt))))

        for k in range(n_sides):
            nk = (k + 1) % n_sides
            bm.faces.new((base_r[k], base_r[nk], mid_r[nk], mid_r[k]))
            bm.faces.new((mid_r[k], mid_r[nk], top_r[nk], top_r[k]))
        bm.faces.new(list(reversed(base_r)))
        bm.faces.new(top_r)  # Crisp flat stone face!

        tone_j = ((seed * 37) % 100) / 100.0
        col_top = c_top_hi if tone_j > 0.66 else (c_top_mid if tone_j > 0.30 else c_top_dk)
        col_tags = {}
        for v in base_r:
            col_tags[v] = c_crevice
        for v in mid_r:
            col_tags[v] = c_bevel
        for v in top_r:
            col_tags[v] = col_top
        return col_tags

    def _finalize_plate_group(name, bone_name, bm, v_col_map):
        if len(bm.verts) == 0:
            bm.free()
            return None
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.verts.index_update()
        idx_colors = {v.index: col for v, col in v_col_map.items() if v.is_valid}
        md = bpy.data.meshes.new(name)
        bm.to_mesh(md)
        bm.free()
        obj = bpy.data.objects.new(name, md)
        link_obj(obj)
        obj.data.materials.append(mat_rock_vc)
        for p in obj.data.polygons:
            p.use_smooth = False
        col_attr = md.color_attributes.new(name="Col", type='BYTE_COLOR', domain='CORNER')
        for poly in md.polygons:
            for li in poly.loop_indices:
                vi = md.loops[li].vertex_index
                c = idx_colors.get(vi, c_top_mid)
                col_attr.data[li].color = (srgb_to_lin(c[0]), srgb_to_lin(c[1]), srgb_to_lin(c[2]), 1.0)
        hero.attach_rigid_to_bone(obj, bone_name)
        return obj

    # ------------------------------------------------------------------
    # GROUP A: HEAD — SCULPTED FLUSH-SLOPING CRAGGY BROW RIDGE (ZERO hard-hat brim or crown warts!)
    # ------------------------------------------------------------------
    hb = hero.get_head_bounds()
    hc = hb["center"]
    hw = hb["width"] * 0.5
    hd = hb["depth"] * 0.5
    eye_z = hb["eye_z"]

    bm_hd = bmesh.new()
    vc_hd = {}

    # Iconic Jack Kirby sculpted rocky brow crag: 3 tight interlocking wedge-sloped forehead brow blocks
    # sitting strictly over his eye sockets & merging smoothly UPWARD into his forehead slope (NEVER a hat brim!)
    brow_wedge_specs = [
        # (rest_xyz, w, h, thick, seed, tilt)
        ((-0.032, -0.130, 1.608), 0.056, 0.034, 0.016, 11, -10.0),
        (( 0.032, -0.130, 1.608), 0.056, 0.034, 0.016, 12,  10.0),
        (( 0.000, -0.132, 1.604), 0.038, 0.026, 0.014, 13,   0.0),
    ]
    for rxyz, pw, ph, pt, sd, td in brow_wedge_specs:
        sp, sn = _sample_surface(rxyz, FS_HEAD_ALL)
        # Bias normal gently forward-upward so brow slabs flow smoothly up into forehead!
        sn_b = (sn * 0.72 + Vector((0.0, -0.25, 0.25))).normalized()
        vc_hd.update(_add_flat_stone_slab(bm_hd, sp - sn_b * (0.003 * sc), sn_b, pw * sc, ph * sc, pt * sc, seed=sd, tilt_deg=td))
    _finalize_plate_group("ThingHeadRockPlates", "head", bm_hd, vc_hd)

    # ------------------------------------------------------------------
    # GROUP B: BROAD INTERLOCKING PECTORAL, TRAPEZIUS & HEAVY BACK SLABS!
    # ------------------------------------------------------------------
    bm_ch = bmesh.new()
    vc_ch = {}
    chest_plate_targets = [
        # Broad interlocking pectoral slabs
        (( 0.078, -0.140, 1.268), 0.142, 0.112, 0.026, 41),
        ((-0.078, -0.140, 1.268), 0.142, 0.112, 0.026, 42),
        (( 0.155, -0.102, 1.280), 0.118, 0.102, 0.024, 43),
        ((-0.155, -0.102, 1.280), 0.118, 0.102, 0.024, 44),
        # Massive rocky trapezius collar slabs framing bull-neck!
        (( 0.112, -0.022, 1.388), 0.132, 0.106, 0.028, 45),
        ((-0.112, -0.022, 1.388), 0.132, 0.106, 0.028, 46),
        (( 0.000, -0.118, 1.338), 0.112, 0.088, 0.022, 47),
        # Upper abs & lateral ribcage flagstones
        (( 0.068, -0.132, 1.158), 0.112, 0.092, 0.022, 48),
        ((-0.068, -0.132, 1.158), 0.112, 0.092, 0.022, 49),
        (( 0.152, -0.032, 1.178), 0.110, 0.102, 0.022, 50),
        ((-0.152, -0.032, 1.178), 0.110, 0.102, 0.022, 51),
        # Heavy interlocking broad back stone armor slabs!
        (( 0.000,  0.115, 1.355), 0.145, 0.114, 0.026, 52),
        (( 0.122,  0.108, 1.325), 0.148, 0.118, 0.028, 53),
        ((-0.122,  0.108, 1.325), 0.148, 0.118, 0.028, 54),
        (( 0.000,  0.126, 1.242), 0.138, 0.112, 0.026, 55),
        (( 0.128,  0.110, 1.210), 0.134, 0.110, 0.026, 56),
        ((-0.128,  0.110, 1.210), 0.134, 0.110, 0.026, 57),
        (( 0.068,  0.102, 1.132), 0.118, 0.100, 0.023, 58),
        ((-0.068,  0.102, 1.132), 0.118, 0.100, 0.023, 59),
    ]
    for rxyz, pw, ph, pt, sd in chest_plate_targets:
        sp, sn = _sample_surface(rxyz, {1, 19})
        vc_ch.update(_add_flat_stone_slab(bm_ch, sp, sn, pw * sc, ph * sc, pt * sc, seed=sd))
    _finalize_plate_group("ThingChestBackRockPlates", "chest", bm_ch, vc_ch)

    bm_sp = bmesh.new()
    vc_sp = {}
    spine_plate_targets = [
        (( 0.058, -0.125, 1.055), 0.104, 0.084, 0.021, 61),
        ((-0.058, -0.125, 1.055), 0.104, 0.084, 0.021, 62),
        (( 0.132, -0.025, 1.055), 0.102, 0.090, 0.021, 63),
        ((-0.132, -0.025, 1.055), 0.102, 0.090, 0.021, 64),
        (( 0.066,  0.092, 1.045), 0.112, 0.094, 0.022, 65),
        ((-0.066,  0.092, 1.045), 0.112, 0.094, 0.022, 66),
    ]
    for rxyz, pw, ph, pt, sd in spine_plate_targets:
        sp, sn = _sample_surface(rxyz, {1, 19})
        vc_sp.update(_add_flat_stone_slab(bm_sp, sp, sn, pw * sc, ph * sc, pt * sc, seed=sd))
    _finalize_plate_group("ThingSpineRockPlates", "spine", bm_sp, vc_sp)

    # ------------------------------------------------------------------
    # GROUP C: MASSIVE DELTOIDS, UPPER ARMS, FOREARMS & GIGANTIC BOULDER FISTS!
    # ------------------------------------------------------------------
    for side, sgn, u_fs, f_fs in (("L", 1.0, FS_UARM_L, FS_FARM_L), ("R", -1.0, FS_UARM_R, FS_FARM_R)):
        bm_dl = bmesh.new()
        vc_dl = {}
        delt_targets = [
            ((sgn * 0.215, -0.040, 1.355), 0.128, 0.110, 0.028, 71),
            ((sgn * 0.238,  0.025, 1.320), 0.130, 0.114, 0.028, 72),
            ((sgn * 0.200,  0.085, 1.335), 0.122, 0.110, 0.026, 73),
            ((sgn * 0.244, -0.015, 1.255), 0.114, 0.102, 0.025, 74),
        ]
        for rxyz, pw, ph, pt, sd in delt_targets:
            sp, sn = _sample_surface(rxyz, {u_fs, 1})
            vc_dl.update(_add_flat_stone_slab(bm_dl, sp, sn, pw * sc, ph * sc, pt * sc, seed=sd + (0 if sgn > 0 else 5)))
        _finalize_plate_group(f"ThingDeltoidPlates_{side}", f"uarm_deltoid.{side}", bm_dl, vc_dl)

        bm_ua = bmesh.new()
        vc_ua = {}
        uarm_targets = [
            ((sgn * 0.268, -0.058, 1.185), 0.104, 0.098, 0.023, 81),
            ((sgn * 0.278,  0.048, 1.178), 0.106, 0.100, 0.023, 82),
            ((sgn * 0.295, -0.012, 1.132), 0.098, 0.092, 0.022, 83),
        ]
        for rxyz, pw, ph, pt, sd in uarm_targets:
            sp, sn = _sample_surface(rxyz, {u_fs})
            vc_ua.update(_add_flat_stone_slab(bm_ua, sp, sn, pw * sc, ph * sc, pt * sc, seed=sd + (0 if sgn > 0 else 5)))
        _finalize_plate_group(f"ThingUpperArmPlates_{side}", f"uarm.{side}", bm_ua, vc_ua)

        bm_fa = bmesh.new()
        vc_fa = {}
        farm_targets = [
            ((sgn * 0.345, -0.012, 1.045), 0.108, 0.102, 0.026, 91),
            ((sgn * 0.325,  0.032, 1.032), 0.106, 0.100, 0.026, 92),
            ((sgn * 0.365, -0.055, 0.968), 0.102, 0.096, 0.025, 93),
            ((sgn * 0.342, -0.010, 0.960), 0.100, 0.094, 0.024, 94),
            ((sgn * 0.382, -0.072, 0.915), 0.092, 0.088, 0.023, 95),
        ]
        for rxyz, pw, ph, pt, sd in farm_targets:
            sp, sn = _sample_surface(rxyz, {f_fs})
            vc_fa.update(_add_flat_stone_slab(bm_fa, sp, sn, pw * sc, ph * sc, pt * sc, seed=sd + (0 if sgn > 0 else 5)))
        _finalize_plate_group(f"ThingForearmPlates_{side}", f"farm.{side}", bm_fa, vc_fa)

        # Gigantic blocky boulder fist plates!
        hf = hero.get_hand_frame(side)
        dn = hf["dorsal_normal"]
        fd = hf["finger_dir"]
        bm_hn = bmesh.new()
        vc_hn = {}
        hb_pt = hf["knuckles"].get("hand_back")
        if hb_pt is not None:
            vc_hn.update(_add_flat_stone_slab(bm_hn, hb_pt, dn, 0.098 * sc, 0.092 * sc, 0.028 * sc, seed=101, up_hint=fd))
        for ki, kname in enumerate(("index", "middle", "ring", "pinky")):
            kp = hf["knuckles"].get(kname)
            if kp is not None:
                vc_hn.update(_add_flat_stone_slab(
                    bm_hn, kp + dn * (0.006 * sc), (dn * 0.72 + fd * 0.55).normalized(),
                    0.044 * sc, 0.046 * sc, 0.028 * sc, seed=105 + ki, up_hint=fd,
                ))
        _finalize_plate_group(f"ThingFistPlates_{side}", f"hand.{side}", bm_hn, vc_hn)

    # ------------------------------------------------------------------
    # GROUP D: ROCKY LOWER THIGHS, CALVES & SOLID ENCLOSED 4-TOED BARE ROCKY FEET!
    # ------------------------------------------------------------------
    for side, sgn, th_fs, sh_fs in (("L", 1.0, FS_THIGH_L, FS_SHIN_L), ("R", -1.0, FS_THIGH_R, FS_SHIN_R)):
        bm_th = bmesh.new()
        vc_th = {}
        thigh_targets = [
            ((sgn * 0.145, -0.075, 0.565), 0.114, 0.104, 0.023, 111),
            ((sgn * 0.195,  0.000, 0.560), 0.112, 0.104, 0.023, 112),
            ((sgn * 0.142,  0.082, 0.560), 0.112, 0.102, 0.022, 113),
            ((sgn * 0.142, -0.068, 0.468), 0.106, 0.098, 0.024, 114),
        ]
        for rxyz, pw, ph, pt, sd in thigh_targets:
            sp, sn = _sample_surface(rxyz, {th_fs, sh_fs})
            vc_th.update(_add_flat_stone_slab(bm_th, sp, sn, pw * sc, ph * sc, pt * sc, seed=sd + (0 if sgn > 0 else 4)))
        _finalize_plate_group(f"ThingThighPlates_{side}", f"thigh.{side}", bm_th, vc_th)

        bm_sh = bmesh.new()
        vc_sh = {}
        shin_targets = [
            ((sgn * 0.165, -0.055, 0.340), 0.106, 0.104, 0.024, 121),
            ((sgn * 0.215,  0.025, 0.330), 0.108, 0.108, 0.024, 122),
            ((sgn * 0.165,  0.105, 0.340), 0.112, 0.112, 0.025, 123),
            ((sgn * 0.172, -0.025, 0.205), 0.100, 0.098, 0.022, 124),
            ((sgn * 0.175,  0.085, 0.205), 0.100, 0.098, 0.022, 125),
        ]
        for rxyz, pw, ph, pt, sd in shin_targets:
            sp, sn = _sample_surface(rxyz, {sh_fs})
            vc_sh.update(_add_flat_stone_slab(bm_sh, sp, sn, pw * sc, ph * sc, pt * sc, seed=sd + (0 if sgn > 0 else 4)))
        _finalize_plate_group(f"ThingShinPlates_{side}", f"shin.{side}", bm_sh, vc_sh)

        # Iconic broad bare 4-toed rocky feet (enclosing foot cleanly down to z=0.002!)
        ank_h, foot_t, _ = hero.get_bone_rest_info(f"foot.{side}")
        fwd = Vector((foot_t.x - ank_h.x, foot_t.y - ank_h.y, 0.0))
        if fwd.length < 1e-4:
            fwd = Vector((sgn * 0.14, -0.99, 0.0))
        fwd.normalize()
        rt = Vector((fwd.y, -fwd.x, 0.0)).normalized()
        heel_base = Vector((ank_h.x, ank_h.y, 0.0))

        bm_ft = bmesh.new()
        vc_ft = {}
        # Broad blocky rocky heel & forefoot mass grounded flat on z = 0.002!
        foot_core_specs = [
            (0.035, 0.000, 0.048, 0.118, 0.105, 0.084, 130),
            (0.110, 0.000, 0.038, 0.132, 0.102, 0.068, 131),
        ]
        for fd_o, lt_o, zc, fw, fl, fh, sd in foot_core_specs:
            fc = heel_base + fwd * (fd_o * sc) + rt * (sgn * lt_o * sc) + Vector((0, 0, zc * sc))
            vc_ft.update(_add_flat_stone_slab(
                bm_ft, fc, Vector((0, 0, 1)), fw * sc, fl * sc, fh * sc, seed=sd, up_hint=fwd,
            ))
        # 4 thick blocky iconic comic Thing rocky toes resting flat on ground!
        toe_offsets = [
            (-0.046, 0.168, 0.044, 0.048, 0.048),
            (-0.015, 0.180, 0.042, 0.050, 0.046),
            ( 0.017, 0.176, 0.040, 0.048, 0.044),
            ( 0.046, 0.162, 0.038, 0.044, 0.042),
        ]
        for ti, (lat_o, fwd_o, tw, tl, th) in enumerate(toe_offsets):
            tp = heel_base + fwd * (fwd_o * sc) + rt * (sgn * lat_o * sc) + Vector((0, 0, th * 0.52 * sc))
            vc_ft.update(_add_flat_stone_slab(
                bm_ft, tp, (fwd * 0.25 + Vector((0, 0, 0.96))).normalized(),
                tw * sc, tl * sc, th * sc, seed=140 + ti, up_hint=fwd,
            ))
        # Clamp foot vertices cleanly above z=0 so bottom sits 100% flat on sidewalk!
        for v in bm_ft.verts:
            if v.co.z < 0.0:
                v.co.z = 0.0
        _finalize_plate_group(f"ThingFootPlates_{side}", f"foot.{side}", bm_ft, vc_ft)


def _build_f4_belt_buckle(hero, mat_white, mat_blue):
    hs = hero.total_scale
    pel_f = [
        v.co for vi, v in enumerate(hero.body.data.vertices)
        if (18 in hero.vert_fs[vi] or 19 in hero.vert_fs[vi])
        and (abs(v.co.x) < 0.055 * hs) and (0.92 * hs < v.co.z < 1.00 * hs) and (v.co.y < -0.05 * hs)
    ]
    by = min((p.y for p in pel_f), default=-0.165 * hs) - 0.021 * hs
    bz = 0.962 * hs

    o_rim = add_faceted_cylinder(
        "ThingF4BuckleRim", Vector((0.0, by, bz)),
        0.054 * hs, 0.050 * hs, 0.020 * hs, rot_deg(90, 0, 0), mat_white, segs=22, bevel=0.004 * hs,
    )
    hero.attach_rigid_to_bone(o_rim, "pelvis")

    o_bg = add_faceted_cylinder(
        "ThingF4BuckleBlue", Vector((0.0, by - 0.006 * hs, bz)),
        0.041 * hs, 0.041 * hs, 0.012 * hs, rot_deg(90, 0, 0), mat_blue, segs=22, bevel=0.001 * hs,
    )
    hero.attach_rigid_to_bone(o_bg, "pelvis")

    bm_4 = bmesh.new()
    y4 = by - 0.014 * hs
    bar_t = 0.0085 * hs
    segs_4 = [
        (Vector(( 0.008 * hs, y4, bz - 0.024 * hs)), Vector(( 0.008 * hs, y4, bz + 0.025 * hs)), 0.0095 * hs),
        (Vector((-0.022 * hs, y4, bz - 0.006 * hs)), Vector(( 0.022 * hs, y4, bz - 0.006 * hs)), 0.0085 * hs),
        (Vector((-0.019 * hs, y4, bz - 0.006 * hs)), Vector(( 0.009 * hs, y4, bz + 0.024 * hs)), 0.0085 * hs),
    ]
    for p0, p1, w_bar in segs_4:
        d = p1 - p0
        ret = bmesh.ops.create_cube(bm_4, size=1.0)
        rm = d.normalized().to_track_quat('Z', 'Y').to_matrix().to_4x4()
        xf = Matrix.Translation((p0 + p1) * 0.5) @ rm @ Matrix.Diagonal((w_bar, bar_t, d.length + 0.003 * hs, 1.0))
        bmesh.ops.transform(bm_4, matrix=xf, verts=ret["verts"])
    bmesh.ops.bevel(bm_4, geom=list(bm_4.edges), offset=0.0014 * hs, segments=1, affect='EDGES')
    o_4 = _make_mesh_obj("ThingF4Numeral", bm_4, mat_white, smooth=False)
    hero.attach_rigid_to_bone(o_4, "pelvis")


def build_hero_thing(models_dir, mobile_dir, audit_dir=None):
    hero = StudioHero(
        archetype="brute",
        height_mult=0.98,
        hand_styles={"L": "fist", "R": "fist"},
        expression={"style": "stern", "brow": 1.0},
    )
    hs = hero.total_scale

    # 1. Sculpt Ben Grimm's stocky-massive rocky anatomy
    _sculpt_thing_rocky_anatomy(hero)

    # 2. 1024px Cracked Terracotta-Orange Stone Masonry UV + Classic Cobalt-Blue F4 Trunks!
    c_rock_hi   = hex_rgb01("#e88f35")
    c_rock_mid  = hex_rgb01("#d97724")
    c_rock_dk   = hex_rgb01("#c25e14")
    c_bevel_dk  = hex_rgb01("#99420b")
    c_mortar    = hex_rgb01("#542206")
    c_mortar_dp = hex_rgb01("#381503")
    c_f4_blue   = hex_rgb01("#1d4ed8")
    c_f4_blue_d = hex_rgb01("#1439a4")
    c_f4_white  = hex_rgb01("#f8fafc")

    def paint_thing(X, Y, Z, NY, FS):
        rgb = np.empty(X.shape + (3,), dtype=np.float32)
        ax = np.abs(X)
        is_head = np.isin(FS, list(FS_HEAD_ALL))
        is_hand = np.isin(FS, list(FS_HAND_L_ALL | FS_HAND_R_ALL))

        ed_body, ch_body = _voronoi_masonry_field(X, Y, Z, cell_scale=11.5)
        ed_fine, ch_fine = _voronoi_masonry_field(X, Y, Z, cell_scale=19.5)
        ed = np.where(is_head | is_hand, ed_fine, ed_body)
        ch = np.where(is_head | is_hand, ch_fine, ch_body)

        tone_lo = c_rock_dk * (1.0 - ch[..., None]) + c_rock_hi * ch[..., None]
        base_rock = tone_lo * 0.65 + c_rock_mid * 0.35

        # Keep masonry lines slightly cleaner right over central nose/lips so facial features stay ultra-readable!
        face_clear = is_head & (Y < -0.105) & (ax < 0.042) & (Z > 1.495) & (Z < 1.568)
        crack_scale = np.where(face_clear, 0.52, 1.0)

        bevel_w = np.clip((0.16 * crack_scale - ed) / (0.10 * crack_scale + 1e-4), 0.0, 1.0)
        seam_w  = np.clip((0.072 * crack_scale - ed) / (0.052 * crack_scale + 1e-4), 0.0, 1.0)
        rgb[:] = base_rock * (1.0 - 0.45 * bevel_w[..., None]) + c_bevel_dk * (0.45 * bevel_w[..., None])
        rgb[:] = rgb * (1.0 - seam_w[..., None]) + c_mortar * seam_w[..., None]
        deep_crack = ed < (0.025 * crack_scale)
        rgb[deep_crack] = c_mortar_dp

        # Deep rocky shadow tucked under continuous heavy overhanging brow ridge + stubborn scowl!
        front_h = is_head & (Y < -0.075)
        eye_sock = front_h & ((((ax - 0.032) / 0.025) ** 2 + ((Z - 1.576) / 0.015) ** 2) < 1.0)
        rgb[eye_sock] = c_mortar_dp * 0.62 + c_bevel_dk * 0.38
        under_brow = front_h & (ax < 0.065) & (Z > 1.584) & (Z < 1.602)
        rgb[under_brow] = rgb[under_brow] * 0.50 + c_mortar_dp * 0.50

        lips = (FS == 8) & (Y < -0.095)
        rgb[lips] = c_rock_dk * 0.55 + c_bevel_dk * 0.45
        scowl_z = 1.507 - 0.0055 * np.clip(ax / 0.036, 0.0, 1.0) ** 1.6
        mouth_line = front_h & (ax < 0.038) & (np.abs(Z - scowl_z) < 0.0028) & (Y < -0.118)
        rgb[mouth_line] = c_mortar_dp

        # Classic Fantastic Four Cobalt-Blue Trunks & White Belt underpaint
        trunks = (Z >= 0.655) & (Z <= 0.960) & (ax < 0.235)
        rgb[trunks] = c_f4_blue
        trunk_side_seam = trunks & (np.abs(Y) < 0.014) & (ax > 0.14)
        trunk_hem = (Z >= 0.655) & (Z <= 0.672) & (ax < 0.235)
        rgb[trunk_side_seam | trunk_hem] = c_f4_blue_d
        belt_u = (Z >= 0.935) & (Z <= 0.985) & (ax < 0.235)
        rgb[belt_u] = c_f4_white

        return rgb

    hero.paint_body_uv_texture(
        "hero_thing", paint_thing, res=1024,
        roughness=0.86, metallic=0.0, coat=0.0, mobile_mat_type=0,
    )
    # Expressive bright comic sky-blue eyes shining out fiercely beneath his continuous craggy brow arch!
    _paint_custom_eyeballs(
        hero, sclera_hex="#f4f9ff", iris_hex="#38bdf8", pupil_hex="#081628",
        iris_thresh=0.805, pupil_thresh=0.945,
    )

    # 3. PBR Materials
    mat_rock_vc  = make_pbr_mat("ThingRockPlates", "#d97724", metallic=0.0, roughness=0.86, coat=0.0, specular=0.16, use_vertex_color=True, mobile_mat_type=0)
    mat_f4_blue  = make_pbr_mat("ThingF4Blue",     "#1d4ed8", metallic=0.0, roughness=0.76, coat=0.0, specular=0.22, mobile_mat_type=0)
    mat_f4_white = make_pbr_mat("ThingF4White",    "#f8fafc", metallic=0.0, roughness=0.68, coat=0.0, specular=0.24, mobile_mat_type=0)

    # 4. CONTINUOUS CRAGGY BROW ARCH + ~82 BROAD INTERLOCKING BEVELED 3D ROCK PLATES!
    _build_thing_3d_rock_plates(hero, mat_rock_vc)

    # 5. CLASSIC FANTASTIC FOUR COBALT-BLUE TRUNKS + CRISP WHITE BELT + SCULPTED CIRCULAR '4' BUCKLE!
    hero.extract_shell(
        "ThingF4Trunks",
        lambda rx, ry, rz, fs: (0.658 <= rz <= 0.954) and (abs(rx) < 0.225),
        mat_f4_blue, offset=0.007, thickness=0.010, smooth_iters=2,
    )
    hero.extract_shell(
        "ThingF4Belt",
        lambda rx, ry, rz, fs: (0.930 <= rz <= 0.992) and (abs(rx) < 0.232) and (fs in (1, 18, 19)),
        mat_f4_white, offset=0.011, thickness=0.012, smooth_iters=3,
    )
    _build_f4_belt_buckle(hero, mat_f4_white, mat_f4_blue)

    # 6. "IT'S CLOBBERIN' TIME!" — TIGHT COILED BRAWLER CROUCH (100% of rocky feet squarely INSIDE r<=0.40 plinth!)
    pose_angles = {
        "pelvis": (-12,  10, 0),
        "spine":  ( -8,  10, 0),
        "chest":  ( -6,  10, 0),
        "neck":   ( 10, -10, 0),
        "head":   ( 12, -20, 0),
    }
    ik_targets = {
        "leg.L": {
            "target": ( 0.165 * hs, -0.095 * hs, 0.08 * hs),
            "pole":   ( 0.440 * hs, -0.720 * hs, 0.45 * hs),
        },
        "leg.R": {
            "target": (-0.165 * hs,  0.095 * hs, 0.08 * hs),
            "pole":   (-0.440 * hs, -0.440 * hs, 0.45 * hs),
        },
        "arm.R": {
            # Coiled powerful right boulder fist pulled tightly at right flank ready to clobber!
            "target": (-0.42 * hs, -0.06 * hs, 0.94 * hs),
            "pole":   (-0.74 * hs,  0.42 * hs, 1.00 * hs),
            "hand_euler": (14.0, 0.0, 0.0),
        },
        "arm.L": {
            # Coiled massive left boulder fist slamming/bracing forward-wide (clear of '4' buckle & face!)
            "target": ( 0.36 * hs, -0.40 * hs, 0.98 * hs),
            "pole":   ( 0.72 * hs,  0.16 * hs, 1.00 * hs),
            "hand_euler": (-10.0, 0.0, 0.0),
        },
    }
    bones = hero.pose_and_finalize(
        pose_angles=pose_angles,
        target_scale=0.90,
        floor_z=0.058,
        pelvis_offset=(0.0, 0.0, -0.20 * hs),
        ik_targets=ik_targets,
        level_feet=("L", "R"),
        hand_twists={"R": 16.0, "L": -16.0},
    )
    _center_posed_hero_xy(hero, bones, foot_obj_filter=lambda n: "thingfootplates" in n.lower())

    # 7. SHATTERED NYC STREET SIDEWALK PLINTH (r = 0.395 <= 0.40, BOTH bare rocky feet 100% grounded!)
    mat_asphalt  = make_pbr_mat("ThingNYCAsphalt",  "#262b34", roughness=0.90, coat=0.0, specular=0.14, mobile_mat_type=0)
    mat_sidewalk = make_pbr_mat("ThingNYCSidewalk", "#757e8a", roughness=0.86, coat=0.0, specular=0.18, mobile_mat_type=0)
    mat_slab_dk  = make_pbr_mat("ThingNYCSlabDk",   "#505865", roughness=0.88, coat=0.0, specular=0.16, mobile_mat_type=0)
    mat_curb_yel = make_pbr_mat("ThingNYCCurbYel",  "#c89b2b", roughness=0.82, coat=0.0, specular=0.18, mobile_mat_type=0)
    mat_crack    = make_pbr_mat("ThingNYCCrack",    "#14171e", roughness=0.92, coat=0.0, specular=0.12, mobile_mat_type=0)

    # Lower dark NYC asphalt disc to 0.046 so non-overlapping shattered sidewalk slabs sit 12mm proud at z=0.058 (=floor_z!)
    hero.add_post_prop(_add_diorama_disc("ThingNYCBase", 0.395, 0.046, mat_asphalt, segs=22, z_base=0.0, bevel=0.008))

    thing_slabs = [
        ( 0.22, -0.08, mat_sidewalk), # Left bare rocky foot sidewalk slab
        (-0.21,  0.11, mat_sidewalk), # Right bare rocky foot sidewalk slab
        (-0.16, -0.26, mat_slab_dk),  # Front-SW cracked curb slab
        ( 0.16,  0.26, mat_slab_dk),  # Back-NE cracked sidewalk slab
    ]
    for slab_o in _add_fractured_slab_mosaic(
        "ThingSidewalkSlab", 0.382, 0.044, 0.058, thing_slabs, segs=22, half_gap=0.007, bevel=0.0025,
    ):
        hero.add_post_prop(slab_o)

    foot_l_b = hero.get_posed_mesh_bounds(lambda n: "thingfootplates_l" in n.lower())
    foot_r_b = hero.get_posed_mesh_bounds(lambda n: "thingfootplates_r" in n.lower())

    def _clear_of_thing_feet(px, py, margin=0.065):
        for fb in (foot_l_b, foot_r_b):
            if (fb["min"].x - margin <= px <= fb["max"].x + margin) and (fb["min"].y - margin <= py <= fb["max"].y + margin):
                return False
        return True

    rubble_items = [
        (-0.24, -0.20, 0.076, (0.115, 0.062, 0.038), ( 16, -20,  36), mat_curb_yel),
        ( 0.24,  0.18, 0.078, (0.098, 0.074, 0.038), (-18,  22, -30), mat_sidewalk),
        ( 0.03,  0.29, 0.074, (0.088, 0.062, 0.034), ( 22,  10,  18), mat_slab_dk),
        (-0.06, -0.29, 0.072, (0.082, 0.058, 0.032), (-20, -14, -24), mat_sidewalk),
        ( 0.29, -0.04, 0.074, (0.072, 0.054, 0.032), ( 14,  26,  12), mat_slab_dk),
        (-0.29,  0.04, 0.072, (0.070, 0.050, 0.030), (-16, -24, -14), mat_sidewalk),
    ]
    for ri, (rx, ry, rz, dims, rxyz, rmat) in enumerate(rubble_items):
        if not _clear_of_thing_feet(rx, ry, margin=0.062):
            continue
        hero.add_post_prop(add_faceted_box(
            f"ThingNYCRubble_{ri}", Vector((rx, ry, rz)), dims, rot_deg(*rxyz), rmat, bevel=0.005,
        ))

    ground_scene_objects(hero.all_objs, 0.0)
    _log_export_stats("hero_thing", hero.all_objs)
    export_hero_dual("hero_thing", hero.all_objs, models_dir, mobile_dir, mobile_target_tris=1950)
    if audit_dir:
        render_hero_verification_sheet(
            "hero_thing",
            os.path.join(models_dir, "hero_thing.glb"),
            os.path.join(audit_dir, "hero_thing_sheet.png"),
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
        ("villain_juggernaut", build_villain_juggernaut),
        ("hero_she_hulk",      build_hero_she_hulk),
        ("hero_thing",         build_hero_thing),
    ]
    for hid, fn in tasks:
        if only is None or hid in only:
            print(f"[GROUP 11] Building {hid}...")
            fn(models_dir, mobile_dir, audit_dir)
    print("[GROUP 11] DONE!")


if __name__ == "__main__":
    main()
