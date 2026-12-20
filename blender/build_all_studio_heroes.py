"""
HERO-TABLETOP — Master Studio Hero Rebuild Runner (All 12 Heroes, Groups 1-4)
Runs all four production Studio character scripts on top of `studio_hero_engine.py`:
  - Group 1: hero_captain_america, hero_spiderman, hero_hulk
  - Group 2: hero_thor, hero_wolverine, villain_loki
  - Group 3: villain_doom, hero_ironman, villain_magneto
  - Group 4: villain_thanos, villain_venom, villain_goblin
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import studio_heroes_group1
import studio_heroes_group2
import studio_heroes_group3
import studio_heroes_group4


def main():
    for label, mod in [
        ("Group 1", studio_heroes_group1),
        ("Group 2", studio_heroes_group2),
        ("Group 3", studio_heroes_group3),
        ("Group 4", studio_heroes_group4),
    ]:
        print(f"=== Running {label} ===")
        mod.main()
    print("=== ALL 12 STUDIO HEROES BUILT & AUDITED ===")


if __name__ == "__main__":
    main()
