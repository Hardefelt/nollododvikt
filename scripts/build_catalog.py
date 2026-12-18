#!/usr/bin/env python3
"""Offline batch-pipeline för produktkatalogen (spec 3.0).

Tre steg, alla valfria utom seed-fallback:
  1. Ladda Google Product Taxonomy (hierarki för parent/group-nycklar) — nät
     krävs, annars hoppas över (non-fatal).
  2. LLM-berikning för svensk marknad — kräver OPENROUTER_API_KEY + --enrich N,
     annars hoppas över.
  3. Validera + stickprovskontroll → skriv data/catalog.json.

Utan API-nyckel och nät funkar alltid steg 3 på seed-filen, så appen körs.

Kör:  python scripts/build_catalog.py [--enrich 40] [--out data/catalog.json]
"""
import argparse, json, os, sys, time, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from catalog.loader import load_catalog
from catalog.validate import validate_archetype, spot_check_transport_competence

SEED = os.path.join(ROOT, "data", "seed_archetypes.json")

TAXONOMY_URLS = [
    "https://www.google.com/basepages/producttype/taxonomy.sv-SE.txt",
    "https://www.google.com/basepages/producttype/taxonomy.en-US.txt",
]


def fetch_taxonomy(timeout=15):
    """Hoppas över tyst om nät/ursprung misslyckas — bygg är fortfarande OK."""
    for url in TAXONOMY_URLS:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "nollododvikt/1.0"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                text = r.read().decode("utf-8", "replace")
            lines = [ln.strip() for ln in text.splitlines()
                     if ln.strip() and not ln.startswith("#")]
            return lines[:3000]  # kategorinivå räcker
        except Exception:
            continue
    return None


def summarize_taxonomy(lines):
    """Bygg en liten kategoriindexmap: parent -> [grupper]. Rent metadata."""
    index = {}
    for ln in lines:
        parts = [p for p in ln.split(">") if p.strip()]
        if len(parts) >= 2:
            index.setdefault(parts[0].strip(), []).append(" > ".join(parts[:2]).strip())
    return index


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--enrich", type=int, default=0, help="antal extra LLM-arketyper")
    ap.add_argument("--out", default=os.path.join(ROOT, "data", "catalog.json"))
    args = ap.parse_args()

    if not os.path.exists(SEED):
        raise SystemExit(f"Saknar seed: {SEED}. Kör scripts/generate_seed.py först.")
    cat = load_catalog(SEED)
    print(f"1. Inläst {len(cat)} arketyper från seed.")

    # -- taxonomi (valfritt) --
    lines = fetch_taxonomy()
    if lines:
        idx = summarize_taxonomy(lines)
        print(f"   Taxonomi hämtad: {len(idx)} kategorifamiljer.")
    else:
        print("   Taxonomi hoppades över (inget nät) — OK, kör på seed.")

    # -- LLM-berikning (valfritt) --
    if args.enrich > 0:
        from scripts._enrich import enrich_batch  # hjälpfunktion i samma mapp
        key = os.environ.get("OPENROUTER_API_KEY") or _read_key()
        if not key:
            print("   ⚠️ --enrich givet men ingen API-nyckel — hoppar över.")
        else:
            added = enrich_batch(key, cat, n=args.enrich)
            cat.extend(added)
            print(f"   +{len(added)} LLM-berikade arketyper ({len(cat)} totalt).")

    # -- sanity check --
    issues = []
    for p in cat:
        issues += validate_archetype(p)
    if issues:
        for i in issues[:20]:
            print("   ⚠️", i)
        raise SystemExit(f"Kvalitetsfel ({len(issues)}). Bygget avbröts.")
    heavy_ok = spot_check_transport_competence(cat)
    print(f"3. Validering OK ({len(cat)} arketyper). Tumma/komplexa varor OK: {heavy_ok}")

    out = {"version": "1.0", "archetypes": [p.__dict__ | {"interest": list(p.interest),
             "value_potential": list(p.value_potential), "friction_risk": list(p.friction_risk)}
             for p in cat]}
    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print(f"Skrev {args.out}")


def _read_key():
    try:
        return subprocess_grep_key()
    except Exception:
        return None


def subprocess_grep_key():
    import pathlib, os
    for p in (pathlib.Path.home() / ".env", pathlib.Path(".env")):
        if p.exists():
            try:
                for line in p.read_text(encoding="utf-8").splitlines():
                    if line.startswith("OPENROUTER_API_KEY="):
                        return line.split("=", 1)[1].strip()
            except OSError:
                continue
    return os.environ.get("OPENROUTER_API_KEY", "")


if __name__ == "__main__":
    main()