"""
HERO-TABLETOP — Full-3D Sculpted & Full-PBR-Textured Diorama Board:
                CASTLE DOOM (LATVERIA) (12x10)

Museum-grade Gothic Latverian castle courtyard tabletop diorama sculpted to match
the approved Castle Doom concept art and aligned 100.000% to the 12x10 tactical
square grid (TILE_SIZE = 1.0, ELEV_H = 0.45) with packed PBR + baked AO maps:

  - Dark Weathered Gothic Ashlar Stonework (`shared_gothic_stone` + baked AO):
      Every perimeter wall, crenellated merlon, stepped ruined course, corner
      bastion, 4-sided pointed-arch blind-arcade plinth, central 2x2 Arcane Dais,
      staircase, flanking balcony, fluted column, pedestal, broken column stump,
      and fallen gargoyle is skinned in `Doom_GothicStone` (`shared_gothic_stone`,
      normal_strength=1.15, roughness=0.80) + world-space box UVs & baked
      ground-contact/crevice Ambient Occlusion (ZERO flat plastic grey blocks!).
  - Walkable Courtyard & Elevated Decks (`build_carved_board_surface`):
      * Elev 0 (z = -0.008): Weathered gothic flagstone courtyard textured via
        `latveria_board_albedo/normal/rough/emissive` featuring the glowing
        emerald-and-gold arcane summoning circle.
      * Elev 1 (z = +0.442):
          - Central 2x2 Gothic Arcane Dais `(5,4),(6,4),(5,5),(6,5)` with 4 broad
            5-step gothic stone staircases (N/S/E/W), 4 beveled corner rune piers
            bearing inlaid glowing emerald arcane rune tablets, and recessed
            stair-curb emerald rune plaques.
          - Twin Flanking Gothic Wall Balconies `(1,4),(1,5)` & `(10,4),(10,5)`
            supported on fluted mossy-patinated stone columns with courtyard
            pointed blind arches, carved stone balustrades strictly along outer
            edges (>= 0.445m clear of tile centers), stone staircases descending
            into `(1,6)` and `(10,3)`, and tall recessed pointed-arch gothic
            doorway portals on the outer castle walls directly behind them.
  - Blocking Landmarks (4 symmetric tiles framing the Central Dais):
      * `(3,3)` & `(8,3)`: 2 Towering Sculpted Weathered Bronze-Iron Hooded
        Doom-Monarch Guardian Statues atop carved gothic blind-arch pedestals —
        oxidized bronze-pewter plate armor (`#687670`, metallic=0.64, roughness=0.40
        + baked miniature AO), weathered verdigris-forest hooded cloak (`#335742` + AO),
        jagged 7-spike royal iron crown over hood, angular Doom iron mask, and
        armored gauntlets clasping a gleaming vertical two-handed broadsword.
      * `(3,6)` & `(8,6)`: 2 Monumental Gothic Stone-and-Iron Cauldron Braziers
        on carved rune-inlaid stone pedestals topped with 8-claw wrought-iron
        goblet cauldrons blazing with tall swirling ACES-calibrated VIVID EMERALD
        GREEN fire (`#059669`/`#10c96a` @ 1.35 outer petals + `#22c55e`/`#4ade80`
        @ 1.65 inner core — pure vivid emerald, never bleached white or cyan!).
  - Hindering Cover (10 tiles, z <= 0.34m above floor, center r >= 0.285m clear):
      4 fluted broken gothic stone column stumps + rubble, 2 angled iron-strapped
      dark-oak pavise shield barricades, 2 pairs of iron-bound medieval supply
      crates (`shared_mahogany_wood` + AO), and 2 fallen carved stone gargoyles.
  - Outer Rim & Castle Framing (strictly outside |bx| > 6.04 or |by| > 5.04):
      * 4-Sided Carved Gothic Pointed-Arch Blind-Arcade Plinth (`z = -0.38..+0.062`)
        with 44 deep recessed pointed lancet Y-tracery bays, heavy corner pilasters,
        and intermediate buttress piers.
      * Stepped Crumbling Crenellated Gothic Rampart Walls with NW/NE corner
        bastions, open stepped North center breach, and low open ruined South
        foreground parapet (`z <= 0.138m`) preserving wide-open tabletop sightlines.
      * 6 Sculpted Pleated Deep-Emerald Royal Latverian Banners (`#1b6e3c` + AO)
        trimmed in gleaming antique gold (`#d8aa38`) with raised 3D golden
        double-headed eagle crests, 6 warm glowing orange iron wall torches
        (`em=1.55/1.70`), and 4 vivid emerald arcane wall sconces (`em=1.35/1.65`).

Outputs:
  - D:\\heroclix\\public\\models\\diorama_latveria.glb  (Draco-optimized!)
  - D:\\heroclix\\blender\\mobile_meshes\\diorama_latveria.json  (< 32,000 verts!)
  - D:\\heroclix\\qa-artifacts\\diorama_audit\\latveria_audit.png
"""

import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

SCRIPTS_DIR = os.path.abspath(os.path.join(SCRIPT_DIR, "..", "scripts"))
if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)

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
    apply_box_uv_and_ao,
    bake_miniature_ao_vcol,
    build_carved_board_surface,
    build_sculpted_staircase,
    elev_z,
    export_diorama_dual,
    hex_vary,
    load_shared_pbr_mat,
    make_diorama_mat,
    make_textured_pbr_mat,
    make_vcol_mat,
    render_diorama_audit_sheet,
    tile_xy,
)
from optimize_glbs import optimize_one


# ---------------------------------------------------------------------------
# Exact 12x10 Tactical Grid Contract (from src/game/map.ts -> MAPS.latveria)
# ---------------------------------------------------------------------------
W = 12
H = 10

TEX_DIR = os.path.join(SCRIPT_DIR, "diorama_tex")

DAIS_TILES = {(5, 4), (6, 4), (5, 5), (6, 5)}
WEST_BALCONY_TILES = {(1, 4), (1, 5)}
EAST_BALCONY_TILES = {(10, 4), (10, 5)}
ELEV_TILES = DAIS_TILES | WEST_BALCONY_TILES | EAST_BALCONY_TILES

STATUE_TILES = [(3, 3), (8, 3)]
BRAZIER_TILES = [(3, 6), (8, 6)]
BLOCKING_TILES = set(STATUE_TILES + BRAZIER_TILES)

HINDERING_TILES = [
    (4, 2), (7, 2), (4, 7), (7, 7),
    (2, 4), (9, 5), (5, 2), (6, 7),
    (1, 7), (10, 2),
]

assert len(ELEV_TILES) == 8
assert len(BLOCKING_TILES) == 4
assert len(set(HINDERING_TILES)) == 10
assert not (ELEV_TILES & BLOCKING_TILES)
assert not (ELEV_TILES & set(HINDERING_TILES))
assert not (BLOCKING_TILES & set(HINDERING_TILES))
for _gx, _gy in ELEV_TILES | BLOCKING_TILES | set(HINDERING_TILES):
    assert 0 <= _gx < W and 0 <= _gy < H


# ---------------------------------------------------------------------------
# Stone Contrast Hierarchy for `Doom_GothicStone` (Multiplied w/ shared_gothic_stone)
# Crisp carved trim/arches/stairs/columns vs darker walls vs deep recessed niches!
# ---------------------------------------------------------------------------
STONE_WALL_TINT = (0.76, 0.79, 0.83)   # Main weathered ashlar curtain walls & plinth core
STONE_TRIM_TINT = (1.00, 1.00, 1.00)   # Sunlit/moonlit carved arches, copings, steps, columns, gargoyles
STONE_DARK_TINT = (0.34, 0.37, 0.42)   # Deeply recessed gothic arcade niches & shadowed crevices
STONE_MOSS_TINT = (0.68, 0.96, 0.78)   # Moss-patinated damp masonry (balcony undersides/columns, plinth foot)


# ---------------------------------------------------------------------------
# Clean Architectural & Sculpting BMesh Primitives + PBR/AO Finalizers
# ---------------------------------------------------------------------------

def _finalize_bm(bm, name, mat, smooth=False):
    if len(bm.faces) == 0:
        bm.free()
        return None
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


def bm_to_pbr_obj(
    bm,
    name,
    mat,
    scale=1.8,
    ground_z=0.0,
    tint_srgb=STONE_TRIM_TINT,
    ao_range=0.36,
    ao_dark=0.30,
    underside_dark=0.26,
    top_lift=0.12,
    smooth=False,
):
    """Finalize BMesh with world-space box UVs + baked ground/crevice AO multiplying PBR texture."""
    obj = _finalize_bm(bm, name, mat, smooth=smooth)
    if obj is not None:
        apply_box_uv_and_ao(
            obj,
            scale=scale,
            ground_z=ground_z,
            ao_range=ao_range,
            ao_dark=ao_dark,
            underside_dark=underside_dark,
            top_lift=top_lift,
            tint_srgb=tint_srgb,
        )
    return obj


def bm_to_vcol_obj(
    bm,
    name,
    mat,
    base_hex,
    ground_z=0.0,
    ao_range=0.34,
    ao_dark=0.30,
    top_lift=0.14,
    underside_dark=0.24,
    smooth=False,
):
    """Finalize BMesh with hand-painted miniature ground grime, crevice AO & sunlit top-lift."""
    obj = _finalize_bm(bm, name, mat, smooth=smooth)
    if obj is not None:
        bake_miniature_ao_vcol(
            obj,
            base_hex,
            ground_z=ground_z,
            ao_range=ao_range,
            ao_dark=ao_dark,
            top_lift=top_lift,
            underside_dark=underside_dark,
        )
    return obj


def bm_to_emissive_obj(bm, name, mat, smooth=True):
    """Finalize ACES-calibrated emissive flame/rune mesh."""
    return _finalize_bm(bm, name, mat, smooth=smooth)


def bm_append_box(bm, center, size, rot_mat3=None, bevel=0.0):
    """Append an exact closed box (optional 1-seg bevel) into bm with outward normals."""
    tmp = bmesh.new()
    bmesh.ops.create_cube(tmp, size=1.0)
    bmesh.ops.scale(tmp, vec=Vector(size), verts=tmp.verts)
    if bevel > 0.0:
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


def bm_append_frustum(bm, base_center, bot_xy, top_xy, height, rot_mat3=None, top_offset=(0.0, 0.0), bevel=0.0):
    """Append a closed 4-sided tapered prism/frustum rising from z=0..height in local space."""
    bx0, by0 = bot_xy[0] * 0.5, bot_xy[1] * 0.5
    tx0, ty0 = top_xy[0] * 0.5, top_xy[1] * 0.5
    ox, oy = top_offset
    tmp = bmesh.new()
    pts = [
        Vector((-bx0, -by0, 0.0)),
        Vector((+bx0, -by0, 0.0)),
        Vector((+bx0, +by0, 0.0)),
        Vector((-bx0, +by0, 0.0)),
        Vector((-tx0 + ox, -ty0 + oy, height)),
        Vector((+tx0 + ox, -ty0 + oy, height)),
        Vector((+tx0 + ox, +ty0 + oy, height)),
        Vector((-tx0 + ox, +ty0 + oy, height)),
    ]
    vs = [tmp.verts.new(p) for p in pts]
    tmp.faces.new((vs[0], vs[3], vs[2], vs[1]))
    tmp.faces.new((vs[4], vs[5], vs[6], vs[7]))
    tmp.faces.new((vs[0], vs[1], vs[5], vs[4]))
    tmp.faces.new((vs[1], vs[2], vs[6], vs[5]))
    tmp.faces.new((vs[2], vs[3], vs[7], vs[6]))
    tmp.faces.new((vs[3], vs[0], vs[4], vs[7]))
    if bevel > 0.0:
        bmesh.ops.bevel(
            tmp, geom=list(tmp.edges), offset=bevel, segments=1,
            affect='EDGES', clamp_overlap=True,
        )
    rm = rot_mat3.to_4x4() if rot_mat3 is not None else Matrix.Identity(4)
    bmesh.ops.transform(tmp, matrix=Matrix.Translation(Vector(base_center)) @ rm, verts=tmp.verts)
    bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces)
    vmap = [bm.verts.new(v.co) for v in tmp.verts]
    for f in tmp.faces:
        bm.faces.new([vmap[v.index] for v in f.verts])
    tmp.free()


def bm_append_cyl(bm, center, r1, r2, depth, rot_mat3=None, segs=8):
    """Append a closed cylinder/cone centered at `center`."""
    tmp = bmesh.new()
    bmesh.ops.create_cone(
        tmp, cap_ends=True, cap_tris=False, segments=segs,
        radius1=r1, radius2=r2, depth=depth,
    )
    rm = rot_mat3.to_4x4() if rot_mat3 is not None else Matrix.Identity(4)
    bmesh.ops.transform(tmp, matrix=Matrix.Translation(Vector(center)) @ rm, verts=tmp.verts)
    bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces)
    vmap = [bm.verts.new(v.co) for v in tmp.verts]
    for f in tmp.faces:
        bm.faces.new([vmap[v.index] for v in f.verts])
    tmp.free()


def bm_append_sphere(bm, center, radii, rot_mat3=None, u_segs=8, v_segs=5):
    """Append a closed ellipsoid centered at `center` with (rx, ry, rz) radii."""
    tmp = bmesh.new()
    bmesh.ops.create_uvsphere(tmp, u_segments=u_segs, v_segments=v_segs, radius=1.0)
    bmesh.ops.scale(tmp, vec=Vector(radii), verts=tmp.verts)
    rm = rot_mat3.to_4x4() if rot_mat3 is not None else Matrix.Identity(4)
    bmesh.ops.transform(tmp, matrix=Matrix.Translation(Vector(center)) @ rm, verts=tmp.verts)
    bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces)
    vmap = [bm.verts.new(v.co) for v in tmp.verts]
    for f in tmp.faces:
        bm.faces.new([vmap[v.index] for v in f.verts])
    tmp.free()


