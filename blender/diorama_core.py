"""
HERO-TABLETOP — Full-3D Sculpted Tabletop Diorama Board Engine (Blender 5.2.1)

Builds museum-grade, contiguous Full-3D diorama game boards aligned 100% to the
tactical square grid (TILE_SIZE = 1.0, ELEV_H = 0.45) for both Desktop Three.js
(Draco GLB) and Mobile WebGL2 (MTH2 quantized vertex-colored JSON).

Exact Blender Z-up -> glTF/Three.js Y-up Coordinate Contract:
  - glTF export (export_yup=True) maps Blender (bx, by, bz) -> Three.js (bx, bz, -by)
  - Game grid (gx in 0..W-1, gy in 0..H-1):
      Three.js world: wx = gx - (W - 1)/2,  wz = gy - (H - 1)/2,  wy = elev * 0.45
      Blender world:  bx = gx - (W - 1)/2,  by = (H - 1)/2 - gy,  bz = elev * 0.45
  - Walkable top deck sits at bz = elev * 0.45 - 0.008 so miniatures at wy = elev * 0.45
    sit flush with zero Z-fighting against tile highlight overlays at wy = elev * 0.45 + 0.008.
  - Diorama board slab base sits down to bz = -0.38 resting cleanly atop the walnut
    gaming tabletop (top surface at wy = -0.40), allowing recessed lava/water/chasms
    to cut dramatically down into the board (bz = -0.28)!
"""

import json
import math
import os
import random
import bpy
import bmesh
from mathutils import Euler, Matrix, Vector

from sculpt_core import (
    _lin_to_srgb,
    add_faceted_box,
    add_faceted_cylinder,
    add_tapered_curve_mesh,
    apply_modifiers,
    clear_scene,
    hex_to_lin_rgba,
    hex_to_srgb,
    link_obj,
    make_empty,
    make_pbr_mat,
    rot_deg,
    set_smooth,
)

ELEV_H = 0.450
WALK_EPS = 0.008
SLAB_BOT_Z = -0.380
CHASM_Z = -0.260


def tile_xy(gx, gy, W, H):
    """Exact Blender (bx, by) center of game grid cell (gx, gy)."""
    return (gx - (W - 1) * 0.5, (H - 1) * 0.5 - gy)


def elev_z(elev):
    """Walkable top surface Z in Blender for elevation level 0, 1, or 2."""
    return elev * ELEV_H - WALK_EPS


def srgb_to_lin_rgb(r, g, b):
    def f(c):
        c = max(0.0, min(1.0, c))
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return (f(r), f(g), f(b))


def hex_vary(hex_str, delta=0.0, warm_shift=0.0):
    """Return sRGB (r,g,b) from hex with subtle brightness/warmth variation."""
    r, g, b = hex_to_srgb(hex_str)
    r = max(0.0, min(1.0, r + delta + warm_shift * 0.6))
    g = max(0.0, min(1.0, g + delta + warm_shift * 0.25))
    b = max(0.0, min(1.0, b + delta - warm_shift * 0.45))
    return (r, g, b)


def make_vcol_mat(name, roughness=0.78, metallic=0.0, emission_strength=0.0, alpha=1.0, mobile_mat_type=0):
    """Vertex-colored PBR material reading CORNER attribute 'Col' — 1 draw call for rich multi-tone surfaces!"""
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    vcol = nt.nodes.new("ShaderNodeVertexColor")
    vcol.layer_name = "Col"
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Specular IOR Level"].default_value = 0.22 if metallic < 0.2 else 0.55
    nt.links.new(vcol.outputs["Color"], bsdf.inputs["Base Color"])
    if emission_strength > 0.0:
        bsdf.inputs["Emission Strength"].default_value = emission_strength
        nt.links.new(vcol.outputs["Color"], bsdf.inputs["Emission Color"])
    if alpha < 0.99:
        bsdf.inputs["Alpha"].default_value = alpha
        if hasattr(mat, "surface_render_method"):
            mat.surface_render_method = 'BLENDED'
        elif hasattr(mat, "blend_method"):
            mat.blend_method = 'BLEND'
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    mat["mobile_mat_type"] = mobile_mat_type
    mat["mobile_hex"] = "#ffffff"
    return mat


def make_diorama_mat(name, hex_color, roughness=0.76, metallic=0.0, emission_hex=None, emission_strength=0.0, alpha=1.0, mobile_mat_type=None):
    """Crisp matte/metallic/emissive/translucent diorama material with proper mobile_mat_type tag."""
    if mobile_mat_type is None:
        if alpha < 0.98:
            mobile_mat_type = 4
        elif emission_strength > 0.25:
            mobile_mat_type = 3
        elif metallic >= 0.45:
            mobile_mat_type = 1
        else:
            mobile_mat_type = 0
    return make_pbr_mat(
        name,
        hex_color,
        metallic=metallic,
        roughness=roughness,
        specular=0.22 if metallic < 0.2 else 0.55,
        emission_hex=emission_hex,
        emission_strength=emission_strength,
        alpha=alpha,
        mobile_mat_type=mobile_mat_type,
    )


