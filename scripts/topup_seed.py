#!/usr/bin/env python3
"""Fyller upp seed-filen med kategori(er) som försvann / gav <100 totalt.

Återanvänder sonnet-routingen från generate_seed.py men med coercion
(tolerans för uteblivna fält) och MERGE in i befintlig seed-fil.
"""
import json, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from catalog.schema import CatalogArchetype
from catalog.validate import validate_archetype
from engine.constants import SUPERPOWERS
from scripts.generate_seed import get_key, call_sonnet, SYSTEM, extract_json, coerce

SEED = os.path.join(ROOT, "data", "seed_archetypes.json")
MODEL = "anthropic/claude-sonnet-4.5"

# kategorier att fylla på: (id-prefix, label, antal)
TOPUP = [
    ("friluft", "Träning, friluft och ute", 9),
    ("dryck", "Dryck och delikatess", 9),
]


def main():
    with open(SEED, encoding="utf-8") as f:
        data = json.load(f)
    have_ids = {a["id"] for a in data["archetypes"]}
    added, errors = [], []
    key = get_key()

    for cid, label, n in TOPUP:
        prompt = (f"Generera {n} nya svenska produktarketyper för kategorin "
                  f"'{label}'. id-prefix '{cid}-' (cid-1, cid-2 ...). Generera dem "
                  "också UTAN att utelämna fält: varje arketyp MÅSTE ha alla fält, "
                  "inklusive parent_category_id och alla 4 boost_templates.")
        txt = call_sonnet(prompt, key)
        items = extract_json(txt).get("archetypes", [])
        for it in items:
            it = coerce(it, cid)
            if it is None or it["id"] in have_ids:
                continue
            try:
                ca = CatalogArchetype(**it)
                issues = validate_archetype(ca.to_engine())
                if issues:
                    errors.append(f"{it['id']}: {'; '.join(issues)}")
                    continue
                added.append(ca.model_dump())
                have_ids.add(it["id"])
            except Exception as e:
                errors.append(f"{it.get('id','?')}: {e}")
        print(f"  {cid:10s} +{sum(1 for x in added if x['id'].startswith(cid + '-'))}")

    before = len(data["archetypes"])
    data["archetypes"].extend(added)
    with open(SEED, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    print(f"\nTotalt: {before} -> {len(data['archetypes'])} arketyper.")
    if errors:
        print(f"⚠️ {len(errors)} valideringsfel:")
        for e in errors[:15]:
            print("  -", e)


if __name__ == "__main__":
    main()