def bm_append_prism(bm, pts_2d, z_bot, z_top, rot_mat3=None, offset=(0.0, 0.0, 0.0)):
    """Extrude a CCW 2D polygon [(x,y), ...] from z_bot..z_top into a closed solid."""
    tmp = bmesh.new()
    bv = [tmp.verts.new(Vector((px, py, z_bot))) for px, py in pts_2d]
    tv = [tmp.verts.new(Vector((px, py, z_top))) for px, py in pts_2d]
    n = len(pts_2d)
    tmp.faces.new(list(reversed(bv)))
    tmp.faces.new(tv)
    for i in range(n):
        ni = (i + 1) % n
        tmp.faces.new((bv[i], bv[ni], tv[ni], tv[i]))
    rm = rot_mat3.to_4x4() if rot_mat3 is not None else Matrix.Identity(4)
    bmesh.ops.transform(tmp, matrix=Matrix.Translation(Vector(offset)) @ rm, verts=tmp.verts)
    bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces)
    vmap = [bm.verts.new(v.co) for v in tmp.verts]
    for f in tmp.faces:
        bm.faces.new([vmap[v.index] for v in f.verts])
    tmp.free()


def bm_append_loft(bm, ring_defs, rot_mat3=None, offset=(0.0, 0.0, 0.0), segs=10, fold_amp=0.0, fold_freq=5):
    """Append a closed sculpted organic loft with optional vertical cloth folds."""
    tmp = bmesh.new()
    vrings = []
    n_rings = len(ring_defs)
    for ri, (cx, cy, cz, rx, ry, pitch_deg) in enumerate(ring_defs):
        p_mat = rot_deg(pitch_deg, 0.0, 0.0)
        ctr = Vector((cx, cy, cz))
        fold_t = (1.0 - ri / max(1.0, n_rings - 1.0)) if fold_amp != 0.0 else 0.0
        ring = []
        for i in range(segs):
            a = 2.0 * math.pi * i / segs
            f_scale = 1.0 + fold_amp * fold_t * math.cos(a * fold_freq)
            loc = Vector((math.cos(a) * rx * f_scale, math.sin(a) * ry * f_scale, 0.0))
            ring.append(tmp.verts.new(ctr + p_mat @ loc))
        vrings.append(ring)

    tmp.faces.new(list(reversed(vrings[0])))
    tmp.faces.new(vrings[-1])
    for ri in range(n_rings - 1):
        ra, rb = vrings[ri], vrings[ri + 1]
        for i in range(segs):
            ni = (i + 1) % segs
            tmp.faces.new((ra[i], ra[ni], rb[ni], rb[i]))

    rm = rot_mat3.to_4x4() if rot_mat3 is not None else Matrix.Identity(4)
    bmesh.ops.transform(tmp, matrix=Matrix.Translation(Vector(offset)) @ rm, verts=tmp.verts)
    bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces)
    vmap = [bm.verts.new(v.co) for v in tmp.verts]
    for f in tmp.faces:
        bm.faces.new([vmap[v.index] for v in f.verts])
    tmp.free()


def bm_append_flame_tongue(bm, pts_r, segs=5, rot_mat3=None, offset=(0.0, 0.0, 0.0), flat_ratio=0.72):
    """Sculpt a sinuous gothic flame ribbon along 3D spine points [(x, y, z, radius), ...] to a crisp tip."""
    tmp = bmesh.new()
    rings = []
    n_pts = len(pts_r)
    for pi in range(n_pts - 1):
        p = Vector(pts_r[pi][:3])
        r = pts_r[pi][3]
        p_next = Vector(pts_r[pi + 1][:3])
        t = (p_next - p).normalized()
        up = Vector((1.0, 0.0, 0.0)) if abs(t.x) < 0.85 else Vector((0.0, 1.0, 0.0))
        u = t.cross(up).normalized()
        v = t.cross(u).normalized()
        ring = []
        for s in range(segs):
            a = 2.0 * math.pi * s / segs
            rs = r * (1.10 if s % 2 == 0 else 0.84)
            ring.append(tmp.verts.new(p + (u * math.cos(a) + v * math.sin(a) * flat_ratio) * rs))
        rings.append(ring)
    apex = tmp.verts.new(Vector(pts_r[-1][:3]))
    tmp.faces.new(list(reversed(rings[0])))
    for ri in range(len(rings) - 1):
        ra, rb = rings[ri], rings[ri + 1]
        for s in range(segs):
            ns = (s + 1) % segs
            tmp.faces.new((ra[s], ra[ns], rb[ns], rb[s]))
    last_r = rings[-1]
    for s in range(segs):
        ns = (s + 1) % segs
        tmp.faces.new((last_r[s], last_r[ns], apex))

    rm = rot_mat3.to_4x4() if rot_mat3 is not None else Matrix.Identity(4)
    bmesh.ops.transform(tmp, matrix=Matrix.Translation(Vector(offset)) @ rm, verts=tmp.verts)
    bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces)
    vmap = [bm.verts.new(v.co) for v in tmp.verts]
    for f in tmp.faces:
        bm.faces.new([vmap[v.index] for v in f.verts])
    tmp.free()


def bm_append_fluted_drum(bm, base_center, r_bot, r_top, height, rot_mat3=None, flutes=8, broken_tilt=0.0):
    """Sculpted fluted gothic stone column shaft or broken drum."""
    tmp = bmesh.new()
    segs = flutes * 2
    rings = []
    for ri in range(3):
        t = ri / 2.0
        rb = r_bot * (1.0 - t) + r_top * t
        ring = []
        for i in range(segs):
            a = 2.0 * math.pi * i / segs
            sc = 0.88 if (i % 2 == 1) else 1.05
            px = math.cos(a) * rb * sc
            py = math.sin(a) * rb * sc
            pz = t * height
            if ri == 2 and broken_tilt != 0.0:
                pz += px * broken_tilt + (0.015 if i % 4 == 0 else -0.009)
            ring.append(tmp.verts.new(Vector((px, py, max(0.02, pz)))))
        rings.append(ring)
    tmp.faces.new(list(reversed(rings[0])))
    tmp.faces.new(rings[-1])
    for ri in range(2):
        ra, rb = rings[ri], rings[ri + 1]
        for i in range(segs):
            ni = (i + 1) % segs
            tmp.faces.new((ra[i], ra[ni], rb[ni], rb[i]))
    rm = rot_mat3.to_4x4() if rot_mat3 is not None else Matrix.Identity(4)
    bmesh.ops.transform(tmp, matrix=Matrix.Translation(Vector(base_center)) @ rm, verts=tmp.verts)
    bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces)
    vmap = [bm.verts.new(v.co) for v in tmp.verts]
    for f in tmp.faces:
        bm.faces.new([vmap[v.index] for v in f.verts])
    tmp.free()


def bm_append_gothic_arch_rib(bm, center_xyz, span_w, arch_h, depth, thickness, facing_axis='+Y', n_arc=2):
    """
    Append a SINGLE clean watertight extruded 2-centered pointed gothic lancet arch
    molding frame (ZERO internal overlap, crisp mitered gothic apex, ultra-clean
    low-poly topology: 28 verts for n_arc=2, 36 verts for n_arc=3!).
    """
    hw_out = (span_w + thickness) * 0.5
    hw_in = max(0.02, (span_w - thickness) * 0.5)
    spring_z = arch_h * 0.48
    peak_out = arch_h + thickness * 0.55
    peak_in = max(spring_z + 0.02, arch_h - thickness * 0.55)

    outer_pts = [(-hw_out, 0.0), (-hw_out, spring_z)]
    inner_pts = [(-hw_in, 0.0), (-hw_in, spring_z)]
    for k in range(1, n_arc):
        t = k / float(n_arc)
        uo = -hw_out * (1.0 - t) ** 1.15
        zo = spring_z + (peak_out - spring_z) * math.sin(t * math.pi * 0.5) ** 0.86
        ui = -hw_in * (1.0 - t) ** 1.15
        zi = spring_z + (peak_in - spring_z) * math.sin(t * math.pi * 0.5) ** 0.86
        outer_pts.append((uo, zo))
        inner_pts.append((ui, zi))
    # Pointed Gothic Apex
    outer_pts.append((0.0, peak_out))
    inner_pts.append((0.0, peak_in))
    # Right side mirror
    for k in range(n_arc - 1, 0, -1):
        t = k / float(n_arc)
        uo = +hw_out * (1.0 - t) ** 1.15
        zo = spring_z + (peak_out - spring_z) * math.sin(t * math.pi * 0.5) ** 0.86
        ui = +hw_in * (1.0 - t) ** 1.15
        zi = spring_z + (peak_in - spring_z) * math.sin(t * math.pi * 0.5) ** 0.86
        outer_pts.append((uo, zo))
        inner_pts.append((ui, zi))
    outer_pts.extend([(+hw_out, spring_z), (+hw_out, 0.0)])
    inner_pts.extend([(+hw_in, spring_z), (+hw_in, 0.0)])

    cx, cy, cz = center_xyz
    if facing_axis == '+Y':
        rot = rot_deg(0, 0, 0)
    elif facing_axis == '-Y':
        rot = rot_deg(0, 0, 180)
    elif facing_axis == '+X':
        rot = rot_deg(0, 0, -90)
    else:  # '-X'
        rot = rot_deg(0, 0, 90)

    hd = depth * 0.5
    tmp = bmesh.new()
    m = len(outer_pts)
    of = [tmp.verts.new(Vector((u, +hd, z))) for u, z in outer_pts]
    ob = [tmp.verts.new(Vector((u, -hd, z))) for u, z in outer_pts]
    inf = [tmp.verts.new(Vector((u, +hd, z))) for u, z in inner_pts]
    inb = [tmp.verts.new(Vector((u, -hd, z))) for u, z in inner_pts]

    for i in range(m - 1):
        tmp.faces.new((of[i], of[i + 1], inf[i + 1], inf[i]))       # Front arch face
        tmp.faces.new((inb[i], inb[i + 1], ob[i + 1], ob[i]))       # Back arch face
        tmp.faces.new((ob[i], ob[i + 1], of[i + 1], of[i]))         # Outer molding rim
        tmp.faces.new((inf[i], inf[i + 1], inb[i + 1], inb[i]))     # Inner soffit rim
    # Bottom jamb foot caps
    tmp.faces.new((ob[0], of[0], inf[0], inb[0]))
    tmp.faces.new((of[-1], ob[-1], inb[-1], inf[-1]))

    bmesh.ops.transform(tmp, matrix=Matrix.Translation(Vector((cx, cy, cz))) @ rot.to_4x4(), verts=tmp.verts)
    bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces)
    vmap = [bm.verts.new(v.co) for v in tmp.verts]
    for f in tmp.faces:
        bm.faces.new([vmap[v.index] for v in f.verts])
    tmp.free()


# ---------------------------------------------------------------------------
# Materials Suite (Textured PBR+AO + Miniature AO + ACES-Calibrated Emissives)
# ---------------------------------------------------------------------------

def build_materials():
    m = {}

    # 1. Courtyard & Elevated Deck Board Floor PBR (flagstones + emerald/gold arcane circle)
    m["board_pbr"] = make_textured_pbr_mat(
        "Mat_LatveriaBoard",
        albedo_path=os.path.join(TEX_DIR, "latveria_board_albedo.jpg"),
        normal_path=os.path.join(TEX_DIR, "latveria_board_normal.png"),
        rough_path=os.path.join(TEX_DIR, "latveria_board_rough.jpg"),
        emissive_path=os.path.join(TEX_DIR, "latveria_board_emissive.jpg"),
        metallic=0.0,
        roughness=0.80,
        normal_strength=1.05,
        emission_strength=0.92,
        mobile_mat_type=5,
        mobile_hex="#424952",
    )

    # 2. Dark Weathered Gothic Ashlar Stonework PBR + Baked AO Multiply (ALL stone architecture!)
    m["gothic_stone"] = load_shared_pbr_mat(
        "Doom_GothicStone",
        "shared_gothic_stone",
        tex_dir=TEX_DIR,
        metallic=0.0,
        roughness=0.80,
        normal_strength=1.15,
        mobile_mat_type=7,
        mobile_hex="#343b44",
        use_vcol_ao=True,
    )

    # 3. Weathered Dark Medieval Oak Timber PBR + Baked AO Multiply (crates, pavise shields, doors)
    m["dark_timber"] = load_shared_pbr_mat(
        "Doom_DarkTimber",
        "shared_mahogany_wood",
        tex_dir=TEX_DIR,
        metallic=0.0,
        roughness=0.80,
        normal_strength=0.95,
        mobile_mat_type=7,
        mobile_hex="#5c3d24",
        use_vcol_ao=True,
    )

    # 4. Hand-Painted Miniature AO Vertex-Colored Materials (rich weathered value separation!)
    m["bronze_armor"] = make_vcol_mat("Doom_BronzeArmor", roughness=0.40, metallic=0.64, mobile_mat_type=1)
    m["sword_steel"]  = make_vcol_mat("Doom_SwordSteel",  roughness=0.36, metallic=0.72, mobile_mat_type=1)
    m["doom_cloak"]   = make_vcol_mat("Doom_CloakGreen",  roughness=0.64, metallic=0.10, mobile_mat_type=0)
    m["wrought_iron"] = make_vcol_mat("Doom_WroughtIron", roughness=0.46, metallic=0.72, mobile_mat_type=1)
    m["banner_green"] = make_vcol_mat("Doom_BannerGreen", roughness=0.74, metallic=0.00, mobile_mat_type=0)
    m["antique_gold"] = make_vcol_mat("Doom_AntiqueGold", roughness=0.34, metallic=0.82, mobile_mat_type=1)
    m["bronze_trim"]  = make_vcol_mat("Doom_BronzeTrim",  roughness=0.40, metallic=0.72, mobile_mat_type=1)

    # 5. ACES-Filmic Calibrated PURE VIVID EMERALD & WARM ORANGE Emissives (1.35..1.70 — NEVER white/cyan!)
    m["emerald_outer"] = make_diorama_mat(
        "Doom_EmeraldOuter", "#059669", roughness=0.28,
        emission_hex="#10c96a", emission_strength=1.35, mobile_mat_type=3,
    )
    m["emerald_core"] = make_diorama_mat(
        "Doom_EmeraldCore", "#22c55e", roughness=0.22,
        emission_hex="#4ade80", emission_strength=1.65, mobile_mat_type=3,
    )
    m["emerald_rune"] = make_diorama_mat(
        "Doom_EmeraldRune", "#059669", roughness=0.26,
        emission_hex="#14cc6e", emission_strength=1.45, mobile_mat_type=3,
    )
    m["amber_outer"] = make_diorama_mat(
        "Doom_AmberOuter", "#ea580c", roughness=0.28,
        emission_hex="#f97316", emission_strength=1.55, mobile_mat_type=3,
    )
    m["amber_core"] = make_diorama_mat(
        "Doom_AmberCore", "#f59e0b", roughness=0.22,
        emission_hex="#fbbf24", emission_strength=1.70, mobile_mat_type=3,
    )
    return m