def make_textured_pbr_mat(
    name,
    albedo_path,
    normal_path=None,
    rough_path=None,
    emissive_path=None,
    metallic=0.0,
    roughness=0.78,
    normal_strength=0.90,
    emission_strength=0.0,
    mobile_mat_type=5,
    mobile_hex="#9a9588",
    use_vcol_ao=False,
):
    """
    Create a true PBR image-textured material (packed Albedo + Normal + Roughness + Emissive)
    that exports natively into glTF/GLB AND tags `mobile_mat_type` (5=board floor, 6=lava, 7=walls)
    for Mobile WebGL2 texture/triplanar rendering!
    When `use_vcol_ao=True`, multiplies `Base Color` by CORNER vertex color `Col` so baked
    ground-contact AO, crevice grime, and weathered shading render natively in Three.js!
    """
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Specular IOR Level"].default_value = 0.28 if metallic < 0.25 else 0.55

    def _load_img(path, colorspace):
        img = bpy.data.images.load(os.path.abspath(path), check_existing=True)
        try:
            img.colorspace_settings.name = colorspace
        except Exception:
            pass
        try:
            img.pack()
        except Exception:
            pass
        return img

    tex_alb = nt.nodes.new("ShaderNodeTexImage")
    tex_alb.image = _load_img(albedo_path, "sRGB")
    if use_vcol_ao:
        vcol = nt.nodes.new("ShaderNodeVertexColor")
        vcol.layer_name = "Col"
        mix_ao = nt.nodes.new("ShaderNodeMix")
        mix_ao.data_type = 'RGBA'
        mix_ao.blend_type = 'MULTIPLY'
        mix_ao.inputs["Factor"].default_value = 1.0
        nt.links.new(tex_alb.outputs["Color"], mix_ao.inputs["A"])
        nt.links.new(vcol.outputs["Color"], mix_ao.inputs["B"])
        nt.links.new(mix_ao.outputs["Result"], bsdf.inputs["Base Color"])
    else:
        nt.links.new(tex_alb.outputs["Color"], bsdf.inputs["Base Color"])

    if normal_path and os.path.exists(normal_path):
        tex_nrm = nt.nodes.new("ShaderNodeTexImage")
        tex_nrm.image = _load_img(normal_path, "Non-Color")
        nrm_node = nt.nodes.new("ShaderNodeNormalMap")
        nrm_node.inputs["Strength"].default_value = normal_strength
        nt.links.new(tex_nrm.outputs["Color"], nrm_node.inputs["Color"])
        nt.links.new(nrm_node.outputs["Normal"], bsdf.inputs["Normal"])

    if rough_path and os.path.exists(rough_path):
        tex_rgh = nt.nodes.new("ShaderNodeTexImage")
        tex_rgh.image = _load_img(rough_path, "Non-Color")
        nt.links.new(tex_rgh.outputs["Color"], bsdf.inputs["Roughness"])

    if emissive_path and os.path.exists(emissive_path) and emission_strength > 0.0:
        tex_em = nt.nodes.new("ShaderNodeTexImage")
        tex_em.image = _load_img(emissive_path, "sRGB")
        bsdf.inputs["Emission Strength"].default_value = emission_strength
        nt.links.new(tex_em.outputs["Color"], bsdf.inputs["Emission Color"])

    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    mat["mobile_mat_type"] = int(mobile_mat_type)
    mat["mobile_hex"] = mobile_hex
    if use_vcol_ao:
        mat["is_ao_textured"] = True
    return mat


def apply_board_planar_uv(obj, W, H, uv_name="UVMap"):
    """Assign exact world-space top-down board UVs: u=(bx+W/2)/W, v=(by+H/2)/H."""
    if obj is None or obj.type != "MESH":
        return obj
    me = obj.data
    bm = bmesh.new()
    bm.from_mesh(me)
    uv_layer = bm.loops.layers.uv.get(uv_name) or bm.loops.layers.uv.new(uv_name)
    mw = obj.matrix_world
    hw = W * 0.5
    hh = H * 0.5
    for f in bm.faces:
        for loop in f.loops:
            wp = mw @ loop.vert.co
            u = (wp.x + hw) / W
            v = (wp.y + hh) / H
            loop[uv_layer].uv = (u, v)
    bm.to_mesh(me)
    bm.free()
    me.update()
    return obj


def apply_box_uv(obj, scale=1.6, uv_name="UVMap"):
    """Assign seamless triplanar box-projected UVs in world space so walls/arches/stairs never stretch!"""
    if obj is None or obj.type != "MESH":
        return obj
    me = obj.data
    bm = bmesh.new()
    bm.from_mesh(me)
    uv_layer = bm.loops.layers.uv.get(uv_name) or bm.loops.layers.uv.new(uv_name)
    mw = obj.matrix_world
    rot3 = mw.to_3x3()
    inv_s = 1.0 / max(0.05, float(scale))
    for f in bm.faces:
        wn = (rot3 @ f.normal).normalized()
        ax, ay, az = abs(wn.x), abs(wn.y), abs(wn.z)
        for loop in f.loops:
            wp = mw @ loop.vert.co
            if az >= ax and az >= ay:
                loop[uv_layer].uv = (wp.x * inv_s, wp.y * inv_s)
            elif ay >= ax:
                loop[uv_layer].uv = (wp.x * inv_s, wp.z * inv_s)
            else:
                loop[uv_layer].uv = (wp.y * inv_s, wp.z * inv_s)
    bm.to_mesh(me)
    bm.free()
    me.update()
    return obj


def load_shared_pbr_mat(
    name,
    suite_prefix,
    tex_dir=None,
    metallic=0.0,
    roughness=0.78,
    normal_strength=0.95,
    mobile_mat_type=7,
    mobile_hex="#686460",
    use_vcol_ao=True,
):
    """Load one of the shared 512px weathered PBR suites from `diorama_tex/{suite_prefix}_*` with AO vertex-color multiply."""
    tdir = tex_dir or os.path.join(os.path.dirname(os.path.abspath(__file__)), "diorama_tex")
    alb = os.path.join(tdir, f"{suite_prefix}_albedo.jpg")
    nrm = os.path.join(tdir, f"{suite_prefix}_normal.png")
    rgh = os.path.join(tdir, f"{suite_prefix}_rough.jpg")
    return make_textured_pbr_mat(
        name,
        alb,
        nrm if os.path.exists(nrm) else None,
        rgh if os.path.exists(rgh) else None,
        metallic=metallic,
        roughness=roughness,
        normal_strength=normal_strength,
        mobile_mat_type=mobile_mat_type,
        mobile_hex=mobile_hex,
        use_vcol_ao=use_vcol_ao,
    )


