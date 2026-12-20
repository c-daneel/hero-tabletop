"""
HERO-TABLETOP — Master Studio Hero Rebuild Runner (All 31 Heroes & Villains, Groups 1-10)
Runs all ten production Studio character scripts on top of `studio_hero_engine.py`:
  - Group 1: hero_captain_america, hero_spiderman, hero_hulk
  - Group 2: hero_thor, hero_wolverine, villain_loki
  - Group 3: villain_doom, hero_ironman, villain_magneto
  - Group 4: villain_thanos, villain_venom, villain_goblin
  - Group 5: hero_professor_x, hero_cyclops, hero_jean_grey
  - Group 6: hero_nightcrawler, hero_gambit, hero_beast
  - Group 7: villain_doc_ock, villain_mystique, hero_storm
  - Group 8: hero_hawkeye, hero_scarlet_witch, hero_vision
  - Group 9: hero_starlord, hero_rocket, hero_groot
  - Group 10: hero_silver_surfer, hero_captain_marvel, hero_black_panther, hero_deadpool
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import studio_heroes_group1
import studio_heroes_group2
import studio_heroes_group3
import studio_heroes_group4
import studio_heroes_group5
import studio_heroes_group6
import studio_heroes_group7
import studio_heroes_group8
import studio_heroes_group9
import studio_heroes_group10


def main():
    for label, mod in [
        ("Group 1", studio_heroes_group1),
        ("Group 2", studio_heroes_group2),
        ("Group 3", studio_heroes_group3),
        ("Group 4", studio_heroes_group4),
        ("Group 5", studio_heroes_group5),
        ("Group 6", studio_heroes_group6),
        ("Group 7", studio_heroes_group7),
        ("Group 8", studio_heroes_group8),
        ("Group 9", studio_heroes_group9),
        ("Group 10", studio_heroes_group10),
    ]:
        print(f"=== Running {label} ===")
        mod.main()
    print("=== ALL 31 STUDIO HEROES BUILT & AUDITED ===")


if __name__ == "__main__":
    main()