# ---------------------------------------------------------------------------
# 1. Carved 12x10 Board Surface (Elev 0 Courtyard + Elev 1 Dais & Balconies)
# ---------------------------------------------------------------------------

def build_board_surface(mats):
    """Build exact 12x10 physically carved flagstone board via diorama_core."""
    rng = random.Random(4207)
    tile_specs = {}
    for gy in range(H):
        for gx in range(W):
            bx, by = tile_xy(gx, gy, W, H)
            d_center = math.hypot(bx, by)
            jitter = rng.uniform(-0.025, 0.025)
            if (gx, gy) in DAIS_TILES:
                top_c = hex_vary("#566468", delta=jitter)
                side_c = (0.94, 0.96, 0.98)
                tile_specs[(gx, gy)] = {
                    "z_top": elev_z(1),
                    "z_bot": SLAB_BOT_Z,
                    "top_srgb": top_c,
                    "side_srgb": side_c,
                    "bevel_xy": 0.028,
                    "bevel_z": 0.018,
                    "shrink": 0.008,
                }
            elif (gx, gy) in WEST_BALCONY_TILES or (gx, gy) in EAST_BALCONY_TILES:
                top_c = hex_vary("#525b63", delta=jitter)
                side_c = (0.92, 0.94, 0.96)
                tile_specs[(gx, gy)] = {
                    "z_top": elev_z(1),
                    "z_bot": SLAB_BOT_Z,
                    "top_srgb": top_c,
                    "side_srgb": side_c,
                    "bevel_xy": 0.026,
                    "bevel_z": 0.018,
                    "shrink": 0.008,
                }
            else:
                base_hex = "#3f524c" if (1.2 < d_center < 2.6) else "#454c54"
                top_c = hex_vary(base_hex, delta=jitter)
                side_c = (0.86, 0.88, 0.92)
                tile_specs[(gx, gy)] = {
                    "z_top": elev_z(0),
                    "z_bot": SLAB_BOT_Z,
                    "top_srgb": top_c,
                    "side_srgb": side_c,
                    "bevel_xy": 0.028,
                    "bevel_z": 0.018,
                    "shrink": 0.008,
                }

    board = build_carved_board_surface(
        "Floor_LatveriaCourtyard",
        W,
        H,
        tile_specs,
        mats["board_pbr"],
        slab_bot_z=SLAB_BOT_Z,
        wall_mat=mats["gothic_stone"],
        wall_uv_scale=1.6,
    )
    return [board]


# ---------------------------------------------------------------------------
# 2. Central 2x2 Gothic Arcane Dais Stairs, Corner Rune Piers & Curb Glyphs
# ---------------------------------------------------------------------------

def build_central_dais_details(mats):
    objs = []
    z0 = elev_z(0)
    z1 = elev_z(1)

    bm_trim = bmesh.new()
    bm_dark = bmesh.new()
    bm_moss = bmesh.new()
    bm_rune = bmesh.new()

    stair_defs = [
        ("Dais_Stair_N",  0.00, +1.19, "-Y"),
        ("Dais_Stair_S",  0.00, -1.19, "+Y"),
        ("Dais_Stair_E", +1.19,  0.00, "-X"),
        ("Dais_Stair_W", -1.19,  0.00, "+X"),
    ]
    for sname, sx, sy, sdir in stair_defs:
        s_objs = build_sculpted_staircase(
            sname, sx, sy, z0, z1, sdir,
            width=1.02, mat=mats["gothic_stone"], steps=5, run=0.38,
            side_curbs=True, curb_mat=mats["gothic_stone"],
        )
        for s_o in s_objs:
            is_curb = "Curb" in s_o.name
            apply_box_uv_and_ao(
                s_o,
                scale=1.55,
                ground_z=z0,
                ao_range=0.30,
                ao_dark=0.18 if not is_curb else 0.28,
                top_lift=0.16 if not is_curb else 0.12,
                tint_srgb=STONE_TRIM_TINT if not is_curb else STONE_WALL_TINT,
            )
        objs.extend(s_objs)

        # Inset glowing emerald rune plaques on stair side-curbs (>= 14mm proud, zero Z-fighting!)
        for side_s in (-1.0, 1.0):
            v_bezel = side_s * 0.592
            v_rune  = side_s * 0.606
            v_top   = side_s * 0.542
            if sdir in ("+Y", "-Y"):
                u_sign = 1.0 if sdir == "+Y" else -1.0
                cy_mid = sy + u_sign * 0.03
                cy_top = sy + u_sign * 0.13
                bm_append_box(bm_dark, (sx + v_bezel, cy_mid, z0 + 0.16), (0.018, 0.16, 0.092))
                bm_append_box(bm_rune, (sx + v_rune,  cy_mid, z0 + 0.16), (0.014, 0.11, 0.056))
                bm_append_box(bm_rune, (sx + v_top,   cy_top, z1 + 0.058), (0.036, 0.064, 0.016))
            else:
                u_sign = 1.0 if sdir == "+X" else -1.0
                cx_mid = sx + u_sign * 0.03
                cx_top = sx + u_sign * 0.13
                bm_append_box(bm_dark, (cx_mid, sy + v_bezel, z0 + 0.16), (0.16, 0.018, 0.092))
                bm_append_box(bm_rune, (cx_mid, sy + v_rune,  z0 + 0.16), (0.11, 0.014, 0.056))
                bm_append_box(bm_rune, (cx_top, sy + v_top,   z1 + 0.058), (0.064, 0.036, 0.016))

    # 4 Beveled Carved Gothic Corner Rune Piers at (+/-0.98, +/-0.98)
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            px = sx * 0.98
            py = sy * 0.98
            bm_append_box(bm_moss, (px, py, z0 + 0.048), (0.36, 0.36, 0.096))
            bm_append_box(bm_dark, (px, py, (z0 + 0.09 + z1 + 0.008) * 0.5), (0.31, 0.31, z1 + 0.008 - (z0 + 0.09)))
            bm_append_box(bm_trim, (px, py, z1 + 0.026), (0.34, 0.34, 0.036), bevel=0.006)
            bm_append_box(bm_dark, (px, py, z1 + 0.051), (0.215, 0.215, 0.014))
            bm_append_box(bm_rune, (px, py, z1 + 0.065), (0.158, 0.158, 0.014))
            bm_append_box(bm_dark, (px, py, z1 + 0.079), (0.076, 0.076, 0.014), rot_deg(0, 0, 45))
            bm_append_box(bm_rune, (px, py, z1 + 0.092), (0.036, 0.036, 0.012))

            bm_append_box(bm_moss, (sx * 0.70, sy * 1.055, z0 + 0.145), (0.24, 0.10, 0.29))
            bm_append_box(bm_moss, (sx * 1.055, sy * 0.70, z0 + 0.145), (0.10, 0.24, 0.29))

    objs.append(bm_to_pbr_obj(bm_trim, "Dais_CornerCaps",  mats["gothic_stone"], scale=1.5, ground_z=z0, tint_srgb=STONE_TRIM_TINT, ao_dark=0.18, top_lift=0.16))
    objs.append(bm_to_pbr_obj(bm_dark, "Dais_CornerPiers", mats["gothic_stone"], scale=1.5, ground_z=z0, tint_srgb=STONE_DARK_TINT, ao_dark=0.38, top_lift=0.06))
    objs.append(bm_to_pbr_obj(bm_moss, "Dais_MossSkirts",  mats["gothic_stone"], scale=1.6, ground_z=z0, tint_srgb=STONE_MOSS_TINT, ao_dark=0.30, top_lift=0.08))
    objs.append(bm_to_emissive_obj(bm_rune, "Dais_EmeraldRunes", mats["emerald_rune"], smooth=False))
    return objs


# ---------------------------------------------------------------------------
# 3. Twin Flanking Gothic Stone Balconies: Fluted Columns, Arches, Balustrades & Stairs
# ---------------------------------------------------------------------------

def build_flanking_balconies(mats):
    objs = []
    z0 = elev_z(0)
    z1 = elev_z(1)

    bm_trim = bmesh.new()
    bm_wall = bmesh.new()
    bm_dark = bmesh.new()
    bm_moss = bmesh.new()

    for s_o in build_sculpted_staircase(
        "Balc_Stair_W", -4.50, -1.19, z0, z1, "+Y",
        width=0.76, mat=mats["gothic_stone"], steps=5, run=0.38,
        side_curbs=True, curb_mat=mats["gothic_stone"],
    ):
        apply_box_uv_and_ao(s_o, scale=1.55, ground_z=z0, tint_srgb=STONE_TRIM_TINT, ao_dark=0.20, top_lift=0.16)
        objs.append(s_o)

    for s_o in build_sculpted_staircase(
        "Balc_Stair_E", +4.50, +1.19, z0, z1, "-Y",
        width=0.76, mat=mats["gothic_stone"], steps=5, run=0.38,
        side_curbs=True, curb_mat=mats["gothic_stone"],
    ):
        apply_box_uv_and_ao(s_o, scale=1.55, ground_z=z0, tint_srgb=STONE_TRIM_TINT, ao_dark=0.20, top_lift=0.16)
        objs.append(s_o)

    def add_balustrade_span(p0, p1, n_balusters):
        v0 = Vector((p0[0], p0[1], 0.0))
        v1 = Vector((p1[0], p1[1], 0.0))
        d = v1 - v0
        span = d.length
        if span < 0.05:
            return
        ang = math.atan2(d.y, d.x)
        rm = Matrix.Rotation(ang, 3, 'Z')
        mid = (v0 + v1) * 0.5

        bm_append_box(bm_wall, (mid.x, mid.y, z1 + 0.022), (span, 0.048, 0.044), rm)
        bm_append_box(bm_trim, (mid.x, mid.y, z1 + 0.222), (span + 0.02, 0.064, 0.048), rm)
        for i in range(n_balusters):
            t = (i + 0.5) / float(n_balusters)
            bp = v0.lerp(v1, t)
            bm_append_cyl(bm_trim, (bp.x, bp.y, z1 + 0.122), 0.019, 0.016, 0.156, segs=6)

    def add_newel_post(px, py):
        bm_append_box(bm_wall, (px, py, z1 + 0.128), (0.074, 0.074, 0.256))
        bm_append_box(bm_trim, (px, py, z1 + 0.270), (0.092, 0.092, 0.032))

    for side in (-1.0, 1.0):
        inner_x = side * 4.022
        outer_x = side * 4.978
        closed_y = +0.978 if side < 0 else -0.978

        # Moss-patinated carved under-cornice frieze cleanly proud (>= 28mm) of slab riser!
        bm_append_box(bm_moss, (side * 4.50, 0.0, z1 - 0.056), (1.052, 2.052, 0.076))
        bm_append_box(bm_dark, (side * 4.50, 0.0, z1 - 0.108), (1.022, 2.022, 0.030))

        # 6 Fluted Gothic Stone Support Columns
        for cy in (-0.92, 0.0, +0.92):
            for col_x in (side * 4.04, side * 4.96):
                bm_append_box(bm_wall, (col_x, cy, z0 + 0.042), (0.152, 0.152, 0.084))
                bm_append_fluted_drum(
                    bm_moss, (col_x, cy, z0 + 0.080), 0.064, 0.056, (z1 - 0.145) - (z0 + 0.080),
                    flutes=6, broken_tilt=0.0,
                )
                bm_append_frustum(bm_trim, (col_x, cy, z1 - 0.152), (0.116, 0.116), (0.164, 0.164), 0.066)

        # Courtyard-facing pointed gothic arch moldings spanning between columns
        arch_x = side * 3.972
        facing = "+X" if side < 0 else "-X"
        for ay in (-0.46, +0.46):
            bm_append_gothic_arch_rib(bm_trim, (arch_x, ay, z0 + 0.02), 0.78, 0.30, 0.040, 0.038, facing_axis=facing, n_arc=2)

        # Carved Stone Balustrades strictly >= 0.445m clear of tile centers!
        add_balustrade_span((inner_x, -0.94), (inner_x, -0.04), 5)
        add_balustrade_span((inner_x, +0.04), (inner_x, +0.94), 5)
        add_balustrade_span((outer_x, -0.94), (outer_x, -0.04), 5)
        add_balustrade_span((outer_x, +0.04), (outer_x, +0.94), 5)
        add_balustrade_span((side * 4.06, closed_y), (side * 4.94, closed_y), 5)

        for ny in (-0.965, 0.0, +0.965):
            add_newel_post(inner_x, ny)
            add_newel_post(outer_x, ny)

    objs.append(bm_to_pbr_obj(bm_trim, "Balcony_StoneTrim", mats["gothic_stone"], scale=1.5, ground_z=z0, tint_srgb=STONE_TRIM_TINT, ao_dark=0.18, top_lift=0.16))
    objs.append(bm_to_pbr_obj(bm_wall, "Balcony_StoneBody", mats["gothic_stone"], scale=1.6, ground_z=z0, tint_srgb=STONE_WALL_TINT, ao_dark=0.30, top_lift=0.08))
    objs.append(bm_to_pbr_obj(bm_dark, "Balcony_StoneDark", mats["gothic_stone"], scale=1.6, ground_z=z0, tint_srgb=STONE_DARK_TINT, ao_dark=0.40, top_lift=0.05))
    objs.append(bm_to_pbr_obj(bm_moss, "Balcony_MossCols",  mats["gothic_stone"], scale=1.4, ground_z=z0, tint_srgb=STONE_MOSS_TINT, ao_dark=0.28, top_lift=0.10))
    return objs