def apply_box_uv_and_ao(
    obj,
    scale=1.6,
    ground_z=0.0,
    ao_range=0.38,
    ao_dark=0.34,
    underside_dark=0.28,
    top_lift=0.07,
    tint_srgb=(1.0, 1.0, 1.0),
    uv_name="UVMap",
):
    """
    Assign crisp world-space triplanar box UVs AND bake photoreal miniature Ambient Occlusion +
    ground-contact dirt/grime + subtle spatial weathering into CORNER attribute `Col`!
    Multiplies cleanly with `Base Color` texture in Three.js/glTF 2.0 (zero runtime FPS cost!).
    """
    if obj is None or obj.type != "MESH":
        return obj
    me = obj.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    uv_layer = bm.loops.layers.uv.get(uv_name) or bm.loops.layers.uv.new(uv_name)
    col_layer = bm.loops.layers.color.get("Col") or bm.loops.layers.color.new("Col")
    mw = obj.matrix_world
    rot3 = mw.to_3x3()
    inv_s = 1.0 / max(0.05, float(scale))

    # Pre-compute concave edge darkening per vertex (crevice AO!)
    vert_crevice = {}
    for v in bm.verts:
        conc = 0.0
        cnt = 0
        for e in v.link_edges:
            if len(e.link_faces) == 2:
                f0, f1 = e.link_faces[0], e.link_faces[1]
                # Measure if edge is concave (crevice) vs convex (exposed highlight)
                dot_n = f0.normal.dot(f1.normal)
                mid_diff = (f1.calc_center_median() - f0.calc_center_median())
                if mid_diff.dot(f0.normal) > 1e-4:
                    conc += max(0.0, 1.0 - dot_n) * 0.55
                else:
                    conc -= max(0.0, 1.0 - dot_n) * 0.08
                cnt += 1
        vert_crevice[v.index] = max(-0.08, min(0.35, conc / max(1, cnt)))

    tr, tg, tb = tint_srgb
    for f in bm.faces:
        wn = (rot3 @ f.normal).normalized()
        ax, ay, az = abs(wn.x), abs(wn.y), abs(wn.z)
        # Directional shading factor (underside darker, sunlit top edges crisp)
        dir_mul = 1.0
        if wn.z < -0.15:
            dir_mul -= underside_dark * min(1.0, -wn.z)
        elif wn.z > 0.55:
            dir_mul += top_lift * ((wn.z - 0.55) / 0.45)

        for loop in f.loops:
            v = loop.vert
            wp = mw @ v.co
            if az >= ax and az >= ay:
                loop[uv_layer].uv = (wp.x * inv_s, wp.y * inv_s)
            elif ay >= ax:
                loop[uv_layer].uv = (wp.x * inv_s, wp.z * inv_s)
            else:
                loop[uv_layer].uv = (wp.y * inv_s, wp.z * inv_s)

            # Ground-contact AO darkening (realistic grime near base / floor seam)
            h_above = wp.z - ground_z
            g_ao = 0.0
            if -0.05 <= h_above < ao_range:
                t = max(0.0, min(1.0, h_above / max(0.04, ao_range)))
                g_ao = ao_dark * (1.0 - t) * (1.0 - t)

            # Crevice AO + gentle organic macro variation
            crev = vert_crevice.get(v.index, 0.0)
            macro = 0.045 * math.sin(wp.x * 1.9 + wp.y * 1.3) * math.cos(wp.z * 2.7 - wp.x * 0.9)
            mul = max(0.38, min(1.12, dir_mul - g_ao - crev + macro))
            sr = max(0.0, min(1.0, tr * mul))
            sg = max(0.0, min(1.0, tg * mul))
            sb = max(0.0, min(1.0, tb * mul))
            loop[col_layer] = (*srgb_to_lin_rgb(sr, sg, sb), 1.0)

    bm.to_mesh(me)
    bm.free()
    me.update()
    return obj


def bake_miniature_ao_vcol(
    obj,
    base_hex,
    ground_z=0.0,
    ao_range=0.32,
    ao_dark=0.32,
    top_lift=0.10,
    underside_dark=0.26,
):
    """Bake hand-painted miniature crevice AO, ground grime & edge highlight into CORNER `Col` for solid-vcol props."""
    if obj is None or obj.type != "MESH":
        return obj
    return apply_box_uv_and_ao(
        obj,
        scale=1.6,
        ground_z=ground_z,
        ao_range=ao_range,
        ao_dark=ao_dark,
        underside_dark=underside_dark,
        top_lift=top_lift,
        tint_srgb=hex_to_srgb(base_hex),
    )


def _bm_add_vcol_quad(bm, col_layer, p0, p1, p2, p3, lin_rgba):
    v0 = bm.verts.new(Vector(p0))
    v1 = bm.verts.new(Vector(p1))
    v2 = bm.verts.new(Vector(p2))
    v3 = bm.verts.new(Vector(p3))
    f = bm.faces.new((v0, v1, v2, v3))
    for loop in f.loops:
        loop[col_layer] = lin_rgba
    return f


