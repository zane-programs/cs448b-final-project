"""Print what common.proteins() makes of a list of tricky dish names, to check it by eye.

It reads no data: it shows how the name-only protein word lists treat plant-based stand-ins
("chick'n", quoted "beef"), vegetable dishes named after meat dishes (black bean burger,
hongos al pastor), mushrooms called oysters, and egg as a garnish.

    uv run tools/experiments/dishes/test_proteins.py

Ported from analysis/dishes/test_proteins.py (old table). Unchanged.
"""
from common import proteins

TRICKY_NAMES = [
    "chicken tikka masala", "sizzlin' chick'n fajita", '"chicken" tinga', 'plant-forward "beef" ropa vieja',
    "beyond beef & pumpkin chili", 'king oyster lemon butter "scallop"', "oyster mushroom etouffee",
    "fried oyster po boy", "burger bar", "the farm burger", "black bean burger", "impossible burger",
    "cheesy chicken sausage scramble", "pork sausage link", "chicken apple sausage", "smoked jackfruit & king oysters",
    "mushroom hongos al pastor", "pho with tofu & vegetables", "veggie pad thai", "lentil meatball",
    "spaghetti and meatballs", "scrambled eggs", "tofu scramble", "jackfruit cioppino", "vegan chicken wings",
]

for name in TRICKY_NAMES:
    print(name, "->", proteins(name))
