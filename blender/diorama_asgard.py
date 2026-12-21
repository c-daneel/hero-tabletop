"""
HERO-TABLETOP — Full-3D Sculpted Tabletop Diorama Board:
ASGARD BIFROST BRIDGE (18x12) — AAA Textured PBR + Baked Miniature AO Edition

Museum-grade sculpted Golden Asgardian Rainbow Bridge diorama built strictly to the
diorama_core.py 18x12 tactical square grid contract (TILE_SIZE=1.0, ELEV_H=0.45) and
crafted to match the approved concept art 10/10:
  1. Deep Glossy Cosmic Starfield Nebula Resin Base Slab (`W + 1.56m` wide, extending
     `1.38m` beyond BOTH North & South bridge edges, top stepped cleanly at `z = -0.050`,
     down to `SLAB_BOT_Z = -0.380`), skinned in `asgard_space_albedo.jpg` +
     `asgard_space_emissive.jpg` (`roughness=0.14`, `emission_strength=0.72`, glossy
     epoxy clearcoat) with dark indigo-black beveled outer slab base (`shared_black_marble`
     + box UV + baked AO).
  2. Vivid Luminous Prismatic Rainbow Crystal Bridge Floor (`asgard_board_*`, low
     `roughness=0.22`, `emission_strength=0.58`, glossy crystal coat) with gilded Nordic
     grid bevels and cream veined-marble risers (`shared_limestone_artdeco`).
  3. Continuous Ornate Antique-Gold Filigree Bridge Balustrades (`metallic=0.84,
     roughness=0.30`, baked miniature AO in `#b8892c`) along BOTH North (`by = +6.12`)
     and South (`by = -6.12`, sleek height strictly `z <= 0.138m` on South for wide-open
     camera sightlines!) plus West/East returns — featuring recessed dark sapphire-blue
     enamel panels, sculpted Norse medallion & scroll tracery, carved square gold piers
     every 2 tiles, and overhanging molded top handrails!
  4. Twin Monumental Feathered-Wing Golden Asgardian End-Arches (`West bx <= -9.12` &
     `East bx >= +9.12`): bold carved Romanesque/Norse arch rings (`crown ~ 2.20m`) with
     stepped architrave moldings, glowing cyan runic piers, and soaring 3-tier sculpted
     golden feathered eagle wings curving powerfully upward to `z ~ 2.66m`!
  5. All 16 Elevated Veined-Marble & Antique-Gold Overlook Platforms & Central Overpasses
     (`elev_z(1) = 0.442`): skinned in `shared_limestone_artdeco` + `apply_box_uv_and_ao`,
     carved arched stone-and-gold flanks, ornate marble-and-gold baluster railings
     (`>= 0.442m` from tile center), and golden-stepped veined-marble staircases!
  6. 10 Hero Blocking Landmarks (`<= 0.480m` half-extent per tile):
       * 6 Tall Golden Winged Runic Pillars at (4,2), (9,3), (13,2), (4,9), (8,8), (13,9):
         stepped marble-and-gold obelisk columns (`#c49530` miniature AO + recessed dark
         bronze lancet niche), vivid glowing cyan Norse rune glyphs (`#22d3ee`, `emission=1.55`),
         crowned by sweeping 3-tier feathered golden eagle wing crests!
       * 4 Ornate Golden Eternal Flame Braziers at (5,5), (8,4), (9,7), (12,6):
         octagonal veined-marble & antique-gold pedestals, 4 scrolled buttress legs, fluted
         goblet fire-bowls holding rich multi-layered fiery amber-orange flames
         (`#ea580c` at `1.35`, `#f59e0b` at `1.60`, `#fbbf24` at `1.72` — ACES-safe, never
         bleached white!).
  7. 16 Rim-Clustered Hindering Cover Tiles (`z <= 0.340m`, center `r >= 0.285m` clear,
     >= 12mm separation zero Z-fighting): fallen antique-gold amphora urns spilling gold
     coins & marble shards, cracked rune-carved golden stone tablets, broken cream-marble
     balustrade fragments, and leaning circular bronze-and-gold Asgardian war shields!

Outputs:
  - D:\\heroclix\\public\\models\\diorama_asgard.glb  (Draco optimized)
  - D:\\heroclix\\blender\\mobile_meshes\\diorama_asgard.json  (< 32,000 verts, Uint16-safe!)
  - D:\\heroclix\\qa-artifacts\\diorama_audit\\asgard_audit.png
"""

import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
SCRIPTS_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, "..", "scripts"))
for _p in (SCRIPT_DIR, SCRIPTS_ROOT):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from sculpt_core import (
    clear_scene,
    link_obj,
    rot_deg,
    set_smooth,
)
from diorama_core import (
    ELEV_H,
    SLAB_BOT_Z,
    WALK_EPS,
    apply_box_uv,
    apply_box_uv_and_ao,
    bake_miniature_ao_vcol,
    build_carved_board_surface,
    elev_z,
    export_diorama_dual,
    hex_vary,
    load_shared_pbr_mat,
    make_diorama_mat,
    make_textured_pbr_mat,
    make_vcol_mat,
    render_diorama_audit_sheet,
    srgb_to_lin_rgb,
    tile_xy,
)
from optimize_glbs import optimize_one

# ---------------------------------------------------------------------------
# Exact 18x12 Tactical Grid Contract (from src/game/map.ts -> asgard_bifrost)
# ---------------------------------------------------------------------------
W = 18
H = 12

TEX_DIR = os.path.join(SCRIPT_DIR, "diorama_tex")

NW_BASTION = [(2, 3), (2, 4)]
NE_BASTION = [(15, 3), (15, 4)]
SW_BASTION = [(2, 7), (2, 8)]
SE_BASTION = [(15, 7), (15, 8)]
WEST_DECK = [(6, 5), (6, 6)]
EAST_DECK = [(11, 5), (11, 6)]
WEST_BRIDGEHEAD = [(0, 5), (0, 6)]
EAST_BRIDGEHEAD = [(17, 5), (17, 6)]

ELEV_TILES = set(
    NW_BASTION + NE_BASTION + SW_BASTION + SE_BASTION
    + WEST_DECK + EAST_DECK + WEST_BRIDGEHEAD + EAST_BRIDGEHEAD
)

# 100% point-symmetric 6 Winged Runic Pillars (3 North flank + 3 South flank)
# + 4 Eternal Flame Braziers spaced gracefully down the central Bifrost avenue!
WINGED_PILLAR_TILES = [(4, 2), (9, 3), (13, 2), (4, 9), (8, 8), (13, 9)]
BRAZIER_TILES = [(5, 5), (8, 4), (9, 7), (12, 6)]
BLOCKING_TILES = set(WINGED_PILLAR_TILES + BRAZIER_TILES)

HINDERING_TILES = [
    (3, 5), (14, 6), (3, 6), (14, 5),
    (7, 2), (10, 9), (7, 9), (10, 2),
    (7, 5), (10, 6), (7, 6), (10, 5),
    (1, 2), (16, 9), (1, 9), (16, 2),
]

assert len(ELEV_TILES) == 16
assert len(WINGED_PILLAR_TILES) == 6
assert len(BRAZIER_TILES) == 4
assert len(BLOCKING_TILES) == 10
assert len(set(HINDERING_TILES)) == 16
assert not (ELEV_TILES & BLOCKING_TILES)
assert not (ELEV_TILES & set(HINDERING_TILES))
assert not (BLOCKING_TILES & set(HINDERING_TILES))


# ---------------------------------------------------------------------------
# Lean Sculptural BMesh Primitives + Baked PBR/AO Finalizers
# ---------------------------------------------------------------------------

def bm_to_obj(
    bm,
    name,
    mat,
    smooth=False,
    recalc=True,
    box_uv_ao=None,
    vcol_ao=None,
):
    """
    Convert BMesh to Blender Object and optionally apply either:
      - `box_uv_ao = dict(scale=..., ground_z=..., ...)` for shared PBR textured stone/marble/wood
      - `vcol_ao = dict(base_hex=..., ground_z=..., ...)` for hand-painted metallic/enamel AO!
    """
    if recalc:
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    link_obj(obj)
    obj.data.materials.append(mat)
    if smooth:
        set_smooth(obj)
    if box_uv_ao is not None:
        apply_box_uv_and_ao(obj, **box_uv_ao)
    elif vcol_ao is not None:
        bake_miniature_ao_vcol(obj, **vcol_ao)
    return obj


def bm_append_box(bm, center, size, rot_mat3=None, bevel=0.0, top_scale=1.0):
    """Append a clean architectural box (optional 1-seg bevel or trapezoidal top taper)."""
    if bevel > 0.0:
        tmp = bmesh.new()
        bmesh.ops.create_cube(tmp, size=1.0)
        bmesh.ops.scale(tmp, vec=Vector(size), verts=tmp.verts)
        bmesh.ops.bevel(
            tmp, geom=list(tmp.edges), offset=bevel, segments=1,
            affect='EDGES', clamp_overlap=True,
        )
        rm = rot_mat3.to_4x4() if rot_mat3 is not None else Matrix.Identity(4)
        bmesh.ops.transform(tmp, matrix=Matrix.Translation(Vector(center)) @ rm, verts=tmp.verts)
        bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces)
        vmap = [bm.verts.new(v.co) for v in tmp.verts]
        for f in tmp.faces:
            bm.faces.new([vmap[v.index] for v in f.verts])
        tmp.free()
        return

    hx, hy, hz = size[0] * 0.5, size[1] * 0.5, size[2] * 0.5
    ts = top_scale
    local = [
        Vector((-hx, -hy, -hz)), Vector((hx, -hy, -hz)),
        Vector((hx, hy, -hz)), Vector((-hx, hy, -hz)),
        Vector((-hx * ts, -hy * ts, hz)), Vector((hx * ts, -hy * ts, hz)),
        Vector((hx * ts, hy * ts, hz)), Vector((-hx * ts, hy * ts, hz)),
    ]
    c = Vector(center)
    vs = [bm.verts.new((rot_mat3 @ p if rot_mat3 is not None else p) + c) for p in local]
    bm.faces.new((vs[3], vs[2], vs[1], vs[0]))
    bm.faces.new((vs[4], vs[5], vs[6], vs[7]))
    bm.faces.new((vs[0], vs[1], vs[5], vs[4]))
    bm.faces.new((vs[1], vs[2], vs[6], vs[5]))
    bm.faces.new((vs[2], vs[3], vs[7], vs[6]))
    bm.faces.new((vs[3], vs[0], vs[4], vs[7]))


def bm_append_cyl(bm, center, r1, r2, depth, rot_mat3=None, segs=10, cap_ends=True):
    """Append a clean cylinder/cone frustum into bm."""
    tmp = bmesh.new()
    bmesh.ops.create_cone(
        tmp, cap_ends=cap_ends, cap_tris=False, segments=segs,
        radius1=r1, radius2=r2, depth=depth,
    )
    rm = rot_mat3.to_4x4() if rot_mat3 is not None else Matrix.Identity(4)
    bmesh.ops.transform(tmp, matrix=Matrix.Translation(Vector(center)) @ rm, verts=tmp.verts)
    bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces)
    vmap = [bm.verts.new(v.co) for v in tmp.verts]
    for f in tmp.faces:
        bm.faces.new([vmap[v.index] for v in f.verts])
    tmp.free()


def bm_append_lathe(bm, profile_rz, center, rot_mat3=None, segs=10, cap_bottom=True, cap_top=True):
    """Revolve a [(r, z), ...] profile around local Z into a lean sculpted chalice/urn/baluster."""
    c = Vector(center)
    rings = []
    for r, z in profile_rz:
        ring = []
        for s in range(segs):
            a = 2.0 * math.pi * s / segs
            p = Vector((math.cos(a) * r, math.sin(a) * r, z))
            if rot_mat3 is not None:
                p = rot_mat3 @ p
            ring.append(bm.verts.new(p + c))
        rings.append(ring)
    for i in range(len(rings) - 1):
        r0, r1 = rings[i], rings[i + 1]
        for s in range(segs):
            ns = (s + 1) % segs
            bm.faces.new((r0[s], r0[ns], r1[ns], r1[s]))
    if cap_bottom and profile_rz[0][0] > 1e-4:
        bm.faces.new(list(reversed(rings[0])))
    if cap_top and profile_rz[-1][0] > 1e-4:
        bm.faces.new(rings[-1])


def bm_append_tube_path(bm, pts, radii, segs=6, cap_ends=True, oval_ratio=1.0):
    """Parallel-transport swept tube along 3D polyline points with per-point radii."""
    vecs = [Vector(p) for p in pts]
    if len(vecs) < 2:
        return
    tans = []
    for i in range(len(vecs)):
        if i == 0:
            t = (vecs[1] - vecs[0]).normalized()
        elif i == len(vecs) - 1:
            t = (vecs[-1] - vecs[-2]).normalized()
        else:
            t = (vecs[i + 1] - vecs[i - 1]).normalized()
        tans.append(t if t.length > 1e-5 else Vector((0.0, 0.0, 1.0)))

    ref = Vector((0.0, 0.0, 1.0)) if abs(tans[0].z) < 0.88 else Vector((1.0, 0.0, 0.0))
    n_vec = tans[0].cross(ref).normalized()
    b_vec = tans[0].cross(n_vec).normalized()
    rings = []
    for i, p in enumerate(vecs):
        if i > 0:
            q = tans[i - 1].rotation_difference(tans[i])
            n_vec = (q @ n_vec).normalized()
            b_vec = tans[i].cross(n_vec).normalized()
        r = radii[i] if isinstance(radii, (list, tuple)) else radii
        ring = []
        for s in range(segs):
            a = 2.0 * math.pi * s / segs
            pos = p + n_vec * (math.cos(a) * r) + b_vec * (math.sin(a) * r * oval_ratio)
            ring.append(bm.verts.new(pos))
        rings.append(ring)
    for i in range(len(rings) - 1):
        r0, r1 = rings[i], rings[i + 1]
        for s in range(segs):
            ns = (s + 1) % segs
            bm.faces.new((r0[s], r0[ns], r1[ns], r1[s]))
    if cap_ends:
        bm.faces.new(list(reversed(rings[0])))
        bm.faces.new(rings[-1])


