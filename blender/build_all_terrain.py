"""
HERO-TABLETOP — Master Bespoke 10-Map Terrain Sculpt Runner (Blender 5.2.1)

Rebuilds all 40 map-tailored terrain props (4 per arena across all 10 arenas)
and renders all 4 studio visual audit contact sheets in one command:
  blender -b --python blender/build_all_terrain.py
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import terrain_group1
import terrain_group2
import terrain_group3
import terrain_group4


def main():
    for label, mod in [
        ("Group 1 (Alley, Manhattan, Stark Plaza)", terrain_group1),
        ("Group 2 (Helicarrier, Castle Doom, Sanctum Nexus)", terrain_group2),
        ("Group 3 (Asgard Bifrost, Wakanda Basin)", terrain_group3),
        ("Group 4 (Danger Room, Titan Wasteland)", terrain_group4),
    ]:
        print(f"\n=== BUILDING TERRAIN {label} ===")
        mod.main()
    print("\n[HERO-TABLETOP] ALL 40 BESPOKE MAP TERRAIN PROPS COMPLETE!")


if __name__ == "__main__":
    main()