def _bm_add_vcol_box_top_bevel(bm, col_layer, cx, cy, z_bot, z_top, sx, sy, top_srgb, side_srgb, bevel_xy=0.032, bevel_z=0.024, include_sides=(True, True, True, True)):
    """
    Add a crisp carved architectural stone/steel tile slab from z_bot..z_top with
    chamfered top rim edges (creating physical mortar grooves between adjacent tiles!)
    and vertical walls only where exposed (include_sides: +X, -X, +Y, -Y).
    """
    hx, hy = sx * 0.5, sy * 0.5
    ix, iy = max(0.05, hx - bevel_xy), max(0.05, hy - bevel_xy)
    z_sh = max(z_bot, z_top - bevel_z)

    top_c = (*srgb_to_lin_rgb(*top_srgb), 1.0)
    rim_srgb = (top_srgb[0] * 0.72, top_srgb[1] * 0.72, top_srgb[2] * 0.72)
    rim_c = (*srgb_to_lin_rgb(*rim_srgb), 1.0)
    side_top_c = (*srgb_to_lin_rgb(*side_srgb), 1.0)
    side_bot_c = (*srgb_to_lin_rgb(side_srgb[0] * 0.62, side_srgb[1] * 0.62, side_srgb[2] * 0.62), 1.0)

    # Top inner flat face (walkable!)
    ti0 = bm.verts.new(Vector((cx - ix, cy - iy, z_top)))
    ti1 = bm.verts.new(Vector((cx + ix, cy - iy, z_top)))
    ti2 = bm.verts.new(Vector((cx + ix, cy + iy, z_top)))
    ti3 = bm.verts.new(Vector((cx - ix, cy + iy, z_top)))

    # Shoulder outer rim at z_sh
    so0 = bm.verts.new(Vector((cx - hx, cy - hy, z_sh)))
    so1 = bm.verts.new(Vector((cx + hx, cy - hy, z_sh)))
    so2 = bm.verts.new(Vector((cx + hx, cy + hy, z_sh)))
    so3 = bm.verts.new(Vector((cx - hx, cy + hy, z_sh)))

    f_top = bm.faces.new((ti0, ti1, ti2, ti3))
    for l in f_top.loops:
        l[col_layer] = top_c

    # 4 crisp chamfer bevels around tile perimeter (physical carved mortar groove!)
    for a, b, c, d in [
        (so0, so1, ti1, ti0),
        (so1, so2, ti2, ti1),
        (so2, so3, ti3, ti2),
        (so3, so0, ti0, ti3),
    ]:
        fb = bm.faces.new((a, b, c, d))
        for l in fb.loops:
            l[col_layer] = rim_c

    # Exposed vertical skirt walls (+X, -X, +Y, -Y)
    if z_sh > z_bot + 0.004:
        b0 = bm.verts.new(Vector((cx - hx, cy - hy, z_bot)))
        b1 = bm.verts.new(Vector((cx + hx, cy - hy, z_bot)))
        b2 = bm.verts.new(Vector((cx + hx, cy + hy, z_bot)))
        b3 = bm.verts.new(Vector((cx - hx, cy + hy, z_bot)))
        side_defs = [
            (include_sides[0], (b1, b2, so2, so1)),  # +X (East)
            (include_sides[1], (b3, b0, so0, so3)),  # -X (West)
            (include_sides[2], (b2, b3, so3, so2)),  # +Y (North)
            (include_sides[3], (b0, b1, so1, so0)),  # -Y (South)
        ]
        for inc, (va, vb, vc, vd) in side_defs:
            if not inc:
                continue
            fs = bm.faces.new((va, vb, vc, vd))
            for l in fs.loops:
                l[col_layer] = side_bot_c if l.vert in (va, vb) else side_top_c


def build_carved_board_surface(
    name,
    W,
    H,
    tile_specs,
    mat,
    mortar_mat=None,
    slab_bot_z=SLAB_BOT_Z,
    wall_mat=None,
    wall_uv_scale=1.6,
):
    """
    Build a unified, physically carved 3D tile-grid terrain mesh for an entire W x H board!
    When `wall_mat` is provided, top & chamfer faces use Slot 0 (`mat`) with exact top-down
    board planar UVs ((bx+W/2)/W, (by+H/2)/H) while exposed vertical riser walls use Slot 1
    (`wall_mat`) with crisp triplanar box UVs so stone/steel risers never stretch!
    """
    bm = bmesh.new()
    col_layer = bm.loops.layers.color.new("Col")
    uv_layer = bm.loops.layers.uv.new("UVMap")

    def get_z(gx, gy):
        sp = tile_specs.get((gx, gy))
        return sp['z_top'] if sp and sp.get('z_top') is not None else -99.0

    for gy in range(H):
        for gx in range(W):
            sp = tile_specs.get((gx, gy))
            if not sp or sp.get('z_top') is None:
                continue
            bx, by = tile_xy(gx, gy, W, H)
            zt = sp['z_top']
            zb = sp.get('z_bot', slab_bot_z)
            sh = sp.get('shrink', 0.008)
            bxy = sp.get('bevel_xy', 0.030)
            bz = sp.get('bevel_z', 0.020)
            inc_px = get_z(gx + 1, gy) < zt - 0.01
            inc_nx = get_z(gx - 1, gy) < zt - 0.01
            inc_py = get_z(gx, gy - 1) < zt - 0.01
            inc_ny = get_z(gx, gy + 1) < zt - 0.01
            low_zb = zb if (inc_px or inc_nx or inc_py or inc_ny) else max(zb, zt - 0.045)
            _bm_add_vcol_box_top_bevel(
                bm,
                col_layer,
                bx,
                by,
                low_zb,
                zt,
                1.0 - sh,
                1.0 - sh,
                sp['top_srgb'],
                sp['side_srgb'],
                bevel_xy=bxy,
                bevel_z=bz,
                include_sides=(True, True, True, True),
            )

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    # Assign crisp planar UVs to top/bevel faces and seamless box UVs (+ Slot 1) to vertical risers!
    hw = W * 0.5
    hh = H * 0.5
    inv_ws = 1.0 / max(0.05, float(wall_uv_scale))
    has_wall = wall_mat is not None
    for f in bm.faces:
        n = f.normal
        if n.z > 0.32:
            f.material_index = 0
            for loop in f.loops:
                p = loop.vert.co
                loop[uv_layer].uv = ((p.x + hw) / W, (p.y + hh) / H)
        else:
            f.material_index = 1 if has_wall else 0
            ax, ay = abs(n.x), abs(n.y)
            for loop in f.loops:
                p = loop.vert.co
                if ay >= ax:
                    loop[uv_layer].uv = (p.x * inv_ws, p.z * inv_ws)
                else:
                    loop[uv_layer].uv = (p.y * inv_ws, p.z * inv_ws)

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    link_obj(obj)
    obj.data.materials.append(mat)
    if has_wall:
        obj.data.materials.append(wall_mat)
    return obj