def bm_append_ring_torus(bm, center, major_r, minor_r, axis='Y', segs_maj=10, segs_min=4):
    """Build a crisp low-poly sculptural gold medallion ring oriented with normal along axis ('X' or 'Y')."""
    c = Vector(center)
    rings = []
    for i in range(segs_maj):
        a = 2.0 * math.pi * i / segs_maj
        ca, sa = math.cos(a), math.sin(a)
        if axis == 'Y':
            radial = Vector((ca, 0.0, sa))
            nrm = Vector((0.0, 1.0, 0.0))
        else:
            radial = Vector((0.0, ca, sa))
            nrm = Vector((1.0, 0.0, 0.0))
        rc = c + radial * major_r
        ring = []
        for j in range(segs_min):
            b = 2.0 * math.pi * j / segs_min + math.pi * 0.25
            pos = rc + radial * (math.cos(b) * minor_r) + nrm * (math.sin(b) * minor_r * 1.15)
            ring.append(bm.verts.new(pos))
        rings.append(ring)
    for i in range(segs_maj):
        r0 = rings[i]
        r1 = rings[(i + 1) % segs_maj]
        for j in range(segs_min):
            nj = (j + 1) % segs_min
            bm.faces.new((r0[j], r0[nj], r1[nj], r1[j]))


def bm_append_sculpted_feather(bm, pts, widths, thicknesses, normal_dir, cap_base=True):
    """
    Sweep a diamond-section sculpted golden eagle feather blade along 3D spine `pts`
    ending in a crisp carved tip! Catches sharp highlights on all 4 beveled facets
    while baking deep crevice AO in the valleys between adjacent feathers.
    """
    vecs = [Vector(p) for p in pts]
    n_dir = Vector(normal_dir).normalized()
    n = len(vecs)
    rings = []
    for i in range(n - 1):
        p = vecs[i]
        t = (vecs[i + 1] - vecs[max(0, i - 1)]).normalized()
        w_vec = t.cross(n_dir)
        if w_vec.length < 1e-4:
            w_vec = Vector((1.0, 0.0, 0.0))
        else:
            w_vec.normalize()
        th_vec = w_vec.cross(t).normalized()
        hw = widths[i] * 0.5
        ht = thicknesses[i] * 0.5
        rings.append([
            bm.verts.new(p + w_vec * hw),
            bm.verts.new(p + th_vec * ht),
            bm.verts.new(p - w_vec * hw),
            bm.verts.new(p - th_vec * ht),
        ])
    tip_v = bm.verts.new(vecs[-1])

    for i in range(len(rings) - 1):
        r0, r1 = rings[i], rings[i + 1]
        for s in range(4):
            ns = (s + 1) % 4
            bm.faces.new((r0[s], r0[ns], r1[ns], r1[s]))
    last_r = rings[-1]
    for s in range(4):
        ns = (s + 1) % 4
        bm.faces.new((last_r[s], last_r[ns], tip_v))
    if cap_base:
        bm.faces.new(list(reversed(rings[0])))


def bm_append_eagle_wing(
    bm_bright,
    bm_antique,
    root_pos,
    span_dir,
    face_normal,
    scale=1.0,
    spread_x=0.38,
    rise_z=0.88,
    n_primary=7,
    n_secondary=4,
    inward_hook=0.14,
):
    """
    Sculpt a MAJESTIC 3-TIER LAYERED GOLDEN ASGARDIAN EAGLE WING matching the exact
    concept-art silhouette on both Twin End-Arches and Winged Runic Pillars:
      - Curved sculpted golden scapular shoulder cuff solidly anchoring the wing.
      - Dramatic sweeping primary feather fan arcing outward then powerfully UPWARD
        (with subtle graceful inward hook at the soaring top primaries!).
      - Double-sided secondary overlapping feather layer proud on BOTH front & back faces
        so 3/4 Front AND 3/4 Back views display rich carved golden plumage relief!
    """
    rp = Vector(root_pos)
    sd = Vector(span_dir).normalized()
    fn = Vector(face_normal).normalized()
    up = Vector((0.0, 0.0, 1.0))

    # 1. Sculpted golden shoulder leading-edge spine / wing cuff
    sh_pts = [
        rp + sd * (spread_x * 0.02) + up * (rise_z * 0.00),
        rp + sd * (spread_x * 0.24) + up * (rise_z * 0.22),
        rp + sd * (spread_x * 0.44) + up * (rise_z * 0.54),
        rp + sd * (spread_x * 0.52) + up * (rise_z * 0.84),
    ]
    bm_append_tube_path(
        bm_antique,
        sh_pts,
        [0.068 * scale, 0.058 * scale, 0.044 * scale, 0.026 * scale],
        segs=5,
        cap_ends=True,
        oval_ratio=0.78,
    )

    # 2. Primary soaring eagle feather blades (0 = tallest soaring primary -> last = lowest trailing feather!)
    for fi in range(n_primary):
        frac = fi / max(1, n_primary - 1)

        # Graceful eagle-wing outer envelope:
        #   - Top primary (frac=0) soars highest & curves gracefully inward like a Valkyrie helm!
        #   - Upper-mid primaries (frac=0.25..0.52) flare widest outward (u ~ 1.00 * spread_x)
        #   - Lower feathers step neatly down & inward with crisp serrated tips!
        u_tip = spread_x * (
            (0.70 - inward_hook)
            + (0.30 + inward_hook) * math.sin(frac * math.pi * 0.88 + 0.14)
            - 0.20 * (frac ** 2.2)
        )
        z_tip = rise_z * (1.00 - 0.84 * (frac ** 0.94))

        u_root = spread_x * (0.04 + 0.14 * (1.0 - frac))
        z_root = rise_z * (0.01 + 0.34 * (1.0 - frac))

        # Alternate slight shingle depth so every feather ridge separates cleanly in light & AO
        fn_off = fn * (((fi % 2) * 0.014 - 0.007) * scale)

        # Curved outward-then-upward bow matching sculpted golden eagle plumes
        u_bow = spread_x * (0.14 * math.sin(frac * math.pi * 0.85))
        p0 = rp + sd * u_root + up * z_root
        p1 = rp + sd * (u_root + (u_tip - u_root) * 0.48 + u_bow) + up * (z_root + (z_tip - z_root) * 0.24) + fn_off
        p2 = rp + sd * (u_root + (u_tip - u_root) * 0.88 + u_bow * 0.5) + up * (z_root + (z_tip - z_root) * 0.62) + fn_off
        p3 = rp + sd * u_tip + up * z_tip + fn_off * 0.4

        w_base = (0.128 - 0.022 * frac) * scale
        th_base = (0.068 - 0.012 * frac) * scale
        bm_append_sculpted_feather(
            bm_bright if (fi % 2 == 0) else bm_antique,
            [p0, p1, p2, p3],
            widths=[w_base * 0.92, w_base * 1.18, w_base * 0.76],
            thicknesses=[th_base, th_base * 1.02, th_base * 0.56],
            normal_dir=fn,
        )

    # 3. Double-sided secondary overlapping covert plume tier (proud on BOTH +fn and -fn faces!)
    for side_s in (-1.0, 1.0):
        fn_layer = fn * (side_s * 0.022 * scale)
        for ci in range(n_secondary):
            cfrac = ci / max(1, n_secondary - 1)
            cu_tip = spread_x * (0.50 + 0.14 * math.sin(cfrac * math.pi))
            cz_tip = rise_z * (0.64 - 0.44 * cfrac)
            p0 = rp + sd * (spread_x * 0.03) + up * (rise_z * (0.20 - 0.14 * cfrac)) + fn_layer * 0.6
            p1 = rp + sd * (cu_tip * 0.58) + up * (cz_tip * 0.48) + fn_layer
            p2 = rp + sd * cu_tip + up * cz_tip + fn_layer * 0.7
            w_c = 0.098 * scale
            th_c = 0.052 * scale
            bm_append_sculpted_feather(
                bm_bright if ci % 2 == 0 else bm_antique,
                [p0, p1, p2],
                widths=[w_c, w_c * 0.74],
                thicknesses=[th_c, th_c * 0.60],
                normal_dir=fn,
            )


def bm_append_molded_arch_sweep(
    bm_bright,
    bm_antique,
    bm_bronze,
    gx,
    half_span,
    z_spring,
    rise,
    point_lift=0.22,
    n_seg=18,
):
    """
    Sweep a bold, monumental multi-stepped carved Romanesque/Norse royal golden architrave
    in the Y-Z plane centered at X=gx, with deep recessed dark-bronze relief channels &
    raised bright-gold arch bosses along the curve (strictly >= 14mm face separation!).
    """
    pts = []
    rads = []
    for i in range(n_seg + 1):
        t = i / float(n_seg)
        ang = math.pi * (1.0 - t)  # pi (South -Y) -> 0 (North +Y)
        py = half_span * math.cos(ang)
        pz = z_spring + rise * math.sin(ang) + point_lift * (math.sin(ang) ** 2.2)
        pts.append(Vector((gx, py, pz)))
        rads.append(Vector((0.0, math.cos(ang), math.sin(ang))).normalized())

    def sweep_profile(bm, profile_xr):
        rings = []
        for p, rdir in zip(pts, rads):
            ring = []
            for dx, dr in profile_xr:
                ring.append(bm.verts.new(p + Vector((dx, 0.0, 0.0)) + rdir * dr))
            rings.append(ring)
        np_p = len(profile_xr)
        for i in range(n_seg):
            r0, r1 = rings[i], rings[i + 1]
            for s in range(np_p):
                ns = (s + 1) % np_p
                bm.faces.new((r0[s], r0[ns], r1[ns], r1[s]))
        bm.faces.new(list(reversed(rings[0])))
        bm.faces.new(rings[-1])

    # Heavy carved antique-gold structural arch core (width 0.36m, depth 0.28m!)
    sweep_profile(bm_antique, [(-0.18, -0.14), (0.18, -0.14), (0.18, 0.14), (-0.18, 0.14)])
    # Proud stepped bright-gold outer archivolt cornice crown (width 0.44m, proud +0.10m!)
    sweep_profile(bm_bright, [(-0.22, 0.11), (0.22, 0.11), (0.19, 0.23), (-0.19, 0.23)])
    # Proud bright-gold inner soffit arch ring molding
    sweep_profile(bm_bright, [(-0.21, -0.20), (0.21, -0.20), (0.21, -0.11), (-0.21, -0.11)])
    # Recessed sculpted dark-bronze scrollwork frieze channel along BOTH faces (>= 16mm proud of core!)
    sweep_profile(bm_bronze, [(0.180, -0.068), (0.200, -0.068), (0.200, 0.068), (0.180, 0.068)])
    sweep_profile(bm_bronze, [(-0.200, -0.068), (-0.180, -0.068), (-0.180, 0.068), (-0.200, 0.068)])

    # Raised sculpted bright-gold diamond rosette bosses studded cleanly inside the bronze arch channel!
    for i in range(1, n_seg, 2):
        p = pts[i]
        for fx_s in (-1.0, 1.0):
            bm_append_box(
                bm_bright,
                p + Vector((fx_s * 0.214, 0.0, 0.0)),
                (0.022, 0.072, 0.072),
                rot_deg(pitch=45.0),
            )


def bm_append_flame_tongue(bm, base_pos, height, radius, swirl_ang=0.0, lean=(0.0, 0.0)):
    """Sculpt a dynamic twisting multi-faceted organic fire tongue tapering to a licking tip."""
    bp = Vector(base_pos)
    lx, ly = lean
    pts = [
        bp,
        bp + Vector((lx * 0.30 + math.cos(swirl_ang) * radius * 0.28, ly * 0.30 + math.sin(swirl_ang) * radius * 0.28, height * 0.30)),
        bp + Vector((lx * 0.72 + math.cos(swirl_ang + 1.0) * radius * 0.22, ly * 0.72 + math.sin(swirl_ang + 1.0) * radius * 0.22, height * 0.66)),
        bp + Vector((lx + math.cos(swirl_ang + 1.9) * radius * 0.14, ly + math.sin(swirl_ang + 1.9) * radius * 0.14, height)),
    ]
    rings = []
    r_prof = [radius * 0.86, radius * 1.04, radius * 0.50]
    for i in range(3):
        p = pts[i]
        r = r_prof[i]
        a_off = swirl_ang + i * 0.42
        ring = []
        for s in range(6):
            a = a_off + 2.0 * math.pi * s / 6.0
            ring.append(bm.verts.new(p + Vector((math.cos(a) * r, math.sin(a) * r, 0.0))))
        rings.append(ring)
    tip_v = bm.verts.new(pts[3])
    for i in range(2):
        r0, r1 = rings[i], rings[i + 1]
        for s in range(6):
            ns = (s + 1) % 6
            bm.faces.new((r0[s], r0[ns], r1[ns], r1[s]))
    for s in range(6):
        ns = (s + 1) % 6
        bm.faces.new((rings[2][s], rings[2][ns], tip_v))
    bm.faces.new(list(reversed(rings[0])))


# ---------------------------------------------------------------------------
# AAA PBR Textured + Baked Miniature AO Materials + ACES-Disciplined Emissives
# ---------------------------------------------------------------------------

def _add_clearcoat(mat, weight=0.75, roughness=0.06):
    for node in mat.node_tree.nodes:
        if node.type == "BSDF_PRINCIPLED":
            if "Coat Weight" in node.inputs:
                node.inputs["Coat Weight"].default_value = weight
            if "Coat Roughness" in node.inputs:
                node.inputs["Coat Roughness"].default_value = roughness


