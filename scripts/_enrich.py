"""LLM-berikning för build_catalog.py (spec 3.0, steg 2).

Återanvänder call_sonnet/SYSTEM från generate_seed.py. Genererar N nya
svenska produktarketyper som INTE redan finns i katalogen (efter namn).
"""
import json

from catalog.schema import CatalogArchetype
from catalog.validate import validate_archetype
from scripts.generate_seed import call_sonnet, SYSTEM, extract_json

MODEL_ENRICH = "anthropic/claude-sonnet-4.5"


def enrich_batch(key, existing, n=30):
    """Generera och validera N nya arketyper, undvik dubbletter med befintlig."""
    have_names = {p.name.lower() for p in existing}
    prompt = (
        f"Generera {n} nya svenska produktarketyper (present-kategorier) som "
        "INTE redan är listade här: " + ", ".join(sorted(list(have_names))[:120]) +
        ". Sprid över flera intressedimensioner, variera pris och saturation_prior. "
        "Gör dem tidlösa och realistiska."
    )
    txt = call_sonnet(prompt, key)
    data = extract_json(txt)
    items = data.get("archetypes", data if isinstance(data, list) else [])
    out = []
    dup = 0
    for it in items:
        name = (it.get("name") or "").strip().lower()
        if not name or name in have_names:
            dup += 1
            continue
        try:
            ca = CatalogArchetype(**it)
            if not validate_archetype(ca.to_engine()):
                out.append(ca.to_engine())
                have_names.add(name)
        except Exception:
            continue
    return out