# ---------------------------------------------------------------------------
# 4. Blocking Landmarks: 2 Weathered Bronze-Iron Doom Monarch Statues +
#                        2 Blazing Vivid-Emerald Gothic Cauldron Braziers
# ---------------------------------------------------------------------------

def build_doom_monarch_statues(mats):
    """
    2 Monumental Weathered Bronze-Iron Hooded Doom-Monarch Statues on (3,3) & (8,3):
      - Ornate carved dark gothic stone pedestal (`Doom_GothicStone` + AO)
      - Tall heroic armored king figure (z = 0.440 .. 2.06m) with CRISP value
        separation between weathered oxidized pewter-bronze plate armor (`#687670`),
        verdigris-forest hooded stone cloak (`#335742`), jagged 7-spike royal iron
        crown, and gleaming forged vertical two-handed broadsword (`#7f8c92`)!
    """
    objs = []
    z0 = elev_z(0)

    bm_st_trim = bmesh.new()
    bm_st_wall = bmesh.new()
    bm_st_dark = bmesh.new()
    bm_st_moss = bmesh.new()
    bm_armor   = bmesh.new()
    bm_blade   = bmesh.new()
    bm_cloak   = bmesh.new()
    bm_iron    = bmesh.new()
    bm_bronze  = bmesh.new()

    for idx, (gx, gy) in enumerate(STATUE_TILES):
        bx, by = tile_xy(gx, gy, W, H)
        yaw_deg = -132.0 if bx < 0 else +132.0
        rm = rot_deg(0.0, 0.0, yaw_deg)

        # ---- A. Carved Gothic Stone Pedestal (z = z0 .. 0.440) ----
        bm_append_box(bm_st_wall, (bx, by, z0 + 0.044), (0.84, 0.84, 0.088), bevel=0.008)
        bm_append_frustum(bm_st_moss, (bx, by, z0 + 0.084), (0.78, 0.78), (0.68, 0.68), 0.056)
        bm_append_box(bm_st_wall, (bx, by, z0 + 0.252), (0.60, 0.60, 0.228))
        for sx in (-1.0, 1.0):
            for sy in (-1.0, 1.0):
                bm_append_cyl(bm_st_trim, (bx + sx * 0.295, by + sy * 0.295, z0 + 0.252), 0.036, 0.034, 0.230, segs=6)
        for fax, fdx, fdy in (("+Y", 0.0, 0.308), ("-Y", 0.0, -0.308), ("+X", 0.308, 0.0), ("-X", -0.308, 0.0)):
            sx_p = 0.42 if fax in ("+Y", "-Y") else 0.018
            sy_p = 0.018 if fax in ("+Y", "-Y") else 0.42
            bm_append_box(bm_st_dark, (bx + fdx, by + fdy, z0 + 0.248), (sx_p, sy_p, 0.175))
            bm_append_gothic_arch_rib(bm_st_trim, (bx + fdx * 1.08, by + fdy * 1.08, z0 + 0.158), 0.36, 0.178, 0.026, 0.026, facing_axis=fax, n_arc=2)
        bm_append_frustum(bm_st_trim, (bx, by, z0 + 0.364), (0.62, 0.62), (0.76, 0.76), 0.044)
        bm_append_box(bm_st_trim, (bx, by, z0 + 0.428), (0.78, 0.78, 0.040), bevel=0.008)

        z_ped = z0 + 0.448
        org = Vector((bx, by, z_ped))

        def wpt(lx, ly, lz):
            return org + rm @ Vector((lx, ly, lz))

        # ---- B. Armored Sabatons, Tapered Greaves & Angular Knee Poleyns ----
        for sx in (-1.0, 1.0):
            bm_append_box(bm_armor, wpt(sx * 0.118, 0.052, 0.044), (0.112, 0.210, 0.088), rm, bevel=0.008)
            bm_append_frustum(bm_armor, wpt(sx * 0.118, 0.152, 0.006), (0.098, 0.082), (0.068, 0.056), 0.064, rm)
            bm_append_cyl(bm_armor, wpt(sx * 0.115, 0.010, 0.265), 0.066, 0.078, 0.38, rm, segs=8)
            bm_append_frustum(bm_armor, wpt(sx * 0.115, 0.062, 0.410), (0.082, 0.064), (0.096, 0.072), 0.090, rm)
            bm_append_cyl(bm_armor, wpt(sx * 0.115, 0.000, 0.600), 0.080, 0.092, 0.26, rm, segs=8)

        # ---- C. Regal Floor-Length Weathered Verdigris-Forest Cloak & Tabard ----
        cloak_rings = [
            (0.0, -0.095, 0.01, 0.34, 0.21, 0.0),
            (0.0, -0.092, 0.34, 0.31, 0.19, 0.0),
            (0.0, -0.080, 0.68, 0.28, 0.17, 0.0),
            (0.0, -0.058, 0.98, 0.29, 0.17, 0.0),
            (0.0, -0.036, 1.20, 0.32, 0.17, 0.0),
        ]
        bm_append_loft(bm_cloak, cloak_rings, rot_mat3=rm, offset=org, segs=12, fold_amp=0.14, fold_freq=6)
        bm_append_frustum(bm_cloak, wpt(0.0, 0.068, 0.16), (0.18, 0.044), (0.21, 0.052), 0.56, rm)
        bm_append_box(bm_cloak, wpt(0.0, 0.015, 0.75), (0.31, 0.22, 0.16), rm)
        bm_append_frustum(bm_cloak, wpt(0.0, -0.018, 1.09), (0.49, 0.28), (0.30, 0.22), 0.15, rm)

        # ---- D. Gothic Plate Cuirass, Tassets, Broad Layered Pauldrons & Gauntlets ----
        bm_append_frustum(bm_armor, wpt(0.0, 0.020, 0.79), (0.30, 0.20), (0.44, 0.25), 0.38, rm, bevel=0.014)
        bm_append_frustum(bm_armor, wpt(0.0, 0.148, 0.81), (0.096, 0.044), (0.148, 0.058), 0.34, rm)
        bm_append_cyl(bm_armor, wpt(0.0, 0.020, 1.19), 0.154, 0.122, 0.084, rm, segs=8)
        bm_append_box(bm_iron, wpt(0.0, 0.020, 0.745), (0.34, 0.24, 0.066), rm)
        bm_append_box(bm_bronze, wpt(0.0, 0.154, 0.745), (0.072, 0.024, 0.068), rm)
        for sx in (-1.0, 1.0):
            bm_append_box(bm_armor, wpt(sx * 0.165, 0.036, 0.645), (0.118, 0.168, 0.180), rm @ rot_deg(0, sx * -10, 0))
            bm_append_cyl(bm_bronze, wpt(sx * 0.144, 0.150, 1.125), 0.042, 0.038, 0.022, rm @ rot_deg(80, 0, sx * -18), segs=6)
        bm_append_box(bm_bronze, wpt(0.0, 0.152, 1.116), (0.22, 0.018, 0.020), rm)

        for sx in (-1.0, 1.0):
            # Sculpted multi-tier gothic pauldrons catching bright rim highlights!
            bm_append_frustum(bm_armor, wpt(sx * 0.272, 0.00, 1.055), (0.180, 0.210), (0.138, 0.158), 0.132, rm @ rot_deg(0, sx * 16, 0), bevel=0.012)
            bm_append_box(bm_bronze, wpt(sx * 0.288, 0.00, 1.042), (0.168, 0.198, 0.020), rm @ rot_deg(0, sx * 14, 0))
            bm_append_frustum(bm_armor, wpt(sx * 0.282, 0.00, 0.955), (0.148, 0.178), (0.170, 0.196), 0.090, rm @ rot_deg(0, sx * 12, 0))
            bm_append_cyl(bm_armor, wpt(sx * 0.252, 0.052, 0.910), 0.066, 0.074, 0.23, rm @ rot_deg(-18, sx * -10, 0), segs=8)
            bm_append_box(bm_armor, wpt(sx * 0.222, 0.106, 0.805), (0.098, 0.102, 0.096), rm @ rot_deg(0, sx * 12, 0))
            bm_append_cyl(bm_armor, wpt(sx * 0.138, 0.182, 0.855), 0.056, 0.064, 0.23, rm @ rot_deg(74, 0, sx * 52), segs=8)
            bm_append_box(bm_armor, wpt(sx * 0.038, 0.240, 0.912 + (0.026 if sx > 0 else -0.026)), (0.086, 0.094, 0.070), rm)

        # ---- E. Deep Pointed Gothic Hood, Angular Doom Faceplate & Jagged 7-Spike Crown ----
        hood_rings = [
            (0.0,  0.00, 1.20, 0.176, 0.172, 0.0),
            (0.0, -0.02, 1.29, 0.152, 0.166, 0.0),
            (0.0, -0.03, 1.37, 0.138, 0.156, 0.0),
            (0.0, -0.06, 1.43, 0.096, 0.116, -14.0),
            (0.0, -0.11, 1.47, 0.032, 0.042, -26.0),
        ]
        bm_append_loft(bm_cloak, hood_rings, rot_mat3=rm, offset=org, segs=10, fold_amp=0.06, fold_freq=4)
        bm_append_frustum(bm_cloak, wpt(0.0, 0.062, 1.36), (0.208, 0.126), (0.124, 0.082), 0.070, rm @ rot_deg(-12, 0, 0))
        bm_append_sphere(bm_iron, wpt(0.0, 0.048, 1.318), (0.098, 0.098, 0.110), rm, u_segs=8, v_segs=5)
        bm_append_frustum(bm_blade, wpt(0.0, 0.108, 1.235), (0.094, 0.072), (0.126, 0.084), 0.166, rm)
        bm_append_box(bm_blade, wpt(0.0, 0.148, 1.365), (0.134, 0.054, 0.032), rm @ rot_deg(-12, 0, 0))
        for sx in (-1.0, 1.0):
            bm_append_box(bm_iron, wpt(sx * 0.036, 0.166, 1.336), (0.038, 0.020, 0.016), rm @ rot_deg(0, 0, sx * -12))
        bm_append_box(bm_iron, wpt(0.0, 0.164, 1.274), (0.068, 0.020, 0.046), rm)
        for vx in (-0.020, 0.0, +0.020):
            bm_append_box(bm_blade, wpt(vx, 0.178, 1.274), (0.011, 0.014, 0.042), rm)

        # Jagged 7-Spike Royal Iron Crown seated regally atop the hood!
        bm_append_cyl(bm_blade,  wpt(0.0, 0.012, 1.422), 0.126, 0.142, 0.050, rm, segs=10)
        bm_append_cyl(bm_bronze, wpt(0.0, 0.012, 1.398), 0.134, 0.134, 0.018, rm, segs=10)
        for sp_i in range(7):
            ang = sp_i * (2.0 * math.pi / 7.0) + math.pi * 0.5
            sx_c = math.cos(ang) * 0.130
            sy_c = 0.012 + math.sin(ang) * 0.130
            sp_h = 0.175 if sp_i == 0 else (0.140 if sp_i in (1, 6) else 0.112)
            tilt_out = Matrix.Rotation(ang, 3, 'Z') @ rot_deg(0, 16, 0)
            bm_append_cyl(
                bm_blade,
                wpt(sx_c * 1.04, sy_c + math.sin(ang) * 0.010, 1.444 + sp_h * 0.44),
                0.024, 0.004, sp_h, rm @ tilt_out, segs=4,
            )

        # ---- F. Gleaming Massive Vertical Two-Handed Broadsword Planted Point-Down ----
        sw_y = 0.240
        bm_append_frustum(bm_blade, wpt(0.0, sw_y, 0.00), (0.024, 0.018), (0.104, 0.036), 0.79, rm)
        bm_append_box(bm_iron, wpt(0.0, sw_y + 0.024, 0.46), (0.024, 0.014, 0.52), rm)
        bm_append_box(bm_bronze, wpt(0.0, sw_y, 0.794), (0.355, 0.052, 0.046), rm)
        for sx in (-1.0, 1.0):
            bm_append_box(bm_bronze, wpt(sx * 0.174, sw_y, 0.822), (0.038, 0.050, 0.066), rm @ rot_deg(0, sx * -22, 0))
        bm_append_cyl(bm_iron, wpt(0.0, sw_y, 0.900), 0.026, 0.026, 0.190, rm, segs=6)
        bm_append_sphere(bm_bronze, wpt(0.0, sw_y, 1.008), (0.050, 0.050, 0.048), rm, u_segs=7, v_segs=4)

    objs.append(bm_to_pbr_obj(bm_st_trim, "Statues_PedestalTrim", mats["gothic_stone"], scale=1.4, ground_z=z0, tint_srgb=STONE_TRIM_TINT, ao_dark=0.18, top_lift=0.16))
    objs.append(bm_to_pbr_obj(bm_st_wall, "Statues_PedestalBody", mats["gothic_stone"], scale=1.5, ground_z=z0, tint_srgb=STONE_WALL_TINT, ao_dark=0.30, top_lift=0.08))
    objs.append(bm_to_pbr_obj(bm_st_dark, "Statues_PedestalDark", mats["gothic_stone"], scale=1.5, ground_z=z0, tint_srgb=STONE_DARK_TINT, ao_dark=0.40, top_lift=0.05))
    objs.append(bm_to_pbr_obj(bm_st_moss, "Statues_PedestalMoss", mats["gothic_stone"], scale=1.5, ground_z=z0, tint_srgb=STONE_MOSS_TINT, ao_dark=0.28, top_lift=0.08))
    objs.append(bm_to_vcol_obj(bm_armor,  "Statues_BronzeArmor",  mats["bronze_armor"], "#687670", ground_z=z0 + 0.44, ao_range=0.42, ao_dark=0.28, top_lift=0.18, smooth=True))
    objs.append(bm_to_vcol_obj(bm_blade,  "Statues_SwordSteel",   mats["sword_steel"],  "#829096", ground_z=z0 + 0.44, ao_range=0.35, ao_dark=0.22, top_lift=0.18, smooth=False))
    objs.append(bm_to_vcol_obj(bm_cloak,  "Statues_HoodedCloak",  mats["doom_cloak"],   "#335742", ground_z=z0 + 0.44, ao_range=0.48, ao_dark=0.32, top_lift=0.14, smooth=True))
    objs.append(bm_to_vcol_obj(bm_iron,   "Statues_WroughtIron",  mats["wrought_iron"], "#2a3038", ground_z=z0 + 0.44, ao_range=0.32, ao_dark=0.28, top_lift=0.10, smooth=False))
    objs.append(bm_to_vcol_obj(bm_bronze, "Statues_BronzeTrim",   mats["bronze_trim"],  "#8c7a52", ground_z=z0 + 0.44, ao_range=0.32, ao_dark=0.24, top_lift=0.16, smooth=False))
    return objs