def build_materials():
    p = lambda fn: os.path.join(TEX_DIR, fn)
    mats = {}

    # 1. Luminous Prismatic Rainbow Crystal Bridge Floor (low roughness=0.22 + crystal clearcoat, emission=0.58!)
    mats["board"] = make_textured_pbr_mat(
        "Asgard_BoardPBR",
        albedo_path=p("asgard_board_albedo.jpg"),
        normal_path=p("asgard_board_normal.png"),
        rough_path=p("asgard_board_rough.jpg"),
        emissive_path=p("asgard_board_emissive.jpg"),
        metallic=0.04,
        roughness=0.22,
        normal_strength=0.92,
        emission_strength=0.58,
        mobile_mat_type=5,
        mobile_hex="#c8c0dc",
    )
    _add_clearcoat(mats["board"], weight=0.68, roughness=0.09)

    # 2. Shared Weathered Veined Marble / Art-Deco Limestone for ALL Elevated Platforms, Risers, Stairs & Balusters!
    mats["veined_marble"] = load_shared_pbr_mat(
        "Asgard_VeinedMarble",
        "shared_limestone_artdeco",
        tex_dir=TEX_DIR,
        metallic=0.0,
        roughness=0.42,
        normal_strength=0.95,
        mobile_mat_type=7,
        mobile_hex="#d4cab6",
        use_vcol_ao=True,
    )
    _add_clearcoat(mats["veined_marble"], weight=0.20, roughness=0.24)

    # 3. Recessed Carved Stone Shadow Pockets (under-arch blind vaults on elevated decks!)
    mats["arch_stone_dark"] = load_shared_pbr_mat(
        "Asgard_ArchStoneRecess",
        "shared_gothic_stone",
        tex_dir=TEX_DIR,
        metallic=0.0,
        roughness=0.58,
        normal_strength=1.0,
        mobile_mat_type=7,
        mobile_hex="#7d7466",
        use_vcol_ao=True,
    )

    # 4. Deep Glossy Cosmic Starfield Nebula Epoxy Resin Outer Plinth Slab!
    mats["space_resin"] = make_textured_pbr_mat(
        "Asgard_SpaceResinPBR",
        albedo_path=p("asgard_space_albedo.jpg"),
        emissive_path=p("asgard_space_emissive.jpg"),
        metallic=0.02,
        roughness=0.14,
        emission_strength=0.72,
        mobile_mat_type=3,
        mobile_hex="#1c1545",
    )
    _add_clearcoat(mats["space_resin"], weight=0.92, roughness=0.04)

    # 5. Dark Indigo-Black Beveled Collector Slab Edge (`shared_black_marble` + AO)
    mats["slab_edge"] = load_shared_pbr_mat(
        "Asgard_CosmicSlabBevel",
        "shared_black_marble",
        tex_dir=TEX_DIR,
        metallic=0.12,
        roughness=0.22,
        normal_strength=0.50,
        mobile_mat_type=0,
        mobile_hex="#0d1124",
        use_vcol_ao=True,
    )
    _add_clearcoat(mats["slab_edge"], weight=0.65, roughness=0.08)

    # 6. Weathered Mahogany Timber for Weapon Racks / Shield Braces
    mats["wood_dark"] = load_shared_pbr_mat(
        "Asgard_TimberMahogany",
        "shared_mahogany_wood",
        tex_dir=TEX_DIR,
        metallic=0.0,
        roughness=0.68,
        normal_strength=0.88,
        mobile_mat_type=0,
        mobile_hex="#543622",
        use_vcol_ao=True,
    )

    # 7. Hand-Painted Miniature AO Metallic Antique Golds, Burnished Gold, Bronze & Sapphire Enamel!
    mats["gold_antique"] = make_vcol_mat("Asgard_GoldAntique", roughness=0.30, metallic=0.84, mobile_mat_type=1)
    mats["gold_bright"] = make_vcol_mat("Asgard_GoldBurnished", roughness=0.24, metallic=0.84, mobile_mat_type=1)
    mats["gold_bronze"] = make_vcol_mat("Asgard_GoldBronzePatina", roughness=0.40, metallic=0.74, mobile_mat_type=1)
    mats["enamel_sapphire"] = make_vcol_mat("Asgard_SapphireEnamel", roughness=0.20, metallic=0.18, mobile_mat_type=0)
    _add_clearcoat(mats["enamel_sapphire"], weight=0.72, roughness=0.08)
    mats["mortar"] = make_vcol_mat("Asgard_GoldMortar", roughness=0.52, metallic=0.52, mobile_mat_type=1)

    # 8. ACES-Disciplined Pure Saturated Emissives (STRICTLY 1.15 .. 1.75 — ZERO WHITE BLEACHING!)
    mats["rune_cyan"] = make_diorama_mat(
        "Asgard_RuneCyan", "#06b6d4", roughness=0.18,
        emission_hex="#22d3ee", emission_strength=1.55, mobile_mat_type=3,
    )
    mats["flame_outer"] = make_diorama_mat(
        "Asgard_FlameOuter", "#dc2626", roughness=0.22,
        emission_hex="#ea580c", emission_strength=1.35, mobile_mat_type=3,
    )
    mats["flame_mid"] = make_diorama_mat(
        "Asgard_FlameMid", "#ea580c", roughness=0.20,
        emission_hex="#f59e0b", emission_strength=1.60, mobile_mat_type=3,
    )
    mats["flame_core"] = make_diorama_mat(
        "Asgard_FlameCore", "#f59e0b", roughness=0.18,
        emission_hex="#fbbf24", emission_strength=1.72, mobile_mat_type=3,
    )
    mats["coal_ember"] = make_diorama_mat(
        "Asgard_CoalEmber", "#451305", roughness=0.82,
        emission_hex="#dc2626", emission_strength=1.18, mobile_mat_type=3,
    )
    return mats


# ---------------------------------------------------------------------------
# 1. Carved 18x12 Prismatic Rainbow Bridge Floor & Sealed Golden Under-Viaduct
# ---------------------------------------------------------------------------

def build_asgard_board_surface(mats):
    rng = random.Random(202607)
    tile_specs = {}

    # Rich jewel-rainbow band palette matching asgard_board_albedo.jpg for mobile fallback!
    rainbow_hex = [
        "#d44cb8", "#944ce0", "#4d6de6", "#2eb0e0", "#28c9a8", "#58d474",
        "#b4cc4a", "#e8a83c", "#eb625c", "#df4ca4", "#984ce0", "#5476e4",
    ]

    for gy in range(H):
        for gx in range(W):
            d = rng.uniform(-0.014, 0.014)
            if (gx, gy) in ELEV_TILES:
                tile_specs[(gx, gy)] = {
                    "z_top": elev_z(1),
                    "z_bot": -0.032,
                    "top_srgb": hex_vary("#ece4d2", delta=d, warm_shift=0.008),
                    # Luminous warm ivory tint multiplying shared_limestone_artdeco_albedo + built-in bottom AO!
                    "side_srgb": hex_vary("#faf4e6", delta=d * 0.4),
                    "bevel_xy": 0.024,
                    "bevel_z": 0.016,
                    "shrink": 0.006,
                }
            else:
                tile_specs[(gx, gy)] = {
                    "z_top": elev_z(0),
                    "z_bot": -0.056,
                    "top_srgb": hex_vary(rainbow_hex[gy % len(rainbow_hex)], delta=d),
                    "side_srgb": hex_vary("#c9982c", delta=d * 0.4),
                    "bevel_xy": 0.018,
                    "bevel_z": 0.012,
                    "shrink": 0.006,
                }

    objs = []
    floor_obj = build_carved_board_surface(
        "Floor_AsgardGrid",
        W,
        H,
        tile_specs,
        mat=mats["board"],
        wall_mat=mats["veined_marble"],
        wall_uv_scale=1.35,
    )
    objs.append(floor_obj)

    # Sealed gilded mortar sub-slab safely 18mm below elev_z(0) = -0.008 (zero Z-fighting!)
    bm_m = bmesh.new()
    bm_append_box(bm_m, (0.0, 0.0, -0.052), (W + 0.04, H + 0.04, 0.052))
    objs.append(bm_to_obj(
        bm_m, "Floor_GoldMortarSubSlab", mats["mortar"],
        vcol_ao=dict(base_hex="#8a6620", ground_z=-0.08, ao_range=0.10, ao_dark=0.18),
    ))

    # Solid dark under-viaduct core grounding the Rainbow Bridge inside the cosmic resin base
    bm_v = bmesh.new()
    bm_append_box(bm_v, (0.0, 0.0, -0.228), (W + 0.30, H + 0.30, 0.300))
    objs.append(bm_to_obj(
        bm_v, "Frame_BridgeViaductCore", mats["slab_edge"],
        box_uv_ao=dict(scale=2.2, ground_z=SLAB_BOT_Z, tint_srgb=(0.24, 0.28, 0.44)),
    ))
    return objs


# ---------------------------------------------------------------------------
# 2. Deep Glossy Cosmic Starfield Nebula Resin Outer Plinth Slab
# ---------------------------------------------------------------------------

def build_cosmic_resin_plinth(mats):
    """
    Signature Concept-Art Feature:
      - Dramatic thick glossy deep-space cosmic nebula epoxy-resin slab (`W + 1.56m` wide,
        extending `1.38m` beyond BOTH North and South bridge edges, top cleanly stepped
        at `z = -0.050` below the raised crystalline bridge deck!).
      - Skinned in `asgard_space_albedo.jpg` + `asgard_space_emissive.jpg` (`roughness=0.14`,
        `emission_strength=0.72`, `Coat Weight=0.92`) with gently sheared organic UVs so
        swirling galaxy nebulas flow seamlessly across the entire slab without repetition.
      - Crisp dark indigo-black beveled collector base slab (`shared_black_marble` + AO)
        stepping cleanly down to `SLAB_BOT_Z = -0.380`!
    """
    objs = []
    hw = W * 0.5  # 9.0
    hh = H * 0.5  # 6.0

    inner_x = hw + 0.14   # 9.14
    inner_y = hh + 0.14   # 6.14
    outer_x = hw + 0.78   # 9.78 (W + 1.56m -> generously supports monumental winged arches!)
    outer_y = hh + 1.52   # 7.52 (1.38m dramatic glossy galaxy flank beyond BOTH North & South!)

    z_top = -0.050
    z_chamf = -0.068      # Crisp 18mm glossy outer resin bevel catching studio highlights!
    z_resin_bot = -0.296
    bev = 0.022

    bm = bmesh.new()
    col_layer = bm.loops.layers.color.new("Col")
    uv_layer = bm.loops.layers.uv.new("UVMap")

    def nebula_srgb(x, y):
        """Deep swirling indigo/royal-violet/cosmic-cyan nebula color for Mobile WebGL2."""
        w1 = 0.5 + 0.5 * math.sin(x * 0.48 + y * 0.82 + 0.65 * math.cos(x * 0.25 - y * 0.42))
        w2 = 0.5 + 0.5 * math.cos(x * 0.74 - y * 0.58 + 0.72 * math.sin(y * 0.52))
        r = 0.04 + 0.22 * (w1 ** 1.3) + 0.09 * (w1 * w2)
        g = 0.04 + 0.12 * (w2 ** 1.2) + 0.10 * (1.0 - w1) * w2
        b = 0.14 + 0.32 * max(w1, w2) + 0.14 * w2
        edge_glow = max(0.0, 1.0 - abs(abs(y) - inner_y) / 1.05) * 0.09
        return (min(1.0, r + edge_glow * 0.55), min(1.0, g + edge_glow * 0.85), min(1.0, b + edge_glow * 1.15))

    def space_uv(x, y):
        # Gentle organic diagonal sweep across the resin slab so nebula looks continuous & natural
        return (x * 0.135 + y * 0.032 + 0.22, y * 0.155 - x * 0.024 + 0.37)

    def add_cosmic_slab(x0, x1, y0, y1, nx, ny, outer_sides=(False, False, False, False)):
        """
        outer_sides: (west_out, east_out, south_out, north_out) — outer edges get a sleek
        glossy resin chamfer bevel!
        """
        w_out, e_out, s_out, n_out = outer_sides
        ix0 = x0 + (bev if w_out else 0.0)
        ix1 = x1 - (bev if e_out else 0.0)
        iy0 = y0 + (bev if s_out else 0.0)
        iy1 = y1 - (bev if n_out else 0.0)
        dx = (ix1 - ix0) / nx
        dy = (iy1 - iy0) / ny

        top_grid = []
        for iy in range(ny + 1):
            row = []
            for ix in range(nx + 1):
                row.append(bm.verts.new(Vector((ix0 + ix * dx, iy0 + iy * dy, z_top))))
            top_grid.append(row)

        for iy in range(ny):
            for ix in range(nx):
                f = bm.faces.new((
                    top_grid[iy][ix],
                    top_grid[iy][ix + 1],
                    top_grid[iy + 1][ix + 1],
                    top_grid[iy + 1][ix],
                ))
                for l in f.loops:
                    p = l.vert.co
                    l[uv_layer].uv = space_uv(p.x, p.y)
                    l[col_layer] = (*srgb_to_lin_rgb(*nebula_srgb(p.x, p.y)), 1.0)

        dark_c = (*srgb_to_lin_rgb(0.03, 0.03, 0.09), 1.0)
        # Outer rim shoulder + vertical resin flank along each of 4 sides
        def add_side_strip(top_vs, ox_a, oy_a, ox_b, oy_b, is_outer, flip=False):
            n_e = len(top_vs) - 1
            sh_vs = []
            bt_vs = []
            for k in range(n_e + 1):
                t = k / float(n_e)
                sx = ox_a + (ox_b - ox_a) * t
                sy = oy_a + (oy_b - oy_a) * t
                sh_vs.append(bm.verts.new(Vector((sx, sy, z_chamf if is_outer else z_top))))
                bt_vs.append(bm.verts.new(Vector((sx, sy, z_resin_bot))))
            for k in range(n_e):
                if is_outer:
                    q_bev = (sh_vs[k], sh_vs[k + 1], top_vs[k + 1], top_vs[k]) if not flip else (top_vs[k], top_vs[k + 1], sh_vs[k + 1], sh_vs[k])
                    fb = bm.faces.new(q_bev)
                    for l in fb.loops:
                        p = l.vert.co
                        l[uv_layer].uv = space_uv(p.x, p.y)
                        l[col_layer] = (*srgb_to_lin_rgb(*nebula_srgb(p.x, p.y)), 1.0)
                q_wall = (bt_vs[k], bt_vs[k + 1], sh_vs[k + 1], sh_vs[k]) if not flip else (sh_vs[k], sh_vs[k + 1], bt_vs[k + 1], bt_vs[k])
                fw = bm.faces.new(q_wall)
                for l in fw.loops:
                    p = l.vert.co
                    l[uv_layer].uv = (p.x * 0.16 + p.y * 0.16, p.z * 0.55)
                    l[col_layer] = (*srgb_to_lin_rgb(*nebula_srgb(p.x, p.y)), 1.0) if p.z > z_resin_bot + 0.04 else dark_c

        add_side_strip(top_grid[0], x0, y0, x1, y0, s_out, flip=False)                                # South
        add_side_strip(top_grid[ny], x0, y1, x1, y1, n_out, flip=True)                                # North
        add_side_strip([top_grid[iy][0] for iy in range(ny + 1)], x0, y0, x0, y1, w_out, flip=True)   # West
        add_side_strip([top_grid[iy][nx] for iy in range(ny + 1)], x1, y0, x1, y1, e_out, flip=False) # East

        # Bottom cap
        b0 = bm.verts.new(Vector((x0, y0, z_resin_bot)))
        b1 = bm.verts.new(Vector((x1, y0, z_resin_bot)))
        b2 = bm.verts.new(Vector((x1, y1, z_resin_bot)))
        b3 = bm.verts.new(Vector((x0, y1, z_resin_bot)))
        fbot = bm.faces.new((b3, b2, b1, b0))
        for l in fbot.loops:
            l[uv_layer].uv = (0.5, 0.5)
            l[col_layer] = dark_c

    add_cosmic_slab(-outer_x,  outer_x,  inner_y,  outer_y, nx=14, ny=2, outer_sides=(True, True, False, True))
    add_cosmic_slab(-outer_x,  outer_x, -outer_y, -inner_y, nx=14, ny=2, outer_sides=(True, True, True, False))
    add_cosmic_slab(-outer_x, -inner_x, -inner_y,  inner_y, nx=1,  ny=6, outer_sides=(True, False, False, False))
    add_cosmic_slab( inner_x,  outer_x, -inner_y,  inner_y, nx=1,  ny=6, outer_sides=(False, True, False, False))

    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        if abs(f.calc_center_median().z - z_top) < 0.008 and f.normal.z < 0.5:
            f.normal_flip()

    objs.append(bm_to_obj(bm, "Frame_CosmicResinSlab", mats["space_resin"], recalc=False))

    # Crisp Dark Indigo-Black Beveled Collector Slab Base underneath the cosmic resin!
    bm_foot = bmesh.new()
    bm_append_box(
        bm_foot,
        (0.0, 0.0, (SLAB_BOT_Z + z_resin_bot) * 0.5),
        (outer_x * 2.0 + 0.08, outer_y * 2.0 + 0.08, z_resin_bot - SLAB_BOT_Z),
        bevel=0.022,
    )
    objs.append(bm_to_obj(
        bm_foot, "Frame_CosmicSlabBevelBase", mats["slab_edge"],
        box_uv_ao=dict(scale=2.4, ground_z=SLAB_BOT_Z, ao_range=0.08, ao_dark=0.30, tint_srgb=(0.24, 0.28, 0.46)),
    ))

    # Sculpted Antique-Gold & Burnished-Gold Viaduct Cornice framing the raised bridge above the resin!
    bm_gold = bmesh.new()
    bm_ant = bmesh.new()
    for sy in (-1.0, 1.0):
        yc = sy * (hh + 0.145)
        bm_append_box(bm_ant, (0.0, yc, -0.022), (W + 0.44, 0.19, 0.064))
        bm_append_box(bm_gold, (0.0, sy * (hh + 0.242), 0.002), (W + 0.52, 0.046, 0.030))
        bm_append_box(bm_gold, (0.0, sy * (hh + 0.236), -0.044), (W + 0.50, 0.044, 0.022))
    for sx in (-1.0, 1.0):
        xc = sx * (hw + 0.145)
        bm_append_box(bm_ant, (xc, 0.0, -0.022), (0.19, H + 0.14, 0.064))
        bm_append_box(bm_gold, (sx * (hw + 0.242), 0.0, 0.002), (0.046, H + 0.20, 0.030))
        bm_append_box(bm_gold, (sx * (hw + 0.236), 0.0, -0.044), (0.044, H + 0.18, 0.022))

    objs.append(bm_to_obj(
        bm_gold, "Frame_BridgeGoldCornice", mats["gold_bright"],
        vcol_ao=dict(base_hex="#e6be58", ground_z=-0.050, ao_range=0.14, ao_dark=0.34, top_lift=0.12),
    ))
    objs.append(bm_to_obj(
        bm_ant, "Frame_BridgeAntiqueCurb", mats["gold_antique"],
        vcol_ao=dict(base_hex="#b8892c", ground_z=-0.050, ao_range=0.14, ao_dark=0.38, top_lift=0.10),
    ))
    return objs


