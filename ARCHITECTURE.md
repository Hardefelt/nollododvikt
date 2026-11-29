# NollDödvikt — Architecture

A "present optimizer" that minimizes *dödvikt* (the gap between what a gift
costs and what the receiver values it at). Spec is the driving document; this
file records the concrete engineering decisions and how the reference
math from the spec is instantiated.

## Stack

- **Engine**: pure-Python module (`engine/`) using only `numpy`. No web, no
  I/O. Deterministic and fully unit-tested — this is the isolerad
  matematikmotor the spec demands. Freestanding from the web/UI layer.
- **API**: FastAPI (`api/`) — thin translation layer between HTTP and the
  engine. Holds no algorithm; just (de)serializes engine state and
  catalog records.
- **Catalog**: `catalog/` loaders + `data/seed_archetypes.json` fallback
  (≥100 hand-tooled Swedish archetypes, always runnable with no keys).
  `scripts/build_catalog.py` is the offline enrichment pipeline that can
  optionally pull Google Product Taxonomy and enrich with a cheap LLM,
  but the app never *requires* it — the seed file is the source of truth
  for local/proto use.
- **Frontend**: single-file vanilla HTML/CSS/JS (`web/`) served statically
  by FastAPI. Chosen over a framework build chain so the app is provkörbar
  with zero frontend build step. Four-way swipe via Pointer Events
  (touch + mouse fallback); no external CDN deps (works offline).

Why vanilla frontend: the deliverable is "start and run immediately". A
React/Vite step would add a build stage and node_modules risk for no
algorithmic gain. All gesture performance work is plain event handling.

## Data size & vector math

1,000–3,000 archetypes × 7 interest dims is tiny for numpy. We keep the full
catalog in memory as fixed-shape arrays and recompute scores over the (small)
budget-filtered candidate pool per request. No vector DB needed; a
precomputed interest matrix lets us score the pool with one matvec.
If catalog ever grows past ~1e5, the same arrays port directly to a real
vector store; nothing about the engine changes.

## API contract (steg 1–3 stays clean)

- `POST /api/session`        → body: {budget:[min,max], relation, superpowers[]};
                              returns {session_id, card:{...}, confidence}
- `POST /api/session/{id}/swipe` → body: {card_id, direction: right|left|up|down};
                              returns {state-update, next_card, confidence, done}
- `GET  /api/session/{id}/results` → top-3 as expected-surplus order with
                              chosen boost_template string
- `POST /api/session/{id}/adjust` → body: {mode: "less-practical"|"lower-risk"}

Goal: once a session exists, swipe and results work from a single
`session_id`; the frontend never recomputes algorithm output.

## How the spec math is instantiated

All symbols below map 1:1 to the spec section 3.1–3.6 plus explicit choices
(bracketed). Full definitions + hyperparameters live in `engine/hyper.py`.

- 7 interest dims: Matlagning, Tech, Praktisk/Nytto, Estetik, Nördnivå,
  Upplevelse, Förbrukningslyx. z, μ in [-1,1]; init μ=0 (neutral).
- Belief state: factored Gaussian over dims. σ² init from relation:
  Partner 0.25 < Familj 0.4 < Vän 0.6 < Kollega 0.8.
- Emotional requirement `ω_emotion` from relation (Partner/Vän high,
  Familj/Kollega low) drives the transactional-gift penalty.
- Update: right→target=+z, left→target=−z (Kalman-like gain
  g=σ²/(σ²+noise), σ² shrinks); down→target=none, σ² grows (uncertain);
  up→confirm: mark saturation_group owned, parent confirmed, small μ bump.
- Surplus: `S = (μ⊙w)·z  −  avg(σ²)·(λF·R_friktion + λR·R_passform)
  + (λV/√Ns)·Σ_active V_k  −  OwnRisk  −  TransactPen`.
  - `w` = per-dim weights (default 1; "less practical" lowers Praktisk dim).
  - Boost is additive, normalized by √Ns (stacking superpowers can't
    dominate the receiver's taste).
  - **OwnRisk** = `α_own · p.saturation_prior · (0.5+0.5·max(0,μ·z))`:
    penalizes obvious base items an enthusiast likely already owns, so the
    recommender favors latent-need / serendipity products.
  - **TransactPen** = `β_tx · ω_emotion · (1 − emotional_score)` where
    `emotional_score=(z_upplevelse+z_estetik)/2`: transactional everyday
    gifts are heavily penalized for high-ω relations (Partner/Vän).
- Gating: owned group blocks duplicates; inline upgrades (standalone, parent
  confirmed, group owned) stay eligible — that's the "Upp" steering.
- Next card: uncertainty sampling (Σ σ²_d·|z_d|) minus diversity penalty vs.
  recent cards. Confidence = 1 − Σσ²/Σσ²₀ (per-relation init).
- Stop: conf≥0.7 after ≥6 sweeps, or 10 sweeps, or empty pool (empty pool →
  soften budget filter ±30%).
- Adjust: less-practical lowers the Praktisk dim coefficient + friktion
  weight; lower-risk raises the passform/friktion weights + risk_multiplier.

## Quality gates

- `pytest` unit suite covering all four swipe directions, saturation/
  confirmed-parent gating, inline-upgrade bonus, narrow-budget edge cases,
  and the two adjust buttons.
- `tests/test_simulation.py`: 60 synthetic receivers with a *known* true
  taste vector; asserts the recommender converges in 6–10 sweeps and beats
  random + naive dot-product baselines on true surplus.