def build_sculpted_staircase(name, bx, by, z_low, z_high, direction, width, mat, steps=5, run=0.46, side_curbs=True, curb_mat=None):
    """
    Build a crisp sculpted stone/steel staircase rising from z_low to z_high.
    direction: '+X', '-X', '+Y', '-Y' (direction going UP the stairs, placed centered at (bx, by) at the boundary).
    """
    objs = []
    bm = bmesh.new()
    step_d = run / steps
    step_h = (z_high - z_low) / steps
    hw = width * 0.5

    def to_world(u, v, z):
        # u along climb direction (-run/2 .. +run/2), v across width (-hw .. +hw)
        if direction == '+X':
            return Vector((bx + u, by + v, z))
        if direction == '-X':
            return Vector((bx - u, by - v, z))
        if direction == '+Y':
            return Vector((bx - v, by + u, z))
        return Vector((bx + v, by - u, z))  # '-Y'

    hw_s = hw + 0.012 if side_curbs else hw
    for i in range(steps):
        u0 = -run * 0.5 + i * step_d
        u1 = -run * 0.5 + (i + 1) * step_d
        zs = z_low + (i + 1) * step_h
        if i == steps - 1:
            zs = min(zs, z_high - 0.008)
        zb = z_low - 0.02
        pts = [
            to_world(u0, -hw_s, zb), to_world(u1, -hw_s, zb), to_world(u1, hw_s, zb), to_world(u0, hw_s, zb),
            to_world(u0, -hw_s, zs), to_world(u1, -hw_s, zs), to_world(u1, hw_s, zs), to_world(u0, hw_s, zs),
        ]
        vs = [bm.verts.new(p) for p in pts]
        bm.faces.new((vs[4], vs[5], vs[6], vs[7]))
        bm.faces.new((vs[0], vs[3], vs[7], vs[4]))
        if not side_curbs:
            bm.faces.new((vs[0], vs[1], vs[5], vs[4]))
            bm.faces.new((vs[2], vs[3], vs[7], vs[6]))
        if i == steps - 1:
            bm.faces.new((vs[1], vs[2], vs[6], vs[5]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    link_obj(obj)
    obj.data.materials.append(mat)
    objs.append(obj)

    if side_curbs:
        cm = curb_mat or mat
        cw = 0.065
        for side_s in (-1.0, 1.0):
            bm2 = bmesh.new()
            v0 = side_s * (hw + cw * 0.5)
            pts = [
                to_world(-run * 0.5, v0 - cw * 0.5, z_low - 0.02),
                to_world(run * 0.5 + 0.02, v0 - cw * 0.5, z_low - 0.02),
                to_world(run * 0.5 + 0.02, v0 + cw * 0.5, z_low - 0.02),
                to_world(-run * 0.5, v0 + cw * 0.5, z_low - 0.02),
                to_world(-run * 0.5, v0 - cw * 0.5, z_low + 0.09),
                to_world(run * 0.5 + 0.02, v0 - cw * 0.5, z_high + 0.05),
                to_world(run * 0.5 + 0.02, v0 + cw * 0.5, z_high + 0.05),
                to_world(-run * 0.5, v0 + cw * 0.5, z_low + 0.09),
            ]
            vs = [bm2.verts.new(p) for p in pts]
            bm2.faces.new((vs[4], vs[5], vs[6], vs[7]))
            bm2.faces.new((vs[0], vs[3], vs[7], vs[4]))
            bm2.faces.new((vs[0], vs[1], vs[5], vs[4]))
            bm2.faces.new((vs[2], vs[3], vs[7], vs[6]))
            bm2.faces.new((vs[1], vs[2], vs[6], vs[5]))
            bmesh.ops.recalc_face_normals(bm2, faces=bm2.faces)
            m2 = bpy.data.meshes.new(f"{name}_Curb_{'R' if side_s > 0 else 'L'}")
            bm2.to_mesh(m2)
            bm2.free()
            o2 = bpy.data.objects.new(m2.name, m2)
            link_obj(o2)
            o2.data.materials.append(cm)
            objs.append(o2)

    return objs


def build_diorama_metallic_frame(prefix, W, H, frame_mat, glow_mat, accent_mat=None, z_bot=SLAB_BOT_Z, z_top=0.04, rim_w=0.38, led_z=-0.16, led_h=0.045):
    """
    Build a museum-grade beveled metallic diorama board frame surrounding W x H
    with glowing perimeter LED channel bars and armored corner bolsters!
    """
    objs = []
    hw = W * 0.5
    hh = H * 0.5
    ow = W + rim_w * 2.0
    oh = H + rim_w * 2.0
    h_tot = z_top - z_bot
    zc = (z_top + z_bot) * 0.5

    # Bottom solid under-tray so no gaps ever appear under recessed floors
    objs.append(add_faceted_box(
        f"{prefix}_UnderTray",
        Vector((0.0, 0.0, z_bot + 0.04)),
        (ow - 0.04, oh - 0.04, 0.08),
        None,
        frame_mat,
        bevel=0.015,
    ))

    # 4 perimeter beveled walls
    objs.append(add_faceted_box(f"{prefix}_RimN", Vector((0.0, hh + rim_w * 0.5, zc)), (ow, rim_w, h_tot), None, frame_mat, bevel=0.024))
    objs.append(add_faceted_box(f"{prefix}_RimS", Vector((0.0, -(hh + rim_w * 0.5), zc)), (ow, rim_w, h_tot), None, frame_mat, bevel=0.024))
    objs.append(add_faceted_box(f"{prefix}_RimE", Vector((hw + rim_w * 0.5, 0.0, zc)), (rim_w, H, h_tot), None, frame_mat, bevel=0.024))
    objs.append(add_faceted_box(f"{prefix}_RimW", Vector((-(hw + rim_w * 0.5), 0.0, zc)), (rim_w, H, h_tot), None, frame_mat, bevel=0.024))

    # Glowing perimeter LED strip inset along all 4 outer sides
    objs.append(add_faceted_box(f"{prefix}_LedN", Vector((0.0, hh + rim_w + 0.008, led_z)), (ow - 0.42, 0.026, led_h), None, glow_mat, bevel=0.004))
    objs.append(add_faceted_box(f"{prefix}_LedS", Vector((0.0, -(hh + rim_w + 0.008), led_z)), (ow - 0.42, 0.026, led_h), None, glow_mat, bevel=0.004))
    objs.append(add_faceted_box(f"{prefix}_LedE", Vector((hw + rim_w + 0.008, 0.0, led_z)), (0.026, oh - 0.42, led_h), None, glow_mat, bevel=0.004))
    objs.append(add_faceted_box(f"{prefix}_LedW", Vector((-(hw + rim_w + 0.008), 0.0, led_z)), (0.026, oh - 0.42, led_h), None, glow_mat, bevel=0.004))

    # 4 corner metallic bolsters
    am = accent_mat or frame_mat
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            cx = sx * (hw + rim_w * 0.52)
            cy = sy * (hh + rim_w * 0.52)
            objs.append(add_faceted_box(
                f"{prefix}_Corner_{'E' if sx > 0 else 'W'}{'N' if sy > 0 else 'S'}",
                Vector((cx, cy, zc + 0.015)),
                (rim_w * 1.15, rim_w * 1.15, h_tot + 0.03),
                None,
                am,
                bevel=0.026,
            ))

    return objs


def export_diorama_dual(diorama_id, objs, models_dir, mobile_dir, mobile_keep_exact_prefixes=(), mobile_max_verts=32000):
    """
    Export Full-3D Diorama Board as BOTH:
      1. High-detail Desktop PBR GLB (`public/models/<diorama_id>.glb`)
      2. Quantized Mobile WebGL2 JSON (`blender/mobile_meshes/<diorama_id>.json`, Uint16-safe!)
    Preserves crisp architectural slabs/bridges/frames without decimation while cleanly
    decimating only dense organic sub-meshes if needed to stay under mobile_max_verts.
    """
    root = make_empty("DioramaRoot")
    mesh_objs = [o for o in objs if o is not None and o.type == 'MESH' and len(o.data.polygons) > 0]
    for o in mesh_objs:
        if o.parent is None:
            o.parent = root

    bpy.context.view_layer.update()
    glb_path = os.path.join(models_dir, f"{diorama_id}.glb")
    os.makedirs(models_dir, exist_ok=True)
    bpy.ops.export_scene.gltf(
        filepath=glb_path,
        export_format='GLB',
        export_yup=True,
        export_materials='EXPORT',
        export_image_format='AUTO',
        export_vertex_color='MATERIAL',
        export_all_vertex_colors=False,
        export_normals=True,
        export_apply=False,
    )
    tot_d_verts = sum(len(o.data.vertices) for o in mesh_objs)
    tot_d_tris = sum(sum(max(1, len(p.vertices) - 2) for p in o.data.polygons) for o in mesh_objs)
    print(f"[DIORAMA GLB] {glb_path} ({tot_d_verts} verts, {tot_d_tris} tris, {len(mesh_objs)} parts)")

    if not mobile_dir:
        return

    # Decide if organic high-poly sub-meshes need gentle decimation to stay comfortably <= mobile_max_verts
    exact_verts = 0
    dec_verts = 0
    for o in mesh_objs:
        nv = len(o.data.vertices)
        is_exact = any(o.name.startswith(p) for p in mobile_keep_exact_prefixes) or nv <= 160
        if is_exact:
            exact_verts += nv
        else:
            dec_verts += nv
    avail_for_dec = max(2000, mobile_max_verts - exact_verts)
    dec_ratio = min(1.0, avail_for_dec / max(1, dec_verts))

    positions = []
    normals = []
    colors = []
    indices = []

    for orig in mesh_objs:
        dup = orig.copy()
        dup.data = orig.data.copy()
        bpy.context.scene.collection.objects.link(dup)

        is_exact = any(orig.name.startswith(p) for p in mobile_keep_exact_prefixes) or len(dup.data.vertices) <= 160
        if (not is_exact) and dec_ratio < 0.96 and len(dup.data.polygons) > 120:
            dc = dup.modifiers.new("DioramaMobDec", 'DECIMATE')
            dc.ratio = max(0.18, min(0.92, dec_ratio))
            apply_modifiers(dup)

        bm = bmesh.new()
        bm.from_mesh(dup.data)
        bmesh.ops.triangulate(bm, faces=bm.faces)
        bm.to_mesh(dup.data)
        bm.free()
        dup.data.update()

        mats_list = list(dup.data.materials)
        def _mat_info(midx):
            m = mats_list[midx] if (0 <= midx < len(mats_list)) else (mats_list[0] if mats_list else None)
            mt = int(m.get("mobile_mat_type", 0)) if m else 0
            fh = str(m.get("mobile_hex", "#cccccc")) if m else "#cccccc"
            is_ao = bool(m.get("is_ao_textured", False)) if m else False
            return mt, hex_to_srgb(fh), is_ao

        col_attr = dup.data.color_attributes.get("Col")
        mw = dup.matrix_world
        rot3 = mw.to_3x3().inverted_safe().transposed()

        if col_attr is not None and col_attr.domain == 'CORNER':
            # Preserve razor-sharp per-face color & material seams via unique (vert, quantColor, matType) split!
            vert_map = {}
            for poly in dup.data.polygons:
                if len(poly.vertices) != 3:
                    continue
                p_mat_type, (fbr, fbg, fbb), p_is_ao = _mat_info(poly.material_index)
                tri_i = []
                for li in poly.loop_indices:
                    vi = dup.data.loops[li].vertex_index
                    rgba = col_attr.data[li].color
                    sr = _lin_to_srgb(rgba[0])
                    sg = _lin_to_srgb(rgba[1])
                    sb = _lin_to_srgb(rgba[2])
                    if p_is_ao:
                        sr *= fbr
                        sg *= fbg
                        sb *= fbb
                    cr = max(0, min(255, int(round(sr * 255))))
                    cg = max(0, min(255, int(round(sg * 255))))
                    cb = max(0, min(255, int(round(sb * 255))))
                    key = (vi, cr >> 2, cg >> 2, cb >> 2, p_mat_type)
                    out_vi = vert_map.get(key)
                    if out_vi is None:
                        out_vi = len(positions) // 3
                        vert_map[key] = out_vi
                        wp = mw @ dup.data.vertices[vi].co
                        wn = (rot3 @ dup.data.vertices[vi].normal).normalized()
                        positions.extend((
                            max(-32767, min(32767, int(round(wp.x * 1000)))),
                            max(-32767, min(32767, int(round(wp.z * 1000)))),
                            max(-32767, min(32767, int(round(-wp.y * 1000)))),
                        ))
                        normals.extend((
                            max(-127, min(127, int(round(wn.x * 127)))),
                            max(-127, min(127, int(round(wn.z * 127)))),
                            max(-127, min(127, int(round(-wn.y * 127)))),
                        ))
                        colors.extend((cr, cg, cb, p_mat_type))
                    tri_i.append(out_vi)
                indices.extend(tri_i)
        elif len(mats_list) > 1:
            vert_map = {}
            for poly in dup.data.polygons:
                if len(poly.vertices) != 3:
                    continue
                p_mat_type, (fbr, fbg, fbb), _ = _mat_info(poly.material_index)
                cr_fb = max(0, min(255, int(round(fbr * 255))))
                cg_fb = max(0, min(255, int(round(fbg * 255))))
                cb_fb = max(0, min(255, int(round(fbb * 255))))
                tri_i = []
                for vi in poly.vertices:
                    key = (vi, poly.material_index)
                    out_vi = vert_map.get(key)
                    if out_vi is None:
                        out_vi = len(positions) // 3
                        vert_map[key] = out_vi
                        v = dup.data.vertices[vi]
                        wp = mw @ v.co
                        wn = (rot3 @ v.normal).normalized()
                        positions.extend((
                            max(-32767, min(32767, int(round(wp.x * 1000)))),
                            max(-32767, min(32767, int(round(wp.z * 1000)))),
                            max(-32767, min(32767, int(round(-wp.y * 1000)))),
                        ))
                        normals.extend((
                            max(-127, min(127, int(round(wn.x * 127)))),
                            max(-127, min(127, int(round(wn.z * 127)))),
                            max(-127, min(127, int(round(-wn.y * 127)))),
                        ))
                        colors.extend((cr_fb, cg_fb, cb_fb, p_mat_type))
                    tri_i.append(out_vi)
                indices.extend(tri_i)
        else:
            mat_type, (fb_r, fb_g, fb_b), _ = _mat_info(0)
            base_idx = len(positions) // 3
            cr_fb = max(0, min(255, int(round(fb_r * 255))))
            cg_fb = max(0, min(255, int(round(fb_g * 255))))
            cb_fb = max(0, min(255, int(round(fb_b * 255))))
            for vi, v in enumerate(dup.data.vertices):
                wp = mw @ v.co
                wn = (rot3 @ v.normal).normalized()
                positions.extend((
                    max(-32767, min(32767, int(round(wp.x * 1000)))),
                    max(-32767, min(32767, int(round(wp.z * 1000)))),
                    max(-32767, min(32767, int(round(-wp.y * 1000)))),
                ))
                normals.extend((
                    max(-127, min(127, int(round(wn.x * 127)))),
                    max(-127, min(127, int(round(wn.z * 127)))),
                    max(-127, min(127, int(round(-wn.y * 127)))),
                ))
                if col_attr is not None:
                    rgba = col_attr.data[vi].color
                    colors.extend((
                        max(0, min(255, int(round(_lin_to_srgb(rgba[0]) * 255)))),
                        max(0, min(255, int(round(_lin_to_srgb(rgba[1]) * 255)))),
                        max(0, min(255, int(round(_lin_to_srgb(rgba[2]) * 255)))),
                        mat_type,
                    ))
                else:
                    colors.extend((cr_fb, cg_fb, cb_fb, mat_type))
            for poly in dup.data.polygons:
                if len(poly.vertices) == 3:
                    a, b_i, c_i = poly.vertices
                    indices.extend((base_idx + a, base_idx + b_i, base_idx + c_i))

        bpy.data.objects.remove(dup, do_unlink=True)

    v_count = len(positions) // 3
    if v_count > 65535:
        raise RuntimeError(f"Diorama {diorama_id} mobile vCount={v_count} exceeds Uint16 max 65535!")

    os.makedirs(mobile_dir, exist_ok=True)
    json_path = os.path.join(mobile_dir, f"{diorama_id}.json")
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump({
            "vCount": v_count,
            "tCount": len(indices) // 3,
            "pos": positions,
            "norm": normals,
            "col": colors,
            "idx": indices,
        }, f, separators=(",", ":"))
    print(f"[DIORAMA MOBILE] {json_path} ({v_count} verts, {len(indices)//3} tris)")


def render_diorama_audit_sheet(glb_path, out_png_path, W, H, sample_markers=None, models_dir=None):
    """
    Render a crisp 2x2 4-panel studio diorama audit sheet (1600x1000) showing:
      TL: Hero 3/4 Isometric Overview  | TR: Opposite 3/4 Back Overview
      BL: Low Dramatic Tabletop Angle  | BR: High Top-Down Tactical Grid Check
    Optionally drops miniature scale stand-ins at `sample_markers = [(gx, gy, elev, hex_color), ...]`
    so exact tile alignment, elevation height, and miniature scale are visually verified!
    """
    try:
        from PIL import Image, ImageDraw
        has_pil = True
    except ImportError:
        import numpy as np
        has_pil = False

    clear_scene()
    scene = bpy.context.scene
    scene.render.engine = 'BLENDER_EEVEE'
    if hasattr(scene, 'eevee') and hasattr(scene.eevee, 'taa_render_samples'):
        scene.eevee.taa_render_samples = 24
    scene.view_settings.view_transform = 'AgX' if 'AgX' in [i.identifier for i in scene.view_settings.bl_rna.properties['view_transform'].enum_items] else 'Filmic'
    scene.view_settings.look = 'None'
    scene.view_settings.exposure = 0.15

    # Dark walnut studio backdrop & tabletop surface at z = -0.40
    world = bpy.data.worlds.new("DioramaAuditWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.04, 0.052, 0.08, 1.0)
        bg.inputs["Strength"].default_value = 0.85

    m_wood = make_diorama_mat("AuditWalnut", "#3b2416", roughness=0.72)
    add_faceted_box("AuditTable", Vector((0.0, 0.0, -0.70)), (W + 18.0, H + 18.0, 0.60), None, m_wood, bevel=0.0)

    def _light(name, ltype, energy, color, loc, rot_eul, size=8.0):
        ld = bpy.data.lights.new(name, type=ltype)
        ld.energy = energy
        ld.color = color
        if ltype == 'AREA':
            ld.size = size
        lo = bpy.data.objects.new(name, ld)
        link_obj(lo, loc=loc, rot=rot_eul)

    _light("KeySun", 'SUN', 2.9, (1.0, 0.96, 0.89), (0, 0, 14), (math.radians(44), math.radians(16), math.radians(-32)))
    _light("FillArea", 'AREA', 1200.0, (0.76, 0.87, 1.0), (-12.0, -10.0, 10.0), (math.radians(52), 0, math.radians(-42)), size=12.0)
    _light("RimArea", 'AREA', 1400.0, (0.68, 0.86, 1.0), (10.0, 12.0, 9.0), (math.radians(-48), 0, math.radians(145)), size=12.0)

    bpy.ops.import_scene.gltf(filepath=glb_path)

    # Drop scale-accurate miniature bases + hero stand-ins on key tiles to visually prove grid alignment!
    if sample_markers:
        for idx, (gx, gy, ev, col_hex) in enumerate(sample_markers):
            bx, by = tile_xy(gx, gy, W, H)
            bz = ev * ELEV_H
            m_base = make_diorama_mat(f"MarkerBase_{idx}", "#111827", roughness=0.45)
            m_ring = make_diorama_mat(f"MarkerRing_{idx}", col_hex, roughness=0.35, emission_hex=col_hex, emission_strength=0.6)
            add_faceted_cylinder(f"MarkDisc_{idx}", Vector((bx, by, bz + 0.07)), 0.41, 0.36, 0.14, None, m_base, segs=24)
            add_faceted_cylinder(f"MarkRim_{idx}", Vector((bx, by, bz + 0.145)), 0.38, 0.38, 0.02, None, m_ring, segs=24)
            add_faceted_cylinder(f"MarkFig_{idx}", Vector((bx, by, bz + 0.62)), 0.17, 0.12, 0.92, None, m_ring, segs=12)

    span = max(W, H)
    cam_d = bpy.data.cameras.new("AuditCam")
    cam_d.lens = 38
    cam_d.clip_end = 200.0
    cam_o = bpy.data.objects.new("AuditCam", cam_d)
    link_obj(cam_o)
    scene.camera = cam_o

    views = [
        ("HERO 3/4 FRONT", Vector((span * 0.72, -span * 0.92, span * 0.78)), Vector((0.0, 0.0, 0.15)), 38),
        ("OPPOSITE 3/4 BACK", Vector((-span * 0.72, span * 0.92, span * 0.78)), Vector((0.0, 0.0, 0.15)), 38),
        ("LOW TABLETOP ANGLE", Vector((span * 0.38, -span * 1.05, span * 0.34)), Vector((0.0, 0.0, 0.25)), 42),
        ("TOP-DOWN TACTICAL GRID", Vector((0.0, -span * 0.16, span * 1.48)), Vector((0.0, 0.0, 0.0)), 44),
    ]

    scene.render.resolution_x = 800
    scene.render.resolution_y = 500
    scene.render.image_settings.file_format = 'PNG'
    tmp_dir = os.path.dirname(out_png_path)
    os.makedirs(tmp_dir, exist_ok=True)

    stem = os.path.splitext(os.path.basename(out_png_path))[0]
    if has_pil:
        panel_imgs = []
        for vi, (label, pos, tgt, lens) in enumerate(views):
            cam_d.lens = lens
            cam_o.location = pos
            cam_o.rotation_euler = (tgt - pos).to_track_quat('-Z', 'Y').to_euler()
            tmp_p = os.path.join(tmp_dir, f"_tmp_{stem}_{vi}.png")
            scene.render.filepath = tmp_p
            bpy.ops.render.render(write_still=True)
            im = Image.open(tmp_p).convert("RGB")
            draw = ImageDraw.Draw(im)
            draw.rectangle([10, 10, 235, 34], fill=(12, 18, 30))
            draw.text((18, 16), label, fill=(248, 250, 252))
            panel_imgs.append(im)
            try:
                os.remove(tmp_p)
            except OSError:
                pass

        sheet = Image.new("RGB", (1600, 1000), (15, 23, 42))
        sheet.paste(panel_imgs[0], (0, 0))
        sheet.paste(panel_imgs[1], (800, 0))
        sheet.paste(panel_imgs[2], (0, 500))
        sheet.paste(panel_imgs[3], (800, 500))
        sheet.save(out_png_path)
    else:
        # Native Blender + NumPy 2x2 compositor fallback (zero PIL dependency!)
        canvas = np.zeros((1000, 1600, 4), dtype=np.float32)
        canvas[:, :, 3] = 1.0
        offsets = [(500, 0), (500, 800), (0, 0), (0, 800)]  # bottom-up: TL, TR, BL, BR
        accent_cols = [
            (0.08, 0.72, 0.65, 1.0),
            (0.96, 0.62, 0.05, 1.0),
            (0.23, 0.51, 0.96, 1.0),
            (0.94, 0.27, 0.27, 1.0),
        ]
        for vi, (label, pos, tgt, lens) in enumerate(views):
            cam_d.lens = lens
            cam_o.location = pos
            cam_o.rotation_euler = (tgt - pos).to_track_quat('-Z', 'Y').to_euler()
            tmp_p = os.path.join(tmp_dir, f"_tmp_{stem}_{vi}.png")
            scene.render.filepath = tmp_p
            bpy.ops.render.render(write_still=True)
            img_b = bpy.data.images.load(tmp_p)
            px = np.empty(800 * 500 * 4, dtype=np.float32)
            img_b.pixels.foreach_get(px)
            arr = px.reshape((500, 800, 4))
            arr[466:490, 10:210, :] = (0.04, 0.06, 0.11, 1.0)
            arr[466:490, 10:16, :] = accent_cols[vi]
            ry, rx = offsets[vi]
            canvas[ry:ry + 500, rx:rx + 800, :] = arr
            bpy.data.images.remove(img_b)
            try:
                os.remove(tmp_p)
            except OSError:
                pass
        canvas[499:501, :, :] = (0.06, 0.09, 0.16, 1.0)
        canvas[:, 799:801, :] = (0.06, 0.09, 0.16, 1.0)
        sheet_img = bpy.data.images.new(f"DioramaAuditSheet_{stem}", width=1600, height=1000, alpha=False)
        sheet_img.pixels.foreach_set(canvas.ravel())
        sheet_img.filepath_raw = out_png_path
        sheet_img.file_format = 'PNG'
        sheet_img.save()
        bpy.data.images.remove(sheet_img)
    print(f"[DIORAMA AUDIT SHEET] {out_png_path}")