# ---------------------------------------------------------------------------
# 3. Continuous Ornate Antique-Gold Filigree Bridge Balustrades (North, South, Ends)
# ---------------------------------------------------------------------------

def build_bridge_balustrades(mats):
    """
    Matches the museum-grade continuous antique-gold Norse filigree balustrades along
    BOTH North (`by = +6.13`) and South (`by = -6.13`, height strictly <= 0.138m for
    unobstructed South camera sightlines!) plus West/East returns:
      - Carved square antique-gold piers every 2 tiles with stepped plinths & molded caps
      - Recessed dark sapphire-blue enamel panels behind the ornate gold scrollwork!
      - Sculpted golden Norse medallion rings, scrolled volutes & central bosses (>= 14mm proud!)
      - Crisp overhanging molded burnished-gold top handrails!
    """
    objs = []
    hw = W * 0.5  # 9.0
    hh = H * 0.5  # 6.0

    bm_gold = bmesh.new()
    bm_ant = bmesh.new()
    bm_brz = bmesh.new()
    bm_enam = bmesh.new()

    def add_carved_pier(px, py, z_base, z_top, w=0.165, with_finial=True):
        height = z_top - z_base
        base_h = 0.036 if with_finial else 0.026
        cap_h = 0.036 if with_finial else 0.024
        fin_h = 0.044 if with_finial else 0.0
        sh_h = max(0.030, height - base_h - cap_h - fin_h)
        # Stepped molded base plinth
        bm_append_box(bm_ant, (px, py, z_base + base_h * 0.5), (w * 1.22, w * 1.22, base_h))
        # Main carved antique-gold pier shaft
        bm_append_box(bm_ant, (px, py, z_base + base_h + sh_h * 0.5), (w, w, sh_h))
        # Recessed dark sapphire enamel vertical inlay panels on front/back faces (>= 14mm step!)
        if sh_h >= 0.075:
            bm_append_box(bm_enam, (px, py, z_base + base_h + sh_h * 0.5), (w * 0.52, w + 0.028, sh_h * 0.72))
            bm_append_box(bm_enam, (px, py, z_base + base_h + sh_h * 0.5), (w + 0.028, w * 0.52, sh_h * 0.72))
            # Raised bright-gold central diamond stud inside enamel recess (>= 14mm proud of enamel!)
            stud_d = min(0.070, sh_h * 0.44)
            bm_append_box(bm_gold, (px, py, z_base + base_h + sh_h * 0.5), (stud_d, w + 0.056, stud_d), rot_deg(roll=45.0))
            bm_append_box(bm_gold, (px, py, z_base + base_h + sh_h * 0.5), (w + 0.056, stud_d, stud_d), rot_deg(pitch=45.0))
        # Overhanging molded burnished-gold capital cornice
        z_cap = z_base + base_h + sh_h
        bm_append_box(bm_gold, (px, py, z_cap + cap_h * 0.5), (w * 1.28, w * 1.28, cap_h))
        if with_finial:
            bm_append_box(bm_gold, (px, py, z_cap + cap_h + fin_h * 0.5), (w * 0.76, w * 0.76, fin_h), top_scale=0.16)

    def add_ornate_bay_x(x0, x1, py, z_bot, z_top, low_mode=False):
        span = x1 - x0
        xc = (x0 + x1) * 0.5
        rail_h = 0.036 if not low_mode else 0.026
        sill_h = 0.038 if not low_mode else 0.028

        # Stepped bottom plinth sill & overhanging molded top handrail
        bm_append_box(bm_ant, (xc, py, z_bot + sill_h * 0.5), (span, 0.126, sill_h))
        bm_append_box(bm_gold, (xc, py, z_top - rail_h * 0.5), (span + 0.02, 0.146, rail_h))
        bm_append_box(bm_ant, (xc, py, z_top - rail_h - 0.011), (span, 0.108, 0.022))

        z_lo = z_bot + sill_h
        z_hi = z_top - rail_h - 0.020
        z_mid = (z_lo + z_hi) * 0.5
        h_open = max(0.044, z_hi - z_lo)

        # Recessed dark sapphire-blue enamel backing panel inside the golden frame!
        # Thickness = 0.038m -> gold scrollwork at ±0.034..±0.052m sits cleanly >= 14mm proud!
        bm_append_box(bm_enam, (xc, py, z_mid), (span - 0.02, 0.038, h_open + 0.008))

        if low_mode:
            # Sleek South ornate filigree frieze (spans z = -0.020 .. +0.100m -> super readable gilded scrollwork!)
            n_sub = max(3, int(round(span / 0.44)))
            sub_w = span / n_sub
            for i in range(n_sub):
                sx = x0 + (i + 0.5) * sub_w
                if i > 0:
                    bm_append_box(bm_ant, (x0 + i * sub_w, py, z_mid), (0.042, 0.094, h_open + 0.014))
                # Ornate raised burnished-gold Norse ring medallion + flanking horizontal scroll volutes!
                r_med = min(h_open * 0.38, sub_w * 0.24)
                bm_append_ring_torus(bm_gold, (sx, py, z_mid), major_r=r_med, minor_r=0.016, axis='Y', segs_maj=8, segs_min=4)
                bm_append_box(bm_gold, (sx, py, z_mid), (r_med * 0.72, 0.082, r_med * 0.72), rot_deg(roll=45.0))
                # Flanking gilded Norse scroll arms
                for side_x in (-1.0, 1.0):
                    bm_append_box(bm_gold, (sx + side_x * sub_w * 0.30, py, z_mid), (sub_w * 0.24, 0.072, 0.022))
                    bm_append_box(bm_brz, (sx + side_x * sub_w * 0.30, py, z_mid), (0.036, 0.088, 0.036), rot_deg(roll=45.0))
            return

        # Full-height North ornate Norse filigree bays (3 rich scrolled medallion sub-panels per 2m bay!)
        n_sub = max(2, int(round(span / 0.62)))
        sub_w = span / n_sub
        r_med = min(h_open * 0.34, sub_w * 0.26)
        for i in range(n_sub):
            sx = x0 + (i + 0.5) * sub_w
            if i > 0:
                bm_append_box(bm_ant, (x0 + i * sub_w, py, z_mid), (0.048, 0.098, h_open + 0.016))
            # Sculpted circular gold Norse medallion + inner boss rosette
            bm_append_ring_torus(bm_gold, (sx, py, z_mid), major_r=r_med, minor_r=0.020, axis='Y', segs_maj=10, segs_min=4)
            bm_append_box(bm_gold, (sx, py, z_mid), (0.068, 0.090, 0.068), rot_deg(roll=45.0))
            bm_append_box(bm_brz, (sx, py, z_mid), (0.034, 0.114, 0.034), rot_deg(roll=45.0))
            # Sweeping diagonal scroll volute bars framing the medallion
            for side_x in (-1.0, 1.0):
                for side_z in (-1.0, 1.0):
                    bm_append_box(
                        bm_gold,
                        (sx + side_x * sub_w * 0.27, py, z_mid + side_z * h_open * 0.24),
                        (sub_w * 0.28, 0.074, 0.022),
                        rot_deg(roll=side_x * side_z * 28.0),
                    )
            # Horizontal gold frieze tie bar
            bm_append_box(bm_ant, (sx, py, z_mid), (sub_w - 0.05, 0.066, 0.022))

    def add_ornate_bay_y(y0, y1, px, z_bot, z_top, low_mode=False):
        span = y1 - y0
        yc = (y0 + y1) * 0.5
        rail_h = 0.036 if not low_mode else 0.026
        sill_h = 0.038 if not low_mode else 0.028

        bm_append_box(bm_ant, (px, yc, z_bot + sill_h * 0.5), (0.126, span, sill_h))
        bm_append_box(bm_gold, (px, yc, z_top - rail_h * 0.5), (0.146, span + 0.02, rail_h))
        bm_append_box(bm_ant, (px, yc, z_top - rail_h - 0.011), (0.108, span, 0.022))

        z_lo = z_bot + sill_h
        z_hi = z_top - rail_h - 0.020
        z_mid = (z_lo + z_hi) * 0.5
        h_open = max(0.044, z_hi - z_lo)

        bm_append_box(bm_enam, (px, yc, z_mid), (0.038, span - 0.02, h_open + 0.008))

        n_sub = max(2, int(round(span / (0.48 if low_mode else 0.64))))
        sub_w = span / n_sub
        r_med = min(h_open * 0.35, sub_w * 0.25)
        for i in range(n_sub):
            sy = y0 + (i + 0.5) * sub_w
            if i > 0:
                bm_append_box(bm_ant, (px, y0 + i * sub_w, z_mid), (0.098, 0.046, h_open + 0.014))
            bm_append_ring_torus(bm_gold, (px, sy, z_mid), major_r=r_med, minor_r=0.018 if not low_mode else 0.015, axis='X', segs_maj=8, segs_min=4)
            bm_append_box(bm_gold, (px, sy, z_mid), (0.086, r_med * 0.72, r_med * 0.72), rot_deg(pitch=45.0))
            if not low_mode:
                for side_y in (-1.0, 1.0):
                    for side_z in (-1.0, 1.0):
                        bm_append_box(
                            bm_gold,
                            (px, sy + side_y * sub_w * 0.27, z_mid + side_z * h_open * 0.24),
                            (0.074, sub_w * 0.28, 0.022),
                            rot_deg(pitch=side_y * side_z * 28.0),
                        )

    post_xs = [-9.14, -7.0, -5.0, -3.0, -1.0, 1.0, 3.0, 5.0, 7.0, 9.14]

    # --- A. Full-Height Ornate Antique-Gold North Balustrade (`by = +6.14`, z = -0.046 .. +0.49m) ---
    y_n = hh + 0.145
    for px in post_xs:
        add_carved_pier(px, y_n, z_base=-0.046, z_top=0.495, w=0.168, with_finial=True)
    for i in range(len(post_xs) - 1):
        add_ornate_bay_x(post_xs[i] + 0.084, post_xs[i + 1] - 0.084, y_n, z_bot=-0.042, z_top=0.435, low_mode=False)

    # --- B. Sleek Ornate Antique-Gold South Balustrade (`by = -6.14`, STRICTLY z <= 0.138m!) ---
    # Starts right down on the cosmic resin slab (-0.048) -> full 0.186m sculpted filigree profile!
    y_s = -(hh + 0.145)
    for px in post_xs:
        add_carved_pier(px, y_s, z_base=-0.048, z_top=0.138, w=0.160, with_finial=False)
    for i in range(len(post_xs) - 1):
        add_ornate_bay_x(post_xs[i] + 0.082, post_xs[i + 1] - 0.082, y_s, z_bot=-0.044, z_top=0.128, low_mode=True)

    # --- C. West & East Return Balustrades framing the Twin Monumental Winged End-Arches ---
    for sx in (-1.0, 1.0):
        px = sx * (hw + 0.145)  # ±9.145 (strictly outside ±9.03!)
        # North return (y = +1.54 .. +6.06)
        add_carved_pier(px, 3.80, z_base=-0.046, z_top=0.485, w=0.164, with_finial=True)
        add_ornate_bay_y(1.54, 3.72, px, z_bot=-0.042, z_top=0.430, low_mode=False)
        add_ornate_bay_y(3.88, 6.06, px, z_bot=-0.042, z_top=0.430, low_mode=False)

        # South return (y = -6.06 .. -1.54): graceful step down from gatehouse to sleek South rim!
        add_carved_pier(px, -3.80, z_base=-0.046, z_top=0.335, w=0.158, with_finial=True)
        add_ornate_bay_y(-3.72, -1.54, px, z_bot=-0.042, z_top=0.300, low_mode=False)
        add_ornate_bay_y(-6.06, -3.88, px, z_bot=-0.044, z_top=0.128, low_mode=True)

    objs.append(bm_to_obj(
        bm_gold, "Rails_GoldBurnished", mats["gold_bright"],
        vcol_ao=dict(base_hex="#e6be58", ground_z=-0.048, ao_range=0.22, ao_dark=0.36, top_lift=0.13),
    ))
    objs.append(bm_to_obj(
        bm_ant, "Rails_GoldAntique", mats["gold_antique"],
        vcol_ao=dict(base_hex="#b8892c", ground_z=-0.048, ao_range=0.24, ao_dark=0.42, top_lift=0.11),
    ))
    objs.append(bm_to_obj(
        bm_brz, "Rails_BronzeAccents", mats["gold_bronze"],
        vcol_ao=dict(base_hex="#6e5022", ground_z=-0.048, ao_range=0.20, ao_dark=0.38, top_lift=0.08),
    ))
    objs.append(bm_to_obj(
        bm_enam, "Rails_SapphireEnamel", mats["enamel_sapphire"],
        vcol_ao=dict(base_hex="#182850", ground_z=-0.048, ao_range=0.18, ao_dark=0.36, top_lift=0.06),
    ))
    return objs


