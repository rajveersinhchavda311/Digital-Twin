# Digital Twin Drift-Correction Engine

Reference implementation of the invention described in `QC IDF-B.pdf`:
**"System and Method for Context-Aware Autonomous Selection and Self-Verified
Application of Drift-Correction Strategies in Digital Twins."**

The engine sits as a supervisory layer over an existing digital twin. It does not
replace the twin's predictive model — it watches the residual between the twin's
prediction and the physical asset's sensor reading, classifies *why* the twin has
drifted, chooses a correction strategy using a context-aware bandit, applies the
correction under bounded safety limits, and then **autonomously checks its own work**
some cycles later — reverting itself with no human involvement if the correction
didn't actually help.

Three mechanisms from the IDF are implemented and demonstrated end-to-end:

1. **Contextual bandit strategy selector** (§116) — chooses among `no_action`,
   `nudge`, `patch`, `retrain` per `(drift_type, lifecycle_stage)` context, learning
   from reward feedback over the deployment's operational life.
2. **Confidence-gated autonomy tiers** (§114) — below a confidence floor, only
   non-committed (reversible) actions are permitted, regardless of what the bandit
   policy would otherwise pick.
3. **Autonomous self-verify-and-revert watchdog** (§120) — committed corrections
   (patch/retrain) are snapshotted before being applied; after N cycles the residual
   is re-measured and the correction is confirmed or silently reverted.

## Repository layout

```
backend/
  engine/       Core drift-correction engine (patent claims 1-3) - framework-agnostic
  api/          FastAPI service exposing the engine for live/replay use
  data/         Saved simulation runs (ledger + trajectory JSON)
  tests/        Unit tests for engine components
frontend/       React + TypeScript dashboard (live step-through + replay)
docs/           Architecture, API reference, novelty-to-code mapping
QC IDF-B.pdf    Source invention disclosure
```

## Quick start

### Backend
```bash
cd backend
python -m venv .venv
.venv\Scripts\activate        # Windows
pip install -r requirements.txt
uvicorn api.main:app --reload --port 8000
```

### Frontend
```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. The dashboard talks to the backend at
http://localhost:8000.

### Run the benchmark from the command line (no server)
```bash
cd backend
python -m engine.benchmark
```
This reproduces the experimental validation table and chart from the IDF
(configs A/B/C/D across the 5-phase synthetic benchmark) and writes results to
`backend/data/`.

See `docs/architecture.md` for how each module maps to the IDF's numbered
reference elements (100-122) and `docs/novelty_mapping.md` for how the three
claimed novelties are realized in code.
