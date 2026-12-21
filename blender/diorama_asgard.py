"""
HERO-TABLETOP — Full-3D Sculpted Tabletop Diorama Board:
ASGARD BIFROST BRIDGE (18x12) — High-Resolution PBR Textured Edition

Museum-grade sculpted Golden Asgardian Rainbow Bridge diorama built strictly to the
diorama_core.py 18x12 tactical square grid contract (TILE_SIZE=1.0, ELEV_H=0.45) and
crafted to fit closely to the approved concept art:
  - Carved 18x12 Bifrost Rainbow Bridge floor (`asgard_board_albedo/normal/rough/emissive`,
    mobile_mat_type=5, emission_strength=0.45) with iridescent prismatic rainbow crystal
    tiles, gilded Nordic square grid inlays, and gilded cream-marble vertical risers
    (`asgard_wall_albedo/normal/rough`, mobile_mat_type=7, box UVs scale=1.5).
  - Deep Starry Cosmic-Nebula Resin Outer Plinth Flanks (`by > +6.06` & `by < -6.06` +
    outer end wraps, recessed cleanly at `z = -0.062` down to `SLAB_BOT_Z = -0.380`)
    textured with `asgard_space_albedo.jpg` + `asgard_space_emissive.jpg` with glossy
    poured-resin clearcoat reflection & rich mobile nebula vertex colors (`mobile_mat_type=3`)!
  - Ornate Sculpted Golden Asgardian Bridge Balustrades with filigree scrollwork bays &
    finial newel posts along the full North edge (`by = +6.10`, height ~0.43m), West/East
    end return balustrades flanking the gates, and low ornate gilded curb molding along
    the South edge (`by = -6.10`, height <= 0.135m so default South camera stays 100% open!).
  - Twin Soaring Winged-Gold Asgardian Gatehouse Arches framing the far West (`bx < -9.08`)
    and far East (`bx > +9.08`) outer ends of the bridge — molded pointed golden archways
    with turquoise Nordic rune piers & dramatic multi-feather upswept golden Valkyrie wings
    soaring to `z ~ 2.18m`!
  - 8 Elevated Golden-Marble Fortified Platforms (16 ELEV_TILES, `elev_z(1) = 0.442`):
      * 4 Corner Bastions: (2,3..4), (15,3..4), (2,7..8), (15,7..8) with marble-and-gold
        perimeter balustrades (`>= 0.44m` from tile center), recessed side arch reliefs &
        grand gilded marble staircases descending inward onto clear tiles.
      * 2 Central Overpass Guard Decks: (6,5..6), (11,5..6) with arched carved marble
        flanks, outer rim balustrades & North/South staircases descending onto clear tiles.
      * 2 Outer Bridgehead Platforms: (0,5..6), (17,5..6) framed inside the Twin Winged
        Gatehouse Arches with broad grand staircases descending onto (1,5..6) & (16,5..6).
  - 10 Heroic Blocking Landmarks (`<= 0.48m` half-extent per tile):
      * 5 Towering Winged Golden Asgardian Gate Pillars at (4,2), (13,2), (4,9), (13,9), (8,8)
        with stepped gilded pedestals, recessed glowing turquoise Nordic rune panels framed
        by proud 3D golden runes, and twin soaring upswept multi-feather golden wing crests!
      * 5 Ornate Sculpted Golden Eternal Flame Brazier Monuments at (8,4), (9,7), (5,5),
        (12,6), (9,3) with stepped octagonal marble bases, 4 curved gilded scroll legs,
        fluted golden chalice bowls, glowing ember beds & twisting sculptural golden-amber fire!
  - 16 Rim-Clustered Hindering Cover Tiles (`z <= 0.34m`, center clear `r >= 0.28m`):
      fallen gilded temple urns with scattered shards, cracked golden Nordic runestone slabs
      with glowing turquoise inlays, low carved marble-and-gold balustrade fragments, and
      leaning round bronze-and-gold Asgardian warrior shields!

Outputs:
  - D:\\heroclix\\public\\models\\diorama_asgard.glb  (Draco optimized)
  - D:\\heroclix\\blender\\mobile_meshes\\diorama_asgard.json  (<= 28,000 verts, Uint16-safe!)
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
    build_carved_board_surface,
    build_sculpted_staircase,
    elev_z,
    export_diorama_dual,
    hex_vary,
    make_diorama_mat,
    make_textured_pbr_mat,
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

WINGED_PILLAR_TILES = [(4, 2), (13, 2), (4, 9), (13, 9), (8, 8)]
BRAZIER_TILES = [(8, 4), (9, 7), (5, 5), (12, 6), (9, 3)]
BLOCKING_TILES = set(WINGED_PILLAR_TILES + BRAZIER_TILES)

HINDERING_TILES = [
    (3, 5), (14, 6), (3, 6), (14, 5),
    (7, 2), (10, 9), (7, 9), (10, 2),
    (7, 5), (10, 6), (7, 6), (10, 5),
    (1, 2), (16, 9), (1, 9), (16, 2),
]

assert len(ELEV_TILES) == 16
assert len(WINGED_PILLAR_TILES) == 5
assert len(BRAZIER_TILES) == 5
assert len(BLOCKING_TILES) == 10
assert len(set(HINDERING_TILES)) == 16
assert not (ELEV_TILES & BLOCKING_TILES)
assert not (ELEV_TILES & set(HINDERING_TILES))
assert not (BLOCKING_TILES & set(HINDERING_TILES))


# ---------------------------------------------------------------------------
# Lean Architectural & Sculptural BMesh Primitives (Clean, Low-Poly, UV-Ready)
# ---------------------------------------------------------------------------

def bm_to_obj(bm, name, mat, smooth=False, box_uv_scale=None, recalc=True):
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
    if box_uv_scale is not None:
        apply_box_uv(obj, scale=box_uv_scale)
    return obj


def bm_append_box(bm, center, size, rot_mat3=None, bevel=0.0, top_scale=1.0):
    """Append a clean box (optional 1-seg bevel or trapezoidal top taper) into bm."""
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


def bm_append_prism(bm, pts_2d, z_bot, z_top, rot_mat3=None, offset=(0.0, 0.0, 0.0), bevel=0.0):
    """Extrude a CCW 2D polygon [(x,y), ...] from z_bot..z_top with optional bevel."""
    tmp = bmesh.new()
    bv = [tmp.verts.new(Vector((px, py, z_bot))) for px, py in pts_2d]
    tv = [tmp.verts.new(Vector((px, py, z_top))) for px, py in pts_2d]
    n = len(pts_2d)
    tmp.faces.new(list(reversed(bv)))
    tmp.faces.new(tv)
    for i in range(n):
        ni = (i + 1) % n
        tmp.faces.new((bv[i], bv[ni], tv[ni], tv[i]))
    bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces)
    if bevel > 0.0:
        bmesh.ops.bevel(
            tmp, geom=list(tmp.edges), offset=bevel, segments=1,
            affect='EDGES', clamp_overlap=True,
        )
    rm = rot_mat3.to_4x4() if rot_mat3 is not None else Matrix.Identity(4)
    bmesh.ops.transform(tmp, matrix=Matrix.Translation(Vector(offset)) @ rm, verts=tmp.verts)
    bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces)
    vmap = [bm.verts.new(v.co) for v in tmp.verts]
    for f in tmp.faces:
        bm.faces.new([vmap[v.index] for v in f.verts])
    tmp.free()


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
    """Revolve a [(r, z), ...] profile around local Z into a lean sculpted chalice/urn/dome."""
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


def bm_append_sculpted_feather(bm, pts, widths, thicknesses, normal_dir, cap_base=True):
    """
    Sweep a diamond-section sculptural golden wing feather blade along 3D spine `pts`
    ending in a sharp forged needle tip! Crisp highlights on all 4 beveled facets,
    ultra-lean (~20 verts per feather!).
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
        # Re-orthogonalize thickness normal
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


def bm_append_valkyrie_wing(bm_bright, bm_antique, root_pos, span_dir, face_normal, scale=1.0, spread_x=0.38, rise_z=0.58, n_feathers=6):
    """
    Sculpt a TRUE MUSEUM-GRADE FEATHERED GOLDEN ASGARDIAN VALKYRIE WING matching the
    concept art's unmistakable fanned-plume silhouette:
      - Solid sculpted golden wing shoulder/covert cuff anchoring solidly to the arch/pillar.
      - Sweeping inner concave leading-edge wing spine curving UP & gracefully INWARD at tip.
      - `n_feathers` DISTINCT, STEPPED, SHINGLE-OVERLAPPING sculpted golden feather blades
        fanning outward along the trailing edge into unmistakable serrated feathered tips!
    """
    rp = Vector(root_pos)
    sd = Vector(span_dir).normalized()
    fn = Vector(face_normal).normalized()
    up = Vector((0.0, 0.0, 1.0))

    # 1. Sculpted golden shoulder covert plate anchoring the feather fan seamlessly to the stone/arch!
    sh_pts = [
        rp + sd * (spread_x * 0.02) + up * (rise_z * 0.00),
        rp + sd * (spread_x * 0.24) + up * (rise_z * 0.22),
        rp + sd * (spread_x * 0.44) + up * (rise_z * 0.50),
        rp + sd * (spread_x * 0.62) + up * (rise_z * 0.80),
    ]
    bm_append_tube_path(
        bm_antique,
        sh_pts,
        [0.056 * scale, 0.050 * scale, 0.038 * scale, 0.024 * scale],
        segs=5,
        cap_ends=True,
        oval_ratio=0.76,
    )

    # 2. Distinct fanned & stepped sculpted golden feather plumes (0 = tallest primary, last = lowest covert!)
    # Outer tip envelope forms a majestic outstretched wing arc with crisp serrated stepped tips!
    for fi in range(n_feathers):
        frac = fi / max(1, n_feathers - 1)  # 0.0 = soaring top primary -> 1.0 = lower outward covert

        # Smooth wing fan envelope:
        #   - Primary (frac=0) soars highest & curves gracefully slightly inward at tip (u ~ 0.78, z ~ 1.00)
        #   - Mid primaries (frac=0.30..0.55) flare widest outward (u ~ 1.00, z ~ 0.72..0.52)
        #   - Lower feathers (frac=0.7..1.0) step neatly down & inward (u ~ 0.86..0.58, z ~ 0.36..0.14)
        u_tip = spread_x * (0.76 + 0.24 * math.sin(frac * math.pi * 0.92) - 0.18 * (frac ** 2.1))
        z_tip = rise_z * (1.00 - 0.86 * (frac ** 0.96))

        # Anchor root slides smoothly down along the wing shoulder cuff
        u_root = spread_x * (0.04 + 0.14 * (1.0 - frac))
        z_root = rise_z * (0.02 + 0.36 * (1.0 - frac))

        # Slight shingle-layering depth offset so every feather catches its own bright highlight edge!
        fn_off = fn * (((fi % 2) * 0.010 - 0.005) * scale)

        # Curved sweeping feather spine (bowing smoothly outward-then-upward like real eagle primaries!)
        p0 = rp + sd * u_root + up * z_root
        p1 = rp + sd * (u_root + (u_tip - u_root) * 0.44) + up * (z_root + (z_tip - z_root) * 0.26) + fn_off
        p2 = rp + sd * (u_root + (u_tip - u_root) * 0.84) + up * (z_root + (z_tip - z_root) * 0.64) + fn_off
        p3 = rp + sd * u_tip + up * z_tip + fn_off * 0.5

        w_base = (0.118 - 0.020 * frac) * scale
        th_base = (0.056 - 0.010 * frac) * scale
        bm_append_sculpted_feather(
            bm_bright if (fi % 2 == 0) else bm_antique,
            [p0, p1, p2, p3],
            widths=[w_base * 0.92, w_base * 1.14, w_base * 0.72],
            thicknesses=[th_base, th_base * 0.95, th_base * 0.55],
            normal_dir=fn,
        )

    # 3. Secondary inner covert feather tier (3 shorter overlapping sculpted plumes hugging the wing shoulder!)
    for ci in range(3):
        cfrac = ci / 2.0
        cu_tip = spread_x * (0.48 + 0.12 * math.sin(cfrac * math.pi))
        cz_tip = rise_z * (0.58 - 0.36 * cfrac)
        p0 = rp + sd * (spread_x * 0.02) + up * (rise_z * (0.18 - 0.12 * cfrac))
        p1 = rp + sd * (cu_tip * 0.55) + up * (cz_tip * 0.52)
        p2 = rp + sd * cu_tip + up * cz_tip
        w_c = 0.095 * scale
        th_c = 0.068 * scale
        bm_append_sculpted_feather(
            bm_bright,
            [p0, p1, p2],
            widths=[w_c, w_c * 0.75],
            thicknesses=[th_c, th_c * 0.65],
            normal_dir=fn,
        )