# ---------------------------------------------------------------------------
# 4. Twin Monumental Feathered-Wing Golden Asgardian End-Arches
# ---------------------------------------------------------------------------

def build_twin_winged_gatehouse_arches(mats):
    """
    THE #1 ICONIC CONCEPT-ART SILHOUETTE:
      - Massive, majestic antique-gold ceremonial gate arches framing BOTH ends of the
        Rainbow Bridge (`West bx <= -9.12` & `East bx >= +9.12`, centered at `gx = ±9.38`).
      - Stepped veined-marble & antique-gold gate piers (`by = ±1.28`) inlaid with dark
        bronze lancet frames & glowing cyan Norse rune glyphs (`#22d3ee`, `emission=1.55`).
      - Bold Romanesque/Norse multi-stepped carved arch ring (`crown ~ 2.24m`) with
        recessed bronze frieze & raised burnished-gold rosette bosses + spear keystone!
      - Massive soaring 3-tier sculpted golden feathered eagle wings curving dramatically
        upward from both arch shoulders to `z ~ 2.68m`!
    """
    objs = []
    bm_gold = bmesh.new()
    bm_ant = bmesh.new()
    bm_brz = bmesh.new()
    bm_marb = bmesh.new()
    bm_rune = bmesh.new()

    for sx in (-1.0, 1.0):
        gx = sx * 9.38  # Inner face stays >= 9.12 (strictly outside [-9.04, +9.04]!)
        in_dir = Vector((-sx, 0.0, 0.0))

        # --- A. Twin Massive Stepped Gatehouse Piers at by = ±1.28 ---
        for sy in (-1.0, 1.0):
            py = sy * 1.28
            # Stepped veined-marble base pedestal resting solidly on the cosmic resin slab (-0.050)!
            bm_append_box(bm_marb, (gx, py, 0.16), (0.50, 0.54, 0.44))
            bm_append_box(bm_gold, (gx, py, 0.40), (0.52, 0.56, 0.056))
            bm_append_box(bm_ant, (gx, py, 0.47), (0.46, 0.50, 0.095))

            # Heavy carved antique-gold pier shaft (z = 0.50 .. 1.26)
            bm_append_box(bm_ant, (gx, py, 0.88), (0.38, 0.42, 0.78))
            # 4 bold proud burnished-gold corner pilasters framing the pier
            for cx_s in (-1.0, 1.0):
                for cy_s in (-1.0, 1.0):
                    bm_append_box(bm_gold, (gx + cx_s * 0.175, py + cy_s * 0.190, 0.88), (0.074, 0.074, 0.78))

            # Recessed dark-bronze lancet frame + crisp cyan Norse rune bars (strictly >= 15mm step!)
            for fx_s in (-1.0, 1.0):
                bm_append_box(bm_brz, (gx + fx_s * 0.194, py, 0.88), (0.016, 0.22, 0.60))
                # Distinct vertical rune stave + angled rune branches in pure glowing cyan!
                rx = gx + fx_s * 0.210
                bm_append_box(bm_rune, (rx, py, 0.88), (0.014, 0.032, 0.46))
                for k, rz in enumerate((0.72, 0.88, 1.04)):
                    ang = 36.0 if k % 2 == 0 else -36.0
                    bm_append_box(bm_rune, (rx, py, rz), (0.014, 0.135, 0.026), rot_deg(pitch=ang))
                bm_append_box(bm_rune, (rx, py, 1.13), (0.014, 0.064, 0.064), rot_deg(pitch=45.0))
                # Proud golden outer border nibs framing the glowing rune slot
                for rsy in (-0.11, 0.11):
                    bm_append_box(bm_gold, (gx + fx_s * 0.208, py + rsy, 0.88), (0.020, 0.024, 0.58))

            # Stepped sculpted capital crown (z = 1.26 .. 1.42)
            bm_append_box(bm_gold, (gx, py, 1.29), (0.48, 0.52, 0.068))
            bm_append_box(bm_ant, (gx, py, 1.36), (0.44, 0.46, 0.068))

        # --- B. Monumental Multi-Stepped Romanesque/Norse Golden Arch Ring! ---
        bm_append_molded_arch_sweep(
            bm_gold, bm_ant, bm_brz,
            gx=gx, half_span=1.28, z_spring=1.22, rise=0.84, point_lift=0.18, n_seg=18,
        )

        # Royal Sculpted Golden Keystone Crest & Finial Spear at Arch Crown (z ~ 2.48m!)
        bm_append_box(bm_gold, (gx, 0.0, 2.28), (0.46, 0.28, 0.26), top_scale=0.58)
        bm_append_box(bm_gold, (gx, 0.0, 2.46), (0.16, 0.16, 0.22), top_scale=0.14)
        bm_append_box(bm_rune, (gx - sx * 0.236, 0.0, 2.25), (0.016, 0.078, 0.078), rot_deg(pitch=45.0))
        bm_append_box(bm_rune, (gx + sx * 0.236, 0.0, 2.25), (0.016, 0.078, 0.078), rot_deg(pitch=45.0))

        # --- C. MASSIVE Soaring 3-Tier Sculpted Golden Feathered Eagle Wings! ---
        # Sweeps dramatically UPWARD from both arch shoulders to z ~ 2.74m (soaring above crown!)
        for sy in (-1.0, 1.0):
            wing_root = Vector((gx, sy * 1.12, 1.18))
            bm_append_eagle_wing(
                bm_gold,
                bm_ant,
                root_pos=wing_root,
                span_dir=Vector((0.0, sy, 0.0)),
                face_normal=in_dir,
                scale=1.95,
                spread_x=1.08,
                rise_z=1.56,
                n_primary=8,
                n_secondary=5,
                inward_hook=0.22,
            )

    objs.append(bm_to_obj(
        bm_gold, "Backdrop_GateGoldBurnished", mats["gold_bright"],
        vcol_ao=dict(base_hex="#eac45e", ground_z=-0.050, ao_range=0.45, ao_dark=0.38, top_lift=0.14),
    ))
    objs.append(bm_to_obj(
        bm_ant, "Backdrop_GateGoldAntique", mats["gold_antique"],
        vcol_ao=dict(base_hex="#c0902f", ground_z=-0.050, ao_range=0.48, ao_dark=0.44, top_lift=0.12),
    ))
    objs.append(bm_to_obj(
        bm_brz, "Backdrop_GateBronze", mats["gold_bronze"],
        vcol_ao=dict(base_hex="#684a1e", ground_z=-0.050, ao_range=0.40, ao_dark=0.40, top_lift=0.08),
    ))
    objs.append(bm_to_obj(
        bm_marb, "Backdrop_GateMarble", mats["veined_marble"],
        box_uv_ao=dict(scale=1.35, ground_z=-0.050, ao_range=0.32, ao_dark=0.36, tint_srgb=(1.0, 0.96, 0.90)),
    ))
    objs.append(bm_to_obj(bm_rune, "Backdrop_GateRuneGlow", mats["rune_cyan"]))
    return objs


# ---------------------------------------------------------------------------
# 5. All 16 Elevated Veined-Marble & Antique-Gold Overlook Platforms & Stairs
# ---------------------------------------------------------------------------

