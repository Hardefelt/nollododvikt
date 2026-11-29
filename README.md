# NollDödvikt 🎁

Presentoptimerare som minimerar dödvikten (skillnaden mellan inköpspris och
mottagarens upplevda värde) genom att matcha mottagarens *latenta* behov med
givarens komparativa fördelar. Se `ARCHITECTURE.md` för designresonemang.

## Kom igång (utan API-nyckel)

```bash
uv venv .venv && source .venv/bin/activate
uv pip install -e ".[dev]"
python scripts/build_catalog.py        # validerar seed → skriver data/catalog.json
uvicorn api.app:app --port 8000
# öppna http://localhost:8000
```

Appen startar direkt på `data/seed_archetypes.json` (≥100 svenska arketyper) —
inga externa nycklar eller nät krävs.

## Steg 1–3 (kontrakt)
| Steg | Klient → Server |
|---|---|
| 1 | `POST /api/session` `{budget_min,budget_max,relation,superpowers[]}` → `{session_id,next_card,confidence}` |
| 2 | `POST /api/session/{id}/swipe` `{card_id,direction: right/left/up/down}` → `{confidence,done,next_card}` |
| 3 | `GET /api/session/{id}/results` → topp 3 med mervärdes-boost; knappar → `POST .../adjust {mode}` |

## Tester
```bash
python -m pytest tests/ -q            # 58 tester: motor, simulering, katalog, API
```

`tests/test_simulation.py` genererar 60 syntetiska mottagare med känd sann smak
och ägande, och bevisar att algoritmen konvergerar i 6–10 svep och ger högre
sant överskott än slumpval och naiv skalärprodukt.

## Regenerera seed / berika katalog (kräver OpenRouter-nyckel)
```bash
python scripts/generate_seed.py                # ny data/seed_archetypes.json (stark modell)
python scripts/build_catalog.py --enrich 30    # +30 LLM-arketyper → data/catalog.json
```