def bm_append_molded_arch_sweep(bm_bright, bm_antique, bm_bronze, gx, half_span, z_spring, rise, point_lift=0.20, n_seg=16):
    """
    Sweep a silky-smooth continuous stepped royal Asgardian archivolt along a pointed
    semicircular arch curve in the Y-Z plane centered at X=gx! ZERO disjoint stair-steps!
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
        """profile_xr: list of (dx_from_gx, dr_radial) forming a closed CCW loop."""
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

    # Main carved antique-gold arch core
    sweep_profile(bm_antique, [(-0.18, -0.11), (0.18, -0.11), (0.18, 0.11), (-0.18, 0.11)])
    # Proud outer royal bright-gold archivolt cornice crest
    sweep_profile(bm_bright, [(-0.21, 0.095), (0.21, 0.095), (0.18, 0.185), (-0.18, 0.185)])
    # Proud inner bright-gold soffit bead molding
    sweep_profile(bm_bright, [(-0.20, -0.155), (0.20, -0.155), (0.20, -0.095), (-0.20, -0.095)])
    # Recessed decorative bronze channel stripes along both faces of the arch
    sweep_profile(bm_bronze, [(0.175, -0.045), (0.195, -0.045), (0.195, 0.045), (0.175, 0.045)])
    sweep_profile(bm_bronze, [(-0.195, -0.045), (-0.175, -0.045), (-0.175, 0.045), (-0.195, 0.045)])


def bm_append_flame_tongue(bm, base_pos, height, radius, swirl_ang=0.0, lean=(0.0, 0.0)):
    """Sculpt a dynamic twisting diamond-section golden fire tongue tapering to a sharp lick."""
    bp = Vector(base_pos)
    lx, ly = lean
    pts = [
        bp,
        bp + Vector((lx * 0.35 + math.cos(swirl_ang) * radius * 0.35, ly * 0.35 + math.sin(swirl_ang) * radius * 0.35, height * 0.32)),
        bp + Vector((lx * 0.75 + math.cos(swirl_ang + 1.1) * radius * 0.28, ly * 0.75 + math.sin(swirl_ang + 1.1) * radius * 0.28, height * 0.68)),
        bp + Vector((lx + math.cos(swirl_ang + 2.1) * radius * 0.18, ly + math.sin(swirl_ang + 2.1) * radius * 0.18, height)),
    ]
    rings = []
    r_prof = [radius * 0.82, radius * 1.00, radius * 0.52]
    for i in range(3):
        p = pts[i]
        r = r_prof[i]
        a_off = swirl_ang + i * 0.45
        ring = []
        for s in range(5):
            a = a_off + 2.0 * math.pi * s / 5.0
            ring.append(bm.verts.new(p + Vector((math.cos(a) * r, math.sin(a) * r, 0.0))))
        rings.append(ring)
    tip_v = bm.verts.new(pts[3])
    for i in range(2):
        r0, r1 = rings[i], rings[i + 1]
        for s in range(5):
            ns = (s + 1) % 5
            bm.faces.new((r0[s], r0[ns], r1[ns], r1[s]))
    for s in range(5):
        ns = (s + 1) % 5
        bm.faces.new((rings[2][s], rings[2][ns], tip_v))
    bm.faces.new(list(reversed(rings[0])))


def cubic_bezier(p0, p1, p2, p3, t):
    u = 1.0 - t
    return p0 * (u ** 3) + p1 * (3.0 * u * u * t) + p2 * (3.0 * u * t * t) + p3 * (t ** 3)


# ---------------------------------------------------------------------------
# Studio-Grade PBR Textured Materials + Gilded Asgardian Suite
# ---------------------------------------------------------------------------

def build_materials():
    p = lambda fn: os.path.join(TEX_DIR, fn)
    mats = {}

    # 1. Packed PBR Rainbow Bridge Board Surface (iridescent prism + gilded grid + marble decks!)
    mats["board"] = make_textured_pbr_mat(
        "Asgard_BoardPBR",
        albedo_path=p("asgard_board_albedo.jpg"),
        normal_path=p("asgard_board_normal.png"),
        rough_path=p("asgard_board_rough.jpg"),
        emissive_path=p("asgard_board_emissive.jpg"),
        metallic=0.06,
        roughness=0.28,
        normal_strength=0.90,
        emission_strength=0.45,
        mobile_mat_type=5,
        mobile_hex="#c8c0dc",
    )

    # 2. Packed PBR Gilded Asgardian Marble Masonry Walls (for elevated risers!)
    mats["wall"] = make_textured_pbr_mat(
        "Asgard_WallPBR",
        albedo_path=p("asgard_wall_albedo.jpg"),
        normal_path=p("asgard_wall_normal.png"),
        rough_path=p("asgard_wall_rough.jpg"),
        metallic=0.05,
        roughness=0.46,
        normal_strength=0.95,
        emission_strength=0.0,
        mobile_mat_type=7,
        mobile_hex="#dfd5c2",
    )

    # 3. Packed PBR Deep Starry Cosmic-Nebula Glossy Resin Outer Plinth Flanks!
    mats["space_resin"] = make_textured_pbr_mat(
        "Asgard_SpaceResinPBR",
        albedo_path=p("asgard_space_albedo.jpg"),
        emissive_path=p("asgard_space_emissive.jpg"),
        metallic=0.02,
        roughness=0.14,
        emission_strength=1.18,
        mobile_mat_type=3,
        mobile_hex="#251a58",
    )
    # Give the cosmic resin flanks that glossy museum poured-epoxy sheen from the concept art!
    for node in mats["space_resin"].node_tree.nodes:
        if node.type == "BSDF_PRINCIPLED":
            if "Coat Weight" in node.inputs:
                node.inputs["Coat Weight"].default_value = 0.72
            if "Coat Roughness" in node.inputs:
                node.inputs["Coat Roughness"].default_value = 0.06

    # Rich radiant sunlit Asgardian golds (calibrated metallic 0.54..0.68 so gold gleams warmly even in moody studio lighting!)
    mats["gold_bright"] = make_diorama_mat("Asgard_GoldBright", "#f2cc63", roughness=0.28, metallic=0.68, mobile_mat_type=1)
    mats["gold_antique"] = make_diorama_mat("Asgard_GoldAntique", "#cfa03c", roughness=0.36, metallic=0.60, mobile_mat_type=1)
    mats["gold_bronze"] = make_diorama_mat("Asgard_GoldBronze", "#8f6828", roughness=0.44, metallic=0.54, mobile_mat_type=1)

    # Sunlit cream-ivory Asgardian marble & dark collector obsidian plinth foot
    mats["marble_cream"] = make_diorama_mat("Asgard_MarbleCream", "#f2ece0", roughness=0.40, metallic=0.0, mobile_mat_type=0)
    mats["marble_warm"] = make_diorama_mat("Asgard_MarbleWarm", "#dad0bc", roughness=0.50, metallic=0.0, mobile_mat_type=0)
    mats["marble_dark"] = make_diorama_mat("Asgard_MarbleDark", "#7a7060", roughness=0.64, metallic=0.0, mobile_mat_type=0)
    mats["mortar"] = make_diorama_mat("Asgard_GoldMortar", "#8f6a22", roughness=0.58, metallic=0.42, mobile_mat_type=1)
    mats["obsidian"] = make_diorama_mat("Asgard_ObsidianFoot", "#0d101c", roughness=0.38, metallic=0.14, mobile_mat_type=0)
    mats["wood_dark"] = make_diorama_mat("Asgard_DarkWood", "#4a3320", roughness=0.80, metallic=0.0, mobile_mat_type=0)

    # Vivid Emissives (mobile_mat_type=3)
    mats["rune_cyan"] = make_diorama_mat(
        "Asgard_RuneTurquoise", "#2dd4bf", roughness=0.18,
        emission_hex="#5eead4", emission_strength=4.2, mobile_mat_type=3,
    )
    mats["flame_core"] = make_diorama_mat(
        "Asgard_FlameCore", "#fef9c3", roughness=0.16,
        emission_hex="#fef08a", emission_strength=6.0, mobile_mat_type=3,
    )
    mats["flame_mid"] = make_diorama_mat(
        "Asgard_FlameMid", "#f59e0b", roughness=0.20,
        emission_hex="#fbbf24", emission_strength=4.6, mobile_mat_type=3,
    )
    mats["flame_outer"] = make_diorama_mat(
        "Asgard_FlameOuter", "#ea580c", roughness=0.22,
        emission_hex="#f97316", emission_strength=3.6, mobile_mat_type=3,
    )
    mats["coal_ember"] = make_diorama_mat(
        "Asgard_CoalEmber", "#5c2008", roughness=0.82,
        emission_hex="#d94e0c", emission_strength=1.5, mobile_mat_type=3,
    )
    return mats


# ---------------------------------------------------------------------------
# 1. Carved 18x12 Rainbow Bridge Board Surface & Sealed Golden Viaduct Under-Slab
# ---------------------------------------------------------------------------

def build_asgard_board_surface(mats):
    rng = random.Random(202607)
    tile_specs = {}

    # Soft rainbow palette matching asgard_board_albedo.jpg by gy band (for rich mobile fallback too!)
    rainbow_hex = [
        "#df84c8", "#c484e0", "#9896ea", "#78b6ea", "#6cd6d4", "#8ce0a8",
        "#b2df8a", "#e4cb7a", "#ef9c88", "#e884b4", "#cf84dc", "#b584e4",
    ]

    for gy in range(H):
        for gx in range(W):
            d = rng.uniform(-0.015, 0.015)
            if (gx, gy) in ELEV_TILES:
                tile_specs[(gx, gy)] = {
                    "z_top": elev_z(1),
                    "z_bot": -0.030,
                    "top_srgb": hex_vary("#ece5d5", delta=d, warm_shift=0.008),
                    "side_srgb": hex_vary("#d8ceb9", delta=d * 0.5),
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
        wall_mat=mats["wall"],
        wall_uv_scale=1.5,
    )
    objs.append(floor_obj)

    # Sealed gilded mortar sub-slab safely 16mm below elev_z(0) = -0.008 (zero Z-fighting!)
    bm_m = bmesh.new()
    bm_append_box(bm_m, (0.0, 0.0, -0.052), (W + 0.04, H + 0.04, 0.056))
    objs.append(bm_to_obj(bm_m, "Floor_GoldMortarSubSlab", mats["mortar"]))

    # Solid dark under-viaduct core supporting the Rainbow Bridge over the cosmic resin base
    bm_v = bmesh.new()
    bm_append_box(bm_v, (0.0, 0.0, -0.228), (W + 0.28, H + 0.28, 0.304))
    objs.append(bm_to_obj(bm_v, "Frame_BridgeViaductCore", mats["obsidian"]))
    return objs


# ---------------------------------------------------------------------------
# 2. Deep Starry Cosmic-Nebula Resin Outer Plinth Flanks & Collector Base
# ---------------------------------------------------------------------------

def build_cosmic_resin_plinth(mats):
    """
    Signature Concept-Art Feature:
      - Deep Starry Cosmic-Nebula Resin Outer Plinth Flanks extending ~1.36m outward
        beyond the North (`by > +6.08`) and South (`by < -6.08`) edges of the bridge
        and wrapping cleanly around the outer West/East gatehouse ends (`bx in [-9.64..+9.64]`),
        recessed smoothly at `z = -0.062` down to the beveled obsidian foot at `-0.320`!
      - Desktop GLB renders `asgard_space_albedo.jpg` + `asgard_space_emissive.jpg` with
        crisp tiled planar UVs & glossy poured-resin clearcoat reflection.
      - Mobile WebGL2 reads our rich subdivided nebula CORNER `Col` attribute
        (`mobile_mat_type=3`) for a luminous swirling cosmic-nebula finish!
      - Strictly verified upward `+Z` top normals and ZERO coplanar overlap!
    """
    objs = []
    hw = W * 0.5  # 9.0
    hh = H * 0.5  # 6.0

    inner_x = hw + 0.14  # 9.14
    inner_y = hh + 0.14  # 6.14
    outer_x = hw + 0.74  # 9.74
    outer_y = hh + 1.56  # 7.56 (1.42m wide dramatic starry cosmic resin flanks matching concept art!)

    z_top = -0.062
    z_bot = -0.322

    # Build 4 non-overlapping closed rectangular cosmic resin blocks framing the bridge cleanly:
    #   North Flank: x in [-outer_x, +outer_x], y in [+inner_y, +outer_y]
    #   South Flank: x in [-outer_x, +outer_x], y in [-outer_y, -inner_y]
    #   West Cap:    x in [-outer_x, -inner_x], y in [-inner_y, +inner_y]
    #   East Cap:    x in [+inner_x, +outer_x], y in [-inner_y, +inner_y]
    bm = bmesh.new()
    col_layer = bm.loops.layers.color.new("Col")
    uv_layer = bm.loops.layers.uv.new("UVMap")

    def nebula_srgb(x, y):
        """Smooth swirling royal-violet / deep-indigo / cosmic-teal nebula color for Mobile JSON."""
        w1 = 0.5 + 0.5 * math.sin(x * 0.52 + y * 0.85 + 0.6 * math.cos(x * 0.28 - y * 0.44))
        w2 = 0.5 + 0.5 * math.cos(x * 0.78 - y * 0.62 + 0.7 * math.sin(y * 0.55))
        r = 0.06 + 0.24 * w1 + 0.10 * (w1 * w2)
        g = 0.06 + 0.14 * w2 + 0.12 * (1.0 - w1) * w2
        b = 0.18 + 0.34 * max(w1, w2) + 0.14 * w2
        # Subtle starry sheen near bridge glow edge
        edge_glow = max(0.0, 1.0 - abs(abs(y) - inner_y) / 0.95) * 0.10
        return (min(1.0, r + edge_glow * 0.6), min(1.0, g + edge_glow * 0.9), min(1.0, b + edge_glow * 1.1))

    def add_cosmic_slab(x0, x1, y0, y1, nx, ny):
        dx = (x1 - x0) / nx
        dy = (y1 - y0) / ny
        # Top grid (strictly CCW -> upward +Z normal!)
        top_grid = []
        for iy in range(ny + 1):
            row = []
            for ix in range(nx + 1):
                row.append(bm.verts.new(Vector((x0 + ix * dx, y0 + iy * dy, z_top))))
            top_grid.append(row)
        for iy in range(ny):
            for ix in range(nx):
                f = bm.faces.new((top_grid[iy][ix], top_grid[iy][ix + 1], top_grid[iy + 1][ix + 1], top_grid[iy + 1][ix]))
                for l in f.loops:
                    p = l.vert.co
                    l[uv_layer].uv = (p.x * 0.24, p.y * 0.24)
                    l[col_layer] = (*srgb_to_lin_rgb(*nebula_srgb(p.x, p.y)), 1.0)

        # Bottom grid (strictly CW from above -> downward -Z normal!)
        b0 = bm.verts.new(Vector((x0, y0, z_bot)))
        b1 = bm.verts.new(Vector((x1, y0, z_bot)))
        b2 = bm.verts.new(Vector((x1, y1, z_bot)))
        b3 = bm.verts.new(Vector((x0, y1, z_bot)))
        fb = bm.faces.new((b3, b2, b1, b0))
        dark_c = (*srgb_to_lin_rgb(0.04, 0.04, 0.10), 1.0)
        for l in fb.loops:
            l[uv_layer].uv = (0.5, 0.5)
            l[col_layer] = dark_c

        # 4 Perimeter vertical resin edges (closed manifold!)
        # South side (y = y0)
        for ix in range(nx):
            vb0 = bm.verts.new(Vector((x0 + ix * dx, y0, z_bot))) if ix > 0 else b0
            vb1 = bm.verts.new(Vector((x0 + (ix + 1) * dx, y0, z_bot))) if ix < nx - 1 else b1
            fs = bm.faces.new((vb0, vb1, top_grid[0][ix + 1], top_grid[0][ix]))
            for l in fs.loops:
                p = l.vert.co
                l[uv_layer].uv = (p.x * 0.24, p.z * 0.45)
                l[col_layer] = (*srgb_to_lin_rgb(*nebula_srgb(p.x, p.y)), 1.0) if p.z > z_bot + 0.05 else dark_c
        # North side (y = y1)
        for ix in range(nx):
            vb0 = bm.verts.new(Vector((x0 + ix * dx, y1, z_bot))) if ix > 0 else b3
            vb1 = bm.verts.new(Vector((x0 + (ix + 1) * dx, y1, z_bot))) if ix < nx - 1 else b2
            fn = bm.faces.new((vb1, vb0, top_grid[ny][ix], top_grid[ny][ix + 1]))
            for l in fn.loops:
                p = l.vert.co
                l[uv_layer].uv = (p.x * 0.24, p.z * 0.45)
                l[col_layer] = (*srgb_to_lin_rgb(*nebula_srgb(p.x, p.y)), 1.0) if p.z > z_bot + 0.05 else dark_c
        # West side (x = x0)
        for iy in range(ny):
            vb0 = bm.verts.new(Vector((x0, y0 + iy * dy, z_bot))) if iy > 0 else b0
            vb1 = bm.verts.new(Vector((x0, y0 + (iy + 1) * dy, z_bot))) if iy < ny - 1 else b3
            fw = bm.faces.new((vb1, vb0, top_grid[iy][0], top_grid[iy + 1][0]))
            for l in fw.loops:
                p = l.vert.co
                l[uv_layer].uv = (p.y * 0.24, p.z * 0.45)
                l[col_layer] = (*srgb_to_lin_rgb(*nebula_srgb(p.x, p.y)), 1.0) if p.z > z_bot + 0.05 else dark_c
        # East side (x = x1)
        for iy in range(ny):
            vb0 = bm.verts.new(Vector((x1, y0 + iy * dy, z_bot))) if iy > 0 else b1
            vb1 = bm.verts.new(Vector((x1, y0 + (iy + 1) * dy, z_bot))) if iy < ny - 1 else b2
            fe = bm.faces.new((vb0, vb1, top_grid[iy + 1][nx], top_grid[iy][nx]))
            for l in fe.loops:
                p = l.vert.co
                l[uv_layer].uv = (p.y * 0.24, p.z * 0.45)
                l[col_layer] = (*srgb_to_lin_rgb(*nebula_srgb(p.x, p.y)), 1.0) if p.z > z_bot + 0.05 else dark_c

    add_cosmic_slab(-outer_x,  outer_x,  inner_y,  outer_y, nx=14, ny=2)  # North Cosmic Resin Flank
    add_cosmic_slab(-outer_x,  outer_x, -outer_y, -inner_y, nx=14, ny=2)  # South Cosmic Resin Flank
    add_cosmic_slab(-outer_x, -inner_x, -inner_y,  inner_y, nx=1,  ny=6)  # West Outer Cosmic Resin Margin
    add_cosmic_slab( inner_x,  outer_x, -inner_y,  inner_y, nx=1,  ny=6)  # East Outer Cosmic Resin Margin

    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    # Explicitly verify every top face has strictly positive +Z normal!
    for f in bm.faces:
        if abs(f.calc_center_median().z - z_top) < 0.01 and f.normal.z < 0.5:
            f.normal_flip()

    objs.append(bm_to_obj(bm, "Frame_CosmicResinFlanks", mats["space_resin"], recalc=False))

    # Sleek beveled dark obsidian collector base slab underneath the entire cosmic resin diorama!
    bm_foot = bmesh.new()
    bm_append_box(
        bm_foot,
        (0.0, 0.0, (SLAB_BOT_Z + z_bot) * 0.5),
        (outer_x * 2.0 + 0.06, outer_y * 2.0 + 0.06, z_bot - SLAB_BOT_Z),
        bevel=0.016,
    )
    objs.append(bm_to_obj(bm_foot, "Frame_ObsidianBasePlinth", mats["obsidian"]))

    # Sculpted gilded cornice molding running underneath the bridge perimeter where it floats above cosmic resin!
    bm_gold = bmesh.new()
    bm_ant = bmesh.new()
    # North & South under-bridge golden cornice beams (z = -0.060 .. +0.022, flush along |by| = 6.08..6.24)
    for sy in (-1.0, 1.0):
        yc = sy * (hh + 0.145)
        bm_append_box(bm_ant, (0.0, yc, -0.022), (W + 0.44, 0.17, 0.082))
        bm_append_box(bm_gold, (0.0, sy * (hh + 0.225), 0.008), (W + 0.50, 0.048, 0.036))
        bm_append_box(bm_gold, (0.0, sy * (hh + 0.215), -0.048), (W + 0.48, 0.042, 0.024))
    # West & East under-bridge golden curb beams
    for sx in (-1.0, 1.0):
        xc = sx * (hw + 0.145)
        bm_append_box(bm_ant, (xc, 0.0, -0.022), (0.17, H + 0.14, 0.082))
        bm_append_box(bm_gold, (sx * (hw + 0.225), 0.0, 0.008), (0.048, H + 0.20, 0.036))
        bm_append_box(bm_gold, (sx * (hw + 0.215), 0.0, -0.048), (0.042, H + 0.18, 0.024))

    objs.append(bm_to_obj(bm_gold, "Frame_BridgeGoldCornice", mats["gold_bright"]))
    objs.append(bm_to_obj(bm_ant, "Frame_BridgeAntiqueCurb", mats["gold_antique"]))
    return objs


# ---------------------------------------------------------------------------
# 3. Ornate Sculpted Golden Asgardian Bridge Balustrades (North, Low South, Ends)
# ---------------------------------------------------------------------------

def build_bridge_balustrades(mats):
    """
    Matches the iconic golden openwork balustrade framing the Bifrost Bridge in the concept art:
      - Full-height ornate gilded balustrade along North edge (`by = +6.11`, top z = 0.43m)
        with 10 finial newel posts & 9 filigree diamond-scrollwork bays!
      - Low ornate gilded curb balustrade along South edge (`by = -6.11`, strictly z <= 0.135m!)
        preserving 100% unobstructed South tabletop camera sightlines while echoing the golden trim!
      - West & East outer end return balustrades (`bx = ±9.12`) connecting corners cleanly to
        the Twin Winged-Gold Asgardian Gatehouse Arches!
    """
    objs = []
    hw = W * 0.5  # 9.0
    hh = H * 0.5  # 6.0

    bm_gold = bmesh.new()
    bm_ant = bmesh.new()
    bm_brz = bmesh.new()

    def add_newel_post(px, py, z_base, height, w=0.145, with_finial=True):
        # Stepped base collar (height 0.036)
        base_h = 0.036 if with_finial else 0.026
        cap_h = 0.034 if with_finial else 0.024
        fin_h = 0.042 if with_finial else 0.0
        sh_h = max(0.024, height - base_h - cap_h - fin_h)
        bm_append_box(bm_ant, (px, py, z_base + base_h * 0.5), (w * 1.16, w * 1.16, base_h))
        # Main shaft
        bm_append_box(bm_ant, (px, py, z_base + base_h + sh_h * 0.5), (w, w, sh_h))
        # Corner proud gold vertical beads / recessed bronze accents on tall posts
        if sh_h > 0.14:
            bm_append_box(bm_brz, (px, py, z_base + base_h + sh_h * 0.5), (w + 0.016, w * 0.46, sh_h * 0.72))
            bm_append_box(bm_brz, (px, py, z_base + base_h + sh_h * 0.5), (w * 0.46, w + 0.016, sh_h * 0.72))
        # Molded capital cornice
        z_cap = z_base + base_h + sh_h
        bm_append_box(bm_gold, (px, py, z_cap + cap_h * 0.5), (w * 1.20, w * 1.20, cap_h))
        if with_finial:
            bm_append_box(bm_gold, (px, py, z_cap + cap_h + fin_h * 0.5), (w * 0.72, w * 0.72, fin_h), top_scale=0.18)

    def add_filigree_bay_x(x0, x1, py, z_bot, z_top, low_mode=False):
        span = x1 - x0
        xc = (x0 + x1) * 0.5
        # Bottom sill & top molded handrail
        bm_append_box(bm_ant, (xc, py, z_bot + 0.022), (span, 0.105, 0.044))
        bm_append_box(bm_gold, (xc, py, z_top - 0.022), (span + 0.02, 0.118, 0.044))
        bm_append_box(bm_ant, (xc, py, z_top - 0.050), (span, 0.088, 0.018))

        z_mid = (z_bot + 0.044 + z_top - 0.056) * 0.5
        h_open = (z_top - 0.056) - (z_bot + 0.044)
        if low_mode or h_open < 0.08:
            # Low South curb delicate gold relief fretwork & corner medallion bosses
            bm_append_box(bm_brz, (xc, py, z_mid), (span - 0.06, 0.052, max(0.026, h_open)))
            n_studs = max(3, int(round(span / 0.34)))
            for i in range(n_studs):
                sx = x0 + (i + 0.5) * (span / n_studs)
                bm_append_box(bm_gold, (sx, py, z_mid), (0.046, 0.076, max(0.026, h_open * 0.92)), rot_deg(pitch=0.0, roll=45.0))
            return

        # Full-height Asgardian filigree diamond & scroll lattice (3 sub-panels per 2m bay!)
        n_sub = max(2, int(round(span / 0.62)))
        sub_w = span / n_sub
        diag_ang = math.degrees(math.atan2(h_open * 0.85, sub_w * 0.42))
        diag_len = math.hypot(h_open * 0.85, sub_w * 0.42)
        for i in range(n_sub):
            sx = x0 + (i + 0.5) * sub_w
            # Flanking vertical mini-balusters between sub-panels
            if i > 0:
                bx_p = x0 + i * sub_w
                bm_append_box(bm_ant, (bx_p, py, z_mid), (0.040, 0.068, h_open + 0.01))
            # Sculpted X-scroll / diamond filigree + central gilded diamond medallion
            bm_append_box(bm_gold, (sx - sub_w * 0.19, py, z_mid), (diag_len * 0.52, 0.036, 0.024), rot_deg(pitch=diag_ang))
            bm_append_box(bm_gold, (sx - sub_w * 0.19, py, z_mid), (diag_len * 0.52, 0.036, 0.024), rot_deg(pitch=-diag_ang))
            bm_append_box(bm_gold, (sx + sub_w * 0.19, py, z_mid), (diag_len * 0.52, 0.036, 0.024), rot_deg(pitch=diag_ang))
            bm_append_box(bm_gold, (sx + sub_w * 0.19, py, z_mid), (diag_len * 0.52, 0.036, 0.024), rot_deg(pitch=-diag_ang))
            # Central golden rosette diamond
            bm_append_box(bm_gold, (sx, py, z_mid), (0.088, 0.056, 0.088), rot_deg(pitch=45.0))
            bm_append_box(bm_brz, (sx, py, z_mid), (0.044, 0.072, 0.044), rot_deg(pitch=45.0))

    def add_filigree_bay_y(y0, y1, px, z_bot, z_top):
        span = y1 - y0
        yc = (y0 + y1) * 0.5
        bm_append_box(bm_ant, (px, yc, z_bot + 0.022), (0.105, span, 0.044))
        bm_append_box(bm_gold, (px, yc, z_top - 0.022), (0.118, span + 0.02, 0.044))
        bm_append_box(bm_ant, (px, yc, z_top - 0.050), (0.088, span, 0.018))

        z_mid = (z_bot + 0.044 + z_top - 0.056) * 0.5
        h_open = (z_top - 0.056) - (z_bot + 0.044)
        n_sub = max(2, int(round(span / 0.65)))
        sub_w = span / n_sub
        diag_ang = math.degrees(math.atan2(h_open * 0.85, sub_w * 0.42))
        diag_len = math.hypot(h_open * 0.85, sub_w * 0.42)
        for i in range(n_sub):
            sy = y0 + (i + 0.5) * sub_w
            if i > 0:
                bm_append_box(bm_ant, (px, y0 + i * sub_w, z_mid), (0.068, 0.040, h_open + 0.01))
            bm_append_box(bm_gold, (px, sy - sub_w * 0.19, z_mid), (0.036, diag_len * 0.52, 0.024), rot_deg(roll=diag_ang))
            bm_append_box(bm_gold, (px, sy - sub_w * 0.19, z_mid), (0.036, diag_len * 0.52, 0.024), rot_deg(roll=-diag_ang))
            bm_append_box(bm_gold, (px, sy + sub_w * 0.19, z_mid), (0.036, diag_len * 0.52, 0.024), rot_deg(roll=diag_ang))
            bm_append_box(bm_gold, (px, sy + sub_w * 0.19, z_mid), (0.036, diag_len * 0.52, 0.024), rot_deg(roll=-diag_ang))
            bm_append_box(bm_gold, (px, sy, z_mid), (0.056, 0.088, 0.088), rot_deg(roll=45.0))
            bm_append_box(bm_brz, (px, sy, z_mid), (0.072, 0.044, 0.044), rot_deg(roll=45.0))

    # --- A. Full-Height Ornate North Bridge Balustrade (by = +6.15, z = 0.02 .. 0.48m) ---
    post_xs = [-9.15, -7.0, -5.0, -3.0, -1.0, 1.0, 3.0, 5.0, 7.0, 9.15]
    y_n = hh + 0.150
    for px in post_xs:
        add_newel_post(px, y_n, z_base=0.018, height=0.46, w=0.152, with_finial=True)
    for i in range(len(post_xs) - 1):
        add_filigree_bay_x(post_xs[i] + 0.076, post_xs[i + 1] - 0.076, y_n, z_bot=0.022, z_top=0.425, low_mode=False)

    # --- B. Low Ornate Gilded Curb Molding along South Edge (by = -6.15, STRICTLY z <= 0.135m!) ---
    y_s = -(hh + 0.150)
    for px in post_xs:
        add_newel_post(px, y_s, z_base=0.018, height=0.116, w=0.144, with_finial=False)  # top = 0.134m!
    for i in range(len(post_xs) - 1):
        add_filigree_bay_x(post_xs[i] + 0.074, post_xs[i + 1] - 0.074, y_s, z_bot=0.020, z_top=0.122, low_mode=True)

    # --- C. West & East End Return Balustrades framing the Twin Winged Gatehouse Arches ---
    # Strictly outside |bx| > 9.06! North wings full height (0.44m), South wings stepped lower
    # (0.30m down to 0.134m at South corner) so front sightlines stay open & graceful!
    for sx in (-1.0, 1.0):
        px = sx * (hw + 0.150)  # ±9.15
        # North return (y = +1.44 .. +6.06)
        add_newel_post(px, 3.74, z_base=0.018, height=0.45, w=0.150, with_finial=True)
        add_filigree_bay_y(1.44, 3.66, px, z_bot=0.022, z_top=0.420)
        add_filigree_bay_y(3.82, 6.06, px, z_bot=0.022, z_top=0.420)

        # South return (y = -6.06 .. -1.44): medium bay near gatehouse, low stepped bay near South corner!
        add_newel_post(px, -3.74, z_base=0.018, height=0.30, w=0.146, with_finial=True)
        add_filigree_bay_y(-3.66, -1.44, px, z_bot=0.022, z_top=0.285)
        # Tapered/low southern-most return bay staying low near South rim (y in -6.06..-3.82)
        bm_append_box(bm_ant, (px, -4.94, 0.058), (0.106, 2.24, 0.076))
        bm_append_box(bm_gold, (px, -4.94, 0.110), (0.118, 2.26, 0.036))
        for sy_b in (-5.58, -4.94, -4.30):
            bm_append_box(bm_gold, (px, sy_b, 0.072), (0.124, 0.16, 0.044))

    objs.append(bm_to_obj(bm_gold, "Rails_GoldBright", mats["gold_bright"]))
    objs.append(bm_to_obj(bm_ant, "Rails_GoldAntique", mats["gold_antique"]))
    objs.append(bm_to_obj(bm_brz, "Rails_GoldBronze", mats["gold_bronze"]))
    return objs


# ---------------------------------------------------------------------------
# 4. Twin Soaring Winged-Gold Asgardian Gatehouse Arches (West & East Outer Ends)
# ---------------------------------------------------------------------------

def build_twin_winged_gatehouse_arches(mats):
    """
    Signature Concept-Art Silhouette:
      - Twin soaring Golden Asgardian Gatehouse Arches framing the far West (`bx = -9.32`)
        and far East (`bx = +9.32`) ends of the Bifrost Bridge (strictly outside |bx| > 9.06!).
      - Twin stepped marble-and-gold gate piers with recessed glowing turquoise Nordic rune
        channels, graceful double-molded golden arch spanning the 2-tile bridgehead,
        sculpted royal keystone crest, and dramatic upswept multi-feather sculpted golden
        Valkyrie wings soaring proudly to `z ~ 2.18m`!
    """
    objs = []
    bm_gold = bmesh.new()
    bm_ant = bmesh.new()
    bm_brz = bmesh.new()
    bm_marb = bmesh.new()
    bm_rune = bmesh.new()

    for sx in (-1.0, 1.0):
        gx = sx * 9.36  # strictly outside playable [-9.0, +9.0] (inner face at ±9.11!)
        in_dir = Vector((-sx, 0.0, 0.0))  # facing inward toward bridge

        # --- A. Twin Sculpted Gatehouse Piers at by = ±1.18 ---
        for sy in (-1.0, 1.0):
            py = sy * 1.18
            # Stepped gilded marble base plinth rising from cosmic resin up past elevated bridgehead!
            bm_append_box(bm_marb, (gx, py, 0.14), (0.48, 0.48, 0.42))
            bm_append_box(bm_gold, (gx, py, 0.37), (0.50, 0.50, 0.055))
            bm_append_box(bm_ant, (gx, py, 0.44), (0.44, 0.44, 0.095))

            # Main fluted golden pier column (z = 0.48 .. 1.24)
            bm_append_box(bm_ant, (gx, py, 0.86), (0.36, 0.36, 0.76))
            # Corner gold pilasters framing the pier
            for cx_s in (-1.0, 1.0):
                for cy_s in (-1.0, 1.0):
                    bm_append_box(bm_gold, (gx + cx_s * 0.165, py + cy_s * 0.165, 0.86), (0.068, 0.068, 0.76))

            # Recessed glowing turquoise Nordic rune panels on inner & outer X faces (>=16mm step separation!)
            for fx_s in (-1.0, 1.0):
                bm_append_box(bm_brz, (gx + fx_s * 0.184, py, 0.86), (0.016, 0.18, 0.56))
                bm_append_box(bm_rune, (gx + fx_s * 0.200, py, 0.86), (0.016, 0.125, 0.48))
                # Proud sculpted 3D golden rune bars in front of turquoise glass
                for rz in (0.70, 0.86, 1.02):
                    bm_append_box(bm_gold, (gx + fx_s * 0.216, py, rz), (0.016, 0.105, 0.024), rot_deg(roll=32.0 if rz != 0.86 else -32.0))
                bm_append_box(bm_gold, (gx + fx_s * 0.216, py, 0.86), (0.016, 0.024, 0.42))

            # Sculpted pier capital crown (z = 1.24 .. 1.38)
            bm_append_box(bm_gold, (gx, py, 1.27), (0.44, 0.44, 0.065))
            bm_append_box(bm_ant, (gx, py, 1.34), (0.40, 0.40, 0.065))

        # --- B. Silky-Smooth Continuous Molded Pointed Golden Asgardian Archway! ---
        bm_append_molded_arch_sweep(
            bm_gold, bm_ant, bm_brz,
            gx=gx, half_span=1.18, z_spring=1.18, rise=0.80, point_lift=0.20, n_seg=16,
        )

        # Royal Sculpted Golden Keystone & Spear Crest at the Peak of the Arch!
        bm_append_box(bm_gold, (gx, 0.0, 2.24), (0.44, 0.24, 0.22), top_scale=0.56)
        bm_append_box(bm_gold, (gx, 0.0, 2.38), (0.14, 0.14, 0.18), top_scale=0.14)
        bm_append_box(bm_rune, (gx - sx * 0.222, 0.0, 2.20), (0.018, 0.082, 0.105))
        bm_append_box(bm_rune, (gx + sx * 0.222, 0.0, 2.20), (0.018, 0.082, 0.105))

        # --- C. Twin Majestic Sculpted Multi-Feather Golden Valkyrie Wings Soaring Above Arch! ---
        for sy in (-1.0, 1.0):
            wing_root = Vector((gx, sy * 1.02, 1.22))
            bm_append_valkyrie_wing(
                bm_gold,
                bm_ant,
                root_pos=wing_root,
                span_dir=Vector((0.0, sy, 0.0)),
                face_normal=in_dir,
                scale=1.68,
                spread_x=0.88,
                rise_z=1.36,  # Soars heroically to z ~ 2.58m with unmistakable fanned feathered tips!
                n_feathers=7,
            )

    objs.append(bm_to_obj(bm_gold, "Backdrop_GateGoldBright", mats["gold_bright"]))
    objs.append(bm_to_obj(bm_ant, "Backdrop_GateGoldAntique", mats["gold_antique"]))
    objs.append(bm_to_obj(bm_brz, "Backdrop_GateBronze", mats["gold_bronze"]))
    objs.append(bm_to_obj(bm_marb, "Backdrop_GateMarble", mats["marble_cream"]))
    objs.append(bm_to_obj(bm_rune, "Backdrop_GateRuneGlow", mats["rune_cyan"]))
    return objs


# ---------------------------------------------------------------------------
# 5. All 8 Elevated Golden-Marble Bastions, Overpass Decks & Sculpted Staircases
# ---------------------------------------------------------------------------

def build_elevated_platforms_and_stairs(mats):
    """
    Enhances all 8 elevated 1x2 platforms (`elev_z(1) = 0.442`):
      - Molded golden cornice trim (`z <= 0.428`, 14mm below walkable deck!) & gilded base plinths.
      - Recessed carved golden arch reliefs along exposed marble vertical walls (matching concept art!).
      - Low cream-marble & gold perimeter balustrades pushed strictly to the outer rim
        (inner face >= 0.442m from every tile center -> unobstructed miniature placement!).
      - Crisp sculpted gilded-marble staircases (`build_sculpted_staircase`) linking every
        platform cleanly to adjacent CLEAR ground tiles (zero overlap with blocking/hindering!).
    """
    objs = []
    z0 = elev_z(0)   # -0.008
    z1 = elev_z(1)   # +0.442

    bm_gold = bmesh.new()
    bm_ant = bmesh.new()
    bm_marb = bmesh.new()
    bm_m_dk = bmesh.new()

    def add_platform_balustrade_x(x0, x1, py, z_deck):
        """Ornate cream-marble & gold balustrade along an X edge (thickness 0.052m -> inner >= 0.448m!)."""
        span = x1 - x0
        xc = (x0 + x1) * 0.5
        bm_append_box(bm_gold, (xc, py, z_deck + 0.018), (span + 0.02, 0.052, 0.036))
        bm_append_box(bm_gold, (xc, py, z_deck + 0.192), (span + 0.03, 0.054, 0.034))
        n_b = max(4, int(round(span / 0.17)))
        for i in range(n_b):
            bx = x0 + (i + 0.5) * (span / n_b)
            bm_append_box(bm_marb, (bx, py, z_deck + 0.106), (0.048, 0.044, 0.144))

    def add_platform_balustrade_y(y0, y1, px, z_deck):
        """Ornate cream-marble & gold balustrade along a Y edge (thickness 0.052m -> inner >= 0.448m!)."""
        span = y1 - y0
        yc = (y0 + y1) * 0.5
        bm_append_box(bm_gold, (px, yc, z_deck + 0.018), (0.052, span + 0.02, 0.036))
        bm_append_box(bm_gold, (px, yc, z_deck + 0.192), (0.054, span + 0.03, 0.034))
        n_b = max(6, int(round(span / 0.18)))
        for i in range(n_b):
            by = y0 + (i + 0.5) * (span / n_b)
            bm_append_box(bm_marb, (px, by, z_deck + 0.106), (0.044, 0.048, 0.144))

    def add_corner_post(px, py, z_deck):
        bm_append_box(bm_marb, (px, py, z_deck + 0.114), (0.070, 0.070, 0.228))
        bm_append_box(bm_gold, (px, py, z_deck + 0.236), (0.076, 0.076, 0.028))
        bm_append_box(bm_gold, (px, py, z_deck + 0.262), (0.052, 0.052, 0.026), top_scale=0.22)

    def add_side_arch_relief_x(px, yc, outward_sx):
        """Sculpted vaulted blind-arch recess & molded golden archivolt along a 2m marble flank."""
        ox = px + outward_sx * 0.015
        # True curved dark-marble vaulted arch lunette polygon extruded 16mm proud of wall!
        n_arc = 8
        pts_lun = [(-0.62, 0.04)]
        for k in range(n_arc + 1):
            a = math.pi * (1.0 - k / float(n_arc))
            pts_lun.append((0.62 * math.cos(a), 0.08 + 0.23 * math.sin(a)))
        pts_lun.append((0.62, 0.04))
        # Build clean extruded curved lunette slab facing ±X
        x_in = ox - outward_sx * 0.008
        x_out = ox + outward_sx * 0.008
        v_in = [bm_m_dk.verts.new(Vector((x_in, yc + py, pz))) for py, pz in pts_lun]
        v_out = [bm_m_dk.verts.new(Vector((x_out, yc + py, pz))) for py, pz in pts_lun]
        if outward_sx > 0:
            bm_m_dk.faces.new(v_out)
            bm_m_dk.faces.new(list(reversed(v_in)))
        else:
            bm_m_dk.faces.new(list(reversed(v_out)))
            bm_m_dk.faces.new(v_in)
        nn = len(pts_lun)
        for i in range(nn):
            ni = (i + 1) % nn
            bm_m_dk.faces.new((v_in[i], v_in[ni], v_out[ni], v_out[i]))

        # Flanking carved golden pilasters + smooth 8-seg molded golden arch rim + keystone!
        for sy in (-0.68, 0.68):
            bm_append_box(bm_gold, (ox + outward_sx * 0.014, yc + sy, 0.19), (0.024, 0.082, 0.34))
        for k in range(8):
            a0 = math.pi * (1.0 - k / 8.0)
            a1 = math.pi * (1.0 - (k + 1) / 8.0)
            am = 0.5 * (a0 + a1)
            ry = yc + 0.65 * math.cos(am)
            rz = 0.08 + 0.255 * math.sin(am)
            ang = math.degrees(math.atan2(0.255 * (math.sin(a1) - math.sin(a0)), 0.65 * (math.cos(a1) - math.cos(a0))))
            bm_append_box(bm_gold, (ox + outward_sx * 0.018, ry, rz), (0.022, 0.26, 0.042), rot_deg(roll=ang))
        bm_append_box(bm_gold, (ox + outward_sx * 0.022, yc, 0.35), (0.026, 0.11, 0.075))

    def decorate_platform_rims(tag, gx, gy_n, gy_s, bal_edges, stair_specs, arch_sides=()):
        """
        gx: grid column of 1x2 vertical platform
        gy_n, gy_s: north & south grid rows (gy_s = gy_n + 1)
        bal_edges: tuple of edges ('N','S','W','E') getting low perimeter balustrades
        stair_specs: list of (edge, width) where edge in ('N','S','W','E')
        arch_sides: tuple of ('W','E') getting carved marble-and-gold blind arch reliefs
        """
        bx, by_n = tile_xy(gx, gy_n, W, H)
        _, by_s = tile_xy(gx, gy_s, W, H)
        yc = (by_n + by_s) * 0.5  # center of 2-tile platform
        x_w, x_e = bx - 0.50, bx + 0.50
        y_s_e, y_n_e = yc - 1.00, yc + 1.00

        # Molded golden upper cornice & lower plinth band hugging the vertical walls (top <= 0.428!)
        bm_append_box(bm_gold, (bx, y_n_e + 0.018, z1 - 0.030), (1.05, 0.038, 0.034))
        bm_append_box(bm_gold, (bx, y_s_e - 0.018, z1 - 0.030), (1.05, 0.038, 0.034))
        bm_append_box(bm_gold, (x_w - 0.018, yc, z1 - 0.030), (0.038, 2.05, 0.034))
        bm_append_box(bm_gold, (x_e + 0.018, yc, z1 - 0.030), (0.038, 2.05, 0.034))

        bm_append_box(bm_ant, (bx, y_n_e + 0.020, z0 + 0.026), (1.06, 0.042, 0.052))
        bm_append_box(bm_ant, (bx, y_s_e - 0.020, z0 + 0.026), (1.06, 0.042, 0.052))
        bm_append_box(bm_ant, (x_w - 0.020, yc, z0 + 0.026), (0.042, 2.06, 0.052))
        bm_append_box(bm_ant, (x_e + 0.020, yc, z0 + 0.026), (0.042, 2.06, 0.052))

        # Sculpted golden arch reliefs on vertical flanks
        for side in arch_sides:
            if side == 'W':
                add_side_arch_relief_x(x_w, yc, -1.0)
            elif side == 'E':
                add_side_arch_relief_x(x_e, yc, 1.0)

        # Low marble-and-gold rim balustrades strictly >= 0.444m from every tile center!
        px_w = bx - 0.482
        px_e = bx + 0.482
        py_n = y_n_e - 0.018  # = by_n + 0.482
        py_s = y_s_e + 0.018  # = by_s - 0.482

        if 'N' in bal_edges:
            add_platform_balustrade_x(px_w + 0.04, px_e - 0.04, py_n, z1)
        if 'S' in bal_edges:
            add_platform_balustrade_x(px_w + 0.04, px_e - 0.04, py_s, z1)
        if 'W' in bal_edges:
            add_platform_balustrade_y(py_s + 0.04, py_n - 0.04, px_w, z1)
        if 'E' in bal_edges:
            add_platform_balustrade_y(py_s + 0.04, py_n - 0.04, px_e, z1)

        # Corner posts at all 4 corners of the elevated platform (radius = hypot(0.472, 0.472) = 0.667m!)
        for cpx in (px_w, px_e):
            for cpy in (py_s, py_n):
                add_corner_post(cpx, cpy, z1)

        # Sculpted Gilded-Marble Staircases (`build_sculpted_staircase`) with gleaming gold curbs!
        run = 0.34
        for s_edge, s_w in stair_specs:
            if s_edge == 'E':
                objs.extend(build_sculpted_staircase(
                    f"Platforms_{tag}_StairE", x_e + run * 0.46, yc, z0, z1, '-X',
                    width=s_w, mat=mats["marble_cream"], steps=5, run=run,
                    side_curbs=True, curb_mat=mats["gold_bright"],
                ))
            elif s_edge == 'W':
                objs.extend(build_sculpted_staircase(
                    f"Platforms_{tag}_StairW", x_w - run * 0.46, yc, z0, z1, '+X',
                    width=s_w, mat=mats["marble_cream"], steps=5, run=run,
                    side_curbs=True, curb_mat=mats["gold_bright"],
                ))
            elif s_edge == 'N':
                objs.extend(build_sculpted_staircase(
                    f"Platforms_{tag}_StairN", bx, y_n_e + run * 0.46, z0, z1, '-Y',
                    width=s_w, mat=mats["marble_cream"], steps=5, run=run,
                    side_curbs=True, curb_mat=mats["gold_bright"],
                ))
            elif s_edge == 'S':
                objs.extend(build_sculpted_staircase(
                    f"Platforms_{tag}_StairS", bx, y_s_e - run * 0.46, z0, z1, '+Y',
                    width=s_w, mat=mats["marble_cream"], steps=5, run=run,
                    side_curbs=True, curb_mat=mats["gold_bright"],
                ))

    # 1–4. 4 Corner Golden-Marble Fortified Bastions (grand stairs facing inward toward bridge center!)
    decorate_platform_rims("NW",  2, 3, 4, bal_edges=('N', 'S', 'W'), stair_specs=[('E', 1.16)], arch_sides=('W',))
    decorate_platform_rims("SW",  2, 7, 8, bal_edges=('N', 'S', 'W'), stair_specs=[('E', 1.16)], arch_sides=('W',))
    decorate_platform_rims("NE", 15, 3, 4, bal_edges=('N', 'S', 'E'), stair_specs=[('W', 1.16)], arch_sides=('E',))
    decorate_platform_rims("SE", 15, 7, 8, bal_edges=('N', 'S', 'E'), stair_specs=[('W', 1.16)], arch_sides=('E',))

    # 5–6. 2 Central Overpass Guard Decks (arched East/West marble flanks, North & South stairs to clear tiles!)
    decorate_platform_rims("WestDeck",  6, 5, 6, bal_edges=('W', 'E'), stair_specs=[('N', 0.68), ('S', 0.68)], arch_sides=('W', 'E'))
    decorate_platform_rims("EastDeck", 11, 5, 6, bal_edges=('W', 'E'), stair_specs=[('N', 0.68), ('S', 0.68)], arch_sides=('W', 'E'))

    # 7–8. 2 Outer Bridgehead Platforms framed inside the Twin Winged Gatehouse Arches!
    decorate_platform_rims("WestHead",  0, 5, 6, bal_edges=('N', 'S'), stair_specs=[('E', 1.28)], arch_sides=())
    decorate_platform_rims("EastHead", 17, 5, 6, bal_edges=('N', 'S'), stair_specs=[('W', 1.28)], arch_sides=())

    objs.append(bm_to_obj(bm_gold, "Platforms_GoldTrim", mats["gold_bright"]))
    objs.append(bm_to_obj(bm_ant, "Platforms_AntiqueBase", mats["gold_antique"]))
    objs.append(bm_to_obj(bm_marb, "Platforms_MarbleBalusters", mats["marble_cream"]))
    objs.append(bm_to_obj(bm_m_dk, "Platforms_ArchShadow", mats["marble_dark"]))
    return objs


# ---------------------------------------------------------------------------
# 6. 10 Blocking Landmarks: 5 Winged Golden Gate Pillars + 5 Eternal Flame Braziers
# ---------------------------------------------------------------------------

def build_blocking_landmarks(mats):
    """
    Every blocking landmark fits strictly inside its tile (`<= 0.475m` half-extent!):
      - 5 Towering Winged Golden Asgardian Gate Pillars at (4,2), (13,2), (4,9), (13,9), (8,8):
          stepped marble-and-gold pedestal, tapered gilded monolith with corner pilasters,
          recessed glowing turquoise Nordic rune panels framed by proud 3D golden runes,
          and twin soaring upswept multi-feather golden Valkyrie wing crests (`z ~ 1.72m`)!
      - 5 Ornate Sculpted Golden Eternal Flame Brazier Monuments at (8,4), (9,7), (5,5), (12,6), (9,3):
          stepped octagonal marble plinth, 4 curved gilded scroll buttress legs, fluted golden
          chalice brazier bowl, glowing ember coal bed & twisting sculptural golden-amber fire!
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

    # --- A. 5 Towering Winged Golden Asgardian Gate Pillars ---
    for idx, (gx, gy) in enumerate(WINGED_PILLAR_TILES):
        cx, cy = tile_xy(gx, gy, W, H)

        # Stepped square gilded marble & royal gold base plinth (footprint 0.78x0.72 -> <= 0.39m half-extent!)
        bm_append_box(bm_marb, (cx, cy, z0 + 0.042), (0.76, 0.70, 0.084))
        bm_append_box(bm_gold, (cx, cy, z0 + 0.106), (0.68, 0.62, 0.050))
        bm_append_box(bm_ant, (cx, cy, z0 + 0.172), (0.56, 0.50, 0.088), top_scale=0.84)

        # Tapered sculpted golden monolith shaft (z = 0.21 .. 1.24)
        bm_append_box(bm_ant, (cx, cy, z0 + 0.72), (0.38, 0.34, 1.04), top_scale=0.88)
        # 4 proud bright-gold corner pilasters framing the recessed lancet rune panels!
        for sx in (-1.0, 1.0):
            for sy in (-1.0, 1.0):
                bm_append_box(bm_gold, (cx + sx * 0.168, cy + sy * 0.148, z0 + 0.72), (0.076, 0.072, 1.04))

        # Recessed Glowing Turquoise Nordic Lancet Rune Panels on North & South major faces (+ slim E/W slits!)
        # Strictly >= 15mm step separation -> ZERO Z-fighting!
        for sy in (-1.0, 1.0):
            bm_append_box(bm_brz, (cx, cy + sy * 0.174, z0 + 0.72), (0.21, 0.016, 0.86))
            bm_append_box(bm_rune, (cx, cy + sy * 0.190, z0 + 0.70), (0.140, 0.016, 0.74))
            # Pointed lancet turquoise diamond apex above the vertical slit
            bm_append_box(bm_rune, (cx, cy + sy * 0.190, z0 + 1.11), (0.102, 0.016, 0.102), rot_deg(pitch=45.0))
            # Bold sculpted 3D golden Elder-Futhark tracery & crossbars breaking up the turquoise glow!
            ry = cy + sy * 0.206
            bm_append_box(bm_gold, (cx, ry, z0 + 0.71), (0.026, 0.016, 0.72))
            for k, rz in enumerate((z0 + 0.44, z0 + 0.62, z0 + 0.80, z0 + 0.98)):
                ang = 38.0 if (k + idx) % 2 == 0 else -38.0
                bm_append_box(bm_gold, (cx, ry, rz), (0.145, 0.016, 0.028), rot_deg(pitch=ang))
                bm_append_box(bm_gold, (cx, ry, rz), (0.056, 0.016, 0.056), rot_deg(pitch=45.0))
        for sx in (-1.0, 1.0):
            bm_append_box(bm_brz, (cx + sx * 0.196, cy, z0 + 0.71), (0.016, 0.13, 0.72))
            bm_append_box(bm_rune, (cx + sx * 0.212, cy, z0 + 0.71), (0.016, 0.068, 0.60))

        # Sculpted Pointed Gothic-Asgardian Crown Arch Cap (z = 1.24 .. 1.56)
        bm_append_box(bm_gold, (cx, cy, z0 + 1.25), (0.44, 0.38, 0.068))
        bm_append_box(bm_ant, (cx, cy, z0 + 1.38), (0.34, 0.28, 0.20), top_scale=0.34)
        bm_append_box(bm_gold, (cx, cy, z0 + 1.52), (0.14, 0.14, 0.14), top_scale=0.12)
        for sy in (-1.0, 1.0):
            bm_append_box(bm_gold, (cx, cy + sy * 0.150, z0 + 1.38), (0.14, 0.022, 0.14), rot_deg(pitch=45.0))

        # Twin LUSH Soaring Sculpted Multi-Feather Golden Valkyrie Wings cradling the crown!
        # Starts cleanly at upper shaft shoulders (z0 + 0.98), sweeps to ±0.460m (strictly <= 0.475m!) & rises to z ~ 1.84m!
        for sx in (-1.0, 1.0):
            bm_append_valkyrie_wing(
                bm_gold,
                bm_ant,
                root_pos=Vector((cx + sx * 0.09, cy, z0 + 0.98)),
                span_dir=Vector((sx, 0.0, 0.0)),
                face_normal=Vector((0.0, -1.0, 0.0)),
                scale=1.06,
                spread_x=0.370,  # 0.09 + 0.370 = 0.460m strictly <= 0.475m!
                rise_z=0.86,     # 0.98 + 0.86 = 1.84m soaring feathered Valkyrie silhouette!
                n_feathers=6,
            )

    # --- B. 5 Ornate Sculpted Golden Eternal Flame Brazier Monuments ---
    for idx, (gx, gy) in enumerate(BRAZIER_TILES):
        cx, cy = tile_xy(gx, gy, W, H)

        # Stepped octagonal cream-marble & antique-gold pedestal base (r = 0.39m <= 0.475m!)
        bm_append_cyl(bm_marb, (cx, cy, z0 + 0.042), 0.39, 0.36, 0.084, segs=8)
        bm_append_cyl(bm_ant, (cx, cy, z0 + 0.105), 0.33, 0.29, 0.048, segs=8)

        # Central fluted gilded pedestal baluster shaft
        bal_prof = [
            (0.24, z0 + 0.125), (0.15, z0 + 0.19), (0.11, z0 + 0.34),
            (0.16, z0 + 0.44), (0.13, z0 + 0.54), (0.22, z0 + 0.60),
        ]
        bm_append_lathe(bm_ant, bal_prof, (cx, cy, 0.0), segs=8)

        # 4 Ornate Curved Gilded Scroll Buttress Legs splayed cleanly around the pedestal!
        for k in range(4):
            ang = math.radians(45.0 + k * 90.0)
            ca, sa = math.cos(ang), math.sin(ang)
            leg_pts = [
                Vector((cx + ca * 0.34, cy + sa * 0.34, z0 + 0.09)),
                Vector((cx + ca * 0.30, cy + sa * 0.30, z0 + 0.22)),
                Vector((cx + ca * 0.19, cy + sa * 0.19, z0 + 0.39)),
                Vector((cx + ca * 0.26, cy + sa * 0.26, z0 + 0.56)),
                Vector((cx + ca * 0.35, cy + sa * 0.35, z0 + 0.68)),
            ]
            bm_append_tube_path(bm_gold, leg_pts, [0.052, 0.044, 0.036, 0.042, 0.046], segs=5, oval_ratio=0.78)
            # Decorative lion-paw gold foot pad
            bm_append_box(bm_gold, (cx + ca * 0.35, cy + sa * 0.35, z0 + 0.10), (0.095, 0.095, 0.055), rot_deg(yaw=45.0 + k * 90.0))

        # Broad Sculpted Fluted Golden Brazier Chalice Bowl (z = 0.58 .. 0.86, r_max = 0.39m!)
        bowl_prof = [
            (0.19, z0 + 0.58),
            (0.29, z0 + 0.64),
            (0.36, z0 + 0.74),
            (0.40, z0 + 0.83),
            (0.37, z0 + 0.86),
            (0.31, z0 + 0.85),
            (0.26, z0 + 0.78),
        ]
        bm_append_lathe(bm_gold, bowl_prof, (cx, cy, 0.0), segs=10, cap_bottom=True, cap_top=True)

        # 8 Proud Sculpted Vertical Bronze/Gold Flutes hugging exterior of the chalice bowl!
        for k in range(8):
            ang = 2.0 * math.pi * k / 8.0
            ca, sa = math.cos(ang), math.sin(ang)
            f_pts = [
                Vector((cx + ca * 0.25, cy + sa * 0.25, z0 + 0.62)),
                Vector((cx + ca * 0.35, cy + sa * 0.35, z0 + 0.73)),
                Vector((cx + ca * 0.405, cy + sa * 0.405, z0 + 0.83)),
            ]
            bm_append_tube_path(bm_brz if k % 2 == 0 else bm_ant, f_pts, [0.022, 0.028, 0.024], segs=4)

        # Glowing Dark-Ember Coal Bed inside the bowl (`z = 0.79 .. 0.85`)
        bm_append_cyl(bm_coal, (cx, cy, z0 + 0.82), 0.28, 0.22, 0.075, segs=8)

        # Blazing Multi-Layered Sculptural Eternal Fire (`z = 0.83 .. 1.38`)!
        sw = idx * 1.15
        # Central brilliant white-gold blazing core tongue
        bm_append_flame_tongue(bm_f_core, (cx, cy, z0 + 0.83), height=0.54, radius=0.145, swirl_ang=sw, lean=(0.02, -0.02))
        bm_append_flame_tongue(bm_f_core, (cx + 0.04, cy - 0.03, z0 + 0.83), height=0.40, radius=0.10, swirl_ang=sw + 2.2, lean=(-0.03, 0.03))
        # 4 swirling warm golden-amber mid flame licks
        for k in range(4):
            a = sw + k * (math.pi * 0.5)
            bm_append_flame_tongue(
                bm_f_mid,
                (cx + math.cos(a) * 0.11, cy + math.sin(a) * 0.11, z0 + 0.83),
                height=0.38 + 0.07 * (k % 2),
                radius=0.105,
                swirl_ang=a + 0.7,
                lean=(math.cos(a) * 0.05, math.sin(a) * 0.05),
            )
        # 4 outer fiery deep-orange curling flame tongues + rising ember sparks!
        for k in range(4):
            a = sw + math.pi * 0.25 + k * (math.pi * 0.5)
            bm_append_flame_tongue(
                bm_f_out,
                (cx + math.cos(a) * 0.17, cy + math.sin(a) * 0.17, z0 + 0.83),
                height=0.28 + 0.05 * (k % 2),
                radius=0.078,
                swirl_ang=a + 1.4,
                lean=(math.cos(a) * 0.07, math.sin(a) * 0.07),
            )
        # 3 small floating fiery ember diamonds hovering cleanly above the flame
        for k in range(3):
            a = sw + k * 2.1
            bm_append_box(
                bm_f_core,
                (cx + math.cos(a) * 0.11, cy + math.sin(a) * 0.11, z0 + 1.34 + k * 0.05),
                (0.030, 0.030, 0.044),
                rot_deg(pitch=45.0, yaw=k * 40.0),
            )

    objs.append(bm_to_obj(bm_gold, "Landmarks_GoldBright", mats["gold_bright"]))
    objs.append(bm_to_obj(bm_ant, "Landmarks_GoldAntique", mats["gold_antique"]))
    objs.append(bm_to_obj(bm_brz, "Landmarks_GoldBronze", mats["gold_bronze"]))
    objs.append(bm_to_obj(bm_marb, "Landmarks_MarbleBases", mats["marble_cream"]))
    objs.append(bm_to_obj(bm_rune, "Landmarks_RuneGlow", mats["rune_cyan"]))
    objs.append(bm_to_obj(bm_coal, "Landmarks_BrazierCoals", mats["coal_ember"]))
    objs.append(bm_to_obj(bm_f_core, "Landmarks_FlameCore", mats["flame_core"], smooth=True))
    objs.append(bm_to_obj(bm_f_mid, "Landmarks_FlameMid", mats["flame_mid"], smooth=True))
    objs.append(bm_to_obj(bm_f_out, "Landmarks_FlameOuter", mats["flame_outer"], smooth=True))
    return objs