def build_elevated_platforms_and_stairs(mats):
    """
    Upgrades all 8 elevated 1x2 platforms (16 ELEV_TILES, `elev_z(1) = 0.442`):
      - Veined-marble (`Asgard_VeinedMarble` + `apply_box_uv_and_ao`) under-arch reliefs,
        balusters, staircase treads & corner posts!
      - Antique-gold & burnished-gold cornice bands, arched flank moldings, medallions,
        overhanging balustrade rails (`>= 0.442m` from tile center!), and gilded step
        nosings + carved stepped gold staircase cheek walls!
    """
    objs = []
    z0 = elev_z(0)   # -0.008
    z1 = elev_z(1)   # +0.442

    bm_gold = bmesh.new()
    bm_ant = bmesh.new()
    bm_marb = bmesh.new()
    bm_arch_dk = bmesh.new()

    def add_platform_balustrade_x(x0, x1, py, z_deck):
        """Chunky veined-marble & antique-gold colonnade railing along X edge (inner >= 0.446m!)."""
        span = x1 - x0
        xc = (x0 + x1) * 0.5
        bm_append_box(bm_ant, (xc, py, z_deck + 0.020), (span + 0.02, 0.054, 0.040))
        bm_append_box(bm_gold, (xc, py, z_deck + 0.214), (span + 0.03, 0.056, 0.034))
        bm_append_box(bm_ant, (xc, py, z_deck + 0.188), (span + 0.01, 0.044, 0.018))
        n_b = max(4, int(round(span / 0.165)))
        for i in range(n_b):
            bx = x0 + (i + 0.5) * (span / n_b)
            bm_append_box(bm_marb, (bx, py, z_deck + 0.110), (0.048, 0.044, 0.142))
            bm_append_box(bm_gold, (bx, py, z_deck + 0.110), (0.054, 0.050, 0.022))

    def add_platform_balustrade_y(y0, y1, px, z_deck):
        """Chunky veined-marble & antique-gold colonnade railing along Y edge (inner >= 0.446m!)."""
        span = y1 - y0
        yc = (y0 + y1) * 0.5
        bm_append_box(bm_ant, (px, yc, z_deck + 0.020), (0.054, span + 0.02, 0.040))
        bm_append_box(bm_gold, (px, yc, z_deck + 0.214), (0.056, span + 0.03, 0.034))
        bm_append_box(bm_ant, (px, yc, z_deck + 0.188), (0.044, span + 0.01, 0.018))
        n_b = max(6, int(round(span / 0.175)))
        for i in range(n_b):
            by = y0 + (i + 0.5) * (span / n_b)
            bm_append_box(bm_marb, (px, by, z_deck + 0.110), (0.044, 0.048, 0.142))
            bm_append_box(bm_gold, (px, by, z_deck + 0.110), (0.050, 0.054, 0.022))

    def add_corner_post(px, py, z_deck):
        bm_append_box(bm_marb, (px, py, z_deck + 0.122), (0.072, 0.072, 0.244))
        bm_append_box(bm_ant, (px, py, z_deck + 0.022), (0.080, 0.080, 0.042))
        bm_append_box(bm_gold, (px, py, z_deck + 0.252), (0.082, 0.082, 0.028))
        bm_append_box(bm_gold, (px, py, z_deck + 0.280), (0.056, 0.056, 0.028), top_scale=0.18)

    def add_side_arch_relief_x(px, yc, outward_sx):
        """Sculpted Romanesque blind-arch recess & heavy molded antique-gold archivolt along 2m flank."""
        ox = px + outward_sx * 0.016
        n_arc = 10
        pts_lun = [(-0.68, 0.03)]
        for k in range(n_arc + 1):
            a = math.pi * (1.0 - k / float(n_arc))
            pts_lun.append((0.68 * math.cos(a), 0.06 + 0.26 * math.sin(a)))
        pts_lun.append((0.68, 0.03))
        x_in = ox - outward_sx * 0.008
        x_out = ox + outward_sx * 0.008
        v_in = [bm_arch_dk.verts.new(Vector((x_in, yc + py, pz))) for py, pz in pts_lun]
        v_out = [bm_arch_dk.verts.new(Vector((x_out, yc + py, pz))) for py, pz in pts_lun]
        if outward_sx > 0:
            bm_arch_dk.faces.new(v_out)
            bm_arch_dk.faces.new(list(reversed(v_in)))
        else:
            bm_arch_dk.faces.new(list(reversed(v_out)))
            bm_arch_dk.faces.new(v_in)
        nn = len(pts_lun)
        for i in range(nn):
            ni = (i + 1) % nn
            bm_arch_dk.faces.new((v_in[i], v_in[ni], v_out[ni], v_out[i]))

        # Flanking carved antique-gold pilasters + smooth molded gold arch rim + keystone + spandrel bosses!
        for sy in (-0.74, 0.74):
            bm_append_box(bm_ant, (ox + outward_sx * 0.015, yc + sy, 0.20), (0.026, 0.092, 0.36))
            bm_append_box(bm_gold, (ox + outward_sx * 0.024, yc + sy, 0.36), (0.022, 0.106, 0.034))
        for k in range(10):
            a0 = math.pi * (1.0 - k / 10.0)
            a1 = math.pi * (1.0 - (k + 1) / 10.0)
            am = 0.5 * (a0 + a1)
            ry = yc + 0.70 * math.cos(am)
            rz = 0.06 + 0.285 * math.sin(am)
            ang = math.degrees(math.atan2(0.285 * (math.sin(a1) - math.sin(a0)), 0.70 * (math.cos(a1) - math.cos(a0))))
            bm_append_box(bm_gold, (ox + outward_sx * 0.020, ry, rz), (0.024, 0.23, 0.046), rot_deg(pitch=ang))
        # Central keystone + 2 spandrel medallion studs
        bm_append_box(bm_gold, (ox + outward_sx * 0.026, yc, 0.365), (0.028, 0.12, 0.082))
        for sy in (-0.54, 0.54):
            bm_append_box(bm_gold, (ox + outward_sx * 0.022, yc + sy, 0.34), (0.020, 0.056, 0.056), rot_deg(pitch=45.0))

    def add_gilded_staircase(bx, by, z_low, z_high, direction, width, steps=5, run=0.38):
        """
        Custom sculpted Golden-Stepped Asgardian Staircase matching the concept art:
          - Solid veined-marble staircase steps with crisp **burnished-gold step nosing strips**
          - Stepped carved antique-gold cheek walls with miniature newel caps!
        """
        step_d = run / steps
        step_h = (z_high - z_low) / steps
        hw = width * 0.5

        def to_world(u, v, z):
            if direction == '+X':
                return Vector((bx + u, by + v, z))
            if direction == '-X':
                return Vector((bx - u, by - v, z))
            if direction == '+Y':
                return Vector((bx - v, by + u, z))
            return Vector((bx + v, by - u, z))

        def step_rot():
            if direction == '+X':
                return Matrix.Identity(3)
            if direction == '-X':
                return rot_deg(yaw=180.0)
            if direction == '+Y':
                return rot_deg(yaw=90.0)
            return rot_deg(yaw=-90.0)

        rm = step_rot()
        for i in range(steps):
            u0 = -run * 0.5 + i * step_d
            u1 = run * 0.5 + 0.015
            zs = min(z_high - 0.008, z_low + (i + 1) * step_h)
            zb = z_low - 0.014
            # Solid veined-marble step block
            c_m = to_world((u0 + u1) * 0.5, 0.0, (zb + zs) * 0.5)
            bm_append_box(bm_marb, c_m, (u1 - u0, width, zs - zb), rm)
            # Proud burnished-gold step nosing cap along front lip of every tread (>= 13mm proud!)
            c_g = to_world(u0 + 0.024, 0.0, zs - 0.012)
            bm_append_box(bm_gold, c_g, (0.052, width + 0.016, 0.028), rm)

        # Stepped sculpted antique-gold cheek stringer walls flanking both sides of the staircase!
        cw = 0.072
        for side_s in (-1.0, 1.0):
            v_c = side_s * (hw + cw * 0.5)
            # Sloped cheek wall built cleanly from stepped solid blocks + top sloping gold cap
            for i in range(steps):
                u_mid = -run * 0.5 + (i + 0.5) * step_d
                z_cap = z_low + (i + 1) * step_h + 0.068
                zb = z_low - 0.016
                bm_append_box(bm_ant, to_world(u_mid, v_c, (zb + z_cap) * 0.5), (step_d + 0.012, cw, z_cap - zb), rm)
                bm_append_box(bm_gold, to_world(u_mid, v_c, z_cap + 0.012), (step_d + 0.018, cw + 0.018, 0.024), rm)
            # Bottom golden stair newel bollard
            bm_append_box(bm_ant, to_world(-run * 0.5 - 0.02, v_c, z_low + 0.085), (0.086, cw + 0.018, 0.195), rm)
            bm_append_box(bm_gold, to_world(-run * 0.5 - 0.02, v_c, z_low + 0.192), (0.096, cw + 0.028, 0.026), rm)

    def decorate_platform_rims(gx, gy_n, gy_s, bal_edges, stair_specs, arch_sides=()):
        bx, by_n = tile_xy(gx, gy_n, W, H)
        _, by_s = tile_xy(gx, gy_s, W, H)
        yc = (by_n + by_s) * 0.5
        x_w, x_e = bx - 0.50, bx + 0.50
        y_s_e, y_n_e = yc - 1.00, yc + 1.00

        # Bold overhanging antique-gold upper cornice (top <= z1 - 0.012!) & lower base plinth!
        bm_append_box(bm_gold, (bx, y_n_e + 0.020, z1 - 0.028), (1.06, 0.042, 0.036))
        bm_append_box(bm_gold, (bx, y_s_e - 0.020, z1 - 0.028), (1.06, 0.042, 0.036))
        bm_append_box(bm_gold, (x_w - 0.020, yc, z1 - 0.028), (0.042, 2.06, 0.036))
        bm_append_box(bm_gold, (x_e + 0.020, yc, z1 - 0.028), (0.042, 2.06, 0.036))

        bm_append_box(bm_ant, (bx, y_n_e + 0.022, z0 + 0.028), (1.07, 0.044, 0.056))
        bm_append_box(bm_ant, (bx, y_s_e - 0.022, z0 + 0.028), (1.07, 0.044, 0.056))
        bm_append_box(bm_ant, (x_w - 0.022, yc, z0 + 0.028), (0.044, 2.07, 0.056))
        bm_append_box(bm_ant, (x_e + 0.022, yc, z0 + 0.028), (0.044, 2.07, 0.056))

        # Carved vertical corner gold pilasters framing all 4 platform corners!
        for cpx in (x_w - 0.018, x_e + 0.018):
            for cpy in (y_s_e - 0.018, y_n_e + 0.018):
                bm_append_box(bm_ant, (cpx, cpy, (z0 + z1) * 0.5), (0.072, 0.072, z1 - z0 - 0.02))

        for side in arch_sides:
            if side == 'W':
                add_side_arch_relief_x(x_w, yc, -1.0)
            elif side == 'E':
                add_side_arch_relief_x(x_e, yc, 1.0)

        # Low veined-marble & gold rim balustrades strictly >= 0.444m from every tile center!
        px_w = bx - 0.482
        px_e = bx + 0.482
        py_n = y_n_e - 0.018
        py_s = y_s_e + 0.018

        if 'N' in bal_edges:
            add_platform_balustrade_x(px_w + 0.04, px_e - 0.04, py_n, z1)
        if 'S' in bal_edges:
            add_platform_balustrade_x(px_w + 0.04, px_e - 0.04, py_s, z1)
        if 'W' in bal_edges:
            add_platform_balustrade_y(py_s + 0.04, py_n - 0.04, px_w, z1)
        if 'E' in bal_edges:
            add_platform_balustrade_y(py_s + 0.04, py_n - 0.04, px_e, z1)

        for cpx in (px_w, px_e):
            for cpy in (py_s, py_n):
                add_corner_post(cpx, cpy, z1)

        # Sculpted Golden-Stepped Veined-Marble Staircases!
        run = 0.36
        for s_edge, s_w in stair_specs:
            if s_edge == 'E':
                add_gilded_staircase(x_e + run * 0.48, yc, z0, z1, '-X', width=s_w, steps=5, run=run)
            elif s_edge == 'W':
                add_gilded_staircase(x_w - run * 0.48, yc, z0, z1, '+X', width=s_w, steps=5, run=run)
            elif s_edge == 'N':
                add_gilded_staircase(bx, y_n_e + run * 0.48, z0, z1, '-Y', width=s_w, steps=5, run=run)
            elif s_edge == 'S':
                add_gilded_staircase(bx, y_s_e - run * 0.48, z0, z1, '+Y', width=s_w, steps=5, run=run)

    # 1–4. 4 Corner Overlook Bastions (inward golden staircases + carved outer arches!)
    decorate_platform_rims(2, 3, 4, bal_edges=('N', 'S', 'W'), stair_specs=[('E', 1.16)], arch_sides=('W',))
    decorate_platform_rims(2, 7, 8, bal_edges=('N', 'S', 'W'), stair_specs=[('E', 1.16)], arch_sides=('W',))
    decorate_platform_rims(15, 3, 4, bal_edges=('N', 'S', 'E'), stair_specs=[('W', 1.16)], arch_sides=('E',))
    decorate_platform_rims(15, 7, 8, bal_edges=('N', 'S', 'E'), stair_specs=[('W', 1.16)], arch_sides=('E',))

    # 5–6. 2 Central Overpass Guard Decks (vaulted arched E/W flanks + N/S golden stairs!)
    decorate_platform_rims(6, 5, 6, bal_edges=('W', 'E'), stair_specs=[('N', 0.68), ('S', 0.68)], arch_sides=('W', 'E'))
    decorate_platform_rims(11, 5, 6, bal_edges=('W', 'E'), stair_specs=[('N', 0.68), ('S', 0.68)], arch_sides=('W', 'E'))

    # 7–8. 2 Outer Bridgehead Platforms framed inside the Twin Winged End-Arches!
    decorate_platform_rims(0, 5, 6, bal_edges=('N', 'S'), stair_specs=[('E', 1.26)], arch_sides=())
    decorate_platform_rims(17, 5, 6, bal_edges=('N', 'S'), stair_specs=[('W', 1.26)], arch_sides=())

    objs.append(bm_to_obj(
        bm_gold, "Platforms_GoldTrim", mats["gold_bright"],
        vcol_ao=dict(base_hex="#e6be58", ground_z=z0, ao_range=0.22, ao_dark=0.34, top_lift=0.12),
    ))
    objs.append(bm_to_obj(
        bm_ant, "Platforms_AntiqueGold", mats["gold_antique"],
        vcol_ao=dict(base_hex="#b8892c", ground_z=z0, ao_range=0.26, ao_dark=0.40, top_lift=0.10),
    ))
    objs.append(bm_to_obj(
        bm_marb, "Platforms_VeinedMarble", mats["veined_marble"],
        box_uv_ao=dict(scale=1.25, ground_z=z0, ao_range=0.24, ao_dark=0.34, top_lift=0.08, tint_srgb=(1.0, 0.96, 0.90)),
    ))
    objs.append(bm_to_obj(
        bm_arch_dk, "Platforms_ArchRecessStone", mats["arch_stone_dark"],
        box_uv_ao=dict(scale=1.20, ground_z=z0, ao_range=0.28, ao_dark=0.42, tint_srgb=(0.74, 0.68, 0.60)),
    ))
    return objs


# ---------------------------------------------------------------------------
# 6. 10 Blocking Landmarks: 6 Golden Winged Runic Pillars + 4 Eternal Flame Braziers
# ---------------------------------------------------------------------------

