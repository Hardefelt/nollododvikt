#!/usr/bin/env python3
"""Genererar data/seed_archetypes.json (spec 3.0 fallback-katalog, ≥100).

Routar mot en STARK modell (Claude Sonnet) via OpenRouter, i kategorichunks
för pålitlig JSON, validerar allt mot catalog.schema.CatalogArchetype,
samlar ihop och skriver data/seed_archetypes.json.

Kör:  source .venv/bin/activate && python scripts/generate_seed.py
"""
import json, os, re, subprocess, sys, time, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from catalog.schema import CatalogArchetype
from catalog.validate import validate_archetype
from engine.constants import DIMS, SUPERPOWERS

MODEL = "anthropic/claude-sonnet-4.5"

CATEGORIES = [
    ("kok", "Köksklassiker (matlagning)", 10),
    ("kaffete", "Kaffe och te", 8),
    ("tech", "Teknik och hemmaprylar", 10),
    ("hobby", "Hobby och nördintressen", 10),
    ("hem", "Hem, inredning och estetik", 10),
    ("verktyg", "Verktyg och husfix (praktiskt)", 8),
    ("upplevelse", "Upplevelser och gemensamma aktiviteter", 10),
    ("lyx", "Förbrukningslyx och välmående", 10),
    ("friluft", "Träning, friluft och ute", 9),
    ("dryck", "Dryck och delikatess", 9),
    ("kreativ", "Kreativt och hantverk", 8),
    ("familj", "Barn och familj", 8),
]

INTEREST_DIMS = "7 dimensioner i ordning: matlagning, tech (teknik), praktisk/nytta, estetik, nördnivå, upplevelse, förbrukningslyx"

SYSTEM = """Du är en svensk presentexpert som bygger en katalog av "produktarketyper"
(tidlösa produktkategorier, INTE varumärken och INTE B2B / reservdelar).
Din output är UTF-8 JSON, inget annat, ingen markdown.

Vektor-skala 0..1: 0 = obefintlig, 0.5 = måttlig, 1 = extremt tydlig.
Interest: 7 dimensjoner i ordning matlagning, tech, praktisk, estetik,
nördnivå, upplevelse, förbrukningslyx.
value_potential: 4 värden i ordning [transport, research, competence, person].
friction_risk: 2 värden [friktion (skrymmande/tung/tidskrävande), passformsrisk].
ownership_saturation_prior: 0..1, hur sannolikt en entusiast REDAN äger denna
uppenbara basvara (högt ~0.7-0.9 för uppenbara klassiker som kockkniv, lågt
~0.05-0.2 för nischade upptäckter/serendipity).
price_min/price_max: realistiska SEK-intervall.
is_standalone_upgrade: true om fristående komplement/förbrukningsvara som inte
kräver exakt modellkompatibilitet.
boost_templates: exakt dessa 4 nycklar: transport, research, competence, person.
Varje är en kort konkret handlingsinstruktion (1 mening, 5-15 ord) för hur
givaren använder den superkraften vid överlämningen av just denna produkt.

Svara ENBART med ett JSON-objjekt med nyckel "archetypes" som innehåller en
lista. Varje arketyp har dessa fält:
{"id","name","emoji","karnytta","interest":[7 värden],
"value_potential":[4],"friction_risk":[2],"ownership_saturation_prior",
"price_min","price_max","parent_category_id","saturation_group_id",
"is_standalone_upgrade","boost_templates":{4 nycklar}}
"""


def get_key():
    env = os.environ.get("OPENROUTER_API_KEY")
    if env:
        return env
    import pathlib
    for p in (pathlib.Path.home() / ".env", pathlib.Path(".env")):
        try:
            for line in p.read_text(encoding="utf-8").splitlines():
                if line.startswith("OPENROUTER_API_KEY="):
                    return line.split("=", 1)[1].strip()
        except OSError:
            continue
    raise SystemExit("Ingen OPENROUTER_API_KEY hittad.")


def call_sonnet(prompt, key, retries=2):
    body = {
        "model": MODEL,
        "messages": [{"role": "system", "content": SYSTEM},
                     {"role": "user", "content": prompt}],
        "response_format": {"type": "json_object"},
        "temperature": 0.7,
        "max_tokens": 4000,
    }
    req = urllib.request.Request(
        "https://openrouter.ai/api/v1/chat/completions",
        data=json.dumps(body).encode(),
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
    )
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(req, timeout=180) as r:
                d = json.load(r)
            return d["choices"][0]["message"]["content"]
        except Exception as e:
            if attempt == retries - 1:
                raise
            time.sleep(2 * (attempt + 1))


def extract_json(text):
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```[a-zA-Z]*\s*|\s*```$", "", text)
    return json.loads(text)


def coerce(it, cid):
    """Fyll giltiga standardvärden för fält modellen ibland utelämnar."""
    if not it or not it.get("id"):
        return None
    it = dict(it)
    it.setdefault("parent_category_id", cid)
    it.setdefault("saturation_group_id", f"{cid}-grp")
    it.setdefault("karnytta", "")
    it.setdefault("emoji", "🎁")
    bt = dict(it.get("boost_templates") or {})
    for k in SUPERPOWERS:
        if not bt.get(k):
            bt[k] = f"{k}-boost"
    it["boost_templates"] = bt
    # rädda om priser saknas/inverterade
    if it.get("price_min", 0) >= it.get("price_max", 0):
        hi = max(it.get("price_max", 300), it.get("price_min", 100) or 100)
        it["price_min"], it["price_max"] = hi - 50, hi
    return it


def main():
    key = get_key()
    all_items = []
    errors = []
    for cid, label, n in CATEGORIES:
        prompt = (f"Generera {n} svenska produktarketyper för kategorin "
                  f"'{label}' (id-prefix '{cid}-' som cid-1, cid-2 ...). "
                  "Sprid ut på passande interessedimensioner, variera pris och "
                  "saturation_prior. Gör dem realistiska och tidlösa.")
        txt = call_sonnet(prompt, key)
        data = extract_json(txt)
        items = data.get("archetypes", data if isinstance(data, list) else [])
        for it in items:
            it = coerce(it, cid)
            if it is None:
                continue
            try:
                ca = CatalogArchetype(**it)
                issues = validate_archetype(ca.to_engine())
                if issues:
                    errors.append(f"{it.get('id')}: {'; '.join(issues)}")
                    continue
                all_items.append(ca.model_dump())
            except Exception as e:
                errors.append(f"{it.get('id','?')}: {e}")
        print(f"  {cid:10s} +{len(items)} ({len(all_items)} totalt)")
    # dedup på id
    seen, uniq = set(), []
    for it in all_items:
        if it["id"] in seen:
            continue
        seen.add(it["id"]); uniq.append(it)
    out = {"version": "1.0", "archetypes": uniq}
    path = os.path.join(ROOT, "data", "seed_archetypes.json")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print(f"\nSparade {len(uniq)} arketyper -> {path}")
    if errors:
        print(f"\n⚠️ {len(errors)} valideringsfel (kasserade):")
        for e in errors[:20]:
            print("  -", e)


if __name__ == "__main__":
    main()