def build_emerald_cauldron_braziers(mats):
    """
    2 Monumental Gothic Stone-and-Iron Cauldron Braziers on (3,6) & (8,6) with
    tall, graceful, multi-layered swirling PURE VIVID EMERALD GREEN fire!
    """
    objs = []
    z0 = elev_z(0)

    bm_st_trim = bmesh.new()
    bm_st_wall = bmesh.new()
    bm_st_dark = bmesh.new()
    bm_st_moss = bmesh.new()
    bm_iron    = bmesh.new()
    bm_rune    = bmesh.new()
    bm_outer   = bmesh.new()
    bm_core    = bmesh.new()

    for idx, (gx, gy) in enumerate(BRAZIER_TILES):
        bx, by = tile_xy(gx, gy, W, H)

        # ---- A. Carved Gothic Square Stone Pedestal (z0 .. z0+0.71) ----
        bm_append_box(bm_st_wall, (bx, by, z0 + 0.044), (0.76, 0.76, 0.088), bevel=0.008)
        bm_append_frustum(bm_st_moss, (bx, by, z0 + 0.084), (0.68, 0.68), (0.56, 0.56), 0.075)
        bm_append_box(bm_st_wall, (bx, by, z0 + 0.368), (0.48, 0.48, 0.422))

        for sx in (-1.0, 1.0):
            for sy in (-1.0, 1.0):
                bm_append_cyl(bm_st_trim, (bx + sx * 0.236, by + sy * 0.236, z0 + 0.368), 0.036, 0.034, 0.422, segs=6)
        for fax, fdx, fdy in (("+Y", 0.0, 0.248), ("-Y", 0.0, -0.248), ("+X", 0.248, 0.0), ("-X", -0.248, 0.0)):
            sx_p = 0.32 if fax in ("+Y", "-Y") else 0.018
            sy_p = 0.018 if fax in ("+Y", "-Y") else 0.32
            bm_append_box(bm_st_dark, (bx + fdx, by + fdy, z0 + 0.362), (sx_p, sy_p, 0.310))
            bm_append_gothic_arch_rib(bm_st_trim, (bx + fdx * 1.10, by + fdy * 1.10, z0 + 0.212), 0.28, 0.30, 0.024, 0.024, facing_axis=fax, n_arc=2)
            rx_s = 0.068 if fax in ("+Y", "-Y") else 0.014
            ry_s = 0.014 if fax in ("+Y", "-Y") else 0.068
            bm_append_box(bm_rune, (bx + fdx * 1.10, by + fdy * 1.10, z0 + 0.352), (rx_s, ry_s, 0.088))

        bm_append_frustum(bm_st_moss, (bx, by, z0 + 0.576), (0.50, 0.50), (0.64, 0.64), 0.068)
        bm_append_box(bm_st_trim, (bx, by, z0 + 0.676), (0.68, 0.68, 0.066), bevel=0.008)

        # ---- B. Clawed Forged Wrought-Iron Gothic Cauldron Bowl ----
        z_bowl = z0 + 0.705
        bm_append_cyl(bm_iron, (bx, by, z_bowl + 0.038), 0.255, 0.195, 0.076, segs=10)
        bm_append_cyl(bm_iron, (bx, by, z_bowl + 0.174), 0.188, 0.382, 0.224, segs=10)
        bm_append_cyl(bm_iron, (bx, by, z_bowl + 0.296), 0.402, 0.416, 0.052, segs=10)
        for fi in range(8):
            ang = fi * math.pi / 4.0 + (math.pi / 8.0 if idx == 1 else 0.0)
            rm_f = Matrix.Rotation(ang, 3, 'Z')
            rib_pos = Vector((bx, by, z_bowl + 0.190)) + rm_f @ Vector((0.312, 0.0, 0.0))
            bm_append_box(bm_iron, rib_pos, (0.044, 0.044, 0.275), rm_f @ rot_deg(0, -34, 0))
            pr_pos = Vector((bx, by, z_bowl + 0.368)) + rm_f @ Vector((0.398, 0.0, 0.0))
            bm_append_frustum(
                bm_iron,
                pr_pos - Vector((0.0, 0.0, 0.055)),
                (0.048, 0.048),
                (0.010, 0.012),
                0.175,
                rm_f @ rot_deg(0, 12, 0),
            )

        # Emerald ember bed inside the cauldron
        bm_append_sphere(bm_outer, (bx, by, z_bowl + 0.276), (0.285, 0.285, 0.072), u_segs=8, v_segs=4)

        # ---- C. Tall, Graceful Swirling Gothic Vivid-Emerald Fire Spire (z0+0.98 .. z0+1.82) ----
        zf = z_bowl + 0.270
        spin = 0.42 if idx == 0 else -0.42
        org_f = Vector((bx, by, zf))

        # 1. Outer Ring of 6 Sleek Swirling Deep-Emerald Flame Petals curling inward & upward (1.35)
        for ti in range(6):
            ta = ti * math.pi / 3.0 + spin
            swirl = 1.0 if idx == 0 else -1.0
            ca0, sa0 = math.cos(ta), math.sin(ta)
            ca1, sa1 = math.cos(ta + swirl * 0.28), math.sin(ta + swirl * 0.28)
            ca2, sa2 = math.cos(ta + swirl * 0.65), math.sin(ta + swirl * 0.65)
            ca3, sa3 = math.cos(ta + swirl * 0.95), math.sin(ta + swirl * 0.95)
            th = 0.62 if (ti % 2 == 0) else 0.46
            bm_append_flame_tongue(bm_outer, [
                (ca0 * 0.15, sa0 * 0.15, 0.00, 0.088),
                (ca1 * 0.21, sa1 * 0.21, th * 0.32, 0.068),
                (ca2 * 0.14, sa2 * 0.14, th * 0.68, 0.034),
                (ca3 * 0.05, sa3 * 0.05, th, 0.006),
            ], segs=5, offset=org_f, flat_ratio=0.72)

        # 2. Towering Sinuous Outer Emerald Main Spire rising gracefully to +0.82m above rim!
        bm_append_flame_tongue(bm_outer, [
            (0.00, 0.00, 0.02, 0.165),
            (0.045, 0.028, 0.24, 0.118),
            (-0.048, 0.036, 0.48, 0.064),
            (0.024, -0.020, 0.68, 0.026),
            (-0.006, 0.010, 0.82, 0.006),
        ], segs=5, rot_mat3=Matrix.Rotation(spin, 3, 'Z'), offset=org_f, flat_ratio=0.80)

        # 3. Inner Vivid Spring-Emerald Fire Core Spire + 3 Inner Leaping Tongues (1.65)
        bm_append_flame_tongue(bm_core, [
            (0.00, 0.00, 0.01, 0.118),
            (-0.028, 0.022, 0.20, 0.082),
            (0.030, -0.020, 0.40, 0.042),
            (-0.010, 0.008, 0.58, 0.006),
        ], segs=5, rot_mat3=Matrix.Rotation(spin, 3, 'Z'), offset=org_f, flat_ratio=0.78)
        for ci in range(3):
            ca = ci * 2.0 * math.pi / 3.0 + spin + 0.4
            bm_append_flame_tongue(bm_core, [
                (math.cos(ca) * 0.095, math.sin(ca) * 0.095, 0.01, 0.068),
                (math.cos(ca + 0.30) * 0.075, math.sin(ca + 0.30) * 0.075, 0.21, 0.040),
                (math.cos(ca + 0.58) * 0.025, math.sin(ca + 0.58) * 0.025, 0.39, 0.006),
            ], segs=4, offset=org_f, flat_ratio=0.74)

        # 4. 3 Floating Sculpted Emerald Ember Sparks above the flames!
        for sp_i, (sx_e, sy_e, sz_e, sr_e) in enumerate([
            (0.10, -0.07, 0.70, 0.019),
            (-0.11, 0.08, 0.62, 0.017),
            (0.03, 0.09, 0.85, 0.015),
        ]):
            bm_append_sphere(
                bm_core if sp_i == 2 else bm_outer,
                org_f + Matrix.Rotation(spin, 3, 'Z') @ Vector((sx_e, sy_e, sz_e)),
                (sr_e, sr_e, sr_e * 1.75),
                u_segs=5, v_segs=3,
            )

    objs.append(bm_to_pbr_obj(bm_st_trim, "Braziers_PedestalTrim", mats["gothic_stone"], scale=1.4, ground_z=z0, tint_srgb=STONE_TRIM_TINT, ao_dark=0.18, top_lift=0.16))
    objs.append(bm_to_pbr_obj(bm_st_wall, "Braziers_PedestalBody", mats["gothic_stone"], scale=1.5, ground_z=z0, tint_srgb=STONE_WALL_TINT, ao_dark=0.30, top_lift=0.08))
    objs.append(bm_to_pbr_obj(bm_st_dark, "Braziers_PedestalDark", mats["gothic_stone"], scale=1.5, ground_z=z0, tint_srgb=STONE_DARK_TINT, ao_dark=0.40, top_lift=0.05))
    objs.append(bm_to_pbr_obj(bm_st_moss, "Braziers_PedestalMoss", mats["gothic_stone"], scale=1.5, ground_z=z0, tint_srgb=STONE_MOSS_TINT, ao_dark=0.28, top_lift=0.08))
    objs.append(bm_to_vcol_obj(bm_iron,   "Braziers_IronBowl",     mats["wrought_iron"], "#343c46", ground_z=z0 + 0.70, ao_range=0.34, ao_dark=0.28, top_lift=0.14, smooth=False))
    objs.append(bm_to_emissive_obj(bm_rune,  "Braziers_PedestalRune", mats["emerald_rune"], smooth=False))
    objs.append(bm_to_emissive_obj(bm_outer, "Braziers_FlameOuter",   mats["emerald_outer"], smooth=True))
    objs.append(bm_to_emissive_obj(bm_core,  "Braziers_FlameCore",    mats["emerald_core"], smooth=True))
    return objs


# ---------------------------------------------------------------------------
# 5. Outer Carved Gothic Blind-Arcade Plinth, Stepped Crumbling Castle Walls,
#    Gothic Balcony Doorway Portals, Pleated Latverian Banners & Sconces
# ---------------------------------------------------------------------------