def build_blocking_landmarks(mats):
    """
    Strictly <= 0.475m half-extent inside every blocking tile:
      - 6 Tall Golden Winged Runic Pillars at (4,2), (9,3), (13,2), (4,9), (8,8), (13,9):
          stepped veined-marble & antique-gold obelisk plinth, fluted gilded shaft
          (`#c49530` baked AO) with recessed dark-bronze lancet niches & crisp glowing
          cyan Norse rune glyphs (`#22d3ee`, `emission=1.55`), crowned by soaring 3-tier
          sweeping feathered golden eagle wing blades!
      - 4 Ornate Golden Eternal Flame Braziers at (5,5), (8,4), (9,7), (12,6):
          stepped octagonal veined-marble & antique-gold pedestal, 4 curved gilded scroll
          buttress legs, fluted antique-gold goblet fire-bowl, glowing red-ember coal bed,
          and rich multi-layered fiery amber-orange sculpted flames (NEVER white!)!
    """
    objs = []
    z0 = elev_z(0)  # -0.008

    bm_gold = bmesh.new()
    bm_ant = bmesh.new()
    bm_brz = bmesh.new()
    bm_marb = bmesh.new()
    bm_rune = bmesh.new()
    bm_f_core = bmesh.new()
    bm_f_mid = bmesh.new()
    bm_f_out = bmesh.new()
    bm_coal = bmesh.new()

    # --- A. 6 Tall Golden Winged Runic Pillars ---
    for idx, (gx, gy) in enumerate(WINGED_PILLAR_TILES):
        cx, cy = tile_xy(gx, gy, W, H)

        # Stepped veined-marble & antique-gold pedestal plinth (0.74 x 0.68 -> <= 0.37m half-extent!)
        bm_append_box(bm_marb, (cx, cy, z0 + 0.044), (0.74, 0.68, 0.088))
        bm_append_box(bm_gold, (cx, cy, z0 + 0.110), (0.66, 0.60, 0.048))
        bm_append_box(bm_ant, (cx, cy, z0 + 0.178), (0.54, 0.48, 0.092), top_scale=0.84)

        # Tapered antique-gold Norse obelisk shaft (z = 0.22 .. 1.24)
        bm_append_box(bm_ant, (cx, cy, z0 + 0.72), (0.38, 0.34, 1.02), top_scale=0.88)
        # 4 sculpted burnished-gold corner pilasters framing the recessed rune niches
        for sx in (-1.0, 1.0):
            for sy in (-1.0, 1.0):
                bm_append_box(bm_gold, (cx + sx * 0.166, cy + sy * 0.146, z0 + 0.72), (0.072, 0.068, 1.02))

        # Recessed dark-bronze Gothic lancet niches on North & South faces with crisp glowing cyan Norse runes!
        # Strictly >= 15mm step separation -> ZERO Z-fighting!
        for sy in (-1.0, 1.0):
            bm_append_box(bm_brz, (cx, cy + sy * 0.174, z0 + 0.72), (0.21, 0.016, 0.86))
            # Pointed lancet arch cap in dark bronze
            bm_append_box(bm_brz, (cx, cy + sy * 0.174, z0 + 1.15), (0.148, 0.016, 0.148), rot_deg(roll=45.0))
            # Crisp glowing cyan Elder-Futhark Norse rune glyphs proud of dark bronze backing!
            ry = cy + sy * 0.190
            bm_append_box(bm_rune, (cx, ry, z0 + 0.72), (0.028, 0.015, 0.74))
            for k, rz in enumerate((z0 + 0.44, z0 + 0.62, z0 + 0.80, z0 + 0.98)):
                ang = 36.0 if (k + idx) % 2 == 0 else -36.0
                bm_append_box(bm_rune, (cx, ry, rz), (0.132, 0.015, 0.026), rot_deg(roll=ang))
                if k % 2 == 1:
                    bm_append_box(bm_rune, (cx, ry, rz + 0.06), (0.064, 0.015, 0.064), rot_deg(roll=45.0))
            # Glowing cyan spearhead diamond at top of lancet
            bm_append_box(bm_rune, (cx, ry, z0 + 1.14), (0.068, 0.015, 0.068), rot_deg(roll=45.0))
            # Delicate outer bright-gold chevron arch molding framing the top of the lancet niche
            for sx in (-1.0, 1.0):
                bm_append_box(bm_gold, (cx + sx * 0.056, cy + sy * 0.198, z0 + 1.17), (0.118, 0.022, 0.024), rot_deg(roll=-sx * 45.0))

        # Slim glowing cyan vertical rune slits on East & West flanks
        for sx in (-1.0, 1.0):
            bm_append_box(bm_brz, (cx + sx * 0.194, cy, z0 + 0.71), (0.016, 0.13, 0.72))
            bm_append_box(bm_rune, (cx + sx * 0.210, cy, z0 + 0.71), (0.014, 0.032, 0.56))
            for rz in (z0 + 0.56, z0 + 0.86):
                bm_append_box(bm_rune, (cx + sx * 0.210, cy, rz), (0.014, 0.072, 0.024), rot_deg(pitch=35.0))

        # Sculpted Gothic-Asgardian Crown Cap & Central Spear Finial (z = 1.24 .. 1.58)
        bm_append_box(bm_gold, (cx, cy, z0 + 1.25), (0.44, 0.38, 0.068))
        bm_append_box(bm_ant, (cx, cy, z0 + 1.38), (0.32, 0.26, 0.20), top_scale=0.32)
        bm_append_box(bm_gold, (cx, cy, z0 + 1.54), (0.13, 0.13, 0.16), top_scale=0.12)

        # Twin Sweeping 3-Tier Sculpted Feathered Golden Eagle Wings cradling the crown!
        # Root at ±0.085 + spread_x 0.375 = 0.460m (strictly <= 0.475m!) & soars to z ~ 1.88m!
        for sx in (-1.0, 1.0):
            bm_append_eagle_wing(
                bm_gold,
                bm_ant,
                root_pos=Vector((cx + sx * 0.085, cy, z0 + 0.94)),
                span_dir=Vector((sx, 0.0, 0.0)),
                face_normal=Vector((0.0, -1.0, 0.0)),
                scale=1.08,
                spread_x=0.375,
                rise_z=0.94,
                n_primary=7,
                n_secondary=4,
                inward_hook=0.16,
            )

    # --- B. 4 Ornate Golden Eternal Flame Braziers ---
    for idx, (gx, gy) in enumerate(BRAZIER_TILES):
        cx, cy = tile_xy(gx, gy, W, H)

        # Stepped octagonal veined-marble & antique-gold pedestal base (r = 0.39m <= 0.475m!)
        bm_append_cyl(bm_marb, (cx, cy, z0 + 0.044), 0.39, 0.36, 0.088, segs=8)
        bm_append_cyl(bm_ant, (cx, cy, z0 + 0.110), 0.33, 0.28, 0.050, segs=8)

        # Central sculpted antique-gold pedestal baluster column
        bal_prof = [
            (0.24, z0 + 0.130), (0.15, z0 + 0.195), (0.11, z0 + 0.340),
            (0.16, z0 + 0.435), (0.13, z0 + 0.525), (0.22, z0 + 0.585),
        ]
        bm_append_lathe(bm_ant, bal_prof, (cx, cy, 0.0), segs=8)

        # 4 Ornate Curved Gilded Scroll Buttress Legs with Lion-Paw Feet!
        for k in range(4):
            ang = math.radians(45.0 + k * 90.0)
            ca, sa = math.cos(ang), math.sin(ang)
            leg_pts = [
                Vector((cx + ca * 0.34, cy + sa * 0.34, z0 + 0.09)),
                Vector((cx + ca * 0.30, cy + sa * 0.30, z0 + 0.22)),
                Vector((cx + ca * 0.19, cy + sa * 0.19, z0 + 0.39)),
                Vector((cx + ca * 0.26, cy + sa * 0.26, z0 + 0.55)),
                Vector((cx + ca * 0.36, cy + sa * 0.36, z0 + 0.68)),
            ]
            bm_append_tube_path(bm_gold, leg_pts, [0.054, 0.045, 0.036, 0.042, 0.048], segs=5, oval_ratio=0.78)
            bm_append_box(bm_gold, (cx + ca * 0.35, cy + sa * 0.35, z0 + 0.105), (0.10, 0.10, 0.058), rot_deg(yaw=45.0 + k * 90.0))

        # Broad Fluted Antique-Gold Goblet Fire-Bowl (`z = 0.56 .. 0.85`, `r_max = 0.40m`!)
        bowl_prof = [
            (0.19, z0 + 0.56),
            (0.29, z0 + 0.62),
            (0.37, z0 + 0.72),
            (0.405, z0 + 0.81),
            (0.38, z0 + 0.85),
            (0.31, z0 + 0.84),
            (0.26, z0 + 0.76),
        ]
        bm_append_lathe(bm_ant, bowl_prof, (cx, cy, 0.0), segs=12, cap_bottom=True, cap_top=True)
        # Bright burnished-gold overhanging rim crown collar around the top of the goblet!
        rim_prof = [
            (0.39, z0 + 0.79),
            (0.42, z0 + 0.82),
            (0.40, z0 + 0.855),
            (0.35, z0 + 0.855),
        ]
        bm_append_lathe(bm_gold, rim_prof, (cx, cy, 0.0), segs=12, cap_bottom=True, cap_top=True)

        # 8 Sculpted Vertical Bronze & Bright-Gold Flutes hugging exterior of goblet bowl!
        for k in range(8):
            ang = 2.0 * math.pi * k / 8.0
            ca, sa = math.cos(ang), math.sin(ang)
            f_pts = [
                Vector((cx + ca * 0.25, cy + sa * 0.25, z0 + 0.60)),
                Vector((cx + ca * 0.36, cy + sa * 0.36, z0 + 0.71)),
                Vector((cx + ca * 0.412, cy + sa * 0.412, z0 + 0.80)),
            ]
            bm_append_tube_path(bm_brz if k % 2 == 0 else bm_gold, f_pts, [0.024, 0.030, 0.024], segs=4)

        # Glowing Dark-Red Ember Coal Bed nestled inside the goblet (`z = 0.78 .. 0.84`)
        bm_append_cyl(bm_coal, (cx, cy, z0 + 0.81), 0.29, 0.23, 0.072, segs=8)

        # Rich Multi-Layered Fiery Amber-Orange Sculpted Eternal Flames (`z = 0.82 .. 1.38`)!
        # ACES-safe saturated gold/amber/orange — NEVER bleached white!
        sw = idx * 1.35
        # Inner blazing golden heart spire
        bm_append_flame_tongue(bm_f_core, (cx, cy, z0 + 0.82), height=0.54, radius=0.145, swirl_ang=sw, lean=(0.02, -0.02))
        bm_append_flame_tongue(bm_f_core, (cx + 0.03, cy - 0.03, z0 + 0.82), height=0.41, radius=0.105, swirl_ang=sw + 2.1, lean=(-0.03, 0.02))
        # 5 swirling warm amber-gold mid-layer tongues
        for k in range(5):
            a = sw + k * (2.0 * math.pi / 5.0)
            bm_append_flame_tongue(
                bm_f_mid,
                (cx + math.cos(a) * 0.115, cy + math.sin(a) * 0.115, z0 + 0.82),
                height=0.39 + 0.07 * (k % 2),
                radius=0.105,
                swirl_ang=a + 0.6,
                lean=(math.cos(a) * 0.045, math.sin(a) * 0.045),
            )
        # 6 outer deep fiery-orange curling flame petals framing the bowl rim!
        for k in range(6):
            a = sw + 0.3 + k * (2.0 * math.pi / 6.0)
            bm_append_flame_tongue(
                bm_f_out,
                (cx + math.cos(a) * 0.175, cy + math.sin(a) * 0.175, z0 + 0.82),
                height=0.27 + 0.06 * (k % 2),
                radius=0.082,
                swirl_ang=a + 1.3,
                lean=(math.cos(a) * 0.065, math.sin(a) * 0.065),
            )

    objs.append(bm_to_obj(
        bm_gold, "Landmarks_GoldBurnished", mats["gold_bright"],
        vcol_ao=dict(base_hex="#eac45e", ground_z=z0, ao_range=0.36, ao_dark=0.36, top_lift=0.14),
    ))
    objs.append(bm_to_obj(
        bm_ant, "Landmarks_GoldAntique", mats["gold_antique"],
        vcol_ao=dict(base_hex="#c49530", ground_z=z0, ao_range=0.38, ao_dark=0.42, top_lift=0.12),
    ))
    objs.append(bm_to_obj(
        bm_brz, "Landmarks_BronzeRecess", mats["gold_bronze"],
        vcol_ao=dict(base_hex="#684a1e", ground_z=z0, ao_range=0.32, ao_dark=0.40, top_lift=0.08),
    ))
    objs.append(bm_to_obj(
        bm_marb, "Landmarks_VeinedMarbleBases", mats["veined_marble"],
        box_uv_ao=dict(scale=1.20, ground_z=z0, ao_range=0.22, ao_dark=0.36, tint_srgb=(1.0, 0.96, 0.90)),
    ))
    objs.append(bm_to_obj(bm_rune, "Landmarks_RuneGlow", mats["rune_cyan"]))
    objs.append(bm_to_obj(bm_coal, "Landmarks_BrazierCoals", mats["coal_ember"]))
    objs.append(bm_to_obj(bm_f_core, "Landmarks_FlameCore", mats["flame_core"], smooth=True))
    objs.append(bm_to_obj(bm_f_mid, "Landmarks_FlameMid", mats["flame_mid"], smooth=True))
    objs.append(bm_to_obj(bm_f_out, "Landmarks_FlameOuter", mats["flame_outer"], smooth=True))
    return objs


# ---------------------------------------------------------------------------
# 7. 16 Rim-Clustered Hindering Cover Tiles (<= 0.34m tall, Center r >= 0.285m Clear!)
# ---------------------------------------------------------------------------