# ---------------------------------------------------------------------------
# 7. 16 Rim-Clustered Hindering Cover Tiles (<= 0.34m tall, Center r >= 0.28m Clear!)
# ---------------------------------------------------------------------------

def build_hindering_cover(mats):
    """
    All 16 Hindering Cover tiles stay strictly:
      - Height <= 0.330m above elev_z(0) (contract <= 0.340m)
      - Tile center radius >= 0.295m completely clear (contract >= 0.280m)
      - Outer footprint <= 0.478m half-extent inside tile
    4 Authentic Concept-Art Asgardian Cover Archetypes:
      1. Fallen Gilded Temple Urns + scattered golden shards
      2. Cracked Golden Nordic Runestone Slabs with glowing turquoise runes
      3. Low Carved Marble-and-Gold Balustrade Fragments
      4. Leaning Round Bronze-and-Gold Asgardian Warrior Shields
    """
    objs = []
    z0 = elev_z(0)  # -0.008

    bm_gold = bmesh.new()
    bm_ant = bmesh.new()
    bm_brz = bmesh.new()
    bm_marb = bmesh.new()
    bm_wood = bmesh.new()
    bm_rune = bmesh.new()

    def add_fallen_urn(cx, cy, corner_sx, corner_sy, yaw_deg):
        """Chunky gleaming gilded Asgardian amphora urn tucked cleanly into a tile corner + bright shards."""
        px = cx + corner_sx * 0.315
        py = cy + corner_sy * 0.315
        # Orient urn cleanly tangential to the corner (45 deg) so it is chunky yet strictly <= 0.475m inside tile!
        tan_yaw = math.degrees(math.atan2(-corner_sx, corner_sy))
        rm = rot_deg(yaw=tan_yaw) @ rot_deg(roll=85.0)
        urn_prof = [
            (0.050, -0.118), (0.040, -0.098), (0.096, -0.042),
            (0.102,  0.015), (0.052,  0.076), (0.062,  0.104),
            (0.074,  0.118), (0.056,  0.120),
        ]
        bm_append_lathe(bm_gold, urn_prof, (px, py, z0 + 0.102), rot_mat3=rm, segs=10)
        # Decorative antique-gold belly band & twin scroll handles
        bm_append_cyl(bm_ant, (px, py, z0 + 0.102), 0.106, 0.106, 0.032, rot_mat3=rm, segs=10)
        for hs in (-1.0, 1.0):
            hp = Vector((px, py, z0 + 0.102)) + rm @ Vector((hs * 0.076, 0.0, 0.064))
            bm_append_box(bm_ant, hp, (0.028, 0.022, 0.072), rm)
        # 2 gleaming scattered golden/marble temple shards tucked along adjacent tile rim (r >= 0.30m!)
        s_off1 = Vector((cx + corner_sx * 0.40, cy + corner_sy * 0.08, z0 + 0.022))
        s_off2 = Vector((cx + corner_sx * 0.08, cy + corner_sy * 0.40, z0 + 0.020))
        bm_append_box(bm_gold, s_off1, (0.086, 0.068, 0.042), rot_deg(yaw=tan_yaw + 18.0))
        bm_append_box(bm_marb, s_off2, (0.092, 0.070, 0.038), rot_deg(yaw=tan_yaw - 22.0))

    def add_cracked_runestone(cx, cy, edge_dir):
        """Bold gleaming golden-trimmed Nordic runestone tablet resting along one tile edge."""
        off = 0.382
        if edge_dir in ('N', 'S'):
            s = 1.0 if edge_dir == 'N' else -1.0
            px, py, rm = cx, cy + s * off, Matrix.Identity(3)
        else:
            s = 1.0 if edge_dir == 'E' else -1.0
            px, py, rm = cx + s * off, cy, rot_deg(yaw=90.0)

        # Two chunky shifted cracked golden-sandstone runestone slabs (inner edge >= 0.295m, outer <= 0.475m!)
        p_a = Vector((px, py, z0 + 0.076)) + rm @ Vector((-0.160, 0.0, 0.0))
        p_b = Vector((px, py, z0 + 0.066)) + rm @ Vector(( 0.165, 0.0, 0.0))
        rm_a = rm @ rot_deg(yaw=3.0, pitch=5.0)
        rm_b = rm @ rot_deg(yaw=-4.0, pitch=-4.0)

        bm_append_box(bm_gold, p_a, (0.31, 0.154, 0.150), rm_a)
        bm_append_box(bm_ant, p_a + Vector((0, 0, 0.068)), (0.320, 0.160, 0.028), rm_a)
        bm_append_box(bm_rune, p_a + Vector((0, 0, 0.089)), (0.19, 0.038, 0.016), rm_a)

        bm_append_box(bm_gold, p_b, (0.27, 0.148, 0.130), rm_b)
        bm_append_box(bm_ant, p_b + Vector((0, 0, 0.058)), (0.280, 0.154, 0.026), rm_b)
        bm_append_box(bm_rune, p_b + Vector((0, 0, 0.078)), (0.14, 0.034, 0.016), rm_b)

    def add_balustrade_fragment(cx, cy, edge_dir):
        """Crisp white-marble & bright-gold broken balustrade fragment (length 0.68m, height 0.32m!)."""
        off = 0.398
        length = 0.68
        depth = 0.145
        # Inner edge at 0.398 - 0.073 = 0.325m >= 0.28m! Top z = z0 + 0.324 <= 0.340m!
        if edge_dir in ('N', 'S'):
            s = 1.0 if edge_dir == 'N' else -1.0
            px, py, rm = cx, cy + s * off, Matrix.Identity(3)
        else:
            s = 1.0 if edge_dir == 'E' else -1.0
            px, py, rm = cx + s * off, cy, rot_deg(yaw=90.0)

        # Base white-marble plinth + gold fillet
        bm_append_box(bm_marb, (px, py, z0 + 0.036), (length, depth, 0.072), rm)
        bm_append_box(bm_gold, (px, py, z0 + 0.082), (length + 0.016, depth + 0.012, 0.022), rm)
        # End intact square post + 4 carved bright-marble balusters
        bm_append_box(bm_marb, Vector((px, py, z0 + 0.195)) + rm @ Vector((-length * 0.43, 0.0, 0.0)), (0.102, depth, 0.215), rm)
        bm_append_box(bm_gold, Vector((px, py, z0 + 0.312)) + rm @ Vector((-length * 0.43, 0.0, 0.0)), (0.114, depth + 0.014, 0.026), rm)
        for bx_o in (-0.15, -0.02, 0.11, 0.24):
            bm_append_box(bm_marb, Vector((px, py, z0 + 0.178)) + rm @ Vector((bx_o, 0.0, 0.0)), (0.064, 0.078, 0.178), rm)
        # Molded golden handrail stopping cleanly before broken marble end
        bm_append_box(bm_gold, Vector((px, py, z0 + 0.282)) + rm @ Vector((-0.05, 0.0, 0.0)), (length * 0.80, depth + 0.014, 0.040), rm)
        # Fallen marble block chip at broken end
        bm_append_box(bm_marb, Vector((px, py, z0 + 0.040)) + rm @ Vector((length * 0.44, 0.0, 0.0)), (0.090, 0.088, 0.080), rm @ rot_deg(yaw=22.0))

    def add_leaning_shield(cx, cy, edge_dir):
        """Heroic round bronze-and-gold Asgardian warrior shield braced against a carved marble stone block, ALWAYS facing South toward camera!"""
        # Align cleanly along N/S tile edge (no rotation overflow!), keeping shield on the South-facing (-Y) side!
        if edge_dir == 'N':
            px, py_blk, py_sh = cx, cy + 0.415, cy + 0.354
        else:
            # South edge: block sits inner at -0.350 (inner face -0.306 >= 0.28m!), shield gleams on its South face (-0.406 -> outer <= 0.475m!)
            px, py_blk, py_sh = cx, cy - 0.350, cy - 0.406

        # Carved cream-marble support plinth + timber weapon brace (clean >=12mm trim steps!)
        bm_append_box(bm_marb, (px, py_blk, z0 + 0.082), (0.42, 0.088, 0.164))
        bm_append_box(bm_gold, (px, py_blk, z0 + 0.170), (0.44, 0.104, 0.032))
        bm_append_box(bm_wood, (px - 0.11, py_blk, z0 + 0.198), (0.16, 0.064, 0.054), rot_deg(roll=12.0))

        # Bold round domed golden-bronze Asgardian war shield facing South (-Y), leaning gracefully back (+14 deg)!
        sh_rm = rot_deg(pitch=76.0)
        sh_pos = Vector((px + 0.03, py_sh, z0 + 0.164))
        bm_append_cyl(bm_brz, sh_pos, 0.156, 0.142, 0.026, rot_mat3=sh_rm, segs=12)
        # Gold backing rim sits 12mm behind bronze front and extends wider radially (zero coplanar faces!)
        bm_append_cyl(bm_gold, sh_pos + sh_rm @ Vector((0.0, 0.0, +0.013)), 0.166, 0.164, 0.028, rot_mat3=sh_rm, segs=12)
        # Raised concentric golden boss umbo + bold cross-strap ribs (15mm proud in front, deeply anchored inside!)
        bm_append_cyl(bm_gold, sh_pos + sh_rm @ Vector((0.0, 0.0, -0.022)), 0.060, 0.024, 0.044, rot_mat3=sh_rm, segs=8)
        bm_append_box(bm_gold, sh_pos + sh_rm @ Vector((0.0, 0.0, -0.015)), (0.29, 0.032, 0.026), sh_rm)
        bm_append_box(bm_gold, sh_pos + sh_rm @ Vector((0.0, 0.0, -0.015)), (0.032, 0.29, 0.026), sh_rm)

    # Carefully curated placement across all 16 HINDERING_TILES (mirroring the concept art!)
    cover_plan = [
        # Outer corners (Urns & Cracked Runestones just like concept art!)
        ((1, 2),  "runestone",  'N'),
        ((16, 9), "runestone",  'S'),
        ((1, 9),  "urn",        (-1.0, -1.0,  28.0)),
        ((16, 2), "urn",        ( 1.0,  1.0, -34.0)),
        # Mid-outer flanks (Balustrade fragments & Leaning Shields!)
        ((3, 5),  "balustrade", 'N'),
        ((14, 6), "balustrade", 'S'),
        ((3, 6),  "shield",     'S'),
        ((14, 5), "shield",     'N'),
        # Mid North/South lanes (Shields, Urn, Runestone!)
        ((7, 2),  "shield",     'N'),
        ((10, 9), "shield",     'S'),
        ((7, 9),  "runestone",  'S'),
        ((10, 2), "urn",        ( 1.0,  1.0,  18.0)),
        # Central flanks beside elevated overpass decks (pushed strictly to outer clear edges!)
        ((7, 5),  "runestone",  'N'),
        ((10, 6), "urn",        (-1.0, -1.0, -22.0)),
        ((7, 6),  "balustrade", 'S'),
        ((10, 5), "balustrade", 'N'),
    ]

    assert {t for t, _, _ in cover_plan} == set(HINDERING_TILES), "Cover plan mismatch!"

    for (gx, gy), kind, arg in cover_plan:
        cx, cy = tile_xy(gx, gy, W, H)
        if kind == "urn":
            add_fallen_urn(cx, cy, arg[0], arg[1], arg[2])
        elif kind == "runestone":
            add_cracked_runestone(cx, cy, arg)
        elif kind == "balustrade":
            add_balustrade_fragment(cx, cy, arg)
        elif kind == "shield":
            add_leaning_shield(cx, cy, arg)

    objs.append(bm_to_obj(bm_gold, "Cover_GoldBright", mats["gold_bright"]))
    objs.append(bm_to_obj(bm_ant, "Cover_GoldAntique", mats["gold_antique"]))
    objs.append(bm_to_obj(bm_brz, "Cover_BronzeShields", mats["gold_bronze"]))
    objs.append(bm_to_obj(bm_marb, "Cover_MarbleCream", mats["marble_cream"]))
    objs.append(bm_to_obj(bm_wood, "Cover_TimberBraces", mats["wood_dark"]))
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
            if o.name.startswith("Platforms_") and "Stair" not in o.name and wp.z > z_elev + 0.01:
                for gx, gy in ELEV_TILES:
                    tx, ty = tile_xy(gx, gy, W, H)
                    if abs(wp.x - tx) < 0.51 and abs(wp.y - ty) < 0.51:
                        plat_bal_min_r = min(plat_bal_min_r, max(abs(wp.x - tx), abs(wp.y - ty)))

    print(f"[QA CHECK] South edge (by < -6.02) max Z = {south_max_z:.3f} (contract <= 0.140)")
    print(f"[QA CHECK] Gatehouse Backdrop intrudes into playable board? {backdrop_intrusion} (contract False)")
    print(f"[QA CHECK] Bridge Balustrades intrude into playable board? {rails_intrusion} (contract False)")
    print(f"[QA CHECK] Blocking landmarks max tile half-extent = {block_max_off:.3f} (contract <= 0.480)")
    print(f"[QA CHECK] Hindering cover max height above floor = {hind_max_z - z_gnd:.3f} (contract <= 0.340)")
    print(f"[QA CHECK] Hindering cover min center radius = {hind_min_r:.3f} (contract >= 0.280), max tile half-extent = {hind_max_off:.3f}")
    print(f"[QA CHECK] Elevated balustrades min tile-center Chebyshev dist = {plat_bal_min_r:.3f} (contract >= 0.440)")

    assert south_max_z <= 0.140, f"South rim too tall! {south_max_z:.3f}"
    assert not backdrop_intrusion, "Gatehouse arch intrudes into playable 18x12 board!"
    assert not rails_intrusion, "Bridge balustrade intrudes into playable 18x12 board!"
    assert block_max_off <= 0.480, f"Blocking landmark spills outside tile! {block_max_off:.3f}"
    assert (hind_max_z - z_gnd) <= 0.340, f"Hindering cover too tall! {hind_max_z - z_gnd:.3f}"
    assert hind_min_r >= 0.280, f"Hindering cover encroaches on tile center! {hind_min_r:.3f}"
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
            "Rails_",
            "Backdrop_",
            "Platforms_",
            "Landmarks_",
            "Cover_",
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