def build_castle_rim_walls_and_decor(mats):
    objs = []
    hw = W * 0.5  # 6.0
    hh = H * 0.5  # 5.0

    bm_wall    = bmesh.new()
    bm_trim    = bmesh.new()
    bm_dark    = bmesh.new()
    bm_moss    = bmesh.new()
    bm_door_wd = bmesh.new()
    bm_iron    = bmesh.new()
    bm_green   = bmesh.new()
    bm_gold    = bmesh.new()
    bm_em_out  = bmesh.new()
    bm_em_core = bmesh.new()
    bm_am_out  = bmesh.new()
    bm_am_core = bmesh.new()

    # ---- A. Solid Recessed Under-Tray (z = -0.380 .. -0.042) ----
    bm_append_box(bm_dark, (0.0, 0.0, (SLAB_BOT_Z - 0.042) * 0.5), (W + 1.12, H + 1.12, (-0.042) - SLAB_BOT_Z))

    # ---- B. 4-Sided Carved Gothic Blind-Arcade Stone Plinth (z = -0.380 .. +0.062) ----
    bm_append_box(bm_moss, (0.0, -(hh + 0.43), -0.346), (W + 1.46, 0.58, 0.068))
    bm_append_box(bm_moss, (0.0, +(hh + 0.43), -0.346), (W + 1.46, 0.58, 0.068))
    bm_append_box(bm_moss, (-(hw + 0.43), 0.0, -0.346), (0.58, H + 0.28, 0.068))
    bm_append_box(bm_moss, (+(hw + 0.43), 0.0, -0.346), (0.58, H + 0.28, 0.068))

    bm_append_box(bm_wall, (0.0, -(hh + 0.35), -0.148), (W + 1.12, 0.42, 0.328))
    bm_append_box(bm_wall, (0.0, +(hh + 0.35), -0.148), (W + 1.12, 0.42, 0.328))
    bm_append_box(bm_wall, (-(hw + 0.35), 0.0, -0.148), (0.42, H + 0.28, 0.328))
    bm_append_box(bm_wall, (+(hw + 0.35), 0.0, -0.148), (0.42, H + 0.28, 0.328))

    bm_append_box(bm_trim, (0.0, -(hh + 0.415), 0.039), (W + 1.38, 0.55, 0.046))
    bm_append_box(bm_trim, (0.0, +(hh + 0.415), 0.039), (W + 1.38, 0.55, 0.046))
    bm_append_box(bm_trim, (-(hw + 0.415), 0.0, 0.039), (0.55, H + 0.26, 0.046))
    bm_append_box(bm_trim, (+(hw + 0.415), 0.0, 0.039), (0.55, H + 0.26, 0.046))

    # Deep-relief Gothic Pointed-Arch Blind Arcade + crisp Y-tracery mullions on ALL 4 sides!
    arch_z0 = -0.308
    arch_h = 0.300
    for sy_s, fax in ((-1.0, "-Y"), (+1.0, "+Y")):
        y_niche = sy_s * (hh + 0.578)
        y_trac  = sy_s * (hh + 0.606)
        y_arch  = sy_s * (hh + 0.632)
        y_pier  = sy_s * (hh + 0.638)
        for i in range(W):
            ax = -hw + 0.5 + i
            bm_append_box(bm_dark, (ax, y_niche, arch_z0 + 0.145), (0.78, 0.036, 0.275))
            # Crisp Gothic Y-Tracery inside each lancet niche (1 stem + 2 flared Y-cusp arms)
            bm_append_box(bm_wall, (ax, y_trac, arch_z0 + 0.092), (0.036, 0.024, 0.184))
            bm_append_box(bm_wall, (ax - 0.105, y_trac, arch_z0 + 0.205), (0.21, 0.024, 0.028), rot_deg(0, -34, 0))
            bm_append_box(bm_wall, (ax + 0.105, y_trac, arch_z0 + 0.205), (0.21, 0.024, 0.028), rot_deg(0, +34, 0))
            # Watertight sculpted pointed gothic lancet arch rib!
            bm_append_gothic_arch_rib(bm_trim, (ax, y_arch, arch_z0), 0.74, arch_h, 0.048, 0.048, facing_axis=fax, n_arc=2)
        for i in range(W + 1):
            px = -hw + i
            if abs(px) in (2.0, 6.0):
                continue
            bm_append_box(bm_trim, (px, y_pier, arch_z0 + 0.160), (0.094, 0.056, 0.324))
        for bx_p in (-2.0, +2.0):
            bm_append_box(bm_wall, (bx_p, sy_s * (hh + 0.650), -0.150), (0.28, 0.15, 0.440))
            bm_append_box(bm_trim, (bx_p, sy_s * (hh + 0.662), +0.044), (0.33, 0.18, 0.052))
            bm_append_box(bm_moss, (bx_p, sy_s * (hh + 0.665), -0.342), (0.34, 0.19, 0.074))

    for sx_s, fax in ((-1.0, "-X"), (+1.0, "+X")):
        x_niche = sx_s * (hw + 0.578)
        x_trac  = sx_s * (hw + 0.606)
        x_arch  = sx_s * (hw + 0.632)
        x_pier  = sx_s * (hw + 0.638)
        for j in range(H):
            ay = -hh + 0.5 + j
            bm_append_box(bm_dark, (x_niche, ay, arch_z0 + 0.145), (0.036, 0.78, 0.275))
            bm_append_box(bm_wall, (x_trac, ay, arch_z0 + 0.092), (0.024, 0.036, 0.184))
            bm_append_box(bm_wall, (x_trac, ay - 0.105, arch_z0 + 0.205), (0.024, 0.21, 0.028), rot_deg(+34, 0, 0))
            bm_append_box(bm_wall, (x_trac, ay + 0.105, arch_z0 + 0.205), (0.024, 0.21, 0.028), rot_deg(-34, 0, 0))
            bm_append_gothic_arch_rib(bm_trim, (x_arch, ay, arch_z0), 0.74, arch_h, 0.048, 0.048, facing_axis=fax, n_arc=2)
        for j in range(H + 1):
            py = -hh + j
            if abs(py) in (2.0, 5.0):
                continue
            bm_append_box(bm_trim, (x_pier, py, arch_z0 + 0.160), (0.056, 0.094, 0.324))
        for by_p in (-2.0, +2.0):
            bm_append_box(bm_wall, (sx_s * (hw + 0.650), by_p, -0.150), (0.15, 0.28, 0.440))
            bm_append_box(bm_trim, (sx_s * (hw + 0.662), by_p, +0.044), (0.18, 0.33, 0.052))
            bm_append_box(bm_moss, (sx_s * (hw + 0.665), by_p, -0.342), (0.19, 0.34, 0.074))

    # 4 Heavy Corner Stone Buttress Plinth Pilasters
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            cx = sx * (hw + 0.42)
            cy = sy * (hh + 0.42)
            bm_append_box(bm_wall, (cx, cy, -0.155), (0.64, 0.64, 0.450), bevel=0.010)
            bm_append_box(bm_moss, (cx, cy, -0.342), (0.70, 0.70, 0.076))
            bm_append_box(bm_trim, (cx, cy, +0.046), (0.69, 0.69, 0.054))

    # ---- C. Low Open South Front Ruined Parapet (STRICTLY z <= 0.138m across ALL by < -5.00!) ----
    south_segments = [
        (-5.98, -4.60, 0.124),
        (-4.60, -3.20, 0.112),
        (-3.20, -2.05, 0.094),
        (+2.05, +3.20, 0.094),
        (+3.20, +4.60, 0.112),
        (+4.60, +5.98, 0.124),
    ]
    for x0, x1, zt in south_segments:
        h_seg = zt - 0.060
        bm_append_box(bm_wall, ((x0 + x1) * 0.5, -(hh + 0.39), 0.060 + h_seg * 0.5), (x1 - x0 - 0.02, 0.42, h_seg))
        bm_append_box(bm_trim, ((x0 + x1) * 0.5, -(hh + 0.39), zt - 0.006), (x1 - x0, 0.46, 0.018))
    for sx_s in (-1.0, 1.0):
        for mx, mz in ((5.55, 0.137), (4.85, 0.135), (4.10, 0.129), (3.42, 0.120), (2.70, 0.108)):
            bm_append_box(bm_trim, (sx_s * mx, -(hh + 0.39), (0.094 + mz) * 0.5), (0.36, 0.44, mz - 0.094))
        bm_append_box(bm_moss, (sx_s * 2.08, -(hh + 0.39), 0.088), (0.24, 0.34, 0.048), rot_deg(0, 0, sx_s * 14))
        bm_append_box(bm_trim, (sx_s * 1.80, -(hh + 0.38), 0.076), (0.18, 0.24, 0.028), rot_deg(0, 0, -sx_s * 9))
    for sx in (-1.0, 1.0):
        bm_append_box(bm_wall, (sx * (hw + 0.42), -(hh + 0.42), 0.098), (0.62, 0.62, 0.064))
        bm_append_box(bm_trim, (sx * (hw + 0.42), -(hh + 0.42), 0.128), (0.66, 0.66, 0.018))

    # ---- D. NW & NE Corner Castle Bastion Towers (z = 0.06 .. 1.32m) ----
    for sx in (-1.0, 1.0):
        cx = sx * (hw + 0.42)
        cy = +(hh + 0.42)
        bm_append_box(bm_wall, (cx, cy, 0.64), (0.66, 0.66, 1.16))
        bm_append_box(bm_moss, (cx, cy, 0.74), (0.70, 0.70, 0.058))
        bm_append_box(bm_trim, (cx, cy, 1.21), (0.72, 0.72, 0.068), bevel=0.008)
        for mx in (-0.215, 0.215):
            for my in (-0.215, 0.215):
                mh = 0.098 if (mx * sx > 0 or my > 0) else 0.076
                bm_append_box(bm_trim, (cx + mx, cy + my, 1.244 + mh * 0.5), (0.22, 0.22, mh))

    # ---- E. North Stepped Crumbling Crenellated Castle Wall (Open Center Breach!) ----
    north_wall_y = +(hh + 0.39)
    north_wall_t = 0.42
    north_half_courses = [
        (-6.04, -4.80, 1.12, True),
        (-4.80, -3.10, 1.02, True),
        (-3.10, -2.56, 0.86, False),
        (-2.56, -2.10, 0.68, False),
        (-2.10, -1.70, 0.50, False),
        (-1.70, -1.36, 0.32, False),
        (-1.36, -1.08, 0.18, False),
    ]
    for side_s in (-1.0, 1.0):
        for x0_raw, x1_raw, zt, merlons in north_half_courses:
            xa = x0_raw if side_s < 0 else -x1_raw
            xb = x1_raw if side_s < 0 else -x0_raw
            xm = (xa + xb) * 0.5
            wl = abs(xb - xa)
            wh = zt - 0.060
            bm_append_box(bm_wall, (xm, north_wall_y, 0.060 + wh * 0.5), (wl - 0.012, north_wall_t, wh))
            bm_append_box(bm_trim, (xm, north_wall_y, zt + 0.018), (wl + 0.012, north_wall_t + 0.044, 0.038))
            if merlons:
                n_m = max(1, int(wl // 0.60))
                for mi in range(n_m):
                    mx = xa + (mi + 0.5) * (wl / n_m)
                    bm_append_box(bm_wall, (mx, north_wall_y, zt + 0.098), (0.36, north_wall_t + 0.016, 0.128))
                    bm_append_box(bm_trim, (mx, north_wall_y, zt + 0.172), (0.40, north_wall_t + 0.048, 0.028))
        bm_append_box(bm_trim, (side_s * 4.95, north_wall_y - 0.21, 0.54), (0.22, 0.08, 0.96))
        bm_append_box(bm_trim, (side_s * 3.08, north_wall_y - 0.21, 0.44), (0.20, 0.07, 0.76))
        bm_append_box(bm_moss, (side_s * 2.34, north_wall_y - 0.04, 0.73), (0.26, 0.22, 0.085), rot_deg(4, side_s * -10, side_s * 8))
        bm_append_box(bm_moss, (side_s * 1.46, north_wall_y - 0.13, 0.15), (0.28, 0.18, 0.16), rot_deg(0, 0, side_s * 14))

    bm_append_box(bm_trim, (0.0, north_wall_y, 0.082), (2.14, 0.42, 0.044))

    # ---- F. West & East Stepped Crumbling Castle Walls + Tall Balcony Gothic Doorway Portals ----
    side_courses = [
        (-4.96, -4.40, 0.28, False),
        (-4.40, -3.72, 0.52, False),
        (-3.72, -2.92, 0.78, True),
        (-2.92, -1.08, 1.02, True),
        (-1.08, +1.08, 1.40, True),   # Commanding gothic arched doorway gable rising clearly above balcony!
        (+1.08, +3.10, 1.06, True),
        (+3.10, +5.04, 1.14, True),
    ]
    for sx in (-1.0, 1.0):
        wx = sx * (hw + 0.41)
        wt = 0.42
        for y0, y1, zt, merlons in side_courses:
            ym = (y0 + y1) * 0.5
            wl = y1 - y0
            wh = zt - 0.060
            bm_append_box(bm_wall, (wx, ym, 0.060 + wh * 0.5), (wt, wl - 0.012, wh))
            bm_append_box(bm_trim, (wx, ym, zt + 0.018), (wt + 0.044, wl + 0.012, 0.038))
            if merlons:
                n_m = max(1, int(wl // 0.70))
                for mi in range(n_m):
                    my = y0 + (mi + 0.5) * (wl / n_m)
                    bm_append_box(bm_wall, (wx, my, zt + 0.098), (wt + 0.016, 0.36, 0.128))
                    bm_append_box(bm_trim, (wx, my, zt + 0.172), (wt + 0.048, 0.40, 0.028))

        for by_pi, ph in ((-3.00, 0.70), (+3.12, 0.98)):
            bm_append_box(bm_trim, (sx * (hw + 0.175), by_pi, 0.06 + ph * 0.5), (0.08, 0.22, ph))

        # ---- Tall Carved Gothic Pointed-Arch Doorway Portal Directly Behind Each Balcony ----
        facing_in = "+X" if sx < 0 else "-X"
        for dy in (-0.64, +0.64):
            bm_append_box(bm_trim, (sx * (hw + 0.130), dy, 0.71), (0.11, 0.18, 1.30))
            bm_append_box(bm_moss, (sx * (hw + 0.125), dy, 1.37), (0.13, 0.22, 0.056))

        bm_append_box(bm_door_wd, (sx * (hw + 0.192), 0.0, 0.84), (0.024, 1.06, 0.88))
        bm_append_box(bm_dark,    (sx * (hw + 0.190), 0.0, 1.18), (0.026, 0.86, 0.30))
        bm_append_box(bm_iron,    (sx * (hw + 0.168), 0.0, 0.82), (0.022, 0.038, 0.82))
        for hz in (0.58, 0.84, 1.08):
            bm_append_box(bm_iron, (sx * (hw + 0.168), 0.0, hz), (0.020, 0.96, 0.036))
        for dy in (-0.18, +0.18):
            bm_append_cyl(bm_gold, (sx * (hw + 0.152), dy, 0.74), 0.038, 0.038, 0.018, rot_deg(0, 90, 0), segs=6)

        # Bold Double Concentric Pointed Gothic Archivolts rising cleanly above the balcony!
        bm_append_gothic_arch_rib(bm_trim, (sx * (hw + 0.120), 0.0, 0.42), 1.14, 0.94, 0.080, 0.082, facing_axis=facing_in, n_arc=3)
        bm_append_gothic_arch_rib(bm_moss, (sx * (hw + 0.155), 0.0, 0.42), 0.96, 0.84, 0.048, 0.054, facing_axis=facing_in, n_arc=3)

    # ---- G. 6 Sculpted Pleated Deep-Emerald Royal Latverian Banners with 3D Golden Double-Headed Eagles ----
    def add_latverian_banner(pos_xyz, facing_axis, width=0.56, height=0.74):
        if facing_axis == "+Y":
            rot = rot_deg(0, 0, 0)
        elif facing_axis == "-Y":
            rot = rot_deg(0, 0, 180)
        elif facing_axis == "+X":
            rot = rot_deg(0, 0, -90)
        else:
            rot = rot_deg(0, 0, 90)
        org = Vector(pos_xyz)

        def bpt(lx, ly, lz):
            return org + rot @ Vector((lx, ly, lz))

        bm_append_cyl(bm_iron, bpt(0.0, 0.014, 0.0), 0.016, 0.016, width + 0.14, rot @ rot_deg(0, 90, 0), segs=6)
        for sx in (-1.0, 1.0):
            bm_append_sphere(bm_gold, bpt(sx * (width * 0.5 + 0.075), 0.014, 0.0), (0.028, 0.024, 0.024), rot, u_segs=6, v_segs=4)

        hw_b = width * 0.5
        tip_z = -height
        sh_z = -height * 0.76
        cloth_pts = [
            (-hw_b, 0.0),
            (-hw_b, sh_z),
            (0.0, tip_z),
            (+hw_b, sh_z),
            (+hw_b, 0.0),
        ]
        bm_append_prism(bm_green, cloth_pts, -0.022, 0.0, rot_mat3=rot @ rot_deg(90, 0, 0), offset=org)
        for px_f in (-hw_b * 0.54, +hw_b * 0.54):
            bm_append_box(bm_green, bpt(px_f, 0.025, sh_z * 0.48), (0.042, 0.012, abs(sh_z) * 0.86), rot)

        # Antique gold border trims (14mm proud!)
        bm_append_box(bm_gold, bpt(0.0, 0.036, -0.022), (width + 0.012, 0.014, 0.028), rot)
        for sx in (-1.0, 1.0):
            bm_append_box(bm_gold, bpt(sx * (hw_b - 0.016), 0.036, sh_z * 0.5), (0.024, 0.014, abs(sh_z)), rot)
            ch_dx = hw_b
            ch_dz = tip_z - sh_z
            ch_len = math.hypot(ch_dx, ch_dz)
            ch_ang = math.atan2(ch_dz, -sx * ch_dx)
            bm_append_box(
                bm_gold,
                bpt(sx * hw_b * 0.5, 0.036, (sh_z + tip_z) * 0.5),
                (ch_len, 0.014, 0.024),
                rot @ Matrix.Rotation(-ch_ang, 3, 'Y'),
            )

        # Sculpted 3D Golden Double-Headed Eagle Latverian Crest (18mm proud!)
        zc = -height * 0.40
        sc = width * 0.70
        eagle_pts = [
            (0.0,         zc + sc * 0.16),
            (-sc * 0.11,  zc + sc * 0.30),
            (-sc * 0.20,  zc + sc * 0.24),
            (-sc * 0.14,  zc + sc * 0.12),
            (-sc * 0.46,  zc + sc * 0.28),
            (-sc * 0.42,  zc + sc * 0.04),
            (-sc * 0.30,  zc - sc * 0.08),
            (-sc * 0.14,  zc - sc * 0.10),
            (-sc * 0.18,  zc - sc * 0.28),
            (0.0,         zc - sc * 0.34),
            (+sc * 0.18,  zc - sc * 0.28),
            (+sc * 0.14,  zc - sc * 0.10),
            (+sc * 0.30,  zc - sc * 0.08),
            (+sc * 0.42,  zc + sc * 0.04),
            (+sc * 0.46,  zc + sc * 0.28),
            (+sc * 0.14,  zc + sc * 0.12),
            (+sc * 0.20,  zc + sc * 0.24),
            (+sc * 0.11,  zc + sc * 0.30),
        ]
        bm_append_prism(bm_gold, eagle_pts, -0.040, -0.022, rot_mat3=rot @ rot_deg(90, 0, 0), offset=org)

    # 2 North Inner Wall Banners
    add_latverian_banner((-3.75, +(hh + 0.162), 0.96), "-Y", width=0.56, height=0.74)
    add_latverian_banner((+3.75, +(hh + 0.162), 0.96), "-Y", width=0.56, height=0.74)

    # 2 Tall West & East Inner Wall Banners south of the balconies
    add_latverian_banner((-(hw + 0.162), -1.98, 0.96), "+X", width=0.58, height=0.78)
    add_latverian_banner((+(hw + 0.162), -1.98, 0.96), "-X", width=0.58, height=0.78)

    # 2 Front South Outer Plinth Banners draping boldly DOWN the front blind arcade (max z <= 0.138m!)
    add_latverian_banner((-3.25, -(hh + 0.705), 0.114), "-Y", width=0.58, height=0.45)
    add_latverian_banner((+3.25, -(hh + 0.705), 0.114), "-Y", width=0.58, height=0.45)

    # ---- H. 6 Warm Orange Iron Wall Torches + 4 Vivid Emerald Arcane Wall Sconces ----
    def add_wall_sconce(pos_xyz, facing_axis, is_emerald=False):
        if facing_axis == "+Y":
            rot = rot_deg(0, 0, 0)
        elif facing_axis == "-Y":
            rot = rot_deg(0, 0, 180)
        elif facing_axis == "+X":
            rot = rot_deg(0, 0, -90)
        else:
            rot = rot_deg(0, 0, 90)
        org = Vector(pos_xyz)

        def spt(lx, ly, lz):
            return org + rot @ Vector((lx, ly, lz))

        bm_append_box(bm_trim, spt(0.0, 0.026, -0.095), (0.118, 0.068, 0.062), rot)
        bm_append_box(bm_iron, spt(0.0, 0.012, -0.010), (0.082, 0.024, 0.165), rot)
        bm_append_box(bm_iron, spt(0.0, 0.042, -0.036), (0.032, 0.072, 0.032), rot)

        if is_emerald:
            bm_append_cyl(bm_iron, spt(0.0, 0.062, 0.012), 0.036, 0.078, 0.108, rot, segs=8)
            bm_append_cyl(bm_iron, spt(0.0, 0.062, 0.066), 0.084, 0.088, 0.020, rot, segs=8)
            f_org = spt(0.0, 0.062, 0.068)
            bm_append_flame_tongue(bm_em_out, [
                (0.0, 0.0, 0.0, 0.080), (-0.018, 0.012, 0.15, 0.054), (0.014, -0.008, 0.28, 0.022), (0.0, 0.0, 0.36, 0.006),
            ], segs=5, offset=f_org)
            bm_append_flame_tongue(bm_em_out, [
                (0.036, 0.0, 0.0, 0.044), (0.050, 0.014, 0.12, 0.026), (0.020, 0.006, 0.24, 0.005),
            ], segs=4, offset=f_org)
            bm_append_flame_tongue(bm_em_core, [
                (0.0, 0.0, 0.01, 0.050), (0.008, 0.0, 0.11, 0.032), (0.0, 0.0, 0.22, 0.005),
            ], segs=5, offset=f_org)
        else:
            bm_append_cyl(bm_iron, spt(0.0, 0.058, 0.012), 0.024, 0.048, 0.195, rot, segs=7)
            bm_append_cyl(bm_iron, spt(0.0, 0.058, 0.112), 0.062, 0.068, 0.026, rot, segs=7)
            f_org = spt(0.0, 0.058, 0.118)
            bm_append_flame_tongue(bm_am_out, [
                (0.0, 0.0, 0.0, 0.076), (-0.014, 0.010, 0.14, 0.050), (0.012, 0.0, 0.27, 0.020), (0.0, 0.0, 0.34, 0.005),
            ], segs=5, offset=f_org)
            bm_append_flame_tongue(bm_am_out, [
                (0.032, 0.0, 0.0, 0.040), (0.044, 0.010, 0.11, 0.022), (0.018, 0.004, 0.21, 0.004),
            ], segs=4, offset=f_org)
            bm_append_flame_tongue(bm_am_core, [
                (0.0, 0.0, 0.01, 0.048), (0.006, 0.0, 0.11, 0.030), (0.0, 0.0, 0.21, 0.005),
            ], segs=5, offset=f_org)

    add_wall_sconce((-4.68, +(hh + 0.190), 0.80), "-Y", is_emerald=False)
    add_wall_sconce((+4.68, +(hh + 0.190), 0.80), "-Y", is_emerald=False)

    for sx, fax in ((-1.0, "+X"), (+1.0, "-X")):
        add_wall_sconce((sx * (hw + 0.195), +3.88, 0.82), fax, is_emerald=False)
        add_wall_sconce((sx * (hw + 0.195), +2.22, 0.72), fax, is_emerald=True)
        add_wall_sconce((sx * (hw + 0.195), -2.85, 0.56), fax, is_emerald=True)
        add_wall_sconce((sx * (hw + 0.195), -3.95, 0.36), fax, is_emerald=False)

    objs.append(bm_to_pbr_obj(bm_wall,    "Rim_CastleWalls",     mats["gothic_stone"], scale=1.8, ground_z=0.0, tint_srgb=STONE_WALL_TINT, ao_range=0.42, ao_dark=0.38, top_lift=0.06))
    objs.append(bm_to_pbr_obj(bm_trim,    "Rim_GothicArcade",    mats["gothic_stone"], scale=1.7, ground_z=SLAB_BOT_Z, tint_srgb=STONE_TRIM_TINT, ao_range=0.30, ao_dark=0.18, top_lift=0.16))
    objs.append(bm_to_pbr_obj(bm_dark,    "Rim_RecessedNiches",  mats["gothic_stone"], scale=1.8, ground_z=SLAB_BOT_Z, tint_srgb=STONE_DARK_TINT, ao_range=0.38, ao_dark=0.44, top_lift=0.04))
    objs.append(bm_to_pbr_obj(bm_moss,    "Rim_MossPatina",      mats["gothic_stone"], scale=1.7, ground_z=SLAB_BOT_Z, tint_srgb=STONE_MOSS_TINT, ao_range=0.34, ao_dark=0.28, top_lift=0.10))
    objs.append(bm_to_pbr_obj(bm_door_wd, "Rim_GothicDoors",     mats["dark_timber"],  scale=1.2, ground_z=0.44, tint_srgb=(0.82, 0.76, 0.70), ao_dark=0.34, top_lift=0.08))
    objs.append(bm_to_vcol_obj(bm_iron,   "Rim_WroughtIron",     mats["wrought_iron"], "#343c46", ground_z=0.0, ao_range=0.28, ao_dark=0.28, top_lift=0.12))
    objs.append(bm_to_vcol_obj(bm_green,  "Rim_LatveriaBanners", mats["banner_green"], "#1b6e3c", ground_z=-0.38, ao_range=0.24, ao_dark=0.22, top_lift=0.14))
    objs.append(bm_to_vcol_obj(bm_gold,   "Rim_BannerGoldCrest", mats["antique_gold"], "#d8aa38", ground_z=-0.38, ao_range=0.22, ao_dark=0.18, top_lift=0.14))
    objs.append(bm_to_emissive_obj(bm_em_out,  "Rim_EmeraldOuter", mats["emerald_outer"], smooth=True))
    objs.append(bm_to_emissive_obj(bm_em_core, "Rim_EmeraldCore",  mats["emerald_core"],  smooth=True))
    objs.append(bm_to_emissive_obj(bm_am_out,  "Rim_AmberOuter",   mats["amber_outer"],   smooth=True))
    objs.append(bm_to_emissive_obj(bm_am_core, "Rim_AmberCore",    mats["amber_core"],    smooth=True))
    return objs


# ---------------------------------------------------------------------------
# 6. Hindering Cover Tiles (10 tiles, z <= 0.34m, center r >= 0.285m clear)
# ---------------------------------------------------------------------------

def build_hindering_cover(mats):
    objs = []
    z0 = elev_z(0)

    bm_st_trim = bmesh.new()
    bm_st_wall = bmesh.new()
    bm_st_moss = bmesh.new()
    bm_wood    = bmesh.new()
    bm_wood_dk = bmesh.new()
    bm_iron    = bmesh.new()

    def add_broken_column_cluster(cx, cy, corner_sx, corner_sy, seed):
        px = cx + corner_sx * 0.330
        py = cy + corner_sy * 0.330
        bm_append_box(bm_st_wall, (px, py, z0 + 0.026), (0.255, 0.255, 0.052))
        bm_append_cyl(bm_st_trim, (px, py, z0 + 0.066), 0.144, 0.136, 0.032, segs=8)
        bm_append_fluted_drum(
            bm_st_trim, (px, py, z0 + 0.072), 0.136, 0.130, 0.232,
            rot_deg(0, 0, seed * 37.0), flutes=8, broken_tilt=0.14,
        )
        rx = cx + corner_sx * 0.375
        ry = cy - corner_sy * 0.10
        bm_append_box(bm_st_moss, (rx, ry, z0 + 0.060), (0.135, 0.165, 0.120), rot_deg(3, -4, seed * 8.0))
        bm_append_box(bm_st_trim, (cx + corner_sx * 0.08, cy + corner_sy * 0.392, z0 + 0.048), (0.175, 0.125, 0.096), rot_deg(0, 3, seed * 6.0))

    def add_shield_barricade(cx, cy, edge_dir):
        if edge_dir == "+Y":
            pos = Vector((cx, cy + 0.382, z0))
            rot = rot_deg(0, 0, 180)
        elif edge_dir == "-Y":
            pos = Vector((cx, cy - 0.382, z0))
            rot = rot_deg(0, 0, 0)
        elif edge_dir == "+X":
            pos = Vector((cx + 0.382, cy, z0))
            rot = rot_deg(0, 0, 90)
        else:
            pos = Vector((cx - 0.382, cy, z0))
            rot = rot_deg(0, 0, -90)

        tilt = rot @ rot_deg(+12.0, 0.0, 0.0)
        def spt(lx, ly, lz, use_tilt=True):
            r = tilt if use_tilt else rot
            return pos + r @ Vector((lx, ly, lz))

        bm_append_box(bm_wood_dk, spt(0.0, 0.0, 0.026, False), (0.68, 0.096, 0.052), rot)
        bm_append_box(bm_wood, spt(0.0, 0.012, 0.168), (0.62, 0.046, 0.268), tilt)
        bm_append_box(bm_wood, spt(0.0, 0.012, 0.300), (0.34, 0.044, 0.042), tilt)
        bm_append_box(bm_iron, spt(0.0, 0.043, 0.280), (0.635, 0.016, 0.028), tilt)
        bm_append_box(bm_iron, spt(0.0, 0.043, 0.072), (0.635, 0.016, 0.028), tilt)
        for sx in (-0.295, 0.0, +0.295):
            bm_append_box(bm_iron, spt(sx, 0.043, 0.175), (0.030, 0.016, 0.268), tilt)
        bm_append_sphere(bm_iron, spt(0.0, 0.058, 0.175), (0.050, 0.026, 0.050), tilt, u_segs=7, v_segs=4)
        for sx in (-0.20, +0.20):
            bm_append_box(bm_wood_dk, spt(sx, -0.046, 0.120, False), (0.038, 0.038, 0.205), rot @ rot_deg(-18.0, 0.0, 0.0))

    def add_supply_crates(cx, cy, corner_sx, corner_sy):
        px = cx + corner_sx * 0.345
        py = cy + corner_sy * 0.345
        rm = rot_deg(0.0, 0.0, 0.0)
        bm_append_box(bm_wood, (px, py, z0 + 0.140), (0.244, 0.244, 0.280), rm)
        for dz in (0.026, 0.254):
            bm_append_box(bm_iron, (px, py, z0 + dz), (0.272, 0.272, 0.026), rm)
        for ex in (-0.118, 0.118):
            for ey in (-0.118, 0.118):
                bm_append_box(bm_iron, (px + ex, py + ey, z0 + 0.140), (0.028, 0.028, 0.284), rm)
        bm_append_box(bm_wood_dk, (px, py, z0 + 0.140), (0.215, 0.272, 0.036), rm @ rot_deg(0, 42, 0))
        bm_append_box(bm_wood_dk, (px, py, z0 + 0.140), (0.272, 0.215, 0.036), rm @ rot_deg(42, 0, 0))

        px2 = cx + corner_sx * 0.382
        py2 = cy - corner_sy * 0.06
        rm2 = rot_deg(0.0, 0.0, -corner_sx * 5.0)
        bm_append_box(bm_wood, (px2, py2, z0 + 0.095), (0.154, 0.164, 0.190), rm2)
        bm_append_box(bm_iron, (px2, py2, z0 + 0.176), (0.178, 0.188, 0.022), rm2)
        bm_append_box(bm_iron, (px2, py2, z0 + 0.018), (0.178, 0.188, 0.022), rm2)

    def add_fallen_gargoyle(cx, cy, corner_sx, corner_sy):
        px = cx + corner_sx * 0.14
        py = cy + corner_sy * 0.386
        yaw = 180.0 if corner_sx < 0 else 0.0
        rm = rot_deg(0.0, 0.0, yaw)
        org = Vector((px, py, z0))

        def gpt(lx, ly, lz):
            return org + rm @ Vector((lx, ly, lz))

        bm_append_box(bm_st_wall, gpt(0.0, 0.0, 0.042), (0.42, 0.148, 0.084), rm @ rot_deg(3, -2, 0))
        bm_append_sphere(bm_st_trim, gpt(-0.02, 0.0, 0.154), (0.148, 0.070, 0.092), rm @ rot_deg(12, 5, 0), u_segs=7, v_segs=5)
        bm_append_sphere(bm_st_trim, gpt(+0.132, 0.006, 0.186), (0.068, 0.058, 0.060), rm, u_segs=6, v_segs=4)
        for hs in (-1.0, 1.0):
            bm_append_cyl(bm_st_wall, gpt(+0.122, hs * 0.042, 0.244), 0.018, 0.004, 0.084, rm @ rot_deg(hs * 24, -18, 0), segs=4)
        for ws in (-1.0, 1.0):
            bm_append_box(bm_st_trim, gpt(-0.035, ws * 0.048, 0.232), (0.184, 0.030, 0.134), rm @ rot_deg(ws * 16, -12, 0))
        bm_append_box(bm_st_moss, (cx + corner_sx * 0.388, cy + corner_sy * 0.08, z0 + 0.060), (0.135, 0.185, 0.120), rot_deg(0, 0, -5))

    for gx, gy in HINDERING_TILES:
        bx, by = tile_xy(gx, gy, W, H)
        if (gx, gy) == (4, 2):
            add_broken_column_cluster(bx, by, -1.0, +1.0, seed=1)
        elif (gx, gy) == (7, 2):
            add_broken_column_cluster(bx, by, +1.0, +1.0, seed=2)
        elif (gx, gy) == (4, 7):
            add_broken_column_cluster(bx, by, -1.0, -1.0, seed=3)
        elif (gx, gy) == (7, 7):
            add_broken_column_cluster(bx, by, +1.0, -1.0, seed=4)
        elif (gx, gy) == (5, 2):
            add_shield_barricade(bx, by, "+Y")
        elif (gx, gy) == (6, 7):
            add_shield_barricade(bx, by, "-Y")
        elif (gx, gy) == (2, 4):
            add_supply_crates(bx, by, +1.0, +1.0)
        elif (gx, gy) == (9, 5):
            add_supply_crates(bx, by, -1.0, -1.0)
        elif (gx, gy) == (1, 7):
            add_fallen_gargoyle(bx, by, -1.0, -1.0)
        elif (gx, gy) == (10, 2):
            add_fallen_gargoyle(bx, by, +1.0, +1.0)

    objs.append(bm_to_pbr_obj(bm_st_trim, "Cover_StoneTrim",   mats["gothic_stone"], scale=1.35, ground_z=z0, tint_srgb=STONE_TRIM_TINT, ao_range=0.24, ao_dark=0.16, top_lift=0.16))
    objs.append(bm_to_pbr_obj(bm_st_wall, "Cover_StoneBody",   mats["gothic_stone"], scale=1.40, ground_z=z0, tint_srgb=STONE_WALL_TINT, ao_range=0.26, ao_dark=0.28, top_lift=0.10))
    objs.append(bm_to_pbr_obj(bm_st_moss, "Cover_StoneMoss",   mats["gothic_stone"], scale=1.40, ground_z=z0, tint_srgb=STONE_MOSS_TINT, ao_range=0.26, ao_dark=0.28, top_lift=0.08))
    objs.append(bm_to_pbr_obj(bm_wood,    "Cover_OakTimber",   mats["dark_timber"],  scale=0.95, ground_z=z0, tint_srgb=(1.00, 0.94, 0.86), ao_range=0.26, ao_dark=0.24, top_lift=0.14))
    objs.append(bm_to_pbr_obj(bm_wood_dk, "Cover_OakDark",     mats["dark_timber"],  scale=0.95, ground_z=z0, tint_srgb=(0.74, 0.68, 0.62), ao_range=0.26, ao_dark=0.32, top_lift=0.08))
    objs.append(bm_to_vcol_obj(bm_iron,   "Cover_WroughtIron", mats["wrought_iron"], "#454e58", ground_z=z0, ao_range=0.24, ao_dark=0.26, top_lift=0.14))
    return objs


# ---------------------------------------------------------------------------
# Programmatic Tactical Grid & Contract QA Verification
# ---------------------------------------------------------------------------

def verify_tactical_grid(objs):
    z0 = elev_z(0)
    z1 = elev_z(1)

    south_max_z = -1e9
    rim_intrusion = 0.0
    statue_max_off = 0.0
    brazier_max_off = 0.0
    hind_max_z = -1e9
    hind_min_r = 1e9
    hind_max_off = 0.0
    elev_trim_min_r = 1e9

    for o in objs:
        if o is None or o.type != 'MESH':
            continue
        mw = o.matrix_world
        for v in o.data.vertices:
            wp = mw @ v.co
            if wp.y < -5.005:
                south_max_z = max(south_max_z, wp.z)
            if o.name.startswith("Rim_") and wp.z > -0.025:
                if abs(wp.x) < 6.04 and abs(wp.y) < 5.04:
                    intr = min(6.04 - abs(wp.x), 5.04 - abs(wp.y))
                    rim_intrusion = max(rim_intrusion, intr)
            if o.name.startswith("Statues_"):
                best_off = min(
                    max(abs(wp.x - tile_xy(gx, gy, W, H)[0]), abs(wp.y - tile_xy(gx, gy, W, H)[1]))
                    for gx, gy in STATUE_TILES
                )
                statue_max_off = max(statue_max_off, best_off)
            if o.name.startswith("Braziers_"):
                best_off = min(
                    max(abs(wp.x - tile_xy(gx, gy, W, H)[0]), abs(wp.y - tile_xy(gx, gy, W, H)[1]))
                    for gx, gy in BRAZIER_TILES
                )
                brazier_max_off = max(brazier_max_off, best_off)
            if o.name.startswith("Cover_"):
                hind_max_z = max(hind_max_z, wp.z)
                best_r = min(
                    math.hypot(wp.x - tile_xy(gx, gy, W, H)[0], wp.y - tile_xy(gx, gy, W, H)[1])
                    for gx, gy in HINDERING_TILES
                )
                best_off = min(
                    max(abs(wp.x - tile_xy(gx, gy, W, H)[0]), abs(wp.y - tile_xy(gx, gy, W, H)[1]))
                    for gx, gy in HINDERING_TILES
                )
                hind_min_r = min(hind_min_r, best_r)
                hind_max_off = max(hind_max_off, best_off)
            if (o.name.startswith("Balcony_") or o.name.startswith("Dais_")) and wp.z > z1 + 0.005:
                if "Stair" not in o.name:
                    best_r = min(
                        math.hypot(wp.x - tile_xy(gx, gy, W, H)[0], wp.y - tile_xy(gx, gy, W, H)[1])
                        for gx, gy in ELEV_TILES
                    )
                    elev_trim_min_r = min(elev_trim_min_r, best_r)

    print(f"[QA CHECK] Outer Rim playable intrusion = {rim_intrusion:.4f} (contract == 0.0000)")
    print(f"[QA CHECK] South Front Edge max Z = {south_max_z:.4f} (contract <= 0.1400)")
    print(f"[QA CHECK] Doom Statues max tile half-extent = {statue_max_off:.4f} (contract <= 0.4800)")
    print(f"[QA CHECK] Emerald Braziers max tile half-extent = {brazier_max_off:.4f} (contract <= 0.4800)")
    print(f"[QA CHECK] Hindering Cover height = {hind_max_z - z0:.4f} (<= 0.3400), min center r = {hind_min_r:.4f} (>= 0.2800), max off = {hind_max_off:.4f} (<= 0.4900)")
    print(f"[QA CHECK] Elevated Dais/Balcony trim min center r = {elev_trim_min_r:.4f} (contract >= 0.4300)")

    assert rim_intrusion == 0.0, f"Rim wall/decor intrudes into playable grid! {rim_intrusion:.4f}"
    assert south_max_z <= 0.140, f"South edge too tall! max Z = {south_max_z:.4f}"
    assert statue_max_off <= 0.480, f"Doom statue spills outside blocking tile! {statue_max_off:.4f}"
    assert brazier_max_off <= 0.480, f"Emerald brazier spills outside blocking tile! {brazier_max_off:.4f}"
    assert (hind_max_z - z0) <= 0.340, f"Hindering cover too tall! {hind_max_z - z0:.4f}"
    assert hind_min_r >= 0.280, f"Hindering cover encroaches on tile center! {hind_min_r:.4f}"
    assert hind_max_off <= 0.490, f"Hindering cover spills outside tile! {hind_max_off:.4f}"
    assert elev_trim_min_r >= 0.430, f"Elevated trim/balustrade clips tile center! {elev_trim_min_r:.4f}"


# ---------------------------------------------------------------------------
# Main Build + Dual Export + Draco Optimization + 4-Panel Studio Audit Sheet
# ---------------------------------------------------------------------------

def main():
    clear_scene()
    mats = build_materials()

    objs = []
    objs.extend(build_board_surface(mats))
    objs.extend(build_central_dais_details(mats))
    objs.extend(build_flanking_balconies(mats))
    objs.extend(build_doom_monarch_statues(mats))
    objs.extend(build_emerald_cauldron_braziers(mats))
    objs.extend(build_castle_rim_walls_and_decor(mats))
    objs.extend(build_hindering_cover(mats))
    objs = [o for o in objs if o is not None]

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
    audit_png = r"D:\heroclix\qa-artifacts\diorama_audit\latveria_audit.png"
    glb_path = os.path.join(models_dir, "diorama_latveria.glb")

    export_diorama_dual(
        "diorama_latveria",
        objs,
        models_dir,
        mobile_dir,
        mobile_keep_exact_prefixes=(
            "Floor_",
            "Dais_",
            "Balc_",
        ),
        mobile_max_verts=26000,
    )

    p0, p1, b0, b1 = optimize_one(glb_path)
    print(
        f"[OPTIMIZE] diorama_latveria.glb | prims: {p0} -> {p1} | "
        f"size: {b0/1024:.1f}KB -> {b1/1024:.1f}KB ({b0/max(1,b1):.1f}x smaller!)"
    )

    sample_markers = [
        (5, 9, 0, "#3b82f6"),   # Hero South courtyard spawn
        (6, 5, 1, "#10b981"),   # Central 2x2 Arcane Dais SE tile
        (1, 4, 1, "#f59e0b"),   # West Flanking Gothic Balcony
        (10, 5, 1, "#ef4444"),  # East Flanking Gothic Balcony
    ]
    render_diorama_audit_sheet(glb_path, audit_png, W, H, sample_markers=sample_markers)


if __name__ == "__main__":
    main()