def build_hindering_cover(mats):
    """
    Strictly verifies:
      - Height <= 0.335m above elev_z(0) (contract <= 0.340m)
      - Tile center radius >= 0.295m completely clear (contract >= 0.285m)
      - Outer footprint <= 0.478m half-extent inside tile
      - ZERO Z-fighting (all stacked layers >= 13mm apart!)
    4 Authentic Concept-Art Asgardian Cover Archetypes:
      1. Fallen ornate antique-gold amphora urns spilling little gold coins & marble shards
      2. Cracked rune-carved golden stone tablets with dark-bronze recess & glowing cyan runes
      3. Broken cream-veined-marble & gold balustrade fragments
      4. Leaning circular bronze-and-gold Asgardian war shields braced against marble blocks
    """
    objs = []
    z0 = elev_z(0)  # -0.008

    bm_gold = bmesh.new()
    bm_ant = bmesh.new()
    bm_brz = bmesh.new()
    bm_marb = bmesh.new()
    bm_wood = bmesh.new()
    bm_rune = bmesh.new()

    def add_fallen_urn(cx, cy, corner_sx, corner_sy):
        """Fallen antique-gold Greek/Norse amphora urn tucked into tile corner + spilled coins & marble shards!"""
        px = cx + corner_sx * 0.320
        py = cy + corner_sy * 0.320
        tan_yaw = math.degrees(math.atan2(-corner_sx, corner_sy))
        rm = rot_deg(yaw=tan_yaw) @ rot_deg(roll=85.0)
        urn_prof = [
            (0.052, -0.125), (0.040, -0.102), (0.102, -0.044),
            (0.108,  0.018), (0.052,  0.080), (0.064,  0.108),
            (0.078,  0.124), (0.058,  0.126),
        ]
        bm_append_lathe(bm_ant, urn_prof, (px, py, z0 + 0.108), rot_mat3=rm, segs=10)
        # Raised burnished-gold belly rib band + twin S-handles + dark recessed amphora mouth
        bm_append_cyl(bm_gold, (px, py, z0 + 0.108), 0.114, 0.114, 0.028, rot_mat3=rm, segs=10)
        bm_append_cyl(bm_brz, Vector((px, py, z0 + 0.108)) + rm @ Vector((0.0, 0.0, 0.118)), 0.046, 0.046, 0.022, rot_mat3=rm, segs=8)
        for hs in (-1.0, 1.0):
            hp = Vector((px, py, z0 + 0.108)) + rm @ Vector((hs * 0.082, 0.0, 0.062))
            bm_append_box(bm_gold, hp, (0.028, 0.024, 0.078), rm)
        # Spilled little burnished-gold Asgardian coins & broken veined-marble temple shards along rim (r >= 0.305m!)
        coin_spots = [
            (corner_sx * 0.415, corner_sy * 0.105, 0.014, 0.032),
            (corner_sx * 0.390, corner_sy * 0.035, 0.014, 0.028),
            (corner_sx * 0.432, corner_sy * 0.055, 0.026, 0.026),
            (corner_sx * 0.140, corner_sy * 0.405, 0.014, 0.030),
        ]
        for dx, dy, cz, cr in coin_spots:
            bm_append_cyl(bm_gold, (cx + dx, cy + dy, z0 + cz), cr, cr, 0.018, segs=8)
        # Broken veined-marble temple shard slabs
        bm_append_box(bm_marb, (cx + corner_sx * 0.06, cy + corner_sy * 0.395, z0 + 0.024), (0.105, 0.078, 0.044), rot_deg(yaw=tan_yaw - 22.0))
        bm_append_box(bm_gold, (cx + corner_sx * 0.395, cy + corner_sy * -0.04, z0 + 0.022), (0.084, 0.066, 0.040), rot_deg(yaw=tan_yaw + 18.0))

    def add_cracked_runestone(cx, cy, edge_dir):
        """Cracked rune-carved golden stone tablet resting along one tile edge with cyan rune inlays!"""
        off = 0.386
        if edge_dir in ('N', 'S'):
            s = 1.0 if edge_dir == 'N' else -1.0
            px, py, rm = cx, cy + s * off, Matrix.Identity(3)
        else:
            s = 1.0 if edge_dir == 'E' else -1.0
            px, py, rm = cx + s * off, cy, rot_deg(yaw=90.0)

        p_a = Vector((px, py, z0 + 0.074)) + rm @ Vector((-0.162, 0.0, 0.0))
        p_b = Vector((px, py, z0 + 0.064)) + rm @ Vector(( 0.168, 0.0, 0.0))
        rm_a = rm @ rot_deg(yaw=3.5, pitch=4.5)
        rm_b = rm @ rot_deg(yaw=-4.5, pitch=-3.5)

        # Chunky cracked antique-gold carved stone slabs + proud beveled border + bronze rune trough + cyan rune bar (>= 14mm steps!)
        bm_append_box(bm_ant, p_a, (0.31, 0.156, 0.148), rm_a)
        bm_append_box(bm_gold, p_a + Vector((0, 0, 0.066)), (0.322, 0.164, 0.026), rm_a)
        bm_append_box(bm_brz, p_a + Vector((0, 0, 0.082)), (0.24, 0.082, 0.016), rm_a)
        bm_append_box(bm_rune, p_a + Vector((0, 0, 0.097)), (0.18, 0.028, 0.015), rm_a)

        bm_append_box(bm_ant, p_b, (0.27, 0.148, 0.128), rm_b)
        bm_append_box(bm_gold, p_b + Vector((0, 0, 0.056)), (0.282, 0.156, 0.024), rm_b)
        bm_append_box(bm_brz, p_b + Vector((0, 0, 0.072)), (0.19, 0.074, 0.016), rm_b)
        bm_append_box(bm_rune, p_b + Vector((0, 0, 0.086)), (0.13, 0.026, 0.015), rm_b)

        # Fallen corner stone chip right beside the crack
        p_c = Vector((px, py, z0 + 0.028)) + rm @ Vector((0.01, -0.02, 0.0))
        bm_append_box(bm_marb, p_c, (0.068, 0.062, 0.054), rm @ rot_deg(yaw=26.0))

    def add_balustrade_fragment(cx, cy, edge_dir):
        """Broken cream-veined-marble & antique-gold balustrade fragment (len 0.70m, height 0.32m!)."""
        off = 0.400
        length = 0.70
        depth = 0.145
        if edge_dir in ('N', 'S'):
            s = 1.0 if edge_dir == 'N' else -1.0
            px, py, rm = cx, cy + s * off, Matrix.Identity(3)
        else:
            s = 1.0 if edge_dir == 'E' else -1.0
            px, py, rm = cx + s * off, cy, rot_deg(yaw=90.0)

        # Base veined-marble plinth + antique-gold fillet
        bm_append_box(bm_marb, (px, py, z0 + 0.036), (length, depth, 0.072), rm)
        bm_append_box(bm_ant, (px, py, z0 + 0.084), (length + 0.018, depth + 0.014, 0.024), rm)
        # Intact square marble end-post + gilded cap
        bm_append_box(bm_marb, Vector((px, py, z0 + 0.198)) + rm @ Vector((-length * 0.43, 0.0, 0.0)), (0.104, depth, 0.214), rm)
        bm_append_box(bm_gold, Vector((px, py, z0 + 0.314)) + rm @ Vector((-length * 0.43, 0.0, 0.0)), (0.118, depth + 0.016, 0.026), rm)
        # 4 sculpted veined-marble balusters with golden mid-collars
        for bx_o in (-0.155, -0.025, 0.105, 0.235):
            bm_append_box(bm_marb, Vector((px, py, z0 + 0.180)) + rm @ Vector((bx_o, 0.0, 0.0)), (0.064, 0.078, 0.174), rm)
            bm_append_box(bm_gold, Vector((px, py, z0 + 0.180)) + rm @ Vector((bx_o, 0.0, 0.0)), (0.072, 0.086, 0.024), rm)
        # Molded burnished-gold handrail stopping cleanly at the jagged break
        bm_append_box(bm_gold, Vector((px, py, z0 + 0.282)) + rm @ Vector((-0.06, 0.0, 0.0)), (length * 0.78, depth + 0.016, 0.040), rm)
        # Fallen marble block & broken baluster chunk at broken end
        bm_append_box(bm_marb, Vector((px, py, z0 + 0.042)) + rm @ Vector((length * 0.44, 0.0, 0.0)), (0.094, 0.088, 0.082), rm @ rot_deg(yaw=24.0))

    def add_leaning_shield(cx, cy, edge_dir):
        """Circular domed bronze-and-gold Asgardian war shield braced against a veined-marble block, facing South!"""
        if edge_dir == 'N':
            px, py_blk, py_sh = cx, cy + 0.418, cy + 0.362
        else:
            px, py_blk, py_sh = cx, cy - 0.348, cy - 0.402

        # Carved veined-marble support plinth + gold cornice cap + mahogany timber weapon brace
        bm_append_box(bm_marb, (px, py_blk, z0 + 0.082), (0.44, 0.088, 0.164))
        bm_append_box(bm_gold, (px, py_blk, z0 + 0.174), (0.46, 0.104, 0.030))
        bm_append_box(bm_wood, (px - 0.12, py_blk, z0 + 0.204), (0.16, 0.062, 0.052), rot_deg(roll=12.0))

        # Bold round domed bronze-and-gold Asgardian war shield facing South (-Y), leaning gracefully back (+14 deg)!
        # Note: R_x(+76 deg) maps local +Z to (0, -0.97, +0.24) = SOUTH & slightly UP (front facing camera!)
        sh_rm = rot_deg(pitch=76.0)
        sh_pos = Vector((px + 0.04, py_sh, z0 + 0.166))
        # Bronze main shield face plate
        bm_append_cyl(bm_brz, sh_pos, 0.156, 0.144, 0.024, rot_mat3=sh_rm, segs=14)
        # Burnished-gold backing rim stepped 14mm BEHIND (-Z) bronze plate & wider radially (ZERO coplanar faces!)
        bm_append_cyl(bm_gold, sh_pos + sh_rm @ Vector((0.0, 0.0, -0.014)), 0.170, 0.168, 0.026, rot_mat3=sh_rm, segs=14)
        # Raised concentric burnished-gold hemispherical boss umbo + bold cross-strap ribs (15mm proud in FRONT +Z!)
        bm_append_cyl(bm_gold, sh_pos + sh_rm @ Vector((0.0, 0.0, +0.022)), 0.062, 0.024, 0.042, rot_mat3=sh_rm, segs=10)
        bm_append_box(bm_ant, sh_pos + sh_rm @ Vector((0.0, 0.0, +0.015)), (0.295, 0.032, 0.024), sh_rm)
        bm_append_box(bm_ant, sh_pos + sh_rm @ Vector((0.0, 0.0, +0.015)), (0.032, 0.295, 0.024), sh_rm)

    cover_plan = [
        # Outer corners (Fallen Gold Amphorae & Cracked Runestones matching concept art!)
        ((1, 2),  "runestone",  'N'),
        ((16, 9), "runestone",  'S'),
        ((1, 9),  "urn",        (-1.0, -1.0)),
        ((16, 2), "urn",        ( 1.0,  1.0)),
        # Mid-outer flanks (Broken Marble Balustrade Fragments & Leaning War Shields!)
        ((3, 5),  "balustrade", 'N'),
        ((14, 6), "balustrade", 'S'),
        ((3, 6),  "shield",     'S'),
        ((14, 5), "shield",     'N'),
        # Mid North/South avenues (Leaning Shields, Fallen Urn, Cracked Runestone!)
        ((7, 2),  "shield",     'N'),
        ((10, 9), "shield",     'S'),
        ((7, 9),  "runestone",  'S'),
        ((10, 2), "urn",        ( 1.0,  1.0)),
        # Central overpass flanks
        ((7, 5),  "runestone",  'N'),
        ((10, 6), "urn",        (-1.0, -1.0)),
        ((7, 6),  "balustrade", 'S'),
        ((10, 5), "balustrade", 'N'),
    ]

    assert {t for t, _, _ in cover_plan} == set(HINDERING_TILES), "Cover plan mismatch!"

    for (gx, gy), kind, arg in cover_plan:
        cx, cy = tile_xy(gx, gy, W, H)
        if kind == "urn":
            add_fallen_urn(cx, cy, arg[0], arg[1])
        elif kind == "runestone":
            add_cracked_runestone(cx, cy, arg)
        elif kind == "balustrade":
            add_balustrade_fragment(cx, cy, arg)
        elif kind == "shield":
            add_leaning_shield(cx, cy, arg)

    objs.append(bm_to_obj(
        bm_gold, "Cover_GoldBurnished", mats["gold_bright"],
        vcol_ao=dict(base_hex="#eac45e", ground_z=z0, ao_range=0.18, ao_dark=0.34, top_lift=0.14),
    ))
    objs.append(bm_to_obj(
        bm_ant, "Cover_GoldAntique", mats["gold_antique"],
        vcol_ao=dict(base_hex="#c49530", ground_z=z0, ao_range=0.18, ao_dark=0.40, top_lift=0.12),
    ))
    objs.append(bm_to_obj(
        bm_brz, "Cover_BronzeShields", mats["gold_bronze"],
        vcol_ao=dict(base_hex="#765422", ground_z=z0, ao_range=0.18, ao_dark=0.40, top_lift=0.10),
    ))
    objs.append(bm_to_obj(
        bm_marb, "Cover_VeinedMarble", mats["veined_marble"],
        box_uv_ao=dict(scale=1.10, ground_z=z0, ao_range=0.16, ao_dark=0.36, tint_srgb=(1.0, 0.96, 0.90)),
    ))
    objs.append(bm_to_obj(
        bm_wood, "Cover_TimberBraces", mats["wood_dark"],
        box_uv_ao=dict(scale=1.10, ground_z=z0, ao_range=0.16, ao_dark=0.35, tint_srgb=(0.92, 0.86, 0.80)),
    ))
    objs.append(bm_to_obj(bm_rune, "Cover_RuneInlays", mats["rune_cyan"]))
    return objs


# ---------------------------------------------------------------------------
# 8. Automated Tactical Grid, Clearance & Sightline Contract Verification
# ---------------------------------------------------------------------------

def verify_tactical_grid(objs):
    """Mathematically verify every tactical clearance, height, rim, and South sightline rule!"""
    z_gnd = elev_z(0)
    z_elev = elev_z(1)

    south_max_z = -99.0
    backdrop_intrusion = False
    rails_intrusion = False
    hind_max_z = -99.0
    hind_min_r = 99.0
    hind_max_off = 0.0
    block_max_off = 0.0
    plat_bal_min_r = 99.0

    for o in objs:
        if o.type != 'MESH':
            continue
        mw = o.matrix_world
        for v in o.data.vertices:
            wp = mw @ v.co
            if wp.y < -H * 0.5 - 0.02:
                south_max_z = max(south_max_z, wp.z)
            if o.name.startswith("Backdrop_"):
                if abs(wp.x) < W * 0.5 + 0.04 and abs(wp.y) < H * 0.5 + 0.04:
                    backdrop_intrusion = True
            if o.name.startswith("Rails_"):
                if abs(wp.x) < W * 0.5 + 0.03 and abs(wp.y) < H * 0.5 + 0.03:
                    rails_intrusion = True
            if o.name.startswith("Cover_"):
                hind_max_z = max(hind_max_z, wp.z)
                best_r = 99.0
                best_off = 99.0
                for gx, gy in HINDERING_TILES:
                    tx, ty = tile_xy(gx, gy, W, H)
                    r = math.hypot(wp.x - tx, wp.y - ty)
                    off = max(abs(wp.x - tx), abs(wp.y - ty))
                    if r < best_r:
                        best_r = r
                        best_off = off
                hind_min_r = min(hind_min_r, best_r)
                hind_max_off = max(hind_max_off, best_off)
            if o.name.startswith("Landmarks_"):
                best_off = min(
                    max(abs(wp.x - tile_xy(gx, gy, W, H)[0]), abs(wp.y - tile_xy(gx, gy, W, H)[1]))
                    for gx, gy in BLOCKING_TILES
                )
                block_max_off = max(block_max_off, best_off)
            if o.name.startswith("Platforms_") and wp.z > z_elev + 0.01:
                for gx, gy in ELEV_TILES:
                    tx, ty = tile_xy(gx, gy, W, H)
                    if abs(wp.x - tx) < 0.51 and abs(wp.y - ty) < 0.51:
                        plat_bal_min_r = min(plat_bal_min_r, max(abs(wp.x - tx), abs(wp.y - ty)))

    print(f"[QA CHECK] South edge (by < -6.02) max Z = {south_max_z:.3f} (contract <= 0.140)")
    print(f"[QA CHECK] Gatehouse Backdrop intrudes into playable board? {backdrop_intrusion} (contract False)")
    print(f"[QA CHECK] Bridge Balustrades intrude into playable board? {rails_intrusion} (contract False)")
    print(f"[QA CHECK] Blocking landmarks max tile half-extent = {block_max_off:.3f} (contract <= 0.480)")
    print(f"[QA CHECK] Hindering cover max height above floor = {hind_max_z - z_gnd:.3f} (contract <= 0.340)")
    print(f"[QA CHECK] Hindering cover min center radius = {hind_min_r:.3f} (contract >= 0.285), max tile half-extent = {hind_max_off:.3f}")
    print(f"[QA CHECK] Elevated balustrades min tile-center Chebyshev dist = {plat_bal_min_r:.3f} (contract >= 0.440)")

    assert south_max_z <= 0.140, f"South rim too tall! {south_max_z:.3f}"
    assert not backdrop_intrusion, "Gatehouse arch intrudes into playable 18x12 board!"
    assert not rails_intrusion, "Bridge balustrade intrudes into playable 18x12 board!"
    assert block_max_off <= 0.480, f"Blocking landmark spills outside tile! {block_max_off:.3f}"
    assert (hind_max_z - z_gnd) <= 0.340, f"Hindering cover too tall! {hind_max_z - z_gnd:.3f}"
    assert hind_min_r >= 0.285, f"Hindering cover encroaches on tile center! {hind_min_r:.3f}"
    assert hind_max_off <= 0.485, f"Hindering cover spills outside tile! {hind_max_off:.3f}"
    assert plat_bal_min_r >= 0.440, f"Elevated balustrade encroaches on tile center! {plat_bal_min_r:.3f}"


# ---------------------------------------------------------------------------
# Main Build + Dual Export + GLB Optimize + 4-Panel Audit Render
# ---------------------------------------------------------------------------

def build_asgard_diorama():
    clear_scene()
    mats = build_materials()

    objs = []
    objs.extend(build_asgard_board_surface(mats))
    objs.extend(build_cosmic_resin_plinth(mats))
    objs.extend(build_bridge_balustrades(mats))
    objs.extend(build_twin_winged_gatehouse_arches(mats))
    objs.extend(build_elevated_platforms_and_stairs(mats))
    objs.extend(build_blocking_landmarks(mats))
    objs.extend(build_hindering_cover(mats))

    verify_tactical_grid(objs)

    mt_counts = {}
    for o in objs:
        if o.type == 'MESH' and o.data.materials:
            for m in o.data.materials:
                mt = int(m.get("mobile_mat_type", 0))
                mt_counts[mt] = mt_counts.get(mt, 0) + 1
    print(f"[QA MAT_TYPES] {sorted(mt_counts.items())}")

    models_dir = r"D:\heroclix\public\models"
    mobile_dir = r"D:\heroclix\blender\mobile_meshes"
    audit_png = r"D:\heroclix\qa-artifacts\diorama_audit\asgard_audit.png"

    export_diorama_dual(
        "diorama_asgard",
        objs,
        models_dir,
        mobile_dir,
        mobile_keep_exact_prefixes=(
            "Floor_",
            "Frame_",
            "Platforms_",
        ),
        mobile_max_verts=28000,
    )

    glb_path = os.path.join(models_dir, "diorama_asgard.glb")
    p0, p1, b0, b1 = optimize_one(glb_path)
    print(
        f"[OPT DIORAMA] diorama_asgard.glb prims: {p0} -> {p1} | "
        f"size: {b0/1024:.1f}KB -> {b1/1024:.1f}KB ({b0/max(1,b1):.1f}x)"
    )

    sample_markers = [
        (8, 6, 0, "#3b82f6"),   # Center Rainbow Bridge clear floor
        (2, 3, 1, "#f59e0b"),   # NW Elevated Corner Bastion
        (6, 5, 1, "#22c55e"),   # West Central Overpass Guard Deck
        (17, 5, 1, "#ef4444"),  # East Outer Bridgehead inside Winged Gatehouse Arch
    ]
    render_diorama_audit_sheet(glb_path, audit_png, W, H, sample_markers=sample_markers)


if __name__ == "__main__":
    build_asgard_diorama()
