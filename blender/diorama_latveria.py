"""
HERO-TABLETOP — Full-3D Sculpted & Full-PBR-Textured Diorama Board:
                CASTLE DOOM (LATVERIA) (12x10)

Museum-grade Gothic Latverian castle courtyard tabletop diorama aligned 100.000%
to the 12x10 tactical square grid (TILE_SIZE = 1.0, ELEV_H = 0.45) with full
packed PBR texture maps (Albedo + Normal + Roughness + Emissive):

  - Walkable Courtyard & Elevated Decks (`build_carved_board_surface`):
      * Elev 0 (z = -0.008): Weathered gothic flagstone courtyard textured via
        `latveria_board_albedo/normal/rough/emissive` featuring the blazing
        central emerald-and-gold arcane summoning circle.
      * Elev 1 (z = +0.442):
          - Commanding Central 2x2 Gothic Arcane Dais `(5,4),(6,4),(5,5),(6,5)`
            with 4 wide 5-step sculpted stone staircases (N/S/E/W), 4 stepped
            gothic corner rune piers topped with glowing emerald arcane rune
            medallions, and inset emerald stair-curb rune glyphs.
          - Twin Flanking Gothic Stone Balconies `(1,4),(1,5)` & `(10,4),(10,5)`
            supported by carved corner columns, mossy-green weathered stone
            under-cornices, carved gothic stone balustrades strictly along outer
            edges (>= 0.445m from tile centers), and stone staircases descending
            smoothly into `(1,6)` and `(10,3)`.
  - Blocking Landmarks (4 symmetric tiles framing the Central Dais):
      * `(3,3)` & `(8,3)`: 2 Towering Sculpted Hooded Iron Doom-Monarch Guardian
        Statues on carved gothic blind-arch stone pedestals — burnished iron
        armor, broad layered pauldrons, flowing verdigris-patina hooded cloaks,
        riveted Doom iron faceplates under spiked sovereign crowns, and clenched
        iron gauntlets resting on massive vertical greatswords planted in front.
      * `(3,6)` & `(8,6)`: 2 Tall Gothic Stone-and-Iron Cauldron Braziers on
        carved rune-inlaid stone plinths topped with riveted pronged iron bowls
        blazing with sculpted multi-tongue vivid emerald arcane flames & halos.
  - Hindering Cover (10 tiles, z <= 0.34m above floor, rim-clustered r >= 0.29m):
      Broken fluted stone column drums, angled medieval iron-strapped wood
      shield barricades with rear struts, fallen sculpted stone gargoyle
      statues with masonry debris, and iron-bound Latverian wooden supply crates.
  - Outer Rim & Castle Framing (strictly outside |bx| > 6.06 or |by| > 5.06):
      * Carved Gothic Pointed-Arch Blind-Arcade Stone Plinth wrapping all 4
        outer faces (`z = -0.38 .. +0.065`) with 44 sculpted pointed lancet
        arches, vertical mullion piers, molded stone base & cornice.
      * Stepped Ruined Crenellated Castle Walls along West, North, and East rims
        (peaking at NW/NE corner bastions `~1.24m`, dipping cleanly open in the
        North center breach, and keeping the South front edge strictly low
        `<= 0.14m` for 100% unobstructed tabletop viewing!).
      * Twin Carved Gothic Pointed-Arch Doorway Alcoves with iron-studded doors
        set into the West and East walls directly behind the flanking balconies.
      * 6 Draped Forest-Green-and-Gold Royal Latverian Banners with sculpted 3D
        golden winged crests (2 North wall, 2 West/East walls, 2 hanging down
        the front South gothic plinth), 6 warm amber iron torch sconces, and
        4 flickering emerald-flame wall sconces.

Outputs:
  - D:\\heroclix\\public\\models\\diorama_latveria.glb  (Draco-optimized!)
  - D:\\heroclix\\blender\\mobile_meshes\\diorama_latveria.json  (<= 26,000 verts)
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
    apply_box_uv,
    build_carved_board_surface,
    build_sculpted_staircase,
    elev_z,
    export_diorama_dual,
    hex_vary,
    make_diorama_mat,
    make_textured_pbr_mat,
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
# Clean Low-Poly Architectural & Sculpting BMesh Primitives
# ---------------------------------------------------------------------------

def bm_to_obj(bm, name, mat, smooth=False, box_uv_scale=None):
    """Finalize a BMesh into a scene object with guaranteed outward normals."""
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
    if box_uv_scale is not None:
        apply_box_uv(obj, scale=box_uv_scale)
    return obj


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


def bm_append_cyl(bm, center, r1, r2, depth, rot_mat3=None, segs=10):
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


def bm_append_sphere(bm, center, radii, rot_mat3=None, u_segs=10, v_segs=7):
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
    """
    Append a closed sculpted organic loft from [(cx, cy, cz, rx, ry, pitch_deg), ...].
    Optional vertical cloth fold scalloping (`fold_amp`) for drapery & cloaks!
    """
    tmp = bmesh.new()
    vrings = []
    n_rings = len(ring_defs)
    for ri, (cx, cy, cz, rx, ry, pitch_deg) in enumerate(ring_defs):
        p_mat = rot_deg(pitch_deg, 0.0, 0.0)
        ctr = Vector((cx, cy, cz))
        # Stronger drapery folds toward lower hem (ri near 0)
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


def bm_append_flame_tongue(bm, pts_r, segs=6, rot_mat3=None, offset=(0.0, 0.0, 0.0)):
    """
    Sculpt a tapered sinuous flame tongue along 3D spine points [(x, y, z, radius), ...]
    ending in a crisp pointed flame tip!
    """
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
            # Slight angular diamond pinch for fiery flickering facet look
            rs = r * (1.08 if s % 2 == 0 else 0.88)
            ring.append(tmp.verts.new(p + (u * math.cos(a) + v * math.sin(a)) * rs))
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
    """Sculpted broken fluted gothic stone column drum."""
    tmp = bmesh.new()
    segs = flutes * 2
    rings = []
    for ri in range(3):
        t = ri / 2.0
        rb = r_bot * (1.0 - t) + r_top * t
        ring = []
        for i in range(segs):
            a = 2.0 * math.pi * i / segs
            sc = 0.91 if (i % 2 == 1) else 1.03
            px = math.cos(a) * rb * sc
            py = math.sin(a) * rb * sc
            pz = t * height
            if ri == 2 and broken_tilt != 0.0:
                pz += px * broken_tilt + (0.012 if i % 4 == 0 else -0.008)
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


def bm_append_gothic_arch_rib(bm, center_xyz, span_w, arch_h, depth, thickness, facing_axis='+Y', n_arc=3):
    """
    Append a sculpted 2-centered pointed gothic lancet arch molding frame (two vertical
    jambs + 2 curved lancet arch legs meeting cleanly at a pointed gothic apex!).
    facing_axis: '+Y', '-Y', '+X', '-X' (outward normal direction of the wall face).
    """
    half_w = span_w * 0.5
    spring_z = arch_h * 0.50
    peak_z = arch_h
    pts_left = [(-half_w, 0.0), (-half_w, spring_z)]
    for k in range(1, n_arc + 1):
        t = k / float(n_arc)
        u = -half_w * (1.0 - t) ** 1.18
        z = spring_z + (peak_z - spring_z) * math.sin(t * math.pi * 0.5) ** 0.88
        pts_left.append((u, z))

    pts_right = [(half_w, 0.0), (half_w, spring_z)]
    for k in range(1, n_arc + 1):
        t = k / float(n_arc)
        u = half_w * (1.0 - t) ** 1.18
        z = spring_z + (peak_z - spring_z) * math.sin(t * math.pi * 0.5) ** 0.88
        pts_right.append((u, z))

    cx, cy, cz = center_xyz
    if facing_axis == '+Y':
        rot = rot_deg(0, 0, 0)
    elif facing_axis == '-Y':
        rot = rot_deg(0, 0, 180)
    elif facing_axis == '+X':
        rot = rot_deg(0, 0, -90)
    else:  # '-X'
        rot = rot_deg(0, 0, 90)

    def _add_seg_chain(pts_2d):
        for i in range(len(pts_2d) - 1):
            u0, z0 = pts_2d[i]
            u1, z1 = pts_2d[i + 1]
            du = u1 - u0
            dz = z1 - z0
            seg_len = math.hypot(du, dz)
            if seg_len < 1e-4:
                continue
            ang = math.atan2(dz, du)
            mid_u = (u0 + u1) * 0.5
            mid_z = (z0 + z1) * 0.5
            # Local bar along X (length = seg_len + slight miter overlap)
            local_rot = Matrix.Rotation(ang, 3, 'Y')
            # Wait: in local space X is along wall, Y is outward normal, Z is up!
            # Rotation around Y by -ang maps +X to (+cos(ang), 0, +sin(ang))
            local_rot = Matrix.Rotation(-ang, 3, 'Y')
            loc_pos = Vector((mid_u, 0.0, mid_z))
            w_pos = Vector((cx, cy, cz)) + rot @ loc_pos
            bm_append_box(bm, w_pos, (seg_len + thickness * 0.55, depth, thickness), rot @ local_rot)

    _add_seg_chain(pts_left)
    _add_seg_chain(pts_right)


# ---------------------------------------------------------------------------
# Materials Suite (Desktop PBR + Mobile WebGL2 Tags)
# ---------------------------------------------------------------------------

def build_materials():
    m = {}
    m["board_pbr"] = make_textured_pbr_mat(
        "Mat_LatveriaBoard",
        albedo_path=os.path.join(TEX_DIR, "latveria_board_albedo.jpg"),
        normal_path=os.path.join(TEX_DIR, "latveria_board_normal.png"),
        rough_path=os.path.join(TEX_DIR, "latveria_board_rough.jpg"),
        emissive_path=os.path.join(TEX_DIR, "latveria_board_emissive.jpg"),
        metallic=0.0,
        roughness=0.80,
        normal_strength=0.95,
        emission_strength=0.80,
        mobile_mat_type=5,
        mobile_hex="#4e555e",
    )
    m["wall_pbr"] = make_textured_pbr_mat(
        "Mat_LatveriaWall",
        albedo_path=os.path.join(TEX_DIR, "latveria_wall_albedo.jpg"),
        normal_path=os.path.join(TEX_DIR, "latveria_wall_normal.png"),
        rough_path=os.path.join(TEX_DIR, "latveria_wall_rough.jpg"),
        metallic=0.0,
        roughness=0.84,
        normal_strength=1.0,
        emission_strength=0.0,
        mobile_mat_type=7,
        mobile_hex="#555c66",
    )

    # Architectural stone palette matching concept art's cool gothic slate + aged moss patina
    m["stone_light"] = make_diorama_mat("Mat_GothicStoneLight", "#7d8690", roughness=0.78, mobile_mat_type=0)
    m["stone_mid"]   = make_diorama_mat("Mat_GothicStoneMid",   "#545c66", roughness=0.83, mobile_mat_type=0)
    m["stone_dark"]  = make_diorama_mat("Mat_GothicStoneDark",  "#282d34", roughness=0.88, mobile_mat_type=0)
    m["stone_moss"]  = make_diorama_mat("Mat_GothicStoneMoss",  "#365344", roughness=0.84, mobile_mat_type=0)

    # Royal Latverian velvet banners & rich medieval oak timber cover
    m["banner_green"]    = make_diorama_mat("Mat_BannerGreen",     "#1e633c", roughness=0.76, mobile_mat_type=0)
    m["banner_green_dk"] = make_diorama_mat("Mat_BannerGreenDark", "#123f26", roughness=0.82, mobile_mat_type=0)
    m["wood_oak"]        = make_diorama_mat("Mat_OakTimber",       "#724d2e", roughness=0.80, mobile_mat_type=0)
    m["wood_dark"]       = make_diorama_mat("Mat_OakDark",         "#422a18", roughness=0.86, mobile_mat_type=0)

    # Metals & oxidized royal bronze/iron patina (brighter burnished Doom armor steel!)
    m["doom_iron"]    = make_diorama_mat("Mat_DoomIron",    "#8b95a0", roughness=0.33, metallic=0.84, mobile_mat_type=1)
    m["doom_cloak"]   = make_diorama_mat("Mat_DoomCloak",   "#264c3a", roughness=0.58, metallic=0.22, mobile_mat_type=0)
    m["wrought_iron"] = make_diorama_mat("Mat_WroughtIron", "#2b3138", roughness=0.45, metallic=0.78, mobile_mat_type=1)
    m["royal_gold"]   = make_diorama_mat("Mat_RoyalGold",   "#d8ae46", roughness=0.32, metallic=0.84, mobile_mat_type=1)

    # Vivid Arcane Emerald & Warm Amber Flame Emissives
    m["emerald_core"]  = make_diorama_mat("Mat_EmeraldCore",  "#ccfce5", roughness=0.20, emission_hex="#86f7c8", emission_strength=4.6, mobile_mat_type=3)
    m["emerald_flame"] = make_diorama_mat("Mat_EmeraldFlame", "#10c98a", roughness=0.25, emission_hex="#00ff88", emission_strength=3.2, mobile_mat_type=3)
    m["emerald_rune"]  = make_diorama_mat("Mat_EmeraldRune",  "#34d399", roughness=0.28, emission_hex="#10b981", emission_strength=2.6, mobile_mat_type=3)
    m["emerald_halo"]  = make_diorama_mat("Mat_EmeraldHalo",  "#10b981", roughness=0.30, emission_hex="#00ff88", emission_strength=1.8, alpha=0.30, mobile_mat_type=4)
    m["amber_core"]    = make_diorama_mat("Mat_AmberCore",    "#fef9c3", roughness=0.20, emission_hex="#fde047", emission_strength=4.6, mobile_mat_type=3)
    m["amber_flame"]   = make_diorama_mat("Mat_AmberFlame",   "#f59e0b", roughness=0.26, emission_hex="#fb923c", emission_strength=3.2, mobile_mat_type=3)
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
                top_c = hex_vary("#6b787d", delta=jitter)
                side_c = hex_vary("#454e55", delta=jitter * 0.5)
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
                top_c = hex_vary("#646d75", delta=jitter)
                side_c = hex_vary("#414951", delta=jitter * 0.5)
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
                # Subtle emerald bounce tint on ground flagstones around the central arcane ring
                base_hex = "#4e635c" if (1.2 < d_center < 2.6) else "#535a63"
                top_c = hex_vary(base_hex, delta=jitter)
                side_c = hex_vary("#383e46", delta=jitter * 0.5)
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
        wall_mat=mats["wall_pbr"],
        wall_uv_scale=1.35,
    )
    return [board]


# ---------------------------------------------------------------------------
# 2. Central 2x2 Gothic Arcane Dais Stairs, Corner Rune Piers & Curb Glyphs
# ---------------------------------------------------------------------------

def build_central_dais_details(mats):
    """
    Enhances the Central 2x2 Arcane Dais (bx in [-1..+1], by in [-1..+1]):
      - 4 Wide 5-step sculpted stone staircases (N, S, E, W)
      - 4 Stepped carved gothic corner rune piers at (+/-0.98, +/-0.98) (strictly
        r >= 0.438m clear of all 4 adjacent tile centers!) bearing inlaid
        glowing emerald square arcane rune medallions
      - Glowing emerald stair-curb rune medallions & subtle mossy lower molding
    """
    objs = []
    z0 = elev_z(0)
    z1 = elev_z(1)

    bm_stone_lt = bmesh.new()
    bm_stone_dk = bmesh.new()
    bm_moss = bmesh.new()
    bm_rune = bmesh.new()

    # 4 Grand Cardinal Staircases (5 steps, width=1.02, run=0.38)
    stair_defs = [
        ("Dais_Stair_N",  0.00, +1.19, "-Y"),
        ("Dais_Stair_S",  0.00, -1.19, "+Y"),
        ("Dais_Stair_E", +1.19,  0.00, "-X"),
        ("Dais_Stair_W", -1.19,  0.00, "+X"),
    ]
    for sname, sx, sy, sdir in stair_defs:
        s_objs = build_sculpted_staircase(
            sname, sx, sy, z0, z1, sdir,
            width=1.02, mat=mats["stone_light"], steps=5, run=0.38,
            side_curbs=True, curb_mat=mats["stone_mid"],
        )
        objs.extend(s_objs)

        # Inset glowing emerald rune stone medallions cleanly on the stair side-curbs (>= 0.014m offset!)
        for side_s in (-1.0, 1.0):
            # Curb outer face sits at v = side_s * (0.51 + 0.065) = side_s * 0.575
            # Place a carved stone bezel + glowing emerald rune plaque on outer cheek
            # AND a glowing square rune cap near the top of the curb!
            v_cheek = side_s * 0.588
            v_top = side_s * 0.542
            if sdir in ("+Y", "-Y"):
                u_sign = 1.0 if sdir == "+Y" else -1.0
                cy_mid = sy + u_sign * 0.03
                cy_top = sy + u_sign * 0.14
                # Outer cheek bezel & emerald rune strip
                bm_append_box(bm_stone_dk, (sx + v_cheek, cy_mid, z0 + 0.16), (0.016, 0.16, 0.09))
                bm_append_box(bm_rune,     (sx + v_cheek + side_s * 0.010, cy_mid, z0 + 0.16), (0.010, 0.11, 0.055))
                # Top curb glowing rune tablet
                bm_append_box(bm_rune,     (sx + v_top, cy_top, z1 + 0.048), (0.036, 0.065, 0.014))
            else:
                u_sign = 1.0 if sdir == "+X" else -1.0
                cx_mid = sx + u_sign * 0.03
                cx_top = sx + u_sign * 0.14
                bm_append_box(bm_stone_dk, (cx_mid, sy + v_cheek, z0 + 0.16), (0.16, 0.016, 0.09))
                bm_append_box(bm_rune,     (cx_mid, sy + v_cheek + side_s * 0.010, z0 + 0.16), (0.11, 0.010, 0.055))
                bm_append_box(bm_rune,     (cx_top, sy + v_top, z1 + 0.048), (0.065, 0.036, 0.014))

    # 4 Stepped Carved Gothic Corner Rune Piers at (+/-0.98, +/-0.98)
    # Size 0.34 x 0.34 -> spans [0.81..1.15], min distance from ALL 4 adjacent tile centers = 0.438m (> 0.41m base!)
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            px = sx * 0.98
            py = sy * 0.98
            # Mossy weathered base skirt strictly flush at z0
            bm_append_box(bm_moss,     (px, py, z0 + 0.045), (0.36, 0.36, 0.09), bevel=0.008)
            # Main carved gothic corner pier body
            bm_append_box(bm_stone_dk, (px, py, (z0 + 0.08 + z1) * 0.5), (0.31, 0.31, z1 - z0 - 0.08))
            # Projecting carved cornice cap (z = 0.434 .. 0.470, 2.8cm proud of dais top!)
            bm_append_box(bm_stone_lt, (px, py, z1 + 0.010), (0.34, 0.34, 0.036), bevel=0.007)
            # Recessed dark stone frame on top + Glowing Emerald Rune Medallion!
            bm_append_box(bm_stone_dk, (px, py, z1 + 0.034), (0.21, 0.21, 0.014))
            bm_append_box(bm_rune,     (px, py, z1 + 0.044), (0.155, 0.155, 0.012))
            # Inner dark gothic stone dot-frame inside the emerald medallion so it reads like a carved rune sigil!
            bm_append_box(bm_stone_dk, (px, py, z1 + 0.052), (0.075, 0.075, 0.008), rot_deg(0, 0, 45))
            bm_append_box(bm_rune,     (px, py, z1 + 0.058), (0.036, 0.036, 0.008))

            # Subtle mossy low flanking skirt bridging between corner pier and stair curbs (strictly outside dais!)
            bm_append_box(bm_moss, (sx * 0.70, sy * 1.055, z0 + 0.14), (0.24, 0.10, 0.28), bevel=0.008)
            bm_append_box(bm_moss, (sx * 1.055, sy * 0.70, z0 + 0.14), (0.10, 0.24, 0.28), bevel=0.008)

    objs.append(bm_to_obj(bm_stone_lt, "Dais_CornerCaps", mats["stone_light"]))
    objs.append(bm_to_obj(bm_stone_dk, "Dais_CornerPiers", mats["stone_dark"]))
    objs.append(bm_to_obj(bm_moss,     "Dais_MossSkirts",  mats["stone_moss"]))
    objs.append(bm_to_obj(bm_rune,     "Dais_EmeraldRunes", mats["emerald_rune"]))
    return objs


# ---------------------------------------------------------------------------
# 3. Twin Flanking Gothic Stone Balconies: Columns, Moss Cornices, Balustrades & Stairs
# ---------------------------------------------------------------------------

def build_flanking_balconies(mats):
    """
    Enhances West Balcony (1,4..5) and East Balcony (10,4..5):
      - Sculpted stone staircases descending into (1,6) and (10,3)
      - Mossy-green-tinted carved stone cornice band right under the deck edge
      - 4 carved cylindrical gothic corner columns with plinths & capitals hugging
        the vertical riser corners (below deck level, zero walkable encroachment)
      - Carved gothic stone balustrades strictly along outer edges (>= 0.445m
        from tile centers!) with stone balusters, molded rail & newel posts.
    """
    objs = []
    z0 = elev_z(0)
    z1 = elev_z(1)

    bm_lt = bmesh.new()
    bm_mid = bmesh.new()
    bm_dk = bmesh.new()
    bm_moss = bmesh.new()

    # West Balcony Staircase into (1,6) & East Balcony Staircase into (10,3)
    objs.extend(build_sculpted_staircase(
        "Balc_Stair_W", -4.50, -1.19, z0, z1, "+Y",
        width=0.76, mat=mats["stone_light"], steps=5, run=0.38,
        side_curbs=True, curb_mat=mats["stone_mid"],
    ))
    objs.extend(build_sculpted_staircase(
        "Balc_Stair_E", +4.50, +1.19, z0, z1, "-Y",
        width=0.76, mat=mats["stone_light"], steps=5, run=0.38,
        side_curbs=True, curb_mat=mats["stone_mid"],
    ))

    def add_balustrade_span(p0, p1, n_balusters):
        """Add stone plinth sill + turned stone balusters + molded top handrail between p0 and p1."""
        v0 = Vector((p0[0], p0[1], 0.0))
        v1 = Vector((p1[0], p1[1], 0.0))
        d = v1 - v0
        span = d.length
        if span < 0.05:
            return
        ang = math.atan2(d.y, d.x)
        rm = Matrix.Rotation(ang, 3, 'Z')
        mid = (v0 + v1) * 0.5

        # Lower rail curb (z1 .. z1+0.044)
        bm_append_box(bm_mid, (mid.x, mid.y, z1 + 0.022), (span, 0.048, 0.044), rm)
        # Upper molded stone handrail (z1+0.195 .. z1+0.242)
        bm_append_box(bm_lt,  (mid.x, mid.y, z1 + 0.218), (span + 0.02, 0.062, 0.046), rm, bevel=0.005)
        # Turned gothic stone balusters between lower & upper rails
        for i in range(n_balusters):
            t = (i + 0.5) / float(n_balusters)
            bp = v0.lerp(v1, t)
            bm_append_cyl(bm_lt, (bp.x, bp.y, z1 + 0.120), 0.017, 0.014, 0.152, segs=8)
            bm_append_cyl(bm_mid, (bp.x, bp.y, z1 + 0.118), 0.023, 0.023, 0.038, segs=8)

    def add_newel_post(px, py):
        bm_append_box(bm_mid, (px, py, z1 + 0.125), (0.072, 0.072, 0.250))
        bm_append_box(bm_lt,  (px, py, z1 + 0.264), (0.088, 0.088, 0.030), bevel=0.005)

    for side in (-1.0, 1.0):
        # West: bx in [-5.0, -4.0], stair on South (open South, rail on North/East/West)
        # East: bx in [+4.0, +5.0], stair on North (open North, rail on South/West/East)
        cx = side * 4.50
        inner_x = side * 4.022   # courtyard-facing edge (>= 0.448m from center +/-4.50)
        outer_x = side * 4.978   # wall-facing edge (>= 0.448m from center +/-4.50)
        closed_y = +0.978 if side < 0 else -0.978
        open_y   = -0.978 if side < 0 else +0.978

        # Mossy-green weathered carved under-cornice band around all 4 balcony sides (z = 0.34..0.432)
        for ex in (inner_x + (-0.015 if side < 0 else 0.015), outer_x + (0.015 if side < 0 else -0.015)):
            # Place slightly outside the 1x2 slab riser (at |bx|=4.005 and |bx|=4.995)
            pass
        # Cleanly wrap the 4 sides outside the slab riser (slab is [4.004..4.996] x [-0.996..+0.996])
        bm_append_box(bm_moss, (side * 4.50, 0.0, z1 - 0.052), (1.045, 2.045, 0.082), bevel=0.008)
        bm_append_box(bm_dk,   (side * 4.50, 0.0, z1 - 0.104), (1.015, 2.015, 0.028))

        # 6 Carved Gothic Support Columns tucked cleanly along balcony vertical corners & mid-span (below cornice!)
        col_ys = (-0.92, 0.0, +0.92)
        for cy in col_ys:
            for col_x in (side * 4.05, side * 4.95):
                # Square column base plinth
                bm_append_box(bm_mid, (col_x, cy, z0 + 0.042), (0.145, 0.145, 0.084), bevel=0.006)
                # Round stone shaft
                bm_append_cyl(bm_moss, (col_x, cy, (z0 + 0.08 + z1 - 0.13) * 0.5), 0.058, 0.052, (z1 - 0.13) - (z0 + 0.08), segs=10)
                # Flared gothic stone capital
                bm_append_frustum(bm_lt, (col_x, cy, z1 - 0.145), (0.11, 0.11), (0.155, 0.155), 0.062)

        # Courtyard-facing gothic blind arch lintels between the 3 columns under the balcony
        arch_x = side * 3.988
        facing = "+X" if side < 0 else "-X"
        for ay in (-0.46, +0.46):
            bm_append_gothic_arch_rib(bm_lt, (arch_x, ay, z0 + 0.02), 0.78, 0.30, 0.036, 0.034, facing_axis=facing)

        # Carved Stone Balustrades strictly >= 0.445m from tile centers (+/-4.5, +/-0.5)!
        # Long courtyard-facing rail (broken by mid newel post)
        add_balustrade_span((inner_x, -0.94), (inner_x, -0.04), 5)
        add_balustrade_span((inner_x, +0.04), (inner_x, +0.94), 5)
        # Outer wall-side rail
        add_balustrade_span((outer_x, -0.94), (outer_x, -0.04), 5)
        add_balustrade_span((outer_x, +0.04), (outer_x, +0.94), 5)
        # Closed end rail (North on West balcony, South on East balcony)
        add_balustrade_span((side * 4.06, closed_y), (side * 4.94, closed_y), 5)

        # 6 Corner & Mid Newel Posts
        for ny in (-0.965, 0.0, +0.965):
            add_newel_post(inner_x, ny)
            add_newel_post(outer_x, ny)

    objs.append(bm_to_obj(bm_lt,   "Balcony_StoneLight", mats["stone_light"]))
    objs.append(bm_to_obj(bm_mid,  "Balcony_StoneMid",   mats["stone_mid"]))
    objs.append(bm_to_obj(bm_dk,   "Balcony_StoneDark",  mats["stone_dark"]))
    objs.append(bm_to_obj(bm_moss, "Balcony_MossTrim",   mats["stone_moss"]))
    return objs


# ---------------------------------------------------------------------------
# 4. Blocking Landmarks: 2 Hooded Iron Doom-Monarch Statues + 2 Emerald Braziers
# ---------------------------------------------------------------------------

def build_doom_monarch_statues(mats):
    """
    2 Towering Sculpted Hooded Iron Doom-Monarch Guardian Statues at (3,3) & (8,3):
      - Carved gothic blind-arch square stone pedestal (z = -0.008..0.44)
      - Armored iron Doom-Monarch figure (z = 0.44..1.96) facing ~55 deg inward
        toward the central dais & South camera:
          * Armored boots, greaves, flowing sculpted verdigris-patina hooded cloak
          * Heroic iron cuirass, layered broad pauldrons, royal gold cloak clasps
            & belt buckle, bent articulated arms with gauntlets clasped over hilt
          * Deep pointed gothic hood framing the iconic angular Doom iron faceplate
            (brow, recessed eye slits, ventilated mouth grille) crowned by a
            spiked iron sovereign crown!
          * Massive vertical greatsword planted point-down into the pedestal front!
      - Strictly within <= 0.46m half-extent of each blocking tile!
    """
    objs = []
    z0 = elev_z(0)

    bm_st_lt = bmesh.new()
    bm_st_mid = bmesh.new()
    bm_st_dk = bmesh.new()
    bm_moss = bmesh.new()
    bm_iron = bmesh.new()
    bm_cloak = bmesh.new()
    bm_dark_iron = bmesh.new()
    bm_gold = bmesh.new()

    for idx, (gx, gy) in enumerate(STATUE_TILES):
        bx, by = tile_xy(gx, gy, W, H)
        # West statue faces East-Southeast (yaw=-60 deg from +Y -> actually +Y is North!
        # Let's define statue local +Y as FRONT facing direction:
        # Local +Y = front, +X = statue's left, +Z = up!
        # To face ESE (dx=+0.82, dy=-0.57): angle from +Y is -125 deg!
        # Wait: Rotation around Z by theta maps (0, 1) -> (-sin(theta), cos(theta)).
        # For West statue at (-2.5, +1.5): we want front vector = (+0.78, -0.62) -> -sin(t)=+0.78, cos(t)=-0.62 => t = -128 deg!
        # For East statue at (+2.5, +1.5): we want front vector = (-0.78, -0.62) -> -sin(t)=-0.78, cos(t)=-0.62 => t = +128 deg!
        yaw_deg = -128.0 if bx < 0 else +128.0
        rm = rot_deg(0.0, 0.0, yaw_deg)

        # ---- A. Carved Gothic Stone Pedestal (axis-aligned to tile, z = z0 .. z0+0.45) ----
        bm_append_box(bm_st_mid, (bx, by, z0 + 0.042), (0.84, 0.84, 0.084), bevel=0.010)
        bm_append_frustum(bm_moss, (bx, by, z0 + 0.080), (0.78, 0.78), (0.68, 0.68), 0.055)
        bm_append_box(bm_st_mid, (bx, by, z0 + 0.250), (0.62, 0.62, 0.230))
        # Recessed gothic pointed-arch panels on all 4 pedestal faces
        for fax, fdx, fdy in (("+Y", 0.0, 0.312), ("-Y", 0.0, -0.312), ("+X", 0.312, 0.0), ("-X", -0.312, 0.0)):
            sx_p = 0.44 if fax in ("+Y", "-Y") else 0.016
            sy_p = 0.016 if fax in ("+Y", "-Y") else 0.44
            bm_append_box(bm_st_dk, (bx + fdx, by + fdy, z0 + 0.245), (sx_p, sy_p, 0.175))
            bm_append_gothic_arch_rib(bm_st_lt, (bx + fdx * 1.03, by + fdy * 1.03, z0 + 0.155), 0.36, 0.175, 0.024, 0.024, facing_axis=fax)
        # Stepped pedestal cornice cap (top at z_ped = z0 + 0.448 = 0.440)
        bm_append_frustum(bm_st_lt, (bx, by, z0 + 0.362), (0.64, 0.64), (0.76, 0.76), 0.046)
        bm_append_box(bm_st_lt, (bx, by, z0 + 0.428), (0.78, 0.78, 0.042), bevel=0.008)

        z_ped = z0 + 0.448
        org = Vector((bx, by, z_ped))

        def wpt(lx, ly, lz):
            return org + rm @ Vector((lx, ly, lz))

        # ---- B. Armored Iron Boots, Greaves & Knee Poleyns ----
        for sx in (-1.0, 1.0):
            # Sabaton boot (wider commanding knight stance)
            bm_append_box(bm_iron, wpt(sx * 0.118, 0.055, 0.044), (0.115, 0.215, 0.088), rm, bevel=0.012)
            bm_append_box(bm_iron, wpt(sx * 0.118, 0.150, 0.034), (0.098, 0.080, 0.064), rm, bevel=0.010)
            # Greave calf + winged knee poleyn
            bm_append_cyl(bm_iron, wpt(sx * 0.115, 0.01, 0.25), 0.072, 0.082, 0.35, rm, segs=8)
            bm_append_sphere(bm_iron, wpt(sx * 0.115, 0.062, 0.43), (0.076, 0.068, 0.074), rm, u_segs=8, v_segs=5)
            # Armored thigh cuisse
            bm_append_cyl(bm_iron, wpt(sx * 0.115, 0.00, 0.57), 0.084, 0.092, 0.25, rm, segs=8)

        # ---- C. Floor-Length Sculpted Draped Hooded Cloak & Tunic ----
        # Sweeping regal forest-patina armored cloak fanning dramatically down to the pedestal!
        cloak_rings = [
            (0.0, -0.09, 0.01, 0.32, 0.21, 0.0),
            (0.0, -0.09, 0.30, 0.29, 0.19, 0.0),
            (0.0, -0.08, 0.62, 0.27, 0.17, 0.0),
            (0.0, -0.06, 0.90, 0.28, 0.17, 0.0),
            (0.0, -0.04, 1.12, 0.30, 0.17, 0.0),
        ]
        bm_append_loft(bm_cloak, cloak_rings, rot_mat3=rm, offset=org, segs=12, fold_amp=0.12, fold_freq=6)
        # Front green royal tunic tabard hanging between legs behind the greatsword
        bm_append_frustum(bm_cloak, wpt(0.0, 0.070, 0.22), (0.18, 0.045), (0.21, 0.055), 0.45, rm)
        # Green armored tunic waist & royal cape mantle draping over shoulders
        bm_append_box(bm_cloak, wpt(0.0, 0.02, 0.72), (0.31, 0.22, 0.16), rm, bevel=0.014)
        bm_append_frustum(bm_cloak, wpt(0.0, -0.02, 1.02), (0.48, 0.28), (0.30, 0.22), 0.16, rm, bevel=0.012)

        # ---- D. Heroic Broad Iron Cuirass, Belt, Massive Layered Pauldrons & Cloak Clasps ----
        # Broad commanding armored breastplate & backplate
        bm_append_frustum(bm_iron, wpt(0.0, 0.020, 0.75), (0.30, 0.21), (0.44, 0.26), 0.36, rm, bevel=0.018)
        # Sharp gothic vertical breastplate keel ridge
        bm_append_frustum(bm_iron, wpt(0.0, 0.145, 0.77), (0.10, 0.045), (0.16, 0.062), 0.32, rm, bevel=0.008)
        # Armored gorget throat guard
        bm_append_cyl(bm_iron, wpt(0.0, 0.02, 1.13), 0.155, 0.122, 0.080, rm, segs=10)
        # Heavy dark-iron waist belt + royal gold hexagonal Doom buckle + hip tassets!
        bm_append_box(bm_dark_iron, wpt(0.0, 0.02, 0.71), (0.34, 0.24, 0.068), rm, bevel=0.008)
        bm_append_cyl(bm_gold, wpt(0.0, 0.150, 0.71), 0.050, 0.050, 0.026, rm @ rot_deg(90, 0, 0), segs=6)
        for sx in (-1.0, 1.0):
            bm_append_box(bm_iron, wpt(sx * 0.165, 0.035, 0.62), (0.11, 0.16, 0.16), rm @ rot_deg(0, sx * -10, 0), bevel=0.008)
            # Signature twin circular gold Doom cloak clasps at collarbones
            bm_append_cyl(bm_gold, wpt(sx * 0.145, 0.142, 1.075), 0.048, 0.044, 0.026, rm @ rot_deg(80, 0, sx * -18), segs=8)
        bm_append_box(bm_gold, wpt(0.0, 0.146, 1.065), (0.22, 0.020, 0.024), rm)

        # Massive Layered Domed Iron Pauldrons + Articulated Arms Clasping Greatsword Pommel
        for sx in (-1.0, 1.0):
            # Heroic oversized domed gothic pauldrons + upper flange + spaulder plates
            bm_append_sphere(bm_iron, wpt(sx * 0.275, 0.00, 1.065), (0.138, 0.148, 0.112), rm @ rot_deg(0, sx * 18, 0), u_segs=8, v_segs=6)
            bm_append_box(bm_gold, wpt(sx * 0.285, 0.00, 1.005), (0.142, 0.172, 0.022), rm @ rot_deg(0, sx * 14, 0))
            bm_append_box(bm_iron, wpt(sx * 0.282, 0.00, 0.960), (0.130, 0.168, 0.080), rm @ rot_deg(0, sx * 12, 0), bevel=0.010)
            # Upper arm angled slightly forward
            bm_append_cyl(bm_iron, wpt(sx * 0.255, 0.052, 0.87), 0.068, 0.076, 0.23, rm @ rot_deg(-18, sx * -10, 0), segs=8)
            # Elbow cop
            bm_append_sphere(bm_iron, wpt(sx * 0.225, 0.105, 0.77), (0.068, 0.068, 0.068), rm, u_segs=8, v_segs=5)
            # Forearm vambrace sweeping inward to clasp the greatsword pommel at (0, 0.235, 0.86)!
            bm_append_cyl(bm_iron, wpt(sx * 0.138, 0.180, 0.815), 0.056, 0.064, 0.23, rm @ rot_deg(74, 0, sx * 52), segs=8)
            # Clenched armored iron gauntlet resting atop sword hilt/pommel
            bm_append_box(bm_iron, wpt(sx * 0.042, 0.235, 0.865 + (0.024 if sx > 0 else -0.024)), (0.086, 0.095, 0.072), rm, bevel=0.010)

        # ---- E. Sweeping Pointed Gothic Hood, Gleaming Angular Doom Faceplate & Spiked Sovereign Crown ----
        # Sculpted tapering pointed gothic hood hugging cleanly over the brow & sweeping back!
        hood_rings = [
            (0.0,  0.00, 1.14, 0.172, 0.168, 0.0),
            (0.0, -0.02, 1.23, 0.148, 0.162, 0.0),
            (0.0, -0.03, 1.31, 0.134, 0.152, 0.0),
            (0.0, -0.06, 1.37, 0.095, 0.115, -14.0),
            (0.0, -0.11, 1.40, 0.035, 0.045, -24.0),
        ]
        bm_append_loft(bm_cloak, hood_rings, rot_mat3=rm, offset=org, segs=10, fold_amp=0.06, fold_freq=4)
        # Forward pointed gothic hood brow framing the top of the iron mask
        bm_append_frustum(bm_cloak, wpt(0.0, 0.060, 1.30), (0.20, 0.12), (0.12, 0.08), 0.065, rm @ rot_deg(-10, 0, 0), bevel=0.008)
        # Dark recessed shadow cavity behind the faceplate
        bm_append_sphere(bm_dark_iron, wpt(0.0, 0.048, 1.258), (0.096, 0.095, 0.108), rm, u_segs=8, v_segs=6)
        # Gleaming Burnished-Steel Angular Doom Iron Faceplate (projecting sharply forward to catch key light!)
        bm_append_frustum(bm_iron, wpt(0.0, 0.108, 1.175), (0.094, 0.070), (0.126, 0.082), 0.162, rm, bevel=0.010)
        # Sharp scowling angled steel brow ridge
        bm_append_box(bm_iron, wpt(0.0, 0.146, 1.305), (0.134, 0.056, 0.034), rm @ rot_deg(-12, 0, 0), bevel=0.005)
        # Twin recessed dark menacing eye slits
        for sx in (-1.0, 1.0):
            bm_append_box(bm_dark_iron, wpt(sx * 0.035, 0.164, 1.278), (0.038, 0.018, 0.015), rm @ rot_deg(0, 0, sx * -12))
        # Iconic riveted vertical Doom mouth-grille plate
        bm_append_box(bm_dark_iron, wpt(0.0, 0.160, 1.216), (0.068, 0.018, 0.044), rm)
        for vx in (-0.020, 0.0, +0.020):
            bm_append_box(bm_iron, wpt(vx, 0.166, 1.216), (0.010, 0.014, 0.040), rm)

        # Bold Gothic Spiked Sovereign Crown seated tight over the brow & hood crest (matching concept art!)
        bm_append_cyl(bm_iron, wpt(0.0, 0.012, 1.358), 0.124, 0.138, 0.046, rm, segs=10)
        bm_append_cyl(bm_gold, wpt(0.0, 0.012, 1.338), 0.130, 0.130, 0.016, rm, segs=10)
        for sp_i in range(6):
            ang = sp_i * math.pi / 3.0 + math.pi / 6.0
            sx_c = math.cos(ang) * 0.126
            sy_c = 0.012 + math.sin(ang) * 0.126
            # Taller front royal spire & flaring crown spikes
            sp_h = 0.150 if (sp_i in (1, 2)) else 0.108
            tilt_out = Matrix.Rotation(ang, 3, 'Z') @ rot_deg(0, 18, 0)
            bm_append_cyl(bm_iron, wpt(sx_c * 1.05, sy_c + math.sin(ang) * 0.012, 1.376 + sp_h * 0.45), 0.025, 0.004, sp_h, rm @ tilt_out, segs=4)

        # ---- F. Massive Vertical Greatsword Planted Point-Down in Front of the Boots ----
        sw_y = 0.235
        # Broad gleaming fullered greatsword blade (z = 0.00 .. 0.74)
        bm_append_frustum(bm_iron, wpt(0.0, sw_y, 0.00), (0.024, 0.018), (0.102, 0.036), 0.74, rm)
        # Central dark fuller groove along blade
        bm_append_box(bm_dark_iron, wpt(0.0, sw_y + 0.018, 0.43), (0.024, 0.012, 0.48), rm)
        # Wide Ornate Gothic Crossguard with upturned royal gold quillons
        bm_append_box(bm_gold, wpt(0.0, sw_y, 0.748), (0.345, 0.052, 0.044), rm, bevel=0.006)
        for sx in (-1.0, 1.0):
            bm_append_box(bm_gold, wpt(sx * 0.170, sw_y, 0.774), (0.038, 0.050, 0.064), rm @ rot_deg(0, sx * -24, 0), bevel=0.005)
        # Leather-wrapped grip + heavy faceted royal gold pommel cradled beneath clasped gauntlets
        bm_append_cyl(bm_dark_iron, wpt(0.0, sw_y, 0.850), 0.026, 0.026, 0.180, rm, segs=8)
        bm_append_sphere(bm_gold, wpt(0.0, sw_y, 0.955), (0.050, 0.050, 0.046), rm, u_segs=8, v_segs=5)

    objs.append(bm_to_obj(bm_st_lt,     "Statues_PedestalLight", mats["stone_light"]))
    objs.append(bm_to_obj(bm_st_mid,    "Statues_PedestalMid",   mats["stone_mid"]))
    objs.append(bm_to_obj(bm_st_dk,     "Statues_PedestalDark",  mats["stone_dark"]))
    objs.append(bm_to_obj(bm_moss,      "Statues_PedestalMoss",  mats["stone_moss"]))
    objs.append(bm_to_obj(bm_iron,      "Statues_DoomIron",      mats["doom_iron"], smooth=True))
    objs.append(bm_to_obj(bm_cloak,     "Statues_DoomCloak",     mats["doom_cloak"], smooth=True))
    objs.append(bm_to_obj(bm_dark_iron, "Statues_DarkIron",      mats["wrought_iron"]))
    objs.append(bm_to_obj(bm_gold,      "Statues_RoyalGold",     mats["royal_gold"]))
    return objs


def build_emerald_cauldron_braziers(mats):
    """
    2 Tall Gothic Stone-and-Iron Cauldron Braziers at (3,6) & (8,6) blazing
    with vivid multi-tongue emerald arcane fire (strictly <= 0.46m half-extent!):
      - Carved gothic square stone pedestal with recessed lancet arch panels
        and glowing emerald rune inlay
      - Flared riveted wrought-iron cauldron bowl ringed with 6 gothic iron
        crown-fin prongs
      - Multi-tongue sculpted emerald flame core + outer emerald flame licks +
        translucent glowing emerald magic flame shroud!
    """
    objs = []
    z0 = elev_z(0)

    bm_st_lt = bmesh.new()
    bm_st_mid = bmesh.new()
    bm_st_dk = bmesh.new()
    bm_moss = bmesh.new()
    bm_iron = bmesh.new()
    bm_rune = bmesh.new()
    bm_core = bmesh.new()
    bm_flame = bmesh.new()
    bm_halo = bmesh.new()

    for idx, (gx, gy) in enumerate(BRAZIER_TILES):
        bx, by = tile_xy(gx, gy, W, H)

        # ---- A. Carved Gothic Square Stone Pedestal (z0 .. z0+0.72) ----
        bm_append_box(bm_st_mid, (bx, by, z0 + 0.044), (0.76, 0.76, 0.088), bevel=0.010)
        bm_append_frustum(bm_moss, (bx, by, z0 + 0.084), (0.68, 0.68), (0.56, 0.56), 0.075)
        bm_append_box(bm_st_mid, (bx, by, z0 + 0.370), (0.48, 0.48, 0.425))

        # Corner colonnette pilasters + 4 recessed gothic arch panels + glowing rune glyphs
        for sx in (-1.0, 1.0):
            for sy in (-1.0, 1.0):
                bm_append_cyl(bm_st_lt, (bx + sx * 0.232, by + sy * 0.232, z0 + 0.370), 0.036, 0.034, 0.425, segs=8)
        for fax, fdx, fdy in (("+Y", 0.0, 0.242), ("-Y", 0.0, -0.242), ("+X", 0.242, 0.0), ("-X", -0.242, 0.0)):
            sx_p = 0.32 if fax in ("+Y", "-Y") else 0.016
            sy_p = 0.016 if fax in ("+Y", "-Y") else 0.32
            bm_append_box(bm_st_dk, (bx + fdx, by + fdy, z0 + 0.365), (sx_p, sy_p, 0.310))
            bm_append_gothic_arch_rib(bm_st_lt, (bx + fdx * 1.04, by + fdy * 1.04, z0 + 0.215), 0.28, 0.30, 0.022, 0.024, facing_axis=fax)
            # Subtle glowing emerald arcane rune diamond centered inside each recessed arch
            rx_s = 0.068 if fax in ("+Y", "-Y") else 0.012
            ry_s = 0.012 if fax in ("+Y", "-Y") else 0.068
            bm_append_box(bm_rune, (bx + fdx * 1.05, by + fdy * 1.05, z0 + 0.355), (rx_s, ry_s, 0.088))

        # Flared gothic capital cornice
        bm_append_frustum(bm_moss, (bx, by, z0 + 0.578), (0.50, 0.50), (0.64, 0.64), 0.068)
        bm_append_box(bm_st_lt, (bx, by, z0 + 0.678), (0.68, 0.68, 0.066), bevel=0.010)

        # ---- B. Riveted Wrought-Iron Gothic Cauldron Bowl (z0+0.71 .. z0+1.12) ----
        z_bowl = z0 + 0.710
        # Iron pedestal foot collar
        bm_append_cyl(bm_iron, (bx, by, z_bowl + 0.035), 0.25, 0.20, 0.075, segs=12)
        # Main flared cauldron basin
        bm_append_cyl(bm_iron, (bx, by, z_bowl + 0.172), 0.19, 0.385, 0.225, segs=12)
        # Heavy riveted upper rim hoop
        bm_append_cyl(bm_iron, (bx, by, z_bowl + 0.295), 0.402, 0.415, 0.050, segs=12)
        # 6 Sculpted Gothic Iron Claw/Fin Ribs curving up outside the cauldron into bold crown spikes!
        for fi in range(6):
            ang = fi * math.pi / 3.0 + (math.pi / 6.0 if idx == 1 else 0.0)
            rm_f = Matrix.Rotation(ang, 3, 'Z')
            rib_pos = Vector((bx, by, z_bowl + 0.188)) + rm_f @ Vector((0.315, 0.0, 0.0))
            bm_append_box(bm_iron, rib_pos, (0.048, 0.052, 0.27), rm_f @ rot_deg(0, -34, 0), bevel=0.005)
            pr_pos = Vector((bx, by, z_bowl + 0.365)) + rm_f @ Vector((0.398, 0.0, 0.0))
            bm_append_frustum(bm_iron, pr_pos - Vector((0, 0, 0.055)), (0.052, 0.052), (0.012, 0.014), 0.165, rm_f @ rot_deg(0, 12, 0))

        # Glowing emerald arcane ember coal bed inside the bowl
        bm_append_sphere(bm_core, (bx, by, z_bowl + 0.285), (0.290, 0.290, 0.075), u_segs=10, v_segs=5)

        # ---- C. Wild Multi-Tongue Sculpted Vivid Emerald Arcane Fire (z0+0.98 .. z0+1.68) ----
        # NO bulbous outer teardrop dome hiding the tongues — crisp separate licking fire spires!
        zf = z_bowl + 0.275
        spin = 0.45 if idx == 0 else -0.45
        org_f = Vector((bx, by, zf))

        # 1. Blazing white-hot mint-emerald twisted heart spire + 3 inner leaping core licks
        bm_append_flame_tongue(bm_core, [
            (0.00, 0.00, 0.00, 0.135),
            (0.025, -0.02, 0.14, 0.095),
            (-0.030, 0.025, 0.29, 0.052),
            (0.015, 0.010, 0.44, 0.008),
        ], segs=5, rot_mat3=Matrix.Rotation(spin, 3, 'Z'), offset=org_f)
        for ci in range(3):
            ca = ci * 2.0 * math.pi / 3.0 + spin + 0.3
            bm_append_flame_tongue(bm_core, [
                (math.cos(ca) * 0.10, math.sin(ca) * 0.10, 0.00, 0.075),
                (math.cos(ca + 0.25) * 0.08, math.sin(ca + 0.25) * 0.08, 0.16, 0.045),
                (math.cos(ca + 0.45) * 0.03, math.sin(ca + 0.45) * 0.03, 0.30, 0.007),
            ], segs=5, offset=org_f)

        # 2. Central tall twisting pure-emerald flame spire leaping high above the cauldron!
        bm_append_flame_tongue(bm_flame, [
            (0.00, 0.00, 0.02, 0.165),
            (0.045, 0.030, 0.20, 0.115),
            (-0.055, 0.040, 0.40, 0.065),
            (0.030, -0.025, 0.56, 0.026),
            (-0.010, 0.010, 0.68, 0.006),
        ], segs=5, rot_mat3=Matrix.Rotation(spin, 3, 'Z'), offset=org_f)

        # 3. 6 Wild curling outer emerald flame tongues licking up & outward with clear negative space!
        for ti in range(6):
            ta = ti * math.pi / 3.0 + spin
            ca, sa = math.cos(ta), math.sin(ta)
            ca2, sa2 = math.cos(ta + 0.42), math.sin(ta + 0.42)
            ca3, sa3 = math.cos(ta + 0.72), math.sin(ta + 0.72)
            th = 0.50 if (ti % 2 == 0) else 0.36
            bm_append_flame_tongue(bm_flame, [
                (ca * 0.18, sa * 0.18, 0.00, 0.090),
                (ca * 0.26, sa * 0.26, th * 0.34, 0.068),
                (ca2 * 0.20, sa2 * 0.20, th * 0.70, 0.034),
                (ca3 * 0.11, sa3 * 0.11, th, 0.006),
            ], segs=5, offset=org_f)

        # 4. Subtle low translucent magical glow wisps flaring gently from the cauldron rim (never hiding tips!)
        for hi in range(3):
            ha = hi * 2.0 * math.pi / 3.0 - spin
            bm_append_flame_tongue(bm_halo, [
                (math.cos(ha) * 0.16, math.sin(ha) * 0.16, 0.02, 0.14),
                (math.cos(ha + 0.3) * 0.14, math.sin(ha + 0.3) * 0.14, 0.22, 0.085),
                (math.cos(ha + 0.5) * 0.06, math.sin(ha + 0.5) * 0.06, 0.42, 0.010),
            ], segs=5, offset=org_f)

    objs.append(bm_to_obj(bm_st_lt,  "Braziers_StoneLight",   mats["stone_light"]))
    objs.append(bm_to_obj(bm_st_mid, "Braziers_StoneMid",     mats["stone_mid"]))
    objs.append(bm_to_obj(bm_st_dk,  "Braziers_StoneDark",    mats["stone_dark"]))
    objs.append(bm_to_obj(bm_moss,   "Braziers_StoneMoss",    mats["stone_moss"]))
    objs.append(bm_to_obj(bm_iron,   "Braziers_IronBowl",     mats["wrought_iron"]))
    objs.append(bm_to_obj(bm_rune,   "Braziers_PedestalRune", mats["emerald_rune"]))
    objs.append(bm_to_obj(bm_core,   "Braziers_FlameCore",    mats["emerald_core"], smooth=True))
    objs.append(bm_to_obj(bm_flame,  "Braziers_FlameEmerald", mats["emerald_flame"], smooth=True))
    objs.append(bm_to_obj(bm_halo,   "Braziers_FlameHalo",    mats["emerald_halo"], smooth=True))
    return objs


# ---------------------------------------------------------------------------
# 5. Outer Carved Gothic Blind-Arcade Plinth, Stepped Ruined Castle Walls,
#    Side Doorway Alcoves, Draped Latverian Banners & Amber/Emerald Sconces
# ---------------------------------------------------------------------------

def build_castle_rim_walls_and_decor(mats):
    """
    Constructs the museum-grade Castle Doom outer perimeter strictly outside the
    playable 12x10 grid (|bx| > 6.06 or |by| > 5.06):
      - Dark recessed floor under-tray & mortar curb at z = SLAB_BOT_Z .. -0.032
      - Carved Gothic Pointed-Arch Blind-Arcade Stone Plinth (44 lancet bays!)
        wrapping ALL 4 sides from z = -0.380 .. +0.065
      - Stepped Ruined Crenellated Castle Walls along West, North (with dramatic
        open North-center breach!), and East rims peaking at NW/NE bastions ~1.24m
      - Low carved stone parapet on the South front edge (strictly z <= 0.138m!)
        with 2 front Latverian banners draped down the outer South gothic plinth
      - Twin Carved Gothic Pointed-Arch Doorway Alcoves on West & East walls
        directly behind the flanking balconies
      - 6 Draped Forest-Green-and-Gold Royal Latverian Banners with sculpted 3D
        golden winged crests + 6 warm amber torch sconces + 4 emerald wall sconces!
    """
    objs = []
    hw = W * 0.5  # 6.0
    hh = H * 0.5  # 5.0

    bm_wall_tex = bmesh.new()   # Textured PBR ashlar castle walls (box UVs!)
    bm_st_lt = bmesh.new()      # Carved gothic arch ribs, coping caps, merlon tops
    bm_st_mid = bmesh.new()     # Plinth base, bastions, buttresses
    bm_st_dk = bmesh.new()      # Recessed arcade panels, dark gothic door alcoves, under-tray
    bm_moss = bmesh.new()       # Weathered moss accents on walls & doorway arches
    bm_iron = bmesh.new()       # Door iron studs/hinges, banner rods, sconce brackets
    bm_green = bmesh.new()      # Royal forest-green velvet banners
    bm_gold = bmesh.new()       # Banner gold border trims, finials & 3D winged crests!
    bm_em_core = bmesh.new()
    bm_em_flm = bmesh.new()
    bm_am_core = bmesh.new()
    bm_am_flm = bmesh.new()

    # ---- A. Solid Recessed Under-Tray & Perimeter Mortar Base (z = -0.380 .. -0.032) ----
    # Covers underneath the entire board & outer plinth with zero gaps and zero Z-fighting!
    bm_append_box(bm_st_dk, (0.0, 0.0, (SLAB_BOT_Z - 0.032) * 0.5), (W + 1.24, H + 1.24, (-0.032) - SLAB_BOT_Z))

    # ---- B. Carved Gothic Blind-Arcade Stone Plinth (ALL 4 outer sides, z = -0.380 .. +0.065) ----
    # Outer plinth face at |bx| = 6.62, |by| = 5.62; inner wall face at |bx| = 6.16, |by| = 5.16
    # Base projecting foot molding (z = -0.380 .. -0.312)
    bm_append_box(bm_st_mid, (0.0, -(hh + 0.38), -0.346), (W + 1.42, 0.64, 0.068), bevel=0.012)
    bm_append_box(bm_st_mid, (0.0, +(hh + 0.38), -0.346), (W + 1.42, 0.64, 0.068), bevel=0.012)
    bm_append_box(bm_st_mid, (-(hw + 0.38), 0.0, -0.346), (0.64, H + 0.12, 0.068), bevel=0.012)
    bm_append_box(bm_st_mid, (+(hw + 0.38), 0.0, -0.346), (0.64, H + 0.12, 0.068), bevel=0.012)

    # Plinth core wall band (z = -0.312 .. +0.018)
    bm_append_box(bm_wall_tex, (0.0, -(hh + 0.355), -0.147), (W + 1.24, 0.52, 0.330))
    bm_append_box(bm_wall_tex, (0.0, +(hh + 0.355), -0.147), (W + 1.24, 0.52, 0.330))
    bm_append_box(bm_wall_tex, (-(hw + 0.355), 0.0, -0.147), (0.52, H + 0.18, 0.330))
    bm_append_box(bm_wall_tex, (+(hw + 0.355), 0.0, -0.147), (0.52, H + 0.18, 0.330))

    # Projecting upper gothic plinth stringcourse cornice (z = +0.018 .. +0.065)
    bm_append_box(bm_st_lt, (0.0, -(hh + 0.37), 0.0415), (W + 1.36, 0.58, 0.047), bevel=0.008)
    bm_append_box(bm_st_lt, (0.0, +(hh + 0.37), 0.0415), (W + 1.36, 0.58, 0.047), bevel=0.008)
    bm_append_box(bm_st_lt, (-(hw + 0.37), 0.0, 0.0415), (0.58, H + 0.16, 0.047), bevel=0.008)
    bm_append_box(bm_st_lt, (+(hw + 0.37), 0.0, 0.0415), (0.58, H + 0.16, 0.047), bevel=0.008)

    # Sculpted Gothic Pointed-Arch Blind Arcade along ALL 4 outer plinth faces!
    # South & North: 12 lancet bays (bx = -5.5 .. +5.5); West & East: 10 bays (by = -4.5 .. +4.5)
    arch_z0 = -0.308
    arch_h = 0.295
    for sy_s, fax in ((-1.0, "-Y"), (+1.0, "+Y")):
        y_face = sy_s * (hh + 0.625)
        for i in range(W):
            ax = -hw + 0.5 + i
            # Recessed dark pointed-arch niche backing (offset 0.012 proud of wall, behind protruding stone ribs)
            bm_append_box(bm_st_dk, (ax, y_face, arch_z0 + 0.135), (0.76, 0.018, 0.255))
            # Sculpted outer pointed lancet arch rib
            bm_append_gothic_arch_rib(bm_st_lt, (ax, y_face + sy_s * 0.022, arch_z0), 0.74, arch_h, 0.042, 0.044, facing_axis=fax)
            # Delicate inner gothic mullion tracery stem inside each bay
            bm_append_box(bm_st_mid, (ax, y_face + sy_s * 0.014, arch_z0 + 0.095), (0.036, 0.024, 0.185))
        # Vertical mullion piers between every bay
        for i in range(W + 1):
            px = -hw + i
            bm_append_box(bm_st_lt, (px, y_face + sy_s * 0.028, arch_z0 + 0.155), (0.095, 0.056, 0.315), bevel=0.006)

    for sx_s, fax in ((-1.0, "-X"), (+1.0, "+X")):
        x_face = sx_s * (hw + 0.625)
        for j in range(H):
            ay = -hh + 0.5 + j
            bm_append_box(bm_st_dk, (x_face, ay, arch_z0 + 0.135), (0.018, 0.76, 0.255))
            bm_append_gothic_arch_rib(bm_st_lt, (x_face + sx_s * 0.022, ay, arch_z0), 0.74, arch_h, 0.042, 0.044, facing_axis=fax)
            bm_append_box(bm_st_mid, (x_face + sx_s * 0.014, ay, arch_z0 + 0.095), (0.024, 0.036, 0.185))
        for j in range(H + 1):
            py = -hh + j
            bm_append_box(bm_st_lt, (x_face + sx_s * 0.028, py, arch_z0 + 0.155), (0.056, 0.095, 0.315), bevel=0.006)

    # 4 Corner Buttress Plinth Pedestals (stepped out proud of the arcade walls -> zero coplanar overlap!)
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            cx = sx * (hw + 0.40)
            cy = sy * (hh + 0.40)
            bm_append_box(bm_st_mid, (cx, cy, -0.155), (0.64, 0.64, 0.450), bevel=0.012)
            bm_append_box(bm_st_lt,  (cx, cy, +0.052), (0.68, 0.68, 0.056), bevel=0.008)

    # ---- C. Low South Front Ruined Parapet (STRICTLY z <= 0.138m across ALL by < -5.0!) ----
    # Sculpted broken crenellation stubs & stepped weathered coping blocks dipping open in South center!
    south_segments = [
        (-5.98, -4.65, 0.124),
        (-4.65, -3.35, 0.112),
        (-3.35, -2.15, 0.092),
        (+2.15, +3.35, 0.092),
        (+3.35, +4.65, 0.112),
        (+4.65, +5.98, 0.124),
    ]
    for x0, x1, zt in south_segments:
        h_seg = zt - 0.062
        bm_append_box(bm_wall_tex, ((x0 + x1) * 0.5, -(hh + 0.38), 0.062 + h_seg * 0.5), (x1 - x0 - 0.02, 0.42, h_seg))
        bm_append_box(bm_st_lt,    ((x0 + x1) * 0.5, -(hh + 0.38), zt - 0.006), (x1 - x0, 0.46, 0.018), bevel=0.004)
    # Ruined low stone merlon stubs & fractured ashlar parapet blocks along SW/SE flanks (strictly <= 0.138m!)
    for sx_s in (-1.0, 1.0):
        for mx, mz in ((5.55, 0.136), (4.85, 0.134), (4.10, 0.128), (3.45, 0.120), (2.75, 0.106)):
            bm_append_box(bm_st_mid, (sx_s * mx, -(hh + 0.38), (0.095 + mz) * 0.5), (0.34, 0.44, mz - 0.095), bevel=0.004)
        bm_append_box(bm_st_mid, (sx_s * 2.18, -(hh + 0.38), 0.088), (0.24, 0.32, 0.044), rot_deg(0, 0, sx_s * 12), bevel=0.006)
        bm_append_box(bm_st_lt,  (sx_s * 1.92, -(hh + 0.37), 0.078), (0.18, 0.24, 0.028), rot_deg(0, 0, -sx_s * 9), bevel=0.004)
    # Low SW & SE corner bollard caps (strictly z <= 0.138m!)
    for sx in (-1.0, 1.0):
        bm_append_box(bm_st_mid, (sx * (hw + 0.40), -(hh + 0.40), 0.102), (0.62, 0.62, 0.066), bevel=0.008)
        bm_append_box(bm_st_lt,  (sx * (hw + 0.40), -(hh + 0.40), 0.130), (0.66, 0.66, 0.016), bevel=0.004)

    # ---- D. NW & NE Corner Castle Bastion Towers (z = 0.06 .. 1.24m) ----
    for sx in (-1.0, 1.0):
        cx = sx * (hw + 0.40)
        cy = +(hh + 0.40)
        # Tall square corner bastion shaft (proud of curtain walls -> zero Z-fighting!)
        bm_append_box(bm_wall_tex, (cx, cy, 0.62), (0.64, 0.64, 1.12))
        # Mid-height weathered stone stringcourse
        bm_append_box(bm_moss, (cx, cy, 0.72), (0.68, 0.68, 0.055), bevel=0.008)
        # Overhanging bastion cornice crown (inner edge at 6.40 - 0.35 = 6.05 > 6.04!)
        bm_append_box(bm_st_lt, (cx, cy, 1.18), (0.70, 0.70, 0.068), bevel=0.010)
        # 4 Corner crenellation merlons atop each bastion (z = 1.21 .. 1.29)
        for mx in (-0.21, 0.21):
            for my in (-0.21, 0.21):
                bm_append_box(bm_st_mid, (cx + mx, cy + my, 1.245), (0.20, 0.20, 0.082), bevel=0.006)

    # ---- E. North Stepped Ruined Crenellated Castle Wall (Open Center Breach!) ----
    # Matches concept art: tall crenellated wings stepping down in jagged ashlar courses to open center!
    north_wall_y = +(hh + 0.38)
    north_wall_t = 0.42
    # (x_start, x_end, z_top, has_merlons) for West half; mirrored cleanly for East half!
    north_half_courses = [
        (-6.02, -4.85, 1.10, True),
        (-4.85, -3.10, 1.02, True),
        (-3.10, -2.50, 0.84, False),
        (-2.50, -1.98, 0.60, False),
        (-1.98, -1.52, 0.38, False),
        (-1.52, -1.12, 0.20, False),
    ]
    for side_s in (-1.0, 1.0):
        for x0_raw, x1_raw, zt, merlons in north_half_courses:
            xa = x0_raw if side_s < 0 else -x1_raw
            xb = x1_raw if side_s < 0 else -x0_raw
            xm = (xa + xb) * 0.5
            wl = abs(xb - xa)
            wh = zt - 0.062
            bm_append_box(bm_wall_tex, (xm, north_wall_y, 0.062 + wh * 0.5), (wl - 0.012, north_wall_t, wh))
            # Carved coping slab on top of each ruined step
            bm_append_box(bm_st_lt, (xm, north_wall_y, zt + 0.016), (wl + 0.01, north_wall_t + 0.04, 0.036), bevel=0.006)
            if merlons:
                # 2 Crenellation merlons along the high wall section
                n_m = max(1, int(wl // 0.62))
                for mi in range(n_m):
                    mx = xa + (mi + 0.5) * (wl / n_m)
                    bm_append_box(bm_st_mid, (mx, north_wall_y, zt + 0.088), (0.34, north_wall_t + 0.02, 0.115), bevel=0.007)
                    bm_append_box(bm_st_lt,  (mx, north_wall_y, zt + 0.152), (0.37, north_wall_t + 0.05, 0.024), bevel=0.004)
        # Subtle ruined loose stone rubble steps hugging the inner breach edge (strictly by > 5.06!)
        bm_append_box(bm_moss, (side_s * 1.48, north_wall_y - 0.15, 0.14), (0.28, 0.18, 0.15), rot_deg(0, 0, side_s * 12), bevel=0.008)

    # Low stone sill across North center breach (bx in [-1.12, +1.12])
    bm_append_box(bm_st_mid, (0.0, north_wall_y, 0.082), (2.22, 0.42, 0.042), bevel=0.006)

    # ---- F. West & East Stepped Ruined Castle Walls + Central Gothic Arched Doorway Alcoves ----
    # Starts cleanly at y0 = -4.96 so South front edge (by < -5.00) stays strictly <= 0.14m!
    side_courses = [
        (-4.96, -4.40, 0.26, False),
        (-4.40, -3.72, 0.48, False),
        (-3.72, -2.95, 0.74, True),
        (-2.95, -1.05, 0.98, True),
        (-1.05, +1.05, 1.18, True),   # Tall gothic arched doorway gable section behind balcony!
        (+1.05, +3.10, 1.04, True),
        (+3.10, +5.02, 1.12, True),
    ]
    for sx in (-1.0, 1.0):
        wx = sx * (hw + 0.38)
        wt = 0.42
        for y0, y1, zt, merlons in side_courses:
            ym = (y0 + y1) * 0.5
            wl = y1 - y0
            wh = zt - 0.062
            bm_append_box(bm_wall_tex, (wx, ym, 0.062 + wh * 0.5), (wt, wl - 0.012, wh))
            bm_append_box(bm_st_lt, (wx, ym, zt + 0.016), (wt + 0.04, wl + 0.01, 0.036), bevel=0.006)
            if merlons:
                n_m = max(1, int(wl // 0.72))
                for mi in range(n_m):
                    my = y0 + (mi + 0.5) * (wl / n_m)
                    bm_append_box(bm_st_mid, (wx, my, zt + 0.088), (wt + 0.02, 0.36, 0.115), bevel=0.007)
                    bm_append_box(bm_st_lt,  (wx, my, zt + 0.152), (wt + 0.05, 0.39, 0.024), bevel=0.004)

        # ---- Carved Gothic Pointed-Arch Doorway Alcove Behind Each Balcony (by = 0.0) ----
        # Inner wall face sits at |bx| = 6.17 -> doorway projects cleanly to |bx| = 6.11 (safely > 6.06!)
        in_dir = -sx  # +1 on West wall (facing +X into courtyard), -1 on East wall (facing -X)
        x_in = sx * (hw + 0.155)
        facing_in = "+X" if sx < 0 else "-X"

        # Framing gothic buttress jamb piers flanking the arched doorway
        for dy in (-0.64, +0.64):
            bm_append_box(bm_st_lt, (x_in, dy, 0.56), (0.068, 0.18, 1.04), bevel=0.008)
            bm_append_box(bm_moss,  (x_in, dy, 1.09), (0.082, 0.21, 0.055), bevel=0.006)

        # Deeply recessed dark iron-studded double gothic doorway panel (at |bx| = 6.165)
        bm_append_box(bm_st_dk, (sx * (hw + 0.165), 0.0, 0.52), (0.024, 1.08, 0.92))
        # Vertical center seam & horizontal iron strap hinges across the gothic double doors
        bm_append_box(bm_iron, (sx * (hw + 0.150), 0.0, 0.52), (0.022, 0.036, 0.88))
        for hz in (0.24, 0.52, 0.78):
            bm_append_box(bm_iron, (sx * (hw + 0.150), 0.0, hz), (0.020, 0.98, 0.038))
        # Twin iron ring door knockers
        for dy in (-0.18, +0.18):
            bm_append_cyl(bm_gold, (sx * (hw + 0.140), dy, 0.46), 0.038, 0.038, 0.018, rot_deg(0, 90, 0), segs=8)

        # Double concentric pointed gothic stone archway moldings framing the doorway!
        bm_append_gothic_arch_rib(bm_st_lt,  (x_in + in_dir * 0.012, 0.0, 0.06), 1.14, 1.04, 0.055, 0.072, facing_axis=facing_in)
        bm_append_gothic_arch_rib(bm_moss,   (x_in + in_dir * 0.002, 0.0, 0.06), 0.96, 0.94, 0.042, 0.050, facing_axis=facing_in)

    # ---- G. 6 Draped Forest-Green-and-Gold Royal Latverian Banners with 3D Winged Crests ----
    def add_latverian_banner(pos_xyz, facing_axis, width=0.46, height=0.68):
        """
        Sculpt a draped Royal Latverian Forest-Green & Gold Banner with:
          - Iron mounting rod & twin gold finials
          - Swallowtail/chevron pointed forest-green cloth with vertical pleats
          - Gold trim side & chevron border bars
          - Sculpted 3D Golden Winged Latverian Crest emblem centered on the cloth!
        Local coords: +X along banner width, +Y outward normal, +Z up from banner top!
        """
        if facing_axis == "+Y":
            rot = rot_deg(0, 0, 0)
        elif facing_axis == "-Y":
            rot = rot_deg(0, 0, 180)
        elif facing_axis == "+X":
            rot = rot_deg(0, 0, -90)
        else:  # "-X"
            rot = rot_deg(0, 0, 90)
        org = Vector(pos_xyz)

        def bpt(lx, ly, lz):
            return org + rot @ Vector((lx, ly, lz))

        # Horizontal wrought-iron crossbar & gold finials
        bm_append_cyl(bm_iron, bpt(0.0, 0.012, 0.0), 0.016, 0.016, width + 0.14, rot @ rot_deg(0, 90, 0), segs=6)
        for sx in (-1.0, 1.0):
            bm_append_sphere(bm_gold, bpt(sx * (width * 0.5 + 0.075), 0.012, 0.0), (0.028, 0.024, 0.024), rot, u_segs=6, v_segs=4)

        # Draped banner cloth body (pointed heraldic shield-tip bottom!)
        hw_b = width * 0.5
        tip_z = -height
        sh_z = -height * 0.76
        # Build as extruded vertical polygon along local Y (thickness 0.020m, proud of wall!)
        # Using bm_append_prism in XY then rotating X->X, Y->Z, Z->Y via rot_deg(90, 0, 0):
        # Wait: rot_deg(90, 0, 0) maps (x, y, z) -> (x, -z, y)!
        # So if pts_2d = (u, v) in XY and z in [0, depth], then after rot_deg(90, 0, 0),
        # world local = (u, -z, v)! Thus z in [-0.022, 0.0] maps to local y in [0.0, +0.022]!
        cloth_pts = [
            (-hw_b, 0.0),
            (-hw_b, sh_z),
            (0.0, tip_z),
            (+hw_b, sh_z),
            (+hw_b, 0.0),
        ]
        bm_append_prism(bm_green, cloth_pts, -0.022, 0.0, rot_mat3=rot @ rot_deg(90, 0, 0), offset=org)

        # Gold border trim strips along top, left, right, and pointed bottom chevron (offset +0.008 proud of cloth!)
        bm_append_box(bm_gold, bpt(0.0, 0.026, -0.022), (width + 0.01, 0.012, 0.026), rot)
        for sx in (-1.0, 1.0):
            bm_append_box(bm_gold, bpt(sx * (hw_b - 0.016), 0.026, sh_z * 0.5), (0.024, 0.012, abs(sh_z)), rot)
            # Angled chevron gold hem
            ch_dx = hw_b
            ch_dz = tip_z - sh_z
            ch_len = math.hypot(ch_dx, ch_dz)
            ch_ang = math.atan2(ch_dz, -sx * ch_dx)
            bm_append_box(
                bm_gold,
                bpt(sx * hw_b * 0.5, 0.026, (sh_z + tip_z) * 0.5),
                (ch_len, 0.012, 0.024),
                rot @ Matrix.Rotation(-ch_ang, 3, 'Y'),
            )

        # Sculpted 3D Golden Winged Latverian Crest Emblem centered on the banner!
        zc = -height * 0.40
        sc = width * 0.65
        crest_pts = [
            (0.0,         zc + sc * 0.28),
            (-sc * 0.14,  zc + sc * 0.14),
            (-sc * 0.44,  zc + sc * 0.30),
            (-sc * 0.34,  zc - sc * 0.04),
            (-sc * 0.16,  zc - sc * 0.06),
            (0.0,         zc - sc * 0.30),
            (+sc * 0.16,  zc - sc * 0.06),
            (+sc * 0.34,  zc - sc * 0.04),
            (+sc * 0.44,  zc + sc * 0.30),
            (+sc * 0.14,  zc + sc * 0.14),
        ]
        bm_append_prism(bm_gold, crest_pts, -0.034, -0.020, rot_mat3=rot @ rot_deg(90, 0, 0), offset=org)

    # 2 North Inner Wall Banners (strictly at by = +5.15, facing South "-Y" into courtyard!)
    add_latverian_banner((-3.75, +(hh + 0.155), 0.96), "-Y", width=0.54, height=0.72)
    add_latverian_banner((+3.75, +(hh + 0.155), 0.96), "-Y", width=0.54, height=0.72)

    # 2 Tall West & East Inner Wall Banners south of the balconies (strictly |bx| = 6.155!)
    add_latverian_banner((-(hw + 0.155), -2.05, 0.94), "+X", width=0.56, height=0.76)
    add_latverian_banner((+(hw + 0.155), -2.05, 0.94), "-X", width=0.56, height=0.76)

    # 2 Front South Outer Plinth Banners draping boldly DOWN the gothic blind-arcade plinth (z <= +0.078!)
    add_latverian_banner((-3.15, -(hh + 0.695), 0.068), "-Y", width=0.54, height=0.42)
    add_latverian_banner((+3.15, -(hh + 0.695), 0.068), "-Y", width=0.54, height=0.42)

    # ---- H. 6 Warm Amber Iron Torch Sconces + 4 Vivid Emerald Wall Flame Sconces ----
    def add_wall_sconce(pos_xyz, facing_axis, is_emerald=False):
        """
        Mount a carved wrought-iron gothic torch/flame sconce strictly outside the playable grid.
        `pos_xyz` is on the wall inner face (|bx|=6.185 or |by|=5.185); projects 0.058m inward
        so even the outer rim of the flame cup stays strictly outside |bx| >= 6.05 / |by| >= 5.05!
        """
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

        # Carved stone wall corbel + iron backplate & bracket arm
        bm_append_box(bm_st_lt, spt(0.0, 0.025, -0.095), (0.115, 0.065, 0.060), rot, bevel=0.005)
        bm_append_box(bm_iron,  spt(0.0, 0.010, -0.01),  (0.080, 0.022, 0.16), rot, bevel=0.004)
        bm_append_box(bm_iron,  spt(0.0, 0.038, -0.035), (0.032, 0.068, 0.032), rot)

        if is_emerald:
            # Flared iron gothic flame cup + vivid dual-tongue glowing emerald fire!
            bm_append_cyl(bm_iron, spt(0.0, 0.058, 0.01), 0.034, 0.072, 0.105, rot, segs=8)
            bm_append_cyl(bm_iron, spt(0.0, 0.058, 0.062), 0.078, 0.080, 0.018, rot, segs=8)
            f_org = spt(0.0, 0.058, 0.062)
            bm_append_flame_tongue(bm_em_core, [
                (0.0, 0.0, 0.0, 0.050), (0.008, 0.0, 0.09, 0.032), (0.0, 0.0, 0.18, 0.006),
            ], segs=5, offset=f_org)
            bm_append_flame_tongue(bm_em_flm, [
                (0.0, 0.0, 0.0, 0.070), (-0.014, 0.010, 0.12, 0.048), (0.010, -0.006, 0.23, 0.020), (0.0, 0.0, 0.29, 0.006),
            ], segs=5, offset=f_org)
            bm_append_flame_tongue(bm_em_flm, [
                (0.03, 0.0, 0.0, 0.040), (0.045, 0.012, 0.10, 0.024), (0.020, 0.005, 0.20, 0.005),
            ], segs=4, offset=f_org)
        else:
            # Tall iron medieval torch stem + blazing warm amber dual-tongue fire!
            bm_append_cyl(bm_iron, spt(0.0, 0.056, 0.01), 0.022, 0.042, 0.195, rot, segs=7)
            bm_append_cyl(bm_iron, spt(0.0, 0.056, 0.108), 0.054, 0.058, 0.022, rot, segs=7)
            f_org = spt(0.0, 0.056, 0.112)
            bm_append_flame_tongue(bm_am_core, [
                (0.0, 0.0, 0.0, 0.042), (0.006, 0.0, 0.08, 0.026), (0.0, 0.0, 0.16, 0.005),
            ], segs=5, offset=f_org)
            bm_append_flame_tongue(bm_am_flm, [
                (0.0, 0.0, 0.0, 0.062), (-0.010, 0.008, 0.11, 0.040), (0.008, 0.0, 0.21, 0.016), (0.0, 0.0, 0.26, 0.005),
            ], segs=5, offset=f_org)

    # 2 Warm Amber Torches flanking the North wall banners (exact concept-art placement!)
    add_wall_sconce((-4.65, +(hh + 0.185), 0.78), "-Y", is_emerald=False)
    add_wall_sconce((+4.65, +(hh + 0.185), 0.78), "-Y", is_emerald=False)

    # West & East Walls (North-to-South alternating Amber -> Emerald -> [Doorway] -> [Banner] -> Emerald -> Amber!)
    for sx, fax in ((-1.0, "+X"), (+1.0, "-X")):
        add_wall_sconce((sx * (hw + 0.185), +3.85, 0.80), fax, is_emerald=False)  # NW/NE warm amber torch
        add_wall_sconce((sx * (hw + 0.185), +2.25, 0.70), fax, is_emerald=True)   # North-of-balcony emerald sconce
        add_wall_sconce((sx * (hw + 0.185), -2.85, 0.56), fax, is_emerald=True)   # South-of-banner emerald sconce
        add_wall_sconce((sx * (hw + 0.185), -3.95, 0.34), fax, is_emerald=False)  # SW/SE warm amber torch

    objs.append(bm_to_obj(bm_wall_tex, "Rim_CastleWalls",     mats["wall_pbr"], box_uv_scale=1.35))
    objs.append(bm_to_obj(bm_st_lt,    "Rim_GothicArcade",    mats["stone_light"]))
    objs.append(bm_to_obj(bm_st_mid,   "Rim_PlinthMasonry",   mats["stone_mid"]))
    objs.append(bm_to_obj(bm_st_dk,    "Rim_RecessedNiches",  mats["stone_dark"]))
    objs.append(bm_to_obj(bm_moss,     "Rim_MossPatina",      mats["stone_moss"]))
    objs.append(bm_to_obj(bm_iron,     "Rim_WroughtIron",     mats["wrought_iron"]))
    objs.append(bm_to_obj(bm_green,    "Rim_LatveriaBanners", mats["banner_green"]))
    objs.append(bm_to_obj(bm_gold,     "Rim_BannerGoldCrest", mats["royal_gold"]))
    objs.append(bm_to_obj(bm_em_core,  "Rim_EmeraldCore",     mats["emerald_core"], smooth=True))
    objs.append(bm_to_obj(bm_em_flm,   "Rim_EmeraldFlame",    mats["emerald_flame"], smooth=True))
    objs.append(bm_to_obj(bm_am_core,  "Rim_AmberCore",       mats["amber_core"], smooth=True))
    objs.append(bm_to_obj(bm_am_flm,   "Rim_AmberFlame",      mats["amber_flame"], smooth=True))
    return objs


# ---------------------------------------------------------------------------
# 6. Hindering Cover Tiles (10 tiles, z <= 0.34m, rim-clustered r >= 0.29m)
# ---------------------------------------------------------------------------

def build_hindering_cover(mats):
    """
    Sculpt authentic Gothic castle cover from the concept art on all 10 hindering
    tiles, strictly keeping:
      - height <= 0.335m above elev_z(0) (contract <= 0.340m)
      - tile center radius >= 0.30m clear so miniatures stand cleanly without clipping
      - strictly within each tile's +/-0.48m footprint!
    Props:
      - Broken fluted stone column drums + carved masonry fragments
      - Angled medieval iron-strapped oak wood shield barricades with rear struts
      - Fallen sculpted stone gargoyle fragments + shattered masonry
      - Iron-bound Latverian wooden supply crates
    """
    objs = []
    z0 = elev_z(0)

    bm_st_lt = bmesh.new()
    bm_st_mid = bmesh.new()
    bm_moss = bmesh.new()
    bm_wood = bmesh.new()
    bm_wood_dk = bmesh.new()
    bm_iron = bmesh.new()

    def add_broken_column_cluster(cx, cy, corner_sx, corner_sy, seed):
        """Chunky broken fluted stone column drum + base plinth + carved stone rubble at tile corner."""
        # Placed at (+/-0.330, +/-0.330) -> r_center = 0.467; radius 0.145 -> min_r = 0.322m, max_off = 0.475m!
        px = cx + corner_sx * 0.330
        py = cy + corner_sy * 0.330
        # Heavy molded square column base (0.29 x 0.29 -> min corner (0.185,0.185) r=0.262? Keep 0.26x0.26 -> r=0.283!)
        bm_append_box(bm_st_mid, (px, py, z0 + 0.026), (0.255, 0.255, 0.052), bevel=0.006)
        bm_append_cyl(bm_st_lt,  (px, py, z0 + 0.066), 0.142, 0.134, 0.032, segs=10)
        # Chunky 8-flute broken stone drum (diameter ~0.27m, top <= z0 + 0.330 <= 0.340!)
        bm_append_fluted_drum(
            bm_st_lt, (px, py, z0 + 0.072), 0.132, 0.126, 0.225,
            rot_deg(0, 0, seed * 37.0), flutes=8, broken_tilt=0.14,
        )
        # Mossy carved stone rubble chunks tucked cleanly along the adjacent rim edges (r >= 0.31m, off <= 0.475m!)
        rx = cx + corner_sx * 0.375
        ry = cy - corner_sy * 0.10
        bm_append_box(bm_moss, (rx, ry, z0 + 0.060), (0.135, 0.165, 0.120), rot_deg(3, -4, seed * 8.0), bevel=0.010)
        bm_append_box(bm_st_lt, (cx + corner_sx * 0.08, cy + corner_sy * 0.392, z0 + 0.048), (0.175, 0.125, 0.096), rot_deg(0, 3, seed * 6.0), bevel=0.008)

    def add_shield_barricade(cx, cy, edge_dir):
        """
        Bold, wide angled medieval iron-strapped oak shield barricade with rear timber props,
        tucked cleanly along one tile edge (min_r >= 0.32m, height <= 0.325m)!
        edge_dir: '+Y', '-Y', '+X', '-X' (which rim of the tile it sits on).
        """
        if edge_dir == "+Y":
            pos = Vector((cx, cy + 0.382, z0))
            rot = rot_deg(0, 0, 180)   # local +Y faces South (-Y) into tile/courtyard
        elif edge_dir == "-Y":
            pos = Vector((cx, cy - 0.382, z0))
            rot = rot_deg(0, 0, 0)     # local +Y faces North (+Y)
        elif edge_dir == "+X":
            pos = Vector((cx + 0.382, cy, z0))
            rot = rot_deg(0, 0, 90)    # local +Y faces West (-X)
        else:  # "-X"
            pos = Vector((cx - 0.382, cy, z0))
            rot = rot_deg(0, 0, -90)   # local +Y faces East (+X)

        # Tilt barricade slightly BACK toward outer rim (+12 deg around local X maps +Z toward -Y!)
        tilt = rot @ rot_deg(+12.0, 0.0, 0.0)
        def spt(lx, ly, lz, use_tilt=True):
            r = tilt if use_tilt else rot
            return pos + r @ Vector((lx, ly, lz))

        # Heavy wooden base sill beam (width 0.66m!)
        bm_append_box(bm_wood_dk, spt(0.0, 0.0, 0.026, False), (0.68, 0.095, 0.052), rot, bevel=0.006)
        # Wide oak shield plank wall (width 0.62, height 0.270, thickness 0.046)
        bm_append_box(bm_wood, spt(0.0, 0.012, 0.168), (0.62, 0.046, 0.268), tilt, bevel=0.006)
        # Carved peaked top crest plank
        bm_append_box(bm_wood, spt(0.0, 0.012, 0.300), (0.34, 0.044, 0.042), tilt, bevel=0.005)
        # Bold wrought-iron border & cross straps!
        bm_append_box(bm_iron, spt(0.0, 0.038, 0.280), (0.635, 0.016, 0.028), tilt)
        bm_append_box(bm_iron, spt(0.0, 0.038, 0.072), (0.635, 0.016, 0.028), tilt)
        for sx in (-0.295, 0.0, +0.295):
            bm_append_box(bm_iron, spt(sx, 0.038, 0.175), (0.030, 0.016, 0.268), tilt)
        # Central forged iron shield boss
        bm_append_sphere(bm_iron, spt(0.0, 0.050, 0.175), (0.048, 0.026, 0.048), tilt, u_segs=8, v_segs=4)
        # Twin angled rear wooden brace struts tucked behind the barricade (toward outer rim!)
        for sx in (-0.20, +0.20):
            bm_append_box(bm_wood_dk, spt(sx, -0.046, 0.120, False), (0.038, 0.038, 0.205), rot @ rot_deg(-18.0, 0.0, 0.0))

    def add_supply_crates(cx, cy, corner_sx, corner_sy):
        """Chunky pair of iron-bound Latverian oak wooden supply crates tucked cleanly at a tile corner."""
        # Primary crate (0.25 x 0.25 x 0.28) axis-aligned at (+/-0.345, +/-0.345) -> min_r = 0.305m, max_off = 0.478m!
        px = cx + corner_sx * 0.345
        py = cy + corner_sy * 0.345
        rm = rot_deg(0.0, 0.0, 0.0)
        bm_append_box(bm_wood, (px, py, z0 + 0.140), (0.245, 0.245, 0.280), rm, bevel=0.006)
        for dz in (0.026, 0.254):
            bm_append_box(bm_iron, (px, py, z0 + dz), (0.258, 0.258, 0.026), rm)
        for ex in (-0.114, 0.114):
            for ey in (-0.114, 0.114):
                bm_append_box(bm_iron, Vector((px, py, z0 + 0.140)) + rm @ Vector((ex, ey, 0.0)), (0.026, 0.026, 0.284), rm)
        # Diagonal wood X-bracing battens cleanly flush inside the iron corner frames!
        bm_append_box(bm_wood_dk, (px, py, z0 + 0.140), (0.225, 0.258, 0.036), rm @ rot_deg(0, 42, 0))
        bm_append_box(bm_wood_dk, (px, py, z0 + 0.140), (0.258, 0.225, 0.036), rm @ rot_deg(42, 0, 0))

        # Secondary chunky crate tucked along the same rim edge (min_r >= 0.305m, max_off <= 0.475m!)
        px2 = cx + corner_sx * 0.382
        py2 = cy - corner_sy * 0.06
        rm2 = rot_deg(0.0, 0.0, -corner_sx * 5.0)
        bm_append_box(bm_wood, (px2, py2, z0 + 0.095), (0.155, 0.165, 0.190), rm2, bevel=0.005)
        bm_append_box(bm_iron, (px2, py2, z0 + 0.176), (0.166, 0.176, 0.022), rm2)
        bm_append_box(bm_iron, (px2, py2, z0 + 0.018), (0.166, 0.176, 0.022), rm2)

    def add_fallen_gargoyle(cx, cy, corner_sx, corner_sy):
        """
        Chunky fallen sculpted stone gargoyle statue + shattered gothic corbel slab
        matching the concept art's SW & NE corner fallen gargoyles!
        Tucked cleanly along outer tile rim (min_r >= 0.305m, max_off <= 0.475m, max_z <= 0.32m).
        """
        # Axis-aligned along the South/North outer rim edge at dy = +/-0.386 so the full 0.44m gargoyle reads BOLDLY!
        px = cx + corner_sx * 0.14
        py = cy + corner_sy * 0.386
        yaw = 180.0 if corner_sx < 0 else 0.0
        rm = rot_deg(0.0, 0.0, yaw)
        org = Vector((px, py, z0))

        def gpt(lx, ly, lz):
            return org + rm @ Vector((lx, ly, lz))

        # Heavy shattered gothic stone corbel slab underneath (length 0.42, depth 0.145)
        bm_append_box(bm_st_mid, gpt(0.0, 0.0, 0.040), (0.42, 0.145, 0.080), rm @ rot_deg(3, -2, 0), bevel=0.008)
        # Fallen crouched muscular gargoyle torso on its side
        bm_append_sphere(bm_st_lt, gpt(-0.02, 0.0, 0.150), (0.145, 0.068, 0.090), rm @ rot_deg(12, 5, 0), u_segs=8, v_segs=6)
        # Horned sculpted gargoyle beast head
        bm_append_sphere(bm_st_lt, gpt(+0.132, 0.006, 0.182), (0.066, 0.056, 0.058), rm, u_segs=7, v_segs=5)
        for hs in (-1.0, 1.0):
            bm_append_cyl(bm_st_mid, gpt(+0.122, hs * 0.042, 0.238), 0.017, 0.004, 0.080, rm @ rot_deg(hs * 24, -18, 0), segs=5)
        # Bold folded angular bat-like stone wings arching cleanly up to z0 + 0.305m!
        for ws in (-1.0, 1.0):
            bm_append_box(bm_st_lt, gpt(-0.035, ws * 0.046, 0.228), (0.180, 0.028, 0.128), rm @ rot_deg(ws * 16, -12, 0), bevel=0.006)
        # Companion mossy carved masonry block along perpendicular outer corner
        bm_append_box(bm_moss, (cx + corner_sx * 0.388, cy + corner_sy * 0.08, z0 + 0.060), (0.135, 0.185, 0.120), rot_deg(0, 0, -5), bevel=0.008)

    # Exact assignment across all 10 HINDERING_TILES matching concept art layout!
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

    objs.append(bm_to_obj(bm_st_lt,   "Cover_StoneLight",  mats["stone_light"]))
    objs.append(bm_to_obj(bm_st_mid,  "Cover_StoneMid",    mats["stone_mid"]))
    objs.append(bm_to_obj(bm_moss,    "Cover_StoneMoss",   mats["stone_moss"]))
    objs.append(bm_to_obj(bm_wood,    "Cover_OakTimber",   mats["wood_oak"]))
    objs.append(bm_to_obj(bm_wood_dk, "Cover_OakDark",     mats["wood_dark"]))
    objs.append(bm_to_obj(bm_iron,    "Cover_WroughtIron", mats["wrought_iron"]))
    return objs


# ---------------------------------------------------------------------------
# Programmatic Tactical Grid & Contract QA Verification
# ---------------------------------------------------------------------------

def verify_tactical_grid(objs):
    """
    Strictly verify every Castle Doom tactical & visual contract:
      - Outer rim walls/plinth stay outside playable 12x10 board (|bx| > 6.04 or |by| > 5.04,
        except recessed under-tray below z <= -0.030)
      - South front edge (by < -5.00) stays strictly low (max z <= 0.140)
      - Blocking Statues & Braziers stay strictly within <= 0.480m half-extent of their tiles
      - All 10 Hindering Cover tiles stay height <= 0.340m above floor, min center radius >= 0.280m,
        and strictly inside their +/-0.490m tile footprints
      - All Dais corner piers & Balcony balustrades above elev_z(1) stay >= 0.430m clear of every
        elevated walkable tile center!
    """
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
                # Must be outside [-6.04..+6.04] x [-5.04..+5.04]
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
            "Balcony_",
            "Statues_",
            "Braziers_",
            "Rim_",
            "Cover_",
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
